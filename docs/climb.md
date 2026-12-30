# The climb

What was tried to make it faster, and what it brought. Times are from different hours on a machine with other guests; old and new always took turns.

Start, the first version that was exact: two small files 0.9 ms, 1 MB with 20 changes 8.3 ms, 100 MB the same 158 ms, 100 MB with 30 changes 394 ms, 10,000 files 1.1 s.

## Kept

| What | Where it showed |
|---|---|
| a hash of 64 bits per line instead of a table of all lines, with a check of the result | 1 MB: 8.3 to 4.3 ms |
| counting only lines without an obvious partner | the same |
| mapping files instead of reading them | 1 MB: 3.9 to 2.4 ms, half of it had been page faults. Given back later, see below |
| both searches in blocks of 64 steps on two threads, halves in parallel | shuffled lines: 541 to 255 ms |
| linking as one piece, own `malloc` and `memcpy`, no start-up checks of the runtime | 47 to 17 system calls, two small files: 0.41 to 0.24 ms |
| the short way: only the places that differ, with stand-ins for the text between | 100 MB with 30 changes: 137 to 20 ms |
| reading folder trees ahead on all processors | 10,000 files: 64 to 24 ms |
| asking for the memory next to each diagonal ahead of time | the first cut of 100 MB with 30,000 changes: 85 to 47 ms |
| looking at 4 lines instead of 26 where files part | 1 MB with 1,500 changes: 17% |
| no copies without stand-ins, a smaller table | the same row: 9% |
| large pages for the texts and lists of files around 1 MB: 165 page faults instead of 941 | 1 MB with 1,500 changes: 6.8 to 5.6 ms. 1 MB with 20 changes: 3.1 to 2.5 ms |
| blocks up to 8 MB go back to a list and not to the system, which stopped all processors for a moment each time | shuffled lines: 277 to 244 ms, measured once on a busy machine. A fifth of the time had been such stops |
| asking only for the counts that decide something, in one round, and counting lines that both files share once | 1 MB with 1,500 changes: the counting took 0.80 ms, now about 0.35. 100 MB with 30,000 changes: 88 to 54 ms |
| sharing each direction of the search among up to four threads: each works on its own diagonals and a margin as wide as the block has steps, now 128 | 100 MB with 30,000 changes: 99 to 91 ms, with the longer blocks 85 |
| printing and checking on several threads, the checking beside the sliding | the same row: 120 to 109 ms, later 93 to 92 |
| shortening the lists on several threads, writing to the counters' pages once before many threads come, room for the lines the context adds | the same row: 107 to 100 ms |
| keeping the megabyte that the runtime maps and unmaps for each job of a thread. Each time all processors stopped, and in a virtual machine one of them now and then let the others wait for a tenth of a second | the slowest of 90 runs of that row: 264 to 133 ms. 100 MB with 30 changes: 24 to 20 ms |
| what small calls run and the small variables close together, as `src/order.txt` lists them, and no `crti.o` | `-u` on two equal files of 12 bytes: 23 page faults to 17, 140 to 122 µs, of which 93 are the kernel's for starting and ending this program |

## Given back

- **Mapped files.** Someone can write to a file while it is compared, and then its text isn't the same each time one looks: the program crashed, or never ended. Now a map only tells whether two large files are the same, and everything else works on a copy. 1 MB with 20 changes: 1.8 to 2.6 ms. 100 MB with 30 changes: 41 to about 65 ms, at first 164, until eight threads read into memory that nobody cleared before.
- **Trees in English locales.** The order of all names has to be certain before anything is printed. With `-N` that took a second walk through the tree, one folder after the other, and beyond 20,000 folders the original answered. Now the names are sorted where the tree is read ahead, and folders without a partner are read ahead too. 30,000 files in as many folders, `-ruN`: 1,492 to 573 ms, GNU 908.
- **What is ignored, without a copy.** With `-w`, `-b`, `-Z` and `-i` every line was copied in the form in which it is compared, by one thread. Now all threads hash the lines, and two lines are compared where they are. 366 MB with many changes, `-w`: 2.83 to 0.58 s and 1.7 to 1.0 GB, GNU 7.68 s and 1.5 GB.

## Undone

- Threads for files around 1 MB: reading both at once, collecting lines in two halves, counting each file by itself. Reading was level, the other two cost 1.3 to 2 ms, because the first use of the runtime's threads takes longer than they save.
- Reading two files of 100 MB at once instead of one after the other, each with eight threads: level, 81 and 96 ms on a busy machine.
- Splitting and hashing the lines of a large file in one pass over the text instead of three: level.
- Six, eight or twelve threads for each direction of the search: slower than four.
- Keeping large blocks that were given back, for the next that needs one: level.
- Pages fetched all at once (`MAP_POPULATE`), or large ones from 512 KB on, for the copies: within the noise.

- Mapping each piece of a file with one call (`MADV_POPULATE_READ`): 100 MB with 30 changes became 50% slower.
- Comparing the lines of 64 diagonals before following any, against waits for memory: nothing by itself. The waits came from thousands of places moving on by one line per step. The loop stayed because the prefetch above needs it.
- Pointers without bounds checks: Blood checks those too.

## What holds the lost rows

- **100 MB with 30,000 changes**, against Blood's bdiff. By itself it is won now, 86 against 93 ms. In the table it is lost, because programs that use gigabytes run in between, and the virtual machine gives what they free back to its host: see [numbers.md](numbers.md). bdiff needs 300 MB of fresh memory for this row, two thirds of it for the copies of both files. Without them what is printed could be other text than what was compared. The time goes to the search (28 ms), splitting and hashing both files (17), reading and the end of the program (13), checking and sliding (8), counting (7), printing (5) and the rest (11). Blood's bdiff looks closely only around the places that differ. That alone can't show which of several shortest edits GNU picks: how often a line occurs in the whole file decides what is left out, and where a deep search is split depends on all changes before. The stand-ins of the short way are a proof of that kind, but they need about 200 equal lines between two changes, and here there are 113.
- **Shuffled lines and lines of 5 kinds** need a deep search, which bdiff does on several threads. On a machine whose processors are taken by others that wins nothing.

## When only one CPU is available

On Linux, bdiff now checks the CPU affinity mask when it first decides whether to start workers. With one CPU it uses the serial paths for reading, comparing and printing. With more CPUs or an unavailable mask it keeps the previous memory-limit checks.

These are separate single-core measurements on m64, with both release builds made using Blood 0.0.22 and clang 19. The table shows median wall times in milliseconds for 15 runs per program in rotating, shuffled order on one low-priority CPU. Python captured both output streams and checked them and the exit status against GNU diff 3.10 on every call. A guard caught any handoff. Files were on tmpfs, with setup and checks outside the timed calls.

| 8 MiB files, `-u` | Before (`fa65ccc`) | After | GNU 3.10 | Faster than before |
|---|---:|---:|---:|---:|
| Identical | 5.40 | 4.94 | 31.46 | 11/15 |
| First line changed | 15.13 | 13.48 | 31.18 | 14/15 |
| Middle changed | 18.90 | 15.78 | 31.81 | 15/15 |
| Last line changed | 18.65 | 17.60 | 30.19 | 13/15 |
| 30 changes | 19.16 | 16.75 | 75.30 | 13/15 |

To make the inputs, repeat the 32,768 lines `"line %06d: char *key = value;   \n" % i` starting at zero and cut at `n = 8 * 1024**2` bytes. In the second file replace a byte with `!` at offset 1, `n // 2`, `n - 2`, or each offset in `range(n // 31, n - 1, n // 30)`.

With another 12 runs per program in a different order, the four edit rows improved again. Across the two runs, 96 of 108 matched edits were faster. Median involuntary context switches per edit fell from 8–10.5 to 3–4. GNU patch 2.8 accepted each patch in a dry run and reproduced the second file byte for byte on a disposable copy.

The 32 MiB equal-file comparison was inconclusive (7 wins in 15, then 10 in 12). These results leave the four-core 100 MB comparison with Blood's bdiff in [numbers.md](numbers.md) open.

## Deep searches on one CPU

On the 100 MB unified diff with 30,000 changes, a timed build of `ea87feb` spent 204 ms of 591 ms in the search, 129 ms reading and 121 ms splitting and hashing lines. These are medians from five runs on one low-priority CPU on m64.

