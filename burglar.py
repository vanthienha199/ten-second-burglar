#!/usr/bin/python3
"""ten-second-burglar: see what one bad package could take from your laptop.

Start it with ./ten-second-burglar and not directly. That small script puts this program into the macOS
sandbox, where the network and all file writes are blocked. Without the sandbox this program stops.

How to read this file, about ten minutes:
  1. PLACES       every place it looks at. Made from places/*.yml by scripts/build.py
  2. The proof    it tries to send and to write, and goes on only if macOS refuses both
  3. The homes    your real home, or a made-up one for the demo
  4. The search   counts what lies open. A secret is matched in memory and dropped, never shown or saved
  5. The picture  the house, the list and the fixes. They get counts and places only
"""
import argparse
import base64
import collections
import errno
import fnmatch
import glob
import json
import os
import re
import shutil
import stat
import sys
import textwrap
import time

VERSION = "0.1.0"
TEN_SECONDS = 10.0
BIG = 8 * 1024 * 1024     # read at most this much of one file
SSH_HEAD = 120            # read only this much of an SSH key: today's format has its secret part further back
OPEN, PASS, SYSTEM = "open", "passphrase", "system"
ROOMS = ("Keys", "Code", "Cloud", "AI tools", "Projects", "Shell", "Browser", "Wallets")

