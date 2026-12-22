"""Station 01 — find barks in a continuous stream and measure their prosody.

Barks are short, loud, broadband bursts. We use frame energy + spectral flux with
hysteresis, then measure per-bout acoustic descriptors that the bioacoustics
literature links to context: fundamental frequency (pitch), harmonic-to-noise
ratio (HNR) and inter-bark interval (IBI).

From GudevPatrik/BarkLM barklm/audio/detector.py at 2b1b0fd (MIT). One change:
high pitches are no longer read an octave low. It reacts to any short, loud sound, not only barks.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np


@dataclass
class BarkSegment:
    start: float
    end: float
    peak_db: float

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass
class Prosody:
    n_barks: int
    mean_f0_hz: float
    f0_range_hz: float
    mean_hnr_db: float
    mean_ibi_s: float
    bark_rate_hz: float
    mean_duration_s: float

    def as_vector(self) -> np.ndarray:
        return np.array(
            [
                self.n_barks / 10.0,
                self.mean_f0_hz / 1000.0,
                self.f0_range_hz / 1000.0,
                self.mean_hnr_db / 20.0,
                self.mean_ibi_s,
                self.bark_rate_hz / 5.0,
                self.mean_duration_s * 5.0,
            ],
            dtype=np.float32,
        )

    def to_dict(self) -> dict:
        return {k: (v if isinstance(v, int) else round(float(v), 4)) for k, v in asdict(self).items()}


PROSODY_DIM = 7


def _frame(x: np.ndarray, size: int, hop: int) -> np.ndarray:
    if len(x) < size:
        x = np.pad(x, (0, size - len(x)))
    n = 1 + (len(x) - size) // hop
    idx = np.arange(size)[None, :] + hop * np.arange(n)[:, None]
    return x[idx]


def detect_barks(
    x: np.ndarray,
    sr: int,
    frame_ms: float = 20.0,
    hop_ms: float = 10.0,
    on_db: float = 12.0,
    off_db: float = 6.0,
    min_dur: float = 0.04,
    merge_gap: float = 0.05,
    abs_floor_db: float = -50.0,
) -> list[BarkSegment]:
    """Hysteresis energy detector relative to the adaptive noise floor."""
    size, hop = int(sr * frame_ms / 1000), int(sr * hop_ms / 1000)
    frames = _frame(np.asarray(x, dtype=np.float32), size, hop)
    energy_db = 10 * np.log10(np.mean(frames**2, axis=1) + 1e-10)
    # adaptive floor, but never below an absolute floor (digital silence would make hiss look like barks)
    floor = max(float(np.percentile(energy_db, 20)), abs_floor_db)
    active, start, segs = False, 0, []
    for i, e in enumerate(energy_db):
        if not active and e > floor + on_db:
            active, start = True, i
        elif active and e < floor + off_db:
            active = False
            segs.append((start, i))
    if active:
        segs.append((start, len(energy_db)))

    out: list[BarkSegment] = []
    for s, e in segs:
        t0, t1 = s * hop / sr, (e * hop + size) / sr
        if out and t0 - out[-1].end < merge_gap:
            out[-1].end = t1
            out[-1].peak_db = max(out[-1].peak_db, float(energy_db[s:e].max()))
            continue
        out.append(BarkSegment(t0, t1, float(energy_db[s:e].max())))
    return [b for b in out if b.duration >= min_dur]


def estimate_f0_hnr(seg: np.ndarray, sr: int, fmin: float = 150.0, fmax: float = 2000.0) -> tuple[float, float]:
    """Autocorrelation pitch + Boersma-style HNR on the loudest 40 ms of a bark."""
    n = int(0.04 * sr)
    if len(seg) > n:
        e = np.convolve(seg**2, np.ones(n), mode="valid")
        k = int(np.argmax(e))
        seg = seg[k : k + n]
    seg = seg - seg.mean()
    seg = seg * np.hanning(len(seg))
    ac = np.correlate(seg, seg, mode="full")[len(seg) - 1 :]
    if ac[0] <= 0:
        return 0.0, 0.0
    ac = ac / ac[0]
    lo, hi = int(sr / fmax), min(int(sr / fmin), len(ac) - 1)
    if hi <= lo:
        return 0.0, 0.0
    # Take the shortest lag that is nearly as strong as the strongest: a high
    # bark also repeats every two periods, which reads as half the true pitch.
    window = ac[lo - 1 : hi + 1]
    mid = window[1:-1]
    peaks = np.flatnonzero((mid >= window[:-2]) & (mid > window[2:]) & (mid >= 0.85 * mid.max()))
    lag = lo + int(peaks[0] if len(peaks) else np.argmax(mid))
    r = float(np.clip(ac[lag], 1e-4, 0.9999))
    return sr / lag, 10 * np.log10(r / (1 - r))


def bout_prosody(x: np.ndarray, sr: int, segments: list[BarkSegment] | None = None) -> Prosody:
    segments = detect_barks(x, sr) if segments is None else segments
    if not segments:
        return Prosody(0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    f0s, hnrs = [], []
    for b in segments:
        f0, hnr = estimate_f0_hnr(x[int(b.start * sr) : int(b.end * sr)], sr)
        if f0 > 0:
            f0s.append(f0)
            hnrs.append(hnr)
    starts = np.array([b.start for b in segments])
    ibis = np.diff(starts) if len(starts) > 1 else np.array([0.0])
    span = max(segments[-1].end - segments[0].start, 1e-3)
    return Prosody(
        n_barks=len(segments),
        mean_f0_hz=float(np.mean(f0s)) if f0s else 0.0,
        f0_range_hz=float(np.ptp(f0s)) if f0s else 0.0,
        mean_hnr_db=float(np.mean(hnrs)) if hnrs else 0.0,
        mean_ibi_s=float(np.mean(ibis)),
        bark_rate_hz=len(segments) / span,
        mean_duration_s=float(np.mean([b.duration for b in segments])),
    )
