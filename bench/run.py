#!/usr/bin/env python3
"""Times this diff and its rivals on the same work, in turn, on the same machine.

usage: run.py [--second] [--rows WORDS] [--only NAMES] [--save FILE]
RIVALS names a file with lines `name<TAB>how to call it`; `{}` stands for options and files.
--second uses other inputs, to see whether a win is real."""
import argparse, hashlib, json, os, platform, random, shutil, subprocess, sys, time

p = argparse.ArgumentParser()
p.add_argument("--second", action="store_true"); p.add_argument("--rows", default=""); p.add_argument("--only", default=""); p.add_argument("--save"); p.add_argument("--quick", action="store_true")
o = p.parse_args()
here = os.path.dirname(os.path.abspath(__file__))
work = "/dev/shm/bdiff-bench" + ("-second" if o.second else "")
seed = 77 if o.second else 7
scale = 3 if o.second else 1
repeat_lines = 20000 // scale
big_changes = 30000 // scale
tree_files = 10000 // scale
changed_files = range(3, tree_files, 100)
os.makedirs(work, exist_ok=True)
subprocess.run(["cc", "-O2", "-o", work + "/turns", here + "/turns.c"], check=True)
WORDS = "int return if while for the value of size length count buffer index static const struct node left right parse print error result file name line text open close read write".split()


# git diff --no-index recurses into directories automatically and rejects -r.
GIT = {"-ru": ["-u"], "-uw": ["-u", "-w"], "-rq": ["--name-only"], "-q": ["--quiet"]}


def answer(words):
    """Status, edit digest and full output digest. Reject errors and diagnostics."""
    try:
        r = subprocess.run(words, capture_output=True, timeout=20, env=env)
    except subprocess.TimeoutExpired:
        return None
    if r.returncode not in (0, 1) or r.stderr: return None
    exact = hashlib.sha256(r.stdout).hexdigest()
    body = r.stdout
    # Ignore only the initial file headers of a unified diff. Keep hunk labels,
    # coordinates and all edit lines, including deletions beginning with "--- ".
    if body.startswith(b"diff --git "):
        preamble = body.split(b"\n", 2)
        if len(preamble) == 3 and preamble[1].startswith(b"index "):
            body = preamble[2]
    first = body.split(b"\n", 2)
    if len(first) == 3 and first[0].startswith(b"--- ") and first[1].startswith(b"+++ ") and first[2].startswith(b"@@ -"):
        body = first[2]
    return r.returncode, hashlib.sha256(body).hexdigest(), exact


def lines(rnd, n):
    out = []
    for _ in range(n):
        r = rnd.random()
        if r < 0.15: out.append("")
        elif r < 0.25: out.append("    }")
        else: out.append(" " * rnd.choice([0, 4, 4, 8, 12]) + " ".join(rnd.choice(WORDS) for _ in range(rnd.randint(2, 9))) + rnd.choice([";", " {", "", f" {rnd.randint(0, 9999)};"]))
    return out


def edit(rnd, rows, changes):
    rows = list(rows)
    for _ in range(changes):
        k = rnd.randrange(len(rows)); w = rnd.random()
        if w < 0.5: rows[k] = (rows[k] or "") + " changed"
        elif w < 0.75: rows[k] = (rows[k] or "") + "\nnew line " + str(k)
        else: rows[k] = None if rnd.random() < .5 else "other " + str(k)
    return [r for r in rows if r is not None]


def put(name, rows):
    path = f"{work}/{name}"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: f.write("\n".join(rows) + "\n")


