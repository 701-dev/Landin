"""Compare refine-site and its installed dispatch against the Ada command on Linux."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from driver_cases import FIXTURES, ROOT, lane_refine
from files_cases import require


def install(refine, driver, prefix):
    """Use the archive and compatibility inputs from this driver's build."""
    installed = prefix / 'bin/refine'
    installed.parent.mkdir(parents=True)
    shutil.copy2(driver, installed)
    site = prefix / 'libexec/landin/refine-site'
    site.parent.mkdir(parents=True)
    subprocess.run([*lane_refine.command(refine, 'compile'), '--root=.', '--library=.',
                    '--link=libc', '-L', driver.parent, 'compiler/landin/native_site/main.ldn',
                    driver.parent / 'identity.ldn', '-o', site], cwd=ROOT, timeout=900, check=True)
    return installed, site


def mach_products(refine, work):
    """Use the Mach-O linker and debug tools beside the pinned LLVM tools."""
    llvm = Path(shutil.which('llvm-ar-19')).resolve().parent
    lld = Path(shutil.which('ld.lld-19')).resolve().parent

    def run(*args):
        subprocess.run(args, cwd=work, check=True, timeout=90)

    for name, value in (('mac', 42), ('another', 43)):
        (work / 'simple.ldn').write_text(
            f'public main: () -> (code: i32) = code = {value} end main\n')
        run(*lane_refine.command(refine, 'compile'), '--library=' + str(ROOT),
            '--panic-map', '--debug=full', '--emit=asm', '--target=darwin-arm64',
            'simple.ldn', '-o', name + '.s')
        run('clang-19', '-target', 'arm64-apple-macos11', '-c', name + '.s', '-o', name + '.o')
        run(lld / 'ld64.lld', '-arch', 'arm64', '-platform_version', 'macos', '11.0', '11.0',
            '-o', name, name + '.o')
        run(llvm / 'dsymutil', name, '-o', name + '.dSYM')
    run(llvm / 'llvm-strip', '-o', 'mac.stripped', 'mac')
    (work / 'simple.ldn').unlink()


def products(refine, work):
    def build(name, *args):
        subprocess.run([*lane_refine.command(refine, 'compile'), '--library=' + str(ROOT),
                        *args, '-o', name], cwd=work, check=True, timeout=90)
        return json.loads((work / (name + '.sources.json')).read_bytes())

    for name in ('main.ldn', 'other.ldn'):
        source = (FIXTURES / 'runtime/caller-parameters' / name).read_bytes()
        (work / name).write_bytes(source.replace(b'\n', b'\r\n'))
    sources = ['main.ldn', 'other.ldn']
    build('callers', '--link=libc', *sources)
    table = build('product.s', '--link=libc', '--emit=asm', '--panic-map', *sources)
    build('host', '--link=libc', '--debug=full', '--panic-map', *sources)
    build('windows.exe', '--target=windows-x86-64', '--panic-map', *sources)
    (work / 'app').mkdir()
    (work / 'app/main.ldn').write_text('import platform/cortex_m/reference\n'
                                        'mut count: u32 = 1\nstart: () -> none = count += 1 end start\n')
    build('board.elf', '--target=cortex-m0', '--root=.', '--firmware-entry=start', '--panic-map', 'app')
    subprocess.run(['strip', '-o', 'stripped', 'host'], cwd=work, check=True)
    subprocess.run(['objcopy', '--remove-section=.note.gnu.build-id', 'host', 'no-id'],
                   cwd=work, check=True)
    for name in sources:
        (work / name).unlink()
    return table


