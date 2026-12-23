#!/usr/bin/env python3
"""Made-up calls, answered by this diff and by the original: output, errors and exit code have to be the same.
Calls that this diff hands over are compared too. Files also come through pipes and standard input.

usage: fuzz.py SEED COUNT [files|folders]     DIFF and ORIGINAL name the two programs."""
import os, random, re, shutil, subprocess, sys, tempfile, threading

OURS = os.path.abspath(os.environ.get("DIFF", "out/diff"))
THEIRS = os.environ.get("ORIGINAL", "/usr/bin/diff")
seed, count = int(sys.argv[1]), int(sys.argv[2])
mode = sys.argv[3] if len(sys.argv) > 3 else "files"
rnd = random.Random(seed)
top = tempfile.mkdtemp(dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
os.chdir(top)
# stands in for the original: notes the call and passes it on. /dev/shm may not allow programs
aside = tempfile.mkdtemp()
with open(aside + "/handed", "w") as f:
    f.write(f'#!/bin/bash\necho >> {aside}/log\nexec -a diff "{THEIRS}" "$@"\n')
os.chmod(aside + "/handed", 0o755)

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
    if rnd.random() < 0.04:
        k = rnd.randint(0, len(d))
        d = d[:k] + b"\0" + rnd.choice([b"", b"\r\n", b"\n"]) + d[k:]
    # a zero around the end of the first block
    if rnd.random() < 0.02:
        d = b"x\r\n" * rnd.choice([1300, 1364, 1365, 1366, 1500]) + b"\0\r\n" + d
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
        elif kind < 0.24:
            os.symlink(rnd.choice(["nowhere", "a", ".", "..", "/dev/null", top + "/pipe", top + "/shared", top + "/shared/s"]), p)
        elif kind < 0.255:
            os.mkfifo(p)
        elif old and os.path.isfile(old):
            write(p, rnd.choice([open(old, "rb").read(), text(open(old, "rb").read())]))
        else:
            write(p, text())


# a name for a file that can be read only once, and where it gets its text from
STREAMS = ["-", "/dev/stdin", "/dev/fd/63", "/dev/fd/62", "fifo1", "fifo2"]


def feed(fd, d):
    try: os.write(fd, d)
    except BrokenPipeError: pass
    os.close(fd)


def call(program, args, env, streams):
    """`streams` has the text for each of STREAMS in use. `-` can also be a regular file."""
    open_fds, pass_fds, stdin = [], [], subprocess.DEVNULL
    for name, (d, regular) in streams.items():
        if name.startswith("fifo"):
            if os.path.lexists(name): os.remove(name)
            os.mkfifo(name)
            # open for reading too, so that a program that never opens it does no harm
            fd = os.open(name, os.O_RDWR); keep = os.open(name, os.O_RDONLY | os.O_NONBLOCK)
            os.write(fd, d); open_fds.append(keep)
            w = os.open(name, os.O_WRONLY | os.O_NONBLOCK); os.close(fd)
            # the writer has to stay until the reader is there
            threading.Timer(0.15, os.close, [w]).start()
            continue
        if regular:
            with open("stdin", "wb") as f: f.write(d)
            r = os.open("stdin", os.O_RDONLY)
        else:
            r, w = os.pipe()
            threading.Thread(target=feed, args=(w, d)).start()
        if name.startswith("/dev/fd/"):
            fd = int(name[8:]); os.dup2(r, fd, inheritable=True); os.close(r); r = fd; pass_fds.append(fd)
        else: stdin = r
        open_fds.append(r)
    try:
        r = subprocess.run(["diff"] + args, executable=program, env=env, stdin=stdin, pass_fds=pass_fds, capture_output=True, timeout=5)
        out = r.stdout
        # a pipe has the time of its making
        if streams: out = re.sub(rb"(?m)^((?:\x1b\[1m)?(?:---|\+\+\+|\*\*\*) (?:-|/dev/stdin|/dev/fd/6[23]|fifo[12])\t)[^\x1b\n]*", rb"\1NOW", out)
        # the stand-in is a shell script, and bash has its own word about a missing locale
        return r.returncode, out, re.sub(rb"(?m)^/bin/bash: warning: setlocale: .*\n", b"", r.stderr)
    except subprocess.TimeoutExpired:
        return "too slow", b"", b""
    finally:
        for fd in open_fds: os.close(fd)


os.mkfifo("pipe"); os.makedirs("shared/s")
with open("shared/s/f", "w") as f: f.write("1\n")
wrong = handed = 0
for i in range(count):
    for p in ("f1", "f2", "d1", "d2"):
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        elif os.path.lexists(p):
            os.remove(p)
    streams = {}
    if mode == "folders":
        folder("d1", 2)
        folder("d2", 2, "d1")
        files = rnd.choice([["d1", "d2"]] * 6 + [["d1/", "d2"], ["d1", "d2/sub"], ["d1/a", "d2"], ["d1", "nope"], ["d1", "d1"], ["d2", "d1/b"]])
    else:
        x = text()
        write("f1", x)
        write("f2", text(x))
        files = rnd.choice([["f1", "f2"]] * 12 + [["f1", "f1"], ["f1", "nope"], ["nope", "f2"], ["nope", "no2"], ["./f1", "f2"], ["f1", "/dev/null"], ["/dev/null", "f2"]])
        if rnd.random() < 0.35:
            names = rnd.sample(STREAMS, 2)
            for k in rnd.choice([[0], [1], [0, 1]]):
                if os.path.isfile(files[k]):
                    with open(files[k], "rb") as f: d = f.read()
                    files[k] = names[k]
                    streams[names[k]] = (d, names[k] == "-" and rnd.random() < 0.3)
            if rnd.random() < 0.05: files = [names[0], names[0]]; streams = {names[0]: (x, False)}
            # both are standard input
            if "-" in files and "/dev/stdin" in files: streams = {files[0]: streams[files[0]]}
    o = options()
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": rnd.choice(["C", "C.UTF-8", "en_US.UTF-8", "en_US.UTF-8", "en_GB.UTF-8"]), "TZ": rnd.choice(["UTC", "Europe/Berlin", "America/St_Johns"])}
    want = call(THEIRS, o + files, env, streams)
    if os.path.exists(aside + "/log"): os.remove(aside + "/log")
    got = call(OURS, o + files, dict(env, BDIFF_ORIGINAL=aside + "/handed"), streams)
    handed += os.path.exists(aside + "/log")
    if got != want:
        wrong += 1
        if wrong <= int(os.environ.get("SHOW", 3)):
            print("DIFFERENT", env["LC_ALL"], env["TZ"], o, files, "(handed over)" if os.path.exists(aside + "/log") else "", {k: v[1] for k, v in streams.items()} or "")
            if mode == "files":
                print("  f1", open("f1", "rb").read()[:300], "\n  f2", open("f2", "rb").read()[:300])
            for name, a, b in zip(("exit", "output", "errors"), want, got):
                if a != b:
                    print("  original", name, a[:500] if isinstance(a, bytes) else a)
                    print("  this    ", name, b[:500] if isinstance(b, bytes) else b)
print(f"seed {seed}: {count} calls, {wrong} different, {handed} of them handed over")
os.chdir("/")
shutil.rmtree(top)
shutil.rmtree(aside)
sys.exit(wrong > 0)
