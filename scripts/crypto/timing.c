/* Bounded dudect smoke for the linked Landin equality mask. */
#include <string.h>
#define DUDECT_IMPLEMENTATION
#include <dudect.h>

extern uint32_t ct_eq(uint32_t, uint32_t);
static bool control;

void prepare_inputs(dudect_config_t *config, uint8_t *data, uint8_t *classes)
{
    size_t count = config->number_measurements;
    randombytes(data, count * config->chunk_size);
    randombytes(classes, count);
    for (size_t i = 0; i < count; ++i, data += config->chunk_size) {
        uint32_t pair[2];
        memcpy(pair, data, sizeof pair);
        classes[i] &= 1;
        if (!classes[i])
            pair[1] = pair[0];
        else if (pair[1] == pair[0])
            pair[1] ^= 1;
        memcpy(data, pair, sizeof pair);
    }
}

uint8_t do_one_computation(uint8_t *data)
{
    uint32_t pair[2];
    memcpy(pair, data, sizeof pair);
    if (control && pair[0] == pair[1]) {
        for (volatile unsigned i = 0; i < 128; ++i) {
            /* Deliberate delay in the equal class only. */
        }
    }
    return (uint8_t)ct_eq(pair[0], pair[1]);
}

static bool smoke(bool delayed)
{
    control = delayed;
    puts(delayed ? "dudect delayed control (expect leakage)" : "dudect ct_eq");
    dudect_config_t config = {.chunk_size = 2 * sizeof(uint32_t),
                              .number_measurements = 100000};
    dudect_ctx_t ctx;
    dudect_init(&ctx, &config);
    /* dudect discards the first batch to set the cropping thresholds. */
    bool found = false;
    for (int batch = 0; batch < 5 && !found; ++batch)
        found = dudect_main(&ctx) == DUDECT_LEAKAGE_FOUND;

    ttest_ctx_t *raw = ctx.ttest_ctxs[0];
    printf("raw samples equal=%.0f unequal=%.0f\n", raw->n[0], raw->n[1]);
    bool valid = raw->n[0] > DUDECT_ENOUGH_MEASUREMENTS &&
                 raw->n[1] > DUDECT_ENOUGH_MEASUREMENTS &&
                 isfinite(t_compute(raw));
    dudect_free(&ctx);
    if (!valid)
        fputs("Inconclusive raw timing sample. Check the native clock.\n", stderr);
    else if (found != delayed)
        fputs(delayed ? "Failed to detect the delayed control.\n"
                      : "Timing leakage detected in ct_eq.\n", stderr);
    return valid && found == delayed;
}

int main(void)
{
    if (ct_eq(42, 42) != UINT32_MAX || ct_eq(42, 43) != 0) {
        fputs("Expected ct_eq to return an all-ones or zero mask.\n", stderr);
        return EXIT_FAILURE;
    }
    return smoke(true) && smoke(false) ? EXIT_SUCCESS : EXIT_FAILURE;
}
