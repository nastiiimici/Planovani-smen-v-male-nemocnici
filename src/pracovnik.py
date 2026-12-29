"""Pracovní proces, který hledá rozpisy z přidělené fronty úkolů.

Každý pracovník je samostatný proces (multiprocessing.Process). S hlavním
procesem komunikuje přes fronty:
- ukoly: dostává dvojice (id_ulohy, prefix),
- vysledky: posílá dávky nalezených řešení, stav a ukončení úlohy.

Aby komunikace nebyla pomalá při velkém počtu řešení, posílají se řešení
v dávkách. Když je již plná paměť na ukládání řešení (sdílená hodnota misto
klesne na 0), pracovník dál jen počítá a posílá už jen počty.

Pauza a ukončení se předávají pomocí sdílených příznaků Event.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import os
import queue
import time
import traceback

from .hledac import projdi_prefix, ohodnot_rozpis
from .logovani import Logovani

# Kolik řešení nejvýše putuje v jedné zprávě a jak často se dávka posílá.
VELIKOST_DAVKY = 200
INTERVAL_DAVKY = 0.15
INTERVAL_POCITANI = 0.25


def prace_pracovnika(konfigurace, ukoly, vysledky, pauza, konec, misto, log_dir, run_id, id_pracovnika):
    """Hlavní funkce jednoho pracovního procesu."""
    cesta_logu = os.path.join(log_dir, "pracovnik-%d.log" % id_pracovnika)
    log = Logovani(cesta_logu)
    log.zapis("START", "pracovnik %d, beh %s" % (id_pracovnika, run_id), sync=True)

    hotove_uzly = [0]
    celkem_reseni = 0
    posledni_uzly = [0]

    def posli_stav(stav, id_ulohy, uzly):
        try:
            vysledky.put(("stav", id_pracovnika, {
                "stav": stav,
                "uloha": id_ulohy,
                "uzly": uzly,
                "nalezeno": celkem_reseni,
            }))
        except (OSError, ValueError):
            pass

    def posli(zprava):
        try:
            vysledky.put(zprava)
        except (OSError, ValueError):
            pass

    posli_stav("ceka", None, 0)
    try:
        while not konec.is_set():
            try:
                polozka = ukoly.get(timeout=0.2)
            except queue.Empty:
                continue
            except (EOFError, OSError):
                break
            if polozka is None:
                break
            id_ulohy, prefix = polozka
            log.zapis("ULOHA_START", "uloha %d, prefix %d" % (id_ulohy, len(prefix)), sync=True)
            posli_stav("hleda", id_ulohy, hotove_uzly[0])
            posledni_uzly[0] = 0

            def stav_callback(index, uzly):
                posledni_uzly[0] = uzly
                posli_stav("hleda", id_ulohy, hotove_uzly[0] + uzly)

            pocet_v_ulaze = 0
            davka = []
            odeslano_v_davkach = 0
            posledni_odeslani = time.monotonic()
            misto_plne_oznameno = False
            for rozpis in projdi_prefix(
                konfigurace,
                prefix=prefix,
                konec=konec,
                pauza=pauza,
                stav_callback=stav_callback,
                interval_stavu=5000,
            ):
                pocet_v_ulaze += 1
                celkem_reseni += 1
                # Řešení posíláme v dávce, jen dokud je kam ho ukládat.
                # misto == -1 znamená "ukládat všechny", 0 znamená "už neukládat".
                if misto is None or misto.value != 0:
                    davka.append((rozpis, ohodnot_rozpis(konfigurace, rozpis)))
                elif not misto_plne_oznameno:
                    misto_plne_oznameno = True
                    log.zapis(
                        "ULOZENI_PLNE",
                        "uloha %d: uloziste je plne, dalsi reseni se jen pocitaji" % id_ulohy,
                        sync=True,
                    )
                ted = time.monotonic()
                if len(davka) >= VELIKOST_DAVKY or ted - posledni_odeslani >= INTERVAL_DAVKY:
                    posli(("davka", id_pracovnika, id_ulohy, davka, pocet_v_ulaze))
                    odeslano_v_davkach += len(davka)
                    davka = []
                    posledni_odeslani = ted
                if celkem_reseni <= 50 or celkem_reseni % 1000 == 0:
                    log.zapis("RESENI", "uloha %d, reseni %d" % (id_ulohy, celkem_reseni))

            # Po skončení (i přerušení) úlohy pošleme zbytek dávky a celkový počet.
            if davka or pocet_v_ulaze > odeslano_v_davkach or konec.is_set():
                posli(("davka", id_pracovnika, id_ulohy, davka, pocet_v_ulaze))
                odeslano_v_davkach += len(davka)
                davka = []

            preruseno = konec.is_set()
            if not preruseno:
                hotove_uzly[0] += posledni_uzly[0]
                posli(("uloha_hotova", id_pracovnika, id_ulohy))
                log.zapis(
                    "ULOHA_KONEC",
                    "uloha %d, uzly %d, reseni v ulaze %d, celkem reseni %d" % (
                        id_ulohy, hotove_uzly[0], pocet_v_ulaze, celkem_reseni
                    ),
                    sync=True,
                )
                posli_stav("ceka", None, hotove_uzly[0])
            else:
                hotove_uzly[0] += posledni_uzly[0]
                log.zapis(
                    "ULOHA_PRERUSENA",
                    "uloha %d, uzly %d, reseni v ulaze %d, celkem reseni %d" % (
                        id_ulohy, hotove_uzly[0], pocet_v_ulaze, celkem_reseni
                    ),
                    sync=True,
                )
                break
    except KeyboardInterrupt:
        log.zapis("PRERUSENO", "pracovnik prerusen", sync=True)
    except Exception:
        text = traceback.format_exc()
        log.zapis("CHYBA", text, sync=True)
        posli(("chyba", id_pracovnika, text))
    finally:
        log.zapis(
            "KONEC",
            "pracovnik %d, celkem reseni %d, uzly %d" % (id_pracovnika, celkem_reseni, hotove_uzly[0]),
            sync=True,
        )
        log.close()
        posli_stav("hotovo", None, hotove_uzly[0])
