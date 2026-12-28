"""Hold a subject to its CPUs for good: a filter on the system call that changes the mask (Linux: seccomp).

An affinity mask is a wish of the process that has it: it can lift the mask inside a call and put it back before anybody
looks. So in mode `one` the runner, in the new process and before it runs any code of the subject, sets the mask and then
has the kernel refuse every later sched_setaffinity with EPERM, of this process and of all it ever starts. The filter
needs no privilege and nothing can take it off. `available()` tries it once in a process of its own; where it cannot be had
the mask alone is left, the records say so (`hold`: "mask"), and bench/published.py refuses them.

Every subject, in both modes, is also started with no_new_privs: `sudo` and other set-user-id programs give it no rights
that the runner's user has not, so it cannot, on a runner whose user may use sudo, empty the page cache or raise its priority.

What this does not hold (bench/PROTOCOL.md, "What no check here can see"): a subject run as root can move itself between
cpusets, and any subject can ask a process that ran before it (a container service, say) to work for it.
"""
from __future__ import annotations

import ctypes
import errno
import os
import platform

PR_SET_NO_NEW_PRIVS, SET_MODE_FILTER, SPEC_ALLOW = 38, 1, 4  # the last: no slower memory accesses because of the filter
SYS_SECCOMP = {"x86_64": 317, "aarch64": 277}
# the number of sched_setaffinity by the kernel's name of the interface a program calls it through: the machine's own, x32
# (the same number with bit 30) and the 32-bit ones
CALLS = [(0xC000003E, (203, 203 | 0x40000000)), (0x40000003, (241,)), (0xC00000B7, (122,)), (0x40000028, (241,))]
ALLOW, REFUSE = 0x7FFF0000, 0x00050000 | errno.EPERM
LOAD, IS, RETURN = 0x20, 0x15, 0x06  # of the kernel's packet filter language


class Line(ctypes.Structure):
    _fields_ = [("code", ctypes.c_uint16), ("yes", ctypes.c_uint8), ("no", ctypes.c_uint8), ("k", ctypes.c_uint32)]


class Program(ctypes.Structure):
    _fields_ = [("len", ctypes.c_uint16), ("lines", ctypes.POINTER(Line))]


def lines():
    """The filter: [(code, lines to skip if yes, if no, constant)]."""
    out = [(LOAD, 0, 0, 4)]  # the interface
    for arch, numbers in CALLS:
        block = [(LOAD, 0, 0, 0)]  # the number of the call
        for k, nr in enumerate(numbers):
            block.append((IS, len(numbers) - k, 0, nr))  # to the refusal
        block += [(RETURN, 0, 0, ALLOW), (RETURN, 0, 0, REFUSE)]
        out += [(IS, 0, len(block), arch)] + block
    return out + [(RETURN, 0, 0, ALLOW)]


def prepared():
    """What the new process has to do, made beforehand: (no_new_privs, refuse), two functions that raise OSError."""
    libc = ctypes.CDLL(None, use_errno=True)
    code = lines()
    array = (Line * len(code))(*[Line(*x) for x in code])
    program = Program(len(code), array)
    number = SYS_SECCOMP.get(platform.machine())
    long = ctypes.c_ulong

    def no_new_privs():
        if libc.prctl(PR_SET_NO_NEW_PRIVS, long(1), long(0), long(0), long(0)):
            raise OSError(ctypes.get_errno(), "no_new_privs")

    def refuse():
        if number is None:
            raise OSError(errno.ENOSYS, "no filter for this machine")
        for flags in (SPEC_ALLOW, 0):  # a kernel before 4.17 does not know the first
            if libc.syscall(ctypes.c_long(number), long(SET_MODE_FILTER), long(flags), ctypes.byref(program)) == 0:
                return
        raise OSError(ctypes.get_errno(), "seccomp")
    return no_new_privs, refuse


def dies_with():
    """A function for the new process: have the kernel end it when the process `parent` ends, however that ends. A runner that was
    killed cannot continue the subjects it has stopped."""
    libc = ctypes.CDLL(None, use_errno=True) if platform.system() == "Linux" else None

    def ask(parent):
        if libc:
            libc.prctl(1, ctypes.c_ulong(9), ctypes.c_ulong(0), ctypes.c_ulong(0), ctypes.c_ulong(0))  # PR_SET_PDEATHSIG, SIGKILL
            if os.getppid() != parent:
                os._exit(1)  # it ended before this was asked
    return ask


_known = None


def available():
    """Whether the filter can be had here, tried in a process of its own: after it the mask cannot be changed."""
    global _known
    if _known is None:
        _known = False
        if hasattr(os, "fork") and hasattr(os, "sched_setaffinity"):
            pid = os.fork()
            if pid == 0:
                code = 1
                try:
                    no_new_privs, refuse = prepared()
                    no_new_privs()
                    refuse()
                    try:
                        os.sched_setaffinity(0, os.sched_getaffinity(0))
                    except PermissionError:
                        code = 0
                finally:
                    os._exit(code)
            _known = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) == 0
    return _known
