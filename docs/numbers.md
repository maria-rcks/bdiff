# Numbers

Measured on December 24, 2026 on a virtual machine with 16 cores of an AMD Ryzen 9 9950X, files in memory. All programs took turns. That was done twice, and the table has the mean of both medians. The machine had other guests, who took a fifth of the processor time: between the two runs, times moved by up to a factor of two, between programs in one row much less. Compare within a row. Bold is the best time among those with the same answer as GNU diff 3.10, where both runs agree on it by at least 3%.

¹ prints another edit or another form than GNU diff. "no" means an error or an option that isn't there.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils 0.6 | BusyBox 1.38 | toybox 0.8.15 | git 2.55 | Blood's bdiff 0.0.22 |
|---|---|---|---|---|---|---|---|---|
| two small files, same | **0.55 ms** | 1.31 ms | 1.36 ms | 2.85 ms | 0.64 ms | 0.88 ms | 1.96 ms | 1.23 ms |
| two small files | **0.49 ms** | 1.10 ms | 1.18 ms | 2.32 ms ¹ | 0.55 ms ¹ | 0.78 ms ¹ | 1.71 ms ¹ | 1.04 ms |
| two small files; `-u` | **0.49 ms** | 1.10 ms | 1.12 ms | 2.48 ms | 0.54 ms | 0.74 ms ¹ | 1.63 ms ¹ | 1.05 ms |
| 100 KB, 12 changes; `-u` | **0.94 ms** | 1.79 ms | 1.79 ms | 21 ms ¹ | 9.00 ms ¹ | 13 ms ¹ | 3.12 ms ¹ | 1.53 ms |
| 1 MB, 20 changes; `-u` | **2.25 ms** | 7.27 ms | 7.83 ms | 2.5 s ¹ | 642 ms ¹ | 1.2 s ¹ | 14 ms ¹ | 3.15 ms ¹ |
| 1 MB, 20 changes; `-uw` | **4.85 ms** | 9.87 ms | 14 ms | no | 659 ms ¹ | 1.2 s ¹ | 17 ms ¹ | 5.93 ms ¹ |
| 1 MB, 1500 changes; `-u` | **5.25 ms** | 12 ms | 12 ms | 2.8 s ¹ | 757 ms ¹ | 1.2 s ¹ | 19 ms ¹ | 6.16 ms |
| 1 MB, shuffled lines | 493 ms | 496 ms | 447 ms | 2.9 s ¹ | 505 ms ¹ | 1.2 s ¹ | 79 ms ¹ | 183 ms ¹ |
| 20,000 lines of 5 kinds | 80 ms | 76 ms | 75 ms | 2.7 s ¹ | 1.4 s ¹ | 5.8 s ¹ | 27 ms ¹ | **69 ms** |
| 100 MB, same | **42 ms** | 143 ms | 141 ms | 339 ms | 203 ms | 198 ms | 81 ms | 50 ms |
| 100 MB, last line; `-q` | **0.79 ms** | 1.82 ms | 1.75 ms | 452 ms | 2.1 s | over 10 s | 2.7 s ¹ | 1.76 ms |
| 100 MB, 30 changes; `-u` | **142 ms** | 2.2 s | 2.2 s | no | over 10 s | over 10 s | 2.9 s ¹ | 183 ms |
| 100 MB, 30,000 changes; `-u` | 296 ms | 2.3 s | 2.6 s | no | over 10 s | over 10 s | 2.7 s ¹ | **209 ms** |
| 10,000 files, 100 changed; `-ru` | **39 ms** | 108 ms | 100 ms | no | 172 ms ¹ | 174 ms ¹ | no | 89 ms |
| 10,000 files, 100 changed; `-rq` | **43 ms** | 86 ms | 84 ms | no | 187 ms | 181 ms | no | 91 ms |

The "1 MB" files have 30,000 lines, the "100 MB" files 3.4 million.

