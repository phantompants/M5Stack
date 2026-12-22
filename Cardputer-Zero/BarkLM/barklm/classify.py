"""Guess an intent from how a bark sounds, and learn from the owner's marks.

Original to this port (BarkLM's own model needs PyTorch and trained weights).
NOTHING HERE HAS BEEN VALIDATED. The fixed rules are loose readings of published
findings (disturbance barks tend to be low, harsh and rapid; isolation barks
higher, more tonal and spaced out). The rules for attention, hunger, outside,
greeting and pain are guesses. "confidence" is a score, not a probability that
the answer is right.

Learning: once an intent has MIN_LABELS marked clips, the nearest marked clips
are blended with the rules. The blend fades out for sounds unlike anything
marked so far.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import numpy as np

from .detector import bout_prosody, detect_barks

INTENTS = ["alert", "play", "attention", "hunger", "outside", "anxiety", "greeting", "pain"]
NOT_A_BARK = "not_a_bark"
RULES_VERSION = 1

# (pitch, tonality, pace, count, length), each 0..1
_PROTOTYPES = {
    "alert":     (0.30, 0.25, 0.85, 0.85, 0.25),
    "play":      (0.65, 0.65, 0.65, 0.55, 0.20),
    "attention": (0.50, 0.55, 0.35, 0.45, 0.25),
    "hunger":    (0.45, 0.55, 0.50, 0.60, 0.40),
    "outside":   (0.60, 0.60, 0.25, 0.30, 0.30),
    "anxiety":   (0.75, 0.85, 0.15, 0.30, 0.60),
    "greeting":  (0.65, 0.60, 0.75, 0.40, 0.20),
    "pain":      (0.90, 0.85, 0.00, 0.15, 0.80),
}
_WEIGHTS = np.array([1.2, 1.0, 1.0, 0.8, 0.6])
_PRIORS = np.array([1.2, 1.0, 1.0, 0.8, 0.8, 0.9, 0.9, 0.5])  # pain: rarely claim it
_TEMPERATURE = 0.08
_VALENCE = np.array([-0.3, 0.8, 0.2, 0.1, 0.3, -0.7, 0.7, -0.9])

MIN_LABELS = 5
NEIGHBOURS = 7


@dataclass
class Result:
    probs: list
    arousal: float
    valence: float
    features: list
    prosody: dict
    learned_weight: float = 0.0
    rejected: bool = False


def _unit(v: float) -> float:
    return float(np.clip(v, 0.0, 1.0))


def _measure(x: np.ndarray, sr: int, detector_args: dict):
    segs = detect_barks(x, sr, **detector_args)
    p = bout_prosody(x, sr, segs)
    pitch = _unit(np.log(max(p.mean_f0_hz, 150.0) / 150.0) / np.log(2000.0 / 150.0))
    tonal = _unit((p.mean_hnr_db + 5.0) / 25.0)
    pace = _unit(1.0 - (p.mean_ibi_s - 0.15) / 1.0) if p.n_barks > 1 else 0.0
    count = _unit(p.n_barks / 6.0)
    length = _unit((p.mean_duration_s - 0.05) / 0.55)
    return segs, p, np.array([pitch, tonal, pace, count, length])


def features(x: np.ndarray, sr: int, **detector_args) -> list:
    return [round(float(v), 4) for v in _measure(x, sr, detector_args)[2]]


def _rules(f: np.ndarray) -> np.ndarray:
    protos = np.array([_PROTOTYPES[k] for k in INTENTS])
    logits = -((protos - f) ** 2 @ _WEIGHTS) / _TEMPERATURE + np.log(_PRIORS)
    e = np.exp(logits - logits.max())
    return e / e.sum()


def _learned(f: np.ndarray, labelled: list):
    """(probabilities over INTENTS + not-a-bark, weight to give them)."""
    classes = INTENTS + [NOT_A_BARK]
    counts = Counter(label for _, label in labelled)
    usable = [(np.asarray(v, dtype=float), lab) for v, lab in labelled
              if lab in classes and counts[lab] >= MIN_LABELS]
    probs = np.zeros(len(classes))
    if not usable:
        return probs, 0.0
    near = sorted((float(np.linalg.norm(v - f)), lab) for v, lab in usable)[:NEIGHBOURS]
    for dist, lab in near:
        probs[classes.index(lab)] += 1.0 / (dist + 0.05)
    closeness = np.exp(-((near[0][0] / 0.25) ** 2))
    weight = 0.8 * len(usable) / (len(usable) + 5) * closeness
    return probs / probs.sum(), float(weight)


def classify(x: np.ndarray, sr: int, labelled: list, **detector_args) -> Result:
    """labelled: [(feature vector, correct intent or NOT_A_BARK), ...]."""
    segs, pros, f = _measure(x, sr, detector_args)
    vector = [round(float(v), 4) for v in f]
    if not segs:
        return Result([0.0] * len(INTENTS), 0.0, 0.0, vector, pros.to_dict(), rejected=True)
    learned, w = _learned(f, labelled)
    probs = (1.0 - w) * _rules(f) + w * learned[:-1]
    rejected = bool(w * learned[-1] > probs.max())
    loud = _unit((max(s.peak_db for s in segs) + 40.0) / 34.0)
    arousal = _unit(0.35 * f[2] + 0.25 * f[3] + 0.25 * f[0] + 0.15 * loud)
    valence = float(np.clip(probs @ _VALENCE / max(probs.sum(), 1e-9), -1, 1))
    return Result([float(p) for p in probs], arousal, valence, vector, pros.to_dict(), w, rejected)
