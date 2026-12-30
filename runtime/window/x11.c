/* Xlib side of hosted/x11. One connection per run, owned by the UI thread. */
#define _POSIX_C_SOURCE 200809L
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <errno.h>
#include <poll.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { RESIZE = 1, POINTER, KEY, TEXT, FOCUS, SCROLL, REDRAW, BUTTON,
       MESSAGE, WAKE, CLOSE };

typedef struct {
    Display *display;
    Window window;
    Atom protocols, delete;
    int width, height;
    XEvent event;
    int32_t pending[4];
} Session;

uint64_t lw_now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

void lw_close(uintptr_t id) {
    Session *s = (Session *)id;
    XCloseDisplay(s->display);
    free(s);
}

uintptr_t lw_open(int32_t width, int32_t height, uintptr_t *handles) {
    Session *s = calloc(1, sizeof *s);
    if (!s) return 0;
    Display *d = s->display = XOpenDisplay(NULL);
    if (!d) {
        free(s);
        return 0;
    }
    int screen = DefaultScreen(d);
    Visual *v = DefaultVisual(d, screen);
    if (DefaultDepth(d, screen) != 24 || v->class != TrueColor ||
        v->red_mask != 0xff0000 || v->green_mask != 0xff00 || v->blue_mask != 255) {
        lw_close((uintptr_t)s);
        return 0;
    }
    s->width = width;
    s->height = height;
    s->window = XCreateSimpleWindow(d, DefaultRootWindow(d), 0, 0,
                                    width, height, 0, 0, 0);
    s->protocols = XInternAtom(d, "WM_PROTOCOLS", False);
    s->delete = XInternAtom(d, "WM_DELETE_WINDOW", False);
    if (!XSetWMProtocols(d, s->window, &s->delete, 1)) {
        lw_close((uintptr_t)s);
        return 0;
    }
    XSelectInput(d, s->window, StructureNotifyMask | ExposureMask |
                 KeyPressMask | KeyReleaseMask | FocusChangeMask |
                 PointerMotionMask | ButtonPressMask | ButtonReleaseMask);
    XMapWindow(d, s->window);
    XFlush(d);
    handles[0] = (uintptr_t)d;
    handles[1] = s->window;
    return (uintptr_t)s;
}

static int modifiers(unsigned state) {
    return (!!(state & ShiftMask)) | (!!(state & ControlMask) << 1) |
           (!!(state & Mod1Mask) << 2) | (!!(state & Mod4Mask) << 3);
}

/* Zero asks the caller to check the clock again. Only the first event
   translated from a packet carries the borrowed XEvent. */
int32_t lw_next(uintptr_t id, int32_t delay, int32_t *out, uintptr_t *raw) {
    Session *s = (Session *)id;
    Display *d = s->display;
    *raw = 0;
    if (s->pending[0]) {
        memcpy(out, s->pending, sizeof s->pending);
        memset(s->pending, 0, sizeof s->pending);
        return 1;
    }
    if (!XPending(d)) {
        struct pollfd fd = {ConnectionNumber(d), POLLIN, 0};
        int n = poll(&fd, 1, delay);
        if (n < 0) return errno == EINTR ? 0 : -1;
        if (fd.revents & (POLLERR | POLLHUP | POLLNVAL)) return -1;
        if (!n || !XPending(d)) return 0;
    }
    XEvent *e = &s->event;
    XNextEvent(d, e);
    *raw = (uintptr_t)e;
    memset(out, 0, 4 * sizeof *out);
    out[0] = MESSAGE;
    if (e->xany.window != s->window) return 1;
    switch (e->type) {
    case ClientMessage:
        if (e->xclient.message_type == s->protocols && e->xclient.format == 32 &&
            (Atom)e->xclient.data.l[0] == s->delete) out[0] = CLOSE;
        break;
    case ConfigureNotify:
        out[0] = RESIZE;
        out[1] = s->width = e->xconfigure.width;
        out[2] = s->height = e->xconfigure.height;
        out[3] = 256;
        break;
    case Expose:
        out[0] = REDRAW;
        break;
    case FocusIn: case FocusOut:
        out[0] = FOCUS;
        out[1] = e->type == FocusIn;
        break;
    case KeyPress: case KeyRelease:
        out[0] = KEY;
        out[1] = e->xkey.keycode;
        out[2] = e->type == KeyPress;
        out[3] = modifiers(e->xkey.state);
        break;
    case MotionNotify:
        out[0] = POINTER;
        out[1] = e->xmotion.x * 256;
        out[2] = e->xmotion.y * 256;
        out[3] = !!(e->xmotion.state & Button1Mask);
        break;
    case ButtonPress: case ButtonRelease: {
        unsigned b = e->xbutton.button;
        int down = e->type == ButtonPress;
        if (b >= 4 && b <= 7) {
            if (down) {
                out[0] = SCROLL;
                out[b < 6 ? 2 : 1] = b % 2 ? 256 : -256;
            }
            break;
        }
        out[0] = POINTER;
        out[1] = e->xbutton.x * 256;
        out[2] = e->xbutton.y * 256;
        out[3] = b == 1 ? down : !!(e->xbutton.state & Button1Mask);
        s->pending[0] = BUTTON;
        s->pending[1] = b;
        s->pending[2] = down;
        s->pending[3] = modifiers(e->xbutton.state);
        break;
    }
    }
    return 1;
}

int32_t lw_present(uintptr_t id, const uint8_t *rgba) {
    Session *s = (Session *)id;
    Display *d = s->display;
    int screen = DefaultScreen(d);
    if (s->width > 32767 || s->height > 32767) return 0;
    XImage *image = XCreateImage(d, DefaultVisual(d, screen), 24, ZPixmap,
                                 0, NULL, s->width, s->height, 32, 0);
    if (!image) return 0;
    image->data = calloc(s->height, image->bytes_per_line);
    if (!image->data) {
        XDestroyImage(image);
        return 0;
    }
    for (int y = 0; y < s->height; ++y)
        for (int x = 0; x < s->width; ++x, rgba += 4)
            XPutPixel(image, x, y, (rgba[0] << 16) | (rgba[1] << 8) | rgba[2]);
    XPutImage(d, s->window, DefaultGC(d, screen), image, 0, 0, 0, 0,
              s->width, s->height);
    XDestroyImage(image);
    XFlush(d);
    return 1;
}
