#!/bin/sh
# Spuštění automatických testů na macOS/Linuxu: bin/testy.sh
# Autorka: Anastasiia Liashenko, školní projekt 2026
cd "$(dirname "$0")/.." || exit 1
if command -v python3 >/dev/null 2>&1; then
    exec python3 -m unittest discover -s test -t . -v
else
    exec python -m unittest discover -s test -t . -v
fi
