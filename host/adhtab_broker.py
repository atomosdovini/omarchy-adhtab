#!/usr/bin/python3 -EsB
"""ADHTab broker: joins every connected Chrome profile to the bar widget.

One per login session, on a private Unix socket, memory only. It validates
all input, keeps the live tab lists, and confirms that a switch landed.
"""

import asyncio
import fcntl
import itertools
import os
import secrets
import shutil
import signal
import socket
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adhtab_common as common  # noqa: E402
from adhtab_common import ProtocolError  # noqa: E402
from adhtab_windows import SETTLE, Hyprland, WindowMap  # noqa: E402

IDLE_EXIT = 20
MAX_ICONS = 600
MAX_BACKLOG = 8 * 1024 * 1024
CODES = {"gone", "blocked", "error"}
ACTIONS = {"close", "mute"}  # tab actions an extension may offer in its hello


def build():
    """Identifies the code on disk, so a running broker notices an update."""
    here = os.path.dirname(os.path.abspath(__file__))
    found = []
    for name in ("adhtab_broker.py", "adhtab_common.py", "adhtab_windows.py"):
        try:
            stat = os.stat(os.path.join(here, name))
        except OSError:
            return None  # removed, or halfway through being replaced
        found.append((stat.st_ino, stat.st_mtime_ns, stat.st_size))
    return found


def parent_pid(pid):
    try:
        with open("/proc/%d/status" % pid) as status:
            for row in status:
                if row.startswith("PPid:"):
                    return int(row.split()[1])
    except (OSError, ValueError):
        pass
    return None


class Client:
    def __init__(self, writer):
        self.writer = writer

    def send(self, message):
        if self.writer.is_closing():
            return
        if self.writer.transport.get_write_buffer_size() > MAX_BACKLOG:
            self.writer.transport.abort()
            return
        self.writer.write(common.line(message))

    def close(self):
        self.writer.close()


class Session(Client):
    """One connection from one Chrome profile."""

    def __init__(self, writer, pid, order):
        super().__init__(writer)
        self.id = secrets.token_hex(8)
        self.pid = pid
        self.order = order
        self.instance = ""
        self.profile = None
        self.tabs = {}
        self.seq = None
        self.truncated = False
        self.focus = None
        self.focus_at = 0.0
        self.quiet_until = 0.0  # focus reports until then answer our own request
        self.asked = set()
        self.can = frozenset()  # actions this extension version handles

    def windows(self):
        return sorted({tab["win"] for tab in self.tabs.values()})


