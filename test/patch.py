#!/usr/bin/env python3
"""Compares out/patch with GNU patch 2.8: output, exit code, and every file with its mode.

    uv run --no-project python test/patch.py [SECONDS [SEED]]

GNU_PATCH names the original, which has to be 2.8: 2.7.6 answers differently. The hand-written cases, the
questions at a terminal and the checks for safety always run. Random patches follow for SECONDS, 20 by default.
"""
import collections, difflib, itertools, os, pty, random, re, select, shutil, signal, stat, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor

OURS = os.path.abspath(os.environ.get('PATCH', 'out/patch'))
REF = os.path.abspath(os.environ.get('GNU_PATCH', '/usr/bin/patch'))
DIFF = os.environ.get('ORIGINAL', '/usr/bin/diff')
ENV = dict(LC_ALL='C', TZ='UTC0', PATH='/usr/bin:/bin')
ED = shutil.which('ed', path=ENV['PATH'])
SPOT = '/dev/shm' if os.access('/dev/shm', os.W_OK) else None

# Where ours is meant to differ, by the beginning of the case's name. docs/patch.md has the reasons.
# The original names a temporary file, by chance, when a name has a line feed in it.
# It fails or crashes where a second backup would replace a read-only one.
MEANT = ("q 'a\\nb'", 'style ', 'opt [\'-x3\'', 'opt [\'-e\'', 'opt [\'-n\'', 'opt [\'-c\'', 'version', "env {'PATCH_GET'", "env {'SIMPLE_BACKUP_SUFFIX': 'a/b'}")


def meant(name):
    # A dry run refuses what the real one would, and names that lead out are refused in either direction.
    return name.startswith(MEANT) or '0o444 fail>fail' in name or name.startswith('out ') and ('--dry-run' in name or '-R' in name)


def spared(c, a, b):
    """Whether ours only kept a backup of a file that two git patches are about, where GNU patch has another or none."""
    return c[0].startswith('pair: ') and a[:3] == b[:3] and all(a[3].get(k) == b[3].get(k) for k in set(a[3]) | set(b[3]) if not k.endswith('.orig'))


def left_alone(c, a, b):
    """Whether ours only says that the text has all of a merge already. GNU patch may name another of two equal lines, or
    write a conflict around text that is what the patch leaves."""
    if not any(x.startswith('--merge') for x in c[2]) or b[2]: return False
    said = [re.sub(rb'(?<=[ ,-])\d+(?=[-,. \n])', b'N', re.sub(rb'\d+-\d+', b'0', x[1])) if b'already applied' in x[1] else x[1] for x in (a, b)]
    if (a[0], a[2], a[3], said[0]) == (b[0], b[2], b[3], said[1]): return True
    if b[0] != 0: return False
    hunks = [l for l in b[1].split(b'\n') if l.startswith(b'Hunk #')]
    return bool(hunks) and all(b' already applied at ' in l and b'merged at' not in l for l in hunks) and c[1].get('f') is not None and b[3].get('f') == ('file', '0o644', c[1]['f'][0])


def refused(c, b):
    """Whether ours left a merge alone that it isn't certain of."""
    if b'certain enough for --merge' not in b[2]: return False
    kept = {k: ('file', oct(v[1]) if isinstance(v, tuple) else '0o644', v[0] if isinstance(v, tuple) else v) for k, v in c[1].items()}
    return b[0] == 2 and (b'nothing was changed' in b[2] or '--dry-run' in c[2]) and {k: v for k, v in b[3].items() if v[0] != 'dir'} == kept


def tree(d):
    out = {}
    for root, dirs, files in os.walk(d):
        for n in dirs + files:
            p = os.path.join(root, n); s = os.lstat(p); r = os.path.relpath(p, d)
            if stat.S_ISLNK(s.st_mode): out[r] = ('link', os.readlink(p))
            elif stat.S_ISDIR(s.st_mode): out[r] = ('dir', oct(s.st_mode & 0o7777))
            else:
                m = s.st_mode & 0o7777
                if not m & 0o400: os.chmod(p, 0o600)
                out[r] = ('file', oct(m), open(p, 'rb').read())
    return out
def run(prog, files, args, patch, env=None, timeout=10):
    """files: name -> bytes | (bytes, mode) | ('link', to) | None for a folder"""
    d = tempfile.mkdtemp(prefix='bpatch.', dir=SPOT)
    try:
        os.umask(0o022)
        for n, c in files.items():
            p = os.path.join(d, n); os.makedirs(os.path.dirname(p), exist_ok=True)
            if c is None: os.makedirs(p, exist_ok=True); continue
            if isinstance(c, tuple) and c[0] == 'link': os.symlink(c[1], p); continue
            mode = 0o644
            if isinstance(c, tuple): c, mode = c
            with open(p, 'wb') as f: f.write(c)
            os.chmod(p, mode)
        r = subprocess.run(['patch', *args], executable=prog, cwd=d, input=patch, capture_output=True,
                           env={**ENV, **(env or {})}, timeout=timeout, start_new_session=True)
        return r.returncode, r.stdout, r.stderr, tree(d)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def everyday():
    """What people do every day: offsets, fuzz, rejects, new and deleted files."""
    A=b''.join(b'line %d\n'%i for i in range(1,21))
    def h(a,b,*rows): return b'--- '+a+b'\n+++ '+b+b'\n'+b''.join(rows)
    H=b'@@ -4,7 +4,7 @@\n line 4\n line 5\n line 6\n-line 7\n+LINE 7\n line 8\n line 9\n line 10\n'
    H2=b'@@ -14,7 +14,7 @@\n line 14\n line 15\n line 16\n-line 17\n+LINE 17\n line 18\n line 19\n line 20\n'
    P=h(b'a/f',b'b/f',H); done=A.replace(b'line 7\n',b'LINE 7\n')
    sh=b'new\nnew\n'+A
    fz=A.replace(b'line 4\n',b'xxxx\n'); fz2=fz.replace(b'line 9\n',b'yyy\n').replace(b'line 5\n',b'zz\n')
    new=b'--- /dev/null\n+++ b/d/n\n@@ -0,0 +1,2 @@\n+x\n+y\n'
    dele=b'--- a/d/n\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-x\n-y\n'
    c=[
    ('plain file',{'f':A},['f'],P),('p1',{'f':A},['-p1'],P),('p0 none',{'f':A},['-p0'],P),('p none',{'f':A},[],P),
    ('silent',{'f':A},['-s','-p1'],P),('verbose',{'f':A},['--verbose','-p1'],P),
    ('R',{'f':done},['-R','-p1'],P),('already',{'f':done},['-p1'],P),('already N',{'f':done},['-N','-p1'],P),
    ('already t',{'f':done},['-t','-p1'],P),('already f',{'f':done},['-f','-p1'],P),('R notapplied f',{'f':A},['-R','-f','-p1'],P),
    ('R notapplied t',{'f':A},['-R','-t','-p1'],P),('offset',{'f':sh},['-p1'],P+H2),('fuzz1',{'f':fz},['-p1'],P),('fuzz2',{'f':fz2},['-p1'],P),
    ('fuzz F0',{'f':fz},['-p1','-F0'],P),('F3',{'f':fz2.replace(b'line 10',b'q')},['-p1','-F3'],P),
    ('reject 1 of 2',{'f':A.replace(b'line 7',b'other')},['-p1'],P+H2),('reject dry',{'f':A.replace(b'line 7',b'other')},['-p1','--dry-run'],P+H2),
    ('new',{},['-p1'],new),('new exists',{'d/n':b'zz\n'},['-p1'],new),('new exists same',{'d/n':b'x\ny\n'},['-p1'],new),
    ('new exists same N',{'d/n':b'x\ny\n'},['-p1','-N'],new),('new dry',{},['-p1','--dry-run'],new),
    ('del',{'d/n':b'x\ny\n'},['-p1'],dele),('del differs',{'d/n':b'x\ny\nz\n'},['-p1'],dele),('del missing',{},['-p1'],dele),
    ('missing',{},['-p1'],P),('empty',{'f':A},['-p1'],b''),('garbage',{'f':A},['-p1'],b'hello\nworld\n'),
    ('trailing garbage',{'f':A},['-p1'],P+b'hello\n'),('truncated',{'f':A},['-p1'],P[:-30]),('badline',{'f':A},['-p1'],P.replace(b' line 8',b'Xline 8')),
    ('missing file arg',{},['nofile'],P),('b',{'f':A},['-b','-p1'],P),('o',{'f':A},['-o','out','-p1'],P),('o -',{'f':A},['-o','-','-p1'],P),
    ('r',{'f':A.replace(b'line 7',b'other')},['-r','rj','-p1'],P),('r -',{'f':A.replace(b'line 7',b'other')},['-r','-','-p1'],P),
    ('i missing',{'f':A},['-p1','-i','nope'],b''),('d',{'q/f':A},['-d','q','-p1'],P),('d missing',{},['-d','q','-p1'],P),
    ('two files',{'f':A,'g':A},['-p1'],P+P.replace(b'/f',b'/g')),
    ]
    return c


