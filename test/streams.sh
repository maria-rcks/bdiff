#!/bin/bash
# Standard input, pipes, full disks and closed pipes: this diff against the original.
# usage: streams.sh     DIFF and ORIGINAL name the two programs
ours=$(realpath "${DIFF:-out/diff}"); theirs=${ORIGINAL:-/usr/bin/diff}
t=$(mktemp -d); cd "$t" || exit 1; mkdir bin1 bin2; ln -s "$theirs" bin1/diff; ln -s "$ours" bin2/diff; export BDIFF_ORIGINAL=$theirs LC_ALL=C TZ=UTC
printf 'a\nb\nc\n' > a; printf 'a\nB\nc\n' > b; seq 200000 > big1; seq 200000 | sed 's/7$/x/' > big2; touch -d @1700000000 a b big1 big2
mkdir d; cp b d/a; echo secret > shut; chmod 0 shut; ln -s self self; ln -s a link; mkdir shutdir; chmod 0 shutdir; : > empty; printf 'x' > dash; mkdir d2; cp a d2/dash; long=$(printf 'n%.0s' {1..300})
bad=0; n=0
check() {
  for i in 1 2; do (PATH=$t/bin$i:/usr/bin:/bin; eval "$1") > o$i 2> e$i < /dev/null; echo "exit $?" >> o$i; done
  sed -i -E 's/(\/dev\/fd\/[0-9]+|\t|^(---|\+\+\+) -.*)( ?20[0-9-]+ [0-9:.]+ .*)/\1 NOW/; s/^((---|\+\+\+|\*\*\*) -\t).*/\1NOW/' o1 o2
  n=$((n+1)); if ! cmp -s o1 o2 || ! cmp -s e1 e2; then bad=$((bad+1)); echo "DIFFERENT: $1"; "$theirs" o1 o2 | head -5; "$theirs" e1 e2 | head -5; fi
}
check 'cat b | diff a -'; check 'cat b | diff - a'; check 'diff a - < b'; check 'diff - b < a'; check 'diff - - < a'; check 'diff a - < a'; check 'diff -s a - < a'
check 'diff -u a - < b'; check 'cat b | diff -u - a'; check 'diff -u <(cat a) <(cat b)'; check 'diff <(cat a) <(cat a)'; check 'diff <(seq 100000) <(seq 2 100001)'
check 'diff -q <(cat big1) big2'; check '(read x; diff - b) < a'; check 'diff --label x --label y -u - <(cat b) < a'; check 'cat b | diff a /dev/stdin'; check 'diff -q a -  < b'
check 'diff a b >&-'; check 'diff big1 big2 > /dev/full'; check 'diff a b > /dev/full'; check 'diff a a > /dev/full'; check 'diff big1 big2 | head -1'; check 'diff big1 big2 | head -1 > /dev/null; echo ${PIPESTATUS[0]}'; check 'diff a - <&-'; check 'diff /dev/stdin a <&-'; check 'diff a b <&-'
check 'diff a shut'; check 'diff shut a'; check 'diff self a'; check 'diff a link'; check 'diff link b'; check 'diff a d'; check 'diff d a'; check 'diff d a/'; check 'diff a/x b'; check 'diff -r d shutdir'; check 'diff -N a nope'
check 'diff a empty'; check 'diff empty a'; check 'diff empty empty'; check 'diff empty /dev/null'; check 'diff /dev/null b'; check 'diff -u /dev/null b'; check 'diff dash d2'; check 'diff -- a b'; check 'diff a b --'; check 'diff ./a ././b'
check 'diff "" a'; check 'diff a '"$long"; check 'diff big1 big2'; check 'diff -u big1 big2'; check 'diff -y big1 big2'; check 'cd d; diff a ../a'; check 'diff -q shut shut'; check 'diff shut shut'; check 'diff -r . . '; check 'diff /proc/self/status /dev/null | wc -l'; check 'diff /proc/version a | tail -3'
# what is left in a pipe and in standard input for whoever reads on: binary files and -q end at the first difference
seq 60000 > lw1; (seq 30000; echo X; seq 30002 60000) > lw2; (head -c 5000 /dev/zero; cat lw1) > lw3; cp lw3 lw4; printf Q | dd of=lw4 bs=1 seek=200000 conv=notrunc 2> /dev/null
for o in "" -q -s -a -qw; do for f in lw1 lw3; do for g in lw1 lw2 lw3 lw4 empty; do touch -d @1700000000 $f; check "(diff $o - $g; echo \$?; wc -c) < $f"; check "cat $f | (diff $o $g -; echo \$?; wc -c)"; check "(read x; diff $o - $g; echo \$?; wc -c) < $f"; done; done; done
check 'timeout 5 diff /dev/zero lw1'; check 'timeout 5 diff -q lw1 /dev/zero'; check '(head -c 100 lw3; sleep .1; tail -c +101 lw3) | (diff - lw4; wc -c)'
# standard input that also has a name: it is read, unless the file was changed within the same second
touch -d @1700000000 lw1 lw3; for o in '' -q -s -a -u -y; do for f in lw1 lw3; do check "(diff $o - $f; echo \$?; wc -c) < $f"; check "(diff $o $f -; echo \$?; wc -c) < $f"; check "(diff $o - -; echo \$?; wc -c) < $f"; done; done
# files that answer once, whatever is asked for, and one device under two names
check 'diff /proc/sys/net/ipv4/ip_forward /proc/sys/net/ipv4/tcp_sack'; check 'diff -r /proc/sys/net/ipv4/conf/lo /proc/sys/net/ipv4/conf/all'
if mknod n5 c 1 3 2> /dev/null; then mkdir dv1 dv2; for i in 1 2; do mknod dv$i/n c 1 3; mknod dv$i/m c 1 $((i+2)); done; for o in "" -s -q -N; do check "diff -r $o dv1 dv2"; check "diff $o dv1/n dv2/n"; done; fi
check 'diff -y big1 big1 > /dev/full'; check 'diff -y a a > /dev/full'
# the same device, but for what else is compared: mode, owner, links and dates to the second
if [ -e dv1/n ]; then for c in "touch -d @1000000001 N" "touch -d @1000000000.5 N" "chmod 600 N" "chown 5 N" "chgrp 5 N" "ln N N2"; do for o in -r -rs -rq "-r --no-dereference"; do check "rm -rf dw1 dw2; mkdir dw1 dw2; mknod dw1/n c 1 3; mknod dw2/n c 1 3; touch -d @1000000000 dw1/n dw2/n; (cd dw2; ${c//N/n}); rm -f dw2/n2; diff $o dw1 dw2"; done; done
  mknod nodev b 1 3; check 'diff nodev a'; check 'diff a nodev'; fi
