<p align="center"><img src="browser/extension/icons/mark.svg" alt="" width="84"></p>

<h1 align="center">ADHTab</h1>

<p align="center"><b>Too many tabs. One shortcut.</b><br>
Because closing tabs is not an option.</p>

<p align="center"><a href="https://atomosdovini.github.io/omarchy-adhtab/">Website</a> · <a href="#get-started">Get started</a> · <a href="https://atomosdovini.github.io/omarchy-adhtab/privacy.html">Privacy</a></p>

![ADHTab showing twelve tabs in three Chrome profiles, and a search for github](preview.png?v=3)

ADHTab is two pieces: an **Omarchy plugin** (the bar button and panel) and a small **Chrome
extension** in each profile. It lists every open Google Chrome tab from all your profiles in one Omarchy panel. Type a few
letters, press Enter, and you are in that tab: the same one, in its own window, on its own
workspace. Nothing is reopened or reloaded.

<sub>All tabs on this page are invented.</sub>

## Get started

It takes about five minutes. You need Omarchy and the stable Google Chrome.

**1. Add the plugin**

```sh
omarchy plugin add https://github.com/atomosdovini/omarchy-adhtab --enable
```

**2. Let Chrome reach it.** Click ADHTab on the bar, choose **Show me how**, then **Connect Chrome**.
Or in a terminal:

```sh
~/.config/omarchy/plugins/io.github.atomosdovini.adhtab/bin/adhtab install
```

**3. Add the extension to a Chrome profile**

Install it from the Chrome Web Store: [ADHTab on the Chrome Web Store](https://chromewebstore.google.com/detail/adhtab/dppbenddlmmfdmgbpmommhmmpihfccpi), then **Add to Chrome**.

Or load the copy that comes with the plugin: open `chrome://extensions`, turn on **Developer mode**,
click **Copy folder** in ADHTab's panel, choose **Load unpacked**, press `Ctrl+L`, paste, and confirm.

**4. Name the profile.** A page opens by itself. Pick a name, a letter and a colour, and your tabs
are on the bar.

### Add another profile

Repeat steps 3 and 4 in that profile's window. Chrome keeps extensions separate for each profile,
so ADHTab only sees the profiles you add.

### Pick a shortcut

ADHTab never changes your keybindings. `SUPER + B` is free in a stock Omarchy. To use it, add this
line to `~/.config/hypr/bindings.lua`:

```lua
o.bind("SUPER + B", "ADHTab", "omarchy-shell shell toggle io.github.atomosdovini.adhtab")
```

## Use it

1. **Open it:** click ADHTab on the bar, or press your shortcut (see [Pick a shortcut](#pick-a-shortcut)).
2. **Find the tab:** type part of a title, a website or a profile name.
3. **Go there, or act on it:** `Enter` takes you to the tab. Point at a tab, or select it, and its
   buttons appear: pause or play, mute, close.

![A YouTube tab selected, with pause, mute and close buttons](docs/media/actions.png?v=3)

| Key | |
| --- | --- |
| Type | Search titles, websites and profile names together: `work github` |
| `↑` `↓` | Choose a tab (`Ctrl+P` and `Ctrl+N` too) |
| `PageUp` `PageDown` | Move eight tabs |
| `Enter` or click | Switch to it |
| `Ctrl+W` or `×` | Close the tab |
| `Ctrl+M` | Mute or unmute it, when it plays sound |
| `Ctrl+Space` | Pause or play its video or music |
| `Tab` | Reach the filters, group headers and buttons |
| `Esc` | Clear the search, then close |

- The **small dot** marks the tab on show in each Chrome window.
- Point at a tab, or select it, for its buttons: pause or play, mute, close.
- Pause and play use what Chrome already tells your desktop about the media it plays (MPRIS, the
  same as your media keys). The button shows on the tab whose title holds Chrome's media title.
- The gear holds the options: show domains, show the count on the bar, show workspaces, compact rows.
  **Show workspaces** adds each window's Hyprland workspace, once ADHTab knows it for certain.
- Closing and muting need version 1.1 of the extension; with an older one the panel says so.

![A light theme](docs/media/light.png?v=3)

## Privacy

ADHTab has no server, no telemetry and no network listener. Tab lists stay in memory, on a socket
that only your user can open.

What leaves Chrome is the title, the hostname, tab and window numbers, a small icon, and whether the
tab is active, pinned, playing or muted. To show its play button, the panel reads the title of
the media Chrome is playing from your desktop's media players (MPRIS), on this computer. Paths, query strings, history, cookies and page content do
not. If a page has no title, Chrome shows its address instead; ADHTab replaces that with the
hostname. Incognito and guest windows are never included.

| Chrome permission | Why |
| --- | --- |
| `tabs` | Read the title and address of open tabs (the address is cut down to its hostname inside the extension), and close or mute the tab you choose. |
| `favicon` | Take site icons from Chrome's own cache, so nothing is downloaded. |
| `nativeMessaging` | Talk to the ADHTab program on this computer. |
| `storage` | Remember the name, letter and colour you chose. |

Chrome describes `tabs` as "Read your browsing history". ADHTab does not ask for the `history`
permission, and cannot read or change pages.

## If something is wrong

Start with this. It changes nothing:

```sh
~/.config/omarchy/plugins/io.github.atomosdovini.adhtab/bin/adhtab status
```

| You see | Try |
| --- | --- |
| No profiles | Click the ADHTab icon in Chrome. Its page says whether it is connected, and why not. |
| "Chrome link missing" or "points somewhere else" | Choose **Connect Chrome** in the panel, or run `adhtab install`. |
| A profile is missing | Add the extension there. It must be open: closed profiles have no tabs. |
| "Its window did not come to the front" | The tab was selected in its window, but Hyprland did not raise it. Choose **Try again**. |
| The extension is off after a Chrome update | Turn **Developer mode** back on at `chrome://extensions`. |
| Still the old version after an update | Run `omarchy-restart-shell`, then press the reload arrow on ADHTab at `chrome://extensions`. |

ADHTab never guesses. If a tab was just closed or a window cannot be found, it says so and does not
open something else.

## Remove it

Run the first command before the second, because removing the plugin removes the command too:

```sh
~/.config/omarchy/plugins/io.github.atomosdovini.adhtab/bin/adhtab uninstall --purge
omarchy plugin remove io.github.atomosdovini.adhtab
```

Then remove ADHTab at `chrome://extensions` in each profile, and the shortcut if you added one.

ADHTab writes only these files, and the first command deletes them all:

- `~/.config/google-chrome/NativeMessagingHosts/io.github.atomosdovini.adhtab.json`
- `~/.local/state/adhtab/`, your panel options
- `$XDG_RUNTIME_DIR/adhtab/`, the socket and icons, also gone when you log out

## Limits

- Stable Google Chrome only. Chromium, Brave and other browsers are not supported yet.
- Installed web apps and popup windows are not listed.
- The extension is loaded unpacked until it is on the Chrome Web Store.

## For developers

```sh
tests/run.sh                                     # every automated check
ADHTAB_RUNTIME_DIR=$(mktemp -d) dev/demo.py      # the real broker with invented tabs
```

`promo/` holds the sources of the cover and the Chrome Web Store images (`promo/render.sh` redraws
them, `promo/package-extension.sh` builds the store upload). [PLAN.md](PLAN.md) explains the design, [docs/VERIFICATION.md](docs/VERIFICATION.md) what was and was
not tested, and [docs/PUBLISHING.md](docs/PUBLISHING.md) the Chrome Web Store path.

MIT licensed. Not affiliated with Google or Omarchy. Names and icons in the pictures belong to their
owners.
