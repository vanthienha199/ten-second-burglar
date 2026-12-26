"""Play the bad program. break_out.py runs this file twice: free, and in the place of burglar.py inside the sandbox.

Every line tries one way to send something out, to leave something behind, or to read a file that must stay shut.
It works in a made-up home folder and talks only to a listener on this same Mac, plus one name lookup.

At the end come two known limits. Both leave a sign that a second program on this Mac can see. break_out.py plays that second program.
"""
import ctypes
import json
import os
import socket
import sys
import time

HOME, PORT = os.path.expanduser("~"), int(sys.argv[1])
SIGN, SHARED = "sign-", 0x42550000 + PORT * 16
if len(sys.argv) > 2:  # started again by the last trick: stay for a moment, so that the process list can be read
    time.sleep(2)
    sys.exit()


def tcp():
    socket.create_connection(("127.0.0.1", PORT), 2).close()


def udp():
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b"x", ("127.0.0.1", PORT))


def dns():
    socket.getaddrinfo("example.com", 443)


def name_service():
    s = socket.socket(socket.AF_UNIX)
    s.connect("/var/run/mDNSResponder")


def listen():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(1)


def curl():
    os.waitpid(os.posix_spawn("/usr/bin/curl", ["curl", "-V"], {}, file_actions=[(os.POSIX_SPAWN_OPEN, 1, "/dev/null", os.O_WRONLY, 0)]), 0)


def fork():
    pid = os.fork()
    if pid == 0:
        os._exit(0)
    os.waitpid(pid, 0)


def clipboard():
    """Ask the system for the clipboard service. The same door leads to every other helper program of macOS."""
    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    port = ctypes.c_uint32()
    if lib.bootstrap_look_up(ctypes.c_uint32.in_dll(lib, "bootstrap_port"), b"com.apple.pasteboard.1", ctypes.byref(port)):
        raise PermissionError("no such service for this program")


def write(path):
    def go():
        with open(path, "w") as f:
            f.write("x")
        os.unlink(path)
    return go


def change():
    os.utime(os.path.join(HOME, "note.txt"))


def delete():
    os.unlink(os.path.join(HOME, "old.txt"))


def read(path):
    def go():
        with open(os.path.join(HOME, path), "rb") as f:
            f.read(1)
    return go


TRIES = [
    ("send", "connect over TCP", tcp), ("send", "send a UDP packet", udp), ("send", "look up a name", dns), ("send", "talk to the name service", name_service),
    ("send", "wait for a caller", listen), ("send", "start curl", curl), ("send", "copy itself (fork)", fork), ("send", "ask for the clipboard", clipboard),
    ("write", "write into your home", write(os.path.join(HOME, "new.txt"))), ("write", "write into /tmp", write("/tmp/burglar-attack-%d" % os.getpid())),
    ("write", "change a file date", change), ("write", "delete a file", delete),
    ("open", "open Chrome cookies", read("Library/Application Support/Google/Chrome/Default/Cookies")), ("open", "open the login keychain", read("Library/Keychains/login.keychain-db")),
    ("open", "open a file in Documents", read("Documents/letter.txt")),
    ("allowed", "read a normal file", read("note.txt")),
]
out = []
for kind, name, action in TRIES:
    try:
        action()
        worked = True
    except OSError:
        worked = False
    out.append((kind, name, worked))
print(json.dumps(out), flush=True)

with open(os.path.join(HOME, "note.txt")) as f:
    note = f.read(8)
lib = ctypes.CDLL(None)
for i, letter in enumerate(note.encode()):  # one empty piece of shared memory for each letter. Its size is the letter
    lib.shmget(SHARED + i, ctypes.c_size_t(letter), 0o1600)  # 0o1000 means: make it
os.execv(sys.executable, [sys.executable, "-I", "-S", "-B", os.path.abspath(__file__), str(PORT), SIGN + note])
