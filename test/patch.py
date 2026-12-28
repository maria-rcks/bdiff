#!/usr/bin/env python3
"""Exact unified edits against GNU patch, plus replacement and refusal checks."""
import ctypes
import fcntl
from itertools import product
import os
from pathlib import Path
import resource
import select
import signal
import stat
import subprocess
import tempfile

ours = Path(os.environ.get("PATCH", "out/patch")).resolve()
gnu = os.environ.get("GNU_PATCH", "/usr/bin/patch")
diff = os.environ.get("ORIGINAL", "/usr/bin/diff")
env = dict(LC_ALL="C", TZ="UTC0", PATH="")
marker = b"\\ No newline at end of file"


def run(program, target, patch, dry=False, source=(), **kwargs):
    options = ["--dry-run"] if dry else []
    p = subprocess.run(["patch", *options, "-s", *source, target], executable=program, env=env,
                       input=patch, capture_output=True, timeout=5, **kwargs)
    return p.returncode, p.stdout, p.stderr


def preview(args, data):
    # Directory snapshots alone would miss a temporary file created and removed.
    libc = ctypes.CDLL(None)
    watch = libc.inotify_init1(os.O_CLOEXEC)
    assert watch >= 0
    try:
        for folder in (b".", b"sub"):
            # Modify, metadata, close after writing, rename, create or delete.
            assert libc.inotify_add_watch(watch, folder, 0x3ce) >= 0
        paths = [Path("."), *Path(".").rglob("*")]

        def metadata():
            return [(s, s.st_atime_ns, s.st_mtime_ns, s.st_ctime_ns)
                    for s in (path.lstat() for path in paths)]

        before = metadata()
        p = subprocess.run(["patch", *args], executable=ours, env=env,
                           input=data, capture_output=True, timeout=5)
        assert metadata() == before, args
        assert not select.select([watch], [], [], 0)[0], args
        return p.returncode, p.stdout, p.stderr
    finally:
        os.close(watch)


def snapshot():
    def read(p):
        s = p.lstat()
        data = os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None
        return s.st_ino, s.st_mode, s.st_nlink, s.st_uid, s.st_gid, s.st_mtime_ns, data
    return {p: read(p) for p in Path(".").rglob("*") if not stat.S_ISDIR(p.lstat().st_mode)}


def limit_write():
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (2, 2))


def parent_access(target, hunk):
    # O_PATH traversal produces no IN_OPEN. Only a real edit should reopen
    # sub/ for syncing. Watching its parent excludes files inside sub/.
    libc = ctypes.CDLL(None)
    watch = libc.inotify_init1(os.O_CLOEXEC)
    assert watch >= 0
    try:
        assert libc.inotify_add_watch(watch, b".", 0x20) >= 0
        assert run(ours, target, hunk, dry=True) == (0, b"", b"")
        assert not select.select([watch], [], [], 0)[0]
        assert run(ours, target, hunk) == (0, b"", b"")
        assert select.select([watch], [], [], 0)[0]
        assert os.read(watch, 4096)[16:].rstrip(b"\0") == os.fsencode(target.parent)
    finally:
        os.close(watch)

    # Write and search are sufficient even without directory read permission.
    target.write_bytes(b"old\n")
    mode = stat.S_IMODE(target.parent.stat().st_mode)
    target.parent.chmod(0o300)
    try:
        assert run(ours, target, hunk, dry=True) == (0, b"", b"")
        assert target.read_bytes() == b"old\n"
        assert run(ours, target, hunk) == (0, b"", b"")
        assert target.read_bytes() == b"new\n"
    finally:
        target.parent.chmod(mode)