# ---------------------------------------------------------------------------------------------------------
# 1. PLACES
#    look     sshkey: read the first bytes of a key file and see if it has a passphrase
#             text: count what `pattern` finds   envfiles: the same, in every .env file of your projects
#             exists: only see that the file is there, never open it
#    count    match: every different secret counts   file: a file counts once
#    pattern  the round brackets hold the secret itself, so the same key in two spellings counts once
#    level    what a find means: open, passphrase or system (macOS has it locked)
# ---------------------------------------------------------------------------------------------------------
# PLACES START, made by scripts/build.py from places/*.yml
PLACES = [
    dict(id='login-keychain', name='macOS login keychain', room='Keys', look='exists', count='file', level='system',
         at=['~/Library/Keychains/login.keychain-db'],
         fix='Your Mac password opens it. Never type that password into a window you did not expect',
         source='https://research.jfrog.com/post/ghostclaw-unmasked/'),
    dict(id='ssh-keys', name='SSH keys', room='Keys', look='sshkey', count='file', level='open',
         at=['~/.ssh/*',
             '~/.ssh/*/*'],
         fix='Give each key a passphrase: ssh-keygen -p -f KEYFILE, then ssh-add --apple-use-keychain KEYFILE',
         source='https://github.com/BerriAI/litellm/issues/24512'),
    dict(id='git-credentials', name='Git passwords', room='Code', look='text', count='match', level='open',
         at=['~/.git-credentials',
             '~/.config/git/credentials'],
         pattern=r'(?m)^https?://[^:/\s]+:([^@\s]+)@',
         fix='git config --global credential.helper osxkeychain, then delete the file and make new tokens',
         source='https://research.jfrog.com/post/ghostclaw-unmasked/'),
    dict(id='github-cli', name='GitHub CLI login', room='Code', look='text', count='file', level='open',
         at=['~/.config/gh/hosts.yml'],
         pattern=r'oauth_token:\s*\S{8,}',
         fix='gh auth logout, then gh auth login. New versions keep the token in the Keychain',
         source='https://research.jfrog.com/post/ghostclaw-unmasked/'),
    dict(id='netrc', name='Passwords in .netrc', room='Code', look='text', count='match', level='open',
         at=['~/.netrc'],
         pattern=r'\bpassword\s+(\S+)',
         fix='Delete the lines you do not need. Use tokens with few rights for the rest',
         source='https://github.com/BerriAI/litellm/issues/24512'),
    dict(id='npm', name='npm tokens', room='Code', look='text', count='match', level='open',
         at=['~/.npmrc'],
         pattern=r'''(?m)^[ \t]*//[^=\s]+:_(?:authToken|auth|password)[ \t]*=[ \t]*["']?(?!["'$])([^\s"']{8,})''',
         fix='npm logout. Log in again only when you publish, or publish from CI with trusted publishing',
         source='https://research.jfrog.com/post/ghostclaw-unmasked/'),
    dict(id='pypi', name='PyPI tokens', room='Code', look='text', count='match', level='open',
         at=['~/.pypirc'],
         pattern=r'(?m)^[ \t]*password\s*[=:][ \t]*(\S{8,})',
         fix='Delete the file and publish from CI with trusted publishing',
         source='https://www.stepsecurity.io/blog/mini-shai-hulud-is-back-a-self-spreading-supply-chain-attack-hits-the-npm-ecosystem'),
    dict(id='aws', name='AWS keys', room='Cloud', look='text', count='match', level='open',
         at=['~/.aws/credentials'],
         pattern=r'(?m)^[ \t]*aws_secret_access_key[ \t]*=[ \t]*(\S{8,})',
         fix='Use aws configure sso for keys that run out by themselves, then delete the old key in IAM',
         source='https://github.com/BerriAI/litellm/issues/24512'),
    dict(id='azure', name='Azure logins', room='Cloud', look='text', count='file', level='open',
         at=['~/.azure/msal_token_cache.json',
             '~/.azure/accessTokens.json'],
         pattern=r'"(refresh_?[tT]oken|RefreshToken)"\s*:',
         fix='az logout when you are done',
         source='https://github.com/BerriAI/litellm/issues/24512'),
    dict(id='databases', name='Database passwords', room='Cloud', look='text', count='match', level='open',
         at=['~/.pgpass',
             '~/.my.cnf'],
         pattern=r'''(?m)^[ \t]*password[ \t]*=[ \t]*["']?([^\s"']+)|^[^#:\s]+:[^:\s]*:[^:\n]*:[^:\n]*:(\S+)''',
         fix='Use an account with few rights here and type the strong password by hand',
         source='https://github.com/BerriAI/litellm/issues/24512'),
    dict(id='docker', name='Docker registry logins', room='Cloud', look='text', count='match', level='open',
         at=['~/.docker/config.json'],
         pattern=r'"(?:auth|identitytoken)"\s*:\s*"([^"]{8,})"',
         fix='docker logout, set "credsStore": "osxkeychain" in the same file, then docker login',
         source='https://research.jfrog.com/post/ghostclaw-unmasked/'),
    dict(id='gcloud', name='Google Cloud logins', room='Cloud', look='text', count='file', level='open',
         at=['~/.config/gcloud/application_default_credentials.json',
             '~/.config/gcloud/legacy_credentials/*/adc.json'],
         pattern=r'"(refresh_token|private_key)"\s*:\s*"[^"]{8,}"',
         fix='gcloud auth revoke and gcloud auth application-default revoke when you do not need them',
         source='https://www.stepsecurity.io/blog/mini-shai-hulud-is-back-a-self-spreading-supply-chain-attack-hits-the-npm-ecosystem'),
    dict(id='kubernetes', name='Kubernetes keys', room='Cloud', look='text', count='match', level='open',
         at=['~/.kube/config'],
         pattern=r'''(?m)^[ \t]*(?:client-key-data|token|password):[ \t]*["']?([^\s"']{8,})''',
         fix='Use the login helper of your cloud (an exec entry) and delete clusters you no longer use',
         source='https://research.jfrog.com/post/ghostclaw-unmasked/'),
    dict(id='terraform', name='Terraform tokens', room='Cloud', look='text', count='match', level='open',
         at=['~/.terraform.d/credentials.tfrc.json'],
         pattern=r'"token"\s*:\s*"([^"]{8,})"',
         fix='terraform logout, then delete the token on the website too',
         source='https://www.stepsecurity.io/blog/mini-shai-hulud-is-back-a-self-spreading-supply-chain-attack-hits-the-npm-ecosystem'),
    dict(id='vault', name='Vault token', room='Cloud', look='exists', count='file', level='open',
         at=['~/.vault-token'],
         fix='vault token revoke -self, and ask for tokens that live only hours',
         source='https://github.com/BerriAI/litellm/issues/24512'),
    dict(id='claude-code', name='Claude Code login file', room='AI tools', look='text', count='file', level='open',
         at=['~/.claude/.credentials.json'],
         pattern=r'"(refreshToken|accessToken)"\s*:\s*"[^"]{8,}"',
         fix='On a Mac the login belongs in the Keychain. Run /logout, check that the file is gone, then /login',
         source='https://socket.dev/glossary/infostealer'),
    dict(id='claude-mcp', name='Keys in Claude settings', room='AI tools', look='text', count='match', level='open',
         at=['~/.claude.json',
             '~/.claude/mcp.json',
             '~/Library/Application Support/Claude/claude_desktop_config.json'],
         pattern=r'"(?:[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)|primaryApiKey)"\s*:\s*"(?!\$\{)([^"]{8,})"|"[Aa]uthorization"\s*:\s*"(?!(?:\w+ )?\$\{)(?:\w+ )?([^"]{8,})"',
         fix='Prefer servers with a sign-in page. For the rest use keys with few rights and a spending limit',
         source='https://www.stepsecurity.io/blog/mini-shai-hulud-is-back-a-self-spreading-supply-chain-attack-hits-the-npm-ecosystem'),
    dict(id='codex', name='Codex login', room='AI tools', look='text', count='file', level='open',
         at=['~/.codex/auth.json'],
         pattern=r'"(refresh_token|OPENAI_API_KEY)"\s*:\s*"[^"]{8,}"',
         fix='Put cli_auth_credentials_store = "keyring" into ~/.codex/config.toml, then codex logout and codex login',
         source='https://thenextweb.com/news/a-popular-openai-codex-tool-with-29000-weekly-downloads-has-been-quietly-stealing-developer-tokens-for-a-month'),
    dict(id='cursor-mcp', name='Keys in Cursor settings', room='AI tools', look='text', count='match', level='open',
         at=['~/.cursor/mcp.json'],
         pattern=r'"(?:[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)|primaryApiKey)"\s*:\s*"(?!\$\{)([^"]{8,})"|"[Aa]uthorization"\s*:\s*"(?!(?:\w+ )?\$\{)(?:\w+ )?([^"]{8,})"',
         fix='Write ${env:NAME} instead of the key. Use keys with few rights and a spending limit',
         source='https://socket.dev/glossary/infostealer'),
    dict(id='gemini', name='Gemini CLI login', room='AI tools', look='text', count='file', level='open',
         at=['~/.gemini/oauth_creds.json'],
         pattern=r'"refresh_token"\s*:\s*"[^"]{8,}"',
         fix='Delete the file when you do not use the tool. It asks you to sign in again',
         source='https://socket.dev/glossary/infostealer'),
    dict(id='env-files', name='.env files with secrets', room='Projects', look='envfiles', count='file', level='open',
         at=['~'],
         pattern=r'''(?m)^[ \t]*(?:export\s+)?(?!(?i:NEXT_PUBLIC_|EXPO_PUBLIC_|VITE_|REACT_APP_))(?:(?i:(?!\w*(?:_UR[IL]|MAX_TOKENS)[ \t]*=)[A-Z0-9_]*(?:SECRET|TOKEN|PASSWORD|PASSWD|API_?KEY|PRIVATE_?KEY|ACCESS_?KEY)[A-Z0-9_]*)[ \t]*=[ \t]*[\"']?(?!(?i:your|change|example|xxx|test|dummy|todo|placeholder)|[\"'$<{#])[^\s\"']{8}|\w+[ \t]*=[ \t]*[\"']?(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_\w{22,}|npm_[A-Za-z0-9]{36}|glpat-[\w-]{20,}|xox[abp]-[\w-]{20,}|hf_[A-Za-z0-9]{30,}|sk-(?=[\w-]*\d)[\w-]{24,}|sk_live_\w{20,}|AKIA[A-Z0-9]{16}|AIza[\w-]{35}))''',
         fix='Keep real keys in a password manager and load them when needed (op run, or the security command)',
         source='https://www.stepsecurity.io/blog/litellm-credential-stealer-hidden-in-pypi-wheel'),
    dict(id='shell-history', name='Secrets in shell history', room='Shell', look='text', count='match', level='open',
         at=['~/.zsh_history',
             '~/.bash_history'],
         pattern=r'''\b(gh[pousr]_[A-Za-z0-9]{36}|github_pat_\w{22,}|npm_[A-Za-z0-9]{36}|glpat-[\w-]{20,}|xox[abp]-[\w-]{20,}|hf_[A-Za-z0-9]{30,}|sk-(?=[\w-]*\d)[\w-]{24,}|sk_live_\w{20,}|AKIA[A-Z0-9]{16}|AIza[\w-]{35})|\bexport\s+[A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|API_?KEY)[A-Z0-9_]*=[\"']?(?!(?i:your|change|example|xxx|test|dummy|todo|placeholder)|[\"'$<{#])([^\s\"';]{8,})''',
         fix='Make new keys, then delete those lines. Type a space first and set HIST_IGNORE_SPACE next time',
         source='https://github.com/BerriAI/litellm/issues/24512'),
    dict(id='shell-startup', name='Secrets in shell startup files', room='Shell', look='text', count='match', level='open',
         at=['~/.zshrc',
             '~/.zprofile',
             '~/.zshenv',
             '~/.bashrc',
             '~/.bash_profile',
             '~/.profile'],
         pattern=r'''(?m)^[ \t]*export\s+[A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|API_?KEY)[A-Z0-9_]*=[\"']?(?!(?i:your|change|example|xxx|test|dummy|todo|placeholder)|[\"'$<{#])([^\s\"';]{8,})''',
         fix='Every program you start gets these. Load a key only in the project that needs it',
         source='https://www.zscaler.com/blogs/security-research/claudefix-shared-claude-chats-meet-clickfix'),
    dict(id='chrome-family', name='Chrome, Edge, Brave sessions', room='Browser', look='exists', count='file', level='system',
         at=['~/Library/Application Support/Google/Chrome/*/Cookies',
             '~/Library/Application Support/Google/Chrome/*/Network/Cookies',
             '~/Library/Application Support/Microsoft Edge/*/Cookies',
             '~/Library/Application Support/Microsoft Edge/*/Network/Cookies',
             '~/Library/Application Support/BraveSoftware/Brave-Browser/*/Cookies',
             '~/Library/Application Support/BraveSoftware/Brave-Browser/*/Network/Cookies'],
         fix='macOS asks before another program gets the key. Say no to a question you did not expect',
         source='https://research.jfrog.com/post/ghostclaw-unmasked/'),
    dict(id='firefox-cookies', name='Firefox sessions', room='Browser', look='exists', count='file', level='open',
         at=['~/Library/Application Support/Firefox/Profiles/*/cookies.sqlite'],
         fix='No lock exists. Sign out of important sites and let Firefox delete cookies when it closes',
         source='https://research.jfrog.com/post/leaderboardcoup-skills-sh-campaign-windows-infostealer/'),
    dict(id='firefox-passwords', name='Firefox saved passwords', room='Browser', look='exists', count='file', level='open',
         at=['~/Library/Application Support/Firefox/Profiles/*/logins.json'],
         fix='Settings, Privacy and Security, Use a Primary Password. This tool cannot see if you have one',
         source='https://www.welivesecurity.com/en/eset-research/deceptivedevelopment-targets-freelance-developers/'),
    dict(id='solana', name='Solana key', room='Wallets', look='text', count='file', level='open',
         at=['~/.config/solana/id.json'],
         pattern=r'^\s*\[\s*\d+\s*,',
         fix='Keep only small change here. Use a hardware wallet for the rest',
         source='https://research.jfrog.com/post/ghostclaw-unmasked/'),
    dict(id='wallet-apps', name='Wallet apps', room='Wallets', look='exists', count='file', level='passphrase',
         at=['~/Library/Application Support/Exodus/exodus.wallet',
             '~/.electrum/wallets/*'],
         fix='Set a long password in the app. This tool cannot see if you have one',
         source='https://research.jfrog.com/post/ghostclaw-unmasked/'),
    dict(id='wallet-extensions', name='MetaMask wallets', room='Wallets', look='exists', count='file', level='passphrase',
         at=['~/Library/Application Support/Google/Chrome/*/Local Extension Settings/nkbihfbeogaeaoehlefnkodbefgpgknn',
             '~/Library/Application Support/BraveSoftware/Brave-Browser/*/Local Extension Settings/nkbihfbeogaeaoehlefnkodbefgpgknn'],
         fix='Your wallet password is the only lock. Make it long and use it nowhere else',
         source='https://www.welivesecurity.com/en/eset-research/deceptivedevelopment-targets-freelance-developers/'),
]
# PLACES END


