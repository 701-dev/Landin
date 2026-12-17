"""Compile the freestanding corpus twice and execute it in two engines."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

import wasmtime

import fixture_meta


CASES = (
    "recursive-fibonacci",
    "checked-overflow-traps",
    "module-mixed-array-repetition-holds-hybrid",
    "declared-errors-indirect-abi",
    "generic-erased-aggregate-try",
    "any-converts-to-parents",
    "checked-i64-product-carries-out-traps",
    "float-to-integer-nan-traps",
    "library-shared-sort",
    "library-shared-interpolation",
    "library-shared-unicode",
)

NODE = """
const fs = require('node:fs');
const moduleImage = new WebAssembly.Module(fs.readFileSync(process.argv[1]));
const {memory, __heap_base, landin_main} = new WebAssembly.Instance(moduleImage).exports;
if (!(memory instanceof WebAssembly.Memory) ||
    !(__heap_base instanceof WebAssembly.Global) ||
    __heap_base.value < 65536 || __heap_base.value % 16 ||
    __heap_base.value > memory.buffer.byteLength)
    throw Error("linear memory layout");
try {
    console.log(landin_main());
} catch (error) {
    if (!(error instanceof WebAssembly.RuntimeError) || !error.message.includes("unreachable"))
        throw error;
    console.log("trap");
}
"""


def execute(engine, image):
    module = wasmtime.Module(engine, image)
    if module.imports:
        raise ValueError("unexpected import")
    store = wasmtime.Store(engine)
    exports = wasmtime.Instance(store, module, []).exports(store)
    main = exports["landin_main"]
    signature = main.type(store)
    if signature.params or signature.results != [wasmtime.ValType.i32()]:
        raise ValueError("expected landin_main() -> i32")
    memory = exports["memory"].type(store).limits
    if memory.min != memory.max:
        raise ValueError("memory can grow")
    try:
        return str(main(store))
    except wasmtime.Trap as error:
        if error.trap_code != wasmtime.TrapCode.UNREACHABLE:
            raise
        return "trap"


def run(engine, compilers, name, directory):
    base = fixture_meta.FIXTURES / "runtime" / name
    meta = fixture_meta.read(base)
    expected = "trap" if meta.traps else str(meta.status)
    images = []
    for index, compiler in enumerate(compilers):
        output = directory / f"{name}-{index}.wasm"
        subprocess.run([compiler, "compile", "--target=wasm32", "-o", output,
                        *meta.source_arguments(base)], check=True, timeout=120)
        images.append(output.read_bytes())
    if images[0] != images[1]:
        raise ValueError(f"{name} differs between builds")
    result = execute(engine, images[0])
    node = subprocess.check_output(["node", "-e", NODE, output],
                                   timeout=60, text=True).strip()
    if result != expected or node != expected:
        raise ValueError(f"{name} expected {expected}, Wasmtime {result}, Node {node}")
    print(name, expected, len(images[0]), hashlib.sha256(images[0]).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("second", type=Path, nargs="?")
    args = parser.parse_args()
    engine = wasmtime.Engine()
    with tempfile.TemporaryDirectory() as directory:
        for name in CASES:
            run(engine, (args.refine, args.second or args.refine), name, Path(directory))


if __name__ == "__main__":
    main()
