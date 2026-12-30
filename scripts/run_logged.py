#!/usr/bin/env python3
"""Run a command with a retained log, exit status and resource summary.

    python3 scripts/run_logged.py --output NEW_DIRECTORY -- COMMAND [ARG ...]
    python3 scripts/run_logged.py --output NEW_DIRECTORY --detach --limit SECONDS -- COMMAND [ARG ...]
    python3 scripts/run_logged.py --output NEW_DIRECTORY [--grace SECONDS] -- COMMAND [ARG ...]
    python3 scripts/run_logged.py --output NEW_DIRECTORY --light ... -- COMMAND [ARG ...]
    python3 scripts/run_logged.py --wait DIRECTORY [--timeout SECONDS]
    python3 scripts/run_logged.py --stop DIRECTORY

A long command is started with `--detach`, and its `--wait` put in the
agent's background-command facility for a completion notification: an
attached run ends with the agent session that started it.  Without it, this
wrapper stays attached to the command and forwards the signals that end
it: an interruption, a termination, a hangup and a quit all reach the
command, which runs in a session of its own and would otherwise outlive a
wrapper whose terminal or harness went away, holding its build lock with no
result ever written.

The signal goes to the command's whole process group, and ending the run
ends the group: whatever is still in it SECONDS after the signal (`--grace`,
10 by default), the command or a program it started, such as an emulator
running a hung test, is killed, and the result is written only once the
group is empty.  The same holds when the command exits by itself and
leaves programs in its group: they are ended as an interruption's would be,
and `result.json` says `stragglers`, so nothing of the run outlives its
result or its limit.  `result.json`'s `group_killed` says whether a kill
was needed.  A program that left the group, by starting a session of its
own, is not reached.
It does not select tests, enter an environment, or supply acceptance evidence.

`--wait` is the blocking wait for an agent that receives no notification, a
subagent among them: it returns the run's own summary and exit status once
`result.json` exists, or after SECONDS (270 by default) exits 124 saying
the run is still going, so the same call can simply be made again.  The
default stays under five minutes because a subagent's prompt cache lives
that long: a call that returns inside it is answered from the cache, and one
that outlasts it has the model read the whole conversation again at full
price.  A run whose wrapper died before writing a
result exits 125, rather than being waited for until the timeout.  It
replaces sleep loops over the log and `pgrep -f`, whose pattern matches the
polling shell's own command line, so that a wait on a process ending never
ends.

`--detach` is for a run that must outlive the agent session that started
it.  A session that is reopened, by a restart, a resume or a change of
account, ends its background commands, and with them a suite or a gate watch
an hour in.  A detached run is started in a session of its own and returned
from at once; nothing the harness ends reaches it, and `--wait` attaches to
it from the old session or a new one.  Because nothing ends it by accident,
it must be told when to give up: `--limit SECONDS` is required, the wrapper
ends the command when it passes, as an interruption would, and
`result.json` says `limit_reached`.  The limit counts from when the command
starts, so the time a run waits for a heavy-job slot (below) does not spend
it; `result.json` keeps that wait as `slot_wait_seconds`.  `--stop DIRECTORY` ends a run early,
the same way, its whole process group included, and returns once its
result is written.

124 and 125 are therefore `--wait`'s own, and a finished run never answers
with either.  They are also what `timeout` exits with when it stops its
command or cannot run it, so a finished run whose command exited 124 or 125
makes `--wait` exit 1 and say which status it stood in for; `result.json`
keeps the command's own.  The first line `--wait` prints is `state=finished`,
`state=running` or `state=lost`, for a caller that reads rather than
branches on the status.

A run is a heavy job: before its command starts it takes one of the
host's heavy-job slots, which every worktree of the host shares, and
while every slot is taken its log says which jobs hold them
(`host_slots.py`).  The command runs in that slot, so the build or suite
it starts takes none of its own.  `--light` takes none, for a command
that only waits, such as a gate watch, or whose work runs on another
machine.  A command that cannot be started,
a program that is not there or a script whose `#!` interpreter is not,
is refused before the run waits for a slot, with what is missing.

Where the user's systemd runs, a detached run starts in a transient scope
unit of its own, `landin-run-...`, with a memory cap: it then outlives a
restart of the service whose agent launched it, which ends every process
of that service's cgroup, and a run that passes its cap has a process of
its own killed and fails, while the runs beside it go on.  The cap is
`$LANDIN_RUN_MEMORY_MAX`, else the host's setting, the file
`run-memory-max` beside the slots (a number of bytes with K, M, G or T),
else the host's memory divided by one more than its slots, so that
the agents beside the runs keep a share.  `result.json` names the
unit, the cap, the memory's peak and the kernel's kills under the cap
(`oom_kills`).  Without systemd, or with `LANDIN_RUN_SCOPE=no`, a
detached run starts as before, in a session of its own. With
`--require-scope` the wrapper refuses to start the command unless it
finds itself in the named scope with a finite memory cap.

Every detached run is also listed in an index of the user's, a small file
under `$LANDIN_RUNS_DIR`, else `$XDG_STATE_HOME/landin/runs`, naming its
directory, the directory it started in and the Claude Code session that
started it (`CLAUDE_CODE_SESSION_ID`), so a reopened session can be told
which of its runs went on without it (`scripts/session_hook.py`).  A
record whose run directory is gone is removed as the next one is written.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import signal
import subprocess
import sys
import time


def timestamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


#  Under the five minutes a subagent's prompt cache lives, with room for the
#  call's own round trip.
DEFAULT_WAIT = 270
STILL_RUNNING = 124
NO_RESULT = 125
#  What --wait exits with for a finished run whose own status is one of the
#  two above.
FINISHED_AS_WAIT_STATUS = 1
#  Set for the detached copy of the wrapper: the descriptor it tells its
#  launcher on that the run began.
DETACHED = "LANDIN_RUN_LOGGED_DETACHED"
#  Seconds an ended run's process group has between the signal that ends it
#  and SIGKILL.
DEFAULT_GRACE = 10
#  What the detached wrapper tells its launcher once its run has begun.
STARTED = "started\n"
SCOPE = "LANDIN_RUN_SCOPE"
MEMORY_MAX = "LANDIN_RUN_MEMORY_MAX"
RUNS_DIRECTORY = "LANDIN_RUNS_DIR"
#  What Claude Code sets in every command of a session.
SESSION = "CLAUDE_CODE_SESSION_ID"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host_slots  # noqa: E402


def memory_max():
    """The detached run's memory cap, as systemd takes it."""
    given = os.environ.get(MEMORY_MAX, "").strip()
    if not given:
        try:
            given = (host_slots.directory() / "run-memory-max").read_text().strip()
        except OSError:
            given = ""
    if given:
        if not re.fullmatch(r"\d+[KMGT]?", given):
            raise ValueError("the run memory cap %r is not a number of bytes"
                             " with K, M, G or T" % given)
        return given
    total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    try:
        #  With the limit off, as many shares as the default would make.
        slots = host_slots.count() or host_slots.DEFAULT_SLOTS
    except ValueError:
        slots = host_slots.DEFAULT_SLOTS
    #  One share more than the slots: the agents that started the runs
    #  need memory of their own.
    return "%dM" % (total // (slots + 1) // (1024 * 1024))


def scope_stem(output):
    """The stable part of the scope name, even if the launcher was lost."""
    return "landin-run-" + re.sub(r"[^A-Za-z0-9_.-]", "_", output.name)[:64]


def scope_prefix(output, env=None, *, probe=True):
    """The systemd-run command a detached run starts under, or None where
    the user's systemd cannot start a scope."""
    worker_env = env
    env = os.environ if env is None else env
    if env.get(SCOPE, "").lower() in ("no", "0", "off") \
            or not sys.platform.startswith("linux"):
        return None
    runner = shutil.which("systemd-run", path=env.get("PATH"))
    if not runner:
        return None
    if probe:
        try:
            check = subprocess.run([runner, "--user", "--scope", "--quiet", "--", "true"],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if check.returncode != 0:
            return None
    cap = memory_max() if worker_env is None else worker_env[MEMORY_MAX]
    unit = "%s-%d" % (scope_stem(output), os.getpid())
    return [runner, "--user", "--scope", "--quiet", "--collect",
            "--unit=" + unit, "--description=run_logged.py %s" % output,
            "-p", "MemoryMax=" + cap, "-p", "MemorySwapMax=0",
            "-p", "OOMPolicy=continue", "--"]


def own_cgroup():
    """This process's cgroup v2 directory, or None."""
    try:
        with open("/proc/self/cgroup") as stream:
            for line in stream:
                if line.startswith("0::"):
                    return Path("/sys/fs/cgroup") / line[3:].strip().lstrip("/")
    except OSError:
        pass
    return None


def scope_figures(cgroup):
    """The scope's memory cap, peak and kills under the cap."""
    figures = {}
    if cgroup is None:
        return figures
    for name, key in (("memory.max", "memory_max"), ("memory.peak", "memory_peak_bytes")):
        try:
            text = (cgroup / name).read_text().strip()
        except OSError:
            continue
        figures[key] = int(text) if text.isdigit() else text
    try:
        for line in (cgroup / "memory.events").read_text().splitlines():
            name, _, value = line.partition(" ")
            if name == "oom_kill":
                figures["oom_kills"] = int(value)
    except OSError:
        pass
    return figures


def group_alive(group):
    """Whether any process is still in process group GROUP."""
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def process_start(pid):
    """When process PID started, as the kernel counts it, or None when no
    such process can be read: a later process the pid is given to has
    another, so a recorded pid is never taken for a stranger (V6-08)."""
    proc = Path("/proc")
    if (proc / "self/stat").exists():
        try:
            stat = (proc / str(pid) / "stat").read_text()
        except OSError:
            return None
        #  Field 22, counted past the command's name, which may hold spaces.
        return stat.rsplit(")", 1)[1].split()[19]
    shown = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)],
                           capture_output=True, text=True)
    return shown.stdout.strip() or None


