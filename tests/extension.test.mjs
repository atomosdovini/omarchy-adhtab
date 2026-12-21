// The extension's helpers and its service worker against a mock chrome object.
// Fixture tests: docs/VERIFICATION.md lists what was checked in real Chrome.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { diff, displayHost, displayTitle, listTabs, toneOf, toRow } from "../browser/extension/lib.js";

test("only the hostname of an address survives", () => {
  assert.equal(displayHost("https://user:pw@www.example.com:8443/a?token=1#x"), "example.com");
  assert.equal(displayHost("chrome://settings/passwords"), "chrome");
  assert.equal(displayHost("file:///home/someone/secret.pdf"), "file");
  assert.equal(displayHost("nonsense"), "");
});

test("a title that is really an address becomes the hostname", () => {
  const url = "https://example.com/reset?token=abc";
  for (const title of [url, "example.com/reset?token=abc", "example.com/reset?tok…", "https://example.com/other?x=1", ""])
    assert.equal(displayTitle(title, url), "example.com", title);
  assert.equal(displayTitle("Reset your password", url), "Reset your password");
  assert.equal(displayTitle("example.com", "https://example.com/"), "example.com");
});

test("rows carry no address", () => {
  const row = toRow({ id: 1, windowId: 2, index: 0, title: "T", url: "https://example.com/private?q=1", favIconUrl: "https://example.com/i.png" });
  assert.ok(!JSON.stringify(row).match(/private|q=1|i\.png/));
});

test("incognito, app and popup windows are left out", () => {
  const w = (id, more) => ({ id, type: "normal", incognito: false, tabs: [{ id, windowId: id }], ...more });
  const { tabs } = listTabs([w(1), w(2, { incognito: true }), w(3, { type: "popup" }), w(4, { type: "app" }),
    w(5, { tabs: [{ id: 5, incognito: true }] })]);
  assert.deepEqual(tabs.map((t) => t.id), [1]);
});

test("differences", () => {
  const a = new Map([[1, '{"id":1}'], [2, '{"id":2}']]);
  assert.deepEqual(diff(a, new Map([[2, '{"id":2,"x":1}'], [3, '{"id":3}']])), { up: [{ id: 2, x: 1 }, { id: 3 }], del: [1] });
});

test("icon tones", () => {
  const icon = (r, g, b) => Array.from({ length: 64 }, (_, i) => (i % 2 ? [r, g, b, 255] : [0, 0, 0, 0])).flat();
  assert.deepEqual([toneOf(icon(20, 20, 20)), toneOf(icon(250, 250, 250)), toneOf(icon(255, 0, 0))], ["dark", "light", "color"]);
});

test("the manifest asks for exactly what the README explains", () => {
  const manifest = JSON.parse(readFileSync(new URL("../browser/extension/manifest.json", import.meta.url)));
  assert.deepEqual([...manifest.permissions].sort(), ["favicon", "nativeMessaging", "storage", "tabs"]);
  assert.equal(manifest.incognito, "not_allowed");
  for (const key of ["host_permissions", "content_scripts", "externally_connectable", "optional_permissions"])
    assert.equal(manifest[key], undefined);
});

// --- service worker -------------------------------------------------------------

const event = () => {
  const listeners = [];
  return { listeners, addListener: (f) => listeners.push(f), fire: (...a) => listeners.forEach((f) => f(...a)) };
};
const events = (...names) => Object.fromEntries(names.map((n) => [n, event()]));
const area = () => {
  const data = {};
  return { data, onChanged: event(), get: async () => ({ ...data }), set: async (v) => void Object.assign(data, v) };
};
const windows = new Map();
const calls = [];
const out = [];
const port = { onMessage: event(), onDisconnect: event(), postMessage: (m) => out.push(m) };
const allTabs = () => [...windows.values()].flatMap((w) => w.tabs);
const wait = (ms = 130) => new Promise((done) => setTimeout(done, ms));

globalThis.chrome = {
  runtime: { id: "x", connectNative: () => port, getURL: (p) => "chrome-extension://x" + p, openOptionsPage: async () => {},
    ...events("onMessage", "onStartup", "onInstalled") },
  action: events("onClicked"),
  storage: { local: area(), session: area() },
  tabs: { ...events("onCreated", "onRemoved", "onMoved", "onAttached", "onDetached", "onReplaced", "onActivated", "onUpdated"),
    get: async (id) => allTabs().find((t) => t.id === id) ?? Promise.reject(new Error("No tab")),
    update: async (id, v) => (calls.push(["tab", id, v]), allTabs().find((t) => t.id === id)),
    remove: async (id) => void calls.push(["remove", id]),
    create: () => assert.fail("must never open a tab"), reload: () => assert.fail("must never reload") },
  windows: { ...events("onCreated", "onRemoved", "onFocusChanged"), WINDOW_ID_NONE: -1,
    getAll: async () => [...windows.values()],
    get: async (id) => windows.get(id) ?? Promise.reject(new Error("No window")),
    getLastFocused: async () => windows.get(1),
    update: async (id, v) => void calls.push(["window", id, v]) },
};

