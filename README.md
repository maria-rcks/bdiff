# bdiff

GNU `diff` for Linux, rewritten in [Blood](https://blood-lang.org): the same edits, output, messages and exit codes, in less time.

It is checked against GNU diffutils 3.10 as Debian 13 ships it. Early work, for x86-64 only. `patch`, `diff3` and `sdiff` are to follow.

## The same edit as GNU

Two files usually have many shortest edits, and GNU diff picks a certain one. bdiff picks the same one. On more than 489,000 different edits from the histories of ten projects (CPython, curl, Deno, Django, Go, nginx, PostgreSQL, Rails, React and Tokio) no output differed. 148,282 of them come from four projects that were not looked at before the rules were final.

How that works was found out by asking GNU diff, not by reading its source: [docs/choices.md](docs/choices.md).

## Build

You need Blood 0.0.19, clang 16 or newer, lld and musl-dev.

```sh
./build.sh        # makes out/diff
```

Put it in a folder that comes first on `PATH`. The original has to stay at `/usr/bin/diff`, or `BDIFF_ORIGINAL` names it. The processor needs AVX2 (x86-64-v3).

## What it answers itself

- **Forms:** normal, `-u`, `-U`, `-c`, `-C`, `-e`, `-n`, `-y` with `-W`, `--left-column` and `--suppress-common-lines`, `-q`, `-s`
- **Folders:** `-r`, `-N`, `-P`, `-x`
- **What to ignore:** `-w`, `-b`, `-Z`, `-i`, `-B`, `--strip-trailing-cr`
- **The rest:** `-a`, `-d`, `-p`, `--label`, `--color`, standard input, pipes, binary files, missing last line feeds

These go to the original:

- all other options, such as `-I`, `-F`, `-D`, `-E`, `-t`, `-T`, `-l`, `-X`, `-S`, `--from-file` and the `--*-format` ones, abbreviated long options, wrong calls, `--help` and `--version`
- `-B` with `-e`, `-n` or `-y`, `-p` without `-u` or `-c`, `--color` with other forms than normal and `-u`, and `--color=auto` on a terminal
- exclude patterns with `[`, `\` or `/`, and options with quotes or letters outside of ASCII
- languages other than English, and locales with another order than bytes or English
- in a UTF-8 locale, `-y` with letters outside of ASCII, and `-p` where such a letter begins a line
- files over 2 GB, unless they are the same or `-q` is enough
- `-w`, `-b` or `-Z` with context, when neither file ends in a line feed

Files that can be read only once, such as pipes and standard input, go there before they are read: with `-w`, `-b` or `-Z` and context, and in a UTF-8 locale with `-y` and `-p`.

In English locales a folder goes to the original when its names have letters outside of ASCII, or differ only in case and punctuation and have a letter after a digit or `$`. The rest of the tree doesn't, unless there are links in it. Without an original on the system, bdiff answers these with a correct edit if it knows the options.

Known differences: when output and errors go to the same place, they can be mixed in another order. GNU's limit for very different files was not checked beyond 16 million lines. A pipe with more than 2 GB that differs ends with an error, and so does a file that is cut off while it is compared with a pipe.

## Speed

Median times against the original and the best of all rivals that print the same edit:

| | bdiff | GNU 3.10 | best rival |
|---|---|---|---|
| two small files, `-u` | **0.58 ms** | 1.33 ms | 1.02 ms, BusyBox |
| 100 KB, 12 changes, `-u` | **1.1 ms** | 2.1 ms | 1.9 ms, GNU 3.12 |
| 1 MB, 20 changes, `-u` | **1.4 ms** | 6.6 ms | 6.3 ms, GNU 3.12 |
| 1 MB, 1,500 changes, `-u` | 4.4 ms | 9.5 ms | **4.1 ms**, Blood's bdiff |
| 100 MB, the same | **22 ms** | 157 ms | 34 ms, git |
| 100 MB, 30 changes, `-u` | **28 ms** | 1.3 s | 89 ms, Blood's bdiff |
| 100 MB, 30,000 changes, `-u` | 217 ms | 1.7 s | **111 ms**, Blood's bdiff |
| 10,000 files, 100 changed, `-ru` | **33 ms** | 116 ms | 102 ms, GNU 3.12 |

[All 15 rows with 7 rivals, memory and size](docs/numbers.md).

## Tests

```sh
test/fuzz.py 1 5000            # made-up calls, also through pipes; `folders` as third argument for trees
test/real.py https://github.com/nginx/nginx.git 20000 -- -u
test/small.py 6 3              # all pairs of files with up to 6 lines of 3 kinds
test/hard.sh                   # files made to break the short way for mostly equal files
test/streams.sh                # pipes, full disks, closed files, permissions
test/frequent.py               # the probes behind one of the rules
```

They compare with `/usr/bin/diff`, or with what `ORIGINAL` names. Results are only the same against 3.10.

## License

[MIT](LICENSE). [ORIGINS.md](ORIGINS.md) lists what was read, [THIRD-PARTY.md](THIRD-PARTY.md) what the program is linked with.
