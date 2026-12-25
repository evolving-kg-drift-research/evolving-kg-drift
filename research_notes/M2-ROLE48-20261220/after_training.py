"""One-shot continuation tied to the registered process. No launch or retry of training."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys
from pathlib import Path
import analysis


def wait(pid: int) -> None:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x00100000, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        print("Waiting for training process", pid, flush=True)
        if kernel.WaitForSingleObject(handle, 0xFFFFFFFF) != 0:
            raise RuntimeError("Failed to wait for training")
    finally:
        kernel.CloseHandle(handle)
    if not (analysis.OUT / "manifest.json").is_file():
        raise RuntimeError("No final manifest. Preserve run and investigate.")
    print(
        "Training process exited. Checking archive and calculating endpoints.",
        flush=True,
    )
    analysis.main(Path(sys.argv[2]))
    print("Analysis complete", flush=True)


if __name__ == "__main__":
    wait(int(sys.argv[1]))
