"""Run checked plans through the Landin host, with Ada and filesystem oracles."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import assembler_sites_cases
import esp_cases
import linked_firmware_cases
from files_cases import PLATFORM, ROOT, require
from response_cases import compare_responses
from toolchain_cases import Request, decode, half, replace

SOURCE = ROOT / 'compiler/landin'
NAMES = ['landin_publication_open', 'landin_publication_step']
FIXTURE = ROOT / 'compiler/tests/fixtures/runtime/constant-return-exits-with-its-code/main.ldn'


def build(refine, out):
    def cc(*args):
        subprocess.run(['cc', '-O2', '-c', *args], cwd=out, check=True)

    def ada(name, *args):
        subprocess.run(['gprbuild', '-p', '-P', 'compiler/landin/reference.gpr',
                        name + '.adb', *args], cwd=ROOT, check=True,
                       env=os.environ | {'REFERENCE_OUTPUT': str(out / 'reference')})
        return out / 'reference' / name

    inject = SOURCE / 'link_probe/inject.c'
    cc(inject, '-DADA', '-o', 'ada_faults.o')
    reference = ada('publication_reference', '-largs', out / 'ada_faults.o',
                    '-llandin', *('-Wl,--wrap=' + name for name in NAMES))
    oracle = ada('toolchain_reference')
    sources = [PLATFORM / f'landin_{name}.c' for name in
               ('file_identity', 'format_replace', 'executable', 'publication',
                'tool_process', 'channel', 'resource_usage')]
    cc(*sources, *(f'-D{name}=real_{name}' for name in NAMES))
    cc(inject)
    subprocess.run(['ar', 'rcs', 'libhostfiles.a', 'inject.o',
                    *(s.with_suffix('.o').name for s in sources)], cwd=out, check=True)
    programs = []
    for mode in ('none', 'size', 'speed'):
        for name in ('link', 'assembler_sites', 'responses', 'linked_firmware'):
            exe = out / (name + '-' + mode)
            subprocess.run([refine, 'compile', '--root=.', '--library=.', '--link=libc',
                            '--optimize=' + mode, '-L', out, f'compiler/landin/{name}_probe',
                            '-o', exe], cwd=ROOT, check=True, timeout=300)
            if name == 'link':
                programs.append(exe)
            elif name == 'linked_firmware':
                linked_firmware_cases.compare([exe])
            elif name == 'responses':
                compare_responses(refine, exe, out)
            else:
                work = out / ('sites-' + mode)
                work.mkdir()
                assembler_sites_cases.compare(refine, exe, work)
        print(mode, 'response and assembler comparisons passed', flush=True)
    return programs, reference, oracle


def invoke(program, r, work, extra=b'', env=None, status=0):
    result = subprocess.run([program], cwd=work, input=r.encode() + extra, capture_output=True,
                            timeout=90, env=env)
    require(result.returncode == status and result.stderr == (b'refine: cancelled by signal 15\n' if status == 143 else b''),
            (r, program.name, result.returncode, result.stdout[:1000], result.stderr))
    require(not list(work.glob('.refine-publication-*')), ('stage leaked', r))
    return result.stdout


def plans(oracle, r):
    raw = subprocess.check_output([oracle], input=half(1) + r.encode(), timeout=20)
    return next(decode(raw, [r]))


def hosted(refine, programs, oracle, out, arch, policy):
    windows = policy in ('mingw', 'msvc')
    target = ('windows-' if windows else 'linux-') + arch
    work = out / (target + '-' + policy)
    work.mkdir()
    level = {'x86-64': 'x86-64-v3', 'arm64': 'armv8-a', 'rv64': 'rv64gc'}
    r = Request(target, level[arch], assembly=str(work / 'source.s'), output='program',
                static=policy == 'static', native=arch == 'x86-64' and not windows)
    env = os.environ.copy()
    if windows:
        r = replace(r, libraries=('synchronization', 'bcrypt', 'kernel32'))
        if policy == 'msvc':
            cpu = 'x86_64' if arch == 'x86-64' else 'aarch64'
            driver = work / (cpu + '-pc-windows-msvc-clang')
            driver.symlink_to(shutil.which('clang-19'))
            for name in r.libraries:
                archive = subprocess.check_output([cpu + '-w64-mingw32-clang',
                                                   f'-print-file-name=lib{name}.a'], text=True).strip()
                shutil.copyfile(archive, work / (name + '.lib'))
            env['LIB'] = str(work)
            r = replace(r, driver=str(driver), linker='lld')
    subprocess.run([refine, 'compile', '--target=' + target, '--library=.', '--emit=asm',
                    *([] if windows else ['--link=' + policy]), FIXTURE, '-o', r.assembly],
                   check=True, cwd=ROOT, timeout=90)
    drivers, _, settings, images, _, _, args, _ = plans(oracle, r)
    child = env | dict(s.decode().split('=', 1) for s in settings)
    subprocess.run([drivers[0], *args], env=child, cwd=work, check=True, timeout=90)
    (work / images[0].decode()).rename(work / 'ada')
    for exe in programs:
        (work / r.output).write_bytes(b'old')
        invoke(exe, r, work, env=env)
        product = (work / r.output).rename(work / exe.name)
        require(product.read_bytes() == (work / 'ada').read_bytes(), (target, policy, exe))
        if not windows:
            emulator = {'rv64': ['qemu-riscv64'], 'arm64': ['qemu-aarch64'], 'x86-64': []}
            result = subprocess.run([*emulator[arch], product], capture_output=True, timeout=30)
            require((result.returncode, result.stdout, result.stderr) == (42, b'', b''), result)
    print(target, policy, 'matched', flush=True)


def firmware(refine, programs, out, target, level, module, hard=False):
    work = out / level
    (work / 'app').mkdir(parents=True)
    (work / 'app/main.ldn').write_text(
        f'import {module}\nmut count: u32 = 1\nstart: () -> none = count += 1 end start\n')
    r = Request(target, level, assembly=str(work / 'core.elf.s'), output='core.elf', hard=hard)
    command = [refine, 'compile', '--root=.', '--root=' + str(ROOT / 'devices'),
               '--library=' + str(ROOT), '--keep-asm', '--firmware-entry=start',
               '--target=' + target, '--level=' + level, 'app', '-o', r.output]
    subprocess.run(command, cwd=work, check=True, timeout=90)
    extra = b''
    products = ['core.elf', 'core.elf.o', 'core.elf.map', 'core.elf.ld']
    if target == 'xtensa':
        extra = b'\1' + esp_cases.profile(module.split('/')[-1])
        products.append('core.elf.bin')
    shutil.copyfile(work / 'core.elf.ld', work / 'derived.ld')
    for name in ['ada', *(exe.name for exe in programs)]:
        if name != 'ada':
            invoke(work.parent / name, r, work, extra)
        (work / name).mkdir()
        for product in products:
            path = (work / product).rename(work / name / product)
            require(path.read_bytes() == (work / 'ada' / product).read_bytes(), (level, name, product))
    print(level, 'matched', products, flush=True)


def debug_windows(refine, programs, out):
    work = out / 'windows-debug'
    work.mkdir()
    r = Request('windows-x86-64', 'x86-64-v3', assembly=str(work / 'program.s'),
                directory=str(ROOT), debug=True, libraries=('synchronization', 'bcrypt', 'kernel32'))
    subprocess.run([refine, 'compile', '--library=.', '--target=' + r.target, '--debug=full',
                    '--keep-asm', FIXTURE, '-o', work / r.output], cwd=ROOT, check=True, timeout=90)
    for name in ('program', 'program.pdb'):
        (work / name).rename(work / ('ada-' + name))
    for exe in programs:
        invoke(exe, r, work)
        for name in ('program', 'program.pdb'):
            require((work / name).read_bytes() == (work / ('ada-' + name)).read_bytes(), (exe, name))
        require(not (work / 'program.exe').exists() and not (work / 'program.o').exists(), exe)
    print('MinGW executable and PDB matched the Ada driver', flush=True)


def links(refine, programs, oracle, out):
    debug_windows(refine, programs, out)
    for arch in ('x86-64', 'arm64', 'rv64'):
        for policy in ('static', 'libc'):
            hosted(refine, programs, oracle, out, arch, policy)
        if arch != 'rv64':
            for policy in ('mingw', 'msvc'):
                hosted(refine, programs, oracle, out, arch, policy)
    firmware(refine, programs, out, 'cortex-m0', 'armv6-m', 'platform/cortex_m/reference')
    firmware(refine, programs, out, 'cortex-m0', 'armv7e-m', 'descriptions/stm32h753', hard=True)
    firmware(refine, programs, out, 'rv32', 'rv32imac', 'platform/riscv/reference')
    for chip in ('esp32', 'esp32s3'):
        firmware(refine, programs, out, 'xtensa', 'xtensa-' + chip, 'descriptions/' + chip)


def fake_link(work):
    (work / 'program.s').write_bytes(b'nop\n')
    (work / 'derived.ld').write_bytes(b'script')
    driver = work / 'driver'
    driver.write_text(f'#!{sys.executable}\n' + """
