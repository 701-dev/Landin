/*  JSON validation: cJSON parses the search result (c/data/document.h),
 *  and refuses it once its last byte that is not white space is cut
 *  off.  cJSON builds the document's tree as it parses; its nodes come
 *  from a static pool rather than the C library's heap. */
#include "bench.h"
#include "cJSON.h"
#include "data/document.h"
#include "pool.h"

int bench(void)
{
    cJSON_Hooks hooks = {pool_take, pool_give};
    cJSON_InitHooks(&hooks);
    const char *text = (const char *)OPAQUE(document);
    cJSON *whole = cJSON_ParseWithLength(text, sizeof document);
    if (!whole)
        return 1;
    cJSON_Delete(whole);
    pool_reset();
    cJSON *cut = cJSON_ParseWithLength(text, sizeof document - 2);
    if (cut)
        return 1;
    const uint8_t outcome[1] = {1};
    bench_digest = fnv(2166136261u, outcome, 1);
    return 42;
}
