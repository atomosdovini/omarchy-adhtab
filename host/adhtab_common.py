"""Paths, limits, framing and validation shared by the ADHTab host and broker."""

import base64
import fcntl
import binascii
import hashlib
import json
import os
import re
import socket
import stat
import struct
import subprocess
import sys
import time
import unicodedata

PROTOCOL = 1
HOST_NAME = "io.github.atomosdovini.adhtab"

MAX_FROM_CHROME = 4 * 1024 * 1024
MAX_TO_CHROME = 1024 * 1024  # Chrome's own limit for host -> extension
MAX_LINE = MAX_FROM_CHROME + 1024
MAX_TABS = 1500
MAX_WINDOWS = 200
MAX_TITLE = 300
MAX_HOST = 253
MAX_LABEL = 40
MAX_ICON_BYTES = 16 * 1024
MAX_ICON_SIDE = 64
MAX_ICONS_PER_MESSAGE = 64

COLORS = ("blue", "lavender", "mint", "coral", "amber", "pink", "cyan", "slate")
TONES = ("color", "dark", "light")

HEX_ID = re.compile(r"^[0-9a-f]{16,64}$")
ICON_KEY = re.compile(r"^[0-9a-f]{16,64}$")


class ProtocolError(Exception):
    pass


# --- paths ----------------------------------------------------------------


def runtime_dir():
    """A directory only this user can enter. Never falls back to /tmp."""
    path = os.environ.get("ADHTAB_RUNTIME_DIR")
    if not path:
        base = os.environ.get("XDG_RUNTIME_DIR")
        if not base:
            raise RuntimeError("XDG_RUNTIME_DIR is not set")
        path = os.path.join(base, "adhtab")
    os.makedirs(path, mode=0o700, exist_ok=True)
    info = os.lstat(path)
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise RuntimeError("runtime directory is not ours: " + path)
    if stat.S_IMODE(info.st_mode) != 0o700:
        os.chmod(path, 0o700)
    return path


def take_lock(folder=None):
    """Take the broker lock, creating its file if needed. Returns the fd, or
    None if another process holds it.

    The broker holds it for its whole life, and "adhtab uninstall" holds it
    while it removes the runtime folder, unlinking the file last. After
    locking, the file must still be the one at the path: otherwise it was
    unlinked meanwhile, and locking again takes the current one.
    """
    path = os.path.join(folder or runtime_dir(), "broker.lock")
    for _ in range(20):
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return None
        held = os.fstat(fd)
        try:
            there = os.stat(path, follow_symlinks=False)
        except FileNotFoundError:
            there = None
        if there is not None and (held.st_dev, held.st_ino) == (there.st_dev, there.st_ino):
            return fd
        os.close(fd)
    return None


def socket_path():
    return os.path.join(runtime_dir(), "broker.sock")


# --- broker lifecycle -------------------------------------------------------


def connect_broker(timeout=2.0):
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect(socket_path())
    except OSError:
        sock.close()
        raise
    sock.settimeout(None)
    return sock


def spawn_broker():
    """Start a detached broker. A second one notices the lock and leaves."""
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "adhtab_broker.py")
    log = os.open(os.path.join(runtime_dir(), "broker.log"),
                  os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    try:
        subprocess.Popen([sys.executable, "-EsB", script], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=log, start_new_session=True,
                         close_fds=True, cwd="/")
    finally:
        os.close(log)


def ensure_broker(wait=3.0):
    """Connect to the broker, starting it when there is none."""
    try:
        return connect_broker()
    except OSError:
        pass
    spawn_broker()
    deadline = time.monotonic() + wait
    while True:
        try:
            return connect_broker()
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.04)


# --- framing ----------------------------------------------------------------


def read_exact(stream, size):
    chunks = []
    while size:
        chunk = stream.read(size)
        if not chunk:
            return None
        chunks.append(chunk)
        size -= len(chunk)
    return b"".join(chunks)


def read_frame(stream):
    """One Chrome native message, or None at the end of the stream."""
    head = read_exact(stream, 4)
    if head is None:
        return None
    size = struct.unpack("=I", head)[0]
    if size > MAX_FROM_CHROME:
        raise ProtocolError("message from Chrome is too large")
    body = read_exact(stream, size)
    if body is None:
        return None
    return parse(body)


