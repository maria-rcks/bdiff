#!/usr/bin/env python3
"""Pairs of files that are hard for the short way in src/brief.blood: few kinds of lines, repeated
patterns, and changes that slide far. Both programs compare them as two folders.

usage: hard.py SEED     DIFF and ORIGINAL name the two programs. test/hard.sh runs it with a program
that keeps hardly any lines around a change, so that every weakness shows."""
import os, random, shutil, subprocess, sys, tempfile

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


top = tempfile.mkdtemp(dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
os.chdir(top); os.mkdir("a"); os.mkdir("b")
for i in range(5000):
    for side, rows in zip("ab", periodic() if i % 2 else sliding()):
        with open(f"{side}/{i:05d}", "w") as f: f.write("".join(l + "\n" for l in rows))
bad = 0
env = dict(os.environ, LC_ALL="C", BDIFF_ORIGINAL="/bin/false")
for o in ([], ["-u"], ["-U1"], ["-U7"], ["-c"], ["-d"], ["-w"]):
    want, got = (subprocess.run(["diff", "-r", *o, "a", "b"], executable=p, env=env, capture_output=True).stdout for p in (THEIRS, OURS))
    if want != got: bad += 1; print("seed", sys.argv[1], "differs with", o)
print(f"seed {sys.argv[1]}: 5000 pairs, 7 forms, {bad} different")
os.chdir("/"); shutil.rmtree(top); sys.exit(bad > 0)
