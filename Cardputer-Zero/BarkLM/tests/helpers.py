"""Made-up audio for tests. These are synthetic tone bursts, not dog recordings."""

import numpy as np

SR = 16000


def silence(seconds, noise=0.0005, seed=0):
    rng = np.random.default_rng(seed)
    return (noise * rng.standard_normal(int(SR * seconds))).astype(np.float32)


def burst(seconds=0.15, f0=500.0, amp=0.5, harsh=0.0, seed=1):
    t = np.arange(int(SR * seconds)) / SR
    tone = np.sin(2 * np.pi * f0 * t) + 0.4 * np.sin(4 * np.pi * f0 * t)
    noise = np.random.default_rng(seed).standard_normal(len(t))
    x = (1 - harsh) * tone / 1.4 + harsh * noise * 0.5
    return (amp * x * np.hanning(len(t)) ** 0.3).astype(np.float32)


def bout(starts, seconds=2.0, length=0.15, **kw):
    x = silence(seconds)
    for s in starts:
        b = burst(seconds=length, **kw)
        i = int(s * SR)
        n = min(len(b), len(x) - i)
        x[i:i + n] += b[:n]
    return x


def chunks(x, size=SR // 10):
    for i in range(0, len(x), size):
        yield x[i:i + size]
