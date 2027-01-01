"""Pomocné funkce pro testy.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import os
import sys
import time

CESTA_PROJEKTU = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CESTA_PROJEKTU not in sys.path:
    sys.path.insert(0, CESTA_PROJEKTU)

from src.konfigurace import nacti_konfiguraci_z_textu  # noqa: E402
from src.hledac import priprav_kandidaty, zkontroluj_rozpis  # noqa: E402


def cesta_data(nazev):
    # Ukázkové konfigurace pro testy jsou ve složce test/data, aby v data/
    # nezůstala žádná předvyplněná data pro uživatele.
    return os.path.join(CESTA_PROJEKTU, "test", "data", nazev)


def nacti_ze_textu(text):
    """Načte konfiguraci z víceřádkového textu (bez souboru)."""
    konfigurace = nacti_konfiguraci_z_textu(text.strip().splitlines(), "<test>")
    priprav_kandidaty(konfigurace)
    return konfigurace


def nacti_data(nazev):
    from src.konfigurace import nacti_konfiguraci
    konfigurace = nacti_konfiguraci(cesta_data(nazev))
    priprav_kandidaty(konfigurace)
    return konfigurace


def cekej_do_konce(ridici, timeout=30):
    """Volá zkontroluj_beh, dokud výpočet neskončí nebo nevyprší timeout."""
    zacatek = time.monotonic()
    while ridici.stav in ("BEZI", "PAUZA") and time.monotonic() - zacatek < timeout:
        ridici.zkontroluj_beh()
        time.sleep(0.01)
    ridici.zkontroluj_beh()
    return ridici.stav == "HOTOVO"


def cekej_na_podminku(ridici, podminka, timeout=20):
    zacatek = time.monotonic()
    while ridici.stav in ("BEZI", "PAUZA") and time.monotonic() - zacatek < timeout:
        ridici.zkontroluj_beh()
        if podminka(ridici):
            return True
        time.sleep(0.01)
    return False


def vsechny_validni(konfigurace, ulozene):
    return all(zkontroluj_rozpis(konfigurace, rozpis) for rozpis, _ in ulozene)
