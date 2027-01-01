"""Hlavní vstupní bod aplikace Plánování služeb lékařů.

Spuštění: python main.py (nebo bin/run.bat na Windows, bin/run.sh na Macu/Linuxu).
Autor: Anastasiia Liashenko, školní projekt 2026.
"""

from src.app import med_run_application

if __name__ == "__main__":
    # Tento blok je důležitý pro Windows: při spuštění pracovních procesů
    # se main.py importuje znovu, ale aplikace se nesmí spustit podruhé.
    med_run_application()
