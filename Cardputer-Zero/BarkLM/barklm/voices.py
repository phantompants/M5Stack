"""Phrases for each kind of bark, the ten voices, and their sound files.

Sound files are voices/<voice>/<pitch>-<volume>-<length>.wav. Files under the
data folder are used ahead of the ones installed with the app.
"""

from __future__ import annotations

import subprocess
import wave
from functools import lru_cache
from itertools import product
from pathlib import Path

import numpy as np
import yaml

from .detector import bout_prosody, detect_barks

VOICES = ("normal", "high", "kiwi", "gruff", "british", "french", "pirate", "engineer", "cyber", "manager")  # the order V steps through
VOICE_NAMES = {"gruff": "Gruff Aussie", "normal": "Aussie", "high": "High Aussie", "kiwi": "Kiwi", "british": "Posh Brit", "french": "French", "pirate": "Pirate", "engineer": "Signal Eng", "cyber": "Cyber Eng", "manager": "Proj Manager"}
PITCHES, VOLUMES, LENGTHS = ("low", "mid", "high"), ("quiet", "normal", "loud"), ("short", "medium", "long")
PHRASE_IDS = tuple("-".join(p) for p in product(PITCHES, VOLUMES, LENGTHS))
SHIPPED = Path(__file__).resolve().parent.parent / "voices"
_WORDINGS = {"kiwi": "nz", "british": "uk", "french": "fr", "pirate": "pirate", "engineer": "engineer", "cyber": "cyber", "manager": "manager"}  # every other voice reads "au"
_SHIFTS = {"gruff": 0.82, "high": 1.3}  # playback speed used by derive()


@lru_cache(maxsize=1)
def load_phrases() -> dict:
    return yaml.safe_load(Path(__file__).with_name("phrases.yaml").read_text(encoding="utf-8"))


def phrase(phrase_id: str, voice: str) -> str:
    return load_phrases()[phrase_id][_WORDINGS.get(voice, "au")]


def _band(value: float, names: tuple, low: float, high: float) -> str:
    return names[0] if value < low else names[2] if value > high else names[1]


def describe(x: np.ndarray, sr: int, cfg) -> str:
    """The phrase id for a clip that contains at least one bark."""
    segs = detect_barks(x, sr, **cfg.detector_args())
    p = bout_prosody(x, sr, segs)
    loudest = max((s.peak_db for s in segs), default=-100.0)
    pitch = _band(p.mean_f0_hz or cfg.pitch_low_hz, PITCHES, cfg.pitch_low_hz, cfg.pitch_high_hz)
    volume = _band(loudest, VOLUMES, cfg.quiet_db, cfg.loud_db)
    length = _band(p.mean_duration_s, LENGTHS, cfg.short_s, cfg.long_s)
    return f"{pitch}-{volume}-{length}"


def find_clip(roots: list, voice: str, phrase_id: str) -> Path | None:
    for root in roots:
        path = Path(root) / voice / f"{phrase_id}.wav"
        if path.is_file():
            return path
    return None


class Player:
    """Plays one sound at a time through ALSA's aplay, without blocking."""

    def __init__(self, command=lambda path: ["aplay", "-q", str(path)]):
        self.command, self.proc = command, None

    def play(self, path) -> bool:
        self.stop()
        try:
            self.proc = subprocess.Popen(self.command(path), stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL)
        except OSError:
            return False
        return True

    def stop(self) -> None:
        if self.proc is not None:
            self.proc.kill()
            self.proc.wait()
            self.proc = None


def _read(path) -> tuple:
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError(f"{path}: need a 16-bit WAV")
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        x = data.reshape(-1, w.getnchannels()).mean(axis=1).astype(np.float32) / 32768.0
        return x, w.getframerate()


def _write(path: Path, x: np.ndarray, sr: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def split_take(take, out_dir, pause_s: float = 0.8) -> None:
    """Cut one reading of all 27 lines, in order, into 27 files.

    Leave at least pause_s of quiet between lines, and less than that inside one.
    """
    x, sr = _read(take)
    hop = sr // 100
    level = np.array([np.abs(x[i:i + hop]).max() for i in range(0, len(x), hop)])
    loud = np.flatnonzero(level > max(0.02, 0.05 * level.max(initial=0)))
    parts = np.split(loud, np.flatnonzero(np.diff(loud) > pause_s * 100) + 1) if len(loud) else []
    if len(parts) != len(PHRASE_IDS):
        raise ValueError(f"expected {len(PHRASE_IDS)} lines, found {len(parts)}: check the pauses")
    for phrase_id, part in zip(PHRASE_IDS, parts):
        clip = x[max(0, part[0] - 8) * hop:(part[-1] + 15) * hop]
        _write(Path(out_dir) / f"{phrase_id}.wav", clip, sr)


def derive(root) -> None:
    """Make gruff (slower, deeper) and high (faster) versions of the normal voice."""
    for source in sorted((Path(root) / "normal").glob("*.wav")):
        x, sr = _read(source)
        for voice, speed in _SHIFTS.items():
            y = np.interp(np.arange(0, len(x) - 1, speed), np.arange(len(x)), x)
            _write(Path(root) / voice / source.name, y, sr)
