"""Compare installed and contributed commands under one disposable prefix."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from driver_cases import ROOT, build_identity, lane_refine


def executable(path, text):
    path.write_text(text)
    path.chmod(0o755)


def contribution(path, **changes):
    name = path.name.removeprefix('refine-')
    description = dict(format='landin-command-1', name=name, summary='a "tool"', codes=['EXT'])
    description.update(changes)
    executable(path, f'''#!{sys.executable}
import json, os, signal, sys
with open('calls', 'a') as log:
    print(json.dumps([sys.argv, os.getenv('LANDIN_REFINE')]), file=log)
if sys.argv[1:] == ['--describe']:
    assert 'LANDIN_REFINE' not in os.environ
    print('ignored', file=sys.stderr)
    print({json.dumps(description)!r})
    sys.exit(0)
assert os.environ['LANDIN_REFINE'] == {str(path.parents[1] / 'bin/refine')!r}
if sys.argv[1:] == ['cancel']:
    os.kill(os.getppid(), signal.SIGTERM)
    signal.alarm(5)
    signal.pause()
if sys.argv[1:] == ['signal']:
    os.kill(os.getpid(), signal.SIGTERM)
print(json.dumps(sys.argv[1:]), sys.stdin.read())
print('tool error', file=sys.stderr)
sys.exit(17)
''')


def compare(refine, driver, out):
    out.mkdir()
    prefix = out / 'installed prefix'
    exe = prefix / 'bin/refine'
    tools = prefix / 'tools'
    later = prefix / 'later'
    splits = prefix / 'libexec/landin'
    library = prefix / 'lib/landin'
    work = out / 'work'
    for directory in (exe.parent, tools, later, splits, library, work):
        directory.mkdir(parents=True)
    alias = work / 'dispatcher'
    alias.symlink_to(exe)
    env = os.environ | dict(PATH=f':{tools}::{later}:', LANDIN_REFINE='stale')
    failures = []
    count = 0

    def pair(name, args, expected, *, calls=None):
        nonlocal count
        count += 1
        folder = out / name
        folder.mkdir()
        (folder / 'arguments.json').write_text(json.dumps(args))
        results = []
        for label, binary in [('ada', refine), ('landin', driver)]:
            # One path even for LANDIN_REFINE, listings and refusal messages.
            shutil.copy2(binary, exe)
            log = work / 'calls'
            log.write_bytes(b'')
            result = subprocess.run([alias, *args], cwd=work, env=env, input=b'from stdin\n',
                                    capture_output=True, timeout=25)
            row = dict(status=str(result.returncode).encode(), stdout=result.stdout,
                       stderr=result.stderr, calls=log.read_bytes())
            for key, value in row.items():
                (folder / f'{label}.{key}').write_bytes(value)
            results.append(row)
        a, b = results
        differences = [key for key in a if a[key] != b[key]]
        if int(a['status']) != expected or differences or (
                calls is not None and len(a['calls'].splitlines()) != calls):
            failures.append((name, differences, a['status'], b['status']))
        print(name, a['status'], b['status'], differences, flush=True)

    def decoy(path):
        executable(path, '#!/bin/sh\necho unexpected >> calls\nexit 9\n')

    for place, name in [(work, 'empty'), (later, 'demo'), (tools, 'build'), (tools, 'check'),
                        (tools, 'demo.refine-demo'), (tools, 'twicerefine-twice'), (tools, 'svd')]:
        decoy(place / ('refine-' + name))
    tool = tools / 'refine-demo'
    contribution(tool)
    pair('literal', ['demo', '', '--help', 'two words', '@missing', '--', 'x'], 17, calls=2)
    pair('completion', ['demo', '--complete', '--', 'part', ''], 17, calls=2)
    pair('signal', ['demo', 'signal'], 143, calls=2)
    pair('cancel', ['demo', 'cancel'], 143, calls=2)
    pair('help-tool', ['help', 'demo'], 17, calls=2)
    pair('unclaimed', ['explain', 'OTHER9'], 2)
    pair('forward', ['explain', 'EXT42'], 17)
    pair('forward-full', ['explain', '--full', 'EXT42'], 17)
    pair('forward-full-after', ['explain', 'EXT42', '--full'], 17)
    contribution(tools / 'refine-another')
    pair('ambiguous', ['explain', 'EXT42'], 2)
    pair('placement', ['-v', 'demo'], 2, calls=0)
    pair('split-placement', ['-v', 'svd', "a'b", 'x y'], 2, calls=0)
    pair('exact', ['twice'], 2, calls=0)
    pair('empty-path', ['empty'], 2, calls=0)
    pair('missing', ['svd'], 1, calls=0)
    pair('help-flag', ['--help'], 0, calls=0)
    pair('overview', [], 0)
    for name, changes in [('format', dict(format='bad')), ('name', dict(name='other')),
                          ('summary', dict(summary=0)), ('codes', dict(codes=None)),
                          ('reserved', dict(codes=['L'])), ('prefix', dict(codes=['Wrong']))]:
        contribution(tool, **changes)
        pair(name, ['demo'], 1, calls=1)
    pair('listing', ['help'], 0)
    for name, changes in [('many-keys', {f'k{i}': i for i in range(5000)}),
                          ('large-answer', dict(pad='x' * 1_100_000))]:
        contribution(tool, **changes)
        pair(name, ['demo'], 17, calls=2)
        pair(name + '-list', ['help'], 0)
    # Keep extensions after valid fields. Even a value the dispatcher
    # never consumes must report the reader's exact fault in both views.
    start = b'{"format":"landin-command-1","name":"demo","summary":"s","codes":["EXT"]'
    for name, raw in [
            ('bad-number', start + b',"n":01}'),
            ('bad-escape', start + br',"n":"\q"}'),
            ('surrogate', start + br',"n":"\ud800"}'),
            ('control', start + b',"n":"a\tb"}'),
            ('object-comma', start + b',}'),
            ('list-comma', start + b',"n":[1,]}'),
            ('missing-colon', b'{"a" 1}'),
            ('unclosed-string', b'{"a":"x'),
            ('invalid-utf8', b'{"format":"landin-command-1","name":"demo","summary":"\xff","codes":[]}')]:
        answer = raw + b'\n'
        executable(tool, f'#!{sys.executable}\nimport sys\nsys.stdout.buffer.write({answer!r})\n')
        pair(name, ['demo'], 1)
        pair(name + '-list', ['help'], 0)
    for name, body in [('bad-json', 'echo bogus'), ('not-object', 'echo "[]"'),
                       ('duplicate', """echo '{"name":"demo","name":"wrong"}'"""),
                       ('trailing', 'echo "{} bad"'), ('open', 'echo "{"'),
                       ('nested', """echo '{"more":[{"x":1,"x":2}]}'"""),
                       ('deep', 'echo "' + '[' * 65 + ']' * 65 + '"'),
                       ('cancel-describe', f'kill -TERM $PPID; exec {sys.executable} -c "import time; time.sleep(30)"'),
                       ('failed', 'exit 9'), ('killed', 'kill -TERM $$'),
                       ('timeout', f'exec {sys.executable} -c "import time; time.sleep(60)"')]:
        executable(tool, '#!/bin/sh\n' + body + '\n')
        pair(name, ['demo'], 143 if name == 'cancel-describe' else 1)
    tool.unlink()
    # Check installed roots one at a time, without an explicit --library.
    for root in ('core', 'hosted', 'platform', 'strings', 'numeric'):
        leaf = 'linux' if root == 'platform' else 'example'
        module = library / root / leaf
        module.mkdir(parents=True)
        (module / 'value.ldn').write_text('public value: i32 = 42\n')
        (work / 'main.ldn').write_text(f'import {root}/{leaf}\n'
                                      f'public main: () -> (code: i32) = code = {leaf}.value end main\n')
        pair('library-' + root, ['check', 'main.ldn'], 0, calls=0)
        if root == 'platform':
            (work / 'main.ldn').write_text('import platform/example\n')
            pair('unscoped', ['check', 'main.ldn'], 1, calls=0)
        shutil.rmtree(module.parent)
    (work / 'main.ldn').write_text('import core/text\npublic main: () -> (code: i32) = code = 42 end main\n')
    (library / 'core').symlink_to(ROOT / 'core')
    pair('installed', ['check', 'main.ldn'], 0, calls=0)
    bad = splits / 'refine-svd'
    contribution(bad, codes=[], source_digest='unrelated-sources')
    pair('digest', ['svd'], 1)
    contribution(bad, codes=[])
    pair('no-digest', ['svd'], 1)
    contribution(bad)
    pair('split-code', ['svd'], 1)
    bad.unlink()
    identities = {}
    for name, _, _ in build_identity.split_commands(ROOT):
        binary = refine.parents[1] / 'libexec/landin' / ('refine-' + name)
        with binary.open('rb') as stream:
            identities[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
        shutil.copy2(binary, splits)
        pair('split-' + name, [name, '--help'], 0, calls=0)
        pair('describe-' + name, [name, '--describe'], 0, calls=0)
        pair('help-' + name, ['help', name], 0, calls=0)
        pair('invalid-' + name, [name, '--invalid-option'], 2, calls=0)
    (out / 'splits.json').write_text(json.dumps(identities, indent=2))
    pair('installed-help', ['help'], 0)
    if failures:
        raise SystemExit(f'{len(failures)} of {count} failed: {failures}')
    print(f'{count} installed and contributed pairs matched')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    compare(args.refine, args.driver.resolve(), args.out.resolve())
