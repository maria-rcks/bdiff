/* What needs C: calling the original with a list of words, and noticing that a mapped file became shorter. */
#include <signal.h>
#include <stdint.h>
#include <stddef.h>
#include <sys/mman.h>
#include <unistd.h>

static const char *saved_path, *saved_words;
static size_t saved_len;
static volatile sig_atomic_t wrote;

/* `words` holds the arguments one after the other, each with a zero at its end. */
int bdiff_become(const char *path, const char *words, size_t len) {
  size_t n = 0;
  for (size_t i = 0; i < len; i++) n += !words[i];
  const char *argv[n + 1];
  n = 0;
  for (size_t i = 0; i < len; i++) if (!i || !words[i - 1]) argv[n++] = words + i;
  argv[n] = NULL;
  return execv(path, (char *const *)argv);
}

/* Someone cut a file off while it was being read. The original starts afresh, unless there is output already. */
static void shorter(int sig) {
  sigset_t none;
  (void)sig;
  sigemptyset(&none);
  sigprocmask(SIG_SETMASK, &none, NULL);
  if (!wrote && saved_path) bdiff_become(saved_path, saved_words, saved_len);
  static const char m[] = "diff: a file became shorter while it was read\n";
  (void)!write(2, m, sizeof m - 1);
  _exit(2);
}

/* `path` and `words` have to stay where they are. */
void bdiff_guard(const char *path, const char *words, size_t len) {
  struct sigaction a = {.sa_handler = shorter};
  saved_path = path; saved_words = words; saved_len = len;
  sigaction(SIGBUS, &a, NULL);
}

void bdiff_wrote(void) { wrote = 1; }

/* Only whole large pages inside of the list count. */
static void large(uintptr_t from, size_t len) {
  const uintptr_t size = 2u << 20;
  uintptr_t a = (from + size - 1) & -size, b = (from + len) & -size;
  if (a < b) madvise((void *)a, b - a, MADV_HUGEPAGE);
}
void bdiff_large_u32(const uint32_t *d, size_t n) { large((uintptr_t)d, n * sizeof *d); }
void bdiff_large_u64(const uint64_t *d, size_t n) { large((uintptr_t)d, n * sizeof *d); }
