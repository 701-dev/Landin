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
    if (!data) abort();
    size_t size = CFDataGetLength(data);
    if (fwrite(CFDataGetBytePtr(data), 1, size, stdout) != size) abort();
    CFRelease(data);
}

// Queue a complete click before stepping. No physical button is held.
static void probeInput(NSWindow *window) {
    LandinView *probe = [[LandinView alloc] initWithFrame:NSMakeRect(0,0,8,8)];
    __block int buttons = 0, draws = 0, empty = 0;
    probe.input = ^(const int32_t *e) {
        if (e[0] == 2) buttons = buttons * 10 + 1 + e[3];
        if (e[0] == 1 && !e[1]) ++empty;
    };
    probe.draw = ^const uint8_t *(int w, int h) {
        ++draws;
        return NULL;
    };
    [window.contentView addSubview:probe];
    for (NSNumber *kind in @[@(NSEventTypeLeftMouseDown), @(NSEventTypeLeftMouseDragged),
                             @(NSEventTypeLeftMouseUp)]) {
        NSEvent *event = [NSEvent mouseEventWithType:kind.unsignedIntegerValue
            location:NSMakePoint(2,2) modifierFlags:0 timestamp:0 windowNumber:window.windowNumber
            context:nil eventNumber:0 clickCount:1 pressure:0];
        if (event.type == NSEventTypeLeftMouseDown) [probe mouseDown:event];
        else if (event.type == NSEventTypeLeftMouseDragged) [probe mouseDragged:event];
        else [probe mouseUp:event];
    }
    [probe step];
    if (buttons != 221 || draws != 1) abort();
    [probe setFrameSize:NSMakeSize(0,8)];
    [probe step];
    [probe enqueue:(int32_t[]){7,0,0,0}];
    [probe step];
    if (!empty || draws != 1) abort();
    [probe setFrameSize:NSMakeSize(8,8)];
    [probe step];
    if (draws != 2) abort();
    [probe removeFromSuperview];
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
            if (!scene_dispatch(e) && !(e[0] == 1 && (!e[1] || !e[2])))
                fprintf(stderr, "Invalid event or surface exceeds scene storage\n");
        };
        view.draw = ^const uint8_t *(int w, int h) {
            return (const uint8_t *)scene_dispatch((int32_t[4]){0});
        };
        window.contentView = view;
        if (argc > 1) probeInput(window);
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
