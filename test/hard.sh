#!/bin/bash
# test/hard.py with the program as it is and with builds in which a weakness would show:
#   1, 3    keep only that many lines around a change
#   weak    has hashes that are often the same for different lines, so only the checks at the end
#           keep it from printing wrong edits
#   bites   gets no more than 4 KB from the system at once, as on some network file systems
#   long    never takes the short way, also with made-up calls of test/fuzz.py
#   gaps    has threads that each read only half of their part of a large file
#   many    takes every way that is meant for large files also for the smallest: threads, shared searches
#   both    the same with hashes that are often the same
#   slow    waits after mapping large files, so that they can be cut off at that moment
# usage: test/hard.sh [SEEDS]     ORIGINAL names GNU diff
set -eu
cd "$(dirname "$0")/.."
export ORIGINAL=${ORIGINAL:-/usr/bin/diff}
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
build() { # NAME (CHANGE FILE)...
  local d=$t/$1; shift; mkdir "$d"; cp -r src package.blood build.sh "$d"
  while [ $# -gt 0 ]; do sed -i "$1" "$d/src/$2"; ! cmp -s "$d/src/$2" "src/$2"; shift 2; done
  "$d/build.sh" > /dev/null
}
build 1 's/^const KEPT: u64 = .*/const KEPT: u64 = 1/' brief.blood &
build 3 's/^const KEPT: u64 = .*/const KEPT: u64 = 3/' brief.blood &
build weak 's/^fn hash(text: \[u8\], from: u64, to: u64) -> u64 {$/fn hash(text: [u8], from: u64, to: u64) -> u64 { full_hash(text, from, to) \& 0x300000003 }\n@inline(always)\n@overflow(wrap)\nfn full_hash(text: [u8], from: u64, to: u64) -> u64 {/' edit.blood 's/^const KEPT: u64 = .*/const KEPT: u64 = 1/' brief.blood &
build bites '$ a #include <sys/syscall.h>\n#include <unistd.h>\nssize_t read(int fd, void *to, size_t n) { return syscall(SYS_read, fd, to, n > 4096 ? 4096 : n); }' start.c 's/SYS_PREAD64, fd, to, want, at/SYS_PREAD64, fd, to, if want > 4096u64 { 4096u64 } else { want }, at/' start.blood &
build long 's/^    if compare_short(.*//' edit.blood &
small="s/^const LARGE: u64 = .*/const LARGE: u64 = 64/; s/^const PIECE: u64 = .*/const PIECE: u64 = 32/; s/^const MANY: u64 = .*/const MANY: u64 = 4/; s/^const PORTION: u64 = .*/const PORTION: u64 = 3/; s/^const PAGE: u64 = .*/const PAGE: u64 = 5/; s/^const SHARE: i64 = .*/const SHARE: i64 = 3/; s/^const BLOCK: i64 = .*/const BLOCK: i64 = 4/; s/^const DEEP: i64 = .*/const DEEP: i64 = 4/"
sames=$(sed -n "/^build weak/s/^build weak '\(.*\)' edit.blood 's.*/\1/p" test/hard.sh)
build many 's/^    if compare_short(.*//' edit.blood "$small" edit.blood 's/^const MANY: u64 = .*/const MANY: u64 = 1/; s/^const PART: u64 = .*/const PART: u64 = 300/; s/^const ROUND: u64 = .*/const ROUND: u64 = 900/' print.blood &
build both 's/^    if compare_short(.*//' edit.blood "$small" edit.blood "$sames" edit.blood 's/^const MANY: u64 = .*/const MANY: u64 = 1/; s/^const PART: u64 = .*/const PART: u64 = 300/; s/^const ROUND: u64 = .*/const ROUND: u64 = 900/' print.blood &
build gaps 's/t.want - t.got, t.at/if t.got != 0u64 { 0u64 } else { t.want \/ 2u64 }, t.at/' start.blood &
build slow 's/^    let same: Option<bool> = if ma.len/    { let t = std.perf.now_ns(); while std.perf.now_ns() - t < 1000000000 {} }\n&/' files.blood &
for j in $(jobs -p); do wait $j; done
bad=0; seeds=${1:-1 2 3 4}
seq -f 'line %.0f' 4000000 > "$t/g1"; sed 's/77777$/x/' "$t/g1" > "$t/g2"
if cmp -s <("$ORIGINAL" "$t/g1" "$t/g2") <("$t/gaps/out/diff" "$t/g1" "$t/g2"); then echo "gaps between the threads: the same"; else echo "DIFFERENT: gaps between the threads"; bad=1; fi
# cut off at the end of a page, so that the system steps in: the original starts afresh, but not once something was printed
mkdir "$t/x" "$t/y"; ln -s nowhere "$t/x/1"; ln -s nowhere "$t/y/1"
for case in "1 $t/x/2 $t/y/2" "2 -r $t/x $t/y"; do
  set -- $case; want=$1; shift
  seq 1000000 > "$t/x/2"; cp "$t/x/2" "$t/y/2"
  BDIFF_ORIGINAL=$ORIGINAL "$t/slow/out/diff" "$@" > "$t/out" 2> "$t/err" & p=$!
  sleep 0.5; truncate -s 4915200 "$t/y/2"; s=0; wait $p || s=$?
  # afresh would say everything twice
  [ $want = 1 ] || [ "$(grep -c "No such file" "$t/err")" = 2 ] || s="$s, and complaints: $(wc -l < "$t/err")"
  if [ "$s" = $want ]; then echo "a file cut off: exit $s"; else echo "DIFFERENT: a file cut off, diff $*: exit $s"; bad=1; fi
done
for s in $seeds; do for d in out/diff "$t/1/out/diff" "$t/3/out/diff" "$t/weak/out/diff" "$t/bites/out/diff" "$t/long/out/diff" "$t/many/out/diff" "$t/both/out/diff"; do echo "$d $s"; done; echo "fuzz $s"; echo "fuzzmany $s"; done |
  t=$t xargs -P 8 -L 1 sh -c '[ $0 != fuzzmany ] || { DIFF=$t/many/out/diff exec python3 test/fuzz.py 7$1 1500 files; }; [ $0 != fuzz ] || { DIFF=$t/long/out/diff exec python3 test/fuzz.py $1 1500 files; }; case $0 in */weak/*|*/both/*) export VALID=1;; esac; DIFF=$0 python3 test/hard.py $1 || exit 1' || bad=1
exit $bad