Each step compares up to 64 pairs of lines. A bit in one word now records each match. Taking the lowest set bit first visits the matches in the same order as before and skips the second visit to every mismatch.

The table gives two separate median wall times in milliseconds for each program. Both release builds used Blood 0.0.22 and clang 19. The inputs came from `bench/run.py` on warm tmpfs. Within each group of three rounds the programs ran in shuffled, rotating order. Timing included startup, writing output, cleanup and process exit. A guard caught fallback. Every run matched GNU diff 3.10 on stdout, stderr and exit status.

| Workload | Before (`ea87feb`) | After | GNU 3.10 | Faster than before |
|---|---:|---:|---:|---:|
| 20,000 lines of five kinds | 117 / 117 | 84 / 86 | 87 / 88 | 18/18 |
| 1 MB shuffled | 791 / 795 | 656 / 656 | 646 / 631 | 12/12 |
| Five kinds, second seed | 16.8 / 16.9 | 13.5 / 14.0 | 11.6 / 11.9 | 18/18 |
| Shuffled, second seed | 240 / 231 | 189 / 192 | 181 / 175 | 12/12 |
| 1 MB, 1,500 changes, `-u` | 4.67 / 4.62 | 4.65 / 4.62 | 11.05 / 10.95 | 34/60 |
| 100 MB, 30,000 changes, `-u` | 600 / 603 | 576 / 590 | 3,001 / 2,999 | 7/12 |

The large unified diff was closer. Two more batches comparing just the two builds took 572 / 601 ms before and 559 / 594 ms after (17 wins in 20). The output was 7,500,557 bytes. The main gain was on shuffled and repeated lines.

Identical files skip the search. For two distinct 99,826,869-byte files, closing both maps took 11.7 ms of 44.1 ms in the timed build. In a separate probe, reversing the close order, unmapping adjacent regions together and discarding pages before unmapping won only 6, 7 and 6 of 12 trials respectively through process exit. The mapping code stayed unchanged. These single-core trials do not resolve either four-core comparison with Blood's bdiff.

## Shorter search blocks on one CPU

With seed 77 and five kinds of lines, `e686aaa` took 14.15 ms for `-u` against GNU's 11.76 ms in ten runs before profiling. Seed 7 took 88.86 against 87.07 ms. In a timed build, seven blocks on seed 77 took 3.25 ms to replay. Running all speculative blocks took 5.36 ms and checking the first 128 steps of each search took 2.78 ms (medians of three runs).

When the two searches meet, bdiff repeats the last block one step at a time to find the first meeting in GNU's order. A full serial search now checks the first 32 steps and runs in blocks of 32 after that. This limits replay and keeps the same split at the 4,096-step cutoff. Parallel searches and searches with stand-ins keep 128 steps.

Both batches used one low-priority CPU on m64, Blood 0.0.22, clang 19 and warm tmpfs. The stripped binary grew from 789,000 to 789,320 bytes. Inputs follow [bench/run.py](../bench/run.py), including the smaller sizes for seed 77. The programs ran in shuffled rotations of three, with seed 77 first in batch one and seed 7 first in batch two. Each call included startup, writing both streams and exit. CPU time and peak RSS came from `wait4`. Both streams and status matched GNU on every timed call. A guard trapped fallback and the inputs stayed unchanged.

Each program cell gives median elapsed time (ms) / median CPU time (ms) / maximum RSS (KiB), with batch one above batch two. The last column counts paired wall-time wins for the new build over the old one.

| Input, seed, option | Before (`e686aaa`) | After | GNU 3.10 | Faster than before |
|---|---:|---:|---:|---:|
| Five kinds, 77 | 14.937 / 14.302 / 1604<br>14.173 / 13.749 / 1604 | 11.531 / 11.119 / 1608<br>11.146 / 10.764 / 1608 | 12.558 / 12.065 / 2388<br>11.635 / 11.231 / 2388 | 14/15<br>15/15 |
| Five kinds, 77, `-u` | 14.073 / 13.662 / 1604<br>14.369 / 13.927 / 1604 | 11.032 / 10.665 / 1608<br>11.073 / 10.695 / 1608 | 11.833 / 11.439 / 2436<br>11.676 / 11.271 / 2444 | 15/15<br>14/15 |
| Shuffled, 77 | 206.766 / 203.603 / 2880<br>203.367 / 200.029 / 2880 | 186.289 / 183.197 / 2884<br>183.326 / 180.551 / 2884 | 188.323 / 185.306 / 3356<br>190.125 / 186.922 / 3348 | 6/6<br>6/6 |
| Shuffled, 77, `-u` | 209.206 / 205.448 / 7192<br>209.76 / 206.675 / 7192 | 190.504 / 187.43 / 7196<br>190.272 / 187.277 / 7196 | 189.674 / 186.25 / 3400<br>187.825 / 184.817 / 3364 | 5/6<br>6/6 |
| 1,500 changes, 77, `-u` | 3.939 / 3.72 / 1984<br>3.99 / 3.77 / 1984 | 3.925 / 3.706 / 1988<br>3.947 / 3.715 / 1988 | 4.935 / 4.7 / 3292<br>5.146 / 4.87 / 3288 | 16/30<br>16/30 |
| 20 changes, 77, `-u` | 1.847 / 1.711 / 1472<br>1.732 / 1.595 / 1472 | 1.813 / 1.676 / 1476<br>1.729 / 1.61 / 1476 | 3.947 / 3.716 / 3320<br>3.9 / 3.643 / 3320 | 18/30<br>13/30 |
| Five kinds, 7 | 86.131 / 84.433 / 6280<br>86.246 / 84.673 / 6284 | 71.991 / 70.473 / 6284<br>72.794 / 71.211 / 6284 | 89.405 / 87.778 / 3548<br>89.789 / 88.344 / 3548 | 15/15<br>15/15 |
| Five kinds, 7, `-u` | 87.31 / 85.808 / 6284<br>85.058 / 83.507 / 6284 | 71.495 / 70.129 / 6284<br>70.891 / 69.569 / 6284 | 89.304 / 87.813 / 3588<br>87.177 / 85.69 / 3560 | 14/15<br>14/15 |
| Shuffled, 7 | 660.613 / 651.211 / 8612<br>670.742 / 661.654 / 8616 | 593.86 / 585.823 / 8744<br>612.747 / 604.772 / 8744 | 620.279 / 611.787 / 5936<br>663.383 / 654.335 / 5936 | 6/6<br>6/6 |
| Shuffled, 7, `-u` | 632.053 / 623.904 / 10408<br>678.183 / 668.292 / 10404 | 584.782 / 577.651 / 10408<br>615.359 / 607.085 / 10408 | 620.448 / 612.75 / 5956<br>646.493 / 638.473 / 5992 | 6/6<br>5/6 |
| 1,500 changes, 7, `-u` | 4.801 / 4.571 / 5160<br>4.778 / 4.557 / 5160 | 4.747 / 4.501 / 5160<br>4.786 / 4.575 / 5160 | 10.918 / 10.503 / 5968<br>11.341 / 10.97 / 5860 | 20/30<br>16/30 |
| 20 changes, 7, `-u` | 2.526 / 2.345 / 2924<br>2.369 / 2.222 / 2924 | 2.498 / 2.325 / 2924<br>2.38 / 2.238 / 2924 | 9.592 / 9.122 / 5780<br>9.158 / 8.808 / 5784 | 19/30<br>14/30 |

The smaller unified shuffle still lost to GNU in both batches. In the second batch the two seed 7 edit controls slowed by 0.008 and 0.011 ms. The largest increase in peak RSS was 132 KiB on the seed 7 normal shuffle. Four-core performance remains unverified.

## Memory for one large unified hunk

One hunk covered all 1,885 changes in the seed 77 shuffle. Before profiling, `556f32e` used 7,196 KiB for `-u` and 2,884 KiB for normal output. The earlier time loss varied. In six fresh runs, `-u` took 181.55 ms against GNU's 189.90 ms, normal output 184.60 against 183.10 ms.

In a timed build, the search took 173.45 ms. Grouping the changes into a hunk took 0.005 ms and left peak RSS at 2,884 KiB. Formatting all 606,136 bytes before writing raised it to 7,188 KiB. Formatting and flushing together took 1.25 ms (medians of three runs).