def wrapper_alive(running):
    """Whether the wrapper RUNNING, a running.json's record, is still the
    process its pid names: alive, and started when it was recorded."""
    pid = running["pid"]
    if not alive(pid):
        return False
    recorded = running.get("pid_start")
    return recorded is None or process_start(pid) == recorded


def last_line(log):
    """The log's last nonempty line, for a run still going."""
    try:
        with log.open("rb") as stream:
            stream.seek(0, os.SEEK_END)
            stream.seek(max(0, stream.tell() - 4096))
            lines = stream.read().decode(errors="replace").splitlines()
    except OSError:
        return ""
    return next((line for line in reversed(lines) if line.strip()), "")


def summarise(result, log, result_path):
    exit_status = result["exit_status"]
    print("exit=%d elapsed=%.2fs user=%.2fs system=%.2fs peak-child-rss=%.1fMiB"
          % (exit_status, result["elapsed_seconds"], result["user_cpu_seconds"],
             result["system_cpu_seconds"],
             result["peak_child_rss_bytes"] / (1024 * 1024)))
    print("result: %s" % result_path)
    if exit_status:
        # Bound failure output without losing the complete diagnostic log.
        with log.open("rb") as stream:
            stream.seek(0, os.SEEK_END)
            stream.seek(max(0, stream.tell() - 16384))
            tail = stream.read().decode(errors="replace").splitlines()[-20:]
        print("last log lines (up to 16 KiB; complete output in command.log):")
        for line in tail:
            print(line)
    return exit_status


