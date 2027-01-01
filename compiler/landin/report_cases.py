"""Compare the native report observer with the Ada driver's exact bytes."""
import argparse
import difflib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys

from compare import frame, host
from files_cases import ROOT, require
import pipeline
from toolchain_cases import Request, half

sys.path.insert(0, str(ROOT / 'scripts'))
import lane_refine

HERE = ROOT / 'compiler/landin'
FIXTURES = ROOT / 'compiler/tests/fixtures/runtime'
TARGETS = ('linux-x86-64', 'linux-arm64', 'linux-rv64', 'freebsd-x86-64',
           'freebsd-arm64', 'darwin-arm64', 'windows-x86-64', 'windows-arm64',
           'cortex-m0', 'rv32', 'xtensa', 'wasm32', 'wasm32-wasi', 'wasm32-browser')
ROUTINE = ('item', 'shared_with', 'frame_bytes', 'stack_bytes', 'spill_bytes', 'save_bytes',
           'register_count', 'spill_count', 'instructions', 'stack_loads', 'stack_stores',
           'direct_calls', 'indirect_calls')


def blob(data, width=2):
    return len(data).to_bytes(width, 'big') + data


def machine(build):
    # The observer takes only final machine counters and nominal placements.
    # No report text, source coordinates, names or optimization decisions.
    raw = bytearray(half(len(build['routines'])))
    for row in build['routines']:
        for key in ROUTINE:
            raw += half(row[key])
        kept = row.get('kept_homes', {})
        raw += blob(kept.get('register', '').encode()) + half(kept.get('position', 0))
    raw += half(len(build['layouts']))
    for row in build['layouts']:
        raw += half(row['nominal'])
        raw += half(('natural', 'c', 'packed', 'c-packed').index(row['policy']))
        raw += half(row['size']) + half(row['alignment']) + half(len(row['offsets']))
        for offset in row['offsets']:
            raw += half(offset)
    return raw


def compiler(refine, work, target, files, profile='size', map_kind='panic'):
    flags = [] if target.startswith('wasm') else ['--emit=asm']
    if target.startswith('linux'):
        flags.append('--link=libc')
    if map_kind == 'panic':
        flags.append('--panic-map')
    elif map_kind == 'debug':
        flags.append('--debug=full')
    opt = profile.split('-')[0]
    mode = {'none': 'off', 'speed-off': 'off', 'speed-all': 'all'}.get(profile, 'auto')
    command = [*lane_refine.command(refine, 'compile'), '--library=' + str(ROOT), '--target=' + target,
               '--optimize=' + opt, '--specialize=' + mode, '--build-report=build.json',
               *flags, *files, '-o', 'product']
    subprocess.run(command, cwd=work, timeout=90, check=True)
    build = (work / 'build.json').read_bytes()
    facts = json.loads(build)
    product = (work / 'product').read_bytes()
    side = (work / 'product.sources.json').read_bytes()
    identity = json.loads(side)['build_id'].encode()
    original = product
    if not target.startswith('wasm'):
        original, marker, _ = product.rpartition(b'# Landin caller files ')
        require(marker, target)
    request = Request(target, facts['build']['level'], debug=map_kind == 'debug')
    return request.encode()[2:], facts, original, identity + side + product, build


def execute(program, work, raw, expected, integrated=False):
    (work / 'input').write_bytes(raw)
    (work / 'ada').write_bytes(expected)
    result = subprocess.run([program], input=raw, capture_output=True, timeout=90)
    got = result.stdout
    if integrated:
        prefix, _, got = got.partition(b'\nREPORT\n')
        (work / 'pipeline').write_bytes(prefix)
    (work / 'landin').write_bytes(got)
    require(result.returncode == 0 and not result.stderr,
            (work, result.returncode, result.stderr[:500], result.stdout[-300:]))
    if expected != got:
        changes = difflib.diff_bytes(difflib.unified_diff, expected.splitlines(), got.splitlines(), n=0)
        raise AssertionError((work, b'\n'.join(changes)[:1600]))


def map_case(refine, program, work, target, kind='panic'):
    work.mkdir()
    # CLI sources may contain arbitrary filesystem bytes. The library's
    # installation root must disappear from the recorded paths only.
    entry = os.fsdecode(b'file "\xff.ldn')
    fixture = 'caller-parameters' if kind == 'caller' else 'constant-return-exits-with-its-code'
    (work / entry).write_bytes((FIXTURES / fixture / 'main.ldn').read_bytes().replace(b'\n', b'\r\n'))
    files = [entry]
    if kind in ('caller', 'debug'):
        if kind == 'caller':
            (work / 'other.ldn').write_bytes((FIXTURES / fixture / 'other.ldn').read_bytes())
            files.append('other.ldn')
        (work / 'unused.ldn').write_text('unused: i32 = 7\n')
        files.append('unused.ldn')
    req, facts, original, expected, _ = compiler(refine, work, target, files, map_kind=kind)
    raw = bytearray(half(0) + req + half(len(facts['sources'])))
    for source in facts['sources']:
        name = bytes.fromhex(source['path_hex'])
        path = work / os.fsdecode(name)
        logical = b'' if path.parent == work else os.fsencode(path.parent.relative_to(ROOT))
        raw += blob(name) + blob(path.read_bytes(), 4) + blob(logical)
    callers = (1, 2) if kind == 'caller' else ()
    raw += half(kind == 'panic') + half(len(callers)) + b''.join(map(half, callers))
    execute(program, work, raw + blob(original, 4), expected)


