#import <Metal/Metal.h>
#include <stdio.h>

uint32_t exchange(uintptr_t queue, uintptr_t buffer);

static uintptr_t handle(id object) {
    return (uintptr_t)(__bridge void *)object;
}

// A single-GPU machine can still exercise the device identity check.
@interface ForeignQueue : NSObject
@end
@implementation ForeignQueue
- (id)device { return self; }
@end

static id<MTLBuffer> shared;
static __weak id<MTLBuffer> original;
static unsigned inspections;

uint32_t relinquish(void) {
    shared = nil;
    return original != nil;
}

uint32_t inspect_buffer(uintptr_t buffer) {
    id<MTLBuffer> b = (__bridge id)(void *)buffer;
    if (!b || b != original) return 0;
    const uint8_t *bytes = b.contents;
    for (size_t i = 0; i < 64; ++i) {
        if (bytes[i] != (i >= 4 && i < 60 ? 165 : i)) return 0;
    }
    ++inspections;
    return 1;
}

int main(void) {
    @autoreleasepool {
        id<MTLDevice> device = MTLCreateSystemDefaultDevice();
        if (!device) {
            fputs("Metal built, no default device for execution\n", stderr);
            return 77;
        }
        __attribute__((objc_precise_lifetime)) id<MTLCommandQueue> queue = [device newCommandQueue];
        if (!queue) return 1;
        printf("Metal %s\n", device.name.UTF8String);
        @autoreleasepool {
            shared = [device newBufferWithLength:64 options:MTLResourceStorageModeShared];
            __attribute__((objc_precise_lifetime)) id<MTLBuffer> local = [device newBufferWithLength:64 options:MTLResourceStorageModePrivate];
            __attribute__((objc_precise_lifetime)) ForeignQueue *other = [ForeignQueue new];
            if (!shared || !local) return 2;
            original = shared;
            uint8_t *bytes = shared.contents;
            for (size_t i = 0; i < 64; ++i) bytes[i] = i;
            if (exchange(handle(other), handle(shared)) != 1 ||
                exchange(handle(queue), handle(local)) != 2 || inspections) return 3;
            if (exchange(handle(queue), handle(shared)) || inspections != 1) return 4;
        }
        if (shared || original) return 5;
        puts("64 bytes matched, buffer released, incompatible device and private storage refused");
    }
    return 0;
}
