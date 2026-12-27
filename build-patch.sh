#!/bin/sh
# Standalone Linux x86-64 patch. No diff startup gate or handover.
set -eu
cd "$(dirname "$0")"
mkdir -p out
musl=${MUSL:-/usr/lib/x86_64-linux-musl}
ir=$(mktemp -d "$PWD/out/patch-ir.XXXXXXXX")
trap 'rm -rf "$ir"' EXIT
(cd patch && blood build bpatch.main --target x86_64-linux-musl --emit ir -o "$ir/units")
flags="--target=x86_64-linux-musl -march=x86-64-v3 -Os -ffunction-sections -fdata-sections -Wno-override-module"
for f in "$ir"/units/*.ll; do
    clang $flags -c "$f" -o "$f.o"
done
# Same ELF note layout as diff, so other Blood tools can recognize the executable.
clang --target=x86_64-linux-musl -x assembler -c -o "$ir/note.o" - <<'ASM'
.section .note.blood-tool,"a",@note
.balign 4
.long 11, 7, 1
.asciz "blood-tool"
.balign 4
.asciz "bpatch"
.balign 4
ASM
clang $flags -fuse-ld=lld -static -nostdlib -Wl,--threads=1,--gc-sections,--icf=all,-s,--build-id=none \
    "$musl/crt1.o" "$ir/note.o" "$ir"/units/*.o "$musl/libc.a" -o "$ir/patch"
head -c 1024 "$ir/patch" | grep -aq blood-tool
mv "$ir/patch" out/patch
