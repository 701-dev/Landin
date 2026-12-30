"""Offline rental lifecycle, with no network, ssh, agent or systemd dependencies."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import measurebox as box
from temporary_git import environment

REAL_RUN = subprocess.run


class Rental(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.multiple(box, STATE=self.root, CONFIG=self.root))
        stack.enter_context(patch.dict(os.environ, PASEO_AGENT_ID="agent"))
        stack.enter_context(patch("shutil.which", return_value="/ssh"))
        self.clock = stack.enter_context(patch.object(box, "time"))
        self.clock.time.return_value = 10000
        self.clock.monotonic.return_value = 0
        self.stamp = self.root / "timer-ok"
        self.stamp.touch()
        os.utime(self.stamp, (9999, 9999))
        self.rows = {"servers": [], "ssh_keys": []}
        self.calls = stack.enter_context(patch.object(box, "api", side_effect=self.api))
        self.run = stack.enter_context(patch.object(box.sp, "run", side_effect=self.command))
        self.output = stack.enter_context(patch.object(box.sp, "check_output",
                                                      return_value="a"*40))
        self.args = box.parse(["hold", "example"])
        self.state = "active"
        self.commands = []

    def api(self, method, path, data=None):
        kind, _, key = path.split("?")[0].partition("/")
        records = self.rows[kind]
        if method == "POST":
            row = dict(data, id=len(records)+1, created="1970-01-01T02:46:40Z")
            if kind == "servers":
                self.assertEqual(data["name"], box.NAME)
                self.assertEqual(data["server_type"], "ccx33")
                row.update(server_type={"name": "ccx33"},
                           public_net={"ipv4": {"ip": "192.0.2.1"}})
            records.append(row)
            return {kind[:-1]: row}
        if key:
            for row in records:
                if str(row["id"]) == key:
                    if method == "DELETE":
                        records.remove(row)
                    return {kind[:-1]: row}
            return None
        return {kind: records.copy(), "meta": {"pagination": {"next_page": None}}}

    def command(self, cmd, **kwargs):
        if cmd[0] == "ssh-keygen":
            cmd[-1].touch()
            cmd[-1].with_suffix(".pub").write_text("public")
        elif cmd[0] == "ssh":
            self.assertIn("/dev/null", cmd)
            self.commands.append(kwargs.get("input", b"").decode() or str(cmd[-1]))
            if cmd[-1] == "tar -cf - results":
                with tarfile.open(fileobj=kwargs["stdout"], mode="w") as archive:
                    archive.addfile(tarfile.TarInfo("results/test"))
        elif cmd[0] == "systemctl":
            return subprocess.CompletedProcess(cmd, int(self.state != "active"), self.state)
        elif cmd[0] != "git" and cmd[0] != self.root / "measurebox-notify":
            self.fail(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    def hold(self):
        box.rent(self.args, "")
        return self.rows["servers"][0]

    def empty(self):
        self.assertEqual(self.rows, {"servers": [], "ssh_keys": []})
        self.assertFalse(list(self.root.glob("*/id")))

    def test_run_same_commit_alternates_and_fetches_before_cleanup(self):
        args = box.parse(["run", "example", "--base", "HEAD", "--candidate", "HEAD",
                          "--", "test", "{refine}", "--dir={out}", "a; b"])
        box.rent(args, "driver.scope")
        self.empty()
        self.assertIn("nix-daemon", self.commands[1])
        self.assertEqual(sum("release" in c and "dev-build" in c for c in self.commands), 2)
        samples = [c for c in self.commands if "taskset" in c]
        self.assertEqual(len(samples), 6)
        for i, sample in enumerate(samples):
            side = ("base", "candidate")[i % 2]
            self.assertIn("taskset -c 3", sample)
            self.assertIn(f"test /root/{side}/refine", sample)
            self.assertIn(f"{i}-{side}/seconds", sample)
            self.assertIn(f"--dir=/root/results/{i}-{side} 'a; b'", sample)
        self.assertTrue(list(self.root.glob("*/results/test")))
        events = (self.root / "rentals.jsonl").read_text().splitlines()
        self.assertEqual([json.loads(e)["event"] for e in events], ["created", "deleted"])

    def test_remote_checkout_preserves_revision_without_history(self):
        source = self.root / "source"
        source.mkdir()
        (self.root / "results").mkdir()
        env = environment()

        def git(*args, cwd=source):
            return REAL_RUN(["git", *args], cwd=cwd, check=True, capture_output=True,
                            text=True, env=env).stdout.strip()

        git("init", "-q")
        commits = []
        for value in ("ancestor", "base", "candidate"):
            (source / "file").write_text(value)
            git("add", "file")
            git("commit", "-qm", value)
            commits.append(git("rev-parse", "HEAD"))

        def local(cmd, **kwargs):
            if cmd[0] == "git":
                return REAL_RUN(cmd, cwd=source, env=env, **kwargs)
            if cmd[0] == "ssh" and "git index-pack" in cmd[-1]:
                script = "nix() { :; }\n" + cmd[-1].replace("/root/", str(self.root) + "/")
                return REAL_RUN(["bash", "-c", script], cwd=self.root, env=env, **kwargs)
            return self.command(cmd, **kwargs)

        self.run.side_effect = local
        self.output.side_effect = lambda cmd, **kw: git(*cmd[1:]) + "\n"
        args = box.parse(["run", "x", "--base", "HEAD^", "--candidate", "HEAD", "--", "true"])
        box.rent(args, "driver.scope")
        for side, commit in zip(("base", "candidate"), commits[1:]):
            checkout = self.root / side
            self.assertEqual(git("rev-list", "HEAD", cwd=checkout), commit)
            self.assertEqual(git("status", "--porcelain", cwd=checkout), "")
            self.assertEqual((checkout / "file").read_text(), side)
            self.assertEqual((self.root / "results" / (side+".commit")).read_text().strip(),
                             commit)

    def test_hold_setup_lock_and_abandoned_setup(self):
        def during_setup(*args, **kwargs):
            box.reap()
            self.assertTrue(self.rows["servers"])
            self.output.assert_not_called()
            return Mock(returncode=0)

        with patch.object(box, "ssh", side_effect=during_setup):
            row = self.hold()
        marker = self.root / box.lease(row) / "setup"
        self.assertFalse(marker.exists())
        marker.touch()  # SIGKILL leaves the setup file without its lock.
        box.reap(backup=True)
        self.assertTrue(self.rows["servers"])
        box.reap()
        self.empty()
        self.output.assert_not_called()

    def test_reconcile_backup_once_across_separate_states(self):
        row = self.hold()
        marker = self.root / box.lease(row) / "active"
        os.utime(marker, (10000, 10000))
        backup = self.root / "backup"
        backup.mkdir()
        self.clock.time.return_value += 7500
        with patch.object(box, "STATE", backup):
            box.reap(backup=True)
        self.clock.time.return_value += 300
        box.reap()
        box.reap()
        self.empty()
        self.assertFalse(marker.exists())
        box.log(row, "deleted")  # A concurrent cleanup confirms the same absence.
        actual = json.loads((backup / "rentals.jsonl").read_text())
        self.assertNotIn("upper_bound", actual)
        self.assertEqual(actual["hours"], 7500/3600)
        start, end = map(json.loads, (self.root / "rentals.jsonl").read_text().splitlines())
        self.assertEqual(end["event"], "deleted")
        self.assertEqual(end["lease"], start["lease"])
        self.assertEqual(end["server"], actual["server"])
        self.assertTrue(end["upper_bound"])
        self.assertEqual(end["hours"], 7800/3600)

    def test_backup_wins_delete_race(self):
        row = self.hold()

        def race(method, path, data=None):
            result = self.api(method, path, data)
            if method == "DELETE" and path == "servers/1":
                return None  # The other host deleted it first.
            return result

        self.calls.side_effect = race
        box.cleanup(box.lease(row), row)
        self.empty()
        end = json.loads((self.root / "rentals.jsonl").read_text().splitlines()[-1])
        self.assertEqual(end["event"], "deleted")
        self.assertTrue(end["upper_bound"])

    def test_failed_reconciliation_does_not_block_expiry(self):
        self.hold()
        stale = self.root / ("a"*32)
        stale.mkdir()
        (stale / "active").write_text("99")
        os.utime(stale / "active", (10000, 10000))
        self.clock.time.return_value += 7200

        def fail(method, path, data=None):
            if path == "servers/99":
                raise TimeoutError
            return self.api(method, path, data)

        self.calls.side_effect = fail
        with self.assertRaises(TimeoutError):
            box.reap()
        self.empty()
        self.assertTrue((stale / "active").exists())

    def test_refusals_stay_local(self):
        self.state = "inactive"
        self.output.side_effect = subprocess.CalledProcessError(1, "git")
        for argv, message in [(["hold", "example"], "restore measurebox"),
                              (["run", "x", "--base", "bad", "--candidate", "HEAD",
                                "--", "true"], "check --base"),
                              (["drop", "typo"], "expected one matching")]:
            with patch.object(sys, "argv", ["measurebox", *argv]), \
                    contextlib.redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(box.main(), 1)
            self.assertIn(message, errors.getvalue())
        self.assertFalse(list(self.root.glob("alarm-*")))

    def test_sample_shell_preserves_argv_and_records_elapsed_time(self):
        args = box.parse(["run", "x", "--base", "HEAD", "--candidate", "HEAD",
                          "--", "{refine}", "a b", "$(exit 1)", "{out}"])
        box.rent(args, "driver.scope")
        script = next(c for c in self.commands if "taskset" in c)
        work = self.root / "base/compiler/ada/build/test/release/bin"
        work.mkdir(parents=True)
        (work / "refine").symlink_to(self.root / "echo")
        (self.root / "echo").write_text("#!/bin/sh\necho \"$@\"\n")
        (self.root / "echo").chmod(0o700)
        (self.root / "results").mkdir()
        fake = 'nix() { shift 5; "$@"; }\n'
        REAL_RUN(["bash", "-c", fake + script.replace("/root/", str(self.root) + "/")],
                 cwd=self.root, check=True)
        result = self.root / "results/0-base"
        self.assertIn("a b $(exit 1)", (result / "stdout").read_text())
        self.assertGreaterEqual(float((result / "seconds").read_text()), 0)

    def test_interrupt_during_setup(self):
        with patch.object(box, "ssh", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.hold()
        self.empty()

    def test_lost_create_reply(self):
        def lost(method, path, data=None):
            result = self.api(method, path, data)
            if method == "POST" and path == "servers":
                raise TimeoutError
            return result
        self.calls.side_effect = lost
        with self.assertRaises(TimeoutError):
            self.hold()
        self.empty()

    def test_second_refused_and_drop_by_item(self):
        self.hold()
        with self.assertRaises(box.CloudError):
            self.hold()
        with self.assertRaises(RuntimeError):
            box.dispatch(box.parse(["drop", "other"]))
        box.dispatch(box.parse(["ssh", "example"]))
        box.dispatch(box.parse(["drop", "example"]))
        self.empty()

    def test_unmanaged_machine_blocks_but_survives_daily(self):
        self.rows["servers"].append(dict(id=9, name="legacy", labels={},
                                         server_type={"name": "ccx33"}))
        self.rows["ssh_keys"].append(dict(id=5, name="other", labels={}))
        with self.assertRaises(box.CloudError):
            self.hold()
        box.reap(daily=True)
        self.assertEqual(len(list(self.root.glob("alarm-*"))), 2)
        self.assertFalse(any(c.args[0] != "GET" for c in self.calls.call_args_list))

    def test_stale_stopped_and_missing_timer(self):
        self.state = "inactive"
        with self.assertRaises(RuntimeError):
            self.hold()
        self.state = "active"
        self.clock.time.return_value += 901
        with self.assertRaises(RuntimeError):
            self.hold()
        self.stamp.unlink()
        box.dispatch(box.parse(["reap", "--backup"]))
        with self.assertRaises(RuntimeError):
            self.hold()
        self.empty()

    def test_time_only_backup_without_local_record(self):
        self.args.hours = .5
        row = self.hold()
        (self.root / box.lease(row) / "owner.json").unlink()
        self.clock.time.return_value += 2099
        box.reap(backup=True)
        self.assertTrue(self.rows["servers"])
        self.clock.time.return_value += 1
        box.reap(backup=True)
        self.empty()

    def test_cap_despite_changed_duration(self):
        self.hold()["labels"]["seconds"] = "999999"
        self.clock.time.return_value += 13500
        box.reap()
        self.empty()

    def test_driver_gone(self):
        box.rent(self.args, "driver.scope")
        self.state = "inactive"
        box.reap(backup=True)
        self.assertTrue(self.rows["servers"])
        box.reap()
        self.empty()

    def test_agent_unreachable_then_archived(self):
        self.hold()
        self.output.side_effect = OSError
        box.reap()
        self.assertTrue(self.rows["servers"])
        self.output.side_effect = None
        self.output.return_value = json.dumps(dict(Id="agent", Archived=True))
        box.reap()
        self.empty()

    def test_wait_retries_capacity_and_cleans_failed_key(self):
        def busy(method, path, data=None):
            if method == "POST" and path == "servers":
                self.calls.side_effect = self.api
                raise box.Unavailable("resource_unavailable")
            return self.api(method, path, data)
        self.calls.side_effect = busy
        self.args.wait = 60
        self.hold()
        self.clock.sleep.assert_called_once_with(30)
        self.assertEqual(len(self.rows["ssh_keys"]), 1)

    def test_failed_setup_never_keeps_a_hold(self):
        with patch.object(box, "ssh", side_effect=[Mock(returncode=0),
                                                   subprocess.CalledProcessError(1, "ssh")]):
            with self.assertRaises(subprocess.CalledProcessError):
                self.hold()
        self.empty()

    def test_competing_fixed_name_wins(self):
        def collision(method, path, data=None):
            if method == "POST" and path == "servers":
                labels = dict(data["labels"], lease="a"*32)
                self.api(method, path, dict(data, labels=labels))
                raise box.Unavailable("uniqueness_error")
            return self.api(method, path, data)
        self.calls.side_effect = collision
        with self.assertRaises(box.Unavailable):
            self.hold()
        self.assertEqual([box.lease(s) for s in self.rows["servers"]], ["a"*32])
        self.assertFalse(self.rows["ssh_keys"])

    def test_orphan_key_grace(self):
        self.hold()
        self.rows["servers"].clear()
        box.reap(backup=True)
        self.assertTrue(self.rows["ssh_keys"])
        self.clock.time.return_value += 300
        box.reap(backup=True)
        self.empty()

    def test_legacy_creator_races_post(self):
        def race(method, path, data=None):
            result = self.api(method, path, data)
            if method == "POST" and path == "servers":
                self.rows[path].append(dict(id=9, name="legacy", labels={},
                                            server_type={"name": "ccx33"}))
            return result
        self.calls.side_effect = race
        with self.assertRaises(box.CloudError):
            self.hold()
        self.assertEqual([s["id"] for s in self.rows["servers"]], [9])
        self.assertFalse(self.rows["ssh_keys"])

    def test_dead_notifier_does_not_block_next_alarm(self):
        box.alarm("first")
        box.alarm("second")
        self.run.side_effect = [OSError(), None]
        box.dispatch(box.parse(["reap", "--timer"]))
        self.assertEqual(len(list(self.root.glob("alarm-*"))), 1)
        self.assertGreater(self.stamp.stat().st_mtime, 9999)

    def test_backup_retries_failed_inventory(self):
        self.hold()
        self.clock.time.return_value += 7500
        def fail(method, path, data=None):
            self.calls.side_effect = self.api
            raise TimeoutError
        self.calls.side_effect = fail
        box.dispatch(box.parse(["reap", "--backup"]))
        self.empty()

    def test_bad_hours(self):
        with contextlib.redirect_stderr(io.StringIO()):
            for value in ("0", "-1", "3.751", "nan", "inf"):
                with self.assertRaises(SystemExit):
                    box.parse(["hold", "example", "--hours", value])
        self.calls.assert_not_called()

    def test_paginated_inventory(self):
        self.calls.side_effect = [dict(servers=[i], meta=dict(pagination=dict(next_page=n)))
                                  for i, n in [(1, 2), (2, None)]]
        self.assertEqual(list(box.resources("servers")), [1, 2])

    def test_delete_not_confirmed(self):
        row = self.hold()
        self.calls.side_effect = lambda *a: {"server": row}
        with self.assertRaisesRegex(RuntimeError, "unconfirmed"):
            box.delete("servers", row)

    def test_ownership_change(self):
        row = self.hold()
        self.calls.side_effect = lambda *a: {"server": dict(row, labels={})}
        self.calls.reset_mock()
        with self.assertRaisesRegex(RuntimeError, "ownership"):
            box.delete("servers", row)
        self.calls.assert_called_once_with("GET", "servers/1")

    def test_api_failure_leaves_alarm_for_next_timer(self):
        self.calls.side_effect = box.CloudError("unauthorized")
        with patch.object(sys, "argv", ["measurebox", "reap", "--timer"]):
            self.assertEqual(box.main(), 1)
        self.assertEqual(self.stamp.stat().st_mtime, 9999)
        self.assertTrue(list(self.root.glob("alarm-*")))
        self.calls.side_effect = self.api
        box.dispatch(box.parse(["reap", "--timer"]))
        self.assertFalse(list(self.root.glob("alarm-*")))


class Transport(unittest.TestCase):
    def test_token_only_in_authorization_header(self):
        with tempfile.TemporaryDirectory() as name, patch.object(box, "CONFIG", Path(name)), \
                patch.object(box.http.client, "HTTPSConnection") as connect:
            (Path(name) / "hetzner-cloud.env").write_text("export HCLOUD_TOKEN='private'")
            conn = connect.return_value
            conn.getresponse.return_value = Mock(status=204, read=lambda: b"")
            box.api("DELETE", "servers/5")
            conn.request.assert_called_once_with("DELETE", "/v1/servers/5", None,
                {"Authorization": "Bearer private", "Content-Type": "application/json"})
            conn.getresponse.return_value = Mock(status=404, read=lambda: b"")
            self.assertIsNone(box.api("GET", "servers/5"))


if __name__ == "__main__":
    unittest.main()
