"""Controls for the private toolchain selection and comparison evidence."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'compiler/landin'))
import whole_cases as whole  # noqa: E402


class Installation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def install(self, name):
        prefix = self.root / name / 'relocated installation'
        paths = [whole.BIN, *(whole.TOOLS / f'refine-{n}' for n in whole.SPLITS)]
        for path in paths:
            (prefix / path).parent.mkdir(parents=True, exist_ok=True)
            (prefix / path).write_text(name)
        whole.write(prefix.parent / 'installation.json',
                    dict(version={}, executables=whole.inventory(prefix)))
        return prefix

    @patch.object(whole, 'verify', return_value={})
    def test_one_link_and_all_executable_identities(self, verify):
        ada, landin = self.install('ada'), self.install('landin')
        exe = whole.select(self.root, ada)
        whole.select(self.root, landin)
        self.assertEqual(exe.read_text(), 'landin')
        whole.select(self.root, ada)
        whole.check_selection(self.root, ada)
        self.assertEqual(exe.read_text(), 'ada')
        site = self.root / 'current/libexec/landin/refine-site'
        self.assertEqual(site.read_text(), 'ada')
        site.write_text('landin')
        with self.assertRaisesRegex(AssertionError, 'refine-site'):
            whole.check_selection(self.root, ada)

    def test_replay_requires_the_original_streams_and_products(self):
        folder = self.root
        compiler = folder / 'refine'
        compiler.write_text('#!/bin/sh\ncat main.ldn > product\n')
        compiler.chmod(0o755)
        whole.write(folder / 'arguments.json', [])
        expected = whole.capture(folder, 'ada', compiler, [], b'input')
        whole.repeat(folder, compiler, expected)
        (folder / 'rebuilt').rename(folder / 'first')
        compiler.write_text('#!/bin/sh\ncat main.ldn > product\necho changed >&2\n')
        with self.assertRaises(AssertionError):
            whole.repeat(folder, compiler, expected)

    @patch.object(whole, 'verify', return_value={})
    def test_interrupted_comparison_restores_ada(self, verify):
        ada, landin = self.install('ada'), self.install('landin')
        whole.select(self.root, ada)
        with patch.object(whole, 'matrix', side_effect=RuntimeError('interrupted')):
            with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                whole.exercise(ada / whole.BIN, self.root, ada, landin, None)
        whole.check_selection(self.root, ada)

    @patch.object(whole, 'verify', return_value={})
    def test_successful_rollback_still_rejects_the_candidate(self, verify):
        ada, landin = self.install('ada'), self.install('landin')
        clean = self.install('rollback')
        matrix = self.root / 'matrix'
        matrix.mkdir()
        whole.write(matrix / 'results.json', {'one': {'ada': 'expected'}})
        with (patch.object(whole, 'matrix', return_value=(['one'], [])),
              patch.object(whole, 'native', return_value={'fixtures': 0}) as native,
              patch.object(whole, 'installed_checks'),
              patch.object(whole, 'rebuild', return_value=clean),
              patch.object(whole, 'repeat', return_value='expected') as repeat):
            status = whole.exercise(ada / whole.BIN, self.root, ada, landin, None)
        self.assertEqual(status, 1)
        self.assertEqual(native.call_count, 3)
        repeat.assert_called_once_with(matrix / 'one', self.root / 'current' / whole.BIN,
                                       'expected')
        whole.check_selection(self.root, clean)

    def test_control_changes_all_seven_hashes_in_the_private_tree(self):
        build = self.root / 'build'
        (build / whole.BIN.parent).mkdir(parents=True)
        (build / whole.BIN).write_text('ordinary')
        out = self.root / 'control'
        seen = {}

        def compile_driver(command, *, cwd, **options):
            for name in ('driver/front', 'optimization/numbering', 'aarch64/branches',
                         'thumb/branches', 'rvcompact/flow', 'xtmachine/compact', 'xtplace/parse'):
                path = Path(name + '.ldn')
                seen[str(path)] = (cwd / 'compiler/landin' / path).read_text()
            command[-1].write_text('control')

        with patch.object(whole.subprocess, 'run', side_effect=compile_driver):
            whole.changed_hashes('refine', build, out)
        edits = json.loads((out / 'control.json').read_text())['edits']
        self.assertEqual(edits.keys(), seen.keys())
        for name, (original, changed) in edits.items():
            source = (whole.HERE / name).read_text()
            self.assertNotEqual(seen[name], source)
            self.assertEqual(seen[name], source.replace(original, changed))
        self.assertIn('index = (index + 1) % limit', seen['thumb/branches.ldn'])
        self.assertIn('slot = (slot + 1) % lenof labels', seen['xtmachine/compact.ldn'])

    def test_requests_include_branch_targets_and_every_profile(self):
        targets = [dict(name=name, emission=True, levels='first, second', debug='lines')
                   for name in whole.emit_manifest.TARGETS]
        cases = list(whole.requests(targets))
        keys = {key for key, _, _ in cases}
        self.assertEqual(len(keys), len(cases))
        for target in targets:
            for level in ('first', 'second'):
                base = f"{target['name']}/{level}/"
                self.assertIn(base + 'debug', keys)
                for opt, spec in whole.emit_manifest.PROFILES:
                    self.assertIn(base + f'{opt}-{spec}', keys)
        firmware = [data for key, _, data in cases if key.startswith('firmware/')]
        self.assertEqual(len(firmware), 2 * len(whole.emit_manifest.PROFILES))
        self.assertTrue(all(b'elsif' in data for data in firmware))

    @patch.object(whole, 'verify', return_value={})
    def test_collision_difference_survives_an_ada_difference_and_rollback(self, verify):
        ada, landin, clean = map(self.install, ('ada', 'landin', 'rollback'))
        matrix = self.root / 'matrix'
        matrix.mkdir()
        cases = [('both', [], b'source'), ('control', [], b'source')]

        def capture(folder, label, exe, args, data):
            (folder / label).mkdir()
            (folder / label / 'stderr').write_text('')
            product = 'ada' if folder.name == 'control' and label == 'landin' else label
            return dict(status=0, files={'product': product})

        with (patch.object(whole.subprocess, 'check_output', return_value=b'{"targets":[]}'),
              patch.object(whole, 'requests', return_value=cases),
              patch.object(whole, 'capture', side_effect=capture),
              patch.object(whole, 'native', return_value={'fixtures': 0}),
              patch.object(whole, 'installed_checks'),
              patch.object(whole, 'rebuild', return_value=clean),
              patch.object(whole, 'repeat', return_value='expected') as repeat):
            with self.assertRaisesRegex(AssertionError, 'forced collisions changed 2'):
                whole.exercise(ada / whole.BIN, self.root, ada, landin, None)
        self.assertEqual(json.loads((matrix / 'differences.json').read_text()), ['both'])
        self.assertEqual(json.loads((matrix / 'collision-changes.json').read_text()),
                         ['both', 'control'])
        self.assertEqual(repeat.call_count, 2)
        whole.check_selection(self.root, clean)

    def host(self, host):
        root = self.root / host
        for part in ('ada', 'landin', 'matrix', 'collision-control'):
            (root / part).mkdir(parents=True)
        whole.write(root / 'collision-control/control.json', dict(edits={}))
        version = dict(host_triplet=host, mode='debug', source_digest='ada')
        whole.write(root / 'ada/installation.json', dict(version=version))
        whole.write(root / 'landin/installation.json', dict(version=version, landin_sources='ldn'))
        whole.write(root / 'matrix/targets.json', dict(targets=[]))
        pair = {}
        for label in ('ada', 'landin', 'collisions'):
            folder = root / 'matrix/one' / label
            folder.mkdir(parents=True)
            (folder / 'main.ldn').write_bytes(b'source')
            (folder / 'status').write_text('0')
            (folder / 'product').write_text('assembly')
            pair[label] = dict(status=0, files=whole.inventory(folder))
        whole.write(root / 'matrix/one/arguments.json', [])
        whole.write(root / 'matrix/results.json', dict(one=pair))
        whole.write(root / 'matrix/differences.json', [])
        whole.write(root / 'matrix/collision-changes.json', [])
        return root

    @patch.object(whole, 'requests', return_value=[('one', [], b'source')])
    def test_host_comparison_rejects_missing_or_changed_artifacts(self, requests):
        a, b = self.host('a'), self.host('b')
        whole.compare_hosts(a, b)
        with self.assertRaisesRegex(AssertionError, 'distinct'):
            whole.compare_hosts(a, a)
        arguments = b / 'matrix/one/arguments.json'
        whole.write(arguments, ['--debug=full'])
        with self.assertRaises(AssertionError):
            whole.compare_hosts(a, b)
        whole.write(arguments, [])
        changed = b / 'matrix/one/landin'
        (changed / 'product').write_text('other')
        with self.assertRaises(AssertionError):
            whole.compare_hosts(a, b)
        index = b / 'matrix/results.json'
        results = json.loads(index.read_text())
        results['one']['landin']['files'] = whole.inventory(changed)
        whole.write(index, results)
        with self.assertRaises(AssertionError):
            whole.compare_hosts(a, b)
        whole.write(b / 'matrix/differences.json', ['one'])
        (b / 'rollback').mkdir()
        whole.write(b / 'rollback/repeated.json', {'one': results['one']['ada']})
        with self.assertRaises(AssertionError):
            whole.host_manifest(b)
        shutil.copytree(b / 'matrix/one/ada', b / 'matrix/one/rebuilt')
        with self.assertRaisesRegex(AssertionError, 'forced collisions changed 1'):
            whole.host_manifest(b)
        control = b / 'matrix/one/collisions'
        (control / 'product').write_text('other')
        results['one']['collisions']['files'] = whole.inventory(control)
        whole.write(index, results)
        whole.host_manifest(b)
        with self.assertRaises(AssertionError):
            whole.compare_hosts(a, b)
        whole.write(index, {})
        with self.assertRaises(AssertionError):
            whole.compare_hosts(a, b)


if __name__ == '__main__':
    unittest.main()
