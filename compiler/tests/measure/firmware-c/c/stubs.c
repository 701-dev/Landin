/*  The system calls newlib's reentrant layer names, for a reference that
 *  reaches it: cJSON's numbers go through newlib's strtod, whose big
 *  integers come from malloc, and so from _sbrk, which grows a heap from
 *  the end of static RAM to 2 KiB below the stack's top.  The others
 *  fail, as nothing on a measured path calls them.  The pinned toolchain
 *  ships no libnosys, so these stand in for it; an image that calls none
 *  links none of them. */
#include <errno.h>
#include <sys/stat.h>

#undef errno
extern int errno;

int _close(int file) { (void)file; errno = EBADF; return -1; }
int _fstat(int file, struct stat *st) { (void)file; (void)st; errno = EBADF; return -1; }
int _isatty(int file) { (void)file; return 0; }
int _lseek(int file, int offset, int whence) { (void)file; (void)offset; (void)whence; errno = EBADF; return -1; }
int _read(int file, char *buffer, int size) { (void)file; (void)buffer; (void)size; errno = EBADF; return -1; }
int _write(int file, const char *buffer, int size) { (void)file; (void)buffer; (void)size; errno = EBADF; return -1; }

extern char __heap_start[], __stack_top[];
static char *heap_end = __heap_start;

void *_sbrk(int increment)
{
    char *previous = heap_end;
    if (increment > __stack_top - 2048 - heap_end) {
        errno = ENOMEM;
        return (void *)-1;
    }
    heap_end += increment;
    return previous;
}

int _kill(int pid, int signal) { (void)pid; (void)signal; errno = EINVAL; return -1; }
int _getpid(void) { return 1; }
void _exit(int status) { (void)status; for (;;) {} }
