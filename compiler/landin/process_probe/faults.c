/* Test-only interposition. Consume a capture before reporting a failed
   close, and retain child ownership on the injected wait failure. */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>

static int fault(const char *name)
{
    const char *value = getenv("FAULT");
    return value && !strcmp(value, name);
}

int probe_clean(void)
{
    if (waitpid(-1, NULL, WNOHANG) != -1 || errno != ECHILD) return 0;
    DIR *d = opendir("/proc/self/fd");
    if (!d) return 0;
    int count = 0;
    struct dirent *entry;
    while ((entry = readdir(d)))
        if (entry->d_name[0] != '.') ++count;
    closedir(d);
    return count == 4;
}

extern void landin_cancellation_hold(void);
extern void landin_cancellation_release(void);

void probe_interrupt(void)
{
    landin_cancellation_hold();
    raise(SIGTERM);
    landin_cancellation_release();
}

extern int real_landin_tool_stop(int, int *);
extern int real_landin_channel_pending(void);
extern long real_landin_channel_read(char *, long);
extern int real_landin_channel_write(int, const char *, long);

int landin_channel_pending(void)
{
    return fault("poll") ? -1 : real_landin_channel_pending();
}

long landin_channel_read(char *into, long length)
{
    return fault("input") ? -1 : real_landin_channel_read(into, length);
}

int landin_channel_write(int fd, const char *item, long length)
{
    if (fault(fd == 1 ? "write" : "log")) return -1;
    return real_landin_channel_write(fd, item, length);
}

extern int real_landin_tool_capture(char *, size_t);
extern int real_landin_tool_capture_read(int, char **, size_t *);
extern int real_landin_tool_capture_close(int, char *, size_t);
extern int real_landin_tool_wait_reserved(int, int *, int, int *);
extern int real_landin_resource_usage(long long *, long long *);
extern long long real_landin_allocated_bytes(void);

int landin_tool_capture(char *name, size_t size)
{
    static int calls;
    if (fault("second") && ++calls == 2) { errno = EMFILE; return -1; }
    return real_landin_tool_capture(name, size);
}

int landin_tool_capture_read(int fd, char **data, size_t *size)
{
    if (fault("read") || fault("both")) return -1;
    return real_landin_tool_capture_read(fd, data, size);
}

int landin_tool_capture_close(int fd, char *reason, size_t size)
{
    int result = real_landin_tool_capture_close(fd, reason, size);
    static int calls;
    if (fault("twoclose") || ((fault("close") || fault("both")) && ++calls == 1)) {
        snprintf(reason, size, "injected close failure");
        return -1;
    }
    return result;
}

int landin_tool_wait_reserved(int child, int *status, int poll, int *owned)
{
    if (fault("wait")) { *owned = 1; return -1; }
    if (fault("reaped")) {
        if (real_landin_tool_wait_reserved(child, status, 0, owned) != child)
            abort();
        errno = ECHILD;
        return -1;
    }
    return real_landin_tool_wait_reserved(child, status, poll, owned);
}

int landin_tool_stop(int child, int *status)
{
    if (fault("reaped")) abort();
    return real_landin_tool_stop(child, status);
}

int landin_resource_usage(long long *cpu, long long *peak)
{
    if (fault("meter")) return -1;
    if (fault("counts")) { *cpu = 123; *peak = 456; return 0; }
    return real_landin_resource_usage(cpu, peak);
}

long long landin_allocated_bytes(void)
{
    if (fault("allocated")) return -1;
    if (fault("counts")) return 789;
    return real_landin_allocated_bytes();
}
