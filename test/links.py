#!/usr/bin/env python3
"""Compare --no-dereference with GNU diff, failing on any handover."""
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
    guard.write_text("#!/bin/sh\nexit 97\n")
    guard.chmod(0o700)
    env = dict(os.environ, BDIFF_ORIGINAL=str(guard), LC_ALL="C", TZ="UTC0")

    def run(program, *args):
        p = subprocess.run(["diff", *args], executable=program, env=env, cwd=root,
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
    ]
    for args in cases:
        args = ("--no-dereference", *args)
        want, got = (run(program, *args) for program in (theirs, ours))
        assert want == got, (args, want, got)
    # Without the option, the original still follows live links.
    assert run(ours, "-u", "a/live", "b/live") == run(theirs, "-u", "a/live", "b/live")
    assert before == snapshot(root)
    print(len(cases) + 1, "calls matched, inputs unchanged")
