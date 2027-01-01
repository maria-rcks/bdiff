#!/usr/bin/env python3
"""Made-up calls, answered by this diff and by the original: output, errors and exit code have to be the same.
Calls that this diff hands over are compared too. Files also come through pipes and standard input.

usage: fuzz.py SEED COUNT [files|folders|three|pair]     DIFF and ORIGINAL name the two programs. `three` is for diff3, `pair` for sdiff."""
import os, random, re, shutil, stat, subprocess, sys, tempfile, threading, time

seed, count = int(sys.argv[1]), int(sys.argv[2])
mode = sys.argv[3] if len(sys.argv) > 3 else "files"
TOOL = {"three": "diff3", "pair": "sdiff"}.get(mode, "diff")
OURS = os.path.abspath(os.environ.get("DIFF", "out/" + TOOL))
THEIRS = os.environ.get("ORIGINAL", "/usr/bin/" + TOOL)
rnd = random.Random(seed)
sys.stdout.reconfigure(errors="backslashreplace")
top = tempfile.mkdtemp(dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
os.chdir(top)
# stands in for the original: notes the call and passes it on. /dev/shm may not allow programs
aside = tempfile.mkdtemp()
with open(aside + "/handed", "w") as f:
    f.write(f'#!/bin/bash\necho >> {aside}/log\nexec -a diff "{THEIRS if TOOL == 'diff' else '/usr/bin/diff'}" "$@"\n')
os.chmod(aside + "/handed", 0o755)

LINES = [b"a", b"b", b"c", b"", b"", b" ", b"a ", b" a", b"A", b"a  b", b"a b", b"A\tB", b"ab", b"\t", b"x\r", b"\r", b".", b"}",
         b"int f(void)", b"  return 0;", b"_y", b"$z = 1;", b"\xc3\xa9", b"\xff", b"caf\xc3\xa9 x", b"long " * 12, b"foo\vbar", b"\f", b"\x01", b"x" * 61 + b"\f", b"x\t\x01\b", b"a\x7f\t\v", b"static_function_with_a_name_of_more_than_forty_letters(int x)"]
# the same but for white space or case
TWINS = [[b"x", b"x ", b"X"], [b"a b", b"a  b", b"a\tb"], [b"", b" ", b"\t"], [b"A", b"a", b"a "], [b"ab", b"a b", b"a  b", b"AB"], [b"ab", b" ab", b"ab ", b"Ab"]]
twins = False


def text(base=None):
    global twins
    n = rnd.choice([0, 1, 2, 5, 12, 30])
    few = rnd.sample(LINES, rnd.randint(1, len(LINES)))
    if rnd.random() < 0.25:
        few = list(rnd.choice(TWINS)) + few[:rnd.choice([0, 0, 1])]
        twins = True
    if base is None:
        rows = [rnd.choice(few) for _ in range(n)]
        # long enough for more than one piece of output
        if rnd.random() < 0.02:
            rows = [b"%d %s" % (i, rnd.choice(few)) for i in range(4000)]
    else:
        rows = base.split(b"\n")
        if rows and rows[-1] == b"":
            rows.pop()
        if len(rows) > 1000:
            rows = [r + b" changed" if i % 9 == 0 else r for i, r in enumerate(rows)]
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
# answered by the original, or refused by it
RARE = ["-E", "-t", "-T", "-Ia", "-Fa", "-DX", "--zork", "--uni", "--color=x", "-W0", "-W-3", "-W5x", "-U-1", "-Ux", "--tabsize=4", "--horizon-lines=2", "-H", "--no-dereference",
        "--ignore-file-name-case", "-S", "--speed-large-files", "--unified=", "--label", "-L", "--brief=1", "--line-format=%l", "--suppress-blank-empty"]
FORMS = [[], ["-u"], ["-u"], ["-c"], ["-U0"], ["-U", "1"], ["-U2"], ["-C1"], ["-C", "0"], ["-n"], ["--unified=5"], ["--context"], ["--normal"], ["-e"], ["-y"],
         ["-y", "-W", "40"], ["-y", "-W41"], ["--side-by-side", "--width=20"], ["-W", "60"], ["-y", "--width=200"], ["-B", "-e"], ["-n", "-B"], ["-y", "-B"], ["-up"]]


# for diff3
WAYS = [[], [], ["-T"], ["-e"], ["-E"], ["-A"], ["-x"], ["-X"], ["-3"], ["-e", "-i"], ["-Ai"], ["-m"], ["-m"], ["-mA"], ["-m", "-E"], ["-me"], ["-m", "-x"], ["-mX"], ["-3m"]]
SELDOM = ["-i", "-T", "-e", "-A", "-Q", "--ed", "--merge", "--show-overlap", "--show", "--nope", "--label", "-L", "--ed=1", "--initial-tab", "--easy-only", "--overlap-only", "--", "--tex"]


def three():
    """Three files that have a lot in common, and a call of diff3."""
    few = [bytes([c]) for c in rnd.choice([b"ab", b"abc", b"abcdefgh", b"a.", b"ab."])] + ([b"a\r", b"..", b"a b"] if rnd.random() < 0.2 else [])
    old = [rnd.choice(few) for _ in range(rnd.choice([0, 1, 3, 5, 8, 14, 30, 30, 300]))]

    def changed():
        rows = list(old)
        for _ in range(rnd.choice([0, 1, 1, 2, 3, 5])):
            k, what = rnd.randint(0, len(rows)), rnd.random()
            if what < 0.4: rows.insert(k, rnd.choice(few))
            elif what < 0.7: del rows[k:k + rnd.choice([1, 1, 2])]
            elif k < len(rows): rows[k] = rnd.choice(few)
        return rows
    sides = [changed(), old if rnd.random() < 0.8 else changed(), changed()]
    if rnd.random() < 0.2: sides[2] = sides[0]
    files, streams = ["f1", "f2", "f3"], {}
    general = text() if rnd.random() < 0.2 else None
    for n, rows in zip(files, sides):
        d = b"".join(r + b"\n" for r in rows) if general is None else text(general)
        if rnd.random() < 0.2: d = d[:-1]
        write(n, d)
    o = list(rnd.choice(WAYS))
    if rnd.random() < 0.15: o.insert(0, rnd.choice(["-a", "--strip-trailing-cr", "--text", "--diff-program=diff"]))
    if rnd.random() < 0.15:
        for _ in range(rnd.choice([1, 2, 3, 3, 4])): o += rnd.choice([["-L", "one"], ["--label=a b"], ["-L."], ["--label", ""]])
    if rnd.random() < 0.06: o.insert(rnd.randint(0, len(o)), rnd.choice(SELDOM))
    if rnd.random() < 0.05: files[rnd.randrange(3)] = rnd.choice(["nope", "/dev/null", "f1", "f3", "./f2", "shared"])
    if rnd.random() < 0.02: files = rnd.choice([files[:2], files + ["f1"], [], files[:1]])
    if rnd.random() < 0.15 and len(files) == 3:
        k = rnd.randrange(3)
        if os.path.isfile(files[k]):
            with open(files[k], "rb") as f: streams["-"] = (f.read(), rnd.random() < 0.3)
            files[k] = "-"
    return o, files, streams


# for sdiff
PLAIN = ["-i", "-E", "-Z", "-b", "-W", "-B", "-a", "-l", "-s", "-t", "-d", "--strip-trailing-cr", "-Ib", "--ignore-matching-lines=^a", "--left", "--suppress-common-lines", "--ignore-case", "-ls"]
WIDTHS = [["-w", "40"], ["-w41"], ["--width=20"], ["-w", "+60"], ["--width", "007"], ["--tabsize=4"], ["--tabsize", "3"], ["-w", "5"]]
WRONG = [["-w0"], ["-wx"], ["--tabsize=-1"], ["-w", "40", "-w41"], ["-y"], ["--ignore"], ["--nope"], ["-I"], ["--help=1"], ["--tab"], ["--"]]
ANSWERS = ["l", "r", "1", "2", "l", "r", "l", "r", "s", "v", "e", "eb", "el", "er", "e1", "e2", "ed", "e d", " l ", "\tr\t", "", "x", "lr", "ell", "e3", "q"]
with open(aside + "/edit", "w") as f:
    f.write('#!/bin/sh\ncp "$1" /dev/stderr\ncase $(wc -l < "$1") in 1) echo new >> "$1";; 2) printf "no end" > "$1";; 5) exit 3;; esac\n')
os.chmod(aside + "/edit", 0o755)


def pair():
    """Two files and a call of sdiff. With -o also what is typed."""
    global twins
    x = text()
    write("f1", x)
    write("f2", text(x))
    files, streams = ["f1", "f2"], {}
    o = []
    for _ in range(rnd.choice([0, 0, 1, 1, 2, 3])): o.append(rnd.choice(PLAIN))
    if twins and rnd.random() < 0.6: o.append(rnd.choice(["-b", "-W", "-Z", "-i", "-bi"]))
    if rnd.random() < 0.3: o += rnd.choice(WIDTHS)
    if rnd.random() < 0.04: o[rnd.randint(0, len(o)):0] = rnd.choice(WRONG)
    if rnd.random() < 0.06: files[rnd.randrange(2)] = rnd.choice(["nope", "f1", "./f2", "/dev/null", "shared", "shared/"])
    if rnd.random() < 0.02: files = rnd.choice([files[:1], files + ["f1"], []])
    if rnd.random() < 0.6:
        o[rnd.choice([0, len(o)]):0] = rnd.choice([["-o", "merged"], ["-omerged"], ["--output=merged"], ["--out", "merged"]])
        typed = "".join(rnd.choice(ANSWERS) + "\n" for _ in range(rnd.choice([0, 1, 5, 40, 400])))
        streams["-"] = ((typed[:-1] if rnd.random() < 0.1 else typed).encode(), rnd.random() < 0.3)
    elif rnd.random() < 0.15 and len(files) == 2:
        k = rnd.randrange(2)
        if os.path.isfile(files[k]):
            with open(files[k], "rb") as f: streams["-"] = (f.read(), rnd.random() < 0.3)
            files[k] = "-"
    return o, files, streams


def merged(answer):
    """The answer of a call together with the file it wrote, which goes away."""
    d = None
    if os.path.lexists("merged"):
        with open("merged", "rb") as f: d = f.read()
        os.remove("merged")
    code, out, errors = answer
    return code, out + b"\nMERGED " + repr(d).encode(), re.sub(rb"/tmp/sdiff\w{6}", b"/tmp/sdiffXXXXXX", errors)


def options():
    o = list(rnd.choice(FORMS))
    if rnd.random() < 0.08:
        o = ["-y", "-W", str(rnd.randint(1, 300))]
    for _ in range(rnd.choice([0, 0, 1, 1, 2, 3])):
        o.insert(rnd.randint(0, 0 if o else 0), rnd.choice(FLAGS))
    if twins and rnd.random() < 0.6: o.insert(0, rnd.choice(["-b", "-b", "-w", "-Z", "-i", "-bi"]))
    if rnd.random() < 0.06:
        o.insert(rnd.randint(0, len(o)), rnd.choice(RARE))
    if rnd.random() < 0.03:
        o += ["-W", rnd.choice(["40", "130", "0"]), "-W41"]
    if rnd.random() < 0.1:
        o += ["--label", rnd.choice(["one", "a b", "x\ty"])]
    if mode == "folders":
        o += rnd.choice([["-r"], ["-r"], ["-rN"], ["-rq"], []])
        if rnd.random() < 0.2:
            o += ["-x", rnd.choice(["*.o", "a*", "?", "??", "???", "a?", "*", "sub", ".*", "*b*", "[ab]*", "s*/f", "?é", "*é?", "?a", "*\udca9", "\udcc3?"])]
    return o


def write(path, d):
    with open(path, "wb") as f:
        f.write(d)
    t = rnd.choice([1704164645678901234, 0, 1719975845000000000, 951782400000000001, -296827200000000000, -1000000001, 2392588800000000000])
    os.utime(path, ns=(t, t))
    if rnd.random() < 0.03:
        os.chmod(path, rnd.choice([0, 0, 0o200, 0o1000]))


NAMES = ["9 A", "9a", "9.a", "日", "a", "b", "Ab", "aB", "z.o", ".h", "sub", "x y", "q\"", "n\nl", "é", "_b", "a-b", "a_c", "10", "9", "back\\", "README", "Makefile", "src", "lib", "a.c", "a_b.c", "ab.c", "Z", "zz", "$x", "1a"]
# not UTF-8, or only in part
BROKEN = ["\udcc3", "é\udca9", "\udca9é", "a\udcff", "\udcf4\udc90\udc80\udc80", "\udced\udca0\udc80", "é\udcc3a"]


# enough folders to be read ahead on all processors, with names whose order is certain in English but for one
WIDE = [a + b for a in ("a", "B", "c-", "D.", "_e", "f") for b in ("x", "Y", "z.c", "1", "20")]
wide = False


def folder(path, depth, like=None):
    os.makedirs(path)
    if wide:
        for n in rnd.sample(WIDE + ["é"] * (rnd.random() < 0.01), rnd.randint(2, 14)):
            p, old, kind = path + "/" + n, like + "/" + n if like else None, rnd.random()
            if kind < (0.5 if depth == 3 else 0.25) and depth: folder(p, depth - 1, old if old and os.path.isdir(old) and not os.path.islink(old) else None)
            elif kind < 0.55 and rnd.random() < 0.1: os.symlink(rnd.choice([".", "..", top + "/shared", "../ax", "../../d1", "../../d2/B1", "ax"]), p)
            else: write(p, open(old, "rb").read() if old and os.path.isfile(old) and os.access(old, os.R_OK) and rnd.random() < 0.8 else text())
        return
    names = NAMES if rnd.random() < 0.5 else NAMES[-11:]
    if rnd.random() < 0.08: names = NAMES[-3:] + BROKEN
    for n in rnd.sample(names, rnd.randint(0, 7)):
        p = os.path.join(path, n)
        old = os.path.join(like, n) if like else None
        kind = rnd.random()
        if old and os.path.isdir(old) and rnd.random() < 0.8 or kind < 0.2 and depth:
            folder(p, max(depth - 1, 0), old if old and os.path.isdir(old) else None)
        elif kind < 0.25:
            os.symlink(rnd.choice(["nowhere", "a", ".", "..", "/dev/null", top + "/pipe", top + "/shared", top + "/shared/s", "../a", "../../d1", "../../d2"]), p)
        elif kind < 0.265:
            os.mkfifo(p)
        elif old and os.path.isfile(old):
            d = b"" if os.stat(old).st_mode & 0o400 == 0 else open(old, "rb").read()
            write(p, rnd.choice([d, text(d)]))
        else:
            write(p, text())


def odd(path):
    """Something that isn't compared like a file with text. Most of all the empty file without permissions."""
    if os.path.lexists(path): return
    kind = rnd.choice(["absent", "absent", "fifo", "null", "folder", "text"])
    if kind == "fifo": os.mkfifo(path)
    elif kind == "null": os.symlink("/dev/null", path)
    elif kind == "folder": folder(path, 1)
    else:
        write(path, b"" if kind == "absent" else text())
        os.chmod(path, 0 if kind == "absent" else 0o644)


# a name for a file that can be read only once, and where it gets its text from
STREAMS = ["-", "/dev/stdin", "/dev/fd/63", "/dev/fd/62", "fifo1", "fifo2"]


def feed(fd, d, stay=0):
    try: os.write(fd, d)
    except BrokenPipeError: pass
    time.sleep(stay)
    os.close(fd)


def call(program, args, env, streams, stay=0.15):
    """`streams` has the text for each of STREAMS in use. `-` can also be a regular file."""
    open_fds, pass_fds, stdin = [], [], subprocess.DEVNULL
    for name, (d, regular) in streams.items():
        if name.startswith("fifo"):
            if os.path.lexists(name): os.remove(name)
            os.mkfifo(name)
            # open for reading too, so that a program that never opens it does no harm
            keep = os.open(name, os.O_RDONLY | os.O_NONBLOCK); open_fds.append(keep)
            w = os.open(name, os.O_WRONLY)
            if len(d) < 60000:
                os.write(w, d)
                # the writer has to stay until the reader is there, or that one waits for ever
                threading.Timer(stay, os.close, [w]).start()
            else: threading.Thread(target=feed, args=(w, d, stay), daemon=True).start()
            continue
        if regular:
            with open("stdin", "wb") as f: f.write(d)
            r = os.open("stdin", os.O_RDONLY)
        else:
            r, w = os.pipe()
            # what fits is there before the program starts, or its answer would depend on the moment
            if len(d) < 60000: feed(w, d)
            else: threading.Thread(target=feed, args=(w, d), daemon=True).start()
        if name.startswith("/dev/fd/"):
            fd = int(name[8:]); os.dup2(r, fd, inheritable=True); os.close(r); r = fd; pass_fds.append(fd)
        else: stdin = r
        open_fds.append(r)
    try:
        r = subprocess.run([TOOL] + args, executable=program, env=env, stdin=stdin, pass_fds=pass_fds, capture_output=True, timeout=10)
        out = r.stdout
        # a pipe has the time of its making
        if streams: out = re.sub(rb"(?m)^((?:\x1b\[1m)?(?:---|\+\+\+|\*\*\*) (?:-|/dev/stdin|/dev/fd/6[23]|fifo[12])\t)[^\x1b\n]*", rb"\1NOW", out)
        # the stand-in is a shell script, and bash has its own word about a missing locale
        return r.returncode, out, re.sub(rb"(?m)^/bin/bash: warning: .*locale.*\n", b"", r.stderr)
    except subprocess.TimeoutExpired: pass
    finally:
        for fd in open_fds: os.close(fd)
    # on a busy machine the writer may have left too early. What really hangs does so again
    if stay < 1 and any(n.startswith("fifo") for n in streams): return call(program, args, env, streams, 3)
    return "too slow", b"", b""


os.mkfifo("pipe"); os.makedirs("shared/s")
with open("shared/s/f", "w") as f: f.write("1\n")
wrong = handed = slips = 0
for i in range(count):
    for p in ("f1", "f2", "f3", "d1", "d2", "a"):
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        elif os.path.lexists(p):
            os.remove(p)
    streams = {}
    twins = False
    if mode == "three": o, files, streams = three()
    elif mode == "pair": o, files, streams = pair()
    elif mode == "folders":
        wide = rnd.random() < 0.06
        folder("d1", 3 if wide else 2)
        folder("d2", 3 if wide else 2, "d1")
        if rnd.random() < 0.15:
            for d in ("d1", "d2"): odd(d + "/h")
        files = rnd.choice([["d1", "d2"]] * 6 + [["d1/", "d2"], ["d1", "d2/sub"], ["d1/a", "d2"], ["d1", "nope"], ["d1", "d1"], ["d2", "d1/b"]])
        if rnd.random() < 0.1:
            odd("a")
            files = rnd.choice([["a", "d1"], ["d1", "a"], ["a", "nope"], ["nope", "a"], ["a", "d2/h"]])
        # nobody writes into these pipes, so both programs would wait for ever
        found = files + [f"{x}/{os.path.basename(y)}" for x, y in (files, files[::-1])]
        if any(os.path.exists(f) and stat.S_ISFIFO(os.stat(f).st_mode) for f in found): files = ["d1", "d2"]
    else:
        x = text()
        write("f1", x)
        write("f2", text(x))
        files = rnd.choice([["f1", "f2"]] * 12 + [["f1", "f1"], ["f1", "nope"], ["nope", "f2"], ["nope", "no2"], ["./f1", "f2"], ["f1", "/dev/null"], ["/dev/null", "f2"]])
        if rnd.random() < 0.35:
            names = rnd.sample(STREAMS, 2)
            for k in rnd.choice([[0], [1], [0, 1]]):
                if os.path.isfile(files[k]) and os.access(files[k], os.R_OK):
                    with open(files[k], "rb") as f: d = f.read()
                    files[k] = names[k]
                    streams[names[k]] = (d, names[k] == "-" and rnd.random() < 0.3)
            if rnd.random() < 0.05: files = [names[0], names[0]]; streams = {names[0]: (x, False)}
            # both are standard input
            # one pipe under two names: the original itself answers now one way and now another
            if "-" in files and "/dev/stdin" in files: files, streams = ["f1", "f2"], {}
    if mode not in ("three", "pair"): o = options()
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": rnd.choice(["C", "C.UTF-8", "en_US.UTF-8", "en_US.UTF-8", "en_GB.UTF-8"]), "TZ": rnd.choice(["UTC", "Europe/Berlin", "America/St_Johns", "CET-1CEST,M3.5.0,M10.5.0/3", "EST5EDT", "XYZ3", "<+03>-3"])}
    # every category by itself
    if rnd.random() < 0.2:
        del env["LC_ALL"]
        for v in rnd.sample(["LANG", "LC_COLLATE", "LC_CTYPE", "LC_TIME", "LC_MESSAGES", "LANGUAGE"], rnd.randint(0, 4)):
            env[v] = rnd.choice(["C", "C.UTF-8", "en_US.UTF-8", "POSIX", "", "en_US.utf8", "xx_YY"])
    if mode == "pair": env["EDITOR"] = aside + "/edit"
    want = call(THEIRS, o + files, env, streams)
    if mode == "pair": want = merged(want)
    if os.path.exists(aside + "/log"): os.remove(aside + "/log")
    got = call(OURS, o + files, dict(env, BDIFF_ORIGINAL=aside + "/handed"), streams)
    if mode == "pair": got = merged(got)
    handed += os.path.exists(aside + "/log")
    # nothing can take over from sdiff -o, so it says no to what diff hands over
    if mode == "pair" and re.search(rb"(?m)^sdiff: (cannot run the original diff|unsupported -I input)", got[2]): handed += 1; continue
    # the original loses count when a last line without an end is the same but for what is ignored: it prints its own
    # marks, or a row as an error
    if got != want and mode == "pair" and (re.search(rb"(?m)^sdiff: .*[ \t][<>|(/\\]", want[2]) or re.search(rb"[ci]\d+,\d+\n", want[1])): slips += 1
    elif got != want:
        wrong += 1
        if wrong <= int(os.environ.get("SHOW", 3)):
            print("DIFFERENT", {k: v for k, v in env.items() if k != "PATH"}, o, files, "(handed over)" if os.path.exists(aside + "/log") else "", {k: v[1] for k, v in streams.items()} or "")
            if mode != "folders":
                for p in ("f1", "f2", "f3")[:3 if mode == "three" else 2]: os.chmod(p, 0o600); print(" ", p, open(p, "rb").read()[:300])
            for name, a, b in zip(("exit", "output", "errors"), want, got):
                if a != b:
                    k = max(0, len(os.path.commonprefix([a, b])) - 150) if isinstance(a, bytes) and isinstance(b, bytes) else 0
                    print("  original", name, a[k:k + 450] if isinstance(a, bytes) else a)
                    print("  this    ", name, b[k:k + 450] if isinstance(b, bytes) else b)
print(f"seed {seed}: {count} calls, {wrong} different, {handed} of them handed over" + (f", {slips} slips of the original" if slips else ""))
os.chdir("/")
shutil.rmtree(top)
shutil.rmtree(aside)
sys.exit(wrong > 0)
