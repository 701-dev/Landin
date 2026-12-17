/* Native dudect smoke. All data here are synthetic test inputs. */
#include <string.h>
#define DUDECT_IMPLEMENTATION
#include <dudect.h>

extern int candidate_aead(uint32_t, uint32_t, const uint8_t *, const uint8_t *,
                          const uint8_t *, uint32_t, const uint8_t *, uint32_t,
                          uint8_t *, uint8_t *);

static uint32_t algorithm;
static uint8_t nonce[12], aad[13], message[32], ciphertext[32], tag[16];
enum test { DELAY, SEAL, REJECT };
static enum test operation;

void prepare_inputs(dudect_config_t *config, uint8_t *data, uint8_t *classes)
{
    size_t count = config->number_measurements;
    randombytes(data, count * config->chunk_size);
    randombytes(classes, count);
    for (size_t i = 0; i < count; ++i, data += config->chunk_size) {
        classes[i] &= 1;
        if (operation == REJECT) {
            /* Same key, ciphertext and rejection result. Only the
               position of the wrong tag byte differs. */
            memset(data, 0, 32);
            memcpy(data + 32, tag, 16);
            data[32 + 15 * classes[i]] ^= 1;
        } else if (operation == DELAY) {
            data[0] = classes[i];
        } else if (!classes[i]) {
            memset(data, 0, 32);
        }
    }
}

uint8_t do_one_computation(uint8_t *data)
{
    uint8_t output[32];
    if (operation == DELAY) {
        if (data[0])
            for (volatile unsigned i = 0; i < 128; ++i) {}
        return data[0];
    }
    int reject = operation == REJECT;
    if (candidate_aead(algorithm, reject, data, nonce, aad, sizeof aad,
                       reject ? ciphertext : message, sizeof message,
                       output, data + 32) != reject)
        abort();
    return data[32];
}

static bool sample(enum test mode)
{
    operation = mode;
    puts(mode == DELAY ? "delayed control" :
         mode == SEAL ? "seal fixed/random key" : "reject first/last mismatch");
    dudect_config_t config = {.chunk_size = 48, .number_measurements = 40000};
    dudect_ctx_t ctx;
    dudect_init(&ctx, &config);
    bool found = false;
    /* First batch sets cropping thresholds. */
    for (int batch = 0; batch < 3 && !found; ++batch)
        found = dudect_main(&ctx) == DUDECT_LEAKAGE_FOUND;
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
    const uint32_t algorithms[] = {0, 16, 24, 32};
    uint8_t key[32] = {0};
    if (!sample(DELAY))
        return EXIT_FAILURE;
    for (size_t i = 0; i < sizeof algorithms / sizeof *algorithms; ++i) {
        algorithm = algorithms[i];
        if (algorithm)
            printf("AES-%u-GCM\n", algorithm * 8);
        else
            puts("ChaCha20-Poly1305");
        if (candidate_aead(algorithm, 0, key, nonce, aad, sizeof aad, message,
                           sizeof message, ciphertext, tag) ||
            !sample(SEAL) || !sample(REJECT))
            return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
