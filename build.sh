#!/bin/sh
# Builds out/diff, a static program for Linux on x86-64-v3 processors. `build.sh diff3` builds out/diff3, `build.sh sdiff` out/sdiff.
# Needs Blood 0.0.30, clang 16 or newer, lld and musl-dev. MUSL names the folder with musl's libc.a.
set -eu
cd "$(dirname "$0")"
musl=${MUSL:-/usr/lib/x86_64-linux-musl}
name=${1:-diff}
# These two start without asking for an original to hand over to on an older processor.
case $name in diff) main=bdiff.main start=kit_start;; diff3) main=bdiff.three.main start=_start;; sdiff) main=bdiff.pair.main start=_start;; *) echo "build.sh [diff|diff3|sdiff]" >&2; exit 2;; esac
rm -rf out/ir; mkdir -p out
blood build $main --target x86_64-linux-musl --emit ir -o out/ir
# The runtime would put /dev/null in the place of a closed standard stream. A closed one has to stay an error, as in GNU's.
[ "$(cat out/ir/*.ll | grep -c '^  call void @__blood_reserve_stdio_fds()$')" = 1 ] || { echo "the runtime starts in another way; check build.sh" >&2; exit 1; }
sed -i '/^  call void @__blood_reserve_stdio_fds()$/d' out/ir/*.ll
# When memory runs out the original takes over, or says so: src/memory.c has the runtime's function for that.
grep -q '^define hidden void @__blood_trap_arena_out_of_memory(' out/ir/*.ll || { echo "the runtime ends in another way without memory; check build.sh" >&2; exit 1; }
sed -i 's/^define hidden void @__blood_trap_arena_out_of_memory(\(.*\)$/declare hidden void @__blood_trap_arena_out_of_memory(ptr) cold noreturn nounwind\ndefine hidden void @bdiff_unused_trap(\1/' out/ir/*.ll
# A cleared block comes from calloc, which knows when the system's memory is clear already. The runtime does it by
# hand, on one thread, when its block cache is off (0x20000000), as it is here: src/memory.c.
n=$(cat out/ir/*.ll | awk '/^define hidden.*std\.rt\.buf_alloc_zeroed_buf_aligned/ { in_it = 1 } in_it && / = and i64 %r_[0-9]*, 1610612737$/ { n++ } /^}/ { in_it = 0 } END { print n + 0 }')
[ "$n" = 1 ] || { echo "the runtime clears memory in another way; check build.sh" >&2; exit 1; }
sed -i '/^define hidden.*std\.rt\.buf_alloc_zeroed_buf_aligned/,/^}/s/\( = and i64 %r_[0-9]*\), 1610612737$/\1, 1073741825/' out/ir/*.ll
flags="--target=x86_64-linux-musl -O2 -march=x86-64-v3 -ffunction-sections -fdata-sections -Wno-override-module"
# Gate functions run before AVX2 is verified; pin only bdiff.gate.* and its C entries to baseline x86-64.
for f in out/ir/*.ll; do
  if grep -qE '^define .*@(bdiff_(hand_over_argv|has_original|become)|blood\$bdiff_bdiff\.gate\.)' "$f"; then
    sed -i -E       -e 's/^attributes #0 = (.*)"target-cpu"="x86-64-v3"(.*)$/attributes #0 = \1"target-cpu"="x86-64-v3"\2\nattributes #9 = \1"target-cpu"="x86-64" "target-features"="-avx,-avx2,-bmi,-bmi2,-fma,-f16c,-movbe"\2/'       -e '/^define .*@(bdiff_(hand_over_argv|has_original|become)|blood\$bdiff_bdiff\.gate\.)/s/ #0 \{$/ #9 {/'       "$f"
  fi
done
printf '%s\n' out/ir/*.ll | xargs -P 8 -I{} sh -c '
  f="$1"; flags="$2"
  if grep -qE "^define .*@bdiff_(memcpy|memmove_overlap|memset|memcmp)\(" "$f"; then
    clang $flags -flto -fno-builtin -c "$f" -o "$f.o"
  else
    clang $flags -flto -c "$f" -o "$f.o"
  fi
' _ {} "$flags"
clang $flags -flto -c src/start.c -o out/ir/start.o
clang $flags -flto -fno-builtin -c src/memory.c -o out/ir/memory.o
[ $name != sdiff ] || clang $flags -flto -c src/sdiff.c -o out/ir/sdiff.o
# for every x86-64, because it finds out what the processor can do
clang --target=x86_64-linux-musl -O2 -march=x86-64 -ffreestanding -fno-builtin -fno-vectorize -fno-slp-vectorize -fcf-protection=none -c src/gate.c -o out/ir/gate.o
# What small calls run comes first and close together, as src/order.txt lists it: a start then needs few pages of the
# program. The compiler ends names with a sum, so each is looked up without it. An old list only costs time.
grep -hoE '^define[^@]*@"?[^"(]+' out/ir/*.ll | sed 's/.*@"\?//' | sort -u | awk '{ n = $0; sub(/[_$][0-9a-f]+$/, "", n) } NR == FNR { full[n] = full[n] $0 "\n"; next } { if ($0 in full) printf "%s", full[$0]; else print }' - src/order.txt > out/ir/order
clang --target=x86_64-linux-musl -O2 -march=x86-64-v3 -flto -fuse-ld=lld -static -nostdlib -Wl,-e,$start,--gc-sections,--icf=all,-s,-z,norelro,-z,noseparate-code,--build-id=none,--symbol-ordering-file=out/ir/order,--no-warn-symbol-ordering \
  "$musl/crt1.o" out/ir/*.o "$musl/libc.a" -o out/$name
if [ "${MEMORY_CHECK:-}" = 1 ]; then
  clang $flags -fno-builtin -Dmain=__wrap_main -c test/memory.c -o out/ir/check.o
  clang $flags -flto -fuse-ld=lld -static -nostdlib -Wl,--wrap=main,--gc-sections \
    "$musl/crt1.o" out/ir/*.o "$musl/libc.a" -o out/memory
fi
rm -rf out/ir
# the mark by which our tools know each other has to be where they look
head -c 1024 out/$name | grep -aq blood-tool || { echo "the mark isn't at the beginning of the program" >&2; rm out/$name; exit 1; }
