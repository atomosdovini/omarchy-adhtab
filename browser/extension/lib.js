// Pure helpers, kept apart from chrome.* so they can be tested in Node.

export const PROTOCOL = 1;
export const MAX_TABS = 1500;
export const COLORS = ["blue", "lavender", "mint", "coral", "amber", "pink", "cyan", "slate"];

export function randomId(bytes = 16) {
  return hex(crypto.getRandomValues(new Uint8Array(bytes)));
}

export function hex(bytes) {
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

// The only part of an address that ever leaves the extension.
export function displayHost(url) {
  let parsed;
  try {
    parsed = new URL(url);
  } catch {
    return "";
  }
  if (parsed.protocol === "http:" || parsed.protocol === "https:")
    return parsed.hostname.replace(/^www\./, "").slice(0, 253);
  // chrome://settings -> "chrome", file:///home/... -> "file"
  return parsed.protocol.replace(/:$/, "").replace(/[^\w.-]/g, "").slice(0, 40);
}

// Chrome shows a page's address as its title until the page sets one. That
// would leak a path or a query string, so such a title becomes the hostname.
export function displayTitle(title, url) {
  const text = String(title ?? "").trim();
  const host = displayHost(url);
  if (!text) return host || "Untitled";
  let parsed;
  try {
    parsed = new URL(url);
  } catch {
    return text.slice(0, 300);
  }
  const strip = (s) => s.replace(/^[a-z][a-z0-9+.-]*:(\/\/)?/i, "").replace(/^www\./i, "").replace(/\/$/, "").toLowerCase();
  const decode = (s) => {
    try {
      return decodeURI(s);
    } catch {
      return s;
    }
  };
  const full = strip(parsed.href);
  const shown = strip(text).replace(/(…|\.\.\.)$/, "");
  const rest = parsed.pathname.length > 1 || parsed.search || parsed.hash;
  const looksLikeAddress = [full, strip(decode(parsed.href))].some(
    (address) => address === shown || (shown.length > 3 && /[/?#]/.test(shown) && address.startsWith(shown)));
  if (looksLikeAddress && rest) return host || "Untitled";
  // Any other bare address: a redirect still showing the previous one.
  if (/^[a-z][a-z0-9+.-]*:\/\/\S+$/i.test(text)) return displayHost(text) || host || "Untitled";
  return text.slice(0, 300);
}

export function toRow(tab, icon = "") {
  const url = tab.url || tab.pendingUrl || "";
  return {
    id: tab.id,
    win: tab.windowId,
    i: tab.index,
    title: displayTitle(tab.title, url),
    host: displayHost(url),
    active: !!tab.active,
    pinned: !!tab.pinned,
    audible: !!tab.audible,
    muted: !!tab.mutedInfo?.muted,
    icon,
  };
}

// Normal windows only, never incognito, bounded.
export function listTabs(windows) {
  const tabs = [];
  for (const win of windows) {
    if (win.type !== "normal" || win.incognito) continue;
    for (const tab of win.tabs ?? []) {
      if (!tab.incognito && Number.isInteger(tab.id) && tab.id >= 0) tabs.push(tab);
    }
  }
  return { tabs: tabs.slice(0, MAX_TABS), truncated: tabs.length > MAX_TABS };
}

// What changed between two lists of rows, both Maps of id -> JSON text.
export function diff(before, after) {
  const up = [];
  const del = [];
  for (const [id, text] of after) if (before.get(id) !== text) up.push(JSON.parse(text));
  for (const id of before.keys()) if (!after.has(id)) del.push(id);
  return { up, del };
}

// "dark" or "light" when an icon is one flat, colourless shade that would
// vanish on a panel of the same shade; "color" for everything else.
export function toneOf(pixels) {
  let weight = 0;
  let sum = 0;
  let chroma = 0;
  let low = 255;
  let high = 0;
  for (let i = 0; i < pixels.length; i += 4) {
    const alpha = pixels[i + 3] / 255;
    if (alpha < 0.5) continue;
    const [r, g, b] = [pixels[i], pixels[i + 1], pixels[i + 2]];
    const luma = 0.2126 * r + 0.7152 * g + 0.0722 * b;
    weight += alpha;
    sum += luma * alpha;
    chroma += (Math.max(r, g, b) - Math.min(r, g, b)) * alpha;
    low = Math.min(low, luma);
    high = Math.max(high, luma);
  }
  if (!weight || weight > (pixels.length / 4) * 0.97) return "color";
  if (chroma / weight > 24 || high - low > 90) return "color";
  const luma = sum / weight;
  return luma < 80 ? "dark" : luma > 190 ? "light" : "color";
}

export function cleanProfile(stored, id, created) {
  const name = String(stored?.name ?? "").trim().slice(0, 40);
  const initial = [...String(stored?.initial ?? "").trim()][0] ?? "";
  return {
    id,
    name,
    initial: initial.toUpperCase(),
    color: COLORS.includes(stored?.color) ? stored.color : COLORS[parseInt(id.slice(0, 4), 16) % COLORS.length],
    created,
  };
}
