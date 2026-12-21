import { PROTOCOL, cleanProfile, diff, hex, listTabs, randomId, toRow, toneOf } from "./lib.js";

const HOST = "io.github.atomosdovini.adhtab";
const ICON_SIDE = 32;

let port = null;
let attached = false;
let retry = 0;
let retryTimer = 0;
let hostError = "";

// --- identity ---------------------------------------------------------------

// The profile ID is random, made once per installation and kept in
// storage.local, so it never syncs and says nothing about the person.
async function readProfile() {
  let { id, created, label } = await chrome.storage.local.get(["id", "created", "label"]);
  if (!id) {
    id = randomId();
    created = Date.now();
    await chrome.storage.local.set({ id, created });
  }
  return cleanProfile(label, id, created);
}

// The instance ID lasts one browser run. Tab IDs are only unique within a run,
// so a request made for another run is refused.
async function readInstance() {
  let { instance } = await chrome.storage.session.get("instance");
  if (!instance) {
    instance = randomId();
    await chrome.storage.session.set({ instance });
  }
  return instance;
}

// Two listeners can wake the worker at once; both must see the same IDs.
let identity = null;
function whoAmI() {
  identity ??= Promise.all([readProfile(), readInstance()]).then(([profile, instance]) => ({ profile, instance }));
  return identity;
}

// --- connection ---------------------------------------------------------------

function connect() {
  if (port) return;
  clearTimeout(retryTimer);
  const mine = chrome.runtime.connectNative(HOST);
  port = mine;
  mine.onMessage.addListener((message) => {
    if (port === mine) receive(message).catch((error) => console.warn("ADHTab:", error));
  });
  mine.onDisconnect.addListener(() => {
    hostError = chrome.runtime.lastError?.message ?? "The ADHTab host stopped.";
    if (port !== mine) return;
    port = null;
    attached = false;
    // Back off. If this worker is put to sleep first, the next tab event wakes
    // it and connects again, so nothing has to poll.
    retryTimer = setTimeout(connect, Math.min(1000 * 2 ** retry++, 25000));
  });
}

function send(message) {
  if (port && attached) port.postMessage(message);
}

async function receive(message) {
  switch (message?.t) {
    case "attached":
      attached = false;
      retry = 0;
      hostError = "";
      await introduce();
      break;
    case "detached":
      attached = false;
      break;
    case "resync":
      sent = null;
      schedule();
      break;
    case "need":
      if (Array.isArray(message.icons)) sendIcons(message.icons);
      break;
    case "activate":
      send({ t: "result", req: message.req, ...(await activate(message)) });
      break;
    case "close":
    case "mute":
      send({ t: "result", req: message.req, ...(await act(message)) });
      break;
    case "options":
      await openOptions();
      break;
  }
}

async function introduce() {
  const { profile, instance } = await whoAmI();
  attached = true;
  sent = null;
  send({ t: "hello", v: PROTOCOL, instance, profile, can: ["close", "mute"] });
  schedule();
}

// --- tab state ------------------------------------------------------------------

let sent = null; // id -> JSON text, as the broker knows it
let seq = 0;
let scheduled = 0;
let firstAsked = 0;
let running = false;
let again = false;

// Every event leads here. Events only say "look again": the state sent is
// always read fresh from Chrome, so a missed or doubled event cannot skew it.
function schedule() {
  connect();
  if (!attached) return;
  const now = Date.now();
  if (!scheduled) firstAsked = now;
  clearTimeout(scheduled);
  scheduled = setTimeout(() => {
    scheduled = 0;
    report();
  }, now - firstAsked > 300 ? 0 : 60);
}

async function report() {
  if (running) {
    again = true;
    return;
  }
  running = true;
  try {
    const { tabs, truncated } = listTabs(await chrome.windows.getAll({ populate: true, windowTypes: ["normal"] }));
    const rows = new Map();
    for (const tab of tabs) rows.set(tab.id, JSON.stringify(toRow(tab, iconFor(tab))));
    if (!attached) return;
    if (sent === null) {
      seq++;
      send({ t: "snapshot", seq, truncated, tabs: Array.from(rows.values(), (text) => JSON.parse(text)) });
      await reportFocus();
    } else {
      const { up, del } = diff(sent, rows);
      if (up.length || del.length) {
        seq++;
        send({ t: "delta", seq, up, del });
      }
    }
    sent = rows;
  } finally {
    running = false;
    if (again) {
      again = false;
      schedule();
    }
  }
}

// --- focus --------------------------------------------------------------------

async function isOrdinary(windowId) {
  try {
    const win = await chrome.windows.get(windowId);
    return win.type === "normal" && !win.incognito;
  } catch {
    return false;
  }
}

async function reportFocus() {
  const win = await chrome.windows.getLastFocused({ windowTypes: ["normal"] }).catch(() => null);
  send({ t: "window", id: win?.focused && !win.incognito ? win.id : null });
}

// Bring one exact, still existing tab to the front. Never opens anything.
async function activate({ instance, tab: tabId }) {
  const me = await whoAmI();
  if (instance !== me.instance) return { ok: false, code: "gone" };
  let tab;
  try {
    tab = await chrome.tabs.get(tabId);
  } catch {
    schedule();
    return { ok: false, code: "gone" };
  }
  if (tab.incognito || !(await isOrdinary(tab.windowId))) return { ok: false, code: "gone" };
  try {
    if (!tab.active) tab = await chrome.tabs.update(tabId, { active: true });
    // Resolved after activating: the tab may have moved to another window.
    const windowId = (await chrome.tabs.get(tabId)).windowId;
    const { state, focused } = await chrome.windows.get(windowId);
    await chrome.windows.update(windowId, state === "minimized" ? { focused: true, state: "normal" } : { focused: true });
    // Whether it really came to the front is for the compositor to say. On
    // Wayland, Chrome believes so as soon as it has asked.
    return { ok: true, win: windowId, was: focused };
  } catch (error) {
    const exists = await chrome.tabs.get(tabId).then(() => true, () => false);
    return { ok: false, code: exists ? "error" : "gone" };
  }
}

