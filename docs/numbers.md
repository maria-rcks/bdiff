# Numbers

Measured on December 24, 2026 on a virtual machine with 16 cores of an AMD EPYC, files in memory. Each round has an order of its own, so that no program always runs after the same one; before, bdiff always ran right after Blood's. All of that was done twice, and the table has the mean of both medians. Other guests of the machine took 8 and 7% of the processor time. Compare within a row. Bold is the best time among those with the same answer as GNU diff 3.10, where both runs agree on it by at least 3%, but for the two rows named below.

¹ prints another edit or another form than GNU diff. "no" means an error or an option that isn't there.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils 0.6 | BusyBox 1.38 | toybox 0.8.15 | git 2.55 | Blood's bdiff 0.0.22 |
|---|---|---|---|---|---|---|---|---|
| two small files, same | 0.59 ms | 1.44 ms | 1.52 ms | 3.09 ms | 0.61 ms | 0.98 ms | 2.06 ms | 1.21 ms |
| two small files | **0.62 ms** | 1.44 ms | 1.54 ms | 3.02 ms ¹ | 0.66 ms ¹ | 1.05 ms ¹ | 2.16 ms ¹ | 1.22 ms |
| two small files; `-u` | 0.59 ms | 1.36 ms | 1.49 ms | 3.18 ms | 0.59 ms | 0.98 ms ¹ | 2.02 ms ¹ | 1.16 ms |
| 100 KB, 12 changes; `-u` | **1.21 ms** | 2.34 ms | 2.52 ms | 35 ms ¹ | 12 ms ¹ | 15 ms ¹ | 3.80 ms ¹ | 1.70 ms |
| 1 MB, 20 changes; `-u` | **2.41 ms** | 9.17 ms | 9.47 ms | 3.3 s ¹ | 814 ms ¹ | 1.3 s ¹ | 16 ms ¹ | 2.59 ms ¹ |
| 1 MB, 20 changes; `-uw` | **4.95 ms** | 11 ms | 16 ms | no | 763 ms ¹ | 1.3 s ¹ | 18 ms ¹ | 5.21 ms ¹ |
| 1 MB, 1500 changes; `-u` | **4.53 ms** | 11 ms | 11 ms | 3.8 s ¹ | 879 ms ¹ | 1.2 s ¹ | 17 ms ¹ | 4.97 ms |
| 1 MB, shuffled lines | 463 ms | 702 ms | 670 ms | 4.2 s ¹ | 621 ms ¹ | 1.4 s ¹ | 99 ms ¹ | 268 ms ¹ |
| 20,000 lines of 5 kinds | 56 ms | 89 ms | 92 ms | 3.1 s ¹ | 1.7 s ¹ | 5.9 s ¹ | 29 ms ¹ | 81 ms |
| 100 MB, same | **12 ms** | 132 ms | 121 ms | 340 ms | 263 ms | 217 ms | 23 ms | 30 ms |
| 100 MB, last line; `-q` | **0.62 ms** | 1.52 ms | 1.81 ms | 383 ms | 2.7 s | over 10 s | 2.2 s ¹ | 1.31 ms |
| 100 MB, 30 changes; `-u` | 85 ms | 1.9 s | 2.0 s | no | over 10 s | over 10 s | 2.8 s ¹ | 88 ms |
| 100 MB, 30,000 changes; `-u` | 348 ms | 2.2 s | 2.3 s | no | over 10 s | over 10 s | 2.6 s ¹ | **139 ms** |
| 10,000 files, 100 changed; `-ru` | **41 ms** | 186 ms | 171 ms | no | 312 ms ¹ | 294 ms ¹ | no | 160 ms |
| 10,000 files, 100 changed; `-rq` | **37 ms** | 141 ms | 132 ms | no | 326 ms | 308 ms | no | 154 ms |

The "1 MB" files have 30,000 lines, the "100 MB" files 3.4 million.

**Won 9 of 15, level or undecided 4, lost 2**, counting programs with the same answer.

