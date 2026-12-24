/* Memory for a program that starts often and lives briefly: blocks come from a list per size, the largest
   straight from the system. Also copying and comparing, where musl's versions are slow. */
#define _GNU_SOURCE
#include <errno.h>
#include <immintrin.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <unistd.h>

extern char **environ;
extern _Alignas(64) char __blood_rt_root[1024];
_Noreturn void bdiff_no_memory(void);

/* Blood's runtime looks up two of its own variables at every start, one of them by reading a file. Both
   answers are fixed here: no crash reports (BLOOD_BACKTRACE=0) and no cache of freed blocks
   (BLOOD_RT_NOCACHE=1), because the lists below are one. */
char *getenv(const char *name) {
  size_t n = strlen(name);
  if (n == 15 && !memcmp(name, "BLOOD_BACKTRACE", 15)) return "0";
  for (char **e = environ; e && *e; e++) if (!strncmp(*e, name, n) && (*e)[n] == '=') return *e + n + 1;
  return 0;
}
__attribute__((constructor(101))) static void settle(void) { *(_Atomic uint32_t *)(__blood_rt_root + 8) = 0xA0000000u; }

/* Whether addresses are scarce, as under `ulimit -v`. */
int bdiff_scarce(void) {
  static int known;
  if (!known) { struct rlimit room; known = getrlimit(RLIMIT_AS, &room) || room.rlim_cur >= 2ul << 30 ? 1 : 2; }
  return known == 2;
}

/* How many processors the runtime makes threads for. Each thread reserves nine megabytes of addresses, so where those
   are scarce (`ulimit -v`) one does it all, and the rest is left for the texts. */
int sched_getaffinity(pid_t pid, size_t size, cpu_set_t *set) {
  long n = syscall(SYS_sched_getaffinity, pid, size, set);
  if (n < 0) return -1;
  unsigned char *b = (unsigned char *)set;
  memset(b + n, 0, size - n);
  if (!bdiff_scarce()) return 0;
  int seen = 0;
  for (long i = 0; i < n; i++) { b[i] = seen ? 0 : b[i] & -b[i]; seen |= b[i]; }
  return 0;
}

/* What the runtime calls when it gets no memory, or is asked for more than there can be. Its own version, which
   build.sh takes out, ends the program with a status that means nothing to who asked for a diff. */
_Noreturn void __blood_trap_arena_out_of_memory(void *site) { (void)site; bdiff_no_memory(); }

/* Before every block: which size it has and how far its beginning is. */
struct head { uint64_t size; uint32_t kind, back; };
/* Up to 1 << LARGEST a block goes back to its list. Giving it back to the system instead would stop every
   processor that runs a thread of this program for a moment, and a deep search does that thousands of times.
   From 1 << SHARED on each has a map of its own. */
enum { SMALLEST = 5, SHARED = 17, LARGEST = 23, MAPPED = 99 };
#define HUGE (2ul << 20)

static struct free_block { struct free_block *next; } *lists[LARGEST + 1];
static _Alignas(64) char first[1 << 16];
static char *spare = first, *spare_end = first + sizeof first;
static atomic_flag busy = ATOMIC_FLAG_INIT;

static void lock(void) { while (atomic_flag_test_and_set_explicit(&busy, memory_order_acquire)) _mm_pause(); }
static void unlock(void) { atomic_flag_clear_explicit(&busy, memory_order_release); }

static void *place(char *block, size_t size, unsigned kind, size_t align) {
  char *p = (char *)(((uintptr_t)block + sizeof(struct head) + align - 1) & -align);
  struct head *h = (struct head *)p - 1;
  h->size = size; h->kind = kind; h->back = p - block;
  return p;
}

/* The runtime maps a megabyte for each job of a thread and unmaps it right after, and each time all processors that
   run a thread of this program are stopped. So some of these pieces are kept. All it wants of a new one is that its
   last 16 bytes are zero: std/rt/arena.blood, arena_block_new. */
#define JOB ((1ul << 20) + 64)
static struct job { struct job *next; } *jobs;
static int job_count;
static int let_go(void);
void *mmap(void *at, size_t len, int prot, int flags, int fd, off_t from) {
  if (len == JOB && !at && fd < 0) {
    lock();
    struct job *j = jobs;
    if (j) { jobs = j->next; job_count--; }
    unlock();
    if (j) { memset((char *)j + JOB - 16, 0, 16); return j; }
  }
  void *p = (void *)syscall(SYS_mmap, at, len, prot, flags, fd, from);
  if (p == MAP_FAILED && errno == ENOMEM && let_go()) p = (void *)syscall(SYS_mmap, at, len, prot, flags, fd, from);
  return p;
}
int munmap(void *at, size_t len) {
  if (len == JOB) {
    lock();
    int keep = job_count < 32;
    if (keep) { ((struct job *)at)->next = jobs; jobs = at; job_count++; }
    unlock();
    if (keep) return 0;
  }
  return syscall(SYS_munmap, at, len);
}

