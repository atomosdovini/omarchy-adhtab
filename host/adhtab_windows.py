"""Which Hyprland window is which Chrome window.

Chrome's window IDs mean nothing to Hyprland, and a title proves nothing. A
pair is only recorded when there is proof:

- asked: we had Chrome activate window W, and Hyprland answered with exactly
  one window of that browser process asking for attention or getting focus.
- observed: the user moved to window W. Chrome and Hyprland both reported it
  at the same moment, and nothing else moved right after.
- derived: exactly one Chrome window and one Hyprland window of a browser
  process are left unpaired, so they are each other. Recomputed every time.

Without proof there is no pair, no badge, and no compositor-side focus.

Chrome's own word is never enough. On Wayland it reports a window as focused
as soon as it has asked for focus, whether or not the compositor agreed.
"""

import asyncio
import json
import os
import re
import time

SIGNATURE = re.compile(r"^[\w.-]{1,200}$")
CORRELATED = 0.5  # seconds between the two reports of one focus change
SETTLE = 0.2
RELEVANT = {"openwindow", "closewindow", "movewindowv2", "renameworkspace", "activewindowv2", "urgent"}


class Hyprland:
    """A minimal client for Hyprland's sockets: events in, requests out."""

    def __init__(self, on_change):
        self.on_change = on_change
        self.signature = ""
        self.clients = {}  # address -> {pid, app, ws}
        self.active = ""
        self.active_at = 0.0
        self.last = ""  # the last window that was active, even if none is now
        self.calls = []  # (time, address) of windows that got or asked for focus
        self.online = False
        self._task = None
        self._refresh = None

    def start(self, signature):
        """Follow the session that a client says it lives in."""
        if not isinstance(signature, str) or not SIGNATURE.match(signature) or ".." in signature:
            return
        if signature == self.signature and self._task and not self._task.done():
            return
        if self.online:
            return  # already following a live compositor
        if self._task:
            self._task.cancel()
        self.signature = signature
        self._task = asyncio.ensure_future(self._follow())

    def _path(self, name):
        return os.path.join(os.environ.get("XDG_RUNTIME_DIR", ""), "hypr", self.signature, name)

    async def _follow(self):
        delay = 0.5
        while True:
            try:
                reader, writer = await asyncio.open_unix_connection(self._path(".socket2.sock"))
            except OSError:
                await asyncio.sleep(delay)
                delay = min(delay * 2, 30)
                continue
            delay = 0.5
            self.online = True
            try:
                await self.refresh()
                while True:
                    raw = await reader.readline()
                    if not raw:
                        break
                    self._event(raw.decode("utf-8", "replace").rstrip("\n"))
            except (OSError, ValueError):
                pass
            finally:
                self.online = False
                writer.close()
            self.clients, self.active = {}, ""
            self.on_change()

    def _event(self, text):
        name, _, data = text.partition(">>")
        if name not in RELEVANT:
            return
        if name == "activewindowv2":
            address = data.strip(",").strip()
            address = "0x" + address if address else ""
            if address != self.active:
                self.active = address
                self.active_at = time.monotonic()
                # A closing panel hands focus back to the window that had it.
                # That says nothing about the window we asked for.
                if address and address != self.last:
                    self._note(address)
                    self.last = address
        elif name == "urgent":
            self._note("0x" + data.strip())
        if self._refresh is None or self._refresh.done():
            self._refresh = asyncio.ensure_future(self._refresh_soon())

    def _note(self, address):
        if address:
            self.calls = self.calls[-31:] + [(time.monotonic(), address)]

    def called_since(self, moment, pid):
        """Windows of one process that got or asked for focus since then."""
        return {a for at, a in self.calls
                if at >= moment and self.clients.get(a, {}).get("pid") == pid}

    async def _refresh_soon(self):
        await asyncio.sleep(0.03)
        try:
            await self.refresh()
        except (OSError, ValueError):
            pass

    async def refresh(self):
        clients = json.loads(await self.request("j/clients"))
        active = json.loads(await self.request("j/activewindow") or "{}")
        found = {}
        for client in clients:
            workspace = client.get("workspace") or {}
            name, number = str(workspace.get("name", "")), workspace.get("id", 0)
            # Special and long-named workspaces have no short, true label.
            label = name if 0 < len(name) <= 3 else (str(number) if number > 0 else "")
            found[client["address"]] = {"pid": client.get("pid"), "ws": label,
                                        "app": str(client.get("class", ""))}
        self.clients = found
        address = active.get("address", "") if isinstance(active, dict) else ""
        if address != self.active:
            self.active = address
            self.active_at = time.monotonic()
        self.last = address or self.last
        self.on_change()

    async def request(self, text):
        async def run():
            reader, writer = await asyncio.open_unix_connection(self._path(".socket.sock"))
            try:
                writer.write(text.encode())
                await writer.drain()
                return (await reader.read(-1)).decode("utf-8", "replace")
            finally:
                writer.close()
        return await asyncio.wait_for(run(), 2)

    async def focus(self, address):
        if not re.fullmatch(r"0x[0-9a-f]+", address):
            return
        # Hyprland's Lua dispatchers, then the older syntax.
        for text in ('dispatch hl.dsp.focus({ window = "address:%s" })' % address,
                     "dispatch focuswindow address:%s" % address):
            try:
                if (await self.request(text)).strip() == "ok":
                    return
            except (OSError, asyncio.TimeoutError):
                return


