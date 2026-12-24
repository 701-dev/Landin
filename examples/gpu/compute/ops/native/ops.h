#include <stdint.h>
#include <stddef.h>

uint32_t gpu_plan(const uint32_t header[8], uint32_t limits[3]);

// Pass zero repeats and NULL for one call. On success data holds the result.
// For timing, run additional calls without transfers and optionally copy
// the last result to a separate count-word array.
int gpu_execute(uint32_t *data, size_t count, unsigned repeats, uint32_t *again);
