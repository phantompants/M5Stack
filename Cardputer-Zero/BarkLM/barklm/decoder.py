"""Station 05 — posterior → phrase.

BarkLM does not pretend dogs speak words. It predicts a calibrated distribution
over communicative intents plus arousal/valence, then renders the most likely
intent as a short human sentence whose intensity follows arousal. When the model
is not confident it says so instead of inventing a sentence.

From GudevPatrik/BarkLM barklm/translate/decoder.py at 2b1b0fd (MIT). Changes:
the lexicon is loaded from this folder and the default engine name is "rules".
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml


@lru_cache(maxsize=1)
def load_lexicon() -> dict:
    text = Path(__file__).with_name("lexicon.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(text)


@dataclass
class Translation:
    text: str
    intent: str
    confidence: float
    arousal: float
    valence: float
    tier: str
    emoji: str
    top: list[tuple[str, float]] = field(default_factory=list)
    prosody: dict | None = None
    uncertain: bool = False
    engine: str = "rules"
    cues: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["top"] = [{"intent": k, "p": round(v, 4)} for k, v in self.top]
        return d

    def __str__(self) -> str:
        return (f"{self.emoji}  {self.text}   [{self.intent} · p={self.confidence:.2f} · "
                f"arousal={self.arousal:.2f} · {self.engine}]")


def tier_for(arousal: float) -> str:
    return "calm" if arousal < 0.45 else ("engaged" if arousal < 0.75 else "urgent")


def _pick(options: list[str], key: str) -> str:
    h = int(hashlib.sha1(key.encode()).hexdigest(), 16)
    return options[h % len(options)]


def decode(
    probs: np.ndarray,
    intents: list[str],
    arousal: float,
    valence: float,
    min_confidence: float = 0.45,
    key: str = "",
    prosody: dict | None = None,
) -> Translation:
    lex = load_lexicon()
    probs = np.asarray(probs, dtype=np.float64)
    order = np.argsort(-probs)
    top = [(intents[i], float(probs[i])) for i in order[:3]]
    best, conf = top[0]
    tier = tier_for(arousal)

    if conf < min_confidence and len(top) > 1:
        names = lex["_names"]
        text = _pick(lex["_uncertain"]["text"], key).format(a=names[top[0][0]], b=names[top[1][0]])
        return Translation(text, best, conf, arousal, valence, tier, lex["_uncertain"]["emoji"], top,
                           prosody, uncertain=True)

    entry = lex[best]
    text = _pick(entry[tier], key + best + tier)
    return Translation(text, best, conf, arousal, valence, tier, entry["emoji"], top, prosody)
