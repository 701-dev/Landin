#!/usr/bin/env python3
"""Native CLI integration. Run with LANDIN_REFINE naming the built compiler."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from temporary_git import environment   # noqa: E402

REFINE = os.environ.get('LANDIN_REFINE')
PROJECT = Path(__file__).resolve().parents[2] / 'compiler/tests/projects/three'
FETCHED = PROJECT.parent / 'fetched'


def copy_project(root):
    """The checked-in project, copied, since a build writes into it."""
    for package in ('app', 'util', 'deep', 'blink'):
        shutil.copytree(PROJECT / package, Path(root) / package)
SOURCE = 'public main: () -> (code: i32) = code = 0 end main\n'


@unittest.skipUnless(REFINE, 'set LANDIN_REFINE for native CLI integration')
class NativeCLI(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='landin cli native ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.refine = str(Path(REFINE).resolve())
        (self.root / 'main.ldn').write_text(SOURCE)

    def run_cli(self, *args, status=0):
        result = subprocess.run([self.refine, *args], cwd=self.root,
                                text=True, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result

    def test_python_columns(self):
        root = Path(__file__).resolve().parents[2]
        subprocess.run([sys.executable, 'compiler/tests/python_columns.py', self.refine],
                       cwd=root, check=True, timeout=120)

    def assert_version(self, expected=None):
        machine = self.run_cli('version', '--json')
        self.assertEqual(machine.stderr, '')
        self.assertEqual(self.run_cli('--version', '--json').stdout, machine.stdout)
        info = json.loads(machine.stdout)
        self.assertEqual(set(info), {'schema', 'compiler', 'version', 'revision',
                                    'source_digest', 'dirty', 'mode', 'host_triplet',
                                    'library', 'citations', 'split_commands'})
        self.assertEqual(info['schema'], 1)
        self.assertEqual(info['compiler'], 'refine')
        self.assertIs(type(info['dirty']), bool)
        self.assertIn(info['mode'], ('debug', 'release'))
        self.assertRegex(info['revision'], r'^(?:[0-9a-f]{40}|unknown)$')
        self.assertRegex(info['source_digest'], r'^[0-9a-f]{64}$')
        self.assertIsInstance(info['host_triplet'], str)
        self.assertTrue(info['host_triplet'])
        if info['version'] is not None:
            self.assertRegex(info['version'], r'^[0-9]+(?:\.[0-9]+)+$')
        # The library beside the compiler, or null when it has none.
        if info['library'] is not None:
            self.assertTrue(os.path.isdir(os.path.join(info['library'], 'core')))
        if expected is not None:
            self.assertEqual(info, expected)
        label = info['version'] if info['version'] is not None else 'dev'
        banner = 'refine ' + label
        if info['version'] is None or info['dirty']:
            origin = ('source ' + info['source_digest'][:8]
                      if info['revision'] == 'unknown' else info['revision'][:8])
            banner += ' (' + origin + (', dirty' if info['dirty'] else '') + ')'
        human = self.run_cli('version')
        self.assertEqual(human.stderr, '')
        library = info['library'] if info['library'] is not None else 'none'
        # D1487: the citations explain reads, and whether it can.
        said = {'readable': 'readable',
                'other-sources': 'readable, generated from other compiler sources',
                'missing': 'not there', 'unreadable': 'cannot be read',
                'other-format': 'written for another refine'}
        citations = info['citations']
        if info['library'] is None:
            self.assertIsNone(citations)
            cited = 'none'
        else:
            self.assertEqual(citations['path'],
                             os.path.join(info['library'], 'citations.txt'))
            cited = citations['path'] + ', ' + said[citations['state']]
        # D1487: each split command this refine was built with.
        splits = ''.join(
            'split command ' + item['name'] + ': '
            + ('missing' + (', ' + item['path'] if item['path'] else '')
               if item['state'] == 'missing'
               else item['path'] if item['state'] == 'compatible'
               else item['path'] + ', incompatible: ' + item['reason'])
            + '\n' for item in info['split_commands']) or 'split commands: none\n'
        self.assertEqual(human.stdout, banner + '\nlibrary: ' + library + '\n'
                         + 'citations: ' + cited + '\n' + splits)
        self.assertEqual(self.run_cli('--version').stdout, human.stdout)
        return info

    def test_version_identity_and_banner(self):
        self.assert_version()

    @unittest.skipUnless(os.environ.get('LANDIN_VERSION_PROBES') == '1',
                         'set LANDIN_VERSION_PROBES=1 for isolated rebuild probes')
    def test_version_checkout_transitions(self):
        # Native compiler rebuilds are deliberate host effects. All Git state,
        # tags and edits belong to this temporary independent clone, never to
        # the checkout supplying the test or its built compiler.
        source = Path(__file__).resolve().parents[2]
        checkout = self.root / 'checkout'

        def command(*args):
            result = subprocess.run(args, cwd=checkout if checkout.exists() else source,
                                    text=True, capture_output=True, timeout=60,
                                    env=environment())
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result.stdout

        command('git', 'clone', '--no-local', '--quiet', str(source), str(checkout))
        paths = subprocess.check_output(['git', '-C', str(source), 'ls-files', '-z'])
        for name in paths.decode().split('\0'):
            if not name:
                continue
            original, copied = source / name, checkout / name
            if copied.is_symlink() or copied.exists():
                copied.unlink()
            if original.exists() or original.is_symlink():
                copied.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(original, copied, follow_symlinks=False)
        command('git', 'add', '-u')
        command('git', 'commit', '--quiet', '--allow-empty',
                '-m', 'Isolated version probe snapshot')
        revision = command('git', 'rev-parse', 'HEAD').strip()
        identity = runpy.run_path(str(checkout / 'scripts/build_identity.py'))['identity']
        env = dict(os.environ, LANDIN_BUILD_TAG='version-probe', LANDIN_BUILD_MODE='debug')
        host_triplet = json.loads(self.run_cli('version', '--json').stdout)['host_triplet']
        self.refine = str(checkout / 'compiler/ada/build/version-probe/debug/bin/refine')

        def probe(version, dirty, known_revision=revision):
            result = subprocess.run(['./scripts/dev-build.sh', '--compiler-only', '-j2'],
                                    cwd=checkout, env=env, text=True, capture_output=True,
                                    timeout=900)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            recorded_revision, digest, recorded_dirty, mode, recorded_version = identity(checkout, 'debug')
            self.assertEqual((recorded_revision, recorded_dirty, recorded_version),
                             (known_revision, dirty, version or ''))
            info = self.assert_version(dict(schema=1, compiler='refine', version=version,
                                           revision=known_revision, source_digest=digest,
                                           dirty=dirty, mode=mode,
                                           host_triplet=host_triplet,
                                           library=str(checkout.resolve())))
            print('version probe:', json.dumps(info, sort_keys=True), flush=True)
            return digest

        documentation = checkout / 'README.md'
        original = documentation.read_bytes()
        tag = 'v9999.0.0'
        self.assertEqual(command('git', 'tag', '--list', tag).strip(), '',
                         'probe tag must be exclusively owned')
        tagged = False
        git_directory = checkout / '.git'
        hidden_git = self.root / 'probe-git-metadata'
        try:
            clean_digest = probe(None, False)
            documentation.write_bytes(original + b'\nVersion probe.\n')
            self.assertEqual(probe(None, True), clean_digest)
            documentation.write_bytes(original)
            command('git', 'tag', tag)
            tagged = True
            self.assertEqual(probe('9999.0.0', False), clean_digest)
            documentation.write_bytes(original + b'\nTagged version probe.\n')
            self.assertEqual(probe('9999.0.0', True), clean_digest)
            documentation.write_bytes(original)
            command('git', 'tag', '-d', tag)
            tagged = False
            git_directory.rename(hidden_git)
            self.assertEqual(probe(None, False, 'unknown'), clean_digest)
        finally:
            if hidden_git.exists():
                hidden_git.rename(git_directory)
            documentation.write_bytes(original)
            if tagged:
                command('git', 'tag', '-d', tag)
        self.assertEqual(command('git', 'status', '--porcelain', '--untracked-files=no'), '')
        self.assertEqual(command('git', 'tag', '--points-at', 'HEAD'), '')

    def test_warning_controls(self):
        (self.root / 'warnings.ldn').write_text(
            'public main: () -> (code: i32) =\n'
            'mut value: i32 = 1\nunused: i32 = 42\n'
            'code = value - 1\nend main\n')

        def diagnostics(*controls, status=0):
            result = self.run_cli('check', 'warnings.ldn', '--diagnostics=json',
                                  *controls, status=status)
            return [json.loads(line) for line in result.stderr.splitlines()]

        original = diagnostics()
        self.assertEqual([d['code'] for d in original], ['L0326', 'L0349'])
        self.assertEqual(diagnostics('--warnings=default'), original)
        self.assertEqual(diagnostics('--warnings=all'), original)
        self.assertEqual(diagnostics('--warnings=none'), [])
        self.assertEqual(diagnostics('--allow=all'), [])
        self.assertEqual(diagnostics('--warn=all', '--warnings=none'), original)
        self.assertEqual(diagnostics('--deny=all', '--allow=all'), [])
        self.assertEqual(diagnostics('--allow=all', '--warn=L0349'), [original[1]])
        denied = diagnostics('--allow=all', '--deny=L0326', status=1)
        self.assertEqual(len(denied), 1)
        self.assertEqual(denied[0]['severity'], 'error')
        for field in ('code', 'message', 'labels', 'fixes'):
            self.assertEqual(denied[0][field], original[0][field])
        self.assertEqual(denied[0]['notes'][:-1], original[0]['notes'])
        self.assertIn('denied by command-line policy', denied[0]['notes'][-1])
        for style in ('human', 'short'):
            result = self.run_cli('check', 'warnings.ldn', '--deny=all',
                                  '--diagnostics=' + style, status=1)
            self.assertIn('error[L0326]', result.stderr)
            self.assertIn('error[L0349]', result.stderr)
            self.assertIn('warning denied by command-line policy' if style == 'short'
                          else 'warning was denied by command-line policy', result.stderr)
            normal = self.run_cli('check', 'warnings.ldn', '--diagnostics=' + style)
            self.assertNotIn('denied by command-line policy', normal.stderr)
        for path in ('program', 'program.d', 'build.json', 'stage.json'):
            (self.root / path).write_text('preserved')
        self.run_cli('compile', 'warnings.ldn', '--deny=all', '-vv',
                     '-o=program', '--depfile=program.d',
                     '--build-report=build.json', '--stage-report=stage.json',
                     status=1)
        for path in ('program', 'program.d', 'build.json', 'stage.json'):
            self.assertEqual((self.root / path).read_text(), 'preserved')
        self.assertFalse((self.root / 'program.s').exists())
        self.run_cli('compile', 'warnings.ldn', '--allow=all', '-o=allowed')
        self.assertEqual(subprocess.run([str(self.root / 'allowed')]).returncode, 0)
        (self.root / 'bad.ldn').write_text('@')
        self.run_cli('check', 'bad.ldn', '--warnings=none', '--allow=all', status=1)
        for flag in ('--warn=L0001', '--deny=L9999', '--allow=bad',
                     '--warnings=some'):
            self.run_cli('check', 'missing.ldn', flag, status=2)
        self.run_cli('--warn=all', 'check', 'missing.ldn', status=2)
        self.run_cli('missing.ldn', '--warn=all', status=2)
        advisory = Path(__file__).resolve().parents[2] / 'compiler/tests/fixtures/negative/warning-advisory/program.ldn'
        result = self.run_cli('check', str(advisory), '--diagnostics=json')
        emitted = [json.loads(line) for line in result.stderr.splitlines()]
        self.assertEqual([d['code'] for d in emitted],
                         ['L0326', 'L0349', 'L0349', 'L0349'])
        self.assertTrue(all(d['fixes'] == [] for d in emitted))

    def test_help_queries_compile_and_tool_trace(self):
        helps = [self.run_cli(*args).stdout for args in
                 (('compile', '--help'), ('--help', 'compile'), ('help', 'compile'))]
        self.assertEqual(helps[0], helps[1])
        self.assertEqual(helps[0], helps[2])
        #  D6373: build is built in, and answers its help.
        self.assertIn('usage: refine build',
                      self.run_cli('build', '--help').stdout)
        self.run_cli('--target=linux-x86-64', '--version', status=2)
        misuse = self.run_cli('check', '--emit=asm', status=2)
        machine = self.run_cli('check', '--emit=asm', '--diagnostics=json', status=2)
        code = json.loads(machine.stderr.splitlines()[0])['code']
        self.assertIn('error[' + code + ']', misuse.stderr)
        info = json.loads(self.run_cli('version', '--json').stdout)
        self.assertRegex(info['revision'], r'^[0-9a-f]{40}$|^unknown$')
        self.assertRegex(info['source_digest'], r'^[0-9a-f]{64}$')
        self.assertIn('targets', json.loads(self.run_cli('targets', '--json').stdout))
        self.run_cli('check', 'main.ldn')
        traced = self.run_cli('compile', '-v', '--verbose', 'main.ldn', '-o', 'program')
        self.assertIn('run [', traced.stderr)
        self.assertEqual(subprocess.run([str(self.root / 'program')]).returncode, 0)
        second = self.run_cli('compile', '-vv', 'main.ldn', '-o', 'program')
        self.assertIn('run [', second.stderr)
        planned = self.run_cli('compile', '--dry-run', '-v', '--build-mode=release',
                               '--optimize=speed', '--specialize=off', 'main.ldn')
        self.assertIn('build-mode=release; optimize=speed; specialize=off', planned.stderr)

    def test_literal_operands_color_quiet_and_json(self):
        for name in ('-literal.ldn', '@literal.ldn', 'fmt'):
            (self.root / name).write_text(SOURCE)
            self.run_cli('check', '--', name)
        (self.root / 'bad.ldn').write_text('@')
        human = self.run_cli('check', 'bad.ldn', status=1).stderr
        never = self.run_cli('check', '--color=never', 'bad.ldn', status=1).stderr
        quiet = self.run_cli('check', '--quiet', 'bad.ldn', status=1).stderr
        always = self.run_cli('check', '--color=always', 'bad.ldn', status=1).stderr
        self.assertEqual(human, never)
        self.assertEqual(human, quiet)
        self.assertIn('\x1b[', always)
        self.assertEqual(human, re.sub(r'\x1b\[[0-9;]*m', '', always))
        structured = self.run_cli('check', '--diagnostics=json', 'bad.ldn', status=1)
        self.assertEqual(structured.stdout, '')
        rows = [json.loads(line) for line in structured.stderr.splitlines()]
        self.assertTrue(rows)
        self.assertTrue(all(row['schema'] == 1 for row in rows))
        (self.root / 'warning.ldn').write_text(
            'public f: () -> none = mut value: i32 = 1 end f\n')
        warning = self.run_cli('check', 'warning.ldn').stderr
        self.assertIn('warning[', warning)
        self.assertEqual(warning, self.run_cli('check', '--quiet', 'warning.ldn').stderr)

    def test_json_fix_transport(self):
        fixtures = Path(__file__).resolve().parents[2] / 'compiler/tests/fixtures/negative'
        cases = [('mut-never-written', 0, 'L0326'),
                 ('unused-pure-local', 0, 'L0349'),
                 ('misspelt-name-is-offered-its-neighbour', 1, 'L0201')]
        for fixture, status, code in cases:
            with self.subTest(fixture=fixture):
                source = self.root / (fixture + '.ldn')
                source.write_bytes(next((fixtures / fixture).glob('*.ldn')).read_bytes())
                run = self.run_cli('check', '--diagnostics=json', str(source), status=status)
                self.assertEqual(run.stdout, '')
                rows = [json.loads(line) for line in run.stderr.splitlines()]
                self.assertGreaterEqual(len(rows), 2)
                self.assertIn(code, [row['code'] for row in rows])
                for row in rows:
                    self.assertEqual(row['kind'], 'diagnostic')
                    self.assertTrue(row['labels'])
                    self.assertTrue(row['fixes'])
                    self.assertIsInstance(row['notes'], list)
                    for label in row['labels']:
                        self.assertEqual(label['path'], str(source))
                        self.assertEqual(bytes.fromhex(label['path_hex']).decode(), str(source))
                    for fix in row['fixes']:
                        self.assertIn(fix['applicability'], ('exact', 'likely'))
                        self.assertTrue(fix['edits'])
                        for edit in fix['edits']:
                            self.assertEqual(edit['path'], str(source))
                            self.assertEqual(bytes.fromhex(edit['path_hex']).decode(), str(source))
                            self.assertIsInstance(edit['first_byte'], int)
                            self.assertIsInstance(edit['last_byte'], int)
                            self.assertIsInstance(edit['replacement'], str)
                if status == 0:
                    self.assertTrue(all(row['severity'] == 'warning' for row in rows))
                    self.assertTrue(any(row['notes'] for row in rows))
                else:
                    self.assertTrue(any(len(row['fixes']) == 3 for row in rows))
        source = self.root / 'likely.ldn'
        source.write_text('public f: () -> none = value: i32 = 1 value = 2 end f\n')
        run = self.run_cli('check', '--diagnostics=json', '-v', str(source), status=1)
        rows = [json.loads(line) for line in run.stderr.splitlines()]
        diagnostic = next(row for row in rows if row['kind'] == 'diagnostic')
        self.assertEqual(diagnostic['code'], 'L0303')
        self.assertEqual(diagnostic['fixes'][0]['applicability'], 'likely')
        self.assertGreater(len(diagnostic['labels']), 1)
        self.assertTrue(any(row['kind'] == 'trace' for row in rows))

    @unittest.skipUnless(os.path.exists('/dev/full'),
                         'needs /dev/full, which Linux has')
    def test_the_numbered_output_program_reports_a_full_standard_output(self):
        # docs/library.md's numbered-output program flushes its writer and
        # checks the flush; nothing else made that flush fail, so dropping
        # the check from page and fixture alike passed.  With standard
        # output on /dev/full the flush fails, and the program says so.
        checkout = Path(__file__).resolve().parents[2]
        fixture = checkout / 'compiler/tests/fixtures/runtime/library-common-tasks'
        program = self.root / 'number'
        self.run_cli('compile', '--root', str(checkout),
                     str(fixture / 'main.ldn'), '-o', str(program))
        with open('/dev/full', 'w') as full:
            run = subprocess.run([str(program), 'input.txt'], cwd=fixture,
                                 stdout=full, stderr=subprocess.PIPE,
                                 text=True, timeout=60)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(run.stderr,
                         'standard output: input or output failed\n')

    def test_test_runs_a_modules_tests(self):
        # D6362-D6367: refine test compiles a module with its *_test.ldn
        # files and runs it here, a failed check reported at its line.
        module = self.root / 'geometry'
        module.mkdir()
        (module / 'geometry.ldn').write_text(
            'area: (width: u64, height: u64) -> (result: u64) =\n'
            '    result = width * height\n'
            'end area\n')
        (module / 'geometry_test.ldn').write_text(
            'import core/test\n'
            '\n'
            'test_area: (inout each: test.case) -> none =\n'
            '    test.equal_u64(each, area(2, 3), 6)\n'
            'end test_area\n'
            '\n'
            'test_perimeter: (inout each: test.case) -> none =\n'
            '    test.equal_u64(each, area(2, 3), 10)\n'
            '    test.check(each, area(0, 4) == 1, "nothing has no area")\n'
            'end test_perimeter\n')
        failed = self.run_cli('test', 'geometry', status=1)
        self.assertEqual(failed.stdout,
                         'geometry: test_area: ok\n'
                         'geometry: test_perimeter: FAILED\n'
                         '    geometry/geometry_test.ldn:8:5: expected 10, got 6\n'
                         '    geometry/geometry_test.ldn:9:5: nothing has no area\n'
                         'geometry: 1 passed, 1 failed\n', failed.stderr)
        passed = self.run_cli('test', '--filter=area', 'geometry')
        self.assertEqual(passed.stdout,
                         'geometry: test_area: ok\ngeometry: 1 passed\n')
        # A test file is no part of the module anywhere else.
        (module / 'main.ldn').write_text(SOURCE)
        self.run_cli('check', 'geometry/main.ldn', 'geometry/geometry.ldn')
        self.run_cli('check', '--root', '.', 'geometry')
        # The library's own module, by its import path.
        library = self.run_cli('test', 'core/fault')
        self.assertRegex(library.stdout,
                         r'^(core/fault: test_[a-z_]+: ok\n){4}'
                         r'core/fault: 4 passed\n$')

    def test_fmt_check_stdout_and_rewrite(self):
        # D358 and D359 as a user meets them, unprivileged: every
        # line out of the layout is reported with the line it should be,
        # --stdout prints the layout and writes nothing, and the plain
        # command rewrites the file it was given.
        loose = 'f: () -> none =\n  g()\n\n\n      h()\nend f\n'
        laid = 'f: () -> none =\n    g()\n\n    h()\nend f\n'
        source = self.root / 'loose.ldn'
        source.write_text(loose)
        checked = self.run_cli('fmt', '--check', 'loose.ldn', status=1)
        self.assertEqual(checked.stderr.count('error[L0008]'), 3)
        # D385: the line is marked where the layout changes it.
        self.assertIn('loose.ldn:2:3', checked.stderr)
        self.assertIn('the layout writes it `    g()`, which differs from'
                      ' column 3', checked.stderr)
        self.assertIn('loose.ldn:4:1', checked.stderr)
        self.assertIn('the layout removes it', checked.stderr)
        self.assertIn('the layout writes it `    h()`', checked.stderr)
        printed = self.run_cli('fmt', '--stdout', 'loose.ldn')
        self.assertEqual(printed.stdout, laid)
        self.assertEqual(source.read_text(), loose)
        self.assertIn('--stdout', self.run_cli('fmt', '--help').stdout)
        self.run_cli('fmt', '--check', '--stdout', 'loose.ldn', status=2)
        inode = source.stat().st_ino
        rewritten = self.run_cli('fmt', 'loose.ldn')
        self.assertEqual(rewritten.stderr, '')
        self.assertEqual(source.read_text(), laid)
        self.assertEqual(source.stat().st_ino, inode)
        self.run_cli('fmt', '--check', 'loose.ldn')

    def test_fix_applies_exact_fixes_in_place(self):
        # D1847 as a user meets it: --check lists the fixes and writes
        # nothing; the plain command applies the closer's fix, then the
        # `mut` fix the parser's refusal hid, into the same file, and a
        # rooted program's imported module is fixed beside its entry.
        broken = ('public f: () -> (result: i32) =\n'
                  'mut value: i32 = 1\nresult = value\nend g\n')
        fixed = ('public f: () -> (result: i32) =\n'
                 'value: i32 = 1\nresult = value\nend f\n')
        source = self.root / 'broken.ldn'
        source.write_text(broken)
        checked = self.run_cli('fix', '--check', 'broken.ldn', status=1)
        self.assertEqual(checked.stdout.splitlines(),
                         ['broken.ldn:4:5: L0109: close it with `end f`',
                          'broken.ldn:2:1: L0326: declare `value` without `mut`'])
        self.assertIn('error[L0109]', checked.stderr)
        self.assertEqual(source.read_text(), broken)
        inode = source.stat().st_ino
        run = self.run_cli('fix', 'broken.ldn')
        self.assertEqual(run.stdout, checked.stdout)
        self.assertEqual(run.stderr, '')
        self.assertEqual(source.read_text(), fixed)
        self.assertEqual(source.stat().st_ino, inode)
        self.assertEqual(self.run_cli('fix', 'broken.ldn').stdout, '')
        app = self.root / 'app'
        (app / 'util').mkdir(parents=True)
        (app / 'main.ldn').write_text(
            'import util\npublic main: () -> (code: i32) =\n'
            '    code = util.one()\nend main\n')
        (app / 'util' / 'util.ldn').write_text(
            'public one: () -> (result: i32) =\n'
            '    mut value: i32 = 1\n    result = value\nend one\n')
        run = self.run_cli('fix', '--root', 'app', 'app/main.ldn')
        self.assertIn('L0326', run.stdout)
        self.assertNotIn('mut', (app / 'util' / 'util.ldn').read_text())

    def test_fix_applies_only_the_codes_named(self):
        # D2186: --code limits refine fix to one code's fixes, as a
        # migration off a removed form wants, leaving a warning's fix the
        # program keeps on purpose; the report is still the whole check's.
        broken = ('public f: () -> (result: i32) =\n'
                  'mut value: i32 = 1\nresult = value\nend g\n')
        closed = ('public f: () -> (result: i32) =\n'
                  'mut value: i32 = 1\nresult = value\nend f\n')
        source = self.root / 'only.ldn'
        source.write_text(broken)
        run = self.run_cli('fix', '--code=L0109', 'only.ldn')
        self.assertEqual(run.stdout.splitlines(),
                         ['only.ldn:4:5: L0109: close it with `end f`'])
        self.assertIn('warning[L0326]', run.stderr)
        self.assertEqual(source.read_text(), closed)
        self.assertEqual(self.run_cli('fix', '--code', 'L0109',
                                      'only.ldn').stdout, '')
        both = self.run_cli('fix', '--code=L0109', '--code=L0326', 'only.ldn')
        self.assertIn('L0326', both.stdout)
        self.assertNotIn('mut', source.read_text())
        refused = self.run_cli('fix', '--code=L0002', 'only.ldn', status=2)
        self.assertIn('--code takes a code whose diagnostics can carry a fix',
                      refused.stderr)
        self.assertIn('refine explain L0002', refused.stderr)
        self.run_cli('fix', '--code=L9999', 'only.ldn', status=2)
        self.run_cli('check', '--code=L0109', 'only.ldn', status=2)

    def test_fmt_takes_a_directory(self):
        # D385: a directory is the .ldn files under it, a dot-named
        # directory left out, and one holding no source is refused.
        loose = 'f: () -> none =\n  g()\nend f\n'
        laid = 'f: () -> none =\n    g()\nend f\n'
        tree = self.root / 'tree'
        (tree / 'inner').mkdir(parents=True)
        (tree / '.hidden').mkdir()
        (tree / 'empty').mkdir()
        (tree / 'top.ldn').write_text(loose)
        (tree / 'inner' / 'deep.ldn').write_text(loose)
        (tree / '.hidden' / 'kept.ldn').write_text(loose)
        (tree / 'inner' / 'notes.txt').write_text(loose)
        checked = self.run_cli('fmt', '--check', 'tree', status=1)
        self.assertEqual(checked.stderr.count('error[L0008]'), 2)
        self.assertIn('tree/inner/deep.ldn:2:3', checked.stderr)
        self.assertIn('tree/top.ldn:2:3', checked.stderr)
        self.assertNotIn('.hidden', checked.stderr)
        self.run_cli('fmt', 'tree')
        self.assertEqual((tree / 'top.ldn').read_text(), laid)
        self.assertEqual((tree / 'inner' / 'deep.ldn').read_text(), laid)
        self.assertEqual((tree / '.hidden' / 'kept.ldn').read_text(), loose)
        self.assertEqual((tree / 'inner' / 'notes.txt').read_text(), loose)
        self.run_cli('fmt', '--check', 'tree')
        empty = self.run_cli('fmt', '--check', 'tree/empty', status=2)
        self.assertIn('fmt found no .ldn source under tree/empty',
                      empty.stderr)

    def contributed_tool(self):
        """A contributed refine-ltest on a directory put first on PATH."""
        tools = self.root / 'tools'
        tools.mkdir()
        tool = tools / 'refine-ltest'
        tool.write_text(
            '#!/bin/sh\n'
            'case "$1" in\n'
            #  D1486: a description does not depend on its caller, so
            #  it is asked for without the caller's LANDIN_REFINE (V3-17);
            #  and each time it is asked for is logged (V3-12).
            '--describe) echo describe >> "$0.asked"\n'
            '  [ -z "${LANDIN_REFINE+set}" ] || exit 9\n'
            '  printf \'%s\\n\' \'{"format":"landin-command-1",'
            '"name":"ltest","summary":"a test tool","codes":["LTX"]}\';;\n'
            'explain) printf \'LTX explains %s\\n\' "$2"; exit 4;;\n'
            '--complete) shift 2; printf \'%s\\n\' "alpha$#" beta;;\n'
            '*) printf \'[%s]\' "$@"; printf \'\\n%s\\n\' "$LANDIN_REFINE"; exit 3;;\n'
            'esac\n')
        tool.chmod(0o755)
        env = dict(os.environ, PATH=str(tools) + os.pathsep + os.environ['PATH'],
                   LANDIN_REFINE='/elsewhere/refine')
        return tool, env

    def test_contributed_command_on_path(self):
        """D1384-D1387, D1486: a contributed tool on PATH, run natively."""
        tool, env = self.contributed_tool()

        def run(*args):
            return subprocess.run([self.refine, *args], cwd=self.root, env=env,
                                  text=True, capture_output=True, timeout=60)

        #  V3-12: `refine version` describes the shipped commands, and
        #  runs no contributed one, whose line it would not print.
        self.assertEqual(run('version').returncode, 0)
        self.assertEqual(run('--version').returncode, 0)
        self.assertFalse(Path(str(tool) + '.asked').exists())
        ran = run('ltest', '--json', '', 'two words', '@file')
        self.assertEqual(ran.returncode, 3, ran.stderr)
        # Its words exactly as written, and the refine that dispatched it,
        # whatever LANDIN_REFINE said before.
        self.assertEqual(ran.stdout, '[--json][][two words][@file]\n'
                         + self.refine + '\n')
        explained = run('explain', 'LTX0007')
        self.assertEqual(explained.returncode, 4, explained.stderr)
        self.assertEqual(explained.stdout,
                         'LTX0007 is explained by refine-ltest at ' + str(tool)
                         + ', not by Landin\nLTX explains LTX0007\n')
        unclaimed = run('explain', 'QQX0007')
        self.assertEqual(unclaimed.returncode, 2)
        self.assertIn('no refine-NAME command on PATH claims it', unclaimed.stderr)
        listed = run('help')
        #  The shipped commands come first under the heading, then the
        #  contributed ones.
        external = listed.stdout.partition('\nExternal commands:\n')[2]
        self.assertIn('\n  ltest       a test tool (' + str(tool) + ')\n',
                      '\n' + external.partition('\n\n')[0] + '\n')
        tool.write_text('#!/bin/sh\nprintf \'{"format":"landin-command-1",'
                        '"name":"ltest","summary":"s","codes":["L"]}\'\n')
        refused = run('ltest')
        self.assertEqual(refused.returncode, 1)
        self.assertIn('error[L0695]: refine-ltest at ' + str(tool), refused.stderr)
        self.assertIn('claims L', refused.stderr)

    def test_path_scan_passes_what_it_cannot_read(self):
        """V3-19: an entry of a PATH directory whose attributes cannot be
        read, a link to itself, does not end the directory's scan."""
        tools = self.root / 'tools'
        tools.mkdir()
        for index in range(40):
            (tools / f'refine-loop{index}').symlink_to(f'refine-loop{index}')
        tool = tools / 'refine-lone'
        tool.write_text(
            '#!/bin/sh\n'
            'printf \'%s\\n\' \'{"format":"landin-command-1",'
            '"name":"lone","summary":"the one that runs","codes":["LNE"]}\'\n')
        tool.chmod(0o755)
        env = dict(os.environ,
                   PATH=str(tools) + os.pathsep + os.environ['PATH'])
        listed = subprocess.run([self.refine, 'help'], cwd=self.root, env=env,
                                text=True, capture_output=True, timeout=60)
        self.assertIn('  lone        the one that runs', listed.stdout,
                      listed.stderr)

    def test_contributed_name_is_exact(self):
        """V3-16: `refine NAME` runs a program named exactly refine-NAME, not
        one whose name only begins and ends so."""
        tools = self.root / 'tools'
        tools.mkdir()
        tool = tools / 'refine-twicerefine-twice'
        tool.write_text('#!/bin/sh\ntouch "$0.ran"\nexit 0\n')
        tool.chmod(0o755)
        env = dict(os.environ,
                   PATH=str(tools) + os.pathsep + os.environ['PATH'])
        ran = subprocess.run([self.refine, 'twice'], cwd=self.root, env=env,
                             text=True, capture_output=True, timeout=60)
        self.assertEqual(ran.returncode, 2, ran.stderr)
        self.assertIn('unknown command', ran.stderr)
        self.assertFalse(Path(str(tool) + '.ran').exists())

    def test_tools_not_found_in_the_working_directory(self):
        """V3-18: an empty PATH element, or an unset PATH, is no directory
        when refine looks a tool up, as it is none for Programs_On_Path:
        a tool in the directory refine runs in is not run."""
        tool = self.root / 'landin-test-cc'
        tool.write_text('#!/bin/sh\ntouch "$0.ran"\nexit 1\n')
        tool.chmod(0o755)
        for search in (':' + os.environ['PATH'], None):
            env = dict(os.environ)
            if search is None:
                env.pop('PATH')
            else:
                env['PATH'] = search
            ran = subprocess.run(
                [self.refine, 'compile', 'main.ldn', '-o', 'main',
                 '--toolchain=landin-test-cc'], cwd=self.root, env=env,
                text=True, capture_output=True, timeout=60)
            self.assertNotEqual(ran.returncode, 0, ran.stderr)
            self.assertIn('cannot run landin-test-cc', ran.stderr)
            self.assertFalse(Path(str(tool) + '.ran').exists(), search)

    def write_project(self):
        """compiler/tests/projects/three copied here: an application that
        needs a library, which needs a third, and a firmware program that
        needs the library too."""
        copy_project(self.root)

    def run_in(self, directory, *args, status=0, env=None):
        result = subprocess.run([self.refine, *args], cwd=self.root / directory,
                                text=True, capture_output=True, timeout=120,
                                env=env)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result

    def test_build_builds_a_project(self):
        """D6369-D6374: refine build and refine test read a project's
        landin.package files, its local needs, options and profiles."""
        self.write_project()
        # A contributed refine-build is not what `refine build` runs.
        tools = self.root / 'build-tools'
        tools.mkdir()
        tool = tools / 'refine-build'
        tool.write_text('#!/bin/sh\ntouch "$0.ran"\nexit 5\n')
        tool.chmod(0o755)
        env = dict(os.environ, PATH=str(tools) + os.pathsep + os.environ['PATH'])
        built = self.run_in('app', 'build', env=env)
        self.assertEqual(built.stdout,
                         'built hello: .landin/build/default/hello\n')
        self.assertFalse(Path(str(tool) + '.ran').exists())
        program = self.root / 'app/.landin/build/default/hello'
        self.assertEqual(subprocess.run([str(program)], timeout=60).returncode, 2)
        # A profile's option, and the command line's over it.
        self.run_in('.', 'build', '--profile=big', 'app')
        big = self.root / 'app/.landin/build/big/hello'
        self.assertEqual(subprocess.run([str(big)], timeout=60).returncode, 42)
        self.run_in('app', 'build', '--profile=big', '--option=loud=false')
        self.assertEqual(subprocess.run([str(big)], timeout=60).returncode, 2)
        # The library is checked; its tests run from its own directory.
        self.assertEqual(self.run_in('util', 'build').stdout,
                         'checked demo/util/text\n')
        self.assertEqual(self.run_in('util', 'test').stdout,
                         'demo/util/text: test_twice: ok\n'
                         'demo/util/text: 1 passed\n')
        # A phantom import: demo/deep is util's need, not app's.
        (self.root / 'app/greet/extra.ldn').write_text(
            'import demo/deep/inner\n'
            'extra: () -> (result: i32) =\n'
            '    result = inner.seven()\n'
            'end extra\n')
        refused = self.run_in('app', 'build', status=1)
        self.assertIn('error[L0704]', refused.stderr)
        self.assertIn('add a needs line for demo/deep to demo/app', refused.stderr)
        (self.root / 'app/greet/extra.ldn').unlink()
        # -v says what was asked; -vv also traces every tool run.
        traced = self.run_in('app', 'build', '-vv')
        self.assertIn('refine build: host=', traced.stderr)
        self.assertIn('run [', traced.stderr)
        # A manifest out of its form is refused at its word.
        (self.root / 'deep/landin.package').write_text(
            'package demo/deep\nkind library\nneeds ..\\up\n')
        refused = self.run_in('app', 'build', status=1)
        self.assertIn('error[L0702]', refused.stderr)
        self.assertIn(os.path.join('..', 'deep', 'landin.package')
                      .replace(os.sep, '/') + ':3:7', refused.stderr)

    def git(self, cwd, *args):
        subprocess.run(['git', *args], cwd=cwd, env=environment(),
                       check=True, capture_output=True, timeout=60)

    def remote_package(self, name, files, tags):
        """A repository of demo/NAME, served at example.com/demo/NAME
        through Git's url.insteadOf: each tag of TAGS after writing its
        files, FILES a function of the tag."""
        source = self.root / 'src' / name
        source.mkdir(parents=True)
        self.git(source, 'init', '-q', '-b', 'main')
        for tag in tags:
            for path, text in files(tag).items():
                (source / path).parent.mkdir(parents=True, exist_ok=True)
                (source / path).write_text(text)
            self.git(source, 'add', '-A')
            self.git(source, 'commit', '-q', '-m', tag)
            self.git(source, 'tag', tag)
        bare = self.root / 'repos/demo' / name
        if bare.exists():
            shutil.rmtree(bare)
        bare.parent.mkdir(parents=True, exist_ok=True)
        self.git(self.root, 'clone', '-q', '--bare', str(source), str(bare))

    WORDS = 'public seven: () -> (result: i32) =\n    result = %d\nend seven\n'

    def fetch_world(self, hooks=''):
        """Repositories of demo/words and demo/greet served at example.com
        through Git's url.insteadOf, a cache, and the application `app`
        that needs both: (env, app, manifest)."""
        if not shutil.which('git'):
            self.skipTest('no git on PATH')
        words = self.WORDS
        self.remote_package('words', lambda tag: {
            'landin.package': 'package demo/words\nkind library\n',
            'text/text.ldn': words % {'v1.0.0': 7, 'v1.1.0': 8, 'v1.2.0': 9,
                                      'v2.0.0': 20}[tag]},
            ['v1.0.0', 'v1.1.0', 'v1.2.0', 'v2.0.0'])
        self.remote_package('greet', lambda tag: {
            'landin.package': 'package demo/greet\nkind library\n'
                              'needs example.com/demo/words v1.1.0\n',
            'hi/hi.ldn': 'import demo/words/text\n'
                         'public twice: () -> (result: i32) =\n'
                         '    result = text.seven() * 2\nend twice\n'},
            ['v1.0.0'])
        config = self.root / 'gitconfig'
        config.write_text('[url "%s/"]\n\tinsteadOf = https://example.com/\n'
                          '[protocol "file"]\n\tallow = always\n'
                          % (self.root / 'repos').as_uri() + hooks)
        env = dict(os.environ, GIT_CONFIG_GLOBAL=str(config),
                   GIT_CONFIG_NOSYSTEM='1', LANDIN_CACHE=str(self.root / 'cache'))
        app = self.root / 'app'
        (app / 'cmd').mkdir(parents=True)
        manifest = ('package demo/app\nkind program\nprogram hello cmd\n'
                    'needs example.com/demo/words v1.0.0\n'
                    'needs example.com/demo/greet v1.0.0\n')
        (app / 'landin.package').write_text(manifest)
        (app / 'cmd/main.ldn').write_text(
            'import demo/words/text\nimport demo/greet/hi\n'
            'public main: () -> (code: i32) =\n'
            '    code = text.seven() + hi.twice()\nend main\n')
        return env, app, manifest

    def test_fetch_locks_and_vendors(self):
        """D6389-D6397: refine fetch fetches remote needs with Git into the
        cache, locks them, vendors them, and refine build reads them from
        there alone, offline, verifying every tree."""
        env, app, manifest = self.fetch_world()
        words = self.WORDS
        program = app / '.landin/build/default/hello'

        def built():
            self.run_in('app', 'build', env=env)
            return subprocess.run([str(program)], timeout=60).returncode

        # greet needs words v1.1.0, the highest any package needs.
        fetched = self.run_in('app', 'fetch', env=env)
        self.assertEqual(fetched.stdout,
                         'locked example.com/demo/greet v1.0.0\n'
                         'locked example.com/demo/words v1.1.0\n')
        lock = (app / 'landin.lock').read_text()
        self.assertRegex(lock, r'\nlock 1\nfetched example.com/demo/greet v1.0.0'
                               r' [0-9a-f]{40} sha256:[0-9a-f]{64}\nfetched'
                               r' example.com/demo/words v1.1.0 ')
        self.assertEqual(built(), 8 + 16)
        self.run_in('app', 'fetch', env=env)
        self.assertEqual((app / 'landin.lock').read_text(), lock)
        self.run_in('app', 'fetch', '--check', env=env)

        # A tree changed in the cache is refused, and fetched again.
        commit = re.search(r'demo/words v1.1.0 ([0-9a-f]{40})', lock).group(1)
        tree = self.root / 'cache/trees/example.com/demo/words' / commit
        (tree / 'text/text.ldn').write_text(words % 1)
        refused = self.run_in('app', 'build', status=1, env=env)
        self.assertIn('error[L0707]', refused.stderr)
        self.assertIn('is not the one landin.lock holds', refused.stderr)
        self.run_in('app', 'fetch', env=env)
        self.assertEqual(built(), 24)

        # vendor/ serves the build with no cache and no repository.
        vendored = self.run_in('app', 'fetch', '--vendor', env=env)
        self.assertTrue(vendored.stdout.endswith('vendored 2 packages into'
                                                 ' vendor\n'), vendored.stdout)
        self.assertTrue((app / 'vendor/example.com/demo/words/text/text.ldn')
                        .is_file())
        shutil.rmtree(self.root / 'cache')
        (self.root / 'repos').rename(self.root / 'away')
        self.assertEqual(built(), 24)
        self.run_in('app', 'fetch', '--check', '--vendor', env=env)
        self.run_in('app', 'fetch', env=env)
        link = app / 'vendor/example.com/demo/words/text/evil.ldn'
        link.symlink_to(self.root / 'app/cmd/main.ldn')
        refused = self.run_in('app', 'build', status=1, env=env)
        self.assertIn('text/evil.ldn is a link', refused.stderr)
        link.unlink()
        refused = self.run_in('app', 'fetch', '--update', status=1, env=env)
        self.assertIn('error[L0708]', refused.stderr)
        (self.root / 'away').rename(self.root / 'repos')

        # --update takes the newest release of each major.
        shutil.rmtree(app / 'vendor')
        updated = self.run_in('app', 'fetch', '--update', env=env)
        self.assertIn('locked example.com/demo/words v1.2.0\n', updated.stdout)
        self.assertEqual(built(), 9 + 18)

        # Two majors of one package are refused; instead settles it.
        (app / 'landin.package').write_text(
            manifest.replace('words v1.0.0', 'words v2.0.0'))
        refused = self.run_in('app', 'fetch', status=1, env=env)
        self.assertIn('error[L0703]', refused.stderr)
        self.assertIn('is needed at v1.1.0 here and at v2.0.0', refused.stderr)
        (app / 'landin.package').write_text(
            manifest + 'instead example.com/demo/words ../src/words\n')
        self.run_in('app', 'fetch', env=env)
        self.assertNotIn('demo/words', (app / 'landin.lock').read_text())
        self.assertEqual(built(), 20 + 40)

    def test_fetch_writes_nothing_through_a_link_or_another_name(self):
        """D6391, D6397: landin.lock and vendor/ are staged in .landin/ and
        renamed into place, so a link planted in vendor/, or a lock that
        is another name of the manifest, changes neither."""
        env, app, manifest = self.fetch_world()
        self.run_in('app', 'fetch', '--vendor', env=env)
        lock = (app / 'landin.lock').read_text()
        # A link in vendor/ to the project's manifest, in a directory the
        # fetch may not write in.
        words = app / 'vendor/example.com/demo/words'
        (words / 'landin.package').unlink()
        (words / 'landin.package').symlink_to(app / 'landin.package')
        words.chmod(0o555)
        self.addCleanup(lambda: [path.chmod(0o755) for path in
                                 (app / '.landin').rglob('*') if path.is_dir()])
        try:
            self.run_in('app', 'fetch', env=env)
        finally:
            for path in app.rglob('*'):
                if path.is_dir() and not path.is_symlink():
                    path.chmod(0o755)
        self.assertEqual((app / 'landin.package').read_text(), manifest)
        self.assertFalse((app / 'vendor/example.com/demo/words/landin.package')
                         .is_symlink())
        self.run_in('app', 'fetch', '--check', '--vendor', env=env)
        # A lock that is a hard link to the manifest is replaced, and the
        # manifest keeps its bytes.
        (app / 'landin.lock').unlink()
        os.link(app / 'landin.package', app / 'landin.lock')
        self.run_in('app', 'fetch', env=env)
        self.assertEqual((app / 'landin.package').read_text(), manifest)
        self.assertEqual((app / 'landin.lock').read_text(), lock)

    def test_fetch_keeps_a_vendor_it_did_not_write(self):
        """D6397: a vendor/ without refine fetch's marker is the project's
        own; a package of the project's own in vendor/ is refused."""
        env, app, manifest = self.fetch_world()
        lib = app / 'vendor/lib'
        lib.mkdir(parents=True)
        (lib / 'landin.package').write_text('package demo/lib\nkind library\n')
        (app / 'landin.package').write_text(
            'package demo/app\nkind library\nneeds ./vendor/lib\n')
        refused = self.run_in('app', 'fetch', status=1, env=env)
        self.assertIn("is in the project's vendor/", refused.stderr)
        self.run_in('app', 'fetch', '--check', '--vendor', status=2, env=env)
        refused = self.run_in('app', 'fetch', '--vendor', status=2, env=env)
        self.assertIn('holds no locked', refused.stderr)
        self.assertTrue((lib / 'landin.package').is_file())

    def test_fetch_keeps_what_a_link_or_a_foreign_marker_leads_to(self):
        """D6397: no link leads a package of the project's own into vendor/
        or .landin/, and only a marker refine wrote lets a fetch replace
        vendor/."""
        env, app, manifest = self.fetch_world()
        self.run_in('app', 'fetch', '--vendor', env=env)
        for alias, target in (('alias', 'vendor/lib'),
                              ('staged', '.landin/vendor.new/lib')):
            lib = app / target
            lib.mkdir(parents=True)
            (lib / 'landin.package').write_text(
                'package demo/lib\nkind library\n')
            (app / alias).symlink_to(target)
            (app / 'landin.package').write_text(
                'package demo/app\nkind library\nneeds ./%s\n' % alias)
            refused = self.run_in('app', 'fetch', status=1, env=env)
            self.assertIn("is in the project's vendor/ or .landin/",
                          refused.stderr)
            self.assertTrue((lib / 'landin.package').is_file())
        # Nor a manifest that is a link into vendor/, nor a path that
        # passes through a link in vendor/ on its way out again.
        (app / 'local').mkdir()
        (app / 'vendor/lib.package').write_text(
            'package demo/lib\nkind library\n')
        (app / 'local/landin.package').symlink_to('../vendor/lib.package')
        (app / 'other').mkdir()
        (app / 'other/landin.package').write_text(
            'package demo/other\nkind library\n')
        (app / 'vendor/relay').symlink_to('../other')
        (app / 'relayed').symlink_to('vendor/relay')
        for alias in ('local', 'relayed'):
            (app / 'landin.package').write_text(
                'package demo/app\nkind library\nneeds ./%s\n' % alias)
            refused = self.run_in('app', 'fetch', status=1, env=env)
            self.assertIn("is in the project's vendor/ or .landin/",
                          refused.stderr)
        # Nor a directory in vendor/ that a `..` leaves again.
        (app / 'vendor/sub').mkdir()
        (app / 'upward').symlink_to('vendor/sub/../../other')
        (app / 'landin.package').write_text(
            'package demo/app\nkind library\nneeds ./upward\n')
        refused = self.run_in('app', 'fetch', status=1, env=env)
        self.assertIn("is in the project's vendor/ or .landin/",
                      refused.stderr)
        self.assertTrue((app / 'vendor/sub').is_dir())
        self.assertTrue((app / 'vendor/lib.package').is_file())
        self.assertTrue((app / 'vendor/relay').is_symlink())
        # Nor the project's own landin.package, linked there directly or
        # through a link there.
        (app / 'landin.package').unlink()
        (app / 'vendor/root.package').write_text(
            'package demo/app\nkind library\n')
        (app / 'real.package').write_text('package demo/app\nkind library\n')
        (app / 'vendor/back').symlink_to('../real.package')
        for target in ('vendor/root.package', 'vendor/back'):
            (app / 'landin.package').symlink_to(target)
            refused = self.run_in('app', 'fetch', status=2, env=env)
            self.assertIn("leads through, the project's vendor/ or .landin/",
                          refused.stderr)
            (app / 'landin.package').unlink()
        self.assertTrue((app / 'vendor/root.package').is_file())
        self.assertTrue((app / 'vendor/back').is_symlink())
        (app / 'landin.package').write_text(manifest)
        marker = app / 'vendor/locked'
        marker.write_text('mine\n')
        refused = self.run_in('app', 'fetch', status=2, env=env)
        self.assertIn('does not open with the line refine fetch --vendor'
                      ' writes', refused.stderr)
        self.assertTrue((app / 'vendor/lib/landin.package').is_file())
        # A long chain of links outside them is followed, not refused: as
        # many as the host follows, 40 on Linux and 32 on Darwin.
        count = 40 if sys.platform.startswith('linux') else 30
        for index in range(count):
            (app / ('hop%d' % index)).symlink_to(
                'hop%d' % (index + 1) if index + 1 < count else 'other')
        (app / 'landin.package').write_text(
            'package demo/app\nkind library\nneeds ./hop0\n')
        marker.unlink()
        self.run_in('app', 'fetch', env=env)

    def test_fetch_refuses_what_it_cannot_inspect(self):
        """D6397: a path whose links expand past the longest name a host
        takes cannot be followed to its end, so it counts as leading into
        vendor/: the project's manifest and a relay there survive."""
        if not sys.platform.startswith('linux'):
            self.skipTest("Linux's PATH_MAX of 4096 shapes this case")
        env, app, manifest = self.fetch_world()
        self.run_in('app', 'fetch', '--vendor', env=env)
        (app / 'vendor/root.package').write_text(
            'package demo/app\nkind library\n')
        (app / 'other').mkdir()
        (app / 'other/landin.package').write_text(
            'package demo/other\nkind library\n')
        (app / 'vendor/relay').symlink_to('../other')
        # H is ten names of 210 bytes; H/H, past PATH_MAX, is made by
        # directory descriptors; H/mid names H/last, which names the end.
        names = ['x' * 210] * 10
        long = '/'.join(names)

        def descend(top, twice):
            fd = os.open(top, os.O_RDONLY)
            for name in names * (2 if twice else 1):
                try:
                    os.mkdir(name, dir_fd=fd)
                except FileExistsError:
                    pass
                inner = os.open(name, os.O_RDONLY, dir_fd=fd)
                os.close(fd)
                fd = inner
            return fd

        def chain(start, end):
            fd = descend(app, True)
            try:
                os.unlink('last', dir_fd=fd)
            except FileNotFoundError:
                pass
            os.symlink(end, 'last', dir_fd=fd)
            os.close(fd)
            fd = descend(app, False)
            try:
                os.unlink('mid', dir_fd=fd)
            except FileNotFoundError:
                pass
            os.symlink(long + '/last', 'mid', dir_fd=fd)
            os.close(fd)
            if os.path.lexists(app / start):
                os.unlink(app / start)
            os.symlink(long + '/mid', app / start)

        (app / 'landin.package').unlink()
        chain('landin.package', str(app / 'vendor/root.package'))
        refused = self.run_in('app', 'fetch', status=2, env=env)
        self.assertIn('or through a name refine cannot inspect',
                      refused.stderr)
        self.assertTrue((app / 'vendor/root.package').is_file())
        os.unlink(app / 'landin.package')
        (app / 'landin.package').write_text(
            'package demo/app\nkind library\nneeds ./alias\n')
        chain('alias', str(app / 'vendor/relay'))
        refused = self.run_in('app', 'fetch', status=1, env=env)
        self.assertIn('or through a name refine cannot inspect',
                      refused.stderr)
        self.assertTrue((app / 'vendor/relay').is_symlink())

    def test_fetch_puts_back_what_it_could_not_finish(self):
        """D6391, D6397: vendor/ is renamed before landin.lock, so a vendor/
        that cannot be moved, or a leftover that cannot be cleared, leaves
        both as they were and the project still checks."""
        if hasattr(os, 'geteuid') and os.geteuid() == 0:
            self.skipTest('root moves a directory it may not write')
        env, app, manifest = self.fetch_world()
        self.run_in('app', 'fetch', '--vendor', env=env)
        lock = (app / 'landin.lock').read_text()
        vendor = app / 'vendor'
        vendor.chmod(0o555)
        try:
            refused = self.run_in('app', 'fetch', '--update', status=2,
                                  env=env)
        finally:
            vendor.chmod(0o755)
        self.assertIn('cannot move', refused.stderr)
        self.assertEqual((app / 'landin.lock').read_text(), lock)
        self.run_in('app', 'fetch', '--check', '--vendor', env=env)
        leftover = app / '.landin/vendor.old'
        (leftover / 'held').mkdir(parents=True)
        (leftover / 'held/file').write_text('')
        (leftover / 'held').chmod(0o555)
        try:
            refused = self.run_in('app', 'fetch', '--update', status=2,
                                  env=env)
        finally:
            (leftover / 'held').chmod(0o755)
        self.assertIn('cannot remove', refused.stderr)
        self.assertEqual((app / 'landin.lock').read_text(), lock)
        self.run_in('app', 'fetch', '--check', '--vendor', env=env)
        updated = self.run_in('app', 'fetch', '--update', env=env)
        self.assertIn('locked example.com/demo/words v1.2.0\n', updated.stdout)
        self.run_in('app', 'fetch', '--check', '--vendor', env=env)

    def test_fetch_waits_for_another_fetch(self):
        """D6397: a fetch holds the project's .landin/ from before it reads
        the lock and vendor/ until it has renamed what it wrote, so a
        --vendor and an --update queued behind one hold leave a lock and a
        vendor/ that agree."""
        import fcntl
        env, app, manifest = self.fetch_world()
        self.run_in('app', 'fetch', env=env)
        held = os.open(app / '.landin', os.O_RDONLY)
        fcntl.flock(held, fcntl.LOCK_EX)
        try:
            queued = [subprocess.Popen([self.refine, 'fetch', *extra],
                                       cwd=app, env=env, text=True,
                                       stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE)
                      for extra in (['--vendor'], ['--update'])]
            for each in queued:
                with self.assertRaises(subprocess.TimeoutExpired):
                    each.wait(timeout=1)
        finally:
            fcntl.flock(held, fcntl.LOCK_UN)
            os.close(held)
        for each in queued:
            out, err = each.communicate(timeout=120)
            self.assertEqual(each.returncode, 0, out + err)
        self.run_in('app', 'fetch', '--check', '--vendor', env=env)
        self.assertIn('fetched example.com/demo/words v1.2.0 ',
                      (app / 'landin.lock').read_text())

    def test_fetch_verifies_every_entry(self):
        """D6392: a link that leads nowhere, a FIFO and a directory that
        cannot be listed in a vendored tree are refused."""
        env, app, manifest = self.fetch_world()
        self.run_in('app', 'fetch', '--vendor', env=env)
        text = app / 'vendor/example.com/demo/words/text'
        (text / 'gone.ldn').symlink_to(self.root / 'nowhere.ldn')
        for command in (('build',), ('fetch', '--check')):
            refused = self.run_in('app', *command, status=1, env=env)
            self.assertIn('text/gone.ldn is a link', refused.stderr)
        (text / 'gone.ldn').unlink()
        os.mkfifo(text / 'pipe')
        for command in (('build',), ('fetch', '--check')):
            refused = self.run_in('app', *command, status=1, env=env)
            self.assertIn('text/pipe is neither a file nor a directory',
                          refused.stderr)
        (text / 'pipe').unlink()
        text.chmod(0o111)
        try:
            refused = self.run_in('app', 'fetch', '--check', status=1, env=env)
            self.assertIn('text cannot be listed', refused.stderr)
        finally:
            text.chmod(0o755)
        self.run_in('app', 'fetch', '--check', env=env)

    def test_fetch_forgets_what_an_unchosen_version_needed(self):
        """D6390: the needs of a version a later round raised are not held
        against the project: A v1.0.0 needs X v1, but B raises A to
        v1.1.0, which needs X v2; nor do they raise a version of the
        same major."""
        if not shutil.which('git'):
            self.skipTest('no git on PATH')
        empty = 'kind library\n'
        self.remote_package('x', lambda tag: {
            'landin.package': 'package demo/x\n' + empty, 'note': tag},
            ['v1.0.0', 'v2.0.0'])
        self.remote_package('a', lambda tag: {
            'landin.package': 'package demo/a\n' + empty
            + 'needs example.com/demo/x %s\n'
            % {'v1.0.0': 'v1.0.0', 'v1.1.0': 'v2.0.0'}[tag]},
            ['v1.0.0', 'v1.1.0'])
        self.remote_package('b', lambda tag: {
            'landin.package': 'package demo/b\n' + empty
            + 'needs example.com/demo/a v1.1.0\n'}, ['v1.0.0'])
        config = self.root / 'gitconfig'
        config.write_text('[url "%s/"]\n\tinsteadOf = https://example.com/\n'
                          '[protocol "file"]\n\tallow = always\n'
                          % (self.root / 'repos').as_uri())
        env = dict(os.environ, GIT_CONFIG_GLOBAL=str(config),
                   GIT_CONFIG_NOSYSTEM='1', LANDIN_CACHE=str(self.root / 'cache'))
        (self.root / 'app').mkdir()
        (self.root / 'app/landin.package').write_text(
            'package demo/app\nkind library\n'
            'needs example.com/demo/a v1.0.0\n'
            'needs example.com/demo/b v1.0.0\n')
        fetched = self.run_in('app', 'fetch', env=env)
        self.assertEqual(fetched.stdout,
                         'locked example.com/demo/a v1.1.0\n'
                         'locked example.com/demo/b v1.0.0\n'
                         'locked example.com/demo/x v2.0.0\n')
        # Of one major too: C v1.0.0 needs Y v1.2.0, but D raises C to
        # v1.1.0, which needs Y v1.0.0 alone, as a start at C v1.1.0 does.
        self.remote_package('y', lambda tag: {
            'landin.package': 'package demo/y\n' + empty, 'note': tag},
            ['v1.0.0', 'v1.2.0'])
        self.remote_package('c', lambda tag: {
            'landin.package': 'package demo/c\n' + empty
            + 'needs example.com/demo/y %s\n'
            % {'v1.0.0': 'v1.2.0', 'v1.1.0': 'v1.0.0'}[tag]},
            ['v1.0.0', 'v1.1.0'])
        self.remote_package('d', lambda tag: {
            'landin.package': 'package demo/d\n' + empty
            + 'needs example.com/demo/c v1.1.0\n'}, ['v1.0.0'])
        for start in ('v1.0.0', 'v1.1.0'):
            (self.root / 'app/landin.lock').unlink()
            (self.root / 'app/landin.package').write_text(
                'package demo/app\nkind library\n'
                'needs example.com/demo/c %s\n'
                'needs example.com/demo/d v1.0.0\n' % start)
            fetched = self.run_in('app', 'fetch', env=env)
            self.assertEqual(fetched.stdout,
                             'locked example.com/demo/c v1.1.0\n'
                             'locked example.com/demo/d v1.0.0\n'
                             'locked example.com/demo/y v1.0.0\n')
        # Needs that cannot settle are refused: P v1.0.0 needs Q, Q raises
        # P to v1.1.0, which needs no Q, which lowers P again.
        self.remote_package('p', lambda tag: {
            'landin.package': 'package demo/p\n' + empty
            + {'v1.0.0': 'needs example.com/demo/q v1.0.0\n',
               'v1.1.0': ''}[tag]}, ['v1.0.0', 'v1.1.0'])
        self.remote_package('q', lambda tag: {
            'landin.package': 'package demo/q\n' + empty
            + 'needs example.com/demo/p v1.1.0\n'}, ['v1.0.0'])
        (self.root / 'app/landin.lock').unlink()
        (self.root / 'app/landin.package').write_text(
            'package demo/app\nkind library\n'
            'needs example.com/demo/p v1.0.0\n')
        refused = self.run_in('app', 'fetch', status=2, env=env)
        self.assertIn('did not settle in 32 rounds', refused.stderr)

    def test_fetch_runs_no_hook(self):
        """D6394: a hook the user's configuration names, or a template
        would install, never runs in the cache's repositories."""
        ran = self.root / 'hook-ran'
        hooks = self.root / 'hooks'
        hooks.mkdir()
        for name in ('reference-transaction', 'post-checkout', 'pre-auto-gc'):
            (hooks / name).write_text('#!/bin/sh\ntouch "%s"\n' % ran)
            (hooks / name).chmod(0o755)
        env, app, manifest = self.fetch_world(
            hooks='[core]\n\thooksPath = %s\n[init]\n\ttemplateDir = %s\n'
            % (hooks, self.root / 'templates'))
        (self.root / 'templates/hooks').mkdir(parents=True)
        shutil.copy(hooks / 'reference-transaction',
                    self.root / 'templates/hooks/reference-transaction')
        self.run_in('app', 'fetch', env=env)
        self.run_in('app', 'fetch', '--update', env=env)
        self.assertFalse(ran.exists())

    def test_fetch_takes_a_sha256_repository(self):
        """D6394: a repository of SHA-256 objects is fetched by its tag and
        by its 64-digit commit."""
        if not shutil.which('git'):
            self.skipTest('no git on PATH')
        probe = self.root / 'probe'
        if subprocess.run(['git', 'init', '-q', '--object-format=sha256',
                           str(probe)], capture_output=True).returncode:
            self.skipTest('this git makes no SHA-256 repository')
        source = self.root / 'src/words'
        source.mkdir(parents=True)
        self.git(source, 'init', '-q', '-b', 'main', '--object-format=sha256')
        (source / 'landin.package').write_text(
            'package demo/words\nkind library\n')
        self.git(source, 'add', '-A')
        self.git(source, 'commit', '-q', '-m', 'v1.0.0')
        self.git(source, 'tag', 'v1.0.0')
        commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=source,
                                capture_output=True, text=True,
                                check=True).stdout.strip()
        self.assertEqual(len(commit), 64)
        (self.root / 'repos/demo').mkdir(parents=True)
        self.git(self.root, 'clone', '-q', '--bare', str(source),
                 str(self.root / 'repos/demo/words'))
        config = self.root / 'gitconfig'
        config.write_text('[url "%s/"]\n\tinsteadOf = https://example.com/\n'
                          '[protocol "file"]\n\tallow = always\n'
                          % (self.root / 'repos').as_uri())
        env = dict(os.environ, GIT_CONFIG_GLOBAL=str(config),
                   GIT_CONFIG_NOSYSTEM='1', LANDIN_CACHE=str(self.root / 'cache'))
        (self.root / 'app').mkdir()
        for version in ('v1.0.0', commit):
            (self.root / 'app/landin.package').write_text(
                'package demo/app\nkind library\n'
                'needs example.com/demo/words %s\n' % version)
            fetched = self.run_in('app', 'fetch', env=env)
            self.assertEqual(fetched.stdout,
                             'locked example.com/demo/words %s\n' % version)
            self.assertIn(' %s sha256:' % commit,
                          (self.root / 'app/landin.lock').read_text())

    def test_init_add_tree_build_and_test(self):
        """D6398-D6400: a package refine init starts goes through refine
        add, refine tree, refine build and refine test, keeping every byte
        of landin.package that add does not change."""
        env, _, _ = self.fetch_world()
        started = self.run_in('.', 'init', 'me/hello', 'hello')
        self.assertEqual(started.stdout,
                         'started program package me/hello in hello:\n'
                         '  landin.package\n'
                         '  greeting/greeting.ldn\n'
                         '  greeting/greeting_test.ldn\n'
                         '  cmd/hello/main.ldn\n'
                         'cd hello, then refine build makes'
                         ' .landin/build/default/hello and refine test runs'
                         " greeting's test\n")
        self.run_in('.', 'init', '--kind=library', 'me/util', 'util')
        hello = self.root / 'hello'
        header = (hello / 'landin.package').read_text()
        # A second init writes nothing over the first.
        (hello / 'greeting/greeting.ldn').write_text('-- mine\n')
        refused = self.run_in('.', 'init', 'me/other', 'hello', status=2)
        self.assertIn('refine init writes only what is not there',
                      refused.stderr)
        self.assertEqual((hello / 'greeting/greeting.ldn').read_text(),
                         '-- mine\n')
        self.assertEqual((hello / 'landin.package').read_text(), header)
        (hello / 'greeting/greeting.ldn').unlink()
        self.run_in('.', 'init', 'me/hello', 'again')
        (self.root / 'again/greeting/greeting.ldn').rename(
            hello / 'greeting/greeting.ldn')

        added = self.run_in('hello', 'add', '../util', env=env)
        self.assertEqual(added.stdout, 'added needs ../util to landin.package\n'
                         'the project needs no remote package\n')
        # A remote package named alone is needed at its newest release.
        added = self.run_in('hello', 'add', 'example.com/demo/greet', env=env)
        self.assertEqual(added.stdout,
                         'added needs example.com/demo/greet v1.0.0 to'
                         ' landin.package\n'
                         'locked example.com/demo/greet v1.0.0\n'
                         'locked example.com/demo/words v1.1.0\n')
        self.run_in('hello', 'add', 'example.com/demo/words', 'v1.0.0',
                    env=env)
        text = (hello / 'landin.package').read_text()
        self.assertEqual(text, header + 'needs    ../util\n'
                         'needs    example.com/demo/greet v1.0.0\n'
                         'needs    example.com/demo/words v1.0.0\n')
        lock = (hello / 'landin.lock').read_text()
        again = self.run_in('hello', 'add', 'example.com/demo/words', 'v1.0.0',
                            env=env)
        self.assertIn('already needs example.com/demo/words v1.0.0',
                      again.stdout)

        tree = self.run_in('hello', 'tree', env=env)
        self.assertEqual(tree.stdout,
                         'me/hello  .\n'
                         '|-- me/util  ../util\n'
                         '|-- demo/greet  example.com/demo/greet v1.0.0\n'
                         '|   `-- demo/words  example.com/demo/words v1.1.0\n'
                         '`-- demo/words  example.com/demo/words v1.0.0'
                         ' (locked v1.1.0) (shown above)\n')

        # A fetch that fails leaves landin.package and the lock as they were.
        refused = self.run_in('hello', 'add', 'example.com/demo/words',
                              'v1.9.0', status=1, env=env)
        self.assertIn('error[L0708]', refused.stderr)
        self.assertIn('put landin.package back as it was', refused.stdout)
        self.assertEqual((hello / 'landin.package').read_text(), text)
        self.assertEqual((hello / 'landin.lock').read_text(), lock)
        self.assertEqual(sorted(p.name for p in (hello / '.landin').iterdir()),
                         [])

        # The program reads its module, needs the rest, and its test runs.
        (hello / 'greeting/extra.ldn').write_text(
            'import demo/greet/hi\nimport me/util/greeting\n'
            'public extra: () -> (result: i32) =\n'
            '    said := greeting.line()\n'
            '    result = hi.twice() + i32(said.len)\n'
            'end extra\n')
        self.assertEqual(self.run_in('hello', 'build', env=env).stdout,
                         'built hello: .landin/build/default/hello\n')
        ran = subprocess.run([str(hello / '.landin/build/default/hello')],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual((ran.returncode, ran.stdout),
                         (0, 'hello from me/hello\n'))
        self.assertEqual(self.run_in('hello', 'test', env=env).stdout,
                         'me/hello/greeting: test_line: ok\n'
                         'me/hello/greeting: 1 passed\n')
        self.assertEqual(self.run_in('util', 'build').stdout,
                         'checked me/util/greeting\n')
        self.assertEqual(self.run_in('util', 'test').stdout,
                         'me/util/greeting: test_line: ok\n'
                         'me/util/greeting: 1 passed\n')

    def test_doc_documents_a_project_and_its_needs(self):
        """D6401-D6403: refine doc checks every module of a project and of
        the local and fetched packages it needs, writes static pages for
        each into .landin/doc whose every link and anchor is there, gives
        the same bytes again, and refuses a broken doc reference with
        L0709, writing nothing."""
        env, _, _ = self.fetch_world()
        self.run_in('.', 'init', 'me/hello', 'hello')
        self.run_in('.', 'init', '--kind=library', 'me/util', 'util')
        hello = self.root / 'hello'
        self.run_in('hello', 'add', '../util', env=env)
        self.run_in('hello', 'add', 'example.com/demo/greet', env=env)
        (self.root / 'util/greeting/shout.ldn').write_text(
            'import core/text\n'
            '--- How loud [`shout`] is, which [`text.parse_bool`] does not say.\n'
            'public loudness: type = u8\n'
            '\n'
            '--- Twice the word count, from [`demo/greet/hi`]-free code.\n'
            '---\n'
            '--- - kept in [`loudness`]\n'
            '--- - see [`me/util/greeting`] and `plain` < 3\n'
            'public shout: (count: i32) -> (result: i32) =\n'
            '    result = count * 2\n'
            'end shout\n')
        (hello / 'greeting/extra.ldn').write_text(
            'import demo/greet/hi\nimport me/util/greeting as util\n'
            '--- [`hi.twice`] and [`util.shout`], summed.\n'
            'public extra: () -> (result: i32) =\n'
            '    result = hi.twice() + util.shout(1)\n'
            'end extra\n')
        made = self.run_in('hello', 'doc', env=env)
        self.assertEqual(made.stdout,
                         'documented 4 packages and 5 modules in 10 pages:'
                         ' .landin/doc/index.html\n')
        doc = hello / '.landin/doc'
        pages = sorted(str(p.relative_to(doc)) for p in doc.rglob('*')
                       if p.is_file())
        self.assertEqual(pages, [
            'demo/greet/hi/index.html', 'demo/greet/index.html',
            'demo/words/index.html', 'demo/words/text/index.html',
            'index.html', 'me/hello/cmd/hello/index.html',
            'me/hello/greeting/index.html', 'me/hello/index.html',
            'me/util/greeting/index.html', 'me/util/index.html',
            'style.css'])
        # Every link leads to a page there, and every anchor to an id on it.
        for page in doc.rglob('*.html'):
            text = page.read_text()
            self.assertNotIn('<script', text)
            for href in re.findall(r'href="([^"]+)"', text):
                path, _, anchor = href.partition('#')
                target = (page.parent / path).resolve() if path else page
                self.assertTrue(target.is_file(), (page, href))
                if anchor:
                    self.assertIn('id="%s"' % anchor, target.read_text(),
                                  (page, href))
        greeting = (doc / 'me/hello/greeting/index.html').read_text()
        self.assertIn('<a href="../../../demo/greet/hi/index.html#item-twice">'
                      '<code>hi.twice</code></a>', greeting)
        self.assertIn('<a href="../../../me/util/greeting/index.html'
                      '#item-shout"><code>util.shout</code></a>', greeting)
        shout = (doc / 'me/util/greeting/index.html').read_text()
        # A library declaration is code, not a link; `plain` is not checked.
        self.assertIn('which <code>text.parse_bool</code> does not say', shout)
        self.assertIn('<code>plain</code> &lt; 3', shout)
        self.assertIn('<pre><code>shout: (count: i32) -&gt; (result: i32)'
                      '</code></pre>', shout)
        before = {p: p.read_bytes() for p in doc.rglob('*') if p.is_file()}
        self.run_in('hello', 'doc', env=env)
        self.assertEqual({p: p.read_bytes() for p in doc.rglob('*')
                          if p.is_file()}, before)
        self.assertEqual(sorted(p.name for p in (hello / '.landin').iterdir()),
                         ['doc'])

        # A broken reference writes nothing and says where it is.
        (self.root / 'util/greeting/shout.ldn').write_text(
            '--- See [`whisper`].\n'
            'public loudness: type = u8\n')
        refused = self.run_in('hello', 'doc', status=1, env=env)
        self.assertIn('error[L0709]: the doc reference [`whisper`] in'
                      " loudness's doc comment names nothing:", refused.stderr)
        self.assertIn('--> ../util/greeting/shout.ldn:1:9', refused.stderr)
        self.assertEqual({p: p.read_bytes() for p in doc.rglob('*')
                          if p.is_file()}, before)

        # The root package's option chooses a branch of a needed package
        # that its own pages, documented with its own options, do not
        # show: a reference to it would be a link to no section.
        (self.root / 'util/greeting/shout.ldn').write_text(
            'option loud: bool = false\n'
            'fixed if loud then\n'
            '    public shout: type = u8\n'
            'else\n'
            '    public quiet: type = u8\n'
            'end if\n')
        with open(hello / 'landin.package', 'a') as manifest:
            manifest.write('option loud true\n')
        (hello / 'greeting/extra.ldn').write_text(
            'import me/util/greeting as util\n'
            '--- Louder than [`util.shout`].\n'
            'public extra: type = u8\n')
        refused = self.run_in('hello', 'doc', status=1, env=env)
        self.assertIn('error[L0709]: the doc reference [`util.shout`] in'
                      " extra's doc comment names shout in me/util/greeting,"
                      " which me/util/greeting's page does not show",
                      refused.stderr)
        self.assertIn('--> greeting/extra.ldn:2:17', refused.stderr)
        self.assertEqual({p: p.read_bytes() for p in doc.rglob('*')
                          if p.is_file()}, before)

        # A response file in .landin/doc is kept however the command line
        # reaches it: through a link, by an absolute path to that link, or
        # relative to .landin/doc itself.
        (self.root / 'util/greeting/shout.ldn').write_text(
            'public loudness: type = u8\n')
        (hello / 'greeting/extra.ldn').write_text('public extra: type = u8\n')
        with open(hello / 'landin.package') as manifest:
            text = manifest.read()
        (hello / 'landin.package').write_text(
            text.replace('option loud true\n', ''))
        self.run_in('hello', 'doc', env=env)
        options = doc / 'options'
        options.write_text('--warnings=none\n')
        (hello / 'via').symlink_to('.landin/doc/options')
        for request in ('@via', '@' + str(hello / 'via')):
            refused = self.run_in('hello', 'doc', request, status=1, env=env)
            self.assertIn('a response file this command was read from',
                          refused.stderr)
            self.assertEqual(options.read_text(), '--warnings=none\n')
        refused = self.run_in('hello/.landin/doc', 'doc', '../..', '@options',
                              status=1, env=env)
        self.assertIn('a response file this command was read from',
                      refused.stderr)
        self.assertEqual(options.read_text(), '--warnings=none\n')

        # One deep in nested directories is found by one walk of them,
        # not one that doubles at every level.
        (hello / 'via').unlink()
        options.unlink()
        deep = doc.joinpath(*(['a'] * 40))
        deep.mkdir(parents=True)
        (deep / 'opts').write_text('--warnings=none\n')
        (hello / 'via').symlink_to(deep / 'opts')
        started = time.monotonic()
        refused = self.run_in('hello', 'doc', '@via', status=1, env=env)
        self.assertLess(time.monotonic() - started, 60)
        self.assertIn('a response file this command was read from',
                      refused.stderr)
        self.assertTrue((deep / 'opts').is_file())
        shutil.rmtree(doc / 'a')
        (hello / 'via').unlink()

        # A directory it cannot list might hold one, so nothing is
        # replaced: the earlier pages and the file stay where they are.
        if os.geteuid() != 0:
            blind = doc / 'blind'
            blind.mkdir()
            (blind / 'opts').write_text('--warnings=none\n')
            (hello / 'via').symlink_to(blind / 'opts')
            pages = {p: p.read_bytes() for p in doc.rglob('*.html')}
            blind.chmod(0o300)
            try:
                refused = self.run_in('hello', 'doc', '@via', status=1,
                                      env=env)
            finally:
                blind.chmod(0o700)
            self.assertIn('cannot list or inspect .landin/doc/blind',
                          refused.stderr)
            self.assertEqual((blind / 'opts').read_text(),
                             '--warnings=none\n')
            self.assertEqual({p: p.read_bytes()
                              for p in doc.rglob('*.html')}, pages)
            self.assertEqual(sorted(p.name for p in
                                    (hello / '.landin').iterdir()), ['doc'])

            # So is a plain doc, which has no response file to look for:
            # names, inodes and bytes stay as they were.
            (hello / 'via').unlink()
            landin = hello / '.landin'

            def state():
                return {str(p.relative_to(landin)):
                        (p.stat().st_ino, p.read_bytes() if p.is_file()
                         else None)
                        for p in landin.rglob('*')}

            before_plain = state()
            blind.chmod(0o300)
            try:
                refused = self.run_in('hello', 'doc', status=1, env=env)
            finally:
                blind.chmod(0o700)
            self.assertIn('cannot list or inspect .landin/doc/blind',
                          refused.stderr)
            self.assertEqual(state(), before_plain)

            # And with the earlier pages left at doc-old and an unlistable
            # directory at doc-next, nothing is put back first.
            doc.rename(landin / 'doc-old')
            (landin / 'doc-next/blind').mkdir(parents=True)
            (landin / 'doc-next/blind/x').write_text('x')
            before_plain = state()
            (landin / 'doc-next/blind').chmod(0o300)
            try:
                refused = self.run_in('hello', 'doc', status=1, env=env)
            finally:
                (landin / 'doc-next/blind').chmod(0o700)
            self.assertIn('cannot list or inspect .landin/doc-next/blind',
                          refused.stderr)
            self.assertEqual(state(), before_plain)

            # A directory that may be listed but not searched names its
            # entries without saying what they are: one is refused too.
            (landin / 'doc-next').rename(landin / 'doc')
            shutil.rmtree(landin / 'doc-old')
            shutil.rmtree(landin / 'doc/blind')
            parent = landin / 'doc/parent'
            (parent / 'blind').mkdir(parents=True)
            (parent / 'blind/x').write_text('keep\n')
            before_plain = state()
            (parent / 'blind').chmod(0o300)
            parent.chmod(0o400)
            try:
                refused = self.run_in('hello', 'doc', status=1, env=env)
            finally:
                parent.chmod(0o700)
                (parent / 'blind').chmod(0o700)
            self.assertIn('cannot list or inspect .landin/doc/parent/blind',
                          refused.stderr)
            self.assertEqual(state(), before_plain)

    def test_add_writes_nothing_through_a_link_or_another_name(self):
        """D6399: refine add renames a staged landin.package over the
        package's own, so another hard link keeps its bytes, and refuses a
        manifest or a .landin/ that is a link; refine init writes nothing
        where a name it would write is taken, a dangling link included."""
        self.run_in('.', 'init', '--kind=library', 'me/util', 'util')
        self.run_in('.', 'init', 'me/hello', 'hello')
        hello = self.root / 'hello'
        before = (hello / 'landin.package').read_text()
        other = self.root / 'other.package'
        os.link(hello / 'landin.package', other)
        self.run_in('hello', 'add', '../util')
        self.assertEqual(other.read_text(), before)
        self.assertIn('needs    ../util\n',
                      (hello / 'landin.package').read_text())
        # A manifest that is a link is not written through.
        (self.root / 'linked').mkdir()
        (self.root / 'linked/landin.package').symlink_to(other)
        refused = self.run_in('linked', 'add', '../util', status=2)
        self.assertIn('is a link', refused.stderr)
        self.assertEqual(other.read_text(), before)
        # Nor a .landin/ that is a link.
        shutil.rmtree(hello / '.landin', ignore_errors=True)
        (self.root / 'elsewhere').mkdir()
        (hello / '.landin').symlink_to(self.root / 'elsewhere')
        refused = self.run_in('hello', 'add', './cmd', status=2)
        self.assertIn('.landin is a link', refused.stderr)
        self.assertEqual(list((self.root / 'elsewhere').iterdir()), [])
        # init, where one of its names is a dangling link, writes nothing.
        (self.root / 'fresh/greeting').mkdir(parents=True)
        (self.root / 'fresh/greeting/greeting_test.ldn').symlink_to(
            self.root / 'nowhere')
        refused = self.run_in('.', 'init', 'me/fresh', 'fresh', status=2)
        self.assertIn('greeting/greeting_test.ldn (a link)', refused.stderr)
        self.assertFalse((self.root / 'fresh/landin.package').exists())
        self.assertFalse((self.root / 'nowhere').exists())
        self.assertEqual(sorted(p.name for p in (self.root / 'fresh').iterdir()),
                         ['greeting'])
        # It makes a package's directory only where its parent is.
        refused = self.run_in('.', 'init', 'me/deep', 'no/such', status=2)
        self.assertIn('cannot make no/such', refused.stderr)
        self.assertFalse((self.root / 'no').exists())

    def test_add_keeps_an_edit_made_while_it_fetched(self):
        """D6399: a fetch that fails puts landin.package back only over the
        text refine add wrote; an edit made meanwhile stays, the text from
        before is kept in .landin/, and the next add asks for it."""
        env, app, manifest = self.fetch_world()
        tools = self.root / 'paused-git'
        tools.mkdir()
        (tools / 'git').write_text(
            '#!/bin/sh\n[ -e "%s" ] || printf -- "-- mine\\n" >> "%s"\n'
            'touch "%s"\nexit 1\n'
            % (tools / 'edited', app / 'landin.package', tools / 'edited'))
        (tools / 'git').chmod(0o755)
        paused = dict(env, PATH=str(tools) + os.pathsep + env['PATH'])
        refused = self.run_in('app', 'add', 'example.com/demo/other', 'v1.0.0',
                              status=1, env=paused)
        self.assertIn('did not put landin.package back as it was',
                      refused.stdout)
        text = (app / 'landin.package').read_text()
        self.assertTrue(text.endswith('needs example.com/demo/other v1.0.0\n'
                                      '-- mine\n'), text)
        old = app / '.landin/landin.package.old'
        self.assertEqual(old.read_text(), manifest)
        again = self.run_in('app', 'add', '../lib', status=2, env=env)
        self.assertIn('.landin/landin.package.old holds', again.stderr)
        # The same add again decides nothing either, though its need is
        # written there now.
        again = self.run_in('app', 'add', 'example.com/demo/other', 'v1.0.0',
                            status=2, env=env)
        self.assertIn('.landin/landin.package.old holds', again.stderr)
        self.assertEqual(old.read_text(), manifest)
        self.assertEqual((app / 'landin.package').read_text(), text)

    def test_add_puts_back_only_the_text_it_staged(self):
        """D6399: a staged text from before that changed while the fetch
        ran, here into a dangling link, is not put in place: the manifest
        stays a file, holding what add wrote, and add says so."""
        env, app, manifest = self.fetch_world()
        tools = self.root / 'swapping-git'
        tools.mkdir()
        old = app / '.landin/landin.package.old'
        (tools / 'git').write_text(
            '#!/bin/sh\nrm -f "%s"\nln -s missing "%s"\nexit 1\n'
            % (old, old))
        (tools / 'git').chmod(0o755)
        swapping = dict(env, PATH=str(tools) + os.pathsep + env['PATH'])
        refused = self.run_in('app', 'add', 'example.com/demo/other', 'v1.0.0',
                              status=1, env=swapping)
        self.assertIn('did not put landin.package back as it was',
                      refused.stdout)
        self.assertIn('no longer holds its text before refine add',
                      refused.stdout)
        target = app / 'landin.package'
        self.assertFalse(target.is_symlink())
        self.assertEqual(target.read_text(), manifest
                         + 'needs example.com/demo/other v1.0.0\n')
        self.assertTrue(old.is_symlink())

    def test_add_waits_for_an_add_before_it(self):
        """D6399: an add that waits on another's hold decides from what
        that add left: when its fetch failed and the manifest was put back,
        the second add adds the need itself rather than saying it is there.
        Staging writes through no hard link and removes no directory."""
        env, app, _ = self.fetch_world()
        manifest = app / 'landin.package'
        manifest.write_text('package demo/app\nkind library\n')
        real = shutil.which('git', path=env.get('PATH'))
        tools = self.root / 'paused-git'
        tools.mkdir()
        (tools / 'git').write_text(
            # refine passes Git a settled environment, so the first add's
            # calls are told by their parent: the first call blocks until
            # the test says go, and every call of that add fails.
            '#!/bin/sh\n'
            'if mkdir "%(t)s/first" 2>/dev/null; then\n'
            '  echo "$PPID" > "%(t)s/paused"\n'
            '  touch "%(t)s/started"\n'
            '  while [ ! -e "%(t)s/go" ]; do sleep 0.1; done\n'
            '  exit 1\n'
            'fi\n'
            'if [ "$PPID" = "$(cat "%(t)s/paused")" ]; then exit 1; fi\n'
            'exec "%(git)s" "$@"\n' % {'t': tools, 'git': real})
        (tools / 'git').chmod(0o755)
        path = str(tools) + os.pathsep + env['PATH']
        args = [self.refine, 'add', 'example.com/demo/words', 'v1.0.0']
        first = subprocess.Popen(
            args, cwd=app, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=dict(env, PATH=path))
        deadline = time.monotonic() + 60
        while not (tools / 'started').exists():
            self.assertLess(time.monotonic(), deadline, 'git never started')
            if first.poll() is not None:
                self.fail('the first add ended: %s' % (first.communicate(),))
            time.sleep(0.05)
        second = subprocess.Popen(
            args, cwd=app, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=dict(env, PATH=path))
        time.sleep(1)
        waited = second.poll() is None
        (tools / 'go').touch()
        if not waited:
            self.fail('the second add did not wait: %s'
                      % (second.communicate(),))
        out, err = first.communicate(timeout=120)
        self.assertEqual(first.returncode, 1, out + err)
        self.assertIn('put landin.package back as it was', out)
        out, err = second.communicate(timeout=120)
        self.assertEqual(second.returncode, 0, out + err)
        self.assertIn('added needs example.com/demo/words v1.0.0', out)
        self.assertEqual(manifest.read_text(),
                         'package demo/app\nkind library\n'
                         'needs example.com/demo/words v1.0.0\n')
        # A hard link left at the staged name is not written through.
        sentinel = self.root / 'sentinel'
        sentinel.write_text('mine\n')
        os.link(sentinel, app / '.landin/landin.package.new')
        self.run_in('app', 'add', 'example.com/demo/words', 'v1.1.0', env=env)
        self.assertEqual(sentinel.read_text(), 'mine\n')
        self.assertIn('needs example.com/demo/words v1.1.0',
                      manifest.read_text())
        # A directory there is refused, and nothing in it removed.
        staged = app / '.landin/landin.package.new'
        staged.mkdir()
        (staged / 'mine').write_text('mine\n')
        refused = self.run_in('app', 'add', 'example.com/demo/greet',
                              'v1.0.0', status=2, env=env)
        self.assertIn('landin.package.new is a directory', refused.stderr)
        self.assertEqual((staged / 'mine').read_text(), 'mine\n')

    def test_project_commands_refuse_what_they_would_misread(self):
        """D6398, D6399: names and operands refine init and refine add
        would write wrongly are refused before anything is written, and a
        manifest refine tree reads, refine add edits."""
        # A path through a link and back: the host would reach real/new.
        (self.root / 'real/sub').mkdir(parents=True)
        (self.root / 'real/new').mkdir()
        (self.root / 'new').mkdir()
        (self.root / 'link').symlink_to(self.root / 'real/sub')
        refused = self.run_in('.', 'init', 'me/new', 'link/../new', status=2)
        self.assertIn('goes back with .. past a directory it names',
                      refused.stderr)
        self.assertEqual(list((self.root / 'new').iterdir()), [])
        self.assertEqual(list((self.root / 'real/new').iterdir()), [])
        # Names the starter could not be built or read with.
        for name, says in (('me/if', 'if is a reserved word'),
                           ('a' * 1100 + '/x', 'at most 255 bytes'),
                           ('me/' + 'b' * 65, 'at most 64 bytes')):
            refused = self.run_in('.', 'init', name, 'refused', status=2)
            self.assertIn(says, refused.stderr)
            self.assertFalse((self.root / 'refused').exists())
        self.run_in('.', 'init', '--kind=library', 'me/lib', 'lib')
        self.run_in('.', 'init', '--kind=library', 'me/other', 'other')
        app = self.root / 'app'
        app.mkdir()
        manifest = app / 'landin.package'
        # One operand is one word of the line it writes.
        manifest.write_text('package me/app\nkind library\n')
        refused = self.run_in('app', 'add', '../lib\nneeds ../other', status=2)
        self.assertIn('no space or control character', refused.stderr)
        self.assertEqual(manifest.read_text(), 'package me/app\nkind library\n')
        # A last line ended by a CR alone, which refine tree reads.
        manifest.write_bytes(b'package me/app\nkind library\r')
        self.run_in('app', 'tree')
        self.run_in('app', 'add', '../lib')
        self.assertEqual(manifest.read_bytes(),
                         b'package me/app\nkind library\r\nneeds ../lib\n')
        self.run_in('app', 'tree')
        # Many short lines.
        comments = '-- test\n' * 8000
        manifest.write_text('package me/app\nkind library\n' + comments)
        self.run_in('app', 'add', '../lib')
        self.assertEqual(manifest.read_text(), 'package me/app\nkind library\n'
                         'needs ../lib\n' + comments)

    def test_build_reads_a_vendored_project(self):
        """D6395: the checked-in project's remote package is read from its
        vendor/ alone, with no cache and no repository, and verified; a changed
        file there is refused with L0707."""
        shutil.copytree(FETCHED, self.root / 'fetched')
        env = dict(os.environ, LANDIN_CACHE=str(self.root / 'no-cache'))
        built = self.run_in('fetched', 'build', env=env)
        self.assertEqual(built.stdout,
                         'built hello: .landin/build/default/hello\n')
        program = self.root / 'fetched/.landin/build/default/hello'
        self.assertEqual(subprocess.run([str(program)], timeout=60).returncode,
                         21)
        self.run_in('fetched', 'fetch', '--check', env=env)
        self.assertFalse((self.root / 'no-cache').exists())
        text = self.root / 'fetched/vendor/example.com/demo/words/text/text.ldn'
        text.write_text(text.read_text().replace('7', '8'))
        refused = self.run_in('fetched', 'build', status=1, env=env)
        self.assertIn('error[L0707]', refused.stderr)
        self.assertIn('refine fetch --vendor fetches it again', refused.stderr)

    def test_build_a_firmware_profile(self):
        """D6373: a profile's target and firmware settings build an image."""
        if not (shutil.which('arm-eabi-gcc') or shutil.which('arm-none-eabi-gcc')):
            # The gate's Cortex-M job requires it: there it is no skip.
            self.assertFalse(os.environ.get('LANDIN_FIRMWARE_REQUIRED'),
                             'no Arm embedded GCC on PATH to link cortex-m0')
            self.skipTest('no Arm embedded GCC on PATH to link cortex-m0')
        self.write_project()
        built = self.run_in('blink', 'build', '--profile=firmware')
        self.assertEqual(built.stdout,
                         'built blink: .landin/build/firmware/blink\n')
        image = (self.root / 'blink/.landin/build/firmware/blink').read_bytes()
        self.assertEqual(image[:4], b'\x7fELF')
        self.assertEqual(image[18:20], b'\x28\x00')  # EM_ARM

    def test_documented_command(self):
        """docs/commands.md's example is a command this refine dispatches."""
        page = (Path(__file__).resolve().parents[2] / 'docs/commands.md').read_text()
        blocks = re.findall(r'^```sh\n(.*?)^```$', page, re.S | re.M)
        self.assertEqual(len(blocks), 1, 'docs/commands.md has one sh block')
        tools = self.root / 'hello-tools'
        tools.mkdir()
        tool = tools / 'refine-hello'
        tool.write_text(blocks[0])
        tool.chmod(0o755)
        env = dict(os.environ, PATH=str(tools) + os.pathsep + os.environ['PATH'])

        def run(*args):
            return subprocess.run([self.refine, *args], cwd=self.root, env=env,
                                  text=True, capture_output=True, timeout=60)

        self.assertEqual(run('hello', 'Ada').stdout, 'hello, Ada\n')
        self.assertEqual(run('hello').stdout, 'hello, world\n')
        self.assertEqual(run('hello', 'a', 'b').returncode, 1)
        self.assertEqual(run('help', 'hello').stdout, 'usage: refine hello [NAME]\n')
        self.assertIn('\n  hello       Greet someone (' + str(tool) + ')\n', run('help').stdout)
        self.assertEqual(run('hello', '--complete', '--', '').stdout.split(),
                         ['world', 'landin'])
        explained = run('explain', 'HELLO1')
        self.assertEqual(explained.stdout,
                         'HELLO1 is explained by refine-hello at ' + str(tool)
                         + ', not by Landin\nHELLO1: hello was given more than one name.\n',
                         explained.stderr)

    def test_bash_completion_delegates(self):
        """D1485: an external command completes its own words."""
        if not shutil.which('bash'):
            self.skipTest('bash is unavailable')
        _, env = self.contributed_tool()
        env['PATH'] = str(Path(self.refine).parent) + os.pathsep + env['PATH']
        completion = self.root / 'completion.bash'
        completion.write_text(self.run_cli('completion', 'bash').stdout)
        command = ('source "$1"; COMP_WORDS=(refine ltest x ""); COMP_CWORD=3; '
                   '_refine_complete; printf "%s\\n" "${COMPREPLY[@]}"')
        words = subprocess.check_output(['bash', '-c', command, 'test', str(completion)],
                                        text=True, env=env).splitlines()
        self.assertEqual(words, ['alpha2', 'beta'])

    def test_bash_completion_scope(self):
        if not shutil.which('bash'):
            self.skipTest('bash is unavailable')
        #  The development shell's bash is a static build without
        #  programmable completion; the gate's runners have a full one.
        if subprocess.run(['bash', '-c', 'type complete compgen'],
                          capture_output=True).returncode != 0:
            self.skipTest('this bash has no programmable completion'
                          ' (complete, compgen); run it with a full bash on PATH')
        completion = self.root / 'completion.bash'
        completion.write_text(self.run_cli('completion', 'bash').stdout)
        subprocess.run(['bash', '-n', str(completion)], check=True)
        command = ('source "$1"; COMP_WORDS=(refine fmt --); COMP_CWORD=2; '
                   '_refine_complete; printf "%s\\n" "${COMPREPLY[@]}"')
        words = subprocess.check_output(['bash', '-c', command, 'test', str(completion)],
                                        text=True).splitlines()
        self.assertIn('--check', words)
        self.assertIn('--stdout', words)
        self.assertNotIn('--emit', words)
        command = command.replace('refine fmt --', 'refine compile --')
        words = subprocess.check_output(['bash', '-c', command, 'test', str(completion)],
                                        text=True).splitlines()
        self.assertIn('--emit', words)

    def test_make_depfile_tracks_imports_and_root_membership(self):
        if not shutil.which('make'):
            self.skipTest('make is unavailable')
        entry = self.root / 'entry module'
        first = self.root / 'first root'
        second = self.root / 'second root'
        for directory in (entry, first, second / 'lib', self.root / 'out'):
            directory.mkdir(parents=True)
        (entry / 'main.ldn').write_text(
            'import lib\npublic main: () -> (code: i32) = code = lib.answer() end main\n')
        imported = second / 'lib/value.ldn'
        imported.write_text('public answer: () -> (value: i32) = value = 1 end answer\n')
        args = [self.refine, 'compile', '--emit=asm', '--root', str(first),
                '--root', str(second), str(entry), '-o', 'out/program.s',
                '--depfile', 'out/program.d']
        (self.root / 'Makefile').write_text(
            '.DEFAULT_GOAL := all\n.PHONY: all\nall: out/program.s\n'
            'out/program.s:\n\t@echo compile >> invocations\n\t'
            + shlex.join(args) + '\n-include out/program.d\n')

        def make(count):
            result = subprocess.run(['make', '--no-print-directory'], cwd=self.root,
                                    text=True, capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(len((self.root / 'invocations').read_text().splitlines()), count)

        make(1)
        deps = (self.root / 'out/program.d').read_text()
        self.assertIn('entry\\ module/main.ldn', deps)
        self.assertIn('second\\ root/lib/value.ldn', deps)
        make(1)  # A real consumer must regard the unchanged output as current.
        original = hashlib.sha256((self.root / 'out/program.s').read_bytes()).digest()
        # Apple's GNU Make 3.81 compares timestamps at whole-second precision.
        # Cross that boundary before each dependency edit, including a root's
        # directory membership change, so the real consumer sees newer inputs.
        time.sleep(1.1)
        imported.write_text('public answer: () -> (value: i32) = value = 2 end answer\n')
        make(2)
        self.assertNotEqual(original, hashlib.sha256((self.root / 'out/program.s').read_bytes()).digest())
        make(2)
        time.sleep(1.1)
        (first / 'lib').mkdir()
        (first / 'lib/value.ldn').write_text(
            'public answer: () -> (value: i32) = value = 3 end answer\n')
        make(3)  # An earlier ordered root now supplies the imported module.
        self.assertIn('first\\ root/lib/value.ldn', (self.root / 'out/program.d').read_text())
        make(3)
        time.sleep(1.1)
        (entry / 'main.ldn').write_text(
            'import lib\npublic main: () -> (code: i32) = code = lib.answer() + 1 end main\n')
        make(4)
        make(4)


def pe_sections(image):
    """(name, file offset, size) of each section of a PE image, and of its
    headers as `headers`."""
    head = int.from_bytes(image[0x3c:0x40], 'little')
    count = int.from_bytes(image[head + 6:head + 8], 'little')
    optional = int.from_bytes(image[head + 20:head + 22], 'little')
    table = head + 24 + optional
    found = [('headers', 0, table + 40 * count)]
    for index in range(count):
        entry = image[table + 40 * index:table + 40 * (index + 1)]
        name = entry[:8].rstrip(b'\0').decode(errors='replace')
        size = int.from_bytes(entry[16:20], 'little')
        start = int.from_bytes(entry[20:24], 'little')
        found.append((name, start, size))
    return found


def image_differences(first, second):
    """Where two PE images differ, by section, for a reader of a failed
    comparison: each section's count of differing bytes and the first."""
    if len(first) != len(second):
        return 'sizes %d and %d' % (len(first), len(second))
    said = []
    for name, start, size in pe_sections(first):
        differing = [at for at in range(start, min(start + size, len(first)))
                     if first[at] != second[at]]
        if differing:
            said.append('%s: %d bytes, first at 0x%x' % (name, len(differing), differing[0]))
    return '; '.join(said) or 'bytes outside every section'


def string_differences(first, second, limit=12):
    """The printable runs of four bytes or more that one file holds and the
    other does not, each side's, at most LIMIT of each."""
    def runs(data):
        return set(re.findall(rb'[\x20-\x7e]{4,}', data))
    left, right = runs(first), runs(second)
    def shown(items):
        return ', '.join(repr(item.decode()) for item in sorted(items)[:limit])
    return 'first only: [%s]; second only: [%s]' % (shown(left - right), shown(right - left))


def first_line_difference(first, second):
    for number, (a, b) in enumerate(zip(first.splitlines(), second.splitlines()), 1):
        if a != b:
            return 'line %d: %r and %r' % (number, a[:120], b[:120])
    return 'line counts %d and %d' % (len(first.splitlines()), len(second.splitlines()))


#  llvm-mingw's driver for each Windows target, as refine names it.
WINDOWS_DRIVERS = {'windows-x86-64': 'x86_64-w64-mingw32-clang',
                   'windows-arm64': 'aarch64-w64-mingw32-clang'}


@unittest.skipUnless(REFINE, 'set LANDIN_REFINE for native CLI integration')
class NativeWindowsLink(unittest.TestCase):
    """A Windows link on this host, with each target's llvm-mingw driver on
    PATH, as the gate's Windows emission jobs and `nix develop` have them;
    a target without its driver is skipped."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='landin windows link ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.refine = str(Path(REFINE).resolve())
        (self.root / 'main.ldn').write_text(SOURCE)

    def targets(self):
        found = [target for target, driver in WINDOWS_DRIVERS.items()
                 if shutil.which(driver)]
        if not found:
            self.skipTest('no llvm-mingw driver on PATH')
        return found

    def compile(self, target, *args, status=0):
        # D2487: no SOURCE_DATE_EPOCH, which the development shell sets and
        # a runner does not, and which LLD would take as the link's time.
        environment = {name: value for name, value in os.environ.items()
                       if name != 'SOURCE_DATE_EPOCH'}
        result = subprocess.run(
            [self.refine, 'compile', '--target=' + target, *args],
            cwd=self.root, text=True, capture_output=True, timeout=120,
            env=environment)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result

    def leftovers(self):
        return sorted(path.name for path in self.root.iterdir()
                      if path.name.startswith('.refine-'))

    def test_build_names_windows_programs_exe(self):
        """D6373: refine build for a Windows target links each program of
        the project as NAME.exe under .landin/build/PROFILE, with the
        project's options and profile; the Windows runtime lane runs it."""
        copy_project(self.root)
        environment = {name: value for name, value in os.environ.items()
                       if name != 'SOURCE_DATE_EPOCH'}
        for target in self.targets():
            for profile in ((), ('--profile=big',)):
                with self.subTest(target=target, profile=profile):
                    built = subprocess.run(
                        [self.refine, 'build', '--target=' + target, *profile],
                        cwd=self.root / 'app', text=True, capture_output=True,
                        timeout=120, env=environment)
                    self.assertEqual(built.returncode, 0,
                                     built.stdout + built.stderr)
                    name = profile[0].split('=')[1] if profile else 'default'
                    self.assertEqual(
                        built.stdout,
                        'built hello: .landin/build/%s/hello.exe\n' % name)
                    output = self.root / 'app/.landin/build' / name
                    self.assertEqual((output / 'hello.exe').read_bytes()[:2],
                                     b'MZ')
                    self.assertFalse((output / 'hello').exists())

    def test_build_reads_vendor_for_windows(self):
        """D6395: the vendored project builds for each Windows target from
        its vendor/ alone, as the Windows runtime lane builds it."""
        shutil.copytree(FETCHED, self.root / 'fetched')
        environment = {name: value for name, value in os.environ.items()
                       if name != 'SOURCE_DATE_EPOCH'}
        environment['LANDIN_CACHE'] = str(self.root / 'no-cache')
        for target in self.targets():
            with self.subTest(target=target):
                built = subprocess.run(
                    [self.refine, 'build', '--target=' + target],
                    cwd=self.root / 'fetched', text=True, capture_output=True,
                    timeout=120, env=environment)
                self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
                self.assertEqual(built.stdout,
                                 'built hello: .landin/build/default/hello.exe\n')
                self.assertEqual((self.root / 'fetched/.landin/build/default'
                                  '/hello.exe').read_bytes()[:2], b'MZ')

    def test_an_image_without_exe_keeps_its_name(self):
        """D2485: llvm-mingw's driver writes `out.exe` for `-o out`; refine
        publishes the image as `out` and leaves no private directory."""
        for target in self.targets():
            with self.subTest(target=target):
                self.compile(target, 'main.ldn', '--emit=exe', '-o', 'out')
                self.assertEqual((self.root / 'out').read_bytes()[:2], b'MZ')
                self.assertFalse((self.root / 'out.exe').exists())
                self.assertEqual(self.leftovers(), [])
                (self.root / 'out').unlink()

    def test_a_failed_link_leaves_nothing(self):
        """D2485: a link that fails reports the linker's text and no
        cleanup failure, and leaves neither the image nor a private
        directory."""
        (self.root / 'bad.ldn').write_text(
            'extern(c) landin_missing_symbol: () -> none\n'
            'public main: () -> (code: i32) =\n'
            '    landin_missing_symbol()\n'
            '    code = 0\n'
            'end main\n')
        for target in self.targets():
            with self.subTest(target=target):
                failed = self.compile(target, 'bad.ldn', '--emit=exe',
                                      '--debug=full', '-o', 'bad', status=1)
                said = failed.stdout + failed.stderr
                self.assertIn('error[L0501]', said)
                self.assertIn('landin_missing_symbol', said)
                self.assertNotIn('L0005', said)
                self.assertEqual(sorted(path.name for path in self.root.iterdir()),
                                 ['bad.ldn', 'main.ldn'])

    def test_two_builds_are_the_same_bytes(self):
        """D2487: an image without debug information carries no link time
        either: two links a second or more apart are the same bytes."""
        for target in self.targets():
            with self.subTest(target=target):
                images = []
                for build in range(2):
                    if build:
                        time.sleep(1.1)
                    self.compile(target, 'main.ldn', '--emit=exe',
                                 '-o', 'program.exe')
                    images.append((self.root / 'program.exe').read_bytes())
                self.assertTrue(images[0] == images[1],
                                'the images differ in '
                                + image_differences(images[0], images[1]))

    def test_two_debug_builds_are_the_same_bytes(self):
        """D2486 and D2487: two `--debug=full` links of one program into one
        directory, a second or more apart, give the same image and PDB."""
        for target in self.targets():
            with self.subTest(target=target):
                kept = []
                for build in range(2):
                    if build:
                        # Past a second's boundary, where a link's time
                        # would differ.
                        time.sleep(1.1)
                    self.compile(target, 'main.ldn', '--emit=exe',
                                 '--debug=full', '-o', 'program.exe')
                    # A full-debug build keeps the assembly it linked.
                    kept.append(((self.root / 'program.exe').read_bytes(),
                                 (self.root / 'program.pdb').read_bytes(),
                                 (self.root / 'program.exe.s').read_bytes()))
                self.assertEqual(self.leftovers(), [])
                # A difference is reported where it is: the assembly refine
                # handed the link first, since everything follows from it.
                self.assertTrue(kept[0][2] == kept[1][2],
                                'the assemblies differ, at '
                                + first_line_difference(kept[0][2], kept[1][2]))
                self.assertTrue(kept[0][1] == kept[1][1],
                                'the PDBs differ: '
                                + string_differences(kept[0][1], kept[1][1]))
                self.assertTrue(kept[0][0] == kept[1][0],
                                'the images differ in '
                                + image_differences(kept[0][0], kept[1][0])
                                + '; ' + string_differences(kept[0][0], kept[1][0]))
                # The source named relatively is named where it is, in the
                # directory refine ran in, and no private directory is.
                pdb = kept[0][1]
                self.assertIn(os.fsencode(self.root.resolve() / 'main.ldn'), pdb)
                self.assertNotIn(b'.refine-publication-', pdb)


if __name__ == '__main__':
    unittest.main()