def formats():
    """Git headers, the other formats, unsafe names, line ends, backup names."""
    B=b'a\nb\nc\nd\ne\n'; X=b'@@ -1,5 +1,5 @@\n a\n b\n-c\n+C\n d\n e\n'
    def u(a,b,x=X): return b'--- '+a+b'\n+++ '+b+b'\n'+x
    g=lambda *l: b'diff --git a/f b/g\n'+b''.join(x+b'\n' for x in l)
    c=[
    ('git rename',{'f':B},['-p1'],g(b'similarity index 100%',b'rename from f',b'rename to g')),
    ('git rename+edit',{'f':B},['-p1'],g(b'similarity index 80%',b'rename from f',b'rename to g',b'index 1111111..2222222 100644')+u(b'a/f',b'b/g')),
    ('git rename exists',{'f':B,'g':b'q\n'},['-p1'],g(b'similarity index 100%',b'rename from f',b'rename to g')),
    ('git copy',{'f':B},['-p1'],g(b'similarity index 100%',b'copy from f',b'copy to g')),
    ('git rename R',{'g':B},['-R','-p1'],g(b'similarity index 100%',b'rename from f',b'rename to g')),
    ('git mode',{'f':B},['-p1'],b'diff --git a/f b/f\nold mode 100644\nnew mode 100755\n'),
    ('git mode wrong',{'f':(B,0o755)},['-p1'],b'diff --git a/f b/f\nold mode 100644\nnew mode 100755\n'),
    ('git new empty',{},['-p1'],b'diff --git a/n b/n\nnew file mode 100644\nindex 0000000..e69de29\n'),
    ('git new exec',{},['-p1'],b'diff --git a/n b/n\nnew file mode 100755\nindex 0000000..e69de29\n--- /dev/null\n+++ b/n\n@@ -0,0 +1 @@\n+x\n'),
    ('git del empty',{'n':b''},['-p1'],b'diff --git a/n b/n\ndeleted file mode 100644\nindex e69de29..0000000\n'),
    ('git symlink new',{},['-p1'],b'diff --git a/l b/l\nnew file mode 120000\nindex 0000000..1234567\n--- /dev/null\n+++ b/l\n@@ -0,0 +1 @@\n+to\n\\ No newline at end of file\n'),
    ('git symlink out',{},['-p1'],b'diff --git a/l b/l\nnew file mode 120000\nindex 0000000..1234567\n--- /dev/null\n+++ b/l\n@@ -0,0 +1 @@\n+../../x\n\\ No newline at end of file\n'),
    ('git binary',{'f':B},['-p1'],b'diff --git a/f b/f\nindex 1111111..2222222 100644\nGIT binary patch\nliteral 3\nKcmZ\n\nliteral 0\nHcmV?d00001\n\n'),
    ('dotdot',{'q/x':B},['-d','q','-p0'],u(b'../f',b'../f')),('absolute',{'f':B},['-p0'],u(b'/tmp/zz',b'/tmp/zz')),
    ('dotdot exists',{'q/x':B,'f':B},['-d','q','-p0'],u(b'../f',b'../f')),
    ('arg dotdot',{'q/x':B,'f':B},['-d','q','../f'],u(b'f',b'f')),
    ('link file',{'t':B,'f':('link','t')},['-p0'],u(b'f',b'f')),('link follow',{'t':B,'f':('link','t')},['-p0','--follow-symlinks'],u(b'f',b'f')),
    ('link dir in',{'r/f':B,'s':('link','r')},['-p0'],u(b's/f',b's/f')),
    ('link dir out',{'r/f':B,'q/s':('link','../r')},['-d','q','-p0'],u(b's/f',b's/f')),
    ('folder',{'f':None},['-p0'],u(b'f',b'f')),
    ('crlf patch',{'f':B},['-p0'],u(b'f',b'f').replace(b'\n',b'\r\n')),('crlf both',{'f':B.replace(b'\n',b'\r\n')},['-p0'],u(b'f',b'f').replace(b'\n',b'\r\n')),
    ('crlf file',{'f':B.replace(b'\n',b'\r\n')},['-p0'],u(b'f',b'f')),('crlf binary',{'f':B},['-p0','--binary'],u(b'f',b'f').replace(b'\n',b'\r\n')),
    ('nonl',{'f':b'a\nb'},['-p0'],u(b'f',b'f',b'@@ -1,2 +1,2 @@\n a\n-b\n\\ No newline at end of file\n+c\n')),
    ('nonl mismatch',{'f':b'a\nb\n'},['-p0'],u(b'f',b'f',b'@@ -1,2 +1,2 @@\n a\n-b\n\\ No newline at end of file\n+c\n')),
    ('empty result',{'f':b'a\n'},['-p0'],u(b'f',b'f',b'@@ -1 +0,0 @@\n-a\n')),('empty E',{'f':b'a\n'},['-p0','-E'],u(b'f',b'f',b'@@ -1 +0,0 @@\n-a\n')),
    ('epoch del',{'f':b'a\n'},['-p0'],u(b'f\t2020-01-01 00:00:00 +0000',b'f\t1970-01-01 00:00:00 +0000',b'@@ -1 +0,0 @@\n-a\n')),
    ('context',{'f':B},['-p0'],b'*** f\n--- f\n***************\n*** 1,5 ****\n  a\n  b\n! c\n  d\n  e\n--- 1,5 ----\n  a\n  b\n! C\n  d\n  e\n'),
    ('context rej',{'f':b'z\n'},['-p0'],b'*** f\n--- f\n***************\n*** 1,5 ****\n  a\n  b\n! c\n  d\n  e\n--- 1,5 ----\n  a\n  b\n! C\n  d\n  e\n'),
    ('normal',{'f':B},['f'],b'3c3\n< c\n---\n> C\n'),('normal rej',{'f':b'z\n'},['f'],b'3c3\n< c\n---\n> C\n'),('normal add',{'f':B},['f'],b'2a3,4\n> x\n> y\n'),
    ('fmt ctx',{'f':b'z\n'},['-p0','--reject-format=context'],u(b'f',b'f')),
    ('merge',{'f':B.replace(b'c',b'q')},['--merge','-p0'],u(b'f',b'f')),('merge3',{'f':B.replace(b'c',b'q')},['--merge=diff3','-p0'],u(b'f',b'f')),
    ('merge done',{'f':B.replace(b'c',b'C')},['--merge','-p0'],u(b'f',b'f')),
    ('ws l',{'f':b'a\nb\nc  x\nd\ne\n'},['-l','-p0'],u(b'f',b'f',X.replace(b'-c',b'-c x '))),
    ('D',{'f':B},['-DFOO','-p0'],u(b'f',b'f')),
    ('numbered',{'f':B,'f.~3~':b''},['-b','-Vt','-p0'],u(b'f',b'f')),('z',{'f':B},['-b','-z','~','-p0'],u(b'f',b'f')),('B',{'f':B},['-b','-B','bk/','-p0'],u(b'f',b'f')),('Y',{'f':B},['-b','-Y','.d/','-p0'],u(b'f',b'f')),
    ('quoted',{'a b':B},['-p1'],u(b'"a/a b"',b'"b/a b"')),('quote odd',{"a'b c":B},['-p1'],u(b'"a/a\'b c"',b'"b/a\'b c"')),('utf8',{'é':B},['-p1'],u(b'"a/\\303\\251"',b'"b/\\303\\251"')),
    ('indent',{'f':B},['-p0'],b''.join(b'  '+l for l in u(b'f',b'f').splitlines(True))),
    ('readonly',{'f':(B,0o444)},['-p0'],u(b'f',b'f')),('readonly fail',{'f':(B,0o444)},['-p0','--read-only=fail'],u(b'f',b'f')),
    ('Index',{'f':B},['-p0'],b'Index: f\n'+X),('Prereq',{'f':B},['-p0'],b'Prereq: 9\n'+u(b'f',b'f')),('Prereq t',{'f':B},['-p0','-t'],b'Prereq: 9\n'+u(b'f',b'f')),
    ('bad opt',{},['--nope'],b''),('bad short',{},['-q'],b''),('bad p',{},['-px'],b''),('bad F',{},['-F','x'],b''),('extra',{'f':B},['f','p','z'],b''),('no arg',{},['-i'],b''),
    ('ambig',{},['--re'],b''),('bad fmt',{},['--reject-format=x'],b''),('bad V',{'f':B},['-b','-V','zz','-p0'],u(b'f',b'f')),('patchfile',{'f':B,'p':u(b'f',b'f')},['f','p'],b''),
    ]
    return c


def several():
    """Several patches in one input, and which name is taken."""
    B=b'a\nb\nc\nd\ne\n'; X=b'@@ -1,5 +1,5 @@\n a\n b\n-c\n+C\n d\n e\n'; Y=b'@@ -1,5 +1,5 @@\n-a\n+A\n b\n C\n d\n e\n'
    def u(a,b,x=X): return b'--- '+a+b'\n+++ '+b+b'\n'+x
    G=lambda a,b,*l: b'diff --git a/'+a+b' b/'+b+b'\n'+b''.join(x+b'\n' for x in l)
    W=X.replace(b'-c',b'-w'); L=b''.join(b'%d\n'%i for i in range(40))
    def hk(n,m,old,new,ctx=3,fn=b''):
        r=list(range(n-ctx,n+ctx+1)); out=b'@@ -%d,%d +%d,%d @@%s\n'%(n-ctx+1,2*ctx+1,m-ctx+1,2*ctx+1,fn)
        for i in r: out+= (b'-'+old+b'\n+'+new+b'\n') if i==n else b' %d\n'%i
        return out
    c=[
    ('twice',{'f':B},['-p0'],u(b'f',b'f')+u(b'f',b'f',Y)),('twice b',{'f':B},['-b','-p0'],u(b'f',b'f')+u(b'f',b'f',Y)),
    ('twice rej',{'f':B},['-p0','-f'],u(b'f',b'f',W)+u(b'f',b'f',W)),('git twice',{'f':B},['-p1','-b'],G(b'f',b'f',b'index 1..2 100644')+u(b'a/f',b'b/f')+G(b'f',b'f',b'index 2..3 100644')+u(b'a/f',b'b/f',Y)),
    ('criss',{'f':b'1\n','g':b'2\n'},['-p1'],G(b'f',b'g',b'similarity index 100%',b'rename from f',b'rename to g')+G(b'g',b'f',b'similarity index 100%',b'rename from g',b'rename to f')),
    ('r glob',{'f':B,'g':B},['-p0','-f','-r','R'],u(b'f',b'f',W)+u(b'g',b'g',W)),('o glob',{'f':B,'g':B},['-p0','-o','O'],u(b'f',b'f')+u(b'g',b'g')),
    ('o twice',{'f':B},['-p0','-o','O'],u(b'f',b'f')+u(b'f',b'f',Y)),
    ('rej hdr',{'f':L},['-p1'],b'junk\n--- a/f\t2020-01-01 00:00:00.000000000 +0000\n+++ b/f\t2021-01-01 00:00:00 +0000\n'+hk(9,9,b'x',b'y',fn=b' int main()')+hk(20,20,b'20',b'yy\n+zz')+hk(30,31,b'q',b'y')),
    ('rej git',{'f':L},['-p1'],G(b'f',b'f',b'index 1..2 100644')+u(b'a/f',b'b/f',hk(9,9,b'x',b'y'))),
    ('offset chain',{'f':b'n\n'*5+L},['-p0'],u(b'f',b'f',hk(9,9,b'9',b'y')+hk(20,20,b'20',b'y')+hk(30,30,b'q',b'y'))),
    ('offset neg1',{'f':L[2:]},['-p0'],u(b'f',b'f',hk(9,9,b'9',b'y'))),('verbose off',{'f':L[2:]},['-p0','--verbose'],u(b'f',b'f',hk(9,9,b'9',b'y')+hk(20,20,b'x',b'y'))),
    ('dir empties',{'d/e/f':b'a\n'},['-p0'],b'--- d/e/f\n+++ /dev/null\n@@ -1 +0,0 @@\n-a\n'),('dir keeps',{'d/e/f':b'a\n','d/z':b''},['-p0'],b'--- d/e/f\n+++ /dev/null\n@@ -1 +0,0 @@\n-a\n'),
    ('new deep',{},['-p1'],b'--- /dev/null\n+++ b/x/y/z\n@@ -0,0 +1 @@\n+a\n'),('new nop',{},[],b'--- /dev/null\n+++ b/x/y/z\n@@ -0,0 +1 @@\n+a\n'),('new both names',{},['-p1'],b'--- a/x/y\n+++ b/x/y\n@@ -0,0 +1 @@\n+a\n'),
    ('orig name',{},['-p1'],b'--- a/f.orig\n+++ b/f\n@@ -0,0 +1 @@\n+a\n'),('choose best',{'f':B,'f.orig':B},['-p0'],u(b'f.orig',b'f')),('choose posix',{'f':B,'f.orig':B},['--posix','-p0'],u(b'f.orig',b'f')),
    ('choose new',{'d/longer':B,'d/s':B},['-p0'],u(b'd/longer',b'd/s')),('deleted both exist',{'d/n':b'a\n'},['-p1'],b'diff --git a/d/n b/d/n\ndeleted file mode 100644\n--- a/d/n\n+++ /dev/null\n@@ -1 +0,0 @@\n-a\n'),
    ('empty file target',{'f':b''},['-p0'],b'--- /dev/null\n+++ f\n@@ -0,0 +1 @@\n+a\n'),('add to empty',{'f':b''},['-p0'],u(b'f',b'f',b'@@ -0,0 +1 @@\n+a\n')),('add to missing arg',{},['f'],u(b'f',b'f',b'@@ -0,0 +1 @@\n+a\n')),
    ('zero ctx',{'f':L},['-p0'],u(b'f',b'f',b'@@ -5,0 +6 @@\n+new\n@@ -10 +11 @@\n-9\n+N\n')),('zero shifted',{'f':b'n\n'+L},['-p0'],u(b'f',b'f',b'@@ -10 +10 @@\n-9\n+N\n')),
    ('zero far',{'f':B},['-p0'],u(b'f',b'f',b'@@ -50,0 +51 @@\n+new\n')),('begin anchor',{'f':b'n\n'+B},['-p0'],u(b'f',b'f',b'@@ -1,3 +1,4 @@\n+N\n a\n b\n c\n')),('end anchor',{'f':B+b'n\n'},['-p0'],u(b'f',b'f',b'@@ -3,3 +3,4 @@\n c\n d\n e\n+N\n')),
    ('end anchor F0',{'f':B+b'n\n'},['-p0','-F0'],u(b'f',b'f',b'@@ -3,3 +3,4 @@\n c\n d\n e\n+N\n')),
    ('Z',{'f':B},['-p0','-Z','-f'],u(b'f\t2020-01-01 00:00:00 +0000',b'f\t2021-01-01 00:00:00 +0000')),
    ('mode rej',{'f':(B,0o755)},['-p1'],G(b'f',b'f',b'old mode 100755',b'new mode 100644',b'index 1..2')+u(b'a/f',b'b/f',W)),
    ('git mode only R',{'f':(B,0o755)},['-R','-p1'],b'diff --git a/f b/f\nold mode 100644\nnew mode 100755\n'),('git rename missing',{},['-p1'],G(b'f',b'g',b'similarity index 100%',b'rename from f',b'rename to g')),
    ('git rename done',{'g':B},['-p1'],G(b'f',b'g',b'similarity index 100%',b'rename from f',b'rename to g')),('git symlink change',{'l':('link','x')},['-p1'],G(b'l',b'l',b'index 1..2 120000')+u(b'a/l',b'b/l',b'@@ -1 +1 @@\n-x\n\\ No newline at end of file\n+y\n\\ No newline at end of file\n')),
    ('git symlink del',{'l':('link','x')},['-p1'],G(b'l',b'l',b'deleted file mode 120000',b'index 1..0')+b'--- a/l\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n\\ No newline at end of file\n'),
    ('git p0',{'f':B},['-p0'],G(b'f',b'f',b'index 1..2 100644')+u(b'a/f',b'b/f')),('git del nonempty',{'n':b'q\n'},['-p1'],b'diff --git a/n b/n\ndeleted file mode 100644\nindex e69de29..0000000\n'),
    ('git new exists',{'n':b'q\n'},['-p1'],b'diff --git a/n b/n\nnew file mode 100644\nindex 0000000..e69de29\n'),
    ('abort 2nd',{'f':B,'g':B},['-p0'],u(b'f',b'f')+u(b'g',b'g')[:-12]),('abort git',{'f':B,'g':B},['-p1'],G(b'f',b'f')+u(b'a/f',b'b/f')+G(b'g',b'g')+u(b'a/g',b'b/g')[:-12]),
    ('miss then ok',{'g':B},['-p0'],u(b'f',b'f')+u(b'g',b'g')),('missing f',{},['-p0','-f'],u(b'f',b'f')),('missing t',{},['-p0','-t'],u(b'f',b'f')),('missing s',{},['-p0','-s'],u(b'f',b'f')),
    ('new trunc',{'f':B},['-p0','--dry-run','--verbose'],b'hi\n'+u(b'f',b'f')+b'bye\n'),
    ]
    return c


