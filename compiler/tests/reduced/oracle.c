// Use the C compiler's native types, including F16C on x86-64.
// Arithmetic NaN payloads are target-specific. Verify the class before
// applying the storage API's stronger canonicalization rule.
#include <stdint.h>
#include <string.h>

uint16_t binary16(float x) {
    _Float16 y = (_Float16)x;
    uint16_t bits;
    memcpy(&bits, &y, sizeof bits);
    return (bits & 0x7fff) > 0x7c00 ? 0x7e00 : bits;
}

uint16_t bfloat16(float x) {
    __bf16 y = (__bf16)x;
    uint16_t bits;
    memcpy(&bits, &y, sizeof bits);
    return (bits & 0x7fff) > 0x7f80 ? 0x7fc0 : bits;
}