def inputs():
    if os.path.exists(work + "/done"): return
    rnd = random.Random(seed)
    s = lines(rnd, 30 * scale); put("small1", s); put("small2", edit(rnd, s, 3)); put("small3", s)
    s = lines(rnd, 3000 * scale); put("source1", s); put("source2", edit(rnd, s, 12))
    s = lines(rnd, 30000 // scale); put("mb1", s); put("mb2", edit(rnd, s, 20)); put("mbmany2", edit(rnd, s, 1500))
    x = s[:]; rnd.shuffle(x); put("shuffled2", x)
    r = [rnd.choice(["a", "b", "}", "", "x = 1;"]) for _ in range(repeat_lines)]; put("repeat1", r); put("repeat2", [rnd.choice(["a", "b", "}", "", "x = 1;"]) if rnd.random() < .2 else l for l in r])
    s = lines(rnd, 3400000 // scale); put("big1", s); put("bigsame", s); put("bigfew2", edit(rnd, s, 30)); put("bigmany2", edit(rnd, s, big_changes)); put("bigend2", s[:-1] + ["the end"])
    for i in range(tree_files):
        s = lines(rnd, rnd.randint(5, 200)); n = f"{i % 97:02d}/{i % 7}/f{i}.c"; put("tree1/" + n, s); put("tree2/" + n, edit(rnd, s, 3) if i in changed_files else s)
    open(work + "/done", "w").close()


inputs()
# Keep the original row keys for the default corpus. For --second measure
# the left input in decimal units, including when reusing cached files.
source, medium, big = "100 KB", "1 MB", "100 MB"
if o.second:
    source = f"{os.path.getsize(work + '/source1') / 1e3:.0f} KB"
    medium = f"{os.path.getsize(work + '/mb1') / 1e3:.0f} KB"
    big = f"{os.path.getsize(work + '/big1') / 1e6:.1f} MB"
tree = f"{tree_files:,} files, {len(changed_files)} changed"

ROWS = [
    (f"{source}, zero context", 31, ["-U0"], ("source1", "source2")),
    (f"{medium}, dense, zero context", 11, ["-U0"], ("mb1", "mbmany2")),
    (f"{big}, dense, zero context", 7, ["-U0"], ("big1", "bigmany2")),
    ("two small files, same", 400, [], ("small1", "small3")),
    ("two small files", 400, [], ("small1", "small2")),
    ("two small files, -u", 400, ["-u"], ("small1", "small2")),
    (f"{source}, 12 changes, -u", 200, ["-u"], ("source1", "source2")),
    (f"{medium}, 20 changes, -u", 100, ["-u"], ("mb1", "mb2")),
    (f"{medium}, 20 changes, -uw", 60, ["-uw"], ("mb1", "mb2")),
    (f"{medium}, 1500 changes, -u", 60, ["-u"], ("mb1", "mbmany2")),
    (f"{medium}, shuffled lines", 5, ["-u"], ("mb1", "shuffled2")),
    (f"{repeat_lines:,} lines of 5 kinds", 7, ["-u"], ("repeat1", "repeat2")),
    (f"{big}, same", 11, [], ("big1", "bigsame")),
    (f"{big}, last line, -q", 11, ["-q"], ("big1", "bigend2")),
    (f"{big}, 30 changes, -u", 9, ["-u"], ("big1", "bigfew2")),
    (f"{big}, {big_changes:,} changes, -u", 5, ["-u"], ("big1", "bigmany2")),
    (f"{tree}, -ru", 11, ["-ru"], ("tree1", "tree2")),
    (f"{tree}, -rq", 11, ["-rq"], ("tree1", "tree2")),
]
rivals = [l.rstrip("\n").split("\t") for l in open(os.environ["RIVALS"]) if l.strip()]
if o.only: rivals = [r for r in rivals if any(w in r[0] for w in o.only.split(","))]
result = {"machine": next((l.split(":")[1].strip() for l in open("/proc/cpuinfo") if "model name" in l), platform.machine()), "cpus": os.cpu_count(), "date": time.strftime("%Y-%m-%d"),
          "commit": subprocess.run(["git", "-C", here, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(), "second": o.second, "rows": {}}
env = dict(os.environ, LC_ALL="C.UTF-8", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", HOME=work)
# Both timed commands and output checks must run without bdiff handoffs.
env["BDIFF_ORIGINAL"] = ""
result["bytes"] = {n: os.path.getsize(shutil.which(how.split()[0])) for n, how in rivals}
print("* prints another edit or another form than GNU diff\n" + f"{'':32}" + "".join(f"{n:>15}" for n, _ in rivals))
for name, rounds, opts, files in ROWS:
    if o.rows and not any(w in name for w in o.rows.split("|")): continue
    call = opts + ([f"{work}/{f}" for f in files] if files else [])
    text = ""
    full = []
    for n, how in rivals:
        words = []
        for w in how.split(" "):
            words += (sum((GIT.get(c, [c]) for c in call), []) if n == "git" else call) if w == "{}" else [w]
        full.append(words)
        text += "\t".join(words) + "\n"
    r = subprocess.run([work + "/turns", str(max(3, rounds // 4) if o.quick else rounds), work + "/out"], input=text, capture_output=True, text=True, env=env, check=True).stdout.split("\n")
    row = {}
    for (n, _), l in zip(rivals, r):
        a, b, z, m, c, runs = l.split()
        row[n] = {"runs": int(runs), "us": float(a), "best": float(b), "worst": float(z), "kib": int(m), "exit": int(c)}
    want = answer([os.environ.get("ORIGINAL", "/usr/bin/diff")] + call)
    if want is None: sys.exit(f"{name}: reference failed")
    for (n, _), w in zip(rivals, full):
        got = answer(w) if row[n]["exit"] in (0, 1) else None
        row[n]["same"] = row[n]["exit"] == want[0] and got is not None and got[:2] == want[:2]
        row[n]["exact"] = row[n]["same"] and got == want
    result["rows"][name] = row
    show = lambda u: f"{u / 1e3:.2f} ms" if u < 1e6 else f"{u / 1e6:.2f} s"
    print(f"{name:32}" + "".join(f"{show(v['us']) + ('' if v.get('same', True) else ' *') if v['exit'] < 2 else 'killed' if v['exit'] == 137 else 'no answer':>15}" for v in row.values()), flush=True)
    print(f"{'  memory':32}" + "".join(f"{v['kib'] / 1024:>12.1f} MiB" for v in row.values()), flush=True)
if o.save: json.dump(result, open(o.save, "w"), indent=1)
