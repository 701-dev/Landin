#!/usr/bin/env python3
"""A host-wide limit on heavy jobs: a few slots every checkout shares.

A host that many agents share ran out of memory on 2026-11-27 when each of
them built the compiler and ran complete suites at once, and the kernel's
kill took the agents' service with every run under it.  So a heavy job
takes one of a small number of slots first: a compiler build or test run
(`build.sh`, `test.sh` and the other scripts that take a build lock in
`mode` scope, the developer wrappers among them), a `run_logged.py` run,
and the determinism manifests and measurements (`emit_manifest.py emit`
and `modes`, `measure.py size`, `instructions` and `time`).

The slots are files in one directory outside every worktree, so every
worktree and clone of the host counts against the same number:
`$LANDIN_HEAVY_JOBS_DIR`, or `$XDG_STATE_HOME/landin/heavy-jobs`, which is
`~/.local/state/landin/heavy-jobs` by default.  A slot is a `flock` on
`slot-N`; the kernel gives it up when its last holder exits, so a killed
job frees its slot.  The number of slots is the host's setting: the
number in the directory's file `slots`, written once by whoever runs the
host (`host_slots.py --set N`), and 2 without it.  `$LANDIN_HEAVY_JOBS`
overrides it for one command, and 0 there takes no slot, for a host or a
test that runs one job at a time anyway.

A job that finds every slot taken waits, says so once on standard error
with every holder's process, working directory and command, says so
again when the holders change, and starts when a slot is freed, saying
which slot it took and how many seconds it waited.  The
waiters take freed slots in the order they began to wait: each holds a
`flock` on a ticket `waiter-TIME-PID` in the directory while it waits,
and takes a slot only when no ticket older than its own is held, so a
short job that has waited is not passed by jobs that came after it.  A
ticket whose waiter died holds no lock and is removed by the next waiter
that finds it.  A job
started by a job that holds a slot -- the test program's build inside
`dev-test.sh`, a suite inside `run_logged.py` -- runs in its caller's slot:
the holder's pid is in `$LANDIN_HEAVY_SLOT`, which its children inherit.
A program the holder started keeps the slot's descriptor, so the slot
stays taken after the holder exits while that program runs: the listing
says so, and a job that program starts runs in the slot still.

    python3 scripts/host_slots.py                   who holds the slots
    python3 scripts/host_slots.py --set N           the host's number
    python3 scripts/host_slots.py -- COMMAND ...    run COMMAND in a slot
"""
import atexit
import fcntl
import os
from pathlib import Path
import sys
import time


DEFAULT_SLOTS = 2
#  The pid of the process holding the slot this process tree runs in.
HELD = "LANDIN_HEAVY_SLOT"
COUNT = "LANDIN_HEAVY_JOBS"
DIRECTORY = "LANDIN_HEAVY_JOBS_DIR"
#  Seconds between looks while every slot is taken.
POLL = 1.0

_held = []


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


