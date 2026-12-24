#!/usr/bin/env python3
"""Compare Landin firmware images with C references: flash and instructions.

docs/measurement.md's "Firmware against C" describes the method this
carries out, and compiler/tests/measure/library-costs.md records what a
run found.  compiler/tests/measure/firmware-c/ holds both sides of each
workload: a Landin program, linked with firmware-c/entry.ldn and built by
refine at `size/auto`, and a C driver, linked with c/start-*.S and
c/bench.c and built by the Cortex-M lanes' pinned GCC at `-Os
-ffunction-sections -fdata-sections -Wl,--gc-sections` against one
reference library.  workloads.json names each workload's program, driver
and reference and the digest its output must have; references.json pins
each reference library's archive by URL and SHA-256.

Each image runs once under its machine's QEMU with -icount: Cortex-M0
(`armv6-m`) on the microbit machine, counted by the repository's TCG
plugin as scripts/measure_count.py counts a firmware image, and RV32
(`rv32imac`) on Espressif's sifive_e machine, whose QEMU takes no plugin,
counted by the `minstret` CSR the debugger reads at the stop.  Both
sides return 42 when every call reported success and leave `bench_digest`,
the FNV-1a hash of what they computed; an image whose status or digest
differs from workloads.json's fails the run, so a workload optimised away
or computed wrongly cannot pass.  Flash is the sum of the image's loadable
segments' file bytes, which is what refine's build report calls
flash_used.  The `empty` workload, startup alone, is measured on each side
and subtracted from that side's figures.

    firmware_c.py fetch [--cache DIR] [--library NAME ...]
        fetch and unpack each reference library's pinned archive
    firmware_c.py run --refine PATH --tools DIR --output DIR [--cache DIR]
                      [--workload NAME ...] [--target T ...] [--jobs N]
        build and count every image and write DIR/results.json and
        DIR/report.md; --tools is the Cortex-M lanes' installation
        (environments/cortex-m/setup.py)
    firmware_c.py report DIR
        write DIR/report.md again from DIR/results.json
    firmware_c.py inputs [--check]
        write, or with --check compare, the generated input files under
        firmware-c/: compressed text, a QOI image, a JSON document and a
        protobuf message, each as a Landin and a C array

The archives are cached under --cache, by default $LANDIN_FIRMWARE_C_CACHE
or ~/.cache/landin/firmware-c, each unpacked into a directory named by its
digest; nothing of them enters the repository.  An archive whose bytes do
not have the pinned digest is refused and removed, and the next fetch
downloads it again.  Standard library only, apart from the toolchains.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import subprocess
import sys
import tarfile
import tempfile
import zlib

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "compiler/tests/measure/firmware-c"
CORTEX = ROOT / "environments/cortex-m"
sys.path.insert(0, str(ROOT / "scripts"))
import download  # noqa: E402
import lane_refine  # noqa: E402

#  The words both sides leave, and the status that says every call
#  reported success.
WORDS = ("bench_status", "bench_digest")
SUCCESS = 42
#  FNV-1a's offset basis: the digest of nothing.
FNV_BASIS = 2166136261
#  The flash the Landin images' reference profiles give, which the C
#  images' maps exceed so that a larger C image is still measured.
REFERENCE_FLASH = 32768
#  How long one build or one counted run may take.
LIMIT = 900

#  Each measured target: refine's target and level, the pinned compiler,
#  its flags, the C side's startup and map, the machine both run on, and
#  where each side stops.
TARGETS = {
    "cortex-m0": {"refine": "cortex-m0", "level": "armv6-m",
                  "gcc": "gcc-arm-eabi/bin/arm-eabi-gcc",
                  "flags": ["-mcpu=cortex-m0", "-mthumb"],
                  "start": "start-arm.S", "script": "arm.ld", "machine": "microbit"},
    "rv32": {"refine": "rv32", "level": "rv32imac",
             "gcc": "gcc-riscv64-elf/bin/riscv64-elf-gcc",
             "flags": ["-march=rv32imac_zicsr_zifencei", "-mabi=ilp32"],
             "start": "start-rv32.S", "script": "rv32.ld", "machine": "sifive_e"},
}
#  What every C compilation passes beside the target's flags, and every
#  link: no start files, the C library and libgcc for what the code calls.
#  The pinned toolchain's newlib has no nano variant (docs/measurement.md).
C_FLAGS = ["-Os", "-ffunction-sections", "-fdata-sections", "-std=gnu11", "-DNDEBUG", "-g"]
C_LINK = ["-nostdlib", "-Wl,--gc-sections"]
C_LIBRARIES = ["-lc", "-lgcc"]
LANDIN_STOP = "_landin_firmware_returned"
C_STOP = "bench_done"
SIDES = ("landin", "c")


class Failure(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Failure(message)


def load(name: str) -> dict:
    return json.loads((HERE / name).read_text())


def workloads() -> list[dict]:
    return load("workloads.json")["workloads"]


def references() -> dict:
    return load("references.json")["references"]


# --- fetching ----------------------------------------------------------------

def default_cache() -> Path:
    given = os.environ.get("LANDIN_FIRMWARE_C_CACHE")
    return Path(given) if given else Path.home() / ".cache/landin/firmware-c"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def archive_path(cache: Path, reference: dict) -> Path:
    return cache / "downloads" / reference["file"]


def tree_path(cache: Path, name: str, reference: dict) -> Path:
    return cache / f"{name}-{reference['sha256'][:16]}"


def fetch_archive(name: str, reference: dict, cache: Path, opener=None,
                  sleep=None) -> Path:
    """The pinned archive of reference NAME in CACHE, downloaded if it is
    missing or its bytes are not the pinned ones."""
    archive = archive_path(cache, reference)
    if archive.exists():
        if sha256_of(archive) == reference["sha256"]:
            return archive
        archive.unlink()
    archive.parent.mkdir(parents=True, exist_ok=True)
    partial = archive.with_name(archive.name + ".part")

    def consume(response):
        digest = hashlib.sha256()
        with partial.open("wb") as out:
            for block in iter(lambda: response.read(1 << 16), b""):
                digest.update(block)
                out.write(block)
        return digest.hexdigest()

    options = {"opener": opener} if opener else {}
    if sleep is not None:
        options["sleep"] = sleep
    try:
        got = download.download(reference["url"], reference["file"], consume, **options)
    except download.DownloadError as error:
        partial.unlink(missing_ok=True)
        raise Failure(f"{name}: {error}") from None
    except OSError as error:
        partial.unlink(missing_ok=True)
        raise Failure(f"{name}: could not write {partial}: {error}") from None
    if got != reference["sha256"]:
        partial.unlink(missing_ok=True)
        raise Failure(f"{name}: {reference['url']} gave bytes with SHA-256 {got}, not"
                      f" the pinned {reference['sha256']}; nothing was kept, so the next"
                      " fetch downloads it again, and a changed upstream archive needs"
                      " references.json's pin reviewed")
    partial.replace(archive)
    return archive


def unpack(archive: Path, into: Path) -> None:
    """ARCHIVE's members under INTO, refusing any that would land outside
    it or are not plain files and directories."""
    with tarfile.open(archive) as tar:
        members = tar.getmembers()
        for member in members:
            target = (into / member.name).resolve()
            require(target == into.resolve() or into.resolve() in target.parents,
                    f"{archive.name}: member {member.name} would unpack outside the cache")
            require(member.isfile() or member.isdir() or member.issym(),
                    f"{archive.name}: member {member.name} is not a file or directory")
            if member.issym():
                link = (target.parent / member.linkname).resolve()
                require(into.resolve() in link.parents,
                        f"{archive.name}: link {member.name} points outside the cache")
        tar.extractall(into, members=members, filter="data")


def fetch(name: str, reference: dict, cache: Path, opener=None, sleep=None) -> Path:
    """The unpacked source root of reference NAME, fetched if needed."""
    tree = tree_path(cache, name, reference)
    root = tree / reference["root"]
    if (tree / ".complete").exists() and root.is_dir():
        return root
    archive = fetch_archive(name, reference, cache, opener, sleep)
    shutil.rmtree(tree, ignore_errors=True)
    scratch = Path(tempfile.mkdtemp(prefix=f".{name}-", dir=cache))
    try:
        unpack(archive, scratch)
        require((scratch / reference["root"]).is_dir(),
                f"{name}: {archive.name} holds no {reference['root']}/")
        for source in reference["sources"]:
            for one in expand(scratch / reference["root"], source):
                require(one.is_file(), f"{name}: {archive.name} holds no {source}")
        (scratch / ".complete").write_text(reference["sha256"] + "\n")
        scratch.replace(tree)
    except (tarfile.TarError, OSError) as error:
        raise Failure(f"{name}: could not unpack {archive}: {error}") from None
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return root


def expand(root: Path, pattern: str) -> list[Path]:
    if any(c in pattern for c in "*?["):
        found = sorted(root.glob(pattern))
        require(found, f"{root}: nothing matches {pattern}")
        return found
    return [root / pattern]


# --- images ------------------------------------------------------------------

def flash_bytes(path: Path) -> int:
    """The bytes IMAGE's loadable segments occupy in flash: their file
    bytes, which a .bss segment has none of."""
    data = path.read_bytes()
    require(data[:4] == b"\x7fELF" and data[4] == 1, f"{path} is not a 32-bit ELF image")
    order = "<" if data[5] == 1 else ">"
    phoff, = struct.unpack_from(order + "I", data, 0x1C)
    phentsize, phnum = struct.unpack_from(order + "HH", data, 0x2A)
    total = 0
    for index in range(phnum):
        kind, _, _, _, filesz = struct.unpack_from(order + "IIIII", data,
                                                   phoff + index * phentsize)
        if kind == 1:
            total += filesz
    return total


def run(command, cwd=None, what="") -> subprocess.CompletedProcess:
    try:
        done = subprocess.run([str(c) for c in command], cwd=cwd, capture_output=True,
                              text=True, timeout=LIMIT)
    except FileNotFoundError as error:
        raise Failure(f"{what}: {error.filename} not found") from None
    except subprocess.TimeoutExpired:
        raise Failure(f"{what}: took longer than {LIMIT} s") from None
    output = done.stdout + done.stderr
    require(done.returncode == 0, f"{what} failed: {first_problem(output)}\n"
            f"{' '.join(map(str, command))}\n{output}")
    return done


def first_problem(output: str) -> str:
    """The line of a failed command's OUTPUT that says what failed: its
    first error or undefined reference, or else its last line."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    for line in lines:
        if re.search(r"\berror\b|undefined reference", line):
            return line
    return lines[-1] if lines else "no output"


