import contextlib
import io
import tempfile
import unittest
import wave
from pathlib import Path

from barklm import cli, config
from barklm.app import State
from tests.helpers import SR, bout

try:
    from barklm import ui
except ImportError:  # Pillow is only needed for drawing
    ui = None

SCREENS = [State(), State(screen="recording", level=0.6, elapsed=2.0),
           State(screen="result", intent="play", confidence=0.71, sound="high-loud-short", phrase="Crikey!"),
           State(screen="result", intent="pain", confidence=0.3, uncertain=True, sound="high-quiet-long",
                 voice="kiwi", phrase="Could use a cuddle, not gonna lie."),
           State(screen="pick"), State(screen="no_bark"),
           State(screen="error", message="Microphone: default: audio open error: Device or resource busy " * 3)]


@unittest.skipIf(ui is None, "Pillow not installed")
class Screens(unittest.TestCase):
    def test_every_screen_is_drawn_at_lcd_size_and_looks_different(self):
        images = [ui.render(s) for s in SCREENS]
        self.assertEqual({(320, 170)}, {i.size for i in images})
        self.assertEqual(len(images), len({i.tobytes() for i in images}))

    def test_recording_screen_has_a_red_indicator(self):
        colours = {c for _, c in ui.render(SCREENS[1]).getcolors(100000)}
        self.assertIn(ui.RED, colours)
        self.assertNotIn(ui.RED, {c for _, c in ui.render(SCREENS[0]).getcolors(100000)})

    def test_long_text_is_wrapped_to_the_screen(self):
        font = ui.font(14)
        lines = ui.wrap("word " * 60, font, 300, max_lines=3)
        self.assertEqual(3, len(lines))
        self.assertTrue(all(font.getlength(line) <= 300 for line in lines))
        self.assertTrue(lines[-1].endswith("…"))


class Settings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "c.ini"

    def test_example_file_matches_the_defaults(self):
        example = Path(__file__).resolve().parent.parent / "config.example.ini"
        self.assertEqual(config.Config(), config.load(str(example)))

    def test_unknown_setting_is_rejected(self):
        self.path.write_text("[barklm]\nmin_confidance = 0.5\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "min_confidance"):
            config.load(str(self.path))

    def test_device_list_keeps_alsa_commas(self):
        self.assertEqual(["default", "plughw:CARD=ES8389", "plughw:0,0"], config.Config().devices())


class CommandLine(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def wav(self, audio, sr=SR):
        path = self.dir / "in.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((audio * 32767).astype("<i2").tobytes())
        return str(path)

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = cli.main(["--data", str(self.dir / "data"), *args])
        return code, out.getvalue()

    def test_a_wav_file_can_be_judged_without_a_device(self):
        code, out = self.run_cli("--wav", self.wav(bout([0.3, 0.6, 0.9], f0=300, harsh=0.6)))
        self.assertEqual(0, code)
        self.assertIn("confidence", out)

    def test_wrong_sample_rate_is_explained(self):
        code, out = self.run_cli("--wav", self.wav(bout([0.3]), sr=8000))
        self.assertEqual(2, code)
        self.assertIn("16000", out)

    def test_report_on_an_empty_log(self):
        code, out = self.run_cli("--report")
        self.assertEqual(0, code)
        self.assertIn("0 clips", out)


if __name__ == "__main__":
    unittest.main()
