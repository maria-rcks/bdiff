# patch

`out/patch` applies diffs as GNU patch 2.8 does: the same files, modes, backups, rejects, messages and exit codes. It is one static program that never starts another one.

```sh
./build-patch.sh
out/patch -p1 < change.patch
out/patch -R src/example.txt < change.patch
out/patch -p1 --dry-run -i change.patch
```

It takes unified, context, normal and git diffs and scripts for `ed`, several files in one input, and all options of GNU patch 2.8 (`patch --help` lists them). That includes offsets and fuzz, `-R`, `-N`, `-f` and `-t`, new, deleted, renamed, copied and empty files, symbolic links and modes from git diffs, CRLF, missing newlines at the end, backup names, `-D`, `-o`, `-r` and the questions at a terminal.

For bos, build from the repository root with Blood 0.0.28, clang 16 or newer, lld and musl-dev. Set `MUSL` to the directory containing `crt1.o` and `libc.a` if needed. Package `out/patch` as `patch` alongside `out/diff`. The two builds are independent.

## Safety

- Each new text is written in full to a temporary file beside the target, which then takes its place in one step. When it replaces a file it is synced to disk before that. If the disk fills up or a write fails, the original stays and the temporary file is removed.
- A name from a patch that is absolute or has a `..` in it is never used. Folders are opened one after the other from the starting folder, and a symbolic link on the way that leads out of it stops that patch. This holds for links that the same input made. Files named on the command line may be anywhere, as with GNU patch.
- A symbolic link in the place of a file is not written through. A file of rejects or a backup replaces a link of that name.
- Files that move are removed under the old name last, after everything else is written. If a later patch in the input is broken, nothing is removed.

## Refused

These end with exit code 2, before anything is written for that file.

