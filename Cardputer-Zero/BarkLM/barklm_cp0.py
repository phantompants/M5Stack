#!/usr/bin/env python3
"""BarkLM for the CardputerZero."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # also under python3 -I

from barklm.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
