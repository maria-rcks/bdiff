# Origins

Everything that was read to write bdiff, and what for. No source of GNU diffutils, GNU patch, gnulib, git's xdiff, LibXDiff, BusyBox or toybox was opened.

## Read

| What | For |
|---|---|
| E. Myers, "An O(ND) Difference Algorithm and Its Variations", 1986 | the comparison |
| The manual of GNU diffutils, and `diff --help` | the options |
| The output of GNU diff 3.10 as Debian 13 ships it, on made-up files and on public histories | everything else: which edit is picked, all formats, messages and exit codes. [docs/choices.md](docs/choices.md) has the experiments |
| The manual page of GNU patch 2.7.6, the NEWS file and `--help` of 2.8, and the results of running Debian 12's 2.7.6-7 and then Debian 13's 2.8 on made-up files, also with Debian's ed 1.19 and 1.21 for it to call | `patch`: which file is meant, where a hunk goes, messages, backups, rejects, exit codes, scripts for `ed` and `--merge` |
| The manual of GNU diff3, `diff3 --help` and the output of 3.10 as Debian 13 ships it, on made-up files and with other programs in the place of the `diff` it starts | `diff3`: what is one block, all forms, messages and exit codes |
| The manual of GNU sdiff, `sdiff --help` and the output of 3.10 as Debian 13 ships it, on made-up files, with other programs in the place of the `diff` and the editor it starts, and what `diff` prints with the option `--sdiff-merge-assist` | `sdiff`: what it passes on, questions, files for the editor, messages and exit codes |
| The names of the files in GNU patch's source package, which was unpacked for its manual page | nothing |
| Blood 0.0.19 and 0.0.20 (MIT): `docs/guide`, `skills/blood/SKILL.md` and its references, signatures in `std`, single functions in `std/os/fd.blood`, `std/bytes/ops.blood`, `std/sys/fs/stat.blood`, `std/vec.blood` and `std/hash_fast.blood`, lines of `pkg/jni` and `pkg/pty`, and in `std/rt/buf.blood` and `std/rt/arena.blood` how the runtime starts | using the language, and skipping its start-up checks |
| `src/original.blood` of burl (MIT, same owner) | how to declare `execv`, in an earlier version |
| Notes of the same owner on how small programs start quickly | the build and `src/memory.c`, which was written from them without the code they mention |
| `build/start.c`, `test/alone.sh`, `test/handover.py` and ORIGINS.md of bproc (MIT, same owner), and the owner's rules for finding the original | `src/gate.c`, which is an adapted copy of `start.c`, and the tests for what stands in the original's place |
| README and ORIGINS.md of brep, README, build script and license files of burl, the file list of bernel | how a repository of this family looks |

## Seen, and not opened

- Blood ships a package `pkg/diff` and an app `apps/bdiff`. Both mention GNU in comments, and what they were written after isn't stated. Only their READMEs were read. The app is measured as a rival.
- brep's code. Parts of it are written after GNU sources.
- The sources of the rivals in docs/numbers.md. toybox, uutils and Blood's bdiff were built from source for the measurements, the others came as packages.
- An earlier `diff` by another agent of the same owner, which had looked into GNU's source.

## What can't be excluded

bdiff was written by an AI model. Such a model has met GNU diff and GNU patch in its training, and the shape of some guesses in the experiments surely comes from there: that runs of changes slide, that frequent lines are treated apart, that a deep search is cut off. For `patch` it is the search for a hunk's place, outwards from where it should be, with less context at each step. Each rule and each number was then measured on the program, as docs/choices.md describes, and nothing was copied from a source.
