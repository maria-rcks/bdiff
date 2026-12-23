# Which edit GNU diff picks

Two files usually have many shortest edits. Programs that read a diff, and people who compare two of them, want the one GNU diff prints. Its source was not opened for this. What follows was worked out by asking the program about made-up files, writing down a rule, and counting where the rule and the program differ.

The base is E. Myers, "An O(ND) Difference Algorithm and Its Variations" (1986), in its linear-space form: search from both corners at once, split where the two searches meet, and repeat on both halves. The paper leaves the following open.

## Small files, `--minimal`

All pairs of files with up to 6 lines of 3 kinds and up to 5 lines of 4 kinds, each shape once: 277,511 pairs. All answers are shortest edits. The variants of the algorithm were run against them.

| Rule | Pairs that differ |
|---|---|
| diagonals upwards, no sliding | more than 47,000 |
| diagonals from the highest to the lowest, changes slide down | 45,546 of 198,947 |
| the same, but a run of changes that can stand next to a change of the other file goes there | 11,812 of 198,947 |
| the same, and lines that both files begin or end with are set aside first | **0 of 277,511** |

The manual describes the last point under `--horizon-lines`. With `-u` and `-c`, as many of those lines stay in the comparison as there are lines of context. That showed on real edits: `-U0` agreed at once, `-u` in 92%.

The order matters. First the beginning both files share, byte for byte, gives back its lines of context. Only then the shared end is measured, so it can reach into them, and gives back its own. When lines count as equal without being the same (`-w`, `-b`, `-Z`, `-i`), this decides whether a change slides to the last line. The other way round, 3 of 90,000 real edits were wrong, which an independent check found. Asked with all files of up to 6 lines that are `x` or `x` and a space, in five context sizes, and with missing last line feeds: 0 differ.

## Default mode

- **Lines without a partner** in the other file are left out of the search. With that rule: 0 of 277,511 pairs differ. On 235,312 real edits, 1.6% did.
- **Frequent lines** are left out too when they stand among such lines. Probes with one frequent line between unmatched ones, one quantity varied at a time, gave:
  - Frequent is more than 5 occurrences in the other file. The limit doubles when the line's own file reaches 256, 1,024 and 4,096 lines. The size of the other file doesn't matter. Both count only what is left after the shared beginning and end.
  - A run is what lies between two lines that stay. Frequent lines at its ends stay.
  - When more than a quarter of a run is frequent, all of them stay.
  - A block of frequent lines stays if it is longer than 1, or 2 from a run length of 16, 4 from 64, 8 from 256.
  - From each end, frequent lines stay until three lines without partner in a row have passed, or the first one from the ninth line on.

  Checked with all 16,382 patterns up to 13 lines and 16,206 random ones up to 1,100: 0 differ.
- **Very different files.** A search that has taken 4,096 steps from each side stops and splits at the furthest point reached, the first one in search order when several are equally far. Found with shuffled files, checked with 50 of them and with the 10 real edits that reach it: 0 differ. The limit was the same for files of 4,000 and of 24,000 lines. It was not checked for files with more than 16 million lines.

## Blank lines with `-B`

A change of nothing but blank lines is left out by itself. With `-u` and `-c` it is shown when it shares a block with another change. It joins the change before it when fewer lines lie between them than there are lines of context; other changes join up to twice the context. Four rules were tried on 12,000 real edits in five forms: this one has no difference, the others had 6 to 62.

## Which files are binary

A zero byte in the first block makes a file binary. The block is the one `stat` reports, so it depends on the file system: 4,096 bytes on most, 1,024 in `/proc`, 2 MB on a tmpfs with huge pages. Each file is judged by its own block, before `--strip-trailing-cr` drops anything. Asked with a zero at different places on all three.

## Where the right side of `-y` starts

At a tab stop, three columns or more after the left side. Of all stops the one that shows the most of each line is taken, and of two that show the same the later one. That happens at the widths 21, 37, 53 and so on. Checked at every width from 1 to 800.

A character that takes no room is still printed right after a full column, but not a zero byte, `\v` or `\f`. Checked with every byte at 18 places and with 360,000 lines of control characters.

## Files that count as missing

With `-N`, and with `-P` for the first of the two, an empty file without any permission counts as missing. As an operand it can also stand for a missing folder. A file of that kind which is found in a folder, because the other operand is a file of the same name, is opened like any other. In a tree nothing but files and folders is compared with something missing: a pipe or a device is only in one of the two. Checked with 2,340 pairs of operands and 891 pairs in trees.

## Exclude patterns

In a UTF-8 locale a name is excluded when it matches by characters or by bytes, and only by bytes when the name or the pattern isn't UTF-8. The C library still takes the longer forms of five and six bytes for characters. Checked with 1,859 names and 2,500 patterns.

## The order of names in English locales

Letters and digits decide first, `$` before `0`. Then case, small before capital. Then the whole names from the left, with punctuation in the order of its bytes and before all letters and digits. Checked with 1.5 million pairs of random names against the C library, and with 1,000 folders. Where names are equal but for case and punctuation, and a letter follows a digit or `$`, 12% of 488,697 pairs were the other way round. By which rule isn't known, so the original decides.

## Real edits

| Sample | Edits | Differ |
|---|---|---|
| curl, Django, Go, PostgreSQL, Rails, React: used to find the rules | 235,312 | 0 |
| the same projects, chosen again with a shift | 147,080 | 0 |
| CPython, Deno, nginx, Tokio: first looked at when these rules were final | 148,282 | 0 |
| Redis, nginx, curl, Tokio, with the rule about the shared end | 130,592 | 0 |
| Docker, Elixir, Jekyll: first looked at after that | 156,764 | 0 |

Each is every n-th modified file of a history, and some edits are in more than one sample. The first three were compared in the normal form, with `-u` or with `--minimal`, and 12,000 edits of the second in 31 forms, with versions before the independent check. The last two mostly with options that ignore something: `-u -b`, `-c -w -i`, `-U1 -Z`, `-u -w`, `-u -i`, `-y`, `-u -w -B` and others. `test/real.py` does the same with any repository.

An earlier hash let the length of a line cancel out its first letter. Two different lines then looked the same, and 3 of 382,392 edits came out in another of the shortest forms. The check of the result can't see that, because the edit is still right. Only comparing with the original did.
