// The panel's filtering, in Node, against dev/fixture.json. Invented data.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const here = new URL(".", import.meta.url);
const context = vm.createContext({});
vm.runInContext(readFileSync(new URL("../bridge/Rows.js", here), "utf8").replace(".pragma library", ""), context);
const plain = (value) => JSON.parse(JSON.stringify(value));

function sessions(profiles = JSON.parse(readFileSync(new URL("../dev/fixture.json", here), "utf8"))) {
  return profiles.map((p, n) => context.prepare({
    id: "s" + n, key: "k" + n, order: n, truncated: false,
    profile: { name: p.name, created: n },
    tabs: p.tabs.map((t, i) => ({ id: i, ...t })),
  }));
}
const search = (query, { filter = "", collapsed = {}, folded = {}, list = sessions() } = {}) =>
  plain(context.build(list, query, filter, collapsed, folded));
const titles = (built) => built.rows.filter((r) => r.kind === "tab").map((r) => r.tab.title);

test("the mockup's search returns exactly its three tabs", () => {
  assert.deepEqual(titles(search("github")), ["Pull requests · Atlas", "atomosdovini / ricekit", "nodau / website"]);
});

test("words may match the title, the domain and the profile", () => {
  assert.deepEqual(titles(search("personal git")), ["atomosdovini / ricekit"]);
  assert.deepEqual(titles(search("  GIT   nodau ")), ["nodau / website"]);
  assert.deepEqual(titles(search("personal")).length, 4);
  assert.equal(search("zzz").count, 0);
});

test("accents and case do not matter, and spans fit the original", () => {
  const list = sessions([{ name: "Ação", tabs: [{ title: "İstanbul Café ﬁ É", host: "a.example" }] }]);
  assert.equal(titles(search("acao cafe", { list })).length, 1);
  const folded = list[0].tabs[0].foldedTitle;
  assert.equal(folded.length, list[0].tabs[0].title.length);
  const [[from, to]] = plain(context.spans(folded, ["cafe"]));
  assert.equal(list[0].tabs[0].title.slice(from, to), "Café");
});

test("search text is never a pattern", () => {
  assert.equal(search(".*").count, 0);
  assert.equal(search("(").count, 2); // the two inboxes, literally
});

test("overlapping matches merge", () => {
  assert.deepEqual(plain(context.spans("github github", ["git", "thub"])), [[0, 6], [7, 13]]);
});

test("a search opens folded groups without touching the preference", () => {
  const collapsed = { k0: true, k1: true };
  assert.equal(titles(search("", { collapsed })).length, 3);
  assert.equal(titles(search("github", { collapsed })).length, 3);
  assert.deepEqual(collapsed, { k0: true, k1: true });
  assert.equal(titles(search("github", { collapsed, folded: { k1: true } })).length, 2);
});

test("a profile filter combines with search and counts matches", () => {
  const built = search("github", { filter: "k2" });
  assert.deepEqual(titles(built), ["nodau / website"]);
  assert.equal(built.rows[0].count, 1);
  assert.equal(titles(search("", { filter: "k2", collapsed: { k2: true } })).length, 3, "a chip opens its folded group");
});

test("arrow keys skip headers and stop at the ends", () => {
  const { rows } = search("github");
  assert.equal(context.step(rows, -1, 1), 1);
  assert.equal(context.step(rows, 1, 1), 3);
  assert.equal(context.step(rows, 1, -1), -1);
  assert.equal(context.step(rows, 5, 1), -1);
});

test("identical tabs keep different keys, and a closed one is not found", () => {
  const same = { title: "Same", host: "a.example" };
  const { rows } = search("", { list: sessions([{ name: "A", tabs: [same, same] }, { name: "B", tabs: [same] }]) });
  assert.equal(new Set(rows.map((r) => r.key)).size, rows.length);
  assert.equal(context.indexOfKey(rows, "t:s0:77"), -1);
});

test("groups keep their place whatever the connection order", () => {
  const list = sessions();
  assert.deepEqual(plain(context.order([list[2], list[0], list[1]])).map((s) => s.key), ["k0", "k1", "k2"]);
});

test("1500 tabs filter within a frame or two", () => {
  const list = sessions([{ name: "Big", tabs: Array.from({ length: 1500 }, (_, i) => ({ title: "Tab number " + i, host: "h" + i + ".example" })) }]);
  const start = performance.now();
  for (let i = 0; i < 20; i++) search("tab 14", { list });
  assert.ok((performance.now() - start) / 20 < 33);
});
