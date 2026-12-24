<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bdiff" height="56">
</picture>

`diff` for Linux, written in [Blood](https://blood-lang.org): the same output as GNU diff 3.10, in less time. Calls that it isn't sure about go to the original.

An independent check found no wrong output in 64,000 real edits and 284,000 made-up ones.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Two small files: bdiff 0.2 ms, BusyBox 0.2 ms, Blood's own 0.5 ms, GNU 3.10 0.5 ms, GNU 3.12 0.6 ms, uutils 1.5 ms. 1 MB, 20 changes: bdiff 1.0 ms, GNU 3.10 3.9 ms, GNU 3.12 4.0 ms. 1 MB, 1,500 changes: bdiff 2.4 ms, Blood's own 2.4 ms, GNU 3.10 4.8 ms, GNU 3.12 5.0 ms. 100 MB, 30 changes: bdiff 29 ms, Blood's own 55 ms, GNU 3.10 999 ms, GNU 3.12 1.1 s. 100 MB, 30,000 changes: Blood's own 95 ms, bdiff 179 ms, GNU 3.10 1.2 s, GNU 3.12 1.4 s. 10,000 files, 100 changed: bdiff 38 ms, Blood's own 65 ms, GNU 3.12 76 ms, GNU 3.10 83 ms." width="760">
</picture>

Only programs that print the same edit. The diff that comes with Blood is ahead when large files have many changes, or when most lines are the same few. [All numbers](docs/numbers.md)

## Build

```sh
./build.sh        # needs Blood 0.0.22, clang 16 or newer, lld and musl-dev; makes out/diff
```

Put it in a folder that comes first on `PATH`, and leave the original in `/usr/bin`.

[In detail](docs/guide.md)

## License

[MIT](LICENSE). [ORIGINS.md](ORIGINS.md) lists what was read, [THIRD-PARTY.md](THIRD-PARTY.md) what the program is linked with.
