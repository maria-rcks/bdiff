#!/bin/sh
# test/hard.py with the program as it is, and with builds that keep only 1 and 3 lines around a change.
# usage: test/hard.sh [SEEDS]     ORIGINAL names GNU diff
set -eu
cd "$(dirname "$0")/.."
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
for kept in 1 3; do
  mkdir "$t/$kept"; cp -r src package.blood build.sh "$t/$kept"
  sed -i "s/^const KEPT: u64 = .*/const KEPT: u64 = $kept/" "$t/$kept/src/brief.blood"
  "$t/$kept/build.sh" >/dev/null
done
for s in ${1:-1 2 3 4}; do for d in out/diff "$t/1/out/diff" "$t/3/out/diff"; do echo "$d $s"; done; done |
  xargs -P 8 -L 1 sh -c 'DIFF=$0 python3 test/hard.py $1'