def odd():
    """Rejects, half context hunks, mail around a patch."""
    B=b'a\nb\nc\nd\ne\n'
    def u(a,b,x): return b'--- '+a+b'\n+++ '+b+b'\n'+x
    bad=b'@@ -1,5 +1,6 @@ fn(x)\n a\n+P\n-w\n+C\n c\n-d\n+D\n e\n'
    c=[
    ('order rej',{'f':B},['-p0','-f'],u(b'f\t2020-01-01',b'f\t2021-01-01',bad)),('order rej ctx',{'f':B},['-p0','-f','--reject-format=context'],u(b'f',b'f',bad)),
    ('order rej R',{'f':B},['-p0','-f','-R'],u(b'f',b'f',bad)),('order ok',{'f':B.replace(b'b',b'w')},['-p0','-f'],u(b'f',b'f',bad)),
    ('ctx rej to uni',{'f':b'z\n'},['-p0','--reject-format=unified'],b'*** f\tX\n--- f\tY\n*************** int q()\n*** 1,3 ****\n  a\n- b\n  c\n--- 1,2 ----\n'),
    ('ctx omitted old',{'f':B},['-p0'],b'*** f\n--- f\n***************\n*** 1,3 ****\n--- 1,4 ----\n  a\n+ Q\n  b\n  c\n'),
    ('rej new file',{'d/n':b'q\n'},['-p0','-f'],b'--- /dev/null\n+++ d/n\n@@ -0,0 +1 @@\n+x\n'),('del f missing',{},['-p0','-f'],b'--- d/n\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n'),('new exists t same',{'n':b'x\n'},['-p0','-t'],b'--- /dev/null\n+++ n\n@@ -0,0 +1 @@\n+x\n'),
    ('B abs',{'f':B},['-p0','-b','-B','/dev/shm/zz-none/'],u(b'f',b'f',b'@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n')),
    ('verbose names',{'f':B},['--verbose','-p0'],u(b'../f',b'/f',b'@@ -1 +1 @@\n-a\n+A\n')),
    ('blank ctx',{'f':b'a\n\nc\n'},['-p0'],u(b'f',b'f',b'@@ -1,3 +1,3 @@\n a\n\n-c\n+C\n')),('tab ctx munged',{'f':b'a\n\tb\nc\n'},['-p0'],u(b'f',b'f',b'@@ -1,3 +1,3 @@\n a\n\tb\n-c\n+C\n')),
    ('hash comment',{'f':B},['-p0'],b' # c\n'+b''.join(b' '+x for x in [b'--- f\n',b'+++ f\n',b'@@ -1 +1 @@\n',b'#hello\n',b'-a\n',b'+A\n'])),
    ('backwards',{'f':B*4},['-p0'],u(b'f',b'f',b'@@ -12 +12 @@\n-b\n+B\n@@ -3 +3 @@\n-c\n+C\n')),
    ('fuzz end',{'f':b'x\nb\nc\n'},['-p0'],u(b'f',b'f',b'@@ -1,4 +1,3 @@\n a\n b\n-c\n q\n')),
    ('version',{},['-v'],b''),('F-1',{},['-F','-1'],b''),('p huge',{},['-p99999999999999999999'],b''),('p neg',{},['-p','-1'],b''),
    ('git suffix',{'f':B},['-p1'],b'diff --git a/f b/f\nindex 1..2 100644\n--- a/f\n+++ b/f\n@@ -1 +1 @@\n-a\n+A\n-- \n2.40.1\n\n'),
    ('mail',{'f':B},['-p1'],b'From 1 Mon\nSubject: x\n\n---\n f | 2 +-\n 1 file changed\n\ndiff --git a/f b/f\nindex 1..2 100644\n--- a/f\n+++ b/f\n@@ -1 +1 @@\n-a\n+A\n-- \n2.40.1\n\n'),
    ('merge off',{'f':b'n\nn\n'+B},['--merge','-p0'],u(b'f',b'f',b'@@ -1,5 +1,5 @@\n a\n b\n-c\n+C\n d\n e\n')),
    ('merge b',{'f':B.replace(b'b',b'z')},['--merge','-p0'],u(b'f',b'f',b'@@ -1,5 +1,5 @@\n a\n b\n-c\n+C\n d\n e\n')),('merge rej all',{'f':b'1\n2\n'},['--merge','-p0'],u(b'f',b'f',b'@@ -1,5 +1,5 @@\n a\n b\n-c\n+C\n d\n e\n')),
    ('git new r/o dir',{},['-p1','--verbose'],b'diff --git a/n b/n\nnew file mode 100600\n--- /dev/null\n+++ b/n\n@@ -0,0 +1 @@\n+x\n'),
    ]
    return c


def names():
    """Names in headers, chains of git patches, line ends."""
    B=b'a\nb\nc\nd\ne\n'; X=b'@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n'; X2=b'@@ -1,3 +1,3 @@\n a\n B\n-c\n+Q\n'
    def u(a,b,x=X): return b'--- '+a+b'\n+++ '+b+b'\n'+x
    G=lambda a,b,*l: b'diff --git a/'+a+b' b/'+b+b'\n'+b''.join(x+b'\n' for x in l)
    rn=lambda a,b:G(a,b,b'similarity index 100%',b'rename from '+a,b'rename to '+b)
    cp=lambda a,b:G(a,b,b'similarity index 100%',b'copy from '+a,b'copy to '+b)
    ed=lambda n,x=X:G(n,n,b'index 1..2 100644')+u(b'a/'+n,b'b/'+n,x)
    F={n:B for n in ['f','f b','f b 2020-01-01','f 2020-01-01 00:00:00']}
    def nm(t): return ('name %r'%t,F,['-p0','--dry-run'],b'--- '+t+b'\n+++ '+t+b'\n'+X)
    c=[nm(t) for t in [b'f b',b'f b\t',b'f b\t2020-01-01',b'f 2020-01-01 00:00:00',b'f 2020-01-01 00:00:00 +0000',b'f b 2020-01-01',b'f  \t',b' f',b'./f',b'.//f',b'"f\\040b"',b'"f b" x',b'"f',b'f\r',b'f b 2020-01-01\tx']]
    c+=[('ren then edit new',{'f':B},['-p1'],rn(b'f',b'g')+ed(b'g')),('ren then edit old',{'f':B},['-p1'],rn(b'f',b'g')+ed(b'f')),('edit then ren',{'f':B},['-p1'],ed(b'f')+rn(b'f',b'g')),
    ('edit then copy',{'f':B},['-p1'],ed(b'f')+cp(b'f',b'g')),('copy then edit src',{'f':B},['-p1'],cp(b'f',b'g')+ed(b'f')),('edit edit dry',{'f':B},['-p1','--dry-run'],ed(b'f')+ed(b'f',X2)),('plain edit edit dry',{'f':B},['-p0','--dry-run'],u(b'f',b'f')+u(b'f',b'f',X2)),
    ('del then new',{'f':b'x\n'},['-p1'],G(b'f',b'f',b'deleted file mode 100644')+u(b'a/f',b'/dev/null',b'@@ -1 +0,0 @@\n-x\n')+G(b'f',b'f',b'new file mode 100755')+u(b'/dev/null',b'b/f',b'@@ -0,0 +1 @@\n+y\n')),
    ('del then new b',{'f':b'x\n'},['-p1','-b'],G(b'f',b'f',b'deleted file mode 100644')+u(b'a/f',b'/dev/null',b'@@ -1 +0,0 @@\n-x\n')+G(b'f',b'f',b'new file mode 100755')+u(b'/dev/null',b'b/f',b'@@ -0,0 +1 @@\n+y\n')),
    ('new then edit',{},['-p1'],G(b'f',b'f',b'new file mode 100644')+u(b'/dev/null',b'b/f',b'@@ -0,0 +1 @@\n+y\n')+ed(b'f',b'@@ -1 +1 @@\n-y\n+z\n')),
    ('new b',{},['-p1','-b'],G(b'f',b'f',b'new file mode 100644')+u(b'/dev/null',b'b/f',b'@@ -0,0 +1 @@\n+y\n')),('ren b',{'f':B},['-p1','-b'],rn(b'f',b'g')),('ren b over',{'f':B,'g':b'1\n'},['-p1','-b'],rn(b'f',b'g')),('del b',{'d/f':b'x\n'},['-p1','-b'],u(b'a/d/f',b'/dev/null',b'@@ -1 +0,0 @@\n-x\n')),
    ('ren to dir',{'q/f':B},['-p1'],rn(b'q/f',b'r/s/g')),('ren rej',{'f':b'1\n'},['-p1'],G(b'f',b'g',b'similarity index 90%',b'rename from f',b'rename to g')+u(b'a/f',b'b/g')),('ren dry',{'f':B},['-p1','--dry-run'],rn(b'f',b'g')),
    ('git R new',{'f':b'y\n'},['-p1','-R'],G(b'f',b'f',b'new file mode 100644')+u(b'/dev/null',b'b/f',b'@@ -0,0 +1 @@\n+y\n')),('git R del',{},['-p1','-R'],G(b'f',b'f',b'deleted file mode 100755')+u(b'a/f',b'/dev/null',b'@@ -1 +0,0 @@\n-x\n')),
    ('git R edit order',{'f':b'a\nB\nQ\n'},['-p1','-R'],ed(b'f')+ed(b'f',X2)),('git arg',{'z':B},['z'],ed(b'f')),('arg two',{'z':B,'f':B},['-p1','z'],u(b'f',b'f')+u(b'f',b'f',X2)),
    ]
    le=lambda f,p,*a:('le %r %r %r'%(f,p,a),{'f':f},['-p0','-f','-r','-','--no-backup-if-mismatch',*a],b'@@ -1,2 +1,2 @@\n'+p)
    c+=[le(b'a\r\nb\r\n',b' a\n-b\n+c\n','f'),le(b'x\r\nb\r\n',b' a\n-b\n+c\n','f'),le(b'x\nb\r\n',b' a\n-b\n+c\n','f'),le(b'x\r\nb\n',b' a\n-b\n+c\n','f'),le(b'a\r\nb\r\n',b' a\n-b\n+c\n','-l','f'),le(b'a\nb',b' a\n-b\n+c\n','f'),le(b'',b' a\n-b\n+c\n','f'),le(b'a\nb  \n',b' a\n-b\n+c\n','-l','f'),le(b'a\n b\n',b' a\n-b\n+c\n','-l','f'),le(b'a\nb c\n',b' a\n-bc\n+c\n','-l','f'),le(b'a\nb',b' a\n-b\n+c\n','-l','f')]
    return c


def options_given():
    """Quoting, options, environment."""
    B=b'a\nb\nc\nd\ne\n'; X=b'@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n'
    def u(a,b,x=X): return b'--- '+a+b'\n+++ '+b+b'\n'+x
    q=lambda n:('quote %r'%n,{n:B},['-s','--dry-run','--verbose',n],u(b'f',b'f'))
    c=[('q '+repr(n),{n:B},[n],X) for n in ['a!b','a#b','#a','~a','a~','a=b','{','{}','a{b','a}b','a[b','a]b','a^b','a%b','a+b','a,b','a@b','a:b','a\\b','a"b','a\'b','a\'b$c','a\nb','a\tb','a\x01b','a\x7fb','a?b','a|b','-a','*']if n[0]!='-']
    c+=[('style %s'%s,{"a 'b\n\x01é":B},['--quoting-style='+s,"a 'b\n\x01é"],X) for s in ['literal','shell','shell-always','c','escape','zz','s']]
    c+=[('opt %r'%(a,),{'f':B},a,X) for a in [['--dry','f'],['--ver'],['--versi'],['--strip'],['--strip','x','f'],['--input'],['--backup=x','f'],['-bs','f'],['-sp0','f'],['--merge=x','f'],['--merge=d','f'],['--read-only=x','f'],['--read-only=w','f'],['-x3','f'],['-x','f'],['-g1','f'],['-gx','f'],['-U','f'],['--posix','f','-s'],['f','-s'],['--','f'],['-V','num','-b','f'],['-V','n','-b','f'],['-b','-z','','f'],['-B','','f'],['-Y','','f'],['-V','','-b','f'],['-B','x','-V','t','-b','f'],['-D','1x','f'],['-D','','f'],['-r','','f'],['-o','','f'],['-d','','f'],['-i','','f'],['-i','-','f'],[''],['-e','f'],['-n','f'],['-c','f'],['-u','f'],['-T','-Z','f'],['--fuzz','f'],['-F','99','f'],['-R','-R','f'],['-F0x1','f'],['-p','+1','f'],['-p',' 1','f'],['-p','1 ','f']]]
    c+=[('env %r'%e,{'f':B},['-b','f'],X,e) for e in [{'SIMPLE_BACKUP_SUFFIX':'.b'},{'SIMPLE_BACKUP_SUFFIX':''},{'SIMPLE_BACKUP_SUFFIX':'a/b'},{'VERSION_CONTROL':'t'},{'PATCH_VERSION_CONTROL':'t','VERSION_CONTROL':'never'},{'VERSION_CONTROL':'zz'},{'QUOTING_STYLE':'c'},{'QUOTING_STYLE':'zz'},{'POSIXLY_CORRECT':'1'},{'VERSION_CONTROL':'none'},{'PATCH_GET':'x'}]]
    return c


