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
