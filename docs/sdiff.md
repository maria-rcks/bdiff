# sdiff

`out/sdiff` shows two files side by side and merges them by asking, as GNU sdiff 3.10 does: the same output, questions, messages and exit codes.

```sh
./build.sh sdiff
out/sdiff old new                  # as diff -y
out/sdiff -o merged old new        # asks for each difference and writes the result to merged
```

It takes all options of GNU sdiff, long names also shortened. `sdiff --help` explains them. It ends with 0 for equal files, with 1 for differences and with 2 after trouble or `q`.

## Without -o

It is `diff -y` in the same program, with the same rules and the same gaps. What [diff leaves to the original](guide.md#what-goes-to-the-original), such as `-H` and some `-I` expressions, goes to GNU diff here too. Without one it is refused with exit code 2.

## With -o

After each difference it asks with `%`. An answer is a line:

| Answer | Takes |
|---|---|
| `l` or `1`, `r` or `2` | the left or the right side |
| `el` or `e1`, `er` or `e2`, `eb`, `ed` | one side, both, or both with a head, after editing |
| `e` | what is written into an empty file |
| `s`, `v` | leaves common lines out from now on, or prints them again |
| `q` | nothing more, and ends with 2 |

The editor is what `EDITOR` names, or `ed`. It is the only program that is ever started. Its file is made in `TMPDIR` or `/tmp`, readable for the owner only, and removed again, also when a signal ends sdiff.

Nothing goes to GNU diff with `-o`. What diff would leave to the original is refused with exit code 2.

As with GNU sdiff, the output file is emptied before the two files are read. Don't name one of them as the output.

## Differences

- `--diff-program` takes only `diff` or a path that ends in `/diff`, and then does nothing, because the comparison is built in.
- `--help` and `--version` have their own words.
- GNU sdiff loses count when the last line of the left file has no line end and is the same as the right one but for what an option ignores. It then prints its own marks, such as `c0,1`, or a row as an error, and ends with 2. This one goes on.
- When two equal files don't fit on a full disk, GNU sdiff can end with 0 although nothing was printed. This one ends with 2.
- It needs an x86-64-v3 processor.

Found out from the manual and by asking GNU sdiff 3.10, never from its source.

## Tests

`test/fuzz.py 1 5000 pair` makes up two files, a call and answers, and compares output, questions, errors, the written file and the exit code with `/usr/bin/sdiff`.