def wait(output, timeout, parser):
    """Block until the run in `output` ends, or `timeout` seconds pass."""
    output = output.absolute()
    result_path = output / "result.json"
    running = output / "running.json"
    deadline = time.monotonic() + timeout
    # A run launched in the background a moment ago may not have made its
    # directory yet; a mistyped one is refused once this grace has passed.
    appear_by = time.monotonic() + min(timeout, 30)
    while True:
        if result_path.exists():
            result = json.loads(result_path.read_text())
            print("state=finished")
            print("log: %s" % result["log"])
            status = summarise(result, Path(result["log"]), result_path)
            if status in (STILL_RUNNING, NO_RESULT):
                print("the command itself exited %d, which from --wait would mean"
                      " %s; this wait exits %d instead"
                      % (status, "still running" if status == STILL_RUNNING
                         else "no result", FINISHED_AS_WAIT_STATUS))
                return FINISHED_AS_WAIT_STATUS
            return status
        try:
            record = json.loads(running.read_text())
            pid = record["pid"]
        except (FileNotFoundError, ValueError, KeyError):
            # No run yet, or one a wrapper older than the atomic write is
            # still writing: looked at again below until it appears.
            pid = None
        if pid is not None:
            if not wrapper_alive(record):
                # The wrapper writes its result before it exits, so look once
                # more before calling the run lost.
                if result_path.exists():
                    continue
                print("state=lost")
                print("run in %s ended without a result: its wrapper, pid %d,"
                      " is gone (killed?); see %s"
                      % (output, pid, output / "command.log"))
                return NO_RESULT
        elif time.monotonic() > appear_by:
            parser.error("%s holds no run_logged.py run" % output)
        if time.monotonic() >= deadline:
            line = last_line(output / "command.log")
            print("state=running")
            print("still running after %ds: %s" % (timeout, output))
            if line:
                print("last log line: %s" % line)
            print("wait again with the same command")
            return STILL_RUNNING
        time.sleep(1)


