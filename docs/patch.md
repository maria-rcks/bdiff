# patch

`out/patch` applies diffs as GNU patch 2.7.6 does: the same files, modes, backups, rejects, messages and exit codes. It is one static program that never starts another one.

```sh
./build-patch.sh
out/patch -p1 < change.patch
out/patch -R src/example.txt < change.patch
out/patch -p1 --dry-run -i change.patch
```

It takes unified, context, normal and git diffs, several files in one input, and all options of GNU patch 2.7.6 (`patch --help` lists them). That includes offsets and fuzz, `-R`, `-N`, `-f` and `-t`, new, deleted, renamed, copied and empty files, symbolic links and modes from git diffs, CRLF, missing newlines at the end, backup names, `-D`, `-o`, `-r` and the questions at a terminal.

For bos, build from the repository root with Blood 0.0.28, clang 16 or newer, lld and musl-dev. Set `MUSL` to the directory containing `crt1.o` and `libc.a` if needed. Package `out/patch` as `patch` alongside `out/diff`. The two builds are independent.

## Safety

- Each new text is written in full to a temporary file beside the target, which then takes its place in one step. When it replaces a file it is synced to disk before that. If the disk fills up or a write fails, the original stays and the temporary file is removed.
- A name from a patch that is absolute or has a `..` in it is never used. Folders are opened one after the other from the starting folder, and a symbolic link on the way that leads out of it stops that patch. This holds for links that the same input made. Files named on the command line may be anywhere, as with GNU patch.
- A symbolic link in the place of a file is not written through. A file of rejects or a backup replaces a link of that name.
- Files that move are removed under the old name last, after everything else is written. If a later patch in the input is broken, nothing is removed.

## Refused

These end with exit code 2, before anything is written for that file.

- Scripts for `ed`, also with `-e`. They are programs, and GNU patch hands them to `ed`.
- `--merge` where a hunk doesn't fit as it is, at any offset. GNU patch would compare line by line, and perhaps write both sides of a conflict. Hunks that fit are applied.
- `--merge` together with `-l`.
- `-x` with a number other than 0.

As with GNU patch, binary git diffs are named, skipped, and make the exit code 1. `-g` is accepted, but no version control system is asked for files.

## Meant to be different

- `--dry-run` with `-o FILE` doesn't write `FILE`. GNU patch does.
- `-o FILE` leaves an existing `FILE` alone when nothing in the input was a patch. GNU patch empties it.
- `--dry-run` refuses a new file behind a link that leads out, as the real run does. GNU patch only refuses in the real run.
- A context hunk with `!` lines whose other half is missing is refused. GNU patch drops those lines and reports success.
- After a move over a file that has its backup already, that backup stays. GNU patch can replace it with a text that is patched in part.
- `--version` names GNU patch 2.7.6 in its first line, for scripts, and then this program.

## Known differences

Found with random patches, all of them rare:

- `-u` or `-c` with a diff of the other kind: which part is taken for garbage.
- A context hunk that leaves out its unchanged half, right before a unified diff for another file: GNU patch reports fuzz or a failure for a hunk that fits. Here it's applied.
- Damaged patches: when both give up, the message may name another line. In about one of 45 one program accepts a line that the other doesn't. It's nearly always GNU patch that does, and it can write that line into the file.
- A damaged part that no longer looks like a patch is passed over as text by both, with exit code 0. In rare cases GNU patch takes such text for an `ed` script and fails.
- Git diffs that change a file several times, also under other names, mixed with read-only files or a file named on the command line: messages and backups differ in some of them.

## Checks

`GNU_PATCH=/path/to/patch-2.7.6 uv run --no-project python test/patch.py 30` compares both programs: output, exit code and every file with its mode. GNU patch 2.8, which Debian 13 ships, answers differently. The one used here was Debian 12's 2.7.6-7.

Of 1,233 hand-written cases, 1,008 with times in the header, and 42 dialogues at a terminal none differ, except where the lists above say so. Of 1,353 good patches with one line lost, doubled, changed or added, none is taken that GNU patch refuses, and none ends in another file. The last part makes up patches at random. A run of 20 seconds for each kind, with seed 31337 and `/usr/bin/patch` hidden:

| Kind | Cases | Differ | Same end, other words |
|---|---:|---:|---:|
| one file, unified, context or normal | 712 | 1 | 0 |
| several files and formats | 516 | 5 | 3 |
| git diffs that change, move and copy the same few files | 512 | 10 | 0 |
| damaged patches | 538 | 12 | 56 |
| `--merge` | 1,976 | 0 | 1,115 refused |

In none of these does this program report success where GNU patch reports a failure.

Real patches: the last 44 commits each of bdiff, brep and bq, as git and plain diffs, forwards and with `-R`. All 528 gave the same files and messages.

The test also fills a small disk and tries names and links that lead out.

## Speed

Medians on m64 with the machine busy, alternating, on tmpfs. Every result was compared.

| | GNU patch 2.7.6 | out/patch |
|---|---:|---:|
| one file of 50 lines | 2.8 ms | 1.4 ms |
| 100 files | 12 ms | 14 ms |
| 10 MB, 100 hunks | 43 ms | 39 ms |
| 10 MB, 20,000 hunks | 128 ms | 87 ms |

On a real disk, syncing each replaced file costs more than on tmpfs. That wasn't measured.
