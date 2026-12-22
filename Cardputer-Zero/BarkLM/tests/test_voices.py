import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from barklm import voices
from barklm.config import Config
from tests.helpers import SR, bout, silence


def write(path, x, sr=SR):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())


class Phrases(unittest.TestCase):
    def test_every_pitch_volume_length_has_its_own_phrase_in_both_wordings(self):
        phrases = voices.load_phrases()
        self.assertEqual(27, len(phrases))
        self.assertEqual(set(voices.PHRASE_IDS), set(phrases))
        for wording in ("au", "nz", "uk", "fr", "pirate", "engineer", "cyber", "manager"):
            self.assertEqual(27, len({p[wording] for p in phrases.values()}))

    def test_new_zealand_wording_has_sweet_as_and_bro(self):
        text = " ".join(p["nz"].lower() for p in voices.load_phrases().values())
        self.assertGreaterEqual(text.count("sweet as"), 3)
        self.assertGreaterEqual(text.count("bro"), 3)

    def test_british_wording_is_very_british(self):
        text = " ".join(p["uk"].lower() for p in voices.load_phrases().values())
        for word in ("tea", "rather", "blimey"):
            self.assertIn(word, text)

    def test_french_wording_is_comedy_french(self):
        text = " ".join(p["fr"].lower() for p in voices.load_phrases().values())
        for word in ("zut", "ooh la la", "monsieur"):
            self.assertIn(word, text)

    def test_pirate_wording_is_piratical(self):
        text = " ".join(p["pirate"].lower() for p in voices.load_phrases().values())
        for word in ("arr", "matey", "ahoy"):
            self.assertIn(word, text)

    def test_engineer_wording_talks_signalling(self):
        text = " ".join(p["engineer"].lower() for p in voices.load_phrases().values())
        for word in ("interlocking", "points", "possession"):
            self.assertIn(word, text)

    def test_cyber_wording_talks_security(self):
        text = " ".join(p["cyber"].lower() for p in voices.load_phrases().values())
        for word in ("phishing", "patch", "firewall"):
            self.assertIn(word, text)

    def test_manager_wording_is_a_dog_running_projects(self):
        text = " ".join(p["manager"].lower() for p in voices.load_phrases().values())
        for word in ("walk", "ball", "sniff", "milestone", "stakeholder"):
            self.assertIn(word, text)

    def test_voice_decides_the_wording(self):
        phrases = voices.load_phrases()
        for voice in ("gruff", "normal", "high"):
            self.assertEqual(phrases["low-loud-long"]["au"], voices.phrase("low-loud-long", voice))
        self.assertEqual(phrases["low-loud-long"]["nz"], voices.phrase("low-loud-long", "kiwi"))
        self.assertEqual(phrases["low-loud-long"]["uk"], voices.phrase("low-loud-long", "british"))
        self.assertEqual(phrases["low-loud-long"]["fr"], voices.phrase("low-loud-long", "french"))
        self.assertEqual(phrases["low-loud-long"]["pirate"], voices.phrase("low-loud-long", "pirate"))
        self.assertEqual(phrases["low-loud-long"]["engineer"], voices.phrase("low-loud-long", "engineer"))
        self.assertEqual(phrases["low-loud-long"]["cyber"], voices.phrase("low-loud-long", "cyber"))
        self.assertEqual(phrases["low-loud-long"]["manager"], voices.phrase("low-loud-long", "manager"))


class Buckets(unittest.TestCase):
    def pid(self, **kw):
        x = bout([0.5], **kw)
        return voices.describe(x, SR, Config())

    def test_pitch(self):
        self.assertTrue(self.pid(f0=300).startswith("low-"))
        self.assertTrue(self.pid(f0=700).startswith("mid-"))
        self.assertTrue(self.pid(f0=1400).startswith("high-"))

    def test_volume(self):
        self.assertIn("-quiet-", self.pid(amp=0.04))
        self.assertIn("-normal-", self.pid(amp=0.2))
        self.assertIn("-loud-", self.pid(amp=0.8))

    def test_length(self):
        self.assertTrue(self.pid(length=0.08).endswith("-short"))
        self.assertTrue(self.pid(length=0.25).endswith("-medium"))
        self.assertTrue(self.pid(length=0.6).endswith("-long"))


class Sounds(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_your_own_recording_replaces_the_shipped_one(self):
        for root in ("data", "app"):
            (self.dir / root / "gruff").mkdir(parents=True)
            write(self.dir / root / "gruff" / "low-loud-long.wav", silence(0.1))
        roots = [self.dir / "data", self.dir / "app"]
        self.assertEqual(roots[0] / "gruff" / "low-loud-long.wav",
                         voices.find_clip(roots, "gruff", "low-loud-long"))
        self.assertIsNone(voices.find_clip(roots, "kiwi", "low-loud-long"))

    def test_player_stops_the_previous_sound(self):
        player = voices.Player(command=lambda path: [sys.executable, "-I", "-c", "import time; time.sleep(30)"])
        self.assertTrue(player.play("a.wav"))
        first = player.proc
        player.play("b.wav")
        self.assertIsNotNone(first.poll())
        second = player.proc
        player.stop()
        self.assertIsNotNone(second.poll())

    def test_missing_aplay_is_not_a_crash(self):
        self.assertFalse(voices.Player(command=lambda p: ["no-such-aplay"]).play("a.wav"))

    def test_one_long_reading_is_split_at_the_pauses(self):
        take = np.concatenate([silence(1.0)] + [np.concatenate(
            [bout([0.0], seconds=0.5), silence(0.2), bout([0.0], seconds=0.4), silence(1.5)])
            for _ in range(27)])
        write(self.dir / "take.wav", take)
        voices.split_take(self.dir / "take.wav", self.dir / "out")
        self.assertEqual({f"{p}.wav" for p in voices.PHRASE_IDS},
                         {p.name for p in (self.dir / "out").iterdir()})

    def test_split_refuses_the_wrong_number_of_lines(self):
        write(self.dir / "take.wav", bout([0.5]))
        with self.assertRaisesRegex(ValueError, "found 1"):
            voices.split_take(self.dir / "take.wav", self.dir / "out")

    def test_gruff_is_deeper_and_longer_than_the_source(self):
        (self.dir / "normal").mkdir()
        write(self.dir / "normal" / "low-loud-long.wav", bout([0.0], seconds=1.0, f0=400))
        voices.derive(self.dir)
        lengths = {}
        for voice in ("normal", "gruff", "high"):
            with wave.open(str(self.dir / voice / "low-loud-long.wav")) as w:
                lengths[voice] = w.getnframes()
        self.assertGreater(lengths["gruff"], lengths["normal"])
        self.assertLess(lengths["high"], lengths["normal"])

class Shipped(unittest.TestCase):
    def test_every_voice_ships_all_27_sound_files(self):
        for voice in voices.VOICES:
            for phrase_id in voices.PHRASE_IDS:
                with self.subTest(voice=voice, phrase=phrase_id):
                    with wave.open(str(voices.SHIPPED / voice / f"{phrase_id}.wav")) as w:
                        self.assertEqual(2, w.getsampwidth())
                        self.assertGreater(w.getnframes() / w.getframerate(), 0.3)


if __name__ == "__main__":
    unittest.main()
