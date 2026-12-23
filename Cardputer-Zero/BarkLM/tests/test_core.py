import unittest

import numpy as np

from barklm.decoder import decode, load_lexicon
from barklm.detector import bout_prosody, detect_barks
from barklm.streaming import BarkListener
from tests.helpers import SR, bout, chunks, silence

INTENTS = ["alert", "play", "attention", "hunger", "outside", "anxiety", "greeting", "pain"]


class Detector(unittest.TestCase):
    def test_finds_each_burst(self):
        segs = detect_barks(bout([0.3, 0.9, 1.5]), SR)
        self.assertEqual(3, len(segs))
        self.assertAlmostEqual(0.3, segs[0].start, delta=0.05)

    def test_silence_has_no_bark(self):
        self.assertEqual([], detect_barks(silence(2.0), SR))

    def test_pitch_is_measured(self):
        self.assertAlmostEqual(500, bout_prosody(bout([0.5], f0=500), SR).mean_f0_hz, delta=25)


class Listener(unittest.TestCase):
    def listen(self, x, **kw):
        listener = BarkListener(SR, **kw)
        for c in chunks(x):
            clip = listener.push(c)
            if clip is not None:
                return clip
        return listener.flush()

    def test_returns_fixed_length_clip_around_the_bark(self):
        clip = self.listen(bout([2.0], seconds=5.0))
        self.assertEqual(2 * SR, len(clip))
        self.assertAlmostEqual(0.1, detect_barks(clip, SR)[0].start, delta=0.06)

    def test_keeps_the_first_bark_of_a_bout(self):
        clip = self.listen(bout([1.0, 1.5], seconds=5.0))
        self.assertEqual(2, len(detect_barks(clip, SR)))

    def test_bark_cut_off_by_timeout_is_still_returned(self):
        self.assertIsNotNone(self.listen(bout([1.5], seconds=1.8)))

    def test_no_bark_returns_none(self):
        self.assertIsNone(self.listen(silence(5.0)))


class Decoder(unittest.TestCase):
    def test_confident_result_uses_lexicon_phrase(self):
        probs = np.eye(8)[1] * 0.93 + 0.01
        t = decode(probs, INTENTS, arousal=0.9, valence=0.5, key="k")
        self.assertEqual("play", t.intent)
        self.assertFalse(t.uncertain)
        self.assertIn(t.text, load_lexicon()["play"]["urgent"])

    def test_below_threshold_is_not_sure(self):
        probs = [0.44, 0.40, 0.04, 0.04, 0.02, 0.02, 0.02, 0.02]
        t = decode(probs, INTENTS, arousal=0.5, valence=0.0)
        self.assertTrue(t.uncertain)
        self.assertIn("alert", t.text)


if __name__ == "__main__":
    unittest.main()