from pathlib import Path
import os, signal, sys
args = sys.argv[1:]
dest = Path(args[args.index('-o') + 1])
phase = 'assembly' if '-c' in args else 'link'
mode = os.getenv('TOOL_FAULT', '')
if mode != phase + '-absent':
    dest.write_bytes(b'new')
if mode == phase + '-fail':
    print('tool rejected the request', file=sys.stderr)
    sys.exit(17)
if mode == phase + '-cancel':
    os.kill(os.getppid(), signal.SIGTERM)
if phase == 'link' and mode == 'race':
    (Path(__file__).parent / 'program').write_bytes(b'another writer')
if phase == 'link' and mode != 'map-absent':
    Path(str(dest) + '.map').write_bytes(b'new')
""")
    driver.chmod(0o700)
    return Request('cortex-m0', 'armv6-m', driver=str(driver), assembly=str(work / 'program.s'))


def publication(programs, reference, out):
    """Drive the same four native handles through both transaction policies."""
    names = ['program', 'program.o', 'program.ld', 'program.map']
    with tempfile.TemporaryDirectory(dir=out) as name:
        work = Path(name)
        r = fake_link(work)
        faults = [''] + [f'{kind}{phase}.{i}' for kind in ('f', 'c')
                         for phase in (5, 0, 1, 2) for i in range(1, 5)]
        for fault in faults:
            # Before the first reservation neither caller holds a resource.
            status = 143 if fault == 'c5.1' else int(bool(fault))
            for exe in [reference, *programs]:
                for n in names:
                    (work / n).write_bytes(b'old')
                    (work / n).chmod(0o640)
                before = {n: (work / n).stat() for n in names}
                env = os.environ | {'PROBE_FAULT': fault}
                if exe == reference:
                    result = subprocess.run([exe, *names], cwd=work, env=env, capture_output=True,
                                            timeout=15)
                    require(result.returncode == status, (fault, result))
                    transcript = result.stdout
                else:
                    transcript = invoke(exe, r, work, env=env, status=status)
                (out / f'{exe.name}.{fault}.log').write_bytes(transcript)
                if fault.startswith('f'):
                    require(b'injected refusal ' + fault[1:].encode() in transcript, (fault, transcript))
                for n in names:
                    path = work / n
                    value = b'old' if fault else (b'script' if n == 'program.ld' else b'new')
                    require(path.read_bytes() == value, (exe, fault, path))
                    if fault:
                        st = path.stat()
                        require((st.st_ino, st.st_mode) == (before[n].st_ino, before[n].st_mode),
                                (exe, fault, n, 'prior identity or mode changed'))
                require(sorted(os.listdir(work)) == sorted([*names, 'program.s', 'derived.ld', 'driver']),
                        (exe, fault, 'leak', os.listdir(work)))
        for fault in ('assembly-fail', 'link-fail', 'assembly-cancel', 'link-cancel',
                      'assembly-absent', 'link-absent', 'map-absent'):
            for exe in programs:
                for n in names:
                    (work / n).unlink(missing_ok=True)
                (work / 'program.o').write_bytes(b'old')
                transcript = invoke(exe, r, work, env=os.environ | {'TOOL_FAULT': fault}, status=1)
                if fault.endswith('fail'):
                    require(b'tool rejected the request' in transcript and b'\x11' in transcript,
                            (exe, fault, transcript))
                require((work / 'program.o').read_bytes() == b'old' and
                        not any((work / n).exists() for n in names if n != 'program.o'), fault)
        for exe in programs:
            (work / 'program').write_bytes(b'old')
            invoke(exe, r, work, env=os.environ | {'TOOL_FAULT': 'race'}, status=1)
            require((work / 'program').read_bytes() == b'another writer', exe)
            require((work / 'program.o').read_bytes() == b'old', exe)
        # MinGW may have written the .exe even on a failed link.
        windows = replace(r, target='windows-x86-64', level='x86-64-v3')
        for exe in programs:
            (work / 'program').write_bytes(b'old')
            transcript = invoke(exe, windows, work, env=os.environ | {'TOOL_FAULT': 'link-fail'}, status=1)
            require(b'tool rejected the request' in transcript and
                    (work / 'program').read_bytes() == b'old' and not (work / 'program.exe').exists(), exe)
        print('four outputs: 33 paired transactions and eight tool faults and a concurrent edit passed', flush=True)


def cleanup(programs, reference, out):
    # A refused finish after installation must leave the entire new
    # generation in place, with evidence of the prior one for recovery.
    names = ['program', 'program.o', 'program.ld', 'program.map']
    for index in range(1, 5):
        fault = f'f4.{index}'
        for exe in [reference, *programs]:
            with tempfile.TemporaryDirectory(dir=out) as name:
                root = Path(name)
                for n in names:
                    (root / n).write_bytes(b'old')
                r = fake_link(root)
                command = [exe, *names] if exe == reference else [exe]
                result = subprocess.run(command, input=r.encode(), cwd=root, capture_output=True,
                                        env=os.environ | {'PROBE_FAULT': fault}, timeout=15)
                require(result.returncode == 1 and b'injected refusal' in result.stdout, (fault, result))
                if exe != reference:
                    require(result.stdout.startswith(b'publish\0\0\0\0\1'), (fault, result.stdout))
                for n in names:
                    expected = b'script' if n == 'program.ld' else b'new'
                    require((root / n).read_bytes() == expected, (fault, exe, n))
                stage, = root.glob('.refine-publication-*')
                old, = (stage / 'recovery').glob('.previous-*')
                require(old.read_bytes() == b'old', (fault, exe, old))
    print('four retained-prior comparisons passed', flush=True)


def inputs(programs, out):
    with tempfile.TemporaryDirectory(dir=out) as name:
        root = Path(name)
        source = root / 'program.s'
        source.write_bytes(b'nop\n')
        tool = root / 'driver'
        tool.write_text(f'#!{sys.executable}\n' + """
