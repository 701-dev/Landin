#!/usr/bin/env python3
"""Time the library's operations against reference C libraries on one core.

docs/measurement.md's "The library" describes the method this carries out,
and compiler/tests/measure/library-costs.md records the ranked list a run
made.  Each part of the library has a Landin program, the hosted fixture
`runtime/measure-library-PART`, and a reference program in C or C++,
compiler/tests/measure/library/PART.c or .cc, described by PART.json beside
it: which nixpkgs packages the reference links, and each operation's name,
the size it is timed at, the reference routine and how the two results are
compared.  Both programs take the same arguments:

    PROGRAM               every operation once at its small size (the oracle)
    PROGRAM OP REPS       operation OP, REPS times at its stated size
    PROGRAM all REPS      every operation, REPS times each

and print one line `OP RESULT` per operation.  An operation with a
`corpus` works on a file, which PART.json's `files` and `corpora` pin by URL
and SHA-256 and which is passed by path after `OP REPS`, followed for a
`stream` operation by the raw DEFLATE stream this run writes of it with
Python's zlib at level 6; such a part has no `all`.  An operation's cost is
(time of `OP R` - time of `OP 0`) / R, each the median of --runs runs of
a fresh copy of the image pinned to one core, the two programs' runs
interleaved, so neither setup nor process start is charged to it.  R is
chosen once, from Landin's own first runs, so that `OP R` takes about
--seconds, and both sides run the same R (`--reps R` fixes it instead, so
that two trees, before and after a change, are timed at one R); their lines must agree by the
operation's `compare`: `exact`, `relative E`, `bound N` where each is an
error against a third result and must be at most N, or `none` where the two
compute different things by design.  An operation's `second_reference`,
one or a list, is answered as `OP@NAME`, by the reference, by the image
of the reference's `variants` entry it names (the same source built with
another compiler or further flags), or by the further program of the
part's `references` it names as its `program` (the regex part times the
Rust regex crate first, then RE2 and PCRE2 from a C++ program); its
`against` names another of its part's operations, whose Landin time the
report divides its own by.  A reference in Rust (`"language": "rust"`) is
built by cargo from the part's pinned Cargo.lock, with nixpkgs' rustc and
cargo.  A part with `pictures` has its reference program make the
operations' inputs from images PART.json's `files` pin by URL and SHA-256
(`PROGRAM prepare IMAGE DIR STEM`); an operation's `files` name them, one
group an image, passed after `OP REPS`.

    library_costs.py run --refine PATH --core N --output DIR [--part P ...] [--only OP ...] [--reps R]
                         [--level LEVEL] [--option NAME=VALUE ...]
    library_costs.py report DIR [DIR ...]
    library_costs.py dense --refine PATH --cores 0-3 --output DIR [--runs 5]

The separate dense command times serial and four-participant f64 calls on
the given CPU set. Each fresh process checks every matrix entry and times
the operations internally, including thread starts and joins. It alternates
which call comes first and records the pairs and medians in results.json.

`--level` builds the Landin programs at a CPU feature level, such as
`x86-64-v1`, rather than refine's default, and `--option` overrides a
build option the library declares, `library_kernels=false` for the
ordinary form of each kernel the library also writes for the level; the
references are built as they always are.  Both are recorded in
results.json and named in the report, so a level's gain is measured as
the default's is.  `run` writes DIR/results.json and DIR/report.md; `report` writes the
ranked list again from one or more result directories, the second host's
beside the first's.  Run it inside the pinned environment: refine's
assembler and linker and the C compiler are the environment's, and the
reference libraries are nixpkgs' packages at flake.lock's revision, which
this builds with `nix build --inputs-from`.  Standard library only, apart
from nix and the toolchains it names.
"""
from __future__ import annotations

import argparse
import bz2
from decimal import Decimal, InvalidOperation
import hashlib
import http.client
import json
import math
import os
import resource
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

ROOT = Path(__file__).resolve().parent.parent
MEASURE = ROOT / "compiler/tests/measure"
PARTS = MEASURE / "library"
FIXTURES = ROOT / "compiler/tests/fixtures"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "compiler/tests"))
import fixture_meta  # noqa: E402
import lane_refine  # noqa: E402
import refine_revision  # noqa: E402
from benchmarks import cache_dir, digest_of, fetched_file, host, identity, image_size, nix_paths  # noqa: E402
import benchmarks  # noqa: E402
from measure import median  # noqa: E402

RUN_LIMIT = 600
FLAGS = ["-O2", "-march=native"]


