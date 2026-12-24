/*  JSON reading: `search_metadata.count` from the search result
 *  (c/data/document.h) with cJSON, which parses the whole document into
 *  a tree whose nodes come from a static pool. */
#include "bench.h"
#include "cJSON.h"
#include "data/document.h"
#include "pool.h"

int bench(void)
{
    cJSON_Hooks hooks = {pool_take, pool_give};
    cJSON_InitHooks(&hooks);
    cJSON *whole = cJSON_ParseWithLength((const char *)OPAQUE(document), sizeof document);
    if (!whole)
        return 1;
    cJSON *meta = cJSON_GetObjectItemCaseSensitive(whole, "search_metadata");
    cJSON *count = cJSON_GetObjectItemCaseSensitive(meta, "count");
    if (!cJSON_IsNumber(count) || count->valuedouble != 4)
        return 1;
    uint32_t value = (uint32_t)count->valuedouble;
    uint8_t word[4] = {(uint8_t)value, (uint8_t)(value >> 8), (uint8_t)(value >> 16),
                       (uint8_t)(value >> 24)};
    cJSON_Delete(whole);
    bench_digest = fnv(2166136261u, word, 4);
    return 42;
}