function open(id, tabs, more = {}) {
  windows.set(id, { id, type: "normal", state: "normal", focused: false, incognito: false, ...more,
    tabs: tabs.map((t, i) => ({ id: t, windowId: id, index: i, title: "Tab " + t, url: "https://example.com/p" + t, active: i === 0, incognito: !!more.incognito })) });
}

test("service worker", async (t) => {
  open(1, [10, 11]);
  open(2, [20]);
  open(3, [30], { incognito: true });
  await import("../browser/extension/sw.js");
  port.onMessage.fire({ t: "attached", v: 1 });
  await wait();
  const hello = out.find((m) => m.t === "hello");
  const ask = async (tab, instance = hello.instance) => {
    calls.length = 0;
    port.onMessage.fire({ t: "activate", req: "r", tab, instance });
    await wait(20);
    return out.filter((m) => m.t === "result").at(-1);
  };

  await t.test("introduces itself, then lists ordinary tabs", () => {
    assert.deepEqual(out.slice(0, 2).map((m) => m.t), ["hello", "snapshot"]);
    assert.deepEqual(out[1].tabs.map((x) => x.id), [10, 11, 20]);
  });
  await t.test("activates the tab, then its window", async () => {
    assert.equal((await ask(11)).ok, true);
    assert.deepEqual(calls, [["tab", 11, { active: true }], ["window", 1, { focused: true }]]);
  });
  await t.test("follows a tab that moved to another window", async () => {
    const [moved] = windows.get(1).tabs.splice(1, 1);
    moved.windowId = 2;
    windows.get(2).tabs.push(moved);
    chrome.tabs.onAttached.fire(11, { newWindowId: 2 });
    assert.equal((await ask(11)).win, 2);
    await wait();
  });
  await t.test("restores a minimized window", async () => {
    windows.get(2).state = "minimized";
    await ask(20);
    assert.deepEqual(calls.at(-1), ["window", 2, { focused: true, state: "normal" }]);
  });
  await t.test("refuses closed, incognito and other-run tabs without touching anything", async () => {
    for (const [tab, instance] of [[99], [30], [10, "f".repeat(32)]]) {
      assert.deepEqual([(await ask(tab, instance)).code, calls.length], ["gone", 0]);
    }
  });
  await t.test("says it can close and mute", () => {
    assert.deepEqual(hello.can, ["close", "mute"]);
  });
  await t.test("closes and mutes only the tab named", async () => {
    const order = async (message) => {
      calls.length = 0;
      port.onMessage.fire({ req: "q", instance: hello.instance, ...message });
      await wait(20);
      return out.filter((m) => m.t === "result").at(-1);
    };
    assert.equal((await order({ t: "close", tab: 10 })).ok, true);
    assert.deepEqual(calls, [["remove", 10]]);
    assert.equal((await order({ t: "mute", tab: 20, muted: true })).ok, true);
    assert.deepEqual(calls, [["tab", 20, { muted: true }]]);
    assert.equal((await order({ t: "mute", tab: 20, muted: "yes" })).code, "error");
    for (const [tab, instance] of [[99], [30], [10, "f".repeat(32)]]) {
      assert.deepEqual([(await order({ t: "close", tab, ...(instance ? { instance } : {}) })).code, calls.length], ["gone", 0]);
    }
  });
  await t.test("a burst of events sends one small change", async () => {
    out.length = 0;
    windows.get(1).tabs[0].title = "New title";
    for (let i = 0; i < 40; i++) chrome.tabs.onUpdated.fire(10, { title: "New title" });
    await wait();
    assert.deepEqual(out.map((m) => [m.t, m.up?.map((x) => x.title)]), [["delta", ["New title"]]]);
  });
  await t.test("focus on an incognito window says nothing about it", async () => {
    out.length = 0;
    chrome.windows.onFocusChanged.fire(3);
    await wait(20);
    assert.deepEqual(out, [{ t: "window", id: null }]);
  });
});
