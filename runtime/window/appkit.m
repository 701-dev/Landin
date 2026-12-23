#import "appkit.h"
#import <QuartzCore/QuartzCore.h>

static int32_t fixedPoint(CGFloat n) {
    return (int32_t)round(fmax(INT32_MIN, fmin(INT32_MAX, n * 256)));
}

@implementation LandinView {
    NSMutableData *_events;
    int _width, _height;
    NSTrackingArea *_tracking;
}

- (BOOL)isFlipped { return YES; }
- (BOOL)acceptsFirstResponder { return YES; }

- (void)enqueue:(const int32_t *)event {
    if (!_events) _events = [NSMutableData data];
    BOOL first = !_events.length;
    [_events appendBytes:event length:4 * sizeof(int32_t)];
    if (first && self.wake) self.wake();
}

- (void)requestRedraw {
    dispatch_async(dispatch_get_main_queue(), ^{
        [self enqueue:(int32_t[]){7,0,0,0}];
    });
}

- (void)step {
    void (^input)(const int32_t *) = self.input;
    const uint8_t *(^draw)(int, int) = self.draw;
    if (!input || !draw) return;
    NSData *events = _events;
    _events = nil;
    if (!events.length) return;
    const int32_t *words = events.bytes;
    for (NSUInteger i = 0; i < events.length / sizeof(int32_t); i += 4) {
        if (words[i] == 1) {
            _width = words[i+1];
            _height = words[i+2];
        }
        input(words+i);
    }
    if (_width <= 0 || _height <= 0) return;
    const uint8_t *pixels = draw(_width, _height);
    if (!pixels) return;
    NSData *image = [NSData dataWithBytes:pixels length:(size_t)_width * _height * 4];
    if (!image) return;
    CGDataProviderRef data = CGDataProviderCreateWithCFData((__bridge CFDataRef)image);
    if (!data) return;
    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    if (!space) { CGDataProviderRelease(data); return; }
    CGImageRef frame = CGImageCreate(_width, _height, 8, 32, (size_t)_width * 4,
        space, (CGBitmapInfo)kCGImageAlphaLast, data, NULL, false, kCGRenderingIntentDefault);
    if (frame) {
        self.layer.contents = (__bridge id)frame;
        CGImageRelease(frame);
    }
    CGColorSpaceRelease(space);
    CGDataProviderRelease(data);
}

- (void)measure {
    if (!self.window) return;
    CGFloat scale = self.window.backingScaleFactor;
    NSSize size = self.bounds.size;
    [self enqueue:(int32_t[]){1, (int32_t)lround(size.width * scale),
                              (int32_t)lround(size.height * scale), fixedPoint(scale)}];
}
- (void)setFrameSize:(NSSize)size { [super setFrameSize:size]; [self measure]; }
- (void)viewDidChangeBackingProperties { [super viewDidChangeBackingProperties]; [self measure]; }
- (void)focusChanged:(NSNotification *)note {
    [self enqueue:(int32_t[]){5, self.window.isKeyWindow, 0, 0}];
}
- (void)viewDidMoveToWindow {
    [super viewDidMoveToWindow];
    NSNotificationCenter *center = NSNotificationCenter.defaultCenter;
    [center removeObserver:self name:NSWindowDidBecomeKeyNotification object:nil];
    [center removeObserver:self name:NSWindowDidResignKeyNotification object:nil];
    if (!self.window) return;
    // A layer-hosting view owns its contents across AppKit display passes.
    if (!self.layer) self.layer = [CALayer layer];
    self.wantsLayer = YES;
    for (NSString *name in @[NSWindowDidBecomeKeyNotification, NSWindowDidResignKeyNotification])
        [center addObserver:self selector:@selector(focusChanged:) name:name object:self.window];
    [self measure];
    [self focusChanged:nil];
}

- (void)updateTrackingAreas {
    [super updateTrackingAreas];
    if (_tracking) [self removeTrackingArea:_tracking];
    _tracking = [[NSTrackingArea alloc] initWithRect:NSZeroRect
        options:NSTrackingMouseMoved|NSTrackingActiveInKeyWindow|NSTrackingInVisibleRect
        owner:self userInfo:nil];
    [self addTrackingArea:_tracking];
}
- (void)mouseMoved:(NSEvent *)e {
    NSPoint p = [self convertPoint:e.locationInWindow fromView:nil];
    BOOL pressed = e.type == NSEventTypeLeftMouseDown || e.type == NSEventTypeLeftMouseDragged;
    [self enqueue:(int32_t[]){2, fixedPoint(p.x), fixedPoint(p.y), pressed}];
}
- (void)mouseDown:(NSEvent *)e { [self.window makeFirstResponder:self]; [self mouseMoved:e]; }
- (void)mouseDragged:(NSEvent *)e { [self mouseMoved:e]; }
- (void)mouseUp:(NSEvent *)e { [self mouseMoved:e]; }
- (void)scrollWheel:(NSEvent *)e {
    CGFloat unit = e.hasPreciseScrollingDeltas ? 1 : 16;
    [self enqueue:(int32_t[]){6, fixedPoint(-unit * e.scrollingDeltaX),
                              fixedPoint(-unit * e.scrollingDeltaY), 0}];
}
- (void)keyDown:(NSEvent *)e {
    [self enqueue:(int32_t[]){3,e.keyCode,1,0}];
    [self interpretKeyEvents:@[e]];
}
- (void)keyUp:(NSEvent *)e { [self enqueue:(int32_t[]){3,e.keyCode,0,0}]; }
- (void)doCommandBySelector:(SEL)selector { /* Non-text keys were delivered by keyDown:. */ }
- (void)insertText:(id)value {
    NSString *s = [value isKindOfClass:NSAttributedString.class] ? [value string] : value;
    NSData *data = [s dataUsingEncoding:NSUTF32LittleEndianStringEncoding];
    const int32_t *chars = data.bytes;
    for (NSUInteger i = 0; i < data.length / 4; ++i)
        [self enqueue:(int32_t[]){4,chars[i],0,0}];
}
@end
