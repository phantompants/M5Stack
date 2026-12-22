"""Draw a screen for the 320 x 170 LCD with Pillow."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .app import PICK_KEYS, State
from .decoder import load_lexicon
from .voices import VOICE_NAMES

W, H = 320, 170
BLACK, WHITE, GREY = (0, 0, 0), (255, 255, 255), (150, 150, 150)
RED, GREEN, AMBER = (230, 30, 30), (60, 210, 90), (240, 180, 40)

_FONT_FILES = ("/usr/share/fonts/truetype/dejavu/DejaVuSans{}.ttf",
               "C:/Windows/Fonts/arial{}.ttf")


@lru_cache(maxsize=16)
def font(size: int, bold: bool = False):
    for pattern in _FONT_FILES:
        suffix = ("-Bold" if "DejaVu" in pattern else "bd") if bold else ""
        path = Path(pattern.format(suffix))
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size)


def wrap(text: str, fnt, width: int, max_lines: int) -> list:
    lines: list = []
    for word in text.split():
        if lines and fnt.getlength(f"{lines[-1]} {word}") <= width:
            lines[-1] = f"{lines[-1]} {word}"
            continue
        while fnt.getlength(word) > width:
            word = word[:-1]
        lines.append(word)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while lines[-1] and fnt.getlength(lines[-1] + "…") > width:
            lines[-1] = lines[-1][:-1]
        lines[-1] += "…"
    return lines


def _name(intent: str) -> str:
    return "not a bark" if intent == "not_a_bark" else load_lexicon()["_names"].get(intent, intent)


def render(state: State) -> Image.Image:
    img = Image.new("RGB", (W, H), BLACK)
    d = ImageDraw.Draw(img)
    d.fontmode = "1"  # no smoothing: sharper on the small LCD

    def text(y, value, size=14, colour=WHITE, bold=False, lines=1, x=8):
        fnt = font(size, bold)
        for line in wrap(value, fnt, W - x - 8, lines):
            d.text((x, y), line, font=fnt, fill=colour)
            y += size + 4
        return y

    footer = "SPACE listen   ESC quit"
    if state.screen == "ready":
        text(20, "BarkLM", 32, bold=True)
        text(68, "Point at the dog, then press SPACE.", 14)
        text(92, "Experimental guess. Not a vet check.", 12, GREY)
        text(118, f"Voice: {VOICE_NAMES[state.voice]}  (V changes)", 13, AMBER)
    elif state.screen == "recording":
        d.ellipse((12, 26, 44, 58), fill=RED)
        text(28, "RECORDING", 26, bold=True, x=56)
        text(78, f"Listening for a bark… {state.elapsed:.0f} s", 14)
        d.rectangle((8, 108, W - 9, 124), outline=GREY)
        d.rectangle((10, 110, 10 + int((W - 20) * state.level), 122), fill=GREEN)
        footer = "ESC cancel"
    elif state.screen == "result":
        text(4, state.phrase, 19, bold=True, lines=3)
        heard = "" if state.rejected else state.sound.replace("-", " · ")
        text(78, f"{heard}   {VOICE_NAMES[state.voice]}", 12, GREY)
        guess = "not sure" if state.uncertain else _name(state.intent)
        text(96, f"Guess: {guess}  {state.confidence:.0%}", 16, AMBER if state.uncertain else GREEN, bold=True)
        if state.label:
            right = state.label == state.intent and not state.uncertain
            text(122, "Marked right" if right else f"Marked: {_name(state.label)}", 13, AMBER)
        elif state.message:
            text(122, state.message, 12, AMBER)
        elif state.intent == "pain":
            text(122, "Check your dog. This is not a vet check.", 12, AMBER)
        footer = ("1-8 answer 0 no bark  R replay V voice" if state.uncertain
                  else "Y right N wrong  R replay V voice")
    elif state.screen == "pick":
        text(4, "What was it really?", 15, bold=True)
        items = [(key[4:], _name(intent)) for key, intent in PICK_KEYS.items()]
        for i, (key, name) in enumerate(items):
            col, row = divmod(i, 5)
            text(30 + row * 22, f"{key}  {name}", 15, x=16 + col * 160)
        footer = "ESC back"
    elif state.screen == "no_bark":
        text(40, "No bark detected", 24, AMBER, bold=True)
        text(84, "Get closer, or wait until the dog is barking, then press SPACE.", 14, lines=3)
    else:
        text(12, "Something went wrong", 20, AMBER, bold=True)
        text(48, state.message, 13, lines=5)

    d.line((0, H - 22, W, H - 22), fill=GREY)
    text(H - 18, footer, 12, GREY)
    return img
