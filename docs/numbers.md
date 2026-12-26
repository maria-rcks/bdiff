# Numbers

Measured on December 26, 2026 on commit `9c19504`, on a virtual machine with 4 cores of an AMD EPYC 4585PX, files in memory (`/dev/shm`). Each round runs the programs in a per-round shuffled order (`bench/turns.c`), so no program always runs after the same one. All 15 workloads were run twice with `bench/run.py --save` (which checks output against GNU diff 3.10 on every row), and the table has the mean of both medians. Other guests of the machine took less than 0.1% of the processor time (0.04% steal). Compare within a row. Bold is the best time among those with the same answer as GNU diff 3.10, where both runs agree on it by at least 3%.

¹ prints another edit or another form than GNU diff. "no" means an error or an option that isn't there.

| | bdiff | GNU 3.10 | GNU 3.12 | BusyBox 1.36 | git 2.43 | Blood's bdiff 0.0.22 |
|---|---|---|---|---|---|---|
| two small files, same | **0.17 ms** | 0.48 ms | 0.47 ms | 0.32 ms | 0.64 ms | 0.43 ms |
| two small files | **0.20 ms** | 0.51 ms | 0.51 ms | 0.36 ms ¹ | 0.74 ms ¹ | 0.47 ms |
| two small files; `-u` | **0.21 ms** | 0.52 ms | 0.52 ms | 0.36 ms | 0.73 ms ¹ | 0.48 ms |
| 100 KB, 12 changes; `-u` | **0.42 ms** | 0.94 ms | 0.91 ms | 6.33 ms ¹ | 1.66 ms ¹ | 0.68 ms |
| 1 MB, 20 changes; `-u` | **1.09 ms** | 3.86 ms | 3.90 ms | 518 ms ¹ | 8.63 ms ¹ | 1.45 ms ¹ |
| 1 MB, 20 changes; `-uw` | **2.56 ms** | 5.48 ms | 7.20 ms | 522 ms ¹ | 9.86 ms ¹ | 3.08 ms ¹ |
| 1 MB, 1500 changes; `-u` | **2.25 ms** | 4.33 ms | 4.52 ms | 601 ms ¹ | 9.19 ms ¹ | 2.42 ms |
| 1 MB, shuffled lines | **137 ms** | 354 ms | 305 ms | 397 ms ¹ | 37 ms ¹ | 124 ms ¹ |
| 20,000 lines of 5 kinds | **28 ms** | 57 ms | 56 ms | 1.0 s ¹ | 13 ms ¹ | 53 ms |
| 100 MB, same | 17 ms | 63 ms | 63 ms | 61 ms | 40 ms | **14 ms** |
| 100 MB, last line; `-q` | **0.18 ms** | 0.53 ms | 0.53 ms | 1.3 s | 0.74 ms ¹ | 0.50 ms |
| 100 MB, 30 changes; `-u` | **36 ms** | 972 ms | 1.1 s | over 10 s | 1.6 s ¹ | 81 ms |
| 100 MB, 30,000 changes; `-u` | 120 ms | 1.3 s | 1.3 s | over 10 s | 1.7 s ¹ | 121 ms |
| 10,000 files, 100 changed; `-ru` | **22 ms** | 78 ms | 68 ms | 101 ms ¹ | no | 61 ms |
| 10,000 files, 100 changed; `-rq` | **21 ms** | 52 ms | 45 ms | 105 ms | no | 58 ms |

The "1 MB" files have 30,000 lines, the "100 MB" files 3.4 million.

**Won 13 of 15, level 1, lost 1**, counting programs with the same answer.

