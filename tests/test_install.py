"""The command, the native host and the broker's life, in a throwaway home."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "host"))
import adhtab_common as common  # noqa: E402


class Install(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.chrome = os.path.join(self.home, ".config/google-chrome")
        self.env = {"PATH": os.environ["PATH"], "HOME": self.home, "XDG_RUNTIME_DIR": self.home,
                    "ADHTAB_RUNTIME_DIR": os.path.join(self.home, "run")}
        self.root = os.path.join(self.home, "plugin")
        for part in ("bin", "host", "browser"):
            shutil.copytree(os.path.join(ROOT, part), os.path.join(self.root, part))
        self.manifest = os.path.join(self.chrome, "NativeMessagingHosts", common.HOST_NAME + ".json")

    def tearDown(self):
        self.run_("uninstall")

    def run_(self, *args):
        return subprocess.run([os.path.join(self.root, "bin/adhtab"), *args], env=self.env, capture_output=True, text=True, timeout=20)

    def status(self):
        return json.loads(self.run_("status", "--json").stdout)

    def test_without_chrome(self):
        result = self.run_("install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Start Google Chrome once", result.stderr)
        self.assertFalse(os.path.exists(self.chrome), "must not create Chrome's folder")

    def test_install_twice_then_uninstall(self):
        os.makedirs(os.path.join(self.chrome, "NativeMessagingHosts"))
        other = os.path.join(self.chrome, "NativeMessagingHosts", "com.other.app.json")
        with open(other, "w") as file:
            file.write("{}")
        before = {p for p, _, _ in os.walk(self.home)}
        self.assertEqual(self.run_("install").returncode, 0)
        self.assertIn("Already connected", self.run_("install").stdout)
        with open(self.manifest) as file:
            written = json.load(file)
        self.assertEqual(written["path"], os.path.join(os.path.realpath(self.root), "host/adhtab_host.py"))
        self.assertEqual(len(written["allowed_origins"]), 1)
        self.assertTrue(self.status()["registered"])
        self.assertEqual(self.run_("uninstall").returncode, 0)
        self.assertFalse(os.path.exists(self.manifest))
        self.assertTrue(os.path.exists(other), "another app's host must survive")
        self.assertEqual({p for p, _, _ in os.walk(self.home)}, before)
        self.assertEqual(self.run_("uninstall").returncode, 0)

    def test_extension_ids(self):
        os.makedirs(self.chrome)
        self.assertNotEqual(self.run_("install", "--extension-id", "../x").returncode, 0)
        self.assertEqual(self.run_("install", "--extension-id", "a" * 32).returncode, 0)
        with open(self.manifest) as file:
            self.assertIn("chrome-extension://" + "a" * 32 + "/", json.load(file)["allowed_origins"])

    def host(self):
        process = subprocess.Popen([os.path.join(self.root, "host/adhtab_host.py"), "chrome-extension://x/"],
                                   env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(lambda: (process.stdin.close(), process.wait(5), process.stdout.close()))
        self.assertEqual(common.read_frame(process.stdout)["t"], "attached")
        return process

    def introduce(self, process):
        for message in ({"t": "hello", "instance": "a" * 32, "profile": {"id": "b" * 32, "name": "Work"}},
                        {"t": "snapshot", "seq": 1, "tabs": [{"id": 1, "win": 1, "i": 0, "title": "One", "host": "example.com"}]}):
            process.stdin.write(common.frame(message))
        process.stdin.flush()

    def until(self, check, seconds=12):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if check():
                return
            time.sleep(0.05)
        self.fail("timed out")

    def test_host_starts_the_broker_and_survives_its_loss(self):
        process = self.host()
        self.introduce(process)
        self.until(lambda: self.status()["profiles"] == [{"name": "Work", "tabs": 1, "windows": 1}])
        self.assertEqual(self.run_("restart").returncode, 0)
        self.assertEqual(common.read_frame(process.stdout)["t"], "detached")
        self.assertEqual(common.read_frame(process.stdout)["t"], "attached")
        self.introduce(process)
        self.until(lambda: self.status()["profiles"])
        self.assertEqual(oct(os.stat(self.env["ADHTAB_RUNTIME_DIR"]).st_mode & 0o777), "0o700")

    def test_an_updated_plugin_replaces_its_running_broker(self):
        process = self.host()
        with open(os.path.join(self.home, "run/broker.lock")) as file:
            old = file.read()
        with open(os.path.join(self.root, "host/adhtab_broker.py"), "a") as file:
            file.write("# a newer version\n")
        self.assertEqual(common.read_frame(process.stdout)["t"], "detached")
        self.assertEqual(common.read_frame(process.stdout)["t"], "attached")
        with open(os.path.join(self.home, "run/broker.lock")) as file:
            self.assertNotEqual(file.read(), old)

    def test_oversized_frame_ends_the_host(self):
        process = self.host()
        process.stdin.write(b"\xff\xff\xff\x7f")
        process.stdin.flush()
        self.assertEqual(process.wait(5), 1)


if __name__ == "__main__":
    unittest.main()