def runs_directory():
    """The index of detached runs."""
    given = os.environ.get(RUNS_DIRECTORY)
    if given:
        return Path(given)
    state = os.environ.get("XDG_STATE_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "state")
    return Path(state) / "landin" / "runs"


def index_records(where=None):
    """Every record of the index, the path of its file added as `record`."""
    where = runs_directory() if where is None else where
    found = []
    for path in sorted(where.glob("*.json")) if where.is_dir() else []:
        try:
            record = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and isinstance(record.get("output"), str):
            found.append(dict(record, record=str(path)))
    return found


def prune_index(where=None):
    """Forget detached runs whose output has been removed."""
    for record in index_records(where):
        if not Path(record["output"]).exists():
            Path(record["record"]).unlink(missing_ok=True)


def index_detached(output, command, *, prune=True):
    """List a detached run in the index, and drop the records of runs whose
    directory is gone.  An index that cannot be written costs the run
    nothing but its listing, which is said."""
    where = runs_directory()
    try:
        where.mkdir(mode=0o700, parents=True, exist_ok=True)
        if prune:
            prune_index(where)
        name = "%s-%d.json" % (re.sub(r"[^A-Za-z0-9_.-]", "_", output.name)[:64],
                               time.time_ns())
        temporary = where / (name + ".tmp")
        temporary.write_text(json.dumps(
            {"output": str(output), "cwd": os.getcwd(), "command": command,
             "session": os.environ.get(SESSION, ""), "started_at": timestamp()})
            + "\n")
        temporary.replace(where / name)
    except OSError as error:
        print("run_logged.py: the run is not listed in %s (%s); a reopened"
              " session will not name it" % (where, error), file=sys.stderr)


class CannotStart(Exception):
    """A command launch_problem refused, recorded without waiting."""


def launch_problem(command):
    """(the exit status, why) COMMAND cannot be started from this directory,
    127 for a program not found and 126 for one that cannot run, or None.

    Asked before the run waits for a slot: a script whose interpreter is
    missing, `#!/bin/bash` on NixOS, otherwise waited for a slot, took it,
    and then said only that the script, which exists, was not found.
    """
    program = command[0]
    if os.sep in program:
        path = program
        if not os.path.exists(path):
            return 127, "%s does not exist" % program
    else:
        path = shutil.which(program)
        if path is None:
            return 127, "%s is not a program on PATH" % program
    if os.path.isdir(path):
        return 126, "%s is a directory, not a program" % program
    if not os.access(path, os.X_OK):
        return 126, ("%s is not executable: `chmod +x` it, or name its"
                     " interpreter before it" % program)
    try:
        with open(path, "rb") as stream:
            first = stream.readline(512)
    except OSError as error:
        return 126, "%s cannot be read: %s" % (program, error)
    if first.startswith(b"#!"):
        interpreter = first[2:].strip().split(b" ", 1)[0]
        named = os.fsdecode(interpreter)
        if named and not os.path.exists(named):
            return 127, ("%s names the interpreter %s, which does not exist"
                         " on this host: run it as `%s %s`, or start it with"
                         " `#!/usr/bin/env %s`" % (
                             program, named, os.path.basename(named), program,
                             os.path.basename(named)))
    return None


def detach(argv, output, command, require_scope):
    """Start this wrapper again in a session of its own, in a scope unit of
    its own where systemd allows, and return at once."""
    scope = scope_prefix(output)
    if require_scope and not scope:
        sys.stderr.write("run_logged.py: no systemd scope available, command not started\n")
        return 2
    read, write = os.pipe()
    if os.fork():
        os.close(write)
        with os.fdopen(read) as said:
            problem = said.read()
        os.wait()
        if problem != STARTED:
            sys.stderr.write(problem or "run_logged.py: the detached run ended"
                             " before its command started%s\n"
                             % (": systemd-run refused its scope" if scope else ""))
            return 2
        index_detached(output, command)
        print("detached: %s" % output)
        if scope:
            print("scope: %s, memory cap %s" % (scope[5][len("--unit="):],
                                                scope[8][len("MemoryMax="):]))
        print("wait:  python3 scripts/run_logged.py --wait %s" % output)
        print("stop:  python3 scripts/run_logged.py --stop %s" % output)
        return 0
    os.close(read)
    os.setsid()
    if os.fork():
        os._exit(0)
    #  The grandchild: no terminal, no parent in the harness, its own session.
    null = os.open(os.devnull, os.O_RDWR)
    for descriptor in (0, 1, 2):
        os.dup2(null, descriptor)
    os.environ[DETACHED] = str(write)
    os.set_inheritable(write, True)
    wrapper = [sys.executable, os.path.abspath(__file__), *argv]
    if scope:
        if require_scope:
            os.environ["LANDIN_EXPECTED_SCOPE"] = scope[5].removeprefix("--unit=") + ".scope"
        os.execv(scope[0], scope + wrapper)
    os.execv(sys.executable, wrapper)


def started_detached(problem=""):
    """Tell the launcher the run began, or why it could not."""
    write = os.environ.pop(DETACHED, None)
    if write == "worker":
        sys.stderr.write(problem)
    elif write is not None:
        with os.fdopen(int(write), "w") as launcher:
            launcher.write(problem or STARTED)


def stop(output, parser):
    """End the run in `output` as an interruption would, and wait for it."""
    output = output.absolute()
    if (output / "result.json").exists():
        print("already finished: %s" % output)
        return 0
    try:
        running = json.loads((output / "running.json").read_text())
        pid = running["pid"]
    except (OSError, ValueError, KeyError):
        parser.error("%s holds no run_logged.py run" % output)
    if not wrapper_alive(running):
        #  Its pid may name another process by now: nothing is signalled.
        return wait(output, 0, parser)
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    #  The wrapper writes the result once the group is empty, which a
    #  straggler can put off for the run's whole grace.
    status = wait(output, 60 + running.get("grace", DEFAULT_GRACE), parser)
    return 0 if status == 128 + signal.SIGTERM else status


def tested_tree():
    """The git tree of the working directory's checkout as it stands, or
    None outside one (local_selection.working_tree)."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import local_selection
        return local_selection.working_tree(Path.cwd())
    except Exception:  # noqa: BLE001 - the run matters, not its record
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--output", type=Path,
                       help="new directory for command.log and result.json")
    which.add_argument("--wait", type=Path, metavar="DIRECTORY",
                       help="block until the run writing DIRECTORY ends")
    which.add_argument("--stop", type=Path, metavar="DIRECTORY",
                       help="end the run writing DIRECTORY and wait for its result")
    parser.add_argument("--detach", action="store_true",
                        help="with --output: run in a session of its own that outlives"
                             " the caller, and return at once; needs --limit")
    parser.add_argument("--require-scope", action="store_true",
                        help="with --detach: refuse to run outside the requested capped scope")
    parser.add_argument("--limit", type=float, metavar="SECONDS",
                        help="end the command SECONDS after it starts, a wait for a"
                             " heavy-job slot not counted; required with --detach")
    parser.add_argument("--light", action="store_true",
                        help="with --output: take no heavy-job slot, for a command"
                             " that only waits, such as a gate watch, or whose work"
                             " runs on another machine")
    parser.add_argument("--grace", type=float, default=DEFAULT_GRACE, metavar="SECONDS",
                        help="with --output: seconds the command's process group has to"
                             " exit after the signal that ends the run, before it is"
                             " killed (default %d)" % DEFAULT_GRACE)
    parser.add_argument("--timeout", type=float, default=DEFAULT_WAIT,
                        help="seconds --wait blocks before exiting 124 (default %d,"
                             " under a subagent's five-minute prompt cache)" % DEFAULT_WAIT)
    parser.add_argument("--lane", action="append", default=[], metavar="NAME",
                        help="with --output: a lane of .github/gate-lanes.json the run"
                             " stands for whole, such as darwin-host for a Mac's run,"
                             " which `dev-test.sh --base=REV --uncovered` counts once it"
                             " passed; repeat for more")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if args.require_scope and not args.detach:
        parser.error("--require-scope needs --detach")
    if (args.wait is not None or args.stop is not None) and (
            args.command or args.detach or args.limit is not None or args.light):
        parser.error("--wait and --stop take a directory and no command, --detach,"
                     " --limit or --light")
    if args.wait is not None:
        return wait(args.wait, args.timeout, parser)
    if args.stop is not None:
        return stop(args.stop, parser)
    if args.detach and args.limit is None:
        parser.error("--detach needs --limit SECONDS: nothing else ends a detached run"
                     " that hangs")
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit needs a positive number of seconds")
    if args.grace <= 0:
        parser.error("--grace needs a positive number of seconds")
    command = args.command
    if command[:1] == ["--"]:
        command = command[1:]
    if not command:
        parser.error("name the command after --")
    output = args.output.absolute()
    #  Asked before any slot is waited for: a detached run is not started,
    #  and a run in the foreground records the problem as its launch error.
    problem = launch_problem(command)
    if problem is not None and args.detach and DETACHED not in os.environ:
        parser.error("cannot start the command, so it was not run and waited"
                     " for no slot: %s" % problem[1])
    if args.detach and DETACHED not in os.environ:
        if output.exists():
            parser.error("cannot create a new output directory %s: it exists" % output)
        return detach(sys.argv[1:] if argv is None else list(argv), output, command,
                      args.require_scope)
    cgroup = own_cgroup() if args.detach else None
    if args.require_scope:
        expected = os.environ.pop("LANDIN_EXPECTED_SCOPE", None)
        cap = scope_figures(cgroup).get("memory_max")
        if cgroup is None or cgroup.name != expected or not isinstance(cap, int) or cap <= 0:
            started_detached("run_logged.py: no systemd scope with a memory cap, command not started\n")
            return 2
    try:
        output.mkdir(mode=0o700, parents=True, exist_ok=False)
    except OSError as error:
        problem = "cannot create a new output directory %s: %s" % (output, error)
        if DETACHED in os.environ:
            started_detached("run_logged.py: %s\n" % problem)
            return 2
        parser.error(problem)

    log = output / "command.log"
    result_path = output / "result.json"
    result = {"schema": 1, "command": command, "cwd": os.getcwd(),
              "machine": platform.machine(), "system": platform.system(),
              "started_at": timestamp(), "log": str(log)}
    #  The tree the run started on, uncommitted files included, and the
    #  lanes it says it stands for: `dev-test.sh --base=REV --uncovered`
    #  counts a passed run for the lanes whose inputs that tree shares.
    # The worker just verified the complete tree under its checkout lock.
    # Only its direct, capped wrapper receives this value. Never pass it on.
    worker = args.require_scope and os.environ.get(DETACHED) == "worker"
    tree = os.environ.pop("LANDIN_PREPARED_TREE") if worker else tested_tree()
    if tree:
        result["tree"] = tree
    if args.lane:
        result["lanes"] = list(dict.fromkeys(args.lane))
    if cgroup is not None and cgroup.name.startswith("landin-run-"):
        result["scope"] = cgroup.name
    else:
        cgroup = None
    started = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    interrupted = None
    child = None
    limit_reached = False
    group_killed = False
    #  When the signal that ends the run was forwarded, for its grace.
    ending_since = None

    def kill_group():
        nonlocal group_killed
        try:
            os.killpg(child.pid, signal.SIGKILL)
            group_killed = True
        except ProcessLookupError:
            pass

    def forward(number, _frame):
        nonlocal interrupted, ending_since
        interrupted = number
        if child is not None:
            try:
                os.killpg(child.pid, number)
            except ProcessLookupError:
                pass
            if ending_since is None:
                ending_since = time.monotonic()
                #  A command that ignores the signal is killed when its
                #  grace passes; the alarm is free, a limit having passed or
                #  no longer mattering.
                signal.setitimer(signal.ITIMER_REAL, args.grace)

    def on_alarm(_number, _frame):
        nonlocal limit_reached
        if ending_since is not None:
            kill_group()
            return
        limit_reached = True
        forward(signal.SIGTERM, None)

    previous = {number: signal.signal(number, forward)
                for number in (signal.SIGINT, signal.SIGTERM,
                               signal.SIGHUP, signal.SIGQUIT)}
    previous[signal.SIGALRM] = signal.signal(signal.SIGALRM, on_alarm)
    # Written whole, as the result is: a waiter reading a file that is
    # still being written would see no run, or half of one.
    starting = output / "running.json.tmp"
    starting.write_text(json.dumps(
        {"pid": os.getpid(), "pid_start": process_start(os.getpid()),
         "started_at": result["started_at"], "grace": args.grace,
         "command": command, "log": str(log),
         **({"scope": result["scope"]} if "scope" in result else {})}) + "\n")
    starting.replace(output / "running.json")
    if worker:
        del os.environ[DETACHED]
        # The service prunes alongside ticket expiry. Scanning every
        # retained run here delays even a one-command job.
        index_detached(output, command, prune=False)
    else:
        started_detached()
    print("log: %s" % log, flush=True)
    try:
        with log.open("wb") as stream:
            def say(text):
                stream.write((text + "\n").encode())
                stream.flush()
                if DETACHED not in os.environ and not args.detach:
                    print(text, file=sys.stderr, flush=True)
            try:
                if problem is not None:
                    raise CannotStart(problem[1])
                if not args.light:
                    result["heavy_job_slot"] = host_slots.hold(
                        " ".join(command), say=say,
                        give_up=lambda: interrupted is not None)
                    if interrupted is not None:
                        raise InterruptedError
                    result["slot_wait_seconds"] = round(
                        time.monotonic() - started, 3)
                #  The limit is the command's: a wait for a slot does not
                #  spend it, so a run queued behind long jobs still gets
                #  the time it was given.
                if args.limit is not None:
                    signal.setitimer(signal.ITIMER_REAL, args.limit)

                child = subprocess.Popen(command, stdout=stream,
                                         stderr=subprocess.STDOUT,
                                         start_new_session=True)
                # An interruption can arrive before Popen assigns child.
                if interrupted is not None:
                    forward(interrupted, None)
                returncode = child.wait()
                #  An ended run ends its group: a program the command started
                #  can outlive it, holding what it inherited, a build lock
                #  among them.  The leader is reaped, so the group id is not
                #  reused while a member remains.  A command that exited by
                #  itself and left some is ended the same way, its limit
                #  still running until then (V6-10).
                if ending_since is None and group_alive(child.pid):
                    result["stragglers"] = True
                    say("run_logged.py: the command exited %d and left"
                        " processes in its group; they are ended as an"
                        " interruption's would be" % returncode)
                    try:
                        os.killpg(child.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    ending_since = time.monotonic()
                if ending_since is not None:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                    deadline = ending_since + args.grace
                    while group_alive(child.pid) and time.monotonic() < deadline:
                        time.sleep(0.05)
                    if group_alive(child.pid):
                        kill_group()
                        killed_by = time.monotonic() + 5
                        while group_alive(child.pid) and time.monotonic() < killed_by:
                            time.sleep(0.05)
            except InterruptedError:
                returncode = -interrupted
            except (CannotStart, OSError) as error:
                returncode = (problem[0] if problem is not None else
                              127 if isinstance(error, FileNotFoundError)
                              else 126)
                result["launch_error"] = str(error)
                stream.write(("cannot launch command: %s\n" % error).encode())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        for number, handler in previous.items():
            signal.signal(number, handler)

    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    exit_status = (128 + interrupted if interrupted is not None else
                   128 - returncode if returncode < 0 else returncode)
    result.update(
        finished_at=timestamp(), elapsed_seconds=time.monotonic() - started,
        returncode=returncode, exit_status=exit_status,
        interrupted_by=interrupted, limit_reached=limit_reached,
        group_killed=group_killed,
        detached=args.detach,
        **scope_figures(cgroup),
        user_cpu_seconds=after.ru_utime - before.ru_utime,
        system_cpu_seconds=after.ru_stime - before.ru_stime,
        # Darwin reports bytes; Linux reports KiB. This is a process peak,
        # not the simultaneous memory footprint of the entire process tree.
        peak_child_rss_bytes=after.ru_maxrss * (1 if sys.platform == "darwin"
                                               else 1024))
    if result.get("oom_kills"):
        with log.open("ab") as stream:
            stream.write(("run_logged.py: the kernel killed %d process(es) of"
                          " this run at its memory cap of %s bytes\n"
                          % (result["oom_kills"], result.get("memory_max"))).encode())
    temporary = output / "result.json.tmp"
    temporary.write_text(json.dumps(result, indent=2) + "\n")
    temporary.replace(result_path)
    return summarise(result, log, result_path)


if __name__ == "__main__":
    sys.exit(main())
