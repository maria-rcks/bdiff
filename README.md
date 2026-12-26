<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bdiff" height="56">
</picture>

`diff` for Linux, written in [Blood](https://blood-lang.org). It aims to reproduce GNU diff 3.10 edits and runs supported comparisons without GNU diff. See the [guide](docs/guide.md) for supported options and known differences.

An independent check found no wrong output in 64,000 real edits and 284,000 made-up ones.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Two small files: bdiff 0.3 ms, BusyBox 0.3 ms, Blood's own 0.6 ms, GNU 3.10 0.7 ms, GNU 3.12 0.8 ms, uutils 1.8 ms. 1 MB, 20 changes: bdiff 1.3 ms, GNU 3.10 4.5 ms, GNU 3.12 4.7 ms. 1 MB, 1,500 changes: Blood's own 3.1 ms, bdiff 3.2 ms, GNU 3.10 6.3 ms, GNU 3.12 7.2 ms. 100 MB, 30 changes: bdiff 26 ms, Blood's own 60 ms, GNU 3.10 1.1 s, GNU 3.12 1.3 s. 100 MB, 30,000 changes: Blood's own 106 ms, bdiff 254 ms, GNU 3.10 1.5 s, GNU 3.12 1.7 s. 10,000 files, 100 changed: bdiff 38 ms, Blood's own 69 ms, GNU 3.12 80 ms, GNU 3.10 91 ms." width="760">
</picture>

Only programs that print the same edit. The diff that comes with Blood is ahead when large files have many changes, or when most lines are the same few. [All numbers](docs/numbers.md)

## Build

```sh
./build.sh        # needs Blood 0.0.22, clang 16 or newer, lld and musl-dev; makes out/diff
```

Run `out/diff` directly or put its folder first on `PATH`. Keep GNU diff installed for unsupported options such as `-I`. bdiff finds it automatically. Set `BDIFF_ORIGINAL` to an absolute path to try that program first, or use `BDIFF_ORIGINAL= out/diff -u a b` to disable fallback.

[In detail](docs/guide.md)

## License

[MIT](LICENSE). [ORIGINS.md](ORIGINS.md) lists what was read, [THIRD-PARTY.md](THIRD-PARTY.md) what the program is linked with.
