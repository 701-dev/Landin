"""Build the independent split, compare both commands and run their generated peer."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from driver_cases import ROOT, PLATFORM, build_identity, lane_refine


def build(refine, out):
    out.mkdir(parents=True)
    split = out / 'libexec/landin/refine-bindings'
    split.parent.mkdir(parents=True)
    (out / 'bin').mkdir()
    (out / 'bin/refine').symlink_to(refine)
    names = ('file_identity', 'format_replace', 'executable', 'publication',
             'tool_process', 'channel', 'resource_usage')
    sources = [PLATFORM / f'landin_{name}.c' for name in names]
    subprocess.run(['cc', '-O2', '-c', *sources], cwd=out, check=True)
    subprocess.run(['ar', 'rcs', 'libhostfiles.a', *(p.with_suffix('.o').name for p in sources)],
                   cwd=out, check=True)
    identity = out / 'identity.ldn'
    triplet = subprocess.check_output(['gcc', '-dumpmachine'], text=True).strip()
    target = ('darwin-arm64' if 'darwin' in triplet else
              'linux-arm64' if triplet.startswith('aarch64') else 'linux-x86-64')
    identity.write_text(f'source_digest: []u8 = "{build_identity.source_digest(ROOT)}"\n'
                        f'default_target: []u8 = "{target}"\n')
    subprocess.run([refine, 'compile', '--root=.', '--library=.', '--link=libc', '-L', out,
                    'compiler/landin/native_bindings/main.ldn', identity, '-o', split],
                   cwd=ROOT, timeout=900, check=True)
    return split


def terminal_run(command, root, env, term, no_color):
    for key, value in [('TERM', term), ('NO_COLOR', no_color)]:
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    master, slave = os.openpty()
    with os.fdopen(master, 'rb') as reader, os.fdopen(slave, 'wb') as terminal:
        result = subprocess.run(command, cwd=root, env=env, stdout=subprocess.PIPE,
                                stderr=terminal, timeout=90)
        # Each probe emits one short line. Keep the slave open while
        # draining it so the last read cannot report a terminal hangup.
        os.set_blocking(master, False)
        result.stderr = reader.read()
        if not result.stderr:
            raise AssertionError('no diagnostic on the terminal')
        return result


def compare(refine, split, out):
    sys.path.insert(0, str(ROOT))
    from bindings import test as cases

    ada = refine.parent.parent / 'libexec/landin/refine-bindings'
    fixture = cases.FIXTURE
    clang, resources = cases.clang_and_resources()
    root = out / 'work'
    root.mkdir()
    temp = root / 'tmp'
    temp.mkdir()
    folder = root / 'new/generated'
    includes = root / 'headers'
    includes.mkdir()
    (includes / 'stdlib.h').write_text(cases.STDLIB_H)
    policy = root / 'policy.json'
    policy.write_bytes((fixture / policy.name).read_bytes())
    header = root / 'r440-bindings.h'
    header.write_bytes((fixture / header.name).read_bytes())
    command = ['--clang', str(clang), '--target=linux-x86-64', '--sysroot', str(root),
               '--policy', str(policy), '--out-dir', str(folder),
               '--system-include-dir', str(includes), '--system-include-dir', str(resources),
               f'{header.name}={header}']
    records = []

    def snapshot():
        return {p.name: p.read_bytes() for p in folder.iterdir()} if folder.exists() else {}

    def pair(label, args, expected=None, *, fresh=False, stale=False, terminal=None):
        before = snapshot()
        results = []
        for binary, implementation in [(ada, 'ada'), (split, 'landin')]:
            if fresh and folder.exists():
                shutil.rmtree(folder.parent)
            if stale:
                (folder / 'exports.h').write_text('stale\n')
            env = dict(os.environ, TMPDIR=str(temp))
            if terminal is None:
                result = subprocess.run([binary, *args], cwd=root, capture_output=True,
                                        env=env, timeout=90)
            else:
                result = terminal_run([binary, *args], root, env, *terminal)
            for name in ('stdout', 'stderr'):
                (out / f'{label}.{implementation}.{name}').write_bytes(getattr(result, name))
            if list(temp.iterdir()):
                raise AssertionError(f'{label} left private work under {temp}')
            after = snapshot()
            if result.returncode and before != after:
                raise AssertionError(f'{label} replaced an output on failure')
            results.append((result.returncode, result.stdout, result.stderr, after))
        if results[0] != results[1]:
            changed = [key for key, a, b in zip(('status', 'stdout', 'stderr', 'files'),
                                                *results) if a != b]
            raise AssertionError(f'{label} differs in {changed}: '
                                 f'{results[0][:3]!r} vs {results[1][:3]!r}')
        status = results[0][0]
        allowed = cases.REFUSED if expected is None else (expected,)
        if status not in allowed:
            raise AssertionError(f'{label} returned {results[0][:3]!r}')
        records.append(dict(name=label, status=status))

    (root / 'arguments').write_text('--help\n')
    for label, term, no_color in [('xterm', 'xterm', None), ('unset', None, None),
                                  ('dumb', 'dumb', None), ('empty', 'xterm', ''),
                                  ('disabled', 'xterm', '1')]:
        for mode in ('default', 'auto', 'never', 'always'):
            flags = [] if mode == 'default' else [f'--color={mode}']
            pair(f'tty-{label}-{mode}', [*flags, '--oops'], 2, terminal=(term, no_color))
    for mode in ('default', 'auto', 'always'):
        flags = [] if mode == 'default' else [f'--color={mode}']
        pair(f'tty-short-{mode}', ['--diagnostics=short', *flags, '--oops'], 2,
             terminal=('xterm', None))
    pair('pipe-short-always', ['--diagnostics=short', '--color=always', '--oops'], 2)
    for label, args in [('describe', ['--describe']), ('help', ['--help']),
                        ('expand', ['@arguments']), ('verbose', ['-vv', '-h']),
                        ('complete', ['--complete', '--', '--']),
                        ('choice', ['--complete', '--diagnostics', 'j']),
                        ('attached', ['--complete', '--', '--color=a'])]:
        pair(label, args, 0)
    for label, args in [('empty', []), ('missing', ['api.h']),
                        ('typo', ['--polcy']), ('help-typo', ['--hlp']),
                        ('duplicate', ['--target=a', '--target=b']),
                        ('quiet', ['-q', '-v']), ('json', ['--diagnostics=json', '--oops']),
                        ('short', ['--diagnostics=short']), ('color', ['--color=always']),
                        ('missing-value', ['--target', '--help']),
                        ('response', ['@absent'])]:
        pair(label, args, 2)
    for label, args in [('target', [*command[:2], '--target=other', *command[3:]]),
                        ('define', ['--define=123', *command]),
                        ('include', ['--include-dir=missing', *command]),
                        ('header', [*command[:-1], 'absent.h']),
                        ('alias', [*command, f'other.h={header}']),
                        ('logical', [*command[:-1], f'../bad.h={header}'])]:
        pair(label, args)
    # Unselected declarations still contribute to the translation unit's
    # AST. A node and its sequence of children each cost a JSON container.
    original_header = header.read_bytes()
    header.write_bytes(original_header + b'enum Deep { MASK = ' + b'|'.join([b'1'] * 70)
                       + b' };\nstatic inline int parens(int x) { return '
                       + b'(' * 80 + b'x' + b')' * 80 + b'; }\n'
                       + b'static inline int sum(int x) { return '
                       + b'+'.join([b'x'] * 300) + b'; }\n')
    pair('deep-header', command, 0, fresh=True)
    header.write_bytes(original_header)
    pair('generate', command, 0, fresh=True)
    if set(snapshot()) != set(cases.GENERATED):
        raise AssertionError('incomplete output set')
    pair('unchanged', ['-q', *command], 0)
    pair('replace', command, 0, stale=True)
    for name in cases.GENERATED:
        if (fixture / name).read_bytes() != (folder / name).read_bytes():
            raise AssertionError(f'{name} differs from the committed fixture')

    shutil.copyfile(fixture / 'program.ldn', folder / 'program.ldn')
    # A quoted include in peer.c must see the regenerated exports.h.
    shutil.copyfile(fixture / 'peer.c', root / 'peer.c')
    assembly, peer = root / 'peer.s', root / 'peer'
    subprocess.run([refine, 'compile', '--target=linux-x86-64', f'--root={ROOT}',
                    '--emit=asm', '-o', assembly, folder], cwd=ROOT, timeout=120, check=True)
    subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-pthread',
                    '-I', folder, '-I', root, assembly, folder / 'adapters.c',
                    root / 'peer.c', '-o', peer], check=True)
    result = subprocess.run([peer], timeout=30, capture_output=True)
    if (result.returncode, result.stdout, result.stderr) != (42, b'', b''):
        raise AssertionError(result)
    (folder / 'program.ldn').unlink()

    original = policy.read_bytes()
    for label, text in [('invalid', '{'), ('duplicate-key', '{"abi":1,"abi":2}'),
                        ('escaped-duplicate', r'{"abi":1,"a\u0062i":2}'),
                        ('policy-64', '[' * 64 + ']' * 64),
                        ('policy-65', '[' * 65 + ']' * 65),
                        ('wrong-shape', '[]'), ('missing-fields', '{}')]:
        policy.write_text(text)
        pair(label, command)
    stale = json.loads(original)
    stale['declarations'][0]['name'] = 'Unlisted'
    policy.write_text(json.dumps(stale))
    pair('stale', command)
    policy.write_bytes(original)

    tool = root / 'child'
    child = ['--clang', str(tool), *command[2:]]
    pair('missing-child', child)
    for label, body, status in [('exit', 'echo failed >&2; exit 23', 1),
                                ('signal', 'kill -TERM $$', 1),
                                ('cancel', 'kill -TERM "$PPID"; exec sleep 15', 143)]:
        tool.write_text('#!/bin/sh\n' + body + '\n')
        tool.chmod(0o755)
        pair(label, child, status)
    # A transitive input is also an output by file identity alone.
    (folder / 'exports.h').unlink()
    dependency = includes / 'part.h'
    dependency.write_text('/* input */\n')
    (folder / 'exports.h').hardlink_to(dependency)
    header.write_bytes(b'#include <part.h>\n' + header.read_bytes())
    pair('dependency', command)
    if not (folder / 'exports.h').samefile(dependency):
        raise AssertionError('consumed input replaced')
    (out / 'comparisons.json').write_text(json.dumps(records, indent=2) + '\n')
    print(f'{len(records)} bindings comparisons passed, generated peer exited 42')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('out', type=Path)
    parser.add_argument('--build-only', action='store_true')
    args = parser.parse_args()
    installation = args.out.resolve()
    split = build(args.refine, installation)
    if not args.build_only:
        compare(args.refine, split, installation)
