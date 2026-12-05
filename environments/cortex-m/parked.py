"""A finished corpus guest found by its PC rather than by a breakpoint (D4387).

The corpus harness ends every program in a loop of one instruction that
branches to itself, `backend_done` after a return and `backend_fault_done`
after a trap.  A debugger session stopping the guest there with breakpoints
slowed the program it waited for: QEMU translates every instruction of a
page holding a breakpoint as a block of its own, and the harness's start
shares its page with the program's first routines.  Measured on the lanes'
own QEMU, a loop of two million iterations sharing backend_done's page took
5.2 s at armv6-m, 4.8 s at armv7e-m and 2.5 to 2.7 s on the RV32 lanes with
the two breakpoints, and 0.12 to 0.13 s with none; a breakpoint on a page
the guest never runs cost nothing.

So the session continues the guest with no breakpoint at either loop and
interrupts it now and then to read its PC: first after FIRST_LOOK seconds,
each wait twice the one before, up to PARK_POLL, so a short program is seen
finished soon after it finished and a long one is interrupted about twenty
times a second.  Any other stop, the stack guard's write watchpoint, ends
the wait as it did before, and LIMIT ends it with the program still
running, as the session's watchdog did.  What GDB says of a look's stop,
the frame it interrupted, is not printed, since a routine's name there,
`make_error` say, reads to the session's oracle as GDB's own error; what
it says of a stop the guest made is.

GDB imports this module into its embedded Python, which a served session
shares with every other (gdb_server.py); it keeps no state between calls.
"""
import threading
import time

#  The first look, in seconds, and the longest wait between two.
FIRST_LOOK = 0.001
PARK_POLL = 0.05


def interrupted(gdb, event):
    """Whether EVENT is the stop a look's interrupt made."""
    return isinstance(event, gdb.SignalEvent) and event.stop_signal == 'SIGINT'


#  The word the harness paints the stack with, which the guard holds.
PAINT = 0xa55ac33c


def guard_written(gdb, guard):
    """Whether the guard's words, GUARD (address, bytes), still hold the
    paint; a write the watchpoint should have stopped leaves them changed."""
    address, size = guard
    held = bytes(gdb.selected_inferior().read_memory(address, size))
    return held != PAINT.to_bytes(4, 'little') * (size // 4)


def parked_continue(gdb, parks, limit, clock=time.monotonic, timer=threading.Timer,
                    guard=None):
    """Continue the guest until its PC is one of PARKS, it stops by itself, or
    LIMIT seconds pass; return (late, seconds, looks): whether LIMIT ended the
    wait, how long the guest ran and how many looks found it still running.

    PARKS are the addresses of loops of one instruction, with any Thumb bit
    cleared.  Each look's interrupt is armed only for its own `continue`: one
    that fires as the guest stops by itself finds nothing to interrupt, and a
    late one, served by the next `continue` of this session or another's,
    does nothing.

    GUARD, the stack guard's (address, bytes), is read after each look that
    found the guest running: a look's interrupt that meets the guard's
    watchpoint hit is reported as SIGINT and the hit is lost, which let an
    overrun run on to LIMIT in gate 47550812635.  Paint gone from the guard
    stops the wait as the watchpoint would have.
    """
    stops = []
    seen = stops.append
    gdb.events.stop.connect(seen)
    start = clock()
    deadline = start + limit
    wait, looks, late = FIRST_LOOK, 0, False
    try:
        while True:
            armed = [True]

            def look(armed=armed):
                if armed[0]:
                    try:
                        gdb.execute('interrupt')
                    except gdb.error:
                        pass
            ticker = timer(max(0.0, min(wait, deadline - clock())),
                           lambda: gdb.post_event(look))
            ticker.daemon = True
            ticker.start()
            del stops[:]
            try:
                #  A look's stop prints the frame it found, whose routine's
                #  name may hold a word the session's oracle refuses, such as
                #  `error`; only a stop the guest made itself is shown.
                said = gdb.execute('continue', to_string=True)
            finally:
                armed[0] = False
                ticker.cancel()
            own = stops and not all(interrupted(gdb, event) for event in stops)
            if own and said:
                gdb.write(said)
            if int(gdb.parse_and_eval('$pc')) & ~1 in parks:
                break
            if own:
                break
            if guard is not None and guard_written(gdb, guard):
                break
            if clock() >= deadline:
                late = True
                break
            looks += 1
            wait = min(wait * 2, PARK_POLL)
    finally:
        gdb.events.stop.disconnect(seen)
    return late, clock() - start, looks
