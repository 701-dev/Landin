struct Job {
    op: u32, rows: u32, cols: u32, width: u32, height: u32,
    a: u32, b: u32, c: u32,
    data: array<u32>
}
@group(0) @binding(0) var<storage, read_write> job: Job;

@compute @workgroup_size(64)
fn product(@builtin(global_invocation_id) id: vec3u) {
    if id.x >= job.rows * job.cols { return; }
    let y = id.x / job.cols;
    let x = id.x % job.cols;
    let right = job.rows * job.a;
    let dst = right + job.width * job.b;
    var sum = 0.0f;
    for (var k = 0u; k < job.width; k++) {
        sum += bitcast<f32>(job.data[y * job.a + k])
             * bitcast<f32>(job.data[right + k * job.b + x]);
    }
    job.data[dst + y * job.c + x] = bitcast<u32>(sum);
}

@compute @workgroup_size(64)
fn resize(@builtin(global_invocation_id) id: vec3u) {
    if id.x >= job.rows * job.cols { return; }
    let y = id.x / job.cols;
    let x = id.x % job.cols;
    let sx = ((2u * x + 1u) * job.width) / (2u * job.cols);
    let sy = ((2u * y + 1u) * job.height) / (2u * job.rows);
    job.data[job.height * job.a + y * job.c + x] = job.data[sy * job.a + sx];
}
