#!/usr/bin/env python3
"""Build host service. Run from a deployed checkout with the host's [build]
settings in ~/landin-worker/process.local.toml. See docs/harnesses.md.

Each request has a durable ticket next to (never in) run_logged's output
directory. The ticket precedes detach. After a restart a ticket past the
launch boundary can only be observed, never started again.
"""
import argparse
import base64
import contextlib
import errno
import fcntl
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import socket
import socketserver
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tomllib

import host_slots
import local_selection
import run_logged

VERSION = 2
ENVIRONMENT = ("LANDIN_BUILD_MODE", "LANDIN_BUILD_INCREMENTAL", "LANDIN_TEST_TARGET")
SECRET_PATHS = (".env", "docs/secrets.md")
INLINE = 4 * 1024 * 1024
SCRIPTS = Path(__file__).resolve().parent
SLOT_WAIT = 3600
PREPARE = 900
TICK = threading.Event()


def token(path):
    path = Path(path).expanduser()
    if not stat.S_ISREG(path.lstat().st_mode) or stat.S_IMODE(path.stat().st_mode) != 0o600:
        raise ValueError(f"{path} must be a regular file with mode 0600")
    value = path.read_text().strip()
    if not value:
        raise ValueError(f"empty token in {path}")
    return value


def checked(value, pattern):
    if not re.fullmatch(pattern, value):
        raise ValueError(f"invalid build identifier {value!r}")
    return value


def inside(root, relative):
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root.resolve()):
        raise ValueError(f"outside the worktree: {relative}")
    return path


def write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(data)
    os.replace(out.name, path)


def save(path, data):
    write(path, json.dumps(data).encode() + b"\n")


def read(path):
    return json.loads(path.read_bytes())


@contextlib.contextmanager
def lock(path, blocking=True, *, remove=False):
    while True:
        with path.open("a") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
            # A close may have unlinked the lock while we waited. Never
            # enter on the old inode alongside a holder of the new one.
            try:
                if not os.path.samefile(path, stream.fileno()):
                    continue
            except FileNotFoundError:
                continue
            yield
            if remove:
                path.unlink()
            return


def execute(args, cwd, *, env=None, deadline=None):
    timeout = 60 if deadline is None else deadline - time.monotonic()
    if timeout <= 0:
        raise ValueError("preparation timed out")
    result = subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=timeout)
    if result.returncode:
        raise ValueError(f"{args[0]} failed: {result.stderr.decode(errors='replace')[-1500:]}")
    return result.stdout


def git(root, *args, **kwargs):
    return execute(["git", *args], root, **kwargs).decode().strip()


class Mismatch(ValueError):
    pass


def idle(wt):
    """Do not reuse a checkout if a wrapper died with children still
    in its scope. A detached process can outlive its process group."""
    marker = wt.with_name(wt.name + ".active")
    if marker.exists():
        ticket = Path(marker.read_text())
        job = read(ticket)
        if job["boot"] == boot_id():
            scope = job.get("scope")
            if not scope:
                # The launcher can die after spawning the wrapper but before
                # recording its unit. Check both the wrapper and any surviving
                # scope members before releasing even a failed run's checkout.
                directory = ticket.with_suffix("")
                running = directory / "running.json"
                if running.exists() and run_logged.wrapper_alive(read(running)):
                    raise ValueError(f"previous wrapper still active: {job['id']}")
                scope = run_logged.scope_stem(directory) + "-*.scope"
            active = execute(["systemctl", "--user", "list-units", "--no-legend",
                              "--state=activating,active,deactivating", scope], wt.parent)
            if active.strip():
                raise ValueError(f"previous scope still active: {scope}")
        marker.unlink()


