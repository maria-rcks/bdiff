# bdiff

GNU `diff` for Linux, rewritten in [Blood](https://blood-lang.org): it prints what GNU diff 3.10 prints, in less time, and hands over the calls it isn't sure about.

It is checked against GNU diffutils 3.10 as Debian 13 ships it. An independent check of 4956ea7 found no wrong output and no wrong exit code in 64,000 real edits, about 284,000 made-up pairs and more than 150,000 folders. For x86-64 only. `patch`, `diff3` and `sdiff` are to follow.

## The same edit as GNU

Two files usually have many shortest edits, and GNU diff picks a certain one. bdiff picks the same one. In samples from the histories of 14 projects, hundreds of thousands of edits, no output differed any more once the rules were complete. The last rule was missing until the independent check: with `-w`, `-b`, `-Z` or `-i`, 3 of 90,000 edits had come out differently. [docs/choices.md](docs/choices.md) has the counts.

How GNU diff picks was found out by asking it, not by reading its source.

## Build

You need Blood 0.0.20, clang 16 or newer, lld and musl-dev.

```sh
./build.sh        # makes out/diff
```

Put it in a folder that comes first on `PATH`. The original has to stay at `/usr/bin/diff`, or `BDIFF_ORIGINAL` names it. On a processor without AVX2 every call goes to the original.

## What it answers itself

- **Forms:** normal, `-u`, `-U`, `-c`, `-C`, `-e`, `-n`, `-y` with `-W`, `--left-column` and `--suppress-common-lines`, `-q`, `-s`
- **Folders:** `-r`, `-N`, `-P`, `-x`
- **What to ignore:** `-w`, `-b`, `-Z`, `-i`, `-B`, `--strip-trailing-cr`
- **The rest:** `-a`, `-d`, `-p`, `--label`, `--color`, standard input, pipes, binary files, missing last line feeds

## What goes to the original

A call goes there as a whole or not at all, and before anything is printed or read from a pipe:

- all other options, such as `-I`, `-F`, `-D`, `-E`, `-t`, `-T`, `-l`, `-X`, `-S`, `--from-file` and the `--*-format` ones, abbreviated long options, wrong calls, `--help` and `--version`
- `-B` with `-y`, `-p` without `-u` or `-c`, `--color` with other forms than normal and `-u`, and `--color=auto` on a terminal
- exclude patterns with `[`, `\` or `/`, and options with quotes or letters outside of ASCII
- languages other than English, locales with another order than bytes or English, and with `-u` or `-c` time zones written out with summer time, such as `CET-1CEST,M3.5.0,M10.5.0/3`
- in a UTF-8 locale `-y` and `-p` with folders and pipes, and with files where a letter outside of ASCII matters
- in an English locale folders with names that have letters outside of ASCII, or that differ only in case and punctuation and have a letter after a digit or `$`
- when memory runs out, because the original needs less in some cases

Without an original on the system, bdiff answers these with a right edit if it knows the options, and ends with 127 if it doesn't.

## Known differences

- Files over 4 GB that differ: two plain files go to the original. In folders or through a pipe the call ends with an error.
- When output and errors go to the same place, they can be mixed in another order.
- One pipe under two names (`diff -y - /dev/stdin`): the original itself answers now one way and now another.
- In an English locale a tree is read to its end before it is known that the original has to answer, and then takes longer than with the original alone: 2.1 instead of 1.4 seconds for 130,000 folders with one such name in the last of them.
- `BDIFF_ORIGINAL` can name a script. One that leads back to bdiff is passed over, but not when it hides where it leads, as in `exec "$(cat name)"`: the two then start each other without end.
- GNU's limit for very different files was not checked beyond 16 million lines.
- `diff -r` over a folder that both sides reach through a link takes 230 to 300 ms where GNU takes 9 to 25.
- `-e` needs one and a half times GNU's memory when a last line feed is missing.

## Speed

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Two small files: bdiff 0.3 ms, BusyBox 0.4 ms, Blood's own 0.5 ms, GNU 3.10 0.5 ms, GNU 3.12 0.5 ms, uutils 1.6 ms. 1 MB, 20 changes: bdiff 1.4 ms, GNU 3.10 4.0 ms, GNU 3.12 4.3 ms. 100 MB, the same: bdiff 13 ms, Blood's own 21 ms, git 22 ms, GNU 3.12 79 ms, GNU 3.10 83 ms, BusyBox 95 ms, toybox 129 ms, uutils 251 ms. 100 MB, 30 changes: bdiff 66 ms, Blood's own 72 ms, GNU 3.10 1.2 s, GNU 3.12 1.4 s. 100 MB, 30,000 changes: Blood's own 95 ms, bdiff 244 ms, GNU 3.10 1.5 s, GNU 3.12 2.1 s. 10,000 files, 100 changed: bdiff 21 ms, Blood's own 59 ms, GNU 3.12 75 ms, GNU 3.10 91 ms." width="760">
</picture>

Only programs that print the same edit. bdiff loses to the diff that comes with Blood when large files have many changes. For very different files it needs one and a half to three times GNU's processor time, spread over several processors: it wins when they are free, and loses on a busy machine. [All 15 rows with 7 rivals, memory and size](docs/numbers.md).

## Tests

```sh
test/fuzz.py 1 5000            # made-up calls, also through pipes; `folders` as third argument for trees
test/real.py https://github.com/nginx/nginx.git 20000 -- -u
test/small.py 6 3              # all pairs of files with up to 6 lines of 3 kinds
test/hard.sh                   # files made to break the short way for mostly equal files
test/streams.sh                # pipes, permissions, files being written to, and what can stand in the original's place
test/frequent.py               # the probes behind one of the rules
```

They compare with `/usr/bin/diff`, or with what `ORIGINAL` names. Results are only the same against 3.10.

## License

[MIT](LICENSE). [ORIGINS.md](ORIGINS.md) lists what was read, [THIRD-PARTY.md](THIRD-PARTY.md) what the program is linked with.
