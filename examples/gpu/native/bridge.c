// Blocking, one job per device. The trial uses native callbacks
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
    WGPUSurface surface;
    WGPUTextureFormat format;
    unsigned width, height, pitch, mapped;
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
    if (c->source) wgpuTextureRelease(c->source);
    if (c->pipeline) wgpuRenderPipelineRelease(c->pipeline);
    if (c->queue) wgpuQueueRelease(c->queue);
    if (c->surface) wgpuSurfaceRelease(c->surface);
    if (c->device) wgpuDeviceRelease(c->device);
    if (c->adapter) wgpuAdapterRelease(c->adapter);
    if (c->instance) wgpuInstanceRelease(c->instance);
    free(c);
}

static uintptr_t open_device(const char *path, WGPUBackendType backend,
                             const WGPUChainedStruct *window) {
    char code[4096];
    FILE *file = fopen(path, "rb");
    if (!file) return 0;
    size_t length = fread(code, 1, sizeof code, file);
    int ok = feof(file) && !ferror(file);
    fclose(file);
    if (!ok || !length) return 0;
    Context *c = calloc(1, sizeof *c);
    if (!c) return 0;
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
    if (c->pipeline) return (uintptr_t)c;
failed:
    gpu_close((uintptr_t)c);
    return 0;
}

uintptr_t gpu_open(void) {
    return open_device("quad.wgsl", WGPUBackendType_Vulkan, NULL);
}

static void allocate(Context *c, unsigned w, unsigned h) {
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
    desc.size = (WGPUExtent3D){w, h, 1};
    desc.format = c->format;
    desc.usage = WGPUTextureUsage_RenderAttachment | WGPUTextureUsage_CopySrc;
    c->target = wgpuDeviceCreateTexture(c->device, &desc);
    c->staging = wgpuDeviceCreateBuffer(c->device, &(WGPUBufferDescriptor){
        .size = c->pitch * c->height, .usage = WGPUBufferUsage_MapRead | WGPUBufferUsage_CopyDst
    });
}

void gpu_allocate(uintptr_t handle) {
    allocate((Context *)handle, 4, 4);
}

void gpu_upload(uintptr_t handle, const uint8_t *rgba) {
    Context *c = (Context *)handle;
    unsigned side = c->surface ? 4 : 2;
    wgpuQueueWriteTexture(c->queue, &(WGPUTexelCopyTextureInfo){
        .texture = c->source, .aspect = WGPUTextureAspect_All
    }, rgba, side * side * 4, &(WGPUTexelCopyBufferLayout){.bytesPerRow = side * 4, .rowsPerImage = side},
        &(WGPUExtent3D){side, side, 1});
}

static void draw(Context *c, WGPUCommandEncoder encoder, WGPUTexture target) {
    WGPUTextureView src = wgpuTextureCreateView(c->source, NULL);
    WGPUTextureView dst = wgpuTextureCreateView(target, NULL);
    WGPUBindGroupLayout layout = wgpuRenderPipelineGetBindGroupLayout(c->pipeline, 0);
    WGPUBindGroup group = wgpuDeviceCreateBindGroup(c->device, &(WGPUBindGroupDescriptor){
        .layout = layout, .entryCount = 1,
        .entries = &(WGPUBindGroupEntry){.textureView = src}
    });
    WGPURenderPassColorAttachment attachment = {
        .view = dst, .depthSlice = WGPU_DEPTH_SLICE_UNDEFINED,
        .loadOp = WGPULoadOp_Clear, .storeOp = WGPUStoreOp_Store
    };
    if (c->surface) attachment.clearValue = (WGPUColor){18./255, 26./255, 42./255, 1};
    WGPURenderPassEncoder pass = wgpuCommandEncoderBeginRenderPass(encoder,
        &(WGPURenderPassDescriptor){.colorAttachmentCount = 1, .colorAttachments = &attachment});
    wgpuRenderPassEncoderSetPipeline(pass, c->pipeline);
    wgpuRenderPassEncoderSetBindGroup(pass, 0, group, 0, NULL);
    if (c->surface)
        wgpuRenderPassEncoderSetScissorRect(pass, 0, 0,
            c->width < 20 ? c->width : 20, c->height < 26 ? c->height : 26);
    wgpuRenderPassEncoderDraw(pass, 4, 1, 0, 0);
    wgpuRenderPassEncoderEnd(pass);
    wgpuRenderPassEncoderRelease(pass);
    wgpuBindGroupRelease(group);
    wgpuBindGroupLayoutRelease(layout);
    wgpuTextureViewRelease(dst);
    wgpuTextureViewRelease(src);
}