The serial writer now checks the existing 64 KiB flush threshold between changes. One change or stretch of context can still be larger. Workers still buffer their output for ordered writes, and `-p` keeps the whole result until it is clear whether the original is needed. The search releases its old scratch buffer before requesting a larger one so the allocator can reuse a block of the same size class. Search order and the 4,096-step cutoff are unchanged.

On one low-priority CPU on m64, both batches used the same inputs and checks as above. Four programs ran in shuffled rotations on warm tmpfs, with seed 77 first in batch one and last in batch two. Every timed call matched GNU on both streams and exit status with fallback trapped. Inputs stayed unchanged. Blood 0.0.22 and clang 19 produced stripped binaries of 789,320 bytes before, 790,280 with flushing alone and 790,344 with both changes.

Each program cell gives median wall ms / median CPU ms / maximum RSS in KiB, with batch one above batch two. The last column counts paired wall-time wins for both changes together against the previous build and GNU.

| Input, seed, option | Before | Flush only | After | GNU 3.10 | Wins vs before · vs GNU |
|---|---:|---:|---:|---:|---:|
| Shuffled, 77, `-u` | 177.722 / 174.732 / 7196<br>191.147 / 188.184 / 7196 | 182.058 / 179.103 / 2884<br>179.463 / 176.86 / 2884 | 184.405 / 181.532 / 2756<br>176.522 / 173.608 / 2756 | 188.992 / 185.585 / 3380<br>185.531 / 182.604 / 3400 | 4/12 · 8/12<br>10/12 · 10/12 |
| Shuffled, 77 | 181.344 / 177.778 / 2884<br>182.869 / 179.707 / 2884 | 180.718 / 178.101 / 2884<br>175.364 / 172.264 / 2884 | 179.594 / 176.782 / 2756<br>180.795 / 177.913 / 2756 | 186.87 / 183.983 / 3364<br>184.499 / 181.338 / 3360 | 5/12 · 10/12<br>7/12 · 8/12 |
| Five kinds, 77, `-u` | 11.106 / 10.706 / 1608<br>11.211 / 10.791 / 1608 | 11.232 / 10.796 / 1608<br>10.875 / 10.52 / 1608 | 10.906 / 10.553 / 1608<br>11.138 / 10.712 / 1608 | 11.957 / 11.526 / 2436<br>11.894 / 11.486 / 2444 | 11/16 · 15/16<br>9/16 · 14/16 |
| Five kinds, 77 | 11.731 / 11.264 / 1608<br>11.82 / 11.303 / 1608 | 11.867 / 11.395 / 1608<br>11.478 / 11.002 / 1608 | 11.364 / 10.941 / 1608<br>11.289 / 10.845 / 1608 | 12.519 / 12.002 / 2396<br>12.487 / 11.973 / 2388 | 10/16 · 12/16<br>10/16 · 13/16 |
| 1,500 changes, 77, `-u` | 3.988 / 3.763 / 1988<br>3.909 / 3.704 / 1988 | 4.246 / 4 / 1988<br>3.936 / 3.699 / 1988 | 4.299 / 4.034 / 1988<br>3.935 / 3.689 / 1988 | 5.663 / 5.332 / 3272<br>4.887 / 4.633 / 3288 | 10/32 · 32/32<br>14/32 · 30/32 |
| 20 changes, 77, `-u` | 1.813 / 1.684 / 1476<br>1.819 / 1.676 / 1476 | 1.848 / 1.667 / 1476<br>1.829 / 1.696 / 1476 | 1.991 / 1.844 / 1476<br>1.78 / 1.635 / 1476 | 4.131 / 3.897 / 3308<br>3.838 / 3.563 / 3316 | 7/32 · 32/32<br>17/32 · 32/32 |
| Shuffled, 7, `-u` | 618.06 / 608.982 / 10408<br>598.999 / 589.549 / 10408 | 616.771 / 607 / 8744<br>594.361 / 585.753 / 8744 | 609.269 / 601.342 / 8488<br>608.264 / 598.918 / 8488 | 635.261 / 625.81 / 5952<br>634.119 / 624.627 / 5984 | 5/8 · 6/8<br>5/8 · 8/8 |
| Shuffled, 7 | 594.037 / 586.423 / 8744<br>591.875 / 582.945 / 8744 | 582.051 / 574.715 / 8744<br>603.483 / 595.203 / 8744 | 610.41 / 601.565 / 8488<br>590.594 / 583.112 / 8488 | 638.503 / 629.189 / 5940<br>643.799 / 635.462 / 5944 | 2/8 · 8/8<br>4/8 · 7/8 |
| Five kinds, 7, `-u` | 69.694 / 68.378 / 6284<br>72.142 / 70.737 / 6284 | 69.495 / 68.215 / 6284<br>73.962 / 72.242 / 6284 | 69.52 / 68.096 / 6280<br>74.692 / 72.819 / 6284 | 88.46 / 86.797 / 3588<br>90.073 / 88.143 / 3588 | 11/16 · 16/16<br>8/16 · 16/16 |
| Five kinds, 7 | 70.976 / 69.734 / 6280<br>75.899 / 74.137 / 6284 | 71.843 / 70.191 / 6284<br>75.347 / 71.945 / 6280 | 69.986 / 68.513 / 6284<br>75.034 / 73.266 / 6284 | 87.378 / 85.808 / 3540<br>90.291 / 88.555 / 3548 | 8/16 · 16/16<br>11/16 · 16/16 |
| 1,500 changes, 7, `-u` | 5.046 / 4.785 / 5160<br>5.162 / 4.88 / 5160 | 5.008 / 4.764 / 5160<br>5.237 / 4.945 / 5160 | 5.053 / 4.821 / 5160<br>5.108 / 4.834 / 5160 | 12.135 / 11.652 / 5860<br>12.292 / 11.681 / 5864 | 14/32 · 32/32<br>14/32 · 32/32 |
| 20 changes, 7, `-u` | 2.498 / 2.341 / 2924<br>2.59 / 2.446 / 2924 | 2.465 / 2.292 / 2924<br>2.621 / 2.446 / 2924 | 2.563 / 2.401 / 2924<br>2.587 / 2.419 / 2924 | 9.876 / 9.448 / 5784<br>9.908 / 9.451 / 5784 | 19/32 · 32/32<br>15/32 · 32/32 |

The seed 77 unified shuffle used 4,440 KiB less and beat GNU in 18 of 24 pairs. Against the previous build it lost 6.68 ms in one batch and gained 14.63 ms in the other, winning 14 of 24 pairs. The reliable gain is memory. The seed 7 normal shuffle saved 256 KiB but still used more memory than GNU. The 1,500-change control on seed 77 slowed in both batches, by 0.311 and 0.026 ms. Both five-kinds seeds stayed ahead of GNU. Four-core performance remains unverified.

<details>
<summary>Earlier trials with two discarded search changes</summary>

Both builds flushed between changes. Capping the search array growth at the cutoff raised peak RSS for the seed 77 normal shuffle by 128 KiB. Deriving the diagonal count from each window's length as well slowed both shuffles. The binaries were 790,344 and 790,536 bytes respectively. These batches used the same measurements, with separate shuffled orders and fresh baseline runs.

