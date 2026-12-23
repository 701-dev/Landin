// Present opaque RGBA8 window frames. A private canvas per context lets a
// lost device be replaced without replacing the application's DOM element.
import {run} from './host.mjs';

async function webgpu(canvas, lost) {
    const adapter = await navigator.gpu?.requestAdapter();
    if (!adapter) throw Error('WebGPU unavailable');
    const device = await adapter.requestDevice();
    try {
        const context = canvas.getContext('webgpu');
        const format = navigator.gpu.getPreferredCanvasFormat();
        context.configure({device, format, alphaMode: 'opaque'});
        const response = await fetch(new URL('./window.wgsl', import.meta.url));
        if (!response.ok) throw Error('cannot load window.wgsl');
        const module = device.createShaderModule({code: await response.text()});
        const pipeline = await device.createRenderPipelineAsync({
            layout: 'auto', vertex: {module, entryPoint: 'vertex'},
            fragment: {module, entryPoint: 'fragment', targets: [{format}]},
            primitive: {topology: 'triangle-strip'},
        });
        device.lost.then(lost);
        return {
            device, close: () => device.destroy(),
            draw({width, height, pixels}) {
                if (Math.max(width, height) > device.limits.maxTextureDimension2D)
                    throw RangeError('WebGPU texture limit');
                const size = [width, height];
                const texture = device.createTexture({size, format: 'rgba8unorm',
                    usage: GPUTextureUsage.COPY_DST | GPUTextureUsage.TEXTURE_BINDING});
                try {
                    device.queue.writeTexture({texture}, pixels, {bytesPerRow: width * 4}, size);
                    const encoder = device.createCommandEncoder();
                    const pass = encoder.beginRenderPass({colorAttachments: [{
                        view: context.getCurrentTexture().createView(),
                        loadOp: 'clear', storeOp: 'store',
                    }]});
                    pass.setPipeline(pipeline);
                    pass.setBindGroup(0, device.createBindGroup({
                        layout: pipeline.getBindGroupLayout(0),
                        entries: [{binding: 0, resource: texture.createView()}],
                    }));
                    pass.draw(4);
                    pass.end();
                    device.queue.submit([encoder.finish()]);
                } finally { texture.destroy(); }
            },
        };
    } catch (error) {
        device.destroy();
        throw error;
    }
}

function webgl2(canvas, lost) {
    const gl = canvas.getContext('webgl2', {alpha: false, antialias: false});
    if (!gl) throw Error('WebGL 2 unavailable');
    canvas.addEventListener('webglcontextlost', lost, {once: true});
    const program = gl.createProgram();
    function attach(type, code) {
        const shader = gl.createShader(type);
        gl.shaderSource(shader, '#version 300 es\n' + code);
        gl.compileShader(shader);
        gl.attachShader(program, shader);
        gl.deleteShader(shader);
    }
    attach(gl.VERTEX_SHADER, `
        void main() {
            vec2 p = vec2(gl_VertexID & 1, gl_VertexID >> 1);
            gl_Position = vec4(p * 2.0 - 1.0, 0, 1);
        }`);
    attach(gl.FRAGMENT_SHADER, `
        precision highp float;
        uniform highp sampler2D source;
        out vec4 colour;
        void main() {
            ivec2 p = ivec2(gl_FragCoord.xy);
            p.y = textureSize(source, 0).y - 1 - p.y;
            colour = texelFetch(source, p, 0);
        }`);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    gl.disable(gl.DITHER);
    const texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    const limit = gl.getParameter(gl.MAX_TEXTURE_SIZE);
    return {
        gl, close() { gl.deleteTexture(texture); gl.deleteProgram(program); },
        draw({width, height, pixels}) {
            if (Math.max(width, height) > limit) throw RangeError('WebGL texture limit');
            gl.viewport(0, 0, width, height);
            gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
            gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        },
    };
}

function software(canvas, lost) {
    const context = canvas.getContext('2d');
    if (!context) throw Error('Canvas 2D unavailable');
    canvas.addEventListener('contextlost', lost, {once: true});
    return {
        close() {},
        draw({width, height, pixels}) {
            context.putImageData(new ImageData(pixels, width, height), 0, 0);
        },
    };
}

const providers = {webgpu, webgl2, software};

export async function connect(bytes, canvas, {path = 'auto', onReady, onError = console.error} = {}) {
    const output = canvas.getContext('2d');
    if (!output) throw Error('Canvas 2D unavailable');
    if (path !== 'auto' && !Object.hasOwn(providers, path)) throw Error('unknown graphics path');
    const choices = path === 'auto' ? Object.keys(providers) : [path];
    let active, last, closed = false, pending, recovering;
    function paint() {
        if (!last || !active) return;
        for (const surface of [active.canvas, canvas]) {
            if (surface.width !== last.width) surface.width = last.width;
            if (surface.height !== last.height) surface.height = last.height;
        }
        active.draw(last);
        if (active.name === 'webgpu') {
            const image = active.canvas.transferToImageBitmap();
            output.drawImage(image, 0, 0);
            image.close();
        } else output.drawImage(active.canvas, 0, 0);
    }
    async function setup() {
        for (const name of choices) {
            let source, provider;
            function lost() {
                if (closed || active?.canvas !== source) return;
                const old = active;
                active = null;
                old.close();
                recovering = setup().catch(fail);
            }
            try {
                source = name === 'webgpu' ? new OffscreenCanvas(1, 1) : document.createElement('canvas');
                provider = await providers[name](source, lost);
            } catch (error) {
                if (name === choices.at(-1)) throw error;
                continue;
            }
            if (closed) return provider.close();
            active = {...provider, name, canvas: source};
            paint();
            onReady?.(active);
            return;
        }
    }
    await setup();
    const {port1, port2} = new MessageChannel();
    const finished = run(bytes, {graphics: port2});
    function close() {
        if (!closed) {
            closed = true;
            canvas.removeEventListener('contextrestored', restored);
            active?.close();
            active = last = null;
            port1.postMessage(null);
            port1.close();
            pending?.reject(Error('window closed'));
        }
        return finished;
    }
    function fail(error) {
        pending?.reject(error);
        close();
        onError(error);
    }
    finished.catch(fail);
    port1.onmessage = async ({data}) => {
        last = data;
        try {
            if (active) paint();
            else await recovering;
            if (closed) return;
            pending.resolve(!!data);
            pending = null;
        } catch (error) { fail(error); }
    };
    canvas.addEventListener('contextrestored', restored);
    function restored() { if (!closed) paint(); }
    return {
        close,
        compute() {
            if (!active?.device) throw new DOMException('Compute unavailable', 'NotSupportedError');
            return active.device;
        },
        frame(events) {
            if (closed || pending) throw Error(closed ? 'window closed' : 'frame in flight');
            if (!Array.isArray(events) || !events.every(event =>
                Array.isArray(event) && event.length === 4 && event[0] > 0 &&
                event.every(word => (word | 0) === word)))
                throw TypeError('expected four signed words per window event');
            pending = Promise.withResolvers();
            port1.postMessage(events);
            return pending.promise;
        },
    };
}
