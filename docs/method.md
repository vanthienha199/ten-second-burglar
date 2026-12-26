# How it works, and how it was checked

## The three words

- **open**: the file holds a secret that any program of the same user can read and use.
- **passphrase**: the secret is in the file but locked by a passphrase, or by the password of a wallet app. SSH keys that need a small USB key count here too. Wallet apps are never opened, so the tool cannot see if you really set a password.
- **system**: macOS has it locked. Chrome, Edge and Brave lock their cookies with a key in your Keychain. A thief must ask you for a yes or for your Mac password. Real ones [do ask](https://research.jfrog.com/post/ghostclaw-unmasked/), with a window that looks right.

Firefox counts as open. Its cookies are in a plain database, and its saved passwords open without a question unless you set a Primary Password. The tool cannot see if you did.

## What a count means

| Place | One count is |
|---|---|
| SSH keys | one private key file |
| `.env` files, tool logins | one file with at least one secret |
| npm, AWS, Docker, shell history and similar | one different secret. The same key typed five times counts once, also with other spaces, quotes or names around it |
| browsers, wallets, Keychain | one file or folder that exists |

In `.env` files a line counts when its name has a word such as SECRET, TOKEN, PASSWORD or API_KEY and its value has 8 or more characters. It also counts when the value starts like a known key (`sk_live_`, `sk-`, `ghp_`, `AKIA` and a few more), whatever the name is.

These do not count: lines with `#`, values that start like a filler (`your`, `xxx`, `test`, `change`), values that point to another variable, names that end in `_URL`, `_URI` or `MAX_TOKENS`, and names that are public on purpose (`NEXT_PUBLIC_`, `EXPO_PUBLIC_`, `VITE_`, `REACT_APP_`). Shell startup files and the history leave out the same fillers.

So some real secrets are missed: a password that begins with "test", a password inside a `DATABASE_URL`, a secret web address in a `WEBHOOK_URL`, and a key of an unknown kind under a name such as `STRIPE_KEY`. Some lines that are no secret are counted, for example `TOKEN_NAME=production`.

The search for `.env` files goes six folders deep, nearest folders first. It skips hidden folders, `node_modules` and similar, other disks, and the big folders of macOS. Of one file it reads at most 8 MB.

## SSH keys

Of each file in `~/.ssh` the program reads 120 bytes. A key in today's OpenSSH format says there if it is locked (`none` means no passphrase). The secret part starts after the public part, further back. A test makes real ed25519, ecdsa and rsa keys and checks that. In the older PEM formats the secret can start earlier, so there the first bytes of it may be among the 120.

A damaged key file does not count. `ssh-keygen` cannot use it either. But a thief may be able to repair one, so delete such files.

## Compared with a second source

`bash scripts/second_source.sh` on one Mac (M4, macOS 15.5), December 2026:

| What | Second way | Result |
|---|---|---|
| SSH keys, open or locked | `ssh-keygen -y -P ''` | same for every key |
| AWS | `grep` | same count |
| npm, Git, GitHub CLI | `grep` | both found nothing here, so this proves little |
| `.env` files | `find` and `grep` for a word with a long value, or a known key | `grep` found six files more. All six held only `xxx` fillers |

This check also found two mistakes before the first release. An empty `TOKEN=` line ran into the next line and was counted. And one key that was typed five times counted five times.

The other places were checked with made-up files only, because this Mac does not have all those tools, or no simple second way exists.

## The box

`scripts/break_out.py` runs 15 tricks in a made-up home, free and in the box: TCP, UDP, a name lookup, the name service, waiting for a caller, starting curl, fork, the clipboard service, four ways to write or delete, and opening three closed files. Free, all worked. In the box, all were refused. Then it shows two known limits that work in the box too: a text in the process list, and sizes of shared memory. Both need a second program that already runs on the Mac. See [SECURITY.md](../SECURITY.md#what-the-box-cannot-do). A test in a real terminal also checks that the program cannot type into your terminal.

While it ran on the real home, no line of the macOS privacy log named this program or Python, so macOS asked no question for it.

Tested on macOS 15.5 only, with Apple's command line tools and not with the full Xcode.

## Where the list comes from

Each file in `places/` links to one public report that names the place, a file in it, or the program it belongs to. Some reports are about Windows or Linux, where the same program keeps the same file in another folder. The reports were read as text and searched for the names. For shell startup files the report names `.zshrc`. The other five files do the same job for other shells or at login.
