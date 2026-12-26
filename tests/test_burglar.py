"""All tests:  /usr/bin/python3 -m unittest

Every home folder here is made up and every secret is fake. MARK is inside each fake secret, so one search shows a leak.
"""
import ast
import base64
import glob
import io
import json
import os
import pty
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "scripts")]
sys.dont_write_bytecode = True

import break_out  # noqa: E402
import build  # noqa: E402
import burglar  # noqa: E402

START = os.path.join(ROOT, "ten-second-burglar")
MARK = "LEAKMARK7Q"
KEY = MARK + "x" * 30
APP = "Library/Application Support/"
MAC = sys.platform == "darwin"

# id of the place: [(file, text, how many finds)]. Every text place must be here.
PLANT = {
    "npm": [(".npmrc", "registry=https://r.example\n//r.example/:_authToken=%s\n//s.example/:_authToken=${NPM_TOKEN}\n" % KEY, 1)],
    "github-cli": [(".config/gh/hosts.yml", "github.com:\n  users:\n    demo:\n      oauth_token: %s\n  oauth_token: %s\n" % (KEY, KEY), 1)],
    "git-credentials": [(".git-credentials", "https://demo:%s@git.example\n" % KEY, 1)],
    "netrc": [(".netrc", "machine a.example login demo password %s\n" % KEY, 1)],
    "pypi": [(".pypirc", "[pypi]\nusername = __token__\npassword = %s\n" % KEY, 1)],
    "aws": [(".aws/credentials", "[a]\naws_access_key_id = X\naws_secret_access_key = %sA\n[b]\naws_secret_access_key=%sB\n" % (KEY, KEY), 2)],
    "gcloud": [(".config/gcloud/application_default_credentials.json", '{"client_id": "x", "refresh_token": "%s"}' % KEY, 1),
               (".config/gcloud/legacy_credentials/demo/adc.json", '{"refresh_token": "%s"}' % KEY, 1)],
    "azure": [(".azure/msal_token_cache.json", '{"RefreshToken": {"a": {"secret": "%s"}}}' % KEY, 1)],
    "kubernetes": [(".kube/config", "users:\n- name: demo\n  user:\n    client-key-data: %s\n- name: cloud\n  user:\n    exec: {}\n" % KEY, 1)],
    "docker": [(".docker/config.json", '{"auths": {"a.example": {"auth": "%s"}, "b.example": {}}}' % KEY, 1)],
    "terraform": [(".terraform.d/credentials.tfrc.json", '{"credentials": {"t.example": {"token": "%s"}}}' % KEY, 1)],
    "databases": [(".pgpass", "db.example:5432:shop:demo:%s\n" % KEY, 1), (".my.cnf", "[client]\npassword=%sB\n" % KEY, 1)],
    "codex": [(".codex/auth.json", '{"OPENAI_API_KEY": null, "tokens": {"refresh_token": "%s"}}' % KEY, 1)],
    "claude-code": [(".claude/.credentials.json", '{"claudeAiOauth": {"accessToken": "%s", "refreshToken": "%s"}}' % (KEY, KEY), 1)],
    "claude-mcp": [(".claude.json", '{"mcpServers": {"a": {"env": {"DEMO_API_KEY": "%s", "OTHER_TOKEN": "${OTHER_TOKEN}"}}}}' % KEY, 1)],
    "cursor-mcp": [(".cursor/mcp.json", '{"mcpServers": {"a": {"headers": {"Authorization": "Bearer %s"}}, "b": {"env": {"B_KEY": "${env:B_KEY}"}}}}' % KEY, 1)],
    "gemini": [(".gemini/oauth_creds.json", '{"refresh_token": "%s"}' % KEY, 1)],
    "shell-history": [(".zsh_history", "ls\nexport DEMO_TOKEN=%s\nexport DEMO_TOKEN=%s\nnpm_config_something_quite_long=1\ngit push\n" % (KEY, KEY), 1)],
    "shell-startup": [(".zshrc", "export PATH=/bin\nexport DEMO_API_KEY='%s'\nexport GOOD_TOKEN=$(security find-generic-password -w)\n" % KEY, 1)],
    "solana": [(".config/solana/id.json", "[12,34,56,%s]" % ",".join(["7"] * 61), 1)],
    "env-files": [("code/a/.env", "PORT=3000\nDEMO_API_KEY=%s\n" % KEY, 1), ("code/a/b/.env.local", 'export DB_PASSWORD="%s"\n' % KEY, 1),
                  ("code/c/.env", "NEXT_PUBLIC_API_KEY=%s\nAPI_KEY=your-key-here\nTOKEN=\nSECRET=$OTHER_VALUE\n#OLD_SECRET=%s\n" % (KEY, KEY), 0),
                  ("code/c/.env.example", "API_KEY=%s\n" % KEY, 0), ("code/node_modules/x/.env", "API_KEY=%s\n" % KEY, 0), ("Documents/x/.env", "API_KEY=%s\n" % KEY, 0)],
}
SEEN = {"login-keychain": ["Library/Keychains/login.keychain-db"], "vault": [".vault-token"], "firefox-cookies": [APP + "Firefox/Profiles/a/cookies.sqlite"],
        "firefox-passwords": [APP + "Firefox/Profiles/a/logins.json"], "chrome-family": [APP + "Google/Chrome/Default/Cookies", APP + "Google/Chrome/Profile 1/Network/Cookies"],
        "wallet-extensions": [APP + "Google/Chrome/Default/Local Extension Settings/nkbihfbeogaeaoehlefnkodbefgpgknn/000003.log"], "wallet-apps": [APP + "Exodus/exodus.wallet", ".electrum/wallets/default"]}