class Failure(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Failure(message)


def parts(chosen: list[str]) -> list[dict]:
    found = []
    for path in sorted(PARTS.glob("*.json")):
        part = json.loads(path.read_text())
        require(part.get("part") == path.stem, f"{path} describes part"
                f" {part.get('part')!r}, not {path.stem!r}")
        if not chosen or part["part"] in chosen:
            found.append(part)
    missing = set(chosen) - {p["part"] for p in found}
    require(not missing, "no part named " + ", ".join(sorted(missing)))
    return found


# --- building ----------------------------------------------------------------

def build_landin(refine, part: dict, out: Path, level: str | None = None,
                 options: list[str] = ()) -> Path:
    fixture = FIXTURES / part["fixture"]
    meta = fixture_meta.read(fixture)
    image = out / f"landin-{part['part']}"
    #  The library is this checkout's, whatever checkout `refine` was built
    #  in, so a before-and-after pair from one compiler times the two trees.
    link = []
    if part["part"] == "sql":
        # Match the raw C reference's SQLite, including its runtime path.
        stores = nix_paths(["sqlite^out"])
        require(len(stores) == 1, "expected one SQLite library output")
        link = ["--link=libc", "-L", str(stores[0] / "lib")]
    command = [str(refine), "compile", "--optimize=speed", "--library", str(ROOT),
               *link,
               *([f"--level={level}"] if level else []),
               *[f"--option={option}" for option in options],
               *meta.library_arguments(fixture),
               *meta.source_arguments(fixture), "-o", str(image)]
    done = subprocess.run(command, capture_output=True, text=True,
                          cwd=ROOT / "compiler/ada")
    require(done.returncode == 0, f"{' '.join(command)}\n{done.stdout}{done.stderr}")
    return image


def reference_environment(attributes: list[str]) -> tuple[list[str], dict]:
    """Compile flags and the environment for the nixpkgs ATTRIBUTES."""
    include, lib, bins = [], [], []
    for store in nix_paths([f"{name}^*" for name in attributes]):
        for place, into in (("include", include), ("lib", lib), ("bin", bins)):
            if (store / place).is_dir():
                into.append(store / place)
    flags = ([f"-I{p}" for p in include]
             + [flag for p in lib for flag in (f"-L{p}", f"-Wl,-rpath,{p}")])
    #  The pinned environment's own compile and link flags name the
    #  firmware toolchains' headers, which hide the C library's from C++.
    env = {name: value for name, value in os.environ.items()
           if name not in ("NIX_CFLAGS_COMPILE", "NIX_LDFLAGS")}
    env.update({"NIX_ENFORCE_NO_NATIVE": "0", "LC_ALL": "C"})
    return flags, env


def build_reference(part: dict, out: Path, cc: str, cxx: str,
                    variant: tuple[str, dict] | None = None) -> tuple[Path, str]:
    """The part's reference program, or with VARIANT, a (name, description)
    pair from its `variants`, the same source built again with the
    variant's `compiler` (a command, such as clang, for a C reference) and
    its `flags` after the part's own."""
    spec = part["reference"]
    source = PARTS / spec["source"]
    require(source.is_file(), f"{source} is missing")
    if spec.get("language") == "rust":
        return build_cargo(spec, source, out / f"reference-{part['part']}")
    extra_sources = [PARTS / name for name in spec.get("sources", [])]
    for extra in extra_sources:
        require(extra.is_file(), f"{extra} is missing")
    attributes = list(spec.get("nix", []))
    compiler = cxx if spec.get("language") == "c++" else cc
    name, extra = variant or (None, {})
    compiler = extra.get("compiler", compiler)
    flags, env = reference_environment(attributes)
    #  A header from outside nixpkgs, such as klib's khash.h, is the file
    #  benchmarks.json pins by URL and SHA-256.
    flags += [f"-I{fetched_file(name).parent}" for name in spec.get("files", [])]
    image = out / (f"reference-{part['part']}" + (f"@{name}" if name else ""))
    command = [compiler, *FLAGS, *spec.get("flags", []), *extra.get("flags", []),
               str(source), *[str(p) for p in extra_sources], *flags,
               "-o", str(image), *spec.get("link", []), "-lm"]
    done = subprocess.run(command, capture_output=True, text=True, env=env)
    require(done.returncode == 0, f"{' '.join(command)}\n{done.stdout}{done.stderr}")
    return image, identity([compiler, "--version"], env)


# --- references in Rust ------------------------------------------------------

#  The release profile of a timed Rust reference, and of a size one: what
#  --optimize=speed and --optimize=size ask of refine.
CARGO_SPEED = 'opt-level = 3\ncodegen-units = 1\n'
CARGO_SIZE = 'opt-level = "s"\ncodegen-units = 1\nlto = true\npanic = "abort"\n'


def cargo_manifest(spec: dict, profile: str, default_features: bool = True) -> str:
    """The Cargo.toml of a reference crate: SPEC's `cargo` crates at their
    exact versions, without their default features but `std` unless
    DEFAULT_FEATURES."""
    lines = []
    for name, version in sorted(spec["cargo"].items()):
        lines.append(f'{name} = "={version}"' if default_features else
                     f'{name} = {{ version = "={version}", default-features = false,'
                     f' features = ["std"] }}')
    return ('[package]\nname = "program"\nversion = "0.0.0"\nedition = "2021"\n\n'
            "[dependencies]\n" + "\n".join(lines) + "\n\n[profile.release]\n" + profile)


def cargo_environment(spec: dict) -> dict:
    """nixpkgs' rustc and cargo first on the PATH, the crates cached where
    benchmarks.py keeps them, and code for this CPU, as -march=native."""
    bins = [path / "bin" for path in nix_paths(list(spec.get("nix", ["rustc", "cargo"])))
            if (path / "bin").is_dir()]
    env = {**os.environ, "LC_ALL": "C", "CARGO_HOME": str(cache_dir() / "cargo"),
           "RUSTFLAGS": "-C target-cpu=native"}
    env["PATH"] = os.pathsep.join([str(path) for path in bins] + [env.get("PATH", "")])
    return env


def build_cargo(spec: dict, source: Path, image: Path, profile: str = CARGO_SPEED,
                default_features: bool = True) -> tuple[Path, str]:
    """Build SOURCE as a crate with SPEC's crates from its pinned `lock`,
    which cargo checks the crates' checksums by and may not change, into
    IMAGE; and the compiler and crates it was built with."""
    lock = PARTS / spec["lock"]
    require(lock.is_file(), f"{lock} is missing: a Rust reference is built from its"
            " pinned Cargo.lock")
    crate = image.parent / f"{image.name}-crate"
    shutil.rmtree(crate, ignore_errors=True)
    (crate / "src").mkdir(parents=True)
    shutil.copy2(source, crate / "src/main.rs")
    shutil.copy2(lock, crate / "Cargo.lock")
    (crate / "Cargo.toml").write_text(cargo_manifest(spec, profile, default_features))
    env = cargo_environment(spec)
    command = ["cargo", "build", "-q", "--release", "--locked",
               "--manifest-path", str(crate / "Cargo.toml"),
               "--target-dir", str(crate / "target")]
    done = subprocess.run(command, capture_output=True, text=True, env=env)
    require(done.returncode == 0, f"{' '.join(command)}\n{done.stdout}{done.stderr}")
    shutil.copy2(crate / "target/release/program", image)
    crates = ", ".join(f"{name} {version}" for name, version in sorted(spec["cargo"].items()))
    return image, f"{identity(['rustc', '--version'], env)}; {crates}"


def further_references(part: dict, out: Path, cc: str, cxx: str) -> dict:
    """The images of PART's further reference programs, by name."""
    return {name: build_reference(dict(part=f"{part['part']}-{name}", reference=spec),
                                  out, cc, cxx)[0]
            for name, spec in part.get("references", {}).items()}


def second_references(op: dict) -> list[dict]:
    """An operation's further references: `second_reference`, one or a
    list, each answered by the reference program, by the image of the
    variant it names, or by the further program it names, as `OP@NAME`."""
    found = op.get("second_reference", [])
    return [found] if isinstance(found, dict) else list(found)


def small_disagreements(part: dict, landin: str, outputs: list[str]) -> list[str]:
    """Where the reference programs' runs at the small size, OUTPUTS, do not
    print exactly Landin's line, LANDIN, for each operation an `exact`
    comparison names: a line missing, printed twice or with another
    result.  A part asks for this with `small_agree`."""
    mine = {}
    for line in landin.splitlines():
        name, _, value = line.partition(" ")
        mine[name] = value.strip()
    theirs: dict[str, list[str]] = {}
    for output in outputs:
        for line in output.splitlines():
            name, _, value = line.partition(" ")
            theirs.setdefault(name, []).append(value.strip())
    found = []
    for op in part["operations"]:
        compared = [(op["name"], op.get("compare", "none"))]
        compared += [(second["name"], second.get("compare", "none"))
                     for second in second_references(op)]
        for asked, rule in compared:
            if rule != "exact":
                continue
            values = theirs.get(asked, [])
            if len(values) != 1:
                found.append(f"{asked}: {len(values)} lines at the small size")
            elif values[0] != mine.get(op["name"]):
                found.append(f"{asked}: {values[0]} at the small size, Landin"
                             f" {mine.get(op['name'])}")
    return found


def rust_sizes(part: dict, images: Path) -> dict:
    """The bytes of PART's Rust size program, with the crates' default
    features and without them, each run once first."""
    spec = part["reference"]
    sizes = {}
    for label, default_features in (("rust-lean", False), ("rust-default", True)):
        image, _ = build_cargo(spec, PARTS / part["size_program"], images / f"reference-{label}",
                               CARGO_SIZE, default_features)
        subprocess.run([image], check=True)
        sizes[label] = image_size(image)
    return sizes


def application_sizes(args, images, part):
    """Native size-only pairs. Execute each before counting allocated bytes."""
    sizes = {}
    if part in ("text", "regex"):
        builds = [("script-lean", "script_size.ldn", ["--option=lean=true"]),
                  ("script-default", "script_size.ldn", [])]
    else:
        builds = [("compress", "compress_size.ldn", [])]
        spec = dict(source="miniz.c", nix=["miniz"], link=["-lminiz"])
        reference, _ = build_reference(dict(part="miniz", reference=spec),
                                       images, args.cc, args.cxx)
        subprocess.run([reference], check=True)
        sizes["miniz"] = image_size(reference)
    for name, source, flags in builds:
        image = images / ("landin-" + name)
        subprocess.run([args.refine, "compile", "--optimize=size", "--library", ROOT,
                        *([f"--level={args.level}"] if args.level else []),
                        *flags, PARTS / source, "-o", image], check=True)
        subprocess.run([image], check=True)
        sizes[name] = image_size(image)
    return sizes


def check_refusal(args, images, identity):
    """Count real signature checks without instrumenting the timed image."""
    with tempfile.TemporaryDirectory(dir=images) as directory:
        overlay = Path(directory)
        curve = overlay / "core/curve25519"
        shutil.copytree(ROOT / "core", overlay / "core")
        (overlay / "platform").symlink_to(ROOT / "platform", target_is_directory=True)
        source = curve / "ed.ldn"
        lines = source.read_text().splitlines(keepends=True)
        starts = [i for i, line in enumerate(lines) if line.startswith("public ed_verify:")]
        require(len(starts) == 1, "expected one ed_verify definition for the refusal counter")
        lines.insert(starts[0] + 1, "    verify_calls += 1\n")
        source.write_text("".join(lines) + "\npublic mut verify_calls: usize = 0\n")
        probe = overlay / "refusal"
        subprocess.run([args.refine, "compile", "--optimize=speed", "--library", overlay,
                        *([f"--level={args.level}"] if args.level else []),
                        *[f"--option={v}" for v in args.option],
                        PARTS / "refusal.ldn", identity, "-o", probe], check=True)
        require(subprocess.run([probe]).returncode == 0,
                "expected malformed and zero signature checks for every truncated leaf,"
                " then one check for the complete path")


def application_images(args, images):
    """Build the three TLS references separately so wolfSSL ABIs never mix."""
    peer = (ROOT / "compiler/tests/tls/peer/peer.ldn").read_text()
    header, declarations = [], []
    for field in ("root", "leaf", "seed", "issued"):
        line = next(line for line in peer.splitlines()
                    if line.startswith(f"public {field}:"))
        value = line.split(" = ")[1]
        if field in ("issued", "leaf", "root"):
            declarations.append(line)
        if field == "issued":
            header.append(f"#define ISSUED {int(value)}")
            continue
        data = bytes(json.loads(value))
        if field == "seed":
            # DER PrivateKeyInfo wrapping the disposable Ed25519 seed.
            data = bytes.fromhex("302e020100300506032b657004220420") + data
            field = "key_der"
        header.append(f"static const unsigned char {field}[] = {{"
                      + ",".join(map(str, data)) + "};")
    (images / "identity.h").write_text("\n".join(header) + "\n")
    identity_source = images / "identity.ldn"
    identity_source.write_text("\n".join(declarations) + "\n")
    drivers = {}
    # Compile private routines in the same module as each driver.
    for stem, sources in (
        ("parse", [identity_source, *sorted((ROOT / "core/x509").glob("*.ldn"))]),
        ("records", [ROOT / "core/tls/records.ldn", ROOT / "core/tls/keys.ldn"]),
    ):
        image = images / ("landin-" + stem)
        command = [args.refine, "compile", "--optimize=speed", "--library", ROOT,
                   *([f"--level={args.level}"] if args.level else []),
                   *[f"--option={v}" for v in args.option],
                   PARTS / (stem + ".ldn"), *sources, "-o", image]
        subprocess.run(command, check=True)
        drivers[stem] = image
    refs = {}
    for label, source, package, link in (
        ("portable", "wolf.c", args.wolfssl_flake + "#wolfssl-portable", ["-lwolfssl"]),
        ("wolfssl", "wolf.c", args.wolfssl_flake + "#wolfssl", ["-lwolfssl"]),
        ("openssl", "openssl.c", "openssl", ["-lssl", "-lcrypto"]),
    ):
        spec = dict(source=source, nix=[package], link=link, flags=["-I", str(images)])
        refs[label], _ = build_reference(dict(part=label, reference=spec),
                                         images, args.cc, args.cxx)
    return drivers, refs


# --- corpora -----------------------------------------------------------------

#  The level zlib's default compression uses, at which each decoding
#  operation's stream is made: what a decoder meets most.
STREAM_LEVEL = 6


def corpus_file(part: dict, name: str) -> Path:
    """Corpus NAME of PART, fetched by the URL and SHA-256 of the part's
    `files`, bzip2-decompressed beside it and checked by its own SHA-256."""
    pin = part["corpora"][name]
    packed = fetched_file(pin["file"], PARTS / f"{part['part']}.json")
    plain = packed.parent / name
    if not plain.exists() or digest_of(plain) != pin["sha256"]:
        data = bz2.decompress(packed.read_bytes())
        found = hashlib.sha256(data).hexdigest()
        require(found == pin["sha256"], f"{packed} decompresses to SHA-256 {found},"
                f" not the pinned {pin['sha256']}")
        plain.write_bytes(data)
    require(plain.stat().st_size == pin["bytes"], f"{plain} is not {pin['bytes']} bytes")
    return plain


def corpus_inputs(part: dict, images: Path) -> tuple[dict, dict]:
    """Each corpus's file and the raw DEFLATE stream zlib makes of it at
    STREAM_LEVEL, written for this run, by name; and what the run records
    of them."""
    files, recorded = {}, {}
    for name in part.get("corpora", {}):
        plain = corpus_file(part, name)
        squeeze = zlib.compressobj(STREAM_LEVEL, zlib.DEFLATED, -15)
        data = squeeze.compress(plain.read_bytes()) + squeeze.flush()
        stream = images / f"{name}.deflate"
        stream.write_bytes(data)
        files[name] = (plain, stream)
        recorded[name] = {"bytes": plain.stat().st_size, "sha256": part["corpora"][name]["sha256"],
                          "stream_bytes": len(data),
                          "stream_sha256": hashlib.sha256(data).hexdigest(),
                          "stream": f"Python zlib {zlib.ZLIB_RUNTIME_VERSION} level {STREAM_LEVEL}, raw"}
    return files, recorded


def operation_files(op: dict, corpora: dict) -> list[str]:
    """The paths an operation's programs take after `OP REPS`."""
    if "corpus" not in op:
        return []
    plain, stream = corpora[op["corpus"]]
    return [str(plain)] + ([str(stream)] if op.get("stream") else [])


# --- running -----------------------------------------------------------------

#  What the system did for the last `run`: the user and system seconds and
#  the page faults of the run's process, read from the children's resource
#  usage around it, which counts the process `taskset` becomes.
last_usage: dict = {}


def run(image: Path, arguments: list[str], core: int | str | None, scratch: Path,
        env: dict | None = None, prefix: list[str] = ()) -> tuple[float, str]:
    """One run of a fresh copy of IMAGE: (wall seconds, standard output).
    PREFIX, such as strace's command, runs it."""
    fresh = Path(tempfile.mkdtemp(dir=scratch)) / image.name
    shutil.copy2(image, fresh)
    command = [*(["taskset", "-c", str(core)] if core is not None else []),
               *prefix, str(fresh), *arguments]
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()
    done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          stdin=subprocess.DEVNULL, timeout=RUN_LIMIT,
                          env=env or {**os.environ, "LC_ALL": "C"})
    seconds = time.perf_counter() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    last_usage.update(user=after.ru_utime - before.ru_utime,
                      system=after.ru_stime - before.ru_stime,
                      faults=(after.ru_minflt - before.ru_minflt
                              + after.ru_majflt - before.ru_majflt))
    shutil.rmtree(fresh.parent)
    require(done.returncode == 0, f"{image.name} {' '.join(arguments)} returned"
            f" {done.returncode}: {done.stderr[-400:]!r}")
    return seconds, done.stdout.decode(errors="replace")


