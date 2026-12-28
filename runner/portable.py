"""What the runner needs from the operating system, per platform, in one place.

Linux is the reference platform: there the runner reads /proc for the CPU time and resident memory
of an adapter's process group, kills the group with killpg, opens fetch side files with O_NOFOLLOW
and O_NONBLOCK, reads the cgroup and MemTotal for pool.sized_jobs "auto", and locks the store with
flock. Nothing here changes any of that on Linux.

macOS and Windows lack some of those interfaces. Each replacement below keeps the check it serves
(a fallback that could let a wrong answer or a wrong status pass is a bug), and what a platform
measures differently is listed by `limitations()`, which every run prints and writes into its
summary, so a reader of a run's output knows how it was measured:

- process accounting: macOS reads each process of the group through libproc (proc_listpgrppids,
  proc_pidinfo); Windows puts the adapter in a job object and reads the job's accounting (CPU time
  of every process the job ever held, the working sets of the live ones). The stall rule (no CPU
  and no output for stall_s), the memory limit and the wall limit are enforced on all three.
- peak memory: Linux takes the larger of the sampled group RSS and the adapter's VmHWM; macOS has
  no high-water mark for another process, so the peak is the largest sampled RSS; Windows takes the
  adapter's PeakWorkingSetSize. A peak that cannot be read is None (unavailable), never 0 or a
  value in other units (ru_maxrss is kB on Linux and bytes on macOS: see self_peak_kb).
- the group kill: killpg on Linux and macOS; TerminateJobObject on Windows.
- the side file: where O_NOFOLLOW is missing (Windows), a link or anything but a regular file is
  refused by lstat before the open, and the opened file must be the one checked (same st_dev and
  st_ino, both read from the file system), so a link swapped in between is refused too. Windows
  opens are binary (O_BINARY): no newline or end-of-file translation of the doubles.
- reading a child's output: select() on a pipe on Linux and macOS; a reader thread on Windows,
  where select() takes sockets only. The same bytes in the same order either way.
- pool.sized_jobs "auto": the cgroup and MemTotal on Linux, hw.memsize on macOS,
  GlobalMemoryStatusEx on Windows; where none can be read, SIZED_JOBS_SAFE (1) session at a time.
"""
import errno
import io
import os
import stat
import sys

if sys.platform.startswith("linux"):
    OS = "linux"
elif sys.platform == "darwin":
    OS = "macos"
elif os.name == "nt":
    OS = "windows"
else:
    OS = sys.platform

HAS_PROC = OS == "linux" and os.path.isdir("/proc/self")
O_BINARY = getattr(os, "O_BINARY", 0)
O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
O_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
PIPE_SELECT = os.name != "nt"          # select() works on pipes
HAS_KILLPG = hasattr(os, "killpg")
# Clock ticks: the unit of the CPU times sampled. Linux and macOS: the kernel's (sysconf); Windows
# has none, and the job accounting (100 ns units) is converted to ticks of 10 ms.
CLK = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
PAGE_KB = os.sysconf("SC_PAGE_SIZE") // 1024 if hasattr(os, "sysconf") else 4
# How a record's memory.peak_kb was taken, by platform.
MEM_METHOD = {"linux": "proc_rss_sampled", "macos": "libproc_rss_sampled",
              "windows": "job_working_set_sampled"}.get(OS, "unmeasured")
# pool.sized_jobs "auto" where no memory size can be read: one sized session at a time.
SIZED_JOBS_SAFE = 1