def boot_id():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def prepare(repo, wt, request, deadline):
    """Each checkout shares objects but has independent refs and excludes.
    In particular a concurrent full run can have an older origin/main.
    """
    tree, head, main = (checked(request[k], r"[0-9a-f]{40}") for k in ("tree", "head", "main"))
    snapshot = checked(request["snapshot"], r"[0-9a-f]{40}")
    revisions = git(repo, "show", "-s", "--format=%T %P", snapshot, deadline=deadline)
    if revisions.split() != [tree, *dict.fromkeys((head, main))]:
        raise Mismatch("pushed snapshot does not match the requested tree, HEAD and origin/main")
    if git(repo, "ls-tree", tree, "--", *SECRET_PATHS, deadline=deadline):
        raise ValueError("refusing a tree with private files")
    private = wt / ".git/landin-index"
    if not wt.exists():
        git(repo, "init", "-q", str(wt), deadline=deadline)
        objects = git(repo, "rev-parse", "--path-format=absolute", "--git-path", "objects")
        (wt / ".git/objects/info/alternates").write_text(objects + "\n")
    (wt / ".git/info/exclude").write_text(request["exclude"])
    env = dict(os.environ, GIT_INDEX_FILE=str(private))
    # Preserve the private index for repairs. A command can have edited
    # either the public index or untracked sources even on a snapshot hit.
    try:
        if (private.exists() and (wt / ".git/index").exists()
                and git(wt, "rev-parse", "HEAD", "origin/main", "HEAD^{tree}").split()
                == [head, main, git(wt, "write-tree")]
                and local_selection.working_tree(wt) == tree):
            return
    except ValueError:
        pass  # damaged public index or refs, repair below
    for attempt in range(2):
        if attempt:
            private.unlink(missing_ok=True)
        try:
            git(wt, "read-tree", "-u", "--reset", tree, env=env, deadline=deadline)
            # Clean *before* resetting to HEAD. New files in T are still
            # protected by this index, ignored objects by the ignore rules.
            git(wt, "clean", "-ffd", env=env, deadline=deadline)
        except ValueError:
            if attempt:
                raise
            continue
        git(wt, "update-ref", "--no-deref", "HEAD", head, deadline=deadline)
        git(wt, "update-ref", "refs/remotes/origin/main", main, deadline=deadline)
        shutil.copyfile(private, wt / ".git/index")
        git(wt, "reset", "-q", deadline=deadline)
        actual = local_selection.working_tree(wt)
        if actual == tree:
            return
    paths = git(wt, "diff", "--name-only", tree, actual) if actual else "cannot read working tree"
    raise Mismatch(f"worktree differs from {tree}: {paths[:1500]}")


def files(directory, request, log):
    names = list(request.get("artifacts", []))
    if request.get("patch", True):
        names.insert(0, "changes.patch")
    if log or any(arg.endswith("firmware_limits.py") for arg in request["cmd"]):
        names.append("command.log")
        if "script" in request:
            names.extend(str(path.relative_to(directory))
                         for path in sorted((directory / "artifacts/steps").glob("*.log")))
    for name in names:
        try:
            path = inside(directory, name)
            if path.stat().st_size > INLINE:
                yield {"event": "file", "name": name, "rsync": str(path)}
            else:
                yield {"event": "file", "name": name, "data": base64.b64encode(path.read_bytes()).decode()}
        except (OSError, ValueError, RuntimeError) as error:
            yield {"event": "file", "name": name, "error": str(error)}


def collect_patch(wt, directory, request):
    after = local_selection.working_tree(wt)
    if not after:
        raise ValueError("cannot compute the result tree")
    patch = execute(["git", "diff", "--binary", "--no-ext-diff", request["tree"], after,
                     "--", ".", *[f":(exclude){path}" for path in SECRET_PATHS]], wt)
    write(directory / "changes.patch", patch)


def collect_artifacts(wt, directory, relative):
    source = inside(wt, relative)
    if source != wt / relative or not source.exists():
        raise ValueError(f"missing or indirect artifact {relative}")
    for path in source.rglob("*") if source.is_dir() else [source]:
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f"refusing special artifact {path}")
        if path.is_file():
            name = str(path.relative_to(wt))
            if name in SECRET_PATHS or name.startswith(".git/"):
                raise ValueError(f"private artifact {name}")
            ignored = subprocess.run(["git", "check-ignore", "-q", "--", name],
                                     cwd=wt, capture_output=True, timeout=60)
            if ignored.returncode:
                detail = ignored.stderr.decode(errors="replace").strip()
                raise ValueError(detail or f"{name} is tracked or not ignored. Fetch ignored files only")
            target = directory / "artifacts" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            yield str(target.relative_to(directory))