# ---------------------------------------------------------------------------------------------------------
# 2. The proof
# ---------------------------------------------------------------------------------------------------------
def refused(action):
    """True when macOS itself said 'Operation not permitted'. Being offline gives another error."""
    try:
        action()
    except OSError as e:
        return e.errno == errno.EPERM
    return False


def try_to_send():
    import socket  # the only use of the network in this file: a call that must fail
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1)
    try:
        s.connect(("192.0.2.1", 443))  # an address reserved for examples (RFC 5737). Nobody lives there
    finally:
        s.close()


def try_to_write():
    path = os.path.join(os.path.expanduser("~"), ".ten-second-burglar-test-%d" % os.getpid())
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    os.unlink(path)  # only reached without a sandbox


# ---------------------------------------------------------------------------------------------------------
# 3. The homes
# ---------------------------------------------------------------------------------------------------------
class RealHome:
    """Your home folder. Read only."""
    # Folders where macOS asks for permission, or that are big and hold no projects
    SKIP_TOP = {"Library", "Documents", "Desktop", "Downloads", "Pictures", "Movies", "Music", "Public", "Applications"}
    SKIP = {"node_modules", "venv", "site-packages", "vendor", "Pods", "DerivedData", "__pycache__"}

    def __init__(self):
        self.root = os.path.expanduser("~")
        self.refused = 0      # files and folders macOS did not let us read
        self.folders = 0      # folders seen while looking for .env files
        self.finished = True  # False when the ten seconds ran out

    def find(self, pattern):
        seen, out = set(), []
        for path in sorted(glob.glob(glob.escape(self.root) + pattern[1:])):
            try:
                s = os.stat(path)
            except OSError:
                continue
            if (s.st_dev, s.st_ino) not in seen:  # two names for one file count once
                seen.add((s.st_dev, s.st_ino))
                out.append(path)
        return out

    def read(self, path, limit=BIG):
        try:
            if not stat.S_ISREG(os.stat(path).st_mode):
                return b""
            with open(path, "rb", buffering=0) as f:
                return f.read(limit)
        except FileNotFoundError:
            return b""
        except OSError:
            self.refused += 1
            return b""

    def env_files(self, left, tick):
        """Every .env file in your projects, nearest folders first, until the time is up."""
        disk = os.stat(self.root).st_dev
        todo = collections.deque([(self.root, 0)])
        while todo:
            if left() <= 0:
                self.finished = False
                return
            folder, depth = todo.popleft()
            self.folders += 1
            tick()
            try:
                entries = sorted(os.scandir(folder), key=lambda e: e.name)
            except OSError:
                self.refused += 1
                continue
            for e in entries:
                try:
                    if e.is_dir(follow_symlinks=False):
                        hidden = e.name.startswith(".") or e.name in self.SKIP or (depth == 0 and e.name in self.SKIP_TOP)
                        if not hidden and depth < 6 and e.stat(follow_symlinks=False).st_dev == disk:
                            todo.append((e.path, depth + 1))
                    elif is_env_file(e.name) and e.is_file():
                        yield e.path
                except OSError:
                    self.refused += 1