/* When the system has no memory left. Whether there was something to give back. */
static int let_go(void) {
  int any = 0;
  lock();
  while (jobs) { struct job *j = jobs; jobs = j->next; job_count--; syscall(SYS_munmap, j, JOB); any = 1; }
  unlock();
  return any;
}
static char *from_system(size_t len) {
  char *p = mmap(0, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (p == MAP_FAILED) bdiff_no_memory();
  return p;
}

static void *map(size_t size, size_t align) {
  size_t len = (size + align + sizeof(struct head) + 4095) & -4096ul;
  if (len < size) bdiff_no_memory();
  if (len < 2 * HUGE) return place(from_system(len), len, MAPPED, align);
  /* large pages are only used where they fit whole */
  char *p = from_system(len + HUGE);
  char *a = (char *)(((uintptr_t)p + HUGE - 1) & -HUGE);
  if (a > p) munmap(p, a - p);
  munmap(a + len, p + HUGE - a);
  madvise(a, len, MADV_HUGEPAGE);
  return place(a, len, MAPPED, align);
}

/* Two large pages. They are cleared at once, where small ones interrupt the program a thousand times. */
static char *wide, *wide_end;
static void open_wide(void) {
  size_t len = 2 * HUGE;
  /* not our `mmap`, which may want the lock that is held here */
  char *p = (char *)syscall(SYS_mmap, 0, len + HUGE, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (p == MAP_FAILED) return;
  wide = (char *)(((uintptr_t)p + HUGE - 1) & -HUGE);
  wide_end = wide + len;
  madvise(wide, len, MADV_HUGEPAGE);
}

static void *get(size_t size, size_t align, int zero) {
  size_t need = size + align + sizeof(struct head) - 16;
  if (need < size || need > 1ul << LARGEST) return map(size, align);
  unsigned k = need <= 1 << SMALLEST ? SMALLEST : 64 - __builtin_clzl(need - 1);
  size_t full = 1ul << k;
  char *block;
  lock();
  if (lists[k]) { block = (char *)lists[k]; lists[k] = lists[k]->next; }
  else {
    zero = 0; /* memory from the system is zero already */
    if (k > SHARED) {
      /* the first of these that is half a megabyte or more opens a region of large pages for all that fit */
      if (k >= SHARED + 3 && !wide_end) open_wide();
      if ((size_t)(wide_end - wide) >= full) {
        block = wide; wide += full;
        unlock();
        return place(block, full, k, align);
      }
      unlock();
      block = from_system(full);
      return place(block, full, k, align);
    }
    if ((size_t)(spare_end - spare) < full) {
      size_t len = 1 << 20;
      unlock();
      char *p = from_system(len);
      lock();
      spare = p; spare_end = p + len;
    }
    block = spare; spare += full;
  }
  unlock();
  void *p = place(block, full, k, align);
  if (zero) memset(p, 0, size);
  return p;
}

void *malloc(size_t n) { return get(n, 16, 0); }
void *calloc(size_t a, size_t b) { size_t n; if (__builtin_mul_overflow(a, b, &n)) { errno = ENOMEM; return 0; } return get(n, 16, 1); }
void free(void *p) {
  if (!p) return;
  struct head *h = (struct head *)p - 1;
  char *block = (char *)p - h->back;
  if (h->kind == MAPPED) { int e = errno; munmap(block, h->size); errno = e; return; }
  unsigned k = h->kind;
  lock(); ((struct free_block *)block)->next = lists[k]; lists[k] = (struct free_block *)block; unlock();
}
size_t malloc_usable_size(void *p) { struct head *h = (struct head *)p - 1; return p ? h->size - h->back : 0; }
void *realloc(void *p, size_t n) {
  if (!p) return malloc(n);
  struct head *h = (struct head *)p - 1;
  size_t have = h->size - h->back;
  if (n <= have && (h->kind != MAPPED || n > have / 2)) return p;
  if (h->kind == MAPPED && h->back == 16 && n > have) {
    size_t len = (n + 16 + 4095) & -4096ul;
    char *q;
    while ((q = mremap((char *)p - 16, h->size, len, MREMAP_MAYMOVE)) == MAP_FAILED) if (!let_go()) bdiff_no_memory();
    ((struct head *)q)->size = len;
    return q + 16;
  }
  void *q = malloc(n);
  if (q) { memcpy(q, p, n < have ? n : have); free(p); }
  return q;
}
int posix_memalign(void **out, size_t align, size_t n) { void *p = get(n, align < 16 ? 16 : align, 0); if (!p) return ENOMEM; *out = p; return 0; }
void *aligned_alloc(size_t align, size_t n) { return get(n, align < 16 ? 16 : align, 0); }
void *memalign(size_t align, size_t n) { return aligned_alloc(align, n); }

#define L32(p) _mm256_loadu_si256((const __m256i *)(p))
#define S32(p, v) _mm256_storeu_si256((__m256i *)(p), v)
#define L16(p) _mm_loadu_si128((const __m128i *)(p))
#define S16(p, v) _mm_storeu_si128((__m128i *)(p), v)
typedef uint64_t __attribute__((aligned(1), may_alias)) u64; typedef uint32_t __attribute__((aligned(1), may_alias)) u32; typedef uint16_t __attribute__((aligned(1), may_alias)) u16;

/* Loads everything before it stores anything up to 128 bytes, so overlaps are fine there. */
static inline __attribute__((always_inline)) void *up_to_128(char *d, const char *s, size_t n) {
  if (n >= 32) {
    if (n <= 64) { __m256i a = L32(s), b = L32(s + n - 32); S32(d, a); S32(d + n - 32, b); return d; }
    __m256i a = L32(s), b = L32(s + 32), y = L32(s + n - 64), z = L32(s + n - 32);
    S32(d, a); S32(d + 32, b); S32(d + n - 64, y); S32(d + n - 32, z); return d;
  }
  if (n >= 16) { __m128i a = L16(s), b = L16(s + n - 16); S16(d, a); S16(d + n - 16, b); return d; }
  if (n >= 8) { uint64_t a = *(u64 *)s, b = *(u64 *)(s + n - 8); *(u64 *)d = a; *(u64 *)(d + n - 8) = b; return d; }
  if (n >= 4) { uint32_t a = *(u32 *)s, b = *(u32 *)(s + n - 4); *(u32 *)d = a; *(u32 *)(d + n - 4) = b; return d; }
  if (n >= 2) { uint16_t a = *(u16 *)s, b = *(u16 *)(s + n - 2); *(u16 *)d = a; *(u16 *)(d + n - 2) = b; return d; }
  if (n) *d = *s;
  return d;
}

void *memmove(void *to, const void *from, size_t n) {
  char *d = to; const char *s = from;
  if (n <= 128) return up_to_128(d, s, n);
  if ((uintptr_t)d - (uintptr_t)s >= n) {
    /* the end first: with an overlap the loop may write over it */
    __m256i r0 = L32(s + n - 128), r1 = L32(s + n - 96), r2 = L32(s + n - 64), r3 = L32(s + n - 32); size_t i = 0;
    for (; i + 128 <= n; i += 128) {
      __m256i a = L32(s + i), b = L32(s + i + 32), c = L32(s + i + 64), e = L32(s + i + 96);
      S32(d + i, a); S32(d + i + 32, b); S32(d + i + 64, c); S32(d + i + 96, e);
    }
    if (i < n) { S32(d + n - 128, r0); S32(d + n - 96, r1); S32(d + n - 64, r2); S32(d + n - 32, r3); }
    return to;
  }
  __m256i head0 = L32(s), head1 = L32(s + 32), head2 = L32(s + 64), head3 = L32(s + 96);
  while (n > 128) {
    __m256i a = L32(s + n - 32), b = L32(s + n - 64), c = L32(s + n - 96), e = L32(s + n - 128);
    S32(d + n - 32, a); S32(d + n - 64, b); S32(d + n - 96, c); S32(d + n - 128, e); n -= 128;
  }
  S32(d, head0); S32(d + 32, head1); S32(d + 64, head2); S32(d + 96, head3);
  return to;
}
void *memcpy(void *restrict to, const void *restrict from, size_t n) { return n <= 128 ? up_to_128(to, from, n) : memmove(to, from, n); }

void *memset(void *to, int c, size_t n) {
  char *d = to; __m256i v = _mm256_set1_epi8((char)c);
  if (n < 32) {
    __m128i w = _mm256_castsi256_si128(v); uint64_t x = 0x0101010101010101ul * (unsigned char)c;
    if (n >= 16) { S16(d, w); S16(d + n - 16, w); }
    else if (n >= 8) { *(u64 *)d = x; *(u64 *)(d + n - 8) = x; }
    else if (n >= 4) { *(u32 *)d = (uint32_t)x; *(u32 *)(d + n - 4) = (uint32_t)x; }
    else { if (n) d[0] = d[n - 1] = d[n / 2] = (char)c; }
    return to;
  }
  size_t i = 0;
  for (; i + 32 <= n; i += 32) S32(d + i, v);
  S32(d + n - 32, v);
  return to;
}

int memcmp(const void *x, const void *y, size_t n) {
  const unsigned char *a = x, *b = y; size_t i = 0;
  for (; i + 128 <= n; i += 128) {
    __m256i e = _mm256_and_si256(_mm256_and_si256(_mm256_cmpeq_epi8(L32(a + i), L32(b + i)), _mm256_cmpeq_epi8(L32(a + i + 32), L32(b + i + 32))),
                                 _mm256_and_si256(_mm256_cmpeq_epi8(L32(a + i + 64), L32(b + i + 64)), _mm256_cmpeq_epi8(L32(a + i + 96), L32(b + i + 96))));
    if (_mm256_movemask_epi8(e) != -1) break;
  }
  for (; i + 32 <= n; i += 32) {
    unsigned m = ~_mm256_movemask_epi8(_mm256_cmpeq_epi8(L32(a + i), L32(b + i)));
    if (m) { i += __builtin_ctz(m); return a[i] - b[i]; }
  }
  for (; i < n; i++) if (a[i] != b[i]) return a[i] - b[i];
  return 0;
}
