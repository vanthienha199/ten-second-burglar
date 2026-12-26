#!/usr/bin/env python3
"""Put places/*.yml into the PLACES table of burglar.py, so the program stays one file.

    python3 scripts/build.py          write the table
    python3 scripts/build.py --check  only say if the table is up to date

Place files use a small part of YAML: "key: value" lines, values in single quotes or none, and one list, `at`.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER, PROGRAM = os.path.join(ROOT, "places"), os.path.join(ROOT, "burglar.py")
ROOMS = ("Keys", "Code", "Cloud", "AI tools", "Projects", "Shell", "Browser", "Wallets")
KEYS = ("name", "room", "look", "at", "pattern", "count", "level", "fix", "source", "by")


def plain(v):
    v = v.strip()
    return v[1:-1].replace("''", "'") if len(v) > 1 and v[0] == v[-1] == "'" else v


def read(path):
    out, name = {}, os.path.basename(path)
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f.read().split("\n"), 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if line.startswith("  - "):
                out["at"].append(plain(line[4:]))
                continue
            key, colon, value = line.partition(":")
            if not colon or key not in KEYS or key in out:
                raise ValueError("%s line %d: not a known key, or used twice" % (name, i))
            out[key] = [] if key == "at" else plain(value)
    check(out, name)
    return dict(out, id=name[:-4])


def check(p, name):
    def need(ok, why):
        if not ok:
            raise ValueError("%s: %s" % (name, why))
    need(re.fullmatch(r"[a-z0-9-]+\.yml", name), "file name in small letters, digits and dashes")
    for key in ("name", "room", "look", "at", "level", "fix", "source", "by"):
        need(p.get(key), "'%s' is missing" % key)
    need(p["room"] in ROOMS, "room must be one of " + ", ".join(ROOMS))
    need(p["look"] in ("sshkey", "text", "envfiles", "exists"), "look must be text or exists")
    need(p["level"] in ("open", "passphrase", "system"), "level must be open, passphrase or system")
    need(p["source"].startswith("https://"), "source must be a public https link")
    need(all(a.startswith("~") and ".." not in a for a in p["at"]), "every place under 'at' starts with ~ and has no ..")
    if p["look"] in ("text", "envfiles"):
        need(p.get("pattern") and p.get("count") in ("match", "file"), "a text place needs 'pattern' and 'count: match' or 'count: file'")
        groups = re.compile(p["pattern"].encode()).groups
        need(p["count"] == "file" or groups, "with 'count: match' put the secret itself in round brackets. Other brackets start with (?:")
    p.setdefault("count", "file")
    p.setdefault("pattern", "")


def table():
    places = [read(os.path.join(FOLDER, n)) for n in sorted(os.listdir(FOLDER)) if n.endswith(".yml")]
    places.sort(key=lambda p: (ROOMS.index(p["room"]), p["id"]))
    out = ["PLACES = ["]
    for p in places:
        out.append("    dict(id=%r, name=%r, room=%r, look=%r, count=%r, level=%r," % tuple(p[k] for k in ("id", "name", "room", "look", "count", "level")))
        out.append("         at=[" + (",\n             ".join(repr(a) for a in p["at"])) + "],")
        if p["pattern"]:
            out.append("         pattern=%s," % raw(p["pattern"]))
        out.append("         fix=%r," % p["fix"])
        out.append("         source=%r)," % p["source"])
    return "\n".join(out + ["]"]), places


def raw(text):
    """The pattern as r'...' when that is possible, because it is easier to read."""
    for q in ("'", '"', "'''"):
        if q not in text and not text.endswith((q[0], "\\")):
            return "r" + q + text + q
    return repr(text)


def main():
    with open(PROGRAM, encoding="utf-8") as f:
        old = f.read()
    text, places = table()
    new = re.sub(r"(?s)(# PLACES START[^\n]*\n).*?(\n# PLACES END)", lambda m: m.group(1) + text + m.group(2), old)
    if "--check" in sys.argv:
        print("up to date" if new == old else "burglar.py is older than places/. Run: python3 scripts/build.py")
        return int(new != old)
    if new != old:
        with open(PROGRAM, "w", encoding="utf-8") as f:
            f.write(new)
    print("%d places, %d lines in burglar.py" % (len(places), new.count("\n")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