def sides():
    """Lost lines at the end, -s, hunks with an empty side."""
    B=b'a\nb\nc\nd\ne\n'
    def u(x): return b'--- f\n+++ f\n'+x
    c=[('chop %d'%n,{'f':b'a\nb\n'+b'\n'*n},['-p0'],u(b'@@ -1,%d +1,%d @@\n a\n-b\n+B\n'%(2+n,2+n))) for n in (1,2,3,4)]
    c+=[('chop one gone',{'f':b'a\nb\n\n\n'},['-p0'],u(b'@@ -1,4 +1,4 @@\n a\n-b\n+B\n\n')),('chop then patch',{'f':b'a\nb\n\n'},['-p0'],u(b'@@ -1,3 +1,3 @@\n a\n-b\n+B\n')+u(b'@@ -1 +1 @@\n-a\n+A\n')),
    ('cut in old',{'f':B},['-p0'],u(b'@@ -1,5 +1,5 @@\n a\n b\n')),('cut before new',{'f':B},['-p0'],u(b'@@ -1,3 +1,3 @@\n a\n-b\n')),('cut 1 short new',{'f':b'a\nb\n\n'},['-p0'],u(b'@@ -1,2 +1,3 @@\n a\n-b\n+B\n'))]
    for l in [b'@@\r',b'@@x',b'@@ x',b'@@  x ',b'@@\tx',b'@',b'@@@']: c.append(('label %r'%l,{'f':b'z\n'},['-f','f'],b'@@ -1 +1 @@\n'.replace(b'@@\n',l+b'\n')+b'-a\n+b\n'))
    R=b'@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n'
    c+=[('silent rej',{'f':b'z\n'},['-s','-p0'],u(R)),('silent skip',{'f':b'a\nB\nc\n'},['-s','-p0'],u(R)),('silent N',{'f':b'a\nB\nc\n'},['-s','-N','-p0'],u(R)),('silent new',{'f':b'a\n'},['-s','-p0'],b'--- /dev/null\n+++ f\n@@ -0,0 +1 @@\n+x\n'),('silent miss f',{},['-s','-f','-p0'],u(R)),('silent notdel',{'f':b'a\nb\n'},['-s','-p0'],b'--- f\n+++ /dev/null\n@@ -1 +0,0 @@\n-a\n'),('silent git bin',{'f':B},['-s','-p1'],b'diff --git a/f b/f\nindex 1..2 100644\nGIT binary patch\nliteral 3\nK\n\n'),('silent ro',{'f':(b'a\nb\nc\n',0o444)},['-s','-p0'],u(R)),('silent offset',{'f':b'z\na\nb\nc\nd\n'},['-s','-p0'],u(R)),('silent dry rej',{'f':b'z\n'},['-s','--dry-run','-p0'],u(R))]
    for f in (b'z\n',b'',b'z\ny\n',b'z\ny\nx\nw\n',b'a\nc\n',b'q\na\nc\n'):
      for n,h in (('del ctx',b'@@ -1,3 +1,2 @@\n a\n-b\n c\n'),('del only',b'@@ -1 +0,0 @@\n-b\n'),('del 2 of',b'@@ -2 +1,0 @@\n-b\n'),('chg',b'@@ -1 +1 @@\n-b\n+c\n'),('delmid',b'@@ -5,3 +5,2 @@\n a\n-b\n c\n'),('del b2',b'@@ -1,2 +1 @@\n a\n-b\n')):
        c.append(('%s on %r'%(n,f),{'f':f},['-p0'],u(h)))
    for f in (b'z\n',b'',b'x\n'):
      for a in ([],['-f'],['-t'],['-N'],['-R'],['-R','-f']):
        c.append(('zero add %r %r'%(f,a),{'f':f},['-p0',*a],u(b'@@ -0,0 +1 @@\n+x\n')))
        c.append(('devnull add %r %r'%(f,a),{'f':f},['-p0',*a],b'--- /dev/null\n+++ f\n@@ -0,0 +1 @@\n+x\n'))
    return c


def moves():
    """Renames and copies with either name present."""
    B=b'a\nb\nc\n'; C=b'1\n2\n3\n'; X=b'@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n'
    def g(a,b,w,h=b'',ix=b'index 1234567..89abcde 100644\n'): return b'diff --git a/'+a+b' b/'+b+b'\nsimilarity index 90%\n'+w+b' from '+a+b'\n'+w+b' to '+b+b'\n'+((ix+b'--- a/'+a+b'\n+++ b/'+b+b'\n'+h) if h else b'')
    c=[]
    for w in (b'rename',b'copy'):
      for a,b in ((b'd/e/h',b'd/g'),(b'd/g',b'd/e/h'),(b'f',b'g'),(b'q/f',b'g')):
        for h in (b'',X):
          for args in (['-p1'],['-p1','-R'],['-p1','-o','O'],['-p1','-f','-b']):
            for files in ({a.decode():B,b.decode():C},{a.decode():B},{b.decode():B},{}):
              c.append(('%s %s>%s h%d %s %s'%(w.decode(),a.decode(),b.decode(),len(h)>0,args[1:],sorted(files)),files,args,g(a,b,w,h)))
    E=b'diff --git a/f b/f\nindex 1..2 100644\n--- a/f\n+++ b/f\n'+X
    c+=[('edit ren %s'%a,{'f':B},['-p1',*a],E+g(b'f',b'g',b'rename')) for a in ([],['--posix'],['-f'])]
    N=b'diff --git a/f b/f\nnew file mode 100644\nindex 1..2\n--- /dev/null\n+++ b/f\n@@ -0,0 +1 @@\n+x\n'
    c+=[('new ren %s'%a,{'f':b''} if e else {},['-p1',*a],N+g(b'f',b'g',b'rename')) for a in ([],['--posix']) for e in (0,1)]
    # deletion-only context hunks that are applied already
    D=b'*** f\n--- f\n***************\n*** 1,3 ****\n  a\n- b\n  c\n--- 1,2 ----\n'; D2=D+b'  a\n  c\n'; I=b'*** f\n--- f\n***************\n*** 1,2 ****\n--- 1,3 ----\n  a\n+ b\n  c\n'
    for f in (b'a\nc\n',b'a\nc\nd\n',b'0\na\nc\nd\n',b'a\nb\nc\n'):
      for n,d in (('D',D),('D2',D2),('I',I)):
        for a in ([],['-F0'],['-R'],['-R','-F0'],['-F1']): c.append(('ctx %s %r %s'%(n,f,a),{'f':f},['-p0',*a],d))
    for a in ([],['-p1'],['-p1','f'],['f'],['-p0','f'],['-p0','-o','O'],['-p0','-o','O','f'],['--posix','-p0'],['-o','O','f']):
      for d in (b'Index: f\n1c1\n< q\n---\n> r\n',b'Index: f\n--- f\n+++ f\n@@ -1 +1 @@\n-q\n+r\n',b'Index: x/f\n1c1\n< q\n---\n> r\n'):
        c.append(('index %s %r'%(a,d[:14]),{'f':B},['-f',*a],d))
    return c


def backups():
    """One file patched twice."""
    L=[b'%d\n'%i for i in range(1,41)]
    A=b''.join(L)
    def hk(n,shift=0,bad=0,new=b'NEW'):
        r=[L[i-1] for i in range(n-3,n+4)]
        if bad==1: r[0]=b'zz\n'
        if bad==2: r[3]=b'zz\n'
        o=r[:3]+[b'-'+r[3]]; s=b'@@ -%d,7 +%d,7 @@\n'%(n-3+shift,n-3+shift)
        return s+b''.join(b' '+x for x in r[:3])+b'-'+r[3]+b'+'+new+b'%d\n'%n+b''.join(b' '+x for x in r[4:])
    def pt(f,k,n,git):
        b={'clean':hk(n),'offs':hk(n,2),'fuzz':hk(n,0,1),'fail':hk(n,0,2),'part':hk(n)+hk(n+8,0,2)}[k]
        h=b'--- a/'+f+b'\n+++ b/'+f+b'\n'+b
        return (b'diff --git a/'+f+b' b/'+f+b'\nindex 1..2 100644\n' if git else b'')+h
    c=[]
    for git in (0,1):
      for args in ([],['-b'],['--posix']):
        for mode in (0o644,0o444):
          for k1 in ('clean','offs','fuzz','fail','part'):
            for k2 in ('clean','offs','fuzz','fail','part'):
              c.append(('%s %s %s %s>%s'%('git' if git else 'plain',args,oct(mode),k1,k2),{'f':(A,mode)},['-p1','-f',*args],pt(b'f',k1,5,git)+pt(b'f',k2,20 if k2!='part' else 19,git)))
    return c


def escapes():
    """Names and links that lead out of the folder."""
    B=b'a\nb\nc\n'; X=b'@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n'; N=b'@@ -0,0 +1 @@\n+x\n'
    g=lambda a,b,ex=b'',h=b'': b'diff --git a/'+a+b' b/'+b+b'\n'+ex+((b'--- a/'+a+b'\n+++ b/'+b+b'\n'+h) if h else b'')
    R=b'similarity index 100%\nrename from f\nrename to g\n'; Z=b'new file mode 100644\nindex 0000000..1111111\n'
    c=[]
    for a in ([],['-f'],['-s'],['-R'],['--dry-run'],['-o','O'],['--verbose']):
      A=['-d','w','-p1',*a]
      fs={'w/f':B,'out/v':B,'w/l':('link','../out'),'w/in':('link','sub'),'w/sub/v':B,'w/loop':('link','loop')}
      for n,p in (('git ..',g(b'../out/v',b'../out/v',b'',X)),('ren ..',g(b'f',b'../out/r',R)),('ren from ..',g(b'../out/v',b'g',R)),('git new l',g(b'l/n',b'l/n',Z,N).replace(b'--- a/l/n',b'--- /dev/null')),('new l',b'--- /dev/null\n+++ b/l/n\n'+N),
         ('edit l',b'--- a/l/v\n+++ b/l/v\n'+X),('git edit l',g(b'l/v',b'l/v',b'',X)),('ren l',g(b'f',b'l/r',R)),('new in',b'--- /dev/null\n+++ b/in/n\n'+N),('edit in',b'--- a/in/v\n+++ b/in/v\n'+X),('ren in',g(b'f',b'in/r',R)),('loop',b'--- /dev/null\n+++ b/loop/n\n'+N),('new ..',b'--- /dev/null\n+++ b/../out/n\n'+N),('new abs',b'--- /dev/null\n+++ b//out/n\n'+N),('under file',b'--- /dev/null\n+++ b/f/n\n'+N),('del l',b'--- a/l/v\n+++ /dev/null\n@@ -1,3 +0,0 @@\n-a\n-b\n-c\n')):
        c.append(('out %s %s'%(n,a),fs,A,p))
    return c