# --- what the system does for an operation -----------------------------------

#  The system calls that give a process memory and take it back, which
#  strace counts for one run of `OP R` and one of `OP 0`.
MEMORY_CALLS = ("mmap", "munmap", "mremap", "brk")


def strace_program() -> str:
    """strace from the PATH, or nixpkgs' at flake.lock's revision."""
    found = shutil.which("strace")
    if found:
        return found
    #  The attribute's outputs include its manual, which holds no program.
    found = [path / "bin/strace" for path in nix_paths(["strace"])
             if (path / "bin/strace").exists()]
    require(found, "nixpkgs' strace has no bin/strace")
    return str(found[0])


def memory_calls(strace, image, operation, reps, core, scratch, env=None,
                 files: list[str] = ()) -> dict:
    """Each of MEMORY_CALLS' count in `OP REPS` less that in `OP 0`, over
    REPS: what one rep asks of the system."""
    counts = []
    for count in (reps, 0):
        report = Path(tempfile.mkdtemp(dir=scratch)) / "strace.txt"
        run(image, [operation, str(count), *files], core, scratch, env,
            [strace, "-f", "-qq", "--seccomp-bpf", "-c", "-U", "calls,name",
             "-e", "trace=" + ",".join(MEMORY_CALLS), "-o", str(report)])
        found = dict.fromkeys(MEMORY_CALLS, 0)
        for line in report.read_text().splitlines():
            fields = line.split()
            if len(fields) == 2 and fields[0].isdigit() and fields[1] in found:
                found[fields[1]] = int(fields[0])
        shutil.rmtree(report.parent)
        counts.append(found)
    return {name: round((counts[0][name] - counts[1][name]) / reps, 3)
            for name in MEMORY_CALLS}


