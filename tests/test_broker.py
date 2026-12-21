"""The broker over its real socket, with invented profiles and a fake Hyprland.

These are fixture tests. They say nothing about real Chrome; see
docs/VERIFICATION.md for what was checked against it.
"""

import asyncio
import base64
import json
import logging
import os
import struct
import sys
import tempfile
import unittest
import zlib

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "host"))
import adhtab_broker as broker  # noqa: E402
import adhtab_common as common  # noqa: E402

logging.getLogger("asyncio").setLevel(logging.CRITICAL)

SIGNATURE = "test_1_1"
CHROME = os.getppid()  # the broker takes the parent of whoever connects


def png(side=8, extra=b""):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    head = chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 6, 0, 0, 0))
    return b"\x89PNG\r\n\x1a\n" + head + chunk(b"IDAT", zlib.compress(b"\0" * (side * 4 + 1) * side)) + extra + chunk(b"IEND", b"")


def tab(number, win=1, title="Tab", host="example.com", **more):
    return {"id": number, "win": win, "i": number, "title": title, "host": host, **more}


class FakeHyprland:
    """Hyprland's two sockets, with windows that ask for focus or take it."""

    def __init__(self, windows):
        self.windows = windows  # address -> workspace
        self.active = ""
        self.writers = []
        self.focused = []
        self.refuse = False

    async def start(self, base):
        path = os.path.join(base, "hypr", SIGNATURE)
        os.makedirs(path)
        self.servers = [await asyncio.start_unix_server(self.requests, os.path.join(path, ".socket.sock")),
                        await asyncio.start_unix_server(self.events, os.path.join(path, ".socket2.sock"))]

    async def events(self, reader, writer):
        self.writers.append(writer)
        await reader.read()

    async def requests(self, reader, writer):
        text = (await reader.read(4096)).decode()
        if text == "j/clients":
            reply = json.dumps([{"address": a, "pid": CHROME, "class": "google-chrome",
                                 "workspace": {"id": int(ws), "name": ws}} for a, ws in self.windows.items()])
        elif text == "j/activewindow":
            reply = json.dumps({"address": self.active} if self.active else {})
        elif "address:" not in text:
            reply = ""
        else:
            address = text.split("address:")[1].split('"')[0]
            self.focused.append(address)
            if not self.refuse:
                self.activate(address)
            reply = "ok"
        writer.write(reply.encode())
        writer.close()

    def emit(self, text):
        for writer in self.writers:
            writer.write(text.encode() + b"\n")

    def activate(self, address):
        self.active = address
        self.emit("activewindowv2>>" + address[2:])

    def urgent(self, address):
        self.emit("urgent>>" + address[2:])


class Peer:
    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer

    def send(self, message):
        self.writer.write(common.line(message))

    async def read(self, kind, timeout=2):
        async def wait():
            while True:
                raw = await self.reader.readline()
                if not raw:
                    raise EOFError
                message = json.loads(raw)
                if message["t"] == kind:
                    return message
        return await asyncio.wait_for(wait(), timeout)

    async def closed(self):
        try:
            await self.read("nothing")
        except EOFError:
            return True


class BrokerTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        os.environ["XDG_RUNTIME_DIR"] = self.dir.name
        os.environ["ADHTAB_RUNTIME_DIR"] = os.path.join(self.dir.name, "adhtab")
        self.hypr = FakeHyprland({"0xa1": "1", "0xa2": "2", "0xa3": "3"})
        await self.hypr.start(self.dir.name)
        self.broker = broker.Broker()
        self.task = asyncio.ensure_future(self.broker.run())
        while not os.path.exists(common.socket_path()):
            await asyncio.sleep(0.005)
        self.peers = []

    async def asyncTearDown(self):
        for peer in self.peers:
            peer.writer.close()
        self.broker.stop.set()
        await self.task
        if self.broker.hypr._task:
            self.broker.hypr._task.cancel()

    async def attach(self, role):
        peer = Peer(*await asyncio.open_unix_connection(common.socket_path(), limit=common.MAX_LINE))
        self.peers.append(peer)
        peer.send({"t": "attach", "v": 1, "role": role, "hypr": SIGNATURE})
        return peer

    async def profile(self, letter, name, tabs, created=1, instance=None):
        peer = await self.attach("browser")
        peer.send({"t": "hello", "v": 1, "instance": (instance or letter) * 32,
                   "profile": {"id": letter * 32, "name": name, "initial": "", "color": "blue", "created": created}})
        peer.send({"t": "snapshot", "seq": 1, "tabs": tabs})
        return peer

    async def ui(self, sessions):
        peer = await self.attach("ui")
        found = {}
        while len(found) < sessions:
            message = await peer.read("session")
            if message["tabs"]:
                found[message["profile"]["name"]] = message
        return peer, found

    async def answer(self, chrome, win, was=False, **more):
        request = await chrome.read("activate")
        chrome.send({"t": "result", "req": request["req"], "ok": True, "win": win, "was": was, **more})
        return request

    # --- state ---------------------------------------------------------------

    async def test_profiles_stay_apart(self):
        # Two profiles may use the same tab ID, title and site.
        await self.profile("a", "Work", [tab(7, title="Inbox")])
        await self.profile("b", "Personal", [tab(7, title="Inbox")])
        _, found = await self.ui(2)
        self.assertNotEqual(found["Work"]["id"], found["Personal"]["id"])
        self.assertEqual([t["id"] for t in found["Work"]["tabs"]], [7])

    async def test_copied_profile_is_a_group_of_its_own(self):
        await self.profile("a", "Work", [tab(1)], instance="c")
        await self.profile("a", "Work", [tab(1)], instance="d")
        _, found = await self.ui(2)
        self.assertEqual(sorted(found), ["Work", "Work (2)"])
        self.assertEqual(len({s["key"] for s in found.values()}), 2)

    async def test_reconnecting_browser_replaces_its_old_connection(self):
        old = await self.profile("a", "Work", [tab(1)])
        ui, found = await self.ui(1)
        await self.profile("a", "Work", [tab(1), tab(2)])
        self.assertTrue(await old.closed())
        self.assertEqual((await ui.read("gone"))["id"], found["Work"]["id"])

    async def test_deltas_moves_and_closes(self):
        chrome = await self.profile("a", "Work", [tab(1), tab(2), tab(3)])
        ui, _ = await self.ui(1)
        chrome.send({"t": "delta", "seq": 2, "up": [{**tab(1, win=5), "i": 0}], "del": [2]})
        while True:
            tabs = (await ui.read("session"))["tabs"]
            if len(tabs) == 2:
                break
        self.assertEqual([(t["id"], t["win"]) for t in tabs], [(3, 1), (1, 5)])

    async def test_a_gap_asks_for_everything_and_keeps_showing_the_last_list(self):
        chrome = await self.profile("a", "Work", [tab(1)])
        ui, _ = await self.ui(1)
        chrome.send({"t": "delta", "seq": 9, "up": [], "del": [1]})
        await chrome.read("resync")
        with self.assertRaises(asyncio.TimeoutError):
            await ui.read("gone", 0.2)
        chrome.send({"t": "snapshot", "seq": 10, "tabs": [tab(4)]})
        self.assertEqual((await ui.read("session"))["tabs"][0]["id"], 4)

    async def test_leaving_profile_disappears(self):
        chrome = await self.profile("a", "Work", [tab(1)])
        ui, found = await self.ui(1)
        chrome.writer.close()
        self.assertEqual((await ui.read("gone"))["id"], found["Work"]["id"])

    async def test_many_tabs(self):
        await self.profile("a", "Work", [tab(n, title="Tab %d" % n) for n in range(1500)])
        _, found = await self.ui(1)
        self.assertEqual(len(found["Work"]["tabs"]), 1500)

    async def test_icons_are_checked_and_stored_once(self):
        good = png()
        key = common.digest(good)
        chrome = await self.profile("a", "Work", [tab(1, icon=key)])
        ui, _ = await self.ui(1)
        self.assertEqual((await chrome.read("need"))["icons"], [key])
        chrome.send({"t": "icons", "items": [{"key": "f" * 32, "png": base64.b64encode(good).decode()}]})
        chrome.send({"t": "icons", "items": [{"key": key, "png": base64.b64encode(good).decode(), "tone": "dark"}]})
        row = (await ui.read("session"))["tabs"][0]
        self.assertEqual((row["tone"], open(row["icon"], "rb").read()), ("dark", good))
        self.assertEqual(os.listdir(self.broker.icon_dir), [key + ".png"])

    # --- bad input -----------------------------------------------------------

    async def test_malformed_messages_drop_only_the_sender(self):
        await self.profile("a", "Work", [tab(1)])
        good = {"t": "snapshot", "seq": 1}
        for raw in (b"garbage\n", b"[1]\n", b'{"t":5}\n', b"[" * 5000 + b"\n",
                    common.line({**good, "tabs": "no"}), common.line({**good, "tabs": [{"id": "1"}]}),
                    common.line({**good, "tabs": [tab(-1)]}), common.line({**good, "tabs": [tab(True)]}),
                    common.line({**good, "tabs": [tab(n) for n in range(1501)]}),
                    common.line({"t": "icons", "items": [{"key": "../../x", "png": ""}]}),
                    common.line({"t": "icons", "items": [{"key": "a" * 32, "png": "PHN2Zz4="}]}),
                    common.line({"t": "delta", "seq": 2, "del": "1", "up": []})):
            chrome = await self.profile("b", "Bad", [])
            chrome.writer.write(raw)
            self.assertTrue(await chrome.closed(), raw[:60])
        silent = await self.attach("browser")
        silent.send({"t": "snapshot", "seq": 1, "tabs": []})
        self.assertTrue(await silent.closed(), "a list before hello")
        _, found = await self.ui(1)
        self.assertEqual(list(found), ["Work"])

    async def test_other_protocol_version_is_told(self):
        peer = Peer(*await asyncio.open_unix_connection(common.socket_path()))
        self.peers.append(peer)
        peer.send({"t": "attach", "v": 0, "role": "ui"})
        self.assertEqual((await peer.read("error"))["code"], "version")

    # --- switching -----------------------------------------------------------

    async def press(self, ui, session, number, request=1):
        ui.send({"t": "activate", "req": request, "session": session["id"], "tab": number})
        return await ui.read("result", 6)

    async def test_switch_follows_the_window_that_asked_for_focus(self):
        chrome = await self.profile("a", "Work", [tab(1, win=1), tab(2, win=2)])
        ui, found = await self.ui(1)
        await asyncio.sleep(0.1)

        async def browser():
            request = await self.answer(chrome, 2)
            self.assertEqual((request["tab"], request["instance"]), (2, "a" * 32))
            self.hypr.urgent("0xa2")
        result, _ = await asyncio.gather(self.press(ui, found["Work"], 2), browser())
        self.assertEqual((result["ok"], self.hypr.active), (True, "0xa2"))
        while (tabs := (await ui.read("session"))["tabs"])[1]["ws"] != "2":
            pass
        self.assertEqual(tabs[0]["ws"], "", "the other window is still unknown")

    async def test_focus_handed_back_by_the_panel_is_not_an_answer(self):
        # The panel closes, Hyprland refocuses the window that had it, and only
        # then does the right window ask. Regression: this picked the old one.
        self.hypr.active = "0xa1"
        chrome = await self.profile("a", "Work", [tab(1, win=1), tab(2, win=2)])
        ui, found = await self.ui(1)
        await asyncio.sleep(0.1)
        self.hypr.active = ""
        self.hypr.emit("activewindowv2>>")
        await asyncio.sleep(0.05)

        async def browser():
            self.hypr.activate("0xa1")
            await self.answer(chrome, 2)
            await asyncio.sleep(0.05)
            self.hypr.urgent("0xa2")
        result, _ = await asyncio.gather(self.press(ui, found["Work"], 2), browser())
        self.assertEqual((result["ok"], self.hypr.active), (True, "0xa2"))

    async def test_no_evidence_means_no_success_and_no_guess(self):
        chrome = await self.profile("a", "Work", [tab(1, win=1), tab(2, win=2)])
        ui, found = await self.ui(1)
        await asyncio.sleep(0.1)
        result, _ = await asyncio.gather(self.press(ui, found["Work"], 2), self.answer(chrome, 2))
        self.assertEqual((result["ok"], result["code"], self.hypr.focused), (False, "blocked", []))

    async def test_refused_focus_is_reported(self):
        self.hypr.refuse = True
        chrome = await self.profile("a", "Work", [tab(1)])
        ui, found = await self.ui(1)
        await asyncio.sleep(0.1)

        async def browser():
            await self.answer(chrome, 1)
            self.hypr.urgent("0xa3")
        result, _ = await asyncio.gather(self.press(ui, found["Work"], 1), browser())
        self.assertEqual((result["ok"], result["code"]), (False, "blocked"))

    async def test_stale_tabs_and_profiles(self):
        chrome = await self.profile("a", "Work", [tab(1)])
        ui, found = await self.ui(1)
        self.assertEqual((await self.press(ui, found["Work"], 99))["code"], "gone")
        self.assertEqual((await self.press(ui, {"id": "nobody"}, 1))["code"], "offline")

        async def browser():
            request = await chrome.read("activate")
            chrome.send({"t": "result", "req": request["req"], "ok": False, "code": "gone"})
        result, _ = await asyncio.gather(self.press(ui, found["Work"], 1), browser())
        self.assertEqual(result["code"], "gone")
        self.assertEqual(self.hypr.focused, [])

    async def test_browser_leaving_midway(self):
        chrome = await self.profile("a", "Work", [tab(1)])
        ui, found = await self.ui(1)

        async def browser():
            await chrome.read("activate")
            chrome.writer.close()
        result, _ = await asyncio.gather(self.press(ui, found["Work"], 1), browser())
        self.assertEqual(result["code"], "offline")

    async def test_one_profile_cannot_answer_for_another(self):
        chrome = await self.profile("a", "Work", [tab(1)])
        other = await self.profile("b", "Other", [tab(1)])
        ui, found = await self.ui(2)

        async def browser():
            request = await chrome.read("activate")
            other.send({"t": "result", "req": request["req"], "ok": False, "code": "error"})
            await asyncio.sleep(0.1)
            chrome.send({"t": "result", "req": request["req"], "ok": False, "code": "gone"})
        result, _ = await asyncio.gather(self.press(ui, found["Work"], 1), browser())
        self.assertEqual(result["code"], "gone")


    async def test_close_and_mute_go_to_the_right_profile(self):
        chrome = await self.attach("browser")
        chrome.send({"t": "hello", "v": 1, "instance": "a" * 32, "can": ["close", "mute", "format-disk"],
                     "profile": {"id": "a" * 32, "name": "Work", "initial": "", "color": "blue", "created": 1}})
        chrome.send({"t": "snapshot", "seq": 1, "tabs": [tab(1), tab(2)]})
        old = await self.profile("b", "Old", [tab(1)])  # an extension from before close and mute
        ui, found = await self.ui(2)
        self.assertEqual((found["Work"]["can"], found["Old"]["can"]), (["close", "mute"], []))

        async def browser(kind, **expect):
            order = await chrome.read(kind)
            self.assertEqual({k: order[k] for k in expect}, expect)
            chrome.send({"t": "result", "req": order["req"], "ok": True})

        ui.send({"t": "close", "req": 7, "session": found["Work"]["id"], "tab": 2})
        _, done = await asyncio.gather(browser("close", tab=2, instance="a" * 32), ui.read("done"))
        self.assertEqual((done["req"], done["ok"]), (7, True))
        ui.send({"t": "mute", "req": 8, "session": found["Work"]["id"], "tab": 1, "muted": True})
        _, done = await asyncio.gather(browser("mute", tab=1, muted=True), ui.read("done"))
        self.assertTrue(done["ok"])

        ui.send({"t": "close", "req": 9, "session": found["Old"]["id"], "tab": 1})
        self.assertEqual((await ui.read("done"))["code"], "update")
        ui.send({"t": "close", "req": 10, "session": found["Work"]["id"], "tab": 99})
        self.assertEqual((await ui.read("done"))["code"], "gone")
        ui.send({"t": "mute", "req": 11, "session": found["Work"]["id"], "tab": 1, "muted": "yes"})
        self.assertEqual((await ui.read("done"))["code"], "error")