#  The input sections a link map lists that occupy flash, by name.
FLASH_SECTIONS = re.compile(r"^\.(text|rodata|srodata|data|sdata|ARM\.exidx|init_array|fini_array)\b")
#  The toolchain's own libraries: newlib's C and maths libraries and libgcc.
TOOLCHAIN_LIBRARIES = re.compile(r"/lib(c|m|g|gcc)\.a\(")


def toolchain_share(text: str) -> int:
    """The flash bytes a GNU ld link map's TEXT places from the
    toolchain's C library and libgcc, rather than from the reference or
    the driver: newlib's strtod, malloc and locale for cJSON, libgcc's
    division and shifts for the others."""
    lines = text.splitlines()
    try:
        start = next(i for i, line in enumerate(lines)
                     if line.startswith("Linker script and memory map"))
    except StopIteration:
        raise Failure("the link map has no memory map") from None
    total = 0
    pending = None
    whole = re.compile(r"^ (\S+)\s+0x[0-9a-f]+\s+(0x[0-9a-f]+)\s+(\S.*)$")
    rest = re.compile(r"^\s+0x[0-9a-f]+\s+(0x[0-9a-f]+)\s+(\S.*)$")
    for line in lines[start + 1:]:
        name, size, origin = None, None, None
        found = whole.match(line)
        if found:
            name, size, origin = found.groups()
        elif pending is not None:
            found = rest.match(line)
            if found:
                name, (size, origin) = pending, found.groups()
        pending = None
        if name is None:
            alone = re.match(r"^ (\.\S+)$", line)
            if alone:
                pending = alone.group(1)
            continue
        if FLASH_SECTIONS.match(name) and TOOLCHAIN_LIBRARIES.search(origin):
            total += int(size, 16)
    return total