def integrated_case(refine, program, work, fixture, target, profile):
    (work / 'entry').mkdir(parents=True)
    files = {'entry/' + path.name: path.read_text()
             for path in sorted((FIXTURES / fixture).glob('*.ldn'))}
    for path, contents in files.items():
        (work / path).write_text(contents)
    req, facts, original, mapped, build = compiler(refine, work, target, files, profile)
    require(len(facts['sources']) == len(files), (work, 'unexpected startup sources'))
    project = host(files.pop('entry/main.ldn'), files)
    raw = half(1) + pipeline.request(profile, 64, True, frame(project))
    raw += req + blob(b'') + machine(facts['build']) + half(1) + half(0) + blob(original, 4)
    execute(program, work, raw, mapped + build, True)


def compare(refine, program, out):
    # Restrict the large caller-owned IR workspace to the comparison reader.
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    try:
        if soft != resource.RLIM_INFINITY and soft < 320 << 20:
            resource.setrlimit(resource.RLIMIT_STACK, (320 << 20, hard))
        for target in TARGETS:
            map_case(refine, program, out / target, target)
            print('map', target, flush=True)
        for kind in ('debug', 'caller'):
            map_case(refine, program, out / kind, 'linux-x86-64', kind)
        for target in ('linux-x86-64', 'linux-arm64', 'linux-rv64', 'darwin-arm64',
                       'wasm32', 'wasm32-wasi', 'wasm32-browser'):
            integrated_case(refine, program, out / ('build-' + target),
                            'constant-return-exits-with-its-code', target, 'size')
        for fixture in ('generic-evidence-indirect', 'generic-composed-evidence'):
            for profile in pipeline.PROFILES[:5]:
                integrated_case(refine, program, out / (fixture + '-' + profile),
                                fixture, 'linux-x86-64', profile)
        for fixture in ('caller-parameters', 'generic-any-construction-evidence',
                        'any-heterogeneous-dispatch', 'any-composed-dispatch',
                        'any-by-value-self', 'any-inferred-construction'):
            for profile in ('size', 'speed'):
                integrated_case(refine, program, out / (fixture + '-' + profile),
                                fixture, 'linux-x86-64', profile)
        print('16 maps and 29 paired build reports and maps matched', flush=True)
    finally:
        resource.setrlimit(resource.RLIMIT_STACK, (soft, hard))


def check_requests(explicit):
    import driver_cases
    import stack_reports_cases as stack

    plain = driver_cases.source('runtime/add-exits-with-its-sum')
    handler = stack.HANDLER.replace('BODY', stack.SMALL).replace('SETUP', '0').encode()
    prepared = driver_cases.source('runtime/stack-exhausted-reaches-the-handler')
    profiles = {'rv32': 'riscv', 'cortex-m0': 'cortex_m', 'xtensa': 'xtensa'}
    for target in (*profiles, 'linux-rv64', 'linux-arm64', 'linux-x86-64'):
        if explicit and target not in profiles:
            continue
        cases = []
        if target in profiles or target == 'linux-rv64':
            cases.extend([('Q', 'check-plain', plain), ('Q', 'check-handler-unprepared', handler)])
        if target != 'xtensa':
            cases.append(('K', 'prepared', prepared))
        for group, case, source in cases:
            if explicit:
                # The same profile reached by import must appear exactly once.
                line = f'import platform/{profiles[target]}/reference\n'.encode()
                panic = b'import core/panic\n'
                source = source.replace(panic, panic + line) if panic in source else line + source
            yield target, f'{group}/{target}/{case}', source


