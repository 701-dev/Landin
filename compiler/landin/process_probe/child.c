/* A real child. No shell, PATH lookup, or stdio buffering between writes. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <signal.h>
#include <sys/file.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static const char *value(const char *name)
{
    const char *v = getenv(name);
    return v ? v : "-";
}

int main(int argc, char **argv)
{
    if (argc == 3 && !strcmp(argv[1], "ignore-child")) {
        signal(SIGCHLD, SIG_IGN);
        execl(argv[2], argv[2], "ignored", (char *)NULL);
        return 99;
    }
    if (argc != 4 || (strcmp(argv[1], "private") && strcmp(argv[2], "a b")) || *argv[3]) return 98;
    const char *mode = argv[1];
    if (!strcmp(mode, "timeout") || !strcmp(mode, "cancel")) {
        /* A descendant with the same group must also lose this lock. */
        int fd = open("held", O_RDWR | O_CREAT, 0600);
        if (fd < 0 || flock(fd, LOCK_EX) || fork() < 0) return 97;
        alarm(5);
        if (!strcmp(mode, "cancel") && getpid() == getpgrp())
            kill(getppid(), SIGTERM);
        for (;;) pause();
    }
    if (!strcmp(mode, "pipe"))
        raise(SIGPIPE);
    if (!strcmp(mode, "signal") || !strcmp(mode, "attached-signal"))
        raise(SIGTERM);
    if (!strcmp(mode, "forward")) {
        alarm(5);
        kill(getppid(), SIGTERM);
        for (;;) pause();
    }
    if (!strcmp(mode, "private")) {
        char cwd[4096];
        if (strcmp(argv[2], ".") || !getcwd(cwd, sizeof cwd)
            || !strstr(cwd, "probe.refine-private-")) return 96;
        if (close(creat("debris", 0600))) return 95;
    }
    if (!strcmp(mode, "input") || !strcmp(mode, "attached")) {
        char data[8];
        ssize_t n = read(0, data, sizeof data);
        if (n <= 0 || write(1, data, n) != n) return 94;
    }
    if (!strcmp(mode, "large")) {
        char block[70001] = {0};
        return write(1, block, sizeof block) == sizeof block ? 0 : 93;
    }
    dprintf(1, "%s|%s|%s|%s|%s|%s|%s\n", strrchr(argv[0], '/') + 1,
            value("KEEP"), value("BLANK"), value("LANDIN_REFINE"),
            value("NIX_DONT_SET_RPATH_x86_64_unknown_linux_gnu"),
            value("SET"), value("PATH"));
    if (write(2, "err\0!", 5) != 5 || write(1, "out\0!", 5) != 5) return 92;
    return 17;
}