class House:
    """A made-up home folder on disk."""

    def __init__(self, full=True):
        self.path = os.path.realpath(tempfile.mkdtemp(prefix="burglar-home-"))
        if full:
            for files in PLANT.values():
                for name, text, _ in files:
                    self.put(name, text)
            for names in SEEN.values():
                for name in names:
                    self.put(name, MARK)

    def put(self, name, text):
        path = os.path.join(self.path, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return path

    def run(self, *options, **env):
        return subprocess.run([START] + list(options), env=dict({"HOME": self.path, "PATH": "/usr/bin:/bin", "COLUMNS": "80"}, **env), stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=60)

    def files(self):
        return {os.path.join(d, n): os.stat(os.path.join(d, n)).st_mtime_ns for d, _, names in os.walk(self.path) for n in names}

    def remove(self):
        shutil.rmtree(self.path, ignore_errors=True)


def ssh(path, *options):
    subprocess.run(["/usr/bin/ssh-keygen", "-q", "-C", "", "-f", path] + list(options), check=True, stdout=subprocess.DEVNULL)


class Search(unittest.TestCase):
    def setUp(self):
        self.house = House()
        self.addCleanup(self.house.remove)
        with mock.patch.dict(os.environ, HOME=self.house.path):
            self.home = burglar.RealHome()

    def look(self, id):
        return burglar.look([p for p in burglar.PLACES if p["id"] == id][0], self.home, lambda: 10, lambda: None)

    def test_every_place_is_planted_and_found(self):
        for p in burglar.PLACES:
            with self.subTest(p["id"]):
                if p["look"] == "sshkey":
                    continue
                want = len(SEEN[p["id"]]) if p["id"] in SEEN else sum(n for _, _, n in PLANT[p["id"]])
                if p["id"] == "claude-code" or p["id"] == "gcloud":
                    self.assertEqual(p["count"], "file")
                self.assertEqual(burglar.count(self.look(p["id"]), p["level"]), want)

    def test_an_empty_home_has_nothing(self):
        self.house.remove()
        os.makedirs(self.house.path)
        for p in burglar.PLACES:
            self.assertEqual(self.look(p["id"]), [], p["id"])

    @unittest.skipUnless(os.path.exists("/usr/bin/ssh-keygen"), "needs ssh-keygen")
    def test_ssh_keys_against_real_ones(self):
        os.makedirs(os.path.join(self.house.path, ".ssh"))
        at = lambda n: os.path.join(self.house.path, ".ssh", n)
        ssh(at("ed_open"), "-t", "ed25519", "-N", "")
        ssh(at("ed_pass"), "-t", "ed25519", "-N", "made-up-words")
        ssh(at("rsa_open"), "-t", "rsa", "-b", "2048", "-N", "")
        for form in ("PEM", "PKCS8"):
            ssh(at(form + "_open"), "-t", "rsa", "-b", "2048", "-m", form, "-N", "")
            ssh(at(form + "_pass"), "-t", "rsa", "-b", "2048", "-m", form, "-N", "made-up-words")
        self.house.put(".ssh/config", "Host *\n")
        self.house.put(".ssh/known_hosts", "a.example ssh-ed25519 AAAA\n")
        got = {os.path.basename(p): level for p, level, _ in self.look("ssh-keys")}
        self.assertEqual(got, {n: "open" if n.endswith("open") else "passphrase" for n in ("ed_open", "ed_pass", "rsa_open", "PEM_open", "PEM_pass", "PKCS8_open", "PKCS8_pass")})

    @unittest.skipUnless(os.path.exists("/usr/bin/ssh-keygen"), "needs ssh-keygen")
    def test_the_secret_part_of_a_new_key_is_not_read(self):
        path = self.house.put("x", "")
        os.unlink(path)
        for kind in ("ed25519", "ecdsa", "rsa"):
            ssh(path, "-t", kind, "-N", "")
            with open(path, "rb") as f:
                blob = base64.b64decode(b"".join(f.read().split(b"\n")[1:-2]))
            seen = (burglar.SSH_HEAD - 36) // 4 * 3
            at = 39  # magic, cipher, kdf, options, number of keys, then the length of the public part
            self.assertLess(seen, at + 4 + int.from_bytes(blob[at:at + 4], "big"), kind)
            os.unlink(path)

    def test_a_key_on_a_usb_stick_is_not_open(self):
        head = b"openssh-key-v1\0" + b"\0\0\0\4none\0\0\0\4none\0\0\0\0\0\0\0\1\0\0\0\x4a\0\0\0\x1ask-ssh-ed25519@openssh.com"
        self.assertEqual(burglar.ssh_level(b"-----BEGIN OPENSSH PRIVATE KEY-----\n" + base64.b64encode(head)), "passphrase")

    def test_damaged_ssh_keys_do_not_stop_the_run(self):
        first = "-----BEGIN OPENSSH PRIVATE KEY-----\n"
        good = burglar.fake_key(b"none").decode()
        self.assertEqual(burglar.ssh_level(good.encode()), "open")
        for name, text in (("short", first + "abcde\n"), ("header", first), ("words", first + "PASTE YOUR KEY HERE\n"), ("moved", good.replace("\n", "\n ", 1))):
            self.house.put(".ssh/" + name, text)
        self.assertEqual(self.look("ssh-keys"), [])

    def test_one_key_in_two_spellings_counts_once(self):
        ghp = "ghp_" + "a1" * 18
        for id, name, text in (
                ("shell-history", ".zsh_history", "export A_TOKEN={0}\ncurl -H \"Authorization: Bearer {0}\" x\nexport A_TOKEN='{0}'\nexport  A_TOKEN={0}\nexport B_TOKEN={0}; ls\n".format(ghp)),
                ("shell-startup", ".zshrc", "export A_TOKEN={0}\nexport B_API_KEY=\"{0}\"\n".format(KEY)),
                ("aws", ".aws/credentials", "[a]\naws_secret_access_key = {0}\n[b]\naws_secret_access_key={0}\n".format(KEY)),
                ("npm", ".npmrc", "//a.example/:_authToken={0}\n//b.example/:_authToken = \"{0}\"\n".format(KEY)),
                ("netrc", ".netrc", "machine a password {0}\nmachine b password  {0}\n".format(KEY)),
                ("kubernetes", ".kube/config", "  token: {0}\n  token: \"{0}\"\n".format(KEY)),
                ("cursor-mcp", ".cursor/mcp.json", '{{"A_KEY": "{0}", "B_KEY":"{0}", "Authorization": "Bearer {0}", "authorization": "Bearer ${{env:X}}"}}'.format(KEY))):
            with self.subTest(id):
                self.house.put(name, text)
                self.assertEqual(burglar.count(self.look(id)), 1)
                self.house.put(name, text + text.replace("a1a1", "b2b2").replace(MARK, MARK + "2"))
                self.assertEqual(burglar.count(self.look(id)), 2)

    def test_names_and_fillers(self):
        """What counts in .env files, shell startup files and the history."""
        def found(id, name, line):
            self.house.put(name, line + "\n")
            return sum(n for p, _, n in self.look(id) if p.endswith("/" + name))
        shapes = ["STRIPE_KEY=sk_live_" + "a1" * 12, "OPENAI_KEY=sk-proj-" + "a1" * 12, "GITHUB_PAT=ghp_" + "a1" * 18]
        for line in shapes + ["API_KEY=" + KEY, "api_key=" + KEY, "export DB_PASSWORD='%s'" % KEY]:
            self.assertEqual(found("env-files", "code/n/.env", line), 1, line)
        for line in ["MAX_TOKENS=1000000000", "OPENAI_MAX_TOKENS=1000000000", "TOKEN_URL=https://example.org/oauth", "TOKEN_URI = https://example.org/oauth", "API_KEY=Your-key-here",
                     "NEXT_PUBLIC_MAPS=AIza" + "a" * 35, "# " + shapes[0]]:
            self.assertEqual(found("env-files", "code/n/.env", line), 0, line)
        for filler in ("your-key-here", '"your-key-here"', "changeme-now", "xxxxxxxxxxxx", "<paste-it-here>", "$OTHER_VALUE"):
            for id, name in (("env-files", "code/n/.env"), ("shell-startup", ".zshrc"), ("shell-history", ".zsh_history")):
                self.assertEqual(found(id, name, "export OPENAI_API_KEY=" + filler), 0, (id, filler))

    def test_links_and_odd_files(self):
        os.symlink(os.path.join(self.house.path, ".zshrc"), os.path.join(self.house.path, ".zprofile"))
        os.unlink(os.path.join(self.house.path, ".npmrc"))
        os.mkfifo(os.path.join(self.house.path, ".npmrc"))  # opening this would hang
        self.assertEqual(burglar.count(self.look("shell-startup")), 1)
        self.assertEqual(self.look("npm"), [])

    def test_a_file_that_may_not_be_read_is_reported(self):
        os.chmod(os.path.join(self.house.path, ".npmrc"), 0)
        self.assertEqual((self.look("npm"), self.home.refused), ([], 1))

    def test_time_runs_out(self):
        place = [p for p in burglar.PLACES if p["look"] == "envfiles"][0]
        self.assertEqual(burglar.look(place, self.home, lambda: 0, lambda: None), [])
        self.assertFalse(self.home.finished)
        with redirect_stdout(io.StringIO()) as out:
            burglar.notes(burglar.Screen(), self.home)
        self.assertIn("ran out", out.getvalue())

    def test_names_cannot_play_with_the_terminal(self):
        self.assertEqual(burglar.clean("/h/a\033[2Jb\n", "/h"), "~/a?[2Jb?")


@unittest.skipUnless(MAC, "needs the macOS sandbox")
class Sandboxed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.house = House()
        cls.addClassCleanup(cls.house.remove)
        cls.ssh_key = burglar.fake_key(b"none").decode()
        cls.house.put(".ssh/id_demo", cls.ssh_key + MARK + "\n")

    def test_nothing_leaks_and_nothing_changes(self):
        before = self.house.files()
        outputs = [self.house.run(*o) for o in ((), ("--real",), ("--real", "--where"), ("--real", "--house"), ("--real", "--json"), ("--places",), ("--help",))]
        for r in outputs:
            self.assertEqual((r.returncode, r.stderr), (0, ""))
            for secret in (MARK, "FAKE-NOT", "xxxxxxxx", self.ssh_key.split("\n")[1][:24], os.path.basename(self.house.path)):
                self.assertNotIn(secret, r.stdout)
        self.assertEqual(before, self.house.files())
        self.assertIn("~/code/a/.env", outputs[2].stdout)
        self.assertNotIn("~", outputs[3].stdout)

    def test_counts(self):
        got = json.loads(self.house.run("--real", "--json").stdout)
        self.assertTrue(got["finished"])
        self.assertEqual(got["places"]["npm"], {"open": 1, "passphrase": 0, "system": 0})
        self.assertEqual(got["places"]["env-files"]["open"], 2)
        self.assertEqual(got["places"]["chrome-family"]["system"], 2)
        self.assertEqual(got["not_readable"], 0)

    def test_attacks(self):
        rows = break_out.attack()
        self.assertEqual([sum(r[0] == k for r in rows) for k in ("send", "write", "open", "allowed", "limit")], [8, 4, 3, 1, 2])
        for kind, what, free, boxed in rows:
            with self.subTest(what):
                if kind == "limit":  # nobody promises that these are refused. The README says that they work
                    self.assertTrue(free, "the trick itself does not work")
                    continue
                self.assertEqual(boxed, kind == "allowed")
                self.assertTrue(free or what == "look up a name", "the attack itself does not work")

    def boxed(self, program, house):
        """Run a small program in the place of burglar.py."""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        shutil.copy(START, tmp)
        with open(os.path.join(tmp, "burglar.py"), "w") as f:
            f.write(program)
        return subprocess.run([os.path.join(tmp, "ten-second-burglar")], env={"HOME": house.path, "PATH": "/usr/bin:/bin"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

    def test_closed_files(self):
        """The folders that the README and SECURITY.md call closed."""
        names = [APP + n for n in ("Google/Chrome/Default/Cookies", "Microsoft Edge/Default/Cookies", "BraveSoftware/Brave-Browser/Default/Cookies", "Firefox/Profiles/a/cookies.sqlite", "Arc/User Data/Default/Cookies",
                                   "Chromium/Default/Cookies", "Vivaldi/Default/Cookies", "com.operasoftware.Opera/Cookies", "com.operasoftware.OperaGX/Cookies", "Exodus/exodus.wallet")]
        names += ["Library/Cookies/Cookies.binarycookies", "Library/Safari/History.db", "Library/Keychains/login.keychain-db", ".electrum/wallets/default", "Desktop/a", "Documents/a", "Downloads/a",
                  "Library/Containers/a/b", "Library/Group Containers/a/b", "Library/Mobile Documents/a"]
        house = House(False)
        self.addCleanup(house.remove)
        for name in names + ["open.txt"]:
            house.put(name, "made up")
        r = self.boxed("import os\nfor n in %r:\n    try:\n        open(os.path.expanduser('~/') + n).close()\n        print(n)\n    except PermissionError:\n        pass\n" % (names + ["open.txt"]), house)
        self.assertEqual((r.stdout, r.stderr), ("open.txt\n", ""))

    def test_inside_another_sandbox(self):
        r = subprocess.run(["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)", START, "--quick"], env={"HOME": self.house.path, "PATH": "/usr/bin:/bin"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertIn("already inside a sandbox", r.stderr)

    def test_a_mistake_shows_no_folder_and_no_text(self):
        with open(os.path.join(ROOT, "burglar.py"), encoding="utf-8") as f:
            source = f.read()
        r = self.boxed(source.replace("def run_demo(s, quick):\n", "def run_demo(s, quick):\n    raise ValueError(%r)\n" % KEY), self.house)
        self.assertEqual(r.returncode, 1)
        self.assertRegex(r.stderr, r"ValueError in line \d+")
        for secret in (MARK, "/", "Traceback"):
            self.assertNotIn(secret, r.stderr)

    def test_the_demo_shows_no_time(self):
        """Its pauses are made up, so a clock would say something that nobody measured."""
        out = self.house.run().stdout
        self.assertEqual(out.count("place 29 of 29"), 2)
        self.assertNotIn("clock", out)
        self.assertRegex(self.house.run("--real").stdout, r"clock +\d+\.\d s")

    def test_without_the_sandbox_it_stops(self):
        before = self.house.files()
        for options in ([], ["--real"]):
            r = subprocess.run(["/usr/bin/python3", "-I", "-B", os.path.join(ROOT, "burglar.py")] + options, env={"HOME": self.house.path}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            self.assertEqual((r.returncode, r.stdout), (1, ""))
            self.assertIn("not on", r.stderr)
        self.assertEqual(before, self.house.files())

    def test_before_and_after(self):
        kept = self.house.put("before.json", self.house.run("--real", "--json").stdout)
        npm = os.path.join(self.house.path, ".npmrc")
        os.rename(npm, npm + ".off")
        try:
            self.assertRegex(self.house.run("--real", "--before", kept).stdout, r"was \d+")
        finally:
            os.rename(npm + ".off", npm)
        bad = self.house.put("bad.json", "[]")
        self.assertEqual(self.house.run("--real", "--before", bad).returncode, 2)

    def test_narrow_and_plain(self):
        for width in (40, 50, 66, 80):
            for options in (["--real"], ["--quick"]):
                out = self.house.run(*options, COLUMNS=str(width), NO_COLOR="1").stdout
                self.assertNotIn("\033", out)
                long = [l for l in out.split("\n") if len(l) > width and " " in l.strip()]
                self.assertEqual(long, [], width)

    def test_in_a_real_terminal(self):
        """Colours and the moving picture work, and the program cannot type into your terminal."""
        out = self.terminal([START, "--quick"], NO_COLOR=None)
        self.assertIn("\033[", out)
        self.assertIn("(o_o)&", out)
        self.assertNotIn("\033[38", self.terminal([START, "--quick"], NO_COLOR="1"))
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        shutil.copy(START, tmp)
        with open(os.path.join(tmp, "burglar.py"), "w") as f:
            f.write("import fcntl, termios\ntry:\n    fcntl.ioctl(0, termios.TIOCSTI, b'x')\n    print('typed')\nexcept OSError:\n    print('refused')\n")
        self.assertIn("refused", self.terminal([os.path.join(tmp, "ten-second-burglar")], NO_COLOR=None))

    def terminal(self, command, **env):
        pid, fd = pty.fork()
        if pid == 0:
            os.execve(command[0], command, {k: v for k, v in dict({"HOME": self.house.path, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color", "COLUMNS": "80"}, **env).items() if v})
        out = b""
        while True:
            try:
                part = os.read(fd, 65536)
            except OSError:
                break
            if not part:
                break
            out += part
        os.waitpid(pid, 0)
        os.close(fd)
        return out.decode()

    def test_it_runs_from_a_closed_folder(self):
        """Many people keep code in Documents, which the sandbox closes. The program itself must still start."""
        for name in ("ten-second-burglar", "burglar.py"):
            shutil.copy(os.path.join(ROOT, name), os.path.dirname(self.house.put("Documents/my tools/" + name, "")))
        r = subprocess.run([os.path.join(self.house.path, "Documents/my tools/ten-second-burglar"), "--quick"], cwd=os.path.join(self.house.path, "Documents"),
                           env={"HOME": self.house.path, "PATH": "/usr/bin:/bin"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_install_and_remove(self):
        house = House(False)
        self.addCleanup(house.remove)
        go = lambda *c: subprocess.run(c, env={"HOME": house.path, "PATH": "/usr/bin:/bin"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        script = os.path.join(ROOT, "install.sh")
        self.assertEqual(go(script).returncode, 0)
        self.assertEqual(len(house.files()), 2)
        self.assertIn("none open", go(os.path.join(house.path, ".local/bin/ten-second-burglar"), "--real").stdout)
        self.assertEqual(go(script, "--remove").returncode, 0)
        self.assertEqual((house.files(), os.listdir(house.path)), ({}, []))
        house.put(".local/share/ten-second-burglar/burglar.py", "something of yours")
        self.assertEqual((go(script).returncode, go(script, "--remove").returncode, len(house.files())), (1, 1, 1))
        shutil.rmtree(os.path.join(house.path, ".local"))
        house.put(".local/bin/ten-second-burglar", "something of yours")
        self.assertEqual((go(script).returncode, go(script, "--remove").returncode, len(house.files())), (1, 1, 1))

    def test_your_environment_stays_outside(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        shutil.copy(START, tmp)
        with open(os.path.join(tmp, "burglar.py"), "w") as f:
            f.write("import os\nprint(sorted(os.environ))\n")
        r = subprocess.run([os.path.join(tmp, "ten-second-burglar")], env={"HOME": self.house.path, "PATH": "/usr/bin:/bin", "DEMO_TOKEN": KEY, "PYTHONSTARTUP": "/x", "NO_COLOR": ""}, stdout=subprocess.PIPE, universal_newlines=True)
        self.assertLessEqual(set(ast.literal_eval(r.stdout)), {"HOME", "TERM", "LC_ALL", "NO_COLOR", "COLUMNS", "__CF_USER_TEXT_ENCODING"})


class Promises(unittest.TestCase):
    """What the README says about the files of this project."""

    def setUp(self):
        with open(os.path.join(ROOT, "burglar.py"), encoding="utf-8") as f:
            self.source = f.read()

    def test_modules(self):
        tree = ast.parse(self.source)
        names = sorted(a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names)
        self.assertEqual(names, sorted("argparse base64 collections errno fnmatch glob json os re shutil socket stat sys textwrap time".split()))
        self.assertEqual(self.source.count("socket.socket("), 1)
        self.assertNotRegex(self.source, r"\b(eval|exec|__import__|compile|getattr|globals)\(|os\.(system|popen|spawn|exec|fork)")
        self.assertEqual(re.findall(r"open\([^)]*\"[wax]b?\"", self.source), [])

    def test_the_table_is_up_to_date_and_short(self):
        text, places = build.table()
        self.assertIn(text, self.source)
        self.assertLess(self.source.count("\n"), 700)
        for p in places:
            self.assertIn(p["room"], burglar.ROOMS)
            self.assertIn(p["id"], set(PLANT) | set(SEEN) | {"ssh-keys"}, "plant a fake one in PLANT")

    def test_bad_place_files_are_refused(self):
        good = build.read(os.path.join(ROOT, "places", "npm.yml"))
        for change in ({"source": "http://x"}, {"room": "Attic"}, {"at": ["/etc/passwd"]}, {"at": ["~/../x"]}, {"level": "maybe"}, {"pattern": ""}, {"pattern": "no brackets"}, {"by": ""}):
            with self.assertRaises(ValueError):
                build.check(dict(good, **change), "npm.yml")

    def test_patterns_are_quick(self):
        for text in (b"a" * 200000, b"A_" * 100000, b"https://" + b"a:" * 50000, b"\n" * 200000, b" " * 100000, b'"' * 100000):
            for p in burglar.PLACES:
                if p.get("pattern"):
                    r = subprocess.run([sys.executable, "-I", "-c", "import re,sys; re.findall(sys.argv[1].encode(), sys.stdin.buffer.read())", p["pattern"]], input=text, timeout=20)
                    self.assertEqual(r.returncode, 0)

    def test_the_starter_allows_little(self):
        with open(START) as f:
            rules = re.findall(r"\(allow [^\n]*", f.read())
        self.assertEqual([r.split(" ")[1].rstrip(")") for r in rules], ["process-exec", "sysctl-read", "file-read*", "file-read*"])

    def test_no_private_names(self):
        me = os.path.basename(os.path.expanduser("~"))
        host = os.uname().nodename.split(".")[0]
        for d, dirs, names in os.walk(ROOT):
            dirs[:] = [x for x in dirs if x not in (".git", "__pycache__")]
            for n in names:
                with open(os.path.join(d, n), "rb") as f:
                    data = f.read()
                self.assertNotIn(("/Users/" + me).encode(), data, n)
                if len(host) > 4:
                    self.assertNotIn(host.encode(), data, n)

    def test_demo(self):
        for after, want in ((False, 21), (True, 2)):
            home = burglar.DemoHome(burglar.demo_files(after))
            results = {p["id"]: burglar.look(p, home, lambda: 10, lambda: None) for p in burglar.PLACES}
            self.assertEqual(burglar.grand_total(results)[0], want)


if __name__ == "__main__":
    unittest.main()
