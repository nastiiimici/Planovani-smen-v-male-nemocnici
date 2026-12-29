"""Hlavní vstupní bod aplikace Plánování služeb lékařů.

Spuštění: python main.py (nebo bin/run.bat na Windows, bin/run.sh na Macu/Linuxu).
Autor: Anastasiia Liashenko, školní projekt 2026.
"""

from src.aplikace import spustit_aplikaci

if __name__ == "__main__":
    # Tento blok je důležitý pro Windows: při spuštění pracovních procesů
    # se main.py importuje znovu, ale aplikace se nesmí spustit podruhé.
    spustit_aplikaci()