def archive_key(tools: Path, target: str, reference: dict) -> str:
    """What a reference's static archive is built from: its pin, its
    sources, include directories and definitions, the target's and every
    compilation's flags and the compiler, so that a change to any of them
    builds the archive again rather than reusing one built otherwise."""
    spec = TARGETS[target]
    inputs = {key: reference.get(key) for key in ("sha256", "sources", "include", "defines")}
    inputs.update(flags=spec["flags"], c_flags=C_FLAGS, gcc=str(tools / spec["gcc"]),
                  version=tool_version([tools / spec["gcc"], "--version"]))
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()[:16]


def library_archive(tools: Path, target: str, name: str, reference: dict, source: Path,
                    out: Path) -> Path:
    """Reference NAME's sources compiled for TARGET into one static
    archive, so that each image links only the sections it uses.  The
    archive's directory is named by archive_key, and it is built in a
    directory of its own and renamed into place whole, so an interrupted
    build leaves nothing a later run takes for an archive.  The run builds
    each target's archives once, before any image (command_run)."""
    spec = TARGETS[target]
    parent = out / "libraries" / target
    where = parent / f"{name}-{archive_key(tools, target, reference)}"
    archive = where / f"lib{name}.a"
    if archive.is_file():
        return archive
    parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix=f".{name}-", dir=parent))
    try:
        gcc = tools / spec["gcc"]
        objects = []
        sources = [one for pattern in reference["sources"] for one in expand(source, pattern)]
        flags = library_flags(reference, source)
        for index, one in enumerate(sources):
            obj = scratch / f"{index:03d}-{one.stem}.o"
            run([gcc, *spec["flags"], *C_FLAGS, *flags, "-c", one, "-o", obj],
                what=f"{name} for {target}")
            objects.append(obj)
        ar = gcc.with_name(gcc.name.replace("-gcc", "-ar"))
        run([ar, "rcs", scratch / archive.name, *objects], what=f"{name} archive for {target}")
        shutil.rmtree(where, ignore_errors=True)
        scratch.replace(where)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return archive


def library_flags(reference: dict, source: Path) -> list[str]:
    return ([f"-I{HERE / 'c'}"] + [f"-I{source / one}" for one in reference.get("include", [])]
            + [f"-D{one}" for one in reference.get("defines", [])])


def build_c(tools: Path, target: str, workload: dict, choice: dict, sources: dict,
            out: Path, archives: dict) -> Path:
    """The C image of WORKLOAD's CHOICE, linked with the reference's
    archive from ARCHIVES, by (target, library), as command_run built it."""
    spec = TARGETS[target]
    image = out / "images" / f"{workload['name']}-{choice['library'] or 'none'}-c-{target}"
    image.parent.mkdir(parents=True, exist_ok=True)
    linked = []
    flags = [f"-I{HERE / 'c'}"]
    if choice["library"]:
        name = choice["library"]
        reference = references()[name]
        if reference["sources"]:
            built = archives.get((target, name))
            require(isinstance(built, Path), f"{name} for {target} was not built: {built}")
            linked = [built]
        flags = library_flags(reference, sources[name])
    run([tools / spec["gcc"], *spec["flags"], *C_FLAGS, *flags, *C_LINK,
         f"-Wl,-Map={image}.map", "-T", HERE / "c" / spec["script"], HERE / "c" / spec["start"], HERE / "c/bench.c",
         HERE / "c" / choice["driver"], *linked, HERE / "c/stubs.c", *C_LIBRARIES, "-o", image],
        what=f"{workload['name']} C image for {target}")
    return image


