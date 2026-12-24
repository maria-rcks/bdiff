<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bdiff" height="56">
</picture>

`diff` for Linux, written in [Blood](https://blood-lang.org): the same output as GNU diff 3.10, in less time. Calls that it isn't sure about go to the original.

An independent check found no wrong output in 64,000 real edits and 284,000 made-up ones.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Two small files: bdiff 0.6 ms, BusyBox 0.6 ms, Blood's own 1.2 ms, GNU 3.10 1.4 ms, GNU 3.12 1.5 ms, uutils 3.2 ms. 1 MB, 20 changes: bdiff 2.4 ms, GNU 3.10 9.2 ms, GNU 3.12 9.5 ms. 1 MB, 1,500 changes: bdiff 4.5 ms, Blood's own 5.0 ms, GNU 3.10 11 ms, GNU 3.12 11 ms. 100 MB, 30 changes: bdiff 85 ms, Blood's own 88 ms, GNU 3.10 1.9 s, GNU 3.12 2.0 s. 100 MB, 30,000 changes: Blood's own 139 ms, bdiff 348 ms, GNU 3.10 2.2 s, GNU 3.12 2.3 s. 10,000 files, 100 changed: bdiff 41 ms, Blood's own 160 ms, GNU 3.12 171 ms, GNU 3.10 186 ms." width="760">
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
