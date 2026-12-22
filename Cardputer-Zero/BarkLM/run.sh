#!/bin/sh
# Run from a shell on the CardputerZero. No sudo, so results stay in your home.
exec python3 "$(dirname "$0")/barklm_cp0.py" "$@"
