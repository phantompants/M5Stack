"""Feed microphone chunks, get back a 2 s clip once a bark bout has ended.

Adapted from StreamingTranslator in GudevPatrik/BarkLM barklm/infer/streaming.py
at 2b1b0fd (MIT). It returns the clip instead of calling a translator, and adds
flush() for when the listening time runs out.
"""

from __future__ import annotations

from collections import deque

import numpy as np

from .detector import detect_barks


class BarkListener:
    def __init__(self, sr: int, clip_s: float = 2.0, window_s: float = 4.0,
                 bout_gap: float = 1.0, **detector_args):
        self.sr, self.bout_gap, self.detector_args = sr, bout_gap, detector_args
        self.clip_len, self.max_len = int(clip_s * sr), int(window_s * sr)
        self.buf: deque = deque()
        self.buf_len = 0

    def push(self, chunk: np.ndarray) -> np.ndarray | None:
        chunk = np.asarray(chunk, dtype=np.float32).reshape(-1)
        self.buf.append(chunk)
        self.buf_len += len(chunk)
        while self.buf_len > self.max_len and len(self.buf) > 1:
            self.buf_len -= len(self.buf.popleft())
        x, segs = self._scan()
        if not segs or len(x) / self.sr - segs[-1].end < self.bout_gap:
            return None
        return self._clip(x, segs)

    def flush(self) -> np.ndarray | None:
        """The clip for a bout that was still going when listening stopped."""
        if not self.buf:
            return None
        x, segs = self._scan()
        return self._clip(x, segs) if segs else None

    def _scan(self):
        x = np.concatenate(self.buf)
        return x, detect_barks(x, self.sr, **self.detector_args)

    def _clip(self, x, segs) -> np.ndarray:
        start = max(0, int((segs[0].start - 0.1) * self.sr))
        clip = x[start:start + self.clip_len]
        return np.pad(clip, (0, self.clip_len - len(clip)))
