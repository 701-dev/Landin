"""Loopback worker with real git transport, run_logged, slots and test
doubles for the systemd user manager, SSH and the flake environment."""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import shlex
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS / "tests"))
from temporary_git import environment

sys.path.insert(0, str(SCRIPTS))
import build_host
import build_worker as worker
import item
import local_selection
import session_hook


def script(path, contents):
    path.write_text("#!/usr/bin/env bash\nset -eu\n" + contents)
    path.chmod(0o755)


@unittest.skipUnless(sys.platform.startswith("linux"), "the worker runs on Linux")
class Loopback(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.home = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.root = self.home / "source"
        self.repo = self.home / "receiver"
        self.wt = self.home / "wt/r41-10"
        self.identity = identity = "R" + "41.10"
        self.records = self.root / ".git/landin-items" / identity
        bindir = self.home / "bin"
        bindir.mkdir()
        # The worker prepends the resolved Git executable's directory to
        # PATH. A symlink to /usr/bin/git put the runner's systemd-run
        # ahead of our stub. Keep the executable here and forward to Git.
        script(bindir / "git", f'exec {shlex.quote(shutil.which("git"))} "$@"\n')
        stack.enter_context(mock.patch.dict(os.environ, environment(
            HOME=str(self.home), PATH=f"{bindir}:{os.environ['PATH']}",
            GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
            LANDIN_RUNS_DIR=str(self.home / "index"), XDG_STATE_HOME=str(self.home / "state"))))
        script(bindir / "systemctl", "exit 0")
        os.environ["LANDIN_HEAVY_JOBS_DIR"] = str(self.home / "slots")
        script(bindir / "ssh", 'for last do :; done\nexec sh -c "$last"\n')
        # Execute the real detached wrapper with only the cgroup lookup
        # replaced. Probe and detach are separate calls, as on the host.
        script(bindir / "systemd-run", '''
for arg do
    case "$arg" in
      --unit=*) unit="${arg#--unit=}" ;;
      --) shift; break ;;
    esac
    shift
done
if [ "$1" = true ]; then exec true; fi
shift
exec python3 -c '
import sys
from pathlib import Path
scope = sys.argv.pop(1)
sys.argv.pop(0)
sys.path.insert(0, str(Path(sys.argv[0]).parent))
import run_logged
run_logged.own_cgroup = lambda: Path(scope + ".scope")
run_logged.scope_figures = lambda group: {"memory_max": 18 * 1024**3}
sys.exit(run_logged.main())
' "$unit" "$@"
''')
        self.root.mkdir()
        self.git("init", "-q", "-b", "topic")
        for path in ("scripts", "environments", "sub"):
            (self.root / path).mkdir()
        for name in ("source", "changed", "flake.nix", "flake.lock", "environments/pins.sh",
                     "sub/file"):
            (self.root / name).write_text("initial\n")
        (self.root / ".gitignore").write_text("cache/\nprocess.local.toml\n")
        (self.home / "exports").write_text("export FROM_FLAKE=yes\n")
        script(self.root / "scripts/agent_env.sh", 'echo "$HOME/exports"\n')
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("init", "-q", str(self.repo))
        self.records.mkdir(parents=True)
        worker.save(self.records / "state.json",
                    dict(item=identity, branch="topic", runs=[], worktree=str(self.root)))
        self.token = self.home / "token"
        worker.write(self.token, b"example")
        self.config = self.home / "landin-worker/process.local.toml"
        self.config.parent.mkdir()
        (self.config.parent / "current").symlink_to(SCRIPTS.parent)
        self.config.write_text(f'''[build]
checkout = "{self.repo}"
ssh = "loop"
address = "127.0.0.1"
peer = "127.0.0.1"
token = "{self.token}"
git_bin = "{bindir}"
''')
        self.service = worker.Worker(self.config)
        for pool in ("try", "full"):
            where = self.service.pool(pool)
            where.mkdir(parents=True)
            (where / "slots").write_text("1")
            (where / "run-memory-max").write_text("18G")
        server = stack.enter_context(worker.Server(("127.0.0.1", 0), worker.Handler))
        server.worker = self.service
        self.address = server.server_address
        (self.root / "process.local.toml").write_text(
            self.config.read_text() + f"port = {self.address[1]}\n")
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .02}, daemon=True).start()
        stack.callback(server.shutdown)
        self.output = self.home / "response"

    def git(self, *args, cwd=None):
        return worker.git(cwd or self.root, *args)

    def cli(self, *args, status=0, cwd=None):
        done = subprocess.run([sys.executable, str(SCRIPTS / "build_host.py"), *args],
                              cwd=cwd or self.root, capture_output=True, text=True, timeout=90)
        self.assertEqual(done.returncode, status, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def call(self, operation, *args, status=0):
        self.output.unlink(missing_ok=True)
        self.said = self.cli(operation, "--result", str(self.output), *args, status=status)
        self.answer = worker.read(self.output)
        return self.answer["id"]

    def message(self, **args):
        with socket.create_connection(self.address, timeout=60) as sock:
            sock.sendall(json.dumps(dict(version=worker.VERSION, token="example",
                                         operation="status") | args).encode() + b"\n")
            with sock.makefile("rb") as stream:
                return json.loads(stream.readline())

    def test_protocol_and_host_configuration(self):
        self.assertIn("commit", self.message())
        self.assertIn("token", self.message(token="wrong")["reason"])
        self.assertIn("setup", self.message(version=0)["reason"])
        self.token.chmod(0o644)
        self.assertIn("0600", self.cli("status", status=125))
        linked = self.home / "linked"
        self.git("worktree", "add", "-q", "--detach", str(linked))
        for args, status in [(("--help",), 0), (("check", "missing"), 1)]:
            self.assertIn(str(self.root / "process.local.toml"),
                          self.cli(*args, status=status, cwd=linked))
        self.assertTrue(session_hook.survives(["python3", "scripts/build_host.py", "attach", "id"]))

    def test_summary_excludes_only_the_slot_wait_from_elapsed(self):
        run = self.call("try", "--", "true")
        path = self.service.runs / "r41-10" / run / "result.json"
        worker.save(path, dict(worker.read(path), elapsed_seconds=156.5, slot_wait_seconds=155.5))
        self.call("attach", run)
        self.assertIn("exit 0 1.0s (queued ", self.said)

    def test_push_and_close_share_lock_until_acknowledged(self):
        path = self.root / ".git/build-r41-10.lock"

        def held(*args):
            with self.assertRaises(BlockingIOError):
                with worker.lock(path, False):
                    pass

        @contextlib.contextmanager
        def connection(host, request, ssh):
            held()
            def replies():
                if request["operation"] == "submit":
                    yield b'{"event":"progress","phase":"queued","id":"run"}'
                    with worker.lock(path, False, remove=True):
                        pass
                yield b'{"event":"result"}'
            yield replies()

        with mock.patch.object(build_host, "push", held), mock.patch.object(build_host, "connection", connection):
            for operation in ("try", "close"):
                args = mock.Mock(command=operation, run=None, wait=0, result=None)
                args.name = "r41-10"
                args.python = args.shell = None
                self.assertEqual(build_host.build(self.root, args, ["true"]), 0)
                self.assertFalse(path.exists())

    def test_scripts_and_steps(self):
        source = self.home / "steps.py"
        source.write_text("""import build_steps as s
import os
assert os.environ['FROM_FLAKE'] == 'yes'
assert s.run('sh', '-c', 'echo FILTERED; echo hidden; exit 9') == 9
assert s.tail().endswith('hidden\\n')
assert not s.run('cat', 'source')
print("selected", s.tail().strip())
""")
        run = self.call("try", "--python", str(source), "--log")
        self.assertIn("selected initial", self.said)
        self.assertNotIn("hidden", self.said)
        self.assertIn("FILTERED", self.said)
        logs = self.records / "runs" / run / "artifacts/steps"
        self.assertEqual(len(list(logs.glob("*.log"))), 2)
        self.call("attach", run)
        self.assertIn("selected initial", self.said)
        done = subprocess.run([sys.executable, str(SCRIPTS / "build_host.py"),
                               "try", "--shell", "-", "--log"], cwd=self.root, timeout=90,
                              capture_output=True, text=True,
                              input="printf '%05000d' 1; echo 'literal $HOME'; exit 7")
        self.assertEqual(done.returncode, 7, done.stderr)
        self.assertEqual(len(done.stdout), 3500)
        self.assertTrue(done.stdout.endswith("literal $HOME\n"))
        self.assertIn("neither", self.cli("try", "--shell", "-", "--", "true", status=125))

    def test_worker_prunes_index_with_tickets(self):
        index = self.home / "index"
        index.mkdir()
        expired = index / "expired.json"
        worker.save(expired, dict(output=str(self.home / "gone")))
        run = self.call("try", "--", "true")
        self.assertTrue(expired.exists())
        self.service.sweep()
        self.assertFalse(expired.exists())
        records = worker.run_logged.index_records(index)
        self.assertEqual([Path(r["output"]).name for r in records], [run])

    def test_helpers_from_subdirectory(self):
        script(self.root / "scripts/dev-build.sh", "echo built")
        script(self.root / "scripts/dev-test.sh", 'echo "$@"')
        binary = self.root / "compiler/ada/build/demo/debug/bin/refine"
        binary.parent.mkdir(parents=True)
        script(binary, 'test "$1" = check; cat "$2"')
        source = self.home / "snippet.py"
        source.write_text("""import build_steps as s
import os
os.environ['LANDIN_BUILD_TAG'] = 'demo'
os.environ['LANDIN_BUILD_MODE'] = 'debug'
assert not s.build() and s.tail().strip() == 'built'
assert not s.test('--case=one', '--fixture=two') and 'two' in s.tail()
assert not s.refine('file', 'check') and s.tail().strip() == 'initial'
assert not s.refine(None, 'check', snippet='example') and s.tail() == 'example'
print('ok')
""")
        done = subprocess.run([sys.executable, str(SCRIPTS / "build_host.py"),
                               "try", "--cwd", "sub", "--python", str(source), "--log"],
                              cwd=self.root, timeout=90, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(done.stdout, "ok\n")

    def test_pin_and_checkout_repair_without_patch(self):
        first = self.call("try", "--", "sh", "-c", "echo dirty >source; touch stray")
        ref = "refs/build-runs/r41-10/"
        snapshot = self.git("rev-parse", ref + first, cwd=self.repo)
        (self.wt / ".git/index").write_bytes(b"damaged")
        with mock.patch.object(worker, "collect_patch") as collect:
            second = self.call("try", "--", "sh", "-ec",
                               'test "$(cat source)" = initial && test ! -e stray')
            collect.assert_not_called()
        self.assertEqual(snapshot, self.git("rev-parse", ref + second, cwd=self.repo))
        self.assertFalse((self.records / "runs" / second / "changes.patch").exists())
        self.call("attach", second, "--apply")
        self.assertEqual(self.answer["apply_outcome"], "refused")
        (self.root / "source").write_text("new")
        third = self.call("try", "--", "true")
        self.assertNotEqual(snapshot, self.git("rev-parse", ref + third, cwd=self.repo))

    def test_probe_needs_idle_checkout_and_creates_no_ticket(self):
        self.assertIn("prepare", self.cli("probe", "--", "true", status=125))
        self.call("try", "--", "true")
        with worker.lock(self.wt.with_suffix(".lock")):
            self.assertIn("busy", self.cli("probe", "--", "true", status=125))
        snippet = self.home / "example"
        snippet.write_text("snippet")
        script(self.home / "bin/systemd-run", """case "$*" in
            *RuntimeMaxSec=2s*MemoryMax=128M*CPUQuota=100%*build_probe.py*) ;;
            *) exit 9 ;;
        esac
        python3 -c 'import json,sys; print(open(json.load(sys.stdin)[1][-1]).read())'
        """)
        self.assertIn("snippet", self.cli("probe", "--snippet", str(snippet), "--", "cat"))
        self.assertEqual(len(list(self.service.tickets())), 1)

    def test_probe_filter_denies_writes_and_children(self):
        import ctypes
        try:
            ctypes.CDLL("libseccomp.so.2")
        except OSError:
            self.skipTest("build host libseccomp unavailable")
        code = """
import os, sys
sys.path.insert(0, sys.argv[1])
import build_probe
build_probe.restrict()
assert open("source").read().strip() == "initial"
for attempt in (lambda: open("source", "w"), lambda: os.open("source", os.O_TRUNC),
                lambda: os.rename("changed", "source"), lambda: os.unlink("source"), os.fork):
    try:
        attempt()
    except PermissionError:
        continue
    raise AssertionError(attempt)
"""
        subprocess.run([sys.executable, "-c", code, str(SCRIPTS)], cwd=self.root,
                       check=True, timeout=60)

    def test_hygiene_and_patch(self):
        (self.root / "new").write_text("uncommitted")
        (self.root / "changed").write_text("client edit")
        self.cli("open", "r41-10")
        self.assertEqual(self.git("status", "--porcelain", cwd=self.wt),
                         self.git("status", "--porcelain"))
        before = (self.wt / "source").stat().st_mtime_ns
        run = self.call("try", "--patch", "--fetch", "cache/file", "--", "sh", "-ec",
                        "mkdir cache; echo warm >cache/file; echo junk >stray; touch core.123; "
                        "echo overwritten >changed; rm new; echo recording >record")
        directory = self.records / "runs" / run
        self.assertEqual((directory / "artifacts/cache/file").read_text(), "warm\n")
        self.assertIn("record", (directory / "changes.patch").read_text())
        self.assertFalse((self.records.parent / "r41-10").exists())
        self.assertEqual(worker.read(directory / "result.json")["tree"],
                         local_selection.working_tree(self.root))
        (self.root / "sub/file").write_text("more edits")
        self.call("try", "--apply", "--", "sh", "-ec",
                  'test ! -e stray && test ! -e record && test ! -e core.123 && '
                  'test "$(cat new)" = uncommitted && test "$(cat changed)" = "client edit" && '
                  'test "$(cat cache/file)" = warm && test "$FROM_FLAKE" = yes && '
                  'test "$PYTHON_CPU_COUNT:$LANDIN_TEST_JOBS" = 16:32 && echo result >record')
        self.assertEqual(self.answer["apply_outcome"], "applied")
        self.assertEqual((self.root / "record").read_text(), "result\n")
        self.assertEqual(before, (self.wt / "source").stat().st_mtime_ns)
        self.call("try", "--fresh", "--", "test", "!", "-e", "cache/file")
        self.cli("close", "r41-10")
        self.assertFalse(self.wt.exists())
        self.assertFalse(list(self.service.work.glob("r41-10*.lock")))
        self.assertFalse((self.service.runs / "r41-10.sessions").exists())
        self.assertTrue(directory.exists())
        self.assertFalse(self.git("for-each-ref", "refs/build", "refs/build-runs", cwd=self.repo))

    def test_mismatch_and_secrets(self):
        (self.root / ".env").write_text("private")
        self.assertIn("private", self.cli("try", "--", "true", status=125))
        self.assertFalse(self.git("for-each-ref", cwd=self.repo))
        (self.root / ".env").unlink()
        with mock.patch.object(local_selection, "working_tree",
                               return_value=self.git("mktree")):
            self.call("try", "--", "touch", "ran", status=125)
        self.assertIn("source", self.said)
        self.assertFalse((self.wt / "ran").exists())

    def test_waiter_reopens_a_lock_removed_by_close(self):
        path = self.service.runs / "r41-10.sessions"
        acquire = fcntl.flock
        attempts = []

        def finish_close(stream, flags):
            if not attempts:
                # The waiter has opened the old file, but close unlinks it
                # and a new caller takes its place before we get the lock.
                path.unlink()
                path.touch()
            attempts.append(os.path.samefile(path, stream.fileno()))
            acquire(stream, flags)

        with mock.patch.object(fcntl, "flock", finish_close):
            with worker.lock(path, remove=True):
                self.assertEqual(attempts, [False, True])
        self.assertFalse(path.exists())

    def test_item_wait_is_unbounded_and_keeps_command_status(self):
        # The detached client is light. The worker takes the full pool slot.
        directory = self.records / "runs" / "job"
        with mock.patch.dict(os.environ, LANDIN_RUN_SCOPE="no"):
            start = subprocess.run(
                [sys.executable, str(SCRIPTS / "item.py"), "--repo", str(self.root),
                 "run", self.identity, "job", "--limit", "30", "--cwd", str(self.root / "sub"),
                 "--", "sh", "-ec", "test -e file; exit 125"],
                cwd=self.root, capture_output=True, text=True, timeout=90)
        self.assertEqual(start.returncode, 0, start.stderr)
        waited = subprocess.run([sys.executable, str(SCRIPTS / "run_logged.py"),
                                 "--wait", str(directory), "--timeout", "60"],
                                capture_output=True, text=True, timeout=90)
        self.assertEqual(waited.returncode, 1, waited.stdout + waited.stderr)
        self.assertEqual(item.run_state(directory), "finished, exit 125")
        wrapper = worker.read(directory / "result.json")
        self.assertNotIn("heavy_job_slot", wrapper)
        self.assertEqual(wrapper["command"][2:8], ["full", "r41-10", "--wait", "0", "--limit", "30"])
        result = worker.read(directory / "remote.json")
        self.assertEqual(result["outcome"], "finished")
        actual = worker.read(self.records / "runs" / result["id"] / "result.json")
        self.assertEqual(actual["exit_status"], 125)
        self.assertEqual(actual["heavy_job_slot"], "slot-0")

    def test_lost_worker_with_unbounded_wait(self):
        # Lose both transports after the first progress reply. Advance
        # only the client's clock through the ten-minute reconnect budget.
        request = dict(operation="submit", wait=0, id="run")
        calls = []

        @contextlib.contextmanager
        def disconnect(host, request, ssh):
            calls.append((request["operation"], request["id"], ssh))
            if ssh:
                raise ConnectionError("disconnected")
            yield [b'{"event":"progress","phase":"started","id":"run"}']

        with mock.patch.object(build_host, "connection", disconnect), \
                mock.patch.object(build_host, "time") as clock:
            clock.monotonic.side_effect = [0, 599, 600]
            with self.assertRaisesRegex(build_host.RemoteError, "lost build worker"):
                build_host.receive({"address": "127.0.0.1"}, request, "auto")
        self.assertEqual(calls, [("submit", "run", False), ("attach", "run", True),
                                 ("attach", "run", True)])

    def test_running_cancel_and_limit(self):
        run = self.call("try", "--wait", ".01", "--", "sleep", "60", status=124)
        # Wait on the worker's own progress stream for the slot.
        for reply in self.service.wait(self.service.runs / "r41-10" / (run + ".ticket"),
                                       {"operation": "attach", "wait": 60}):
            if reply["event"] == "started":
                break
        self.assertEqual(reply["event"], "started")
        self.cli("cancel", run)
        self.call("attach", run, status=125)
        self.assertIn("cancelled", self.said)
        self.assertNotIn("attach " + run, self.said)
        run = self.call("try", "--limit", "1", "--", "sleep", "60", status=143)
        self.assertTrue(worker.read(self.records / "runs" / run / "result.json")["limit_reached"])
        self.assertIn("limit reached", self.said)

    def test_completed_wrapper_does_not_queue_again(self):
        ticket = self.service.runs / "done.ticket"
        worker.save(ticket, dict(id="done", pool="try", phase="detached"))
        directory = ticket.with_suffix("")
        directory.mkdir()
        worker.save(directory / "running.json", dict(pid=123))
        worker.save(directory / "result.json", dict(exit_status=0))
        replies = self.service.wait(ticket, dict(operation="attach", wait=1))
        self.assertEqual(next(replies)["phase"], "started")

    def test_wait_reuse_and_status(self):
        cmd = ("--reuse", "--lane", "documents", "--", "sh", "-c",
               'test "$LANDIN_TEST_JOBS" = 16 && sleep 1 && echo FILTERED')
        run = self.call("full", "--wait", ".01", *cmd, status=124)
        self.assertEqual(self.answer["outcome"], "running")
        self.assertIn("attach " + run, self.said)
        self.assertEqual(run, self.call("full", "--wait", "0", *cmd))
        self.assertEqual(run, self.call("full", *cmd))
        self.assertIn("FILTERED", self.said)
        result = worker.read(self.records / "runs" / run / "result.json")
        self.assertEqual(result["lanes"], ["documents"])
        self.assertIn("scope", result)
        for code in (124, 125):
            self.call("try", "--", "sh", "-c", f"exit {code}", status=code)
            self.assertEqual(self.answer["outcome"], "finished")
            self.assertEqual(self.answer["exit_status"], code)

    def test_cancel_and_no_slot(self):
        with (self.service.pool("try") / "slot-0").open("w") as slot:
            fcntl.flock(slot, fcntl.LOCK_EX)
            run = self.call("try", "--wait", ".01", "--", "touch", "ran", status=124)
            queued = self.call("try", "--wait", ".01", "--", "false", status=124)
            self.cli("cancel", queued)
            with mock.patch.object(worker, "SLOT_WAIT", 0):
                self.call("attach", run, "--wait", "0", status=125)
            self.assertIn("no slot", self.said)
            self.assertEqual(self.answer["outcome"], "no-result")
            self.assertFalse((self.wt / "ran").exists())

    def test_restart_and_lost(self):
        # Leave the actual detached process in its scope while replacing
        # its supervisor. Recovery must only observe, never launch twice.
        class Restart(BaseException):
            pass
        with mock.patch.object(self.service, "start") as launch:
            run = self.call("try", "--wait", ".01", "--", "sh", "-c",
                            "sleep .5; echo once >> count", status=124)
            path = launch.call_args.args[0]
        with mock.patch.object(self.service, "observe", side_effect=Restart):
            with self.assertRaises(Restart):
                self.service.process(path)
        # Simulate a restart before even the launcher's handshake made
        # it to disk. The wrapper's own running record survives.
        job = worker.read(path)
        job.pop("scope")
        job.update(phase="launching")
        worker.save(path, job)
        path.with_suffix(".launch").unlink()
        worker.Worker(self.config).process(path)
        self.call("attach", run)
        self.assertEqual((self.wt / "count").read_text(), "once\n")
        job = worker.read(path)
        job.pop("outcome")
        job.update(boot="before restart", id="lost")
        lost = path.with_name("lost.ticket")
        worker.save(lost, job)
        self.service.process(lost)
        self.call("attach", "lost", status=125)
        self.assertIn("lost", self.said)

    def test_lost_launcher_releases_only_an_idle_worktree(self):
        self.cli("open", "r41-10")
        marker = self.wt.with_suffix(".active")
        with mock.patch.object(self.service, "start") as launch:
            run = self.call("try", "--wait", ".01", "--", "touch", "ran", status=124)
        ticket = launch.call_args.args[0]
        worker.save(ticket, dict(worker.read(ticket), phase="launching", launched=0))
        marker.write_text(str(ticket))
        worker.Worker(self.config).process(ticket)
        self.call("attach", run, "--wait", "0", status=125)
        self.assertEqual(self.answer["outcome"], "no-result")
        self.assertIn("lost launcher", self.said)
        self.assertFalse((self.wt / "ran").exists())
        # A surviving child must block reuse even without a launcher.
        with mock.patch.object(worker, "execute", return_value=b"live") as units:
            with self.assertRaisesRegex(ValueError, "scope still active"):
                worker.idle(self.wt)
        self.assertEqual(units.call_args.args[0][-1], f"landin-run-{run}-*.scope")
        self.assertTrue(marker.exists())
        self.call("try", "--fresh", "--", "true")
        self.assertFalse(marker.exists())
        # A host restart loses the scope as well as the wrapper.
        job = worker.read(ticket)
        job.pop("outcome")
        worker.save(ticket, dict(job, boot="old boot"))
        marker.write_text(str(ticket))
        self.service.process(ticket)
        self.call("attach", run, status=125)
        self.assertIn("lost run after host restart", self.said)
        self.cli("close", "r41-10")
        self.assertFalse(marker.exists())

    def test_plain_host_keeps_ignored_files(self):
        self.cli("check", "builder")
        self.cli("run", "builder", "--sync", "--", "mkdir -p cache && touch cache/keep stray")
        self.cli("run", "builder", "--sync", "--", "test -e cache/keep && test ! -e stray")
        self.cli("clean", "builder")
        self.assertFalse(Path(str(self.repo) + "-remote-topic").exists())

    def test_old_records_and_non_item(self):
        (self.records / "state.json").unlink()
        run = self.call("try", "--", "true")
        local = self.root / "box-runs" / run
        self.assertTrue((local / "summary.txt").exists())
        self.assertTrue((local / "result.json").exists())
        ticket = self.service.runs / "topic" / (run + ".ticket")
        unrelated = ticket.parent / "result.json"
        unrelated.write_text("{}")
        os.utime(ticket, (1, 1))
        self.service.sweep()
        self.assertFalse(ticket.exists())
        self.assertTrue(unrelated.exists())
        self.assertTrue((self.service.work / "topic").exists())

    def test_apply_refuses_a_moved_tree(self):
        run = self.call("try", "--patch", "--wait", ".01", "--", "sh", "-c",
                        "echo recording >record", status=124)
        (self.root / "source").write_text("another edit")
        self.call("attach", run, "--apply")
        self.assertIn("local tree changed", self.said)
        self.assertIn("exit 0", self.said)
        self.assertEqual(self.answer["outcome"], "finished")
        self.assertEqual(self.answer["apply_outcome"], "refused")
        self.assertEqual(self.answer["exit_status"], 0)
        self.assertIn("--apply refused", self.answer["reason"])
        self.assertFalse((self.root / "record").exists())
        self.assertTrue((self.records / "runs" / run / "changes.patch").exists())

    def test_fetch_errors_keep_verdict_and_other_files(self):
        for status, path, reason in [(5, "cache/nope", "missing"), (0, "source", "tracked")]:
            run = self.call("try", "--fetch", path, "--fetch", "cache/file", "--apply",
                            "--", "sh", "-ec", f"mkdir -p cache; echo ok >cache/file; exit {status}",
                            status=status)
            directory = self.records / "runs" / run
            self.assertEqual(worker.read(directory / "result.json")["exit_status"], status)
            self.assertEqual(self.answer["outcome"], "finished")
            self.assertEqual(self.answer["exit_status"], status)
            self.assertEqual(self.answer["apply_outcome"], "unchanged")
            self.assertIn(reason, self.answer["file_errors"][0])
            self.assertIn(path, self.said)
            self.assertIn(f"exit {status}", self.said)
            self.assertNotIn("no result", self.said)
            self.assertEqual((directory / "artifacts/cache/file").read_text(), "ok\n")

    def test_missing_patch_cannot_apply_a_stale_copy(self):
        run = self.call("try", "--patch", "--", "sh", "-c", "echo changed >record")
        (self.service.runs / "r41-10" / run / "changes.patch").unlink()
        self.call("attach", run, "--apply")
        self.assertEqual(self.answer["outcome"], "finished")
        self.assertEqual(self.answer["apply_outcome"], "refused")
        self.assertIn("changes.patch", self.answer["file_errors"][0])
        self.assertFalse((self.root / "record").exists())

    def test_patch_collection_failure_keeps_command_status(self):
        with mock.patch.object(worker, "collect_patch", side_effect=OSError("cannot write patch")):
            run = self.call("try", "--apply", "--", "sh", "-c", "exit 7", status=7)
        self.assertEqual(self.answer["outcome"], "finished")
        self.assertEqual(self.answer["apply_outcome"], "refused")
        self.assertIn("cannot write patch", self.answer["file_errors"][0])
        self.assertEqual(worker.read(self.records / "runs" / run / "result.json")["exit_status"], 7)

    def test_large_log_and_scope_without_rsync(self):
        script(self.home / "bin/rsync", "exit 127")
        # Split a tag across two reads, then put both tags well before the tail.
        size = worker.INLINE + 1
        run = self.call("try", "--log", "--", "python3", "-c",
                        f"print('x'*65533 + 'FILTERED HOST-ONLY' + 'y'*{size})")
        directory = self.records / "runs" / run
        log = directory / "command.log"
        self.assertGreater(log.stat().st_size, size)
        self.assertIn("FILTERED HOST-ONLY", (directory / "summary.txt").read_text().splitlines()[0])
        self.assertNotIn("file_errors", self.answer)
        log.unlink()
        (directory / "result.json").unlink()
        # Break just the transfer, after checking that both verdicts are durable.
        script(self.home / "bin/ssh", f"""
test -s {shlex.quote(str(directory / 'result.json'))}
grep -q finished {shlex.quote(str(self.output))}
touch "$HOME/kept"
echo partial
exit 1
""")
        self.call("attach", run, "--log")
        self.assertTrue((self.home / "kept").exists())
        self.assertFalse(log.exists())
        self.assertEqual(self.answer["outcome"], "finished")
        self.assertEqual(self.answer["exit_status"], 0)
        self.assertIn("command.log not fetched", self.answer["file_errors"][0])
        self.assertIn(f"attach {run} --log", self.said)

    def test_scope_and_environment_refusal(self):
        script(self.root / "scripts/agent_env.sh", "echo /dev/null\n")
        self.call("try", "--", "touch", "ran", status=125)
        self.assertIn("/dev/null", self.said)
        self.git("restore", "scripts/agent_env.sh")
        # Pass the probe but refuse creation of the actual scope.
        script(self.home / "bin/systemd-run", '''
if [ -e "$HOME/probed" ]; then
    touch "$HOME/refused"
    exit 1
fi
touch "$HOME/probed"
''')
        self.call("try", "--", "touch", "ran", status=125)
        self.assertTrue((self.home / "refused").exists())
        self.assertEqual(self.answer["outcome"], "no-result")
        self.assertIn("systemd-run refused its scope", self.said)
        self.assertTrue(self.answer["final"])
        self.assertNotIn("build_host.py attach", self.said)
        self.assertFalse((self.wt / "ran").exists())
        # A failed probe must not select the local wrapper's unscoped fallback.
        self.call("try", "--", "touch", "ran", status=125)
        self.assertIn("no systemd scope", self.said)
        self.assertFalse((self.wt / "ran").exists())

    def test_wrapper_verifies_scope_and_cap_before_exec(self):
        runner = self.home / "bin/systemd-run"
        original = runner.read_text()
        for old, new in [('Path(scope + ".scope")', 'Path("landin-run-wrong.scope")'),
                         ("18 * 1024**3", '"max"')]:
            runner.write_text(original.replace(old, new))
            self.call("try", "--", "touch", "ran", status=125)
            self.assertIn("no systemd scope with a memory cap", self.said)
            self.assertFalse((self.wt / "ran").exists())

    def test_ssh_relay_with_service_and_large_file(self):
        with socketserver.ThreadingUnixStreamServer(str(self.service.socket), worker.Handler) as local:
            local.worker = self.service
            thread = threading.Thread(target=local.serve_forever, kwargs={"poll_interval": .02})
            thread.start()
            try:
                self.assertIn("commit", self.cli("status", "--via=ssh"))
            finally:
                local.shutdown()
                thread.join()
        # A large log gets a transfer path rather than a JSON payload.
        (self.home / "changes.patch").touch()
        with (self.home / "command.log").open("wb") as stream:
            stream.truncate(worker.INLINE + 1)
        patch, log = worker.files(self.home, {}, True)
        self.assertIn("data", patch)
        self.assertEqual(log["rsync"], str(self.home / "command.log"))
        self.assertNotIn("data", log)

    def test_ssh_fallback_and_log(self):
        config = self.root / "process.local.toml"
        config.write_text(self.config.read_text() + "port = 0\n")
        run = self.call("full", "--cwd", "sub", "--", "sh", "-c",
                        "cat file", "scripts/firmware_limits.py")
        self.assertIn("using SSH", self.said)
        self.assertEqual((self.records / "runs" / run / "command.log").read_text(), "initial\n")


if __name__ == "__main__":
    unittest.main()
