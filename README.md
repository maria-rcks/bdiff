<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="bdiff" height="56">
</picture>

`diff` for Linux, written in [Blood](https://blood-lang.org): the same output as GNU diff 3.10, in less time. Calls that it isn't sure about go to the original.

An independent check found no wrong output in 64,000 real edits and 284,000 made-up ones.

## How much faster

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Two small files: bdiff 0.2 ms, BusyBox 0.4 ms, Blood's own 0.5 ms, GNU 3.10 0.5 ms, GNU 3.12 0.5 ms. 1 MB, 20 changes: bdiff 1.1 ms, GNU 3.10 3.9 ms, GNU 3.12 3.9 ms. 1 MB, 1,500 changes: bdiff 2.2 ms, Blood's own 2.4 ms, GNU 3.10 4.3 ms, GNU 3.12 4.5 ms. 100 MB, 30 changes: bdiff 36 ms, Blood's own 81 ms, GNU 3.10 972 ms, GNU 3.12 1.1 s. 100 MB, 30,000 changes: bdiff 120 ms, Blood's own 121 ms, GNU 3.10 1.3 s, GNU 3.12 1.3 s. 10,000 files, 100 changed: bdiff 22 ms, Blood's own 61 ms, GNU 3.12 68 ms, GNU 3.10 78 ms." width="760">
</picture>

Only programs that print the same edit. Blood's own bdiff is ahead when two 100 MB files are identical (14 ms vs 17 ms), and level when 100 MB files have 30,000 changes (120 ms vs 121 ms). [All numbers](docs/numbers.md)

## Build

```sh
./build.sh        # needs Blood 0.0.30, clang 16 or newer, lld and musl-dev; makes out/diff
./build.sh diff3  # makes out/diff3
./build.sh sdiff  # makes out/sdiff
./build-patch.sh  # same tools, builds out/patch independently
```

Put `diff` in a folder that comes first on `PATH`. Keep GNU diff in `/usr/bin` for optional fallback. Without it, unsupported comparisons report an error and exit with status 2. Run `diff --help` for native options.

`out/patch` is [patch](docs/patch.md): it applies unified, context, normal and git diffs and `ed` scripts as GNU patch 2.8 does, and never calls another program.

`out/diff3` is [diff3](docs/diff3.md): it compares and merges three files as GNU diff3 3.10 does, and never calls another program either.

`out/sdiff` is [sdiff](docs/sdiff.md): it shows two files side by side and merges them by asking, as GNU sdiff 3.10 does.

[In detail](docs/guide.md)

## License

[MIT](LICENSE). [ORIGINS.md](ORIGINS.md) lists what was read, [THIRD-PARTY.md](THIRD-PARTY.md) what the program is linked with.
