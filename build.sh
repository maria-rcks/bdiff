#!/bin/sh
# Builds out/diff, a static program for Linux on x86-64-v3 processors.
# Needs Blood 0.0.22, clang 16 or newer, lld and musl-dev. MUSL names the folder with musl's libc.a.
set -eu
cd "$(dirname "$0")"
musl=${MUSL:-/usr/lib/x86_64-linux-musl}
rm -rf out/ir; mkdir -p out
blood build bdiff.main --target x86_64-linux-musl --emit ir -o out/ir
# Route allocation failures through src/memory.c for a diagnostic or an explicit fallback.
grep -q '^define hidden void @__blood_trap_arena_out_of_memory(' out/ir/*.ll || { echo "the runtime ends in another way without memory; check build.sh" >&2; exit 1; }
sed -i 's/^define hidden void @__blood_trap_arena_out_of_memory(\(.*\)$/declare hidden void @__blood_trap_arena_out_of_memory(ptr) cold noreturn nounwind\ndefine hidden void @bdiff_unused_trap(\1/' out/ir/*.ll
# A cleared block comes from calloc, which knows when the system's memory is clear already. The runtime does it by
# hand, on one thread, when its block cache is off (0x20000000), as it is here: src/memory.c.
n=$(cat out/ir/*.ll | awk '/^define hidden.*std\.rt\.buf_alloc_zeroed_buf_aligned/ { in_it = 1 } in_it && / = and i64 %r_[0-9]*, 1610612737$/ { n++ } /^}/ { in_it = 0 } END { print n + 0 }')
[ "$n" = 1 ] || { echo "the runtime clears memory in another way; check build.sh" >&2; exit 1; }
sed -i '/^define hidden.*std\.rt\.buf_alloc_zeroed_buf_aligned/,/^}/s/\( = and i64 %r_[0-9]*\), 1610612737$/\1, 1073741825/' out/ir/*.ll
# Keep full loop optimizations in the comparison and output code. Prefer compact
# code elsewhere, including the runtime. Only change function alignment, never data.
sed -i '/^define /{ /bdiff\.edit\.\|bdiff\.print\.\|std\.bytes\./!{ s/) align 64 #0/) align 16 #0/; s/ #0 / minsize optsize #0 /; }; }' out/ir/*.ll
flags="--target=x86_64-linux-musl -O2 -march=x86-64-v3 -ffunction-sections -fdata-sections -Wno-override-module"
printf '%s\n' out/ir/*.ll | xargs -P 8 -I{} clang $flags -flto -c {} -o {}.o
clang $flags -flto -c src/start.c -o out/ir/start.o
clang $flags -fno-builtin -c src/memory.c -o out/ir/memory.o
# for every x86-64, because it finds out what the processor can do
clang --target=x86_64-linux-musl -O2 -march=x86-64 -ffreestanding -fno-builtin -fno-vectorize -fno-slp-vectorize -fcf-protection=none -c src/gate.c -o out/ir/gate.o
# What small calls run comes first and close together, as src/order.txt lists it: a start then needs few pages of the
# program. The compiler ends names with a sum, so each is looked up without it. An old list only costs time.
grep -hoE '^define[^@]*@"?[^"(]+' out/ir/*.ll | sed 's/.*@"\?//' | sort -u | awk '{ n = $0; sub(/[_$][0-9a-f]+$/, "", n) } NR == FNR { full[n] = full[n] $0 "\n"; next } { if ($0 in full) printf "%s", full[$0]; else print }' - src/order.txt > out/ir/order
clang --target=x86_64-linux-musl -O2 -march=x86-64-v3 -flto -fuse-ld=lld -static -nostdlib -Wl,-e,kit_start,--gc-sections,--icf=all,-s,-z,norelro,-z,noseparate-code,--build-id=none,--symbol-ordering-file=out/ir/order,--no-warn-symbol-ordering \
  "$musl/crt1.o" out/ir/*.o "$musl/libc.a" -o out/diff
rm -rf out/ir
# the mark by which our tools know each other has to be where they look
head -c 1024 out/diff | grep -aq blood-tool || { echo "the mark isn't at the beginning of the program" >&2; rm out/diff; exit 1; }
