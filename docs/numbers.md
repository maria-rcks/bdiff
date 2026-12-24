# Numbers

Measured on December 24, 2026 on a virtual machine with 16 cores of an AMD EPYC, files in memory. Each round has an order of its own, so that no program always runs after the same one; before, bdiff always ran right after Blood's. All of that was done twice, and the table has the mean of both medians. Other guests of the machine took less than 1% of the processor time. Compare within a row. Bold is the best time among those with the same answer as GNU diff 3.10, where both runs agree on it by at least 3%, but for the two rows named below.

¹ prints another edit or another form than GNU diff. "no" means an error or an option that isn't there.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils 0.6 | BusyBox 1.38 | toybox 0.8.15 | git 2.55 | Blood's bdiff 0.0.22 |
|---|---|---|---|---|---|---|---|---|
| two small files, same | **0.23 ms** | 0.65 ms | 0.69 ms | 1.53 ms | 0.24 ms | 0.41 ms | 0.94 ms | 0.53 ms |
| two small files | **0.28 ms** | 0.72 ms | 0.78 ms | 1.65 ms ¹ | 0.32 ms ¹ | 0.52 ms ¹ | 1.09 ms ¹ | 0.62 ms |
| two small files; `-u` | **0.29 ms** | 0.72 ms | 0.79 ms | 1.81 ms | 0.32 ms | 0.50 ms ¹ | 1.04 ms ¹ | 0.63 ms |
| 100 KB, 12 changes; `-u` | **0.71 ms** | 1.47 ms | 1.51 ms | 19 ms ¹ | 8.74 ms ¹ | 14 ms ¹ | 2.27 ms ¹ | 1.04 ms |
| 1 MB, 20 changes; `-u` | **1.28 ms** | 4.50 ms | 4.73 ms | 1.9 s ¹ | 722 ms ¹ | 1.4 s ¹ | 7.81 ms ¹ | 1.37 ms ¹ |
| 1 MB, 20 changes; `-uw` | **3.86 ms** | 8.19 ms | 11 ms | no | 750 ms ¹ | 1.4 s ¹ | 12 ms ¹ | 4.18 ms ¹ |
| 1 MB, 1500 changes; `-u` | 3.21 ms | 6.33 ms | 7.23 ms | 2.8 s ¹ | 870 ms ¹ | 1.3 s ¹ | 11 ms ¹ | 3.10 ms |
| 1 MB, shuffled lines | 115 ms | 485 ms | 401 ms | 2.5 s ¹ | 572 ms ¹ | 1.2 s ¹ | 56 ms ¹ | 186 ms ¹ |
| 20,000 lines of 5 kinds | 26 ms | 70 ms | 69 ms | 2.2 s ¹ | 1.4 s ¹ | 4.4 s ¹ | 18 ms ¹ | 65 ms |
| 100 MB, same | **9.54 ms** | 79 ms | 80 ms | 254 ms | 138 ms | 163 ms | 19 ms | 17 ms |
| 100 MB, last line; `-q` | **0.46 ms** | 1.00 ms | 1.07 ms | 260 ms | 1.6 s | over 10 s | 1.4 s ¹ | 0.94 ms |
| 100 MB, 30 changes; `-u` | **26 ms** | 1.1 s | 1.3 s | no | over 10 s | over 10 s | 1.6 s ¹ | 60 ms |
| 100 MB, 30,000 changes; `-u` | 254 ms | 1.5 s | 1.7 s | no | over 10 s | over 10 s | 1.7 s ¹ | **106 ms** |
| 10,000 files, 100 changed; `-ru` | **38 ms** | 91 ms | 80 ms | no | 140 ms ¹ | 144 ms ¹ | no | 69 ms |
| 10,000 files, 100 changed; `-rq` | **38 ms** | 59 ms | 52 ms | no | 132 ms | 137 ms | no | 65 ms |

The "1 MB" files have 30,000 lines, the "100 MB" files 3.4 million.

**Won 11 of 15, level or undecided 2, lost 2**, counting programs with the same answer.

