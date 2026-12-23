// Blocking, one job per device. The trial uses native callbacks
// (adapter and device requests complete inline in the pinned implementation).
#include <wgpu.h>
#include <stdio.h>
#include <stdatomic.h>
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
    WGPUSurface surface;
    WGPUTextureFormat format;
    unsigned width, height, pitch, mapped, configured;
    atomic_int failed;
} Context;

// A native device error may accompany a non-null error object.
static void device_error(WGPUDevice const *device, WGPUErrorType type,
                         WGPUStringView msg, void *data, void *unused) {
    atomic_store(&((Context *)data)->failed, 1);
    fprintf(stderr, "GPU error %d: %.*s\n", type, (int)msg.length, msg.data);
}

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
    if (c->source) wgpuTextureRelease(c->source);
    if (c->pipeline) wgpuRenderPipelineRelease(c->pipeline);
    if (c->queue) wgpuQueueRelease(c->queue);
    if (c->configured) wgpuSurfaceUnconfigure(c->surface);
    if (c->surface) wgpuSurfaceRelease(c->surface);
    if (c->device) wgpuDeviceRelease(c->device);
    if (c->adapter) wgpuAdapterRelease(c->adapter);
    if (c->instance) wgpuInstanceRelease(c->instance);
    free(c);
}

