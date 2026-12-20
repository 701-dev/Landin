/* The native sampler of scripts/crypto/timing.py.  All data are synthetic
   test inputs the driver wrote.

       timing INPUT OUTPUT

   INPUT holds a header of six little-endian words, "LCT1", the operation,
   its parameter, the record size, the record count and the delayed
   control's spin count, then the records in the order to time them.  Each
   record is a class byte, the status the routine must return (255 for
   any), two bytes
   of padding and the operation's arguments.  OUTPUT receives one 64-bit
   count a record: the counter read just before the call and just after.
   The driver pins this process to its core; this program only measures. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern int timed_x25519(const uint8_t *, const uint8_t *, uint8_t *);
extern void timed_ed_public(const uint8_t *, uint8_t *);
extern void timed_ed_sign(const uint8_t *, const uint8_t *, uint32_t, uint8_t *);
extern int timed_aead(uint32_t, uint32_t, const uint8_t *, const uint8_t *, const uint8_t *,
                      uint32_t, const uint8_t *, uint32_t, uint8_t *, uint8_t *);
extern int timed_hmac_verify(uint32_t, const uint8_t *, uint32_t, const uint8_t *, uint32_t,
                             const uint8_t *, uint32_t);
extern int timed_hkdf(uint32_t, const uint8_t *, uint32_t, const uint8_t *, uint32_t,
                      const uint8_t *, uint32_t, uint8_t *, uint32_t);

enum { X25519 = 1, ED_PUBLIC, ED_SIGN, SEAL, OPEN, HMAC_VERIFY, HKDF };

/* Public operands every record shares, as timing.py's PUBLIC says. */
static const uint8_t nonce[12] = {7, 0, 0, 0, 0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47};
static const uint8_t aad[13] = {0x50, 0x51, 0x52, 0x53, 0xc0, 0xc1, 0xc2, 0xc3,
                                0xc4, 0xc5, 0xc6, 0xc7, 0xc8};
static const uint8_t message[64] = {0};
static const uint8_t salt[16] = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16};
static const uint8_t info[10] = {0xf0, 0xf1, 0xf2, 0xf3, 0xf4, 0xf5, 0xf6, 0xf7, 0xf8, 0xf9};

static inline uint64_t ticks(void)
{
#if defined(__x86_64__)
    uint32_t low, high;
    __asm__ volatile("lfence\n\trdtsc\n\tlfence" : "=a"(low), "=d"(high) :: "memory");
    return (uint64_t)high << 32 | low;
#elif defined(__aarch64__)
    uint64_t value;
    __asm__ volatile("isb\n\tmrs %0, cntvct_el0\n\tisb" : "=r"(value) :: "memory");
    return value;
#else
#error "timing.c counts with RDTSC on x86-64 and CNTVCT_EL0 on arm64 only"
#endif
}

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static int call(uint32_t operation, uint32_t parameter, const uint8_t *data)
{
    uint8_t out[64], tag[16];
    switch (operation) {
    case X25519:
        return timed_x25519(data, data + 32, out);
    case ED_PUBLIC:
        timed_ed_public(data, out);
        return 0;
    case ED_SIGN:
        timed_ed_sign(data, message, sizeof message, out);
        return 0;
    case SEAL:
        return timed_aead(parameter, 0, data, nonce, aad, sizeof aad, data + 32, 32, out, tag);
    case OPEN:
        memcpy(tag, data + 64, 16);
        return timed_aead(parameter, 1, data, nonce, aad, sizeof aad, data + 32, 32, out, tag);
    case HMAC_VERIFY:
        return timed_hmac_verify(parameter, data, 32, message, sizeof message, data + 32,
                                 parameter / 8);
    case HKDF:
        return timed_hkdf(parameter, salt, sizeof salt, data, 32, info, sizeof info, out, 42);
    }
    return -2;
}

int main(int argc, char **argv)
{
    if (argc != 3) {
        fputs("usage: timing INPUT OUTPUT\n", stderr);
        return 2;
    }
    FILE *in = fopen(argv[1], "rb");
    uint8_t header[24];
    if (!in || fread(header, 1, sizeof header, in) != sizeof header || memcmp(header, "LCT1", 4)) {
        fprintf(stderr, "%s is not a timing.py input\n", argv[1]);
        return 2;
    }
    uint32_t operation = word(header + 4), parameter = word(header + 8);
    uint32_t size = word(header + 12), count = word(header + 16), spin = word(header + 20);
    uint8_t *records = malloc((size_t)size * count);
    uint64_t *counts = malloc(sizeof *counts * count);
    if (!records || !counts || size < 4 || fread(records, size, count, in) != count) {
        fprintf(stderr, "%s holds fewer records than its header says\n", argv[1]);
        return 2;
    }
    fclose(in);
    for (uint32_t i = 0; i < count; ++i) {
        const uint8_t *record = records + (size_t)i * size;
        uint64_t before = ticks();
        int status = call(operation, parameter, record + 4);
        /* The delayed control: a secret branch in class 1 only. */
        if (spin && record[0])
            for (volatile uint32_t n = 0; n < spin; ++n) {}
        uint64_t after = ticks();
        if (record[1] != 255 && status != record[1]) {
            fprintf(stderr, "record %u returned %d, expected %u\n", i, status, record[1]);
            return 1;
        }
        counts[i] = after - before;
    }
    FILE *out = fopen(argv[2], "wb");
    if (!out || fwrite(counts, sizeof *counts, count, out) != count || fclose(out)) {
        fprintf(stderr, "could not write %s\n", argv[2]);
        return 2;
    }
#if defined(__aarch64__)
    uint64_t frequency;
    __asm__ volatile("mrs %0, cntfrq_el0" : "=r"(frequency));
    printf("{\"counter\": \"cntvct_el0\", \"hz\": %llu}\n", (unsigned long long)frequency);
#else
    puts("{\"counter\": \"rdtsc\", \"hz\": null}");
#endif
    return 0;
}
