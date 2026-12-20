"""Run the real CLI in this interpreter so counters exclude the Windows venv launcher."""
import ctypes
from ctypes import wintypes as w
import runpy
import sys
from pathlib import Path


class Memory(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("faults", w.DWORD),
                ("peak", ctypes.c_size_t), ("working", ctypes.c_size_t),
                ("remaining", ctypes.c_size_t * 6)]


class IO(ctypes.Structure):
    _fields_ = [(key, ctypes.c_uint64) for key in
                ("reads", "writes", "other", "read_bytes", "write_bytes", "other_bytes")]


def counters():
    memory, io = Memory(), IO()
    memory.cb = ctypes.sizeof(memory)
    process = w.HANDLE(-1)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(process, ctypes.byref(memory), memory.cb):
        raise ctypes.WinError()
    if not ctypes.windll.kernel32.GetProcessIoCounters(process, ctypes.byref(io)):
        raise ctypes.WinError()
    print(f"P73 {memory.peak} {io.read_bytes}", file=sys.stderr)


if __name__ == "__main__":
    cli = Path(__file__).resolve().parents[1] / "skills/read-codebase/scripts/read_codebase.py"
    sys.argv[0] = str(cli)
    try:
        runpy.run_path(str(cli), run_name="__main__")
    except SystemExit as exc:
        if exc.code:
            raise
    sys.stdout.flush()
    counters()