def result_of(output: str, operation: str) -> str:
    for line in output.splitlines():
        name, _, value = line.partition(" ")
        if name == operation:
            return value.strip()
    raise Failure(f"no line for {operation} in {output[:200]!r}")


def agree(rule: str, landin: str, reference: str) -> bool | None:
    """Whether the two results agree by RULE; None when RULE is none."""
    if rule == "none" or reference == "-":
        return None
    if rule == "exact":
        #  The same number may be spelled `3145728.0` by one program and
        #  `3145728` by the other.
        try:
            return landin == reference or Decimal(landin) == Decimal(reference)
        except InvalidOperation:
            return False
    kind, _, bound = rule.partition(" ")
    if kind == "bound":
        #  Both results within the bound: errors against a third decoding,
        #  which differ between decoders by design.
        return Decimal(landin) <= Decimal(bound) and Decimal(reference) <= Decimal(bound)
    require(kind == "relative", f"unknown comparison {rule!r}")
    a, b = float(landin), float(reference)
    if a == b:
        return True
    return abs(a - b) <= float(bound) * max(abs(a), abs(b))


def cost(image, operation, reps, runs, core, scratch, env=None, files: list[str] = ()):
    """Median seconds of `OP REPS` and of `OP 0`, the output of the last, and
    what the system did a rep (`system_share`)."""
    full, empty = [], []
    usage = {reps: [], 0: []}
    output = ""
    for index in range(runs):
        order = ((reps, full), (0, empty)) if index % 2 == 0 else ((0, empty), (reps, full))
        for count, into in order:
            seconds, text = run(image, [operation, str(count), *files], core, scratch, env)
            into.append(seconds)
            usage[count].append(dict(last_usage))
            if count == reps:
                output = text
    return median(full), median(empty), output, system_share(usage, reps)


