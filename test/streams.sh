#!/bin/bash
# Standard input, pipes, full disks and closed pipes: this diff against the original.
# usage: streams.sh     DIFF and ORIGINAL name the two programs
ours=$(realpath "${DIFF:-out/diff}"); theirs=${ORIGINAL:-/usr/bin/diff}
t=$(mktemp -d); cd "$t" || exit 1; mkdir bin1 bin2; ln -s "$theirs" bin1/diff; ln -s "$ours" bin2/diff; export BDIFF_ORIGINAL=/bin/false LC_ALL=C TZ=UTC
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
check 'diff a b >&-'; check 'diff big1 big2 > /dev/full'; check 'diff a b > /dev/full'; check 'diff a a > /dev/full'; check 'diff big1 big2 | head -1'; check 'diff big1 big2 | head -1 > /dev/null; echo ${PIPESTATUS[0]}'; check 'diff a - <&-'
check 'diff a shut'; check 'diff shut a'; check 'diff self a'; check 'diff a link'; check 'diff link b'; check 'diff a d'; check 'diff d a'; check 'diff d a/'; check 'diff a/x b'; check 'diff -r d shutdir'; check 'diff -N a nope'
check 'diff a empty'; check 'diff empty a'; check 'diff empty empty'; check 'diff empty /dev/null'; check 'diff /dev/null b'; check 'diff -u /dev/null b'; check 'diff dash d2'; check 'diff -- a b'; check 'diff a b --'; check 'diff ./a ././b'
check 'diff "" a'; check 'diff a '"$long"; check 'diff big1 big2'; check 'diff -u big1 big2'; check 'diff -y big1 big2'; check 'cd d; diff a ../a'; check 'diff -q shut shut'; check 'diff shut shut'; check 'diff -r . . '; check 'diff /proc/self/status /dev/null | wc -l'; check 'diff /proc/version a | tail -3'
chmod 700 shutdir; cd /; rm -rf "$t"; echo "$n calls, $bad different"; [ $bad = 0 ]
