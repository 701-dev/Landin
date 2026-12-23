#include "../../native/dispatch.h"
#include "ops.h"

// The caller owns the packed input and output, including row padding.
int gpu_execute(uint32_t *data, size_t count, unsigned repeats, uint32_t *again) {
#ifdef __APPLE__
    WGPUBackendType backend = WGPUBackendType_Metal;
#else
    WGPUBackendType backend = WGPUBackendType_Vulkan;
#endif
    if (count < 8 || !data) return 0;
    WGPUDevice dev;
    WGPUQueue queue;
    WGPUShaderModule shader;
    double start = now();
    uintptr_t handle = compute_open("ops.wgsl", backend, &dev, &queue, &shader);
    if (!handle) return 0;
    int ok = 0;
    WGPUComputePipeline pipeline = NULL;
    WGPUBuffer storage = NULL, staging = NULL;
    WGPULimits caps = {0};
    if (wgpuDeviceGetLimits(dev, &caps) != WGPUStatus_Success) goto done;
    uint64_t words = (caps.maxBufferSize < caps.maxStorageBufferBindingSize ?
                      caps.maxBufferSize : caps.maxStorageBufferBindingSize) / 4;
    uint32_t limits[] = {caps.maxComputeWorkgroupsPerDimension,
        caps.maxComputeWorkgroupSizeX < caps.maxComputeInvocationsPerWorkgroup ?
        caps.maxComputeWorkgroupSizeX : caps.maxComputeInvocationsPerWorkgroup,
        words > UINT32_MAX ? UINT32_MAX : (uint32_t)words};
    uint32_t groups = gpu_plan(data, limits);
    if (!groups || count != limits[2]) goto done;
    const char *entry = data[0] == 1 ? "product" : "resize";
    pipeline = wgpuDeviceCreateComputePipeline(dev, &(WGPUComputePipelineDescriptor){
        .compute = {.module = shader, .entryPoint = {entry, strlen(entry)}}});
    size_t bytes = count * 4;
    storage = wgpuDeviceCreateBuffer(dev, &(WGPUBufferDescriptor){
        .size = bytes, .usage = WGPUBufferUsage_Storage | WGPUBufferUsage_CopyDst | WGPUBufferUsage_CopySrc});
    staging = wgpuDeviceCreateBuffer(dev, &(WGPUBufferDescriptor){
        .size = bytes, .usage = WGPUBufferUsage_MapRead | WGPUBufferUsage_CopyDst});
    if (!pipeline || !storage || !staging || !compute_wait(handle)) goto done;
    double setup = now();
    wgpuQueueWriteBuffer(queue, storage, 0, data, bytes);
    wgpuQueueSubmit(queue, 0, NULL);
    if (!compute_wait(handle)) goto done;
    double upload = now();
    if (!dispatch(dev, queue, pipeline, storage, bytes, groups) || !compute_wait(handle)) goto done;
    double first = now();
    if (!readback(handle, dev, queue, storage, staging, data, bytes)) goto done;
    double end = now();
    if (!repeats) {
        ok = 1;
        goto done;
    }
    for (unsigned i = 0; i < repeats; i++)
        if (!dispatch(dev, queue, pipeline, storage, bytes, groups)) goto done;
    if (!compute_wait(handle)) goto done;
    double resident = (now() - end) / repeats;
    if (again && !readback(handle, dev, queue, storage, staging, again, bytes)) goto done;
    printf("%s %ux%u setup=%.4f upload=%.4f first=%.4f read=%.4f total=%.4f resident=%.4f ",
           entry, data[1], data[2], setup-start, upload-setup, first-upload, end-first,
           end-start, resident);
    ok = 1;
done:
    if (staging) wgpuBufferRelease(staging);
    if (storage) wgpuBufferRelease(storage);
    if (pipeline) wgpuComputePipelineRelease(pipeline);
    wgpuShaderModuleRelease(shader);
    gpu_close(handle);
    return ok;
}
