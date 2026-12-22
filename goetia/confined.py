"""在記憶體上限之下跑子程序。上限設不上去就不跑，所以不會有「跑了但沒限制」的試煉。

POSIX 用 RLIMIT_AS（位址空間），在子程序開始執行前設好。
Windows 用 Job Object（整個工作群組的已認可記憶體，子程序再生出的程序也算在內）。
兩邊超過上限的結果一樣：配置失敗，Python 丟 MemoryError。
"""
import subprocess
import sys

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class _Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class _Extended(ctypes.Structure):
        _fields_ = [("Basic", _Basic), ("IoInfo", ctypes.c_uint64 * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    _EXTENDED_LIMIT_INFORMATION = 9
    _LIMIT_JOB_MEMORY = 0x200
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]

    def _cap(process_handle, limit):
        job = _k32.CreateJobObjectW(None, None)
        if not job:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            info = _Extended()
            info.Basic.LimitFlags = _LIMIT_JOB_MEMORY
            info.JobMemoryLimit = limit
            if not (_k32.SetInformationJobObject(job, _EXTENDED_LIMIT_INFORMATION, ctypes.byref(info), ctypes.sizeof(info))
                    and _k32.AssignProcessToJobObject(job, int(process_handle))):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            _k32.CloseHandle(job)  # 群組在裡面的程序結束前都還在，不必留著這個把手

    def run(cmd, limit, *, timeout, input=None, **popen):
        """同 subprocess.run，但子程序整組最多用 limit 位元組。上限設不上去會丟 OSError，子程序已被結束。"""
        if input is not None:
            popen["stdin"] = subprocess.PIPE
        with subprocess.Popen(cmd, **popen) as proc:
            try:
                # 子程序這時才剛開始啟動直譯器，還沒載入受測程式；之後配置的記憶體都受限
                _cap(proc._handle, limit)
                out, err = proc.communicate(input, timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
                raise
            except BaseException:
                proc.kill()
                raise
        return subprocess.CompletedProcess(proc.args, proc.returncode, out, err)
else:
    import resource

    def run(cmd, limit, *, timeout, input=None, **popen):
        """同 subprocess.run，但子程序最多用 limit 位元組的位址空間。"""
        return subprocess.run(cmd, input=input, timeout=timeout,
                              preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS, (limit, limit)), **popen)
