#!/usr/bin/env python3
"""Pairs of files that are hard for the short way in src/brief.blood: few kinds of lines, repeated
patterns, changes that slide far, and searches as deep as they may go. Both programs compare them as two folders.

usage: hard.py SEED     DIFF and ORIGINAL name the two programs. test/hard.sh runs it with a program
that keeps hardly any lines around a change, so that every weakness shows."""
import os, random, re, shutil, subprocess, sys, tempfile

OURS = os.path.abspath(os.environ.get("DIFF", "out/diff"))
THEIRS = os.environ.get("ORIGINAL", "/usr/bin/diff")
r = random.Random(int(sys.argv[1]))


def periodic():
    kinds = ["l%d" % z for z in range(r.choice([1, 2, 3, 4, 8, 30]))]
    n = r.randint(10, r.choice([40, 150, 600]))
    if r.random() < 0.5:
        p = [r.choice(kinds) for _ in range(r.randint(1, 7))]
        x = (p * (n // len(p) + 1))[:n]
    else:
        x = [r.choice(kinds) for _ in range(n)]
    y = x[:]
    for _ in range(r.randint(1, r.choice([2, 4, 12]))):
        z = r.randrange(len(y) + 1)
        w = r.random()
        if w < 0.35: y[z:z] = [r.choice(kinds + ["new"])] * r.choice([1, 1, 2, 5])
        elif w < 0.7: del y[z:z + r.choice([1, 1, 2, 5])]
        elif w < 0.85 and z < len(y): y[z] = r.choice(kinds + ["u%d" % r.randrange(99)])
        elif len(y) > 4: q = r.randrange(len(y)); y[z:z] = y[q:q + r.randint(1, 9)]
    return x, y


def sliding():
    x, y = [], []
    fresh = lambda: ["h%d" % r.randrange(10**6) for _ in range(r.randint(1, 250))]
    for _ in range(r.randint(1, 4)):
        h = fresh(); x += h; y += h
        p = ["p%d" % r.randrange(3) for _ in range(r.randint(1, 3))]
        n = r.choice([r.randint(1, 12), r.randint(90, 115)])
        x += p * n; y += p * max(0, n + r.choice([-1, 1, 2, 0]))
        if r.random() < 0.3: y += ["q%d" % r.randrange(9)]
    h = fresh()
    return x + h, y + h


def bulky():
    """Changes of many lines with a few shared ones among them, far apart."""
    x, y = [], []
    fresh = lambda n: ["h%d" % r.randrange(10**6) for _ in range(n)]
    h = fresh(r.randint(5, 300)); x += h; y += h
    for _ in range(r.randint(1, 3)):
        after = fresh(r.randint(5, 300))
        shared = fresh(r.randint(3, 60)); p, q = shared[:], shared[:]
        r.shuffle(q)
        # lines from just before and just behind come up in between
        near = h[-4:] + after[:4]; many = r.choice([10, 80, 150])
        for side in (p, q):
            for _ in range(r.randint(0, many)): side.insert(r.randrange(len(side) + 1), r.choice(near + fresh(4)))
        x += p + after; y += q + after; h = after
    return x, y


def replaced():
    """Long text of lines that are all different, with a few places replaced."""
    fresh = lambda n: ["h%d" % r.randrange(10**6) for _ in range(n)]
    x = fresh(r.randint(30, 400)); y = x[:]
    for _ in range(r.randint(1, 3)):
        at = r.randrange(len(y)); y[at:at + r.randint(1, 6)] = fresh(r.randint(1, 6))
    return x, y


def deep():
    """A search that goes about as deep as it may, a little less or more."""
    n = r.randrange(4060, 4330)
    x = ["s%d" % k for k in range(n)]; y = x[:]
    r.shuffle(x); r.shuffle(y)
    same = ["p%d" % k for k in range(r.choice([0, 0, 3000]))]
    return ["1"] + x + same + ["2"], ["3"] + y + same + ["4"]


top = tempfile.mkdtemp(dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
os.chdir(top); os.mkdir("a"); os.mkdir("b")
for i in range(5000):
    for side, rows in zip("ab", deep() if i % 625 == 0 else bulky() if i % 5 == 2 else replaced() if i % 5 == 3 else periodic() if i % 2 else sliding()):
        with open(f"{side}/{i:05d}", "w") as f: f.write("".join(l + "\n" for l in rows))
bad = 0


def rebuilds(out):
    """Whether each edit in the normal form turns the first file into the second."""
    pieces = {}
    for l in out.decode().split("\n"):
        if l.startswith("diff -r "): now = pieces.setdefault(l.rsplit("/", 1)[1], [])
        elif l: now.append(l)
    for i in range(5000):
        n = f"{i:05d}"
        x, y = (open(f"{s}/{n}").read().split("\n")[:-1] for s in "ab")
        new, at = [], 0
        for l in pieces.get(n, []):
            m = re.match(r"(\d+)(?:,(\d+))?([acd])", l)
            if m:
                first, last = int(m[1]), int(m[2] or m[1])
                new += x[at:first if m[3] == "a" else first - 1]
                at = last; gone = [] if m[3] == "a" else x[first - 1:last]
            elif l[0] == "<":
                if not gone or gone.pop(0) != l[2:]: return n
            elif l[0] == ">": new.append(l[2:])
        if new + x[at:] != y: return n
    return None


if "VALID" in os.environ:
    # a build that may print another edit than the original, but only right ones
    for o in ([], ["-d"], ["-w"]):
        out = subprocess.run(["diff", "-r", *o, "a", "b"], executable=OURS, env=dict(os.environ, LC_ALL="C"), capture_output=True).stdout
        n = rebuilds(out)
        if n: bad += 1; print("seed", sys.argv[1], o, "a wrong edit in", n)
    print(f"seed {sys.argv[1]}: 5000 pairs, 3 forms, {bad} with wrong edits")
    os.chdir("/"); shutil.rmtree(top); sys.exit(bad > 0)
env = dict(os.environ, LC_ALL="C", BDIFF_ORIGINAL="/bin/false")
for o in ([], ["-u"], ["-U1"], ["-U7"], ["-c"], ["-d"], ["-w"]):
    want, got = (subprocess.run(["diff", "-r", *o, "a", "b"], executable=p, env=env, capture_output=True).stdout for p in (THEIRS, OURS))
    if want != got: bad += 1; print("seed", sys.argv[1], "differs with", o)
print(f"seed {sys.argv[1]}: 5000 pairs, 7 forms, {bad} different")
os.chdir("/"); shutil.rmtree(top); sys.exit(bad > 0)
