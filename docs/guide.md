# bdiff in detail

GNU `diff` for Linux, rewritten in [Blood](https://blood-lang.org): it prints what GNU diff 3.10 prints, in less time, and hands over the calls it isn't sure about.

It is checked against GNU diffutils 3.10 as Debian 13 ships it. An independent check of 4956ea7 found no wrong output and no wrong exit code in 64,000 real edits, about 284,000 made-up pairs and more than 150,000 folders. For x86-64 only. [patch](patch.md), [diff3](diff3.md) and [sdiff](sdiff.md) are programs of their own.

## The same edit as GNU

Two files usually have many shortest edits, and GNU diff picks a certain one. bdiff picks the same one. In samples from the histories of 14 projects, hundreds of thousands of edits, no output differed any more once the rules were complete. The last rule was missing until the independent check: with `-w`, `-b`, `-Z` or `-i`, 3 of 90,000 edits had come out differently. [docs/choices.md](choices.md) has the counts.

How GNU diff picks was found out by asking it, not by reading its source.

## Build

You need Blood 0.0.30, clang 16 or newer, lld and musl-dev.

```sh
./build.sh        # makes out/diff
```

Put it in a folder that comes first on `PATH`. For fallback, keep GNU diff at `/usr/bin/diff` or set `BDIFF_ORIGINAL` to its absolute path. On a processor without AVX2 every call goes to the original.

## What it answers itself

- **Forms:** normal, `-u`, `-U`, `-c`, `-C`, `-e`, `-n`, `-y` with `-W`, `--left-column` and `--suppress-common-lines`, `-q`, `-s`, `-D NAME`
- **Folders:** `-r`, `-N`, `-P`, `-x`, `-X` (`--exclude-from`), `-S` (`--starting-file`) in byte order, `--no-dereference`
- **What to ignore:** `-w`, `-b`, `-Z`, `-E`, `-i`, `-B`, `-I RE`, `--strip-trailing-cr`
- **The rest:** `-a`, `-d`, `-p`, `--label`, `--color`, standard input, pipes, binary files, missing last line feeds

`diff -p old.c new.c` shows the preceding C function in each hunk header when it finds one. With no explicit format, `-p` (`--show-c-function`) selects a context diff with three lines of context. Use `-up` for unified output.

`--horizon-lines=0` and `--horizon-lines 0` keep the default comparison and leave the number of displayed context lines unchanged.

Even with `--color=always`, ed (`-e`) and RCS (`-n`) scripts stay plain. Brief comparisons (`-q`) also print plain status messages, including the identical-file message from `-s`.

Use `-t` (`--expand-tabs`) to expand tabs in the output and `-T` (`--initial-tab`) to put a tab before the text in normal, unified and context diffs. Use `-E` (`--ignore-tab-expansion`) to compare tabs with their equivalent spaces. For example, `diff -qt --tabsize=4` still reports a difference between a leading tab and four spaces. With `-qE --tabsize=4` they compare equal. Tab stops default to eight columns. Use a positive decimal size of up to nine digits. Repeated sizes must agree.

`diff -D FEATURE old new` or `diff --ifdef=FEATURE old new` writes a combined file with preprocessor directives around changes. Defining FEATURE selects the new version.

`diff -I '^# generated' old new` ignores a change when every added and removed line matches that basic regular expression. Repeat `-I` (`--ignore-matching-lines`) to accept any of several expressions. With `-B`, blank lines also qualify. Pattern matching stays case-sensitive with `-i`.

Run `diff --help` for a summary and `diff --version` for the bdiff build identity. Both work without GNU diff.

`diff -y --color=always old new` colors left-only rows red and right-only rows green. Paired changes and common lines stay plain.

With `-By`, blank-only changes count as common lines. Unpaired common lines have a plain `(` on the left or `)` on the right. Use `--suppress-common-lines` to hide them. If all changes are ignored, the exit status is 0.

With normal, unified (`-u`) or context (`-c`) output, `--suppress-blank-empty` removes the prefix spaces on empty lines. Change marks (`<`, `>`, `+`, `-` or `!`) stay. Lines containing spaces or tabs keep their full prefixes. The option has no effect on side-by-side output (`-y`), ed scripts (`-e`) or RCS scripts (`-n`).

`diff -u --from-file=OLD NEW` and `diff -u --to-file=NEW OLD` both compare files in the same order as `diff -u OLD NEW`. Either option also accepts the name as a separate argument. Repeating an option requires the same spelling of the name each time.

Use regular files or `-` for standard input. For example, `diff -u --from-file=original -` shows what changed from the original file to the text on stdin. In `diff -u --to-file=original -` the comparison goes the other way.

With two dashes, `diff -s --from-file=- -` and `diff -s --to-file=- -` report identical inputs without reading stdin, just like `diff -s - -`. Side-by-side output reads stdin when it needs to print common lines.

`diff -ru --no-dereference old new` compares symbolic links by their stored targets. It prints unified hunks for regular files and reports changed links in words. Applying the patch leaves the links alone. With `-N`, a link missing on one side gives an error and exit status 2, just as in GNU diff 3.10.

`LC_ALL=C diff -r -S main old new` skips top-level names that sort before `main` on either side. If `main` is absent, comparison starts with the next name. Inside each selected subfolder, all names are eligible. Exclusions still apply at every level.

`diff -r -X patterns old new` reads one pattern per line. Each works like `-x`. Blank lines and trailing whitespace are ignored. Leading spaces and `#` are literal, and the last line needs no final newline. You can combine several pattern files with `-x` and `-S`.

## What goes to the original

A call goes there as a whole or not at all, and before anything is printed or read from a pipe:

- other options such as `-F`, `-l` and `--*-format`, abbreviated long options and invalid calls
- `-D` names containing `%` and `-I` expressions outside the supported basic syntax, including GNU extensions such as `\|`, groups and backreferences
- `--from-file` or `--to-file` with zero or multiple positional operands, missing paths, symlinks, directories or other nonregular named files, and calls that mix both options
- `-X` with stdin as a pattern file or operand, unreadable files, symlinks, nonregular files, more than 64 KiB of pattern files in total, or patterns outside printable ASCII after trimming
- `-S` outside byte order or with conflicting starting names
- `--horizon-lines` with a nonzero value
- custom colors with `--palette`
- `-p` with an explicit format other than context or unified
- exclude patterns with `[`, `\` or `/`, and options with quotes or letters outside of ASCII
- installed locales outside the supported C and English settings, or `POSIXLY_CORRECT`
- time zones that specify daylight saving time without transition rules, such as `EST5EDT`, when file dates are needed. Explicit rules such as `CET-1CEST,M3.5.0,M10.5.0/3` work natively
- in an English locale folders with names that have letters outside of ASCII, or that differ only in case and punctuation and have a letter after a digit or `$`
- when memory runs out, because the original needs less in some cases

Some limits can only be detected after reading the input. These include a backspace or carriage return before a tab on the same line with `-E`, and a NUL in a text line matched with `-I`. In UTF-8 locales `-I` also declines patterns containing a dot or bracket when testing non-ASCII lines. A regular file comparison can still go to the original. After reading a pipe or while walking a directory, these cases produce an error and exit status 2.

If the original cannot run, unsupported requests print a diagnostic on stderr and exit with status 2. With no AVX2 and no original the startup check exits with status 127.

The native renderer uses terminal colors for `--color=auto` unless `TERM=dumb`. In UTF-8 locales it measures characters for `-y` and recognizes letters outside ASCII for `-p`, including in directories and on stdin.

### What is missing where there is no original

On a system without GNU diff these calls end with code 2. They were found by trying each option of `diff --help` with GNU's program out of reach.

| Missing | What it would take |
|---|---|
| `-F`, `--line-format`, `--old-line-format` and the like, `--old-group-format` and the like | small for `-F`, medium for the formats |
| `--horizon-lines` above 0, `--speed-large-files` | the same edit as GNU's with other limits: medium |
| `-l` (`--paginate`) | pages and their heads, as `pr` makes them, without starting it: small |
| `--ignore-file-name-case`, `--palette`, `-p` with other formats | small each |
| Shortened long options such as `--unif`, and GNU's words for wrong calls | small |
| `--from-file` and `--to-file` with several files or with folders | small |
| `-I` with groups, `\|` or back-references | the reader of patterns that brep has: medium |
| `-x` and `-X` with `[`, `\`, `/` or letters outside of ASCII | the matcher for names that brep has: small |
| `-D` with `%` in the name | small |
| Names in the order of an English locale, other locales, `POSIXLY_CORRECT` | that language's order of letters: large |
| Two different files above 4 GB, and too little memory | medium |
| A processor without AVX2 | a second build of the inner loops: medium |

## Known differences

- Files over 4 GB that differ: two plain files go to the original. In folders or through a pipe the call ends with an error.
- When output and errors go to the same place, they can be mixed in another order.
- One pipe under two names (`diff -y - /dev/stdin`): the original itself answers now one way and now another.
- In an English locale a tree is read to its end before it is known that the original has to answer, and then takes longer than with the original alone: 2.1 instead of 1.4 seconds for 130,000 folders with one such name in the last of them.
- `BDIFF_ORIGINAL` can name a script. One that leads back to bdiff is passed over, but not when it hides where it leads, as in `exec "$(cat name)"`: the two then start each other without end.
- With `-y` in a UTF-8 locale, code points that Unicode hasn't assigned count as one column. In glibc they take none.
- GNU's limit for very different files was not checked beyond 16 million lines.
- `diff -r` over a folder that both sides reach through a link takes 230 to 300 ms where GNU takes 9 to 25.
- `-e` needs one and a half times GNU's memory when a last line feed is missing.

## Speed

Only programs that print the same edit. Blood's own bdiff is ahead when two 100 MB files are identical (14 ms vs 17 ms), and level when 100 MB files have 30,000 changes (120 ms vs 121 ms). For very different files bdiff spreads work across available processors: it wins when cores are free, and can lose on a busy machine. [All 15 rows with 5 rivals, memory and size](numbers.md).

## Tests

```sh
test/fuzz.py 1 5000            # made-up calls, also through pipes; `folders` as third argument for trees, `three` for diff3, `pair` for sdiff
test/real.py https://github.com/nginx/nginx.git 20000 -- -u
test/small.py 6 3              # all pairs of files with up to 6 lines of 3 kinds
test/hard.sh                   # files made to break the short way for mostly equal files
test/streams.sh                # pipes, permissions, files being written to, and what can stand in the original's place
test/links.py                  # links, loops, starting names, exclude files, --from-file, --to-file and early handover
test/frequent.py               # the probes behind one of the rules
```

They compare with `/usr/bin/diff`, or with what `ORIGINAL` names. Results are only the same against 3.10.
