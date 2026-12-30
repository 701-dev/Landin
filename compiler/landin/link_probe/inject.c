/* Compile twice, once against the platform objects and once with ld --wrap
   against Ada's library. Each child runs one transaction. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <signal.h>
#include <string.h>

#ifdef ADA
#define REAL(x) __real_##x
#define WRAP(x) __wrap_##x
#else
#define REAL(x) real_##x
#define WRAP(x) x
#endif

int REAL(landin_publication_open)(const char *, int, const char *, int *,
                                  char *, size_t, char *, size_t);
int REAL(landin_publication_step)(int, int, const char *const *, size_t,
                                  const uint64_t *, size_t, char *, size_t);

static int fault(int phase, char *why, size_t room)
{
    static int seen[6];
    const char *requested = getenv("PROBE_FAULT");
    char key[40];
    if (!requested || !*requested || phase < 0 || phase > 5) return 0;
    snprintf(key, sizeof key, "%d.%d", phase, ++seen[phase]);
    if (strcmp(requested + 1, key)) return 0;
    if (*requested == 'c') {
        raise(SIGTERM);
        return 0;
    }
    snprintf(why, room, "injected refusal %s", key);
    return 1;
}

int WRAP(landin_publication_open)(const char *path, int flags, const char *root,
                                  int *token, char *stage, size_t size,
                                  char *why, size_t room)
{
    if (fault(5, why, room)) return -1;
    return REAL(landin_publication_open)(path, flags, root, token, stage, size, why, room);
}

int WRAP(landin_publication_step)(int token, int action, const char *const *paths,
                                  size_t n, const uint64_t *ids, size_t count,
                                  char *why, size_t room)
{
    if (fault(action, why, room)) return -1;
    return REAL(landin_publication_step)(token, action, paths, n, ids, count, why, room);
}