W = [b'a', b'b', b'c', b'x y', b'', b'\tq', b'  z', b'}', b'int main()', b'#if', b'-- ', b'+x', b'-y', b'long line here', b'k']
tmp = tempfile.mkdtemp(prefix='pf.', dir='/dev/shm')
def damaged():
    """Good patches with one line lost, doubled, changed or added. Ours may refuse more than GNU patch, but never take
    what it refuses, or write another file."""
    F = {'f': b''.join(b'%c\n' % c for c in b'abcdefghijkl'), 'q': b'k\n'}
    sets = [(['-p0'], b"""*** f
--- f
***************
*** 1,4 ****
  a
! b
  c
  d
--- 1,4 ----
  a
! B
  c
  d
***************
*** 8,10 ****
  h
- i
  j
--- 8,9 ----
***************
*** 11,12 ****
--- 10,12 ----
  k
+ x
  l"""), (['-p0'], b"""--- f
+++ f
@@ -1,4 +1,4 @@
 a
-b
+B
 c
 d
@@ -8,3 +8,2 @@
 h
-i
 j
--- q
+++ q
@@ -1 +1 @@
-k
+K"""), (['-p0', 'f'], b"""2,3c2
< b
< c
---
> B
5d3
< e
8a7,8
> x
> y"""), (['-p1'], b"""diff --git a/f b/f
index 123..456 100644
--- a/f
+++ b/f
@@ -1,4 +1,4 @@
 a
-b
+B
 c
 d
diff --git a/z b/z
new file mode 100644
index 0000000..123
--- /dev/null
+++ b/z
@@ -0,0 +1,2 @@
+1
+2""")]
    for args, good in sets:
        l = good.split(b'\n')
        for i in range(len(l) + 1):
            made = [('add %r' % x, l[:i] + [x] + l[i:]) for x in (b'\\ No newline at end of file', b'', b'junk', b'*' * 15, b'  z', b'! z')]
            if i < len(l):
                made += [('lose', l[:i] + l[i + 1:]), ('double', l[:i + 1] + l[i:]), ('stop before', l[:i])]
                made += [('begin with %c in' % c, l[:i] + [b'%c' % c + l[i][1:]] + l[i + 1:]) for c in b'!+- *<>@\\']
                if b'mode' not in l[i]: made.append(('end otherwise in', l[:i] + [l[i][:-1] + b'?'] + l[i + 1:]))
            for how, x in made: yield f'damaged: {how} line {i + 1} of {l[0]!r}', F, args, b'\n'.join(x) + b'\n'


def mistyped():
    """Normal diffs with one byte lost, added or swapped with the next one. Here the answers have to be the same: GNU
    patch says what is wrong with a command, and never takes one for the end of the patch."""
    F = {'f': b''.join(b'%c\n' % c for c in b'abcdefghijklmnop')}
    for good in (b'2,3c2\n< b\n< c\n---\n> B\n12d10\n< l\n', b'8a9,10\n> x\n> y\n10,11c12,13\n< j\n< k\n---\n> J\n> K\n',
                 b'1d0\n< a\n3a3\n> 2c2\n15,16d15\n< o\n< p\n', b'Index: f\n5c5\n< e\n---\n> E\n9a10\n> 1\n\\ No newline at end of file\n'):
        made = {good[:i] + x + good[i:] for i in range(len(good) + 1) for x in [b'%c' % c for c in b' \t\n\r0139,-acdx<>\\']}
        made |= {good[:i] + good[i + 1:] for i in range(len(good))} | {good[:i] + good[i:i + 2][::-1] + good[i + 2:] for i in range(len(good) - 1)}
        for x in sorted(made):
            for o in ([], ['-R', '--verbose']): yield 'mistyped', F, [*o, *([] if good.startswith(b'Index') else ['f'])], x
    for a in ('9', '9,9', '9,8', '9,7', '9,10', ' 9 , 10 ', '0', '0,0', '9,', '9' * 20):
        for c in 'acdx2,-\n':
            for b in ('7', '7,7', '7,6', '7,5', '7,8', ' 7 , 8 ', '7,', '', '9' * 20):
                for rows in (b'> x\n', b'< i\n', b'< i\n< j\n', b'< i\n---\n> x\n', b'< i\n> x\n'): yield 'mistyped', F, ['f'], b'2a3\n> X\n' + f'{a}{c}{b}\n'.encode() + rows


def trusting(a, b):
    """Whether ours took what GNU patch refused, or wrote something else. When GNU patch crashes, nothing is known."""
    return b[0] == 0 and (a[0] in (1, 2) or a[0] == 0 and a[3] != b[3])


def more():
    """Found with random patches, each once wrong here."""
    q = b'b\n1\n'; new = b'--- /dev/null\n+++ f\n@@ -0,0 +1 @@\n+new\n'; end = b'\\ No newline at end of file\n'
    for before in (b'--- q\n+++ q\n', b'*** q\n--- q\n', b'*** q\n', b'*** q\n junk\n', b'Index: q\n--- q\n+++ q\n junk\n', b'+++ q\n'):
        for o in ([], ['--posix']): yield f'more: header without hunks {before!r}', {'q': q, 'f': b''}, ['-p0', *o], before + new
    n = {'g': b'a\n', 'd/g': b'c\n', 'e': b'', 'd/e': b'', 'longer': b'x\n'}
    for a, z in itertools.permutations(('g', 'd/g', 'e', 'd/e', 'longer', 'no', 'd/no', '/dev/null'), 2):
        for k in (b'@@ -0,0 +1 @@\n+X\n', b'@@ -1 +0,0 @@\n-a\n', b'@@ -1 +1 @@\n-a\n+X\n'):
            for o in ([], ['-R'], ['--posix'], ['-f']): yield f'more: names {a} {z}', n, ['-p0', *o], f'--- {a}\n+++ {z}\n'.encode() + k
    v = b''.join(b'%d\n' % i for i in range(1, 21))
    for k in (b'1a2\n> X\n', b'2a2\n> X\n', b'6a2\n> X\n', b'4d3\n< 4\n', b'5a6\n> Y\n', b'9a9\n> Y\n'):
        for first in (b'5a6\n> X\n', b'5,8d4\n< 5\n< 6\n< 7\n< 8\n', b'1,3d0\n< 1\n< 2\n< 3\n'): yield 'more: hunks out of order', {'f': v}, ['-p0'], b'Index: f\n' + first + k
    for c in (1, 2, 3):
        half = b'*** f\n--- f\n***************\n*** %d,%d ****\n' % (10 - c, 10 + c) + b''.join((b'- %d\n' if i == 10 else b'  %d\n') % i for i in range(10 - c, 11 + c)) + b'--- %d,%d ----\n' % (10 - c, 9 + c)
        for t in (b'', b'-- \n', b'--- q\n+++ q\n@@ -1 +1 @@\n-b\n+B\n', b'- x\n', b'text\n'):
            for o in ([], ['-F0'], ['-F3'], ['-R']): yield f'more: half a hunk, then {t!r}', {'f': v, 'q': q}, ['-p0', *o], half + t
    for kind, rows in itertools.product((b'rename', b'copy'), (b'', b'--- a/q\n+++ b/r\n@@ -1 +0,0 @@\n-a\n')):
        for there in ({'q': b''}, {'q': b'a\n'}, {'q': b'', 'r': b''}, {'q': b'a\n', 'r': b'x\n'}, {'r': b''}):
            for o in ([], ['-R'], ['-b'], ['-t'], ['--dry-run']): yield 'more: -E and a file that moves and is empty', there, ['-p1', '-E', *o], b'diff --git a/q b/r\nsimilarity index 90%%\n%s from q\n%s to r\n' % (kind, kind) + rows
    for x in (b'9c10<,11', b'1ca18', b'9', b'5c', b'3,4x', b'>q'):
        for y in (b'', b'x\n', b'>c\n'): yield 'more: where a normal diff begins', {'f': v}, ['f', '--verbose'], b'4a5\n' + y + x + b'\n< 5\n9d8\n< 9\n'
    for t in (b'2c2\n< 2\n---\n> B\n5a6\n> X\n', b'Index: f\n2c2\n< 2\n---\n> B\n5a6\n> X\n', b'--- f\n+++ f\n@@ -1,3 +1,3 @@\n 1\n-2\n+B\n 3\n@@ -8 +8 @@\n-8\n+H\n', b'*** f\n--- f\n***************\n*** 1,2 ****\n  1\n! 2\n--- 1,2 ----\n  1\n! B\n***************\n*** 8 ****\n! 8\n--- 8 ----\n! H\n'):
        l = t.splitlines(True)
        for i in range(len(l) + 1):
            for x in (b'#\n', b'# < 2\n', b'#> y\n#1c1\n'): yield 'more: a comment in a diff', {'f': v}, ['f', '--verbose'], b''.join(l[:i] + [x] + l[i:])
    lost = b'\\ No newline at end of file\n'
    for t in (b'1a2\n> \n' + lost, b'2c2,3\n< b\n---\n> \n> \n' + lost, b'1c1\n< a\n---\n> \n' + lost, b'0a1\n> \n' + lost + b'1a3\n> \n' + lost, b'@@ -1,2 +1,3 @@\n a\n b\n+\n' + lost, b'***************\n*** 1 ****\n--- 1,2 ----\n  a\n+ \n' + lost, b'2a3\n> c\n'):
        for x in (b'a\nb\nc\n', b'a\nb', b'a\n', b''):
            for o in ([], ['-R'], ['-DX']): yield 'more: an empty line without an end', {'f': x}, [*o, 'f'], t
    for i in (b' ', b'  ', b'\t', b'X'):
        for x in (b'---', b'x ---', b'\n' + i + b'---', b'ab\n' + i + b'---', i[:-1] + b'---'): yield 'more: a line that is indented less', {'q': q}, [], b'Index: q\n' + i + b'2c2\n' + i + b'< 1\n' + x + b'\n' + i + b'> one\n'
    for x in (b'q\t', b'q ', b'q\tx', b'q x', b'"q"', b'"q"\t', b'q\r'):
        for t in (b'2c2\n< 1\n---\n> one\n', b'@@ -2 +2 @@\n-1\n+one\n'): yield f'more: Index: {x!r}', {'q': q, 'q x': q}, [], b'Index: ' + x + b'\n' + t
    for head in (b'Index: q\n', b'--- q\n', b'*** q\n', b'--- q\n+++ q\n'):
        for t in (b'2c2\n< 1\n---\n> one\n', b'@@ -2 +2 @@\n-1\n+one\n', b'***************\n*** 2 ****\n! 1\n--- 2 ----\n! one\n'):
            for a, b in itertools.product((head, head.replace(b'\n', b'\r\n')), (t, t.replace(b'\n', b'\r\n'))): yield 'more: CR LF in one part', {'q': q}, ['q'], a + b
    for x in (b'', b'***', b'****x', b'**9', b'x****'): yield 'more: the end of a context range', {'q': q}, ['q', '--verbose'], b'*** q\n--- q\n***************\n*** 1,2 ' + x + b'\n  z\n! z\n--- 1,2 ----\n  z\n! Z\n'
    yield 'more: a normal diff without hunks, and then one', {'f': v}, ['f'], b'12,13c12\n   12\n< 13\n---\n> x\n17d15\n< 20\n'
    for t in (b'28a9\n> x\n2a12\n> y\n', b'28a9\n> x\n9a12\n> y\n', b'28a9\n> x\n30a12\n> y\n', b'28a9\n> x\n2d12\n< 1\n'):
        for o in ([], ['-DX'], ['-R']): yield 'more: lines behind the end, and then others', {'q': q}, [*o, 'q'], t
    yield 'more: far behind the end', {'q': q}, ['q'], b'@@ -1000000000000000001 +1 @@\n-1\n+one\n'
    for h in (b'', b'text\n', b'Prereq: x\n'): yield 'more: a context hunk without a name', {'f': b'a\n'}, ['-p0'], h + b'***************\n*** 1 ****\n! a\n--- 1 ----\n! X\n'
    for t in (b'b\n', q, b'0\nb\n'):
        for o in ([], ['--posix'], ['--posix', '-E'], ['-E']): yield 'more: what is left of a file that goes', {'q': t}, ['-p0', *o], b'--- q\n+++ /dev/null\n@@ -1 +0,0 @@\n-b\n'
    cr = {'q': b'b\r\n1\r\n'}; hunk = b'@@ -1,2 +1,2 @@\n-b\n+B\n 1\n'
    for h in (b'1,5d0\n--- q\n x\r\n', b'1c1\n< x\r\n--- q\n+++ q\n', b'--- q\n x\r\n'):
        for b in (hunk, hunk.replace(b'\n', b'\r\n')): yield f'more: CR LF before a hunk {h!r}', cr, ['-p0'], h + b
    for x in (b'===\n', b'x\n', b''): yield 'more: a normal diff with a line in between', {'q': q}, ['-p0'], b'Index: q\n1d0\n' + x + b'< b\n'
    for u in (b'--- q\n', b'--- q\n+++ q\n'): yield 'more: no file, and then a name', {'q': q}, ['-p0'], b'--- /dev/null\n' + u + b'@@ -0,0 +1 @@\n+X\n'
    gone = b'--- q\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-b\n-1\n'
    for o in ([], ['-f'], ['-b'], ['-f', '-b'], ['-t']): yield 'more: removed twice', {'q': q}, ['-p0', *o], gone + gone
    three = b' b\n-1\n+one\n'; h28 = b'--- q\n+++ q\n'
    for x in ('@@ - 1,2 +1,2 @@', '@@ -1 ,2 +1,2 @@', '@@ -1, 2\t+ 1 , 2  @@', '@@  -1,2 +1,2 @@', '@@ -1,2+1,2 @@', '@@ -+1,2 +1,2 @@', '@@ -1,,2 +1,2 @@', '@@ -1,2 +1,2@@'): yield f'more: blanks {x}', {'q': q}, ['-p0'], h28 + x.encode() + b'\n' + three
    for o in ('*** 1,2 ****', '***  1 , 2 ****', '***\t1,2 ****', '*** 1,2', '***1,2 ****'):
        for n in ('--- 1,2 ----', '---  1 , 2 ----', '---1,2 ----'): yield f'more: blanks {o} {n}', {'q': q}, ['-p0'], f'*** q\n--- q\n***************\n{o}\n  b\n! 1\n{n}\n  b\n! one\n'.encode()
    for x in (b'2c2', b' 2c2', b'\t2c2', b'2 c2', b'2c 2', b'2, 2c2'): yield f'more: blanks {x}', {'q': q}, ['q'], x + b'\n< 1\n---\n> one\n'
    ok = h28 + b'@@ -1,2 +1,2 @@\n' + three
    for i in range(len(ok) + 1):
        if i == 0 or ok[i - 1:i] == b'\n' or i % 7 == 0: yield 'more: a zero byte', {'q': q}, ['-p0'], ok[:i] + b'\0' + ok[i:]
    for x in (ok + b'x\0\n', ok + b'@@ -9 +9 @@\0\n-x\n+y\n', b'2c2\n< 1\n---\n> \0\n', b'2c2\n< 1\n---\0\n> o\n', b'2d\0\n1d\n', b'2c\nx\0\n.\n'): yield 'more: a zero byte', {'q': q}, ['q'], x
    bad = ok.replace(b'-1\n', b'-zz\n'); far = h28 + b'@@ -4,2 +4,2 @@\n' + three
    for o in ([], ['-b'], ['--posix'], ['--posix', '-b'], ['--posix', '--backup-if-mismatch'], ['--no-backup-if-mismatch']):
        for x in (far, bad, ok + bad, far + bad, bad + bad, bad + ok, ok + far): yield 'more: backups', {'q': q}, ['-p0', *o], x
        for t in ('no', 'd/no'): yield 'more: no such file', {'q': q}, [t, '-f', *o], bad
    for stars in (7, 8, 14, 16): yield f'more: {stars} stars', {'f': b'a\nb\nc\nd\n'}, ['-p0'], b'*** f\n--- f\n***************\n*** 1 ****\n! a\n--- 1 ----\n! A\n' + b'*' * stars + b'\n*** 4 ****\n! d\n--- 4 ----\n! D\n'
    t = b'\t2020-01-02 03:04:05 +0100\n'; heads = [b'Index: f\n']
    for A, B in ((b'/dev/null' + t, b'f' + t), (b'f' + t, b'/dev/null' + t), (b'f' + t, b'f\t1970-01-01 00:00:00 +0000\n')): heads += [b'*** ' + A + b'--- ' + B, b'--- ' + A + b'+++ ' + B]
    for h, x, v, o in itertools.product(heads, (b'0a1,2\n> k\n> m\n', b'1,2d0\n< k\n< m\n', b'1,2c1\n< k\n< m\n---\n> z\n'), (None, b'', b'k\nm\n', b'k\nm\nx\n'), (['-f'], ['-N'], ['-f', '-R'], ['-f', '-E'], ['-f', '-b'])):
        yield 'more: a normal diff whose header has a file come or go', {} if v is None else {'f': v}, ['-p0', *o], h + x
    for c in (b'1c', b'1c ', b'1,c1', b'1c1,', b'1c1\t', b'1,,2c1', b'2a'): yield f'more: normal {c!r}', {'q': q, 'f': b'x\n'}, ['-p0'], b'Index: q\n' + c + b'\n< b\n---\n> Q\n--- f\n+++ f\n@@ -1 +1 @@\n-x\n+X\n'
    for what in (b'new', b'deleted'):
        for o in ([], ['-R']):
            for t in (b'', q): yield f'more: git {what} file with --posix', {'q': t}, ['--posix', '-p1', *o, 'q'], b'diff --git a/q b/q\n' + what + b' file mode 100644\n'
    for h in (b'@@ -1,2 +1,2 @@\n-b\n+B\n 1\n', b'@@ -0,0 +1 @@\n+B\n'):
        for x in (b'', b'index 1..2\n', b'new file mode 100644\n', b'deleted file mode 100644\n'): yield f'more: git without names {x!r}', {'q': q}, ['-p1'], b'diff --git a/q b/q\n' + x + h
    for form in (b'*** f\n--- f\n***************\n*** 1,2 ****\n  a\n! b\n' + end + b'--- 1,2 ----\n  a\n! c\n', b'--- f\n+++ f\n@@ -1,2 +1,2 @@\n a\n-b\n' + end + b'+c\n'):
        for o in ([], ['-R']): yield 'more: -D without a line feed', {'f': b'a\nc\n' if o else b'a\nb'}, ['-DX', '-p0', *o], form
    big = b''.join(b'%d\n' % i for i in range(1, 12))
    edit = b'diff --git a/q b/q\n--- a/q\n+++ b/q\n@@ -1,3 +1,3 @@\n-1\n+one\n 2\n 3\n'; other = b'diff --git a/w b/w\n--- a/w\n+++ b/w\n@@ -1 +1 @@\n-w\n+W\n'
    yield 'more: an edit, and then a move over another', {'q': big, 'w': b'w\n'}, ['-p1'], edit + other + b'diff --git a/q b/w\nsimilarity index 100%\nrename from q\nrename to w\n'


