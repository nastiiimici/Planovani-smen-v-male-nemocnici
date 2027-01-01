"""Řídicí část aplikace: běh výpočtu, pracovní procesy, příkazy a výstupy.

Hlavní proces (ředitel) spravuje konfiguraci, nastavení režimu, fronty
úkolů a výsledků, pracovní procesy, časový limit a ukládání výsledků.
Pracovní procesy jsou v modulu pracovnik.py.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import multiprocessing
import os
import queue
import time
import traceback
from datetime import datetime

from .konfigurace import ChybaKonfigurace, nacti_konfiguraci, parsuj_rezim, bez_diakritiky
from .hledac import priprav_kandidaty, priprav_ukoly, ohodnot_rozpis
from .logovani import Logovani, posledni_radky
from .pracovnik import prace_pracovnika
from .vystup import format_cas, vypis_tabulku, uloz_vystupy, uloz_kalendar

# Kořen projektu (složka, ve které je main.py). Díky tomu aplikace najde data,
# logy a výstupy i v případě, že ji spustíme z jiné pracovní složky (např. přímo
# soubor src/aplikace.py v PyCharmu).
KOREN_PROJEKTU = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def text_cisla(hodnota):
    """Vrátí číslo jako text s českou desetinnou čárkou."""
    if isinstance(hodnota, float) and hodnota.is_integer():
        return str(int(hodnota))
    return str(hodnota).replace(".", ",")


def text_max_ulozit(max_ulozit):
    """Vrátí textový popis nastavení max_ulozit."""
    if max_ulozit is None:
        return "všechny"
    return str(max_ulozit)


def popis_rezimu(nastaveni):
    """Vrátí přehledný popis režimu a jeho parametru."""
    if nastaveni.rezim == "LIMIT":
        return "LIMIT %d" % nastaveni.limit
    if nastaveni.rezim == "TIMEOUT":
        return "TIMEOUT %s s" % text_cisla(nastaveni.timeout)
    return "BEZ OMEZENÍ (ukládat: %s)" % text_max_ulozit(nastaveni.max_ulozit)


def text_efektivniho_ulozeni(nastaveni):
    """Jak se v daném režimu chová ukládání řešení."""
    if nastaveni.rezim == "LIMIT":
        return "podle limitu (max. %d)" % nastaveni.limit
    return text_max_ulozit(nastaveni.max_ulozit)


class Nastaveni:
    """Nastavení běhu: režim, počet procesů a maximální počet uložených řešení."""

    def __init__(self, rezim="BEZ", limit=None, timeout=None, procesy=None, max_ulozit=None):
        self.rezim = rezim
        self.limit = limit
        self.timeout = timeout
        if procesy is None:
            procesy = max(1, os.cpu_count() or 2)
        self.procesy = procesy
        self.max_ulozit = max_ulozit

    def zkopiruj(self):
        return Nastaveni(self.rezim, self.limit, self.timeout, self.procesy, self.max_ulozit)


def nastaveni_z_konfigurace(konfigurace):
    """Vytvoří nastavení běhu z výchozích hodnot a řádků v konfiguraci."""
    nastaveni = Nastaveni()
    udaje = konfigurace.nastaveni
    if "rezim" in udaje:
        rezim, hodnota = udaje["rezim"]
        nastaveni.rezim = rezim
        if rezim == "LIMIT":
            nastaveni.limit = hodnota
            nastaveni.timeout = None
        elif rezim == "TIMEOUT":
            nastaveni.timeout = hodnota
            nastaveni.limit = None
        else:
            nastaveni.limit = None
            nastaveni.timeout = None
    if "procesy" in udaje:
        nastaveni.procesy = udaje["procesy"]
    if "max_ulozit" in udaje:
        nastaveni.max_ulozit = udaje["max_ulozit"]
    return nastaveni


class Beh:
    """Data jednoho běhu výpočtu (od startu po dokončení)."""

    def __init__(self, run_id, log_dir, konfigurace_cesta, nastaveni):
        self.run_id = run_id
        self.log_dir = log_dir
        self.konfigurace_cesta = konfigurace_cesta
        self.nastaveni = nastaveni.zkopiruj()
        self.zacatek = None
        self.konec = None
        self.cas = None
        self.konec_limit = None
        self.procesy = []
        self.pidy = {}
        self.ukoly = None
        self.vysledky = None
        self.pauza = None
        self.konec_event = None
        self.misto = None
        self.log = None
        self.celkem_ukolu = 0
        self.hotovo_ukolu = 0
        self.stav_pracovniku = {}
        self.ulozene = []
        self.nalezeno_celkem = 0
        self.pocet_uloh = {}
        self.duvod = None
        self.duvod_text = ""
        self.poznamka = ""
        self.duvod_bez_reseni = None
        self.omezeni_ulozeni_oznamenano = False
        self.dosazeno_limitu = False
        self.casovac_vyprsel = False
        self.chyba_text = None
        self.zastavovani_od = None
        self.hotovo = False
        self.terminovano = False
        self.odpojeno = False


class Ridici:
    """Řídí celý životní cyklus aplikace a výpočtu."""

    def __init__(self, logy_dir=None, vystupy_dir=None, tisk=None):
        self.logy_dir = logy_dir if logy_dir is not None else os.path.join(KOREN_PROJEKTU, "logy")
        self.vystupy_dir = vystupy_dir if vystupy_dir is not None else os.path.join(KOREN_PROJEKTU, "vystupy")
        self.tisk = tisk if tisk is not None else print
        self.konfigurace = None
        self.nastaveni = Nastaveni()
        self.stav = "BEZ_KONFIGURACE"
        self.beh = None
        self.posledni_log_dir = None

    # ------------------------------------------------------------------
    # Načítání konfigurace
    # ------------------------------------------------------------------

    def _najdi_soubor(self, cesta):
        cesta = cesta.strip().strip('"').strip("'")
        if not cesta:
            return None
        kandidati = [
            cesta,
            os.path.join("data", cesta),
            os.path.join(KOREN_PROJEKTU, cesta),
            os.path.join(KOREN_PROJEKTU, "data", cesta),
        ]
        if not cesta.lower().endswith(".txt"):
            kandidati.extend([
                cesta + ".txt",
                os.path.join("data", cesta + ".txt"),
                os.path.join(KOREN_PROJEKTU, cesta + ".txt"),
                os.path.join(KOREN_PROJEKTU, "data", cesta + ".txt"),
            ])
        for kandidat in kandidati:
            if os.path.isfile(kandidat):
                return kandidat
        return None

    def dostupne_konfigurace(self, slozka=None):
        """Vrátí seřazený seznam konfiguračních souborů ve složce data."""
        if slozka is None:
            slozka = os.path.join(KOREN_PROJEKTU, "data")
        if not os.path.isdir(slozka):
            return []
        return sorted(
            os.path.join(slozka, nazev)
            for nazev in os.listdir(slozka)
            if nazev.lower().endswith(".txt") and os.path.isfile(os.path.join(slozka, nazev))
        )

    def nacti(self, cesta):
        """Načte konfiguraci. Při chybě nechá běžící výpočet běžet dál."""
        skutecna_cesta = self._najdi_soubor(cesta)
        if skutecna_cesta is None:
            return "CHYBA: Soubor '%s' neexistuje. Dostupné soubory najdeš příkazem 'data'." % cesta.strip()
        try:
            nova = nacti_konfiguraci(skutecna_cesta)
            if nova.kandidati is None:
                priprav_kandidaty(nova)
        except ChybaKonfigurace as chyba:
            return "CHYBA v konfiguraci:\n%s" % chyba
        except Exception:
            return "CHYBA při přípravě konfigurace:\n%s" % traceback.format_exc()

        poznamka = ""
        if self.stav in ("BEZI", "PAUZA"):
            self.zastav_aktivni(poznamka="nacteni nove konfigurace", duvod="PRERUSENO")
            poznamka = "Předchozí běžící výpočet byl zastaven.\n"

        self.konfigurace = nova
        self.nastaveni = nastaveni_z_konfigurace(nova)
        self.beh = None
        self.stav = "PRIPRAVENO"
        radky = ["[OK] Načtena konfigurace: %s" % skutecna_cesta]
        radky.extend(nova.popis())
        radky.append("Nastavení běhu: %s | procesy: %d | max. uložit: %s" % (
            popis_rezimu(self.nastaveni), self.nastaveni.procesy,
            text_efektivniho_ulozeni(self.nastaveni),
        ))
        radky.append("Připraveno. Napiš 'start' pro spuštění výpočtu (nebo 'napoveda').")
        return poznamka + "\n".join(radky)

    def priprav_beh(self, konfigurace):
        """Připraví výpočet z již hotového objektu Konfigurace.

        Používá ho interaktivní aplikace, která sestaví Konfiguraci z lékařů,
        dostupností a pravidel projektu (bez načítání textového souboru).
        """
        if self.stav in ("BEZI", "PAUZA"):
            self.zastav_aktivni(poznamka="nova konfigurace", duvod="PRERUSENO")
        self.konfigurace = konfigurace
        self.nastaveni = nastaveni_z_konfigurace(konfigurace)
        self.beh = None
        self.stav = "PRIPRAVENO"
        return self.nastaveni

    # ------------------------------------------------------------------
    # Spuštění a průběh výpočtu
    # ------------------------------------------------------------------

    def _vytvor_run_id(self):
        zaklad = datetime.now().strftime("%Y%m%d-%H%M%S") + "-%d" % os.getpid()
        kandidat = zaklad
        cislo = 2
        while os.path.exists(os.path.join(self.logy_dir, "beh-" + kandidat)):
            kandidat = "%s-%d" % (zaklad, cislo)
            cislo += 1
        return kandidat

    def _prijmout_pocatecni_reseni(self, beh, rozpis, skore):
        """Zpracuje řešení nalezené ještě při dělení úkolů (před spuštěním procesů)."""
        nastaveni = beh.nastaveni
        if nastaveni.rezim == "LIMIT" and beh.nalezeno_celkem >= nastaveni.limit:
            return
        if nastaveni.rezim == "LIMIT":
            ulozit = True
        else:
            ulozit = nastaveni.max_ulozit is None or len(beh.ulozene) < nastaveni.max_ulozit
        if ulozit:
            beh.ulozene.append((rozpis, skore))
        elif not beh.omezeni_ulozeni_oznamenano:
            beh.omezeni_ulozeni_oznamenano = True
            if beh.log is not None:
                beh.log.zapis(
                    "LIMIT_ULOZENI",
                    "dalsi reseni se pocitaji, ale neukladaji (max_ulozit=%s)" % nastaveni.max_ulozit,
                )
        beh.nalezeno_celkem += 1
        if nastaveni.rezim == "LIMIT" and beh.nalezeno_celkem >= nastaveni.limit:
            beh.dosazeno_limitu = True
            if beh.log is not None:
                beh.log.zapis("LIMIT_DOSAZEN", "nalezeno %d reseni" % beh.nalezeno_celkem, sync=True)

    def _prijmout_davku(self, beh, id_pracovnika, id_ulohy, davka, celkem_v_ulaze):
        """Zpracuje dávku řešení od pracovního procesu.

        celkem_v_ulaze je kumulativní počet řešení nalezených v této úloze
        (včetně těch, která se už neposílají kvůli naplněnému max_ulozit).
        """
        if not isinstance(davka, list):
            davka = []
        if not isinstance(celkem_v_ulaze, int) or celkem_v_ulaze < 0:
            return
        nastaveni = beh.nastaveni

        if nastaveni.rezim == "LIMIT":
            if beh.dosazeno_limitu:
                return
            for polozka in davka:
                if beh.dosazeno_limitu:
                    break
                if not isinstance(polozka, (tuple, list)) or len(polozka) != 2:
                    continue
                if len(beh.ulozene) >= nastaveni.limit:
                    break
                rozpis, skore = polozka
                beh.ulozene.append((rozpis, skore))
                beh.nalezeno_celkem += 1
                if id_pracovnika in beh.stav_pracovniku:
                    beh.stav_pracovniku[id_pracovnika]["nalezeno"] += 1
                if beh.nalezeno_celkem >= nastaveni.limit:
                    beh.dosazeno_limitu = True
                    if beh.konec_event is not None:
                        beh.konec_event.set()
                        beh.pauza.clear()
                        if beh.zastavovani_od is None:
                            beh.zastavovani_od = time.monotonic()
                    if beh.misto is not None:
                        beh.misto.value = 0
                    if beh.log is not None:
                        beh.log.zapis(
                            "LIMIT_DOSAZEN",
                            "nalezeno %d reseni, zastavuji pracovniky" % beh.nalezeno_celkem,
                            sync=True,
                        )
            return

        # Režim BEZ OMEZENÍ: všechny nalezené řešení počítáme podle kumulativních počtů.
        stary = beh.pocet_uloh.get(id_ulohy, 0)
        if celkem_v_ulaze > stary:
            rozdil = celkem_v_ulaze - stary
            beh.pocet_uloh[id_ulohy] = celkem_v_ulaze
            beh.nalezeno_celkem += rozdil
            if id_pracovnika in beh.stav_pracovniku:
                beh.stav_pracovniku[id_pracovnika]["nalezeno"] += rozdil

        limit_ulozeni = nastaveni.max_ulozit
        for polozka in davka:
            if limit_ulozeni is not None and len(beh.ulozene) >= limit_ulozeni:
                break
            if not isinstance(polozka, (tuple, list)) or len(polozka) != 2:
                continue
            rozpis, skore = polozka
            beh.ulozene.append((rozpis, skore))

        if (limit_ulozeni is not None and len(beh.ulozene) >= limit_ulozeni
                and beh.nalezeno_celkem > len(beh.ulozene)
                and not beh.omezeni_ulozeni_oznamenano):
            beh.omezeni_ulozeni_oznamenano = True
            if beh.log is not None:
                beh.log.zapis(
                    "LIMIT_ULOZENI",
                    "dalsi reseni se pocitaji, ale neukladaji (max_ulozit=%s)" % limit_ulozeni,
                )
        if beh.misto is not None:
            if limit_ulozeni is None:
                hodnota = -1
            else:
                hodnota = max(0, limit_ulozeni - len(beh.ulozene))
            beh.misto.value = hodnota

    def _zpracuj_zpravu(self, beh, zprava):
        """Zpracuje jednu zprávu z fronty výsledků."""
        if not isinstance(zprava, tuple) or not zprava:
            return
        typ = zprava[0]
        if typ == "davka" and len(zprava) == 5:
            _, id_pracovnika, id_ulohy, davka, celkem_v_ulaze = zprava
            self._prijmout_davku(beh, id_pracovnika, id_ulohy, davka, celkem_v_ulaze)
        elif typ == "stav" and len(zprava) == 3 and isinstance(zprava[2], dict):
            id_pracovnika = zprava[1]
            udaje = zprava[2]
            stary = beh.stav_pracovniku.get(id_pracovnika, {
                "stav": "startuje", "uloha": None, "uzly": 0, "nalezeno": 0,
            })
            novy_stav = udaje.get("stav", stary["stav"])
            if stary["stav"] == "chyba" and novy_stav == "hotovo":
                novy_stav = "chyba"
            beh.stav_pracovniku[id_pracovnika] = {
                "stav": novy_stav,
                "uloha": udaje.get("uloha", None),
                "uzly": udaje.get("uzly", stary.get("uzly", 0)),
                # Počet řešení bereme z hlavního procesu (přijatá řešení),
                # aby čísla v tabulce souhlasila s celkovým počtem.
                "nalezeno": stary.get("nalezeno", 0),
            }
        elif typ == "uloha_hotova" and len(zprava) == 3:
            _, id_pracovnika, id_ulohy = zprava
            beh.hotovo_ukolu += 1
            if beh.log is not None:
                beh.log.zapis(
                    "ULOHA_HOTOVA",
                    "pracovnik %d dokoncil ulohu %d (%d/%d)" % (
                        id_pracovnika, id_ulohy, beh.hotovo_ukolu, beh.celkem_ukolu
                    ),
                )
        elif typ == "chyba" and len(zprava) == 3:
            _, id_pracovnika, text = zprava
            beh.chyba_text = str(text)
            if id_pracovnika in beh.stav_pracovniku:
                beh.stav_pracovniku[id_pracovnika]["stav"] = "chyba"
            if beh.log is not None:
                beh.log.zapis("CHYBA", "pracovnik %d: %s" % (id_pracovnika, text), sync=True)
            if beh.konec_event is not None:
                beh.konec_event.set()
                beh.pauza.clear()
                if beh.zastavovani_od is None:
                    beh.zastavovani_od = time.monotonic()

    def _vyber_zpravy(self, beh):
        """Vytáhne z fronty všechny aktuálně dostupné zprávy."""
        if beh.vysledky is None:
            return
        while True:
            try:
                zprava = beh.vysledky.get_nowait()
            except queue.Empty:
                break
            except (EOFError, OSError, ValueError):
                break
            self._zpracuj_zpravu(beh, zprava)

    def _zastav_procesy(self, beh, cas=1.5):
        """Zastaví pracovní procesy: nejdřív slušně, po timeoutu tvrdě."""
        if beh.konec_event is not None:
            beh.konec_event.set()
        if beh.pauza is not None:
            beh.pauza.clear()
        zacatek = time.monotonic()
        while True:
            self._vyber_zpravy(beh)
            zive = [p for p in beh.procesy if p.is_alive()]
            if not zive:
                break
            if time.monotonic() - zacatek > cas:
                for p in zive:
                    try:
                        p.terminate()
                    except Exception:
                        pass
                for p in zive:
                    try:
                        p.join(timeout=0.5)
                    except Exception:
                        pass
                for p in zive:
                    if p.is_alive():
                        try:
                            p.kill()
                        except Exception:
                            pass
                break
            time.sleep(0.02)
        for p in beh.procesy:
            try:
                p.join(timeout=0.5)
            except Exception:
                pass
        self._vyber_zpravy(beh)

    def _zavri_fronty(self, beh):
        """Uzavře fronty po skončení nebo zastavení běhu."""
        if beh.odpojeno:
            return
        beh.odpojeno = True
        if beh.ukoly is not None:
            try:
                beh.ukoly.cancel_join_thread()
            except Exception:
                pass
            try:
                beh.ukoly.close()
            except Exception:
                pass
            beh.ukoly = None
        if beh.vysledky is not None:
            try:
                beh.vysledky.close()
            except Exception:
                pass
            try:
                beh.vysledky.join_thread()
            except Exception:
                pass
            beh.vysledky = None

    def _zkontroluj_exitkody(self, beh):
        """Zkontroluje, zda některý pracovní proces nespadl bez zprávy o chybě."""
        if beh.dosazeno_limitu or beh.casovac_vyprsel or beh.zastavovani_od is not None:
            return
        for poradi, proces in enumerate(beh.procesy, start=1):
            if proces.exitcode not in (0, None) and beh.chyba_text is None:
                beh.chyba_text = "Pracovní proces č. %d skončil s kódem %s." % (poradi, proces.exitcode)
                if beh.log is not None:
                    beh.log.zapis("CHYBA", beh.chyba_text, sync=True)

    def _urci_duvod(self, beh):
        if beh.chyba_text is not None:
            return "CHYBA"
        if beh.dosazeno_limitu:
            return "LIMIT"
        if beh.casovac_vyprsel:
            return "TIMEOUT"
        if beh.nalezeno_celkem == 0 and beh.duvod_bez_reseni:
            return "BEZ_RESENI"
        return "HOTOVO"

    def _popis_duvodu(self, beh, duvod):
        if duvod == "LIMIT":
            return "Dosažen limit %d nalezených řešení." % beh.nastaveni.limit
        if duvod == "TIMEOUT":
            return "Vypršel časový limit %s s." % text_cisla(beh.nastaveni.timeout)
        if duvod == "CHYBA":
            return "Výpočet byl ukončen kvůli chybě pracovního procesu."
        if duvod == "BEZ_RESENI":
            return "Žádné přípustné řešení neexistuje."
        if duvod == "PRERUSENO":
            return "Výpočet byl přerušen."
        return "Prohledány všechny větve hledání."

    def _uzavri_beh(self, beh, duvod):
        """Dokončí běh, zapíše log, uvolní prostředky a vrátí textový souhrn."""
        if beh.konec is None:
            beh.konec = time.monotonic()
        beh.cas = max(0.0, beh.konec - beh.zacatek)
        self._zavri_fronty(beh)
        for id_pracovnika, stav in beh.stav_pracovniku.items():
            if stav["stav"] not in ("hotovo", "chyba"):
                stav["stav"] = "hotovo"
            stav["uloha"] = None
        duvod_text = self._popis_duvodu(beh, duvod)
        poznamky = []
        if duvod == "BEZ_RESENI" and beh.duvod_bez_reseni:
            poznamky.append(beh.duvod_bez_reseni)
        if duvod == "TIMEOUT":
            poznamky.append("Počítají se jen řešení nalezená do vypršení limitu (pauza se do času počítá).")
        if beh.nastaveni.rezim == "BEZ" and beh.nastaveni.max_ulozit is not None:
            if beh.nalezeno_celkem > len(beh.ulozene):
                poznamky.append(
                    "Uloženo bylo jen prvních %d řešení (max_ulozit=%s); ostatní byla spočítána, ale neuložena."
                    % (len(beh.ulozene), text_max_ulozit(beh.nastaveni.max_ulozit))
                )
        if beh.chyba_text:
            radky_chyby = [r for r in beh.chyba_text.strip().splitlines() if r.strip()]
            kratce = radky_chyby[-1] if radky_chyby else beh.chyba_text
            poznamky.append("Chyba: %s (podrobnosti jsou v logu)." % kratce[:300])
        if beh.log is not None and beh.log.chyba:
            poznamky.append("Pozor: zápis logu selhal: %s" % beh.log.chyba)

        beh.duvod = duvod
        beh.duvod_text = duvod_text
        beh.poznamka = " ".join(poznamky)
        beh.hotovo = True
        self.stav = "HOTOVO"
        self.posledni_log_dir = beh.log_dir

        if beh.log is not None:
            beh.log.zapis(
                "KONEC",
                "%s | nalezeno=%d | ulozeno=%d | cas=%s | poznámka=%s" % (
                    duvod, beh.nalezeno_celkem, len(beh.ulozene), format_cas(beh.cas), beh.poznamka
                ),
                sync=True,
            )
            beh.log.close()
            beh.log = None
        return self._text_dokonceni(beh)

    def _text_dokonceni(self, beh):
        radky = ["HOTOVO – " + beh.duvod_text]
        radky.append("Nalezeno celkem: %d řešení, uloženo: %d, doba výpočtu: %s." % (
            beh.nalezeno_celkem, len(beh.ulozene), format_cas(beh.cas or 0.0)
        ))
        if beh.poznamka:
            radky.append(beh.poznamka)
        radky.append("Logy běhu: %s" % beh.log_dir)
        return "\n".join(radky)

    def zahaj_beh(self):
        """Vytvoří nový běh podle aktuální konfigurace a nastavení."""
        if self.konfigurace is None:
            return "Není načtená žádná konfigurace. Napiš např. 'nacti data/VO1.txt'."
        if self.konfigurace.kandidati is None:
            priprav_kandidaty(self.konfigurace)

        run_id = self._vytvor_run_id()
        log_dir = os.path.join(self.logy_dir, "beh-" + run_id)
        try:
            os.makedirs(log_dir, exist_ok=True)
        except OSError as chyba:
            return "CHYBA: Nepodařilo se vytvořit složku pro logy '%s': %s" % (log_dir, chyba)
        log = Logovani(os.path.join(log_dir, "hlavni.log"))
        if log.chyba:
            return "CHYBA: Nepodařilo se otevřít log '%s': %s" % (log.cesta, log.chyba)

        beh = Beh(run_id, log_dir, self.konfigurace.zdroj, self.nastaveni)
        beh.log = log
        self.beh = beh
        log.zapis(
            "START",
            "konfigurace=%s | rezim=%s | procesy=%d | max_ulozit=%s" % (
                beh.konfigurace_cesta, popis_rezimu(beh.nastaveni), beh.nastaveni.procesy,
                text_max_ulozit(beh.nastaveni.max_ulozit)
            ),
            sync=True,
        )

        cil_ukolu = max(8, beh.nastaveni.procesy * 4)
        try:
            ukoly, hotove, duvod_bez = priprav_ukoly(self.konfigurace, cil_ukolu=cil_ukolu)
        except Exception:
            beh.chyba_text = traceback.format_exc()
            beh.zacatek = time.monotonic()
            log.zapis("CHYBA", beh.chyba_text, sync=True)
            return self._uzavri_beh(beh, "CHYBA")

        beh.celkem_ukolu = len(ukoly)
        beh.duvod_bez_reseni = duvod_bez
        if duvod_bez:
            log.zapis("BEZ_RESENI", duvod_bez, sync=True)
        log.zapis("ROZDELENI", "ukolu=%d hotovych=%d duvod=%s" % (
            len(ukoly), len(hotove), duvod_bez or "-"
        ))

        beh.zacatek = time.monotonic()
        if beh.nastaveni.rezim == "TIMEOUT":
            beh.konec_limit = beh.zacatek + beh.nastaveni.timeout
        for rozpis in hotove:
            self._prijmout_pocatecni_reseni(beh, rozpis, ohodnot_rozpis(self.konfigurace, rozpis))

        if not ukoly or beh.dosazeno_limitu:
            if beh.dosazeno_limitu:
                duvod = "LIMIT"
            elif beh.nalezeno_celkem == 0 and duvod_bez:
                duvod = "BEZ_RESENI"
            else:
                duvod = "HOTOVO"
            return self._uzavri_beh(beh, duvod)

        try:
            beh.ukoly = multiprocessing.Queue()
            beh.vysledky = multiprocessing.Queue()
            beh.pauza = multiprocessing.Event()
            beh.konec_event = multiprocessing.Event()
            if beh.nastaveni.rezim == "LIMIT":
                pocatecni_misto = max(0, beh.nastaveni.limit - len(beh.ulozene))
            elif beh.nastaveni.max_ulozit is None:
                pocatecni_misto = -1
            else:
                pocatecni_misto = max(0, beh.nastaveni.max_ulozit - len(beh.ulozene))
            beh.misto = multiprocessing.RawValue("i", pocatecni_misto)
        except Exception:
            beh.chyba_text = traceback.format_exc()
            log.zapis("CHYBA", beh.chyba_text, sync=True)
            return self._uzavri_beh(beh, "CHYBA")

        for poradi, prefix in enumerate(ukoly, start=1):
            beh.ukoly.put((poradi, prefix))
        pocet_pracovniku = min(beh.nastaveni.procesy, len(ukoly))
        for _ in range(pocet_pracovniku):
            beh.ukoly.put(None)

        spustene = 0
        try:
            for i in range(1, pocet_pracovniku + 1):
                proces = multiprocessing.Process(
                    target=prace_pracovnika,
                    args=(
                        self.konfigurace, beh.ukoly, beh.vysledky, beh.pauza, beh.konec_event,
                        beh.misto, beh.log_dir, beh.run_id, i,
                    ),
                    name="Pracovnik-%d" % i,
                )
                proces.start()
                beh.procesy.append(proces)
                beh.pidy[i] = proces.pid
                beh.stav_pracovniku[i] = {"stav": "startuje", "uloha": None, "uzly": 0, "nalezeno": 0}
                spustene += 1
        except Exception:
            beh.chyba_text = traceback.format_exc()
            log.zapis("CHYBA", beh.chyba_text, sync=True)
            self._zastav_procesy(beh)
            return self._uzavri_beh(beh, "CHYBA")

        self.stav = "BEZI"
        log.zapis(
            "SPUSTENI",
            "pracovniku=%d ukolu=%d hotovych=%d" % (spustene, len(ukoly), len(hotove)),
            sync=True,
        )
        zprava = "Spuštěn výpočet: %d úkolů, %d pracovních procesů, režim %s." % (
            len(ukoly), spustene, popis_rezimu(beh.nastaveni)
        )
        if hotove:
            zprava += " Při dělení úkolů se rovnou našlo %d řešení." % len(hotove)
        zprava += "\nPříkazy během výpočtu: stav | pauza | pokracuj | restart | konec"
        return zprava

    def start(self):
        if self.konfigurace is None:
            return "Není načtená žádná konfigurace. Napiš např. 'nacti data/VO1.txt'."
        if self.stav in ("BEZI", "PAUZA"):
            return "Výpočet už běží. Pro spuštění od začátku použij 'restart'."
        return self.zahaj_beh()

    def restart(self):
        if self.konfigurace is None:
            return "Není načtená žádná konfigurace. Napiš např. 'nacti data/VO1.txt'."
        bylo_aktivni = self.stav in ("BEZI", "PAUZA")
        if bylo_aktivni:
            self.zastav_aktivni(poznamka="restart", duvod="PRERUSENO")
        text = self.zahaj_beh()
        if bylo_aktivni:
            return "Restartuji výpočet...\n" + text
        return text

    def pauza(self):
        if self.stav == "BEZI" and self.beh is not None:
            self.beh.pauza.set()
            self.stav = "PAUZA"
            if self.beh.log is not None:
                self.beh.log.zapis("PAUZA", "vypocet pozastaven", sync=True)
            return "Výpočet pozastaven (pauza). Pro pokračování napiš 'pokracuj'."
        if self.stav == "PAUZA":
            return "Výpočet už je pozastavený."
        if self.stav == "HOTOVO":
            return "Výpočet už skončil, není co pozastavit."
        return "Zrovna neběží žádný výpočet."

    def pokracuj(self):
        if self.stav == "PAUZA" and self.beh is not None:
            self.beh.pauza.clear()
            self.stav = "BEZI"
            if self.beh.log is not None:
                self.beh.log.zapis("POKRACUJ", "vypocet obnoven", sync=True)
            return "Výpočet pokračuje."
        if self.stav == "BEZI":
            return "Výpočet běží, není pozastavený."
        if self.stav == "HOTOVO":
            return "Výpočet už skončil."
        return "Zrovna neběží žádný výpočet."

    def zastav_aktivni(self, poznamka="", duvod="PRERUSENO"):
        """Zastaví běžící výpočet a uvolní prostředky (bez výpisu souhrnu)."""
        if self.beh is None or self.stav not in ("BEZI", "PAUZA"):
            return
        beh = self.beh
        konec = time.monotonic()
        self._zastav_procesy(beh)
        self._zavri_fronty(beh)
        if beh.log is not None:
            beh.log.zapis(
                "KONEC",
                "%s | %s | nalezeno=%d | ulozeno=%d" % (
                    duvod, poznamka, beh.nalezeno_celkem, len(beh.ulozene)
                ),
                sync=True,
            )
            beh.log.close()
            beh.log = None
        beh.hotovo = True
        beh.duvod = duvod
        beh.konec = konec
        self.posledni_log_dir = beh.log_dir
        self.beh = None
        self.stav = "PRIPRAVENO" if self.konfigurace is not None else "BEZ_KONFIGURACE"

    def zkontroluj_beh(self):
        """Pravidelně volaná metoda: vybírá výsledky, hlídá timeout a konec."""
        beh = self.beh
        if beh is None or self.stav not in ("BEZI", "PAUZA"):
            return
        self._vyber_zpravy(beh)
        if self.stav not in ("BEZI", "PAUZA"):
            return

        if (beh.nastaveni.rezim == "TIMEOUT" and not beh.casovac_vyprsel
                and beh.konec_limit is not None and time.monotonic() >= beh.konec_limit):
            beh.casovac_vyprsel = True
            if beh.konec_event is not None:
                beh.konec_event.set()
                beh.pauza.clear()
            if beh.zastavovani_od is None:
                beh.zastavovani_od = time.monotonic()
            if beh.log is not None:
                beh.log.zapis("TIMEOUT", "vyprsel casovy limit %s s" % text_cisla(beh.nastaveni.timeout), sync=True)

        # Když některý proces spadl (např. segfault) a ještě není důvod k zastavení,
        # ukončíme celý výpočet s chybou a nezasekneme se na čekání ostatních.
        if beh.zastavovani_od is None and beh.chyba_text is None:
            for poradi, proces in enumerate(beh.procesy, start=1):
                if not proces.is_alive() and proces.exitcode not in (0, None):
                    beh.chyba_text = "Pracovní proces č. %d skončil s kódem %s." % (poradi, proces.exitcode)
                    if beh.konec_event is not None:
                        beh.konec_event.set()
                        beh.pauza.clear()
                    beh.zastavovani_od = time.monotonic()
                    if beh.log is not None:
                        beh.log.zapis("CHYBA", beh.chyba_text, sync=True)
                    break

        zive = [p for p in beh.procesy if p.is_alive()]
        if beh.zastavovani_od is not None and zive:
            uplynulo = time.monotonic() - beh.zastavovani_od
            if uplynulo > 2.0 and not beh.terminovano:
                beh.terminovano = True
                for p in zive:
                    try:
                        p.terminate()
                    except Exception:
                        pass
            if uplynulo > 3.5:
                for p in zive:
                    if p.is_alive():
                        try:
                            p.kill()
                        except Exception:
                            pass

        if not zive:
            self._vyber_zpravy(beh)
            for p in beh.procesy:
                try:
                    p.join(timeout=1.0)
                except Exception:
                    pass
            self._vyber_zpravy(beh)
            self._zkontroluj_exitkody(beh)
            duvod = self._urci_duvod(beh)
            zprava = self._uzavri_beh(beh, duvod)
            self.tisk("\n" + zprava)

    # ------------------------------------------------------------------
    # Příkazy pro nastavení a zobrazení stavu
    # ------------------------------------------------------------------

    def prikaz_rezim(self, tokeny):
        try:
            rezim, hodnota = parsuj_rezim(tokeny)
        except ChybaKonfigurace as chyba:
            return "CHYBA: %s" % chyba
        self.nastaveni.rezim = rezim
        if rezim == "LIMIT":
            self.nastaveni.limit = hodnota
            self.nastaveni.timeout = None
        elif rezim == "TIMEOUT":
            self.nastaveni.timeout = hodnota
            self.nastaveni.limit = None
        else:
            self.nastaveni.limit = None
            self.nastaveni.timeout = None
        text = "Režim nastaven na: %s." % popis_rezimu(self.nastaveni)
        if self.stav in ("BEZI", "PAUZA"):
            text += " Změna se projeví až po příkazu 'restart' (aktuální běh pokračuje podle původního nastavení)."
        elif self.konfigurace is None:
            text += " Po načtení konfigurace se nastavení převezme ze souboru."
        return text

    def prikaz_procesy(self, hodnota_text):
        try:
            pocet = int(hodnota_text)
        except ValueError:
            return "CHYBA: Počet procesů musí být celé číslo v rozmezí 1 až 128."
        if pocet < 1 or pocet > 128:
            return "CHYBA: Počet procesů musí být v rozmezí 1 až 128."
        self.nastaveni.procesy = pocet
        text = "Počet pracovních procesů nastaven na %d." % pocet
        if self.stav in ("BEZI", "PAUZA"):
            text += " Změna se projeví až po příkazu 'restart'."
        return text

    def prikaz_max_ulozit(self, hodnota_text):
        hodnota = hodnota_text.strip()
        if bez_diakritiky(hodnota) == "vsechny":
            self.nastaveni.max_ulozit = None
            text = "Maximální počet uložených řešení nastaven na: všechny."
        else:
            try:
                maximum = int(hodnota)
            except ValueError:
                return "CHYBA: Hodnota musí být 'vsechny' nebo nezáporné celé číslo."
            if maximum < 0:
                return "CHYBA: Hodnota nesmí být záporná."
            self.nastaveni.max_ulozit = maximum
            text = "Maximální počet uložených řešení nastaven na: %d." % maximum
        if self.stav in ("BEZI", "PAUZA"):
            text += " Změna se projeví až po příkazu 'restart'."
        return text

    def _tabulka_pracovniku(self, beh):
        if not beh.stav_pracovniku:
            return "  (žádné pracovní procesy)"
        radky = ["  #   PID     Stav      Úloha   Uzly       Řešení"]
        preklad = {
            "hleda": "hledá", "ceka": "čeká", "hotovo": "hotovo",
            "startuje": "startuje", "chyba": "chyba", "pauza": "pauza",
        }
        for id_pracovnika in sorted(beh.stav_pracovniku):
            stav = beh.stav_pracovniku[id_pracovnika]
            zobrazeny = stav["stav"]
            if self.stav == "PAUZA" and not beh.hotovo and zobrazeny in ("hleda", "ceka", "startuje"):
                zobrazeny = "pauza"
            uloha = "-" if stav.get("uloha") is None else str(stav["uloha"])
            pid = beh.pidy.get(id_pracovnika, "-")
            radky.append("  %-3d %-7s %-9s %-7s %-10s %d" % (
                id_pracovnika, str(pid), preklad.get(zobrazeny, zobrazeny), uloha,
                str(stav.get("uzly", 0)), stav.get("nalezeno", 0),
            ))
        return "\n".join(radky)

    def _plynuly_cas(self, beh):
        if beh.cas is not None:
            return beh.cas
        if beh.zacatek is None:
            return 0.0
        return max(0.0, time.monotonic() - beh.zacatek)

    def stav_text(self):
        radky = []
        if self.beh is None:
            if self.konfigurace is None:
                radky.append("Stav: čekám na načtení konfigurace")
                radky.append("Konfigurace: žádná (napiš např. 'nacti data/VO1.txt')")
            else:
                radky.append("Stav: připraveno (výpočet ještě neběží)")
                radky.append("Konfigurace: %s" % self.konfigurace.zdroj)
            radky.append("Nastavení: %s | procesy: %d | max. uložit: %s" % (
                popis_rezimu(self.nastaveni), self.nastaveni.procesy,
                text_max_ulozit(self.nastaveni.max_ulozit),
            ))
            return "\n".join(radky)

        beh = self.beh
        if self.stav == "BEZI":
            slovo = "BĚŽÍ"
            if beh.dosazeno_limitu or beh.casovac_vyprsel or beh.zastavovani_od is not None:
                slovo += " (ukončuji se)"
        elif self.stav == "PAUZA":
            slovo = "POZASTAVENO"
        else:
            slovo = "HOTOVO"
        radky.append("Stav: %s" % slovo)
        radky.append("Konfigurace: %s" % beh.konfigurace_cesta)
        radky.append("Režim: %s | procesy: %d (spuštěno %d) | max. uložit: %s" % (
            popis_rezimu(beh.nastaveni), beh.nastaveni.procesy, len(beh.pidy),
            text_efektivniho_ulozeni(beh.nastaveni),
        ))
        radky.append("Čas: %s%s" % (
            format_cas(self._plynuly_cas(beh)),
            (" / limit %s s" % text_cisla(beh.nastaveni.timeout))
            if beh.nastaveni.rezim == "TIMEOUT" else "",
        ))
        if beh.nastaveni.rezim == "TIMEOUT" and not beh.hotovo and beh.konec_limit is not None:
            radky.append("Zbývá do limitu: %s" % format_cas(max(0.0, beh.konec_limit - time.monotonic())))
        radky.append("Nalezeno celkem: %d řešení | uloženo: %d | úkoly hotové: %d/%d" % (
            beh.nalezeno_celkem, len(beh.ulozene), beh.hotovo_ukolu, beh.celkem_ukolu
        ))
        if beh.hotovo:
            radky.append("Ukončení: %s" % beh.duvod_text)
            if beh.poznamka:
                radky.append("Poznámka: %s" % beh.poznamka)
            radky.append("Logy: %s" % beh.log_dir)
        radky.append("Pracovní procesy:")
        radky.append(self._tabulka_pracovniku(beh))
        return "\n".join(radky)

    def nastaveni_text(self):
        radky = [
            "Připravené nastavení:",
            "  Režim: %s" % popis_rezimu(self.nastaveni),
            "  Počet procesů: %d" % self.nastaveni.procesy,
            "  Max. uložit řešení: %s" % text_efektivniho_ulozeni(self.nastaveni),
        ]
        if self.stav in ("BEZI", "PAUZA") and self.beh is not None:
            radky.append("Aktuální běh používá: %s | procesy: %d." % (
                popis_rezimu(self.beh.nastaveni), self.beh.nastaveni.procesy
            ))
            radky.append("Změny nastavení se projeví až po příkazu 'restart'.")
        return "\n".join(radky)

    # ------------------------------------------------------------------
    # Výsledky, exporty a logy
    # ------------------------------------------------------------------

    def _beh_info(self, beh):
        if beh.duvod_text:
            duvod_text = beh.duvod_text
        elif self.stav in ("BEZI", "PAUZA"):
            duvod_text = "Výpočet stále běží (výstupy jsou průběžný stav)."
        else:
            duvod_text = ""
        return {
            "run_id": beh.run_id,
            "konfigurace": beh.konfigurace_cesta,
            "rezim_text": popis_rezimu(beh.nastaveni),
            "duvod_text": duvod_text,
            "nalezeno_celkem": beh.nalezeno_celkem,
            "cas": self._plynuly_cas(beh),
            "poznamka": beh.poznamka,
        }

    def prikaz_vypis(self, argument_text):
        if self.beh is None:
            return "Zatím není k dispozici žádný výpočet. Načti konfiguraci a spusť 'start'."
        beh = self.beh
        argument = bez_diakritiky(argument_text.strip())
        if not beh.ulozene:
            if beh.nalezeno_celkem > 0:
                return "Celkem bylo nalezeno %d řešení, ale žádné nebylo uloženo (max_ulozit=%s)." % (
                    beh.nalezeno_celkem, text_max_ulozit(beh.nastaveni.max_ulozit)
                )
            return "Zatím nebylo nalezeno žádné řešení."
        if argument == "vse":
            casti = ["Celkem uloženo %d řešení:" % len(beh.ulozene)]
            for poradi, (rozpis, skore) in enumerate(beh.ulozene, start=1):
                casti.append("")
                casti.append(vypis_tabulku(self.konfigurace, rozpis, cislo=poradi, skore=skore))
            return "\n".join(casti)
        if argument == "":
            cislo = 1
        else:
            try:
                cislo = int(argument)
            except ValueError:
                return "CHYBA: Použití: vypis [cislo|vse] (např. vypis 1 nebo vypis vse)."
        if cislo < 1 or cislo > len(beh.ulozene):
            if cislo >= 1 and cislo <= beh.nalezeno_celkem:
                return "Rozpis č. %d není uložen (uloženo je jen prvních %d z celkem %d řešení)." % (
                    cislo, len(beh.ulozene), beh.nalezeno_celkem
                )
            return "CHYBA: Rozpis č. %d není k dispozici (uloženo je %d řešení)." % (cislo, len(beh.ulozene))
        rozpis, skore = beh.ulozene[cislo - 1]
        return vypis_tabulku(self.konfigurace, rozpis, cislo=cislo, skore=skore)

    def prikaz_uloz(self, adresa_text):
        if self.beh is None or self.konfigurace is None:
            return "Není co uložit. Nejdřív načti konfiguraci a spusť výpočet."
        beh = self.beh
        adresa = adresa_text.strip().strip('"').strip("'")
        if not adresa:
            adresa = os.path.join(self.vystupy_dir, "beh-" + beh.run_id)
        try:
            vysledek = uloz_vystupy(self.konfigurace, self._beh_info(beh), beh.ulozene, adresa)
        except OSError as chyba:
            return "CHYBA při ukládání výstupů: %s" % chyba
        radky = ["Výstupy uloženy do složky: %s" % vysledek["adresar"]]
        radky.append("  HTML přehled: %s" % vysledek["html"])
        radky.append("  CSV tabulka:  %s" % vysledek["csv"])
        if vysledek["kalendare"]:
            radky.append("  Kalendáře .ics: %d souborů (pro rozpis č. 1) ve složce %s" % (
                len(vysledek["kalendare"]), os.path.join(adresa, "kalendar")
            ))
        else:
            radky.append("  Kalendáře .ics: žádné (nebylo uloženo žádné řešení)")
        if self.stav in ("BEZI", "PAUZA"):
            radky.append("Pozn.: výpočet stále běží, výstupy zachycují stav v okamžiku uložení.")
        return "\n".join(radky)

    def prikaz_kalendar(self, tokeny):
        if self.beh is None or self.konfigurace is None:
            return "Není co exportovat. Nejdřív načti konfiguraci a spusť výpočet."
        beh = self.beh
        if not beh.ulozene:
            return "Zatím není uloženo žádné řešení, není co exportovat do kalendáře."
        cislo = 1
        adresa = ""
        if len(tokeny) >= 2:
            if tokeny[1].isdigit():
                cislo = int(tokeny[1])
                adresa = " ".join(tokeny[2:]).strip()
            else:
                adresa = " ".join(tokeny[1:]).strip()
        adresa = adresa.strip('"').strip("'")
        if cislo < 1 or cislo > len(beh.ulozene):
            return "CHYBA: Rozpis č. %d není uložen (uloženo je %d řešení)." % (cislo, len(beh.ulozene))
        if not adresa:
            adresa = os.path.join(self.vystupy_dir, "beh-" + beh.run_id, "kalendar-%d" % cislo)
        try:
            soubory = uloz_kalendar(
                self.konfigurace, beh.ulozene[cislo - 1][0], adresa, cislo=cislo, run_id=beh.run_id
            )
        except OSError as chyba:
            return "CHYBA při ukládání kalendářů: %s" % chyba
        radky = ["Kalendáře .ics pro rozpis č. %d uloženy do složky: %s" % (cislo, adresa)]
        radky.append("Vytvořeno %d souborů (pro každého lékaře jeden):" % len(soubory))
        for cesta in soubory[:12]:
            radky.append("  " + cesta)
        if len(soubory) > 12:
            radky.append("  ... a další")
        radky.append("Soubor .ics lze otevřít v kalendáři (Google, Outlook, Apple Kalendář apod.).")
        return "\n".join(radky)

    def prikaz_log(self):
        log_dir = self.beh.log_dir if self.beh is not None else self.posledni_log_dir
        if log_dir is None or not os.path.isdir(log_dir):
            return "Zatím nejsou k dispozici žádné logy (spusť výpočet příkazem 'start')."
        cesty = []
        for nazev in ("hlavni.log",):
            cesta = os.path.join(log_dir, nazev)
            if os.path.isfile(cesta):
                cesty.append(cesta)
        for nazev in sorted(os.listdir(log_dir)):
            if nazev.startswith("pracovnik-") and nazev.endswith(".log"):
                cesty.append(os.path.join(log_dir, nazev))
        radky = ["Logy běhu: %s" % log_dir]
        radky.append("Soubory: %s" % ", ".join(os.path.basename(c) for c in cesty))
        radky.extend(posledni_radky(cesty, pocet=10))
        return "\n".join(radky)

    # ------------------------------------------------------------------
    # Úklid při ukončení aplikace
    # ------------------------------------------------------------------

    def shutdown(self):
        """Ukončí případný běžící výpočet a uvolní všechny procesy."""
        if self.stav in ("BEZI", "PAUZA"):
            self.zastav_aktivni(poznamka="ukonceni aplikace", duvod="PRERUSENO")
        if self.beh is not None and self.beh.log is not None:
            self.beh.log.close()
            self.beh.log = None
