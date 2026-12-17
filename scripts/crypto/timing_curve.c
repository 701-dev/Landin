/* Native dudect smoke for the secret-bearing operations. Verification
   takes public data. All inputs here are synthetic test material. */
#include <string.h>
#define DUDECT_IMPLEMENTATION
#include <dudect.h>

extern int candidate_x25519(const uint8_t *, const uint8_t *, uint8_t *);
extern void candidate_ed_public(const uint8_t *, uint8_t *);
extern void candidate_ed_sign(const uint8_t *, const uint8_t *, uint32_t, uint8_t *);

enum test { DELAY, EXCHANGE, PUBLIC, SIGN };
static enum test operation;

void prepare_inputs(dudect_config_t *config, uint8_t *data, uint8_t *classes)
{
    size_t count = config->number_measurements;
    randombytes(data, count * config->chunk_size);
    randombytes(classes, count);
    for (size_t i = 0; i < count; ++i, data += config->chunk_size) {
        classes[i] &= 1;
        if (operation == DELAY)
            data[0] = classes[i];
        else if (!classes[i])
            memset(data, 0, config->chunk_size);
    }
}

uint8_t do_one_computation(uint8_t *data)
{
    static const uint8_t peer[32] = {9};
    static const uint8_t message[64] = {0};
    uint8_t out[64];
    switch (operation) {
    case DELAY:
        if (data[0])
            for (volatile unsigned i = 0; i < 128; ++i) {}
        return data[0];
    case EXCHANGE:
        if (candidate_x25519(data, peer, out))
            abort();
        break;
    case PUBLIC:
        candidate_ed_public(data, out);
        break;
    case SIGN:
        candidate_ed_sign(data, message, sizeof message, out);
        break;
    }
    return out[0];
}

static bool sample(enum test mode)
{
    static const char *names[] = {
        "delayed control", "X25519 fixed/random scalar",
        "Ed25519 public fixed/random seed", "Ed25519 sign fixed/random seed"
    };
    operation = mode;
    puts(names[mode]);
    dudect_config_t config = {.chunk_size = 32, .number_measurements = 5000};
    dudect_ctx_t ctx;
    dudect_init(&ctx, &config);
    /* One batch sets the crop thresholds. Five more leave over 10,000
       measurements in each class. Check the delayed control the same way. */
    bool found = false;
    for (int batch = 0; batch < 6; ++batch)
        if (dudect_main(&ctx) == DUDECT_LEAKAGE_FOUND)
            found = true;
    ttest_ctx_t *raw = ctx.ttest_ctxs[0];
    printf("raw samples %.0f %.0f\n", raw->n[0], raw->n[1]);
    bool valid = raw->n[0] > DUDECT_ENOUGH_MEASUREMENTS &&
                 raw->n[1] > DUDECT_ENOUGH_MEASUREMENTS &&
                 isfinite(t_compute(raw));
    dudect_free(&ctx);
    if (!valid)
        fputs("Inconclusive raw timing sample.\n", stderr);
    else if (found != (mode == DELAY))
        fputs(found ? "Timing leakage detected.\n" : "Missed delayed control.\n", stderr);
    return valid && found == (mode == DELAY);
}

int main(void)
{
    setvbuf(stdout, NULL, _IOLBF, 0);
    return sample(DELAY) && sample(EXCHANGE) && sample(PUBLIC) && sample(SIGN)
        ? EXIT_SUCCESS : EXIT_FAILURE;
}
