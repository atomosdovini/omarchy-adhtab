import { COLORS } from "./lib.js";

const $ = (id) => document.getElementById(id);
let profile = null;

for (const color of COLORS) {
  const input = document.createElement("input");
  input.type = "radio";
  input.name = "color";
  input.value = color;
  input.title = input.ariaLabel = color[0].toUpperCase() + color.slice(1);
  input.style.background = `var(--${color})`;
  $("colors").append(input);
}

function current() {
  return {
    name: $("name").value.trim(),
    initial: $("initial").value.trim(),
    color: document.querySelector("#colors input:checked")?.value ?? profile.color,
  };
}

function paint() {
  const label = current();
  const name = label.name || `Profile ${profile.id.slice(0, 4).toUpperCase()}`;
  $("shown").textContent = name;
  $("badge").textContent = ([...(label.initial || label.name || "P")][0] ?? "P").toUpperCase();
  $("badge").style.background = `var(--${label.color})`;
  $("initial").placeholder = ([...(label.name || "P")][0] ?? "P").toUpperCase();
}

let timer = 0;
$("form").addEventListener("input", () => {
  paint();
  clearTimeout(timer);
  timer = setTimeout(() => chrome.storage.local.set({ label: current() }), 250);
});
$("form").addEventListener("submit", (event) => event.preventDefault());

async function status() {
  const state = await chrome.runtime.sendMessage({ t: "status" });
  if (!state) return;
  if (!profile) {
    profile = state.profile;
    $("name").value = profile.name;
    $("initial").value = profile.initial;
    document.querySelector(`#colors input[value=${profile.color}]`).checked = true;
    paint();
    if (!profile.name) $("name").focus();
  }
  $("status").classList.toggle("on", state.attached);
  $("status").querySelector("b").textContent = state.attached ? "Connected to your desktop" : "Not connected to your desktop yet";
  $("fix").hidden = state.attached || !state.error;
}

status();
setInterval(() => document.visibilityState === "visible" && status(), 2000);
