#import "appkit.h"
#import <QuartzCore/QuartzCore.h>

extern uintptr_t scene_dispatch(const int32_t *);

@interface DemoWindow : NSWindow
@property BOOL observed;
@end
@implementation DemoWindow
- (void)sendEvent:(NSEvent *)event {
    if (event.type == NSEventTypeApplicationDefined) self.observed = YES;
    else [super sendEvent:event];
}
@end

static BOOL nextFrame(LandinView *view) {
    int32_t e[4];
    while (scanf("%d%d%d%d", e, e+1, e+2, e+3) == 4) {
        if (!e[0]) return YES;
        [view enqueue:e];
    }
    return NO;
}

static void capture(LandinView *view) {
    CGImageRef frame = (__bridge CGImageRef)view.layer.contents;
    if (!frame) abort();
    CFDataRef data = CGDataProviderCopyData(CGImageGetDataProvider(frame));
    fwrite(CFDataGetBytePtr(data), 1, CFDataGetLength(data), stdout);
    CFRelease(data);
}

int main(int argc, char **argv) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        DemoWindow *window = [[DemoWindow alloc] initWithContentRect:NSMakeRect(80,80,480,320)
            styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskResizable|NSWindowStyleMaskClosable
            backing:NSBackingStoreBuffered defer:NO];
        window.releasedWhenClosed = NO;
        LandinView *view = [[LandinView alloc] initWithFrame:window.contentView.bounds];
        view.input = ^(const int32_t *e) {
            if (!scene_dispatch(e)) fprintf(stderr, "Surface exceeds scene storage\n");
        };
        view.draw = ^const uint8_t *(int w, int h) {
            return (const uint8_t *)scene_dispatch((int32_t[4]){0});
        };
        window.contentView = view;
        [window makeFirstResponder:view];
        DemoWindow *native = (DemoWindow *)view.window;
        [native sendEvent:[NSEvent otherEventWithType:NSEventTypeApplicationDefined
            location:NSZeroPoint modifierFlags:0 timestamp:0 windowNumber:native.windowNumber
            context:nil subtype:0 data1:0 data2:0]];
        if (native != window || !native.observed) return 1;
        if (argc == 1) {
            view.wake = ^{
                [NSApp postEvent:[NSEvent otherEventWithType:NSEventTypeApplicationDefined
                    location:NSZeroPoint modifierFlags:0 timestamp:0 windowNumber:0
                    context:nil subtype:0 data1:0 data2:0] atStart:NO];
            };
            [window makeKeyAndOrderFront:nil];
            while (window.visible) @autoreleasepool {
                [view step];
                NSEvent *event = [NSApp nextEventMatchingMask:NSEventMaskAny
                    untilDate:NSDate.distantFuture inMode:NSDefaultRunLoopMode dequeue:YES];
                if (event) [NSApp sendEvent:event];
                [NSApp updateWindows];
            }
        } else if (!strcmp(argv[1], "caller")) {
            while (nextFrame(view)) {
                [view step];
                capture(view);
            }
        } else {
            [view step];
            __weak LandinView *weakView = view;
            // The first step must be woken from another thread.
            __block BOOL waiting = YES;
            view.wake = ^{
                dispatch_async(dispatch_get_main_queue(), ^{
                    LandinView *v = weakView;
                    [v step];
                    if (waiting) waiting = NO;
                    else capture(v);
                    if (!nextFrame(v)) exit(0);
                });
            };
            dispatch_async(dispatch_get_global_queue(QOS_CLASS_DEFAULT, 0), ^{
                [view requestRedraw];
            });

            [NSApp run];
        }
    }
    return 0;
}
