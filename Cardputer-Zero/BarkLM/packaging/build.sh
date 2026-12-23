#!/usr/bin/env bash
set -euo pipefail
python3 -m py_compile barklm_cp0.py barklm/*.py
# No device needed; the drawing tests skip without Pillow.
python3 -I -m unittest discover
