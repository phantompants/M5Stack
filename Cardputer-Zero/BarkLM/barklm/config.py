"""Settings, read from an optional INI file (see config.example.ini)."""

from __future__ import annotations

import configparser
from dataclasses import dataclass, fields
from pathlib import Path

DEFAULT_PATH = "~/barklm/config.ini"


@dataclass
class Config:
    data_dir: str = "~/barklm"
    sample_rate: int = 16000
    listen_seconds: float = 8.0
    bout_gap: float = 1.0
    skip_seconds: float = 0.3
    min_confidence: float = 0.45
    on_db: float = 12.0
    abs_floor_db: float = -50.0
    # where the phrase bands change
    pitch_low_hz: float = 500.0
    pitch_high_hz: float = 1000.0
    quiet_db: float = -24.0
    loud_db: float = -12.0
    short_s: float = 0.15
    long_s: float = 0.4
    mic_devices: str = "default, plughw:CARD=ES8389, plughw:0,0"

    def devices(self) -> list:
        # "plughw:0,0" contains a comma, so entries are split on ", ".
        return [d.strip() for d in self.mic_devices.split(", ") if d.strip()]

    def detector_args(self) -> dict:
        return {"on_db": self.on_db, "off_db": self.on_db / 2, "abs_floor_db": self.abs_floor_db}


def load(path: str | None = None) -> Config:
    """Raises ValueError for a setting that is unknown or not a number."""
    file = Path(path or DEFAULT_PATH).expanduser()
    cfg = Config()
    if not file.exists():
        if path:
            raise ValueError(f"config file not found: {path}")
        return cfg
    parser = configparser.ConfigParser(inline_comment_prefixes=("#",))
    try:
        parser.read(file, encoding="utf-8")
    except configparser.Error as exc:
        raise ValueError(f"cannot read {file}: {exc}") from exc
    kinds = {f.name: type(f.default) for f in fields(Config)}
    for name, value in (parser["barklm"].items() if "barklm" in parser else ()):
        if name not in kinds:
            raise ValueError(f"unknown setting '{name}' in {file}")
        setattr(cfg, name, kinds[name](value))
    return cfg
