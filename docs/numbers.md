# Numbers

Measured on December 23, 2026 on a virtual machine with 8 cores of an AMD EPYC, files in memory. All programs took turns; the table has the median. The machine had other guests: between hours, times moved by up to a factor of two, between programs in one row much less. Compare within a row. Bold is the best time among those with the same answer as GNU diff 3.10.

¹ prints another edit or another form than GNU diff. "no" means an error or an option that isn't there.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils 0.6 | BusyBox 1.38 | toybox 0.8.15 | git 2.55 | Blood's bdiff 0.0.20 |
|---|---|---|---|---|---|---|---|---|
| two small files, same | **0.15 ms** | 0.43 ms | 0.44 ms | 1.16 ms | 0.25 ms | 0.29 ms | 0.62 ms | 0.37 ms |
| two small files | **0.26 ms** | 0.61 ms | 0.59 ms | 1.54 ms ¹ | 0.41 ms ¹ | 0.46 ms ¹ | 0.98 ms ¹ | 0.56 ms |
| two small files; `-u` | **0.26 ms** | 0.54 ms | 0.54 ms | 1.58 ms | 0.36 ms | 0.42 ms ¹ | 0.85 ms ¹ | 0.50 ms |
| 100 KB, 12 changes; `-u` | **0.70 ms** | 1.25 ms | 1.17 ms | 19 ms ¹ | 7.44 ms ¹ | 12 ms ¹ | 2.22 ms ¹ | 1.07 ms |
| 1 MB, 20 changes; `-u` | **1.44 ms** | 4.05 ms | 4.31 ms | 1.5 s ¹ | 531 ms ¹ | 1.1 s ¹ | 7.42 ms ¹ | 1.28 ms ¹ |
| 1 MB, 20 changes; `-uw` | **3.12 ms** | 6.23 ms | 8.00 ms | no | 500 ms ¹ | 1.0 s ¹ | 9.12 ms ¹ | 3.05 ms ¹ |
| 1 MB, 1500 changes; `-u` | 3.70 ms | 5.77 ms | 5.99 ms | 1.9 s ¹ | 603 ms ¹ | 1.0 s ¹ | 9.14 ms ¹ | **2.71 ms** |
| 10,000 files, 100 changed; `-ru` | **21 ms** | 91 ms | 75 ms | no | 114 ms ¹ | 126 ms ¹ | no | 59 ms |
| 10,000 files, 100 changed; `-rq` | **17 ms** | 59 ms | 50 ms | no | 111 ms | 130 ms | no | 59 ms |
| 1 MB, shuffled lines | **173 ms** | 312 ms | 315 ms | 1.9 s ¹ | 385 ms ¹ | 938 ms ¹ | 48 ms ¹ | 130 ms ¹ |
| 20,000 lines of 5 kinds | **31 ms** | 59 ms | 55 ms | 2.0 s ¹ | 980 ms ¹ | 3.8 s ¹ | 15 ms ¹ | 48 ms |
| 100 MB, same | **13 ms** | 83 ms | 79 ms | 251 ms | 95 ms | 129 ms | 22 ms | 21 ms |
| 100 MB, last line; `-q` | **0.30 ms** | 0.80 ms | 0.72 ms | 233 ms | 1.3 s | over 10 s | 1.2 s ¹ | 0.95 ms |
| 100 MB, 30 changes; `-u` | **66 ms** | 1.2 s | 1.4 s | no | over 10 s | over 10 s | 1.6 s ¹ | 72 ms |
| 100 MB, 30,000 changes; `-u` | 244 ms | 1.5 s | 2.1 s | no | over 10 s | over 10 s | 1.6 s ¹ | **95 ms** |

The "1 MB" files have 30,000 lines, the "100 MB" files 3.4 million.

**Lost to the same answer:** 1 MB with 1,500 changes, and 100 MB with 30,000 changes by far, both to Blood's bdiff. **Lost to another answer:** shuffled lines and lines of 5 kinds to git, shuffled lines and 1 MB with 20 changes to Blood's bdiff.

**Shuffled lines and lines of 5 kinds** depend on free processors. Two rounds of 21 runs gave 159 and 183 ms against GNU's 307 and 311, but with 461 and 518 ms of processor time against 307 and 311. With one processor bdiff needs 355 ms. On another machine of the same kind an independent check measured 709 and 467 ms against GNU's 537 and 478, and lost the lines of 5 kinds in 3 of 4 rounds. Don't count these two as won.

A second set of files, with other sizes and contents, was run once with an earlier version. bdiff won the same rows there, except for the lines of 5 kinds.

## Memory

Peak in MB. For two large files of the same size, bdiff's number includes the files themselves, which are mapped at first and shared with the system's cache.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils | BusyBox | toybox | git | Blood's bdiff |
|---|---|---|---|---|---|---|---|---|
| two small files, same | 1.7 | 2.2 | 2.2 | 4.3 | 1.7 | 2.1 | 4.8 | 2.7 |
| two small files | 1.7 | 2.3 | 2.3 | 4.3 | 1.7 | 2.1 | 4.9 | 2.7 |
| two small files (`-u`) | 1.7 | 2.3 | 2.3 | 4.2 | 1.7 | 2.1 | 4.9 | 2.8 |
| 100 KB, 12 changes (`-u`) | 1.7 | 2.7 | 2.7 | 31 | 1.7 | 2.3 | 5.4 | 3.0 |
| 1 MB, 20 changes (`-u`) | 2.5 | 6.1 | 6.1 | 2887 | 3.3 | 4.0 | 10 | 4.8 |
| 1 MB, 20 changes (`-uw`) | 2.5 | 6.1 | 5.9 |  | 3.3 | 4.0 | 10 | 6.3 |
| 1 MB, 1500 changes (`-u`) | 3.7 | 6.2 | 6.2 | 3430 | 3.3 | 4.0 | 10 | 5.7 |
| 10,000 files, 100 changed (`-ru`) | 3.2 | 2.4 | 2.4 |  | 2.2 | 3.3 |  | 2.8 |
| 10,000 files, 100 changed (`-rq`) | 3.1 | 2.2 | 2.2 |  | 2.2 | 3.3 |  | 2.8 |
| 1 MB, shuffled lines | 15 | 6.3 | 6.3 | 3441 | 21 | 128 | 10 | 7.7 |
| 20,000 lines of 5 kinds | 4.6 | 3.9 | 3.9 | 1531 | 52 | 341 | 6.3 | 3.9 |
| 100 MB, same | 191 | 192 | 192 | 376 | 1.7 | 2.1 | 195 | 2.8 |
| 100 MB, last line (`-q`) | 1.7 | 2.1 | 2.0 | 376 | 157 |  | 552 | 2.6 |
| 100 MB, 30 changes (`-u`) | 192 | 433 | 433 |  |  |  | 609 | 238 |
| 100 MB, 30,000 changes (`-u`) | 283 | 447 | 447 |  |  |  | 618 | 251 |

## Size on disk

bdiff 697 KB, all of it. GNU diff 163 KB plus the C library. Blood's bdiff 1.2 MB, toybox 2.0 MB and BusyBox 2.1 MB with all their tools, uutils 2.3 MB with `cmp`, git 4.4 MB.

## Not measured

- FreeBSD's diff: its Linux port needs a library that the test machine's distribution doesn't have.
- difftastic, delta, diff-so-fancy, riff and others print forms of their own, for people to read.

## Again

`bench/run.py` runs all rows. `RIVALS` names a file with one program per line: its name, a tab, and how to call it, with `{}` for options and files. `--second` takes the second set of files.
