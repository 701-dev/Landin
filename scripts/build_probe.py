"""Entry point inside the build worker's transient probe service.

A user service cannot assume mount namespaces or Landlock are available.
Install a default-deny syscall filter before exec, even for trusted probes.
"""
import ctypes as c
import errno
import fcntl
import json
import os
from pathlib import Path
import sys


def restrict():
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c.c_void_p
    context = c.c_void_p(lib.seccomp_init(0x00050000 | errno.EPERM))
    if not context:
        raise RuntimeError("cannot initialise probe filter")

    class Comparison(c.Structure):
        _fields_ = [("arg", c.c_uint), ("op", c.c_int),
                    ("mask", c.c_uint64), ("value", c.c_uint64)]

    def allow(name, comparison=None):
        number = lib.seccomp_syscall_resolve_name(name.encode())
        if number < 0:
            return  # syscall absent on this architecture
        test = None if comparison is None else c.byref(comparison)
        if lib.seccomp_rule_add_array(context, 0x7fff0000, number, int(test is not None), test):
            raise RuntimeError(f"cannot install probe rule for {name}")

    # SCMP_CMP_MASKED_EQ. Even O_RDONLY|O_TRUNC can truncate a file.
    mask = os.O_ACCMODE | os.O_CREAT | os.O_TRUNC
    allow("open", Comparison(1, 7, mask, 0))
    allow("openat", Comparison(2, 7, mask, 0))
    # SCMP_CMP_EQ. Permit descriptor inspection and close-on-exec.
    for op in (fcntl.F_GETFD, fcntl.F_SETFD, fcntl.F_GETFL):
        allow("fcntl", Comparison(1, 4, op, 0))
    allow("prlimit64", Comparison(2, 4, 0, 0))
    for name in """
        execve exit exit_group read readv pread64 write writev close lseek
        fstat stat lstat newfstatat statx statfs fstatfs access faccessat faccessat2
        readlink readlinkat getdents64 getcwd chdir fchdir dup dup2 dup3
        mmap mprotect munmap mremap madvise brk arch_prctl set_tid_address
        set_robust_list rseq futex rt_sigaction rt_sigprocmask rt_sigreturn
        sigaltstack getrlimit getrusage getpid gettid getppid
        getuid geteuid getgid getegid getgroups getpgrp getpgid uname sysinfo
        clock_gettime clock_nanosleep nanosleep gettimeofday time times
        getrandom sched_getaffinity sched_yield poll ppoll select pselect6
    """.split():
        allow(name)
    if lib.seccomp_load(context):
        raise RuntimeError("cannot enforce read-only probe")


def main():
    group = Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().strip().split("0::/")[1]
    quota, period = map(int, (group / "cpu.max").read_text().split())
    if (quota > period or int((group / "memory.max").read_text()) > 128 * 1024**2
            or int((group / "pids.max").read_text()) > 8):
        raise RuntimeError("missing probe limits")
    env, command = json.load(sys.stdin)
    restrict()
    os.execvpe(command[0], command, env)


if __name__ == "__main__":
    main()
