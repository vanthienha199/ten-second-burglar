# Contributing

The most useful things right now:

1. **Add a place** where keys lie open.
2. **Break the box.** Add a new trick to `scripts/attack.py`. Two known limits are in there already. If a new one works inside the sandbox, please report it as [SECURITY.md](SECURITY.md) says.
3. **Try macOS 26 or 27** and tell us what `/usr/bin/python3 scripts/break_out.py` prints.
4. **Tell us when a count was wrong.** Say what kind of file it was. Never paste the file.

## Add a place

Make `places/your-name.yml`:

```yaml
name: npm tokens
room: Code
look: text
at:
  - '~/.npmrc'
pattern: '(?m)^[ \t]*//[^=\s]+:_authToken=(\S{8,})'
count: match
level: open
fix: 'npm logout. Log in again only when you publish'
source: https://example.com/a-public-report
by: Your Name
```

- `room`: Keys, Code, Cloud, AI tools, Projects, Shell, Browser or Wallets
- `look`: `text` counts what the pattern finds. `exists` only sees that the file is there and needs no pattern
- `count`: `match` counts every different secret, `file` counts a file once
- `pattern`: put the secret itself in round brackets, so that the same key in two spellings counts once. Other brackets start with `(?:`
- `level`: `open`, `passphrase`, or `system` when macOS itself has it locked
- `source`: a public report that names this place. We do not list places that nobody has reported yet
- In a value with single quotes, write `''` for one quote

Then:

1. Add a fake secret to `PLANT` in `tests/test_burglar.py`, with a value the pattern must not count too. For `exists`, add the path to `SEEN`.
2. `python3 scripts/build.py` puts the place into `burglar.py`.
3. `/usr/bin/python3 -m unittest`

If the file must never be opened, add its folder to the closed list in `ten-second-burglar` too.

## Rules of the house

- Python 3.9, standard library only. The program stays one file that a person can read in one sitting.
- No new `allow` line in the sandbox rules without a very good reason. A test counts them.
- No secret, no part of a secret and no hash of a secret in any output.
- Never test a key against a live service.
- Never use a real home for a test, a picture or a bug report.
- Plain sentences.

## Work on it

```bash
/usr/bin/python3 -m unittest            # all tests, about 20 seconds
/usr/bin/python3 scripts/break_out.py   # attack the sandbox
bash scripts/second_source.sh           # compare with ssh-keygen, find and grep. Counts only
python3 scripts/art.py                  # draw the pictures again
python3 scripts/demo.py                 # record the film again, needs ffmpeg
```
