import unittest

import numpy as np

from barklm.classify import INTENTS, NOT_A_BARK, classify, features
from tests.helpers import SR, bout

HARSH_FAST = dict(starts=[0.1, 0.35, 0.6, 0.85, 1.1, 1.35], f0=300, harsh=0.6, seconds=2.0)
HIGH_SINGLE = dict(starts=[0.5], f0=1500, seconds=2.0, harsh=0.0)


def clip(spec, **override):
    spec = {**spec, **override}
    return bout(spec.pop("starts"), **spec)


def vec(x):
    return features(x, SR)


class Rules(unittest.TestCase):
    def test_probabilities_are_a_distribution_over_all_intents(self):
        r = classify(clip(HARSH_FAST), SR, [])
        self.assertEqual(len(INTENTS), len(r.probs))
        self.assertAlmostEqual(1.0, sum(r.probs), places=5)
        self.assertTrue(0 <= r.arousal <= 1 and -1 <= r.valence <= 1)

    def test_fast_low_harsh_bout_leans_to_alert(self):
        r = classify(clip(HARSH_FAST), SR, [])
        self.assertEqual("alert", INTENTS[int(np.argmax(r.probs))])

    def test_fast_bout_is_more_aroused_than_single_bark(self):
        fast = classify(clip(HARSH_FAST), SR, [])
        single = classify(bout([0.5], f0=300), SR, [])
        self.assertGreater(fast.arousal, single.arousal)


class Learning(unittest.TestCase):
    def test_owner_labels_change_the_answer_for_similar_barks(self):
        x = clip(HARSH_FAST)
        labelled = [(vec(clip(HARSH_FAST, f0=f)), "hunger")
                    for f in (290, 295, 300, 305, 310) for _ in range(3)]
        r = classify(x, SR, labelled)
        self.assertEqual("hunger", INTENTS[int(np.argmax(r.probs))])
        self.assertGreater(r.learned_weight, 0.3)

    def test_fewer_than_five_labels_of_an_intent_are_ignored(self):
        x = clip(HARSH_FAST)
        r = classify(x, SR, [(vec(x), "hunger")] * 4)
        self.assertEqual(0.0, r.learned_weight)

    def test_labels_from_very_different_sounds_have_little_effect(self):
        far = [(vec(clip(HIGH_SINGLE)), "pain")] * 20
        r = classify(clip(HARSH_FAST), SR, far)
        self.assertLess(r.learned_weight, 0.05)

    def test_sounds_marked_not_a_bark_are_rejected(self):
        x = clip(HIGH_SINGLE)
        r = classify(x, SR, [(vec(x), NOT_A_BARK)] * 15)
        self.assertTrue(r.rejected)


if __name__ == "__main__":
    unittest.main()