def build_landin(refine: Path, target: str, workload: dict, out: Path,
                 library: Path | None) -> tuple[Path, dict]:
    spec = TARGETS[target]
    image = out / "images" / f"{workload['name']}-landin-{target}"
    image.parent.mkdir(parents=True, exist_ok=True)
    sources = [HERE / one for one in workload["landin"]]
    run([refine, "compile", f"--target={spec['refine']}", f"--level={spec['level']}",
         "--optimize=size", "--specialize=auto", "--firmware-entry=start", f"--root={ROOT}",
         *([f"--library={library}"] if library else []),
         *sources, HERE / "entry.ldn", "-o", image, f"--build-report={image}.json"],
        cwd=ROOT / "compiler/ada", what=f"{workload['name']} Landin image for {target}")
    report = json.loads(Path(f"{image}.json").read_text())
    return image, report.get("firmware", {})


# --- counting ----------------------------------------------------------------

def count_cortex(tools: Path, image: Path, stop: str, work: Path) -> dict:
    import measure_count
    work.mkdir(parents=True, exist_ok=True)
    try:
        result = measure_count.count_cortex(measure_count.Image(image), "armv6-m", tools,
                                            stop=stop, words=WORDS, work=work)
    except measure_count.Failure as error:
        raise Failure(str(error)) from None
    except subprocess.TimeoutExpired:
        raise Failure(f"{image.name} did not reach {stop} within {measure_count.LIMIT} s;"
                      f" inspect {work}") from None
    return {"instructions": result["instructions"], **result.get("words", {})}


def symbol_address(image: Path, symbol: str) -> int:
    import measure_count
    try:
        return measure_count.Image(image).address(symbol)
    except measure_count.Failure as error:
        raise Failure(str(error)) from None


def count_rv32(tools: Path, image: Path, stop: str, work: Path) -> dict:
    """IMAGE run once on Espressif's sifive_e under -icount, stopped by the
    debugger at STOP: `minstret`, with -icount at shift 0 the instructions
    retired since reset, and the two words."""
    sys.path.insert(0, str(CORTEX))
    from run import gdb_listener  # noqa: E402
    from setup import ESPRESSIF, GDB  # noqa: E402
    work.mkdir(parents=True, exist_ok=True)
    last = symbol_address(image, stop)
    listener, port, stub = gdb_listener()
    qemu = tools / ESPRESSIF / "bin/qemu-system-riscv32"
    argv = [str(qemu), "-M", "sifive_e", "-accel", "tcg,thread=single",
            "-icount", "shift=0,align=off,sleep=off", "-display", "none",
            "-monitor", "none", "-serial", "none", "-kernel", str(image), "-S", *stub]
    reads = [f'print("COUNT-WORD {name} %d" % v("*(unsigned*)&{name}"))' for name in WORDS]
    script = work / "count.gdb"
    script.write_text("\n".join([
        "set pagination off", "set confirm off", f"target remote 127.0.0.1:{port}",
        f"break *{last:#x}", "continue", "python", "import gdb",
        "def v(s): return int(gdb.parse_and_eval(s)) & 0xffffffff",
        'print("COUNT-PC %d" % v("$pc"))',
        'print("COUNT-RETIRED %d" % ((v("$minstreth") << 32) | v("$minstret")))',
        *reads, "end", "kill", "quit", ""]))
    env = {**os.environ, "LC_ALL": "C", "LANG": "C"}
    with (work / "qemu.log").open("wb") as log:
        with listener:
            try:
                process = subprocess.Popen(argv, cwd=work, env=env, stdout=log, stderr=log,
                                           start_new_session=True,
                                           pass_fds=(listener.fileno(),))
            except FileNotFoundError:
                raise Failure(f"no {qemu}: --tools names the Cortex-M lanes'"
                              " installation") from None
        try:
            session = subprocess.run(
                [str(tools / GDB / "bin/gdb"), "-q", "-nx", "-batch", "-x", str(script),
                 str(image)], cwd=work, env=env, capture_output=True, text=True,
                timeout=LIMIT)
            (work / "count-gdb.log").write_text(session.stdout + session.stderr)
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            raise Failure(f"{image.name} did not reach {stop} within {LIMIT} s;"
                          f" inspect {work}") from None
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    return parse_rv32_session(session.stdout, last, image, stop, work)


def parse_rv32_session(text: str, last: int, image: Path, stop: str, work: Path) -> dict:
    pc = re.search(r"^COUNT-PC (\d+)$", text, re.M)
    require(pc is not None and int(pc.group(1)) == last,
            f"{image.name} did not stop at {stop}; inspect {work / 'count-gdb.log'}")
    retired = re.search(r"^COUNT-RETIRED (\d+)$", text, re.M)
    require(retired is not None, f"{image.name}: no minstret read; inspect"
            f" {work / 'count-gdb.log'}")
    words = {name: int(value) for name, value in
             re.findall(r"^COUNT-WORD (\S+) (\d+)$", text, re.M)}
    require(set(words) == set(WORDS), f"{image.name}: the words were not read")
    return {"instructions": int(retired.group(1)), **words}


def count(tools: Path, target: str, image: Path, stop: str, work: Path) -> dict:
    if target == "rv32":
        return count_rv32(tools, image, stop, work)
    return count_cortex(tools, image, stop, work)


def signed(word: int) -> int:
    return word - (1 << 32) if word >= 1 << 31 else word