def frame(message):
    body = json.dumps(message, separators=(",", ":")).encode()
    if len(body) > MAX_TO_CHROME:
        raise ProtocolError("message to Chrome is too large")
    return struct.pack("=I", len(body)) + body


def line(message):
    # json.dumps escapes newlines, so one message is always one line.
    return json.dumps(message, separators=(",", ":")).encode() + b"\n"


def parse(raw):
    try:
        message = json.loads(raw)
    except (ValueError, RecursionError):
        raise ProtocolError("not JSON")
    if not isinstance(message, dict) or not isinstance(message.get("t"), str):
        raise ProtocolError("not a message")
    return message


# --- validation -------------------------------------------------------------

_DROP = {"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"}
_KEEP = {"\u200d", "\u200c"}  # joiners, needed by emoji and some scripts


def clean_text(value, limit):
    """Untrusted text as one line: no controls and no bidi overrides."""
    if not isinstance(value, str):
        return ""
    value = value[: limit * 4]
    out = "".join(
        " " if ch in "\t\n\r\u2028\u2029" else ch
        for ch in value
        if ch in _KEEP or ch in "\t\n\r\u2028\u2029" or unicodedata.category(ch) not in _DROP
    )
    return " ".join(out.split())[:limit]


def clean_int(value, low=0, high=2**53):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ProtocolError("bad number")
    return value


def clean_hostname(value):
    text = clean_text(value, MAX_HOST)
    # A hostname, or a bare word such as "chrome" or "file". A path or a query
    # must not get through even if an extension bug sent one.
    return text if re.fullmatch(r"[\w.\-:\[\]]*", text) else ""


def clean_tab(value):
    if not isinstance(value, dict):
        raise ProtocolError("bad tab")
    icon = value.get("icon")
    host = clean_hostname(value.get("host"))
    return {
        "id": clean_int(value.get("id")),
        "win": clean_int(value.get("win")),
        "i": clean_int(value.get("i")),
        "title": clean_text(value.get("title"), MAX_TITLE) or host or "Untitled",
        "host": host,
        "active": value.get("active") is True,
        "pinned": value.get("pinned") is True,
        "audible": value.get("audible") is True,
        "muted": value.get("muted") is True,
        "icon": icon if isinstance(icon, str) and ICON_KEY.match(icon) else "",
    }


def clean_tabs(value):
    if not isinstance(value, list) or len(value) > MAX_TABS:
        raise ProtocolError("bad tab list")
    return [clean_tab(tab) for tab in value]


def clean_profile(value):
    if not isinstance(value, dict):
        raise ProtocolError("bad profile")
    pid = value.get("id")
    if not isinstance(pid, str) or not HEX_ID.match(pid):
        raise ProtocolError("bad profile id")
    name = clean_text(value.get("name"), MAX_LABEL)
    initial = clean_text(value.get("initial"), 2)
    color = value.get("color")
    created = value.get("created")
    return {
        "id": pid,
        "name": name or "Profile " + pid[:4].upper(),
        "named": bool(name),
        "initial": (initial or name or "P")[:1].upper(),
        "color": color if color in COLORS else COLORS[int(pid[:4], 16) % len(COLORS)],
        "created": created if isinstance(created, int) and not isinstance(created, bool)
        and 0 <= created < 2**53 else 0,
    }


def clean_icon(value):
    """(key, png bytes, tone) for a small, well-formed PNG."""
    if not isinstance(value, dict):
        raise ProtocolError("bad icon")
    key, data, tone = value.get("key"), value.get("png"), value.get("tone")
    if not isinstance(key, str) or not ICON_KEY.match(key):
        raise ProtocolError("bad icon key")
    if not isinstance(data, str) or len(data) > MAX_ICON_BYTES * 4 // 3 + 4:
        raise ProtocolError("bad icon data")
    try:
        png = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        raise ProtocolError("bad icon encoding")
    if png[:8] != b"\x89PNG\r\n\x1a\n" or png[12:16] != b"IHDR" or png[-8:-4] != b"IEND":
        raise ProtocolError("icon is not a PNG")
    width, height = struct.unpack(">II", png[16:24])
    if not (0 < width <= MAX_ICON_SIDE and 0 < height <= MAX_ICON_SIDE):
        raise ProtocolError("icon has a bad size")
    return key, png, tone if tone in TONES else "color"


def digest(data):
    return hashlib.sha256(data).hexdigest()[:32]