def system_share(usage: dict, reps: int) -> dict:
    """Page faults a rep, and the system's share of a rep's processor time,
    from the medians of the runs' resource usage at REPS and at 0."""
    def middle(count, key):
        return median([u[key] for u in usage[count]])
    faults = (middle(reps, "faults") - middle(0, "faults")) / reps
    system = middle(reps, "system") - middle(0, "system")
    spent = system + middle(reps, "user") - middle(0, "user")
    return {"faults": round(faults, 3),
            "system_share": None if spent <= 0 else round(max(0.0, system) / spent, 4)}


def calibrated(image, operation, seconds, core, scratch, files: list[str] = ()) -> int:
    """R such that `OP R` takes about SECONDS more than `OP 0`.  A rep
    whose cost is within the noise of the operation's setup is repeated
    more until the difference is a tenth of SECONDS, so that R is never
    taken from a difference of two noisy runs (a sparse matrix's setup of
    0.3 s once made one rep look free and R three million)."""
    reps = 1
    while True:
        full, empty, _, _ = cost(image, operation, reps, 1, core, scratch, files=files)
        spent = full - empty
        if spent >= seconds / 10 or reps >= 10_000_000:
            return max(1, min(10_000_000, math.ceil(reps * seconds / max(spent, 1e-9))))
        reps = min(10_000_000, reps * min(100, max(2, math.ceil(seconds / 10 / max(spent, 1e-9)))))


# --- pictures ----------------------------------------------------------------

def picture_inputs(part: dict, reference: Path, images: Path) -> tuple[Path | None, dict]:
    """The directory of the inputs PART's reference program makes of each
    picture, a file PART.json's `files` pin by URL and SHA-256, and what the
    run records of them: every made file's SHA-256.  The program runs with
    libjpeg-turbo's SIMD off, and its 8-bit RGB pixels must be the pinned
    ones, so every host times the same inputs."""
    pictures = part.get("pictures", {})
    if not pictures:
        return None, {}
    made = images / f"{part['part']}-inputs"
    shutil.rmtree(made, ignore_errors=True)
    made.mkdir()
    for stem, pin in pictures.items():
        try:
            source = fetched_file(pin["file"], PARTS / f"{part['part']}.json")
        except benchmarks.Failure as refused:
            #  A refused download is this run's failure, reported as one.
            raise Failure(str(refused)) from None
        except (OSError, http.client.HTTPException) as failed:
            #  An HTTP refusal (urllib's HTTPError), a network error or a
            #  timeout, all OSErrors but a broken response.
            url = part["files"][pin["file"]]["url"]
            raise Failure(f"could not fetch {url}: {failed}") from None
        done = subprocess.run([str(reference), "prepare", str(source), str(made), stem],
                              capture_output=True, text=True,
                              env={**os.environ, "LC_ALL": "C", "JSIMD_FORCENONE": "1"})
        require(done.returncode == 0, f"{reference.name} prepare {stem}: {done.stderr[-400:]}")
        rgb = made / f"{stem}-rgb.raw"
        found = digest_of(rgb)
        require(found == pin["rgb_sha256"], f"{source} decodes to pixels of SHA-256 {found},"
                f" not the pinned {pin['rgb_sha256']}")
    recorded = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                for path in sorted(made.iterdir())}
    return made, recorded


def image_files(op: dict, part: dict, pictures: Path | None) -> list[str]:
    """The paths an operation's programs take after `OP REPS`: its `files`,
    one group a picture in PART.json's order, each `{stem}` the picture's
    name, in the directory `picture_inputs` made."""
    if "files" not in op:
        return []
    require(pictures is not None, f"{op['name']} names files but its part has no pictures")
    return [str(pictures / pattern.format(stem=stem)) for stem in part["pictures"]
            for pattern in op["files"]]


def libraries(part: dict) -> list[str]:
    """The nixpkgs packages, by name and version, PART's reference links."""
    found = set()
    for path in nix_paths(list(part["reference"].get("nix", []))):
        name = path.name.split("-", 1)[1]
        for output in ("-bin", "-dev", "-doc", "-man", "-out"):
            name = name.removesuffix(output)
        found.add(name)
    return sorted(found)


APPLICATION_GROUPS = {
    "wire": {"compression": ("deflate-", "gzip-", "crc32", "adler32")},
    "text": {"scripts": ("regex-script", "unicode-script-")},
    "crypto": {"x509": ("x509-",), "tls": ("tls-",)},
}


