"""Compare complete argument vectors before invoking any external tool."""
import argparse
from dataclasses import dataclass, replace
import os
from pathlib import Path
import shutil
import struct
import subprocess

from firmware_cases import ROOT, readers


@dataclass(frozen=True)
class Request:
    target: str
    level: str
    driver: str = ""
    linker: str = ""
    assembly: str = "program.s"
    output: str = "program"
    directory: str = ""
    script: str = ""
    identity: str = ""
    directories: tuple = ()
    libraries: tuple = ()
    native: bool = False
    debug: bool = False
    static: bool = False
    threads: bool = False
    hard: bool = False
    obj: bool = False

    def encode(self, capacity=65535):
        flags = (self.native, self.debug, self.static, self.threads, self.hard, self.obj)
        fields = (self.target, self.level, self.driver, self.linker, self.assembly,
                  self.output, self.directory, self.script, self.identity)

        def strings(items):
            raw = [item.encode() for item in items]
            return b"".join(half(len(s)) + s for s in raw)

        return (half(capacity) + half(sum(b << i for i, b in enumerate(flags))) +
                strings(fields) + half(len(self.directories)) + strings(self.directories) +
                half(len(self.libraries)) + strings(self.libraries))


def half(n):
    return struct.pack(">H", n)


def cases(target, level):
    base = Request(target, level)
    yield base
    yield replace(base, native=True, debug=True, output="-out", assembly="@input.s")
    yield replace(base, driver="/tools/chosen cc", native=True, linker="mold")
    if target.startswith("wasm"):
        return
    rich = replace(base, assembly="-in.s", output="@my dir/out.exe", debug=True,
                   directory="/work/one,two", script="@input.ld", identity="ab01" * 16,
                   libraries=("first", "peer", "first"), threads=True,
                   directories=("/lib path", "/one,two", "/lib path"), linker="lld")
    yield rich
    if target.startswith("linux"):
        yield replace(base, static=True, native=True, identity=rich.identity)
        yield replace(base, static=True, linker="/opt/bin/ld.lld")
    elif target.startswith("windows"):
        named = r"C:\tools\TRIPLE-WINDOWS-MSVC-Clang.EXE"
        yield replace(rich, driver=named)
        yield replace(rich, driver=named, linker="", output="app")
        yield replace(rich, driver=named, linker="/lld/link", output="app.EXE")
        yield replace(rich, driver=named, linker="/bin/lld-link", output=".exe")
        yield replace(rich, driver="/foo-windows-msvc/bin/cc", output="a.b/app")
        yield replace(base, driver="cc", output=".hidden")
    elif target.startswith("darwin"):
        yield replace(rich, obj=True)
    elif level == "armv7e-m":
        yield replace(rich, hard=True)


def decode(raw, requests):
    """Split only at vector and argument boundaries. Require exact framing."""
    fields = iter(raw.split(b"\0"))

    def vector():
        result = []
        while True:
            word = next(fields, None)
            if word is None:
                raise ValueError("truncated vector")
            if not word:
                return result
            result.append(word)

    for request in requests:
        count = 1 if request.target.startswith("wasm") else 8
        yield [vector() for _ in range(count)]
    if list(fields) != [b""]:
        raise ValueError("trailing or missing argument data")


def compare(programs, requests, out, label):
    batch = half(len(requests)) + b"".join(r.encode() for r in requests)
    (out / (label + ".in")).write_bytes(batch)
    results = {}
    for name, command in programs.items():
        raw = subprocess.check_output(command, input=batch, timeout=90)
        (out / f"{label}.{name}").write_bytes(raw)
        results[name] = list(decode(raw, requests))
        for request, want, got in zip(requests, results["ada"], results[name], strict=True):
            if want != got:
                raise ValueError(f"{request} {name} differs from Ada\n{want!r}\n{got!r}")
    return results


def controls(programs, out):
    request = Request("windows-arm64", "armv8-a", driver="aarch64-pc-windows-msvc-clang",
                      debug=True, output="@product.exe", linker="lld", directory="/a,b")
    compare(programs, [request], out, "exact")
    expected = (out / "exact.ada").read_bytes()
    frame = half(1) + request.encode(len(expected))
    bad = [frame[:-1], half(1) + request.encode(len(expected) - 1),
           half(1) + replace(request, output="abc\0def").encode(),
           half(1) + replace(request, static=True).encode(),
           half(1) + Request("linux-arm64", "armv8-a", static=True, libraries=("x",)).encode()]
    for name, command in programs.items():
        if name == "ada":
            continue
        for data in bad:
            result = subprocess.run(command, input=data, capture_output=True, timeout=30)
            if result.returncode != 2 or result.stdout:
                raise ValueError(f"{name} accepted malformed or oversized request")
        if subprocess.check_output(command, input=frame, timeout=30) != expected:
            raise ValueError(f"{name} exact refill differs")
    print("short buffer, truncation, embedded NUL, invalid static links and exact fit checked")