def text(r, n, crlf=False):
    l = [r.choice(W) if r.random() < .6 else b'%d' % i for i in range(n)]
    s = b''.join(x + (b'\r\n' if crlf else b'\n') for x in l)
    return s[:-1] if s and r.random() < .15 else s
def edit(r, s, k):
    l = s.splitlines(True)
    for _ in range(k):
        i = r.randrange(len(l) + 1); c = r.random()
        if c < .35 and i < len(l): del l[i:i + r.choice([1, 1, 2, 4])]
        elif c < .7: l[i:i] = [r.choice(W) + b'\n' for _ in range(r.choice([1, 1, 2, 3]))]
        elif i < len(l): l[i] = r.choice(W) + b'\n'
    l = [x if x.endswith(b'\n') or i == len(l) - 1 else x + b'\n' for i, x in enumerate(l)]
    s = b''.join(l)
    if s and r.random() < .08: s = s[:-1] if s.endswith(b'\n') else s + b'\n'
    return s
def diff(r, a, b, flags):
    for n, s in (('o', a), ('n', b)): open(f'{tmp}/{n}', 'wb').write(s)
    return subprocess.run([DIFF, '-a', *flags, 'o', 'n'], cwd=tmp, env=ENV, capture_output=True).stdout
def body(d): return d.split(b'\n', 2)[2] if d.count(b'\n') >= 2 else d
def style(r): return r.choice([['-u'], ['-u'], ['-u'], ['-U1'], ['-U0'], ['-U2'], ['-U5'], ['-up'], ['-c'], ['-c'], ['-C1'], ['-C0'], ['-n0']])
def head(r, st, a, b):
    s1, s2 = (b'--- ', b'+++ ') if st[0][1] in 'uU' else (b'*** ', b'--- ')
    t = r.choice([b'', b'\t2020-01-02 03:04:05.000000000 +0000', b'\t2020-01-02 03:04:05 +0100'])
    return s1 + a + t + b'\n' + s2 + b + t + b'\n'
def options(r):
    o = []
    for p, c in ((.12, ['-R']), (.12, ['-N']), (.1, ['-f']), (.1, ['-t']), (.12, ['-l']), (.1, ['-F0']), (.05, ['-F1']), (.05, ['-F3']), (.12, ['-b']), (.06, ['-E']), (.1, ['--dry-run']), (.1, ['--verbose']), (.08, ['-s']),
                 (.03, ['-r', 'R']), (.03, ['-r', '-']), (.04, ['-o', 'O']), (.03, ['-o', '-']), (.04, ['--binary']), (.04, ['-DX']), (.05, ['--posix']), (.05, ['--no-backup-if-mismatch']), (.04, ['--reject-format=context']), (.04, ['--reject-format=unified']),
                 (.03, ['-Vt']), (.02, ['-z', '~']), (.02, ['-B', 'k/']), (.02, ['-Y', 'k/']), (.03, ['-u'])):
        if r.random() < p: o += c
    if '--dry-run' in o and '-o' in o: o.remove('--dry-run')  # GNU writes the file all the same
    return o
def one(r, kind):
    names = ['f', 'd/g', 'd/e/h', 'new name', 'q'] ; files = {}; out = b''; opts = options(r); prefix = r.random() < .8
    count = 1 if kind == 'plain' else r.choice([1, 2, 3])
    for k in range(count):
        n = r.choice(names); st = ['-u'] if kind == 'git' else style(r)
        old = files.get(n) if n in files and r.random() < .5 else text(r, r.choice([0, 1, 2, 5, 9, 20, 60]), r.random() < .06)
        if isinstance(old, tuple): old = old[0]
        new = edit(r, old, r.choice([1, 1, 2, 3, 6])); c = r.random()
        if c < .08: old = b''
        elif c < .16: new = b''
        elif c < .2: old, new = new, old
        if n not in files:
            x = r.random(); t = old if x < .45 else new if x < .55 else edit(r, old, r.choice([1, 2, 4])) if x < .9 else text(r, 3) if x < .95 else None
            if t is not None: files[n] = (t, r.choice([0o644, 0o644, 0o644, 0o755, 0o600, 0o444]))
        if st == ['-n0']:
            d = diff(r, old, new, []); out += r.choice([b'', b'Index: ' + n.encode() + b'\n']) + d; continue
        d = body(diff(r, old, new, st)); nb = n.encode(); a, b = b'a/' + nb, b'b/' + nb
        if not prefix: a = b = nb
        A, B = a, b
        if old == b'' and r.random() < .7: A = b'/dev/null'
        if new == b'' and r.random() < .7: B = b'/dev/null'
        if kind == 'git':
            out += b'diff --git ' + a + b' ' + b + b'\n'; m = r.choice([b'100644', b'100755']); x = r.random()
            if A == b'/dev/null': out += b'new file mode ' + m + b'\n'
            elif B == b'/dev/null': out += b'deleted file mode ' + m + b'\n'
            elif x < .15: out += b'old mode 100644\nnew mode 100755\n'
            elif x < .3: out = out[:-len(b'diff --git ' + a + b' ' + b + b'\n')]; o2 = r.choice(names).encode(); w = r.choice([b'rename', b'copy']); b = (b'b/' if prefix else b'') + o2; B = b; out += b'diff --git ' + a + b' ' + b + b'\nsimilarity index 90%\n' + w + b' from ' + nb + b'\n' + w + b' to ' + o2 + b'\n'
            if d or r.random() < .5: out += b'index 1234567..89abcde' + (b' 100644' if r.random() < .5 else b'') + b'\n'
            if not d: continue
            t = b'\t' if b' ' in nb else b''
            out += b'--- ' + A + (t if A == a else b'') + b'\n+++ ' + B + (t if B == b else b'') + b'\n' + d
        elif d:
            t = head(r, st, A, B)
            if r.random() < .2: out += r.choice([b'Index: ' + nb + b'\n===\n', b'some text\n', b'diff -u o n\n', b'Only in x: y\n'])
            out += t + d
    if r.random() < .05: out = out.replace(b'\n', b'\r\n')
    if r.random() < .03: out = b''.join(b'  ' + l for l in out.splitlines(True))
    if r.random() < .05: out += r.choice([b'\n', b'-- \n2.1\n', b'bye\n'])
    if kind == 'broken' and out:
        l = out.splitlines(True)
        for _ in range(r.choice([1, 1, 2])):
            i = r.randrange(len(l)); c = r.random()
            if c < .3: del l[i]
            elif c < .5: l[i] = r.choice(l)
            elif c < .6: l = l[:i + 1]
            elif c < .7: l[i] = l[i][:-1]
            else: b = bytearray(l[i]); b[r.randrange(len(b))] = r.choice(b' -+@*!,0123456789a\t\n\\'); l[i] = bytes(b)
            if not l: break
        out = b''.join(l)
    args = opts + ([] if r.random() < .05 else ['-p1' if prefix else '-p0'])
    if r.random() < .15 and files: args.append(r.choice(list(files)))
    return files, args, out
