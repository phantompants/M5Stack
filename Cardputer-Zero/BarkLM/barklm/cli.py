"""Command line: run on the device, or check things without it."""

from __future__ import annotations

import argparse
import os
import sys
import time
import wave

import numpy as np

from . import VERSION, config, voices
from .app import App, State
from .recorder import CHUNK_FRAMES, Mic, MicError
from .store import Store

FRAMEBUFFER = os.environ.get("APPLAUNCH_LINUX_FBDEV_DEVICE", "/dev/fb0")


class WavMic:
    """Plays a 16-bit WAV file into the app in place of the microphone."""

    def __init__(self, path: str, sr: int):
        with wave.open(path, "rb") as w:
            if w.getframerate() != sr or w.getsampwidth() != 2:
                raise ValueError(f"{path}: need a 16-bit WAV at {sr} Hz")
            data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
            self.audio = data.reshape(-1, w.getnchannels()).mean(axis=1).astype(np.float32) / 32768.0
        self.pos = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def read(self):
        chunk = self.audio[self.pos:self.pos + CHUNK_FRAMES]
        self.pos += CHUNK_FRAMES
        return np.pad(chunk, (0, CHUNK_FRAMES - len(chunk)))


class Silent:
    def play(self, path):
        return True

    def stop(self):
        pass


def report(store: Store) -> None:
    s = store.summary()
    print(f"{s['total']} clips, {s['marked']} marked")
    judged = s["right"] + s["wrong"]
    if judged:
        print(f"Right when sure: {s['right']} of {judged} ({s['right'] / judged:.0%})")
    print(f"Not sure (marked): {s['not_sure']}    Marked not a bark: {s['not_a_bark']}")
    for intent, (hit, n) in sorted(s["by_intent"].items()):
        print(f"  {intent:10} {hit}/{n}")
    if s["total"]:
        print(f"Full list: {store.export_csv()}")


def judge_file(cfg, path: str) -> int:
    mic = WavMic(path, cfg.sample_rate)
    cfg.listen_seconds = len(mic.audio) / cfg.sample_rate
    app = App(cfg, Store(cfg.data_dir), lambda: mic, lambda state: None, lambda: [], player=Silent())
    app.handle("KEY_SPACE")
    s = app.state
    if s.screen == "result":
        print(f"{s.sound}: {s.phrase}")
        print(f"guess: {'not sure' if s.uncertain else s.intent}  confidence {s.confidence:.2f}")
        return 0
    print("no bark detected" if s.screen == "no_bark" else s.message)
    return 0 if s.screen == "no_bark" else 1


def mic_test(cfg) -> int:
    print("Recording 5 s. Make some noise.")
    with Mic(cfg.sample_rate, cfg.devices()) as mic:
        print(f"Device: {mic.device}")
        for i in range(50):
            x = mic.read()
            if i % 5 == 4:
                rms = 10 * np.log10(np.mean(x ** 2) + 1e-10)
                print(f"level {rms:6.1f} dB   peak {np.abs(x).max():.3f}")
    return 0


def screenshots(folder: str) -> None:
    from pathlib import Path

    from . import ui
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    shots = {
        "1_ready": State(),
        "2_recording": State(screen="recording", level=0.55, elapsed=2),
        "3_result": State(screen="result", intent="alert", confidence=0.68, sound="low-loud-long",
                          voice="gruff", phrase="Get off my lawn, you drongo!"),
        "4_not_sure": State(screen="result", intent="play", confidence=0.38, uncertain=True,
                            sound="high-normal-medium", voice="kiwi", phrase="You're home! Sweet as, bro!"),
        "5_pick": State(screen="pick"),
        "6_no_bark": State(screen="no_bark"),
    }
    for name, state in shots.items():
        ui.render(state).save(out / f"{name}.png")


def run_device(cfg) -> int:
    try:
        from . import ui
        from .framebuffer import Framebuffer
        from .keys import EvdevKeys
        screen = Framebuffer(FRAMEBUFFER)
        keys = EvdevKeys()
    except (ImportError, OSError) as exc:
        print(f"Cannot start on this machine: {exc}", file=sys.stderr)
        return 1
    if not keys.devices:
        print("No keyboard found. Is this user in the 'input' group?", file=sys.stderr)
        screen.close()
        return 1
    app = App(cfg, Store(cfg.data_dir), lambda: Mic(cfg.sample_rate, cfg.devices()),
              lambda state: screen.show(ui.render(state)), keys.poll)
    try:
        app.show(app.state)
        while app.running:
            for key in keys.poll():
                app.handle(key)
                if not app.running:
                    break
            time.sleep(0.05)
    finally:
        keys.close()
        screen.close()
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="barklm-cp0", description="Offline bark guesser (experimental).")
    p.add_argument("--version", action="version", version=VERSION)
    p.add_argument("--config", help=f"settings file (default {config.DEFAULT_PATH})")
    p.add_argument("--data", help="folder for clips and results")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--report", action="store_true", help="show accuracy from your marks")
    mode.add_argument("--wav", help="judge a 16 kHz WAV file instead of the microphone")
    mode.add_argument("--mic-test", action="store_true", help="print microphone levels for 5 s")
    mode.add_argument("--split", nargs=2, metavar=("TAKE.wav", "VOICE"),
                      help="cut one reading of all 27 lines into that voice's sound files")
    mode.add_argument("--derive", action="store_true", help="make gruff and high voices from the normal one")
    mode.add_argument("--script", choices=("au", "nz", "uk", "fr", "pirate", "engineer", "cyber", "manager"), help="print the 27 lines to read, in order")
    mode.add_argument("--screenshots", metavar="DIR", help="draw sample screens (needs Pillow)")
    args = p.parse_args(argv)
    try:
        cfg = config.load(args.config)
        if args.data:
            cfg.data_dir = args.data
        if args.report:
            report(Store(cfg.data_dir))
        elif args.wav:
            return judge_file(cfg, args.wav)
        elif args.mic_test:
            return mic_test(cfg)
        elif args.split:
            take, voice = args.split
            if voice not in voices.VOICES:
                raise ValueError(f"voice must be one of: {', '.join(voices.VOICES)}")
            voices.split_take(take, voices.SHIPPED / voice)
        elif args.derive:
            voices.derive(voices.SHIPPED)
        elif args.script:
            for phrase_id in voices.PHRASE_IDS:
                print(voices.load_phrases()[phrase_id][args.script], end="\n\n")
        elif args.screenshots:
            screenshots(args.screenshots)
        else:
            return run_device(cfg)
    except (ValueError, OSError, MicError, wave.Error) as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0
