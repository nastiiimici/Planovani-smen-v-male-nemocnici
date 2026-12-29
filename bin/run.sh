#!/bin/sh
# Spuštění aplikace na macOS/Linuxu: bin/run.sh
# Autorka: Anastasiia Liashenko, školní projekt 2026
cd "$(dirname "$0")/.." || exit 1
if command -v python3 >/dev/null 2>&1; then
    exec python3 main.py "$@"
else
    exec python main.py "$@"
fi
