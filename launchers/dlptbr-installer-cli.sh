#!/bin/sh
# Command-line installer from a source checkout or the portable zip: ./dlptbr-installer-cli.sh status --game <folder> --package <folder>
cd "$(dirname "$0")/.." || exit 1
PYTHONPATH=src exec python3 -m dlptbr_installer "$@"
