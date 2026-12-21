#!/usr/bin/python3 -EsB
"""ADHTab native messaging host.

Chrome starts one of these per connected profile and talks to it over stdio.
It relays messages to the broker and back, and starts the broker if needed.
It holds no state: after every (re)connection the extension is told
"attached" and sends everything again.
"""

import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adhtab_common as common  # noqa: E402

# stdout belongs to Chrome's framing; nothing else may ever write to it.
_out = os.fdopen(os.dup(1), "wb", buffering=0)
os.dup2(2, 1)


class Relay:
    def __init__(self):
        self.lock = threading.Lock()
        self.sock = None

    def to_chrome(self, message):
        try:
            _out.write(common.frame(message))
        except common.ProtocolError:
            return
        except OSError:
            os._exit(0)

    def from_broker(self):
        delay = 0.2
        while True:
            try:
                sock = common.ensure_broker()
                sock.sendall(common.line({"t": "attach", "v": common.PROTOCOL, "role": "browser",
                                          "hypr": os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "")}))
            except (OSError, RuntimeError):
                time.sleep(delay)
                delay = min(delay * 2, 15)
                continue
            delay = 0.2
            with self.lock:
                self.sock = sock
            self.to_chrome({"t": "attached", "v": common.PROTOCOL})
            try:
                with sock.makefile("rb") as stream:
                    while True:
                        raw = stream.readline(common.MAX_TO_CHROME + 1)
                        if not raw.endswith(b"\n"):
                            break
                        try:
                            self.to_chrome(common.parse(raw))
                        except common.ProtocolError:
                            break
            except OSError:
                pass
            with self.lock:
                self.sock = None
            sock.close()
            self.to_chrome({"t": "detached"})
            time.sleep(delay)

    def from_chrome(self):
        stream = sys.stdin.buffer
        while True:
            message = common.read_frame(stream)
            if message is None:
                return
            with self.lock:
                sock = self.sock
                if sock is None:
                    continue  # the extension resends everything on "attached"
                try:
                    sock.sendall(common.line(message))
                except OSError:
                    pass


def main():
    relay = Relay()
    threading.Thread(target=relay.from_broker, daemon=True).start()
    try:
        relay.from_chrome()
    except (common.ProtocolError, OSError) as error:
        print("adhtab host:", error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    code = main()
    sys.stderr.flush()
    os._exit(code)