def compare(refine, driver, site, work):
    table = products(refine, work)
    mach_products(refine, work)
    oracle = refine.parent.parent / 'libexec/landin/refine-site'
    count = 0

    def pair(status, *args, expected=None, error=None, dispatch=False):
        nonlocal count

        def run(exe):
            p = subprocess.run([*lane_refine.command(exe, 'site'), *args], cwd=work,
                               capture_output=True, timeout=15)
            return p.returncode, p.stdout, p.stderr

        ada = run(refine if dispatch else oracle)
        landin = run(driver if dispatch else site)
        require(ada == landin and ada[0] == status, (args, ada, landin))
        if expected is not None:
            require(ada[1:] == (expected + b'\n', b''), (args, expected, ada))
        if status:
            require(not ada[1] and ada[2], (args, ada))
        if error is not None:
            require(error in ada[2], (args, error, ada))
        count += 1

    for args in (['--describe'], ['--help'], ['-h'], ['--complete'], ['--complete', '--'],
                 ['--complete', '--', '-'], ['--complete', '--m'], ['--complete', '--color', 'a'],
                 ['--complete', '--diagnostics='], ['--complete', '--map='], ['--complete', 'host']):
        pair(0, *args)
    for args in ([], ['host'], ['host', '1', '2'], ['host', '1', '2', '3', '4'], [''],
                 ['--help=yes'], ['-q', '-vv'], ['--mp'], ['--dsmy=oops'], ['--map', '-q'],
                 ['--dsym='], ['--map=x', '--map', 'y'], ['--diagnostics'], ['--color=red'],
                 ['--wat', '--diagnostics=json'], ['--color=never', '--color=always'],
                 ['--diagnostics=json', '--diagnostics=short'], ['@absent']):
        pair(2, *args)
    pair(0, '--help', dispatch=True)
    pair(0, 'callers', '2', '2', '14', expected=b'other.ldn:2:14', dispatch=True)
    pair(0, 'callers', '0X1', '0x20', '15', expected=b'main.ldn:32:15')
    pair(0, 'callers', '1', '2147483648', '0xFFFFFFFF', expected=b'main.ldn:2147483648:4294967295')
    for args in (['4294967296', '1', '1'], ['1', '0x100000000', '1'], ['1', '1', '4294967296']):
        pair(1, 'callers', *args)
    pair(1, 'callers', '1')
    pair(1, '--diagnostics=json', 'host', '0', dispatch=True)
    pair(0, '--', 'host', '1', expected=b'main.ldn:1:1 (out_of_range)')
    pair(0, 'stripped', '--map', 'host.sources.json', '1', expected=b'main.ldn:1:1 (out_of_range)')
    pair(0, 'board.elf', '1')
    pair(0, 'board.elf', '1', '3', '4')
    pair(0, 'windows.exe', '2', '2', '14', expected=b'other.ldn:2:14')
    pair(0, 'windows.exe', '1', expected=b'main.ldn:1:1 (out_of_range)')
    (work / 'args').write_text('--map "host.sources.json" -vv stripped 0X2')
    pair(0, '@args', expected=b'main.ldn:1:1 (overflow)', dispatch=True)
    for name in ('host', 'stripped', 'board.elf', 'windows.exe', 'no-id'):
        pair(1, '--map=callers.sources.json', name, '1')
        pair(1, '--map=callers.sources.json', name, '1', '1', '1')
    pair(1, 'no-id', '--map=host.sources.json', '1')
    pair(1, 'host', '--map=missing', '--dsym=missing', 'bad-site')
    pair(1, 'host', '--map=callers.sources.json', '--dsym=missing', 'bad-site')
    first, second = table['files']
    for i, why in enumerate(('out_of_range', 'overflow', 'bad_conversion', 'unreachable', 'stack_exhausted')):
        value = second['panic_base'] + 5 * (second['line_offsets'][1] + 13) + i
        pair(0, 'product.s', hex(value), expected=f'other.ldn:2:14 ({why})'.encode())
    pair(0, 'product.s', str(second['panic_base'] - 1))
    pair(1, 'product.s', str(second['panic_base'] + (second['byte_length'] + 1) * 5))
    for value in ('0', '0x', '2x', '0xffffffff', '4294967296', '123456789012345678901'):
        pair(1, 'product.s', value)
    for coords in (('1', '0', '1'), ('oops', '1', '1'), ('1', '1', '0xg'), ('3', '2', '1')):
        pair(1, 'product.s', *coords)

    def put(name, data):
        (work / name).write_bytes(data)

    path = b'non:utf8/"\xff.ldn'
    put('map', json.dumps(table | {'files': [first | {'path_hex': path.hex()}]}).encode())
    pair(0, '--map=map', 'product.s', '1', '4', '9', expected=path + b':4:9')
    heavy = b'# another line of assembly\n' * 5000
    put('large.s', heavy)
    put('large.s.sources.json', json.dumps(table | {'assembly_sha256': hashlib.sha256(heavy).hexdigest(),
                                                    'files': [first | {'line_offsets': list(range(2000)),
                                                                       'byte_length': 1999}]}).encode())
    pair(0, 'large.s', '10000', expected=b'main.ldn:2000:1 (stack_exhausted)')
    put('changed.s', (work / 'product.s').read_bytes() + b'\n')
    pair(1, 'changed.s', '--map=map', '1')
    pair(1, 'absent', '1')
    pair(1, 'a' * 70000, '1', error=b'error[L0003]: cannot read the build')
    pair(1, 'app', '1')
    pair(1, '--map=app', 'host', '1')
    pair(1, '--diagnostics=json', '--map=map', 'changed.s', '1')
    pair(1, '--diagnostics=short', '--map=map', 'changed.s', '1')
    pair(1, 'changed.s', '1')
    pair(1, '--map=missing', 'host', '1')
    pair(1, '--color=always', 'not\nhere', '1')
    pair(1, '--diagnostics=short', 'not\there', '1')
    pair(1, '--diagnostics=json', 'not"here', '1')
    for raw in (b'', b'{', b'{"build_id":', b'{"files":[]}', b'null', b'{"x":0,"x":1}',
                b'{} trailing', b'[' * 65 + b']' * 65, b'{"files":[1,]}'):
        put('bad', raw)
        pair(1, '--map=bad', 'product.s', '1')
    for patch in ({'files': {}}, {'build_id': 'A' * 64}, {'assembly_sha256': 'x'},
                  {'files': [first, first]}, {'files': [None]}, {'files': []}):
        put('bad', json.dumps(table | patch).encode())
        pair(1, '--map=bad', 'product.s', '1')
        pair(1, '--map=bad', 'product.s', '1', '1', '1')
    for offsets in ([], [1], [0, 4, 4], [0, True], [0, 2.5]):
        put('bad', json.dumps(table | {'files': [first | {'line_offsets': offsets}]}).encode())
        pair(1, '--map=bad', 'product.s', '1')
    for bad_path in (None, '', '0', 'AA', 'xz'):
        put('bad', json.dumps(table | {'files': [first | {'path_hex': bad_path}]}).encode())
        pair(1, '--map=bad', 'product.s', '1')
    for name in ('windows.exe', 'board.elf', 'host', 'mac'):
        put('cut', (work / name).read_bytes()[:64])
        pair(1, '--map=map', 'cut', '1')
    # Leave the identity and the fields used to read it intact. The
    # last byte of the declared section header table is still required.
    incomplete = b'error[L0689]: cut is not a complete'
    for name in ('board.elf', 'host'):
        image = (work / name).read_bytes()
        wide = image[4] == 2
        start, = struct.unpack_from('<Q' if wide else '<I', image, 40 if wide else 32)
        size, count_headers = struct.unpack_from('<HH', image, 58 if wide else 46)
        put('cut', image[:start + size * count_headers - 1])
        pair(1, '--map=' + name + '.sources.json', 'cut', '1', error=incomplete)
    pe = bytearray((work / 'windows.exe').read_bytes())
    header, = struct.unpack_from('<I', pe, 60)
    struct.pack_into('<H', pe, header + 6, 0)
    put('cut', pe)
    pair(1, '--map=windows.exe.sources.json', 'cut', '1',
         error=b'error[L0689]: cut carries no build identity')
    struct.pack_into('<H', pe, header + 6, 0xffff)
    put('cut', pe)
    pair(1, '--map=windows.exe.sources.json', 'cut', '1', error=incomplete)
    # A full header with a section table offset too large for the file.
    corrupt = bytearray((work / 'host').read_bytes())
    corrupt[40:48] = b'\xff' * 8
    put('corrupt', corrupt)
    pair(1, '--map=host.sources.json', 'corrupt', '1')
    subprocess.run(['cc', '-x', 'c', '-', '-Wl,--build-id=sha1', '-o', 'foreign'],
                   input=b'int main(void) { return 0; }\n', cwd=work, check=True)
    pair(1, '--map=host.sources.json', 'foreign', '1')
    symbols = 'mac.dSYM/Contents/Resources/DWARF/mac'
    other = 'another.dSYM/Contents/Resources/DWARF/another'
    mapping = '--map=mac.s.sources.json'
    # sizeofcmds starts after the 32-byte header, for both file kinds.
    for name, args in (('mac', ['cut']), (symbols, ['--dsym=cut', 'mac'])):
        image = bytearray((work / name).read_bytes())
        extent, = struct.unpack_from('<I', image, 20)
        put('cut', image[:32 + extent - 1])
        pair(1, mapping, *args, '1', error=incomplete)
        struct.pack_into('<I', image, 20, len(image))
        put('cut', image)
        pair(1, mapping, *args, '1', error=incomplete)
    put('cut', (work / symbols).read_bytes()[:36])
    for name in ('mac', 'mac.stripped'):
        pair(0, mapping, '--dsym=' + symbols, name, '1', expected=b'simple.ldn:1:1 (out_of_range)')
        pair(0, mapping, '--dsym', symbols, name, '1', '2', '3', expected=b'simple.ldn:2:3')
        pair(1, '--map=another.s.sources.json', name, '1')
        for bad in ('missing', other, 'cut', 'mac', 'host', 'product.s'):
            pair(1, mapping, '--dsym', bad, name, '1')
    pair(1, mapping, symbols, '1')
    pair(1, '--map=map', '--dsym=' + symbols, 'product.s', '1')
    print(f'{count} site comparisons matched status, stdout and stderr')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('--driver', required=True, type=Path, help='driver_cases.py --build-only output binary')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        driver, site = install(args.refine, args.driver.resolve(), work / 'prefix with spaces')
        compare(args.refine, driver, site, work)


if __name__ == '__main__':
    main()
