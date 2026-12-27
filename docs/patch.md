# Exact single-file patches

```sh
./build-patch.sh
out/patch --dry-run -s src/example.txt < change.patch
out/patch -s src/example.txt < change.patch
```

For bos, build from the repository root with Blood 0.0.22, clang 16 or newer, lld and musl-dev. Set `MUSL` to the directory containing `crt1.o` and `libc.a` if needed. Package `out/patch` as `patch` alongside `out/diff`. The two builds are independent. The patch executable is static Linux x86-64-v3 with the `blood-tool` note. It has no fallback.

## What it accepts

Give `-s` and one existing file. Add `--dry-run` once to check the edit without saving it. Use `./-name` for a filename starting with a dash. Feed a unified diff on standard input, with or without its pair of file headers. Only the explicit argument selects a file. Header paths never select a destination.

Hunks must apply in order at their stated line numbers, with exact context, deletions, counts and final newlines. Zero-context edits, empty ranges, multiple hunks and the English `\ No newline at end of file` marker work. The file and patch can each be up to 16 MiB and must contain no NUL bytes.

There is no path stripping, offset search, fuzz, reversal, file creation or removal, or multi-file input. Deleting all lines leaves an empty file. A mismatch exits 1. Invalid input, unsafe targets and I/O errors exit 2. Success is silent and exits 0. Errors go to standard error. No backups or rejects are produced.

## Git text diffs

An ordinary `git diff --no-color -- src/example.txt` for one modified file can start with these four lines, followed by unified hunks.

```diff
diff --git a/src/example.txt b/src/example.txt
index 6970fa3..e011e1f 100644
--- a/src/example.txt
+++ b/src/example.txt
```

All four paths must use the same spelling and quoting for the relative name after the standard `a/` and `b/` prefixes. The explicit target can have a different name. The paths in the patch are never opened.

Spaces and raw UTF-8 bytes are allowed. In double-quoted names, the parser accepts Git's `\t`, `\n`, `\"`, `\\` and three-digit octal escapes from `\200` to `\377`. This covers UTF-8 names with `core.quotePath` on or off. Other escapes, literal control characters, empty components, `.` and `..` are refused. The parser checks the spelling directly, so an octal escape cannot stand for a dot, slash or NUL.

The index line must give two nonzero object IDs of 4 to 64 lowercase hexadecimal digits and one unchanged regular-file mode, `100644` or `100755`. IDs are checked for syntax only. Exact hunk contents determine whether the edit applies. The target keeps its own permissions.

Binary patches, mode changes, adds, deletes, copies, renames, combined diffs and a second patch are refused. Both a dry run and a real edit validate the entire input before any replacement.

## Dry runs

`--dry-run` opens the target with Linux `O_NOATIME`, applies all hunks in memory and checks that the target still matches the initial file information. It leaves file contents and metadata alone and creates no temporary files. It cannot test whether a later write, sync or rename will succeed. A real edit checks the file and patch again.

Both modes use the same diagnostics and target checks. A missing target, symlink or directory exits 2 even where GNU patch 2.8 reports a failed or ignored hunk and exits 1.

## Replacement

Use an ordinary owner-writable file owned by the caller. The command refuses `..` components, symlinks at any level, hard-linked files, special permission bits and extended attributes. The directory must allow a temporary file. The filesystem needs directory-relative operations, extended attribute listing, file sync and atomic rename. The command also uses Linux `getrandom` for the temporary name.

The entire edit is checked in memory before a temporary file is created beside the target. The replacement keeps the group and permission bits. After writing, syncing and closing it, the command checks the target's identity, size, mode, ownership and timestamps again before renaming. Use a trusted directory and serialize writers. Another writer can still race the final check and rename. A crash can leave a temporary file, and the parent directory is not synced.

## Checks and measurements

Run `uv run --no-project python test/patch.py` after building. Set `ORIGINAL` to an absolute path to `out/diff` to generate the same unified diffs with bdiff. The test compares 36 unified diffs and 21 patches from a disposable Git repository against GNU patch, first as dry runs and then as real edits. It checks explicit destinations and exercises 93 refusals including malformed Git headers, a second patch, a late hunk mismatch, a short write and a concurrent edit. It checks timestamps and uses Linux inotify to detect even short-lived files during dry runs.

The stripped build with quoted Git paths measured 135,024 bytes on m64 with clang 19, down from 135,344 bytes. The timings below cover real edits on the earlier build at `f71b36e`. They are median wall times for 21 verified calls per program after three warmups, alternating order on one low-priority core. Python supplied a GNU diff 3.10 patch through stdin and captured both streams. Startup and file replacement on tmpfs are included. File preparation and result checks are excluded.

| Original | Hunks | GNU patch 2.8 | out/patch |
|---|---:|---:|---:|
| 76 bytes | 1 | 1.24 ms | 0.77 ms |
| 19,456 bytes | 8 | 1.43 ms | 0.93 ms |

These are small host checks. Storage with a higher sync cost and bos were not measured.
