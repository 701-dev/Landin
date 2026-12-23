// Blocking, one offscreen job per device. The trial uses native callbacks
// (adapter and device requests complete inline in the pinned implementation).
#include <wgpu.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    WGPUInstance instance;
    WGPUAdapter adapter;
    WGPUDevice device;
    WGPUQueue queue;
    WGPUTexture source, target;
    WGPUBuffer staging;
    WGPURenderPipeline pipeline;
    unsigned mapped;
} Context;

static void adapter_ready(WGPURequestAdapterStatus status, WGPUAdapter adapter,
                          WGPUStringView msg, void *data, void *unused) {
    if (status == WGPURequestAdapterStatus_Success)
        ((Context *)data)->adapter = adapter;
}

static void device_ready(WGPURequestDeviceStatus status, WGPUDevice device,
                         WGPUStringView msg, void *data, void *unused) {
    if (status == WGPURequestDeviceStatus_Success)
        ((Context *)data)->device = device;
}

static void mapped(WGPUMapAsyncStatus status, WGPUStringView msg,
                   void *data, void *unused) {
    ((Context *)data)->mapped = status == WGPUMapAsyncStatus_Success;
}

void gpu_close(uintptr_t handle) {
    Context *c = (Context *)handle;
    if (c->pipeline) wgpuRenderPipelineRelease(c->pipeline);
    if (c->queue) wgpuQueueRelease(c->queue);
    if (c->device) wgpuDeviceRelease(c->device);
    if (c->adapter) wgpuAdapterRelease(c->adapter);
    if (c->instance) wgpuInstanceRelease(c->instance);
    free(c);
}

uintptr_t gpu_open(void) {
    char code[4096];
    FILE *file = fopen("quad.wgsl", "rb");
    if (!file) return 0;
    size_t length = fread(code, 1, sizeof code, file);
    int ok = feof(file) && !ferror(file);
    fclose(file);
    if (!ok || !length) return 0;
    Context *c = calloc(1, sizeof *c);
    if (!c) return 0;
    c->instance = wgpuCreateInstance(NULL);
    if (!c->instance) goto failed;
    wgpuInstanceRequestAdapter(c->instance, &(WGPURequestAdapterOptions){
        .backendType = WGPUBackendType_Vulkan
    }, (WGPURequestAdapterCallbackInfo){
        .mode = WGPUCallbackMode_AllowSpontaneous,
        .callback = adapter_ready, .userdata1 = c
    });
    if (!c->adapter) goto failed;
    WGPUAdapterInfo info = {0};
    if (wgpuAdapterGetInfo(c->adapter, &info) == WGPUStatus_Success) {
        fprintf(stderr, "Vulkan: %.*s\n", (int)info.device.length, info.device.data);
        wgpuAdapterInfoFreeMembers(info);
    }
    wgpuAdapterRequestDevice(c->adapter, NULL, (WGPURequestDeviceCallbackInfo){
        .mode = WGPUCallbackMode_AllowSpontaneous,
        .callback = device_ready, .userdata1 = c
    });
    if (!c->device) goto failed;
    c->queue = wgpuDeviceGetQueue(c->device);
    WGPUShaderSourceWGSL source = {
        .chain.sType = WGPUSType_ShaderSourceWGSL, .code = {code, length}
    };
    WGPUShaderModule shader = wgpuDeviceCreateShaderModule(c->device,
        &(WGPUShaderModuleDescriptor){.nextInChain = &source.chain});
    WGPUColorTargetState color = {
        .format = WGPUTextureFormat_RGBA8Unorm, .writeMask = WGPUColorWriteMask_All
    };
    WGPUFragmentState fragment = {
        .module = shader, .entryPoint = {"fragment", 8},
        .targetCount = 1, .targets = &color
    };
    c->pipeline = wgpuDeviceCreateRenderPipeline(c->device,
        &(WGPURenderPipelineDescriptor){
            .vertex = {.module = shader, .entryPoint = {"vertex", 6}},
            .primitive.topology = WGPUPrimitiveTopology_TriangleStrip,
            .multisample = {.count = 1, .mask = UINT32_MAX},
            .fragment = &fragment
        });
    wgpuShaderModuleRelease(shader);
    if (c->pipeline) return (uintptr_t)c;
failed:
    gpu_close((uintptr_t)c);
    return 0;
}

