#include "dispatch.h"
uintptr_t compute_prepare(uint32_t *);
uint32_t compute_matches(uint32_t);

static int run(uintptr_t handle, WGPUDevice dev, WGPUQueue queue,
               WGPUComputePipeline *pipelines, WGPULimits caps, uint32_t n) {
    uint64_t words = (caps.maxBufferSize < caps.maxStorageBufferBindingSize ?
                      caps.maxBufferSize : caps.maxStorageBufferBindingSize) / 4;
    uint32_t args[12] = {n, caps.maxComputeWorkgroupsPerDimension,
        caps.maxComputeWorkgroupSizeX < caps.maxComputeInvocationsPerWorkgroup ?
        caps.maxComputeWorkgroupSizeX : caps.maxComputeInvocationsPerWorkgroup,
        words > UINT32_MAX ? UINT32_MAX : (uint32_t)words};
    uint32_t *data = (uint32_t *)compute_prepare(args);
    if (!data || args[5] != (n + 63) / 64 || args[7] != args[5]) return 0;
    size_t bytes = (n + 1) * 4;
    int ok = 0;
    WGPUBuffer storage = wgpuDeviceCreateBuffer(dev, &(WGPUBufferDescriptor){
        .size = bytes, .usage = WGPUBufferUsage_Storage | WGPUBufferUsage_CopyDst | WGPUBufferUsage_CopySrc});
    WGPUBuffer staging = wgpuDeviceCreateBuffer(dev, &(WGPUBufferDescriptor){
        .size = bytes, .usage = WGPUBufferUsage_MapRead | WGPUBufferUsage_CopyDst});
    if (!storage || !staging || !compute_wait(handle)) goto done;
    double start = now(), uploaded = 0, executed = 0;
    for (int i = 0; i < 12; i += 2) {
        uint32_t entry = args[i], groups = args[i+1];
        if (entry == UINT32_MAX) {
            wgpuQueueWriteBuffer(queue, storage, 0, data, bytes);
            // Flush deferred writes before waiting for upload.
            wgpuQueueSubmit(queue, 0, NULL);
        } else if (entry == UINT32_MAX - 1) {
            if (!compute_wait(handle)) goto done;
            if (!uploaded) uploaded = now();
            else executed = now();
        } else if (entry == UINT32_MAX - 2) {
            if (i != 10) goto done;
            break;
        } else if (!entry || entry > 2 || groups > caps.maxComputeWorkgroupsPerDimension ||
                   !dispatch(dev, queue, pipelines[entry-1], storage, bytes, groups)) {
            goto done;
        }
    }
    if (args[10] != UINT32_MAX - 2 || !executed) goto done;
    if (!readback(handle, dev, queue, storage, staging, data, bytes)) goto done;
    double end = now();
    if (!compute_matches(n)) goto done;
    printf("%u sum=%u upload=%.3f execute=%.3f read=%.3f ms\n", n, data[0],
           uploaded-start, executed-uploaded, end-executed);
    ok = 1;
done:
    if (storage) wgpuBufferRelease(storage);
    if (staging) wgpuBufferRelease(staging);
    return ok;
}

int main(void) {
#ifdef __APPLE__
    WGPUBackendType backend = WGPUBackendType_Metal;
#else
    WGPUBackendType backend = WGPUBackendType_Vulkan;
#endif
    WGPUDevice dev;
    WGPUQueue queue;
    WGPUShaderModule shader;
    uintptr_t handle = compute_open("vector.wgsl", backend, &dev, &queue, &shader);
    if (!handle) {
        fprintf(stderr, "Cannot open compute device or vector.wgsl\n");
        return 3;
    }
    int status = 1;
    WGPULimits caps = {0};
    WGPUComputePipeline pipelines[2] = {0};
    const char *names[] = {"transform", "reduce"};
    if (wgpuDeviceGetLimits(dev, &caps) != WGPUStatus_Success) goto done;
    if (compute_prepare((uint32_t[12]){65, 1, 64, 66}) ||
        compute_prepare((uint32_t[12]){65, 2, 63, 66}) ||
        compute_prepare((uint32_t[12]){65, 2, 64, 65})) goto done;
    for (int i = 0; i < 2; i++) {
        pipelines[i] = wgpuDeviceCreateComputePipeline(dev, &(WGPUComputePipelineDescriptor){
            .compute = {.module = shader, .entryPoint = {names[i], strlen(names[i])}}
        });
        if (!pipelines[i] || !compute_wait(handle)) goto done;
    }
    uint32_t counts[] = {0, 1, 64, 65, 131};
    for (int i = 0; i < sizeof counts / sizeof *counts; i++)
        if (!run(handle, dev, queue, pipelines, caps, counts[i])) {
            fprintf(stderr, "Compute or CPU comparison failed at %u elements\n", counts[i]);
            goto done;
        }
    status = 0;
done:
    for (int i = 0; i < 2; i++)
        if (pipelines[i]) wgpuComputePipelineRelease(pipelines[i]);
    wgpuShaderModuleRelease(shader);
    gpu_close(handle);
    return status;
}