def check_reports(refine, driver, out, explicit):
    """Check both exits from lowering, including separately loaded firmware sources."""
    from whole_cases import capture

    differences = []
    count = raw_matches = 0
    for target, case, source in check_requests(explicit):
        for kind in ('build', 'stage'):
            name = kind + '.json'
            args = ['check', '--library=' + str(ROOT), '--target=' + target,
                    'main.ldn', f'--{kind}-report=' + name]
            folder = out / (case + '-' + kind)
            folder.mkdir(parents=True)
            pair = []
            reports = []
            for label, exe in (('ada', refine), ('landin', driver)):
                result = capture(folder, label, exe, args, source)
                require(result['status'] == 0, (folder, label, (folder / label / 'stderr').read_bytes()))
                data = (folder / label / name).read_bytes()
                json.loads(data)
                reports.append(data)
                pair.append(result)
            count += 1
            raw_matches += pair[0] == pair[1]
            if kind == 'stage':
                # Preserve every byte except the two live measurements.
                for result, data in zip(pair, reports):
                    result['files'][name] = re.sub(rb'("(?:processor_us|peak_kib)":)[0-9]+',
                                                   rb'\g<1>0', data)
            if pair[0] != pair[1]:
                differences.append(str(folder.relative_to(out)))
    label = 'explicit profiles' if explicit else 'default profiles'
    print(f'{label} matched {raw_matches}/{count} check reports exactly, '
          f'{count - len(differences)}/{count} after timing normalization')
    require(not differences, differences)


def firmware_products(refine, driver, out):
    """Exercise assembly publication and rollback at linked report validation."""
    import driver_cases
    from whole_cases import capture, inventory

    source = driver_cases.source('runtime/add-exits-with-its-sum')
    flags = ['compile', '--library=' + str(ROOT), '--stack-report=stack.json',
             '--build-report=build.json', '--panic-map', 'main.ldn', '-o', 'image']
    for target in ('cortex-m0', 'rv32', 'xtensa'):
        folder = out / target
        folder.mkdir(parents=True)
        args = [*flags, '--target=' + target, '--emit=asm']
        for label, exe in (('ada', refine), ('landin', driver)):
            result = capture(folder, label, exe, args, source)
            require(result['status'] == 0, (folder, label))
        for name in ('image', 'image.sources.json'):
            require((folder / 'ada' / name).read_bytes() == (folder / 'landin' / name).read_bytes(),
                    (target, name))
        for name, keys in (('build.json', ('firmware', 'sources', 'items')), ('stack.json', ('routines',))):
            a, b = [json.loads((folder / label / name).read_bytes()) for label in ('ada', 'landin')]
            for key in keys:
                require(a[key] == b[key], (target, name, key))

    # Supply a recorded image with known flash and RAM segments. Changing
    # only the link map must change the measurement or abort publication.
    work = out / 'linked'
    work.mkdir()
    (work / 'main.ldn').write_text('start: () -> none =\nend start\n')
    tool = work / 'tool'
    image = FIXTURES.parent / 'end-to-end/firmware-archive-with-constructor/linked.elf'
    tool.write_text(f"""#!{sys.executable}
from pathlib import Path
import sys
out = Path(sys.argv[sys.argv.index('-o') + 1])
if '-c' in sys.argv:
    out.write_bytes(b'object')
else:
    out.write_bytes(Path({str(image)!r}).read_bytes())
    mapping = Path(sys.argv[sys.argv.index('-Map') + 2])
    mapping.write_bytes(Path({str(work / 'input.map')!r}).read_bytes())
""")
    tool.chmod(0o700)
    args = [driver.resolve(), *flags, '--target=cortex-m0', '--firmware-entry=start', '--toolchain=./tool']
    mapping = work / 'input.map'
    mapping.write_bytes(b'libgcc.a(helper.o)\n')
    subprocess.run(args, cwd=work, check=True, timeout=60)
    facts = json.loads((work / 'build.json').read_bytes())['firmware']
    require((facts['flash_used'], facts['static_ram_used'], facts['runtime_members'])
            == (408, 8, ['helper.o']), facts)
    mapping.write_bytes(b'')
    before = inventory(work)
    failure = subprocess.run(args, cwd=work, capture_output=True, timeout=60)
    require(failure.returncode == 1 and b'the link map is empty' in failure.stderr, failure)
    require(inventory(work) == before, 'failed measurement changed the prior generation')
    print('3 firmware assembly and panic maps, report fields, linked measurement and rollback passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('out', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--probe', type=Path)
    mode.add_argument('--driver', type=Path, help='compare check reports with this independent driver')
    args = parser.parse_args()
    refine = args.refine
    out = args.out.resolve()
    out.mkdir()
    if args.driver:
        check_reports(refine, args.driver, out / 'explicit', True)
        check_reports(refine, args.driver, out, False)
        firmware_products(refine, args.driver, out / 'publication')
        return
    program = args.probe
    if not program:
        program = out / 'observer'
        sources = sorted(p for p in (HERE / 'compare').glob('*.ldn') if p.name != 'observer.ldn')
        subprocess.run([*lane_refine.command(refine, 'compile'), '--root=.', '--library=.', '--link=libc',
                        *sources, HERE / 'report_probe/main.ldn', '-o', program],
                       cwd=ROOT, timeout=600, check=True)
    compare(refine, program.resolve(), out)


if __name__ == '__main__':
    main()
