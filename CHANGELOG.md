# Changelog

## 1.0.1

- `adhtab install` and `uninstall` only replace or remove a Chrome registration that ADHTab wrote (`--force` overrides), and keep extension IDs added to it by hand
- The broker is only signalled if the lock's PID is really an ADHTab broker, and its files are kept until it has exited

## 1.0.0

- Bar pill with up to three profile initials and the number of open tabs
- Panel with search, profile filters, collapsible groups and keyboard control
- Exact switching to the open tab and window, checked with Hyprland
- Workspace badges where the window is known for certain
- Setup, status and options inside the panel