static void submit(Context *c, WGPUTexture surface) {
    WGPUCommandEncoder encoder = wgpuDeviceCreateCommandEncoder(c->device, NULL);
    draw(c, encoder, c->target);
    if (surface) draw(c, encoder, surface);
    wgpuCommandEncoderCopyTextureToBuffer(encoder,
        &(WGPUTexelCopyTextureInfo){.texture = c->target, .aspect = WGPUTextureAspect_All},
        &(WGPUTexelCopyBufferInfo){.buffer = c->staging,
            .layout = {.bytesPerRow = c->pitch, .rowsPerImage = c->height}}, &(WGPUExtent3D){c->width, c->height, 1});
    WGPUCommandBuffer commands = wgpuCommandEncoderFinish(encoder, NULL);
    wgpuQueueSubmit(c->queue, 1, &commands);
    wgpuCommandBufferRelease(commands);
    wgpuCommandEncoderRelease(encoder);
}

void gpu_submit(uintptr_t handle) {
    submit((Context *)handle, NULL);
}

uint32_t gpu_wait(uintptr_t handle) {
    Context *c = (Context *)handle;
    c->mapped = 0;
    wgpuBufferMapAsync(c->staging, WGPUMapMode_Read, 0, c->pitch * c->height,
        (WGPUBufferMapCallbackInfo){.mode = WGPUCallbackMode_AllowProcessEvents,
                                    .callback = mapped, .userdata1 = c});
    wgpuDevicePoll(c->device, 1, NULL);
    return c->mapped;
}

void gpu_read(uintptr_t handle, uint8_t *rgba) {
    Context *c = (Context *)handle;
    const uint8_t *bytes = wgpuBufferGetConstMappedRange(c->staging, 0, c->pitch * c->height);
    for (unsigned row = 0; row < c->height; ++row)
        memcpy(rgba + row * c->width * 4, bytes + row * c->pitch, c->width * 4);
}

static void release_target(Context *c) {
    if (c->mapped) wgpuBufferUnmap(c->staging);
    c->mapped = 0;
    wgpuBufferRelease(c->staging);
    wgpuTextureRelease(c->target);
}

void gpu_release(uintptr_t handle) {
    Context *c = (Context *)handle;
    release_target(c);
    wgpuTextureRelease(c->source);
    c->source = NULL;
}

// The surface test retains the uploaded texture across resize and renders
// the same pass to a readable image even on display-only swap chains.
uintptr_t surface_open(WGPUBackendType backend, const WGPUChainedStruct *window) {
    return open_device("tile.wgsl", backend, window);
}

uint32_t paint(uintptr_t handle, uint32_t w, uint32_t h,
               const uint8_t *tile, const uint8_t *reference) {
    Context *c = (Context *)handle;
    if (!w || !h || w > 256 || h > 256) return 0;
    wgpuSurfaceConfigure(c->surface, &(WGPUSurfaceConfiguration){
        .device = c->device, .format = c->format, .width = w, .height = h,
        .usage = WGPUTextureUsage_RenderAttachment, .presentMode = WGPUPresentMode_Fifo
    });
    WGPUSurfaceTexture next = {0};
    wgpuSurfaceGetCurrentTexture(c->surface, &next);
    if (next.status != WGPUSurfaceGetCurrentTextureStatus_SuccessOptimal &&
        next.status != WGPUSurfaceGetCurrentTextureStatus_SuccessSuboptimal) {
        fprintf(stderr, "surface acquisition failed (%d)\n", next.status);
        if (next.texture) wgpuTextureRelease(next.texture);
        return 0;
    }
    allocate(c, w, h);
    gpu_upload(handle, tile);
    submit(c, next.texture);
    int ok = wgpuSurfacePresent(c->surface) == WGPUStatus_Success;
    wgpuTextureRelease(next.texture);
    if (gpu_wait(handle)) {
        uint8_t pixels[256 * 256 * 4];
        gpu_read(handle, pixels);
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
