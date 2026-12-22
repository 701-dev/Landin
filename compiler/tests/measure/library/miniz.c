#include <miniz/miniz.h>
#include <string.h>

int main(void) {
    unsigned char encoded[256], plain[16];
    const unsigned char input[] = "landin";
    mz_ulong n = sizeof encoded, m = sizeof plain;
    if (mz_compress(encoded, &n, input, sizeof input - 1) != MZ_OK) return 1;
    if (mz_uncompress(plain, &m, encoded, n) != MZ_OK) return 1;
    return m != sizeof input - 1 || memcmp(input, plain, m);
}