def run_command(args) -> int:
    out = Path(args.output).resolve()
    images = out / "images"
    images.mkdir(parents=True, exist_ok=True)
    scratch = out / "runs"
    scratch.mkdir(exist_ok=True)
    results = {"schema": 1, "host": host(), "core": args.core,
               "refine": identity([str(args.refine), "--version"]),
               "built_from": built_from(args.refine),
               "level": args.level or "default", "options": args.option,
               "runs": args.runs, "seconds": args.seconds, "parts": {}}
    differ = []
    #  The memory calls are counted apart from the timed runs, under strace,
    #  which slows the runs it traces.
    strace = None if args.no_calls else strace_program()
    for part in parts(args.part):
        name = part["part"]
        print(f"{name}: building", flush=True)
        landin = build_landin(args.refine, part, images, args.level, args.option)
        reference, compiler = build_reference(part, images, args.cc, args.cxx)
        variants = {}
        for label, description in part["reference"].get("variants", {}).items():
            variants[label] = build_reference(part, images, args.cc, args.cxx,
                                              (label, description))
        env = {**os.environ, "LC_ALL": "C", **part["reference"].get("env", {})}
        fixture = FIXTURES / part["fixture"]
        meta = fixture_meta.read(fixture)
        _, checked = run(landin, [], args.core, scratch)
        expected = meta.run_expected(fixture)
        require(expected is None or checked.encode() == expected,
                f"{landin.name}'s output differs from its fixture's oracle")
        entry = {"fixture": part["fixture"], "reference": part["reference"]["source"],
                 "compiler": compiler, "image": image_size(landin), "operations": {}}
        if variants:
            entry["variant_compilers"] = {label: found[1] for label, found in variants.items()}
        corpora, recorded = corpus_inputs(part, images)
        if recorded:
            entry["corpora"] = recorded
            #  Each encoder's length for each file, Landin's fixed codes
            #  beside the references' levels.
            entry["compressed_bytes"] = {}
            for corpus, (plain, _) in corpora.items():
                lengths = {}
                for image in (landin, reference):
                    output = subprocess.check_output([image, "deflate-size", str(plain)], text=True)
                    for line in output.splitlines():
                        key, value = line.split()
                        lengths[key] = int(value)
                entry["compressed_bytes"][corpus] = lengths
        if name in ("wire", "text", "regex") and not args.only:
            entry["sizes"] = application_sizes(args, images, name)
            if "size_program" in part:
                entry["sizes"].update(rust_sizes(part, images))
            if name == "wire":
                lengths = {}
                for label, image in (("landin", landin), ("zlib", reference)):
                    output = subprocess.check_output([image, "deflate-size"], text=True)
                    for line in output.splitlines():
                        key, value = line.split()
                        lengths[label + "-" + key] = int(value)
                entry["compressed_bytes"] = lengths
        pictures, made = picture_inputs(part, reference, images)
        if made:
            entry["inputs"] = made
            entry["libraries"] = libraries(part)
        main_image, main_reference = landin, reference
        further = further_references(part, images, args.cc, args.cxx)
        if part.get("small_agree"):
            #  Every reference at the small size, against the oracle Landin
            #  just matched, so a slip in one program's small input shows.
            outputs = [run(image, [], args.core, scratch, env)[1]
                       for image in (reference, *further.values())]
            wrong = small_disagreements(part, checked, outputs)
            require(not wrong, "the references differ from Landin at the small size:\n"
                    + "\n".join(wrong))
        if further:
            entry["further_references"] = {
                label: identity([args.cxx if spec.get("language") == "c++" else args.cc,
                                 "--version"], env)
                for label, spec in part["references"].items()}
        applications = None
        for op in part["operations"]:
            operation = op["name"]
            if args.only and operation not in args.only:
                continue
            landin = main_image
            reference = main_reference
            if op.get("application"):
                if applications is None:
                    applications = application_images(args, images)
                    records, references = applications
                    entry["connected_pair_bytes"] = {
                        label: int(result_of(subprocess.check_output(
                            [image, "tls-memory", "1"], text=True), "tls-memory"))
                        for label, image in {"landin": records["records"], **references}.items()}
                drivers, refs = applications
                if operation == "x509-parse":
                    landin = drivers["parse"]
                elif operation in ("tls-aes", "tls-chacha", "tls-small"):
                    landin = drivers["records"]
            if operation == "x509-malformed":
                check_refusal(args, images, images / "identity.ldn")
                print("  truncated leaves: 0 signature checks, complete path: 1", flush=True)
            #  R from Landin's own cost of one rep, so that `OP R` takes
            #  about --seconds; both sides run the same R.
            files = operation_files(op, corpora) + image_files(op, part, pictures)
            reps = args.reps or calibrated(landin, operation, args.seconds,
                                           args.core, scratch, files)
            full, empty, output, system = cost(landin, operation, reps, args.runs,
                                               args.core, scratch, files=files)
            mine = {"seconds": round(full, 6), "setup": round(empty, 6),
                    "per_rep": (full - empty) / reps,
                    "result": result_of(output, operation), **system}
            if strace:
                mine["calls"] = memory_calls(strace, landin, operation, reps,
                                             args.core, scratch, files=files)
            #  An operation may have a second reference, PCRE2 beside RE2,
            #  which the reference program answers as `OP@NAME`.
            #  A further reference may be another program of the part's.
            compared = [(operation, op.get("reference"), op.get("compare", "none"), None, None)]
            for second in second_references(op):
                compared.append((second["name"], second.get("reference"),
                                 second.get("compare", "none"), second.get("program"),
                                 second.get("variant")))
            if op.get("application"):
                compared.extend([(operation + "@wolfssl", "wolfSSL dispatched", "exact", None, None),
                                 (operation + "@openssl", "OpenSSL", "exact", None, None)])
            for asked, described, rule, program, variant in compared:
                if program:
                    reference = further[program]
                elif variant is not None:
                    reference = variants[variant][0]
                else:
                    reference = main_reference
                if op.get("application"):
                    reference = refs[asked.partition("@")[2] or "portable"]
                full, empty, output, system = cost(reference, asked, reps, args.runs,
                                                   args.core, scratch, env, files)
                theirs = {"seconds": round(full, 6), "setup": round(empty, 6),
                          "per_rep": (full - empty) / reps,
                          "result": result_of(output, asked), **system}
                if strace and theirs["result"] != "-":
                    theirs["calls"] = memory_calls(strace, reference, asked, reps,
                                                   args.core, scratch, env, files)
                agreed = agree(rule, mine["result"], theirs["result"])
                no_reference = theirs["result"] == "-"
                ratio = (None if no_reference or theirs["per_rep"] <= 0
                         else mine["per_rep"] / theirs["per_rep"])
                entry["operations"][asked] = {
                    "module": op.get("module"), "stated": op.get("stated"),
                    "reference": described, "reps": reps, "landin": mine,
                    "reference_run": None if no_reference else theirs,
                    "agree": agreed, "ratio": None if ratio is None else round(ratio, 4)}
                if op.get("against") and asked == operation:
                    entry["operations"][asked]["against"] = op["against"]
                print(f"  {asked}: {reps} reps, Landin {mine['per_rep'] * 1e6:.2f} us"
                      + ("" if ratio is None else
                         f", reference {theirs['per_rep'] * 1e6:.2f} us,"
                         f" ratio {ratio:.2f}")
                      + ("" if agreed in (None, True) else ", RESULTS DIFFER"), flush=True)
                if agreed is False:
                    differ.append(f"{asked}: Landin printed {mine['result']} and the"
                                  f" reference {theirs['result']}, beyond {rule}")
        # Keep each new group out of the corresponding historical mean.
        for group, prefixes in APPLICATION_GROUPS.get(name, {}).items():
            operations = entry["operations"]
            selected = [k for k in operations if k.startswith(prefixes)]
            if selected:
                results["parts"][group] = {
                    "fixture": part["fixture"], "compiler": compiler,
                    "operations": {k: operations.pop(k) for k in selected}}
        results["parts"][name] = entry
        (out / "results.json").write_text(json.dumps(results, indent=1) + "\n")
    (out / "report.md").write_text(report([results]))
    print(f"wrote {out / 'results.json'} and {out / 'report.md'}")
    #  A pair whose results disagree is timed and kept, and fails the run.
    for line in differ:
        print("DIFFER " + line, file=sys.stderr)
    return 1 if differ else 0


