import csv
import tempfile
import unittest
import wave
from pathlib import Path

from barklm.store import Store
from tests.helpers import SR, bout


def result(intent="play", uncertain=False, confidence=0.8):
    return {"intent": intent, "confidence": confidence, "uncertain": uncertain,
            "phrase": "Let's play!", "features": [0.5] * 5, "no_bark": False}


class StoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(tmp.name)

    def test_saves_clip_as_wav_with_its_result(self):
        rec_id = self.store.save(bout([0.5]), SR, result())
        (rec,) = self.store.records()
        self.assertEqual(rec_id, rec["id"])
        with wave.open(str(Path(self.store.root) / rec["clip"])) as w:
            self.assertEqual((SR, 1, 2 * SR), (w.getframerate(), w.getnchannels(), w.getnframes()))

    def test_ids_are_unique(self):
        ids = {self.store.save(bout([0.5]), SR, result()) for _ in range(5)}
        self.assertEqual(5, len(ids))

    def test_mark_does_not_overwrite_the_guess_and_latest_mark_wins(self):
        rec_id = self.store.save(bout([0.5]), SR, result("play"))
        self.store.mark(rec_id, "alert")
        self.store.mark(rec_id, "hunger")
        (rec,) = self.store.records()
        self.assertEqual(("play", "hunger"), (rec["intent"], rec["label"]))
        self.assertEqual([([0.5] * 5, "hunger")], self.store.labelled())

    def test_a_half_written_line_is_skipped(self):
        self.store.save(bout([0.5]), SR, result())
        with open(Path(self.store.root) / "results.jsonl", "a", encoding="utf-8") as fh:
            fh.write('{"type": "resu')
        self.assertEqual(1, len(self.store.records()))
        self.store.save(bout([0.5]), SR, result())
        self.assertEqual(2, len(self.store.records()))

    def test_accuracy_counts_not_sure_separately(self):
        for guess, unsure, label in [("play", False, "play"), ("play", False, "alert"),
                                     ("alert", True, "alert"), ("play", False, None),
                                     ("play", False, "not_a_bark")]:
            rec_id = self.store.save(bout([0.5]), SR, result(guess, unsure))
            if label:
                self.store.mark(rec_id, label)
        s = self.store.summary()
        self.assertEqual((5, 4, 1, 2, 1, 1),
                         (s["total"], s["marked"], s["right"], s["wrong"], s["not_sure"], s["not_a_bark"]))

    def test_csv_export_has_one_row_per_clip(self):
        self.store.mark(self.store.save(bout([0.5]), SR, result()), "play")
        path = self.store.export_csv()
        with open(path, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(("play", "play"), (rows[0]["intent"], rows[0]["label"]))


if __name__ == "__main__":
    unittest.main()
