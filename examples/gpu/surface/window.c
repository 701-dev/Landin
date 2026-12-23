// Fixed backing pixels. Only this file knows which window system owns them.
#include <wgpu.h>
#include <stdio.h>
#include <string.h>
#ifdef __APPLE__
#import <AppKit/AppKit.h>
#import <QuartzCore/CAMetalLayer.h>
#elif defined(_WIN32)
#include <windows.h>
#else
#include <X11/Xlib.h>
#endif

uintptr_t surface_open(WGPUBackendType, const WGPUChainedStruct *);
uint32_t frame(uintptr_t, uint32_t, uint32_t, uint32_t);
void gpu_close(uintptr_t);

int main(int argc, char **argv) {
#ifdef __APPLE__
    WGPUBackendType backend = WGPUBackendType_Metal;
#elif defined(_WIN32)
    WGPUBackendType backend = WGPUBackendType_D3D12;
#else
    WGPUBackendType backend = WGPUBackendType_Vulkan;
#endif
    if (argc == 2 && !strcmp(argv[1], "vulkan")) backend = WGPUBackendType_Vulkan;
    else if (argc == 2 && !strcmp(argv[1], "gles")) backend = WGPUBackendType_OpenGLES;
    else if (argc != 1) {
        fprintf(stderr, "usage: tile [vulkan|gles]\n");
        return 2;
    }

    unsigned w = 160, h = 96;
#ifdef __APPLE__
    @autoreleasepool {
    [NSApplication sharedApplication];
    NSWindow *window = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, w, h)
        styleMask:NSWindowStyleMaskBorderless backing:NSBackingStoreBuffered defer:NO];
    window.releasedWhenClosed = NO;
    CAMetalLayer *layer = [CAMetalLayer layer];
    window.contentView.layer = layer;
    window.contentView.wantsLayer = YES;
    [window orderBack:nil];
    WGPUSurfaceSourceMetalLayer source = {
        .chain.sType = WGPUSType_SurfaceSourceMetalLayer, .layer = (__bridge void *)layer
    };
#elif defined(_WIN32)
    // DXGI cannot create this swap chain on a service window station.
    USEROBJECTFLAGS flags;
    if (!GetUserObjectInformationA(GetProcessWindowStation(), UOI_FLAGS,
                                   &flags, sizeof flags, NULL) ||
        !(flags.dwFlags & WSF_VISIBLE)) {
        fprintf(stderr, "Run the surface test on an interactive Windows desktop.\n");
        return 2;
    }
    HINSTANCE instance = GetModuleHandle(NULL);
    HWND window = CreateWindowA("STATIC", "Tile", WS_POPUP | WS_VISIBLE,
        0, 0, w, h, NULL, NULL, instance, NULL);
    if (!window) return 2;
    WGPUSurfaceSourceWindowsHWND source = {
        .chain.sType = WGPUSType_SurfaceSourceWindowsHWND, .hwnd = window, .hinstance = instance
    };
#else
    Display *display = XOpenDisplay(NULL);
    if (!display) {
        fprintf(stderr, "Set DISPLAY or use xvfb-run\n");
        return 2;
    }
    Window window = XCreateSimpleWindow(display, DefaultRootWindow(display), 0, 0, w, h, 0, 0, 0);
    XMapWindow(display, window);
    XSync(display, False);
    WGPUSurfaceSourceXlibWindow source = {
        .chain.sType = WGPUSType_SurfaceSourceXlibWindow, .display = display, .window = window
    };
#endif
    uintptr_t device = surface_open(backend, &source.chain);
    int status = 1;
    if (!device) {
        fprintf(stderr, "No compatible provider. Check tile.wgsl, driver and surface support.\n");
        status = 3;
    } else {
        if (frame(device, w, h, 0)) {
            w = 209;
            h = 128;
#ifdef __APPLE__
            [window setContentSize:NSMakeSize(w, h)];
#elif defined(_WIN32)
            if (!MoveWindow(window, 0, 0, w, h, TRUE)) w = 0;
#else
            XResizeWindow(display, window, w, h);
            XSync(display, False);
#endif
            if (frame(device, w, h, 1)) status = 0;
        }
        gpu_close(device);
    }
#ifdef __APPLE__
    [window close];
    return status;
    }
#elif defined(_WIN32)
    DestroyWindow(window);
    return status;
#else
    XDestroyWindow(display, window);
    XCloseDisplay(display);
    return status;
#endif
}