class DemoHome:
    """A made-up home that exists only in memory. Every key in it is fake."""

    def __init__(self, files):
        self.root, self.files = "~", files
        self.refused, self.folders, self.finished = 0, 0, True

    def find(self, pattern):
        return sorted(p for p in self.files if fnmatch.fnmatchcase(p, pattern))

    def read(self, path, limit=BIG):
        return self.files[path][:limit]

    def env_files(self, left, tick):
        for path in sorted(self.files):
            if is_env_file(path.rsplit("/", 1)[-1]):
                self.folders += 1
                yield path


def is_env_file(name):
    if name != ".env" and not name.startswith(".env."):
        return False
    return not re.search(r"example|sample|template|dist|default", name)


def fake_key(cipher):
    """The first bytes of an OpenSSH key file and nothing after them. It opens no door."""
    word = lambda b: len(b).to_bytes(4, "big") + b
    blob = b"openssh-key-v1\0" + word(cipher) + word(b"none") + word(b"") + bytes([0, 0, 0, 1]) + word(word(b"ssh-ed25519") + word(bytes(32)))
    return b"-----BEGIN OPENSSH PRIVATE KEY-----\n" + base64.b64encode(blob) + b"\n"


def demo_files(after):
    """The demo home before and after the fixes."""
    fake, app = b"FAKE-NOT-A-REAL-KEY", "~/Library/Application Support/"
    files = {
        "~/.ssh/id_ed25519": fake_key(b"aes256-ctr" if after else b"none"),
        "~/.ssh/id_old_server": fake_key(b"aes256-ctr" if after else b"none"),
        "~/.ssh/id_backup": fake_key(b"aes256-ctr"),
        "~/Library/Keychains/login.keychain-db": b"-",
        app + "Google/Chrome/Default/Cookies": b"-",
        app + "Firefox/Profiles/demo.default/cookies.sqlite": b"-",
        app + "Exodus/exodus.wallet": b"-",
        "~/code/shop/.env.example": b"PAYMENT_SECRET=your-key-here\n",
        "~/code/shop/.env": b"PORT=3000\nPAYMENT_SECRET=" + fake,
    }
    if not after:
        files.update({
            "~/.npmrc": b"//registry.npmjs.org/:_authToken=" + fake,
            "~/.git-credentials": b"https://demo:" + fake + b"@git.example\n",
            "~/.aws/credentials": b"[default]\naws_secret_access_key = " + fake + b"\n[old]\naws_secret_access_key = OLD-" + fake,
            "~/.docker/config.json": b'{"auths": {"registry.example": {"auth": "' + fake + b'"}}}',
            "~/.codex/auth.json": b'{"tokens": {"refresh_token": "' + fake + b'"}}',
            "~/.cursor/mcp.json": b'{"mcpServers": {"demo": {"env": {"DEMO_API_KEY": "' + fake + b'"}}}}',
            "~/.zsh_history": b"ls\nexport DEMO_TOKEN=" + fake + b"\n",
            "~/.zshrc": b"export DEMO_API_KEY=" + fake + b"\n",
        })
        for name in ("blog", "bot", "api", "old-api", "scraper", "game", "school", "test-app"):
            files["~/code/%s/.env" % name] = b"DEMO_API_KEY=" + fake
    return files


