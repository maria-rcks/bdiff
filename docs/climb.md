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

## Given back

- **Mapped files.** Someone can write to a file while it is compared, and then its text isn't the same each time one looks: the program crashed, or never ended. Now a map only tells whether two large files are the same, and everything else works on a copy. 1 MB with 20 changes: 1.8 to 2.6 ms. 100 MB with 30 changes: 41 to about 65 ms, at first 164, until eight threads read into memory that nobody cleared before.
- **Trees in English locales.** The order of all names has to be certain before anything is printed. With `-N` that took a second walk through the tree, one folder after the other, and beyond 20,000 folders the original answered. Now the names are sorted where the tree is read ahead, and folders without a partner are read ahead too. 30,000 files in as many folders, `-ruN`: 1,492 to 573 ms, GNU 908.
- **What is ignored, without a copy.** With `-w`, `-b`, `-Z` and `-i` every line was copied in the form in which it is compared, by one thread. Now all threads hash the lines, and two lines are compared where they are. 366 MB with many changes, `-w`: 2.83 to 0.58 s and 1.7 to 1.0 GB, GNU 7.68 s and 1.5 GB.

## Undone

- Pages fetched all at once (`MAP_POPULATE`), or large ones from 512 KB on, for the copies: within the noise.

- Mapping each piece of a file with one call (`MADV_POPULATE_READ`): 100 MB with 30 changes became 50% slower.
- Comparing the lines of 64 diagonals before following any, against waits for memory: nothing by itself. The waits came from thousands of places moving on by one line per step. The loop stayed because the prefetch above needs it.
- Pointers without bounds checks: Blood checks those too.

## What holds the lost rows

- **100 MB with 30,000 changes:** the lines of both files are split, hashed and written to lists of 80 MB. Memory is the limit, not computing: more threads hardly help. Blood's bdiff does less of that. An idea not tried: hash only the first file and copy for equal stretches of the second.
- **1 MB with 1,500 changes:** lost by a third. The lists of all lines are built there too, because so many changes leave no room for stand-ins.