- `--merge` where a hunk doesn't fit and its place isn't beyond doubt. See [below](#merging).
- `--merge` together with `-l`.
- `-x` with a number other than 0.

As with GNU patch, binary git diffs are named, skipped, and make the exit code 1. `-g` is accepted, but no version control system is asked for files.

## Scripts for ed

`diff -e` writes them. GNU patch lets the commands `a`, `c`, `d`, `i` and `s/.//` through and hands the script to `ed`. Here they are carried out inside, so no `ed` is needed and nothing is started. A script that `ed` would stop at is refused with the same message and exit code, and the file stays as it was. As in GNU patch, text that holds such a command counts as a script when no diff follows, so a damaged patch can end in `ed FAILED`.

## Merging

With `--merge`, a hunk that fits is applied as usual. One that doesn't gets the conflict written into the file, or is reported as merged or already applied, when it is clear which part of the file it is about. There are three ways to be sure.

The lines around its changes are in the file as they are, in one place only, and:

- there are three or more of them on one side at least. With fewer on the other side the hunk has to be at the beginning or the end of the file, and to have one change;
- none of the lines that change, and none that stand there instead, is also among those around;
- the lines that are replaced and those that stand there instead are together no more than the lines around on one side, which mostly are three. Up to three lines behind the place where the hunk should be, each may be as many.

Or lines around the changes were edited too, and:

- there are as many of them before the changes as behind, two or more;
- lost and foreign lines are together no more than those on one side;
- no other part of the file comes as close, and none keeps more of the lines;
- the lines can be told apart: there is only one way to match as many of them.

Then old, new and present lines are merged three ways, and changes of both sides without a common line in between are one conflict.

All other hunks are tried in a third way. Every part of the file that differs from the old lines by 12 lines at most is a place they could mean, and there are several ways to choose: the fewest lost and foreign lines, the fewest when one in the place of another counts once, the nearest to where the hunk should be, the longest. A hunk is merged when:

- all of these come to the same text, or in the middle of a file the place where the hunk should be has fewer lost and foreign lines than any other;
- no place that is as close gives another text or leaves a choice of which lines are the same, and none that keeps as many lines and is hardly further off;
- lost and foreign lines are five at most and no more than twice the lines around, or no more than those if it isn't where it should be. At the beginning of a file it is three;
- where it comes to a conflict, more than half of the old lines are still there, and at the beginning of a file no more are lost and foreign than there are lines around.

A hunk comes behind all lines that the one before it was about. One with fewer lines around it before its changes than behind belongs to the beginning of the file, and the other way round to its end.

GNU patch also merges the rest, by looking for the text that is most alike. What it takes among several places depends on sizes and distances in ways that are only known from measuring. Everything else is refused, and the file stays as it was. That is mostly where more was edited than there are lines around, where a hunk has little around its changes, and where one place could be taken for another. When a change that is there already is followed by one that isn't, in one hunk, GNU patch writes the second in a wrong place, so that is refused as well.

With files of 4 to 60 lines and one to three edits on each side, 6 of 100 merges are refused that GNU patch does without a conflict, and 67 of 100 of those where it writes one.

## Meant to be different

- `--dry-run` carries a script for `ed` out in memory, and fails if it's broken. GNU patch only says that it would run it.
- A file that `-o` makes from a script has ordinary permissions. GNU patch makes it readable for its owner only.
- `--dry-run` with `-o FILE` doesn't write `FILE`. GNU patch does.
- `-o FILE` leaves an existing `FILE` alone when nothing in the input was a patch. GNU patch empties it.
- `--dry-run` refuses a new file behind a link that leads out, as the real run does. GNU patch only refuses in the real run.
- A context hunk with `!` lines whose other half is missing is refused. GNU patch drops those lines and reports success.
- After a move over a file that has its backup already, that backup stays. GNU patch can replace it with a text that is patched in part.
- A normal diff whose first command isn't indented like the lines behind it is an error. GNU patch reads the same line forever when the file is named on the command line.
- `--merge` starts a new line for text that goes behind a last line without a line feed. GNU patch glues the two together.
- A read-only file that is patched twice in one input, and gets a backup, stays patched as far as it goes. GNU patch can't replace its own read-only backup, and stops or crashes.
- `--version` names GNU patch 2.8 in its first line, for scripts, and then this program.

## Known differences

Found with random patches, all of them rare:

- `--merge`, a hunk that only takes lines out and is applied already: the message can name another line.
- `-u` or `-c` with a diff of the other kind: which part is taken for garbage.
- Damaged patches: when both give up, the message may name another line. In about one of 45 one program accepts a line that the other doesn't. It's nearly always GNU patch that does, and it can write that line into the file.
- Git diffs that change, move or copy one file several times in one input, which git doesn't write. GNU patch then sometimes patches the text from before, or leaves an earlier patch out. Here each follows the one before it.
- A git diff that moves a file to its own name and changes it, when it isn't there: GNU patch reports success and makes nothing, unless `-b` is given. Here the text is written. The same goes for a new file under a name that a move had already filled with nothing.
- A file name with a line feed in it: both refuse to write it, with different words.
- A file without a line feed at its end, when a hunk that fits only with fuzz adds lines behind it: GNU patch glues the first one to the last line.
- Backups in an input with several patches: GNU patch sometimes leaves one out, it seems by the number of a file on the disk, which can be used again.

## Checks

`uv run --no-project python test/patch.py 30` compares both programs: output, exit code and every file with its mode. `GNU_PATCH` names the original if it isn't `/usr/bin/patch`. It has to be 2.8, as Debian 13 ships it. 2.7.6 differs in backups, in files that aren't there, in blanks around line numbers and in zero bytes.

Scripts for `ed` need an `ed` that GNU patch can call, and are left out without one. Debian 13's ed 1.21 was used.

Of 5,608 hand-written cases, 1,008 with times in the header, and 42 dialogues at a terminal none differ, except where the lists above say so. Of 1,353 good patches with one line lost, doubled, changed or added, none is taken that GNU patch refuses, and none ends in another file. 10,136 normal diffs have one byte lost, added or swapped with the next, or a command with odd ranges. All of them end the same, but for a few on which GNU patch hangs.

The last part makes up patches at random. A run of 25 seconds for each kind, with seed 31337:

| Kind | Cases | Differ | Same end, other words | Refused, file untouched |
|---|---:|---:|---:|---:|
| one file, unified, context or normal | 1,125 | 1 | 0 | |
| several files and formats | 818 | 3 | 4 | |
| git diffs that change, move and copy the same few files | 755 | 15 | 0 | |
| damaged patches | 850 | 15 | 86 | |
| scripts for `ed` | 1,080 | 0 | 0 | |
| `--merge`, mostly hunks that fit | 1,324 | 0 | 0 | 692 |
| `--merge`, with the same places changed on both sides | 1,270 | 0 | 0 | 725 |

For `--merge` alone, 108,668 more merges were made up with the last three kinds and with pieces of real code. Three differed: GNU patch wrote a conflict in two that merge cleanly here, and in one the marks stand two lines apart.

Run it as an ordinary user. As root, or with `unshare -r`, every file can be written, and the cases with read-only files test nothing.

Real patches: the last 44 commits each of bdiff and brep, as git and plain diffs, forwards and with `-R`. All 528 gave the same files and messages.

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
