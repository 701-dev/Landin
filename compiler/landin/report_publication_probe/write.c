/* Pair the existing open/advance faults with refusals at staged writes. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef ADA
#define REAL(x) __real_##x
#define WRAP(x) __wrap_##x
#else
#define REAL(x) real_##x
#define WRAP(x) x
#endif

int REAL(landin_publication_stage_write_reason)(const char *, const char *,
                                               size_t, char *, size_t);

int WRAP(landin_publication_stage_write_reason)(const char *path, const char *data,
                                               size_t size, char *why, size_t room)
{
    static unsigned seen;
    const char *requested = getenv("PROBE_FAULT");
    char key[40];
    snprintf(key, sizeof key, "write.%u", ++seen);
    if (requested && !strcmp(requested, key)) {
        snprintf(why, room, "injected refusal %s", key);
        return -1;
    }
    return REAL(landin_publication_stage_write_reason)(path, data, size, why, room);
}