**Won 12 of 15, lost 2, open 1**, counting programs with the same answer. **Lost:** 100 MB with 30,000 changes, 1.32 and 1.47 times the time of Blood's bdiff, and lines of 5 kinds, 1.13 and 1.17 times. **Open:** shuffled lines, 0.77 and 1.45 times GNU's time. **Lost to another answer:** shuffled lines and lines of 5 kinds to git, shuffled lines to Blood's bdiff.

**All three depend on free processors**, because bdiff spreads this work over threads and the others need one. On another machine the same build won the lines of 5 kinds twice, 0.94 and 0.75 times the time of Blood's bdiff, and the shuffled lines twice, 0.73 and 0.68 times GNU's. An independent check of an earlier version lost both in most rounds. Don't count on them.

A second set of files, with other sizes and contents, was run once with an earlier version. bdiff won the same rows there, except for the lines of 5 kinds.

## Memory

Peak in MB. For two large files of the same size, bdiff's number includes the files themselves, which are mapped at first and shared with the system's cache.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils | BusyBox | toybox | git | Blood's bdiff |
|---|---|---|---|---|---|---|---|---|
| two small files, same | 1.8 | 2.2 | 2.1 | 4.4 | 1.8 | 1.8 | 4.8 | 3.0 |
| two small files | 1.7 | 2.3 | 2.3 | 4.4 | 1.7 | 1.8 | 4.9 | 3.0 |
| two small files; `-u` | 1.7 | 2.3 | 2.4 | 4.2 | 1.7 | 1.8 | 4.9 | 3.0 |
| 100 KB, 12 changes; `-u` | 1.7 | 2.7 | 2.7 | 31 | 1.7 | 2.0 | 5.3 | 3.3 |
| 1 MB, 20 changes; `-u` | 2.9 | 6.1 | 6.1 | 2887 | 2.1 | 3.7 | 10 | 5.0 |
| 1 MB, 20 changes; `-uw` | 2.9 | 5.9 | 6.1 |  | 2.1 | 3.7 | 10 | 6.5 |
| 1 MB, 1500 changes; `-u` | 5.1 | 6.1 | 6.3 | 3430 | 2.1 | 3.7 | 10 | 5.8 |
| 1 MB, shuffled lines | 12 | 6.2 | 6.3 | 3441 | 20 | 128 | 10 | 7.8 |
| 20,000 lines of 5 kinds | 6.7 | 3.9 | 4.0 | 1531 | 51 | 340 | 6.2 | 4.1 |
| 100 MB, same | 191 | 192 | 192 | 376 | 1.7 | 1.8 | 195 | 3.1 |
| 100 MB, last line; `-q` | 1.7 | 2.2 | 2.1 | 376 | 156 |  | 552 | 3.0 |
| 100 MB, 30 changes; `-u` | 192 | 433 | 433 |  |  |  | 609 | 238 |
| 100 MB, 30,000 changes; `-u` | 284 | 447 | 447 |  |  |  | 618 | 251 |
| 10,000 files, 100 changed; `-ru` | 3.5 | 2.4 | 2.5 |  | 1.7 | 3.1 |  | 3.0 |
| 10,000 files, 100 changed; `-rq` | 3.4 | 2.2 | 2.2 |  | 1.7 | 3.1 |  | 3.0 |

## Size on disk

bdiff 741 KB, all of it. GNU diff 163 KB plus the C library. Blood's bdiff 1.2 MB, toybox 2.0 MB and BusyBox 1.0 MB with all their tools, uutils 2.3 MB with `cmp`, git 4.4 MB.

## Not measured

- FreeBSD's diff: its Linux port needs a library that the test machine's distribution doesn't have.
- difftastic, delta, diff-so-fancy, riff and others print forms of their own, for people to read.

## Again

`bench/run.py` runs all rows. `RIVALS` names a file with one program per line: its name, a tab, and how to call it, with `{}` for options and files. `--second` takes the second set of files.
