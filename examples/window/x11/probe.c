#include <stdint.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>

int32_t read_pixel(uintptr_t display, uintptr_t handle) {
    Display *d = (Display *)display;
    XImage *image = XGetImage(d, handle, 0, 0, 1, 1, AllPlanes, ZPixmap);
    if (!image) return 0;
    unsigned long pixel = XGetPixel(image, 0, 0);
    XDestroyImage(image);
    return pixel;
}

int32_t probe(uintptr_t display, uintptr_t handle) {
    Display *d = (Display *)display;
    if (read_pixel(display, handle) != 0x112233) return 0;

    XEvent key = {.xkey = {.type = KeyPress, .window = handle, .keycode = 38,
        .state = ShiftMask | ControlMask | Mod1Mask | Mod4Mask}};
    XEvent button = {.xbutton = {.type = ButtonPress, .window = handle,
        .button = Button3, .x = -1, .y = 2, .state = Mod1Mask}};
    XEvent other = {.xclient = {.type = ClientMessage, .window = handle,
        .format = 32, .message_type = XInternAtom(d, "LANDIN_TEST", False),
        .data.l = {12345}}};
    XEvent wheel = {.xbutton = {.type = ButtonPress, .window = handle, .button = 4}};
    XEvent focus = {.xfocus = {.type = FocusIn, .window = handle}};
    XEvent close = {.xclient = {.type = ClientMessage, .window = handle,
        .format = 32, .message_type = XInternAtom(d, "WM_PROTOCOLS", False),
        .data.l = {(long)XInternAtom(d, "WM_DELETE_WINDOW", False)}}};
    XResizeWindow(d, handle, 16, 12);
    return XSendEvent(d, handle, False, KeyPressMask, &key) &&
           XSendEvent(d, handle, False, ButtonPressMask, &wheel) &&
           XSendEvent(d, handle, False, FocusChangeMask, &focus) &&
           XSendEvent(d, handle, False, NoEventMask, &close) &&
           XSendEvent(d, handle, False, ButtonPressMask, &button) &&
           XSendEvent(d, handle, False, NoEventMask, &other);
}

int32_t custom(uintptr_t raw) {
    XEvent *event = (XEvent *)raw;
    return event->type == ClientMessage && event->xclient.data.l[0] == 12345;
}