def measured(tools: Path, target: str, image: Path, stop: str, work: Path,
             expected: int, what: str) -> dict:
    """IMAGE's flash and count, held to the status and digest it must leave."""
    counted = count(tools, target, image, stop, work)
    status = signed(counted["bench_status"])
    figure = {"flash": flash_bytes(image), "instructions": counted["instructions"],
              "status": status, "digest": counted["bench_digest"]}
    require(status == SUCCESS, f"{what} returned {status}, not {SUCCESS}: a call it made"
            " reported failure")
    require(counted["bench_digest"] == expected,
            f"{what} left digest {counted['bench_digest']}, not the expected {expected}:"
            " its output differs from the workload's")
    return figure


# --- the run -----------------------------------------------------------------

def units(chosen: list[dict], targets: list[str]) -> list[tuple]:
    """Every image the run builds: (workload, target, side, choice)."""
    found = []
    for workload in chosen:
        for target in targets:
            found.append((workload, target, "landin", None))
            for choice in workload["c"]:
                found.append((workload, target, "c", choice))
    return found


def net(figure: dict, startup: dict) -> dict:
    return {**figure, "flash_net": figure["flash"] - startup["flash"],
            "instructions_net": figure["instructions"] - startup["instructions"],
            "fits_reference_flash": figure["flash"] <= REFERENCE_FLASH}


def ratio(landin: int, c: int) -> float | None:
    return round(landin / c, 3) if c > 0 else None


def assemble(chosen: list[dict], targets: list[str], figures: dict,
             failures: dict) -> dict:
    """The results' workload rows from each image's FIGURES, keyed by
    (workload, target, side, library), less each side's startup."""
    rows = []
    for workload in chosen:
        if workload["name"] == "empty":
            continue
        row = {key: workload[key] for key in ("name", "tier", "what", "digest")}
        row["targets"] = {}
        for target in targets:
            per = {}
            landin_start = figures.get(("empty", target, "landin", None))
            c_start = figures.get(("empty", target, "c", None))
            mine = figures.get((workload["name"], target, "landin", None))
            if mine and landin_start:
                per["landin"] = net(mine, landin_start)
            else:
                per["landin"] = {"error": failures.get((workload["name"], target, "landin",
                                                        None), "startup not measured")}
            per["references"] = {}
            for choice in workload["c"]:
                library = choice["library"]
                theirs = figures.get((workload["name"], target, "c", library))
                if theirs and c_start:
                    entry = net(theirs, c_start)
                    if "flash_net" in per["landin"]:
                        entry["flash_ratio"] = ratio(per["landin"]["flash_net"],
                                                     entry["flash_net"])
                        entry["instructions_ratio"] = ratio(
                            per["landin"]["instructions_net"], entry["instructions_net"])
                else:
                    entry = {"error": failures.get((workload["name"], target, "c", library),
                                                   "startup not measured")}
                entry["reference"] = choice["what"]
                per["references"][library] = entry
            row["targets"][target] = per
        rows.append(row)
    return rows


def tool_version(command: list) -> str:
    try:
        done = subprocess.run([str(c) for c in command], capture_output=True, text=True,
                              timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return (done.stdout or done.stderr).splitlines()[0] if (done.stdout or done.stderr) else "unknown"


def git_head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=60).stdout.strip() or "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