import sys
from pathlib import Path
if sys.argv[1].startswith('-print-file-name='):
    print(Path(__file__).parent / 'resolved')
else:
    Path(sys.argv[sys.argv.index('-o') + 1]).write_bytes(b'ok')
""")
        tool.chmod(0o700)
        r = Request('linux-x86-64', 'x86-64-v3', assembly=str(source), driver=str(tool))
        resolved = root / 'resolved'
        archive = root / 'libpeer.a'
        binary = root / 'bytes'
        nested = root / 'nested'
        nested.write_text(f'.incbin "{binary}"\n')
        binary.write_bytes(b'protected')
        resolved.write_bytes(b'!<arch>\n')
        archive.write_text(f'GROUP ( AS_NEEDED ( "{resolved}" ) )')
        source.write_text(f'label: nop; .include "{nested}"\n')
        explicit = replace(r, libraries=('peer',), directories=(name,))
        for exe in programs:
            for plan, path in [(r, source), (r, tool), (r, binary), (r, nested),
                               (explicit, archive), (explicit, resolved),
                               (replace(r, libraries=('peer',)), resolved)]:
                (root / 'program').hardlink_to(path)
                transcript = invoke(exe, plan, root, status=1)
                require(b'protected input' in transcript, (plan, path, transcript))
                (root / 'program').unlink()
            for bad in (replace(r, obj=True), replace(r, directories=('',)),
                        replace(r, libraries=('',)), replace(r, target='windows-x86-64', static=True),
                        replace(r, target='cortex-m0', level='armv6-m', static=True)):
                (root / 'derived.ld').write_bytes(b'script')
                require(invoke(exe, bad, root, status=1).startswith(b'plan\0'), bad)
            missing = invoke(exe, replace(r, driver='no-such-driver'), root, status=1)
            require(b'install no-such-driver' in missing, missing)
            for bad in (b'.include "relative"', b'.macro name', b'.incbin argument'):
                source.write_bytes(bad)
                require(invoke(exe, r, root, status=1).startswith(b'inputs\0'), bad)
            source.write_text(f'label: nop; .include "{nested}"\n')
            require(not (root / 'program').exists(), 'unexpected output')
            source.write_text(f'.include "{nested}"\n' * 8200)
            invoke(exe, explicit, root)
            source.write_text(f'label: nop; .include "{nested}"\n')
            require((root / 'program').read_bytes() == b'ok', 'library search')
            (root / 'program').unlink()
        print('input aliases, planner boundaries and missing tools passed', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('refine', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    refine = args.refine.resolve()
    programs, reference, oracle = build(refine, out)
    inputs(programs, out)
    publication(programs, reference, out)
    cleanup(programs, reference, out)
    links(refine, programs, oracle, out)


if __name__ == '__main__':
    main()
