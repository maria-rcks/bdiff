# diff3

`out/diff3` compares three files and merges them as GNU diff3 3.10 does: the same output, messages and exit codes. It is one static program. GNU's starts `diff` twice, this one compares by itself.

```sh
./build.sh diff3
out/diff3 mine old yours           # what differs, and in which of the three
out/diff3 -m mine old yours        # the merged file, conflicts between marks
out/diff3 -e mine old yours        # a script for `ed` that brings the changes from old to yours into mine
```

It takes all options of GNU diff3: `-A`, `-e`, `-E`, `-3`, `-x`, `-X`, `-m`, `-i`, `-a`, `-T`, `-L`, `--strip-trailing-cr`, `--help` and `--version`, long names also shortened. `diff3 --help` explains them. It ends with 0, with 1 after conflicts and with 2 after trouble.

It needs an x86-64-v3 processor, as `patch` does, and never calls another program.

## Differences

- `--diff-program` takes only `diff` or a path that ends in `/diff`, and then does nothing, because the comparison is built in. Any other program is refused with exit code 2.
- `--help` and `--version` have their own words.
- Files above 4 GB are refused.

## How GNU's rules were found

From the manual and by asking GNU diff3 3.10, never from its source. What the manual doesn't say:

- Each side is compared with a common file, as `diff --horizon-lines=100` does it. That is the third file for the plain listing and the old one for everything else, or the other of these two when the usual one is standard input.
- Changes that touch the same lines of the common file, or lines next to each other, become one block.
- In scripts for `ed` a missing line end at the very end is no difference between the sides. With `-m` it is one.
- `-X` prints the same as `-x`.

## Tests

`test/fuzz.py 1 5000 three` makes up three files and a call and compares output, errors and exit code with `/usr/bin/diff3`.
