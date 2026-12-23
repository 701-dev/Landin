struct Storage {
    sum: atomic<u32>,
    values: array<u32>,
}
@group(0) @binding(0) var<storage, read_write> data: Storage;

@compute @workgroup_size(64)
fn transform(@builtin(global_invocation_id) id: vec3u) {
    if id.x < arrayLength(&data.values) {
        data.values[id.x] = 3u * data.values[id.x] + 1u;
    }
}

@compute @workgroup_size(64)
fn reduce(@builtin(global_invocation_id) id: vec3u) {
    if id.x < arrayLength(&data.values) {
        atomicAdd(&data.sum, data.values[id.x]);
    }
}
