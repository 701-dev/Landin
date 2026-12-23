#include "ops.h"
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <math.h>
#include <stdlib.h>

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000.0 + t.tv_nsec / 1e6;
}

static float number(uint32_t word) {
    float x;
    memcpy(&x, &word, 4);
    return x;
}

static uint32_t bits(float x) {
    uint32_t word;
    memcpy(&word, &x, 4);
    return word;
}

// Scalar CPU comparator. Accumulate contiguous rows of the right matrix.
static void cpu(const uint32_t *h, const uint32_t *src, uint32_t *dst) {
    for (unsigned y = 0; y < h[1]; y++, dst += h[7]) {
        if (h[0] == 1) {
            memset(dst, 0, 4*h[2]);
            const uint32_t *right = src + h[1]*h[5];
            for (unsigned k = 0; k < h[3]; k++, right += h[6]) {
                float a = number(src[y*h[5]+k]);
                for (unsigned x = 0; x < h[2]; x++)
                    dst[x] = bits(number(dst[x]) + a * number(right[x]));
            }
        } else {
            unsigned row = (y*h[4] + h[4]/2) / h[1];
            for (unsigned x = 0; x < h[2]; x++)
                dst[x] = src[row*h[5] + (x*h[3] + h[3]/2) / h[2]];
        }
    }
}

static int trial(const uint32_t *h) {
    size_t out = 8 + (h[0] == 1 ? h[1]*h[5] + h[3]*h[6] : h[4]*h[5]);
    size_t count = out + h[1]*h[7];
    uint32_t *data = malloc(count*4), *baseline = malloc(count*4);
    uint32_t *again = malloc(count*4);
    int ok = 0;
    if (!data || !baseline || !again) goto done;
    memcpy(data, h, 32);
    uint32_t seed = 17;
    for (size_t i = 8; i < count; i++) {
        seed = 1664525u * seed + 1013904223u;
        data[i] = i >= out ? 0xdeadbeef : h[0] == 2 ? seed :
                  bits(((int)(seed >> 16) - 32768) / 32769.0f);
    }
    memcpy(baseline, data, count*4);
    double start = now();
    cpu(h, baseline+8, baseline+out);
    double elapsed = now() - start;
    if (!gpu_execute(data, count, 10, again) || memcmp(data, again, count*4) ||
        memcmp(data, baseline, out*4)) goto done;
    double worst = 0;
    for (unsigned y = 0; y < h[1]; y++) {
        for (unsigned x = 0; x < h[7]; x++) {
            size_t i = out + y*h[7] + x;
            if (x >= h[2]) {
                if (data[i] != 0xdeadbeef) goto done;
            } else if (h[0] == 1) {
                double ref = 0, scale = 0;
                for (unsigned k = 0; k < h[3]; k++) {
                    double term = (double)number(data[8+y*h[5]+k]) *
                                  number(data[8+h[1]*h[5]+k*h[6]+x]);
                    ref += term;
                    scale += fabs(term);
                }
                double error = fabs(number(data[i]) - ref);
                double tolerance = (h[3]+1)*0x1p-23*scale;
                if (!(error <= tolerance && fabs(number(baseline[i])-ref) <= tolerance)) goto done;
                if (error > worst) worst = error;
            } else {
                unsigned sx = (x+0.5)*h[3]/h[2], sy = (y+0.5)*h[4]/h[1];
                uint32_t ref = data[8+sy*h[5]+sx];
                if (data[i] != ref || baseline[i] != ref) goto done;
            }
        }
    }
    printf("cpu=%.5f ms max_error=%.9g\n", elapsed, worst);
    ok = 1;
done:
    free(again);
    free(data);
    free(baseline);
    return ok;
}

int main(void) {
    const uint32_t cases[][8] = {
        {1,3,5,7,0,9,8,6}, {1,1,1,0,0,0,1,2}, {1,257,259,255,0,256,261,263},
        {2,1,1,2,2,3,0,2}, {2,7,13,1,1,2,0,15}, {2,3,5,11,7,12,0,8},
        {2,1081,1921,1279,719,1280,0,1924}
    };
    const uint32_t bad[][8] = {
        {1,3,5,7,0,6,5,5}, {2,1,1,0,1,1,0,1}, {2,2,3,1,1,1,0,2},
        {1,3,5,7,0,7,4,5}, {1,3,5,7,1,7,5,5}, {2,1,1,1,1,1,1,1},
        {1,32768,1,1,0,1,1,1}, {3,1,1,1,1,1,0,1}
    };
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++)
        if (gpu_plan(bad[i], (uint32_t[]){65535,64,UINT32_MAX})) return 2;
    if (gpu_plan(cases[0], (uint32_t[]){1,64,108})) return 2;
    // The 7 by 13 resize needs two groups of 64 lanes.
    if (gpu_plan(cases[4], (uint32_t[]){1,64,UINT32_MAX})) return 2;
    for (unsigned i = 0; i < sizeof cases / sizeof *cases; i++)
        if (!trial(cases[i])) {
            fprintf(stderr, "Failed operation case %u\n", i);
            return 1;
        }
    uint32_t boundary[] = {1,1,1,1,0,1,1,1, bits(0x1p-126f), bits(0x1p126f), 0};
    if (!gpu_execute(boundary, 11, 0, NULL) || boundary[10] != bits(1.0f)) {
        fprintf(stderr, "Smallest normal operand failed\n");
        return 1;
    }
    puts("Smallest normal times 2^126 = 1");
    return 0;
}
