/*  The two words the harness reads; see bench.h. */
#include "bench.h"

volatile int32_t bench_status = -1;
volatile uint32_t bench_digest;

/*  Called by start-*.S once memory is initialised. */
void bench_main(void)
{
    bench_status = bench();
}