def execute(refine, programs, out, target, policy):
    """Hold the input assembly fixed and run both plans in the same directory."""
    work = out / (target + "-" + policy)
    work.mkdir()
    x86 = target.endswith("x86-64")
    cpu = "x86_64" if x86 else "aarch64"
    windows = target.startswith("windows")
    options = ["--target=" + target, "--library=."]
    level = {"x86-64": "x86-64-v3", "arm64": "armv8-a", "rv64": "rv64gc"}
    r = Request(target, level[target.split("-", 1)[1]], native=x86 and not windows)
    env = os.environ.copy()
    if windows:
        r = replace(r, libraries=("synchronization", "bcrypt", "kernel32"))
        if policy == "msvc":
            driver = work / (cpu + "-pc-windows-msvc-clang")
            driver.symlink_to(shutil.which("clang-19"))
            for name in r.libraries:
                archive = subprocess.check_output(
                    [cpu + "-w64-mingw32-clang", f"-print-file-name=lib{name}.a"],
                    text=True).strip()
                shutil.copyfile(archive, work / (name + ".lib"))
            env["LIB"] = str(work)
            r = replace(r, driver=str(driver), linker="lld")
    else:
        options.append("--link=" + policy)
        r = replace(r, static=policy == "static")
    source = ROOT / "compiler/tests/fixtures/runtime/constant-return-exits-with-its-code/main.ldn"
    subprocess.run([refine, "compile", *options, "--emit=asm", source, "-o", work / r.assembly],
                   check=True, cwd=ROOT, timeout=90)
    plans = compare(programs, [r], work, "link")
    for name in ("ada", "x86_64"):
        drivers, _, settings, images, _, _, args, _ = plans[name][0]
        child = env | dict(s.decode().split("=", 1) for s in settings)
        subprocess.run([drivers[0], *args], env=child, cwd=work, check=True, timeout=90)
        image, = images
        binary = work / name
        (work / image.decode()).rename(binary)
        if not windows:
            runner = "qemu-riscv64" if target == "linux-rv64" else "qemu-aarch64"
            command = [binary] if x86 else [runner, binary]
            result = subprocess.run(command, capture_output=True, timeout=30)
            if (result.returncode, result.stdout, result.stderr) != (42, b"", b""):
                raise ValueError(f"{name} {target} unexpected exit {result}")
    if (work / "ada").read_bytes() != (work / "x86_64").read_bytes():
        raise ValueError(f"{target} {policy} images differ")
    print(target, policy, "images matched" + ("" if windows else " and returned 42"), flush=True)


def firmware(refine, programs, out, target, level, module, hard=False):
    """Use the compiler's published assembly and script, then compare the raw links."""
    work = out / level
    (work / "app").mkdir(parents=True)
    (work / "app/main.ldn").write_text(
        f"import {module}\nmut count: u32 = 1\nstart: () -> none = count += 1 end start\n")
    r = Request(target, level, assembly="core.elf.s", output="core.elf", hard=hard)
    command = [refine, "compile", "--root=.", "--root=" + str(ROOT / "devices"),
               "--library=" + str(ROOT), "--keep-asm", "--firmware-entry=start",
               "--target=" + target, "--level=" + level, "app", "-o", r.output]
    if target == "xtensa":
        missing = subprocess.run(command, cwd=work, capture_output=True, timeout=90,
                                 env=os.environ | {"PATH": str(work)})
        (work / "missing.log").write_bytes(missing.stderr)
        driver = (level + "-elf-gcc").encode()
        if (missing.returncode != 1 or b"error[L0500]: cannot run " + driver not in missing.stderr
                or b"install " + driver not in missing.stderr or (work / r.output).exists()):
            raise ValueError(f"{level} wrong missing-driver advice: {missing.stderr!r}")
    subprocess.run(command, cwd=work, check=True, timeout=90)
    plans = compare(programs, [r], work, "link")
    products = ("core.elf.o", "core.elf.map", "core.elf")
    # Keep the original publication separate from the two raw tool runs.
    for name in ("published", "ada", "x86_64"):
        if name != "published":
            drivers, _, _, _, _, assemble, link, _ = plans[name][0]
            for args in (assemble, link):
                subprocess.run([drivers[0], *args], cwd=work, check=True, timeout=90)
        (work / name).mkdir()
        for product in products:
            (work / product).rename(work / name / product)
    for product in products:
        if (work / "ada" / product).read_bytes() != (work / "x86_64" / product).read_bytes():
            raise ValueError(f"{level} {product} differs")
    print(level, "objects, maps and images matched", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    refine = args.refine.resolve()
    subprocess.run(["gprbuild", "-p", "-P", "compiler/landin/reference.gpr",
                    "toolchain_reference.adb"], cwd=ROOT, check=True,
                   env=os.environ | {"REFERENCE_OUTPUT": str(out / "reference")})
    oracle = out / "reference/toolchain_reference"
    programs = {"ada": [oracle], **readers(refine, out, "compiler/landin/toolchain_probe")}
    levels = subprocess.check_output([oracle, "--levels"], text=True).splitlines()
    requests = [r for pair in levels for r in cases(*pair.split())]
    compare(programs, requests, out, "plans")
    print(len(levels), "target/level pairs,", len(requests), "plans matched", flush=True)
    controls(programs, out)
    for arch in ("x86-64", "arm64", "rv64"):
        for policy in ("static", "libc"):
            execute(refine, programs, out, "linux-" + arch, policy)
        if arch == "rv64":
            continue
        for policy in ("mingw", "msvc"):
            execute(refine, programs, out, "windows-" + arch, policy)

    firmware(refine, programs, out, "cortex-m0", "armv6-m", "platform/cortex_m/reference")
    firmware(refine, programs, out, "cortex-m0", "armv7e-m", "descriptions/stm32h753", hard=True)
    firmware(refine, programs, out, "rv32", "rv32imac", "platform/riscv/reference")
    for chip in ("esp32", "esp32s3"):
        firmware(refine, programs, out, "xtensa", "xtensa-" + chip, "descriptions/" + chip)


if __name__ == "__main__":
    main()
