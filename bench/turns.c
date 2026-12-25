/* Runs commands in turn and prints for each: median, fastest and slowest times in microseconds, peak memory in KiB, exit status, completed runs. Exit 125 means inconsistent statuses.
   usage: turns ROUNDS OUTPUT < commands     one command per line, words separated by tabs */
#define _GNU_SOURCE
#include <fcntl.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
extern char **environ;
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e6 + t.tv_nsec / 1e3; }
static int order(const void *a, const void *b) { double x = *(double *)a, y = *(double *)b; return x < y ? -1 : x > y; }
int main(int argc, char **argv) {
  int rounds = atoi(argv[1]), n = 0; static char *cmd[64][64]; static char lines[64][8192]; long mem[64] = {0}; int code[64] = {0}; double slow[64] = {0};
  while (n < 64 && fgets(lines[n], sizeof lines[n], stdin)) {
    int k = 0; lines[n][strcspn(lines[n], "\n")] = 0;
    for (char *w = strtok(lines[n], "\t"); w && k < 63; w = strtok(0, "\t")) cmd[n][k++] = w;
    if (k) n++;
  }
  /* nobody may take the machine down */
  struct rlimit cpu = {10, 10}, room = {8ul << 30, 8ul << 30}; setrlimit(RLIMIT_CPU, &cpu); setrlimit(RLIMIT_AS, &room);
  double *t = malloc(sizeof *t * rounds * n); int done[64] = {0};
  posix_spawn_file_actions_t f; posix_spawn_file_actions_init(&f);
  posix_spawn_file_actions_addopen(&f, 1, argv[2], O_WRONLY | O_CREAT | O_TRUNC, 0600);
  posix_spawn_file_actions_addopen(&f, 2, "/dev/null", O_WRONLY, 0);
  /* Each round has an order of its own, the same ones in every run: what ran just before decides how warm the caches
     are, so no command may always follow the same one. */
  int order_of[64]; unsigned long dice = 88172645463325252ul;
  for (int k = 0; k < n; k++) order_of[k] = k;
  for (int r = 0; r < rounds; r++) for (int k = 0; k < n; k++) {
    dice ^= dice << 13; dice ^= dice >> 7; dice ^= dice << 17;
    int from = k + (int)(dice % (unsigned long)(n - k)), i = order_of[from];
    order_of[from] = order_of[k]; order_of[k] = i;
    /* who needs seconds gets fewer rounds */
    if ((slow[i] > 2e6 && r >= 3) || (r && code[i] > 1)) continue;
    pid_t p; int s; struct rusage u; double a = now();
    if (posix_spawnp(&p, cmd[i][0], &f, 0, cmd[i], environ)) { code[i] = 127; continue; }
    wait4(p, &s, 0, &u); double d = now() - a; t[i * rounds + done[i]++] = d; slow[i] += d;
    if (u.ru_maxrss > mem[i]) mem[i] = u.ru_maxrss;
    int status = WIFSIGNALED(s) ? 128 + WTERMSIG(s) : WEXITSTATUS(s);
    code[i] = done[i] > 1 && status != code[i] ? 125 : status;
  }
  for (int i = 0; i < n; i++) {
    double *v = t + i * rounds;
    int count = done[i];
    qsort(v, count, sizeof *v, order);
    double median = count ? (v[(count - 1) / 2] + v[count / 2]) / 2 : 0;
    printf("%.1f %.1f %.1f %ld %d %d\n", median, count ? v[0] : 0, count ? v[count - 1] : 0, mem[i], code[i], count);
  }
}