static uintptr_t open_device(const char *path, WGPUBackendType backend,
                             const WGPUChainedStruct *window, WGPUShaderModule *compute) {
    char code[4096];
    FILE *file = fopen(path, "rb");
    if (!file) return 0;
    size_t length = fread(code, 1, sizeof code, file);
    int ok = feof(file) && !ferror(file);
    fclose(file);
    if (!ok || !length) return 0;
    Context *c = calloc(1, sizeof *c);
    if (!c) return 0;
    atomic_init(&c->failed, 0);
    WGPUInstanceExtras extras = {
        .chain.sType = (WGPUSType)WGPUSType_InstanceExtras,
        .backends = backend == WGPUBackendType_Vulkan ? WGPUInstanceBackend_Vulkan :
                    backend == WGPUBackendType_Metal ? WGPUInstanceBackend_Metal :
                    backend == WGPUBackendType_D3D12 ? WGPUInstanceBackend_DX12 :
                    WGPUInstanceBackend_GL
    };
    c->instance = wgpuCreateInstance(&(WGPUInstanceDescriptor){.nextInChain = &extras.chain});
    if (!c->instance) goto failed;
    // With no installed backend the native surface constructor aborts.
    if (!wgpuInstanceEnumerateAdapters(c->instance, NULL, NULL)) goto failed;
    if (window) {
        c->surface = wgpuInstanceCreateSurface(c->instance,
            &(WGPUSurfaceDescriptor){.nextInChain = window});
        if (!c->surface) goto failed;
    }
    wgpuInstanceRequestAdapter(c->instance, &(WGPURequestAdapterOptions){
        .backendType = backend, .compatibleSurface = c->surface
    }, (WGPURequestAdapterCallbackInfo){
        .mode = WGPUCallbackMode_AllowSpontaneous,
        .callback = adapter_ready, .userdata1 = c
    });
    if (!c->adapter) goto failed;
    WGPUAdapterInfo info = {0};
    if (wgpuAdapterGetInfo(c->adapter, &info) != WGPUStatus_Success) goto failed;
    const char *api = info.backendType == WGPUBackendType_Vulkan ? "Vulkan" :
                      info.backendType == WGPUBackendType_Metal ? "Metal" :
                      info.backendType == WGPUBackendType_D3D12 ? "Direct3D 12" :
                      info.backendType == WGPUBackendType_OpenGLES ? "OpenGL ES" : "OpenGL";
    fprintf(stderr, "%s: %.*s (%s), WGSL %s\n", api, (int)info.device.length,
            info.device.data, info.adapterType == WGPUAdapterType_CPU ? "software" :
            info.adapterType == WGPUAdapterType_Unknown ? "unknown" : "GPU", path);
    WGPUBackendType actual = info.backendType;
    wgpuAdapterInfoFreeMembers(info);
    if (actual != backend && !(backend == WGPUBackendType_OpenGLES &&
                               actual == WGPUBackendType_OpenGL)) goto failed;
    c->format = WGPUTextureFormat_RGBA8Unorm;
    if (window) {
        WGPUSurfaceCapabilities caps = {0};
        if (wgpuSurfaceGetCapabilities(c->surface, c->adapter, &caps) != WGPUStatus_Success)
            goto failed;
        c->format = WGPUTextureFormat_Undefined;
        for (size_t i = 0; i < caps.formatCount; i++) {
            if (caps.formats[i] == WGPUTextureFormat_RGBA8Unorm ||
                caps.formats[i] == WGPUTextureFormat_BGRA8Unorm) {
                c->format = caps.formats[i];
                break;
            }
        }
        wgpuSurfaceCapabilitiesFreeMembers(caps);
        if (!c->format) goto failed;
    }
    WGPUDeviceDescriptor descriptor = {
        .uncapturedErrorCallbackInfo = {.callback = device_error, .userdata1 = c}
    };
    wgpuAdapterRequestDevice(c->adapter, &descriptor, (WGPURequestDeviceCallbackInfo){
        .mode = WGPUCallbackMode_AllowSpontaneous,
        .callback = device_ready, .userdata1 = c
    });
    if (!c->device) goto failed;
    c->queue = wgpuDeviceGetQueue(c->device);
    if (!c->queue || c->failed) goto failed;
    WGPUShaderSourceWGSL source = {
        .chain.sType = WGPUSType_ShaderSourceWGSL, .code = {code, length}
    };
    WGPUShaderModule shader = wgpuDeviceCreateShaderModule(c->device,
        &(WGPUShaderModuleDescriptor){.nextInChain = &source.chain});
    if (!shader) goto failed;
    if (c->failed) {
        wgpuShaderModuleRelease(shader);
        goto failed;
    }
    if (compute) {
        *compute = shader;
        return (uintptr_t)c;
    }
    WGPUBlendState over = {
        .color = {WGPUBlendOperation_Add, WGPUBlendFactor_SrcAlpha, WGPUBlendFactor_OneMinusSrcAlpha},
        .alpha = {WGPUBlendOperation_Add, WGPUBlendFactor_One, WGPUBlendFactor_OneMinusSrcAlpha}
    };
    WGPUColorTargetState color = {
        .format = c->format, .blend = window ? &over : NULL, .writeMask = WGPUColorWriteMask_All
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
    if (c->pipeline && !c->failed) return (uintptr_t)c;
failed:
    gpu_close((uintptr_t)c);
    return 0;
}

uintptr_t gpu_open(void) {
    return open_device("quad.wgsl", WGPUBackendType_Vulkan, NULL, NULL);
}

static void release_target(Context *c) {
    if (c->mapped) wgpuBufferUnmap(c->staging);
    c->mapped = 0;
    if (c->staging) wgpuBufferRelease(c->staging);
    if (c->target) wgpuTextureRelease(c->target);
    c->staging = NULL;
    c->target = NULL;
}

void gpu_release(uintptr_t handle) {
    Context *c = (Context *)handle;
    release_target(c);
    if (c->source) wgpuTextureRelease(c->source);
    c->source = NULL;
}

static int allocate(Context *c, unsigned w, unsigned h) {
    c->width = w;
    c->height = h;
    c->pitch = (w * 4 + 255) & ~255u;
    WGPUTextureDescriptor desc = {
        .dimension = WGPUTextureDimension_2D, .size = {2, 2, 1},
        .format = WGPUTextureFormat_RGBA8Unorm, .mipLevelCount = 1,
        .sampleCount = 1, .usage = WGPUTextureUsage_TextureBinding | WGPUTextureUsage_CopyDst
    };
    if (c->surface) desc.size = (WGPUExtent3D){4, 4, 1};
    if (!c->source) c->source = wgpuDeviceCreateTexture(c->device, &desc);
    if (!c->source || c->failed) goto failed;
    desc.size = (WGPUExtent3D){w, h, 1};
    desc.format = c->format;
    desc.usage = WGPUTextureUsage_RenderAttachment | WGPUTextureUsage_CopySrc;
    c->target = wgpuDeviceCreateTexture(c->device, &desc);
    if (!c->target || c->failed) goto failed;
    c->staging = wgpuDeviceCreateBuffer(c->device, &(WGPUBufferDescriptor){
        .size = c->pitch * c->height, .usage = WGPUBufferUsage_MapRead | WGPUBufferUsage_CopyDst
    });
    if (c->staging && !c->failed) return 1;
failed:
    gpu_release((uintptr_t)c);
    return 0;
}

uint32_t gpu_allocate(uintptr_t handle) {
    return allocate((Context *)handle, 4, 4);
}

uint32_t gpu_upload(uintptr_t handle, const uint8_t *rgba) {
    Context *c = (Context *)handle;
    unsigned side = c->surface ? 4 : 2;
    wgpuQueueWriteTexture(c->queue, &(WGPUTexelCopyTextureInfo){
        .texture = c->source, .aspect = WGPUTextureAspect_All
    }, rgba, side * side * 4, &(WGPUTexelCopyBufferLayout){.bytesPerRow = side * 4, .rowsPerImage = side},
        &(WGPUExtent3D){side, side, 1});
    return !c->failed;
}

static int draw(Context *c, WGPUCommandEncoder encoder, WGPUTexture target) {
    int ok = 0;
    WGPUTextureView dst = NULL;
    WGPUBindGroupLayout layout = NULL;
    WGPUBindGroup group = NULL;
    WGPUTextureView src = wgpuTextureCreateView(c->source, NULL);
    if (!src || c->failed) goto done;
    dst = wgpuTextureCreateView(target, NULL);
    if (!dst || c->failed) goto done;
    layout = wgpuRenderPipelineGetBindGroupLayout(c->pipeline, 0);
    if (!layout || c->failed) goto done;
    group = wgpuDeviceCreateBindGroup(c->device, &(WGPUBindGroupDescriptor){
        .layout = layout, .entryCount = 1,
        .entries = &(WGPUBindGroupEntry){.textureView = src}
    });
    if (!group || c->failed) goto done;
    WGPURenderPassColorAttachment attachment = {
        .view = dst, .depthSlice = WGPU_DEPTH_SLICE_UNDEFINED,
        .loadOp = WGPULoadOp_Clear, .storeOp = WGPUStoreOp_Store
    };
    if (c->surface) attachment.clearValue = (WGPUColor){18./255, 26./255, 42./255, 1};
    WGPURenderPassEncoder pass = wgpuCommandEncoderBeginRenderPass(encoder,
        &(WGPURenderPassDescriptor){.colorAttachmentCount = 1, .colorAttachments = &attachment});
    if (!pass) goto done;
    if (c->failed) {
        wgpuRenderPassEncoderRelease(pass);
        goto done;
    }
    wgpuRenderPassEncoderSetPipeline(pass, c->pipeline);
    wgpuRenderPassEncoderSetBindGroup(pass, 0, group, 0, NULL);
    if (c->surface)
        wgpuRenderPassEncoderSetScissorRect(pass, 0, 0,
            c->width < 20 ? c->width : 20, c->height < 26 ? c->height : 26);
    wgpuRenderPassEncoderDraw(pass, 4, 1, 0, 0);
    wgpuRenderPassEncoderEnd(pass);
    wgpuRenderPassEncoderRelease(pass);
    ok = !c->failed;
done:
    if (group) wgpuBindGroupRelease(group);
    if (layout) wgpuBindGroupLayoutRelease(layout);
    if (dst) wgpuTextureViewRelease(dst);
    if (src) wgpuTextureViewRelease(src);
    return ok;
}

static int submit(Context *c, WGPUTexture surface) {
    int ok = 0;
    WGPUCommandEncoder encoder = wgpuDeviceCreateCommandEncoder(c->device, NULL);
    if (!encoder) return 0;
    if (c->failed || !draw(c, encoder, c->target)) goto done;
    if (surface && !draw(c, encoder, surface)) goto done;
    wgpuCommandEncoderCopyTextureToBuffer(encoder,
        &(WGPUTexelCopyTextureInfo){.texture = c->target, .aspect = WGPUTextureAspect_All},
        &(WGPUTexelCopyBufferInfo){.buffer = c->staging,
            .layout = {.bytesPerRow = c->pitch, .rowsPerImage = c->height}}, &(WGPUExtent3D){c->width, c->height, 1});
    if (c->failed) goto done;
    WGPUCommandBuffer commands = wgpuCommandEncoderFinish(encoder, NULL);
    if (!commands) goto done;
    if (!c->failed) {
        wgpuQueueSubmit(c->queue, 1, &commands);
        ok = !c->failed;
    }
    wgpuCommandBufferRelease(commands);
done:
    wgpuCommandEncoderRelease(encoder);
    return ok;
}

uint32_t gpu_submit(uintptr_t handle) {
    return submit((Context *)handle, NULL);
}

uint32_t gpu_wait(uintptr_t handle) {
    Context *c = (Context *)handle;
    c->mapped = 0;
    wgpuBufferMapAsync(c->staging, WGPUMapMode_Read, 0, c->pitch * c->height,
        (WGPUBufferMapCallbackInfo){.mode = WGPUCallbackMode_AllowProcessEvents,
                                    .callback = mapped, .userdata1 = c});
    wgpuDevicePoll(c->device, 1, NULL);
    return c->mapped && !c->failed;
}

uint32_t gpu_read(uintptr_t handle, uint8_t *rgba) {
    Context *c = (Context *)handle;
    if (!c->mapped) return 0;
    const uint8_t *bytes = wgpuBufferGetConstMappedRange(c->staging, 0, c->pitch * c->height);
    if (!bytes || c->failed) {
        wgpuBufferUnmap(c->staging);
        c->mapped = 0;
        return 0;
    }
    for (unsigned row = 0; row < c->height; ++row)
        memcpy(rgba + row * c->width * 4, bytes + row * c->pitch, c->width * 4);
    return 1;
}

// The surface test retains the uploaded texture across resize and renders
// the same pass to a readable image even on display-only swap chains.
uintptr_t surface_open(WGPUBackendType backend, const WGPUChainedStruct *window) {
    return open_device("tile.wgsl", backend, window, NULL);
}

uint32_t paint(uintptr_t handle, uint32_t w, uint32_t h,
               const uint8_t *tile, const uint8_t *reference) {
    Context *c = (Context *)handle;
    if (!w || !h || w > 256 || h > 256) return 0;
    wgpuSurfaceConfigure(c->surface, &(WGPUSurfaceConfiguration){
        .device = c->device, .format = c->format, .width = w, .height = h,
        .usage = WGPUTextureUsage_RenderAttachment, .presentMode = WGPUPresentMode_Fifo
    });
    if (c->failed) return 0;
    c->configured = 1;
    WGPUSurfaceTexture next = {0};
    wgpuSurfaceGetCurrentTexture(c->surface, &next);
    if (!next.texture || c->failed || (next.status != WGPUSurfaceGetCurrentTextureStatus_SuccessOptimal &&
        next.status != WGPUSurfaceGetCurrentTextureStatus_SuccessSuboptimal)) {
        fprintf(stderr, "surface acquisition failed (%d)\n", next.status);
        if (next.texture) wgpuTextureRelease(next.texture);
        return 0;
    }
    if (!allocate(c, w, h) || !gpu_upload(handle, tile) || !submit(c, next.texture)) {
        wgpuTextureRelease(next.texture);
        release_target(c);
        return 0;
    }
    int ok = wgpuSurfacePresent(c->surface) == WGPUStatus_Success;
    wgpuTextureRelease(next.texture);
    uint8_t pixels[256 * 256 * 4];
    if (gpu_wait(handle) && gpu_read(handle, pixels)) {
        int worst = 0;
        for (unsigned i = 0; i < w * h * 4; i++) {
            unsigned j = c->format == WGPUTextureFormat_BGRA8Unorm && !(i & 1) ? i ^ 2 : i;
            int delta = abs(pixels[j] - reference[i]);
            if (delta > worst) worst = delta;
            if (delta > 1 || ((i & 3) == 3 && delta)) ok = 0;
        }
        fprintf(stderr, "%ux%u max error %d, %s\n", w, h, worst, ok ? "pass" : "FAIL");
    } else ok = 0;
    release_target(c);
    return ok;
}

// The caller owns the module and borrows the device and queue until close.
uintptr_t compute_open(const char *path, WGPUBackendType backend, WGPUDevice *device,
                       WGPUQueue *queue, WGPUShaderModule *shader) {
    Context *c = (Context *)open_device(path, backend, NULL, shader);
    if (!c) return 0;
    *device = c->device;
    *queue = c->queue;
    return (uintptr_t)c;
}

int compute_wait(uintptr_t handle) {
    Context *c = (Context *)handle;
    wgpuDevicePoll(c->device, 1, NULL);
    return !c->failed;
}