class Broker:
    def __init__(self, hypr=None):
        self.uis = set()
        self.sessions = {}
        self.icons = {}  # key -> (path, tone)
        self.waiting = {}  # request id -> future
        self.sent = {}  # session id -> last payload
        self.counter = itertools.count(1)
        self.hypr = hypr or Hyprland(self.changed)
        self.map = WindowMap(self.hypr, self.live)
        self.idle_since = time.monotonic()
        self.stop = asyncio.Event()
        self._flush = None
        self._settle = None
        self.icon_dir = os.path.join(common.runtime_dir(), "icons")
        shutil.rmtree(self.icon_dir, ignore_errors=True)
        os.mkdir(self.icon_dir, 0o700)

    def live(self):
        return [s for s in self.sessions.values() if s.profile]

    # --- connections ------------------------------------------------------

    async def accept(self, reader, writer):
        try:
            cred = writer.get_extra_info("socket").getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
            pid, uid, _ = struct.unpack("3i", cred)
            if uid != os.getuid():
                return
            hello = await asyncio.wait_for(self.read(reader), 5)
            if hello is None or hello["t"] != "attach":
                return
            if hello.get("v") != common.PROTOCOL:
                writer.write(common.line({"t": "error", "code": "version", "v": common.PROTOCOL}))
                await writer.drain()
                if isinstance(hello.get("v"), int) and hello["v"] > common.PROTOCOL:
                    self.stop.set()  # ADHTab was updated: make room for the new broker
                return
            self.hypr.start(hello.get("hypr"))
            if hello.get("role") == "ui":
                await self.serve_ui(reader, writer)
            elif hello.get("role") == "browser":
                await self.serve_browser(reader, writer, parent_pid(pid))
        except (ProtocolError, asyncio.TimeoutError, OSError) as error:
            print("dropped a client:", type(error).__name__, error, file=sys.stderr, flush=True)
        finally:
            writer.close()

    async def read(self, reader):
        try:
            raw = await reader.readuntil(b"\n")
        except asyncio.IncompleteReadError:
            return None
        except asyncio.LimitOverrunError:
            raise ProtocolError("line too long")
        return common.parse(raw)

    async def serve_ui(self, reader, writer):
        client = Client(writer)
        client.send({"t": "hello", "v": common.PROTOCOL})
        for payload in self.sent.values():
            client.send(payload)
        client.send({"t": "ready"})
        self.uis.add(client)
        try:
            while (message := await self.read(reader)) is not None:
                if message["t"] == "activate":
                    asyncio.ensure_future(self.activate(client, message))
                elif message["t"] in ACTIONS:
                    asyncio.ensure_future(self.act(client, message))
                elif message["t"] == "options":
                    session = self.sessions.get(message.get("session"))
                    if session:
                        session.send({"t": "options"})
        finally:
            self.uis.discard(client)
            self.idle_since = time.monotonic()

    async def serve_browser(self, reader, writer, pid):
        session = Session(writer, pid, next(self.counter))
        self.sessions[session.id] = session
        try:
            while (message := await self.read(reader)) is not None:
                self.from_browser(session, message)
        finally:
            del self.sessions[session.id]
            self.idle_since = time.monotonic()
            for request, (owner, future) in list(self.waiting.items()):
                if owner is session and not future.done():
                    future.set_result({"ok": False, "code": "offline"})
            self.map.prune()
            self.changed()

    # --- browser -> broker --------------------------------------------------

    def from_browser(self, session, message):
        kind = message["t"]
        if kind == "hello":
            instance = message.get("instance")
            if not isinstance(instance, str) or not common.HEX_ID.match(instance):
                raise ProtocolError("bad instance")
            session.instance = instance
            session.profile = common.clean_profile(message.get("profile"))
            can = message.get("can")
            session.can = frozenset(a for a in can if a in ACTIONS) if isinstance(can, list) and len(can) <= 8 else frozenset()
            session.tabs, session.seq = {}, None
            for other in list(self.sessions.values()):
                # The same browser run reconnected before its old pipe closed.
                # The same profile ID from another run is a copied profile
                # and stays, as a group of its own.
                if other is not session and other.instance == instance \
                        and other.profile and other.profile["id"] == session.profile["id"]:
                    other.close()
                    other.profile = None
            return
        if session.profile is None:
            raise ProtocolError("message before hello")
        if kind == "snapshot":
            session.tabs = {tab["id"]: tab for tab in common.clean_tabs(message.get("tabs"))}
            session.seq = common.clean_int(message.get("seq"))
            session.truncated = message.get("truncated") is True
        elif kind == "delta":
            seq = common.clean_int(message.get("seq"))
            if session.seq is None or seq != session.seq + 1:
                session.seq = None
                session.send({"t": "resync"})
                return
            removed = message.get("del")
            if not isinstance(removed, list) or len(removed) > common.MAX_TABS:
                raise ProtocolError("bad removal list")
            for tab_id in removed:
                session.tabs.pop(common.clean_int(tab_id), None)
            for tab in common.clean_tabs(message.get("up")):
                session.tabs[tab["id"]] = tab
            if len(session.tabs) > common.MAX_TABS:
                raise ProtocolError("too many tabs")
            session.seq = seq
        elif kind == "profile":
            session.profile = common.clean_profile(message.get("profile"))
        elif kind == "window":
            window = message.get("id")
            session.focus = None if window is None else common.clean_int(window)
            now = time.monotonic()
            session.focus_at = now if now > session.quiet_until else 0.0
        elif kind == "icons":
            items = message.get("items")
            if not isinstance(items, list) or len(items) > common.MAX_ICONS_PER_MESSAGE:
                raise ProtocolError("bad icon list")
            for item in items:
                self.store_icon(*common.clean_icon(item))
        elif kind == "result":
            entry = self.waiting.get(message.get("req"))
            if entry and entry[0] is session and not entry[1].done():
                entry[1].set_result(message)
            return
        else:
            return  # a newer extension may say more than this broker knows
        self.ask_icons(session)
        self.map.prune()
        self.changed()

    def store_icon(self, key, png, tone):
        if key in self.icons or common.digest(png) != key:
            return
        if len(self.icons) >= MAX_ICONS:
            used = {t["icon"] for s in self.sessions.values() for t in s.tabs.values()}
            for old in [k for k in self.icons if k not in used]:
                os.unlink(self.icons.pop(old)[0])
                for session in self.sessions.values():
                    session.asked.discard(old)
            if len(self.icons) >= MAX_ICONS:
                return
        path = os.path.join(self.icon_dir, key + ".png")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(png)
        self.icons[key] = (path, tone)

    def ask_icons(self, session):
        wanted = {t["icon"] for t in session.tabs.values() if t["icon"]}
        wanted -= session.asked | self.icons.keys()
        if wanted:
            session.asked |= wanted
            session.send({"t": "need", "icons": sorted(wanted)})

    # --- broker -> widget -----------------------------------------------------

    def changed(self):
        loop = asyncio.get_running_loop()
        if self._flush is None:
            self._flush = loop.call_later(0.03, self.flush)
        if self._settle:
            self._settle.cancel()
        self._settle = loop.call_later(SETTLE, self.settle)

    def settle(self):
        self._settle = None
        before = dict(self.map.observed)
        self.map.settle()
        if self.map.observed != before and self._flush is None:
            self._flush = asyncio.get_running_loop().call_later(0, self.flush)

    def workspace(self, session, window):
        return self.map.workspace(session, window)

    def payload(self, session, twin):
        profile = dict(session.profile)
        key = profile["id"]
        if twin:
            key += "~%d" % (twin + 1)
            profile["name"] += " (%d)" % (twin + 1)
        spaces = {w: self.workspace(session, w) for w in session.windows()}
        tabs = []
        for tab in sorted(session.tabs.values(), key=lambda t: (t["win"], t["i"], t["id"])):
            path, tone = self.icons.get(tab["icon"], ("", "color"))
            row = {k: v for k, v in tab.items() if k != "i"}
            row.update(icon=path, tone=tone, ws=spaces[tab["win"]])
            tabs.append(row)
        return {"t": "session", "id": session.id, "key": key, "order": session.order,
                "profile": profile, "truncated": session.truncated, "can": sorted(session.can), "tabs": tabs}

    def flush(self):
        self._flush = None
        fresh, twins = {}, {}
        for session in sorted(self.live(), key=lambda s: s.order):
            twin = twins.get(session.profile["id"], 0)
            twins[session.profile["id"]] = twin + 1
            if session.seq is None and session.id not in self.sent:
                continue  # said hello but has not listed its tabs yet
            if session.seq is None:
                fresh[session.id] = self.sent[session.id]
                continue
            fresh[session.id] = self.payload(session, twin)
        for session_id in self.sent.keys() - fresh.keys():
            self.broadcast({"t": "gone", "id": session_id})
        for session_id, payload in fresh.items():
            if self.sent.get(session_id) != payload:
                self.broadcast(payload)
        self.sent = fresh

    def broadcast(self, message):
        for ui in list(self.uis):
            ui.send(message)

    # --- switching ------------------------------------------------------------

    async def activate(self, ui, message):
        request = message.get("req")
        code = "error"
        try:
            code = await self.switch(message)
        except (ProtocolError, asyncio.TimeoutError, OSError):
            pass
        ui.send({"t": "result", "req": request if isinstance(request, int) else 0,
                 "ok": code == "", "code": code})

    async def act(self, ui, message):
        """Close or mute one tab, if its extension knows how."""
        request = message.get("req")
        code = "error"
        try:
            code = await self.ask(message)
        except (ProtocolError, asyncio.TimeoutError, OSError):
            pass
        ui.send({"t": "done", "req": request if isinstance(request, int) else 0, "ok": code == "", "code": code})

    async def ask(self, message):
        kind = message["t"]
        session = self.sessions.get(message.get("session"))
        if session is None or session.profile is None:
            return "offline"
        if kind not in session.can:
            return "update"
        tab_id = common.clean_int(message.get("tab"))
        if tab_id not in session.tabs:
            return "gone"
        order = {"t": kind, "req": "%x" % next(self.counter), "instance": session.instance, "tab": tab_id}
        if kind == "mute":
            if not isinstance(message.get("muted"), bool):
                raise ProtocolError("bad mute")
            order["muted"] = message["muted"]
        future = asyncio.get_running_loop().create_future()
        self.waiting[order["req"]] = (session, future)
        try:
            session.send(order)
            result = await asyncio.wait_for(future, 4)
        except asyncio.TimeoutError:
            return "timeout"
        finally:
            del self.waiting[order["req"]]
        if result.get("ok") is True:
            return ""
        code = result.get("code")
        return code if code in CODES else "error"

    async def switch(self, message):
        """Bring one exact tab to the front. Returns "" or why it did not."""
        session = self.sessions.get(message.get("session"))
        if session is None or session.profile is None:
            return "offline"
        tab_id = common.clean_int(message.get("tab"))
        if tab_id not in session.tabs:
            return "gone"
        asked_at = time.monotonic()
        here_before = self.hypr.last
        request = "%x" % next(self.counter)
        future = asyncio.get_running_loop().create_future()
        self.waiting[request] = (session, future)
        session.quiet_until = asked_at + 1.5
        try:
            session.send({"t": "activate", "req": request, "instance": session.instance, "tab": tab_id})
            result = await asyncio.wait_for(future, 4)
        except asyncio.TimeoutError:
            return "timeout"
        finally:
            del self.waiting[request]
        if result.get("ok") is not True:
            code = result.get("code")
            return code if code in CODES | {"offline"} else "error"
        window = common.clean_int(result.get("win"))
        if not self.hypr.online:
            return ""  # nothing to check against; Chrome did all it could
        # The tab is now the active one of its window. Hyprland decides who is
        # in front, so find that window there, raise it and check.
        deadline = time.monotonic() + 0.8
        while True:
            address = self.map.learn(session, window, asked_at)
            if address or time.monotonic() > deadline:
                break
            if result.get("was") is True and here_before and here_before == self.hypr.active \
                    and self.map.unclaimed(session, here_before) and time.monotonic() > asked_at + 0.25:
                return ""  # it was in front all along, so nobody asked for focus
            await asyncio.sleep(0.01)
        if not address:
            return "blocked"
        for _ in range(2):
            if self.hypr.active != address:
                await self.hypr.focus(address)
            if await self.wait_in_front(address, 0.4):
                self.changed()
                return ""
        return "blocked"

    async def wait_in_front(self, address, seconds):
        deadline = time.monotonic() + seconds
        while self.hypr.active != address:
            if time.monotonic() > deadline:
                return False
            await asyncio.sleep(0.01)
        return True

    # --- lifetime -------------------------------------------------------------

    async def run(self):
        path = common.socket_path()
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        old = os.umask(0o177)
        try:
            server = await asyncio.start_unix_server(self.accept, path, limit=common.MAX_LINE)
        finally:
            os.umask(old)
        loop = asyncio.get_running_loop()
        for name in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(name, self.stop.set)
        started_as = seen = build()
        while not self.stop.is_set():
            try:
                await asyncio.wait_for(self.stop.wait(), 5)
            except asyncio.TimeoutError:
                if not self.uis and not self.sessions and time.monotonic() - self.idle_since > IDLE_EXIT:
                    break
                # Updated or removed, and no longer changing: make room. The
                # panel and Chrome reconnect to the new broker by themselves.
                now = build()
                if now != started_as and now == seen:
                    break
                seen = now
        server.close()
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        shutil.rmtree(self.icon_dir, ignore_errors=True)


def take_lock():
    fd = common.take_lock()
    if fd is None:
        return None
    os.ftruncate(fd, 0)
    os.write(fd, b"%d\n" % os.getpid())  # for "adhtab restart" and "uninstall"
    return fd


def main(make=Broker):
    lock = take_lock()
    if lock is None:
        return 0

    async def start():
        await make().run()

    asyncio.run(start())
    return 0


if __name__ == "__main__":
    if "--ensure" in sys.argv[1:]:
        # Used by the bar widget: return once a broker is listening.
        common.ensure_broker().close()
        sys.exit(0)
    sys.exit(main())
