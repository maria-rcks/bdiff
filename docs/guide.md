# bdiff in detail

A standalone Linux `diff` written in [Blood](https://blood-lang.org), with optional fallback to GNU diff 3.10.

It is checked against GNU diffutils 3.10 as Debian 13 ships it. An independent check of 4956ea7 found no wrong output and no wrong exit code in 64,000 real edits, about 284,000 made-up pairs and more than 150,000 folders. For x86-64 only. `patch`, `diff3` and `sdiff` are to follow.

## The same edit as GNU

Two files usually have many shortest edits, and GNU diff picks a certain one. bdiff picks the same one. In samples from the histories of 14 projects, hundreds of thousands of edits, no output differed any more once the rules were complete. The last rule was missing until the independent check: with `-w`, `-b`, `-Z` or `-i`, 3 of 90,000 edits had come out differently. [docs/choices.md](choices.md) has the counts.

How GNU diff picks was found out by asking it, not by reading its source.

## Build

You need Blood 0.0.22, clang 16 or newer, lld and musl-dev.

```sh
./build.sh        # makes out/diff
```

Run `out/diff` on x86-64-v3. It never searches for another diff. To opt into GNU compatibility, use an absolute path, for example `BDIFF_ORIGINAL=/usr/bin/diff out/diff -I pattern a b`.

## Native support

- Output includes normal, unified (`-u`, `-U`), context (`-c`, `-C`), numeric context (`-u1`), `-p`, `-e`, `-f`, `-n`, `-q` and `-s`. Side by side (`-y`) supports `-W`, `-B`, `--left-column` and `--suppress-common-lines`.
- Formatting includes `-t`, `-T`, `--tabsize`, `--suppress-blank-empty`, `--label` and color for normal and unified output.
- Compare directories with `-r`, `-N`, `-P`, `-x` and `-S`. Use `--from-file` or `--to-file` to compare a fixed operand with each of the others.
- Comparison options include `-a`, `-d`, `-w`, `-b`, `-Z`, `-i`, `-B` and `--strip-trailing-cr`. Standard input, pipes, binary files and missing final line feeds are supported.

## Optional fallback

With `BDIFF_ORIGINAL` set, bdiff can restart the whole command before writing output or consuming stream input. It cannot restart after an earlier pair has done so. These cases may use the configured program.

- unsupported options such as `-I`, `-F`, `-D`, `-E`, `-l`, `-X`, `--horizon-lines` and custom formats, abbreviated long options, invalid calls, help and version requests
- expansion beyond 65,536 columns per tab, a fixed standard input against multiple files, most color combinations outside normal and unified output, automatic color on a terminal
- exclude patterns with `[`, `\` or `/`, and `-S` outside byte order
- languages other than English, locales with another order than bytes or English, and with `-u` or `-c` time zones written out with summer time, such as `CET-1CEST,M3.5.0,M10.5.0/3`
- in a UTF-8 locale `-y` and `-p` with folders and pipes, and with files where a letter outside of ASCII matters
- in an English locale folders with names that have letters outside of ASCII, or that differ only in case and punctuation and have a letter after a digit or `$`
- when memory runs out, because the original needs less in some cases

Standalone `--help` and `--version` identify bdiff's interface. Invalid or unsupported arguments exit 2. A configured fallback that cannot run for those arguments exits 127. A processor lacking the required features needs the fallback or the program exits 127.

## Known differences

- Without fallback, locale-sensitive output can differ in language, directory order, character widths, function names and timestamps. Use `LC_ALL=C TZ=UTC` for predictable byte order and dates.
- Differing text files over 4,000,000,000 bytes need the fallback. In folders, on streams or without fallback, bdiff reports an error.
- When output and errors go to the same place, they can be mixed in another order.
- One pipe under two names (`diff -y - /dev/stdin`): the original itself answers now one way and now another.
- In an English locale a tree is read to its end before it is known that the original has to answer, and then takes longer than with the original alone: 2.1 instead of 1.4 seconds for 130,000 folders with one such name in the last of them.
- `BDIFF_ORIGINAL` can name a script. One that leads back to bdiff is passed over, but not when it hides where it leads, as in `exec "$(cat name)"`: the two then start each other without end.
- GNU's limit for very different files was not checked beyond 16 million lines.
- `diff -r` over a folder that both sides reach through a link takes 230 to 300 ms where GNU takes 9 to 25.
- `-e` needs one and a half times GNU's memory when a last line feed is missing.

## Speed

Only programs that print the same edit. On a machine that has to fetch memory from its host, bdiff loses to the diff that comes with Blood when large files have many changes. For very different files it needs one and a half to three times GNU's processor time, spread over several processors: it wins when they are free, and loses on a busy machine. [All 15 rows with 7 rivals, memory and size](numbers.md).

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
