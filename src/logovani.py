"""Jednoduché logování průběhu výpočtu do textových souborů.

Každý běh má vlastní složku v logy/. Hlavní proces píše do hlavni.log,
každý pracovní proces do svého souboru pracovnik-N.log. Díky tomu se
zápisy z různých procesů nemíchají a po pádu nebo restartu PC jde
dohledat, co který proces dělal.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import multiprocessing
import os
import threading
import time
from datetime import datetime


class Logovani:
    """Zapisovač událostí do jednoho textového souboru."""

    def __init__(self, cesta):
        self.cesta = cesta
        self.chyba = None
        self._posledni_sync = 0.0
        self._soubor = None
        try:
            self._soubor = open(cesta, "a", encoding="utf-8")
        except OSError as chyba:
            self.chyba = str(chyba)

    def zapis(self, udalost, text="", sync=False):
        """Zapíše řádek s časem, PID, názvem procesu, vlákna a událostí."""
        if self._soubor is None:
            return
        cas = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        proces = multiprocessing.current_process().name
        vlakno = threading.current_thread().name
        radek = "%s | PID %d | %s | %s | %s | %s\n" % (
            cas, os.getpid(), proces, vlakno, udalost, str(text).replace("\n", " ")
        )
        try:
            self._soubor.write(radek)
            self._soubor.flush()
            ted = time.monotonic()
            # Důležité události ukládáme na disk hned, ostatní nejvýše jednou za sekundu.
            if sync or ted - self._posledni_sync >= 1.0:
                os.fsync(self._soubor.fileno())
                self._posledni_sync = ted
        except OSError as chyba:
            self.chyba = str(chyba)

    def close(self):
        """Uzavře soubor a zapíše případné chyby na disk."""
        if self._soubor is not None:
            try:
                self._soubor.flush()
                os.fsync(self._soubor.fileno())
            except OSError:
                pass
            try:
                self._soubor.close()
            except OSError:
                pass
            self._soubor = None


def najdi_nedokoncene_behy(logy_dir="logy"):
    """Najde složky běhů, jejichž hlavní log neobsahuje řádek KONEC."""
    vysledky = []
    if not os.path.isdir(logy_dir):
        return vysledky
    try:
        nazvy = sorted(os.listdir(logy_dir))
    except OSError:
        return vysledky
    for nazev in nazvy:
        cesta = os.path.join(logy_dir, nazev, "hlavni.log")
        if not os.path.isfile(cesta):
            continue
        try:
            with open(cesta, "r", encoding="utf-8", errors="replace") as soubor:
                obsah = soubor.read()
        except OSError:
            continue
        if "| KONEC |" not in obsah:
            vysledky.append((nazev, cesta))
    return vysledky


def posledni_radky(cesty, pocet=15):
    """Vrátí posledních několik řádků ze souborů (pro příkaz 'log')."""
    radky = []
    for cesta in cesty:
        if not os.path.isfile(cesta):
            continue
        try:
            with open(cesta, "r", encoding="utf-8", errors="replace") as soubor:
                obsah = soubor.readlines()
        except OSError:
            continue
        radky.append("--- %s ---" % cesta)
        for radek in obsah[-pocet:]:
            radky.append(radek.rstrip("\n"))
    return radky
