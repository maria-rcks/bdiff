/* What needs C: calling the original with a list of words, and noticing that a mapped file became shorter. */
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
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

/* Someone cut a file off while it was being read. The original starts afresh, unless something was printed already or
   can't be read a second time. */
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

/* `path` and `words` have to stay where they are. An empty path means that there is no starting afresh. */
void bdiff_guard(const char *path, const char *words, size_t len) {
  struct sigaction a = {.sa_handler = shorter};
  saved_path = *path ? path : NULL; saved_words = words; saved_len = len;
  sigaction(SIGBUS, &a, NULL);
}

void bdiff_wrote(void) { wrote = 1; }

/* Has the memory at d[at] brought closer. Only a hint: any address will do. */
void bdiff_fetch(const uint64_t *d, uint64_t at) { __builtin_prefetch((const void *)((uintptr_t)d + at * 8)); }
