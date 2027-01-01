"""Konzolové uživatelské rozhraní aplikace.

Hlavní vlákno zpracovává příkazy a průběžně kontroluje běžící výpočet.
Samotné čtení řádků z klávesnice je v pomocném vlákně, aby aplikace
zůstala ovladatelná i během intenzivního výpočtu.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import os
import queue
import sys
import threading
import traceback

if not __package__:
    # Umožní spustit tento soubor přímo (např. tlačítkem Run v PyCharmu).
    # Stejný kód se spustí i v potomkovi při multiprocessing spawn, proto
    # podmínka nezávisí na __name__ (potomek má __name__ == "__mp_main__").
    # Normálně se aplikace spouští souborem main.py v kořeni projektu.
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = "src"

from .konfigurace import bez_diakritiky
from .logovani import najdi_nedokoncene_behy
from .ridici import KOREN_PROJEKTU, Ridici


NAPOVEDA = """NÁPOVĚDA – přehled příkazů
  nacti <soubor>       načte konfiguraci (např. nacti data/VO1.txt); běžící výpočet bezpečně zastaví
  data                 vypíše dostupné konfigurace ve složce data
  start                spustí výpočet podle aktuální konfigurace a nastavení
  stav                 zobrazí stav výpočtu a tabulku pracovních procesů
  pauza                pozastaví běžící výpočet
  pokracuj             obnoví pozastavený výpočet
  restart              zastaví výpočet a spustí ho znovu od začátku
  konec                okamžitě ukončí celou aplikaci i všechny pracovní procesy
  rezim BEZ            všechny přípustné rozpisy (ukládání řídí max_ulozit)
  rezim LIMIT N        hledá nejvýše N řešení (např. rezim LIMIT 10)
  rezim TIMEOUT X      hledá nejvýše X sekund (např. rezim TIMEOUT 30)
  procesy N            nastaví počet pracovních procesů (1 až 128)
  max_ulozit vsechny|N nastaví, kolik řešení se ukládá v režimu BEZ (výchozí: všechny)
  nastaveni            zobrazí připravené nastavení
  vypis [cislo|vse]    zobrazí rozpis č. cislo (výchozí 1) nebo všechny uložené rozpisy
  uloz [slozka]        uloží HTML přehled, CSV a kalendáře .ics pro rozpis č. 1
  kalendar [cislo] [slozka]  uloží kalendáře .ics pro zvolený rozpis
  log                  zobrazí poslední řádky logů aktuálního nebo posledního běhu
  napoveda             zobrazí tuto nápovědu