def merge(r):
    """For --merge, which only takes hunks that fit."""
    old = text(r, r.choice([3, 6, 12, 30])); new = edit(r, old, r.choice([1, 2, 3])); base = old
    if r.random() < .5: base = text(r, r.choice([1, 2, 5])) + (base if base.startswith(b'') else b'')
    if r.random() < .4: base = new
    elif r.random() < .2: base = edit(r, base, 1)
    if r.random() < .3:
        l = old.splitlines(True); m = new.splitlines(True); k = len(l) // 2; base = b''.join(m[:k] + l[k:])
    d = body(diff(r, old, new, r.choice([['-u'], ['-u'], ['-U1'], ['-c']])))
    st = b'*** f\n--- f\n' if d.startswith(b'****') else b'--- f\n+++ f\n'
    return {"f": (base, 0o644)}, ['--merge' if r.random() < .8 else '--merge=diff3', '-p0'] + r.choice([[], [], ['--verbose'], ['-R'], ['-b'], ['--dry-run'], ['-s']]), st + d


def conflict(r):
    """For --merge, with the same places changed on both sides."""
    odd = r.choice([0, .1, .3])
    lines = lambda n: [r.choice([b'', b'}', b'{', b'  return 0;']) if r.random() < odd else b'%s%d' % (r.choice([b'int a', b'  x', b'call ', b'\ty']), r.randrange(400)) for _ in range(n)]
    def change(s, n):
        s = list(s)
        for _ in range(n):
            i = r.randrange(len(s) + 1); w = r.random(); m = r.choice([1, 1, 2, 3])
            if w < .5: s[i:i + m] = lines(r.choice([1, 1, 2, 3]))
            elif w < .7: del s[i:i + m]
            else: s[i:i] = lines(m)
        return s
    old = lines(r.choice([10, 20, 40, 80])); new = change(old, r.choice([1, 1, 2, 3])); mine = list(old)
    for t, i1, i2, j1, j2 in reversed(difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()):
        if t == 'equal': continue
        w = r.random(); more = new[j1:j2] + lines(1)
        if w < .35: mine[i1:i2] = lines(r.choice([0, 1, 2, 3, 4]))
        elif w < .55: mine[i1:i2] = new[j1:j2]
        elif w < .7: mine[i1:i2] = more if r.random() < .5 else more[::-1]
    if r.random() < .4: mine = change(mine, r.choice([1, 1, 2, 3]))
    if r.random() < .3: mine = lines(r.choice([1, 3])) + mine
    old, new, mine = (b''.join(x + b'\n' for x in s) for s in (old, new, mine))
    d = body(diff(r, old, new, r.choice([['-U3'], ['-U3'], ['-U3'], ['-U5'], ['-c']])))
    return {'f': (mine, 0o644)}, [r.choice(['--merge', '--merge', '--merge=diff3']), '-p0'] + r.choice([[], [], ['--verbose'], ['-R'], ['-b'], ['--dry-run'], ['-s'], ['-o', 'O'], ['-DX']]), (b'*** f\n--- f\n' if d.startswith(b'****') else b'--- f\n+++ f\n') + d


def apart(r):
    """For --merge, with both sides edited anywhere, by people who don't know of each other."""
    words = (b'let', b'x', b'foo', b'return', b'a', b'b', b'call(y)', b'if', b'end', b'{', b'}', b'sum', b'+', b'=', b'1', b'0')
    line = lambda: b' '.join(r.choice(words) for _ in range(r.randrange(1, 5)))
    def change(s):
        s = list(s)
        for _ in range(r.randrange(1, 4)):
            i = r.randrange(len(s) + 1); w = r.random(); m = r.choice([1, 1, 1, 2, 3])
            if w < .35: s[i:i] = [line() for _ in range(m)]
            elif w < .6: del s[i:i + m]
            else: s[i:i + m] = [line() for _ in range(r.choice([1, 1, 2, 3]))]
        return s
    n = r.randrange(4, 61); w = r.random()
    old = [b'line %d %s' % (i, line()) for i in range(n)] if w < .5 else [line() for _ in range(n)] if w < .8 else [r.choice((b'a', b'b', b'c', b'd', b'e', b'f', b'g', b'h', b'i', b'j')) for _ in range(n)]
    new = change(old); mine = change(new if r.random() < .4 else old)
    old, new, mine = (b''.join(x + b'\n' for x in s) for s in (old, new, mine))
    d = body(diff(r, old, new, r.choice([['-u'], ['-u'], ['-u'], ['-U1'], ['-U5'], ['-c']])))
    return {'f': (mine, 0o644)}, [r.choice(['--merge', '--merge=diff3']), '-p0'], (b'*** f\n--- f\n' if d.startswith(b'****') else b'--- f\n+++ f\n') + d


def together(r):
    """For --merge, with several files, some of them moved, made, removed or patched twice."""
    files = {}; out = b''; names = ['f', 'd/g', 'd/e/h', 'q', 'n/w']; git = r.random() < .5; o = r.choice(['--merge', '--merge=diff3'])
    for _ in range(r.choice([2, 2, 3, 4])):
        n = r.choice(names); c, _, d = (conflict if r.random() < .5 else apart)(r); mine = c['f'][0]; form = b'*** ' if d.startswith(b'***') else b'--- '; d = body(d); x = r.random(); a = b = n.encode()
        if n not in files: files[n] = (mine, r.choice([0o644, 0o644, 0o755]))
        if form == b'*** ' or not git: out += (b'*** %s\n--- %s\n' if form == b'*** ' else b'--- %s\n+++ %s\n') % (a, b) + d; continue
        if x < .25: b = r.choice(names).encode()
        out += b'diff --git a/%s b/%s\n' % (a, b)
        if x < .25: w = r.choice([b'rename', b'copy']); out += b'similarity index 90%%\n%s from %s\n%s to %s\n' % (w, a, w, b)
        elif x < .35: out += b'old mode 100644\nnew mode 100755\n'
        elif x < .45: out += b'new file mode 100644\n--- /dev/null\n+++ b/%s\n@@ -0,0 +1,2 @@\n+new\n+file\n' % b; files.pop(n); continue
        if d: out += b'--- a/%s\n+++ b/%s\n' % (a, b) + d
    return files, [o, '-p1' if git and b'diff --git' in out else '-p0'] + r.choice([[], [], [], ['-b'], ['--verbose'], ['-s'], ['-f'], ['-N']]), out


def merges():
    """Every small change against every small text in its place."""
    for old, new in itertools.product(('', 'c', 'cd', 'cde'), ('', 'X', 'XY', 'cX', 'Xc', 'XX')):
        if not old and ('c' in new or not new): continue
        d = '--- f\n+++ f\n@@ -3,%d +3,%d @@\n' % (6 + len(old), 6 + len(new)) + ''.join(x + '\n' for x in [' p', ' q', ' r'] + ['-' + x for x in old] + ['+' + x for x in new] + [' s', ' t', ' u'])
        for n in range(3):
            for there in itertools.product('cdXYQ', repeat=n):
                for o in ('--merge', '--merge=diff3'): yield f'merge -{old} +{new} on {"".join(there)}', {'f': ''.join(x + '\n' for x in '12pqr' + ''.join(there) + 'stu34').encode()}, ['-p0', o], d.encode()

    def text(at, rows, there):
        a, b = sum(x[0] != '+' for x in rows), sum(x[0] != '-' for x in rows)
        for o in ('--merge', '--merge=diff3'): yield f'merge {rows} on {there}', {'f': ''.join(x + '\n' for x in there).encode()}, ['-p0', o], ('--- f\n+++ f\n@@ -%d,%d +%d,%d @@\n' % (at, a, at, b) + ''.join(x + '\n' for x in rows)).encode()
    change = lambda old, new: ['-' + x for x in old] + ['+' + x for x in new]
    # At the beginning and at the end of the file, with less around the change on that side.
    for (old, new), there, n in itertools.product((('', 'X'), ('c', ''), ('c', 'X'), ('cd', 'XY')), ('', 'c', 'X', 'Q', 'XQ', 'QX', 'cQ'), (0, 1, 2)):
        yield from text(1, [' ' + x for x in 'pqr'[3 - n:]] + change(old, new) + [' s', ' t', ' u'], 'pqr'[3 - n:] + there + 'stu3456')
        yield from text(5, [' p', ' q', ' r'] + change(old, new) + [' ' + x for x in 'stu'[:n]], '1234pqr' + there + 'stu'[:n])
    # Several changes in a hunk, and what the message says of them.
    for a, b, c, mid in itertools.product(('', '?', 'X'), ('', '?', 'Y'), ('', '?', 'Z'), ('m', 'mno')): yield from text(3, [' p', ' q', ' r', '+X', *(' ' + x for x in mid), '+Y', ' k', '+Z', ' s', ' t', ' u'], '12pqr' + a + mid + b + 'k' + c + 'stu34')
    # Moved, and with more there than the hunk has around it.
    for off, old, there in itertools.product((-12, -6, -3, 0, 3, 4, 9), ('', 'c', 'cd', 'cde', 'cdef'), ('', '0', '01', '012', '0123')):
        if old != there: yield from text(17, [' p', ' q', ' r'] + change(old, 'X') + [' s', ' t', ' u'], [f'v{i}' for i in range(16 + off)] + list('pqr' + there + 'stu') + [f'w{i}' for i in range(20)])
    # The lines around the change were edited as well: each of them alone, and together with the changed one.
    v = [b'l%d' % i for i in range(1, 41)]; put = lambda l: b''.join(x + b'\n' for x in l); h = b'--- f\n+++ f\n@@ -17,7 +17,7 @@\n l17\n l18\n l19\n-l20\n+N\n l21\n l22\n l23\n'
    for i in range(16, 24):
        for x in ([b'X'], [], [b'X', v[i - 1]], [b'l18']):
            for y in ([b'l20'], [b'Y'], [b'N'], []):
                t = list(v); t[19:20] = y
                if i != 20: k = i - 1 if i < 20 else i - 2 + len(y); t[k:k + 1] = x
                for more in ([], [b'u'] * 6):
                    for o in (['--merge'], ['--merge=diff3'], ['--merge', '-R']): yield 'merge: lines around edited', {'f': put(more + t)}, [*o, '-p0'], h


def script(r):
    """What diff -e writes, and now and then with a line that doesn't belong."""
    words = [b'a', b'b', b'.', b'..', b'x y', b'', b'.x', b'c', b'2d', b'  z']
    old = b''.join(r.choice(words) + b'\n' for _ in range(r.choice([0, 1, 3, 8, 30]))); new = edit(r, old, r.choice([1, 2, 4]))
    if r.random() < .1: old = old[:-1]
    s = diff(r, old, new, ['-e'])
    if r.random() < .3 and s:
        l = s.splitlines(True); i = r.randrange(len(l)); l[i] = r.choice([b'1d\n', b'.\n', b'', b'd\n', b's/.//\n', b'9a\n', b'x\n', b'i\n', l[i] * 2]); s = b''.join(l)
    return {'f': (old, 0o644)}, r.choice([['f'], ['f', '-b'], ['-e', 'f'], ['-E', 'f'], ['f', '--verbose'], ['-R', 'f'], ['-s', 'f']]), s


def scripts():
    """Scripts for ed. GNU patch hands them to that program."""
    if not ED: return
    b = b'a\nb\nc\nd\ne\n'; f = {'f': b, 'g': b'a\n'}; u = b'--- g\n+++ g\n@@ -1 +1 @@\n-a\n+A\n'
    for c in (b'2c', b'2,3c', b'2a', b'2i', b'2d', b'2,4d', b'0a', b'0i', b'0c', b'0d', b'9d', b'9a', b'3,2d', b'2,9d', b'2,2c', b',d', b'2,d', b',2d', b'd', b'a', b'c', b'i', b's/a/b/', b'2s/.//', b's/.//', b'2,3i', b'$d', b'2p', b'2', b'2d ', b'02d', b'2 d', b'99999999999999999999d', b'w', b'q', b'!ls'):
        yield f'ed {c!r}', f, ['f'], c + b'\n' + (b'NEW\n.\n' if c[-1:] in b'aci' else b'')
    for x in (b'2c\n#B\n.\n', b'#x\n3a\n# t\n.\n#y\n1a\n#\n.\n#z\n', b'2c\nB\n', b'2c\nB\n..\n.\ns/.//\na\nq\n.\n', b'2a\n.\n', b'2c\n. \n.\n', b'2c\nx\n.', b'2c\nx\n.\n1d\n2c\ny\n.\n1a\nz\n.\n', b'2d\n\n1d\n', b'2d\n9d\n1d\n', b'3s/.//\n3s/.//\n', b'2c\n\0\n.\n', b'2a\n1d\n.\n', b'x\r\n3d\n', b'2d\r\n3d\n', b'3d\n2d\r\n', b'2d3\n3d\n', b'x\n2d3\n3d\n', b'3d\n2d3\n', b'  3d\n  1d\n', b'text\n3d\n' + u, u + b'3d\n'):
        for o in (['f'], ['-e', 'f'], ['-b', 'f'], ['-u', 'f']): yield f'ed {x!r}', f, o, x
    for h in (b'Index: f\n', b'Index: f\r\n', b'--- f\n+++ f\n', b'*** f\n--- f\n', b'--- f\n+++ /dev/null\n', b'--- /dev/null\n+++ f\n', b'--- no\n', b'Prereq: zz\nIndex: f\n', b'diff --git a/f b/f\n', u + b'Index: f\n', u + b'--- no\n', b''):
        for o in (['-p0'], ['-p0', '--posix'], ['-p0', '-E'], ['-p0', '-t']): yield f'ed under {h!r}', f, o, h + b'1,5d\n'; yield f'ed under {h!r}', f, o, h + b'1d\n'