# --- the ranked list ---------------------------------------------------------

def microseconds(seconds: float) -> str:
    value = seconds * 1e6
    return f"{value:,.0f}" if value >= 100 else f"{value:.3g}"


def built_from(refine) -> dict | None:
    """The commit, dirtiness and source digest REFINE says it was built
    from, so a run names the tree it timed; `--version` shows only a
    shortened revision, or a digest outside a checkout."""
    found = refine_revision.binary_identity(str(refine))
    if found is None:
        return None
    revision, digest, dirty = found
    return {"revision": revision, "source_digest": digest, "dirty": dirty}


def origin(run: dict) -> str:
    """The commit the run's refine was built from, when it was recorded."""
    found = run.get("built_from")
    if not found or found["revision"] in (None, "unknown"):
        return ""
    return f", built from {found['revision']}" + (" with edits" if found["dirty"] else "")


def built(run: dict) -> str:
    """How the Landin side was built, when not at refine's default level with
    the library's defaults.  A run from before `--level` was the baseline's,
    and so was an x86-64 run at the default before 2026-12-08, when
    x86-64-v3 became the default (D5154)."""
    words = []
    if run.get("level", "default") != "default":
        words.append(f"at {run['level']}")
    words += [f"--option={option}" for option in run.get("options", [])]
    return f", Landin built {' '.join(words)}" if words else ""


def part_means(runs):
    """Use only the primary comparison for the mean of a part."""
    rows = ["| part | " + " | ".join(r["host"]["cpu"] for r in runs) + " |",
            "|---|" + "---:|" * len(runs)]
    for name in sorted(set().union(*(r["parts"] for r in runs))):
        cells = []
        for run in runs:
            operations = run["parts"].get(name, {}).get("operations", {})
            ratios = [v["ratio"] for key, v in operations.items()
                      if "@" not in key and v.get("agree") is not False
                      and v.get("ratio") and v["ratio"] > 0]
            cells.append(f"{math.exp(sum(map(math.log, ratios)) / len(ratios)):.2f}×"
                         if ratios else "—")
        rows.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def cell(text) -> str:
    """TEXT in a Markdown table cell: a pattern's alternation `|` escaped."""
    return (text or "").replace("|", "\\|")


def report(runs: list[dict]) -> str:
    """Each part's operations ranked by their multiple of the reference's
    time on the first run, the other runs' multiples beside it."""
    first = runs[0]
    lines = ["| part | operation | stated size | Landin µs | reference | reference µs |"
             + "".join(f" × ({r['host']['cpu']}) |" for r in runs),
             "|---|---|---|---:|---|---:|" + "---:|" * len(runs)]
    ranked = []
    for name, part in first["parts"].items():
        for operation, figure in part["operations"].items():
            ranked.append((name, operation, figure))
    ranked.sort(key=lambda item: (item[0], -(item[2]["ratio"] or 0)))
    for name, operation, figure in ranked:
        multiples = []
        for other in runs:
            found = other["parts"].get(name, {}).get("operations", {}).get(operation)
            multiples.append("—" if not found or found["ratio"] is None
                             else f"{found['ratio']:.2f}")
        reference = figure["reference_run"]
        lines.append(f"| {name} | `{operation}` | {cell(figure['stated'])} |"
                     f" {microseconds(figure['landin']['per_rep'])} |"
                     f" {cell(figure['reference'])} |"
                     f" {'—' if reference is None else microseconds(reference['per_rep'])} |"
                     + "".join(f" {m} |" for m in multiples))
    hosts = "\n".join(f"- {r['host']['cpu']}, {r['host']['system']}, core {r['core']},"
                      f" {r['runs']} runs a side; {r['refine']}{origin(r)}{built(r)}" for r in runs)
    return ("# The library's operations against their references\n\n"
            "Written by `scripts/library_costs.py report`. A multiple is Landin's"
            " time for one operation over the reference's, on one core.\n\n"
            f"{hosts}\n\nGeometric means of positive primary ratios by part\n\n"
            + part_means(runs) + "\n\n" + "\n".join(lines) + "\n"
            + landin_report(runs) + system_report(first, ranked))


