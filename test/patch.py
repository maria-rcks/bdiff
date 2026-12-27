#!/usr/bin/env python3
"""Exact unified edits against GNU patch, plus all-or-nothing failure checks."""
import fcntl
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import tempfile

ours = Path(os.environ.get("PATCH", "out/patch")).resolve()
gnu = os.environ.get("GNU_PATCH", "/usr/bin/patch")
diff = os.environ.get("ORIGINAL", "/usr/bin/diff")
env = dict(LC_ALL="C", TZ="UTC0", PATH="")


def run(program, target, patch, **kwargs):
    p = subprocess.run(["patch", "-s", target], executable=program, env=env,
                       input=patch, capture_output=True, timeout=5, **kwargs)
    return p.returncode, p.stdout, p.stderr


def snapshot():
    def read(p):
        s = p.lstat()
        data = os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None
        return s.st_ino, s.st_mode, s.st_nlink, s.st_uid, s.st_gid, s.st_mtime_ns, data
    return {p: read(p) for p in Path(".").rglob("*") if not stat.S_ISDIR(p.lstat().st_mode)}


def limit_write():
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (2, 2))


def check():
    target = Path("sub/file with spaces")
    target.parent.mkdir()
    old, new = Path("old"), Path("new")
    middle = b"untouched\n" * 12
    edits = [
        (b"", b"one\ntwo\n"), (b"only\n", b""), (b"", b"tail"),
        (b"tail", b""), (b"x", b"x\n"), (b"x\n", b"x"), (b"x", b"y"),
        (b"a\nb\nc\n", b"a\nB\nc\n"), (b"a\nc\n", b"a\nb\nc\n"),
        (b"first\nlast", b"new\nlast"), (b"first\nlast", b"first\nnew"),
        (b"ab\n", b"before\nab\nafter\n"), (b"\n\n", b"\n"),
        (b"a\r\nb\r\n", b"a\r\nB\r\n"), (b"\xff\n", b"\x80\n"),
        (b"first\n" + middle + b"end", b"start\nadded\n" + middle + b"END\n"),
        (b"removed\n" + middle + b"end\n", middle + b"new\nend\n"),
        (b"a" * 20000 + b"\n", b"b" * 20000 + b"\n"),
    ]
    successes = 0
    for before, after in edits:
        old.write_bytes(before)
        new.write_bytes(after)
        for flag in ("-u", "-U0"):
            d = subprocess.run([diff, flag, old, new], env=env, capture_output=True)
            assert d.returncode == 1 and not d.stderr, d
            for program in (gnu, ours):
                target.write_bytes(before)
                target.chmod(0o751)
                result = run(program, target, d.stdout)
                assert result == (0, b"", b""), (program, result, d.stdout[:200])
                assert target.read_bytes() == after and stat.S_IMODE(target.stat().st_mode) == 0o751
                assert old.read_bytes() == before and new.read_bytes() == after
                assert list(target.parent.iterdir()) == [target]
            successes += 1

    hunk = b"@@ -1 +1 @@ function\n-old\n+new\n"
    # Neither label may direct a write. Only the explicit absolute path is editable.
    victim = Path("other")
    victim.write_bytes(b"old\n")
    label = b"--- ../other\n+++ " + os.fsencode(victim.resolve()) + b"\n"
    for body in (hunk, label + hunk):
        target.write_bytes(b"old\n")
        before = snapshot()
        assert run(ours, target.resolve(), body) == (0, b"", b"")
        assert target.read_bytes() == b"new\n"
        after = snapshot()
        del before[target], after[target]
        assert before == after

    target.write_bytes(b"old\nkeep\nlast\n")
    invalid = [
        b"", b"not a patch\n", b"--- a\n+++ b\n", b"--- a\n" + hunk,
        b"--- /dev/null\n+++ b\n" + hunk, b"--- a\n+++ /dev/null\n" + hunk,
        b"diff --git a/x b/x\n" + hunk, hunk[:-1], hunk + b"garbage\n",
        hunk + b"--- x\n+++ y\n@@ -2 +2 @@\n-keep\n+oops\n",
        hunk + b"@@ -3 +3 @@\n-wrong\n+oops\n", hunk + b"@@ -3 +3 @@\n-last\n",
        hunk + hunk, hunk + b"@@ -0,0 +1 @@\n+bad\n", hunk + b"@@ -3 +4 @@\n-last\n+x\n",
        b"@@ -0 +1 @@\n-old\n+bad\n", b"@@ -1,0 +1,0 @@\n",
        b"@@ -1,2 +1 @@\n-old\n+bad\n", b"@@ -1 +1,2 @@\n-old\n+bad\n",
        b"@@ -1 +1 @@\n old\n", b"@@ -1,2 +1,2 @@\n-old\n+new\n wrong\n",
        b"@@ -2 +2 @@\n-old\n+wrong offset\n", b"@@ -4,0 +5 @@\n+past EOF\n",
        b"@@ -999999999999999999999 +1 @@\n-old\n+x\n",
        hunk + b"\\ No newline at end of file\n", hunk + b"\\ broken\n",
        b"@@ -1 +1 @@\n-old\n\\ No newline at end of file\n+new\n",
        hunk + b"\0", b"@@ -1 +1 @@\n-old\n+bad\0data\n",
    ]

    refusals = 0

    def refuse(path, data, **kwargs):
        nonlocal refusals
        before = snapshot()
        status, stdout, stderr = run(ours, path, data, **kwargs)
        assert status in (1, 2) and not stdout and stderr, (path, data, status, stdout, stderr)
        assert snapshot() == before, (path, data)
        refusals += 1

    for body in invalid:
        refuse(target, body)
    refuse(target, hunk, preexec_fn=limit_write)
    # More than a pipeful ensures patch has read the target. Hold EOF until
    # another writer has changed it, then check the newer contents survive.
    with subprocess.Popen([ours, "-s", target], env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        size = fcntl.fcntl(proc.stdin, fcntl.F_GETPIPE_SZ)
        proc.stdin.write(b"@@ -1 +1 @@\n-old\n+" + b"y" * (size * 2) + b"\n")
        proc.stdin.flush()
        target.write_bytes(b"revised\n")
        before = snapshot()
        stdout, stderr = proc.communicate(timeout=5)
        assert proc.returncode == 2 and not stdout and stderr and snapshot() == before
        refusals += 1
    target.write_bytes(b"old\nkeep\nlast\n")
    Path("link").symlink_to(target)
    Path("alias").symlink_to("sub")
    os.mkfifo("pipe")
    for path in ("link", "alias/file with spaces", "pipe", "sub", "absent", "sub/../other", "-"):
        refuse(path, hunk)
    target.chmod(0o444)
    refuse(target, hunk)
    target.chmod(0o4755)
    refuse(target, hunk)
    target.chmod(0o644)
    os.link(target, "hard")
    refuse(target, hunk)
    Path("binary").write_bytes(b"old\n\0")
    refuse("binary", hunk)
    print(successes, "GNU comparisons, 2 explicit-path checks,", refusals, "safe refusals")


with tempfile.TemporaryDirectory() as tmp:
    cwd = Path.cwd()
    try:
        os.chdir(tmp)
        check()
    finally:
        os.chdir(cwd)