def directory():
    given = os.environ.get(DIRECTORY)
    if given:
        return Path(given)
    state = os.environ.get("XDG_STATE_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "state")
    return Path(state) / "landin" / "heavy-jobs"


def count(where=None):
    """The number of slots: $LANDIN_HEAVY_JOBS, the host's file, or 2."""
    given = os.environ.get(COUNT, "").strip()
    if given:
        if not given.isdigit():
            raise ValueError("%s=%s is not a number of slots" % (COUNT, given))
        return int(given)
    try:
        text = ((where or directory()) / "slots").read_text().strip()
    except OSError:
        return DEFAULT_SLOTS
    if not text.isdigit() or int(text) < 1:
        raise ValueError("%s holds %r, not a number of slots of at least 1"
                         % ((where or directory()) / "slots", text))
    return int(text)


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _record_path(where, pid):
    return where / ("holder-%d" % pid)


def _locked(where, slot):
    """Whether some process holds SLOT's lock: its recorded holder, or a
    process that inherited the descriptor from it and outlived it."""
    try:
        fd = os.open(where / slot, os.O_RDWR)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(fd)
    return False


ORPHANED = "its recorded holder exited; a process it started holds the slot"


def holders(where=None):
    """(slot, pid, text) for every recorded holder whose slot is held, by
    slot.  A holder that exited while a process it started still holds the
    slot's descriptor, which a program it execs inherits, is listed with
    ORPHANED in its text, not taken as gone (V6-11); a record whose slot
    nobody holds is removed."""
    where = where or directory()
    found = []
    records = _records(where)
    live = {slot for slot, pid, _, alive in records if alive}
    for slot, pid, text, alive in records:
        if not alive and (slot in live or not _locked(where, slot)):
            #  Its slot is free, or another holder's since.
            try:
                _record_path(where, pid).unlink()
            except OSError:
                pass
            continue
        if not alive:
            text = "%s (%s)" % (text, ORPHANED)
        found.append((slot, pid, text))
    return sorted(found)


def _records(where):
    """(slot, pid, text, alive) of every holder record in WHERE."""
    out = []
    try:
        entries = sorted(where.glob("holder-*"))
    except OSError:
        return out
    for entry in entries:
        pid = entry.name.partition("-")[2]
        if not pid.isdigit():
            continue
        try:
            slot, _, text = entry.read_text().partition("\n")
        except OSError:
            continue
        out.append((slot, int(pid), text.strip(), _alive(int(pid))))
    return out


def _inherited(where):
    """Whether this process runs inside a job that holds a slot: the
    holder named in $LANDIN_HEAVY_SLOT, alive, or exited with the slot
    still held by the tree it started, this process among them, which then
    takes no second slot (V6-11)."""
    held = os.environ.get(HELD, "")
    if not held.isdigit():
        return False
    pid = int(held)
    if pid == os.getpid():
        return True
    records = _records(where)
    mine = [(slot, alive) for slot, other, _, alive in records if other == pid]
    if not mine:
        return False
    slot, alive = mine[0]
    return alive or (_locked(where, slot) and not any(
        other_alive for other_slot, _, _, other_alive in records
        if other_slot == slot and other_alive))


def _forget(where):
    try:
        _record_path(where, os.getpid()).unlink()
    except OSError:
        pass


def _ticket(where):
    """A new waiter's ticket, locked: (its path, its descriptor)."""
    name = "waiter-%020d-%d" % (time.time_ns(), os.getpid())
    staged = where / (".%s" % name)
    fd = os.open(staged, os.O_CREAT | os.O_RDWR, 0o600)
    fcntl.flock(fd, fcntl.LOCK_EX)
    #  Named only once locked, so no waiter sees it unheld and removes it.
    os.replace(staged, where / name)
    return where / name, fd


def _drop_ticket(path, fd):
    try:
        path.unlink()
    except OSError:
        pass
    os.close(fd)


def waiting_before(where, mine):
    """The live tickets older than MINE (every live one, without MINE);
    a ticket no waiter holds is removed."""
    out = []
    try:
        tickets = sorted(where.glob("waiter-*"))
    except OSError:
        return out
    for ticket in tickets:
        if mine is not None and ticket.name >= mine.name:
            break
        try:
            fd = os.open(ticket, os.O_RDWR)
        except OSError:
            continue
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            out.append(ticket)
        else:
            try:
                ticket.unlink()
            except OSError:
                pass
        finally:
            os.close(fd)
    return out


def describe(found):
    return "; ".join("%s: pid %d, %s" % (slot, pid, text.replace("\n", ", "))
                     for slot, pid, text in found) or "no holder is recorded"


def hold(command=None, say=None, give_up=None):
    """Take a slot for this process and its children, waiting for one.

    Returns the slot's name, or None when none is needed: the limit is
    off, a caller already holds one, or GIVE_UP said so while it waited.
    The slot is held until the process exits; a program it execs keeps it.
    """
    where = directory()
    if _inherited(where):
        return None
    slots = count(where)
    if slots == 0:
        return None
    say = say or (lambda text: print(text, file=sys.stderr, flush=True))
    try:
        where.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        say("landin: no heavy-job slot taken: %s cannot be made: %s"
            % (where, error))
        return None
    command = command or " ".join(sys.argv)
    try:
        ticket = _ticket(where)
    except OSError as error:
        say("landin: waiting without a place in the order: no ticket in %s:"
            " %s" % (where, error))
        return _take(where, slots, command, say, give_up, None)
    try:
        return _take(where, slots, command, say, give_up, ticket)
    finally:
        _drop_ticket(*ticket)


def _take(where, slots, command, say, give_up, ticket):
    shown = None
    began = time.monotonic()
    while True:
        ahead = waiting_before(where, ticket[0]) if ticket else []
        for number in range(slots if not ahead else 0):
            name = "slot-%d" % number
            fd = os.open(where / name, os.O_CREAT | os.O_RDWR, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                continue
            os.set_inheritable(fd, True)
            _held.append(fd)
            #  A record of this slot left by a holder whose tree has since
            #  let it go names no one now.
            for stale in where.glob("holder-*"):
                try:
                    if stale.read_text().partition("\n")[0] == name:
                        stale.unlink()
                except OSError:
                    pass
            _record_path(where, os.getpid()).write_text(
                "%s\nin %s: %s\n" % (name, os.getcwd(), command))
            os.environ[HELD] = str(os.getpid())
            atexit.register(_forget, where)
            if shown is not None:
                say("landin: took heavy-job %s after waiting %d s"
                    % (name, round(time.monotonic() - began)))
            return name
        found = holders(where)
        if (found, len(ahead)) != shown:
            say("landin: waiting for one of the host's %d heavy-job slots"
                " (%s; the number is %s), held by %s%s"
                % (slots, where, "$%s" % COUNT if os.environ.get(COUNT)
                   else "the file slots there" if (where / "slots").exists()
                   else "the default", describe(found),
                   "; %d waiting before this one, which take freed slots"
                   " first" % len(ahead) if ahead else "")
                + "; a command whose work runs on another machine needs no"
                " slot: run_logged.py --light")
            shown = (found, len(ahead))
        if give_up is not None and give_up():
            return None
        time.sleep(POLL)


def main(arguments):
    if arguments[:1] == ["--set"] and len(arguments) == 2:
        if not arguments[1].isdigit() or int(arguments[1]) < 1:
            raise ValueError("--set needs a number of slots of at least 1")
        where = directory()
        where.mkdir(parents=True, exist_ok=True)
        (where / "slots").write_text(arguments[1] + "\n")
        print("%s: %s slots" % (where, arguments[1]))
        return 0
    if arguments[:1] == ["--"] and len(arguments) > 1:
        hold(" ".join(arguments[1:]))
        os.execvp(arguments[1], arguments[1:])
    if arguments:
        print(__doc__.rsplit("\n\n", 1)[1], file=sys.stderr)
        return 2
    where = directory()
    print("%s: %d slots" % (where, count(where)))
    for slot, pid, text in holders(where):
        print("%s: pid %d, %s" % (slot, pid, text.replace("\n", ", ")))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as error:
        print("landin: heavy-job slots: %s" % error, file=sys.stderr)
        sys.exit(2)