| Input, seed, option | Before | Capped | Window length | GNU 3.10 | Runs |
|---|---:|---:|---:|---:|---:|
| Shuffled, 77, `-u` | 187.894 / 184.388 / 7196<br>180.876 / 177.582 / 7196 | 185.269 / 182.589 / 3012<br>178.791 / 176.245 / 3012 | 194.58 / 191.798 / 3012<br>196.011 / 193.031 / 3012 | 194.395 / 191.882 / 3364<br>188.157 / 185.267 / 3400 | 12<br>12 |
| Shuffled, 77 | 178.564 / 175.631 / 2884<br>185.358 / 182.024 / 2884 | 179.65 / 177.123 / 3012<br>183.233 / 180.07 / 3012 | 190.856 / 188.09 / 3012<br>197.797 / 194.134 / 3012 | 187.343 / 184.602 / 3364<br>193.466 / 189.749 / 3360 | 12<br>12 |
| Five kinds, 77, `-u` | 11.589 / 11.141 / 1608<br>11.234 / 10.816 / 1608 | 11.657 / 11.19 / 1608<br>11.166 / 10.8 / 1608 | 11.59 / 11.159 / 1608<br>11.509 / 11.09 / 1608 | 12.036 / 11.582 / 2444<br>11.889 / 11.49 / 2444 | 16<br>16 |
| Five kinds, 77 | 11.481 / 11.021 / 1608<br>11.078 / 10.619 / 1608 | 11.423 / 10.952 / 1608<br>11.386 / 10.904 / 1608 | 11.576 / 11.103 / 1608<br>11.555 / 11.152 / 1608 | 12.177 / 11.694 / 2396<br>12.111 / 11.659 / 2388 | 16<br>16 |
| 1,500 changes, 77, `-u` | 4.143 / 3.921 / 1988<br>4.114 / 3.845 / 1988 | 4.076 / 3.85 / 1988<br>4.211 / 3.982 / 1988 | 4.35 / 4.115 / 1988<br>4.182 / 3.942 / 1988 | 5.44 / 5.17 / 3284<br>5.339 / 5.033 / 3268 | 32<br>32 |
| 20 changes, 77, `-u` | 1.908 / 1.736 / 1476<br>1.899 / 1.754 / 1476 | 1.886 / 1.719 / 1476<br>1.904 / 1.73 / 1476 | 1.971 / 1.772 / 1476<br>1.815 / 1.66 / 1476 | 4.286 / 4.004 / 3308<br>4.115 / 3.821 / 3316 | 32<br>32 |
| Shuffled, 7, `-u` | 596.35 / 587.652 / 10408<br>613.353 / 603.655 / 10408 | 594.404 / 586.234 / 8744<br>592.003 / 583.659 / 8744 | 642.74 / 633.187 / 8740<br>671.094 / 661.03 / 8740 | 628.227 / 619.369 / 5932<br>635.695 / 627.046 / 5980 | 8<br>8 |
| Shuffled, 7 | 598.676 / 590.432 / 8744<br>595.73 / 587.585 / 8744 | 599.331 / 590.443 / 8744<br>618.78 / 609.715 / 8740 | 650.231 / 640.929 / 8740<br>633.583 / 624.143 / 8740 | 627.473 / 618.943 / 5928<br>637.868 / 627.918 / 5932 | 8<br>8 |
| Five kinds, 7, `-u` | 70.959 / 69.679 / 6284<br>71.863 / 70.465 / 6284 | 73.4 / 71.944 / 6284<br>72.217 / 70.84 / 6284 | 74.219 / 72.768 / 6280<br>74.309 / 73.024 / 6280 | 89.004 / 87.062 / 3596<br>86.791 / 85.166 / 3596 | 16<br>16 |
| Five kinds, 7 | 72.389 / 70.853 / 6284<br>69.326 / 68.159 / 6280 | 71.739 / 70.285 / 6284<br>70.898 / 69.497 / 6284 | 74.791 / 72.04 / 6280<br>71.525 / 70.138 / 6280 | 87.834 / 86.081 / 3540<br>87.116 / 85.609 / 3548 | 16<br>16 |
| 1,500 changes, 7, `-u` | 4.841 / 4.585 / 5160<br>5.117 / 4.845 / 5160 | 4.848 / 4.633 / 5160<br>5.101 / 4.858 / 5160 | 4.842 / 4.62 / 5156<br>5.249 / 5.003 / 5156 | 11.253 / 10.852 / 5888<br>12.396 / 11.918 / 5888 | 32<br>32 |
| 20 changes, 7, `-u` | 2.268 / 2.128 / 2924<br>2.602 / 2.418 / 2924 | 2.351 / 2.2 / 2924<br>2.469 / 2.33 / 2924 | 2.407 / 2.276 / 2920<br>2.527 / 2.37 / 2920 | 8.934 / 8.543 / 5780<br>9.795 / 9.323 / 5784 | 32<br>32 |

</details>

## Counting repeated lines and finding nearby edits

The seed 77 unified diff with 1,500 changes previously slowed by 0.311 and 0.026 ms. To separate the costs, the comparison used `556f32e` (789,320 bytes), builds adding just the output flushing (790,280 bytes) or just the earlier release of the search buffer (789,384 bytes), and two independent builds of `efa4626` (byte-identical, 790,344 bytes). The three batches below each used 60 rounds for unified output and 24 for normal output.

| Output | `556f32e` | Flush only | Release only | `efa4626` | Rebuild | GNU 3.10 |
|---|---:|---:|---:|---:|---:|---:|
| Unified | 3.968 / 3.77 / 1988<br>3.944 / 3.716 / 1988<br>3.912 / 3.694 / 1988 | 4.071 / 3.854 / 1988<br>4.007 / 3.804 / 1988<br>4.048 / 3.802 / 1988 | 4.027 / 3.801 / 1988<br>4 / 3.745 / 1988<br>3.97 / 3.775 / 1988 | 4.011 / 3.812 / 1988<br>3.963 / 3.737 / 1988<br>3.952 / 3.732 / 1988 | 3.961 / 3.728 / 1988<br>3.955 / 3.734 / 1988<br>3.989 / 3.763 / 1988 | 5.074 / 4.827 / 3284<br>5.152 / 4.888 / 3288<br>5.143 / 4.878 / 3288 |
| Normal | 3.781 / 3.567 / 1860<br>3.868 / 3.638 / 1860<br>3.674 / 3.486 / 1860 | 3.816 / 3.635 / 1860<br>3.9 / 3.666 / 1860<br>3.782 / 3.572 / 1860 | 3.87 / 3.628 / 1860<br>3.801 / 3.582 / 1860<br>3.867 / 3.591 / 1860 | 3.887 / 3.646 / 1860<br>3.84 / 3.609 / 1860<br>3.752 / 3.514 / 1860 | 3.878 / 3.617 / 1860<br>3.864 / 3.654 / 1860<br>3.742 / 3.506 / 1860 | 5.284 / 4.974 / 3236<br>5.251 / 4.954 / 3276<br>4.768 / 4.521 / 3276 |

The median paired penalty against `556f32e` was 0.037 ms for each rebuild. Flushing alone cost 0.052 ms and releasing the buffer alone cost 0.043 ms. Adding either change to the other shifted the median by less than 0.005 ms. This leaves a small possible loss, with no clear single cause. In a timed build, finding nearby matches took 0.708 ms, the search took 0.378 ms with 11 scratch buffer allocations, and formatting 1,245 changes with three flushes took 0.322 ms (nine runs).

On the seed 7 five-kinds input, normal output needed 39,150 requests to count just five distinct lines. Making the list raised peak RSS from 1,604 to 3,964 KiB. Building a 65,536-slot table raised it to 6,012 KiB, before the search. Remembering the last hash in each of 64 slots skips redundant requests. A slot collision can add a duplicate request. The later scan still counts every occurrence in both files.

For nearby edits, the first pass looks for a matching pair of lines in a window of four. If that fails, trying eight lines before hashing 26 on each side saves work on small changes. Each window tries candidate pairs in the same order. The search cutoff stays at 4,096 steps.

The measurements ran in shuffled rotations on one low-priority CPU on m64 with warm tmpfs, Blood 0.0.22 and clang 19. The tables give median wall ms / median CPU ms / maximum RSS in KiB, one line per batch. The programs wrote both streams and exited inside the timed interval. Every timed call matched GNU on both streams and status, the fallback guard was active, and inputs stayed unchanged. Both new binaries were 790,472 bytes. The last column counts paired wins for the combined change.