Poznámka: změny příkazů rezim, procesy a max_ulozit se u běžícího výpočtu
projeví až po příkazu 'restart'. Pauza se do časového limitu počítá."""


def _vstupni_vlak(fronta):
    """Pomocné vlákno: čte řádky z klávesnice a posílá je hlavní smyčce."""
    while True:
        try:
            radek = input("> ")
        except (EOFError, KeyboardInterrupt):
            fronta.put(None)
            return
        fronta.put(radek)


def _popis_souboru(cesta):
    """Vezme první neprázdný komentář z konfiguračního souboru jako popis."""
    try:
        with open(cesta, "r", encoding="utf-8") as soubor:
            for radek in soubor:
                radek = radek.strip()
                if radek.startswith("#"):
                    text = radek.lstrip("#").strip()
                    if text:
                        return text
    except OSError:
        pass
    return ""


def _text_data(ridici):
    soubory = ridici.dostupne_konfigurace()
    if not soubory:
        return "Ve složce data nejsou žádné konfigurační soubory (.txt)."
    radky = ["Dostupné konfigurace (načti příkazem 'nacti <soubor>'):"]
    for cesta in soubory:
        popis = _popis_souboru(cesta)
        zobrazena = os.path.relpath(cesta, KOREN_PROJEKTU)
        if popis:
            radky.append("  %s  – %s" % (zobrazena, popis))
        else:
            radky.append("  %s" % zobrazena)
    return "\n".join(radky)


def _uvodni_text(ridici):
    radky = [
        "=" * 72,
        " PLÁNOVÁNÍ SLUŽEB LÉKAŘŮ V NEMOCNICI",
        " Školní projekt – Python, pouze standardní knihovna",
        "=" * 72,
        "Aplikace je spuštěna. Výpočet se sám nespustí, nejdřív načti konfiguraci.",
        "Např.: nacti data/VO1.txt",
        "",
    ]
    radky.append(_text_data(ridici))
    radky.append("")
    radky.append("Nápověda k příkazům: napoveda    |    Ukončení: konec")
    nedokoncene = najdi_nedokoncene_behy(ridici.logy_dir)
    if nedokoncene:
        radky.append("")
        radky.append("POZOR: nalezeny nedokoncene behy (pravdepodobne pad, restart PC nebo jiny bezici beh):")
        for nazev, cesta in nedokoncene[-5:]:
            radky.append("  %s  (%s)" % (nazev, cesta))
        radky.append("Muzes se podivat do slozky logy/ (soubory hlavni.log a pracovnik-N.log).")
    radky.append("")
    return "\n".join(radky)


def zpracuj_prikaz(ridici, radek):
    """Zpracuje jeden příkaz. Vrátí dvojici (text odpovědi, má se ukončit?)."""
    radek = radek.strip()
    if not radek:
        return "", False
    casti = radek.split()
    prikaz = bez_diakritiky(casti[0])
    zbytek = radek[len(casti[0]):].strip()

    if prikaz == "nacti":
        if not zbytek:
            return "CHYBA: Použití: nacti <soubor> (např. nacti data/VO1.txt).", False
        return ridici.nacti(zbytek), False
    if prikaz in ("data", "seznam", "konfigurace"):
        return _text_data(ridici), False
    if prikaz == "start":
        return ridici.start(), False
    if prikaz == "stav":
        return ridici.stav_text(), False
    if prikaz == "pauza":
        return ridici.pauza(), False
    if prikaz in ("pokracuj", "resume"):
        return ridici.pokracuj(), False
    if prikaz == "restart":
        return ridici.restart(), False
    if prikaz in ("konec", "exit", "quit"):
        ridici.shutdown()
        return "Aplikace ukončena.", True
    if prikaz == "rezim":
        return ridici.prikaz_rezim(casti), False
    if prikaz == "procesy":
        if len(casti) != 2:
            return "CHYBA: Použití: procesy N (např. procesy 4).", False
        return ridici.prikaz_procesy(casti[1]), False
    if prikaz == "max_ulozit":
        if len(casti) != 2:
            return "CHYBA: Použití: max_ulozit vsechny|N (např. max_ulozit 100).", False
        return ridici.prikaz_max_ulozit(casti[1]), False
    if prikaz == "nastaveni":
        return ridici.nastaveni_text(), False
    if prikaz == "vypis":
        return ridici.prikaz_vypis(zbytek), False
    if prikaz == "uloz":
        return ridici.prikaz_uloz(zbytek), False
    if prikaz == "kalendar":
        return ridici.prikaz_kalendar(casti), False
    if prikaz in ("log", "logy"):
        return ridici.prikaz_log(), False
    if prikaz in ("napoveda", "pomoc", "help", "?"):
        return NAPOVEDA, False
    return "Neznámý příkaz '%s'. Napiš 'napoveda' pro přehled příkazů." % casti[0], False


def spustit_aplikaci():
    """Spustí konzolovou aplikaci (hlavní smyčka)."""
    ridici = Ridici(tisk=lambda text: print(text, flush=True))
    print(_uvodni_text(ridici), flush=True)

    fronta_vstupu = queue.Queue()
    vlakno = threading.Thread(target=_vstupni_vlak, args=(fronta_vstupu,), name="VstupniVlakno", daemon=True)
    vlakno.start()

    while True:
        try:
            try:
                radek = fronta_vstupu.get(timeout=0.1)
            except queue.Empty:
                ridici.zkontroluj_beh()
                continue

            # Před zpracováním příkazu dokončíme, co je připravené (třeba výpis HOTOVO).
            ridici.zkontroluj_beh()

            if radek is None:
                # Konec vstupu (např. přesměrovaný vstup nebo Ctrl+C ve vstupním vlákně).
                ridici.shutdown()
                print("\nVstup ukončen, aplikace se zavírá.", flush=True)
                break

            try:
                odpoved, ukoncit = zpracuj_prikaz(ridici, radek)
            except Exception:
                odpoved = "CHYBA při zpracování příkazu:\n%s" % traceback.format_exc()
                ukoncit = False
            if odpoved:
                print(odpoved, flush=True)
            if ukoncit:
                break
        except KeyboardInterrupt:
            ridici.shutdown()
            print("\nAplikace ukončena (Ctrl+C).", flush=True)
            break


if __name__ == "__main__":
    # Přímé spuštění souboru src/aplikace.py (např. v PyCharmu).
    spustit_aplikaci()