def ask(prog, files, args, patch, answers):
    d=tempfile.mkdtemp(dir='/dev/shm')
    for n,c in files.items(): open(d+'/'+n,'wb').write(c)
    open(d+'/P','wb').write(patch); pid,fd=pty.fork()
    if pid==0:
        os.chdir(d); os.dup2(os.open('P',os.O_RDONLY),0); os.execve(prog,['patch',*args],ENV)
    out=b''; answers=list(answers)
    while True:
        r,_,_=select.select([fd],[],[],3)
        if not r: os.kill(pid,9); out+=b'<<stuck>>'; break
        try: b=os.read(fd,4096)
        except OSError: break
        if not b: break
        out+=b
        if (out.endswith(b'] ') or out.endswith(b'patch: ')): os.write(fd,answers.pop(0)+b'\n' if answers else b'\x04')
    st=os.waitstatus_to_exitcode(os.waitpid(pid,0)[1]); os.close(fd); os.remove(d+'/P'); t=tree(d); shutil.rmtree(d); return st,out,t


def pairs():
    """Two git patches about one file, as in a series of commits: whatever the first did, or failed to do."""
    lines = b''.join(b'%d\n' % i for i in range(1, 13)); start = {'f': lines, 'w': b'x\ny\n'}
    hunks = {'ok': b'@@ -2,3 +2,3 @@\n 2\n-3\n+three\n 4\n', 'fail': b'@@ -2,3 +2,3 @@\n q\n-r\n+s\n t\n', 'none': b''}
    def git(a, b, head, h, old=None, new=None): return b'diff --git a/%s b/%s\n' % (a, b) + head + (b'--- %s\n+++ %s\n' % (old or b'a/' + a, new or b'b/' + b) + h if h else b'')
    def moved(how, a, b, h): return git(a, b, b'similarity index 90%%\n%s from %s\n%s to %s\n' % (how, a, how, b), h)
    one = {}
    for n, h in hunks.items():
        one |= {'edit ' + n: git(b'f', b'f', b'', h) if h else git(b'f', b'f', b'index 1..2 100644\n', h), 'mode ' + n: git(b'f', b'f', b'old mode 100644\nnew mode 100755\n', h), 'rename ' + n: moved(b'rename', b'f', b'm', h),
                'copy ' + n: moved(b'copy', b'f', b'm', h), 'came ' + n: moved(b'rename', b'gone', b'f', h), 'onto ' + n: moved(b'copy', b'w', b'f', h)}
    one['delete'] = git(b'f', b'f', b'deleted file mode 100644\n', b'@@ -1,12 +0,0 @@\n' + b''.join(b'-%d\n' % i for i in range(1, 13)), new=b'/dev/null')
    for n in (b'f', b'm'): one['new ' + n.decode()] = git(n, n, b'new file mode 100644\n', b'@@ -0,0 +1,2 @@\n+n1\n+n2\n', old=b'/dev/null')
    for (a, x), (b, y), o in itertools.product(one.items(), (one | {'edit more': git(b'f', b'f', b'', b'@@ -8,3 +8,3 @@\n 8\n-9\n+nine\n 10\n')}).items(), ([], ['-R'], ['-f', '--verbose'])): yield f'pair: {a}, {b}', start, ['-p1', *o], x + y


def questions():
    """Questions at a terminal, and what follows each answer."""
    B=b'a\nb\nc\n'; X=b'@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n'; D=b'a\nB\nc\n'
    H=b'--- f\n+++ f\n'; N=b'--- /dev/null\n+++ f\n@@ -0,0 +1 @@\n+x\n'
    cs=[]
    for a in ([b'y'],[b'n',b'y'],[b'n',b'n'],[b'',b''],[b'Y'],[b'yes']):
        cs+=[({'f':D},['-p0'],H+X,a),({'f':D},['-p0','-s'],H+X,a),({'f':B},['-R','-p0'],H+X,a),({'f':b'x\n'},['-p0'],N,a),({'f':B},['-p0'],b'Prereq: 9\n'+H+X,a)]
    for a in ([b'f'],[b'nope',b'n',b'f'],[b'nope',b'y'],[b'',b''],[b'',b'n',b'f'],[b'./f']): cs+=[({'f':B},['-p0'],H.replace(b'f',b'q')+X,a),({'f':B},['-p0','-s'],H.replace(b'f',b'q')+X,a)]
    return cs


def both(c):
    out = []
    for prog in (REF, OURS):
        try: out.append(run(prog, *c[1:]))
        except subprocess.TimeoutExpired: out.append(('stuck', b'', b'', {}))
    return out


def both_asked(c): return ask(REF, *c), ask(OURS, *c)


def show(name, args, a, b):
    print('==', name, args)
    for n, x, y in zip(('exit', 'out', 'err'), a, b):
        if x != y: print(f'   {n}\n     GNU  {x!r:.400}\n     ours {y!r:.400}')
    for k in sorted(set(a[-1]) | set(b[-1])):
        if a[-1].get(k) != b[-1].get(k): print(f'   {k}\n     GNU  {a[-1].get(k)!r:.300}\n     ours {b[-1].get(k)!r:.300}')


def at_random(job):
    """What differs: by kind, and where only the words about a damaged patch do."""
    seed, seconds, kind = job
    global tmp
    tmp = tempfile.mkdtemp(prefix='bpatch.', dir=SPOT)
    end = time.time() + seconds; count = collections.Counter(); bad = []; i = 0
    while time.time() < end:
        s = seed * 1000003 + i; i += 1; r = random.Random(s)
        c = (kind,) + (merge(r) if kind == 'merge' else conflict(r) if kind == 'conflict' else apart(r) if kind == 'apart' else together(r) if kind == 'together' else script(r) if kind == 'ed' else one(r, kind)); a, b = both(c); count['cases'] += 1
        if a[0] == b[0] == 2 and '-o' in c[2]: a[3].pop('O', 0); b[3].pop('O', 0)  # GNU empties it first
        if b'certain enough for --merge' in b[2]: count['refused' if refused(c, b) else 'TOUCHED'] += 1; continue
        if a == b: continue
        if a[0] == b[0] == 2 and a[3] == b[3]: count['other words'] += 1; continue
        if left_alone(c, a, b): count['left alone'] += 1; continue
        count['differ'] += 1; bad.append((len(c[3]), s, c[1:], a, b))
    shutil.rmtree(tmp)
    return kind, count, sorted(bad, key=lambda x: x[:2])[:3]


def dated(case):
    """The times of all files after a patch with times in its header; 'now' for one that was just written."""
    (a, b), opt, body, zone, there = case; out = []
    for prog in (REF, OURS):
        with tempfile.TemporaryDirectory(dir=SPOT) as d:
            if there:
                with open(d + '/f', 'wb') as f: f.write(b'a\nb\nc\n')
                os.utime(d + '/f', (1577934245, 1577934245))
            head = (b'--- f\t' + a if there else b'--- /dev/null') + b'\n+++ f\t' + b + b'\n'
            p = subprocess.run(['patch', '-p0', *opt], executable=prog, input=head + (body if there else b'@@ -0,0 +1 @@\n+x\n'),
                               cwd=d, capture_output=True, env={**ENV, 'TZ': zone}, start_new_session=True)
            times = {k: os.stat(d + '/' + k).st_mtime_ns for k in sorted(os.listdir(d))}
            out.append((p.returncode, p.stdout, p.stderr, {k: 'now' if t > 17 * 10**17 else t for k, t in times.items()}))
    return out


def times():
    stamps = [(b'2020-01-02 03:04:05 +0000', b'2021-05-06 07:08:09.25 +0200'), (b'2020-01-02 03:04:05.5 +0000', b'2021-05-06 07:08:09 +0000'),
              (b'2020-01-02 03:04:05', b'2021-05-06 07:08:09'), (b'Thu Jan  2 03:04:05 2020', b'Thu May  6 07:08:09 2021'),
              (b'2020-01-02', b'2021-05-06'), (b'', b''), (b'2019-01-02 03:04:05 +0000', b'2021-05-06 07:08:09 +0000')]
    opts = [['-Z'], ['-T'], ['-Z', '-f'], ['-T', '-f'], ['-Z', '-R'], ['-Z', '--dry-run'], [], ['-b']]
    # One that fits, one that doesn't, one that is a line off.
    bodies = [b'@@ -%d,3 +%d,3 @@\n a\n-%s\n+B\n c\n' % x for x in ((1, 1, b'b'), (1, 1, b'z'), (2, 2, b'b'))]
    return list(itertools.product(stamps, opts, bodies, ('UTC0', 'CET-1', 'America/New_York'), (True, False)))


def full_disk():
    """In a small file system of our own: the original has to survive, and nothing of ours may stay behind."""
    script = """set -u; mount -t tmpfs -o size=256k tmpfs . && cd "$PWD" || exit 9
yes 'some line of text' | head -c 150000 > f; sum=$(cksum < f)
for o in '' -b; do
  printf -- '--- f\\n+++ f\\n@@ -1 +1,2 @@\\n+new\\n some line of text\\n' | "$P" $o -p0 > /dev/null 2>&1; [ $? = 2 ] || exit 1
  [ "$(cksum < f)" = "$sum" ] && [ "$(ls -A)" = f ] || exit 2
done"""
    with tempfile.TemporaryDirectory(dir=SPOT) as d:
        p = subprocess.run(['unshare', '-rm', 'sh', '-c', script], cwd=d, env={**ENV, 'P': OURS}, capture_output=True)
    if p.returncode == 9 or b'unshare' in p.stderr: print('full disk: not checked, no name space to mount in'); return 0
    print('full disk:', 'the original stays' if p.returncode == 0 else f'FAILED {p}'); return p.returncode != 0


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 20
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else random.randrange(10**6)
    said = subprocess.run([REF, '--version'], capture_output=True).stdout
    if not said.startswith(b'GNU patch 2.8\n'): sys.exit('GNU_PATCH has to be GNU patch 2.8')
    bad = 0
    with ProcessPoolExecutor(4) as pool:
        cases = [c for f in (everyday, formats, several, odd, names, options_given, sides, moves, backups, escapes, more, pairs, merges, scripts) for c in f()]
        for c, (a, b) in zip(cases, pool.map(both, cases, chunksize=16)):
            if a != b and not meant(c[0]) and not refused(c, b) and not spared(c, a, b): bad += 1; show(c[0], c[2], a, b)
        print(len(cases), 'cases,', bad, 'differ')
        if not ED: print('scripts for ed: not checked, GNU patch needs an ed for them')
        cases = list(damaged()); taken = 0
        for c, (a, b) in zip(cases, pool.map(both, cases, chunksize=16)):
            if trusting(a, b): taken += 1; show(c[0], c[2], a, b)
        print(len(cases), 'damaged patches,', taken, 'taken that GNU patch refuses or reads otherwise')
        cases = list(mistyped()); wrong = 0
        for c, (a, b) in zip(cases, pool.map(both, cases, chunksize=16)):
            if a != b and a[0] != 'stuck': wrong += 1; show(c[0], (c[2], c[3]), a, b)
        print(len(cases), 'mistyped normal diffs,', wrong, 'differ'); bad += wrong
        cases = questions(); wrong = 0
        for c, (a, b) in zip(cases, pool.map(both_asked, cases)):
            if a != b: wrong += 1; show('question', c[1:], a, b)
        print(len(cases), 'questions at a terminal,', wrong, 'differ')
        cases = times(); late = 0
        for c, (a, b) in zip(cases, pool.map(dated, cases, chunksize=16)):
            if a != b: late += 1; show('times', c, a, b)
        print(len(cases), 'cases with times,', late, 'differ')
        bad += taken + wrong + late + full_disk()
        if seconds > 0:
            print('seed', seed)
            for kind, count, worst in pool.map(at_random, [(seed, seconds, k) for k in ('plain', 'multi', 'git', 'broken', 'merge', 'conflict', 'apart', 'together') + (('ed',) if ED else ())]):
                print(f'{kind}:', dict(count))
                for _, s, c, a, b in worst: show(f'{kind} {s} {c[2]!r:.600}', c[1], a, b)
                bad += count['TOUCHED'] + (count['differ'] if kind in ('plain', 'merge', 'conflict', 'apart', 'together', 'ed') else 0)
    sys.exit(bad != 0)


if __name__ == '__main__': main()