// Close a tab, or mute or unmute it. Only the tab named, only in this profile.
async function act({ t, instance, tab: tabId, muted }) {
  const me = await whoAmI();
  if (instance !== me.instance) return { ok: false, code: "gone" };
  let tab;
  try {
    tab = await chrome.tabs.get(tabId);
  } catch {
    schedule();
    return { ok: false, code: "gone" };
  }
  if (tab.incognito || !(await isOrdinary(tab.windowId))) return { ok: false, code: "gone" };
  try {
    if (t === "close") await chrome.tabs.remove(tabId);
    else if (t === "mute" && typeof muted === "boolean") await chrome.tabs.update(tabId, { muted });
    else return { ok: false, code: "error" };
    return { ok: true };
  } catch {
    const exists = await chrome.tabs.get(tabId).then(() => true, () => false);
    return { ok: false, code: exists ? "error" : "gone" };
  }
}

async function openOptions() {
  await chrome.runtime.openOptionsPage();
  const win = await chrome.windows.getLastFocused({ windowTypes: ["normal"] }).catch(() => null);
  if (win) await chrome.windows.update(win.id, { focused: true });
}

// --- icons ---------------------------------------------------------------------

// Icons come from Chrome's own favicon cache, so nothing is fetched from the
// network. They are redrawn at 32px, which also drops any metadata.
const iconKeys = new Map(); // favIconUrl -> key, "" while loading or if none
const iconData = new Map(); // key -> { png, tone }
let blankIcon = null;

function iconFor(tab) {
  const source = tab.favIconUrl;
  if (!source || !tab.url) return "";
  const known = iconKeys.get(source);
  if (known !== undefined) return known;
  if (iconKeys.size > 800) {
    iconKeys.clear();
    iconData.clear();
  }
  iconKeys.set(source, "");
  loadIcon(tab.url).then((icon) => {
    if (!icon) return;
    iconKeys.set(source, icon.key);
    iconData.set(icon.key, icon);
    schedule();
  }, () => iconKeys.delete(source));
  return "";
}

async function cachedIcon(pageUrl) {
  const url = new URL(chrome.runtime.getURL("/_favicon/"));
  url.searchParams.set("pageUrl", pageUrl);
  url.searchParams.set("size", String(ICON_SIDE));
  const response = await fetch(url);
  if (!response.ok) return null;
  const bitmap = await createImageBitmap(await response.blob());
  const canvas = new OffscreenCanvas(ICON_SIDE, ICON_SIDE);
  const context = canvas.getContext("2d", { willReadFrequently: true });
  context.imageSmoothingQuality = "high";
  context.drawImage(bitmap, 0, 0, ICON_SIDE, ICON_SIDE);
  bitmap.close();
  const tone = toneOf(context.getImageData(0, 0, ICON_SIDE, ICON_SIDE).data);
  const bytes = new Uint8Array(await (await canvas.convertToBlob({ type: "image/png" })).arrayBuffer());
  const key = hex(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))).slice(0, 32);
  return { key, png: btoa(String.fromCharCode(...bytes)), tone };
}

async function loadIcon(pageUrl) {
  // Chrome answers with a generic globe for pages it has no icon for.
  blankIcon ??= cachedIcon("https://adhtab.invalid/").then((icon) => icon?.key ?? "", () => "");
  const icon = await cachedIcon(pageUrl);
  return icon && icon.key !== (await blankIcon) ? icon : null;
}

function sendIcons(keys) {
  const items = [];
  for (const key of keys.slice(0, 1500)) {
    const icon = iconData.get(key);
    if (icon) items.push(icon);
  }
  while (items.length) send({ t: "icons", items: items.splice(0, 32) });
}

// --- events --------------------------------------------------------------------

for (const event of ["onCreated", "onRemoved", "onMoved", "onAttached", "onDetached", "onReplaced", "onActivated"])
  chrome.tabs[event].addListener(schedule);

chrome.tabs.onUpdated.addListener((_id, change) => {
  if (["title", "url", "favIconUrl", "audible", "mutedInfo", "pinned", "status"].some((key) => key in change)) schedule();
});
chrome.windows.onCreated.addListener(schedule);
chrome.windows.onRemoved.addListener(schedule);
chrome.windows.onFocusChanged.addListener(async (windowId) => {
  connect();
  const id = windowId !== chrome.windows.WINDOW_ID_NONE && (await isOrdinary(windowId)) ? windowId : null;
  send({ t: "window", id });
});

chrome.storage.local.onChanged.addListener(async (changes) => {
  if (!changes.label) return;
  identity = null;
  send({ t: "profile", profile: (await whoAmI()).profile });
});

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (sender.id !== chrome.runtime.id || message?.t !== "status") return;
  if (!port) {
    retry = 0;
    connect();
  }
  whoAmI().then(({ profile }) => reply({ attached, error: attached ? "" : hostError, profile }));
  return true;
});

chrome.action.onClicked.addListener(() => chrome.runtime.openOptionsPage());
chrome.runtime.onStartup.addListener(connect);
chrome.runtime.onInstalled.addListener(({ reason }) => {
  connect();
  if (reason === "install") chrome.runtime.openOptionsPage();
});

connect();