| Input, seed, option | `efa4626` | Fewer requests | Both changes | GNU 3.10 | Wins vs `efa4626` · vs GNU |
|---|---:|---:|---:|---:|---:|
| 1,500 changes, 77, `-u` | 4.027 / 3.76 / 1988<br>3.846 / 3.639 / 1988 | 3.972 / 3.751 / 1860<br>3.814 / 3.591 / 1860 | 3.84 / 3.62 / 1860<br>3.73 / 3.518 / 1860 | 5.166 / 4.866 / 3288<br>5.002 / 4.744 / 3284 | 90/120 · 118/120<br>90/120 · 118/120 |
| Five kinds, 77, `-u` | 11.633 / 11.204 / 1608<br>10.938 / 10.582 / 1608 | 11.082 / 10.696 / 1344<br>10.339 / 10.014 / 1340 | 10.812 / 10.362 / 1344<br>10.613 / 10.278 / 1344 | 11.908 / 11.5 / 2444<br>11.65 / 11.298 / 2436 | 18/20 · 17/20<br>15/20 · 19/20 |
| Five kinds, 77 | 11.523 / 11.079 / 1608<br>11.157 / 10.762 / 1608 | 10.782 / 10.369 / 1344<br>10.577 / 10.164 / 1344 | 10.658 / 10.299 / 1340<br>10.782 / 10.337 / 1344 | 12.277 / 11.836 / 2396<br>12.211 / 11.733 / 2396 | 16/20 · 17/20<br>17/20 · 20/20 |
| Shuffled, 77, `-u` | 175.196 / 172.526 / 2756<br>176.953 / 174.401 / 2756 | 175.029 / 172.41 / 2756<br>176.057 / 173.281 / 2756 | 176.8 / 174.254 / 2756<br>174.464 / 172.073 / 2756 | 182.889 / 180.449 / 3408<br>184.277 / 181.55 / 3404 | 5/8 · 5/8<br>6/8 · 6/8 |
| Shuffled, 77 | 185.865 / 182.859 / 2756<br>177.402 / 174.932 / 2756 | 182.993 / 180.099 / 2756<br>175.898 / 173.132 / 2756 | 179.639 / 176.976 / 2756<br>178.309 / 175.762 / 2756 | 194.118 / 190.566 / 3356<br>183.69 / 180.71 / 3360 | 4/8 · 6/8<br>5/8 · 7/8 |
| 20 changes, 77, `-u` | 1.651 / 1.503 / 1476<br>1.754 / 1.623 / 1476 | 1.646 / 1.53 / 1348<br>1.739 / 1.605 / 1348 | 1.707 / 1.581 / 1348<br>1.773 / 1.618 / 1348 | 3.67 / 3.445 / 3316<br>3.789 / 3.566 / 3320 | 22/40 · 40/40<br>23/40 · 40/40 |
| 1,500 changes, 7, `-u` | 4.834 / 4.633 / 5160<br>5.106 / 4.829 / 5160 | 4.676 / 4.471 / 5156<br>5.027 / 4.753 / 5156 | 4.694 / 4.495 / 5160<br>4.865 / 4.646 / 5160 | 11.705 / 11.258 / 5916<br>12.625 / 12.032 / 5864 | 25/40 · 40/40<br>24/40 · 40/40 |
| Five kinds, 7, `-u` | 71.475 / 70.06 / 6284<br>69.691 / 68.438 / 6284 | 70.209 / 68.906 / 1864<br>70.654 / 69.412 / 1864 | 69.703 / 68.581 / 1864<br>70.651 / 69.239 / 1864 | 87.254 / 85.774 / 3596<br>88.18 / 86.666 / 3596 | 12/20 · 19/20<br>11/20 · 19/20 |
| Five kinds, 7 | 69.494 / 68.101 / 6284<br>72.73 / 71.337 / 6284 | 68.536 / 67.255 / 1864<br>71.036 / 69.611 / 1864 | 70.417 / 68.958 / 1864<br>71.197 / 69.522 / 1864 | 87.038 / 85.68 / 3540<br>88.97 / 87.391 / 3540 | 11/20 · 20/20<br>12/20 · 20/20 |
| Shuffled, 7, `-u` | 622.408 / 613.174 / 8488<br>616.204 / 606.567 / 8488 | 612.196 / 603.34 / 7204<br>595.006 / 586.05 / 7204 | 618.65 / 610.051 / 7204<br>587.434 / 579.562 / 7204 | 648.082 / 637.861 / 5956<br>628.52 / 619.863 / 5984 | 4/8 · 6/8<br>7/8 · 7/8 |
| Shuffled, 7 | 603.873 / 595.552 / 8488<br>624.803 / 615.9 / 8488 | 594.147 / 586.438 / 7204<br>610.115 / 600.788 / 7204 | 594.697 / 587.133 / 7204<br>600.888 / 591.89 / 7204 | 626.691 / 618.101 / 5936<br>632.832 / 623.962 / 5940 | 4/8 · 8/8<br>6/8 · 7/8 |
| 20 changes, 7, `-u` | 2.623 / 2.434 / 2924<br>2.162 / 2.023 / 2924 | 2.606 / 2.44 / 2920<br>2.303 / 2.181 / 2920 | 2.588 / 2.403 / 2920<br>2.23 / 2.089 / 2920 | 10.5 / 10.03 / 5780<br>8.477 / 8.123 / 5780 | 20/40 · 40/40<br>19/40 · 40/40 |

For the 1,500 edits on seed 77, the final two batches also included `556f32e` (4.050 / 3.812 / 1988 and 3.861 / 3.646 / 1988) and the independent rebuild of `efa4626` (4.092 / 3.862 / 1988 and 3.847 / 3.647 / 1988). The combined change won 174 of 240 pairs against `556f32e`, 180 against `efa4626`, 175 against its rebuild and 160 against skipping duplicates alone. The earlier 0.311 ms loss did not recur.

On seed 7, peak RSS fell by 4,420 KiB for five kinds and 1,284 KiB for the shuffle. The shuffle still used more memory than GNU. The five-kinds time rose by 0.923 ms in normal output in batch one and 0.960 ms with `-u` in batch two. On seed 77 the unified shuffle rose by 1.604 ms in batch one and fell by 2.489 ms in batch two. The two medians for 20 edits on that seed rose by 0.056 and 0.019 ms despite winning 45 of 80 pairs. Other increases in batch two were 0.907 ms for the seed 77 normal shuffle and 0.068 ms for 20 edits on seed 7. Four-core performance remains unverified.

<details>
<summary>Controls before profiling, in the same units</summary>

| Input, seed, option | `efa4626` | GNU 3.10 | Runs per program |
|---|---:|---:|---:|
| 1,500 changes, 7, `-u` | 4.858 / 4.638 / 5160 | 11.3 / 10.919 / 5864 | 8 |
| Five kinds, 7, `-u` | 72.621 / 71.292 / 6280 | 88.156 / 86.778 / 3548 | 8 |
| Five kinds, 7 | 71.348 / 69.921 / 6284 | 87.059 / 85.714 / 3548 | 8 |
| Shuffled, 7, `-u` | 583.101 / 575.904 / 8488 | 622.417 / 614.856 / 5952 | 4 |
| Shuffled, 7 | 627.432 / 618.767 / 8488 | 647.09 / 638.31 / 5944 | 4 |
| 20 changes, 7, `-u` | 2.494 / 2.362 / 2920 | 9.559 / 9.124 / 5740 | 8 |
| Five kinds, 77, `-u` | 11.315 / 10.878 / 1608 | 11.897 / 11.469 / 2436 | 8 |
| Five kinds, 77 | 11.12 / 10.751 / 1608 | 11.58 / 11.177 / 2372 | 8 |
| Shuffled, 77, `-u` | 178.313 / 175.838 / 2756 | 189.411 / 186.444 / 3396 | 4 |
| Shuffled, 77 | 187.952 / 184.502 / 2756 | 193.245 / 190.079 / 3360 | 4 |
| 20 changes, 77, `-u` | 1.772 / 1.647 / 1476 | 3.889 / 3.644 / 3316 | 8 |

</details>

## Line lists and saved changes on shuffled files

On seed 7, six runs of `43cb44d` reproduced the 7,204 KiB peak in both formats. GNU diff 3.10 used 5,940 KiB for normal output and 5,980 KiB for unified output. In a separate instrumented build, live blocks totaled 2,049 KiB after copying the two inputs. The first line list raised peak RSS from 2,536 to 4,644 KiB by touching a second large page. Each file had 30,000 lines, but estimating one line per 24 bytes put the starts and hashes in 256 and 512 KiB blocks. The starts and hashes across both files needed about 704 KiB of data in total.

By the start of the search, live blocks were down from 7,617 to 3,649 KiB, but peak RSS had reached 6,436 KiB. The search saved 21,460 ranges in a 1 MiB block and raised peak RSS to 7,076 KiB. Printing the 5,839 changes added nothing to that peak. These are medians of three unified comparisons, counting live blocks by allocator size class.

