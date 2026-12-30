"""Build the private IR exporter and the standalone WebAssembly writer."""
import argparse
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def exporter(out):
    # Keep the production library, generated files and build cache untouched.
    ada = ROOT / "compiler/ada"
    private = out / "ada"
    tag = os.environ["LANDIN_BUILD_TAG"]
    build = Path("build") / tag / "debug"
    shutil.copytree(ada / "src", private / "src")
    for pattern in ("*.gpr", "*.adc"):
        for path in ada.glob(pattern):
            shutil.copy2(path, private)
    shutil.copytree(ada / build / "generated", private / build / "generated")
    unit = "landin-backend-wasm.adb"
    shutil.copyfile(ROOT / "compiler/landin/wasm_reference" / unit,
                    private / "src/backend" / unit)
    subprocess.run(["gprbuild", "-p", "-P", private / "refine.gpr"], check=True,
                   env=os.environ | {"LANDIN_BUILD_MODE": "debug", "LANDIN_EXEC_SUBDIR": "bin"})
    return private / build / "bin/refine"


def compile_module(export, writer, args):
    """Only implement the compile -o requests made by the engine tests."""
    position = args.index("-o") + 1
    output = Path(args[position])
    with tempfile.TemporaryDirectory() as work:
        facts = Path(work) / "unit"
        command = [export, *args[:position], facts, *args[position + 1:]]
        status = subprocess.run(command).returncode
        if status:
            return status
        with facts.open("rb") as source:
            result = subprocess.run([writer], stdin=source, stdout=subprocess.PIPE)
        if result.returncode == 3:
            print("error[L0504]: wasm32 decoder limit exceeded", file=sys.stderr)
            return 1
        if result.returncode or not result.stdout.startswith(b"\0asm"):
            raise ValueError(f"{args}: writer exit {result.returncode}")
        output.write_bytes(result.stdout)
    return 0


def adapter(out, export, writer):
    import shlex
    path = out / "compile"
    command = [sys.executable, str(Path(__file__).resolve()), "--emit",
               str(export), str(writer)]
    path.write_text("#!/bin/sh\nexec " + shlex.join(command) + ' "$@"\n')
    path.chmod(0o755)
    return path


if __name__ == "__main__" and sys.argv[1:2] == ["--emit"]:
    sys.exit(compile_module(*sys.argv[2:4], sys.argv[4:]))