# an end that was seen stays the end, also on a terminal, which would go on behind it
for o in "" -u -w -a -q -y -s; do for f in "- a" "a -"; do check "(sleep .4; printf 'a\nb\n\004'; sleep .3; printf 'next\nmore\n\004'; sleep .1) | timeout 5 script -qc 'stty -echo; diff $o $f; echo status \$?; head -1' /dev/null | tr -d '\r'"; done; done
# an ed script comes before the word about a missing line feed, also when both go to one place
printf 'a\nb' > ne1; printf 'a\nc' > ne2; (cat lw1; printf x) > ne3; (cat lw2; printf y) > ne4; mkdir nd1 nd2; cp ne1 ne3 nd1; cp ne2 nd2/ne1; cp ne4 nd2/ne3
for o in -e -f -n -es -ew "-e --label L"; do for f in "ne1 ne2" "ne3 ne4" "ne4 lw1" "a ne1" "ne1 ne1"; do check "diff $o $f 2>&1"; check "diff $o $f > /dev/full"; done; done; check 'diff -re nd1 nd2 2>&1'; check 'diff -reN nd1 nd2 2>&1'
# numbers as C reads them: by eights and sixteens, with signs, blanks and letters, and past what fits
seq 60 | sed 's/^/a\tb /' > nu1; sed 's/ 30$/x/;s/ 40$/y/' nu1 > nu2; mkdir nud1 nud2; cp nu1 nud1/f; cp nu2 nud2/f
for f in "-U N" -UN --unified=N "-C N" -CN --context=N "-u -U N" "-y -W N" "-y -WN" "-y --width=N" "-y --width N" "-t --tabsize=N" "-y --tabsize=N" "--tabsize N -T" --horizon-lines=N "--horizon-lines N -u" -Nu -uN -Nc "-r -U N"; do
  for v in 3 03 003 0x3 0X3 +3 ' 3' '3 ' 017 0x11 -3 3x 3.0 3k 0 00 -0 '' ' ' x 08 1e1 0b1 2147483648 4294967296 4294967299 9223372036854775807 9223372036854775808 18446744073709551615 18446744073709551619 99999999999999999999999 $'\u0663'; do
    w=${f//N/"'$v'"}; case $f in -Nu) w="'-${v}u'";; -Nc) w="'-${v}c'";; esac; g="nu1 nu2"; [[ $f = -r* ]] && g="nud1 nud2"; check "timeout 10 diff $w $g 2>&1 | head -c 60000; echo \${PIPESTATUS[0]}"; done; done
# files that say they are longer than any memory
if [ -r /proc/kcore ]; then for o in "" -q -s -a\ -q; do check "timeout 20 diff $o /proc/kcore a"; check "timeout 20 diff $o a /proc/kcore"; check "timeout 20 diff $o -N nothere /proc/kcore"; check "timeout 20 diff $o /proc/kcore /dev/null"; done; mkdir kc1 kc2; ln -s /proc/kcore kc1/k; echo 1 > kc2/k; check 'timeout 20 diff -r kc1 kc2'; check 'timeout 20 diff -rq kc2 kc1'; fi
truncate -s 5G sparse; cp a a5; for o in "" -q -s; do check "timeout 20 diff $o sparse a5"; check "timeout 20 diff $o -N nothere sparse"; done; rm sparse
# a file that someone adds to between the look at its size and the reading
if command -v strace > /dev/null; then for z in 5 100000; do for f in "g1x g2x" "g2x g1x"; do for o in "" -q; do check "seq $z > g1x; cp g1x g2x; (sleep .3; echo more >> g1x) & strace -f -qq -o /dev/null -P g1x -e trace=read,pread64 -e inject=read,pread64:delay_enter=600000:when=1 diff $o $f 2> /dev/null; echo \$?; wait"; done; done; done; fi
# what can be read only once, where the answer comes from the original
printf a > na; printf b > nb; mkdir g1 g2; echo 1 > g1/a.b; echo 2 > g2/a.b; : > g1/ab; : > g2/ab
check 'diff -ub <(printf a) <(printf b)'; check 'printf a | diff -ub - nb'; check 'printf a | diff -cw nb -'; check 'diff -uZ - nb < na'; check 'LC_ALL=en_US.UTF-8 diff -y <(echo é) <(echo a)'
check "LC_ALL=en_US.UTF-8 diff -up <(printf 'é\n1\n2\n3\nx\n') <(printf 'é\n1\n2\n3\ny\n')"; check 'printf a | diff - /dev/stdin'; check 'printf a | diff -s /dev/stdin -'; check 'printf "a\nb\n" | diff -y - -'; check '(read x; diff - a) < a'
for o in -r -ru "-rN --" "--label X -r" ""; do check "LC_ALL=en_US.UTF-8 diff $o g1 g2"; done
mkdir -p l1/s l2/s; cp g1/* l1/s; cp g2/* l2/s; ln -s ../../l1 l1/s/up; ln -s ../../l2 l2/s/up; check 'LC_ALL=en_US.UTF-8 diff -r l1 l2'
# names whose order isn't certain: behind a link, in a folder without a partner, and under a name that is a file on the other side
for k in 1 2; do mkdir -p far$k lk$k lone$k; echo $k | tee far$k/é far$k/z far$k/f lk$k/a lone$k/a > /dev/null; ln -s ../far$k lk$k/s; done; cp -r far1 lone1/only; mkdir lone3; cp -r far1 lone3/just; : > lone2/only; chmod 0 lone2/only
for o in -r -rN -rP -rq -ry; do check "LC_ALL=en_US.UTF-8 diff $o lk1 lk2"; check "LC_ALL=en_US.UTF-8 diff $o lone1 lone2"; check "LC_ALL=en_US.UTF-8 diff $o lone2 lone1"; check "LC_ALL=en_US.UTF-8 diff $o far1 nope"; check "LC_ALL=en_US.UTF-8 diff $o lone3 lone2"; check "LC_ALL=en_US.UTF-8 diff $o lone2 lone3"; done
# zero bytes and carriage returns, and files without a size
printf '\0\r\n' > z1; printf '\0\n' > z2; for o in "" -q -s -u; do check "diff --strip-trailing-cr $o z1 z2"; done
for i in 1 2; do (for k in {1..1500}; do printf 'x\r\n'; done; printf "\\0\r\nend$i\r\n") > z$((i+2)); done; check 'diff --strip-trailing-cr z3 z4'
cat /proc/version > v; for o in "" -q -s; do check "diff $o /proc/version v"; done
mkdir n1 n2; mkfifo pipe; for i in 1 2; do ln -s /dev/null n$i/f; ln -s ../pipe n$i/g; mkfifo n$i/h; done; for o in "" -s -q -y -N; do check "diff -r $o n1 n2"; done
mkdir -p e/na e/v; for f in "e na" "na e" "e shut" "--label L e na" "-N e na"; do check "diff $f"; done; check 'printf "a\nb\n" | diff -y /dev/stdin -'
# whoever writes opens both pipes before writing to either
mkfifo w1 w2; check '(exec 5> w1 6> w2; echo 1 >&5; echo 2 >&6) & timeout 5 diff w1 w2'; check '(exec 6> w1 5> w2; echo 1 >&5; echo 2 >&6) & timeout 5 diff -q w1 w2'
# with -q the sizes can be enough, and of standard input only what is left counts
printf 'x\nb\n' > so; printf 'b\n' > sf; printf 'b\n' > sg; chmod 0 sg; for f in sf sg so; do check "diff -q - $f < so"; check "(read x; diff -q - $f) < so"; check "(read x; diff $f -) < so"; done
# one folder or file under two names, and a name in both that is a folder in one
mkdir -p i d3 d4 h1/s h2/s; echo 1 > i/f; ln -s ../i d3/x; ln -s ../i d4/x; ln -s .. h1/s/up; ln -s ../../h1 h2/s/up
for o in "" -r -rs -rq -y -ry; do check "diff $o d3 d4"; check "diff $o h1 h2"; done
# output of more than one piece, where it isn't certain at once who answers
seq -f 'line %g' 20000 | head -c -1 > o1a; sed 's/0$/x/' o1a > o2a; for o in "-u -b" "-c -w" "-up" "-y -b"; do check "diff $o o1a o2a"; check "LC_ALL=en_US.UTF-8 diff $o o1a o2a"; done
check 'for w in {1..400}; do diff -y -W$w a b; done'; # the place of the right side for every width
# every byte right at the edge of the left side and of the right one
for c in {0..255}; do printf "xxxxx\\$(printf %03o $c)z\n"; done > edge; for w in 20 21 23; do check "diff -a -y -W$w edge empty"; check "diff -a -y -W$w empty edge"; done
# an empty file without permissions counts as a missing file or folder
mkdir da de do; : > gone; : > da/gone; echo x > da/f; mkdir de/gone; echo x > de/gone/f; : > do/gone; chmod 0 gone do/gone; echo q > de/f
for o in "" -N -P -Nr -Pr -Ns -Nq; do for d in da de do d empty a /dev/null nope; do check "diff $o $d gone"; check "diff $o gone $d"; done; check "diff $o de/f do/gone"; check "diff $o do de/gone"; done
for k in "mkfifo K" "ln -s /dev/null K" "mkdir K" "echo 1 > K" "ln -s nowhere K"; do at=$((${at:-0}+1)); mkdir -p k$at/1 k$at/2; : > k$at/1/h; chmod 0 k$at/1/h; eval "${k//K/k$at/2/h}"; for o in "" -N -P -rN -rP -Nq; do check "timeout 5 diff $o k$at/1 k$at/2"; check "timeout 5 diff $o k$at/2 k$at/1"; done; done
# names and patterns that aren't UTF-8, or only in part
mkdir u1 u2; for f in $'\303\251\251' $'\303\251a\251' $'\251\303\251' $'\303' $'\303\251' $'\364\220\200\200' $'\355\240\200' $'\374\204\200\200\200\200'; do echo 1 > "u1/$f"; done
for x in '?' '??' '???' '*?' '?a*' $'?\251' $'\303?' $'*\251?'; do for l in C C.UTF-8; do check "LC_ALL=$l diff -x '$x' u1 u2"; done; done
check 'diff -y -W0 a b'; check 'diff -y -W 100 -W 120 a b'
# Automatic lookup with our diff first on PATH. With lookup disabled the same
# unsupported option must fail even when the original is installed.
if [ -x /usr/bin/diff ]; then
  check 'unset BDIFF_ORIGINAL; timeout 5 diff -I "^[bB]$" a b'
  check 'unset BDIFF_ORIGINAL; cat a | timeout 5 diff -I "^x" - b'
fi
s=0; BDIFF_ORIGINAL= timeout 5 "$ours" -Ix a b > o1 2> e1 || s=$?; n=$((n+1))
[ "$s" = 2 ] && [ ! -s o1 ] && [ -s e1 ] || { bad=$((bad+1)); echo "DIFFERENT: native -I, exit $s"; }
s=0; BDIFF_HANDOFF=1 timeout 5 "$ours" -Ix a b > o1 2> e1 || s=$?; n=$((n+1))
[ "$s" = 127 ] && [ ! -s o1 ] && [ -s e1 ] || { bad=$((bad+1)); echo "DIFFERENT: repeated handoff, exit $s"; }
# what stands in the original's place: never this program again
want=$("$theirs" --version); stands() { # WHAT RIGHT: 1 when the original has to answer
  s=0; got=$(BDIFF_ORIGINAL=$PWD/stand timeout 5 "$ours" --version 2> e1) || s=$?; n=$((n+1))
  if [ "$2" = 1 ]; then [ "$got" = "$want" ] && [ $s = 0 ] && return; else [ $s = 127 ] || { [ $s = 0 ] && [ "$got" = "$(/usr/bin/diff --version)" ]; } && return; fi
  bad=$((bad+1)); echo "DIFFERENT: $1 as the original, exit $s: $(head -c 100 e1)"; }
cp "$ours" stand; stands "a copy" 0; chmod 111 stand; stands "a copy that can't be read" 0; rm -f stand; ln -s "$ours" stand; stands "a link" 0; rm stand
for body in "exec $ours \"\$@\"" "$ours \"\$@\"" "exec bdiff \"\$@\""; do printf '#!/bin/sh\n%s\n' "$body" > stand; chmod 755 stand; stands "$body" 0; done
for body in "exec $theirs \"\$@\"" "$theirs \"\$@\"" "# bdiff is mentioned
exec $theirs \"\$@\""; do printf '#!/bin/sh\n%s\n' "$body" > stand; stands "$body" 1; done
# where a script leads can hang on what only the shell knows, stand behind many comments or in a second script
mkdir w w/x; cp "$ours" w/copy; cp "$ours" w/bdiff; cp "$theirs" w/real; many=$(for i in {1..80}; do echo "# a comment of some length, number $i"; done)
leads() { # RIGHT NAME: every way to call w/NAME
  for body in "exec \"\$(dirname \"\$0\")/w/$2\" \"\$@\"" "P=$PWD/w; exec \"\${P}/$2\" \"\$@\"" "P=$PWD/w; exec \$P/$2 \"\$@\"" "P=$PWD/w; exec \"\$P\"/$2 \"\$@\"" "cd $PWD/w; exec ./$2 \"\$@\"" "cd $PWD; exec w/$2 \"\$@\"" \
    "exec \"\$HOME/w/$2\" \"\$@\"" "exec ~/w/$2 \"\$@\"" "exec \${HOME}/w/$2 \"\$@\"" "exec \"\$(dirname \"\$0\")/w/x/../$2\" \"\$@\"" "D=\$(cd \"\$(dirname \"\$0\")\" && pwd); exec \"\$D/w/$2\" \"\$@\"" "$many
exec $PWD/w/$2 \"\$@\""; do printf '#!/bin/bash\n%s\n' "$body" > stand; chmod 755 stand; HOME=$PWD stands "$body" $1; done; }
leads 0 copy; leads 1 real
for body in "PATH=$PWD/w:\$PATH; $many
exec bdiff \"\$@\"" "PATH=$PWD/w:\$PATH; exec \"\${REAL:-bdiff}\" \"\$@\"" "exec $PWD/two \"\$@\""; do printf '#!/bin/bash\nexec %s/w/copy "$@"\n' "$PWD" > two; chmod 755 two; printf '#!/bin/bash\n%s\n' "$body" > stand; stands "$body" 0; done
# what a script mentions isn't read when it is a pipe
printf '#!/bin/bash\n: /dev/stdin /dev/fd/0\nexec "%s" "$@"\n' "$theirs" > stand; [ "$(printf 'a\nb\nc\n' | BDIFF_ORIGINAL=$PWD/stand "$ours" -E - b)" = "$("$theirs" a b)" ] || { bad=$((bad+1)); echo "DIFFERENT: a script that mentions standard input"; }; n=$((n+1))
printf '#!/bin/sh\n# blood-tool\0\nexit 5\n' > stand; stands "something with the mark of our tools" 0
cp "$theirs" stand; stands "the original" 1; chmod 111 stand; stands "the original, unreadable" 1; rm -f stand
printf '#!/bin/sh\nenv | sort | grep -v "^_=\\|^PWD\\|^SHLVL"\n' > stand; chmod 755 stand; env -i A=b BDIFF_ORIGINAL=$PWD/stand "$ours" --version > o1; n=$((n+1)); [ "$(cat o1)" = "A=b
BDIFF_HANDOFF=1
BDIFF_ORIGINAL=$PWD/stand" ] || { bad=$((bad+1)); echo "DIFFERENT: the environment: $(cat o1)"; }
# a system with nothing but this program
mkdir -p alone/usr/bin; cp "$ours" alone/usr/bin/diff; cp a b alone/
if unshare -r chroot alone /usr/bin/diff a a 2> /dev/null; then
  only() { s=0; want=$1; shift; got=$(timeout 5 unshare -r chroot alone /usr/bin/diff "$@" 2>&1) || s=$?; n=$((n+1)); [ $s = $want ] || { bad=$((bad+1)); echo "DIFFERENT: alone, diff $*: exit $s, $got"; }; }
  only 127 --version; only 127 -Ix a b
  unset BDIFF_ORIGINAL
  only 2 -Ix a b
  BDIFF_ORIGINAL= only 1 a b; BDIFF_ORIGINAL= only 1 -u a b; BDIFF_ORIGINAL= only 2 a nope
  BDIFF_ORIGINAL= only 0 --version; BDIFF_ORIGINAL= only 2 -Ix a b
  export BDIFF_ORIGINAL=$theirs
else echo "no chroot here, so the program wasn't tried alone"; fi
check 'printf "a\nb\n" | diff -y - /dev/stdin'; check 'diff -y - - < a'; check 'diff -y /dev/fd/3 /dev/fd/3 3< <(echo a)'
# the block that decides whether a file is binary is another one in /proc: here the first zero is behind it
env -i A=$(printf 'x%.0s' {1..2000}) B=1 sleep 60 & sleeper=$!; until [ "$(cat /proc/$sleeper/comm)" = sleep ]; do sleep 0.01; done
for o in "" -q -s; do check "diff $o /proc/$sleeper/environ a"; done; kill $sleeper; wait $sleeper 2> /dev/null
# a large file that is the beginning of another
seq 1500000 > long1; (cat long1; echo more) > long2; for o in "" -q -s -u -a; do check "diff $o long1 long2"; check "diff $o long2 long1"; done
# little memory: the right answer, or the original's under the same limit, or its words for that
seq 2700000 > mb1; sed "s/77\$/x/" mb1 > mb2
for g in "big1 big2" "mb1 mb2"; do for o in "" -w -e -y; do "$theirs" $o $g > right 2>&1; for m in 1500 3000 5000 7000 9000 12000 16000 20000 25000 30000 40000 60000 $([ "$g" = "big1 big2" ] || echo 120000 300000); do
  s=0; (ulimit -v $m; PATH=$t/bin2 exec diff $o $g) > o2 2>&1 || s=$?; n=$((n+1)); cmp -s right o2 && [ $s = 1 ] && continue
  [ $s = 2 ] && [ "$(cat o2)" = "diff: memory exhausted" ] && continue; z=0; (ulimit -v $m; PATH=$t/bin1 exec diff $o $g) > o1 2>&1 || z=$?
  [ $s = $z ] && cmp -s o1 o2 && continue; bad=$((bad+1)); echo "DIFFERENT: diff $o $g with $m KB: exit $s, $(head -c 200 o2)"; done; done; done; rm mb1 mb2
# no more of it than before the printing was shared out, where the original can't step in, and one word about it, not two
seq 200000 | sed 's/$/ and some more words/' > short1; sed 's/[05] and/x and/' short1 > short2; awk '{ printf "%s", $1; for (i = 0; i < 30; i++) printf " word%05d", ($1 * 7 + i) % 99991; print "" }' short1 | head -100000 > long3; awk 'NR % 9 == 0 { $2 = "changed" } 1' long3 > long4
for c in "-U0 short1 short2 49152" "-u long3 long4 131072"; do set -- $c; "$theirs" $1 --label x --label y - $3 < $2 > right; for l in -v -d; do for m in 16384 32768 49152 65536 81920 98304 131072 163840 262144; do
  s=0; (ulimit $l $m; PATH=$t/bin2 exec diff $1 --label x --label y - $3) < $2 > o2 2> e2 || s=$?; n=$((n+1)); [ $s = 1 ] && cmp -s right o2 && continue
  [ $s = 2 ] && [ "$(cat e2)" = "diff: memory exhausted" ] && [ $m -lt $4 ] && continue; bad=$((bad+1)); echo "DIFFERENT: diff $1 - $3 with $l $m: exit $s, $(head -c 200 e2)"; done; done; done; rm long3 long4 short1 short2
s=0; seq 300000 | (ulimit -v 6000; PATH=$t/bin2 exec diff big2 -) > o2 2>&1 || s=$?; n=$((n+1)); [ $s = 2 ] && [ "$(cat o2)" = "diff: memory exhausted" ] || { bad=$((bad+1)); echo "DIFFERENT: little memory and a pipe: exit $s, $(head -c 200 o2)"; }
# files that are written to all the time. The answer may be any but "the same", a crash or an error
timeout 60 python3 -c '
import random
r = random.Random(3); rows = [b"%d " % i + b"w" * r.randrange(40) for i in range(40000)]
def text(k): return b"\n".join(x + b" changed" if i % 50 == k else x for i, x in enumerate(rows)) + b"\n"
open("w3", "wb").write(text(99)); n = len(text(1)); a = text(1); b = text(7)[::-1][:n].ljust(n, b"\n")
f = open("w4", "wb", buffering=0); f.write(a); open("ready", "w").close()
while True:
    for d in (b, a): f.seek(0); f.write(d)' & writer=$!; until [ -e ready ]; do sleep 0.05; done
for o in -q "" -u -y "-u -w" "-c -i" "-u -B" -n; do for i in 1 2 3 4 5 6 7 8; do timeout 10 "$ours" $o w3 w4 > /dev/null 2> e1; s=$?; n=$((n+1)); [ $s = 1 ] && [ ! -s e1 ] || { bad=$((bad+1)); echo "DIFFERENT: files being written, diff $o, exit $s: $(head -c 200 e1)"; }; done; done
kill $writer; wait $writer 2> /dev/null
chmod 700 shutdir; cd /; rm -rf "$t"; echo "$n calls, $bad different"; [ $bad = 0 ]
