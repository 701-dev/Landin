#ifndef LANDIN_GPU_COMPUTE_DISPATCH_H
#define LANDIN_GPU_COMPUTE_DISPATCH_H

#include <wgpu.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

uintptr_t compute_open(const char *, WGPUBackendType, WGPUDevice *, WGPUQueue *, WGPUShaderModule *);
int compute_wait(uintptr_t);
void gpu_close(uintptr_t);
static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000.0 + t.tv_nsec / 1e6;
}

static void mapped(WGPUMapAsyncStatus status, WGPUStringView msg, void *data, void *unused) {
    *(int *)data = status == WGPUMapAsyncStatus_Success;
}

static int submit(WGPUQueue queue, WGPUCommandEncoder encoder) {
    WGPUCommandBuffer commands = wgpuCommandEncoderFinish(encoder, NULL);
    wgpuCommandEncoderRelease(encoder);
    if (!commands) return 0;
    wgpuQueueSubmit(queue, 1, &commands);
    wgpuCommandBufferRelease(commands);
    return 1;
}

// A submission leaves the binding resident for the next pipeline.
static int dispatch(WGPUDevice dev, WGPUQueue queue, WGPUComputePipeline pipeline,
                    WGPUBuffer storage, size_t bytes, uint32_t groups) {
    if (!groups) return 1;
    WGPUBindGroupLayout layout = wgpuComputePipelineGetBindGroupLayout(pipeline, 0);
    if (!layout) return 0;
    WGPUBindGroupEntry binding = {.buffer = storage, .size = bytes};
    WGPUBindGroup group = wgpuDeviceCreateBindGroup(dev, &(WGPUBindGroupDescriptor){
        .layout = layout, .entryCount = 1, .entries = &binding
    });
    wgpuBindGroupLayoutRelease(layout);
    if (!group) return 0;
    WGPUCommandEncoder encoder = wgpuDeviceCreateCommandEncoder(dev, NULL);
    WGPUComputePassEncoder pass = encoder ? wgpuCommandEncoderBeginComputePass(encoder, NULL) : NULL;
    if (!pass) {
        wgpuBindGroupRelease(group);
        if (encoder) wgpuCommandEncoderRelease(encoder);
        return 0;
    }
    wgpuComputePassEncoderSetPipeline(pass, pipeline);
    wgpuComputePassEncoderSetBindGroup(pass, 0, group, 0, NULL);
    wgpuComputePassEncoderDispatchWorkgroups(pass, groups, 1, 1);
    wgpuComputePassEncoderEnd(pass);
    wgpuComputePassEncoderRelease(pass);
    wgpuBindGroupRelease(group);
    return submit(queue, encoder);
}

static int readback(uintptr_t handle, WGPUDevice dev, WGPUQueue queue,
                    WGPUBuffer storage, WGPUBuffer staging, void *data, size_t bytes) {
    int ready = 0;
    WGPUCommandEncoder encoder = wgpuDeviceCreateCommandEncoder(dev, NULL);
    if (!encoder) return 0;
    wgpuCommandEncoderCopyBufferToBuffer(encoder, storage, 0, staging, 0, bytes);
    if (!submit(queue, encoder)) return 0;
    wgpuBufferMapAsync(staging, WGPUMapMode_Read, 0, bytes, (WGPUBufferMapCallbackInfo){
        .mode = WGPUCallbackMode_AllowProcessEvents, .callback = mapped, .userdata1 = &ready});
    if (!compute_wait(handle) || !ready) return 0;
    const void *result = wgpuBufferGetConstMappedRange(staging, 0, bytes);
    if (!result) return 0;
    memcpy(data, result, bytes);
    wgpuBufferUnmap(staging);
    return 1;
}

#endif