def limitations():
    """What this platform measures or checks differently from Linux, one sentence each; [] on Linux.
    Printed by every run (verify, known, selftest) and kept in verify's summary.json."""
    if OS == "linux":
        return [] if HAS_PROC else ["no /proc: CPU time and resident memory of adapters are not measured; "
                                    "the stall rule and the memory limit are not enforced (wall limit only)"]
    if OS == "macos":
        return ["process accounting: libproc per process of the adapter's group (proc_pidinfo); CPU time of "
                "processes that already exited is not counted",
                "peak memory: the largest resident size sampled every limits.sample_s (no kernel high-water mark)",
                "object checks: the kernel limits their processor time as on Linux, but no address space (RLIMIT_AS is not "
                "enforced); their resident memory is read every 50 ms instead (runner/guarded.py)",
                "pool.sized_jobs auto: from the machine's memory (hw.memsize); no cgroup"]
    if OS == "windows":
        return ["process accounting: a job object per adapter (CPU of every process it held, working sets of "
                "the live ones); a process the adapter starts before it is placed in the job is not counted "
                "and is not killed with it",
                "peak memory: the adapter process's PeakWorkingSetSize (its own processes not included)",
                "object checks: no fork; they run one after another in a worker process, which a job object ends at a limit; its "
                "processor time is read every 50 ms, its committed memory is limited by the job (runner/guarded.py)",
                "side files: no O_NOFOLLOW; a link or non-regular file is refused by lstat before the open "
                "and the opened file must be the one checked (st_dev, st_ino)",
                "crashes: reported as exit codes (no signals)",
                "pool.sized_jobs auto: from the machine's memory (GlobalMemoryStatusEx); no cgroup"]
    return [f"unknown platform {OS}: CPU time and resident memory of adapters are not measured; the stall "
            "rule and the memory limit are not enforced (wall limit only)"]


def usable_cpus():
    """The CPUs this process may run on: its affinity where the system has one (Linux), else the
    count Python reports for the process (3.13+) or the machine."""
    if hasattr(os, "sched_getaffinity"):
        return len(os.sched_getaffinity(0))
    n = os.process_cpu_count() if hasattr(os, "process_cpu_count") else os.cpu_count()
    return int(n or 1)


# ------------------------------------------------------------------ files

def shown(path, base, names=os.path):
    """`path` as a message gives it: from `base`, or as it is where no way leads there (another drive of Windows)."""
    try:
        return names.relpath(path, base)
    except ValueError:
        return str(path)


def open_regular(path):
    """A read-only fd of `path` when it names a regular file reached without following a link.
    Raises OSError otherwise (callers still check S_ISREG and the size on the fd they get).

    With O_NOFOLLOW (Linux, macOS): one open that refuses a link, non-blocking so a FIFO or a
    device fails the caller's S_ISREG check at once instead of hanging the runner. Without it
    (Windows): lstat refuses a link, a reparse point or anything but a regular file; then the open
    file's (st_dev, st_ino) must be lstat's, both known (non-zero), or it is refused."""
    if O_NOFOLLOW:
        return os.open(path, os.O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_BINARY)
    before = os.lstat(path)
    reparse = getattr(before, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    if stat.S_ISLNK(before.st_mode) or reparse:
        raise OSError(errno.ELOOP, "a link is refused (lstat)", path)
    if not stat.S_ISREG(before.st_mode):
        raise OSError(errno.EINVAL, "not a regular file (lstat)", path)
    fd = os.open(path, os.O_RDONLY | O_BINARY)
    try:
        after = os.fstat(fd)
    except OSError:
        os.close(fd)
        raise
    if not before.st_ino or (after.st_dev, after.st_ino) != (before.st_dev, before.st_ino):
        os.close(fd)
        raise OSError(errno.ELOOP, "the file opened is not the one checked (st_dev, st_ino)", path)
    return fd


def create_new(path, mode=0o600):
    """A write fd of a file created new at `path`: O_EXCL refuses any name that exists, a link
    included (POSIX and Windows alike: an exclusive create never follows a link)."""
    return os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | O_NOFOLLOW | O_BINARY, mode)


def read_into(fd, view):
    """One read from fd into the writable memoryview; the count of bytes read (0 at the end)."""
    if hasattr(os, "readv"):
        return os.readv(fd, [view])
    return read_into_file(fd, view)


def read_into_file(fd, view):
    """read_into where os.readv is missing (Windows): one readinto through an unbuffered FileIO that
    leaves the fd open."""
    with io.FileIO(fd, "rb", closefd=False) as f:
        return f.readinto(view) or 0


def replace(src, dst):
    """os.replace. Windows refuses to replace a file another thread has open or is replacing at the
    same moment (two cells writing one content-addressed blob): there the rename is retried for up
    to 5 s before the error is raised. Elsewhere it is os.replace, once."""
    if os.name != "nt":
        return os.replace(src, dst)
    import time
    delay = 0.005
    deadline = time.monotonic() + 5.0
    while True:
        try:
            return os.replace(src, dst)
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(delay)
            delay = min(delay * 2, 0.2)