def landin_report(runs: list[dict]) -> str:
    """Each operation that names another of its part's as `against`:
    Landin's time for it over Landin's for the other, such as a strided
    view's read over the same read of a plain slice.  Empty when none."""
    lines = []
    for name, part in runs[0]["parts"].items():
        for operation, figure in part["operations"].items():
            other = figure.get("against")
            if not other:
                continue
            cells = []
            for run in runs:
                found = run["parts"].get(name, {}).get("operations", {})
                mine, theirs = found.get(operation), found.get(other)
                cells.append("—" if not mine or not theirs
                             or theirs["landin"]["per_rep"] <= 0
                             else f"{mine['landin']['per_rep'] / theirs['landin']['per_rep']:.2f}")
            lines.append(f"| {name} | `{operation}` | `{other}` | " + " | ".join(cells) + " |")
    if not lines:
        return ""
    return ("\n## Landin against Landin\n\n"
            "Landin's time for an operation over Landin's for another of its part's"
            " on the same inputs.\n\n"
            "| part | operation | against |" + "".join(f" × ({r['host']['cpu']}) |" for r in runs)
            + "\n|---|---|---|" + "---:|" * len(runs) + "\n" + "\n".join(lines) + "\n")


def per_rep(value) -> str:
    """A figure a rep; one below zero is the noise of two runs' difference."""
    if value is None:
        return "—"
    return "0" if value < 0.0005 else f"{value:.3g}"


def system_report(run: dict, ranked: list) -> str:
    """What the system did for each operation of RUN, a rep at a time: the
    mappings made and given back, the page faults and the system's share of
    the processor time, Landin's and the reference's, in RANKED's order.
    Empty for a run from before they were counted."""
    if not any("faults" in figure["landin"] for _, _, figure in ranked):
        return ""
    lines = ["| part | operation | mmap | munmap | mremap | faults | system |"
             " ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |",
             "|---|---|" + "---:|" * 10]
    for name, operation, figure in ranked:
        cells = []
        for side, keys in ((figure["landin"], ("mmap", "munmap", "mremap")),
                           (figure["reference_run"], ("mmap", "munmap", "brk"))):
            calls = (side or {}).get("calls", {})
            cells += [per_rep(calls.get(key)) for key in keys]
            cells.append(per_rep((side or {}).get("faults")))
            share = (side or {}).get("system_share")
            cells.append("—" if share is None else f"{share:.0%}")
        lines.append(f"| {name} | `{operation}` | " + " | ".join(cells) + " |")
    return ("\n## What the system does a rep\n\n"
            "On the first run: each operation's memory calls a rep, counted under"
            " strace in `OP R` less `OP 0`; its page faults a rep and the system's"
            " share of its processor time, from the timed runs' resource usage;"
            " Landin's and then the reference's.\n\n" + "\n".join(lines) + "\n")


def report_command(args) -> int:
    runs = [json.loads((Path(d) / "results.json").read_text()) for d in args.directories]
    text = report(runs)
    if args.output:
        Path(args.output).write_text(text)
    else:
        sys.stdout.write(text)
    return 0


DENSE = ("multiply", "solve_triangular", "factor_lu", "factor_cholesky", "factor_qr")


def dense_results(samples):
    """Serial and four-participant medians of the same operations in ns."""
    rows = {name: [] for name in DENSE}
    for sample in samples:
        lines = sample.splitlines()
        require(len(lines) == len(DENSE), "incomplete dense timing")
        for name, line in zip(DENSE, lines):
            fields = line.split()
            require(len(fields) == 2 and all(x.isascii() and x.isdigit() and int(x) > 0
                                             for x in fields), f"bad {name} timing: {line}")
            rows[name].append(list(map(int, fields)))
    results = {}
    for name, pairs in rows.items():
        serial, threaded = map(median, zip(*pairs))
        results[name] = dict(order=512 if name == "solve_triangular" else 1536,
                             samples_ns=pairs, serial_ns=serial, threaded_ns=threaded,
                             speedup=serial / threaded)
    return results


def dense_command(args):
    require(args.runs > 0, "dense needs at least one run")
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    image = out / "dense"
    command = [str(args.refine.resolve()), "compile", "--optimize=speed",
               "--library", str(ROOT), str(ROOT / "compiler/tests/dense/threaded.ldn"),
               "-o", str(image)]
    require(subprocess.run(command).returncode == 0, "dense build failed")
    samples = [run(image, ["reverse"] if i % 2 else [], args.cores, out)[1]
               for i in range(args.runs)]
    results = dense_results(samples)
    data = dict(host=host(), cores=args.cores, participants=4, operations=results,
                refine=identity([str(args.refine), "--version"]))
    (out / "results.json").write_text(json.dumps(data, indent=2) + "\n")
    for name, row in results.items():
        print(f"{name} {row['order']}: {row['serial_ns'] / 1e6:.3f} ms serial,"
              f" {row['threaded_ns'] / 1e6:.3f} ms threaded, {row['speedup']:.2f}x")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("run", help="build and time every part's operations")
    lane_refine.argument(one)
    one.add_argument("--output", required=True)
    one.add_argument("--core", type=int, help="the core every run is pinned to")
    one.add_argument("--wolfssl-flake", default="nix-packages",
                     help="flake providing wolfssl and wolfssl-portable")
    one.add_argument("--part", action="append", default=[])
    one.add_argument("--only", action="append", default=[], help="an operation's name")
    one.add_argument("--runs", type=int, default=5)
    one.add_argument("--seconds", type=float, default=0.3,
                     help="about how long one `OP R` run takes (default 0.3)")
    one.add_argument("--reps", type=int, default=0,
                     help="run every operation at this R rather than calibrating one")
    one.add_argument("--level", help="the CPU feature level refine builds the Landin"
                     " programs at (default refine's, x86-64-v3 on x86-64)")
    one.add_argument("--option", action="append", default=[], metavar="NAME=VALUE",
                     help="a build option for the Landin programs, as refine's --option")
    one.add_argument("--no-calls", action="store_true",
                     help="count no system calls under strace")
    one.add_argument("--cc", default="gcc")
    one.add_argument("--cxx", default="g++")
    two = sub.add_parser("report", help="write the ranked list from result directories")
    two.add_argument("directories", nargs="+")
    two.add_argument("--output")
    dense = sub.add_parser("dense", help="compare serial and threaded dense operations")
    lane_refine.argument(dense)
    dense.add_argument("--cores", required=True, help="taskset CPU list for both calls")
    dense.add_argument("--runs", type=int, default=5)
    dense.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "dense":
            return dense_command(args)
        return run_command(args) if args.command == "run" else report_command(args)
    except (Failure, subprocess.TimeoutExpired, subprocess.CalledProcessError) as error:
        print(f"library_costs.py: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
