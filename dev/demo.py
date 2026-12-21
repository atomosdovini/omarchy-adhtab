#!/usr/bin/python3 -EsB
"""Development only: the real broker, fed by dev/fixture.json instead of Chrome.

  ADHTAB_RUNTIME_DIR=/some/private/dir dev/demo.py [--one] [--none] [--empty]
      [--many N] [--hostile] [--answer blocked|gone|timeout|...] [--slow MS]

All its tabs are invented. Nothing in the plugin loads this file, and it
refuses to run in the real runtime directory.
"""

import argparse
import asyncio
import base64
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "host"))
import adhtab_broker as broker  # noqa: E402
import adhtab_common as common  # noqa: E402

DARK = {"github", "assistant"}
HOSTILE = [
    ("<b>bold</b> <img src=x onerror=alert(1)> &amp; <font color=red>red</font>", "xn--evil-tab.example"),
    ("\u202etxt.exe \u2066reversed\u2069 title\nsecond line\x07", "bidi.example"),
    ("🧪🔥 Emoji, 日本語のタイトル, العربية and a very " + "long " * 40 + "title", "a-very-long-subdomain.of-an-even-longer-domain.example.com"),
    ("", "untitled.example"),
]


class Wire:
    """Stands in for one profile's connection."""

    transport = type("T", (), {"get_write_buffer_size": lambda self: 0, "abort": lambda self: None})()

    def __init__(self):
        self.handler = None

    def is_closing(self):
        return False

    def close(self):
        pass

    def write(self, raw):
        self.handler(json.loads(raw))


class DemoBroker(broker.Broker):
    def __init__(self, args):
        super().__init__()
        self.args = args
        self.spaces = {}
        self.hypr.start = lambda signature: None

    def workspace(self, session, window):
        return self.spaces.get(window, "")

    async def switch(self, message):
        session = self.sessions.get(message.get("session"))
        if session is None or message.get("tab") not in session.tabs:
            return "gone"
        await asyncio.sleep(self.args.slow / 1000)
        print("switch", session.profile["name"], "|", session.tabs[message["tab"]]["title"], flush=True)
        return self.args.answer

    async def run(self):
        for number, profile in enumerate(self.fixture()):
            self.add(number, profile)
        await super().run()

    def fixture(self):
        with open(os.path.join(HERE, "fixture.json")) as file:
            profiles = json.load(file)
        if self.args.none:
            return []
        if self.args.one:
            profiles = profiles[:1]
        if self.args.empty:
            for profile in profiles:
                profile["tabs"] = []
        if self.args.hostile:
            profiles[0]["tabs"] = [{"title": t, "host": h, "icon": "", "ws": "2"} for t, h in HOSTILE]
            profiles[1]["name"] = "<i>Client</i> with an unreasonably long profile name"
        if self.args.many:
            for number in range(self.args.many):
                source = profiles[number % len(profiles)]
                source["tabs"].append({"title": "Synthetic tab %03d" % number, "host": "site-%d.example" % (number % 17),
                                       "icon": "", "ws": str(number % 5 + 1)})
        return profiles

    def add(self, number, profile):
        icons, tabs = {}, []
        for index, tab in enumerate(profile["tabs"]):
            window = (number + 1) * 1000 + int(tab["ws"])
            self.spaces[window] = tab["ws"]
            key = ""
            if tab["icon"]:
                png = subprocess.run(["rsvg-convert", "-w", "32", "-h", "32", os.path.join(HERE, "icons", tab["icon"] + ".svg")],
                                     check=True, capture_output=True).stdout
                key = common.digest(png)
                icons[key] = {"key": key, "png": base64.b64encode(png).decode(), "tone": "dark" if tab["icon"] in DARK else "color"}
            tabs.append({"id": (number + 1) * 100000 + index, "win": window, "i": index, "title": tab["title"],
                         "host": tab["host"], "active": tab.get("active", False), "pinned": tab.get("pinned", False),
                         "audible": tab.get("audible", False), "muted": False, "icon": key})
        wire = Wire()
        session = broker.Session(wire, None, next(self.counter))
        def handle(message):
            if message["t"] == "need":
                self.from_browser(session, {"t": "icons", "items": [icons[k] for k in message["icons"]]})
            elif message["t"] in ("close", "mute"):
                tab = session.tabs.get(message["tab"])
                if tab and message["t"] == "close":
                    del session.tabs[message["tab"]]
                elif tab:
                    session.tabs[message["tab"]] = dict(tab, muted=message["muted"])
                print(message["t"], tab and tab["title"], message.get("muted", ""), flush=True)
                self.from_browser(session, {"t": "result", "req": message["req"], "ok": bool(tab),
                                            **({} if tab else {"code": "gone"})})
                self.changed()
        wire.handler = handle
        self.sessions[session.id] = session
        identity = hashlib.sha256(profile["name"].encode()).hexdigest()[:32]
        self.from_browser(session, {"t": "hello", "v": 1, "instance": identity, "profile": {
            "id": identity, "name": profile["name"], "initial": profile["initial"], "color": profile["color"], "created": number + 1}, "can": ["close", "mute"]})
        self.from_browser(session, {"t": "snapshot", "seq": 1, "tabs": tabs})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("one", "none", "empty", "hostile"):
        parser.add_argument("--" + flag, action="store_true")
    parser.add_argument("--many", type=int, default=0)
    parser.add_argument("--answer", default="")
    parser.add_argument("--slow", type=int, default=0)
    args = parser.parse_args()
    if not os.environ.get("ADHTAB_RUNTIME_DIR"):
        sys.exit("demo: set ADHTAB_RUNTIME_DIR to a private directory first")
    broker.IDLE_EXIT = 10**9
    if broker.take_lock() is None:
        sys.exit("demo: a broker already runs in this directory")
    asyncio.run(start(args))


async def start(args):
    await DemoBroker(args).run()


if __name__ == "__main__":
    main()
