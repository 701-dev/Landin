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


def compare(refine, driver, out, installed=None):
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
    # Install each image once and use a hard link to switch the active
    # executable without changing its path or copying it for every pair.
    images = {'ada': out / 'ada-refine', 'landin': out / 'landin-refine'}
    shutil.copy2(refine, images['ada'])
    shutil.copy2(driver, images['landin'])
    failures = []
    count = 0
    real_tools = {}

    def pair(name, args, expected, *, calls=None, shell=False):
        nonlocal count
        count += 1
        folder = out / name
        folder.mkdir()
        (folder / 'arguments.json').write_text(json.dumps(args))
        results = []
        for label, binary in images.items():
            # One path even for LANDIN_REFINE, listings and refusal messages.
            exe.unlink(missing_ok=True)
            os.link(binary, exe)
            for path in real_tools.get(label, []):
                destination = splits / path.name
                destination.unlink(missing_ok=True)
                os.link(path, destination)
            log = work / 'calls'
            log.write_bytes(b'')
            command = [alias, *args]
            if shell:
                command = [shutil.which('bash'), '--noprofile', '--norc', '-c', args[0]]
            result = subprocess.run(command, cwd=work, env=env, input=b'from stdin\n',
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
    # Keep one path for both installations, including the path named in diagnostics.
    simple = 'public main: () -> (code: i32) = code = 42 end main\n'
    (work / 'main.ldn').write_text(simple)
    pair('run-without-library', ['run', 'main.ldn'], 1, calls=0)
    pair('run-without-startup', ['run', '--root=.', 'main.ldn', '--', ''], 1, calls=0)
    (work / 'main.ldn').write_text('public main: () -> (code: i32) =\n    mut a: i32 = 1\n    code = a\nend main\n')
    for style in ('human', 'short', 'json'):
        pair('run-missing-' + style, ['run', '--diagnostics=' + style, 'main.ldn'], 1, calls=0)
    (work / 'main.ldn').write_text(simple)
    for name in ('check compile run test build fetch init add tree doc fmt fix explain lsp '
                 'version targets completion help').split():
        pair('manual-' + name, ['help', name], 0, calls=0)
        pair('flag-' + name, [name, '-h'], 0, calls=0)
    pair('help-deferred', ['compile', '-Lmissing', '--debug=lines', '--option=x', '--help'], 0)
    pair('debug-lines', ['compile', '--debug=lines', 'main.ldn'], 1)
    pair('identify-directory', ['-Lmissing', '--identify'], 2)
    pair('reference', ['help', 'reference'], 0, calls=0)
    for shell in ('bash', 'zsh', 'fish'):
        pair(shell, ['completion', shell], 0, calls=0)
    # Exercise the generated Bash function, including an empty current word.
    env['PATH'] = str(exe.parent) + ':' + env['PATH']
    pair('bash-contribution', ["""source <(refine completion bash)
COMP_WORDS=(refine demo 'two words' '')
COMP_CWORD=3
_refine_complete
printf '%s\\n' "${COMPREPLY[@]}"
"""], 0, calls=2, shell=True)
    calls = json.loads((out / 'bash-contribution/landin.calls').read_text().splitlines()[-1])
    assert calls[0][1:] == ['--complete', '--', 'two words', '']
    pair('completion-invalid', ['completion', 'sh'], 2, calls=0)
    pair('completion-none', ['completion'], 2, calls=0)
    pair('completion-repeat', ['completion', 'bash', 'bash'], 2, calls=0)
    pair('verbose-explain', ['-v', 'explain', '--library=' + str(ROOT), '--full', 'D1'], 0)
    pair('targets', ['targets'], 0, calls=0)
    pair('target-data', ['targets', '--json'], 0, calls=0)
    pair('targets-extra', ['targets', 'x'], 2, calls=0)
    pair('version-alias', ['--version'], 0, calls=0)
    pair('version-extra', ['--version', 'x'], 2, calls=0)
    pair('bad-library', ['version', '--library=missing'], 2, calls=0)
    pair('no-library', ['explain', 'D1', '[0010]'], 1, calls=0)
    pair('unknown', ['explain', 'L9999'], 2, calls=0)
    pair('full-only', ['explain', '--full'], 0, calls=0)
    pair('full-two', ['explain', '--full', 'EXT42', 'EXT43'], 2, calls=0)
    pair('full-literal', ['explain', '--', '--full', 'EXT42'], 2, calls=0)
    pair('code-list', ['explain'], 0, calls=0)
    codes = [line.split()[0] for line in (out / 'code-list/ada.stdout').read_text().splitlines()]
    pair('all-codes', ['explain', *codes], 0, calls=0)
    pair('repeat-code', ['explain', 'L0002', 'L0002'], 0, calls=0)
    pair('quiet-verbose', ['-q', 'version', '-vv'], 2, calls=0)
    pair('shared', ['-q', '--color=never', 'targets', '--diagnostics', 'json'], 0, calls=0)
    pair('version-repeat-json', ['version', '--json', '--json'], 2, calls=0)
    pair('color', ['help', '--color=always', 'typo'], 2, calls=0)
    pair('bad-color', ['version', '--color=often'], 2, calls=0)
    pair('bad-style', ['help', '--diagnostics=terse'], 2, calls=0)
    for i, words in enumerate((['-o', 'x'], ['--emit=asm'], ['--target=y', '-o', 'x'],
                               ['-o', 'x', '--emit=asm'], ['--debug=none'], ['--root=.'])):
        pair(f'legacy-{i}', [*words, '--identify'], 2, calls=0)
        pair(f'legacy-json-{i}', ['--identify', '--diagnostics=json', *words], 2, calls=0)
    for word in ('linux', 'linuz-x86-64', 'macos-arm64', 'cortex-m7', 'cortex-m99', 'rv32imac', 'esp32'):
        pair('target-' + word, ['--identify', '--target=' + word], 1, calls=0)
    for word in ('--targte', '--hel', '--entry', '--report', '-g1', '-O2', '-S', '-V', '--format'):
        pair('suggest' + word, ['check', word], 2, calls=0)
    (work / 'request').write_text("help 'compile'\n")
    pair('response-help', ['@request'], 0, calls=0)
    (work / 'request').write_text("version --diagnostics=json --no-such\n")
    pair('response-misuse', ['@request'], 2, calls=0)
    (work / 'request').write_text("targets --json\n")
    pair('response-targets', ['@request'], 0, calls=0)
    (work / 'request').write_text("'unterminated\n")
    pair('response-invalid', ['@request'], 2, calls=0)

    def installation(state, calls):
        pair(state + '-help', ['help'], 0)
        pair(state + '-version', ['version'], 0, calls=calls)
        pair(state + '-json', ['version', '--json'], 0, calls=calls)
        info = json.loads((out / (state + '-json') / 'landin.stdout').read_bytes())
        assert [x['name'] for x in info['split_commands']] == shipped
        assert {x['state'] for x in info['split_commands']} == {state}
        assert info['source_digest'] == build_identity.source_digest(ROOT)

    shipped = [name for name, _, _ in build_identity.split_commands(ROOT)]
    installation('missing', 0)
    for name in shipped:
        contribution(splits / ('refine-' + name), codes=[], source_digest='wrong')
    installation('incompatible', len(shipped))
    for name in shipped:
        (splits / ('refine-' + name)).unlink()
    (library / 'core').mkdir()
    citations = library / 'citations.txt'
    for state, data, expected in (
            ('missing', None, 1), ('unreadable', b'', 1),
            ('other-format', b'invalid\tformat\n', 1),
            ('other-sources', b'landin-citations 1\nsource ' + b'0' * 64 +
             b'\nC\t10\tTitle\ttour.md\tpage\ttext\\nline\nD\t1\tDecision\there\turl\tbody\n', 0),
            ('readable', (ROOT / 'citations.txt').read_bytes(), 0)):
        if state == 'unreadable':
            citations.mkdir()
        elif data is not None:
            citations.write_bytes(data)
        pair('library-info-' + state, ['version', '--json'], 0, calls=0)
        pair('library-text-' + state, ['version'], 0, calls=0)
        for style in ('human', 'short', 'json'):
            pair(f'citation-{state}-{style}', ['explain', '--full', 'd0001', '0010',
                                              '--diagnostics=' + style], expected, calls=0)
        if state == 'unreadable':
            citations.rmdir()
    pair('explicit-citations', ['explain', '--library=' + str(ROOT), 'D275', '[1590]', 'L0017'], 0)
    pair('unknown-citations', ['explain', 'D9999', '[9999]'], 2)
    pair('mixed-citations', ['explain', '--library=absent', 'D1', 'L9999'], 2)
    citations.unlink()
    (library / 'core').rmdir()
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
    if installed:
        (library / 'core').unlink()
        shutil.copytree(installed / 'lib/landin', library, dirs_exist_ok=True)
        for label, base in [('ada', refine.parents[1]), ('landin', installed)]:
            folder = out / (label + '-tools')
            folder.mkdir()
            real_tools[label] = [
                Path(shutil.copy2(base / 'libexec/landin' / ('refine-' + name), folder))
                for name, _, _ in build_identity.split_commands(ROOT)]
    identities = {}
    for name, _, _ in build_identity.split_commands(ROOT):
        binary = (installed or refine.parents[1]) / 'libexec/landin' / ('refine-' + name)
        with binary.open('rb') as stream:
            identities[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
        if not installed:
            shutil.copy2(binary, splits)
        pair('split-' + name, [name, '--help'], 0, calls=0)
        pair('describe-' + name, [name, '--describe'], 0, calls=0)
        pair('help-' + name, ['help', name], 0, calls=0)
        pair('invalid-' + name, [name, '--invalid-option'], 2, calls=0)
    (out / 'splits.json').write_text(json.dumps(identities, indent=2))
    contribution(tool)
    if installed:
        pair('relocated-library', ['check', 'main.ldn'], 0, calls=0)
        pair('relocated-citations', ['explain', 'D1', '[0010]'], 0)
        pair('relocated-contribution', ['demo', '', 'two words', '@missing'], 17, calls=2)
    installation('compatible', 0)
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