# ---------------------------------------------------------------------------------------------------------
# 4. The search
# ---------------------------------------------------------------------------------------------------------
def ssh_level(head):
    """open, passphrase, or None when this is not a private key."""
    lines = head.replace(b"\r", b"").split(b"\n")
    if not re.match(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----", lines[0]):
        return None
    if b"OPENSSH" not in lines[0]:  # older formats say ENCRYPTED in plain words
        return PASS if b"ENCRYPTED" in head else OPEN
    text = b"".join(lines[1:])
    try:
        blob = base64.b64decode(text[:len(text) // 4 * 4])
    except ValueError:  # a damaged file. ssh-keygen cannot use it either
        return None
    if not blob.startswith(b"openssh-key-v1\0"):
        return None
    size = int.from_bytes(blob[15:19], "big")
    hardware = b"sk-ssh" in blob or b"sk-ecdsa" in blob  # useless without the small USB key
    return OPEN if blob[19:19 + size] == b"none" and not hardware else PASS


def look(place, home, left, tick):
    """All finds of one place as (path, level, how many). What was matched stays in here and is dropped at the end."""
    finds, known = [], set()  # `known` makes the same key count once, for example when you typed it five times
    if place["look"] == "envfiles":
        paths = home.env_files(left, tick)
    else:
        paths = [p for pattern in place["at"] for p in home.find(pattern)]
    for path in paths:
        if place["look"] == "exists":
            finds.append((path, place["level"], 1))
        elif place["look"] == "sshkey":
            level = ssh_level(home.read(path, SSH_HEAD))
            if level:
                finds.append((path, level, 1))
        else:
            found = {m.group(m.lastindex or 0) for m in re.finditer(place["pattern"].encode(), home.read(path))}
            n = min(1, len(found)) if place["count"] == "file" else len(found - known)
            known |= found
            if n:
                finds.append((path, place["level"], n))
    return finds


def count(finds, level=None):
    return sum(n for _, l, n in finds if level in (None, l))


# ---------------------------------------------------------------------------------------------------------
# 5. The picture
# ---------------------------------------------------------------------------------------------------------
TONES = {"open": "38;5;203", "locked": "38;5;78", "dim": "2", "bold": "1", "man": "38;5;221"}


class Screen:
    def __init__(self):
        self.live = sys.stdout.isatty() and os.environ.get("TERM") != "dumb"
        self.color = self.live and "NO_COLOR" not in os.environ
        self.width = max(40, min(shutil.get_terminal_size((80, 24)).columns, 80))
        self.drawn = 0

    def paint(self, text, tone):
        return "\033[%sm%s\033[0m" % (TONES[tone], text) if self.color and tone else text

    def line(self, text="", tone=None):
        print(self.paint(text, tone))

    def para(self, text, indent=2, tone=None, first=None):
        for i, row in enumerate(textwrap.wrap(text, self.width - indent - 1, break_on_hyphens=False)):
            print((first if first and i == 0 else " " * indent) + self.paint(row, tone))

    def redraw(self, lines):
        """Draw over the last picture. Only used in a real terminal."""
        if self.drawn:
            sys.stdout.write("\033[%dA" % self.drawn)
        sys.stdout.write("".join("\r\033[K" + l + "\n" for l in lines))
        sys.stdout.flush()
        self.drawn = len(lines)


def totals(results, room):
    rows = [f for p in PLACES if p["room"] == room and p["id"] in results for f in [results[p["id"]]]]
    opened = sum(count(f, OPEN) for f in rows)
    return opened, sum(count(f) for f in rows) - opened


def room_words(results, room, done, before):
    """Three short texts for one room: what lies open, what is locked, what was open before."""
    opened, locked = totals(results, room)
    was = before.get(room, 0) if before else 0
    if not done:
        return ("...", "dim"), ("", None), ("", None)
    first = ("%d open" % opened, "open") if opened else ("none open", "locked")
    return first, ("%d locked" % locked if locked else "", "locked"), ("was %d" % was if before and was != opened else "", "dim")


def house(s, results, done, now=None, before=None):
    """The house with its eight rooms. `done` holds the rooms already searched, `now` is where the burglar is."""
    if s.width < 66:
        out = []
        for room in ROOMS:
            words = room_words(results, room, room in done, before)
            out.append("  " + room.ljust(10) + ", ".join(s.paint(text, tone) for text, tone in words if text))
        return out
    wall = "  +" + ("-" * 14 + "+") * 4
    out = [" " * 49 + "__", " " * 11 + "_" * 38 + "|  |___", " " * 9 + ".'" + " " * 43 + "'.", "  " + "_" * 5 + ".'" + "_" * 47 + "'." + "_" * 5, wall]
    for floor in (ROOMS[:4], ROOMS[4:]):
        rows = [[] for _ in range(4)]
        for room in floor:
            opened, locked, was = room_words(results, room, room in done, before)
            for row, (text, t) in zip(rows, ((room, "bold"), opened, locked, ("(o_o)&", "man") if room == now else was)):
                row.append(" " + s.paint(text, t) + " " * (13 - len(text)))
        out += ["  |" + "|".join(r) + "|" for r in rows] + [wall]
    return out


def bar(s, words, share):
    size = min(40, s.width - 24)
    part = min(size, int(share * size))
    return "  " + words + "  " + s.paint("[" + "#" * part + "-" * (size - part) + "]", "dim")


def clean(path, root):
    """A path that is safe to print: no home folder name, no control characters."""
    path = "~" + path[len(root):] if path.startswith(root) else path
    return "".join(c if c.isprintable() else "?" for c in path)


def search(s, home, show, slow=0.0, before=None):
    """Go through all places in ten seconds. `slow` is the pause per place that makes the demo easy to follow.

    A real home gets a clock with the measured time. The demo gets a count of places, because its pauses are not work.
    """
    results, done, start, drawn = {}, [], time.monotonic(), [0.0]
    spent = lambda: time.monotonic() - start

    def top():
        if isinstance(home, DemoHome):
            return bar(s, "place %2d of %d" % (len(results), len(PLACES)), len(results) / len(PLACES))
        return bar(s, "clock %4.1f s" % min(spent(), TEN_SECONDS), spent() / TEN_SECONDS)

    def tick(room, force=False):
        if show and s.live and (force or time.monotonic() - drawn[0] > .1):
            drawn[0] = time.monotonic()
            s.redraw([top(), ""] + house(s, results, done, room, before))

    # The slow place, .env files, comes last so that a big disk cannot hide the quick finds.
    for place in sorted(PLACES, key=lambda p: p["look"] == "envfiles"):
        tick(place["room"], True)
        results[place["id"]] = look(place, home, lambda: TEN_SECONDS - (time.monotonic() - start), lambda: tick(place["room"]))
        if all(p["id"] in results for p in PLACES if p["room"] == place["room"]):
            done.append(place["room"])
        if slow and s.live:
            time.sleep(slow)
    lines = [top(), ""] + house(s, results, done, None, before)
    if show and s.live:
        s.redraw(lines)
    elif show:
        print("\n".join(lines))
    s.drawn = 0
    return results, spent()


def grand_total(results):
    opened = sum(count(f, OPEN) for f in results.values())
    return opened, sum(count(f) for f in results.values()) - opened


def sentence(s, results):
    opened, locked = grand_total(results)
    s.line()
    s.para("%d thing%s open. %d %s locked." % (opened, " lies" if opened == 1 else "s lie", locked, "is" if locked == 1 else "are"), tone="open" if opened else "locked")


def fixes(s, results, home, where):
    """What lies open and how to lock it, then what is locked already."""
    n = 0
    for p in PLACES:
        finds = results[p["id"]]
        if not count(finds, OPEN):
            continue
        if n == 0:
            s.line()
            s.line("  How to lock it", "bold")
        n += 1
        s.line()
        s.para("%s: %d open" % (p["name"], count(finds, OPEN)), 6, "open", "  %2d  " % n)
        s.para("Fix: " + p["fix"], 6)
        if where:
            for path, level, _ in finds:
                if level == OPEN:
                    s.line("      " + clean(path, home.root), "dim")
        elif p["look"] != "envfiles":
            s.para("In " + ", ".join(sorted({clean(a, home.root).split("/*")[0] for a in p["at"] if home.find(a)})), 6, "dim")
    for level, words in ((PASS, "Locked by a passphrase or password"), (SYSTEM, "Locked by macOS")):
        rows = ["%s: %d" % (p["name"], count(results[p["id"]], level)) for p in PLACES if count(results[p["id"]], level)]
        if rows:
            s.line()
            s.line("  " + words, "bold")
            s.para("; ".join(rows) + ".", 2)


def notes(s, home):
    s.line()
    if not home.finished:
        s.para("The ten seconds ran out after %s project folders, so there may be more .env files." % format(home.folders, ","))
    if home.refused:
        s.para("%d files or folders could not be read. They are not counted." % home.refused)
    s.para("This does not look for malware, and zero open does not mean safe. Old keys count too: it cannot know if they still work.", tone="dim")


def as_json(results, home, spent, demo):
    return {"tool": "ten-second-burglar", "version": VERSION, "demo": demo, "seconds": round(spent, 1), "finished": home.finished, "not_readable": home.refused,
            "places": {p["id"]: {level: count(results[p["id"]], level) for level in (OPEN, PASS, SYSTEM)} for p in PLACES}}


def open_by_room(path):
    """Read a file made with --json and give the open finds per room."""
    with open(path, encoding="utf-8") as f:
        saved = json.load(f)["places"]
    return {room: sum(int(saved.get(p["id"], {}).get(OPEN, 0)) for p in PLACES if p["room"] == room) for room in ROOMS}


def run_demo(s, quick):
    s.para("Demo home, fake keys. Your own files are not looked at.", tone="man")
    s.line()
    slow = 0 if quick else .17
    home = DemoHome(demo_files(False))
    results, _ = search(s, home, True, slow)
    sentence(s, results)
    if slow and s.live:
        time.sleep(2)
    fixes(s, results, home, False)
    s.line()
    s.line("  The same house after the fixes", "bold")
    s.line()
    before = {room: totals(results, room)[0] for room in ROOMS}
    after, _ = search(s, DemoHome(demo_files(True)), True, slow / 3, before)
    sentence(s, after)
    s.line()
    s.para("Your own home: ./ten-second-burglar --real", tone="bold")


def list_places(s):
    for p in PLACES:
        s.line()
        s.line("  %s (%s)" % (p["name"], p["room"]), "bold")
        s.para("looks at: " + ", ".join(p["at"]), 4)
        s.para({"sshkey": "reads the first %d bytes of each file" % SSH_HEAD, "exists": "sees that the file is there, never opens it"}.get(p["look"], "opens the file and counts"), 4)
        s.para("fix: " + p["fix"], 4)
        s.line("    named in: " + p["source"], "dim")


def main():
    a = argparse.ArgumentParser(prog="ten-second-burglar", description="See what one bad package could take from your laptop. Without options it shows a made-up demo home.")
    a.add_argument("--real", action="store_true", help="look at your own home folder")
    a.add_argument("--where", action="store_true", help="with --real: also name the files. Do not share that output")
    a.add_argument("--house", action="store_true", help="with --real: only the house with its counts")
    a.add_argument("--json", action="store_true", help="with --real: counts for scripts, or to keep: --real --json > before.json")
    a.add_argument("--before", metavar="FILE", help="with --real: compare with counts you kept")
    a.add_argument("--quick", action="store_true", help="the demo without pauses")
    a.add_argument("--places", action="store_true", help="list every place, what is read there, and who reported it")
    a.add_argument("--version", action="version", version=VERSION)
    o = a.parse_args()
    s = Screen()
    if o.places:
        return list_places(s)
    if (o.where or o.house or o.json or o.before) and not o.real:
        a.error("this option needs --real")
    before = None
    if o.before:
        try:
            before = open_by_room(o.before)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            a.error("the file for --before could not be read. Make it with --real --json, and do not keep it in Desktop, Documents or Downloads")

    if not (refused(try_to_send) and refused(try_to_write)):
        sys.exit("\n  The sandbox is not on, so nothing was searched.\n  Start this with ./ten-second-burglar and not with python3.\n")
    if not o.json:
        s.line()
        s.line("  ten-second-burglar", "bold")
        s.para("network  blocked. A test connection was refused by macOS", tone="locked")
        s.para("writes   blocked. A test file was refused by macOS", tone="locked")
        s.line()
    if not o.real:
        run_demo(s, o.quick)
    else:
        home = RealHome()
        results, spent = search(s, home, not o.json, before=before)
        if o.json:
            return print(json.dumps(as_json(results, home, spent, False), indent=1))
        sentence(s, results)
        if not o.house:
            fixes(s, results, home, o.where)
        notes(s, home)
    s.line()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\n  Stopped.")
    except Exception as e:  # no traceback: it would show your folder names, and an error text could hold a piece of a file
        t = e.__traceback__
        while t.tb_next and t.tb_next.tb_frame.f_code.co_filename == __file__:
            t = t.tb_next
        sys.exit("\n  Stopped by a mistake in this program: %s in line %d. Please report it.\n" % (type(e).__name__, t.tb_lineno))
