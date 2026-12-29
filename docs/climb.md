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