For a full comparison, bdiff counts newlines before reserving lists for spans of at least 256 KiB. It saves the endpoints of finished ranges in 32 bits, like the line starts. Each line takes at least one byte and the input limit is 4 billion bytes per side. Search coordinates, tie choices and the 4,096-step cutoff stay the same. These changes alone reached 6,696 KiB. Reserving space up front for unmatched lines and their requests brought that to 6,440 KiB.

Using ordinary pages throughout the second 2 MiB of the allocator's pool reached 5,864 KiB, but the seed 7 unified diff with 1,500 changes slowed from 5.114 to 5.895 ms and from 4.721 to 5.223 ms, winning just 10 of 80 pairs. Instead, the program requests ordinary pages there only if the short comparison gave up, at least 256 KiB remain on one side and that part of the pool is still unused. The advice lasts for that mapping, including later files in the same process. The allocator can still use the memory if Linux declines the advice.

The two final batches used shuffled rotations on one low-priority CPU on m64 with warm tmpfs, Blood 0.0.22 and clang 19. The release grew from 790,472 to 790,920 bytes. Each line gives median wall ms / median CPU ms / maximum RSS in KiB for one batch. Timing included launch, writing to temporary files and exit. Both streams and status matched GNU on every timed call with a fallback guard, and the inputs stayed unchanged.

| Input, seed, option | `43cb44d` | New | GNU 3.10 | Wins vs `43cb44d` · vs GNU |
|---|---:|---:|---:|---:|
| Shuffled, 7, `-u` | 577.331 / 569.922 / 7200<br>603.972 / 594.759 / 6948 | 599.035 / 591.06 / 5860<br>599.194 / 589.844 / 5732 | 633.376 / 625.138 / 5992<br>644.176 / 633.616 / 5976 | 2/6 · 6/6<br>3/6 · 5/6 |
| Shuffled, 7 | 605.35 / 596.674 / 7204<br>609.491 / 600.775 / 6944 | 590.784 / 583.271 / 5860<br>600.7 / 592.006 / 5732 | 627.459 / 619.417 / 5928<br>642.778 / 633.904 / 5936 | 5/6 · 5/6<br>2/6 · 6/6 |
| 1,500 changes, 7, `-u` | 4.757 / 4.528 / 5160<br>5.149 / 4.888 / 4912 | 4.795 / 4.566 / 5160<br>5.061 / 4.801 / 5032 | 10.981 / 10.604 / 5888<br>12.535 / 12.041 / 5908 | 10/30 · 30/30<br>20/30 · 30/30 |
| Five kinds, 7, `-u` | 69.188 / 67.824 / 1864<br>70.772 / 69.29 / 1588 | 69.185 / 68.06 / 1860<br>69.986 / 68.582 / 1596 | 90.363 / 87.705 / 3596<br>87.886 / 86.345 / 3596 | 6/15 · 15/15<br>9/15 · 15/15 |
| Five kinds, 7 | 74.171 / 72.689 / 1864<br>70.545 / 68.905 / 1588 | 70.929 / 69.706 / 1860<br>70.863 / 69.37 / 1596 | 90.792 / 89.279 / 3548<br>91.929 / 89.575 / 3540 | 12/15 · 15/15<br>7/15 · 15/15 |
| 20 changes, 7, `-u` | 2.765 / 2.611 / 2920<br>2.617 / 2.455 / 2672 | 2.684 / 2.515 / 2920<br>2.662 / 2.507 / 2800 | 10.581 / 10.069 / 5784<br>9.916 / 9.527 / 5772 | 16/30 · 30/30<br>13/30 · 30/30 |
| Shuffled, 77, `-u` | 183.671 / 181.031 / 2756<br>187.998 / 184.74 / 2508 | 179.894 / 177.432 / 2628<br>186.902 / 183.895 / 2512 | 188.545 / 185.923 / 3364<br>193.087 / 189.796 / 3352 | 4/6 · 5/6<br>3/6 · 5/6 |
| Shuffled, 77 | 183.407 / 180.655 / 2756<br>174.994 / 172.495 / 2508 | 181.039 / 178.399 / 2628<br>181.114 / 178.567 / 2512 | 194.257 / 191.248 / 3356<br>189.937 / 186.851 / 3356 | 3/6 · 5/6<br>1/6 · 5/6 |
| 1,500 changes, 77, `-u` | 3.921 / 3.683 / 1860<br>3.83 / 3.608 / 1612 | 3.935 / 3.707 / 1860<br>3.785 / 3.556 / 1748 | 5.042 / 4.796 / 3280<br>5.123 / 4.904 / 3284 | 10/30 · 28/30<br>20/30 · 30/30 |
| Five kinds, 77, `-u` | 10.854 / 10.443 / 1344<br>10.379 / 10.028 / 1344 | 10.717 / 10.3 / 1344<br>10.412 / 10.041 / 1340 | 12.267 / 11.74 / 2436<br>11.649 / 11.26 / 2444 | 9/15 · 15/15<br>7/15 · 14/15 |
| Five kinds, 77 | 11.066 / 10.663 / 1344<br>10.325 / 9.95 / 1344 | 11.009 / 10.621 / 1340<br>10.351 / 9.983 / 1344 | 12.364 / 11.891 / 2388<br>11.673 / 11.284 / 2388 | 9/15 · 14/15<br>5/15 · 15/15 |
| 20 changes, 77, `-u` | 1.758 / 1.614 / 1348<br>1.622 / 1.497 / 1368 | 1.742 / 1.589 / 1368<br>1.633 / 1.497 / 1344 | 3.842 / 3.6 / 3320<br>3.615 / 3.415 / 3320 | 56/100 · 100/100<br>50/100 · 100/100 |

On seed 7 the shuffle used less memory than GNU in both formats and both batches. Unified output took 21.704 ms longer than before in the first batch and 4.778 ms less in the second. The seed 77 normal shuffle lost 6.120 ms in the second batch. The 1,500-edit rows each won 30 of 60 pairs against the previous build. In batch two, maximum RSS also rose by 120 to 136 KiB for the seed 7 edit rows and the seed 77 1,500-edit row. This is a memory saving on the shuffle, with no clear overall speed gain. Other page policies and four-core performance remain unverified.

For 20 edits on seed 77, the earlier 0.056 and 0.019 ms losses did not repeat consistently. Before profiling, three batches of 100 pairs gave wall medians of 1.735, 1.851 and 2.024 ms for `efa4626` (790,344 bytes), 1.741, 1.792 and 1.945 for `43cb44d`, and 1.742, 1.837 and 2.031 for its byte-identical rebuild. Against `efa4626` those two copies won 185 and 144 pairs respectively. Against each other the first won 182, with a median paired difference of −0.043 ms. The final batches included both controls again. The new build won 99 of 200 pairs against `efa4626` (median paired difference +0.001 ms), 106 against `43cb44d` and 110 against its rebuild.

## Large unified diffs on one CPU

The [four-core measurements](numbers.md) used revision `9c19504`. On one low-priority CPU on m64, four initial runs of `6b71b2e` on the seed 7 files took 556.929 ms and peaked at 287,100 KiB. The independent Blood bdiff took 183.373 ms and 257,184 KiB. On seed 77 the corresponding figures were 145.309 ms and 98,260 KiB against 61.963 ms and 87,676 KiB. This comparison used unmodified `apps/bdiff` and `pkg/diff` from Blood `de0935d`. That executable reports bdiff 0.2.3. Blood 0.0.20 built it in release mode (1,183,912 bytes). Compilers 0.0.22 and 0.0.23 rejected the private `Window.base` access. The historical rival binary was not identified.

The two input copies stay intact. During the full search, the count requests only need to know whether each line exceeds 12 bytes. When the serial splitter counts at least 131,072 line feeds, it now saves one byte per length. A length of 255 or more is recovered from the saved text. The full offsets and change flags are allocated after the search releases the hashes. When most lines pair up on one CPU, a single lookup counts a paired hash on both sides. The unmatched lines are still counted individually. The hash width, exact retry, tie order and 4,096-step cutoff are unchanged.

Separate instrumented builds recorded the following medians of three runs. Live memory sums allocated block sizes in KiB including rounding. The search row includes its scratch buffers and the hashes. Peak RSS also includes pages retained for reuse.

