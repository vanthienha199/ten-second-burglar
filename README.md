# ten-second-burglar

English · [简体中文](README.zh-CN.md)

**See what one bad package could take from your Mac: it counts the keys that lie open, takes nothing, and says how to lock each one.** Mac only.

In March 2026 a bad release of a well known Python package [collected SSH keys, cloud keys and shell history](https://github.com/BerriAI/litellm/issues/24512). [gitleaks](https://github.com/gitleaks/gitleaks) looks for keys in code. This counts the keys that lie open on your Mac for any package you install.

![A house with eight rooms, drawn in a terminal. In this made-up home 21 things lie open and 4 are locked](assets/hero.png)

The picture is the real program with its built-in made-up home and fake keys. Check it on your Mac: the run ends with 21 things open before the fixes and 2 after.

In 21 seconds:

https://github.com/user-attachments/assets/44e92d66-8224-4cac-baca-f661eb10c94e

If this is useful to you, a star helps other people find it.

## Try it

You need a Mac with Apple's command line tools. They bring `git` and Python. If you do not have them, run `xcode-select --install` first. Nothing else gets installed. It does not work on Linux or Windows.

```bash
git clone https://github.com/vanthienha199/ten-second-burglar && cd ten-second-burglar && ./ten-second-burglar
```

![The demo: a small burglar walks through the eight rooms of the house. 21 things lie open in the made-up home, and 2 after the fixes](assets/demo.gif)

That is the demo, recorded by [scripts/demo.py](scripts/demo.py). It looks at none of your files. When you trust it:

```bash
./ten-second-burglar --real
```

The demo shows no time, because its pauses are made for watching. `--real` shows a measured clock.

Run it again after each new tool you install: [`--before`](#use) shows what changed.

## Why it matters

Everything you start with `npm install` or `pip install` can read the same files as you. The same is true of any app that runs without Apple's App Sandbox, except where macOS asks you first, such as the Documents folder. This tool goes to such places and only counts.

## Why should you trust it?

You should not, at first. So check:

1. **Read it.** The program is [one file](burglar.py) of about 670 lines, and 160 of them are the list of places. The [starter](ten-second-burglar) has 58 lines.
2. **It runs in a box.** The starter uses the macOS sandbox. The rules begin with "deny everything" and never allow the network or writing. Then the program tries to send and to write. If macOS does not refuse both, it stops.
3. **Attack the box.** `/usr/bin/python3 scripts/break_out.py` puts a bad program in the place of `burglar.py`, with a made-up home. It tries 15 ways to send, write or open a closed file, once free and once in the box. It talks only to your own Mac, plus one name lookup:

```
  THE PROGRAM TRIES TO         FREE       IN THE SANDBOX
  connect over TCP             worked     refused
  start curl                   worked     refused
  open Chrome cookies          worked     refused
  ...
```

So: no network, no file writes, and no other programs except Apple's developer tools. One kind of limit is known, and the script shows two ways of it: a bad program in the box could still signal a second program that already runs on your Mac. `burglar.py` does not. See [SECURITY.md](SECURITY.md#what-the-box-cannot-do).

## Use

| Command | What it does |
|---|---|
| `./ten-second-burglar` | The demo |
| `... --real` | Your home: counts, places and one fix for each find |
| `... --real --where` | Also names the files. Keep that output to yourself |
| `... --real --house` | Only the house with its counts |
| `... --real --json > before.json` | Keep the counts |
| `... --real --before before.json` | Show what changed since then |
| `... --places` | Every place, how it is read, and who reported it |

Fix one thing, run it again, and go on until nothing is open that you do not accept.

`./install.sh` is optional. It copies the two files into `~/.local`, and `./install.sh --remove` deletes them.

## What it reads

29 places in eight rooms: SSH keys, tokens for npm, PyPI, Git and GitHub, cloud and database logins, logins and settings of AI tools (Claude Code, Codex, Cursor, Gemini CLI), `.env` files, shell files, browsers and wallets. Each one has a small file in [places/](places) with a link to a public report that names the place, a file in it, or its program.

- **Text files** such as `.env` are opened. The program must see a secret to count it, and drops it right after.
- **SSH keys:** only the first 120 bytes. In today's key format the secret part starts later.
- **Browsers, wallet apps and the Keychain** are never opened. The program only sees that they exist. For the Keychain, Exodus, Electrum and nine browsers the sandbox refuses it too ([list](SECURITY.md#what-the-box-allows)).

## What it never does

- It never shows, saves or sends a secret, or a part of one. Tests plant fake secrets in every place and search all output for them
- It never tries if a key still works
- It never looks into Desktop, Documents, Downloads, iCloud Drive or app containers, so macOS should not ask you for permission

## How it measures

**Open** means: any program you start can use it right now. **Locked** means that a passphrase or macOS stands in between. A `.env` file or a login file counts once. Elsewhere one key counts once per place, however often it is there.

I compared it with other tools on my Mac (M4, macOS 15.5), with [this script](scripts/second_source.sh):

- **SSH keys:** `ssh-keygen` gave the same answer for every key.
- **AWS file:** `grep` gave the same count. For npm, Git and GitHub both found nothing.
- **`.env` files:** they disagree. A `grep` for the same names found six files more. All six held only `xxx` as the value, and this tool leaves such fillers out.

A run took 3 to 5 seconds. After ten seconds it stops looking for `.env` files and says so. More in [docs/method.md](docs/method.md).

## Limits

- It does **not** look for malware. Zero open does not mean safe.
- It knows 29 places. A key in `notes.txt` stays unseen, and so does a project in Documents. A thief looks there too.
- It cannot tell an old, dead key from a live one, or a test key from a real one.
- A passphrase stops a thief from copying a key, but while the key is loaded, programs you run may still use it.
- Apple calls `sandbox-exec` deprecated. I tested macOS 15.5 only, not 26 or 27. If the box does not start, nothing runs.
- macOS 27 keeps other programs out of the data folders of some apps, Firefox among them ([Mozilla's note](https://bugzilla.mozilla.org/show_bug.cgi?id=2068208)). I have not tested there, so the browser and wallet results may differ.
- It does not start inside another sandbox, which some AI coding tools use. Open a normal terminal.

## Add a place

One small file with a public report and a fix. [How to](CONTRIBUTING.md#add-a-place).

## Questions

**My files are private (mode 600). Is that not enough?** No. It keeps other users out. A package you install runs as you.

**It found something. What first?** If you think you were attacked, make new keys on a clean machine. If not, begin with SSH keys and cloud keys.

**Why does a tool without network import `socket`?** For the one test connection that must fail. It goes to an address reserved for examples.

**Can I run it on a work laptop?** Ask first. Security software may report any program that visits these files.

**Can it tell me what an app already did on my Mac?** No. It shows what lies open now. It does not know which programs read those files, and it does not check any single app.

**Is there something like it?** Yes. [blastradius](https://github.com/howardhsieh/blastradius) also works on Linux and Windows and rates each key, and its demo film uses a fake home too. [gitleaks](https://github.com/gitleaks/gitleaks) searches code. What differs here is the sandbox, and that the fake home is built in and runs first.

**Was AI used to build it?** Yes. One more reason to attack the box yourself.

## Its sister

[nosy-neighbor](https://github.com/vanthienha199/nosy-neighbor) shows what a program can learn about you and the same Mac before macOS asks you anything.

## License

[MIT](LICENSE), Ha Le. Found a hole? See [SECURITY.md](SECURITY.md).
