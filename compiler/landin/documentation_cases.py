"""Compare doc with Ada, including links, offline packages and interrupted swaps."""
import argparse
import difflib
import json
from pathlib import Path
import re
import shutil
import subprocess

from driver_cases import stage_library, ROOT, lane_refine
from project_cases import NativeCLI, copy_project, snapshot
from testing_cases import write


def links(root):
    """Check links independently of equality with the bootstrap."""
    assert (root / 'index.html').is_file()
    for page in root.rglob('*.html'):
        text = page.read_text()
        assert '<script' not in text
        for href in re.findall(r'href="([^"]+)"', text):
            path, _, anchor = href.partition('#')
            target = (page.parent / path).resolve() if path else page
            assert target.is_relative_to(root) and target.is_file(), (page, href)
            if anchor:
                assert f'id="{anchor}"' in target.read_text(), (page, href)


def exercise(folder, exe, seed, env):
    work = folder / 'work'
    work.mkdir(parents=True)
    copy_project(work / 'three')
    shutil.copytree(seed / 'app', work / 'remote')
    answers = {}

    def run(name, *args, cwd='.', status=0, project='one', inject=None, prior='doc', after='doc'):
        log = folder / name
        log.mkdir()
        private = work / project / '.landin'
        before = snapshot(private / prior)
        cmd = [exe, 'doc', *args]
        if inject:
            cmd = ['strace', '-o', log / 'trace', '-e', 'trace=' + inject.split(':')[0],
                   '-e', 'inject=' + inject, *cmd]
        result = subprocess.run(cmd, cwd=work / cwd, capture_output=True, timeout=90, env=env)
        tree = snapshot(work)
        for key in ('stdout', 'stderr'):
            (log / key).write_bytes(getattr(result, key))
        (log / 'status').write_text(str(result.returncode) + '\n')
        (log / 'tree.json').write_text(json.dumps(tree, indent=2, sort_keys=True) + '\n')
        if result.returncode == 0:
            links(private / 'doc')
            shutil.copytree(private / 'doc', log / 'pages')
            assert not (private / 'doc-next').exists() and not (private / 'doc-old').exists()
        elif before:
            assert snapshot(private / after) == before, (name, 'lost earlier output')
        answers[name] = (status, result.returncode, result.stdout, result.stderr, tree)

    run('local', 'three/app/', project='three/app')
    run('profile', '--profile=big', 'three/app', project='three/app')
    run('override', '--profile=big', '--option=loud=false', '--debug=full',
        cwd='three/app', project='three/app')
    write(work / 'three/app/extra/a.ldn', 'public another: atom\n')
    run('unreached-option', 'three/app', project='three/app', status=1)
    run('firmware', '--target=cortex-m0', 'three/blink', project='three/blink')
    run('firmware-profile', '--profile=firmware', 'three/blink', project='three/blink', status=1)
    run('option-typo', '--option=lud=true', 'three/app', project='three/app', status=1)
    run('offline', 'remote', project='remote')
    (work / 'remote/vendor/example.com/demo/greet/hi/hi.ldn').write_text('-- changed\n')
    run('damaged', 'remote', project='remote', status=1)
    one = work / 'one'
    manifest = 'package me/one\nkind library\nlicence A & B <C> "D"\n'
    write(one / 'landin.package', manifest)
    run('empty', 'one')
    write(one / 'nested/landin.package', 'package me/nested\nkind library\n')
    write(one / 'nested/no.ldn', 'invalid\n')
    write(one / 'a_test.ldn', 'invalid\n')
    write(one / 'inner/i.ldn', '''--- The answer, with [`me/one`].
public answer: i32 = 42
''')
    write(one / 'nothing/a.ldn', 'hidden: i32 = 9\n')
    write(one / 'z.ldn', '''--- A pair.
public pair: type = struct
    a: i32
    b: i32
end pair
--- A detached [`missing`].

public second: atom
''')
    source = one / 'a.ldn'
    good = '''import me/one/inner as m
import core/text
---  See  [`pair`] and [`m.answer`], `<tag>` & "quotes".
--- Continued with [`m`], [`me/one/inner`], [`text.parse_bool`] and [`core/text`].
---
--- * One [`value`]
---   more
--- - Two
--- ```landin
--- x < 42 -- [`not_a_reference`]
--- ```
--- Odd ` and [`open
public\tvalue: ()
    -> (result: i32) -- why
    = -- exclude this
    result = m.answer
end value
hidden: atom
--- [`second`]
public first: atom
'''
    source.write_bytes(good.replace('\n', '\r\n').encode())
    run('render', cwd='one')
    run('spelled', './one/')
    run('parent-nested', 'one/../one')
    run('color', '--color=always', 'one')
    run('again', '--verbose', cwd='one')
    run('quiet', '--quiet', cwd='one')
    run('entry-on-host', '--firmware-entry=start', 'one', status=2)
    run('unknown-option-json', '--option=absent=true', '--diagnostics=json', 'one', status=1)
    run('bad-profile', '--profile=absent', 'one', status=2)
    run('bad-target', '--target=unknown', 'one', status=1)
    run('bad-option', '--option=absent=true', 'one', status=1)
    run('bad-root', '--root=bad=', 'one', status=2)
    run('no-project', status=2)
    run('two-projects', 'one', 'three/app', status=2)
    for i, bad in enumerate(('hidden', 'missing', 'other.name', 'm.private', 'a.b.c', 'no/module')):
        source.write_text(good.replace('[`value`]', f'[`{bad}`]'))
        run(f'broken-{i}', 'one', status=1)
    source.write_text(good.replace('[`value`]', 'é [`missing`] and [`m.none`]'))
    run('json', '--diagnostics=json', 'one', status=1)
    run('short', '--diagnostics=short', 'one', status=1)
    run('broken-color', '--color=always', 'one', status=1)
    source.write_text('public x: () -> none =\nend other\n')
    write(one / 'inner/error.ldn', 'public y: () -> none =\nend wrong\n')
    run('syntax', 'one', status=1)
    run('syntax-json', '--diagnostics=json', 'one', status=1)
    (one / 'inner/error.ldn').unlink()
    source.write_text('public x: i32 = false\n')
    run('type', 'one', status=1)
    source.write_text('import unknown/module\npublic x: atom\n')
    run('missing-import', 'one', status=1)
    source.write_text('import me/one/inner as m\n--- [`m.other`]\npublic x: atom\n')
    write(work / 'shadow/me/one/inner/s.ldn', 'public other: atom\n')
    run('shadow', '--root=shadow', 'one', status=1)
    source.write_text('import me/dep/d as m\n--- [`m.yes`]\npublic x: atom\n')
    write(work / 'dep/landin.package', 'package me/dep\nkind library\n')
    write(work / 'dep/d/d.ldn', '''option loud: bool = false
fixed if loud then
    public yes: type = i32
else
    public no: type = i32
end if
''')
    write(one / 'landin.package', manifest + 'needs ../dep\noption loud true\n')
    shutil.rmtree(one / 'inner')
    shutil.rmtree(one / 'nothing')
    run('other-option', 'one', status=1)
    run('other-option-json', 'one', '--diagnostics=json', status=1)
    write(one / 'landin.package', manifest)
    source.write_text('--- A fresh page.\npublic x: atom\n')
    run('removed', 'one')
    source.write_text('''--- A concept.
public countable: type = concept (provider: type)
    size: (self: provider) -> (n: usize)
end countable
public extern(c) other: (x: i32) -> (n: i32)
public empty: () -> none =
end empty
--- List of [`empty`].
---
--- ```
--- open fence
public sample: atom
''')
    run('headers', 'one')
    source.write_text('''public count: () -> (code: i32) =
    mut value: i32 = 1
    unused: i32 = 42
    code = value - 1
end count
''')
    run('warnings', 'one', '--warnings=all')
    run('deny', 'one', '--deny=all', status=1)
    run('deny-json', 'one', '--deny=all', '--diagnostics=json', status=1)
    run('allow', 'one', '--warnings=none')
    source.write_text('--- See [`missing`].\n' + source.read_text())
    run('warning-reference', 'one', '--warnings=all', status=1)
    run('warning-reference-json', 'one', '--warnings=all', '--diagnostics=json', status=1)
    source.write_text(source.read_text() + '--- [`later`]\npublic late: atom\n')
    run('mixed-reference-json', 'one', '--warnings=all', '--diagnostics=json', status=1)
    run('mixed-reference', 'one', '--warnings=all', status=1)
    source.write_text('''option zulu: bool = true
option alpha: bool = false
option gamma: bool = true
public x: atom
''')
    run('list-options', 'one', '--option=missing=true', status=1)
    run('near', 'one', '--option=alph=true', status=1)
    run('parent', 'one/../one')
    run('dot', './one/')
    run('cross', '--target=linux-arm64', 'one')
    private = one / '.landin'
    current, old, stage = (private / name for name in ('doc', 'doc-old', 'doc-next'))
    assert not (current / 'me/one/inner').exists()
    source.write_text('public replaced: atom\n')
    run('cancel', 'one', inject='getdents64:signal=SIGINT:when=1', status=130)
    for tree in (current, old, stage):
        write(tree / 'args', '--warnings=none\n')
        run('response-' + tree.name, '@one/.landin/' + tree.name + '/args', 'one', status=1)
        (tree / 'args').unlink()
    write(current / 'deep/args', '--warnings=none\n')
    (one / 'via').hardlink_to(current / 'deep/args')
    run('hardlink', '@one/via', 'one', status=1)
    (one / 'via').unlink()
    (one / 'via').symlink_to('.landin/doc/deep/args')
    run('alias', '@one/via', 'one', status=1)
    (one / 'via').unlink()
    shutil.rmtree(stage)
    shutil.rmtree(old)
    (current / 'deep').chmod(0o300)
    try:
        run('blind', 'one', status=1)
    finally:
        (current / 'deep').chmod(0o700)
    stage.symlink_to('../nested')
    run('stage-link', 'one', status=1)
    stage.unlink()
    old.write_text('mine')
    run('old-file', 'one', status=1)
    old.unlink()
    run('cannot-stage', 'one', inject='mkdir:error=EIO:when=1', status=1)
    run('aside', 'one', inject='rename:error=EIO:when=1', status=1)
    run('rollback', 'one', inject='rename:error=EIO:when=2', status=1)
    run('kept', 'one', inject='rename:error=EIO:when=2+', status=1, after='doc-old')
    run('restore-failed', 'one', inject='rename:error=EIO:when=1', status=1, prior='doc-old', after='doc-old')
    run('restored', 'one', inject='rename:error=EIO:when=3', status=1, prior='doc-old')
    run('replacement', 'one')
    current.rename(one / 'backup')
    current.symlink_to('../backup')
    run('current-link', 'one', status=1)
    current.unlink()
    run('first-failed', 'one', inject='rename:error=EIO:when=1', status=1)
    run('first-retry', 'one')
    private.rename(one / 'saved')
    private.symlink_to('saved')
    run('private-link', 'one', status=1)
    return answers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('--installed', action='store_true')
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)
    (out / 'bin').mkdir()
    stage_library(out, args.driver, args.installed)
    fixture = NativeCLI()
    fixture.root = out / 'seed'
    fixture.root.mkdir()
    env, app, _ = fixture.fetch_world()
    subprocess.run([Path(args.refine).resolve(), 'fetch', '--vendor'], cwd=app, env=env, check=True)
    shutil.rmtree(fixture.root / 'cache')
    shutil.rmtree(fixture.root / 'repos')
    results = []
    for side, source in [('ada', args.refine), ('landin', args.driver)]:
        exe = shutil.copy2(source, out / 'bin' / side)
        results.append(exercise(out / side, exe, fixture.root, env))
    ada, landin = results
    failures = []
    for name, a in ada.items():
        b = landin[name]
        if a != b or a[1] != a[0]:
            failures.append(name)
            print(name, 'expected', a[0], 'got', a[1], b[1])
            for i in (2, 3):
                if a[i] != b[i] or a[1] != a[0]:
                    print(a[i][:600], b[i][:600])
            for path in sorted(a[4].keys() | b[4].keys()):
                if a[4].get(path) != b[4].get(path):
                    print(path)
                    if '/doc/' in path and path.endswith(('.html', '.css')):
                        pair = [out / side / name / 'pages' / path.split('/doc/')[1]
                                for side in ('ada', 'landin')]
                        if all(p.is_file() for p in pair):
                            print(''.join(difflib.unified_diff(*(p.read_text().splitlines(True)
                                                                for p in pair)))[:600])
    print(len(ada), 'doc pairs, differences:', failures)
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
