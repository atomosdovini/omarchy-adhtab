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
        self.assertEqual(written["allowed_origins"], ["chrome-extension://hkomoddnldnnhpnedeeahklolipoedbh/", "chrome-extension://dppbenddlmmfdmgbpmommhmmpihfccpi/"])
        self.assertTrue(self.status()["registered"])
        self.assertEqual(self.run_("uninstall").returncode, 0)
        self.assertFalse(os.path.exists(self.manifest))
        self.assertTrue(os.path.exists(other), "another app's host must survive")
        self.assertEqual({p for p, _, _ in os.walk(self.home)}, before)
        self.assertEqual(self.run_("uninstall").returncode, 0)

    def test_a_registration_adhtab_did_not_write_is_left_alone(self):
        os.makedirs(os.path.dirname(self.manifest))
        foreign = json.dumps({"name": common.HOST_NAME, "path": "/opt/other/host", "type": "stdio"})
        with open(self.manifest, "w") as file:
            file.write(foreign)
        result = self.run_("install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not written by ADHTab", result.stderr)
        self.assertNotEqual(self.run_("uninstall").returncode, 0)
        with open(self.manifest) as file:
            self.assertEqual(file.read(), foreign)
        self.assertEqual(self.run_("install", "--force").returncode, 0)
        with open(self.manifest) as file:
            self.assertTrue(json.load(file)["path"].endswith("adhtab_host.py"))

    def test_hand_added_extension_ids_survive_a_reinstall(self):
        os.makedirs(self.chrome)
        self.assertEqual(self.run_("install").returncode, 0)
        with open(self.manifest) as file:
            manifest = json.load(file)
        manifest["allowed_origins"].append("chrome-extension://" + "b" * 32 + "/")
        manifest["path"] = "/old/place/host/adhtab_host.py"  # the plugin moved
        with open(self.manifest, "w") as file:
            json.dump(manifest, file)
        self.assertEqual(self.run_("install").returncode, 0)
        with open(self.manifest) as file:
            again = json.load(file)
        self.assertIn("chrome-extension://" + "b" * 32 + "/", again["allowed_origins"])
        self.assertTrue(again["path"].startswith(os.path.realpath(self.root)))

    def test_a_lock_held_by_something_else_is_not_signalled(self):
        # Another process holds the lock, and the PID file names it.
        run = self.env["ADHTAB_RUNTIME_DIR"]
        os.makedirs(run, mode=0o700)
        holder = subprocess.Popen([sys.executable, "-c", "import fcntl,os,sys,time\n"
                                   "fd=os.open(sys.argv[1],os.O_RDWR|os.O_CREAT,0o600)\n"
                                   "fcntl.flock(fd,fcntl.LOCK_EX)\nos.write(fd,b'%d\\n'%os.getpid())\n"
                                   "print('held',flush=True)\ntime.sleep(30)", os.path.join(run, "broker.lock")],
                                  stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (holder.kill(), holder.wait(5), holder.stdout.close()))
        self.assertEqual(holder.stdout.readline().strip(), "held")
        result = self.run_("uninstall")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("did not stop", result.stdout)
        self.assertIsNone(holder.poll(), "must not be signalled")
        self.assertTrue(os.path.exists(os.path.join(run, "broker.lock")), "state must stay")
        self.assertNotEqual(self.run_("restart").returncode, 0)

    def test_uninstall_waits_for_the_broker_then_cleans_up(self):
        os.makedirs(self.chrome)
        self.run_("install")
        process = self.host()
        process.stdin.close()  # Chrome closed: no one will start it again
        process.wait(5)
        result = self.run_("uninstall")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Stopped the broker", result.stdout)
        self.assertFalse(os.path.exists(self.env["ADHTAB_RUNTIME_DIR"]))

    def test_a_broker_never_holds_an_unlinked_lock_file(self):
        # Cleanup unlinked the lock file between the broker's open and flock:
        # the broker must end up holding the file that is now at the path.
        run = self.env["ADHTAB_RUNTIME_DIR"]
        os.makedirs(run, mode=0o700)
        lock = os.path.join(run, "broker.lock")
        code = ("import os,sys\nsys.path.insert(0,sys.argv[1])\nimport adhtab_common as c\n"
                "real=os.open\nfirst=[True]\n"
                "def fake(path,*a,**k):\n"
                "    fd=real(path,*a,**k)\n"
                "    if path==sys.argv[2] and first[0]:\n"
                "        first[0]=False; os.unlink(path)\n"
                "    return fd\n"
                "os.open=fake\nfd=c.take_lock()\nos.open=real\n"
                "print(os.fstat(fd).st_ino==os.stat(sys.argv[2]).st_ino)")
        result = subprocess.run([sys.executable, "-c", code, os.path.join(self.root, "host"), lock],
                                env=self.env, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.stdout.strip(), "True", result.stderr)

    def test_cleanup_holds_the_lock_even_when_its_file_is_missing(self):
        # No broker.lock yet. While cleanup looks at the folder, a broker that
        # tries to start must not get the lock.
        run = self.env["ADHTAB_RUNTIME_DIR"]
        os.makedirs(run, mode=0o700)
        open(os.path.join(run, "broker.sock"), "w").close()
        code = ("import importlib.machinery,importlib.util,os,subprocess,sys\n"
                "loader=importlib.machinery.SourceFileLoader('adhtab_cli',sys.argv[1])\n"
                "spec=importlib.util.spec_from_loader('adhtab_cli',loader)\n"
                "m=importlib.util.module_from_spec(spec)\nloader.exec_module(m)\n"
                "seen=[]\nreal=os.listdir\n"
                "def look(path):\n"
                "    seen.append(subprocess.run([sys.executable,'-c','import sys;sys.path.insert(0,sys.argv[1]);"
                "import adhtab_common as c;print(c.take_lock())',sys.argv[2]],capture_output=True,text=True).stdout.strip())\n"
                "    return real(path)\n"
                "os.listdir=look\nok=m.clean_runtime()\nprint(ok,seen,os.path.exists(os.environ['ADHTAB_RUNTIME_DIR']))")
        result = subprocess.run([sys.executable, "-c", code, os.path.join(self.root, "bin/adhtab"),
                                 os.path.join(self.root, "host")],
                                env=self.env, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.stdout.strip(), "True ['None'] False", result.stderr)

    def test_cleanup_leaves_a_running_broker_alone(self):
        run = self.env["ADHTAB_RUNTIME_DIR"]
        os.makedirs(run, mode=0o700)
        holder = subprocess.Popen([sys.executable, "-c", "import fcntl,os,sys,time\n"
                                   "fd=os.open(sys.argv[1],os.O_RDWR|os.O_CREAT,0o600)\n"
                                   "fcntl.flock(fd,fcntl.LOCK_EX)\nprint('held',flush=True)\ntime.sleep(30)",
                                   os.path.join(run, "broker.lock")], stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (holder.kill(), holder.wait(5), holder.stdout.close()))
        self.assertEqual(holder.stdout.readline().strip(), "held")
        open(os.path.join(run, "broker.sock"), "w").close()
        self.run_("uninstall")  # no PID in the lock file: nothing is signalled
        self.assertTrue(os.path.exists(os.path.join(run, "broker.sock")))
        self.assertTrue(os.path.exists(os.path.join(run, "broker.lock")))
        self.assertIsNone(holder.poll())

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