void gpu_allocate(uintptr_t handle) {
    Context *c = (Context *)handle;
    WGPUTextureDescriptor desc = {
        .dimension = WGPUTextureDimension_2D, .size = {2, 2, 1},
        .format = WGPUTextureFormat_RGBA8Unorm, .mipLevelCount = 1,
        .sampleCount = 1, .usage = WGPUTextureUsage_TextureBinding | WGPUTextureUsage_CopyDst
    };
    c->source = wgpuDeviceCreateTexture(c->device, &desc);
    desc.size = (WGPUExtent3D){4, 4, 1};
    desc.usage = WGPUTextureUsage_RenderAttachment | WGPUTextureUsage_CopySrc;
    c->target = wgpuDeviceCreateTexture(c->device, &desc);
    c->staging = wgpuDeviceCreateBuffer(c->device, &(WGPUBufferDescriptor){
        .size = 1024, .usage = WGPUBufferUsage_MapRead | WGPUBufferUsage_CopyDst
    });
}

void gpu_upload(uintptr_t handle, const uint8_t *rgba) {
    Context *c = (Context *)handle;
    wgpuQueueWriteTexture(c->queue, &(WGPUTexelCopyTextureInfo){
        .texture = c->source, .aspect = WGPUTextureAspect_All
    }, rgba, 16, &(WGPUTexelCopyBufferLayout){.bytesPerRow = 8, .rowsPerImage = 2},
        &(WGPUExtent3D){2, 2, 1});
}

void gpu_submit(uintptr_t handle) {
    Context *c = (Context *)handle;
    WGPUTextureView src = wgpuTextureCreateView(c->source, NULL);
    WGPUTextureView dst = wgpuTextureCreateView(c->target, NULL);
    WGPUBindGroupLayout layout = wgpuRenderPipelineGetBindGroupLayout(c->pipeline, 0);
    WGPUBindGroup group = wgpuDeviceCreateBindGroup(c->device, &(WGPUBindGroupDescriptor){
        .layout = layout, .entryCount = 1,
        .entries = &(WGPUBindGroupEntry){.textureView = src}
    });
    WGPUCommandEncoder encoder = wgpuDeviceCreateCommandEncoder(c->device, NULL);
    WGPURenderPassColorAttachment attachment = {
        .view = dst, .depthSlice = WGPU_DEPTH_SLICE_UNDEFINED,
        .loadOp = WGPULoadOp_Clear, .storeOp = WGPUStoreOp_Store
    };
    WGPURenderPassEncoder pass = wgpuCommandEncoderBeginRenderPass(encoder,
        &(WGPURenderPassDescriptor){.colorAttachmentCount = 1, .colorAttachments = &attachment});
    wgpuRenderPassEncoderSetPipeline(pass, c->pipeline);
    wgpuRenderPassEncoderSetBindGroup(pass, 0, group, 0, NULL);
    wgpuRenderPassEncoderDraw(pass, 4, 1, 0, 0);
    wgpuRenderPassEncoderEnd(pass);
    wgpuRenderPassEncoderRelease(pass);
    wgpuCommandEncoderCopyTextureToBuffer(encoder,
        &(WGPUTexelCopyTextureInfo){.texture = c->target, .aspect = WGPUTextureAspect_All},
        &(WGPUTexelCopyBufferInfo){.buffer = c->staging,
            .layout = {.bytesPerRow = 256, .rowsPerImage = 4}}, &(WGPUExtent3D){4, 4, 1});
    WGPUCommandBuffer commands = wgpuCommandEncoderFinish(encoder, NULL);
    wgpuQueueSubmit(c->queue, 1, &commands);
    wgpuCommandBufferRelease(commands);
    wgpuCommandEncoderRelease(encoder);
    wgpuBindGroupRelease(group);
    wgpuBindGroupLayoutRelease(layout);
    wgpuTextureViewRelease(dst);
    wgpuTextureViewRelease(src);
}

uint32_t gpu_wait(uintptr_t handle) {
    Context *c = (Context *)handle;
    c->mapped = 0;
    wgpuBufferMapAsync(c->staging, WGPUMapMode_Read, 0, 1024,
        (WGPUBufferMapCallbackInfo){.mode = WGPUCallbackMode_AllowProcessEvents,
                                    .callback = mapped, .userdata1 = c});
    wgpuDevicePoll(c->device, 1, NULL);
    return c->mapped;
}

void gpu_read(uintptr_t handle, uint8_t *rgba) {
    Context *c = (Context *)handle;
    const uint8_t *bytes = wgpuBufferGetConstMappedRange(c->staging, 0, 1024);
    for (unsigned row = 0; row < 4; ++row)
        memcpy(rgba + row * 16, bytes + row * 256, 16);
}

void gpu_release(uintptr_t handle) {
    Context *c = (Context *)handle;
    if (c->mapped) wgpuBufferUnmap(c->staging);
    c->mapped = 0;
    wgpuBufferRelease(c->staging);
    wgpuTextureRelease(c->target);
    wgpuTextureRelease(c->source);
}
