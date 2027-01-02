"""One synchronous, sequenced Windows host sample per request, under WSL2."""
from __future__ import annotations

import json
import os
import select
import subprocess
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

COMMAND = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName Microsoft.VisualBasic
$ci = New-Object Microsoft.VisualBasic.Devices.ComputerInfo
while ($null -ne ($id = [Console]::ReadLine())) {
    $total = [uint64]$ci.TotalPhysicalMemory
    $free = [uint64]$ci.AvailablePhysicalMemory
    [Console]::WriteLine((@{id=$id;free=$free;total=$total} | ConvertTo-Json -Compress))
}
"""


def parse(raw: bytes, seq: int) -> tuple[int, int]:
    if not raw.endswith(b"\n") or raw.count(b"\n") != 1:
        raise RuntimeError("Incomplete or duplicate Windows RAM reply")
    obj = json.loads(raw)
    total, free = obj["total"], obj["free"]
    if obj["id"] != str(seq) or type(total) is not int or type(free) is not int or not 0 <= free <= total or total == 0:
        raise RuntimeError("Invalid or stale Windows RAM sample")
    # ComputerInfo exposes these values directly in bytes (unlike the old
    # Win32_OperatingSystem properties, which were reported in KiB).
    return total, free


class HostProbe:
    def __init__(self, factory: Any) -> None:
        self.factory = factory
        self.proc = self._open()
        self.seq = 0
        self.seconds = 0.0
        self.respawn_events: list[dict[str, Any]] = []
        self.respawns = 0

    def _open(self) -> subprocess.Popen[bytes]:
        stderr_file = tempfile.TemporaryFile()
        try:
            proc = self.factory(stderr_file)
        except Exception:
            stderr_file.close()
            raise
        self.stderr_file = stderr_file
        return proc

    def _stderr_tail(self) -> str:
        self.stderr_file.flush()
        self.stderr_file.seek(0, os.SEEK_END)
        size = self.stderr_file.tell()
        self.stderr_file.seek(max(0, size - 2048))
        return self.stderr_file.read(2048).decode("utf-8", errors="replace")

    def _stop(self, proc: subprocess.Popen[bytes]) -> int | None:
        if proc.stdin is not None:
            try:
                proc.stdin.close()
            except (BrokenPipeError, OSError):
                pass
        try:
            code = proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            code = proc.wait(timeout=5)
        if proc.stdout is not None:
            proc.stdout.close()
        return code

    def _recover(self, reason: str) -> None:
        proc = self.proc
        returncode = self._stop(proc)
        event = dict(utc=datetime.now(timezone.utc).isoformat(), seq=self.seq,
                     returncode=returncode, stderr_tail=self._stderr_tail(), reason=reason)
        if self.respawns >= 1:
            raise RuntimeError(
                f"Windows RAM probe failed after {self.respawns} respawn(s): "
                f"returncode={returncode}, stderr_tail={event['stderr_tail']!r}"
            )
        self.respawn_events.append(event)
        self.respawns += 1
        self.stderr_file.close()
        self.proc = self._open()

    def close(self) -> None:
        self._stop(self.proc)
        self.stderr_file.close()

    def sample(self) -> tuple[int, int]:
        start = time.perf_counter()
        self.seq += 1
        while True:
            if self.proc.poll() is not None:
                self._recover("poll_exited")
                continue
            if self.proc.stdin is None or self.proc.stdout is None:
                self._recover("missing_pipe")
                continue
            try:
                self.proc.stdin.write(f"{self.seq}\n".encode())
                self.proc.stdin.flush()
            except (BrokenPipeError, OSError):
                self._recover("broken_pipe")
                continue
            raw = b""
            while not raw.endswith(b"\n"):
                remaining = 15 - (time.perf_counter() - start)
                if remaining <= 0 or not select.select([self.proc.stdout], [], [], remaining)[0]:
                    raise TimeoutError("Windows RAM sample timed out")
                try:
                    part = os.read(self.proc.stdout.fileno(), 1024)
                except OSError:
                    part = b""
                if not part:
                    self._recover("eof")
                    break
                if len(raw) + len(part) > 1024:
                    raise RuntimeError("Invalid Windows RAM reply")
                raw += part
            if raw.endswith(b"\n"):
                break
        result = parse(raw, self.seq)
        elapsed = time.perf_counter() - start
        if elapsed >= 15:
            raise TimeoutError("Late Windows RAM sample")
        self.seconds += elapsed
        return result


@contextmanager
def host_probe(runner: Any) -> Iterator[HostProbe]:
    if not runner._wsl2() or runner.HOST_PROBE is not None:
        raise RuntimeError("Expected one WSL2 host monitor")
    def factory(stderr: Any) -> subprocess.Popen[bytes]:
        return subprocess.Popen(
            ["/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
             "-NoProfile", "-NonInteractive", "-Command", COMMAND],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
        )

    probe = HostProbe(factory)
    runner.HOST_PROBE = probe
    try:
        yield probe
    finally:
        runner.HOST_PROBE = None
        probe.close()