- **Lost:** 100 MB with 30,000 changes, 1.4 and 3.4 times the time of Blood's bdiff. It depends on what ran before. Again and again by itself bdiff takes 86 ms and Blood's 93, medians of 100 runs. After a program that used and freed 3 GB, bdiff takes 230 to 460 ms and Blood's 93 to 106. This virtual machine gives freed memory back to its host, and getting it again is slow: 66 to 575 ms for 300 MB instead of 15. bdiff works on a copy of both files, so that its output is right even if someone writes to them meanwhile; Blood's reads them where they are.
- **Level:** 1 MB with 1,500 changes, 0.96 and 1.11 times the time of Blood's bdiff.
- **Counted as lost and as undecided although both were won here:** lines of 5 kinds, 0.40 times the time of Blood's bdiff in both runs, and shuffled lines, 0.30 and 0.27 times GNU's. bdiff spreads this work over threads, and the others need one. On a machine whose other guests took a fifth of the processor time, an earlier version lost the first twice, 1.13 and 1.17, and won the second once and lost it once, 0.77 and 1.45.
- **Lost to another answer:** both of these to git, the shuffled lines also to Blood's bdiff.

A second set of files, with other sizes and contents, was run once with an earlier version. bdiff won the same rows there, except for the lines of 5 kinds.

## Memory

Peak in MB. For two large files of the same size, bdiff's number includes the files themselves, which are mapped at first and shared with the system's cache.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils | BusyBox | toybox | git | Blood's bdiff |
|---|---|---|---|---|---|---|---|---|
| two small files, same | 1.7 | 2.2 | 2.1 | 4.4 | 1.7 | 1.8 | 4.8 | 3.0 |
| two small files | 1.7 | 2.3 | 2.3 | 4.4 | 1.7 | 1.8 | 4.9 | 3.0 |
| two small files; `-u` | 1.7 | 2.3 | 2.4 | 4.2 | 1.7 | 1.8 | 4.9 | 3.0 |
| 100 KB, 12 changes; `-u` | 1.7 | 2.7 | 2.8 | 31 | 1.7 | 2.0 | 5.3 | 3.3 |
| 1 MB, 20 changes; `-u` | 3.0 | 6.1 | 6.1 | 2887 | 2.1 | 3.7 | 10 | 5.0 |
| 1 MB, 20 changes; `-uw` | 3.0 | 5.9 | 6.1 |  | 2.1 | 3.7 | 10 | 6.5 |
| 1 MB, 1500 changes; `-u` | 5.1 | 6.2 | 6.3 | 3430 | 2.1 | 3.7 | 10 | 5.9 |
| 1 MB, shuffled lines | 14 | 6.3 | 6.4 | 3441 | 20 | 128 | 10 | 7.9 |
| 20,000 lines of 5 kinds | 7.0 | 3.9 | 4.0 | 1531 | 51 | 340 | 6.2 | 4.1 |
| 100 MB, same | 191 | 192 | 192 | 376 | 1.7 | 1.7 | 195 | 3.1 |
| 100 MB, last line; `-q` | 1.7 | 2.2 | 2.1 | 376 | 156 |  | 552 | 3.0 |
| 100 MB, 30 changes; `-u` | 192 | 433 | 433 |  |  |  | 609 | 238 |
| 100 MB, 30,000 changes; `-u` | 309 | 447 | 447 |  |  |  | 618 | 251 |
| 10,000 files, 100 changed; `-ru` | 3.7 | 2.4 | 2.5 |  | 1.7 | 3.2 |  | 3.0 |
| 10,000 files, 100 changed; `-rq` | 3.7 | 2.2 | 2.3 |  | 1.7 | 3.2 |  | 3.0 |

## Size on disk

bdiff 766 KB, all of it. GNU diff 163 KB plus the C library. Blood's bdiff 1.2 MB, toybox 2.0 MB and BusyBox 1.0 MB with all their tools, uutils 2.3 MB with `cmp`, git 4.4 MB.

## Not measured

- FreeBSD's diff: its Linux port needs a library that the test machine's distribution doesn't have.
- difftastic, delta, diff-so-fancy, riff and others print forms of their own, for people to read.

## Again

`bench/run.py` runs all rows. `RIVALS` names a file with one program per line: its name, a tab, and how to call it, with `{}` for options and files. `--second` takes the second set of files.
