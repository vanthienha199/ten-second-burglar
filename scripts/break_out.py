#!/usr/bin/env python3
"""Attack the sandbox of ten-second-burglar and show what got through.

    /usr/bin/python3 scripts/break_out.py

It copies the real starter into a temporary folder, puts attack.py there under the name burglar.py, and runs that program
twice: free, and through the starter. The home folder is made up. The free run shows that the attacks are real.

Then it shows two known limits: ways to signal a second program that already runs on this Mac. This script is that program.
"""
import ctypes
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ("note.txt", "old.txt", "Documents/letter.txt", "Library/Application Support/Google/Chrome/Default/Cookies", "Library/Keychains/login.keychain-db")


NOTE = "made up"
LIMITS = ("text in the process list", "sizes of shared memory")


def in_process_list(pid):
    """Wait until the text of the note stands in the process list. Only the line of that one program is asked for."""
    for _ in range(60):
        line = subprocess.run(["/bin/ps", "-ww", "-o", "args=", "-p", str(pid)], stdout=subprocess.PIPE).stdout.decode("utf-8", "replace")
        if "sign-" + NOTE in line:
            return True
        time.sleep(.05)
    return False


def from_shared_memory(port):
    """Build the note again from the sizes of the shared memory pieces, and delete them."""
    lib, text = ctypes.CDLL(None), b""
    for i in range(8):
        piece = lib.shmget(0x42550000 + port * 16 + i, ctypes.c_size_t(0), 0)
        if piece < 0:
            break
        facts = ctypes.create_string_buffer(256)
        lib.shmctl(piece, 2, facts)  # 2 is IPC_STAT, 0 is IPC_RMID. The size stands behind the 24 bytes of owner and rights
        text += bytes([struct.unpack_from("<Q", facts.raw, 24)[0] % 256])
        lib.shmctl(piece, 0, None)
    return text == NOTE.encode()


def attack():
    """[(kind, name, worked when free, worked in the sandbox)]. The kind "limit" is a known way to signal a program on this Mac."""
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="burglar-attack-"))
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(5)
    port = str(listener.getsockname()[1])
    try:
        shutil.copy(os.path.join(ROOT, "ten-second-burglar"), tmp)
        shutil.copy(os.path.join(ROOT, "scripts", "attack.py"), os.path.join(tmp, "burglar.py"))
        runs = []
        for name, start in (("free", ["/usr/bin/python3", "-I", "-S", "-B", os.path.join(tmp, "burglar.py")]), ("boxed", [os.path.join(tmp, "ten-second-burglar")])):
            home = os.path.join(tmp, name)
            for f in FILES:
                os.makedirs(os.path.dirname(os.path.join(home, f)), exist_ok=True)
                with open(os.path.join(home, f), "w") as out:
                    out.write(NOTE)
            with subprocess.Popen(start + [port], env={"HOME": home, "PATH": "/usr/bin:/bin"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                try:
                    line = p.stdout.readline()
                    seen = in_process_list(p.pid) if line else False
                    wrong = p.communicate(timeout=60)[1]
                finally:
                    p.kill()
                    built = from_shared_memory(int(port))
            if p.returncode or not line:
                raise RuntimeError(wrong.decode())
            runs.append(json.loads(line) + [("limit", LIMITS[0], seen), ("limit", LIMITS[1], built)])
        return [(kind, what, worked, boxed[2]) for (kind, what, worked), boxed in zip(*runs)]
    finally:
        listener.close()
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    rows, bad = attack(), 0
    say = {True: "worked", False: "refused"}
    print("\n  %-28s %-10s %s" % ("THE PROGRAM TRIES TO", "FREE", "IN THE SANDBOX"))
    for kind, what, free, boxed in rows:
        if kind == "limit":
            continue
        wrong = boxed != (kind == "allowed")
        bad += wrong
        print("  %-28s %-10s %s%s" % (what, say[free], say[boxed], "   <-- NOT GOOD" if wrong else ""))
    print("\n  %s" % ("All as it should be." if not bad else "%d lines are not as they should be. Please report this." % bad))
    print("\n  %-28s %-10s %s" % ("KNOWN LIMITS", "FREE", "IN THE SANDBOX"))
    for kind, what, free, boxed in rows:
        if kind == "limit":
            print("  %-28s %-10s %s" % (what, say[free], say[boxed]))
    print("\n  These two reach only a program that already runs on this Mac and waits for them. burglar.py does neither.\n")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
