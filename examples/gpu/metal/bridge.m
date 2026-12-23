#import <Metal/Metal.h>

// Status values follow metal.ldn. Check compatibility before retaining.
uint32_t metal_check(uintptr_t queue, uintptr_t buffer) {
    id<MTLCommandQueue> q = (__bridge id)(void *)queue;
    id<MTLBuffer> b = (__bridge id)(void *)buffer;
    if (q.device != b.device) return 1;
    return b.storageMode == MTLStorageModeShared ? 0 : 2;
}

void metal_hold(uintptr_t buffer) {
    CFRetain((CFTypeRef)buffer);
}

void metal_drop(uintptr_t buffer) {
    CFRelease((CFTypeRef)buffer);
}

uint32_t metal_blit(uintptr_t queue, uintptr_t buffer, size_t start, size_t count,
                    uint8_t value) {
    id<MTLCommandQueue> q = (__bridge id)(void *)queue;
    id<MTLBuffer> b = (__bridge id)(void *)buffer;
    if (!count || start % 4 || count % 4 || start > b.length || count > b.length - start) return 3;
    @autoreleasepool {
        // The slot keeps b alive through the wait. Do not let driver cleanup
        // extend its lifetime beyond the peer’s final release check.
        id<MTLCommandBuffer> commands = [q commandBufferWithUnretainedReferences];
        id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
        if (!blit) return 4;
        [blit fillBuffer:b range:NSMakeRange(start, count) value:value];
        [blit endEncoding];
        [commands commit];
        [commands waitUntilCompleted];
        return commands.status == MTLCommandBufferStatusCompleted ? 0 : 4;
    }
}
