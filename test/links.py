#!/usr/bin/env python3
"""Compare file and directory options with GNU diff and check early handover."""
import fcntl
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

    def run(program, *args, locale="C", stdin=b"stdin\n"):
        p = subprocess.run(["diff", *args], executable=program, env=dict(env, LC_ALL=locale), cwd=root,
                           input=stdin, capture_output=True, timeout=5)
        return p.returncode, p.stdout, p.stderr

    assert run(ours, "--speed-large-files", "--version")[0] == 97, "fallback guard did not run"
    for arg, marker in (("--version", b"bdiff"), ("--help", b"Usage: diff")):
        code, out, err = run(ours, arg)
        assert code == 0 and marker in out and not err, (arg, code, out, err)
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
    (root / "stdin-copy").write_bytes(b"stdin\n")
    os.mkfifo(root / "pipe")

    # Two changes far enough apart for separate function headings with -p.
    source = (b"int first(void)\n{\n  int x = 1;\n  x++;\n  x++;\n  return x;\n}\n\n"
              b"int second(void)\n{\n  int y = 2;\n  y++;\n  y++;\n  return y;\n}\n")
    (root / "old.c").write_bytes(source)
    (root / "new.c").write_bytes(source.replace(b"return x;", b"return 1;").replace(b"return y;", b"return 2;"))

    # Four common lines split the hunks at -U1 and join them at -U2.
    (root / "old.txt").write_bytes(b"\nold\n\n \n\t\n\nbefore\n\nend")
    (root / "new.txt").write_bytes(b"\nnew\n\n \n\t\n\nafter\n\nend")
    (root / "gap").write_bytes(b"first\n\nlast")
    (root / "filled").write_bytes(b"first\nvalue\nlast")
    (root / "joined").write_bytes(b"first\nlast")
    (root / "expanded").write_bytes(b"a       b\r\n        text\r\n")

    for folder, last in (("old", "before"), ("new", "after")):
        (root / folder).mkdir()
        (root / folder / "file").write_bytes(("écho\n  a\n  b\n  c\n界\t" + last + "\n").encode())
    for opts in (("-ry", "-W30"), ("-rup",), ("-rp",)):
        want, got = (run(p, *opts, "old", "new", locale="C.UTF-8") for p in (theirs, ours))
        assert want == got, (opts, want, got)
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
    for opts in (("-p",), ("--show-c-function",), ("-p", "-Lold", "--label=new"),
                 ("-pc",), ("-cp",), ("-p", "-u"), ("-up",), ("-p", "-C0"), ("-U1", "-p")):
        calls.append((*opts, "old.c", "new.c"))
    calls.extend([("-sp", "old.c", "old.c"), ("-pq", "old.c", "new.c"),
                  ("-p", "-Lold", "-Lnew", "-", "new.c"),
                  ("--show-c-function", "-Lold", "-Lnew", "old.c", "-")])
    for horizon in (("--horizon-lines=0",), ("--horizon-lines", "0")):
        calls.extend([
            ("-u", *horizon, "old.c", "new.c"),
            (*horizon, "-p", "old.c", "new.c"),
            ("-up", *horizon, "-Lold", "-Lnew", "-", "new.c"),
            ("-u", "-Lold", "-Lnew", *horizon, "old.c", "-"),
            ("-r", *horizon, "left", "right"),
        ])
    calls.append(("-U1", "--horizon-lines=00", "--horizon-lines", "0", "old.c", "new.c"))
    calls.extend([
        ("-qt", "old.txt", "new.txt"),
        ("-tqs", "left/same", "right/same"),
        ("--brief", "--expand-tabs", "binary", "empty"),
        ("--expand-tabs", "-qrs", "left", "right"),
        ("-rqNt", "left", "right"),
        ("-qy", "--expand-tabs", "--suppress-blank-empty", "-", "gap"),
        ("-qT", "old.txt", "new.txt"),
        ("-Tqs", "left/same", "right/same"),
        ("--brief", "--initial-tab", "binary", "empty"),
        ("--initial-tab", "-qrs", "left", "right"),
        ("-qtT", "gap", "filled"),
        ("-qt", "--tabsize=4", "old.txt", "new.txt"),
        ("--tabsize", "1", "-Tqs", "left/same", "right/same"),
        ("--brief", "--tabsize=8", "binary", "empty"),
        ("--tabsize=4", "-qtT", "--tabsize", "04", "-rs", "left", "right"),
        ("-qy", "--color=always", "--suppress-blank-empty", "-tT", "-", "gap"),
        ("-qnT", "--color=always", "-", "stdin-copy"),
    ])
    for form in ("-y", "-e", "-n"):
        calls.extend([
            ("-q", form, "--color=always", "old.txt", "new.txt"),
            ("-q", form, "--color=always", "left/same", "right/same"),
            (form, "--color=always", "--brief", "-s", "left/same", "right/same"),
            ("--color=always", "-qs", form, "-", "stdin-copy"),
            ("--color=always", "-qs", form, "gap", "-"),
        ])
    calls.extend([
        ("--side-by-side", "--left-column", "-W40", "-qs", "--color=always", "left", "right"),
        ("-qysB", "--suppress-common-lines", "--color=always", "gap", "joined"),
    ])
    for opts in ((), ("--left-column",), ("--suppress-common-lines",)):
        side = ("-y", "-W30", "--color=always", *opts)
        calls.extend([
            (*side, "-Bs", "gap", "joined"),
            (*side, "--ignore-blank-lines", "joined", "gap"),
            (*side, "-B", "old.txt", "new.txt"),
            (*side, "gap", "joined"),
            (*side, "joined", "gap"),
            (*side, "old.txt", "new.txt"),
            (*side, "filled", "-"),
            (*side, "-", "filled"),
            (*side, "-s", "left/same", "right/same"),
        ])
    suppress = "--suppress-blank-empty"
    for form, long_form in (("-e", "--ed"), ("-n", "--rcs")):
        calls.extend([
            (form, suppress, "gap", "joined"),
            (form, suppress, "joined", "gap"),
            (form, suppress, "-B", "joined", "gap"),
            (long_form, suppress, "--color=always", "empty", "old.txt"),
            (suppress, form, "-s", "-", "stdin-copy"),
            (form, "--color=always", "old.c", "new.c"),
            ("--color=always", form, "-s", "left/same", "right/same"),
            (form, "-s", "--color=always", "binary", "empty"),
            (form, "--color=always", "-s", "old.txt", "new.txt"),
            ("--color=always", long_form, "-Lold", "-Lnew", "-", "gap"),
            (long_form, "--color=always", "gap", "-"),
            (form, "--color=always", "-s", "-", "stdin-copy"),
        ])
    for form in ("-u", "-U0", "-U1", "--unified=2", "-c", "-C0", "-C1", "--context=2", "--side-by-side"):
        calls.append((suppress, form, "old.txt", "new.txt"))
    for form in ("--normal", "-c", "-C0", "-y"):
        for other in ("filled", "joined"):
            calls.append((form, suppress, "gap", other))
            calls.append((form, suppress, other, "gap"))
    calls.extend([
        ("-By", suppress, "-s", "--left-column", "gap", "joined"),
        ("-By", suppress, "--suppress-common-lines", "joined", "gap"),
        ("-qy", suppress, "--color=always", "-", "gap"),
    ])
    for opts in ((), (suppress,)):
        color = ("--color=always", "-Lold", "--label=new", *opts)
        calls.extend([
            ("-c", *color, "old.txt", "new.txt"),
            (*color, "--context=1", "old.txt", "new.txt"),
            ("-C0", *color, "gap", "joined"),
            ("-C0", *color, "joined", "gap"),
            ("-c", *color, "filled", "gap"),
            ("-p", *color, "old.c", "new.c"),
            ("-c", *color, "-", "gap"),
            ("-c", *color, "gap", "-"),
        ])
    calls.extend([
        (suppress, "old.txt", "empty"),
        (suppress, "empty", "old.txt"),
        (suppress, "--color=never", "gap", "filled"),
        ("--normal", suppress, "--color=auto", "filled", "gap"),
        (suppress, "--color=always", "gap", "joined"),
        ("--normal", "--color=always", suppress, "joined", "gap"),
        (suppress, "--color=always", "gap", "filled"),
        ("--normal", suppress, "--color=always", "filled", "gap"),
        ("--color=always", suppress, "old.txt", "empty"),
        ("--color=always", suppress, "empty", "old.txt"),
        ("--normal", "gap", "filled"),
        ("-u", suppress, "--color=always", "gap", "filled"),
        ("-c", "old.txt", "new.txt"),
        ("-p", suppress, "-Lold", "--label=new", "old.c", "new.c"),
        ("-c", suppress, "-Lold", "-Lnew", "-", "gap"),
        ("-c", suppress, "-Lold", "-Lnew", "gap", "-"),
        ("-u", "old.txt", "new.txt"),
        ("-up", suppress, "-Lold", "--label=new", "old.c", "new.c"),
        ("-u", suppress, "empty", "old.txt"),
        ("-u", suppress, "old.txt", "empty"),
        ("-u", suppress, "-Lold", "-Lnew", "-", "new.txt"),
        ("-u", suppress, "-Lold", "-Lnew", "old.txt", "-"),
        ("-u", suppress, "old.txt", "old.txt"),
    ])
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
            (fixed, "-"),
            (option, "-", "left/main"),
            ("-q", fixed, "-"),
            ("-q", option + "=-", "left/main"),
            ("-s", option + "=stdin-copy", "-"),
            ("-s", option + "=-", "stdin-copy"),
            ("-u", "-L", "old", "-L", "new", fixed, "-"),
            ("-u", option + "=-", "--label=old", "--label=new", option, "-", "left/main"),
            (option + "=-", "-"),
            ("-s", option, "-", "-"),
            ("-su", "--label=first", option + "=-", "-"),
            ("-y", option + "=-", "-"),
        ])
        # Two dashes name the same input. Keep the writer open so waiting
        # for EOF fails the test, then check what the next reader receives.
        for flags in (("-s",), ("-q",), ("-qs", "-L", "first", "-L", "second"), ("-qys", "--color=always")):
            args = (*flags, option + "=-", "-")
            expected = run(theirs, *args)
            for program in (theirs, ours):
                read_fd, write_fd = os.pipe()
                with os.fdopen(read_fd, "rb") as stream:
                    with os.fdopen(write_fd, "wb", buffering=0) as writer:
                        writer.write(b"stdin\n")
                        p = subprocess.run(["diff", *args], executable=program, env=env, cwd=root,
                                           stdin=stream, capture_output=True, timeout=5)
                    assert (p.returncode, p.stdout, p.stderr) == expected and stream.read() == b"stdin\n", args
                with (root / "stdin-copy").open("rb") as stream:
                    stream.seek(2)
                    p = subprocess.run(["diff", *args], executable=program, env=env, cwd=root,
                                       stdin=stream, capture_output=True, timeout=5)
                    assert (p.returncode, p.stdout, p.stderr) == expected and stream.tell() == 2, args
        # A brief comparison can stop after the first differing block. Check
        # exactly what a later reader gets from the same pipe.
        for args in (("-q", fixed, "-"), ("-q", option + "=-", "left/main"), ("-tq", fixed, "-"),
                     ("-Tq", fixed, "-"), ("-qy", "--color=always", fixed, "-")):
            results = []
            for program in (theirs, ours):
                read_fd, write_fd = os.pipe()
                with os.fdopen(read_fd, "rb") as stream:
                    with os.fdopen(write_fd, "wb") as writer:
                        writer.write(b"x" * min(8192, fcntl.fcntl(write_fd, fcntl.F_GETPIPE_SZ)))
                    p = subprocess.run(["diff", *args], executable=program, env=env, cwd=root,
                                       stdin=stream, capture_output=True, timeout=5)
                    results.append((p.returncode, p.stdout, p.stderr, stream.read()))
            assert results[0] == results[1], args
    stdin_cases = [
        ((root / "old.txt").read_bytes().expandtabs(4), ("-qt", "--tabsize=4", "-", "old.txt")),
        (b"stdin\n", ("-qTs", "--tabsize", "4", "stdin-copy", "-")),
        (b"main\0src", ("--tabsize=999999999", "-qs", "-", "binary")),
        (b"stdin\t\n", ("-qtT", "-", "stdin-copy")),
        (b"stdin\t\n", ("-Tqsw", "stdin-copy", "-")),
        (b"main\0src", ("-qTs", "-", "binary")),
        (b"stdin\t\n", ("-qt", "-", "stdin-copy")),
        (b"stdin\t\n", ("-tqsw", "stdin-copy", "-")),
        (b"\t\n", ("--expand-tabs", "--brief", "-s", "-", "empty")),
        (b"main\0src", ("-qts", "-", "binary")),
        (b"\n", ("-y", suppress, "--color=always", "-W8", "-", "empty")),
        (b"\n", ("-y", suppress, "--color=always", "-W8", "empty", "-")),
        (b"\n", ("-By", suppress, "--color=always", "-W30", "-", "empty")),
        (b"first\n\nlast\n", ("-y", suppress, "-W30", "--suppress-common-lines", "gap", "-")),
        (b"\n", ("-By", "-W8", "-", "empty")),
        (b"\n", ("-By", "-W8", "empty", "-")),
        (b"first\n\nlast", ("-By", "--color=always", "-", "joined")),
        (b"first\n\nlast", ("-By", "--color=always", "joined", "-")),
        (b"\nfirst\nlast\nextra\n", ("-By", "--color=always", "-W30", "-", "joined")),
        (b"\nfirst\nlast\nextra\n", ("-By", "--suppress-common-lines", "-W30", "joined", "-")),
        (b"first\n \nlast", ("-Byw", "-s", "joined", "-")),
        (b"first\n \nlast", ("-By", "-s", "joined", "-")),
        (b"first\nother\nextra\nlast", ("--side-by-side", "--color=always", "-W32", "-", "filled")),
        (b"first\nother\nextra\nlast", ("-y", "--color=always", "-W32", "filled", "-")),
        (b"first\nlast\n", ("-y", "--color=always", "-", "joined")),
        (b"first\nlast\n", ("-y", "--color=always", "joined", "-")),
        (b"\n", (suppress, "-", "/dev/null")),
        (b"\n", ("--normal", suppress, "/dev/null", "-")),
        (b"\n\n", (suppress, "--color=always", "-", "/dev/null")),
        (b"\n", ("--normal", suppress, "--color=always", "/dev/null", "-")),
        (b"", (suppress, "--color=always", "-", "gap")),
        (b"\n", (suppress, "--color=auto", "-", "/dev/null")),
    ]
    for opts in (("-t",), ("--expand-tabs",), ("-ts",), ("-tLq",), ("-t", "--tabsize=4"),
                 ("-T",), ("--initial-tab",), ("-Ts",), ("-TLq",), ("-T", "--tabsize=4"),
                 ("--tabsize=4",), ("-qE", "--tabsize=4"), ("-qt", "-E"),
                 ("-y", suppress, "-tTE"), ("-y", suppress, "--expand-tabs"),
                 ("-y", suppress, "-T"), ("-y", "--tabsize=3", "-W20"),
                 ("-e", "-t"), ("-nT",), ("-nt",), ("--normal", "--color=always", "-T"),
                 ("-DNAME",), ("-D", "NEW"), ("--ifdef=NEW", "-t"), ("-E",)):
        stdin_cases.append((b"first\n\tbody\tvalue\n\nlast\n", (*opts, "-", "new.txt")))
    for style in ("-uT", "-ut", "-cT", "-ct", "-utTE"):
        stdin_cases.append((b"first\n\tchange\n\nlast", (style, "-Lold", "-Lnew", suppress, "-", "gap")))
    for opts in (("-I", "^v"), ("-I^v.*e$", "-q"), ("--ignore-matching-lines=^v[a-z]*$",),
                 ("-I", "^var", "-I", "^val"), ("-I", "^v", "-s"), ("-I", "^v", "-DNAME"),
                 ("-I", "^v", "-W30", "-y"), ("-I", "^v", "-i"), ("-I", "^v", "-B")):
        for text in (b"first\nvariable\nlast", b"first\nVariable\nlast", b"first\n\nlast",
                     b"first\nvariable\nother\nlast"):
            stdin_cases.append((text, (*opts, "-", "filled")))
    for opts in (("-E",), ("-Eq",), ("-E", "--tabsize=4"), ("-Ei",), ("-EZ",),
                 ("--ignore-tab-expansion",), ("-DNEW", "-E"), ("-DNEW",)):
        stdin_cases.append((b"a\tb\r\n\ttext\r\n", (*opts, "-", "expanded")))
        stdin_cases.append((b"first\nlast", (*opts, "-", "joined")))
    calls.extend([("-DNAME", "left", "right"), ("-DNAME", "joined", "joined"),
                  ("-DNAME", "joined", "gap"), ("-DNAME", "gap", "joined"),
                  ("-r", "-I", "^value", "left", "right")])
    for form in ("-e", "-n"):
        stdin_cases.extend([
            (b"\n", (form, suppress, "-", "empty")),
            (b"\n", (form, suppress, "empty", "-")),
            (b"\n.\n..\n.\n \n\t\n", (suppress, form, "empty", "-")),
            (b"\n.", (form, suppress, "empty", "-")),
        ])
    for args in (("-", "-"), ("-s", "-", "-"), ("-y", "-", "-"), ("-", "gap"),
                 ("gap", "-"), ("gap", "joined"), ("/dev/stdin", "gap")):
        results = []
        for program in (theirs, ours):
            p = subprocess.run(["diff", *args], executable=program, env=env, cwd=root,
                               preexec_fn=lambda: os.close(0), capture_output=True, timeout=5)
            results.append((p.returncode, p.stdout, p.stderr))
        assert results[0] == results[1], (args, results)
    for data, args in stdin_cases:
        want, got = (run(program, *args, stdin=data) for program in (theirs, ours))
        assert want == got, (args, want, got)
    for args in calls:
        want, got = (run(program, *args) for program in (theirs, ours))
        assert want == got, (args, want, got)
    # The guard only returns 97 if it receives the original pipe contents.
    for style in ("-uc", "-en", "-ep", "-I[", r"-Iab\|cd", "-D%"):
        assert run(ours, style, "--color=always", "-", "new.txt") == (97, b"", b""), style
    for option in ("--palette=ad=33:de=35", "-W0", "-u"):
        for form in ("-y", "-By"):
            assert run(ours, form, "--color=always", option, "-", "gap") == (97, b"", b""), option
    for option in ("--palette=ad=33", "-W0", "-u"):
        assert run(ours, "-y", suppress, option, "-", "gap") == (97, b"", b""), option
    for opts in (("-By", "-", "gap"), ("-y", "-W20", "-", "gap"),
                 ("-p", "-U0", "-Lold", "-Lnew", "-", "new.c")):
        for stdin in (b"stdin\n", "écho\n   old\n界\tfoo\ne\u0301\n".encode()):
            want, got = (run(p, *opts, stdin=stdin, locale="C.UTF-8") for p in (theirs, ours))
            assert want == got, (opts, want, got)
    for form in ("-e", "-n"):
        for option in ("-p", "-u", "--palette=ad=33", suppress + "=yes"):
            assert run(ours, form, suppress, option, "-", "new.txt") == (97, b"", b""), (form, option)
        assert run(ours, form, "--color=bad", "-", "new.txt") == (97, b"", b""), form
    for opts in (("-qt", "--tabsize=0"), ("-qT", "--tabsize="),
                 ("-q", "--tabsize", "-1"), ("-q", "--tabsize=4x"), ("-q", "--tabsize=1000000000"),
                 ("-qt", "--tabsize=4", "--tabsize", "8"),
                 ("-q", "--initial-tab=yes"), ("-q", "--initial"),
                 ("-q", "--expand-tabs=yes"), ("-q", "--expand")):
        assert run(ours, *opts, "-", "new.txt") == (97, b"", b""), opts
    for operands in (("-",), ("-", "gap", "filled")):
        assert run(ours, "-qT", *operands) == (97, b"", b""), operands
    for opts in (("-y", "-u"), ("-y", "-W0"), ("-e", "-p"), ("-n", "-Tu")):
        assert run(ours, "-q", "--color=always", *opts, "-", "new.txt") == (97, b"", b""), opts
    for opts in (("--color=bad",), ("-c", "--color=bad"), ("-en",), ("-uc",)):
        assert run(ours, suppress, *opts, "-", "new.txt") == (97, b"", b""), opts
    assert run(ours, "-u", suppress + "=yes", "-", "new.txt") == (97, b"", b"")
    for opts in (("--horizon-lines=1",), ("--horizon-lines", "-1"), ("--horizon-lines=",),
                 ("--horizon-lines=bad",), ("--horizon-lines=0", "--horizon-lines", "1"),
                 ("--horizon-lines=2", "--horizon-lines=0")):
        assert run(ours, "-u", *opts, "-", "new.c") == (97, b"", b""), opts
    assert run(ours, "-", "new.c", "--horizon-lines") == (97, b"", b"")
    for style in ("--normal", "-e", "-n", "-y", "-uc"):
        assert run(ours, "-p", style, "-", "new.c") == (97, b"", b""), style
    for style in ("-p", "-up"):
        args = (style, "-Lold", "-Lnew", "-", "new.c")
        want, got = (run(p, *args, locale="C.UTF-8") for p in (theirs, ours))
        assert want == got, (args, want, got)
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
        for path in ("pipe", "missing", "alias", "left"):
            assert run(ours, fixed, path) == (97, b"", b""), (fixed, path)
            assert run(ours, option, path, "right/main") == (97, b"", b""), (option, path)
            assert run(ours, option + "=-", path) == (97, b"", b""), (option, path)
            assert run(ours, option, path, "-") == (97, b"", b""), (option, path)
        for rest in (("-", "-"), ("-Xpatterns", "-"), ("left/main", "right/main"), ("-Xpatterns", "left/main"),
                     ("-L1", "-L2", "-L3", "left/main"), (fixed, "left/main")):
            assert run(ours, option + "=-", *rest) == (97, b"", b""), (option, rest)
        for rest in ((), ("right/main", "-"), ("right/main", "left/same"),
                     (option + "=./left/main", "right/main")):
            assert run(ours, fixed, *rest) == (97, b"", b""), (fixed, rest)
    for first, second in (directions, directions[::-1]):
        assert run(ours, first + "=-", second, "-", "left/main") == (97, b"", b"")
        for target in ("left/main", "right/main"):
            assert run(ours, first + "=left/main", second, target, "left/same") == (97, b"", b"")
    if os.geteuid() != 0:
        mode = (root / "patterns").stat().st_mode
        (root / "patterns").chmod(0)
        try:
            assert run(ours, "-Xpatterns", "left", "right") == (97, b"", b"")
            for option in directions:
                for other in ("left/main", "-"):
                    args = (option + "=patterns", other)
                    want = run(theirs, *args)
                    assert want[0] == 2 and run(ours, *args) == want
        finally:
            (root / "patterns").chmod(mode)
    # Without the option, the original still follows live links.
    assert run(ours, "-u", "a/live", "b/live") == run(theirs, "-u", "a/live", "b/live")
    assert before == snapshot(root)
    print(len(calls) + len(stdin_cases) + 1, "calls matched, inputs unchanged")