def command_run(args) -> int:
    tools = Path(args.tools).resolve()
    refine = Path(args.refine).resolve()
    require(refine.is_file(), f"no refine at {refine}")
    for target in args.target:
        require((tools / TARGETS[target]["gcc"]).is_file(),
                f"no {TARGETS[target]['gcc']} under {tools}: --tools names the Cortex-M"
                " lanes' installation (python3 environments/cortex-m/setup.py)")
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache = Path(args.cache).resolve() if args.cache else default_cache()
    every = workloads()
    names = {w["name"] for w in every}
    for name in args.workload:
        require(name in names, f"no workload {name}; workloads.json has"
                f" {', '.join(sorted(names))}")
    chosen = [w for w in every if not args.workload or w["name"] in args.workload
              or w["name"] == "empty"]
    libraries = sorted({c["library"] for w in chosen for c in w["c"] if c["library"]})
    known = references()
    sources = {name: fetch(name, known[name], cache) for name in libraries}
    figures, failures, details = {}, {}, {}
    #  Each reference's archive for each target once, before any image:
    #  images of one reference sharing a build would race on its files.
    pairs = sorted({(target, c["library"]) for w in chosen for c in w["c"]
                    for target in args.target
                    if c["library"] and known[c["library"]]["sources"]})
    archives = {}
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        built = {pool.submit(library_archive, tools, target, name, known[name],
                             sources[name], out): (target, name) for target, name in pairs}
        for future in concurrent.futures.as_completed(built):
            try:
                archives[built[future]] = future.result()
            except Failure as error:
                archives[built[future]] = str(error).splitlines()[0]

    def one(unit):
        workload, target, side, choice = unit
        library = choice["library"] if choice else None
        key = (workload["name"], target, side, library)
        what = f"{workload['name']} {side}{'/' + library if library else ''} on {target}"
        if side == "landin":
            image, report = build_landin(refine, target, workload, out,
                                         Path(args.library) if args.library else None)
            stop = LANDIN_STOP
        else:
            image, report = build_c(tools, target, workload, choice, sources, out, archives), {}
            stop = C_STOP
        work = out / "runs" / image.name
        figure = measured(tools, target, image, stop, work, workload["digest"], what)
        if report.get("flash_used") is not None:
            figure["build_report_flash"] = report["flash_used"]
        if side == "c":
            figure["toolchain_flash"] = toolchain_share(Path(f"{image}.map").read_text())
        return key, figure

    work = units(chosen, args.target)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        futures = {pool.submit(one, unit): unit for unit in work}
        for future in concurrent.futures.as_completed(futures):
            workload, target, side, choice = futures[future]
            key = (workload["name"], target, side, choice["library"] if choice else None)
            try:
                key, figure = future.result()
            except Failure as error:
                failures[key] = str(error).splitlines()[0]
                details[key] = str(error)
                continue
            figures[key] = figure
    startup = {target: {side: figures.get(("empty", target, side, None))
                        for side in SIDES} for target in args.target}
    tool_dir = tools
    result = {
        "schema": 1, "date": datetime.date.today().isoformat(), "commit": git_head(),
        "refine": tool_version([refine, "--version"]), "optimize": "size", "specialize": "auto",
        "c_flags": C_FLAGS + C_LINK, "reference_flash": REFERENCE_FLASH,
        "toolchains": {target: tool_version([tool_dir / TARGETS[target]["gcc"], "--version"])
                       for target in args.target},
        "machines": {target: TARGETS[target]["machine"] for target in args.target},
        "levels": {target: TARGETS[target]["level"] for target in args.target},
        "references": {name: {key: known[name][key] for key in ("version", "url", "sha256")}
                       for name in libraries},
        "startup": startup,
        "workloads": assemble(chosen, args.target, figures, failures),
        "failures": {" ".join(str(part) for part in key if part): text
                     for key, text in sorted(failures.items(), key=str)},
    }
    (out / "results.json").write_text(json.dumps(result, indent=1) + "\n")
    (out / "report.md").write_text(report(result))
    print(f"measured {len(figures)} of {len(work)} images; {out / 'results.json'}")
    for key in sorted(details, key=str):
        print("FAILED " + details[key], file=sys.stderr)
    return 1 if failures else 0


# --- the report --------------------------------------------------------------

TARGET_NAMES = {"cortex-m0": "Cortex-M0 (`armv6-m`, microbit)",
                "rv32": "RV32 (`rv32imac`, sifive_e)"}


def cell(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.2f}"
    return f"{value:,}"


