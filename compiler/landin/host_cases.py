"""Compare complete hosted assembly products in a shared working directory."""
import argparse
from pathlib import Path

import driver_cases
import emit_manifest
from whole_cases import capture, write

DEBUG_PROGRAMS = {
    'record-arrays': b"""pair: type = struct
    x: u64
    y: u64
end pair

mut left: [4]pair = zeroed
mut right: [4]pair = zeroed

public main: () -> (code: i32) =
    left[1].x = right[2].y
    code = i32(left[1].x)
end main
""",
    'saved-indirect-failure': b"""older: atom
newer: atom

reject: () -> none ! newer =
    fail newer
end reject

clean: () -> none =
end clean

run: (work: () -> none ! newer) -> none ! newer | older =
    defer clean()
    try work()
end run

public main: () -> (code: i32) =
    code = 0
    run(reject) else (problem)
        if problem == newer then code = 42 end if
    end
    return
end main
""",
}

HANDLERS = (
    'checked-products-of-arguments',
    'checked-wide-products-of-words',
    'compiler-unreachable-dispatches',
    'stack-frame-past-limit-traps',
    'stack-exhausted-reaches-the-handler',
    'stack-frame-past-address-zero-traps',
)


def cases():
    for name in HANDLERS:
        profiles = emit_manifest.STANDARD_PROFILES
        if name.startswith('stack-'):
            profiles += (('none', 'all'), ('speed', 'all'))
        for optimize, specialize in profiles:
            for target in ('windows-arm64', 'freebsd-x86-64', 'windows-x86-64'):
                yield target, name, optimize, specialize
    for specialize in ('off', 'all'):
        yield 'windows-arm64', 'r450-review-backend-large-routine', 'none', specialize
    for target in ('linux-arm64', 'linux-x86-64'):
        for name in DEBUG_PROGRAMS:
            yield target, name, 'none', 'off'
        for optimize, specialize in emit_manifest.STANDARD_PROFILES:
            if optimize != 'none':
                yield target, 'auxiliary-from-c', optimize, specialize


def compare(folder, drivers, target, name, optimize, specialize):
    abi = name == 'auxiliary-from-c'
    fixture = driver_cases.FIXTURES / ('abi' if abi else 'runtime') / name
    if name in DEBUG_PROGRAMS:
        data = DEBUG_PROGRAMS[name]
    else:
        data = (fixture / ('program.ldn' if abi else 'main.ldn')).read_bytes()
    root = str(driver_cases.ROOT)
    args = ['compile', '--library=' + root, '--root=' + root, '--target=' + target,
            '--optimize=' + optimize, '--specialize=' + specialize,
            '--emit=asm', 'main.ldn', '-o', 'product.s']
    if abi:
        args.append('--link=libc')
    if name in DEBUG_PROGRAMS:
        args.append('--debug=full')
    folder.mkdir(parents=True)
    pair = {label: capture(folder, label, exe, args, data) for label, exe in drivers.items()}
    write(folder / 'results.json', pair)
    reference = pair['ada']
    if reference['status'] or 'product.s' not in reference['files'] or reference != pair['landin']:
        return False
    if name in HANDLERS:
        return (folder / 'landin/product.s').read_bytes().count(b'.Llandin_panic_active:') == 1
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refine', required=True, type=Path)
    parser.add_argument('--driver', required=True, type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    drivers = {'ada': args.refine.resolve(), 'landin': args.driver.resolve()}
    results = {}
    for case in cases():
        key = '/'.join(case)
        results[key] = compare(args.out.resolve() / key, drivers, *case)
        print(key, 'pass' if results[key] else 'FAIL', flush=True)
    write(args.out / 'results.json', results)
    print(f'{sum(results.values())}/{len(results)} hosted assembly pairs matched')
    return int(not all(results.values()))


if __name__ == '__main__':
    raise SystemExit(main())