| Stage | Seed 7 before | Seed 7 after | Seed 77 before | Seed 77 after |
|---|---:|---:|---:|---:|
| Live after copying inputs | 195054 | 195054 | 65082 | 65082 |
| Live with both line lists | 274794 | 256402 | 99182 | 86894 |
| Peak live while counting and excluding lines | 290923 | 264339 | 106671 | 90287 |
| Peak live during search | 283754 | 257170 | 103646 | 87262 |
| Peak RSS through search | 287104 | 260424 | 98256 | 89312 |
| Building and scanning the count table, ms | 42.742 | 24.502 | 11.974 | 7.304 |
| Search, ms | 186.394 | 182.380 | 21.135 | 19.183 |

The search saved 8,024 ranges on seed 7 and 2,518 on seed 77 in both builds. Storing just a bit per length and rescanning both texts reached 256,224 KiB on seed 7 but lost all five timing pairs, 609.046 vs 574.371 ms. A second implementation lost four of five. Keeping the lengths and filling pre-sized arrays avoided that second pass over the texts.

These final release runs used the inputs from [bench/run.py](../bench/run.py) on warm tmpfs. Seed 7 has 3.4 million source lines and 30,000 edits. Seed 77 has 1,133,333 lines and 10,000 edits. Both used `-u`. Blood 0.0.22 and clang 19 built this project's releases (790,920 and 796,104 bytes). Each duplicate was rebuilt independently and identical to its counterpart. The six programs rotated through all positions in shuffled order. Batch two reversed the program and seed order. Each timed call ran from launch through writing both streams to temporary files and exiting. Every call matched GNU diff 3.10 on complete stdout, stderr and status with a guard against fallback. Input hashes and metadata stayed unchanged.

Cells give median wall ms / median CPU ms / maximum RSS in KiB, one line per batch. Wins compare the new build with the original by paired wall time.

| Input, seed | `6b71b2e` | Rebuild | New | New rebuild | Blood `de0935d` | GNU 3.10 | Wins |
|---|---:|---:|---:|---:|---:|---:|---:|
| Large, 7 | 550.381 / 541.457 / 287100<br>562.737 / 554.321 / 287104 | 547.005 / 539.408 / 287104<br>562.668 / 553.831 / 287104 | 521.366 / 513.541 / 260428<br>541.865 / 534.228 / 260428 | 514.746 / 507.072 / 260428<br>533.389 / 525.754 / 260428 | 182.511 / 179.513 / 257188<br>182.154 / 179.203 / 257128 | 2915.573 / 2870.562 / 457256<br>2910.738 / 2871.07 / 457244 | 5/6<br>6/6 |
| Large, 77 | 161.02 / 158.394 / 98256<br>156.047 / 153.359 / 98256 | 159.579 / 156.971 / 98256<br>162.204 / 159.096 / 98256 | 158.348 / 155.449 / 89316<br>150.293 / 147.392 / 89316 | 157.153 / 154.372 / 89316<br>150.699 / 148.067 / 89316 | 63.968 / 62.859 / 87648<br>64.305 / 62.854 / 87620 | 826.365 / 813.365 / 153860<br>801.403 / 787.552 / 153888 | 3/6<br>4/6 |

On seed 7 the new build won 11 of 12 pairs against the original and 12 against its rebuild. Peak RSS fell by 26,676 KiB across both batches. The independent build still used 3,240 KiB less at peak and won all 12 pairs. On seed 77 the new build won 7 of 12 against the original, and the independent build again won all 12. The new build beat GNU in every large-file timing pair. Four-core results remain unverified.

<details>
<summary>Smaller controls (plain Shuffled rows use normal output, all others use -u)</summary>

| Input, seed | `6b71b2e` | New | GNU 3.10 | Wins |
|---|---:|---:|---:|---:|
| Shuffled, 7 | 593.685 / 585.496 / 5860<br>608.793 / 600.846 / 5860 | 593.665 / 586.321 / 5812<br>609.534 / 601.529 / 5816 | 630.693 / 621.465 / 5932<br>654.412 / 645.781 / 5932 | 4/5<br>2/5 |
| Shuffled, 77 | 177.219 / 174.574 / 2628<br>177.666 / 175.34 / 2628 | 176.66 / 174.039 / 2700<br>174.073 / 171.492 / 2700 | 186.123 / 183.354 / 3352<br>181.536 / 178.638 / 3268 | 3/5<br>3/5 |
| Shuffled, `-u`, 7 | 598.406 / 590.738 / 5864<br>590.391 / 582.052 / 5860 | 590.729 / 583.664 / 5812<br>571.075 / 564.402 / 5812 | 646.527 / 638.079 / 5944<br>624.829 / 616.482 / 5976 | 3/5<br>4/5 |
| Shuffled, `-u`, 77 | 177.278 / 174.639 / 2628<br>171.775 / 169.663 / 2628 | 184.098 / 181.121 / 2700<br>172.663 / 170.08 / 2700 | 187.973 / 185.138 / 3368<br>181.451 / 178.795 / 3412 | 2/5<br>1/5 |
| 1,500 edits, 7 | 4.937 / 4.66 / 5160<br>5.239 / 4.973 / 5160 | 4.842 / 4.587 / 5112<br>5.074 / 4.837 / 5112 | 12.239 / 11.772 / 5860<br>13.162 / 12.655 / 5860 | 13/30<br>20/30 |
| 1,500 edits, 77 | 3.622 / 3.428 / 1860<br>3.822 / 3.63 / 1860 | 3.548 / 3.383 / 1932<br>3.726 / 3.504 / 1932 | 4.557 / 4.346 / 3292<br>4.664 / 4.449 / 3288 | 15/30<br>15/30 |
| 20 edits, 7 | 2.451 / 2.307 / 2920<br>2.688 / 2.507 / 2920 | 2.503 / 2.348 / 3000<br>2.671 / 2.5 / 3000 | 9.669 / 9.251 / 5776<br>11.131 / 10.585 / 5784 | 13/30<br>13/30 |
| 20 edits, 77 | 1.654 / 1.532 / 1348<br>2.268 / 2.071 / 1348 | 1.644 / 1.522 / 1548<br>2.304 / 2.106 / 1548 | 3.678 / 3.458 / 3316<br>5.29 / 4.925 / 3320 | 13/30<br>17/30 |
| Five kinds, 7 | 68.904 / 67.751 / 1860<br>68.059 / 66.916 / 1860 | 70.233 / 69.102 / 1804<br>67.815 / 66.714 / 1804 | 87.168 / 85.927 / 3572<br>85.749 / 84.453 / 3596 | 4/10<br>5/10 |
| Five kinds, 77 | 11.065 / 10.667 / 1328<br>11.579 / 11.114 / 1328 | 10.777 / 10.386 / 1344<br>11.53 / 11.044 / 1344 | 12.029 / 11.609 / 2420<br>13.443 / 12.884 / 2444 | 6/10<br>6/10 |

Both shuffled inputs stayed below GNU's peak RSS in both formats. Seed 77 used 72 KiB more for the shuffle, with unified medians up by 6.820 and 0.888 ms. On seed 7 normal output cost 0.741 ms more in the second batch and five kinds cost 1.329 ms more in the first. The largest RSS increase was 200 KiB for 20 edits on seed 77.

</details>

## Prefetching during the diagonal search

The seed 77 shuffle has 10,000 lines per file, below the 131,072-line threshold for compact lengths. Two more batches of 14 rounds each did not reproduce a consistent slowdown. With unified output, `52d2d84` won 16 of 28 pairs against `6b71b2e`. Its median wall time fell by 1.880 ms in one batch and rose by 1.294 ms in the other. The difference also changed sign with normal output. Each revision's second build was byte-identical to its first. Relinking both with LLD's `--shuffle-sections=.text.*=971` put `52d2d84` ahead in both unified batches.

The 72 KiB increase in peak RSS from `wait4` did recur. It was 60 KiB with the alternate links. While each process was blocked writing unified output, `smaps_rollup` showed 2,096 KiB anonymous for both originals and 2,100 for both rebuilds. Total resident memory at that point was 2,744 vs 2,748 KiB for the originals and 2,872 vs 2,864 for the alternate links. These snapshots cannot rule out a transient peak. They show how much the link alone can move the readings.