- **Lost:** 100 MB with 30,000 changes, 2.5 times the time of Blood's bdiff.
- **Level:** two small files that are the same, and `-u` on two small files, both with BusyBox; 100 MB with 30 changes with Blood's bdiff, 1.06 and 0.87 times its time.
- **Counted as lost and as undecided although both were won here:** lines of 5 kinds, 0.72 and 0.65 times the time of Blood's bdiff, and shuffled lines, 0.61 and 0.77 times GNU's. bdiff spreads this work over threads, and the others need one. On a machine whose other guests took a fifth of the processor time, the first was lost twice, 1.13 and 1.17, and the second won once and lost once, 0.77 and 1.45.
- **Lost to another answer:** both of these to git, the shuffled lines also to Blood's bdiff.

A second set of files, with other sizes and contents, was run once with an earlier version. bdiff won the same rows there, except for the lines of 5 kinds.

## Memory

Peak in MB. For two large files of the same size, bdiff's number includes the files themselves, which are mapped at first and shared with the system's cache.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils | BusyBox | toybox | git | Blood's bdiff |
|---|---|---|---|---|---|---|---|---|
| two small files, same | 1.7 | 2.2 | 2.2 | 4.4 | 1.7 | 1.8 | 4.8 | 3.0 |
| two small files | 1.7 | 2.3 | 2.3 | 4.4 | 1.7 | 1.8 | 4.9 | 3.0 |
| two small files; `-u` | 1.7 | 2.3 | 2.4 | 4.2 | 1.7 | 1.8 | 4.9 | 3.0 |
| 100 KB, 12 changes; `-u` | 1.7 | 2.7 | 2.8 | 31 | 1.7 | 2.0 | 5.3 | 3.3 |
| 1 MB, 20 changes; `-u` | 2.9 | 6.1 | 6.1 | 2887 | 2.1 | 3.7 | 10 | 5.0 |
| 1 MB, 20 changes; `-uw` | 2.9 | 5.9 | 6.1 |  | 2.1 | 3.7 | 10 | 6.5 |
| 1 MB, 1500 changes; `-u` | 5.1 | 6.1 | 6.3 | 3430 | 2.1 | 3.7 | 10 | 5.9 |
| 1 MB, shuffled lines | 13 | 6.3 | 6.4 | 3441 | 20 | 128 | 10 | 7.9 |
| 20,000 lines of 5 kinds | 7.1 | 3.8 | 4.0 | 1531 | 51 | 340 | 6.2 | 4.1 |
| 100 MB, same | 191 | 192 | 193 | 376 | 1.7 | 1.7 | 195 | 3.1 |
| 100 MB, last line; `-q` | 1.7 | 2.2 | 2.2 | 376 | 156 |  | 552 | 3.0 |
| 100 MB, 30 changes; `-u` | 192 | 433 | 433 |  |  |  | 609 | 238 |
| 100 MB, 30,000 changes; `-u` | 284 | 447 | 447 |  |  |  | 618 | 251 |
| 10,000 files, 100 changed; `-ru` | 3.7 | 2.4 | 2.5 |  | 1.7 | 3.1 |  | 3.0 |
| 10,000 files, 100 changed; `-rq` | 3.6 | 2.2 | 2.3 |  | 1.7 | 3.1 |  | 3.0 |

## Size on disk

bdiff 747 KB, all of it. GNU diff 163 KB plus the C library. Blood's bdiff 1.2 MB, toybox 2.0 MB and BusyBox 1.0 MB with all their tools, uutils 2.3 MB with `cmp`, git 4.4 MB.

## Not measured

- FreeBSD's diff: its Linux port needs a library that the test machine's distribution doesn't have.
- difftastic, delta, diff-so-fancy, riff and others print forms of their own, for people to read.

## Again

`bench/run.py` runs all rows. `RIVALS` names a file with one program per line: its name, a tab, and how to call it, with `{}` for options and files. `--second` takes the second set of files.
