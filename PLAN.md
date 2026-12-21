# ADHTab v1 plan

Too many tabs. One shortcut.

## Shape

    Chrome profile A: extension --stdio--> adhtab_host.py --+
    Chrome profile B: extension --stdio--> adhtab_host.py --+-- Unix socket --> adhtab_broker.py --> bar widget
                                                                                       |
                                                                                 Hyprland IPC

- **Extension** (Manifest V3): the only part that knows about tabs. It sends title, hostname, IDs and state, never URLs.
- **Host**: Chrome starts one per profile. It turns Chrome's framing into JSON lines and nothing more.
- **Broker**: one per login, started on demand, gone when nobody uses it. Validates everything, keeps the live state in memory, learns which Chrome window is which Hyprland window, checks that focus really landed.
- **Bar widget** (QML): draws, filters locally, asks for a switch.

## Decisions

- A target is (session, instance, tab ID). The session is new for each connection and the instance is new for each browser start, so a stale row can never hit another tab. Titles, domains and list positions are never used for routing.
- The panel lets go of the keyboard when you press Enter but stays up until the broker has seen the window in front. If it does not arrive, the panel takes the keyboard back and says so.
- A switch counts only with compositor evidence after the request: the window asking for focus (`urgent`) or a *different* window taking it. The focus that Hyprland hands back when the panel closes is not evidence (it once caused a false success).
- The broker leaves when its own files change, so an update never keeps old code running.
- Workspace badges need proof: Chrome and Hyprland reporting the same focus change at the same moment, or a single window left on each side. Otherwise there is no badge.
- Python standard library only. Omarchy already depends on Python.

## Order

1. Vertical slice: two profiles, same page in both, two windows in one, focus across workspaces, in Chrome stable.
2. Broker, host and extension tests.
3. Panel against a synthetic fixture, then against the slice.
4. Visual pass next to the mockups; themes, scaling, bar positions, 200+ tabs.
5. Install, disable and removal in a throwaway home.
