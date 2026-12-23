#include <stdint.h>
#include <stdio.h>

extern uintptr_t scene_dispatch(const int32_t *);

int main(void) {
    int32_t e[4];
    size_t bytes = 0;
    while (scanf("%d%d%d%d", e, e+1, e+2, e+3) == 4) {
        if (e[0] == 1) bytes = (size_t)e[1] * e[2] * 4;
        uintptr_t result = scene_dispatch(e);
        if (!result) return 1;
        if (!e[0] && fwrite((void *)result, 1, bytes, stdout) != bytes) return 2;
    }
    return !feof(stdin);
}
