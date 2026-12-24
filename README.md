<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bdiff" height="56">
</picture>

`diff` for Linux, written in [Blood](https://blood-lang.org): the same output as GNU diff 3.10, in less time. Calls that it isn't sure about go to the original.

An independent check found no wrong output in 64,000 real edits and 284,000 made-up ones.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Two small files: bdiff 0.3 ms, BusyBox 0.4 ms, Blood's own 0.5 ms, GNU 3.10 0.5 ms, GNU 3.12 0.5 ms, uutils 1.6 ms. 1 MB, 20 changes: bdiff 1.4 ms, GNU 3.10 4.0 ms, GNU 3.12 4.3 ms. 100 MB, the same: bdiff 13 ms, Blood's own 21 ms, git 22 ms, GNU 3.12 79 ms, GNU 3.10 83 ms, BusyBox 95 ms, toybox 129 ms, uutils 251 ms. 100 MB, 30 changes: bdiff 66 ms, Blood's own 72 ms, GNU 3.10 1.2 s, GNU 3.12 1.4 s. 100 MB, 30,000 changes: Blood's own 95 ms, bdiff 244 ms, GNU 3.10 1.5 s, GNU 3.12 2.1 s. 10,000 files, 100 changed: bdiff 21 ms, Blood's own 59 ms, GNU 3.12 75 ms, GNU 3.10 91 ms." width="760">
</picture>

Only programs that print the same edit. The diff that comes with Blood is ahead when large files have many changes. [All numbers](docs/numbers.md)

## Build

```sh
./build.sh        # needs Blood 0.0.20, clang 16 or newer, lld and musl-dev; makes out/diff
```

Put it in a folder that comes first on `PATH`, and leave the original in `/usr/bin`.

[In detail](docs/guide.md)

## License

[MIT](LICENSE). [ORIGINS.md](ORIGINS.md) lists what was read, [THIRD-PARTY.md](THIRD-PARTY.md) what the program is linked with.
