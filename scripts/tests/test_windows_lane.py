#!/usr/bin/env python3
"""Controls for the Windows lane's Microsoft pass (D2327): the recording
driver refine is given on Linux, and the replay of what it kept; and for
the noise the Windows jobs retry (D4395): a failed Microsoft link
(D4392, D4393) and an LLDB switch session that lost a step (D2970)."""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('windows_lane', ROOT / 'compiler/tests/windows/check.py')
LANE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LANE)
DEBUG_SPEC = importlib.util.spec_from_file_location('windows_debug', ROOT / 'compiler/tests/windows/debug.py')
DEBUG = importlib.util.module_from_spec(DEBUG_SPEC)
DEBUG_SPEC.loader.exec_module(DEBUG)


class Recorder(unittest.TestCase):
    def test_keeps_the_assembly_and_the_command_with_placeholders(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            driver = LANE.recorder(tmp)
            self.assertEqual(driver.name, 'x86_64-pc-windows-msvc-clang')
            stage = tmp / 'stage'
            stage.mkdir()
            (stage / 'main.exe.s').write_text('ret\n')
            prefix = tmp / 'case-none-off-default'
            done = subprocess.run(
                [str(driver), '--target=x86_64-pc-windows-msvc', '-nostdlib',
                 '-Wl,/ENTRY:_landin_start', 'main.exe.s', '-lkernel32', '-o', 'main.exe'],
                cwd=stage, env=dict(os.environ, LANDIN_DEFERRED_LINK=str(prefix)),
                capture_output=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(json.loads(Path(str(prefix) + '.link.json').read_text()),
                             ['--target=x86_64-pc-windows-msvc', '-nostdlib',
                              '-Wl,/ENTRY:_landin_start', '{assembly}', '-lkernel32',
                              '-o', '{output}'])
            self.assertEqual(Path(str(prefix) + '.s').read_text(), 'ret\n')
            #  refine moves the output into place, so the recorder leaves one.
            self.assertTrue((stage / 'main.exe').is_file())

    def test_names_each_target_for_its_microsoft_triple(self):
        #  D2387: the name selects Microsoft's link for its own architecture.
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(LANE, 'TARGET', 'windows-arm64'):
            self.assertEqual(LANE.recorder(Path(tmp)).name, 'aarch64-pc-windows-msvc-clang')

    def test_refuses_an_operand_it_cannot_carry(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            driver = LANE.recorder(tmp)
            done = subprocess.run(
                [str(driver), 'extra.obj', '-o', 'main.exe'], cwd=tmp,
                env=dict(os.environ, LANDIN_DEFERRED_LINK=str(tmp / 'case')),
                capture_output=True)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn(b'extra.obj', done.stderr)


class Replay(unittest.TestCase):
    def prepared(self, tmp):
        (tmp / 'case.s').write_text('ret\n')
        return {'label': 'case', 'assembly_sha256': LANE.sha(tmp / 'case.s'),
                'link': ['--target=x86_64-pc-windows-msvc', '{assembly}', '-o', '{output}']}

    def run_link(self, tmp, result, log, expect):
        def fake(argv, cwd, capture_output, timeout):
            if '-###' in argv:
                self.assertEqual(argv, ['clang', '-###', '--target=x86_64-pc-windows-msvc',
                                        str(tmp / 'case.s'), '-o', str(tmp / 'case.exe')])
                return subprocess.CompletedProcess(argv, 0, b'', log)
            if argv[0].endswith('link.exe'):
                (tmp / 'case.exe').write_bytes(b'MZ')
            return subprocess.CompletedProcess(argv, 0, b'', b'')
        with patch.object(LANE.subprocess, 'run', fake):
            LANE.linked(tmp, result, ['clang'], expect)

    def test_names_the_linker_that_ran_and_requires_the_expected_one(self):
        log = (b'clang version 20.1.8\n'
               b' "C:\\\\Program Files\\\\LLVM\\\\bin\\\\clang.exe" -cc1as -o case.o case.s\n'
               b' "C:\\\\Program Files\\\\Microsoft Visual Studio\\\\2022\\\\VC\\\\bin\\\\Hostx64'
               b'\\\\x64\\\\link.exe" -out:case.exe case.o\n')
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            result = self.prepared(tmp)
            self.run_link(tmp, result, log, 'link.exe')
            self.assertEqual(result['linker'], 'C:\\Program Files\\Microsoft Visual Studio'
                             '\\2022\\VC\\bin\\Hostx64\\x64\\link.exe')
            self.assertEqual(result['executable_sha256'], LANE.sha(tmp / 'case.exe'))
            with self.assertRaisesRegex(LANE.Refused, 'not lld-link.exe'):
                self.run_link(tmp, self.prepared(tmp), log, 'lld-link.exe')

    def test_refuses_a_changed_assembly(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            result = self.prepared(tmp)
            (tmp / 'case.s').write_text('nop\n')
            with self.assertRaisesRegex(LANE.Refused, 'assembly checksum'):
                LANE.linked(tmp, result, ['clang'], '')


class DriverCommands(unittest.TestCase):
    def test_reads_each_command_as_clang_prints_it(self):
        #  Clang quotes an argument with a space, a quote, a backslash or a
        #  dollar sign, and escapes those three with a backslash.
        text = ('clang version 23.1.6\nTarget: aarch64-pc-windows-msvc\n'
                ' "C:\\\\LLVM\\\\bin\\\\clang.exe" "-cc1as" "-o" "C:\\\\T\\\\a-1.o" "a.s"\n'
                ' "C:\\\\VS\\\\link.exe" "-out:C:\\\\a b\\\\x.exe" -nologo "say \\"\\$1\\"" ""\n')
        self.assertEqual(LANE.driver_commands(text), [
            ['C:\\LLVM\\bin\\clang.exe', '-cc1as', '-o', 'C:\\T\\a-1.o', 'a.s'],
            ['C:\\VS\\link.exe', '-out:C:\\a b\\x.exe', '-nologo', 'say "$1"', '']])

    def test_names_an_exit_status_that_is_an_exception(self):
        self.assertEqual(LANE.status_text(1), '1 (0x00000001)')
        self.assertEqual(LANE.status_text(0xC0000005), '3221225477 (0xc0000005, an access violation)')
        self.assertEqual(LANE.status_text(-1073741819), '3221225477 (0xc0000005, an access violation)')


class RetriedLink(unittest.TestCase):
    """D4392, D4393: gate 45932328693 lost one link to link.exe crashing, which
    Clang's driver reported as exit 1 with no status of the linker's."""
    PLAN = (b'clang version 23.1.6\n'
            b' "C:\\\\LLVM\\\\clang.exe" "-cc1as" "-o" "%s" "case.s"\n'
            b' "C:\\\\VS\\\\Hostx64\\\\x64\\\\link.exe" "-out:case.exe" "%s"\n')

    def link(self, tmp, linker_statuses, retries, lane_target='windows-arm64'):
        """Run retried_link against a fake driver whose linker exits with
        each of LINKER_STATUSES in turn; the error, the record and the
        calls."""
        scratch = tmp / 'scratch'
        scratch.mkdir(exist_ok=True)
        obj = str(scratch / 'case-1.o')
        plan = self.PLAN % (obj.replace('\\', '\\\\').encode(), obj.replace('\\', '\\\\').encode())
        statuses = iter(linker_statuses)
        calls = []

        def fake(argv, cwd, capture_output, timeout):
            calls.append(argv)
            if '-###' in argv:
                return subprocess.CompletedProcess(argv, 0, b'', plan)
            if argv[1] == '-cc1as':
                Path(argv[3]).write_bytes(b'obj')
                return subprocess.CompletedProcess(argv, 0, b'', b'')
            status = next(statuses)
            if status == 0:
                (tmp / 'case.exe').write_bytes(b'MZ')
                return subprocess.CompletedProcess(argv, 0, b'', b'')
            return subprocess.CompletedProcess(argv, status, b'' if status > 1 else
                                               b'LINK : fatal error LNK1104: cannot open file\r\n', b'')
        result = Replay.prepared(None, tmp)
        record = tmp / 'retries.jsonl'
        environ = {'LANDIN_NOISE_RETRIES': str(retries), 'LANDIN_NOISE_RECORD': str(record)}
        error = None
        with patch.object(LANE.subprocess, 'run', fake), patch.object(LANE, 'TARGET', lane_target), \
                patch.object(LANE.sys, 'stderr', io.StringIO()):
            try:
                LANE.retried_link(tmp, result, ['clang'], 'link.exe', environ=environ)
            except LANE.Refused as raised:
                error = raised
        rows = ([json.loads(line) for line in record.read_text().splitlines()]
                if record.exists() else [])
        self.assertFalse(Path(obj).exists(), 'the temporary object is left behind')
        return error, rows, calls, result

    def test_a_link_failing_once_passes_on_its_retry_and_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            error, rows, calls, result = self.link(tmp, [0xC0000005, 0], retries=2)
            self.assertIsNone(error)
            self.assertEqual(result['executable_sha256'], LANE.sha(tmp / 'case.exe'))
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual((row['lane'], row['part'], row['passed']),
                             ('windows-arm64-microsoft', 'case', True))
            self.assertIn('link.exe exited 3221225477 (0xc0000005, an access violation)', row['first'])
            self.assertIn('it wrote nothing', row['first'])
            self.assertEqual(row['retries'], ['passed'])
            #  The first attempt's log is kept with the linker's own status.
            first = (tmp / 'case.attempt-1.link.log').read_text()
            self.assertIn('-###', first)
            self.assertIn('exit status 3221225477 (0xc0000005, an access violation)', first)
            self.assertIn('exit status 0 (0x00000000)', (tmp / 'case.link.log').read_text())

    def test_a_link_failing_on_every_retry_fails_with_the_linker_s_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            error, rows, calls, _ = self.link(tmp, [1, 1, 1], retries=2, lane_target='windows-x86-64')
            self.assertIsInstance(error, LANE.LinkFailed)
            self.assertIn('the linker link.exe exited 1 (0x00000001): LINK : fatal error LNK1104',
                          str(error))
            self.assertEqual(len(rows), 1)
            self.assertEqual((rows[0]['lane'], len(rows[0]['retries']), rows[0]['passed']),
                             ('windows-microsoft', 2, False))
            for attempt in (1, 2, 3):
                self.assertIn('LNK1104', (tmp / ('case.attempt-%d.link.log' % attempt)).read_text())

    def test_on_main_the_first_failure_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            error, rows, calls, _ = self.link(Path(tmp), [0xC0000005, 0], retries=0)
            self.assertIsInstance(error, LANE.LinkFailed)
            self.assertEqual(rows, [])
            self.assertEqual(sum('-###' in call for call in calls), 1)

    def test_a_link_that_ran_the_wrong_linker_is_not_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            result = Replay.prepared(None, tmp)
            with patch.object(LANE, 'linked', side_effect=LANE.Refused('case: the link ran lld-link.exe')) \
                    as linked:
                with self.assertRaisesRegex(LANE.Refused, 'lld-link'):
                    LANE.retried_link(tmp, result, ['clang'], 'link.exe',
                                      environ={'LANDIN_NOISE_RETRIES': '2'})
            self.assertEqual(linked.call_count, 1)


class LostStep(unittest.TestCase):
    """D2970 and D4391: a switch session in which LLDB lost a step runs
    again, recorded as noise, on every gate."""
    MADE = ('(lldb) continue\nProcess 1 stopped\n* thread #1, stop reason = breakpoint 2.1\n'
            '      frame #0: 0x00007ff64c193a80 a.exe`landin.stack_switch\n')
    LOST = MADE + '(lldb) thread step-inst\nProcess 1 exited with status = 42 (0x0000002a)\n'

    def session(self, tmp, transcripts, target, retries='0'):
        record = tmp / 'retries.jsonl'
        environ = {'LANDIN_NOISE_RETRIES': retries, 'LANDIN_NOISE_RECORD': str(record)}
        said = iter(transcripts)

        def fake(argv, cwd, stdin, capture_output, timeout):
            return subprocess.CompletedProcess(argv, 0, next(said).encode(), b'')
        built = {'label': 'switch-none-off', 'image': 'switch-none-off.exe', 'switch_instructions': 40}
        with patch.object(DEBUG.subprocess, 'run', fake), patch.object(DEBUG, 'TARGET', target), \
                patch.object(DEBUG.sys, 'stderr', io.StringIO()), \
                patch('sys.stdout', io.StringIO()):
            text, lost = DEBUG.session(tmp, ['lldb'], built, tmp, environ)
        rows = ([json.loads(line) for line in record.read_text().splitlines()]
                if record.exists() else [])
        return text, lost, rows

    def test_a_session_losing_a_step_once_passes_on_its_retry_and_is_named(self):
        #  On main too: LANDIN_NOISE_RETRIES 0 does not stop D2970's retry.
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            text, lost, rows = self.session(tmp, [self.LOST, self.MADE], 'windows-arm64')
            self.assertEqual(text, self.MADE)
            self.assertEqual(len(lost), 1)
            self.assertEqual((tmp / 'switch-none-off.lost-1.transcript').read_text(), self.LOST)
            self.assertEqual(len(rows), 1)
            self.assertEqual((rows[0]['lane'], rows[0]['part'], rows[0]['passed'], rows[0]['retries']),
                             ('windows-arm64-debugger', 'switch-none-off', True, ['no step lost']))
            self.assertIn("ran on to the program's exit", rows[0]['first'])

    def test_a_session_losing_a_step_every_time_is_recorded_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            text, lost, rows = self.session(tmp, [self.LOST] * 3, 'windows-arm64', retries='2')
            self.assertEqual(len(lost), 3)
            self.assertEqual((len(rows[0]['retries']), rows[0]['passed']), (2, False))
            #  The lane holds the last transcript to the record, which fails.
            with self.assertRaises(DEBUG.lldb_batch.Mismatch):
                DEBUG.lldb_batch.check_switch(text, 'switch-none-off', 'windows-arm64')

    def test_an_x86_64_session_is_not_run_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            text, lost, rows = self.session(Path(tmp), [self.LOST], 'windows-x86-64', retries='2')
            self.assertEqual((text, lost, rows), (self.LOST, [], []))


class MicrosoftTools(unittest.TestCase):
    """D2969: the toolset and SDK the gate names, selected among what the
    host installs, and the link held to them."""

    def host(self, tmp):
        vs = tmp / 'VS'
        for toolset, machines in (('14.29.30133', ('x64', 'arm64')), ('14.44.35207', ('x64',))):
            for machine in machines:
                link = vs / 'VC/Tools/MSVC' / toolset / 'bin/Hostx64' / machine / 'link.exe'
                link.parent.mkdir(parents=True)
                link.write_bytes(b'')
        for sdk in ('10.0.22621.0', '10.0.26100.0'):
            lib = tmp / 'Kits/Lib' / sdk / 'um/x64/kernel32.lib'
            lib.parent.mkdir(parents=True)
            lib.write_bytes(b'')
        return [{'installationPath': str(vs), 'displayName': 'Visual Studio Enterprise 2026',
                 'installationVersion': '18.12.12405.243'}]

    def test_selects_the_named_toolset_and_sdk(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            tools = LANE.microsoft_tools('14.44.35207', '10.0.26100.0', self.host(tmp),
                                         str(tmp / 'Kits'))
            self.assertEqual(tools['root'], str(tmp / 'VS/VC/Tools/MSVC/14.44.35207'))
            self.assertEqual(tools['visual_studio'], 'Visual Studio Enterprise 2026 18.12.12405.243')
            self.assertEqual(LANE.tools_options(tools)[-2:],
                             ['-Xmicrosoft-windows-sdk-version', '10.0.26100.0'])

    def test_refuses_what_the_host_lacks_and_names_what_it_carries(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            installations = self.host(tmp)
            with self.assertRaisesRegex(
                    LANE.Refused, r'no MSVC toolset 14\.52\.37025 .*carries 14\.29\.30133,'
                    r' 14\.44\.35207; .*LANDIN_MSVC_TOOLSET_VERSION'):
                LANE.microsoft_tools('14.52.37025', '10.0.26100.0', installations,
                                     str(tmp / 'Kits'))
            with self.assertRaisesRegex(LANE.Refused, r'no Windows SDK 10\.0\.28000\.0 .*'
                                        r'carries 10\.0\.22621\.0, 10\.0\.26100\.0; .*'
                                        r'LANDIN_WINDOWS_SDK_VERSION'):
                LANE.microsoft_tools('14.44.35207', '10.0.28000.0', installations,
                                     str(tmp / 'Kits'))
            #  A toolset with no linker for the target's machine is not one.
            with patch.object(LANE, 'TARGET', 'windows-arm64'), \
                    self.assertRaisesRegex(LANE.Refused, 'it carries 14\\.29\\.30133;'):
                LANE.microsoft_tools('14.44.35207', '10.0.26100.0', installations,
                                     str(tmp / 'Kits'))

    def test_holds_the_link_to_the_selected_toolset_and_sdk(self):
        tools = {'toolset': '14.44.35207', 'root': 'C:\\VS\\VC\\Tools\\MSVC\\14.44.35207',
                 'windows_sdk': '10.0.26100.0', 'sdk_root': 'C:\\Kits\\10', 'machine': 'x64'}

        def log(linker, sdk):
            return (b'clang version 23.1.6\n "' + linker.replace('\\', '\\\\').encode()
                    + b'" "-libpath:C:\\\\Kits\\\\10/Lib/' + sdk.encode()
                    + b'/um/x64" -out:case.exe case.o\n')

        def link(tmp, text):
            def fake(argv, cwd, capture_output, timeout):
                (tmp / 'case.exe').write_bytes(b'MZ')
                return subprocess.CompletedProcess(argv, 0, text, b'')
            result = Replay.prepared(None, tmp)
            with patch.object(LANE.subprocess, 'run', fake):
                LANE.linked(tmp, result, ['clang'], 'link.exe', tools)
            return result
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            ours = 'C:\\VS\\VC\\Tools\\MSVC\\14.44.35207/bin/Hostx64/x64/link.exe'
            self.assertEqual(link(tmp, log(ours, '10.0.26100.0'))['linker'], ours)
            with self.assertRaisesRegex(LANE.Refused, "not MSVC toolset 14.44.35207's"):
                link(tmp, log('C:\\VS\\VC\\Tools\\MSVC\\14.52.37025\\bin\\Hostx64'
                              '\\x64\\link.exe', '10.0.26100.0'))
            with self.assertRaisesRegex(LANE.Refused, "Windows SDK 10.0.26100.0's"):
                link(tmp, log(ours, '10.0.22621.0'))


class Selection(unittest.TestCase):
    def test_an_abi_case_asked_of_the_runtime_kind_is_told_its_kind(self):
        #  The runtime kind's refusal of an ABI fixture's name says which
        #  kind holds it, as dev-test.sh's lane note now does.
        with patch.object(LANE, 'TARGET', 'windows-arm64'), \
                patch.object(LANE, 'KIND', 'runtime'):
            with self.assertRaisesRegex(LANE.Refused, 'needs --kind=abi'):
                LANE.select(['windows-variadic-floats'])
        with patch.object(LANE, 'TARGET', 'windows-arm64'), \
                patch.object(LANE, 'KIND', 'abi'):
            self.assertEqual([base.name for base, _ in
                              LANE.select(['windows-variadic-floats'])],
                             ['windows-variadic-floats'])


if __name__ == '__main__':
    unittest.main()
