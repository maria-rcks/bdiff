# Exact single-file patches

```sh
./build-patch.sh
out/patch --dry-run -s src/example.txt < change.patch
out/patch -s src/example.txt < change.patch
```

To read the same patch from a named file, use either spelling below.

```sh
out/patch --dry-run -s -i change.patch src/example.txt
out/patch -s --input=change.patch src/example.txt
```

For bos, build from the repository root with Blood 0.0.22, clang 16 or newer, lld and musl-dev. Set `MUSL` to the directory containing `crt1.o` and `libc.a` if needed. Package `out/patch` as `patch` alongside `out/diff`. The two builds are independent. The patch executable is static Linux x86-64-v3 with the `blood-tool` note. It has no fallback.

## What it accepts

Give `-s` and one existing target. Add `--dry-run` once to check the edit without saving it. The unified diff may include or omit its pair of file headers. Only the explicit target argument selects the file to edit. Header paths never select a destination.

The patch comes from standard input unless you give one `-i CHANGE` or `--input=CHANGE`. A named input must be a readable regular file distinct from the target. Read-only patches work. Symlinks at any level, `..` components, pipes, duplicate input options and empty names are refused. Use `./-name` for a filename starting with a dash. Omit the input option for stdin. A missing or invalid named input never falls back to stdin.

Hunks must apply in order at their stated line numbers, with exact context, deletions, counts and final newlines. Zero-context edits, empty ranges, multiple hunks and the English `\ No newline at end of file` marker work. The file and patch can each be up to 16 MiB and must contain no NUL bytes.

The marker can describe the old file, the new file or both. If the patch ends immediately after the complete marker, its own line feed is optional. Hunk rows still need a line feed.

There is no path stripping, offset search, fuzz, reversal, file creation or removal, or multi-file input. Deleting all lines leaves an empty file. A mismatch exits 1. Invalid input, unsafe targets and I/O errors exit 2. Success is silent and exits 0. Errors go to standard error. No backups or rejects are produced.

## Line endings

With LF headers, the patch preserves every carriage return in a file row. A patch converted as a whole to CRLF must start with a unified file header (`--- `) or a Git header (`diff --git `). If the first header ends in CRLF, every line feed in the patch must have a preceding carriage return. The parser removes exactly one such carriage return per line before checking the patch. A CRLF line in the original file therefore appears as CR CR LF in a converted patch.

The target is never converted. A mismatch fails without retrying another interpretation. Headerless CRLF hunks and mixed patch line endings are refused, even when GNU patch 2.8 would accept them. Mixed line endings in the file content still work when the hunk matches exactly.

## Git text diffs

An ordinary `git diff --no-color -- src/example.txt` for one modified file can start with these four lines, followed by unified hunks.

```diff
diff --git a/src/example.txt b/src/example.txt
index 6970fa3..e011e1f 100644
--- a/src/example.txt
+++ b/src/example.txt
```

All four paths must use the same spelling and quoting for the relative name. Git's standard `a/` and `b/` prefixes must appear consistently or be omitted everywhere, as in `git diff --no-prefix`. When all four names are identical, a leading `a/` or `b/` is part of the path. Only the explicit target is edited. It can have a different name. The paths in the patch are never opened.

Spaces and raw UTF-8 bytes are allowed. In double-quoted names, the parser accepts Git's `\t`, `\n`, `\"`, `\\` and three-digit octal escapes from `\200` to `\377`. This covers UTF-8 names with `core.quotePath` on or off. Other escapes, literal control characters, empty components, `.` and `..` are refused. The parser checks the spelling directly, so an octal escape cannot stand for a dot, slash or NUL.

The index line must give two nonzero object IDs of 4 to 64 lowercase hexadecimal digits and one unchanged regular-file mode, `100644` or `100755`. IDs are checked for syntax only. Exact hunk contents determine whether the edit applies. The target keeps its own permissions.

Binary patches, mode changes, adds, deletes, copies, renames, combined diffs and a second patch are refused. Both a dry run and a real edit validate the entire input before any replacement.

## Dry runs

`--dry-run` opens the target and any named input with Linux `O_NOATIME`, applies all hunks in memory and checks that the target still matches the initial file information. It leaves file contents and metadata alone and creates no temporary files. Linux can deny `O_NOATIME` for a readable patch owned by another user. A dry run cannot test whether a later write, sync or rename will succeed. A real edit checks the file and patch again.

Both modes use the same input and target checks. A missing target, symlink or directory exits 2 even where GNU patch 2.8 reports a failed or ignored hunk and exits 1. An empty patch, a symlink as input or repeated input options also exit 2, even where GNU patch accepts them.

## Replacement

Use an ordinary owner-writable file owned by the caller. The command refuses `..` components, symlinks at any level, hard-linked files, special permission bits and extended attributes. The directory must allow a temporary file. The filesystem needs directory-relative operations, extended attribute listing, file sync and atomic rename. The command also uses Linux `getrandom` for the temporary name.

The entire edit is checked in memory before a temporary file is created beside the target. The replacement keeps the group and permission bits. After writing, syncing and closing it, the command checks the target's identity, size, mode, ownership and timestamps again before renaming.

For a real edit, the command opens `.` relative to the pinned parent directory before creating the temporary file. This gives it a descriptor it can sync after the rename. If Linux denies read access (`EACCES`), the edit can still succeed with write and search permissions alone and skips the directory sync. Other errors opening the directory for sync stop the edit before replacement.

If the directory sync fails, the command exits 2 and reports `patch applied but could not sync parent directory`. The new file is already visible. Check the target before retrying. Use a trusted directory and serialize writers. Another writer can still race the final check and rename. A crash can leave a temporary file. Durability depends on the filesystem and storage.

## Checks and measurements

Run `uv run --no-project python test/patch.py` after building. Set `ORIGINAL` to an absolute path to `out/diff` to generate the same unified diffs with bdiff. The test compares 36 unified diffs, 11 variants ending immediately after a complete marker and 46 Git patches against GNU patch, first as dry runs and then as real edits. A disposable Git repository supplies 23 edits with and without prefixes. The test also compares six CRLF patches through both stdin and named files. It checks explicit destinations and exercises 164 refusals including mixed prefixes, mixed patch endings, truncated markers, malformed Git headers, a second patch, a late hunk mismatch, a short write and a concurrent edit. It checks timestamps and uses Linux inotify to detect even short-lived files during dry runs.

The named-input checks compare both spellings with GNU patch on a Git diff and a two-hunk edit with and without a line feed after the final marker. They also cover conflicting stdin, missing and malformed inputs, permissions, ambiguous options and unsafe paths.

The stripped build measured 138,992 bytes on m64 with clang 19, up 64 bytes from `fc2e5ae`. The timings below cover real edits on the earlier build at `f71b36e`, before directory syncing. They are median wall times for 21 verified calls per program after three warmups, alternating order on one low-priority core. Python supplied a GNU diff 3.10 patch through stdin and captured both streams. Startup and file replacement on tmpfs are included. File preparation and result checks are excluded.

| Original | Hunks | GNU patch 2.8 | out/patch |
|---|---:|---:|---:|
| 76 bytes | 1 | 1.24 ms | 0.77 ms |
| 19,456 bytes | 8 | 1.43 ms | 0.93 ms |

These are small host checks. Storage with a higher sync cost and bos were not measured.
