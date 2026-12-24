// One caller-owned device. No surface, adapter selection or retry here.
export async function compute(device, code, entries) {
    const module = device.createShaderModule({code});
    const pipelines = await Promise.all(entries.map(entryPoint =>
        device.createComputePipelineAsync({layout: 'auto', compute: {module, entryPoint}})));
    const {queue, limits} = device;
    const groups = limits.maxComputeWorkgroupsPerDimension;
    const width = Math.min(limits.maxComputeWorkgroupSizeX, limits.maxComputeInvocationsPerWorkgroup);
    const words = Math.floor(Math.min(limits.maxBufferSize, limits.maxStorageBufferBindingSize) / 4);
    return {
        groups, width, words,
        allocate(length) {
            if (!Number.isInteger(length) || length < 1 || length > words)
                throw RangeError('storage size');
            const size = length * 4;
            const storage = device.createBuffer({size, usage: GPUBufferUsage.STORAGE |
                GPUBufferUsage.COPY_DST | GPUBufferUsage.COPY_SRC});
            return {
                upload(data) {
                    if (data.byteLength !== size) throw RangeError('upload size');
                    queue.writeBuffer(storage, 0, data);
                },
                dispatch(entry, count) {
                    const pipeline = pipelines[entry - 1];
                    if (!pipeline || !Number.isInteger(count) || count < 0 || count > groups)
                        throw RangeError('compute dispatch');
                    if (!count) return;
                    const group = device.createBindGroup({layout: pipeline.getBindGroupLayout(0),
                        entries: [{binding: 0, resource: {buffer: storage}}]});
                    const encoder = device.createCommandEncoder();
                    const pass = encoder.beginComputePass();
                    pass.setPipeline(pipeline);
                    pass.setBindGroup(0, group);
                    pass.dispatchWorkgroups(count);
                    pass.end();
                    queue.submit([encoder.finish()]);
                },
                wait: () => queue.onSubmittedWorkDone(),
                async read(data) {
                    if (data.byteLength !== size) throw RangeError('read size');
                    const staging = device.createBuffer({size,
                        usage: GPUBufferUsage.COPY_DST | GPUBufferUsage.MAP_READ});
                    try {
                        const encoder = device.createCommandEncoder();
                        encoder.copyBufferToBuffer(storage, 0, staging, 0, size);
                        queue.submit([encoder.finish()]);
                        await staging.mapAsync(GPUMapMode.READ);
                        new Uint8Array(data.buffer, data.byteOffset, size)
                            .set(new Uint8Array(staging.getMappedRange()));
                    } finally {
                        staging.destroy();
                    }
                },
                release: () => storage.destroy()
            };
        }
    };
}
