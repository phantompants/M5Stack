"""The screens and key presses. Hardware is passed in, so it can be tested on a PC."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .classify import INTENTS, NOT_A_BARK, RULES_VERSION, classify
from .config import Config
from .decoder import decode
from .recorder import MicError
from .store import Store
from .streaming import BarkListener
from .voices import SHIPPED, VOICES, Player, describe, find_clip, phrase

LISTEN_KEYS = ("KEY_SPACE", "KEY_ENTER", "KEY_KPENTER")
QUIT_KEYS = ("KEY_ESC", "KEY_Q")
PICK_KEYS = {f"KEY_{i + 1}": name for i, name in enumerate(INTENTS)} | {"KEY_0": NOT_A_BARK}


@dataclass
class State:
    screen: str = "ready"  # ready, recording, result, pick, no_bark, error
    intent: str = ""
    confidence: float = 0.0
    phrase: str = ""
    uncertain: bool = False
    rec_id: str = ""
    label: str = ""
    message: str = ""
    level: float = 0.0  # 0..1, live microphone level
    elapsed: float = 0.0
    sound: str = ""  # phrase id: pitch-volume-length
    voice: str = "normal"
    rejected: bool = False


class App:
    def __init__(self, cfg: Config, store: Store, mic_factory, show, poll_keys, player=None):
        self.cfg, self.store = cfg, store
        self.mic_factory, self.show, self.poll_keys = mic_factory, show, poll_keys
        self.player = player or Player()
        self.voice_file = store.root / "voice.txt"
        try:
            saved = self.voice_file.read_text(encoding="utf-8").strip()
        except OSError:
            saved = ""
        self.voice = saved if saved in VOICES else VOICES[0]
        self.state = State(voice=self.voice)
        self.running = True

    def handle(self, key: str) -> None:
        s = self.state
        if s.screen == "pick":
            if key in PICK_KEYS:
                self._mark(PICK_KEYS[key])
            elif key in QUIT_KEYS:
                s.screen = "result"
        elif key in QUIT_KEYS:
            self.player.stop()
            self.running = False
        elif key == "KEY_V":
            self._next_voice()
        elif key == "KEY_R" and s.screen == "result":
            self._speak()
        elif key in LISTEN_KEYS:
            self._listen()
        elif s.screen == "result":
            if key == "KEY_Y" and not s.uncertain:
                self._mark(s.intent)
            elif key == "KEY_N":
                s.screen = "pick"
            elif s.uncertain and key in PICK_KEYS:
                self._mark(PICK_KEYS[key])
        self.state.voice = self.voice
        self.show(self.state)

    def _next_voice(self) -> None:
        self.voice = VOICES[(VOICES.index(self.voice) + 1) % len(VOICES)]
        try:
            self.store.root.mkdir(parents=True, exist_ok=True)
            self.voice_file.write_text(self.voice, encoding="utf-8")
        except OSError:
            pass  # the voice still changes until the app closes
        s = self.state
        s.voice = self.voice
        if s.screen == "result" and not s.rejected:
            s.phrase = phrase(s.sound, self.voice)
            self._speak()

    def _speak(self) -> None:
        s = self.state
        if s.rejected:
            return
        clip = find_clip([self.store.root / "voices", SHIPPED], self.voice, s.sound)
        played = clip is not None and self.player.play(clip)
        s.message = "" if played else "No sound file for this voice yet." if clip is None else "Speaker failed."

    def _mark(self, label: str) -> None:
        try:
            self.store.mark(self.state.rec_id, label)
        except OSError as exc:
            self.state = State(screen="error", message=f"Could not save: {exc}")
            return
        self.state.label = label
        self.state.screen = "result"

    def _listen(self) -> None:
        self.player.stop()  # so the mic does not record our own voice
        self.state = State(screen="recording", voice=self.voice)
        self.show(self.state)  # the indicator is on screen before the mic opens
        try:
            clip = self._record()
            if clip is False:
                self.state = State()
            elif clip is None:
                self.state = State(screen="no_bark")
            else:
                self._judge(clip)
        except MicError as exc:
            self.state = State(screen="error", message=f"Microphone: {exc}")
        except OSError as exc:
            self.state = State(screen="error", message=f"Could not save: {exc}")

    def _record(self):
        """A clip, None if no bark was heard, or False if cancelled."""
        sr = self.cfg.sample_rate
        listener = BarkListener(sr, bout_gap=self.cfg.bout_gap, **self.cfg.detector_args())
        samples = count = 0
        with self.mic_factory() as mic:
            skip = int(self.cfg.skip_seconds * sr)  # key click and mic pop
            while samples < self.cfg.listen_seconds * sr:
                if any(k in QUIT_KEYS for k in self.poll_keys()):
                    return False
                chunk = mic.read()
                samples += len(chunk)
                count += 1
                if skip > 0:
                    chunk, skip = chunk[skip:], skip - len(chunk)
                    if not len(chunk):
                        continue
                clip = listener.push(chunk)
                if clip is not None:
                    return clip
                if count % 3 == 0:
                    rms_db = 10 * np.log10(np.mean(np.square(chunk)) + 1e-10)
                    self.state.level = float(np.clip((rms_db + 60) / 60, 0, 1))
                    self.state.elapsed = samples / sr
                    self.show(self.state)
        return listener.flush()

    def _judge(self, clip: np.ndarray) -> None:
        sr = self.cfg.sample_rate
        r = classify(clip, sr, self.store.labelled(), **self.cfg.detector_args())
        # A sound the owner has marked "not a bark" is shown as not sure, so it
        # can still be corrected.
        threshold = 2.0 if r.rejected else self.cfg.min_confidence
        t = decode(r.probs, INTENTS, r.arousal, r.valence, min_confidence=threshold,
                   key=str(r.features), prosody=r.prosody)
        sound = describe(clip, sr, self.cfg)
        said = "Like a sound you marked as not a bark." if r.rejected else phrase(sound, self.voice)
        rec_id = self.store.save(clip, sr, {
            "intent": t.intent, "confidence": round(t.confidence, 4), "uncertain": t.uncertain,
            "phrase": said, "sound": sound, "voice": self.voice,
            "arousal": round(r.arousal, 3), "features": r.features,
            "prosody": r.prosody, "learned_weight": round(r.learned_weight, 3),
            "rules_version": RULES_VERSION,
        })
        self.state = State(screen="result", intent=t.intent, confidence=t.confidence,
                           phrase=said, uncertain=t.uncertain, rec_id=rec_id,
                           sound=sound, voice=self.voice, rejected=r.rejected)
        self._speak()
