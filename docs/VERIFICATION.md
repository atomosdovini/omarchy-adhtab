# What was tested

On 21 December 2026, with Omarchy 4.6.1, Hyprland 0.56.2, Quickshell 0.3.2 and Google Chrome 159
stable on Wayland.

**Real Chrome** means Chrome with two disposable profiles, the extension loaded through Chrome's own
Load unpacked button, and a second, complete Omarchy shell inside a nested Hyprland. Local test pages
only, and nobody's real profile. **Fixture** means invented data or a mock.

| | How |
| --- | --- |
| Load unpacked, pinned ID, host starts, profile naming | Real Chrome |
| Switching by keyboard: across workspaces, windows, profiles, tabs with the same title and address, and as the first switch after Chrome starts | Real Chrome |
| Switching by mouse | Real Chrome, once |
| The page is not reloaded by a switch | Real Chrome |
| An incognito window is not listed | Real Chrome |
| The broker is killed with the panel open, and the list returns | Real Chrome |
| The selected tab's window closes: nothing gets selected, and Enter does nothing | Real Chrome |
| Workspace badges, including staying empty while unknown | Real Chrome |
| Search, chips, collapsing, settings, focus order, empty and error states | Omarchy shell with fixture |
| 252 tabs, long, right-to-left and hostile titles | Omarchy shell with fixture |
| Tokyo Night, Catppuccin Latte, Gruvbox and White; square corners; top, bottom and left bars; 125%, 160% and 300% scale; a 640 × 360 screen | Omarchy shell with fixture |
| Plugin disable and enable | Omarchy shell with fixture |
| Tab moves between windows, minimized windows, tab IDs from an earlier run, malformed and oversized messages, one profile answering for another, 1500 tabs | Fixture |
| Install twice, uninstall, broker replacement after an update | Throwaway home folder |

## Not verified

- Everyday use with real profiles, extensions and hundreds of real tabs
- Moving a tab between windows in real Chrome
- More than one monitor, and a bar on the right
- Guest windows in real Chrome
- X11 or XWayland Chrome, and other versions of Chrome, Hyprland or Omarchy
- `omarchy plugin add`, `update` and `remove` from the public repository, which does not exist yet
- Third-party bars such as Archipelago
- Screen readers. Controls have accessible names, but nobody has listened to them.
- The Chrome Web Store version
