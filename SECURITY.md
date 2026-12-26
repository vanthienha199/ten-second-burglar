# Security

**Found a hole?** Please use [a private report](https://github.com/vanthienha199/ten-second-burglar/security/advisories/new) and not a public issue. Never send a real key. This is a small project without a bounty.

These count as holes:

- A secret, or a part of one, in any output
- A way for `burglar.py` to send, write, or open a closed file while it runs under `ten-second-burglar`
- A file name or a file content that makes the program do something else than count

## What the box allows

The rules are in [ten-second-burglar](ten-second-burglar). They deny everything and then allow three things: start a program from Apple's developer tools (that is where Python is, and `fork` stays closed), ask for system facts such as the number of processors, and read files. Reading is closed again for Desktop, Documents, Downloads, iCloud Drive and app containers (`~/Library/Containers` and `Group Containers`).

These files can be seen but not opened: the Keychain, the wallet apps Exodus and Electrum, and the browsers Chrome, Edge, Brave, Firefox, Safari, Arc, Chromium, Vivaldi and Opera. Other browsers and wallets are not on the list. `burglar.py` does not open them, but the box would allow it. The same is true for the folders of other apps in `~/Library/Application Support`. One place there is read on purpose: the settings file of Claude Desktop.

The program starts with an empty environment, so it does not see keys you keep there. It loads no Python packages except the standard library.

## What the box cannot do

- It cannot protect you from a changed copy. If somebody changes `ten-second-burglar` itself, the rules are gone. Read both files, and get them from this repository.
- It cannot stop every signal to a program that already runs on the same Mac. Two ways are known. A bad program could start Python again with a text as its argument, and the process list shows that text. Or it could make pieces of shared memory whose sizes spell a text. `scripts/break_out.py` shows both. Nothing leaves the Mac by this alone: a second bad program must already be there, and that one could read your files itself. `burglar.py` does neither. A new way of this kind is welcome as a normal issue.
- It does not hide the output. If you run this inside an AI agent or a build server, they see the text. `--where` prints file names.
- It trusts macOS and Apple's Python.
