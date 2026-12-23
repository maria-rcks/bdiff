/* The first code of the program, built for any x86-64, and the only way to the original diff. The rest needs AVX2 and
   its companions, so on a processor without them the original runs instead, with every word unchanged.

   After build/start.c of bproc, a project of the same owner under the same license. */
typedef unsigned long ul;

static long call3(long n, const void *a, const void *b, const void *c) {
  long r;
  __asm__ volatile("syscall" : "=a"(r) : "a"(n), "D"(a), "S"(b), "d"(c) : "rcx", "r11", "memory");
  return r;
}

static void cpuid(unsigned leaf, unsigned *b, unsigned *c) {
  unsigned a = leaf, d;
  *c = 0;
  __asm__ volatile("cpuid" : "+a"(a), "=b"(*b), "+c"(*c), "=d"(d));
}

static int fast_enough(void) {
  unsigned b, c, lo, hi;
  cpuid(1, &b, &c);
  /* FMA, MOVBE, OSXSAVE, F16C */
  if ((c & 0x28401000u) != 0x28401000u) return 0;
  __asm__ volatile("xgetbv" : "=a"(lo), "=d"(hi) : "c"(0));
  if ((lo & 6) != 6) return 0;
  cpuid(7, &b, &c);
  /* BMI1, AVX2, BMI2 */
  return (b & 0x128u) == 0x128u;
}

/* The mark all Blood tools share, and which one this is. The linker puts notes first in the file, and strip keeps
   them because they are loaded with the program. */
__attribute__((used, section(".note.blood-tool"), aligned(4))) static const struct { unsigned name, text, kind; char who[12], what[8]; } mark = {
    sizeof "blood-tool", sizeof "bdiff", 1, "blood-tool", "bdiff"};

extern void kit_start(void);
static char **vars;
static const char *self = "";