def report(result: dict) -> str:
    lines = ["# Firmware against C", "",
             f"Measured {result['date']} on {result['commit'][:12]} by"
             " `scripts/firmware_c.py run`.  Landin at"
             f" `{result['optimize']}/{result['specialize']}`, C at"
             f" `{' '.join(result['c_flags'])}`.  Flash is loadable bytes and"
             " instructions are QEMU -icount counts from reset to the stop, each"
             " less its own side's empty image.  Every image's status and output"
             " digest were checked.  \"Of it C library\" is what the C image's link"
             " map places from newlib and libgcc; the pinned toolchain's newlib has"
             " no nano variant.", ""]
    for target, sides in result["startup"].items():
        parts = []
        for side in SIDES:
            figure = sides.get(side)
            parts.append(f"{side} {cell(figure['flash'])} bytes, "
                         f"{cell(figure['instructions'])} instructions" if figure
                         else f"{side} not measured")
        lines.append(f"Startup on {TARGET_NAMES.get(target, target)}: {'; '.join(parts)}.")
    lines.append("")
    for target in result["startup"]:
        lines += [f"## {TARGET_NAMES.get(target, target)}", "",
                  "| Tier | Workload | Reference | Landin flash | C flash | of it C library"
                  " | Flash ratio | Landin instructions | C instructions | Instruction ratio |",
                  "|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
        for row in result["workloads"]:
            per = row["targets"].get(target)
            if per is None:
                continue
            mine = per["landin"]
            for library, theirs in per["references"].items():
                if "error" in mine or "error" in theirs:
                    problem = mine.get("error") or theirs.get("error")
                    lines.append(f"| {row['tier']} | `{row['name']}` | {theirs['reference']}"
                                 f" | not measured: {problem} | | | | | | |")
                    continue
                over = "" if mine["fits_reference_flash"] else " (over 32 KiB)"
                theirs_over = "" if theirs["fits_reference_flash"] else " (over 32 KiB)"
                lines.append(
                    f"| {row['tier']} | `{row['name']}` | {theirs['reference']}"
                    f" | {cell(mine['flash_net'])}{over} | {cell(theirs['flash_net'])}{theirs_over}"
                    f" | {cell(theirs.get('toolchain_flash'))} | {cell(theirs['flash_ratio'])} | {cell(mine['instructions_net'])}"
                    f" | {cell(theirs['instructions_net'])} | {cell(theirs['instructions_ratio'])} |")
        lines.append("")
    if result.get("failures"):
        lines += ["## Failures", ""]
        lines += [f"- {key}: {text}" for key, text in result["failures"].items()]
        lines.append("")
    return "\n".join(lines)


def command_report(args) -> int:
    where = Path(args.directory)
    path = where / "results.json"
    require(path.is_file(), f"no {path}: give the directory `run` wrote")
    try:
        result = json.loads(path.read_text())
    except json.JSONDecodeError as error:
        raise Failure(f"{path} is not JSON: {error}") from None
    (where / "report.md").write_text(report(result))
    print(where / "report.md")
    return 0


def command_fetch(args) -> int:
    cache = Path(args.cache).resolve() if args.cache else default_cache()
    known = references()
    for name in args.library:
        require(name in known, f"no reference {name}; references.json has"
                f" {', '.join(sorted(known))}")
    for name in args.library or sorted(known):
        print(f"{name}: {fetch(name, known[name], cache)}")
    return 0


# --- generated inputs --------------------------------------------------------

def fnv(data: bytes, start: int = FNV_BASIS) -> int:
    value = start
    for byte in data:
        value = ((value ^ byte) * 16777619) & 0xFFFFFFFF
    return value


def text_input() -> bytes:
    """2400 bytes of words drawn by a fixed generator: the decoder's output."""
    words = ("the of and to in is that for it as with was on be by this are at from"
             " firmware flash image decoder history window stream block length"
             " distance symbol table code literal match bytes output input").split()
    state = 12345
    out = []
    size = 0
    while size < 2400:
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        word = words[(state >> 16) % len(words)]
        out.append(word)
        size += len(word) + 1
    return (" ".join(out) + " ").encode()[:2400]


def deflated() -> bytes:
    """The text as a zlib stream at level 9 with a 1 KiB window, the
    history the Landin decoder is given."""
    packer = zlib.compressobj(9, zlib.DEFLATED, 10)
    return packer.compress(text_input()) + packer.flush()


QOI_WIDTH, QOI_HEIGHT = 32, 16


def qoi_pixels() -> bytes:
    """A 32x16 RGBA image with gradients, flat runs, repeated colours and
    changing alpha, so every QOI operation occurs."""
    out = bytearray()
    for y in range(QOI_HEIGHT):
        for x in range(QOI_WIDTH):
            if y < 4:
                pixel = (x * 8 & 255, y * 16, (x + y) * 4 & 255, 255)
            elif y < 8:
                pixel = (200, 40, 40, 255) if x < 20 else (40, 200, 40, 255)
            elif y < 12:
                pixel = ((10, 20, 30, 255), (250, 250, 250, 255),
                         (128, 0, 255, 255))[(x // 3 + y) % 3]
            else:
                pixel = (x * 3 + 1, 255 - x * 5, y * 9, (x * 8 + y) & 255)
            out += bytes(pixel)
    return bytes(out)


def qoi_encode(pixels: bytes, width: int, height: int) -> bytes:
    """PIXELS, RGBA, as the QOI specification encodes them."""
    out = bytearray(b"qoif" + struct.pack(">IIBB", width, height, 4, 0))
    index = [(0, 0, 0, 0)] * 64
    previous = (0, 0, 0, 255)
    run_length = 0
    count = width * height
    for at in range(count):
        pixel = tuple(pixels[at * 4:at * 4 + 4])
        if pixel == previous:
            run_length += 1
            if run_length == 62 or at == count - 1:
                out.append(0xC0 | (run_length - 1))
                run_length = 0
            continue
        if run_length:
            out.append(0xC0 | (run_length - 1))
            run_length = 0
        r, g, b, a = pixel
        slot = (r * 3 + g * 5 + b * 7 + a * 11) % 64
        if index[slot] == pixel:
            out.append(slot)
        else:
            index[slot] = pixel
            if a == previous[3]:
                def wrap(value):
                    return ((value + 128) & 255) - 128
                dr, dg, db = (wrap(r - previous[0]), wrap(g - previous[1]),
                              wrap(b - previous[2]))
                if -2 <= dr <= 1 and -2 <= dg <= 1 and -2 <= db <= 1:
                    out.append(0x40 | (dr + 2) << 4 | (dg + 2) << 2 | (db + 2))
                elif -32 <= dg <= 31 and -8 <= dr - dg <= 7 and -8 <= db - dg <= 7:
                    out += bytes([0x80 | (dg + 32), (dr - dg + 8) << 4 | (db - dg + 8)])
                else:
                    out += bytes([0xFE, r, g, b])
            else:
                out += bytes([0xFF, r, g, b, a])
        previous = pixel
    return bytes(out + b"\0" * 7 + b"\1")


def json_document() -> bytes:
    """A search result in the shape of the standard corpus's twitter.json:
    nesting, escapes, a non-ASCII scalar, negative and exponent numbers,
    booleans and null.  `search_metadata.count` is the field read."""
    statuses = []
    for n in range(4):
        statuses.append(
            '    {"id": %d, "text": "caf\\u00e9 \\"%d\\" line\\nbreak \\u30a2",\n'
            '     "retweet_count": %d, "favorited": %s, "coordinates": null,\n'
            '     "user": {"id": %d, "name": "firmware-%d", "followers_count": %d,\n'
            '              "ratio": -%d.5e3, "verified": %s, "tags": ["a", "b%d", []]}}'
            % (505874924095815681 + n, n, n * 7, "true" if n % 2 else "false",
               1186275104 + n, n, 262 * (n + 1), n, "false" if n % 2 else "true", n))
    return ('{\n  "statuses": [\n' + ",\n".join(statuses) + '\n  ],\n'
            '  "search_metadata": {"completed_in": 0.087, "max_id": 505874924095815684,\n'
            '    "query": "%23\\u30a2", "refresh_url": "?since_id=505874924095815684",\n'
            '    "count": 4, "since_id_str": "0"}\n}\n').encode()


JSON_COUNT = 4


def varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def protobuf_message() -> bytes:
    """About 1 KiB of fields of every wire type but groups, each encoded
    canonically, so that decoding and encoding again gives the same bytes."""
    out = bytearray()
    item = 0
    while len(out) < 1024:
        def field(number, wire, body):
            return varint(number << 3 | wire) + body
        name = b"item-%d" % item
        nested = field(1, 0, varint(item)) + field(2, 2, varint(item % 5) + b"x" * (item % 5))
        out += field(1, 0, varint(item * 1000 + 7))
        out += field(2, 2, varint(len(name)) + name)
        out += field(3, 5, struct.pack("<I", (item * 2654435761) & 0xFFFFFFFF))
        out += field(4, 1, struct.pack("<Q", (item * 0x9E3779B97F4A7C15) & (2 ** 64 - 1)))
        out += field(5, 2, varint(len(nested)) + nested)
        out += field(6, 0, varint((-(item + 1)) & (2 ** 64 - 1)))
        item += 1
    return bytes(out)


def landin_array(name: str, data: bytes, comment: str) -> str:
    lines = [f"--  {comment}", "--  Written by `scripts/firmware_c.py inputs`; do not edit.",
             f"{name}: [{len(data)}]u8 = ["]
    for at in range(0, len(data), 12):
        chunk = ", ".join(f"0x{byte:02x}" for byte in data[at:at + 12])
        lines.append(f"    {chunk}{',' if at + 12 < len(data) else ']'}")
    return "\n".join(lines) + "\n"


def c_array(name: str, data: bytes, comment: str) -> str:
    lines = [f"/*  {comment}", " *  Written by `scripts/firmware_c.py inputs`; do not edit. */",
             f"const uint8_t {name}[{len(data)}] = {{"]
    for at in range(0, len(data), 12):
        chunk = ", ".join(f"0x{byte:02x}" for byte in data[at:at + 12])
        lines.append(f"    {chunk}{',' if at + 12 < len(data) else ''}")
    return "\n".join(lines) + "\n};\n"


def inputs() -> dict[str, str]:
    """Each generated file under firmware-c/, by its relative path."""
    data = {
        "deflated": (deflated(), "2400 bytes of generated words, zlib level 9, 1 KiB window."),
        "qoi_image": (qoi_encode(qoi_pixels(), QOI_WIDTH, QOI_HEIGHT),
                      "A 32x16 RGBA image, QOI-encoded."),
        "document": (json_document(), "A JSON search result shaped like twitter.json."),
        "message": (protobuf_message(), "About 1 KiB of protobuf fields of wire types 0, 1, 2 and 5."),
    }
    files = {}
    for name, (bytes_, comment) in data.items():
        files[f"landin/data/{name}.ldn"] = landin_array(name, bytes_, comment)
        files[f"c/data/{name}.h"] = c_array(name, bytes_, comment)
    return files


def expected_digests() -> dict[str, int]:
    """The digest each generated-input workload's output must have,
    computed here from the inputs rather than by either side."""
    return {
        "inflate": fnv(text_input()),
        "qoi-decode": fnv(qoi_pixels()),
        "json-validate": fnv(b"\1"),
        "json-read": fnv(struct.pack("<I", JSON_COUNT)),
        "protobuf-relay": fnv(protobuf_message()),
        "empty": FNV_BASIS,
    }


def command_inputs(args) -> int:
    stale = []
    for relative, text in inputs().items():
        path = HERE / relative
        if args.check:
            if not path.is_file() or path.read_text() != text:
                stale.append(relative)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(path)
    if stale:
        raise Failure("generated inputs differ from scripts/firmware_c.py's: "
                      + ", ".join(stale) + "; run `python3 scripts/firmware_c.py inputs`")
    return 0


# --- the interface -----------------------------------------------------------

def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = top.add_subparsers(dest="command", required=True)
    fetching = commands.add_parser("fetch", help="fetch the pinned reference archives")
    fetching.add_argument("--cache")
    fetching.add_argument("--library", action="append", default=[])
    fetching.set_defaults(run=command_fetch)
    running = commands.add_parser("run", help="build, run and count every image")
    lane_refine.argument(running)
    running.add_argument("--tools", required=True,
                         help="the Cortex-M lanes' tool installation")
    running.add_argument("--output", required=True)
    running.add_argument("--cache")
    running.add_argument("--library", help="refine's library, for a copied refine")
    running.add_argument("--workload", action="append", default=[])
    running.add_argument("--target", action="append", choices=sorted(TARGETS))
    running.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    running.set_defaults(run=command_run)
    reporting = commands.add_parser("report", help="write report.md from results.json")
    reporting.add_argument("directory")
    reporting.set_defaults(run=command_report)
    generating = commands.add_parser("inputs", help="write or check the generated inputs")
    generating.add_argument("--check", action="store_true")
    generating.set_defaults(run=command_inputs)
    return top


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    if getattr(args, "target", None) is None and args.command == "run":
        args.target = sorted(TARGETS)
    if args.command == "run":
        require_jobs = args.jobs >= 1
        if not require_jobs:
            print("firmware_c.py: --jobs must be at least 1", file=sys.stderr)
            return 2
    try:
        return args.run(args)
    except Failure as error:
        print(f"firmware_c.py: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("firmware_c.py: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
