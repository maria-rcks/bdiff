#!/usr/bin/env python3
"""All pairs of files with up to LINES lines of KINDS kinds, each shape once, compared by both programs.

usage: small.py LINES KINDS [SPACES]     6 3 and 5 4 take a few seconds each"""
import itertools, os, shutil, subprocess, sys, tempfile

OURS = os.path.abspath(os.environ.get("DIFF", "out/diff"))
THEIRS = os.environ.get("ORIGINAL", "/usr/bin/diff")
most, kinds, spaces = int(sys.argv[1]), "abcdefgh"[:int(sys.argv[2])], len(sys.argv) > 3
top = tempfile.mkdtemp(dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
os.chdir(top)
files = ["".join(p) for n in range(most + 1) for p in itertools.product(kinds, repeat=n)]
seen = set()
for x in files:
    for y in files:
        names = {}
        k = "".join(names[c] if c in names else names.setdefault(c, kinds[len(names)]) for c in x + y)
        pair = (k[:len(x)], k[len(x):])
        if pair[0] == pair[1] or pair in seen: continue
        n = len(seen); seen.add(pair)
        for side, rows in zip("ab", pair):
            if n % 2000 == 0: os.makedirs(f"{side}/{n // 2000:03d}")
            # with SPACES every second kind is the one before it with a space, and every third pair lacks last line feeds
            d = "".join((chr(ord(c) - 1) + " " if spaces and ord(c) % 2 == 0 else c) + "\n" for c in rows)
            with open(f"{side}/{n // 2000:03d}/{n:07d}", "w") as f: f.write(d[:-1] if spaces and n % 3 == 0 else d)
bad = 0
for o in ([["-b", "-U0"], ["-b", "-U1"], ["-w", "-U2"], ["-b", "-u"], ["-c", "-w"], ["-B", "-e"], ["-B", "-n"], ["-B", "-w", "-u"]] if spaces else [[], ["--minimal"], ["-u"], ["-U1"]]):
    env = dict(os.environ, LC_ALL="C", TZ="UTC", BDIFF_ORIGINAL="/bin/false")
    want, got = (subprocess.run(["diff", "-r", *o, "a", "b"], executable=p, env=env, capture_output=True).stdout for p in (THEIRS, OURS))
    bad += want != got
    print(len(seen), "pairs", " ".join(o), "same" if want == got else "DIFFERENT")
os.chdir("/"); shutil.rmtree(top); sys.exit(bad > 0)