class WindowMap:
    def __init__(self, hypr, sessions):
        self.hypr = hypr
        self.sessions = sessions  # callable -> live sessions
        self.observed = {}  # (session id, window id) -> address

    def _addresses(self, pid):
        # Installed web apps share the browser's process but have their own class.
        return [a for a, c in self.hypr.clients.items()
                if c["pid"] == pid and not c["app"].startswith("chrome-")]

    def unclaimed(self, session, address):
        """A window of this browser that is not known to be another one."""
        return (session.pid is not None and address in self._addresses(session.pid)
                and address not in self.observed.values())

    def prune(self):
        live = {(s.id, w) for s in self.sessions() for w in s.windows()}
        self.observed = {k: a for k, a in self.observed.items()
                         if k in live and a in self.hypr.clients}

    def settle(self):
        """Pair the focused windows if both sides just reported one change."""
        active = self.hypr.active
        client = self.hypr.clients.get(active)
        now = time.monotonic()
        if not client or active not in self._addresses(client["pid"]):
            return
        claims = [s for s in self.sessions() if s.pid == client["pid"] and s.focus is not None]
        if len(claims) != 1:
            return
        session = claims[0]
        if abs(session.focus_at - self.hypr.active_at) > CORRELATED:
            return
        if now - max(session.focus_at, self.hypr.active_at) < SETTLE * 0.9:
            return
        self.pair(session, session.focus, active)

    def pair(self, session, window, address):
        if window not in session.windows():
            return
        self.observed = {k: a for k, a in self.observed.items() if a != address}
        self.observed[(session.id, window)] = address

    def address(self, session, window):
        found = self.observed.get((session.id, window))
        if found in self.hypr.clients:
            return found
        if session.pid is None:
            return ""
        taken = set(self.observed.values())
        spare = [a for a in self._addresses(session.pid) if a not in taken]
        waiting = [(s.id, w) for s in self.sessions() if s.pid == session.pid
                   for w in s.windows() if (s.id, w) not in self.observed]
        return spare[0] if len(spare) == 1 and waiting == [(session.id, window)] else ""

    def workspace(self, session, window):
        client = self.hypr.clients.get(self.address(session, window))
        return client["ws"] if client else ""

    def learn(self, session, window, moment):
        """Pair a window we just asked Chrome to activate. Returns its address."""
        called = self.hypr.called_since(moment, session.pid) & set(self._addresses(session.pid))
        if len(called) == 1:
            self.pair(session, window, called.pop())
        return self.address(session, window)
