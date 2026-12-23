#!/usr/bin/env python3
"""Real edits: modified files from the history of a git repository, compared by both programs.

usage: real.py REPOSITORY COUNT [PHASE] [-- OPTIONS]
  REPOSITORY  a folder, bare or not, or an address to clone, such as https://github.com/nginx/nginx.git
  COUNT       how many edits, evenly spread over the history
  PHASE       0 to 1, shifts the choice: another phase picks other edits
DIFF and ORIGINAL name the two programs. Nothing is kept."""
import os, shutil, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor

OURS = os.path.abspath(os.environ.get("DIFF", "out/diff"))
THEIRS = os.environ.get("ORIGINAL", "/usr/bin/diff")
args, options = sys.argv[1:], []
if "--" in args: options = args[args.index("--") + 1:]; args = args[:args.index("--")]
repo, count, phase = args[0], int(args[1]), float(args[2]) if len(args) > 2 else 0.0
top = tempfile.mkdtemp()
try:
    if "://" in repo:
        subprocess.run(["git", "clone", "-q", "--bare", repo, top + "/repo"], check=True); repo = top + "/repo"
    git = ["git", "-C", repo]
    log = subprocess.run(git + ["log", "--no-merges", "--no-renames", "--diff-filter=M", "--raw", "--no-abbrev", "--format="], capture_output=True, check=True).stdout.split(b"\n")
    edits = list(dict.fromkeys((l.split()[2], l.split()[3]) for l in log if l[:3] == b":10"))
    step = max(1.0, len(edits) / count)
    pick = [edits[k] for k in (int((i + phase) * step) for i in range(min(count, len(edits)))) if k < len(edits)]
    cat = subprocess.Popen(git + ["cat-file", "--batch", "--buffer"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    threading.Thread(target=lambda: (cat.stdin.write(b"".join(a + b"\n" + b + b"\n" for a, b in pick)), cat.stdin.close())).start()

    def blob():
        n = int(cat.stdout.readline().split()[2]); d = cat.stdout.read(n); cat.stdout.read(1); return d

    parts = []; n = 0
    for _ in pick:
        x, y = blob(), blob()
        if b"\0" in x or b"\0" in y or x == y: continue
        if n % 1000 == 0:
            parts.append(f"{top}/{n // 1000}"); os.makedirs(parts[-1] + "/a"); os.makedirs(parts[-1] + "/b")
        for side, d in (("a", x), ("b", y)):
            with open(f"{parts[-1]}/{side}/{n:07d}", "wb") as f: f.write(d)
        n += 1

    def pieces(program, part, handed=False):
        env = dict(os.environ, LC_ALL="C", BDIFF_ORIGINAL=THEIRS if handed else "/bin/false")
        out = subprocess.run(["diff", "-r", *options, "a", "b"], executable=program, cwd=part, env=env, capture_output=True).stdout
        found, name = {}, b""
        for l in out.split(b"\n"):
            if l.startswith(b"diff ") and b" a/" in l: name = l.rsplit(b"/", 1)[1]
            found.setdefault(name, []).append(l)
        return found

    def check(part):
        want, got = pieces(THEIRS, part), pieces(OURS, part)
        alone = {k for k in set(want) | set(got) if want.get(k) != got.get(k)}
        if not alone: return [], 0
        # what isn't answered without the original has to be right with it
        got = pieces(OURS, part, True)
        bad = [k.decode() for k in sorted(set(want) | set(got)) if want.get(k) != got.get(k)]
        return bad, len(alone) - len(bad)

    with ThreadPoolExecutor(os.cpu_count()) as pool: found = list(pool.map(check, parts))
    bad = sum((b for b, _ in found), []); handed = sum(h for _, h in found)
    print(f"{args[0]} {' '.join(options)}: {n} edits of {len(edits)}, {len(bad)} different, {handed} handed over", bad[:5] or "")
finally:
    shutil.rmtree(top)
sys.exit(bool(bad))
