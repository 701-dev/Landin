#!/usr/bin/env python3
"""Run checks and commands on other machines over SSH from one host.

    build_host.py try [NAME] [--wait S] [--apply] [--fetch PATH] ... -- CMD ...
    build_host.py try [NAME] --python FILE | --shell FILE  (use - for stdin)
    build_host.py probe [NAME] -- CMD ...
    build_host.py full [NAME] [--reuse] [--lane NAME] [--result FILE] ... -- CMD ...
    build_host.py attach RUN [--wait S] [--log]
    build_host.py cancel RUN
    build_host.py open NAME | close NAME | status | setup HOST

try and full send the working tree including uncommitted changes to the
[build] worker. Wait again with attach if the wait expires. --result
distinguishes finished commands from running (124) or no-result (125).
--apply records apply_outcome separately (applied, unchanged or refused).
A refused patch stays on disk and the command keeps its exit status.

Plain SSH hosts:
    build_host.py list
    build_host.py check HOST
    build_host.py sync HOST [--name TAG] [--rev REV]
    build_host.py run HOST [--sync] [--name TAG] [--rev REV] [--cwd DIR] [--timeout SEC] -- CMD ...
    build_host.py clean HOST [--name TAG | --all]

Agents stay on one host; other machines (macOS, a board rig, another
architecture) are configured under `[hosts.<name>]` in the untracked
`process.local.toml` and reached over plain SSH.  `--sync` pushes the
local commit to a temporary ref on the remote checkout using Git's delta
packfile transfer, checks it out detached in a sibling worktree there,
verifies the commit hash, and runs the command inside it with the remote
exit status preserved.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import json
import math
import os
import re
import secrets
import shlex
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_worker as protocol
import item
import local_selection
import projectlib as lib  # noqa: E402
from projectlib import git  # noqa: E402


class RemoteError(RuntimeError):
    """A configuration, SSH or remote-sync failure."""


def main_checkout(cwd: Path) -> Path:
    return Path(git("worktree", "list", "--porcelain", cwd=cwd).splitlines()[0].split(" ", 1)[1])


def load_hosts(cwd: Path) -> tuple[Path, dict]:
    root = main_checkout(cwd)
    config = lib.load_config(root, local=True)
    hosts = config.get("hosts", {})
    if isinstance(hosts, dict) and config.get("build", {}).get("ssh"):
        build = config["build"]
        hosts = dict(hosts, **{build.get("host", "builder"): build})
    if not isinstance(hosts, dict):
        raise RemoteError("[hosts] in process.local.toml must be a table of named hosts")
    return root, hosts


def get_host(hosts: dict, name: str) -> dict:
    if name not in hosts or not isinstance(hosts[name], dict):
        known = ", ".join(sorted(hosts)) or "none"
        raise RemoteError(
            f"unknown host `{name}` (configured in {main_checkout(Path.cwd()) / 'process.local.toml'}: {known}); "
            "copy process.local.toml.example to configure [hosts.<name>]"
        )
    host = dict(hosts[name])
    if not host.get("ssh"):
        raise RemoteError(f"[hosts.{name}] lacks `ssh` (the SSH destination or ~/.ssh/config alias)")
    return host


def ssh_argv(host: dict) -> list[str]:
    binary = shlex.split(host.get("ssh_command", "ssh"))
    extra = host.get("ssh_args", [])
    if isinstance(extra, str):
        extra = shlex.split(extra)
    return [*binary, "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", *extra]


def expand_tilde_sh(path: str) -> str:
    """Shell snippet assigning `$p` with leading `~` expanded on the remote host."""
    return (
        f"p={shlex.quote(path)}; "
        "case \"$p\" in '~/'*) p=\"$HOME/${p#'~/'}\" ;; '~') p=\"$HOME\" ;; esac"
    )


def sanitize_tag(raw: str) -> str:
    tag = re.sub(r"[^a-zA-Z0-9._-]+", "-", raw).strip("-")
    if not tag:
        raise RemoteError(f"invalid remote worktree tag: {raw!r}")
    return tag


def default_tag(cwd: Path, commit: str) -> str:
    branch = git("branch", "--show-current", cwd=cwd, check=False)
    return sanitize_tag(branch) if branch else f"detached-{commit[:12]}"


def run_ssh(host: dict, remote_script: str, *, capture: bool = False, timeout: float | None = None) -> subprocess.CompletedProcess:
    cmd = [*ssh_argv(host), host["ssh"], remote_script]
    try:
        return subprocess.run(cmd, text=True, capture_output=capture, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RemoteError(f"SSH command on {host['ssh']} timed out after {timeout:g}s") from None
    except OSError as exc:
        raise RemoteError(f"failed to start SSH ({cmd[0]}): {exc}") from None


def require_checkout(name: str, host: dict) -> str:
    checkout = host.get("checkout", "")
    if not checkout:
        raise RemoteError(f"[hosts.{name}] lacks `checkout` (the repository path on {host['ssh']})")
    return checkout


def sync_commit(cwd: Path, name: str, host: dict, rev: str, tag: str | None) -> tuple[str, str, str]:
    """Push `rev` to `refs/remote-run/<tag>` on `host:checkout` and check it out
    detached in `<checkout>-remote-<tag>`.  Returns `(commit, tag, remote_worktree)`."""
    checkout = require_checkout(name, host)
    commit = git("rev-parse", "--verify", f"{rev}^{{commit}}", cwd=cwd)
    tag = sanitize_tag(tag) if tag else default_tag(cwd, commit)
    ref = f"refs/remote-run/{tag}"

    env = os.environ.copy()
    env["GIT_SSH_COMMAND"] = " ".join(shlex.quote(part) for part in ssh_argv(host))
    target = f"{host['ssh']}:{checkout}"
    pushed = subprocess.run(
        ["git", "push", "--force", "--no-verify", target, f"{commit}:{ref}"],
        cwd=cwd, text=True, capture_output=True, env=env,
    )
    if pushed.returncode != 0:
        detail = (pushed.stderr or pushed.stdout).strip()
        raise RemoteError(f"git push to {target} ({ref}) failed: {detail}")

    script = (
        "set -eu; "
        f"{expand_tilde_sh(checkout)}; "
        f"wt=\"${{p}}-remote-{tag}\"; "
        "if [ ! -d \"$p/.git\" ] && [ ! -f \"$p/.git\" ]; then "
        "echo \"remote checkout is not a git repository: $p\" >&2; exit 2; fi; "
        "if [ -d \"$wt\" ]; then "
        f"git -C \"$wt\" checkout --detach --force {shlex.quote(commit)} >/dev/null 2>&1; "
        "git -C \"$wt\" clean -ffd >/dev/null 2>&1; "
        "else "
        f"git -C \"$p\" worktree add --detach \"$wt\" {shlex.quote(commit)} >/dev/null 2>&1; "
        "fi; "
        "got=$(git -C \"$wt\" rev-parse HEAD); "
        f"if [ \"$got\" != {shlex.quote(commit)} ]; then "
        f"echo \"remote HEAD $got does not match {commit}\" >&2; exit 3; fi; "
        "printf '%s\\n' \"$wt\""
    )
    result = run_ssh(host, script, capture=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RemoteError(f"remote worktree setup on {name} failed: {detail}")
    remote_wt = result.stdout.strip().splitlines()[-1]
    return commit, tag, remote_wt


def cmd_list(cwd: Path, _args) -> int:
    _root, hosts = load_hosts(cwd)
    if not hosts:
        print(f"no remote hosts configured; copy process.local.toml.example to {_root / 'process.local.toml'} and add [hosts.<name>]")
        return 0
    for name in sorted(hosts):
        host = hosts[name]
        if not isinstance(host, dict):
            continue
        ssh = host.get("ssh", "(missing ssh)")
        checkout = host.get("checkout", "(no checkout)")
        print(f"{name:<14} {ssh:<24} {checkout}")
    return 0


def cmd_check(cwd: Path, args) -> int:
    _root, hosts = load_hosts(cwd)
    host = get_host(hosts, args.host)
    checkout = host.get("checkout", "")
    if checkout:
        script = (
            "set -eu; "
            f"{expand_tilde_sh(checkout)}; "
            "if [ ! -d \"$p\" ]; then echo \"missing checkout: $p\" >&2; exit 2; fi; "
            "head=$(git -C \"$p\" rev-parse --short HEAD 2>/dev/null || echo 'not-a-git-repo'); "
            "printf '%s %s\\n' \"$p\" \"$head\""
        )
    else:
        script = "printf 'ok\\n'"
    result = run_ssh(host, script, capture=True, timeout=args.timeout)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RemoteError(f"check {args.host} ({host['ssh']}) failed: {detail}")
    print(f"{args.host} ({host['ssh']}): {result.stdout.strip()}")
    return 0


def cmd_sync(cwd: Path, args) -> int:
    _root, hosts = load_hosts(cwd)
    host = get_host(hosts, args.host)
    commit, tag, remote_wt = sync_commit(cwd, args.host, host, args.rev, args.name)
    print(f"{args.host}: synced {commit[:12]} (tag {tag}) into {remote_wt}")
    return 0


def cmd_run(cwd: Path, args) -> int:
    _root, hosts = load_hosts(cwd)
    host = get_host(hosts, args.host)
    command_parts = list(args.cmd)
    if command_parts and command_parts[0] == "--":
        command_parts = command_parts[1:]
    if not command_parts:
        raise RemoteError("no command given; pass `-- COMMAND ...`")
    command = command_parts[0] if len(command_parts) == 1 else " ".join(shlex.quote(c) for c in command_parts)

    remote_cwd = args.cwd
    if args.sync:
        commit, _tag, remote_wt = sync_commit(cwd, args.host, host, args.rev, args.name)
        print(f"build_host.py: synced {commit[:12]} to {args.host}:{remote_wt}", file=sys.stderr)
        if not remote_cwd:
            remote_cwd = remote_wt
    elif not remote_cwd:
        remote_cwd = host.get("checkout", "")

    parts = []
    if remote_cwd:
        parts.append(f"{expand_tilde_sh(remote_cwd)} && cd \"$p\"")
    if host.get("env"):
        parts.append(host["env"])
    parts.append(command)
    script = " && ".join(parts)

    try:
        result = run_ssh(host, script, capture=False, timeout=args.timeout)
    except RemoteError as err:
        if "timed out" in str(err):
            print(f"build_host.py: {err}", file=sys.stderr)
            return 124
        raise
    return result.returncode


def cmd_clean(cwd: Path, args) -> int:
    _root, hosts = load_hosts(cwd)
    host = get_host(hosts, args.host)
    checkout = require_checkout(args.host, host)
    if args.all:
        script = (
            "set -eu; "
            f"{expand_tilde_sh(checkout)}; "
            "for ref in $(git -C \"$p\" for-each-ref --format='%(refname)' refs/remote-run/); do "
            "  tag=${ref#refs/remote-run/}; "
            "  wt=\"${p}-remote-${tag}\"; "
            "  if [ -d \"$wt\" ]; then git -C \"$p\" worktree remove --force \"$wt\" >/dev/null 2>&1 || rm -rf \"$wt\"; fi; "
            "  git -C \"$p\" update-ref -d \"$ref\"; "
            "  printf 'removed %s\\n' \"$tag\"; "
            "done; "
            "git -C \"$p\" worktree prune"
        )
    else:
        commit = git("rev-parse", "HEAD", cwd=cwd)
        tag = sanitize_tag(args.name) if args.name else default_tag(cwd, commit)
        script = (
            "set -eu; "
            f"{expand_tilde_sh(checkout)}; "
            f"wt=\"${{p}}-remote-{tag}\"; "
            "if [ -d \"$wt\" ]; then git -C \"$p\" worktree remove --force \"$wt\" >/dev/null 2>&1 || rm -rf \"$wt\"; fi; "
            f"git -C \"$p\" update-ref -d {shlex.quote('refs/remote-run/' + tag)} >/dev/null 2>&1 || true; "
            "git -C \"$p\" worktree prune; "
            f"printf 'removed %s\\n' {shlex.quote(tag)}"
        )
    result = run_ssh(host, script, capture=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RemoteError(f"clean on {args.host} failed: {detail}")
    out = result.stdout.strip()
    print(out or f"{args.host}: nothing to clean")
    return 0


def identity(root, name):
    """Match the short build name to an existing identity. Never create
    a second item directory under the slug."""
    name = name or item.item_of_branch(root) or default_tag(root, git("rev-parse", "HEAD", cwd=root))
    name = item.slug(name)
    protocol.checked(name, "[a-z0-9][a-z0-9-]*")
    for state in item.running_states(root):
        if item.slug(state["item"]) == name:
            return name, item.item_directory(state["item"], root) / "runs"
    return name, root / local_selection.FETCHED


def push(root, host, *refs):
    target = host["ssh"] + ":" + require_checkout("build", host)
    env = dict(os.environ, GIT_SSH_COMMAND=shlex.join(ssh_argv(host)))
    done = subprocess.run(["git", "push", "--atomic", "--force", "--no-verify", target, *refs],
                          env=env, cwd=root, capture_output=True, text=True, timeout=900)
    if done.returncode:
        raise RemoteError(f"git push to {target} failed: {done.stderr.strip()}")


def snapshot(root, host, name, run, via):
    tree = local_selection.working_tree(root)
    if not tree:
        raise RemoteError("cannot read the working tree")
    private = git("ls-tree", "--name-only", tree, "--", *protocol.SECRET_PATHS,
                  ".claude/settings.local.json", "CLAUDE.local.md", cwd=root)
    if private:
        raise RemoteError(f"refusing private paths in snapshot: {private}; check .git/info/exclude")
    head = git("rev-parse", "HEAD", cwd=root)
    main = git("rev-parse", "--verify", "origin/main^{commit}", cwd=root)
    commit = None
    if run:
        # The worker pins a matching snapshot under this run's own ref.
        # A miss (including after close) takes the normal atomic push.
        lookup = dict(version=protocol.VERSION, token=protocol.token(host["token"]),
                      operation="pin", name=name, id=run, tree=tree, head=head, main=main)
        try:
            with connection(host, lookup, via == "ssh" or not host.get("address")) as replies:
                commit = json.loads(next(replies)).get("snapshot")
        except (OSError, StopIteration, ValueError):
            pass
    if not commit:
        parents = ["-p", head] + (["-p", main] if main != head else [])
        commit = git("commit-tree", tree, *parents, "-m", "Build working tree", cwd=root)
        # Pin each submitted snapshot even when another caller advances NAME.
        refs = [f"{commit}:refs/build/{name}"]
        if run:
            refs.append(f"{commit}:refs/build-runs/{name}/{run}")
        push(root, host, *refs)
    path = item.common_directory(root) / "info/exclude"
    return dict(name=name, tree=tree, head=head, main=main, snapshot=commit,
                exclude=path.read_text() if path.exists() else "")


def cmd_setup(cwd, args):
    root, hosts = load_hosts(cwd)
    host = get_host(hosts, args.host)
    checkout = require_checkout(args.host, host)
    commit = git("rev-parse", "--verify", "origin/main^{commit}", cwd=root)
    git("cat-file", "-e", commit + ":scripts/build_worker.py", cwd=root)
    push(root, host, f"{commit}:refs/landin-worker/deployed")
    script = f'''set -eu
{expand_tilde_sh(checkout)}
cd "$HOME/landin-worker"
test -f process.local.toml
if ! test -d {commit}; then git -C "$p" worktree add --detach "$PWD/{commit}" {commit}; fi
test "$(git -C {commit} rev-parse HEAD)" = {commit}
ln -s {commit} "current.$$"
mv -Tf "current.$$" current
systemctl --user restart landin-build-worker.service
'''
    return run_ssh(host, script, timeout=120).returncode


@contextlib.contextmanager
def connection(host, request, ssh):
    data = json.dumps(request).encode() + b"\n"
    if len(data) > 1024 * 1024:
        raise RemoteError("encoded request exceeds 1 MiB, shorten the script or arguments")
    if not ssh:
        with socket.create_connection((host["address"], host["port"]), timeout=10) as stream:
            stream.settimeout(75)
            stream.sendall(data)
            with stream.makefile("rb") as replies:
                yield replies
        return
    remote = 'export PATH="$HOME/.nix-profile/bin:$PATH" XDG_RUNTIME_DIR="/run/user/$(id -u)"; ' \
             'exec python3 "$HOME/landin-worker/current/scripts/build_worker.py" --relay'
    with subprocess.Popen([*ssh_argv(host), "-o", "ServerAliveInterval=15", "-o",
                           "ServerAliveCountMax=3", host["ssh"], remote],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            proc.stdin.write(data)
            proc.stdin.close()
            yield proc.stdout
        finally:
            if proc.poll() is None:
                proc.terminate()


def receive(host, request, via, *, acknowledged=None):
    """Reconnect using the original id. An uncertain submission is safe
    to repeat even if the connection broke before the first reply."""
    ssh = via == "ssh" or not host.get("address")
    reconnect = None
    deadline = time.monotonic() + request["wait"] if request["wait"] else None
    seen = set()
    while True:
        artifacts = []
        if deadline:
            request["wait"] = max(.001, deadline - time.monotonic())
        try:
            with connection(host, request, ssh) as replies:
                for line in replies:
                    reply = json.loads(line)
                    if acknowledged:
                        acknowledged()
                        acknowledged = None
                    if "id" in reply:
                        request["id"] = reply["id"]
                        if request["operation"] == "submit":
                            request["operation"] = "attach"
                    if reply.get("outcome") or reply["event"] == "result":
                        return reply, artifacts
                    if reply["event"] == "file":
                        artifacts.append(reply)
                    elif reply.get("phase") not in seen:
                        seen.add(reply["phase"])
                        print(f"{reply['id']} {reply['phase']}", file=sys.stderr, flush=True)
                raise ConnectionError("worker closed the connection")
        except OSError as error:
            if request["operation"] == "probe":
                raise RemoteError(f"probe connection lost: {error}") from error
            if not ssh:
                print(f"build worker unavailable ({error}), using SSH", file=sys.stderr)
                ssh = True
                continue
            if reconnect is None:
                reconnect = time.monotonic() + (60 if deadline else 600)
                if deadline:
                    reconnect = min(reconnect, deadline)
            if time.monotonic() >= reconnect:
                raise RemoteError(f"lost build worker: {error}") from error
            time.sleep(2)


def fetch_file(host, directory, entry):
    name = entry["name"]
    if not (name in ("changes.patch", "command.log") or name.startswith("artifacts/")):
        raise RemoteError(f"unexpected result file: {name}")
    if "error" in entry:
        raise RemoteError(entry["error"])
    path = protocol.inside(directory, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    if "rsync" not in entry:
        protocol.write(path, base64.b64decode(entry["data"], validate=True))
        return
    # The original protocol calls a large file's remote path "rsync".
    # Stream it over SSH into a sibling so a partial file is never applied.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        try:
            subprocess.run([*ssh_argv(host), host["ssh"], "cat -- " + shlex.quote(entry["rsync"])],
                           stdin=subprocess.DEVNULL, stdout=out, check=True, timeout=900)
            os.replace(out.name, path)
        finally:
            Path(out.name).unlink(missing_ok=True)


def store_result(root, host, args, reply, files, outcome):
    result = reply["result"]
    status = result["exit_status"]
    tail = reply["tail"]
    tags = reply.get("tags", [tag for tag in ("FILTERED", "HOST-ONLY") if tag in tail])
    scope = " ".join(tags)
    if result.get("limit_reached"):
        scope += " limit reached"
    runtime = max(0, result["elapsed_seconds"] - result.get("slot_wait_seconds", 0))
    summary = (f"{reply['pool']} {reply['name']} {reply['id']} exit {status} "
               f"{runtime:.1f}s (queued {reply['queued']:.1f}s) "
               f"tree {result['tree'][:12]} {result['machine']} {scope}\n"
               f"  {shlex.join(result['command'])[:500]}\n  log {host['ssh']}:{result['log']}\n")
    report = sys.stderr if reply.get("script") else sys.stdout
    if reply.get("script"):
        print(tail, end="", flush=True)
    elif status:
        summary += tail.encode()[-2450:].decode(errors="replace").strip() + "\n"
    print(summary, end="", flush=True, file=report)
    outcome.update(outcome="finished", exit_status=status)
    if args.result:
        protocol.save(args.result, outcome)
    _, records = identity(root, reply["name"])
    directory = records / protocol.checked(reply["id"], "[a-zA-Z0-9-]+")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    protocol.save(directory / "result.json", result)
    protocol.write(directory / "summary.txt", summary.encode())

    errors = list(reply.get("file_errors", []))
    fetched = set()
    for entry in files:
        name = entry["name"]
        try:
            fetch_file(host, directory, entry)
            fetched.add(name)
        except (OSError, ValueError, RemoteError, subprocess.SubprocessError) as error:
            retry = f"python3 scripts/build_host.py attach {reply['id']}"
            if name == "command.log" or name.startswith("artifacts/steps/"):
                retry += " --log"
            errors.append(f"{name} not fetched: {error}. Retry with {retry}")
    if errors:
        outcome["file_errors"] = errors
        for error in errors:
            print(f"result kept: {error}", file=sys.stderr)
    if any(name.startswith("artifacts/") for name in fetched):
        print(f"artifacts: {directory / 'artifacts'}", file=report)
    patch = directory / "changes.patch"
    if "changes.patch" not in fetched:
        if args.apply:
            reason = "--apply refused: changes.patch unavailable"
            print(reason, file=sys.stderr)
            outcome.update(apply_outcome="refused", reason=reason)
        return
    if not patch.stat().st_size:
        if args.apply:
            outcome["apply_outcome"] = "unchanged"
        return
    print(f"patch: {patch}", file=report)
    if args.apply:
        try:
            if local_selection.working_tree(root) != result["tree"]:
                raise RemoteError("local tree changed")
            git("apply", "--binary", str(patch), cwd=root)
            outcome["apply_outcome"] = "applied"
        except (OSError, lib.GitError, RemoteError) as error:
            reason = f"{error}, --apply refused; patch saved in {patch}"
            print(reason, file=sys.stderr)
            outcome.update(apply_outcome="refused", reason=reason)


def build(root, args, trailing):
    session = contextlib.ExitStack()
    run = getattr(args, "run", None)
    outcome = {"outcome": "no-result", "id": run, "exit_status": None}
    try:
        config = main_checkout(root) / "process.local.toml"
        host = lib.load_config(config.parent).get("build", {})
        if not host.get("ssh"):
            raise RemoteError(f"configure [build] in {config}")
        request = dict(version=protocol.VERSION, token=protocol.token(host["token"]),
                       operation=args.command, wait=args.wait, log=args.log)
        if args.command == "probe":
            if not trailing:
                raise RemoteError("pass -- COMMAND ...")
            request.update(name=identity(root, args.name)[0], cmd=trailing)
            if args.snippet:
                request["snippet"] = sys.stdin.read() if args.snippet == "-" else Path(args.snippet).read_text()
        if args.command in ("try", "full", "open", "close"):
            name, _ = identity(root, args.name)
            # The worker serializes tickets, but the push to refs/build/NAME
            # precedes its lock. Protect that interval across linked worktrees
            # until the first reply, without locking during the command.
            session.enter_context(protocol.lock(item.common_directory(root) / f"build-{name}.lock", remove=True))
            request["name"] = name
            if args.command in ("try", "full"):
                if args.python or args.shell:
                    if trailing or args.reuse:
                        raise RemoteError("scripts take neither -- COMMAND nor --reuse")
                    path = args.python or args.shell
                    request["script"] = sys.stdin.read() if path == "-" else Path(path).read_text()
                    trailing = ["python3" if args.python else "bash"]
                request["changes"] = args.apply or args.patch
                if not trailing:
                    raise RemoteError("pass -- COMMAND ...")
                run = time.strftime("%Y%m%dT%H%M%SZ-", time.gmtime()) + secrets.token_hex(8)
                request.update(operation="submit", pool=args.command, cmd=trailing, limit=args.limit,
                               cwd=args.cwd, lanes=args.lane, reuse=args.reuse, fresh=args.fresh,
                               fetch=args.fetch, env={k: os.environ[k] for k in protocol.ENVIRONMENT
                                                      if k in os.environ})
            if args.command != "close":
                request.update(snapshot(root, host, name, run, args.via))
        if run:
            request["id"] = outcome["id"] = run
            if args.result:
                protocol.save(args.result, outcome)
        reply, files = receive(host, request, args.via, acknowledged=session.close)
        outcome["id"] = request.get("id")
        if reply.get("outcome") == "no-result":
            outcome["final"] = True
            raise RemoteError(reply["reason"])
        if args.command == "probe":
            print(reply["output"], end="")
            if reply["status"] and not reply["output"]:
                print(f"probe exited {reply['status']} without output (limits 2s, 128 MiB). "
                      "Use try for a logged run.", file=sys.stderr)
            outcome.update(outcome="finished", exit_status=reply["status"])
            return reply["status"]
        if reply.get("outcome") == "running":
            outcome["outcome"] = "running"
            print(f"still running ({reply['phase']})")
            return 124
        if reply.get("outcome") == "finished":
            store_result(root, host, args, reply, files, outcome)
            return outcome["exit_status"]
        if reply.get("cancelled"):
            outcome["reason"] = "cancelled"
        if args.command == "status":
            active = {item.slug(state["item"]) for state in item.running_states(root)}
            reply["without_item"] = sorted(set(reply["sessions"]) - active)
        print(json.dumps(reply, indent=2))
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, RemoteError,
            lib.GitError, lib.ConfigError) as error:
        if outcome["outcome"] == "finished":
            print(f"build_host.py: cannot save run files: {error}", file=sys.stderr)
            outcome.setdefault("file_errors", []).append(str(error))
            if args.apply:
                outcome.update(apply_outcome="refused", reason=str(error))
            return outcome["exit_status"]
        print(f"build_host.py: no result: {error}", file=sys.stderr)
        outcome["reason"] = str(error)
        return 125
    finally:
        session.close()
        if (outcome["id"] and outcome["outcome"] != "finished" and args.command != "cancel"
                and not outcome.get("final")):
            print(f"python3 scripts/build_host.py attach {outcome['id']}", file=sys.stderr)
        if args.result:
            protocol.save(args.result, outcome)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    try:
        parser.epilog = f"Configuration: {main_checkout(Path.cwd()) / 'process.local.toml'}"
    except lib.GitError:
        parser.epilog = "Configuration: process.local.toml in the main checkout"
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list configured SSH hosts from process.local.toml")

    p = sub.add_parser("check", help="verify SSH reachability and remote checkout")
    p.add_argument("host")
    p.add_argument("--timeout", type=float, default=30.0)

    p = sub.add_parser("sync", help="push a commit and check it out in a detached remote worktree")
    p.add_argument("host")
    p.add_argument("--name", help="remote worktree tag (default: current branch name)")
    p.add_argument("--rev", default="HEAD", help="local revision to sync (default: HEAD)")

    p = sub.add_parser("run", help="run a command on a remote host over SSH")
    p.add_argument("host")
    p.add_argument("--sync", action="store_true", help="sync local commit into a detached remote worktree first")
    p.add_argument("--name", help="remote worktree tag when using --sync")
    p.add_argument("--rev", default="HEAD", help="local revision when using --sync (default: HEAD)")
    p.add_argument("--cwd", help="working directory on the remote host")
    p.add_argument("--timeout", type=float, default=None, help="timeout in seconds")
    p.add_argument("cmd", nargs="*", help="command to run (pass after --)")

    p = sub.add_parser("clean", help="remove temporary remote worktree(s) and refs")
    p.add_argument("host")
    p.add_argument("--name", help="remote worktree tag to remove (default: current branch)")
    p.add_argument("--all", action="store_true", help="remove every remote-run worktree and ref")

    p = sub.add_parser("setup", help="deploy origin/main to the configured build host")
    p.add_argument("host")
    operations = ("probe", "try", "full", "open", "close", "status", "attach", "cancel")
    for operation in operations:
        p = sub.add_parser(operation, epilog=parser.epilog)
        p.add_argument("--via", choices=("auto", "ssh"), default="auto")
        p.add_argument("--wait", type=float, default=270, help="seconds, 0 for no bound")
        p.add_argument("--result", type=Path)
        if operation == "probe":
            p.set_defaults(log=False, apply=False)
        else:
            p.add_argument("--log", action="store_true", help="also fetch command.log")
            p.add_argument("--apply", action="store_true", help="apply changes if the tree still matches")
        if operation in ("attach", "cancel"):
            p.add_argument("run")
        elif operation in ("open", "close"):
            p.add_argument("name")
        elif operation == "probe":
            p.add_argument("--snippet", metavar="FILE", help="append a temporary .ldn file from FILE or -")
            p.add_argument("name", nargs="?")
        elif operation in ("try", "full"):
            scripts = p.add_mutually_exclusive_group()
            for language in ("python", "shell"):
                scripts.add_argument("--" + language, metavar="FILE", help="script file or - for stdin")
            p.add_argument("--patch", action="store_true", help="collect changes for later application")
            p.add_argument("name", nargs="?")
            p.add_argument("--limit", type=int, default=1800 if operation == "try" else 7200)
            p.add_argument("--lane", action="append", default=[])
            p.add_argument("--reuse", action="store_true")
            p.add_argument("--fresh", action="store_true")
            p.add_argument("--cwd", default=".")
            p.add_argument("--fetch", action="append", default=[])

    argv = sys.argv[1:]
    trailing: list[str] = []
    if "--" in argv:
        idx = argv.index("--")
        argv, trailing = argv[:idx], argv[idx + 1:]
    args = parser.parse_args(argv)
    if args.command == "run" and trailing:
        args.cmd = [*args.cmd, *trailing]
    try:
        if args.command in operations:
            if args.wait < 0 or not math.isfinite(args.wait) or getattr(args, "limit", 1) <= 0:
                parser.error("--wait must be nonnegative and --limit positive")
            return build(Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd())), args, trailing)
        return globals()["cmd_" + args.command](Path.cwd(), args)
    except (RemoteError, lib.GitError, lib.ConfigError, OSError, subprocess.SubprocessError) as err:
        print(f"build_host.py: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
