// Adopt a caller's canvas. The owner can attach any additional DOM listeners.
const fixed = x => Math.max(-2147483648, Math.min(2147483647, Math.round(x * 256)));

export function adopt(canvas, {input, draw, wake, automatic = true}) {
    const context = canvas.getContext("2d");
    if (!context) throw Error("Canvas 2D unavailable");
    const controller = new AbortController();
    const options = {signal: controller.signal};
    const channel = new MessageChannel();
    let pending = [], frame = 0, width = 0, height = 0, density = 0;
    function enqueue(...event) {
        pending.push(event);
        if (automatic) {
            if (!frame) frame = requestAnimationFrame(step);
        } else wake?.();
    }
    function step() {
        cancelAnimationFrame(frame);
        frame = 0;
        const batch = pending;
        pending = [];
        for (const [kind, a = 0, b = 0, c = 0] of batch) {
            if (kind === 1) [width, height] = [a, b];
            input(kind, a, b, c);
        }
        if (!width || !height || !batch.length) return;
        const pixels = draw(width, height);
        if (!pixels) return;
        if (canvas.width !== width) canvas.width = width;
        if (canvas.height !== height) canvas.height = height;
        context.putImageData(new ImageData(pixels, width, height), 0, 0);
    }
    function measure() {
        const {width: w, height: h} = canvas.getBoundingClientRect();
        density = devicePixelRatio;
        if (w && h) enqueue(1, Math.max(1, Math.round(w * density)),
                            Math.max(1, Math.round(h * density)), fixed(density));
    }
    function watchDensity() {
        measure();
        matchMedia(`(resolution: ${density}dppx)`).addEventListener(
            "change", watchDensity, {...options, once: true});
    }
    const observer = new ResizeObserver(measure);
    observer.observe(canvas);
    watchDensity();
    function on(name, fn) { canvas.addEventListener(name, fn, options); }
    for (const name of ["pointerdown", "pointermove", "pointerup", "pointercancel"]) {
        on(name, e => {
            if (name === "pointerdown") {
                canvas.focus();
                canvas.setPointerCapture(e.pointerId);
            }
            enqueue(2, fixed(e.offsetX), fixed(e.offsetY), e.buttons & 1);
        });
    }
    for (const name of ["keydown", "keyup"]) {
        on(name, e => {
            enqueue(3, e.keyCode, Number(name === "keydown"));
            if (name === "keydown" && !e.isComposing && !e.ctrlKey && !e.metaKey &&
                !e.altKey && [...e.key].length === 1) enqueue(4, e.key.codePointAt(0));
        });
    }
    on("compositionend", e => {
        for (const ch of e.data) enqueue(4, ch.codePointAt(0));
    });
    on("focus", () => enqueue(5, 1));
    on("blur", () => enqueue(5, 0));
    on("wheel", e => {
        const unit = [1, 16, canvas.clientHeight][e.deltaMode];
        enqueue(6, fixed(e.deltaX * unit), fixed(e.deltaY * unit));
        e.preventDefault();
    });
    const redraw = () => enqueue(7);
    channel.port1.onmessage = redraw;
    window.addEventListener("pageshow", redraw, options);
    return {
        canvas, step, enqueue, redraw, port: channel.port2,
        close() {
            controller.abort();
            observer.disconnect();
            channel.port1.close();
            channel.port2.close();
            cancelAnimationFrame(frame);
        }
    };
}