static int letter(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_'; }

enum { HEAD = 1024 };

static int holds(const char *h, long n, const char *text, long size) {
  for (long i = 0; i + size <= n; i++) {
    long k = 0;
    while (k < size && h[i + k] == text[k]) k++;
    if (k == size) return 1;
  }
  return 0;
}

struct file { ul device, number; int regular; };
static int look(const char *path, struct file *f) {
  ul st[18];
  if (call3(4, path, st, 0) != 0) return 0;
  f->device = st[0];
  f->number = st[1];
  f->regular = (st[3] & 0170000) == 0100000;
  return 1;
}

/* The first bytes of a file, or why not. Only of a regular one: reading takes something out of a pipe. */
static long head_of(const char *path, char *h, long size, long *file) {
  struct file f;
  if (!look(path, &f) || !f.regular) return -1;
  long fd = call3(2, path, (void *)0x80800, 0), n = 0, got;
  if (fd < 0) return fd;
  while (n < size && (got = call3(0, (void *)fd, h + n, (void *)(size - n))) > 0) n += got;
  if (file) *file = fd; else call3(3, (void *)fd, 0, 0);
  return n;
}

static int ours(const char *h, long n) { return n > 0 && holds(h, n < HEAD ? n : HEAD, "blood-tool", sizeof "blood-tool"); }

/* Whether a program is one of ours, or a script that leads to one: by the program in its first line, by a path, or by
   the word `bdiff`, all outside of comments.

   A path can hang on something that only the shell knows, as in `$(dirname "$0")/x`, `${P}/x` or `cd /opt; exec ./x`.
   Then it is looked for in the folder of the script, in those above it, and in every folder the script names. */
enum { DEEP = 4, WHOLE = 65536, FOLDERS = 32, PATH = 512 };
static int tries;

static const char *variable(const char *name, long n) {
  for (char **v = vars; v && *v; v++) {
    long k = 0;
    while (k < n && (*v)[k] == name[k]) k++;
    if (k == n && (*v)[k] == '=') return *v + k + 1;
  }
  return 0;
}

static int leads_to_us(const char *path, int depth);

/* The same for `folder` with `rest` behind it. */
static int joined(const char *folder, long f, const char *rest, long r, int depth) {
  char p[PATH];
  long n = 0;
  if (f + r + 2 > PATH) return 0;
  for (long i = 0; i < f; i++) p[n++] = folder[i];
  if (*rest != '/' && f) p[n++] = '/';
  for (long i = 0; i < r; i++) p[n++] = rest[i];
  p[n] = 0;
  return leads_to_us(p, depth);
}

static long length(const char *s) { long n = 0; while (s[n]) n++; return n; }

static int leads_to_us(const char *path, int depth) {
  static char texts[DEEP][WHOLE], real[DEEP][PATH];
  static const char link[] = "/proc/self/fd/";
  const char *folder[FOLDERS];
  long size[FOLDERS], n, fd;
  int folders = 0;
  if (depth == DEEP || ++tries > 5000) return 0;
  char *h = texts[depth];
  if ((n = head_of(path, h, HEAD, 0)) <= 2) return 0;
  if (ours(h, n)) return 1;
  if (h[0] != '#' || h[1] != '!') return 0;
  if ((n = head_of(path, h, WHOLE, &fd)) < 0) return 0;
  /* the folders of the script, under the path it is called by and under its own */
  char at_fd[32];
  long k = 0, digits = 1, r;
  for (; link[k]; k++) at_fd[k] = link[k];
  while (fd / digits >= 10) digits *= 10;
  for (; digits; digits /= 10) at_fd[k++] = '0' + fd / digits % 10;
  at_fd[k] = 0;
  r = call3(89, at_fd, real[depth], (void *)PATH);
  call3(3, (void *)fd, 0, 0);
  for (long i = length(path); i-- > 0;) if (path[i] == '/' && folders < FOLDERS / 4) { folder[folders] = path; size[folders++] = i; }
  for (long i = r; i-- > 0;) if (real[depth][i] == '/' && folders < FOLDERS / 2) { folder[folders] = real[depth]; size[folders++] = i; }

  long at = 2;
  while (at < n) {
    if (h[at] == '\n') {
      at++;
      while (at < n && (h[at] == ' ' || h[at] == '\t')) at++;
      if (at < n && h[at] == '#') while (at < n && h[at] != '\n') at++;
      continue;
    }
    const char *w = h + at;
    long slash = -1;
    for (k = 0; at + k < n && (letter(w[k]) || holds("/.-+@%:,", 8, w + k, 1)); k++) if (w[k] == '/' && slash < 0) slash = k;
    if (!k) { at++; continue; }
    if (k == 5 && holds(w, 5, "bdiff", 5)) return 1;
    /* ${X:-bdiff} */
    if (k > 7 && holds(w + k - 7, 7, ":-bdiff", 7)) return 1;
    if (slash >= 0) {
      /* what stands right before the path: the end of a variable, of a command or of a quote */
      long e = at + slash, q;
      if (!slash && (h[e - 1] == '"' || h[e - 1] == '\'') && e > 3 && (letter(h[e - 2]) || holds(")}`", 3, h + e - 2, 1))) e--;
      if (!slash && h[e - 1] == '}') e--;
      for (q = e; q > 2 && letter(h[q - 1]);) q--;
      int named = q < e && (h[q - 1] == '$' || (h[q - 1] == '{' && h[q - 2] == '$'));
      int home = !slash && h[e - 1] == '~';
      const char *value = named ? variable(h + q, e - q) : home ? variable("HOME", 4) : 0;
      if (value && joined(value, length(value), w + slash, k - slash, depth + 1)) return 1;
      if (!slash && !named && !home && !holds(")`", 2, h + e - 1, 1) && h[e] == '/') {
        if (joined("", 0, w, k, depth + 1)) return 1;
        if (folders < FOLDERS) { folder[folders] = w; size[folders++] = k; }
      } else for (int i = 0; i < folders; i++) {
        long skip = named ? slash : 0;
        if (joined(folder[i], size[i], w + skip, k - skip, depth + 1)) return 1;
      }
    }
    at += k;
  }
  return 0;
}

static int same(const struct file *a, const struct file *b) { return a->device == b->device && a->number == b->number; }

/* BDIFF_ORIGINAL, if it is an absolute path, and the usual places. */
enum { PLACES = 4 };
static const char *place(int i) {
  static const char *const usual[] = {"/usr/bin/diff", "/bin/diff", "/usr/local/bin/gdiff"};
  static const char name[] = "BDIFF_ORIGINAL=";
  if (i) return usual[i - 1];
  for (char **v = vars; v && *v; v++) {
    long k = 0;
    while (name[k] && (*v)[k] == name[k]) k++;
    if (!name[k] && (*v)[k] == '/') return *v + k;
  }
  return "";
}

/* Finds the original after the first `from` places. Returns the number of its place, or -1.

   It must not be one of us, or the call would go round for ever. Our tools carry a mark. A copy that lost it, is packed
   or can't be read doesn't show what it is, so one like that is started. If it was bdiff, then that bdiff runs from the
   very file it would start next, and knows it. `self` is the path it was started by.

   A script that calls diff by its name calls itself, with or without us. That is its own affair. */
static int find(int from) {
  static char h[HEAD];
  struct file me = {0, 0, 0}, at[PLACES];
  int mine = PLACES, known = *self && look(self, &me);
  for (int i = 0; i < PLACES; i++) {
    if (!look(place(i), &at[i])) at[i].device = at[i].number = 0;
    if (i && known && same(&at[i], &me) && i < mine) mine = i;
  }
  for (int i = from; i < PLACES; i++) {
    /* Nothing there, this very file, or one that had its turn under another path. */
    int skip = !at[i].number || (known && same(&at[i], &me));
    for (int j = 0; j < i; j++) skip |= same(&at[i], &at[j]);
    if (skip) continue;
    long n = head_of(place(i), h, HEAD, 0);
    if (ours(h, n)) continue;
    if (n >= 64 && h[0] == 127 && h[1] == 'E' && *(ul *)(h + 24) == (ul)kit_start) continue;
    tries = 0;
    if (n > 2 && h[0] == '#' && h[1] == '!' && leads_to_us(place(i), 0)) continue;
    /* Two hidden copies could start each other: from the second there is no way back to the first. */
    if (mine < PLACES && i < mine && (n < 0 || holds(h, n, "UPX!", 4))) continue;
    if (call3(21, place(i), (void *)1, 0) == 0) return i;
  }
  return -1;
}

int bdiff_has_original(void) { return find(0) >= 0; }

static void hand_over(char *const *argv) {
  for (int i = find(0); i >= 0; i = find(i + 1)) call3(59, place(i), argv, vars);
}

/* Becomes the original, or returns when there is none. `words` holds the arguments one after the other, each with a
   zero at its end. Also runs in a signal handler. */
void bdiff_become(const char *words, ul len) {
  ul n = 0;
  for (ul i = 0; i < len; i++) n += !words[i];
  const char *argv[n + 1];
  n = 0;
  for (ul i = 0; i < len; i++) if (!i || !words[i - 1]) argv[n++] = words + i;
  argv[n] = 0;
  hand_over((char *const *)argv);
}

/* sp: argc, argv..., 0, envp..., 0, auxv... */
__attribute__((used)) void kit_gate(ul *sp) {
  char **argv = (char **)(sp + 1), **envp = argv + sp[0] + 1;
  ul *aux = (ul *)envp;
  while (*aux) aux++;
  /* the path that was run, AT_EXECFN */
  for (aux++; aux[0]; aux += 2) if (aux[0] == 31) self = (const char *)aux[1];
  vars = envp;
  if (fast_enough()) return;
  hand_over(argv);
  static const char no[] = "diff: this processor lacks AVX2, and there is no other diff\n";
  call3(1, (void *)2, no, (void *)(sizeof no - 1));
  call3(231, (void *)127, 0, 0);
}

__asm__(".globl kit_start\nkit_start:\n xor %ebp, %ebp\n mov %rsp, %rdi\n mov %rsp, %rbx\n mov %rdx, %r12\n and $-16, %rsp\n"
        " call kit_gate\n mov %rbx, %rsp\n mov %r12, %rdx\n jmp _start\n");
