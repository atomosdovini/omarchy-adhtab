# Changelog

## 1.1.1

- The extension is on the Chrome Web Store; the plugin now accepts it as well as the unpacked copy
- README, site and `adhtab install` point to the store

## 1.1.0

- Close a tab from the panel (`Ctrl+W` or the `×` button), mute or unmute it (`Ctrl+M`), and pause or play its video or music (`Ctrl+Space`)
- Buttons show on the tab under the pointer and on the selected one
- Workspace numbers are now an option, off by default
- Extension 1.1.0: closes and mutes the tab the panel names; same permissions as before

## 1.0.3

- Cleanup and broker startup take the lock through the same function; cleanup creates the lock file when it is missing and holds it before looking at the runtime folder

## 1.0.2

- The broker is signalled through a pidfd, so a reused PID can never receive it
- Runtime files are removed while holding the broker lock, and a broker refuses a lock file that was unlinked, so none can start in the middle of cleanup

## 1.0.1

- `adhtab install` and `uninstall` only replace or remove a Chrome registration that ADHTab wrote (`--force` overrides), and keep extension IDs added to it by hand
- The broker is only signalled if the lock's PID is really an ADHTab broker, and its files are kept until it has exited

## 1.0.0

- Bar pill with up to three profile initials and the number of open tabs
- Panel with search, profile filters, collapsible groups and keyboard control
- Exact switching to the open tab and window, checked with Hyprland
- Workspace badges where the window is known for certain
- Setup, status and options inside the panel
