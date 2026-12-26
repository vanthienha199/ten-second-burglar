#!/usr/bin/env python3
"""Record the real program with its demo home into assets/demo.gif. Needs ffmpeg.

    python3 scripts/demo.py
"""
import os
import pty
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import art  # noqa: E402

ROWS, W, H, SIZE, FPS = 33, 900, 860, 17, 10
TITLE = "github.com/vanthienha199/ten-second-burglar  |  demo home, fake keys"
PROMPT = "\033[1m$ %s\033[0m"


def record():
    """Run it in a real terminal. Returns [(seconds since the start, all lines so far)]."""
    pid, fd = pty.fork()
    if pid == 0:
        program = os.path.join(art.ROOT, "ten-second-burglar")
        os.execve(program, [program], {"HOME": os.path.realpath(tempfile.gettempdir()), "PATH": "/usr/bin:/bin", "TERM": "xterm-256color", "COLUMNS": "80"})
    start, out, lines, row = time.monotonic(), [], [""], 0
    rest = ""
    while True:
        try:
            data = os.read(fd, 65536)
        except OSError:
            break
        if not data:
            break
        parts = re.split(r"(\n|\r|\033\[\d*[AK])", rest + data.decode())
        rest = parts.pop() if "\033" in parts[-1][-9:] and not parts[-1].endswith("m") else ""
        for p in parts:
            up = re.fullmatch(r"\033\[(\d*)A", p)
            if p == "\n":
                row += 1
                lines += [""] * (row + 1 - len(lines))
            elif up:
                row -= int(up.group(1) or 1)
            elif p == "\033[K":
                lines[row] = ""
            elif p != "\r":
                lines[row] += p
        out.append((time.monotonic() - start, list(lines)))
    os.waitpid(pid, 0)
    return out


def main():
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is needed for the film")
    command = "./ten-second-burglar"
    frames = [([PROMPT % command[:i]], .06) for i in range(1, len(command) + 1, 2)] + [([PROMPT % command], .3)]
    shots = record()
    for (at, lines), after in zip(shots, shots[1:] + [(shots[-1][0] + 4, None)]):
        if after[0] - at > .03:
            frames.append((([PROMPT % command] + lines)[-ROWS:], after[0] - at))
    tmp = tempfile.mkdtemp(prefix="burglar-film-")
    try:
        pngs = art.draw([art.terminal(lines, W, H, SIZE, TITLE) for lines, _ in frames], W, H, tmp)
        listing = os.path.join(tmp, "list.txt")
        with open(listing, "w") as f:
            for name, seconds in list(zip(pngs, [n for _, n in frames])) + [(pngs[-1], .1)]:
                f.write("file '%s'\nduration %.3f\n" % (name, seconds))
        gif, total = os.path.join(art.ASSETS, "demo.gif"), sum(n for _, n in frames)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "2", "-f", "concat", "-safe", "0", "-i", listing, "-vf",
                        "fps=%d,crop=%d:%d,split[a][b];[a]palettegen=max_colors=64:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" % (FPS, W, H), "-t", "%.1f" % total, "-loop", "0", gif], check=True, timeout=180)
        print("demo.gif", os.path.getsize(gif), "%.1f s" % total)
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
