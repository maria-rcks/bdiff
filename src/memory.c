/* Minimal C primitives for memory.blood / memops.blood: runtime constructor, BSS state, atomic spinlock,
   raw header/pointer reads (Blood 0.0.22 forbids std.Unsafe inside signal_safe @c_fn), and 1-line libc
   forwarding aliases (Blood 0.0.22 rejects exporting reserved libc symbols directly). */
#define _GNU_SOURCE
#include <errno.h>
#include <immintrin.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef long ssize_t;
typedef long off_t;

extern char **environ;
extern _Alignas(64) char __blood_rt_root[1024];

/* Blood runtime option: disable its internal freed-block cache so our allocator handles all pooling. */
__attribute__((constructor(101))) static void settle(void) { *(_Atomic uint32_t *)(__blood_rt_root + 8) = 0xA0000000u; }

struct bdiff_head { uint64_t size; uint32_t kind, back; };
struct bdiff_alloc_meta { uint64_t spare, spare_end, wide, wide_end, jobs; int32_t job_count, scarce_known; };

static _Alignas(64) char first[1 << 16];
static uint64_t lists[24];
static struct bdiff_alloc_meta meta = { .spare = (uint64_t)(uintptr_t)first, .spare_end = (uint64_t)(uintptr_t)(first + sizeof first) };
static atomic_flag busy = ATOMIC_FLAG_INIT;

void bdiff_mem_lock(void) { while (atomic_flag_test_and_set_explicit(&busy, memory_order_acquire)) _mm_pause(); }
void bdiff_mem_unlock(void) { atomic_flag_clear_explicit(&busy, memory_order_release); }
void bdiff_mem_load_meta(struct bdiff_alloc_meta *out) { *out = meta; }
void bdiff_mem_save_meta(const struct bdiff_alloc_meta *m) { meta = *m; }
uint64_t bdiff_mem_list_get(uint32_t k) { return lists[k]; }
void bdiff_mem_list_set(uint32_t k, uint64_t p) { lists[k] = p; }
uint64_t bdiff_mem_read_u64(uint64_t addr) { return *(const uint64_t *)(uintptr_t)addr; }
void bdiff_mem_write_u64(uint64_t addr, uint64_t v) { *(uint64_t *)(uintptr_t)addr = v; }
void bdiff_mem_read_head(uint64_t p, struct bdiff_head *h) { *h = *((const struct bdiff_head *)(uintptr_t)p - 1); }
void bdiff_mem_write_head(uint64_t p, const struct bdiff_head *h) { *((struct bdiff_head *)(uintptr_t)p - 1) = *h; }
uint8_t bdiff_mem_byte_at(uint64_t addr) { return *(const uint8_t *)(uintptr_t)addr; }
uint64_t bdiff_mem_env_at(uint64_t i) { return (environ && environ[i]) ? (uint64_t)(uintptr_t)environ[i] : 0; }
uint64_t bdiff_mem_zero_str(void) { return (uint64_t)(uintptr_t)"0"; }
int32_t bdiff_mem_get_errno(void) { return errno; }
void bdiff_mem_set_errno(int32_t e) { errno = e; }

_Noreturn void bdiff_no_memory(void);
char *bdiff_getenv(const char *name, size_t n);
void *bdiff_mmap(void *at, size_t len, int prot, int flags, int fd, off_t from);
int bdiff_munmap(void *at, size_t len);
void *bdiff_malloc(size_t n);
void *bdiff_calloc(size_t a, size_t b);
void bdiff_free(void *p);
size_t bdiff_malloc_usable_size(void *p);
void *bdiff_realloc(void *p, size_t n);
int bdiff_posix_memalign(void **out, size_t align, size_t n);
void *bdiff_aligned_alloc(size_t align, size_t n);
void bdiff_memcpy(void *to, size_t to_n, const void *from, size_t from_n);
void bdiff_memmove_overlap(void *buf, size_t buf_n, size_t d_off, size_t s_off, size_t n);
void bdiff_memset(void *to, size_t to_n, uint8_t c);
int bdiff_memcmp(const void *x, size_t x_n, const void *y, size_t y_n);

_Noreturn void __blood_trap_arena_out_of_memory(void *site) { (void)site; bdiff_no_memory(); }
char *getenv(const char *name) { return bdiff_getenv(name, strlen(name)); }
void *mmap(void *at, size_t len, int prot, int flags, int fd, off_t from) { return bdiff_mmap(at, len, prot, flags, fd, from); }
int munmap(void *at, size_t len) { return bdiff_munmap(at, len); }
void *malloc(size_t n) { return bdiff_malloc(n); }
void *calloc(size_t a, size_t b) { return bdiff_calloc(a, b); }
void free(void *p) { bdiff_free(p); }
size_t malloc_usable_size(void *p) { return bdiff_malloc_usable_size(p); }
void *realloc(void *p, size_t n) { return bdiff_realloc(p, n); }
int posix_memalign(void **out, size_t align, size_t n) { return bdiff_posix_memalign(out, align, n); }
void *aligned_alloc(size_t align, size_t n) { return bdiff_aligned_alloc(align, n); }
void *memalign(size_t align, size_t n) { return bdiff_aligned_alloc(align, n); }

void *memcpy(void *restrict to, const void *restrict from, size_t n) { if (n) bdiff_memcpy(to, n, from, n); return to; }
void *memmove(void *to, const void *from, size_t n) {
  if (!n || to == from) return to;
  uintptr_t d = (uintptr_t)to, s = (uintptr_t)from;
  if (d - s >= n && s - d >= n) { bdiff_memcpy(to, n, from, n); return to; }
  uintptr_t base = d < s ? d : s;
  uintptr_t end = (d > s ? d : s) + n;
  bdiff_memmove_overlap((void *)base, end - base, d - base, s - base, n);
  return to;
}
void *memset(void *to, int c, size_t n) { if (n) bdiff_memset(to, n, (uint8_t)c); return to; }
int memcmp(const void *x, const void *y, size_t n) { return n ? bdiff_memcmp(x, n, y, n) : 0; }
