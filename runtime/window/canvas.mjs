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
        if (width <= 0 || height <= 0 || !batch.length) return;
        const pixels = draw(width, height);
        if (!pixels) return;
        if (canvas.width !== width) canvas.width = width;
        if (canvas.height !== height) canvas.height = height;
        context.putImageData(new ImageData(pixels, width, height), 0, 0);
    }
    function measure() {
        const {width: w, height: h} = canvas.getBoundingClientRect();
        density = devicePixelRatio;
        enqueue(1, Math.round(w * density), Math.round(h * density), fixed(density));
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
                e.preventDefault();
                editor.focus({preventScroll: true});
                canvas.setPointerCapture(e.pointerId);
            }
            enqueue(2, fixed(e.offsetX), fixed(e.offsetY), e.buttons & 1);
        });
    }
    // Keep native editing (dead keys, AltGr and IME) separate from key events.
    const editor = document.createElement("textarea");
    // A second tab stop before the editor would redirect Shift+Tab back to it.
    const originalTabIndex = canvas.getAttribute("tabindex");
    const hadFocus = document.activeElement === canvas;
    editor.tabIndex = originalTabIndex === null ? 0 : canvas.tabIndex;
    canvas.tabIndex = -1;
    editor.setAttribute("aria-label", canvas.getAttribute("aria-label") || "Canvas text input");
    editor.style.cssText = "position:fixed;left:0;top:0;width:1px;height:1px;opacity:0;pointer-events:none";
    canvas.after(editor);
    on("focus", () => editor.focus({preventScroll: true}));
    editor.addEventListener("focus", () => enqueue(5, 1), options);
    editor.addEventListener("blur", () => enqueue(5, 0), options);
    if (hadFocus) editor.focus({preventScroll: true});
    const commit = text => {
        for (const ch of text) enqueue(4, ch.codePointAt(0));
    };
    let composing = false;
    editor.addEventListener("compositionstart", () => composing = true, options);
    editor.addEventListener("compositionend", e => {
        composing = false;
        commit(e.data);
        editor.value = "";
    }, options);
    editor.addEventListener("input", e => {
        if (composing || e.isComposing) return;
        // Some engines also send a final input for the composition commit.
        if (e.inputType !== "insertFromComposition" && e.inputType !== "insertCompositionText")
            commit(editor.value);
        editor.value = "";
    }, options);
    for (const name of ["keydown", "keyup"]) {
        function key(e) {
            enqueue(3, e.keyCode, Number(name === "keydown"));
            // Only a key delivered directly to the noneditable canvas needs a fallback.
            if (e.target === canvas && name === "keydown" && !e.isComposing &&
                !e.metaKey && (!e.ctrlKey || e.altKey || e.getModifierState("AltGraph")) &&
                [...e.key].length === 1) commit(e.key);
        }
        on(name, key);
        editor.addEventListener(name, key, options);
    }
    on("wheel", e => {
        const unit = [1, 16, canvas.clientHeight][e.deltaMode];
        enqueue(6, fixed(e.deltaX * unit), fixed(e.deltaY * unit));
        e.preventDefault();
    });
    const redraw = () => enqueue(7);
    channel.port1.onmessage = redraw;
    window.addEventListener("pageshow", redraw, options);
    return {
        canvas, editor, step, enqueue, redraw, port: channel.port2,
        close() {
            controller.abort();
            editor.remove();
            if (originalTabIndex === null) canvas.removeAttribute("tabindex");
            else canvas.setAttribute("tabindex", originalTabIndex);
            observer.disconnect();
            channel.port1.close();
            channel.port2.close();
            cancelAnimationFrame(frame);
        }
    };
}
