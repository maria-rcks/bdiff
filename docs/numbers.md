# Numbers

Measured on December 24, 2026 on a virtual machine with 16 cores of an AMD EPYC, files in memory. Each round has an order of its own, so that no program always runs after the same one; before, bdiff always ran right after Blood's. All of that was done twice, and the table has the mean of both medians. Other guests of the machine took less than 1% of the processor time. Compare within a row. Bold is the best time among those with the same answer as GNU diff 3.10, where both runs agree on it by at least 3%, but for the two rows named below.

¹ prints another edit or another form than GNU diff. "no" means an error or an option that isn't there.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils 0.6 | BusyBox 1.38 | toybox 0.8.15 | git 2.55 | Blood's bdiff 0.0.22 |
|---|---|---|---|---|---|---|---|---|
| two small files, same | **0.20 ms** | 0.56 ms | 0.59 ms | 1.37 ms | 0.22 ms | 0.36 ms | 0.81 ms | 0.48 ms |
| two small files | **0.21 ms** | 0.56 ms | 0.59 ms | 1.33 ms ¹ | 0.25 ms ¹ | 0.38 ms ¹ | 0.82 ms ¹ | 0.48 ms |
| two small files; `-u` | **0.21 ms** | 0.54 ms | 0.59 ms | 1.47 ms | 0.24 ms | 0.38 ms ¹ | 0.81 ms ¹ | 0.48 ms |
| 100 KB, 12 changes; `-u` | **0.45 ms** | 0.99 ms | 1.04 ms | 16 ms ¹ | 7.69 ms ¹ | 12 ms ¹ | 1.56 ms ¹ | 0.69 ms |
| 1 MB, 20 changes; `-u` | **1.00 ms** | 3.86 ms | 4.01 ms | 1.7 s ¹ | 656 ms ¹ | 1.3 s ¹ | 6.85 ms ¹ | 1.04 ms ¹ |
| 1 MB, 20 changes; `-uw` | **2.69 ms** | 5.42 ms | 8.32 ms | no | 657 ms ¹ | 1.2 s ¹ | 8.80 ms ¹ | 2.86 ms ¹ |
| 1 MB, 1500 changes; `-u` | 2.38 ms | 4.83 ms | 4.96 ms | 2.3 s ¹ | 762 ms ¹ | 1.2 s ¹ | 8.34 ms ¹ | 2.40 ms |
| 1 MB, shuffled lines | 187 ms | 422 ms | 365 ms | 3.6 s ¹ | 514 ms ¹ | 1.0 s ¹ | 47 ms ¹ | 163 ms ¹ |
| 20,000 lines of 5 kinds | 34 ms | 67 ms | 63 ms | 2.1 s ¹ | 1.3 s ¹ | 4.2 s ¹ | 16 ms ¹ | 61 ms |
| 100 MB, same | **8.93 ms** | 75 ms | 74 ms | 237 ms | 126 ms | 147 ms | 17 ms | 15 ms |
| 100 MB, last line; `-q` | **0.36 ms** | 0.82 ms | 1.14 ms | 247 ms | 1.5 s | over 10 s | 1.3 s ¹ | 0.87 ms |
| 100 MB, 30 changes; `-u` | **29 ms** | 999 ms | 1.1 s | no | over 10 s | over 10 s | 1.4 s ¹ | 55 ms |
| 100 MB, 30,000 changes; `-u` | 179 ms | 1.2 s | 1.4 s | no | over 10 s | over 10 s | 1.5 s ¹ | **95 ms** |
| 10,000 files, 100 changed; `-ru` | **38 ms** | 83 ms | 76 ms | no | 133 ms ¹ | 136 ms ¹ | no | 65 ms |
| 10,000 files, 100 changed; `-rq` | **36 ms** | 58 ms | 52 ms | no | 129 ms | 133 ms | no | 63 ms |

The "1 MB" files have 30,000 lines, the "100 MB" files 3.4 million.

**Won 11 of 15, level or undecided 2, lost 2**, counting programs with the same answer.

- **Lost:** 100 MB with 30,000 changes, 1.9 and 1.8 times the time of Blood's bdiff.
- **Level:** 1 MB with 1,500 changes, 0.98 and 1.00 times the time of Blood's bdiff.
- **Counted as lost and as undecided although both were won here:** lines of 5 kinds, 0.55 times the time of Blood's bdiff in both runs, and shuffled lines, 0.52 and 0.51 times GNU's. bdiff spreads this work over threads, and the others need one. On a machine whose other guests took a fifth of the processor time, the first was lost twice, 1.13 and 1.17, and the second won once and lost once, 0.77 and 1.45.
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
| 1 MB, 20 changes; `-u` | 2.9 | 6.1 | 6.1 | 2887 | 2.1 | 3.7 | 10 | 5.0 |
| 1 MB, 20 changes; `-uw` | 2.9 | 5.9 | 6.1 |  | 2.1 | 3.7 | 10 | 6.5 |
| 1 MB, 1500 changes; `-u` | 5.1 | 6.1 | 6.3 | 3430 | 2.1 | 3.7 | 10 | 5.9 |
| 1 MB, shuffled lines | 12 | 6.3 | 6.4 | 3441 | 20 | 128 | 10 | 7.9 |
| 20,000 lines of 5 kinds | 6.9 | 3.9 | 4.0 | 1531 | 51 | 340 | 6.2 | 4.1 |
| 100 MB, same | 191 | 192 | 192 | 376 | 1.7 | 1.7 | 195 | 3.1 |
| 100 MB, last line; `-q` | 1.7 | 2.2 | 2.1 | 376 | 156 |  | 552 | 3.0 |
| 100 MB, 30 changes; `-u` | 192 | 433 | 433 |  |  |  | 609 | 238 |
| 100 MB, 30,000 changes; `-u` | 284 | 447 | 447 |  |  |  | 618 | 251 |
| 10,000 files, 100 changed; `-ru` | 3.5 | 2.4 | 2.5 |  | 1.7 | 3.1 |  | 3.0 |
| 10,000 files, 100 changed; `-rq` | 3.5 | 2.2 | 2.3 |  | 1.7 | 3.1 |  | 3.0 |

## Size on disk

bdiff 757 KB, all of it. GNU diff 163 KB plus the C library. Blood's bdiff 1.2 MB, toybox 2.0 MB and BusyBox 1.0 MB with all their tools, uutils 2.3 MB with `cmp`, git 4.4 MB.

## Not measured

- FreeBSD's diff: its Linux port needs a library that the test machine's distribution doesn't have.
- difftastic, delta, diff-so-fancy, riff and others print forms of their own, for people to read.

## Again

`bench/run.py` runs all rows. `RIVALS` names a file with one program per line: its name, a tab, and how to call it, with `{}` for options and files. `--second` takes the second set of files.