class Cleaning(unittest.TestCase):
    def test_text(self):
        clean = common.clean_text
        self.assertEqual(clean("a\u202eb\u2066c\x07\nd\u200be", 50), "abc de")
        self.assertEqual(clean("👩‍💻 日本語", 50), "👩‍💻 日本語")
        self.assertEqual(clean("x" * 999, 10), "x" * 10)
        self.assertEqual(clean(None, 10), "")

    def test_hostnames_never_carry_a_path(self):
        self.assertEqual(common.clean_hostname("mail.example.com"), "mail.example.com")
        for bad in ("example.com/secret", "a?token=1", "user@example.com", "a b"):
            self.assertEqual(common.clean_hostname(bad), "")

    def test_nothing_unexpected_survives(self):
        row = common.clean_tab({**tab(1), "url": "https://example.com/?token=1", "favIconUrl": "x"})
        self.assertNotIn("url", row)
        self.assertNotIn("token", json.dumps(row))

    def test_untitled(self):
        self.assertEqual(common.clean_tab(tab(1, title="\u202e"))["title"], "example.com")

    def test_icons(self):
        for bad in (b"GIF89a", png(65), b"\x89PNG\r\n\x1a\n"):
            with self.assertRaises(common.ProtocolError):
                common.clean_icon({"key": "a" * 32, "png": base64.b64encode(bad).decode()})

    def test_frames(self):
        import io
        self.assertEqual(common.read_frame(io.BytesIO(common.frame({"t": "é"}))), {"t": "é"})
        self.assertIsNone(common.read_frame(io.BytesIO(b"\x05\0\0\0{}")))
        with self.assertRaises(common.ProtocolError):
            common.read_frame(io.BytesIO(struct.pack("=I", 2**31)))
        with self.assertRaises(common.ProtocolError):
            common.frame({"t": "x", "x": "y" * common.MAX_TO_CHROME})


if __name__ == "__main__":
    unittest.main()