def collect(wt, directory, job):
    job.update(artifacts=[], file_errors=[], patch=False)
    try:
        if job.get("changes", True):
            collect_patch(wt, directory, job)
            job["patch"] = True
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        job["file_errors"].append(f"changes.patch: {error}")
    for relative in job["fetch"]:
        try:
            job["artifacts"].extend(collect_artifacts(wt, directory, relative))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            job["file_errors"].append(f"--fetch {relative}: {error}")


def log_summary(path):
    """Keep the tail bounded even when a command prints a single long line."""
    tags = ("FILTERED", "HOST-ONLY")
    found = set()
    tail = b""
    with path.open("rb") as stream:
        while chunk := stream.read(65536):
            block = tail + chunk
            found.update(tag for tag in tags if tag.encode() in block)
            tail = block[-3500:]
    return tail.decode(errors="replace"), [tag for tag in tags if tag in found]


class Worker:
    def __init__(self, config, relay=False):
        self.config = config
        self.settings = tomllib.loads(config.read_text())["build"]
        self.repo = Path(self.settings["checkout"]).expanduser().resolve()
        self.home = Path.home()
        self.work = self.home / "wt"
        self.runs = self.home / "runs"
        for path in (self.work, self.runs):
            path.mkdir(mode=0o700, exist_ok=True)
        self.socket = config.parent / "worker.sock"
        self.secret = token(self.settings["token"])
        self.boot = boot_id()
        self.relay = relay
        self.environments = {}
        self.prepared = {}
        self.scope_ready = False
        self.cache_lock = threading.Lock()

    def pool(self, pool):
        default = str(host_slots.directory()) + ("-try" if pool == "try" else "")
        return Path(self.settings.get(pool + "_dir", default)).expanduser().resolve()

    def environment(self, wt, pool, extra, deadline, announce):
        key = hashlib.sha256(b"".join((wt / p).read_bytes() for p in
                                      ("flake.nix", "flake.lock", "environments/pins.sh"))).hexdigest()[:16]
        with self.cache_lock:
            if key not in self.environments:
                announce("preparing environment")
                path = execute(["./scripts/agent_env.sh"], wt, deadline=deadline).decode().strip()
                if not path or path == "/dev/null":
                    raise ValueError("agent_env.sh returned /dev/null or no environment, check nix on the unit's PATH")
                exports = execute(["bash", "-c", 'set -e; . "$1"; env -0', "worker", path],
                                  wt, deadline=deadline)
                self.environments[key] = dict(line.split("=", 1) for line in
                                              os.fsdecode(exports).split("\0") if "=" in line)
            env = self.environments[key].copy()
        where = self.pool(pool)
        if self.pool("try") == self.pool("full"):
            raise ValueError("try and full need separate slot directories")
        cap = (where / "run-memory-max").read_text().strip()
        slots = (where / "slots").read_text().strip()
        if not re.fullmatch("[1-9][0-9]*[KMGT]?", cap) or not slots.isdigit() or int(slots) < 1:
            raise ValueError(f"configure slots and run-memory-max in {where}")
        for key in (host_slots.HELD, host_slots.COUNT, run_logged.SCOPE, run_logged.DETACHED):
            env.pop(key, None)
        git_program = Path(self.settings.get("git_bin", "~/.nix-profile/bin")).expanduser() / "git"
        if not git_program.is_file():
            raise ValueError("set build.git_bin to the Nix git bin directory")
        env.update({k: v for k, v in extra.items() if k in ENVIRONMENT})
        env.update(PATH=f"{git_program.resolve().parent}:{env['PATH']}", PWD=str(wt),
                   LANDIN_HEAVY_JOBS_DIR=str(where), LANDIN_RUN_MEMORY_MAX=cap,
                   PYTHON_CPU_COUNT=str(self.settings.get("cpu_count", 16)),
                   LANDIN_CORTEX_TOOLS=str(self.home / ".cache/landin/cortex-m"),
                   LANDIN_TEST_JOBS=str(self.settings.get(pool + "_jobs", 32 if pool == "try" else 16)))
        return env

    def tickets(self, pattern="*"):
        for path in sorted(self.runs.glob(f"{pattern}/*.ticket")):
            try:
                yield path, read(path)
            except FileNotFoundError:
                continue  # expired during the scan

    def sweep(self):
        """Only completed worker runs age out. Other directories under
        ~/runs, including records from older tools, are not ours."""
        cutoff = time.time() - local_selection.RUNS_KEPT_DAYS * 86400
        protected = {p.read_text() for p in self.work.glob("*.active")}
        for path, job in self.tickets():
            if str(path) in protected or "outcome" not in job or path.stat().st_mtime >= cutoff:
                continue
            with lock(self.runs / (job["name"] + ".sessions"), remove=True):
                directory = path.with_suffix("")
                if directory.is_dir():
                    shutil.rmtree(directory)
                for suffix in (".launch", ".lock", ".cancel", ".script", ".ticket"):
                    path.with_suffix(suffix).unlink(missing_ok=True)
        run_logged.prune_index()

    def start(self, path):
        if self.relay:
            subprocess.Popen([sys.executable, __file__, "--config", str(self.config),
                              "--process", str(path)], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        else:
            threading.Thread(target=self.process, args=(path,), daemon=True).start()

    def process(self, ticket):
        job = read(ticket)
        wt = self.work / (job["name"] + (".full" if job["pool"] == "full" else ""))
        try:
            with lock(ticket.with_suffix(".lock"), False):
                self.queue(ticket, wt)
        except BlockingIOError:
            return  # already supervised, including by the SSH fallback

    def queue(self, ticket, wt):
        job = read(ticket)
        if "outcome" in job:
            return
        directory = ticket.with_suffix("")
        cancel = ticket.with_suffix(".cancel")

        def update(phase, **data):
            job.update(phase=phase, **data)
            save(ticket, job)

        try:
            if job["boot"] != self.boot and not (directory / "result.json").exists():
                raise ValueError("lost run after host restart")
            # Serialise by worktree, independently of host_slots' pool queue.
            while True:
                previous = [j for _, j in self.tickets(job["name"])
                            if j["pool"] == job["pool"] and j["created"] < job["created"]
                            and "outcome" not in j]
                if not previous:
                    break
                if cancel.exists():
                    raise ValueError("cancelled in queue")
                if time.time() - job["created"] >= SLOT_WAIT:
                    raise ValueError("no slot before the queue deadline")
                TICK.wait(0.25)
            with lock(self.work / (wt.name + ".lock")):
                if job["phase"] not in ("launching", "detached"):
                    if cancel.exists():
                        raise ValueError("cancelled in queue")
                    deadline = time.monotonic() + PREPARE
                    update("preparing", preparing=time.time())
                    idle(wt)
                    if job["fresh"]:
                        self.remove(wt)
                    self.claim(wt)
                    self.prepared.pop(wt, None)
                    prepare(self.repo, wt, job, deadline)
                    env = self.environment(wt, job["pool"], job["env"], deadline, update)
                    if job["phase"] == "preparing environment":
                        # Sourcing a new environment ran checkout code after
                        # verification. Never attest a tree it changed.
                        if local_selection.working_tree(wt) != job["tree"]:
                            raise Mismatch("environment preparation changed the working tree")
                    self.prepared[wt] = env.copy()
                    cwd = inside(wt, job["cwd"])
                    if cancel.exists():
                        raise ValueError("cancelled before launch")
                    update("launching", launched=time.time(), direct=True)
                    cmd = ["python3", str(SCRIPTS / "run_logged.py"), "--output", str(directory),
                           "--detach", "--require-scope", "--limit", str(job["limit"])]
                    cmd += ["--lane=" + lane for lane in job["lanes"]]
                    # Start at the root so run_logged records the entire tree.
                    command = job["cmd"]
                    if "script" in job:
                        command = [*command, str(ticket.with_suffix(".script"))]
                        env.update(PYTHONPATH=os.pathsep.join((str(SCRIPTS), env.get("PYTHONPATH", ""))),
                                   LANDIN_STEP_DIR=str(directory / "artifacts/steps"),
                                   LANDIN_STEP_ROOT=str(wt))
                    if cwd != wt:
                        command = ["sh", "-c", 'cd "$1" && shift && exec "$@"', "build",
                                   str(cwd), *command]
                    marker = wt.with_name(wt.name + ".active")
                    write(marker, str(ticket).encode())
                    # This supervisor already survives the client. Launch the
                    # detached wrapper directly, without forking the service.
                    scope = run_logged.scope_prefix(directory, env, probe=not self.scope_ready)
                    if not scope:
                        raise ValueError("no systemd scope available, command not started")
                    unit = scope[5].removeprefix("--unit=") + ".scope"
                    env.update({run_logged.DETACHED: "worker", "LANDIN_EXPECTED_SCOPE": unit,
                                "LANDIN_PREPARED_TREE": job["tree"]})
                    with ticket.with_suffix(".launch").open("wb") as stream:
                        child = subprocess.Popen([*scope, *cmd, "--", *command], cwd=wt, env=env,
                                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                                 stderr=stream, start_new_session=True)
                    threading.Thread(target=child.wait, daemon=True).start()
                    while not (directory / "running.json").exists():
                        if child.poll() is not None:
                            # A short run can publish both records and exit
                            # between the existence check and poll().
                            if (directory / "running.json").exists():
                                break
                            error = ticket.with_suffix(".launch").read_bytes()[-1500:]
                            raise ValueError("systemd-run refused its scope or wrapper failed: "
                                             + error.decode(errors="replace"))
                        if time.monotonic() >= deadline:
                            raise ValueError("lost launcher at preparation deadline")
                        TICK.wait(.01)
                    self.scope_ready = True
                    update("detached", scope=unit)
                if job["phase"] == "launching":
                    launch = ticket.with_suffix(".launch")
                    running = directory / "running.json"
                    while job.get("direct") or not launch.exists() or not launch.stat().st_size:
                        # The wrapper records its scope before the launcher
                        # acknowledges detach. Recover it without relaunching.
                        if running.exists() and (unit := read(running).get("scope")):
                            break
                        if time.time() - job["launched"] >= 60:
                            raise ValueError("lost launcher before detach")
                        TICK.wait(0.2)
                    else:
                        scope = re.search(rb"^scope: ([^,]+),", launch.read_bytes(), re.M)
                        if not scope:
                            self.stop(directory)
                            raise ValueError("no systemd scope created, stopped run")
                        unit = scope[1].decode() + ".scope"
                    update("detached", scope=unit)
                result = self.observe(directory, job, cancel)
                if not job.get("scope") or result.get("scope") != job["scope"]:
                    raise ValueError("missing or wrong systemd scope")
                if not isinstance(result.get("memory_max"), int):
                    raise ValueError("the scope has no recorded memory cap")
                if result.get("tree") != job["tree"]:
                    raise Mismatch("run did not record the requested tree")
                # The wrapper writes the result before exiting the scope.
                # Wait until even children outside its group are gone.
                for attempt in range(10):
                    try:
                        idle(wt)
                        break
                    except ValueError:
                        if attempt == 9:
                            raise
                        TICK.wait(.03 if attempt < 2 else .25)
                # The wrapper's result is durable. Keep the ticket detached
                # until files are ready so restart can repeat collection only.
                update("detached", status=result["exit_status"])
                collect(wt, directory, job)
                update("result", outcome="finished")
        except Exception as error:
            update("mismatch" if isinstance(error, Mismatch) else "error",
                   outcome="no-result", reason=str(error))

    def stop(self, directory):
        execute([sys.executable, str(SCRIPTS / "run_logged.py"), "--stop", str(directory)],
                self.repo, deadline=time.monotonic() + 90)

    def observe(self, directory, job, cancel):
        result = directory / "result.json"
        while not result.exists():
            running = directory / "running.json"
            if not running.exists():
                if time.time() - job["launched"] > 60:
                    raise ValueError("lost launcher before detach")
            else:
                record = read(running)
                if not run_logged.wrapper_alive(record):
                    if result.exists():
                        break
                    raise ValueError("lost wrapper without a result")
                if cancel.exists():
                    self.stop(directory)
                    raise ValueError("cancelled")
                holder = self.pool(job["pool"]) / ("holder-%d" % record["pid"])
                queued = job["preparing"] - job["created"]
                if time.time() - job["launched"] + queued > SLOT_WAIT and not holder.exists():
                    if not result.exists():
                        self.stop(directory)
                        raise ValueError("no slot before the queue deadline")
            TICK.wait(.01 if time.time() - job["launched"] < 2 else .2)
        return read(result)

    def claim(self, wt):
        marker = self.work / (wt.name + ".owned")
        if (wt.exists() and not marker.exists()) or wt.is_symlink():
            raise ValueError(f"not a worker checkout: {wt}")
        marker.touch()

    def probe(self, request):
        wt = self.work / request["name"]
        # Never queue behind a build, invoke agent_env.sh or create a ticket.
        # One transient service across sessions, including after a restart.
        with lock(self.work / (wt.name + ".lock"), False), tempfile.TemporaryFile() as output:
            idle(wt)
            if wt not in self.prepared or not wt.is_dir() or wt.is_symlink():
                raise ValueError("run try for this item first to prepare its checkout")
            env = self.prepared[wt]
            command = request["cmd"]
            if not isinstance(command, list) or not command or not all(isinstance(a, str) for a in command):
                raise ValueError("pass a probe command")
            with tempfile.TemporaryDirectory() as scratch:
                if "snippet" in request:
                    source = Path(scratch) / "main.ldn"
                    source.write_text(request["snippet"])
                    command = [*command, str(source)]
                done = subprocess.run([
                    "systemd-run", "--user", "--pipe", "--wait", "--collect", "--quiet",
                    "--unit=landin-build-probe", "--working-directory=" + str(wt),
                    "-p", "RuntimeMaxSec=2s", "-p", "KillSignal=SIGKILL",
                    "-p", "MemoryMax=128M", "-p", "MemorySwapMax=0", "-p", "TasksMax=8",
                    "-p", "CPUQuota=100%", "-p", "LimitFSIZE=1M", "-p", "LimitCORE=0",
                    "--", sys.executable, "-I", str(SCRIPTS / "build_probe.py")],
                    input=json.dumps([env, command]).encode(), stdout=output,
                    stderr=subprocess.STDOUT, timeout=6)
            output.seek(max(0, output.tell() - 3500))
            return dict(event="result", status=done.returncode,
                        output=output.read().decode(errors="replace"))

    def remove(self, wt):
        self.prepared.pop(wt, None)
        if wt.exists():
            self.claim(wt)
            shutil.rmtree(wt)
        (self.work / (wt.name + ".owned")).unlink(missing_ok=True)

    def session(self, request):
        name = request["name"]
        wt = self.work / name
        if request["operation"] == "open":
            with lock(self.work / (name + ".lock"), False):
                if not wt.exists():
                    idle(wt)
                    self.claim(wt)
                    prepare(self.repo, wt, request, time.monotonic() + PREPARE)
            return
        if any("outcome" not in job for _, job in self.tickets(name)):
            raise ValueError(f"{name} still has a run, cancel or wait first")
        for path in (wt, self.work / (name + ".full")):
            with lock(self.work / (path.name + ".lock"), remove=True):
                idle(path)
                self.remove(path)
        git(self.repo, "update-ref", "-d", "refs/build/" + name)
        for ref in git(self.repo, "for-each-ref", "--format=%(refname)",
                       f"refs/build-runs/{name}/").splitlines():
            git(self.repo, "update-ref", "-d", ref)

    def submit(self, request):
        name = request["name"]
        directory = self.runs / name
        directory.mkdir(mode=0o700, exist_ok=True)
        path = directory / (request["id"] + ".ticket")
        if path.exists():
            if read(path)["snapshot"] != request["snapshot"]:
                raise ValueError("run id already belongs to another request")
            return path
        checked(request["pool"], "try|full")
        if "script" in request:
            if request["reuse"] or request["cmd"] not in (["python3"], ["bash"]):
                raise ValueError("submit a Python or Bash script without --reuse")
            # Write once, before publishing the ticket. Pollers and queue
            # scans need only the flag, even for a large submitted script.
            write(path.with_suffix(".script"), request["script"].encode())
            request = dict(request, script=True)
        if request["reuse"] and not request["fresh"]:
            keys = ("tree", "head", "main", "cmd", "cwd", "env", "pool", "lanes", "fetch")
            for old, job in self.tickets(name):
                if ("script" not in job and job.get("changes", True) == request.get("changes", True)
                        and all(job[k] == request[k] for k in keys)
                        and ("outcome" not in job or job.get("status") == 0)):
                    return old
        save(path, dict(request, phase="queued", created=time.time(), boot=self.boot))
        self.start(path)
        return path

    def wait(self, path, request):
        deadline = time.monotonic() + request["wait"] if request["wait"] else float("inf")
        last = None
        heartbeat = 0
        while True:
            job = read(path)
            run = job["id"]
            directory = path.with_suffix("")
            if "outcome" in job:
                if request["operation"] == "cancel" and job.get("reason", "").startswith("cancelled"):
                    yield dict(event="result", id=run, cancelled=True)
                    return
                if job["outcome"] == "finished":
                    result = read(directory / "result.json")
                    yield from files(directory, job, request.get("log"))
                    errors = list(job.get("file_errors", []))
                    try:
                        tail, tags = log_summary(directory / "command.log")
                        if "script" in job:
                            for step in (directory / "artifacts/steps").glob("*.log"):
                                tags = sorted(set(tags).union(log_summary(step)[1]))
                    except OSError as error:
                        tail, tags = "", []
                        errors.append(f"cannot read command.log: {error}")
                    yield dict(event="result", outcome="finished", id=run, name=job["name"],
                               pool=job["pool"], result=result, script="script" in job,
                               tail=tail, tags=tags, file_errors=errors,
                               queued=job["preparing"] - job["created"] + result.get("slot_wait_seconds", 0))
                else:
                    yield dict(event=job["phase"], outcome="no-result", id=run, reason=job["reason"])
                return
            phase = job["phase"]
            if phase == "detached" and (directory / "running.json").exists():
                pid = read(directory / "running.json")["pid"]
                started = (last == "started" or (self.pool(job["pool"]) / f"holder-{pid}").exists()
                           or (directory / "result.json").exists())
                phase = "started" if started else "queued"
            if phase != last or time.monotonic() >= heartbeat:
                heartbeat = time.monotonic() + 30
                message = dict(event="progress", id=run, phase=phase)
                if phase == "queued":
                    pool = self.pool(job["pool"])
                    ahead = sum(j["created"] < job["created"] and j["pool"] == job["pool"]
                                and "outcome" not in j for _, j in self.tickets(job["name"]))
                    mine = None
                    if job["phase"] == "detached":
                        mine = next(pool.glob(f"waiter-*-{pid}"), None)
                    message.update(event="queued",
                                   place=1 + ahead + len(host_slots.waiting_before(pool, mine)),
                                   holders=host_slots.describe(host_slots.holders(pool)))
                elif phase == "started":
                    message["event"] = phase
                yield message
                last = phase
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                yield dict(event="result", outcome="running", id=run, phase=phase)
                return
            TICK.wait(min(remaining, .015 if time.time() - job["created"] < 2 else .25))

    def handle(self, request):
        if not hmac.compare_digest(request.pop("token", ""), self.secret):
            raise ValueError("invalid build token")
        if request.get("version") not in (1, VERSION):
            raise ValueError("protocol version mismatch, run build_host.py setup HOST")
        operation = request["operation"]
        if operation == "status":
            yield dict(event="result", commit=git(SCRIPTS, "rev-parse", "HEAD"),
                       sessions=sorted({p.stem.removesuffix(".full") for p in self.work.glob("*.owned")}),
                       pools={p: host_slots.describe(host_slots.holders(self.pool(p)))
                              for p in ("try", "full")},
                       active={j["id"]: j["phase"] for _, j in self.tickets() if "outcome" not in j})
            return
        if operation in ("open", "close", "submit", "pin", "probe"):
            checked(request["name"], r"[a-z0-9][a-z0-9-]*")
        if operation == "probe":
            try:
                yield self.probe(request)
            except BlockingIOError:
                raise ValueError("try checkout busy, wait for the current job before probing") from None
            return
        if operation in ("open", "close"):
            with lock(self.runs / (request["name"] + ".sessions"), remove=True):
                self.session(request)
            yield dict(event="result", session=request["name"], operation=operation)
            return
        run = checked(request["id"], r"[a-zA-Z0-9-]+")
        if operation == "pin":
            name = request["name"]
            ref = f"refs/build/{name}"
            snapshot = None
            with lock(self.runs / (name + ".sessions"), remove=True):
                found = git(self.repo, "for-each-ref", "--format=%(objectname) %(tree) %(parent)", ref)
                expected = [request["tree"], *dict.fromkeys((request["head"], request["main"]))]
                if found and found.split()[1:] == expected:
                    snapshot = found.split()[0]
                    git(self.repo, "update-ref", f"refs/build-runs/{name}/{run}", snapshot)
            yield dict(event="result", snapshot=snapshot)
            return
        if operation == "submit":
            if (not isinstance(request["cmd"], list) or not request["cmd"]
                    or not all(isinstance(arg, str) for arg in request["cmd"])
                    or type(request["limit"]) is not int or request["limit"] <= 0):
                raise ValueError("a command and positive limit are required")
            with lock(self.runs / (request["name"] + ".sessions"), remove=True):
                path = self.submit(request)
        elif operation in ("attach", "cancel"):
            path = next(self.runs.glob(f"*/{run}.ticket"), None)
            if path is None:
                raise ValueError(f"unknown or expired run {run}")
            if operation == "cancel":
                path.with_suffix(".cancel").touch()
            if self.relay and "outcome" not in read(path):
                self.start(path)
        else:
            raise ValueError(f"unknown operation {operation}")
        yield from self.wait(path, request)

    def respond(self, line, output):
        def send(message):
            output.write(json.dumps(message).encode() + b"\n")
            output.flush()
        try:
            for reply in self.handle(json.loads(line)):
                send(reply)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as error:
            send(dict(event="error", outcome="no-result", reason=str(error)[:2000]))


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        worker = self.server.worker
        if self.client_address and self.client_address[0] != worker.settings["peer"]:
            return
        self.request.settimeout(60)
        worker.respond(self.rfile.readline(1024 * 1024), self.wfile)


def relay(worker):
    """SSH normally forwards to the service. Without it, start an
    independent supervisor so losing this SSH session loses no run."""
    line = sys.stdin.buffer.readline(1024 * 1024)
    with socket.socket(socket.AF_UNIX) as connection:
        try:
            connection.connect(str(worker.socket))
        except (FileNotFoundError, ConnectionRefusedError):
            worker.respond(line, sys.stdout.buffer)
            return
        connection.sendall(line)
        with connection.makefile("rb") as replies:
            for reply in replies:
                sys.stdout.buffer.write(reply)
                sys.stdout.buffer.flush()


class Server(socketserver.ThreadingTCPServer):
    # A user-unit restart must be able to bind immediately after a reply.
    allow_reuse_address = True


def serve(worker):
    address = ipaddress.IPv4Address(worker.settings["address"])
    peer = ipaddress.IPv4Address(worker.settings["peer"])
    network = ipaddress.IPv4Network("100.64.0.0/10")
    if not ((address in network and peer in network) or
            (address.is_loopback and peer.is_loopback)):
        raise ValueError("bind and peer must be tailnet addresses or both loopback")

    def maintain():
        while True:
            try:
                worker.sweep()
            except OSError as error:
                print(f"build worker retention: {error}", file=sys.stderr)
            TICK.wait(86400)

    for path, job in worker.tickets():
        if "outcome" not in job:
            worker.start(path)
    threading.Thread(target=maintain, daemon=True).start()
    worker.socket.unlink(missing_ok=True)
    with socketserver.ThreadingUnixStreamServer(str(worker.socket), Handler) as local:
        local.worker = worker
        threading.Thread(target=local.serve_forever, daemon=True).start()
        while True:
            try:
                server = Server((str(address), worker.settings["port"]), Handler)
                break
            except OSError as error:
                if error.errno != errno.EADDRNOTAVAIL:
                    raise
                TICK.wait(2)
        with server:
            server.worker = worker
            server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path.home() / "landin-worker/process.local.toml")
    parser.add_argument("--relay", action="store_true")
    parser.add_argument("--process", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    worker = Worker(args.config.resolve(), args.relay)
    if args.process:
        worker.process(args.process)
    elif args.relay:
        relay(worker)
    else:
        with lock(worker.config.parent / "service.lock", False):
            serve(worker)


if __name__ == "__main__":
    main()
