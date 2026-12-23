#!/usr/bin/env python3
"""Made-up calls, answered by this diff and by the original: output, errors and exit code have to be the same.

usage: fuzz.py SEED COUNT [files|folders]     DIFF and ORIGINAL name the two programs."""
import os, random, shutil, subprocess, sys, tempfile

OURS = os.path.abspath(os.environ.get("DIFF", "out/diff"))
THEIRS = os.environ.get("ORIGINAL", "/usr/bin/diff")
seed, count = int(sys.argv[1]), int(sys.argv[2])
mode = sys.argv[3] if len(sys.argv) > 3 else "files"
rnd = random.Random(seed)
top = tempfile.mkdtemp(dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
os.chdir(top)
# stands in for the original, to count the calls that go there. /dev/shm may not allow programs
handed_to = tempfile.mkdtemp() + "/handed"
with open(handed_to, "w") as f:
    f.write("#!/bin/sh\necho handed over\nexit 99\n")
os.chmod(handed_to, 0o755)

LINES = [b"a", b"b", b"c", b"", b"", b" ", b"a ", b" a", b"A", b"a  b", b"a b", b"A\tB", b"ab", b"\t", b"x\r", b"\r", b".", b"}",
         b"int f(void)", b"  return 0;", b"_y", b"$z = 1;", b"\xc3\xa9", b"\xff", b"caf\xc3\xa9 x", b"long " * 12, b"foo\vbar", b"\f"]


def text(base=None):
    n = rnd.choice([0, 1, 2, 5, 12, 30])
    few = rnd.sample(LINES, rnd.randint(1, len(LINES)))
    if base is None:
        rows = [rnd.choice(few) for _ in range(n)]
    else:
        rows = base.split(b"\n")
        if rows and rows[-1] == b"":
            rows.pop()
        for _ in range(rnd.randint(0, 5)):
            k = rnd.randint(0, len(rows))
            what = rnd.random()
            if what < 0.4:
                rows.insert(k, rnd.choice(few))
            elif rows and what < 0.7:
                rows.pop(min(k, len(rows) - 1))
            elif rows:
                k = min(k, len(rows) - 1)
                rows[k] = rnd.choice([rows[k].upper(), rows[k] + b" ", rows[k].replace(b" ", b"  "), rows[k].replace(b" ", b""), rnd.choice(few), rows[k] + b"\r"])
    d = b"\n".join(rows) + (b"\n" if rows else b"")
    if rnd.random() < 0.15:
        d = d[:-1]
    if rnd.random() < 0.02:
        d += b"\0"
    return d


FLAGS = ["-w", "-b", "-i", "-B", "-Z", "-a", "-d", "-q", "-s", "-N", "-p", "-r", "--strip-trailing-cr", "--color=always",
         "--color=never", "--color", "--minimal", "--text", "-P", "--label=L1", "-iw", "--left-column", "--suppress-common-lines"]
FORMS = [[], ["-u"], ["-u"], ["-c"], ["-U0"], ["-U", "1"], ["-U2"], ["-C1"], ["-C", "0"], ["-n"], ["--unified=5"], ["--context"], ["--normal"], ["-e"], ["-y"],
         ["-y", "-W", "40"], ["-y", "-W41"], ["--side-by-side", "--width=20"], ["-W", "60"], ["-y", "--width=200"]]


def options():
    o = list(rnd.choice(FORMS))
    for _ in range(rnd.choice([0, 0, 1, 1, 2, 3])):
        o.insert(rnd.randint(0, 0 if o else 0), rnd.choice(FLAGS))
    if rnd.random() < 0.1:
        o += ["--label", rnd.choice(["one", "a b", "x\ty"])]
    if mode == "folders":
        o += rnd.choice([["-r"], ["-r"], ["-rN"], ["-rq"], []])
        if rnd.random() < 0.2:
            o += ["-x", rnd.choice(["*.o", "a*", "?", "*", "sub", ".*", "*b*"])]
    return o


def write(path, d):
    with open(path, "wb") as f:
        f.write(d)
    t = rnd.choice([1704164645678901234, 0, 1719975845000000000, 951782400000000001])
    os.utime(path, ns=(t, t))


NAMES = ["a", "b", "Ab", "aB", "z.o", ".h", "sub", "x y", "q\"", "n\nl", "é", "_b", "a-b", "a_c", "10", "9", "back\\", "README", "Makefile", "src", "lib", "a.c", "a_b.c", "ab.c", "Z", "zz", "$x", "1a"]


def folder(path, depth, like=None):
    os.makedirs(path)
    for n in rnd.sample(NAMES if rnd.random() < 0.5 else NAMES[-11:], rnd.randint(0, 7)):
        p = os.path.join(path, n)
        old = os.path.join(like, n) if like else None
        kind = rnd.random()
        if old and os.path.isdir(old) and rnd.random() < 0.8 or kind < 0.2 and depth:
            folder(p, max(depth - 1, 0), old if old and os.path.isdir(old) else None)
        elif kind < 0.23:
            os.symlink(rnd.choice(["nowhere", "a", "."]) if depth == 0 else "nowhere", p)
        elif kind < 0.25:
            os.mkfifo(p)
        elif old and os.path.isfile(old):
            write(p, rnd.choice([open(old, "rb").read(), text(open(old, "rb").read())]))
        else:
            write(p, text())


def call(program, args, env, stdin):
    try:
        r = subprocess.run(["diff"] + args, executable=program, env=env, input=stdin, capture_output=True, timeout=5)
    except subprocess.TimeoutExpired:
        return "too slow", b"", b""
    return r.returncode, r.stdout, r.stderr


wrong = handed = 0
for i in range(count):
    for p in ("f1", "f2", "d1", "d2"):
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        elif os.path.lexists(p):
            os.remove(p)
    stdin = b""
    if mode == "folders":
        folder("d1", 2)
        folder("d2", 2, "d1")
        files = rnd.choice([["d1", "d2"]] * 6 + [["d1/", "d2"], ["d1", "d2/sub"], ["d1/a", "d2"], ["d1", "nope"], ["d1", "d1"], ["d2", "d1/b"]])
    else:
        x = text()
        write("f1", x)
        write("f2", text(x))
        files = rnd.choice([["f1", "f2"]] * 12 + [["f1", "f1"], ["f1", "nope"], ["nope", "f2"], ["nope", "no2"], ["./f1", "f2"], ["f1", "/dev/null"], ["/dev/null", "f2"]])
    o = options()
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": rnd.choice(["C", "C.UTF-8", "en_US.UTF-8", "en_US.UTF-8", "en_GB.UTF-8"]), "TZ": rnd.choice(["UTC", "Europe/Berlin", "America/St_Johns"])}
    want = call(THEIRS, o + files, env, stdin)
    got = call(OURS, o + files, dict(env, BDIFF_ORIGINAL=handed_to), stdin)
    if b"handed over\n" in got[1]:
        handed += 1
        continue
    if got != want:
        wrong += 1
        if wrong <= int(os.environ.get("SHOW", 3)):
            print("DIFFERENT", env["LC_ALL"], env["TZ"], o, files)
            if mode == "files":
                print("  f1", open("f1", "rb").read()[:300], "\n  f2", open("f2", "rb").read()[:300])
            for name, a, b in zip(("exit", "output", "errors"), want, got):
                if a != b:
                    print("  original", name, a[:500] if isinstance(a, bytes) else a)
                    print("  this    ", name, b[:500] if isinstance(b, bytes) else b)
print(f"seed {seed}: {count} calls, {wrong} different, {handed} handed over")
os.chdir("/")
shutil.rmtree(top)
shutil.rmtree(os.path.dirname(handed_to))
sys.exit(wrong > 0)
