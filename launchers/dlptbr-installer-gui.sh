#!/bin/sh
# Opens the graphical installer from a source checkout or the portable zip (needs Python 3.9+ with tkinter).
cd "$(dirname "$0")/.." || exit 1
PYTHONPATH=src exec python3 -m dlptbr_installer gui "$@"
