/* The file that an editor gets from sdiff: made, edited, and removed again, also when a signal ends the program. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

extern char **environ;
/* A copy of the name: the caller may be done with its own long before the file is removed. */
static char kept[4200];
static char *volatile temporary;
static const int deadly[] = { SIGHUP, SIGTERM, SIGPIPE, SIGALRM, SIGXCPU, SIGXFSZ, SIGVTALRM, SIGPROF };
enum { COUNT = sizeof deadly / sizeof *deadly };
static struct sigaction before[COUNT], before_int, before_quit;

/* While the editor runs a signal has to wait, or the editor would write the file again after it was removed. */
static volatile sig_atomic_t editing, late;

static void die(int s) {
    if (editing) { late = s; return; }
    if (temporary) unlink(temporary);
    signal(s, SIG_DFL);
    raise(s);
}

/* Makes the file. `path` ends in XXXXXX, which become its name. */
int bdiff_make(char *path) {
    if (strlen(path) >= sizeof kept) { errno = ENAMETOOLONG; return -1; }
    struct sigaction a = { .sa_handler = die }, ignore = { .sa_handler = SIG_IGN };
    sigemptyset(&a.sa_mask);
    for (int i = 0; i < COUNT; i++) sigaddset(&a.sa_mask, deadly[i]);
    sigset_t was;
    sigprocmask(SIG_BLOCK, &a.sa_mask, &was);
    int fd = mkostemp(path, O_CLOEXEC);
    if (fd >= 0) {
        strcpy(kept, path);
        temporary = kept;
        for (int i = 0; i < COUNT; i++) {
            sigaction(deadly[i], 0, &before[i]);
            if (before[i].sa_handler != SIG_IGN) sigaction(deadly[i], &a, 0);
        }
        /* Keys that stop an editor's work are for the editor. */
        sigaction(SIGINT, &ignore, &before_int);
        sigaction(SIGQUIT, &ignore, &before_quit);
    }
    int e = errno;
    sigprocmask(SIG_SETMASK, &was, 0);
    errno = e;
    return fd;
}

void bdiff_drop(void) {
    if (!temporary) return;
    unlink(temporary);
    temporary = 0;
    for (int i = 0; i < COUNT; i++) sigaction(deadly[i], &before[i], 0);
    sigaction(SIGINT, &before_int, 0);
    sigaction(SIGQUIT, &before_quit, 0);
}

/* Runs the editor and waits for it. What `waitpid` says, or an error number below zero if it can't be started. */
int bdiff_edit(char *editor) {
    char *words[] = { editor, temporary, 0 };
    posix_spawnattr_t how;
    sigset_t usual;
    pid_t child;
    int status = 0;
    sigemptyset(&usual);
    if (before_int.sa_handler != SIG_IGN) sigaddset(&usual, SIGINT);
    if (before_quit.sa_handler != SIG_IGN) sigaddset(&usual, SIGQUIT);
    posix_spawnattr_init(&how);
    posix_spawnattr_setflags(&how, POSIX_SPAWN_SETSIGDEF);
    posix_spawnattr_setsigdefault(&how, &usual);
    editing = 1;
    int e = posix_spawnp(&child, editor, 0, &how, words, environ);
    posix_spawnattr_destroy(&how);
    if (!e) while (waitpid(child, &status, 0) < 0) if (errno != EINTR) { e = errno; break; }
    editing = 0;
    if (late) { die(late); return -EINTR; }
    return e ? -e : status;
}
