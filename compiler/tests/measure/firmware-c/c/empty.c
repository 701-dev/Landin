/*  Startup alone: what every image of the comparison shares, measured so
 *  that it can be subtracted from each. */
#include "bench.h"

int bench(void)
{
    bench_digest = fnv(2166136261u, 0, 0);
    return 42;
}
