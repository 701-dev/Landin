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
    require(result.returncode == status and not result.stderr,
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


def links(refine, programs, oracle, out):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('refine', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    refine = args.refine.resolve()
    programs, reference, oracle = build(refine, out)
    links(refine, programs, oracle, out)


if __name__ == '__main__':
    main()
