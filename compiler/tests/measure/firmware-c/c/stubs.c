/*  The system calls newlib's reentrant layer names, for a reference that
 *  reaches it: cJSON's numbers go through newlib's strtod, whose big
 *  integers come from malloc, and so from _sbrk, which grows a heap from
 *  the end of static RAM to 2 KiB below the stack's top.  The others
 *  fail, as nothing on a measured path calls them.  The pinned toolchain
 *  ships no libnosys, so these stand in for it; an image that calls none
 *  links none of them. */
#include <errno.h>
#include <stdint.h>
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
static uintptr_t heap_end;

/*  Addresses as integers: the heap's bounds come from two linker
 *  symbols, and pointers into distinct objects may not be compared or
 *  subtracted.  The heap neither shrinks below its start nor grows into
 *  the 2 KiB below the stack's top. */
void *_sbrk(int increment)
{
    uintptr_t start = (uintptr_t)__heap_start;
    uintptr_t limit = (uintptr_t)__stack_top - 2048;
    if (heap_end == 0)
        heap_end = start;
    uintptr_t previous = heap_end;
    uintptr_t change = (uintptr_t)(intptr_t)increment;
    if (increment >= 0 ? previous > limit || change > limit - previous
                       : 0u - change > previous - start) {
        errno = ENOMEM;
        return (void *)-1;
    }
    heap_end = previous + change;
    return (void *)previous;
}

int _kill(int pid, int signal) { (void)pid; (void)signal; errno = EINVAL; return -1; }
int _getpid(void) { return 1; }
void _exit(int status) { (void)status; for (;;) {} }