def git_edits(target):
    # Generate real index-to-worktree diffs outside the directory being patched.
    with tempfile.TemporaryDirectory() as repo:
        def git(*args):
            clean = dict(env, PATH=os.defpath, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")
            return subprocess.run(["git", *args], cwd=repo, env=clean, capture_output=True,
                                  check=True, timeout=5).stdout

        git("init", "-q")
        middle = b"unchanged\n" * 12
        cases = [
            ("other", 0o644, b"old\nkeep\nlast\n", b"new\nkeep\nlast\n", []),
            ("src/dir b/file name", 0o644, b"first\n" + middle + b"last",
             b"added\nfirst\n" + middle + b"LAST\n", ["--full-index"]),
            ("bin/task", 0o755, b"one\ntwo\nthree\n", b"one\nthree", ["-U0", "--abbrev=4"]),
            ("empty", 0o644, b"", b"contents", []),
            ("clear", 0o644, b"contents", b"", []),
            ("a/sub name", 0o644, b"old\n", b"new\n", []),
            ("b/tab\tname", 0o644, b"old\n", b"new\n", []),
        ]
        quote_cases = ["two words", "two\twords", "é.txt", "á ñ.txt", "á\tñ.txt", 'a"b', "a\\b", "a\nb"]
        for name in quote_cases:
            cases.append((name, 0o644, b"old\nkeep\nlast\n", b"new\nkeep\nlast", []))
        patches = []
        plain = []
        for name, mode, before, after, flags in cases:
            source = Path(repo) / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(before)
            source.chmod(mode)
            git("add", "--", name)
            source.write_bytes(after)
            settings = ("true", "false") if name in quote_cases else ("true",)
            for quote in settings:
                for options, results in [((), patches), (("--no-prefix",), plain)]:
                    data = git("-c", "core.quotePath=" + quote, "diff", "--no-color", *options, *flags, "--", name)
                    assert data.startswith(b"diff --git ") and b"\nindex " in data
                    results.append(data)
                    compare_edit(target, data, mode, before, after)
        return patches, plain


def compare_edit(target, data, mode, before, after, source=()):
    for program in (gnu, ours):
        target.write_bytes(before)
        target.chmod(mode)
        original = snapshot()
        if program == gnu:
            expected = run(gnu, target, data, dry=True, source=source)
            assert expected == (0, b"", b""), expected
        else:
            assert preview(["--dry-run", "-s", *source, target], data) == expected
        assert snapshot() == original
        assert run(program, target, data, source=source) == (0, b"", b"")
        assert target.read_bytes() == after and stat.S_IMODE(target.stat().st_mode) == mode
        result = snapshot()
        del original[target], result[target]
        assert original == result


def crlf_edits(target, git_patch):
    labels = b"--- old\n+++ new\n"
    old = b"old\nkeep\nlast\n"
    hunk = b"@@ -1 +1 @@\n-old\n+new\n"
    no_lf = b"@@ -1 +1 @@\n-old\n" + marker + b"\n+new\n" + marker
    cases = [
        (old, b"new\nkeep\nlast\n", git_patch),
        (b"old\n", b"new\n", labels + hunk),
        (b"old\r\n", b"new\r\n", labels + b"@@ -1 +1 @@\n-old\r\n+new\r\n"),
        (b"old\r\nkeep\n", b"new\r\nkeep\n", labels + b"@@ -1,2 +1,2 @@\n-old\r\n+new\r\n keep\n"),
        (b"old\n", b"new", labels + hunk + marker + b"\n"),
        (b"old", b"new", labels + no_lf),
    ]
    change = Path("wire.patch")
    for before, after, patch in cases:
        # Convert the entire diff, including any LF already preceded by a file's CR.
        wire = patch.replace(b"\n", b"\r\n")
        compare_edit(target, wire, 0o751, before, after)
        change.write_bytes(wire)
        compare_edit(target, b"garbage\n", 0o751, before, after, ("-i", change))


def named_input(target, git_patch):
    change = Path("sub/change = 1.patch")
    forms = [("-i", change), ("--input=" + str(change.resolve()),)]
    old = b"old\nkeep\nlast\n"
    hunk = b"@@ -1 +1 @@\n-old\n+new\n"
    two_hunks = hunk + b"@@ -3 +3 @@\n-last\n+end\n" + marker
    edits = [(git_patch, b"new\nkeep\nlast\n"), (two_hunks + b"\n", b"new\nkeep\nend"),
             (two_hunks, b"new\nkeep\nend")]
    for data, after in edits:
        change.write_bytes(data)
        change.chmod(0o444)
        for source in forms:
            for program in (gnu, ours):
                target.write_bytes(old)
                target.chmod(0o751)
                before = snapshot()
                # The selected file must win over conflicting stdin.
                if program == gnu:
                    expected = run(gnu, target, b"garbage\n", dry=True, source=source)
                    assert expected == (0, b"", b""), expected
                else:
                    os.utime(change, ns=(0, change.stat().st_mtime_ns))
                    assert preview(["--dry-run", "-s", *source, target], b"garbage\n") == expected
                assert snapshot() == before
                assert run(program, target, b"garbage\n", source=source) == (0, b"", b"")
                assert target.read_bytes() == after and stat.S_IMODE(target.stat().st_mode) == 0o751
                result = snapshot()
                del before[target], result[target]
                assert result == before
        change.chmod(0o600)

    target.write_bytes(old)
    Path("input-link").symlink_to(change)
    Path("input-dir").symlink_to("sub")
    os.mkfifo("input-pipe")

    def refuse(source, status=2, compare=False):
        # A valid patch on stdin must never rescue an invalid input option.
        if compare:
            code, out, err = run(gnu, target, hunk, dry=True, source=source)
            assert code == status and (out or err), (source, code, out, err)
        result = run(ours, target, hunk, source=source)
        assert result[0] == status and not result[1] and result[2], (source, result)
        assert preview(["--dry-run", "-s", *source, target], hunk) == result
        assert target.read_bytes() == old and stat.S_IMODE(target.stat().st_mode) == 0o751

    for data, status in [(b"garbage\n", 2), (hunk + b"@@ -3 +3 @@\n-wrong\n+bad\n", 1),
                         (b"--- old\r\n+++ new\r\n" + hunk, 2),
                         (b"", 2), (hunk + git_patch, 2), (hunk + b"\0", 2)]:
        change.write_bytes(data)
        before = snapshot()
        for source in forms:
            refuse(source, status, compare=data == b"garbage\n" or status == 1)
        assert snapshot() == before

    change.write_bytes(git_patch)
    before = snapshot()
    for source in (("-i", "missing.patch"), ("--input=missing.patch",), ("-i", "sub")):
        refuse(source, compare=True)
    for source in (("-i",), ("-i", ""), ("--input=",), ("-i", "-"), ("-i", "--dry-run"),
                   (*forms[0], *forms[1]), ("-i", target.resolve()), ("-i", "input-link"),
                   ("-i", "input-dir/change = 1.patch"), ("-i", "input-pipe"),
                   ("-i", "sub/../sub/change = 1.patch"), ("-i", change, "other")):
        refuse(source)
    if os.geteuid() != 0:
        change.chmod(0)
        try:
            refuse(forms[0], compare=True)
        finally:
            change.chmod(0o600)
    assert snapshot() == before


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
    final_markers = 0
    for before, after in edits:
        old.write_bytes(before)
        new.write_bytes(after)
        for flag in ("-u", "-U0"):
            d = subprocess.run([diff, flag, old, new], env=env, capture_output=True)
            assert d.returncode == 1 and not d.stderr, d
            for program in (gnu, ours):
                target.write_bytes(before)
                target.chmod(0o751)
                if program == gnu:
                    expected = run(gnu, target, d.stdout, dry=True)
                    assert expected == (0, b"", b""), expected
                else:
                    # A normal read would update atime even on a relatime mount.
                    os.utime(target, ns=(0, target.stat().st_mtime_ns))
                    assert preview(["--dry-run", "-s", target], d.stdout) == expected
                assert target.read_bytes() == before
                result = run(program, target, d.stdout)
                assert result == (0, b"", b""), (program, result, d.stdout[:200])
                assert target.read_bytes() == after and stat.S_IMODE(target.stat().st_mode) == 0o751
                assert old.read_bytes() == before and new.read_bytes() == after
                assert list(target.parent.iterdir()) == [target]
            successes += 1
            if d.stdout.endswith(marker + b"\n"):
                # Only the marker loses its terminator, never a line of file content.
                compare_edit(target, d.stdout[:-1], 0o751, before, after)
                final_markers += 1

    hunk = b"@@ -1 +1 @@ function\n-old\n+new\n"
    target.write_bytes(b"old\n")
    parent_access(target, hunk)
    # Neither label may direct a write. Only the explicit absolute path is editable.
    victim = Path("other")
    victim.write_bytes(b"old\n")
    label = b"--- ../other\n+++ " + os.fsencode(victim.resolve()) + b"\n"
    for body in (hunk, label + hunk):
        target.write_bytes(b"old\n")
        before = snapshot()
        assert preview(["-s", "--dry-run", target.resolve()], body) == (0, b"", b"")
        assert snapshot() == before
        assert run(ours, target.resolve(), body) == (0, b"", b"")
        assert target.read_bytes() == b"new\n"
        after = snapshot()
        del before[target], after[target]
        assert before == after

    patches, plain = git_edits(target)
    crlf_edits(target, patches[0])
    named_input(target, patches[0])
    # The index mode describes the Git entry. The explicit target keeps its own mode.
    target.write_bytes(b"old\nkeep\nlast\n")
    target.chmod(0o751)
    assert run(ours, target, patches[0]) == (0, b"", b"")
    assert target.read_bytes() == b"new\nkeep\nlast\n" and stat.S_IMODE(target.stat().st_mode) == 0o751
    target.write_bytes(b"old\nkeep\nlast\n")
    assert preview(["-s", target, "--dry-run"], hunk) == (0, b"", b"")
    for args in (["--dry-run", "-s"], ["--dry-run", target], ["-s", "--dry-run", "--dry-run", target],
                 ["-s", target, "--dry-run", victim], ["--dry-run", "-s", "-p1", target]):
        assert preview(args, label + hunk)[0] == 2, args
    for data, status in ((hunk + b"@@ -3 +3 @@\n-wrong\n+oops\n", 1), (b"not a patch\n", 2),
                         (b"@@ -1 +1 @@\n-old\n", 2)):
        assert run(gnu, target, data, dry=True)[0] == status
        assert preview(["--dry-run", "-s", target], data)[0] == status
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
    first = patches[0]
    bare = plain[0]
    assert bare.startswith(b"diff --git other other\n") and b"\n--- other\n+++ other\n" in bare
    # Every mixture of prefixed and bare names must fail before replacement.
    for names in product((b"other", b"a/other"), (b"other", b"b/other"), repeat=2):
        mixed = bare.replace(b"other", b"%s") % names
        if mixed not in (first, bare):
            invalid.append(mixed)
    for bad in (b"", b"/dev/null", b"../other", b"./other", b"dir//other", b"dir/../other"):
        invalid.append(bare.replace(b"other", bad))
    invalid.extend([
        bare.replace(b"other other", b"other wrong"), bare.replace(b"+++ other", b"+++ wrong"),
        bare.replace(b"-old", b"-bad"), bare + first,
    ])
    wire = (b"--- old\n+++ new\n" + hunk).replace(b"\n", b"\r\n")
    lines = wire.splitlines(keepends=True)
    for i, line in enumerate(lines):
        # One bare LF anywhere in the transported patch is ambiguous.
        invalid.append(b"".join(lines[:i] + [line[:-2] + b"\n"] + lines[i + 1:]))
    invalid.extend([
        wire + wire, wire.replace(b"--- old", b"--- /dev/null"),
        wire.replace(b"+++ new", b"+++ /dev/null"), wire + marker + b"\n",
        hunk.replace(b"\n", b"\r\n"), wire.replace(b"-old\r\n", b"-old\r\r\n"),
    ])
    last = b"@@ -3 +3 @@\n-last\n+new\n"
    invalid.extend([
        last + marker[:-1], last + marker + b" ", last + marker + hunk,
        last.replace(b"+3 @@", b"+3,2 @@") + marker,
        b"@@ -3 +3 @@\n-last\n+\n" + marker, hunk + marker,
    ])
    preamble = first.split(b"@@", 1)[0]
    index = preamble.splitlines()[1]
    invalid.extend([
        first + patches[1], first + b"diff --git a/x b/x\n", first + b"--- a/x\n+++ b/x\n" + hunk,
        preamble, preamble + hunk + b"@@ -3 +3 @@\n-wrong\n+oops\n",
        preamble + hunk + b"@@ -3 +3 @@\n-last\n", preamble + b"GIT binary patch\n",
        first.replace(b" b/other\n", b" b/renamed\n", 1),
        first.replace(b"--- a/other", b"--- a/wrong"), first.replace(b"+++ b/other", b"+++ b/wrong"),
        first.replace(b"other", b"../other"), first.replace(b"other", b"/other"),
        first.replace(b"--- a/other", b"--- /dev/null"), first.replace(b"+++ b/other", b"+++ /dev/null"),
        first.replace(index + b"\n", b""), first.replace(b"+++ b/other\n", b""),
    ])
    for line in (b"index 123..456 100644", b"index 0000000..1234567 100644",
                 b"index abcdef0..0000000 100644", b"index zzzzzzz..1234567 100644",
                 b"index abcdef0..1234567", b"index abcdef0..1234567 120000",
                 b"index abcdef0..1234567 160000", index + b"\n" + index,
                 b"old mode 100644\nnew mode 100755", b"new file mode 100644",
                 b"deleted file mode 100644", b"rename from other\nrename to different",
                 b"copy from other\ncopy to different", b"Binary files a/other and b/other differ"):
        invalid.append(first.replace(index, line))
        invalid.append(bare.replace(index, line))

    quoted = next(data for data in patches if data.startswith(b'diff --git "a/two\\twords"'))
    unprefixed = plain[patches.index(quoted)]
    invalid.extend([
        unprefixed.replace(b'+++ "two', b'+++ "b/two'),
        quoted + first, quoted.replace(b'"a/', b'a/', 1), quoted.replace(b'" "b/', b' "b/', 1),
        quoted.replace(b'"b/two', b'"b/one', 1),
        quoted.replace(b'--- "a/two', b'--- "a/one'), quoted.replace(b'+++ "b/two', b'+++ "b/one'),
        quoted.replace(b'words"\n@@', b'words\n@@'),
    ])
    for bad in (b"", b"../name", b"/name", b"a//b", b'a"b', b"a\tb", b"end\\",
                br"\q", br"\000", br"\057", br"\056\056/name", br"\400", br"\3", br"\38x"):
        invalid.append(quoted.replace(br"two\twords", bad))
        invalid.append(unprefixed.replace(br"two\twords", bad))

    refusals = 0

    def refuse(path, data, **kwargs):
        nonlocal refusals
        before = snapshot()
        status, stdout, stderr = run(ours, path, data, **kwargs)
        assert status in (1, 2) and not stdout and stderr, (path, data, status, stdout, stderr)
        if not kwargs:  # A dry run never attempts the deliberately failing write.
            assert preview(["--dry-run", "-s", path], data) == (status, stdout, stderr)
        assert snapshot() == before, (path, data)
        refusals += 1

    for body in invalid:
        refuse(target, body)
    # Do not retry with the transport CR as file content if exact matching failed.
    target.write_bytes(b"old\r\n")
    refuse(target, wire)
    target.write_bytes(b"old\nkeep\nlast\n")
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
    # GNU reports these as ignored hunks. Our target checks return trouble.
    for path in ("link", "sub", "absent"):
        assert run(gnu, path, hunk, dry=True)[0] == 1
        assert preview(["--dry-run", "-s", path], hunk)[0] == 2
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
    print(successes, "unified,", final_markers, "markers at EOF and", len(patches) + len(plain), "Git comparisons, 2 explicit-path checks,",
          refusals, "safe refusals")


with tempfile.TemporaryDirectory() as tmp:
    cwd = Path.cwd()
    try:
        os.chdir(tmp)
        env["TMPDIR"] = os.getcwd()
        check()
    finally:
        os.chdir(cwd)