def lock_exclusive(f):
    """A non-blocking exclusive lock on an open file (the store's writer lock); OSError when held."""
    if os.name == "nt":
        import msvcrt
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)


def unlock(f):
    if os.name == "nt":
        import msvcrt
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
    else:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_UN)


# ---------------------------------------------------------------- memory of the machine

def machine_memory_mb():
    """The machine's physical memory in MB where it can be read without /proc, else None."""
    try:
        if OS == "macos":
            import ctypes
            import ctypes.util
            libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
            size = ctypes.c_uint64(0)
            n = ctypes.c_size_t(ctypes.sizeof(size))
            if libc.sysctlbyname(b"hw.memsize", ctypes.byref(size), ctypes.byref(n), None, 0) == 0 and size.value:
                return int(size.value // (1024 * 1024))
        elif OS == "windows":
            import ctypes
            from ctypes import wintypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                            ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
                            ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
                            ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
                            ("ullAvailExtendedVirtual", ctypes.c_uint64)]
            m = MEMORYSTATUSEX()
            m.dwLength = ctypes.sizeof(m)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) and m.ullTotalPhys:
                return int(m.ullTotalPhys // (1024 * 1024))
    except (OSError, AttributeError, ValueError):
        return None
    return None


# ---------------------------------------------------------------- this process (the adapter host)

def self_rss_kb():
    """Resident memory of this process in kB, or None where it cannot be read."""
    if HAS_PROC:
        try:
            with open("/proc/self/statm") as f:
                return int(f.read().split()[1]) * PAGE_KB
        except (OSError, ValueError, IndexError):
            return None
    if OS == "macos":
        info = _mac_taskinfo(os.getpid())
        return None if info is None else info[1]
    if OS == "windows":
        c = _win_self_counters()
        return None if c is None else c[0]
    return None


def self_peak_kb():
    """Peak resident memory of this process in kB, or None where it cannot be read: ru_maxrss is kB
    on Linux and bytes on macOS; Windows reads PeakWorkingSetSize."""
    if OS == "windows":
        c = _win_self_counters()
        return None if c is None else c[1]
    try:
        import resource
    except ImportError:
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if OS == "linux":
        return int(peak)
    if OS == "macos":
        return int(peak // 1024)
    return None


# ---------------------------------------------------------------- macOS: libproc

_LIBPROC = None
_TIMEBASE = None


def _libproc():
    global _LIBPROC, _TIMEBASE
    if _LIBPROC is None:
        import ctypes
        lib = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
        libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")

        class Timebase(ctypes.Structure):
            _fields_ = [("numer", ctypes.c_uint32), ("denom", ctypes.c_uint32)]
        tb = Timebase()
        libc.mach_timebase_info(ctypes.byref(tb))
        # pti_total_user/system are in Mach absolute time units: nanoseconds times numer/denom
        _TIMEBASE = (tb.numer or 1) / (tb.denom or 1)
        lib.proc_pidinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int]
        lib.proc_listpgrppids.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
        _LIBPROC = lib
    return _LIBPROC


def _taskinfo_type():
    import ctypes

    class ProcTaskInfo(ctypes.Structure):
        _fields_ = [("pti_virtual_size", ctypes.c_uint64), ("pti_resident_size", ctypes.c_uint64),
                    ("pti_total_user", ctypes.c_uint64), ("pti_total_system", ctypes.c_uint64),
                    ("pti_threads_user", ctypes.c_uint64), ("pti_threads_system", ctypes.c_uint64),
                    ("pti_policy", ctypes.c_int32), ("pti_faults", ctypes.c_int32),
                    ("pti_pageins", ctypes.c_int32), ("pti_cow_faults", ctypes.c_int32),
                    ("pti_messages_sent", ctypes.c_int32), ("pti_messages_received", ctypes.c_int32),
                    ("pti_syscalls_mach", ctypes.c_int32), ("pti_syscalls_unix", ctypes.c_int32),
                    ("pti_csw", ctypes.c_int32), ("pti_threadnum", ctypes.c_int32),
                    ("pti_numrunning", ctypes.c_int32), ("pti_priority", ctypes.c_int32)]
    return ProcTaskInfo


_TASKINFO = None
PROC_PIDTASKINFO = 4


def _mac_taskinfo(pid):
    """(cpu_seconds, rss_kb) of one process, or None (gone, or not readable)."""
    global _TASKINFO
    import ctypes
    try:
        lib = _libproc()
    except OSError:
        return None
    if _TASKINFO is None:
        _TASKINFO = _taskinfo_type()
    info = _TASKINFO()
    size = ctypes.sizeof(info)
    got = lib.proc_pidinfo(int(pid), PROC_PIDTASKINFO, 0, ctypes.byref(info), size)
    if got != size:
        return None
    cpu_ns = (info.pti_total_user + info.pti_total_system) * _TIMEBASE
    return cpu_ns / 1e9, int(info.pti_resident_size // 1024)


def mac_group_stats(pgid):
    """(cpu_ticks, rss_kb) summed over the live processes of a process group (macOS)."""
    import ctypes
    try:
        lib = _libproc()
    except OSError:
        return 0, 0
    cap = 256
    while True:
        buf = (ctypes.c_int * cap)()
        n = lib.proc_listpgrppids(int(pgid), buf, ctypes.sizeof(buf))
        if n <= 0:
            return 0, 0
        if n < cap or cap >= 1 << 16:          # a full buffer may have cut the list: retried larger
            break
        cap *= 4
    count = min(n, cap)
    cpu = 0.0
    rss = 0
    for pid in list(buf)[:count]:
        if pid <= 0:
            continue
        got = _mac_taskinfo(pid)
        if got is not None:
            cpu += got[0]
            rss += got[1]
    return int(cpu * CLK), rss


# ---------------------------------------------------------------- Windows: job objects

def _win():
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = getattr(k32, "K32GetProcessMemoryInfo", None)
    return ctypes, wintypes, k32, psapi


def _pmc_type():
    import ctypes
    from ctypes import wintypes

    class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
    return PROCESS_MEMORY_COUNTERS


def _win_counters(handle):
    """(working_set_kb, peak_working_set_kb, committed_kb) of a process handle, or None."""
    ctypes, wintypes, k32, getpmi = _win()
    if getpmi is None:
        return None
    pmc = _pmc_type()()
    pmc.cb = ctypes.sizeof(pmc)
    getpmi.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    if not getpmi(handle, ctypes.byref(pmc), pmc.cb):
        return None
    return int(pmc.WorkingSetSize // 1024), int(pmc.PeakWorkingSetSize // 1024), int(pmc.PagefileUsage // 1024)


def _win_self_counters():
    try:
        ctypes, wintypes, k32, _ = _win()
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        return _win_counters(k32.GetCurrentProcess())
    except (OSError, AttributeError):
        return None


PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_VM_READ = 0x0010


def win_pid_counters(pid):
    """(working_set_kb, peak_working_set_kb, committed_kb) of a process id, or None (gone, or not readable)."""
    ctypes, wintypes, k32, _ = _win()
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ, False, int(pid))
    if not h:
        return None
    try:
        return _win_counters(h)
    finally:
        k32.CloseHandle(wintypes.HANDLE(h))


class WinJob:
    """A Windows job object holding one adapter process and every process it starts: its CPU time
    (of all the processes it ever held), the working sets of its live processes, and a kill of all
    of them (TerminateJobObject; closing the job kills what is left)."""

    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
    JOB_OBJECT_LIMIT_JOB_MEMORY = 0x0200
    BASIC_ACCOUNTING, PROCESS_ID_LIST, EXTENDED_LIMIT = 1, 3, 9

    def __init__(self, proc):
        ctypes, wintypes, k32, _ = _win()
        self._ctypes, self._wt, self._k32 = ctypes, wintypes, k32
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                  wintypes.DWORD, ctypes.c_void_p]
        k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        self.pid = proc.pid
        self.handle = k32.CreateJobObjectW(None, None)
        if not self.handle:
            raise OSError(ctypes.get_last_error(), "CreateJobObject failed")
        self._limits()
        if not k32.AssignProcessToJobObject(self.handle, int(proc._handle)):
            err = ctypes.get_last_error()
            k32.CloseHandle(self.handle)
            self.handle = None
            raise OSError(err, "AssignProcessToJobObject failed")

    def _limits(self, memory=None):
        """What ends with the job, and the most bytes its processes may have committed together (None: no limit). An allocation beyond it fails."""
        ext = self._extended_type()()
        ext.BasicLimitInformation.LimitFlags = self.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if memory is not None:
            ext.BasicLimitInformation.LimitFlags |= self.JOB_OBJECT_LIMIT_JOB_MEMORY
            ext.JobMemoryLimit = int(memory)
        return bool(self._k32.SetInformationJobObject(self.handle, self.EXTENDED_LIMIT, self._ctypes.byref(ext), self._ctypes.sizeof(ext)))

    def limit_memory(self, extra):
        """No more than `extra` bytes beyond what the job's processes hold now. False: no such limit could be set."""
        held = [win_pid_counters(pid) for pid in self.pids()]
        return bool(held) and None not in held and self._limits(sum(c[2] for c in held) * 1024 + int(extra))

    def take(self, pid):
        """Whether a process is in the job, which it is put in if it is not (one that the first process started before it was placed)."""
        if pid not in self.pids():
            k32 = self._k32
            k32.OpenProcess.restype, k32.OpenProcess.argtypes = self._wt.HANDLE, [self._wt.DWORD, self._wt.BOOL, self._wt.DWORD]
            h = k32.OpenProcess(0x0100 | 0x0001, False, int(pid))         # PROCESS_SET_QUOTA, PROCESS_TERMINATE
            if h:
                k32.AssignProcessToJobObject(self.handle, h)
                k32.CloseHandle(h)
        return pid in self.pids()

    def pids(self):
        """The job's live processes."""
        ctypes, wintypes = self._ctypes, self._wt

        class PIDS(ctypes.Structure):
            _fields_ = [("NumberOfAssignedProcesses", wintypes.DWORD), ("NumberOfProcessIdsInList", wintypes.DWORD),
                        ("ProcessIdList", ctypes.c_size_t * 1024)]
        ids = PIDS()
        if not self.handle or not self._k32.QueryInformationJobObject(self.handle, self.PROCESS_ID_LIST, ctypes.byref(ids),
                                                                      ctypes.sizeof(ids), None):
            return []
        return [int(x) for x in ids.ProcessIdList[:ids.NumberOfProcessIdsInList]]

    def _extended_type(self):
        ctypes, wintypes = self._ctypes, self._wt

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class IO(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in ("ReadOperationCount", "WriteOperationCount",
                                                       "OtherOperationCount", "ReadTransferCount",
                                                       "WriteTransferCount", "OtherTransferCount")]

        class EXTENDED(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]
        return EXTENDED

    def stats(self):
        """(cpu_ticks, rss_kb) of the job's live processes; (0, 0) once none is alive. The CPU time
        includes processes of the job that already exited (as /proc's reaped children are)."""
        ctypes, wintypes, k32 = self._ctypes, self._wt, self._k32
        if not self.handle:
            return 0, 0

        class ACCT(ctypes.Structure):
            _fields_ = [("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                        ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                        ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
                        ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]
        acct = ACCT()
        if not k32.QueryInformationJobObject(self.handle, self.BASIC_ACCOUNTING, ctypes.byref(acct),
                                             ctypes.sizeof(acct), None):
            return 0, 0
        if acct.ActiveProcesses == 0:
            return 0, 0
        ticks = int((acct.TotalUserTime + acct.TotalKernelTime) * CLK // 10_000_000)
        rss = 0
        for pid in self.pids():
            c = win_pid_counters(pid)
            if c is not None:
                rss += c[0]
        return ticks, rss

    def peak_kb(self):
        c = win_pid_counters(self.pid)
        return 0 if c is None else c[1]

    def kill(self):
        if self.handle:
            self._k32.TerminateJobObject(self.handle, 1)

    def close(self):
        if self.handle:
            self._k32.CloseHandle(self.handle)
            self.handle = None
