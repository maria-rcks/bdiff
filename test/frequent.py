#!/usr/bin/env python3
"""The probes behind the rule for frequent lines in docs/choices.md, and whether this diff follows it.

Each pattern is one file: U a line the other file doesn't have, F a line that is there often, M a line
that is there once. The answer shows which F were left out. usage: frequent.py [SEED]"""
import itertools, os, random, re, shutil, subprocess, sys, tempfile

THEIRS = os.environ.get("ORIGINAL", "/usr/bin/diff")
OURS = os.path.abspath(os.environ.get("DIFF", "out/diff"))
other = 0


def left_out(patterns, often):
    top = tempfile.mkdtemp(dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    os.mkdir(top + "/a"); os.mkdir(top + "/b")
    for n, s in enumerate(patterns):
        x, y = ["first", "S"], ["other", "S"]
        for i, c in enumerate(s):
            x.append(f"{c}{i}")
            if c != "U": y += [f"{c}{i}"] * (often if c == "F" else 1)
        for side, rows in (("a", x + ["E", "1"]), ("b", y + ["E", "2"])):
            with open(f"{top}/{side}/{n:07d}", "w") as f: f.write("".join(l + "\n" for l in rows))
    out = subprocess.run([THEIRS, "-r", "a", "b"], cwd=top, capture_output=True, text=True).stdout
    global other
    other += subprocess.run(["diff", "-r", "a", "b"], executable=OURS, env=dict(os.environ, BDIFF_ORIGINAL=""), cwd=top, capture_output=True, text=True).stdout != out
    shutil.rmtree(top)
    changed = {s: set() for s in patterns}; now = None
    for l in out.split("\n"):
        if l.startswith("diff "): now = changed[patterns[int(l.rsplit("/", 1)[1])]]
        elif m := re.match(r"(\d+)(?:,(\d+))?[cd]", l): now.update(range(int(m[1]) - 3, int(m[2] or m[1]) - 2))
    return {s: {k for k in c if 0 <= k < len(s) and s[k] == "F"} for s, c in changed.items()}


def rule(s):
    out = set(); i = 0
    while i < len(s):
        if s[i] != "U": i += 1; continue
        after = i
        while after < len(s) and s[after] != "M": after += 1
        run = s[i:after].rstrip("F")
        if 0 < run.count("F") * 4 <= len(run):
            longest, size = 1, len(run) // 16
            while size: longest *= 2; size //= 4
            gone = {k for m in re.finditer("F+", run) if m.end() - m.start() <= longest for k in range(*m.span())}
            for order in (range(len(run)), range(len(run) - 1, -1, -1)):
                row = 0
                for d, k in enumerate(order):
                    if run[k] == "U":
                        if d >= 8: break
                        row += 1
                        if row == 3: break
                    else: gone.discard(k); row = 0
            out |= {i + k for k in gone}
        i = after
    return out


r = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
short = ["".join(p) for n in range(1, 14) for p in itertools.product("UF", repeat=n)]


def pattern():
    n = r.choice([12, 20, 40, 70, 120, 250, 600, 1000]); few, more, again = r.choice([.05, .1, .2, .3]), r.choice([0, 0, .01, .03]), r.choice([0, .3, .6])
    s = ""
    while len(s) < n: x = r.random(); s += s[-1] if s and r.random() < again else "F" if x < few else "M" if x < few + more else "U"
    return s


wide = sorted({pattern() for _ in range(3000)}, key=len)
bad = 0
for name, group in (("every pattern up to 13 lines", short), ("random patterns up to 1,000", wide)):
    wrong = 0
    # a line is frequent from 6, 11 or 21 occurrences on, by the length of its file
    for low, high, often in ((0, 250, 5), (0, 250, 6), (256, 1018, 10), (256, 1018, 11)):
        g = [s for s in group if low <= len(s) < high]
        if g: answer = left_out(g, often); wrong += sum(answer[s] != (rule(s) if often in (6, 11) else set()) for s in g)
    print(f"{name}: {len(group)}, {wrong} against the rule"); bad += wrong
print("this diff prints", "something else" if other else "the same")
sys.exit(bad > 0 or other > 0)
