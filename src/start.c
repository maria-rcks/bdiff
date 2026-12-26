/* Minimal C primitives Blood cannot express directly: prefetch intrinsic, BSS state, and atomic once-flag. */
#include <signal.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>

struct bdiff_start_state { const char *words; size_t len; volatile sig_atomic_t begun; };
static struct bdiff_start_state start_state;
static atomic_flag give_up_first = ATOMIC_FLAG_INIT;

void bdiff_load_state(struct bdiff_start_state *out) { *out = start_state; }
void bdiff_save_state(const struct bdiff_start_state *st) { start_state = *st; }
int bdiff_claim_give_up(void) { return atomic_flag_test_and_set(&give_up_first) ? 1 : 0; }

/* Has the memory at d[at] brought closer. Only a hint: any address will do. */
void bdiff_fetch(const uint64_t *d, uint64_t at) { __builtin_prefetch((const void *)((uintptr_t)d + at * 8)); }

/* Blood 0.0.22 rejects exporting reserved libc symbols directly (llvm_unit_input/verify.blood). */
typedef long ssize_t;
typedef long off_t;
ssize_t bdiff_pread(int fd, void *to, size_t want, off_t at);
ssize_t pread(int fd, void *to, size_t want, off_t at) { return bdiff_pread(fd, to, want, at); }