- **Lost:** 100 MB, same, 1.22 and 1.24 times the time of Blood's bdiff (17 ms vs 14 ms). Blood's bdiff streams both files in 3.1 MB of memory, while bdiff maps both files (191 MB peak).
- **Level:** 100 MB with 30,000 changes, 1.02 and 0.98 times the time of Blood's bdiff (120 ms vs 121 ms; both about 10 times faster than GNU diff). bdiff works on a copy of both files (309 MB peak vs Blood's 251 MB) so its output stays right if someone writes to them meanwhile; Blood's reads them where they are.
- **Multi-threaded rows:** 1 MB shuffled lines (0.45 times GNU 3.12 in both runs) and 20,000 lines of 5 kinds (0.56 and 0.52 times Blood's bdiff). bdiff spreads this work across the 4 cores while the others use one, so these wins depend on free cores and can flip on a busy machine.
- **Lost to another answer:** 1 MB shuffled lines to git (37 ms ¹) and Blood's bdiff (124 ms ¹), and 20,000 lines of 5 kinds to git (13 ms ¹).

A second set of files (`--second`), with other sizes and contents, was run once on `9c19504`. bdiff won the same 13 rows, lost 100 MB same to Blood's bdiff (7.09 ms vs 6.27 ms, 1.13x), and trailed Blood's bdiff slightly on 100 MB with 30,000 changes (42 ms vs 40 ms, 1.05x).

## Memory

Peak in MB (max across both runs). For two large files of the same size, bdiff's number includes the files themselves, which are mapped at first and shared with the system's cache.

| | bdiff | GNU 3.10 | GNU 3.12 | BusyBox | git | Blood's bdiff |
|---|---|---|---|---|---|---|
| two small files, same | 1.8 | 2.2 | 2.2 | 1.8 | 4.7 | 3.0 |
| two small files | 1.8 | 2.3 | 2.3 | 1.8 | 4.9 | 3.0 |
| two small files; `-u` | 1.8 | 2.3 | 2.3 | 1.8 | 4.9 | 3.0 |
| 100 KB, 12 changes; `-u` | 1.8 | 2.7 | 2.7 | 1.8 | 5.5 | 3.3 |
| 1 MB, 20 changes; `-u` | 2.9 | 6.1 | 6.1 | 3.1 | 12 | 5.0 |
| 1 MB, 20 changes; `-uw` | 2.9 | 5.9 | 5.9 | 3.1 | 12 | 6.5 |
| 1 MB, 1500 changes; `-u` | 5.0 | 6.2 | 6.2 | 3.1 | 12 | 5.8 |
| 1 MB, shuffled lines | 14 | 6.2 | 6.3 | 21 | 12 | 7.8 |
| 20,000 lines of 5 kinds | 7.2 | 3.9 | 3.9 | 52 | 7.0 | 4.1 |
| 100 MB, same | 191 | 192 | 192 | 1.7 | 195 | 3.1 |
| 100 MB, last line; `-q` | 1.7 | 2.2 | 2.2 | 157 | 4.6 | 3.0 |
| 100 MB, 30 changes; `-u` | 192 | 433 | 433 |  | 797 | 238 |
| 100 MB, 30,000 changes; `-u` | 309 | 447 | 447 |  | 808 | 251 |
| 10,000 files, 100 changed; `-ru` | 2.9 | 2.4 | 2.4 | 2.2 |  | 3.0 |
| 10,000 files, 100 changed; `-rq` | 2.7 | 2.2 | 2.2 | 2.2 |  | 3.0 |

## Size on disk

bdiff 756 KB, all of it (static). GNU diff 3.10 is 135 KB (GNU 3.12 is 148 KB) plus the C library. Blood's bdiff 1.2 MB, BusyBox 2.0 MB with all its tools, git 3.9 MB.

## Not measured

- uutils diffutils and toybox diff: uutils is not installed on this machine, and the installed toybox 0.8.9 does not include `diff`.
- FreeBSD's diff: its Linux port needs a library that the test machine's distribution doesn't have.
- difftastic, delta, diff-so-fancy, riff and others print forms of their own, for people to read.

## Again

`bench/run.py` runs all rows. `RIVALS` names a file with one program per line: its name, a tab, and how to call it, with `{}` for options and files. Pass `--save FILE` to verify output equality on the 100 MB rows too, and `--second` for the second set of files.
