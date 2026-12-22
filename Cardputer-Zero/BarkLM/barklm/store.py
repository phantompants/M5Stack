"""Clips, results and marks, kept on the device only.

results.jsonl is append-only: one line per result and one per mark, so the
original guess is never overwritten.
"""

from __future__ import annotations

import csv
import json
import wave
from datetime import datetime
from pathlib import Path

import numpy as np


class Store:
    def __init__(self, data_dir: str):
        self.root = Path(data_dir).expanduser()
        self.log = self.root / "results.jsonl"

    def save(self, clip: np.ndarray, sr: int, result: dict) -> str:
        (self.root / "clips").mkdir(parents=True, exist_ok=True)
        now = datetime.now()
        stem = now.strftime("%Y%m%d-%H%M%S-%f")
        rec_id, n = stem, 1
        while (self.root / "clips" / f"{rec_id}.wav").exists():
            rec_id, n = f"{stem}-{n}", n + 1
        pcm = (np.clip(clip, -1.0, 1.0) * 32767).astype("<i2")
        with wave.open(str(self.root / "clips" / f"{rec_id}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(pcm.tobytes())
        self._append({"type": "result", "id": rec_id, "time": now.isoformat(timespec="seconds"),
                      "clip": f"clips/{rec_id}.wav", **result})
        return rec_id

    def mark(self, rec_id: str, label: str) -> None:
        self._append({"type": "mark", "id": rec_id, "label": label,
                      "time": datetime.now().isoformat(timespec="seconds")})

    def _append(self, entry: dict) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        with open(self.log, "a+b") as fh:
            # start on a new line if a power cut left half a line behind
            if fh.tell():
                fh.seek(-1, 2)
                if fh.read(1) != b"\n":
                    fh.write(b"\n")
            fh.write((json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8"))

    def records(self) -> list:
        if not self.log.exists():
            return []
        out: dict = {}
        with open(self.log, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    entry = json.loads(line)
                    kind, rec_id = entry.pop("type"), entry["id"]
                except (ValueError, KeyError, AttributeError, TypeError):
                    continue
                if kind == "result":
                    out[rec_id] = entry
                elif kind == "mark" and rec_id in out:
                    out[rec_id]["label"] = entry.get("label")
        return list(out.values())

    def labelled(self) -> list:
        """(features, correct answer) for every marked clip, for learning."""
        return [(r["features"], r["label"]) for r in self.records() if r.get("label") and r.get("features")]

    def summary(self) -> dict:
        recs = self.records()
        marked = [r for r in recs if r.get("label")]
        sure = [r for r in marked if not r.get("uncertain")]
        right = sum(r["label"] == r["intent"] for r in sure)
        by_intent: dict = {}
        for r in sure:
            hit, n = by_intent.get(r["intent"], (0, 0))
            by_intent[r["intent"]] = (hit + (r["label"] == r["intent"]), n + 1)
        return {"total": len(recs), "marked": len(marked), "right": right, "wrong": len(sure) - right,
                "not_sure": len(marked) - len(sure),
                "not_a_bark": sum(r["label"] == "not_a_bark" for r in marked), "by_intent": by_intent}

    def export_csv(self) -> Path:
        cols = ["id", "time", "clip", "intent", "confidence", "uncertain", "phrase", "label",
                "learned_weight", "rules_version"]
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / "results.csv"
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, cols, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(self.records())
        return path
