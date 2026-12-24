/* What needs C: noticing that a mapped file became shorter or that memory ran out, and reading large files with
   several threads. */
#define _GNU_SOURCE
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

void bdiff_become(const char *words, size_t len);
int bdiff_scarce(void);
static const char *saved_words;
static size_t saved_len;
static volatile sig_atomic_t begun;

/* The original starts afresh, unless something was printed or taken from a pipe. */
_Noreturn static void give_up(const char *why) {
  static atomic_flag first = ATOMIC_FLAG_INIT;
  const char *name = saved_words ? saved_words : "diff";
  /* one thread does this for all, and ends the others with it */
  if (atomic_flag_test_and_set(&first)) for (;;) pause();
  if (!begun && saved_words) bdiff_become(saved_words, saved_len);
  (void)!write(2, name, strlen(name));
  (void)!write(2, why, strlen(why));
  _exit(2);
}

/* Someone cut a file off while two large ones were compared as maps. */
static void shorter(int sig) {
  sigset_t none;
  (void)sig;
  sigemptyset(&none);
  sigprocmask(SIG_SETMASK, &none, NULL);
  give_up(": a file became shorter while it was read\n");
}

/* The original needs less memory. */
_Noreturn void bdiff_no_memory(void) { give_up(": memory exhausted\n"); }

/* `words` have to stay where they are. */
void bdiff_guard(const char *words, size_t len) {
  struct sigaction a = {.sa_handler = shorter};
  saved_words = words; saved_len = len;
  sigaction(SIGBUS, &a, NULL);
}

void bdiff_begin(void) { begun = 1; }

/* Has the memory at d[at] brought closer. Only a hint: any address will do. */
void bdiff_fetch(const uint64_t *d, uint64_t at) { __builtin_prefetch((const void *)((uintptr_t)d + at * 8)); }

/* `pread` for the whole program: a large piece of a file is read by several threads side by side. That is quicker
   than one, mostly because the memory for it is made ready at the same time. */
struct part { int fd; char *to; size_t want, got; off_t at; };
static void *read_part(void *p) {
  struct part *t = p;
  while (t->got < t->want) {
    long n = syscall(SYS_pread64, t->fd, t->to + t->got, t->want - t->got, t->at + (off_t)t->got);
    if (n <= 0) break;
    t->got += n;
  }
  return 0;
}
ssize_t pread(int fd, void *to, size_t want, off_t at) {
  enum { PARTS = 8 };
  const size_t large = 2u << 20;
  if (want < 4 * large || bdiff_scarce()) return syscall(SYS_pread64, fd, to, want, at);
  struct part part[PARTS];
  pthread_t thread[PARTS];
  int started[PARTS] = {0};
  size_t each = (want / PARTS + large) & -large, n = 0, got = 0;
  for (size_t from = 0; from < want; from += each, n++)
    part[n] = (struct part){fd, (char *)to + from, want - from < each ? want - from : each, 0, at + (off_t)from};
  for (size_t i = 1; i < n; i++) started[i] = !pthread_create(&thread[i], 0, read_part, &part[i]);
  for (size_t i = 0; i < n; i++) if (!started[i]) read_part(&part[i]);
  for (size_t i = 1; i < n; i++) if (started[i]) pthread_join(thread[i], 0);
  /* a part that came short is the end, whatever the others found behind it */
  for (size_t i = 0; i < n; i++) { got += part[i].got; if (part[i].got < part[i].want) break; }
  return got ? (ssize_t)got : syscall(SYS_pread64, fd, to, want, at);
}
