"""Package all five Landin executables and compare the relocated installation on Linux x86-64."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

import driver_cases
from driver_cases import ROOT, build_identity, lane_refine
from files_cases import require
from assemble_targets import host_target

HERE = Path(__file__).resolve().parent
SPLITS = [name for name, _, _ in build_identity.split_commands(ROOT)]
NAMESPACES = ('core', 'hosted', 'platform', 'numeric', 'strings')
LIB = Path('lib/landin')
TOOLS = Path('libexec/landin')
BIN = Path('bin/refine')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def build(refine, out):
    """Build the driver and its splits against the same platform archive."""
    import dap_cases
    build = out / 'build'
    build.mkdir()
    driver = driver_cases.build(refine, build)
    (build / 'bin').mkdir()
    driver.rename(build / BIN)
    tools = build / TOOLS
    tools.mkdir(parents=True)
    dap_cases.build(refine, build, tools)
    identity = tools / 'digest.ldn'
    for name in ('bindings', 'site', 'svd'):
        inputs = [build / 'identity.ldn'] if name == 'site' else [identity]
        if name == 'bindings':
            target = build / 'target.ldn'
            target.write_text(f'default_target: []u8 = "{host_target()}"\n')
            inputs.append(target)
        subprocess.run([refine, 'compile', '--root=.', '--library=.', '--link=libc',
                        '-L', build, f'compiler/landin/native_{name}/main.ldn', *inputs,
                        '-o', tools / f'refine-{name}'], cwd=ROOT, timeout=900, check=True)
    return build


def package(refine, out):
    return relocate(refine, build(refine, out), out, 'landin')


def relocate(refine, build_dir, out, implementation):
    """Keep the original build and verify every file after unpacking."""
    archive = out / f'{implementation}.tar.gz'
    subprocess.run([ROOT / 'scripts/package.sh', build_dir / BIN, archive],
                   check=True, env={**os.environ, "COPYFILE_DISABLE": "1"})
    binaries = [BIN, *(TOOLS / f'refine-{name}' for name in SPLITS)]
    expected = {p: build_dir / p for p in binaries}
    for namespace in NAMESPACES:
        for path in (ROOT / namespace).rglob('*'):
            if path.is_file():
                expected[LIB / path.relative_to(ROOT)] = path
    expected[LIB / 'citations.txt'] = ROOT / 'citations.txt'
    for name in ('LICENSE', 'LICENSE-MIT', 'LICENSE-APACHE'):
        expected[Path(name)] = ROOT / name
    stage = out / 'unpacked'
    with tarfile.open(archive) as tar:
        seen = set()
        for item in tar:
            path = Path(item.name)
            require(path not in seen and (item.isfile() or item.isdir()), item.name)
            seen.add(path)
        tar.extractall(stage, filter='data')
    prefix = out / 'relocated installation'
    stage.rename(prefix)
    actual = {p.relative_to(prefix) for p in prefix.rglob('*') if p.is_file()}
    require(actual == expected.keys(), actual ^ expected.keys())
    for name, source in expected.items():
        require(digest(prefix / name) == digest(source), name)
    info = verify(refine, prefix)
    record = dict(version=info, archive=digest(archive), files=len(actual),
                  implementation=implementation,
                  executables={str(p): digest(prefix / p) for p in binaries})
    if implementation == 'landin':
        sources = sorted(str(path.relative_to(ROOT)) for path in HERE.rglob('*.ldn'))
        record['landin_sources'] = build_identity.source_digest(ROOT, sources)
    else:
        shutil.copyfile(build_dir / 'source-manifest.txt', out / 'source-manifest.txt')
    (out / 'installation.json').write_text(json.dumps(record, indent=2) + '\n')
    print(f'{len(actual)} files verified after relocation', flush=True)
    return prefix


def verify(refine, prefix):
    def version(exe):
        return json.loads(subprocess.check_output([exe, 'version', '--json'], cwd=prefix))

    info = version(prefix / BIN)
    oracle = version(refine)
    for k in ('compiler', 'version', 'revision', 'source_digest', 'dirty', 'mode', 'host_triplet'):
        require(info[k] == oracle[k], (k, info[k], oracle[k]))
    require(info['source_digest'] == build_identity.source_digest(ROOT), info)
    require(info['library'] == str(prefix / LIB), info)
    require(info['citations'] == dict(path=str(prefix / LIB / 'citations.txt'), state='readable'), info)
    require(info['split_commands'] == [
        dict(name=name, path=str(prefix / TOOLS / f'refine-{name}'), state='compatible')
        for name in SPLITS], info)
    for name in SPLITS:
        path = TOOLS / f'refine-{name}'
        actual = subprocess.check_output([prefix / path, '--describe'])
        expected = subprocess.check_output([refine.parents[1] / path, '--describe'])
        require(actual == expected and json.loads(actual)['source_digest'] == info['source_digest'], name)
    return info


def generator_sizes(refine, prefix, out):
    """Count the complete stripped image, including data and dynamic relocations."""
    for name in ('refine-bindings', 'refine-svd'):
        sizes = []
        for root in (refine.parents[1], prefix):
            stripped = out / name
            subprocess.run(['strip', '-o', stripped, root / TOOLS / name], check=True)
            sizes.append(stripped.stat().st_size)
            stripped.unlink()
        ada, landin = sizes
        print(f'{name} stripped bytes: Ada {ada}, Landin {landin}', flush=True)
        require(2 * landin <= 3 * ada, f'{name} exceeds 1.50x Ada ({landin} vs {ada} bytes)')


def compare(refine, prefix, out):
    import bindings_cases
    import command_cases
    import dap_cases
    import server_cases
    import site_cases
    import svd_cases
    driver = prefix / BIN
    tools = prefix / TOOLS
    failures = []

    def run(name, check):
        folder = out / name
        print(f'Comparing {name}', flush=True)
        try:
            folder.mkdir()
            check(folder)
        except (Exception, SystemExit):
            import traceback
            traceback.print_exc()
            failures.append(name)

    if json.loads(subprocess.check_output([refine, 'version', '--json']))['mode'] == 'release':
        run('generator-sizes', lambda work: generator_sizes(refine, prefix, work))
    run('svd', lambda work: svd_cases.compare(refine, prefix, work))
    run('driver', lambda work: driver_cases.compare(refine, driver, work, prefix / LIB))
    run('commands', lambda work: command_cases.compare(refine, driver, work / 'pairs', installed=prefix))
    for name in ('format', 'project', 'testing', 'documentation'):
        run(name, lambda work: subprocess.run(
            [sys.executable, HERE / f'{name}_cases.py', '--refine', refine, '--driver', driver,
             '--installed', work / 'pairs'], cwd=ROOT, check=True))
    run('bindings', lambda work: bindings_cases.compare(refine, tools / 'refine-bindings', work))
    # The generator's own checks need the matching compiler, including
    # the feature assertions in the base and hard-float Cortex-M peers.
    for label, exe in [('ada', refine), ('landin', driver)]:
        run('calling-convention-' + label, lambda work: subprocess.run(
            [sys.executable, ROOT / 'bindings/test.py', '--refine', exe,
             'GeneratorTests.test_cortex_bindings_refuse_a_program_of_the_other_convention'],
            cwd=ROOT, check=True))
    run('site', lambda work: site_cases.compare(refine, driver, tools / 'refine-site', work))
    run('server', lambda work: require(server_cases.compare(refine, driver, prefix / LIB) == 0,
                                       'language server'))
    run('dap', lambda work: dap_cases.compare(refine, None, tools / 'refine-dap', work, installed=prefix))
    require(not failures, failures)
    print('All installed command comparisons passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('--build-only', action='store_true')
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error('the comparisons require Python assertions')
    out = args.out.resolve()
    out.mkdir()
    prefix = package(args.refine, out)
    if not args.build_only:
        compare(args.refine, prefix, out)


if __name__ == '__main__':
    main()
