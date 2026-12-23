@group(0) @binding(0) var source: texture_2d<f32>;

@vertex fn vertex(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f {
    let corners = array(vec2f(-1, -1), vec2f(1, -1), vec2f(-1, 1), vec2f(1, 1));
    return vec4f(corners[i], 0, 1);
}

@fragment fn fragment(@builtin(position) p: vec4f) -> @location(0) vec4f {
    return textureLoad(source, vec2i((p.xy + vec2f(12, 6)) / 8), 0);
}
