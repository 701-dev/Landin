/* Host ABI details which are macros or vary with the C library. */
#include <errno.h>
#include <string.h>
#include <sys/stat.h>

int compiler_directory(const char *path)
{
    struct stat s;
    return stat(path, &s) == 0 && S_ISDIR(s.st_mode);
}

const char *compiler_error(void)
{
    return strerror(errno);
}
