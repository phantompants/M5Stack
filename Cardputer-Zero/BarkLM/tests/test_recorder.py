import sys
import unittest

import numpy as np

from barklm.recorder import CHUNK_FRAMES, Mic, MicError


def fake(code):
    """Stand in for arecord with a small Python program."""
    return lambda device, sr: [sys.executable, "-I", "-c", code, device]


class Recorder(unittest.TestCase):
    def test_yields_float_chunks_and_stops_the_process(self):
        code = ("import sys,time,struct\n"
                "while True:\n"
                "    sys.stdout.buffer.write(struct.pack('<h', 16384) * 1600); sys.stdout.flush(); time.sleep(0.01)")
        with Mic(16000, ["x"], command=fake(code)) as mic:
            chunk = mic.read()
            proc = mic.proc
        self.assertEqual(CHUNK_FRAMES, len(chunk))
        self.assertAlmostEqual(0.5, float(np.mean(chunk)), places=3)
        self.assertIsNotNone(proc.poll())

    def test_falls_back_to_the_next_device(self):
        code = ("import sys\n"
                "if sys.argv[1] == 'bad': sys.exit('no such device')\n"
                "sys.stdout.buffer.write(bytes(6400))")
        with Mic(16000, ["bad", "good"], command=fake(code)) as mic:
            self.assertEqual(CHUNK_FRAMES, len(mic.read()))
            self.assertEqual("good", mic.device)

    def test_reports_why_no_device_opened(self):
        code = "import sys; sys.exit('audio open error: busy')"
        with self.assertRaisesRegex(MicError, "busy"):
            with Mic(16000, ["a"], command=fake(code)) as mic:
                mic.read()

    def test_a_silent_stuck_device_times_out(self):
        code = "import time; time.sleep(30)"
        with self.assertRaises(MicError):
            with Mic(16000, ["a"], command=fake(code), timeout=0.3) as mic:
                mic.read()

    def test_missing_arecord_is_a_mic_error(self):
        with self.assertRaisesRegex(MicError, "alsa-utils"):
            with Mic(16000, ["a"], command=lambda d, sr: ["no-such-arecord-binary"]) as mic:
                mic.read()

    def test_arecord_that_cannot_be_run_is_a_mic_error(self):
        with self.assertRaisesRegex(MicError, "cannot run"):
            with Mic(16000, ["a"], command=lambda d, sr: ["/"]) as mic:
                mic.read()


if __name__ == "__main__":
    unittest.main()