On the large seed 7 input, search alone took 169 ms in the initial profile. Each step used to prefetch both neighboring cache lines for each diagonal in a long file. A path from the upper corner can only stay on the same line in the second file or advance. A path from the lower corner has the opposite direction. Each loop now prefetches only in its own direction. Choosing the loop once per batch of up to 64 diagonals also removes the per-diagonal size test for short files. The traversal, tie order, saved inputs and exact comparison after a hash collision are unchanged.

In separate instrumented builds the median time inside search over four interleaved runs fell from 177.248 to 143.183 ms on large seed 7, 20.415 to 18.050 ms on large seed 77 and 165.511 to 159.142 ms on shuffled seed 77, all with `-u`. Moving the size test alone kept both prefetches and lost four of six large seed 7 pairs in screening. Moving the prefetch inside the bounds checks lost all six shuffle pairs on each seed.

The release measurements below used one low-priority CPU on m64, warm tmpfs, Blood 0.0.22 and clang 19. The binary grew from 796,104 to 797,768 bytes. Each release matched its independent rebuild byte for byte. The other Blood implementation is the same `de0935d` source as above, rebuilt with 0.0.20. Each batch started with a warm-up. Programs rotated through every position in shuffled rounds, then ran in reverse order in the second batch. Complete stdout, stderr and exit status matched GNU diff 3.10 on each measured call. Fallback was directed to `true` with an empty search path and checked with `--version`. Input hashes and metadata stayed unchanged. A separate build with all initial line hashes set to zero also matched GNU in both formats on both shuffles.

Cells give median wall ms / median CPU ms / maximum RSS in KiB. The second line is the reverse batch. Wins count paired wall times against the first build of `52d2d84`.

| Input, seed | `52d2d84` | Rebuild | New | New rebuild | Blood `de0935d` | GNU 3.10 | Wins |
|---|---:|---:|---:|---:|---:|---:|---:|
| Large, 7, `-u` | 534.146 / 527.024 / 260428<br>516.380 / 509.973 / 260428 | 528.486 / 522.099 / 260428<br>510.595 / 504.591 / 260428 | 491.993 / 485.552 / 260428<br>502.124 / 496.038 / 260428 | 497.493 / 491.783 / 260428<br>492.613 / 486.236 / 260424 | 183.079 / 180.482 / 257188<br>180.604 / 177.957 / 257204 | 2722.908 / 2689.121 / 457240<br>3018.997 / 2979.622 / 457264 | 5/6<br>6/6 |
| Large, 77, `-u` | 150.692 / 148.261 / 89316<br>141.889 / 140.008 / 89316 | 149.021 / 146.560 / 89316<br>139.796 / 137.845 / 89316 | 151.201 / 148.692 / 89312<br>139.739 / 137.881 / 89316 | 146.455 / 144.339 / 89316<br>136.731 / 134.914 / 89312 | 62.399 / 61.230 / 87648<br>60.941 / 60.004 / 87728 | 712.227 / 703.418 / 153888<br>678.470 / 670.568 / 153872 | 4/6<br>4/6 |
| Large, 7, normal | 526.075 / 519.772 / 260428<br>526.719 / 519.466 / 260428 | 523.274 / 516.665 / 260428<br>533.684 / 526.543 / 260428 | 493.419 / 487.312 / 260428<br>506.852 / 500.313 / 260424 | 502.046 / 495.700 / 260428<br>499.419 / 492.790 / 260428 | – | – | 4/4<br>4/4 |
| Large, 77, normal | 141.611 / 139.540 / 89316<br>142.136 / 140.237 / 89316 | 143.185 / 141.171 / 89316<br>145.939 / 143.932 / 89316 | 140.406 / 138.423 / 89316<br>144.741 / 142.685 / 89316 | 139.529 / 137.359 / 89316<br>144.915 / 142.823 / 89316 | – | – | 3/4<br>2/4 |

On large seed 7 the median paired saving was 21.736 ms for unified output and 21.056 ms for normal output. The new release won all 12 unified pairs against the baseline rebuild and retained the earlier peak RSS saving of 26,676 KiB. On seed 77 the first unified batch lost 0.509 ms and the second normal batch lost 2.605 ms. In both large unified cases GNU lost every pair, while the independent Blood build won every pair and used less peak memory. Its median paired lead was 314.279 ms on seed 7 and 82.376 ms on seed 77. The large normal comparisons used GNU for correctness only.

<details>
<summary>Smaller controls</summary>

| Input, seed | `52d2d84` | New | GNU 3.10 | Wins |
|---|---:|---:|---:|---:|
| Shuffled, 7, `-u` | 583.130 / 576.464 / 5816<br>596.603 / 590.251 / 5812 | 592.740 / 585.945 / 5812<br>567.921 / 561.722 / 5812 | 632.588 / 625.313 / 5980<br>637.986 / 631.048 / 5944 | 2/6<br>5/6 |
| Shuffled, 7, normal | 586.422 / 579.634 / 5812<br>583.225 / 576.847 / 5812 | 588.754 / 581.692 / 5812<br>569.598 / 563.838 / 5812 | 630.706 / 622.920 / 5928<br>627.261 / 619.933 / 5848 | 3/6<br>3/6 |
| 20 edits, 7, `-u` | 2.367 / 2.239 / 3000<br>2.365 / 2.239 / 3000 | 2.417 / 2.317 / 3000<br>2.366 / 2.261 / 3000 | 8.984 / 8.716 / 5780<br>9.009 / 8.757 / 5768 | 7/30<br>16/30 |
| 1,500 edits, 7, `-u` | 4.714 / 4.549 / 5112<br>4.669 / 4.520 / 5112 | 4.637 / 4.498 / 5112<br>4.635 / 4.492 / 5112 | 11.246 / 10.908 / 5856<br>11.029 / 10.712 / 5840 | 15/30<br>13/30 |
| Five kinds, 7, `-u` | 67.764 / 66.901 / 1804<br>70.567 / 69.487 / 1804 | 66.459 / 65.559 / 1808<br>69.732 / 68.472 / 1808 | 86.202 / 85.033 / 3596<br>88.632 / 87.293 / 3596 | 9/12<br>6/12 |
| Shuffled, 77, `-u` | 184.157 / 182.032 / 2700<br>172.510 / 170.216 / 2700 | 175.063 / 172.993 / 2704<br>176.082 / 173.821 / 2704 | 188.122 / 186.075 / 3404<br>185.496 / 183.252 / 3400 | 5/6<br>4/6 |
| Shuffled, 77, normal | 175.735 / 173.647 / 2700<br>178.314 / 176.238 / 2700 | 171.357 / 169.553 / 2704<br>168.780 / 167.032 / 2704 | 182.325 / 180.435 / 3352<br>192.417 / 190.055 / 3272 | 4/6<br>5/6 |
| 20 edits, 77, `-u` | 1.657 / 1.556 / 1604<br>1.705 / 1.576 / 1604 | 1.710 / 1.598 / 1604<br>1.695 / 1.595 / 1604 | 3.613 / 3.450 / 3320<br>3.782 / 3.585 / 3316 | 11/30<br>16/30 |
| 1,500 edits, 77, `-u` | 3.557 / 3.417 / 1932<br>3.567 / 3.412 / 1804 | 3.533 / 3.374 / 1808<br>3.549 / 3.389 / 1808 | 4.598 / 4.428 / 3288<br>4.630 / 4.425 / 3276 | 21/30<br>15/30 |
| Five kinds, 77, `-u` | 10.356 / 10.078 / 1572<br>10.416 / 10.146 / 1576 | 10.368 / 10.091 / 1596<br>10.492 / 10.189 / 1604 | 11.451 / 11.168 / 2444<br>11.549 / 11.249 / 2420 | 6/12<br>6/12 |

The seed 77 shuffle won 9 of 12 pairs in each format, with peak RSS up 4 KiB. Its second unified batch lost 3.572 ms. The seed 7 shuffle lost 9.610 ms unified and 2.332 ms normal in the first batch, then gained in both formats. With 20 edits seed 7 lost 37 of 60 pairs (median paired loss 0.045 ms). Seed 77 lost 33 of 60 and its five-kinds case added up to 28 KiB and 0.076 ms. Four-core behavior and other processors remain unverified.

</details>
