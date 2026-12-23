# Numbers

Measured on December 23, 2026 on a virtual machine with 8 cores of an AMD EPYC, files in memory. All programs took turns; the table has the median. The machine had other guests, so times moved by up to a third between runs. Compare within a row. Bold is the best time among those with the same answer as GNU diff 3.10.

¹ prints another edit or another form than GNU diff. "no" means an error or an option that isn't there.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils 0.6 | BusyBox 1.38 | toybox 0.8.15 | git 2.55 | Blood's bdiff 0.0.19 |
|---|---|---|---|---|---|---|---|---|
| two small files, same | **0.41 ms** | 1.12 ms | 0.99 ms | 2.48 ms | 0.81 ms | 0.88 ms | 1.83 ms | 1.16 ms |
| two small files | **0.47 ms** | 1.21 ms | 1.09 ms | 2.55 ms ¹ | 0.88 ms ¹ | 0.93 ms ¹ | 1.97 ms ¹ | 1.24 ms |
| two small files, `-u` | **0.58 ms** | 1.33 ms | 1.23 ms | 2.97 ms | 1.02 ms | 1.12 ms ¹ | 2.18 ms ¹ | 1.41 ms |
| 100 KB, 12 changes, `-u` | **1.12 ms** | 2.05 ms | 1.91 ms | 28 ms ¹ | 9.46 ms ¹ | 15 ms ¹ | 3.89 ms ¹ | 2.01 ms |
| 1 MB, 20 changes, `-u` | **1.42 ms** | 6.57 ms | 6.34 ms | 2.4 s ¹ | 568 ms ¹ | 1.2 s ¹ | 11 ms ¹ | 2.00 ms ¹ |
| 1 MB, 20 changes, `-uw` | **3.65 ms** | 10 ms | 12 ms | no | 641 ms ¹ | 1.1 s ¹ | 15 ms ¹ | 5.18 ms ¹ |
| 1 MB, 1,500 changes, `-u` | 4.43 ms | 9.53 ms | 9.01 ms | 3.1 s ¹ | 692 ms ¹ | 1.2 s ¹ | 16 ms ¹ | **4.08 ms** |
| 1 MB, shuffled lines, `-u` | **244 ms** | 403 ms | 407 ms | 2.8 s ¹ | 465 ms ¹ | 1.2 s ¹ | 62 ms ¹ | 166 ms ¹ |
| 20,000 lines of 5 kinds, `-u` | **43 ms** | 66 ms | 64 ms | 2.5 s ¹ | 1.1 s ¹ | 5.5 s ¹ | 20 ms ¹ | 58 ms |
| 100 MB, same | **22 ms** | 157 ms | 165 ms | 338 ms | 117 ms | 178 ms | 34 ms | 35 ms |
| 100 MB, last line, `-q` | **0.41 ms** | 0.83 ms | 0.94 ms | 304 ms | 1.5 s | over 10 s | 1.6 s ¹ | 1.12 ms |
| 100 MB, 30 changes, `-u` | **28 ms** | 1.3 s | 1.5 s | no | over 10 s | over 10 s | 2.0 s ¹ | 89 ms |
| 100 MB, 30,000 changes, `-u` | 217 ms | 1.7 s | 1.7 s | no | over 10 s | over 10 s | 1.6 s ¹ | **111 ms** |
| 10,000 files, 100 changed, `-ru` | **33 ms** | 116 ms | 102 ms | no | 159 ms ¹ | 197 ms ¹ | no | 129 ms |
| 10,000 files, 100 changed, `-rq` | **32 ms** | 92 ms | 82 ms | no | 179 ms | 193 ms | no | 95 ms |

The "1 MB" files have 30,000 lines, the "100 MB" files 3.4 million.

**Lost to the same answer:** 1 MB with 1,500 changes, by 9%, and 100 MB with 30,000 changes, by half. **Lost to another answer:** shuffled lines and lines of 5 kinds, to git and once to Blood's bdiff. They stop looking for the edit that GNU prints, bdiff can't.

A second set of files, with other sizes and contents, was run once, after the tuning. bdiff won the same rows there, except for the lines of 5 kinds: 9.3 ms against 8.9 for Blood's bdiff and 9.0 for GNU.

## Memory

Peak in MB. For files from 64 KB on, bdiff's number includes the files themselves, which are mapped and shared with the system's cache.

| | bdiff | GNU 3.10 | GNU 3.12 | uutils | BusyBox | toybox | git | Blood's bdiff |
|---|---|---|---|---|---|---|---|---|
| two small files | 2.0 | 2.3 | 2.3 | 4.3 | 2.0 | 2.0 | 4.5 | 2.7 |
| 100 KB, 12 changes | 1.8 | 2.7 | 2.7 | 31 | 1.8 | 1.8 | 5.0 | 3.0 |
| 1 MB, 20 changes | **2.5** | 6.1 | 6.1 | 2,887 | 3.0 | 3.6 | 10 | 4.8 |
| 1 MB, 1,500 changes | 3.6 | 6.2 | 6.2 | 3,430 | **3.1** | 3.6 | 10 | 5.6 |
| 1 MB, shuffled lines | 15 | **6.3** | **6.3** | 3,441 | 21 | 128 | 10 | 7.6 |
| 20,000 lines of 5 kinds | 4.5 | 3.9 | 3.9 | 1,531 | 52 | 340 | 5.9 | **3.8** |
| 100 MB, same | 192 | 193 | 193 | 376 | **1.7** | **1.7** | 195 | 2.8 |
| 100 MB, 30 changes | **192** | 433 | 433 | | | | 609 | 238 |
| 100 MB, 30,000 changes | 284 | 447 | 447 | | | | 618 | **251** |
| 10,000 files | 3.2 | 2.4 | 2.4 | | **2.1** | 2.9 | | 2.8 |

## Size on disk

bdiff 692 KB, all of it. GNU diff 163 KB plus the C library. Blood's bdiff 1.2 MB, toybox 2.0 MB and BusyBox 2.1 MB with all their tools, uutils 2.3 MB with `cmp`, git 4.4 MB.

## Not measured

- FreeBSD's diff: its Linux port needs a library that the test machine's distribution doesn't have.
- difftastic, delta, diff-so-fancy, riff and others print forms of their own, for people to read.

## Again

`bench/run.py` runs all rows. `RIVALS` names a file with one program per line: its name, a tab, and how to call it, with `{}` for options and files. `--second` takes the second set of files.
