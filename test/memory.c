/* Checks src/memory.c against the simplest possible versions, on random sizes and overlaps. */
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
char __blood_rt_root[1024] __attribute__((aligned(64)));
#include "../src/memory.c"
static uint64_t s = 88172645463325252u;
static uint64_t rnd(uint64_t n) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s % n; }
#define DIE(...) do { printf(__VA_ARGS__); puts(""); return 1; } while (0)
int main(void) {
  static unsigned char a[9000], b[9000], c[9000];
  for (int r = 0; r < 3000000; r++) {
    size_t n = rnd(4) ? rnd(200) : rnd(4000), x = rnd(4500), y = rnd(3) ? x + rnd(300) - (x > 300 ? 150 : 0) : rnd(4500);
    if (r % 64 == 0) for (size_t i = 0; i < sizeof a; i++) a[i] = b[i] = rnd(256);
    if (n < 300 || r % 16 == 0) {
      for (size_t i = 0; i < n; i++) c[i] = a[x + i];
      for (size_t i = 0; i < n; i++) a[y + i] = c[i];
      memmove(b + y, b + x, n);
      size_t lo = y > 40 ? y - 40 : 0; for (size_t i = lo; i < y + n + 40; i++) if (a[i] != b[i]) DIE("memmove %zu %zu %zu", y, x, n);
    }
    size_t k = rnd(300); int v = rnd(256); for (size_t i = 0; i < k; i++) a[x + i] = v; memset(b + x, v, k);
    for (size_t i = x ? x - 1 : 0; i <= x + k; i++) if (a[i] != b[i]) DIE("memset");
    int want = 0; for (size_t i = 0; i < k && !want; i++) want = a[x + i] - a[y + i];
    int got = memcmp(a + x, a + y, k); if ((want > 0) != (got > 0) || (want < 0) != (got < 0)) DIE("memcmp");
  }
  static struct { unsigned char *p; size_t n; unsigned char v; } l[500];
  for (int r = 0; r < 400000; r++) {
    int i = rnd(500); size_t n = rnd(50) ? rnd(3000) : rnd(400) ? rnd(300000) : rnd(9000000);
    if (l[i].p) for (size_t j = 0; j < l[i].n; j += 1 + l[i].n / 64) if (l[i].p[j] != l[i].v) DIE("block overwritten");
    size_t old = l[i].n; void *p;
    switch (rnd(4)) {
      case 0: free(l[i].p); p = malloc(n); break;
      case 1: free(l[i].p); p = calloc(1, n); for (size_t j = 0; j < n; j += 1 + n / 512) if (((char *)p)[j]) DIE("calloc not zero"); break;
      case 2: { free(l[i].p); size_t al = 16u << rnd(4); if (posix_memalign(&p, al, n)) DIE("memalign"); if ((uintptr_t)p % al) DIE("not aligned"); break; }
      default: p = realloc(l[i].p, n); if (l[i].p) for (size_t j = 0; j < (old < n ? old : n); j += 1 + n / 64) if (((unsigned char *)p)[j] != l[i].v) DIE("realloc lost data");
    }
    if (!p || (uintptr_t)p % 16) DIE("no memory or not aligned");
    if (malloc_usable_size(p) < n) DIE("too small");
    l[i].p = p; l[i].n = n; l[i].v = rnd(256); memset(p, l[i].v, n);
  }
  puts("memory: fine");
}
