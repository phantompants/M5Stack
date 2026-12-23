import tempfile
import unittest
from unittest import mock
from pathlib import Path

from barklm.app import App
from barklm.config import Config
from barklm.recorder import MicError
from barklm.store import Store
from barklm.voices import PHRASE_IDS, VOICES, phrase
from tests.helpers import SR, bout, chunks, silence


class FakeMic:
    def __init__(self, audio, log):
        self.it, self.log = chunks(audio), log

    def __enter__(self):
        self.log.append("mic open")
        return self

    def __exit__(self, *exc):
        self.log.append("mic closed")

    def read(self):
        return next(self.it, silence(0.1))


class FakePlayer:
    def __init__(self, log):
        self.log = log

    def play(self, path):
        self.log.append(f"play {path.parent.name}/{path.stem}")
        return True

    def stop(self):
        self.log.append("player stopped")


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.log, self.keys = [], []
        self.audio = bout([0.3, 0.55, 0.8, 1.05], f0=300, harsh=0.6)
        self.cfg = Config(data_dir=tmp.name, listen_seconds=3.0)
        for voice in VOICES:
            folder = Path(tmp.name) / "voices" / voice
            folder.mkdir(parents=True)
            for pid in PHRASE_IDS:
                (folder / f"{pid}.wav").touch()
        self.app = self.make()

    def make(self, mic=None):
        return App(self.cfg, Store(self.cfg.data_dir),
                   mic_factory=mic or (lambda: FakeMic(self.audio, self.log)),
                   show=lambda state: self.log.append("show " + state.screen),
                   poll_keys=lambda: [self.keys.pop(0)] if self.keys else [],
                   player=FakePlayer(self.log))

    def plays(self):
        return [line for line in self.log if line.startswith("play ")]


class Listening(Base):
    def test_microphone_is_not_opened_until_a_key_press(self):
        self.app.handle("KEY_Y")
        self.assertNotIn("mic open", self.log)

    def test_recording_screen_is_shown_before_the_mic_opens(self):
        self.app.handle("KEY_SPACE")
        self.assertLess(self.log.index("show recording"), self.log.index("mic open"))
        self.assertIn("mic closed", self.log)

    def test_result_is_shown_and_saved(self):
        self.app.handle("KEY_SPACE")
        self.assertEqual("result", self.app.state.screen)
        (rec,) = self.app.store.records()
        self.assertEqual(rec["intent"], self.app.state.intent)

    def test_no_bark_message_and_nothing_saved(self):
        self.audio = silence(4.0)
        self.app.handle("KEY_ENTER")
        self.assertEqual("no_bark", self.app.state.screen)
        self.assertEqual([], self.app.store.records())

    def test_key_click_at_the_start_is_not_a_bark(self):
        self.audio = bout([0.05], seconds=4.0, f0=1200)
        self.app.handle("KEY_SPACE")
        self.assertEqual("no_bark", self.app.state.screen)

    def test_escape_cancels_and_saves_nothing(self):
        self.keys = ["KEY_ESC"]
        self.app.handle("KEY_SPACE")
        self.assertEqual("ready", self.app.state.screen)
        self.assertEqual([], self.app.store.records())
        self.assertTrue(self.app.running)

    def test_mic_failure_is_shown(self):
        def broken():
            raise MicError("audio open error: busy")
        app = self.make(mic=broken)
        app.handle("KEY_SPACE")
        self.assertEqual("error", app.state.screen)
        self.assertIn("busy", app.state.message)

    def test_below_threshold_shows_not_sure(self):
        self.cfg.min_confidence = 1.01
        self.app.handle("KEY_SPACE")
        self.assertTrue(self.app.state.uncertain)


class Speaking(Base):
    def test_phrase_matching_the_sound_is_shown_and_spoken(self):
        self.app.handle("KEY_SPACE")
        s = self.app.state
        self.assertEqual(phrase(s.sound, "normal"), s.phrase)
        self.assertEqual([f"play normal/{s.sound}"], self.plays())
        self.assertEqual(s.sound, self.app.store.records()[0]["sound"])

    def test_speaker_is_stopped_before_the_mic_opens(self):
        self.app.handle("KEY_SPACE")
        self.assertLess(self.log.index("player stopped"), self.log.index("mic open"))
        self.assertLess(self.log.index("mic closed"), self.log.index(self.plays()[0]))

    def test_v_changes_voice_wording_and_speaks_it(self):
        self.app.handle("KEY_SPACE")
        sound = self.app.state.sound
        for voice in ("high", "kiwi", "gruff", "british", "french", "pirate", "engineer", "cyber", "manager", "normal"):
            self.app.handle("KEY_V")
            self.assertEqual((voice, phrase(sound, voice)), (self.app.state.voice, self.app.state.phrase))
            self.assertEqual(f"play {voice}/{sound}", self.plays()[-1])

    def test_chosen_voice_is_remembered(self):
        self.app.handle("KEY_V")
        self.assertEqual("high", self.make().state.voice)

    def test_r_replays(self):
        self.app.handle("KEY_SPACE")
        self.app.handle("KEY_R")
        self.assertEqual(2, len(self.plays()))

    def test_missing_sound_file_is_said_on_screen(self):
        for f in (Path(self.cfg.data_dir) / "voices" / "normal").iterdir():
            f.unlink()
        with mock.patch("barklm.app.SHIPPED", Path(self.cfg.data_dir) / "nothing-shipped"):
            self.app.handle("KEY_SPACE")
        self.assertEqual([], self.plays())
        self.assertIn("No sound file", self.app.state.message)


class Marking(Base):
    def setUp(self):
        super().setUp()
        self.app.handle("KEY_SPACE")

    def label(self):
        return self.app.store.records()[0].get("label")

    def test_y_marks_the_guess_right(self):
        self.app.handle("KEY_Y")
        self.assertEqual(self.app.state.intent, self.label())

    def test_n_then_number_records_the_correct_intent(self):
        self.app.handle("KEY_N")
        self.assertEqual("pick", self.app.state.screen)
        self.app.handle("KEY_4")
        self.assertEqual("hunger", self.label())
        self.assertEqual("result", self.app.state.screen)

    def test_zero_means_not_a_bark(self):
        self.app.handle("KEY_N")
        self.app.handle("KEY_0")
        self.assertEqual("not_a_bark", self.label())

    def test_escape_leaves_the_picker_without_marking(self):
        self.app.handle("KEY_N")
        self.app.handle("KEY_ESC")
        self.assertIsNone(self.label())
        self.assertTrue(self.app.running)

    def test_y_is_ignored_when_not_sure(self):
        self.app.state.uncertain = True
        self.app.handle("KEY_Y")
        self.assertIsNone(self.label())

    def test_number_keys_work_directly_when_not_sure(self):
        self.app.state.uncertain = True
        self.app.handle("KEY_2")
        self.assertEqual("play", self.label())

    def test_escape_on_result_quits(self):
        self.app.handle("KEY_ESC")
        self.assertFalse(self.app.running)


if __name__ == "__main__":
    unittest.main()
