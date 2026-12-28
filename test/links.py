#!/usr/bin/env python3
"""Compare file and directory options with GNU diff and check early handover."""
import os
from pathlib import Path
import subprocess
import tempfile

ours = Path(os.environ.get("DIFF", "out/diff")).resolve()
theirs = os.environ.get("ORIGINAL", "/usr/bin/diff")


def snapshot(root):
    return {p.relative_to(root): os.readlink(p) if p.is_symlink() else
            p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    guard = root / "guard"
    guard.write_text('#!/bin/sh\nIFS= read -r line && [ "$line" = stdin ] && exit 97\nexit 98\n')
    guard.chmod(0o700)
    env = dict(os.environ, BDIFF_ORIGINAL=str(guard), LC_ALL="C", TZ="UTC0")

    def run(program, *args, locale="C"):
        p = subprocess.run(["diff", *args], executable=program, env=dict(env, LC_ALL=locale), cwd=root,
                           input=b"stdin\n", capture_output=True, timeout=5)
        return p.returncode, p.stdout, p.stderr

    assert run(ours, "--version")[0] == 97, "fallback guard did not run"
    a, b = root / "a", root / "b"
    for side in a, b:
        (side / "src").mkdir(parents=True)
        (side / "loop").symlink_to(".")
        (side / "dangling").symlink_to("absent")
        (side / "live").symlink_to("src/file")
        (side / "src/file").write_bytes(b"line\n" + side.name.encode())
    (a / "src/link").symlink_to("file")
    (b / "src/link").symlink_to("./file")
    (a / "changed").symlink_to("a" * 512 + "x")
    (b / "changed").symlink_to("a" * 512 + "X")
    (a / "kind").symlink_to("src")
    (b / "kind").mkdir()
    (a / "only").symlink_to("missing")
    (b / "new").symlink_to("missing")
    (a / "mixed").symlink_to("src/file")
    (b / "mixed").write_bytes(b"text\n")

    for side in "left", "right":
        folder = root / side
        (folder / "src/deep").mkdir(parents=True)
        for name in ("10", "2", "Z", "main", "main.c", "src/a", "src/main.c", "src/deep/A", "src/deep/file", "z"):
            (folder / name).write_text(side + "\n")
        (folder / "same").write_text("same\n")
    (root / "left/one").write_text("left\n")
    (root / "right/two").write_text("right\n")
    os.utime(root / "left/main", ns=(0, 1716355000123456789))
    os.utime(root / "right/main", ns=(0, 1726355000987654321))
    (root / "patterns").write_bytes(b"\nmain*\n\n?\t\r\n  \ndeep")
    (root / "skip list").write_bytes(b"one\n two\nsame \n")
    (root / "empty").write_bytes(b"")
    (root / "limit").write_bytes(b"\n" * 65532 + b"main")
    (root / "alias").symlink_to("patterns")
    (root / "bad").write_bytes(b"main\n[ab]\n")
    (root / "binary").write_bytes(b"main\0src")
    os.mkfifo(root / "pipe")

    before = snapshot(root)
    cases = [
        ("-ru", "a", "b"), ("-ruN", "a", "b"), ("-ruP", "b", "a"),
        ("-rsq", "a", "b"), ("-ru", "-x", "loop", "a", "b"),
        ("-u", "a/loop", "b/loop"), ("-us", "a/dangling", "b/dangling"),
        ("-us", "a/live", "b/live"), ("-u", "a/changed", "b"),
        ("-u", "a", "b/mixed"), ("-u", "a/mixed", "-"),
        ("-iw", "a/changed", "b/changed"), ("-uN", "a/only", "b/only"),
        ("-uP", "a/new", "b/new"), ("-u", "a/dangling", "b/missing"),
        ("-ruNs", "-L", "old", "-L", "new", "a", "b"),
        ("-rSnew", "a", "b"), ("-rNS", "only", "a", "b"),
    ]
    starts = [
        ("-S", "main"), ("--starting-file=mai",), ("--starting-file", "main.c"),
        ("-rSsrc",), ("-ruS", "src"), ("-rSsrc/a",), ("-rSzz",),
        ("-rNSone",), ("-rPS", "p"), ("-rqsS", "same"), ("-S", "2"),
        ("--starting-file=",), ("-Smain", "--starting-file=main"),
        ("-rSmain", "-x", "main*"), ("-rNS", "m", "--exclude=src"),
        ("-r", "--starting-file=m n", "-x", "A"),
    ]
    calls = [("--no-dereference", *args) for args in cases]
    calls.extend((*args, "left", "right") for args in starts)
    excludes = [
        ("-X", "patterns"), ("-ruXpatterns",), ("-rN", "--exclude-from=patterns"),
        ("-rs", "--exclude-from", "skip list"), ("-rqX", "empty"), ("-rXlimit",),
        ("-rSmain", "-Xpatterns", "-x", "same"),
        ("-X", "skip list", "-rXpatterns", "-x", "two"),
    ]
    calls.extend((*args, "left", "right") for args in excludes)
    calls.append(("--no-dereference", "-rXpatterns", "a", "b"))
    calls.extend([("-rSsrc", "a", "b"), ("-Szz", "-", "left/main"), ("-Szz", "left", "right/main")])
    # Keeping the same fixed name reverses the expected diff and timestamps.
    directions = ("--from-file", "--to-file")
    for option in directions:
        fixed = option + "=left/main"
        calls.extend([
            (fixed, "right/main"),
            ("-u", option, "left/main", "right/main"),
            ("-u", fixed, "-L", "old", "--label=new", "right/main"),
            ("-u", "--label=old", fixed, "right/main"),
            ("-q", "right/main", fixed),
            ("-s", option + "=left/same", "right/same"),
            ("-u", fixed, "left/main"),
            ("-u", option + "=skip list", "--", "empty"),
            (fixed, option, "left/main", "right/main"),
        ])
    for args in calls:
        want, got = (run(program, *args) for program in (theirs, ours))
        assert want == got, (args, want, got)
    # The guard only returns 97 if it receives the original pipe contents.
    for opts in (("-Sa", "-Sb"), ("-S", "", "-Sa"), ("-Sm", "-x", "[ab]"), ("--starting-file=é",)):
        assert run(ours, *opts, "-", "left/main") == (97, b"", b"")
    assert run(ours, "-Sm", "-", "left/main", locale="en_US.UTF-8") == (97, b"", b"")
    for path in ("-", "pipe", "missing", "alias", "left", "bad", "binary"):
        assert run(ours, "-rX", path, "left", "right") == (97, b"", b""), path
    assert run(ours, "-Xpatterns", "--exclude-from=-", "left", "right") == (97, b"", b"")
    assert run(ours, "-Xlimit", "-Xpatterns", "left", "right") == (97, b"", b"")
    assert run(ours, "-Xpatterns", "-", "left/main") == (97, b"", b"")
    for option in directions:
        fixed = option + "=left/main"
        for path in ("-", "pipe", "missing", "alias", "left"):
            assert run(ours, fixed, path) == (97, b"", b""), (fixed, path)
            assert run(ours, option, path, "right/main") == (97, b"", b""), (option, path)
        for rest in ((), ("right/main", "-"), ("right/main", "left/same"),
                     (option + "=./left/main", "right/main")):
            assert run(ours, fixed, *rest) == (97, b"", b""), (fixed, rest)
    for first, second in (directions, directions[::-1]):
        for target in ("left/main", "right/main"):
            assert run(ours, first + "=left/main", second, target, "left/same") == (97, b"", b"")
    if os.geteuid() != 0:
        mode = (root / "patterns").stat().st_mode
        (root / "patterns").chmod(0)
        try:
            assert run(ours, "-Xpatterns", "left", "right") == (97, b"", b"")
            for option in directions:
                args = (option + "=patterns", "left/main")
                want = run(theirs, *args)
                assert want[0] == 2 and run(ours, *args) == want
        finally:
            (root / "patterns").chmod(mode)
    # Without the option, the original still follows live links.
    assert run(ours, "-u", "a/live", "b/live") == run(theirs, "-u", "a/live", "b/live")
    assert before == snapshot(root)
    print(len(calls) + 1, "calls matched, inputs unchanged")
