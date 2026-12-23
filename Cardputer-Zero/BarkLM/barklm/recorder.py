"""Microphone capture through ALSA's arecord (package alsa-utils).

The microphone is open only while a Mic is inside its `with` block. A thread
reads the pipe (rather than select) so the tests also run on Windows.
"""

from __future__ import annotations

import queue
import subprocess
import tempfile
import threading

import numpy as np

CHUNK_FRAMES = 1600  # 100 ms at 16 kHz


class MicError(RuntimeError):
    pass


def arecord_command(device: str, sr: int) -> list:
    return ["arecord", "-q", "-D", device, "-t", "raw", "-f", "S16_LE", "-c", "1", "-r", str(sr)]


class Mic:
    def __init__(self, sr: int, devices: list, command=arecord_command, timeout: float = 3.0):
        self.sr, self.devices, self.command, self.timeout = sr, devices, command, timeout
        self.proc, self.device, self._first = None, None, None

    def __enter__(self) -> "Mic":
        reasons = []
        for device in self.devices:
            try:
                self._start(device)
                self._first = self._next()
                self.device = device
                return self
            except MicError as exc:
                reasons.append(f"{device}: {exc}")
                self._stop()
        raise MicError("; ".join(reasons) or "no microphone device set")

    def __exit__(self, *exc) -> None:
        self._stop()

    def read(self) -> np.ndarray:
        """The next 100 ms as float32 in -1..1."""
        if self._first is not None:
            chunk, self._first = self._first, None
            return chunk
        return self._next()

    def _start(self, device: str) -> None:
        self._errors = tempfile.TemporaryFile()
        try:
            self.proc = subprocess.Popen(self.command(device, self.sr),
                                         stdout=subprocess.PIPE, stderr=self._errors)
        except FileNotFoundError as exc:
            self._errors.close()
            raise MicError("arecord not found; install alsa-utils") from exc
        except OSError as exc:
            self._errors.close()
            raise MicError(f"cannot run arecord: {exc}") from exc
        self._queue: queue.Queue = queue.Queue()
        self._thread = threading.Thread(target=self._pump, args=(self.proc.stdout, self._queue), daemon=True)
        self._thread.start()

    @staticmethod
    def _pump(pipe, out) -> None:
        while True:
            data = pipe.read(CHUNK_FRAMES * 2)
            if len(data) < CHUNK_FRAMES * 2:
                out.put(None)
                return
            out.put(data)

    def _next(self) -> np.ndarray:
        try:
            data = self._queue.get(timeout=self.timeout)
        except queue.Empty:
            raise MicError("no sound from the microphone") from None
        if data is None:
            raise MicError(self._reason())
        return np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0

    def _reason(self) -> str:
        try:
            self.proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        self._errors.seek(0)
        text = self._errors.read().decode("utf-8", "replace").strip()
        return text.splitlines()[-1] if text else "recording stopped"

    def _stop(self) -> None:
        if self.proc is None:
            return
        self.proc.kill()
        self.proc.wait()
        self._thread.join(timeout=1)
        self.proc.stdout.close()
        self._errors.close()
