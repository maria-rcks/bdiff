/* Minimal pre-CRT / pre-AVX2 entry gate: raw x86-64 startup asm, CPUID/XGETBV probe, ELF note mark,
   raw syscall primitive, and BSS buffers for src/gate.blood (compiled without AVX2). */
typedef unsigned long ul;

long bdiff_gate_call3(long n, ul a, ul b, ul c) {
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
void bdiff_hand_over_argv(ul argv);

static char **vars;
static const char *self = "";

enum { HEAD = 1024, DEEP = 4, WHOLE = 65536, PATH = 512 };
static char gate_head[HEAD];
static char gate_texts[DEEP][WHOLE];
static char gate_real[DEEP][PATH];
static char gate_join[DEEP][PATH];
static char gate_fd_buf[32];
static ul gate_stat_buf[18];
static ul gate_argv_buf[4096];
static int gate_tries;

ul bdiff_gate_kit_start_addr(void) { return (ul)kit_start; }
ul bdiff_gate_vars_addr(void) { return (ul)vars; }
ul bdiff_gate_self_addr(void) { return (ul)self; }
ul bdiff_gate_env_at(ul i) { return (vars && vars[i]) ? (ul)vars[i] : 0; }
unsigned char bdiff_gate_byte_at(ul addr) { return *(const unsigned char *)addr; }
ul bdiff_gate_u64_at(ul addr) { return *(const ul *)addr; }
void bdiff_gate_write_byte(ul addr, unsigned char v) { *(unsigned char *)addr = v; }
void bdiff_gate_write_u64(ul addr, ul v) { *(ul *)addr = v; }
ul bdiff_gate_buf_head(void) { return (ul)gate_head; }
ul bdiff_gate_buf_texts(int depth) { return (ul)gate_texts[depth]; }
ul bdiff_gate_buf_real(int depth) { return (ul)gate_real[depth]; }
ul bdiff_gate_buf_join(int depth) { return (ul)gate_join[depth]; }
ul bdiff_gate_buf_fd(void) { return (ul)gate_fd_buf; }
ul bdiff_gate_buf_stat(void) { return (ul)gate_stat_buf; }
ul bdiff_gate_buf_argv(void) { return (ul)gate_argv_buf; }
void bdiff_gate_tries_reset(void) { gate_tries = 0; }
int bdiff_gate_tries_inc(void) { return ++gate_tries; }
ul bdiff_gate_usual(int i) {
  static const char *const usual[] = {"/usr/bin/diff", "/bin/diff", "/usr/local/bin/gdiff", ""};
  return (ul)usual[i];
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
  bdiff_hand_over_argv((ul)argv);
  static const char no[] = "diff: this processor lacks AVX2, and there is no other diff\n";
  bdiff_gate_call3(1, 2, (ul)no, sizeof no - 1);
  bdiff_gate_call3(231, 127, 0, 0);
}

__asm__(".globl kit_start\nkit_start:\n xor %ebp, %ebp\n mov %rsp, %rdi\n mov %rsp, %rbx\n mov %rdx, %r12\n and $-16, %rsp\n"
        " call kit_gate\n mov %rbx, %rsp\n mov %r12, %rdx\n jmp _start\n");
