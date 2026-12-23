#!/bin/sh
# Build out/diff, a static program for x86-64 Linux. Needs Blood 0.0.19, clang 16 or newer, lld and musl-dev.
set -eu
cd "$(dirname "$0")"; mkdir -p out
blood build bdiff.main --target x86_64-linux-musl -o out/diff
