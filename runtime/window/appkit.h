#import <AppKit/AppKit.h>

// Install as the content view of a caller-owned window. Only requestRedraw
// may be called off the main thread. The draw buffer is copied during step.
@interface LandinView : NSView
@property(copy) void (^input)(const int32_t *);
@property(copy) const uint8_t *(^draw)(int width, int height);
@property(copy) void (^wake)(void);
- (void)enqueue:(const int32_t *)event;
- (void)requestRedraw;
- (void)step;
@end
