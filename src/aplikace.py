"""Interaktivní konzolové rozhraní aplikace Plánování služeb lékařů.

Aplikace se ovládá krátkými příkazy (jedno písmeno / číslo) v přehledném
menu. Uživatel si sám vytváří lékaře, jejich dostupnost, pravidla a rozpisy;
v aplikaci nejsou žádná předvyplněná data.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import os
import queue
import sys
import threading
import traceback
from datetime import date, timedelta

if not __package__:
    # Umožní spustit tento soubor přímo (např. tlačítkem Run v PyCharmu).
    # Stejný kód se spustí i v potomkovi při multiprocessing spawn, proto
    # podmínka nezávisí na __name__ (potomek má __name__ == "__mp_main__").
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = "src"

from .konfigurace import bez_diakritiky, DENNI, NOCNI, text_lekaru
from .kontrola import diagnostika_pokryti
from .ridici import KOREN_PROJEKTU, Ridici, popis_rezimu
from .projekt import (
    Projekt, parsuj_datum, parsuj_dny_v_tydnu, text_dnu_v_tydnu, parsuj_rozsah_dnu,
    format_datum, format_obdobi, text_dni, bezpecny_nazev_souboru, seznam_projektu,
    NAZVY_TYPU, NAZVY_OBLASTI, NAZVY_ROZSAHU, DNY_ZKRATKY,
    KATALOG_KVALIFIKACI, text_katalogu_kvalifikaci, parsuj_cisla, parsuj_kvalifikace,
    validuj_telefon, validuj_email,
)
from .export_rozpisu import vypis_tabulku, exportuj_rozpis, otevri_v_prohlizeci


class UkoncitAplikaci(Exception):
    """Ukončení celé aplikace (příkaz konec, EOF nebo Ctrl+C)."""


def _p(text=""):
    print(text, flush=True)


def _klic(text):
    """Normalizace krátkého příkazu: malá písmena, bez diakritiky a mezer."""
    return bez_diakritiky((text or "").strip()).lower()


def _vstupni_vlak(fronta):
    """Pomocné vlákno: čte řádky z klávesnice bez výzvy (výzvu tiskne hlavní vlákno)."""
    while True:
        try:
            radek = input()
        except (EOFError, KeyboardInterrupt):
            fronta.put(None)
            return
        fronta.put(radek)


class Rozhrani:
    """Interaktivní menu nad projektem, hledačem a exporty."""

    def __init__(self, data_dir, logy_dir, vystupy_dir, fronta_vstupu):
        self.data_dir = data_dir
        self.logy_dir = logy_dir
        self.vystupy_dir = vystupy_dir
        self.fronta = fronta_vstupu
        os.makedirs(self.data_dir, exist_ok=True)
        self.cesta_projektu = os.path.join(self.data_dir, "projekt.json")
        self.ridici = Ridici(logy_dir=self.logy_dir, vystupy_dir=self.vystupy_dir, tisk=_p)
        self.projekt = Projekt()
        self.nacteny_projekt = False
        if os.path.isfile(self.cesta_projektu):
            try:
                self.projekt = Projekt.nacti(self.cesta_projektu)
                self.nacteny_projekt = True
            except ValueError as chyba:
                _p("POZOR: %s" % chyba)
                _p("Spouštím prázdný projekt; původní soubor přepíšu až při první změně.")

    # ------------------------------------------------------------------
    # Vstup a pomocné funkce
    # ------------------------------------------------------------------

    def cti(self, vyzva=None):
        """Vypíše výzvu a přečte řádek. Při EOF/None ukončí aplikaci."""
        if vyzva:
            _p(vyzva)
        print("> ", end="", flush=True)
        while True:
            try:
                radek = self.fronta.get(timeout=0.2)
            except queue.Empty:
                continue
            if radek is None:
                raise UkoncitAplikaci("Konec vstupu")
            return radek.strip()

    def ano(self, otazka, vychozi=True):
        while True:
            odpoved = _klic(self.cti(otazka))
            if not odpoved:
                return vychozi
            if odpoved in ("a", "ano", "y", "yes", "1"):
                return True
            if odpoved in ("n", "ne", "no", "0"):
                return False
            _p("Odpověz A (ano) nebo N (ne).")

    def nacti_int(self, vyzva, vychozi=None, minimum=None, maximum=None):
        while True:
            text = self.cti(vyzva)
            if not text:
                if vychozi is not None:
                    return vychozi
                _p("Zadej celé číslo.")
                continue
            try:
                hodnota = int(text)
            except ValueError:
                _p("CHYBA: Zadej celé číslo.")
                continue
            if minimum is not None and hodnota < minimum:
                _p("CHYBA: Hodnota musí být alespoň %d." % minimum)
                continue
            if maximum is not None and hodnota > maximum:
                _p("CHYBA: Hodnota musí být nejvýše %d." % maximum)
                continue
            return hodnota

    def nacti_float(self, vyzva, vychozi, minimum=0.001):
        while True:
            text = self.cti(vyzva)
            if not text:
                return vychozi
            try:
                hodnota = float(text.replace(",", "."))
            except ValueError:
                _p("CHYBA: Zadej číslo (např. 10 nebo 2,5).")
                continue
            if hodnota < minimum:
                _p("CHYBA: Hodnota musí být alespoň %s." % minimum)
                continue
            return hodnota

    def nacti_datum(self, vyzva, vychozi=None):
        while True:
            text = self.cti(vyzva)
            if not text:
                if vychozi is not None:
                    return vychozi
                _p("Zadej datum.")
                continue
            try:
                return parsuj_datum(text)
            except ValueError as chyba:
                _p("CHYBA: %s" % chyba)

    def nacti_dny_tydnu(self, vyzva, vychozi_text=None):
        """Přečte dny v týdnu; prázdný vstup vrátí None (ponechat)."""
        while True:
            text = self.cti(vyzva)
            if not text:
                return None
            try:
                return parsuj_dny_v_tydnu(text)
            except ValueError as chyba:
                _p("CHYBA: %s" % chyba)

    def nacti_smenu(self, vyzva="Směna [d/n]:", povolit_prazdne=False):
        while True:
            t = _klic(self.cti(vyzva))
            if not t and povolit_prazdne:
                return None
            if t in ("d", "denni", "den"):
                return DENNI
            if t in ("n", "nocni", "noc"):
                return NOCNI
            _p("Napiš d (denní) nebo n (noční).")

    def nacti_rozsah(self, vyzva="Dny [v = vše / vs = všední / vi = víkend] (Enter = vše):", vychozi="vse"):
        while True:
            text = self.cti(vyzva)
            try:
                if not text:
                    return vychozi
                return parsuj_rozsah_dnu(text)
            except ValueError as chyba:
                _p("CHYBA: %s" % chyba)

    def parsuj_vyber(self, text, pocet, vychozi_vse=True):
        """Převede '1,3-5' na seznam indexů 0..pocet-1; prázdné = vše (nebo chyba)."""
        return parsuj_cisla(text, pocet, vychozi_vse=vychozi_vse)

    def uloz(self):
        try:
            self.projekt.uloz(self.cesta_projektu)
            self.nacteny_projekt = True
            return True
        except OSError as chyba:
            _p("POZOR: projekt se nepodařilo uložit: %s" % chyba)
            return False

    # ------------------------------------------------------------------
    # Hlavní smyčka a menu
    # ------------------------------------------------------------------

    def uvod(self):
        _p("=" * 72)
        _p(" PLÁNOVÁNÍ SLUŽEB LÉKAŘŮ")
        _p(" Školní projekt – Python, pouze standardní knihovna")
        _p("=" * 72)
        if self.nacteny_projekt:
            _p("Načten projekt: %s (%d lékařů, %d rozpisů)" % (
                self.projekt.nazev, len(self.projekt.doktori), len(self.projekt.rozpisy)))
        else:
            _p("Vítej! Zatím tu nejsou žádní lékaři ani rozpisy – všechno si vytvoříš sám/sama.")
        _p("Data se automaticky ukládají do: %s" % self.cesta_projektu)
        _p("Nápověda kdykoli: N (v menu)")

    def vypis_menu(self):
        _p("")
        _p("-" * 72)
        _p(" HLAVNÍ MENU   |   Projekt: %s   |   Lékaři: %d   |   Rozpisy: %d" % (
            self.projekt.nazev, len(self.projekt.doktori), len(self.projekt.rozpisy)))
        _p("-" * 72)
        _p("  [L] Lékaři       – přidat, upravit, smazat, vypsat (jméno, telefon, e-mail, kvalifikace)")
        _p("  [D] Dostupnost   – které dny a směny může kdo pracovat, volno / dovolená")
        _p("  [P] Pravidla     – obsazení směn, počty služeb, vztahy, kvalifikace, preference")
        _p("  [R] Rozpisy      – vytvořit nový rozpis, zobrazit, upravit, exportovat")
        _p("  [S] Projekt      – uložit jako, načíst jiný, nový prázdný projekt")
        _p("  [N] Nápověda")
        _p("  [K] Konec")
        if not self.projekt.doktori:
            _p("  Tip: začni volbou L → P (přidat lékaře).")

    def spustit(self):
        self.uvod()
        while True:
            self.vypis_menu()
            volba = _klic(self.cti())
            try:
                if volba in ("l", "lekari", "doktori"):
                    self.menu_lekari()
                elif volba in ("d", "dostupnost"):
                    self.menu_dostupnost()
                elif volba in ("p", "pravidla"):
                    self.menu_pravidla()
                elif volba in ("r", "rozpisy", "rozpis"):
                    self.menu_rozpisy()
                elif volba in ("s", "projekt", "soubory"):
                    self.menu_projekt()
                elif volba in ("n", "napoveda", "pomoc", "?"):
                    self.vypis_napovedu()
                elif volba in ("k", "konec", "exit", "quit"):
                    raise UkoncitAplikaci("Konec")
                elif not volba:
                    continue
                else:
                    _p("Neznámá volba '%s'. Napiš N pro nápovědu." % volba)
            except UkoncitAplikaci:
                raise
            except (ValueError, OSError) as chyba:
                _p("CHYBA: %s" % chyba)
            except Exception:
                _p("Neočekávaná chyba:\n%s" % traceback.format_exc())

    def vypis_napovedu(self):
        _p("""
NÁPOVĚDA – jak na to
  1. L → P  Přidej lékaře: jméno, příjmení, telefon, e-mail (zvlášť, oba povinné),
            kvalifikace se vybírají jen čísly z katalogu (nepovinné).
  2. D → U  Přepínej jednotlivé dny a směny lékaře (čísla 1–7 denní, 8–14 noční;
            Enter uloží). Lze vypnout celou denní nebo celou noční směnu, ale ne obě.
     D → V  Přidej volno / dovolenou na konkrétní dny (třeba 8. 1. – 14. 1.).
  3. P → O  Nastav obsazení směn (kolik lékařů denně/nocně, všední/víkend).
     Ostatní pravidla (P) jsou nepovinná – výchozí je max. 1 služba na den
     a zákaz denní služby hned po noční.
  4. R → N  Vytvoř nový rozpis: vyber období (příští týden, měsíc, vlastní),
            zaškrtni lékaře a zvol způsob hledání.
  5. R → V  Zobraz rozpis, R → U ho ručně uprav, R → E exportuj HTML/PDF, CSV
            a kalendáře .ics pro lékaře.
  6. S      Ulož projekt jinam, načti jiný nebo vytvoř nový prázdný projekt.

BĚHEM GENEROVÁNÍ můžeš psát:
  s = stav výpočtu, p = pauza, o = pokračuj, r = restart,
  x = přerušit výpočet a vrátit se do menu, k = konec celé aplikace.

KRÁTKÉ PŘÍKAZY: všude funguje Z = zpět, Enter u otázek často znamená výchozí
hodnotu (např. ponechat současnou). Čísla lékařů se zadávají podle seznamu.
""")

    # ------------------------------------------------------------------
    # Lékaři
    # ------------------------------------------------------------------

    def menu_lekari(self):
        while True:
            _p("\n--- LÉKAŘI (celkem %d) ---" % len(self.projekt.doktori))
            _p("  [P] Přidat lékaře")
            _p("  [V] Vypsat lékaře")
            _p("  [U] Upravit lékaře")
            _p("  [S] Smazat lékaře")
            _p("  [Z] Zpět")
            volba = _klic(self.cti())
            if volba in ("p", "+"):
                self.pridat_doktora()
            elif volba in ("v", "w"):
                self.vypis_doktory()
            elif volba in ("u", "e"):
                self.upravit_doktora()
            elif volba in ("s", "-", "d"):
                self.smazat_doktora()
            elif volba in ("z", ""):
                return
            else:
                _p("Neznámá volba.")

    def vypis_doktory(self):
        if not self.projekt.doktori:
            _p("Zatím žádní lékaři. Přidej je přes L → P.")
            return
        _p("\nLÉKAŘI (celkem %d):" % len(self.projekt.doktori))
        for i, d in enumerate(self.projekt.doktori, start=1):
            _p("  %d) %s" % (i, d.nazev))
            _p("     Telefon: %s | E-mail: %s" % (d.telefon_text, d.email_text))
            _p("     Kvalifikace: %s" % d.kvalifikace_text)
            _p("     Dostupnost: %s" % d.popis_dostupnosti())

    def vyber_doktora(self, vyzva="Vyber lékaře", vyloucit=None):
        if not self.projekt.doktori:
            _p("Zatím žádní lékaři. Přidej je přes L → P.")
            return None
        vyloucit = set(vyloucit or [])
        kandidati = [d for d in self.projekt.doktori if d.id not in vyloucit]
        if not kandidati:
            _p("Žádný další lékař k dispozici.")
            return None
        for i, d in enumerate(kandidati, start=1):
            _p("  %d) %s" % (i, d.nazev))
        while True:
            text = self.cti(vyzva + " (číslo, Enter = zpět):")
            if not text:
                return None
            try:
                cislo = int(text)
            except ValueError:
                _p("Zadej číslo ze seznamu.")
                continue
            if 1 <= cislo <= len(kandidati):
                return kandidati[cislo - 1]
            _p("Číslo musí být 1 až %d." % len(kandidati))

    def vyber_vice_doktoru(self, kandidati, vyzva, vychozi_vse=True):
        for i, d in enumerate(kandidati, start=1):
            _p("  %d) %s" % (i, d.nazev))
        while True:
            text = self.cti(vyzva)
            if text in ("z", "Z"):
                return None
            try:
                indexy = self.parsuj_vyber(text, len(kandidati), vychozi_vse=vychozi_vse)
                return [kandidati[i] for i in indexy]
            except ValueError as chyba:
                _p("CHYBA: %s" % chyba)

    def vypis_katalog(self):
        _p("Katalog kvalifikací (vybírá se jen čísly):")
        _p(text_katalogu_kvalifikaci())

    def nacti_kontakt(self, nazev, validacni_funkce, vyzva, vychozi=None, zakaz_zpet=False):
        """Načte telefon/e-mail a opakuje dotaz, dokud není hodnota platná."""
        while True:
            text = self.cti(vyzva)
            if not text:
                if vychozi is not None:
                    return vychozi
                _p("CHYBA: %s nesmí být prázdný." % nazev)
                continue
            if zakaz_zpet and _klic(text) == "z":
                return None
            try:
                return validacni_funkce(text)
            except ValueError as chyba:
                _p("CHYBA: %s" % chyba)

    def nacti_kvalifikace(self, vyzva, vychozi=None, zakaz_zpet=False):
        """Načte čísla kvalifikací z katalogu. Prázdné = výchozí / žádné."""
        self.vypis_katalog()
        while True:
            text = self.cti(vyzva)
            if zakaz_zpet and _klic(text) in ("z", "zpet"):
                return None
            if not text:
                return list(vychozi) if vychozi is not None else []
            if text.strip() == "-":
                return []
            try:
                return parsuj_kvalifikace(text)
            except ValueError as chyba:
                _p("CHYBA: %s" % chyba)

    def pridat_doktora(self):
        jmeno = self.cti("Jméno (Enter = zrušit):")
        if not jmeno:
            _p("Zrušeno.")
            return
        prijmeni = self.cti("Příjmení (Enter = zrušit):")
        if not prijmeni:
            _p("Zrušeno.")
            return
        telefon = self.nacti_kontakt(
            "Telefon", validuj_telefon,
            "Telefon (povinný, např. +420 777 123 456; Z = zrušit): ", zakaz_zpet=True)
        if telefon is None:
            _p("Zrušeno.")
            return
        email = self.nacti_kontakt(
            "E-mail", validuj_email,
            "E-mail (povinný, např. adam@email.cz; Z = zrušit): ", zakaz_zpet=True)
        if email is None:
            _p("Zrušeno.")
            return
        kvalifikace = self.nacti_kvalifikace(
            "Čísla kvalifikací, které lékař má (např. 1,3; Enter = žádné; Z = zrušit): ",
            zakaz_zpet=True)
        if kvalifikace is None:
            _p("Zrušeno.")
            return
        doktor = self.projekt.pridej_doktora(jmeno, prijmeni, telefon, email, kvalifikace)
        _p("Přidán lékař č. %d: %s" % (len(self.projekt.doktori), doktor.nazev))
        _p("  Telefon: %s | E-mail: %s" % (doktor.telefon_text, doktor.email_text))
        _p("  Kvalifikace: %s | Dostupnost: %s" % (doktor.kvalifikace_text, doktor.popis_dostupnosti()))
        self.uloz()
        if self.ano("Nastavit dostupnost hned? (můžeš přepínat jednotlivé dny a směny) [A/n]:", True):
            self.upravit_dostupnost_editor(doktor)

    def upravit_doktora(self):
        doktor = self.vyber_doktora("Kterého lékaře upravit")
        if doktor is None:
            return
        _p("Aktuální údaje:")
        _p("  Jméno a příjmení: %s" % doktor.nazev)
        _p("  Telefon: %s | E-mail: %s" % (doktor.telefon_text, doktor.email_text))
        _p("  Kvalifikace: %s" % doktor.kvalifikace_text)
        _p("  Dostupnost: %s" % doktor.popis_dostupnosti())
        jmeno = self.cti("Nové jméno (Enter = ponechat):")
        prijmeni = self.cti("Nové příjmení (Enter = ponechat):")
        telefon = self.nacti_kontakt(
            "Telefon", validuj_telefon,
            "Nový telefon (Enter = ponechat): ", vychozi=doktor.telefon)
        email = self.nacti_kontakt(
            "E-mail", validuj_email,
            "Nový e-mail (Enter = ponechat): ", vychozi=doktor.email)
        _p("Nynější kvalifikace: %s" % doktor.kvalifikace_text)
        kvalifikace = self.nacti_kvalifikace(
            "Nové kvalifikace – čísla z katalogu (Enter = ponechat, '-' = smazat): ",
            vychozi=list(doktor.kvalifikace))
        self.projekt.uprav_doktora(
            doktor.id, jmeno=jmeno or None, prijmeni=prijmeni or None,
            telefon=telefon, email=email, kvalifikace=kvalifikace,
        )
        _p("Uloženo: %s | telefon: %s | e-mail: %s | kvalifikace: %s" % (
            doktor.nazev, doktor.telefon_text, doktor.email_text, doktor.kvalifikace_text))
        self.uloz()
        if self.ano("Upravit dostupnost lékaře (jednotlivé dny a směny)? [A/n]:", True):
            self.upravit_dostupnost_editor(doktor)

    def smazat_doktora(self):
        doktor = self.vyber_doktora("Kterého lékaře smazat")
        if doktor is None:
            return
        if not self.ano("Opravdu smazat lékaře %s? [a/N]: " % doktor.nazev, False):
            _p("Nesmazáno.")
            return
        smazano = self.projekt.smaz_doktora(doktor.id)
        _p("Lékař smazán. Zároveň bylo smazáno pravidel, která na něj odkazovala: %d." % smazano)
        self.uloz()

    # ------------------------------------------------------------------
    # Dostupnost
    # ------------------------------------------------------------------

    def menu_dostupnost(self):
        while True:
            _p("\n--- DOSTUPNOST ---")
            _p("  [U] Upravit dostupnost lékaře (přepínat jednotlivé dny a směny)")
            _p("  [V] Přidat volno / dovolenou (konkrétní dny)")
            _p("  [S] Smazat volno / dovolenou")
            _p("  [P] Přehled dostupnosti všech lékařů")
            _p("  [Z] Zpět")
            volba = _klic(self.cti())
            if volba in ("u", "e"):
                doktor = self.vyber_doktora("Kterému lékaři upravit dostupnost")
                if doktor is not None:
                    self.nastav_dostupnost_doktora(doktor)
            elif volba in ("v", "+"):
                self.pridat_volno()
            elif volba in ("s", "-"):
                self.smazat_volno()
            elif volba in ("p", "w"):
                self.prehled_dostupnosti()
            elif volba in ("z", ""):
                return
            else:
                _p("Neznámá volba.")

    def popis_mrizky_dostupnosti(self, denni, nocni):
        denni_casti = []
        nocni_casti = []
        for i in range(7):
            denni_casti.append("%d %s=%s" % (i + 1, DNY_ZKRATKY[i], "ANO" if i in denni else "NE"))
            nocni_casti.append("%d %s=%s" % (i + 8, DNY_ZKRATKY[i], "ANO" if i in nocni else "NE"))
        return "  Denní: " + ", ".join(denni_casti) + "\n  Noční: " + ", ".join(nocni_casti)

    def upravit_dostupnost_editor(self, doktor):
        """Přepínání jednotlivých dnů a směn lékaře (ANO/NE) po jednom."""
        denni = set(doktor.dostupnost[DENNI])
        nocni = set(doktor.dostupnost[NOCNI])
        _p("\nDOSTUPNOST LÉKAŘE – %s" % doktor.nazev)
        _p("Čísla 1–7 = denní směna (1 = pondělí … 7 = neděle), 8–14 = noční směna (8 = pondělí … 14 = neděle).")
        while True:
            _p("")
            _p(self.popis_mrizky_dostupnosti(denni, nocni))
            _p("Zadej čísla pro přepnutí (např. '3' přepne středu denní, '4' čtvrtek denní, '8-14' celou noční).")
            _p("  [V] všechny dny na obou směnách ANO | [Z] všechny dny na obou směnách NE | [Q] zrušit | Enter = uložit")
            text = self.cti("Volba: ")
            if not text:
                if not denni and not nocni:
                    _p("CHYBA: Lékař nemůže pracovat ani na jedné směně – musí mít alespoň jeden den "
                       "na denní nebo noční směně. Zkus to znovu.")
                    continue
                self.projekt.nastav_dostupnost(doktor.id, denni, nocni)
                _p("Dostupnost uložena: %s" % doktor.popis_dostupnosti())
                self.uloz()
                return True
            klic = _klic(text)
            if klic in ("q", "zpet", "zrusit"):
                _p("Zrušeno (dostupnost zůstala beze změny).")
                return False
            if klic in ("v", "vse", "vsechny"):
                denni = set(range(7))
                nocni = set(range(7))
                continue
            if klic in ("z", "zadne", "zadny"):
                denni = set()
                nocni = set()
                _p("Všechny dny vypnuty. Teď nějaký den zapni (např. '1' = pondělí denní), "
                   "jinak nepůjde dostupnost uložit.")
                continue
            try:
                indexy = parsuj_cisla(text, 14, vychozi_vse=False)
            except ValueError as chyba:
                _p("CHYBA: %s" % chyba)
                continue
            for index in indexy:
                if index < 7:
                    if index in denni:
                        denni.remove(index)
                    else:
                        denni.add(index)
                else:
                    den = index - 7
                    if den in nocni:
                        nocni.remove(den)
                    else:
                        nocni.add(den)

    def nastav_dostupnost_doktora(self, doktor):
        return self.upravit_dostupnost_editor(doktor)

    def pridat_volno(self):
        doktor = self.vyber_doktora("Komu přidat volno / dovolenou")
        if doktor is None:
            return
        _p("Zadej období volna (může být i jeden den, od = do).")
        od = self.nacti_datum("Volno od (např. 2026-01-08 nebo 8.1.2026):")
        do = self.nacti_datum("Volno do (např. 2026-01-14):", vychozi=od)
        volba = _klic(self.cti("Které směny se volno týká? [v = všechny / d = denní / n = noční] (Enter = všechny):"))
        if volba in ("", "v", "vse", "vsechny"):
            smena = None
        elif volba in ("d", "denni"):
            smena = DENNI
        elif volba in ("n", "nocni"):
            smena = NOCNI
        else:
            _p("Nerozumím volbě, použiji všechny směny.")
            smena = None
        self.projekt.pridej_volno(doktor.id, od, do, smena)
        _p("Přidáno volno pro %s: %s" % (doktor.nazev, doktor.popis_dostupnosti()))
        self.uloz()

    def smazat_volno(self):
        doktor = self.vyber_doktora("Komu smazat volno")
        if doktor is None:
            return
        if not doktor.volna:
            _p("Tento lékař nemá žádné volno.")
            return
        for i, v in enumerate(doktor.volna, start=1):
            if v["smena"] is None:
                smena = "všechny směny"
            else:
                smena = "denní" if v["smena"] == DENNI else "noční"
            _p("  %d) %s – %s (%s)" % (i, format_datum(v["od"]), format_datum(v["do"]), smena))
        cislo = self.nacti_int_s_nulou("Číslo volna ke smazání (Enter = zpět): ", len(doktor.volna))
        if cislo == 0:
            return
        smazano = self.projekt.smaz_volno(doktor.id, cislo)
        _p("Smazáno volno %s – %s." % (format_datum(smazano["od"]), format_datum(smazano["do"])))
        self.uloz()

    def prehled_dostupnosti(self):
        if not self.projekt.doktori:
            _p("Zatím žádní lékaři.")
            return
        _p("\nPřehled dostupnosti:")
        for i, d in enumerate(self.projekt.doktori, start=1):
            _p("  %d) %s – %s" % (i, d.nazev, d.popis_dostupnosti()))

    # ------------------------------------------------------------------
    # Pravidla
    # ------------------------------------------------------------------

    def menu_pravidla(self):
        while True:
            _p("\n--- PRAVIDLA ---")
            _p("  [O] Obsazení směn (kolik lékařů denně/nocně, všední/víkend)")
            _p("  [M] Max. služeb lékaře na den (nyní: %s)" % self.projekt.max_denne)
            _p("  [N] Zákaz denní služby po noční (nyní: %s)" % ("ANO" if self.projekt.po_noci else "NE"))
            _p("  [C] Počty služeb lékaře (min/max, týden/celkem, denní/noční)")
            _p("  [S] Série dnů / nocí po sobě")
            _p("  [D] Dvojice a společníci")
            _p("  [K] Požadavek na kvalifikaci na směně")
            _p("  [F] Preference lékaře (skóre)")
            _p("  [P] Počet procesů při generování (nyní: %d)" % self.projekt.procesy)
            _p("  [V] Výpis všech pravidel")
            _p("  [Z] Zpět")
            volba = _klic(self.cti())
            if volba == "o":
                self.pravidlo_obsazeni()
            elif volba == "m":
                self.pravidlo_max_denne()
            elif volba == "n":
                self.pravidlo_po_noci()
            elif volba == "c":
                self.menu_pocty()
            elif volba == "s":
                self.menu_serie()
            elif volba == "d":
                self.menu_vztahy()
            elif volba == "k":
                self.menu_kvalifikace()
            elif volba == "f":
                self.menu_preference()
            elif volba == "p":
                self.projekt.procesy = self.nacti_int(
                    "Počet pracovních procesů při generování (1–128) [%d]: " % self.projekt.procesy,
                    vychozi=self.projekt.procesy, minimum=1, maximum=128)
                _p("Počet procesů nastaven na %d." % self.projekt.procesy)
                self.uloz()
            elif volba == "v":
                self.vypis_pravidla()
            elif volba in ("z", ""):
                return
            else:
                _p("Neznámá volba.")

    def pravidlo_obsazeni(self):
        _p("Aktuální obsazení: denní všední %d, denní víkend %d, noční všední %d, noční víkend %d" % (
            self.projekt.obsazeni["DENNI"]["vsedni"], self.projekt.obsazeni["DENNI"]["vikend"],
            self.projekt.obsazeni["NOCNI"]["vsedni"], self.projekt.obsazeni["NOCNI"]["vikend"]))
        _p("Zadej, kolik lékařů má být na směně (0 = směna se neobsazuje). Enter = ponechat.")
        for smena, nazev in (("DENNI", "Denní"), ("NOCNI", "Noční")):
            for den_v_tydnu, nazev_dne in (("vsedni", "všední dny"), ("vikend", "víkend")):
                aktualni = self.projekt.obsazeni[smena][den_v_tydnu]
                hodnota = self.nacti_int("%s směna, %s [%d]: " % (nazev, nazev_dne, aktualni),
                                         vychozi=aktualni, minimum=0, maximum=50)
                self.projekt.obsazeni[smena][den_v_tydnu] = hodnota
        _p("Nové obsazení: denní všední %d, denní víkend %d, noční všední %d, noční víkend %d" % (
            self.projekt.obsazeni["DENNI"]["vsedni"], self.projekt.obsazeni["DENNI"]["vikend"],
            self.projekt.obsazeni["NOCNI"]["vsedni"], self.projekt.obsazeni["NOCNI"]["vikend"]))
        self.uloz()

    def pravidlo_max_denne(self):
        hodnota = self.nacti_int(
            "Max. počet služeb jednoho lékaře v jeden den [%d]: " % self.projekt.max_denne,
            vychozi=self.projekt.max_denne, minimum=1, maximum=10)
        self.projekt.max_denne = hodnota
        _p("Nastaveno: max. %d služba(y) na den." % hodnota)
        self.uloz()

    def pravidlo_po_noci(self):
        self.projekt.po_noci = self.ano(
            "Zakázat lékaři denní službu hned následující den po noční? [A/n] (nyní %s): " % (
                "ANO" if self.projekt.po_noci else "NE"), vychozi=self.projekt.po_noci)
        _p("Nastaveno: zákaz denní po noční = %s." % ("ANO" if self.projekt.po_noci else "NE"))
        self.uloz()

    def popis_poctu(self, pravidlo):
        doktor = self.projekt.najdi_doktora(pravidlo["doktor"])
        jmeno = doktor.nazev if doktor else "?";
        sloveso = "alespoň" if pravidlo["druh"] == "min" else "nejvýše"
        return "%s: %s %d (%s, %s)" % (
            jmeno, sloveso, pravidlo["cislo"], NAZVY_OBLASTI[pravidlo["oblast"]],
            NAZVY_TYPU[pravidlo["typ"]])

    def menu_pocty(self):
        while True:
            _p("\n--- POČTY SLUŽEB LÉKAŘE ---")
            _p("  [P] Přidat pravidlo (např. David min. 2 služby týdně, Eva max. 3 týdně)")
            _p("  [V] Vypsat pravidla")
            _p("  [S] Smazat pravidlo")
            _p("  [Z] Zpět")
            volba = _klic(self.cti())
            if volba in ("p", "+"):
                doktor = self.vyber_doktora("Kterému lékaři nastavit počet služeb")
                if doktor is None:
                    continue
                while True:
                    druh = _klic(self.cti("Omezení: [min] alespoň / [max] nejvýše: "))
                    if druh in ("min", "alespon", "a", "m"):
                        druh = "min"; break
                    if druh in ("max", "nejvyse", "n"):
                        druh = "max"; break
                    _p("Napiš min nebo max.")
                cislo = self.nacti_int("Počet služeb: ", minimum=0, maximum=366)
                while True:
                    oblast = _klic(self.cti("Období: [t] každý týden / [c] celé období: "))
                    if oblast in ("t", "tyden", "tydne", "týden"):
                        oblast = "tyden"; break
                    if oblast in ("c", "celkem", "obdobi", "cele"):
                        oblast = "celkem"; break
                    _p("Napiš t (týden) nebo c (celkem).")
                while True:
                    typ = _klic(self.cti("Typ služeb: [v] všechny / [d] denní / [n] noční: "))
                    if typ in ("v", "vse", "vsechny"):
                        typ = "vse"; break
                    if typ in ("d", "denni", "den"):
                        typ = "DENNI"; break
                    if typ in ("n", "nocni", "noc"):
                        typ = "NOCNI"; break
                    _p("Napiš v, d nebo n.")
                pravidlo = {"doktor": doktor.id, "druh": druh, "cislo": cislo, "oblast": oblast, "typ": typ}
                self.projekt.pocty.append(pravidlo)
                _p("Přidáno: " + self.popis_poctu(pravidlo))
                self.uloz()
            elif volba in ("v", "w"):
                if not self.projekt.pocty:
                    _p("Žádná pravidla počtů.")
                else:
                    for i, p in enumerate(self.projekt.pocty, start=1):
                        _p("  %d) %s" % (i, self.popis_poctu(p)))
            elif volba in ("s", "-"):
                if not self.projekt.pocty:
                    _p("Žádná pravidla počtů.")
                    continue
                for i, p in enumerate(self.projekt.pocty, start=1):
                    _p("  %d) %s" % (i, self.popis_poctu(p)))
                cislo = self.nacti_int_s_nulou(
                    "Číslo pravidla ke smazání (Enter = zpět): ", len(self.projekt.pocty))
                if cislo == 0:
                    continue
                smazano = self.projekt.pocty.pop(cislo - 1)
                _p("Smazáno: " + self.popis_poctu(smazano))
                self.uloz()
            elif volba in ("z", ""):
                return
            else:
                _p("Neznámá volba.")

    def nacti_int_s_nulou(self, vyzva, maximum):
        """Jako nacti_int, ale Enter (prázdné) znamená 0 = zpět."""
        while True:
            text = self.cti(vyzva)
            if not text:
                return 0
            try:
                hodnota = int(text)
            except ValueError:
                _p("Zadej číslo.")
                continue
            if 1 <= hodnota <= maximum:
                return hodnota
            _p("Číslo musí být 1 až %d (Enter = zpět)." % maximum)

    def popis_serie(self, pravidlo):
        doktor = self.projekt.najdi_doktora(pravidlo["doktor"])
        jmeno = doktor.nazev if doktor else "?"
        co = "dní po sobě" if pravidlo["druh"] == "max_dni" else "nocí po sobě"
        return "%s: nejvýše %d %s" % (jmeno, pravidlo["cislo"], co)

    def menu_serie(self):
        while True:
            _p("\n--- SÉRIE DNŮ / NOCÍ PO SOBĚ ---")
            _p("  [P] Přidat pravidlo (např. Gabriela max. 1 noc po sobě, max. 3 dny po sobě)")
            _p("  [V] Vypsat pravidla")
            _p("  [S] Smazat pravidlo")
            _p("  [Z] Zpět")
            volba = _klic(self.cti())
            if volba in ("p", "+"):
                doktor = self.vyber_doktora("Kterému lékaři nastavit sérii")
                if doktor is None:
                    continue
                while True:
                    druh = _klic(self.cti("Série: [d] dní po sobě / [n] nocí po sobě: "))
                    if druh in ("d", "den", "dni", "max_dni"):
                        druh = "max_dni"; break
                    if druh in ("n", "noc", "noci", "max_noci"):
                        druh = "max_noci"; break
                    _p("Napiš d (dny) nebo n (noci).")
                cislo = self.nacti_int("Maximální počet po sobě: ", minimum=0, maximum=366)
                pravidlo = {"doktor": doktor.id, "druh": druh, "cislo": cislo}
                self.projekt.serie.append(pravidlo)
                _p("Přidáno: " + self.popis_serie(pravidlo))
                self.uloz()
            elif volba in ("v", "w"):
                if not self.projekt.serie:
                    _p("Žádná pravidla sérií.")
                else:
                    for i, p in enumerate(self.projekt.serie, start=1):
                        _p("  %d) %s" % (i, self.popis_serie(p)))
            elif volba in ("s", "-"):
                if not self.projekt.serie:
                    _p("Žádná pravidla sérií.")
                    continue
                for i, p in enumerate(self.projekt.serie, start=1):
                    _p("  %d) %s" % (i, self.popis_serie(p)))
                cislo = self.nacti_int_s_nulou("Číslo pravidla ke smazání (Enter = zpět): ", len(self.projekt.serie))
                if cislo == 0:
                    continue
                smazano = self.projekt.serie.pop(cislo - 1)
                _p("Smazáno: " + self.popis_serie(smazano))
                self.uloz()
            elif volba in ("z", ""):
                return
            else:
                _p("Neznámá volba.")

    def _popis_dvojice(self, pravidlo):
        a = self.projekt.najdi_doktora(pravidlo["doktor1"])
        b = self.projekt.najdi_doktora(pravidlo["doktor2"])
        jmena = "%s + %s" % (a.nazev if a else "?", b.nazev if b else "?")
        if pravidlo["druh"] == "nesmi_spolu":
            return jmena + " – nesmějí být spolu"
        return "%s – spolu jen: %s" % (jmena, NAZVY_ROZSAHU.get(pravidlo.get("dny", "vse"), "?"))

    def _popis_spolecnika(self, pravidlo):
        a = self.projekt.najdi_doktora(pravidlo["doktor"])
        jmena = ", ".join(
            self.projekt.najdi_doktora(i).nazev if self.projekt.najdi_doktora(i) else "?"
            for i in pravidlo["spolecnici"]
        )
        return "%s – jen s někým z: %s" % (a.nazev if a else "?", jmena or "nikdo")

    def menu_vztahy(self):
        while True:
            _p("\n--- DVOJICE A SPOLEČNÍCI ---")
            _p("  [D] Přidat dvojici, která nesmí být spolu na směně")
            _p("  [V] Přidat dvojici, která může být spolu jen o víkendu / ve všední dny")
            _p("  [S] Přidat lékaře, který může být jen s někým z uvedených")
            _p("  [P] Vypsat vztahy")
            _p("  [X] Smazat vztah")
            _p("  [Z] Zpět")
            volba = _klic(self.cti())
            if volba in ("d", "+"):
                a = self.vyber_doktora("První lékař dvojice")
                if a is None:
                    continue
                b = self.vyber_doktora("Druhý lékař dvojice", vyloucit=[a.id])
                if b is None:
                    continue
                pravidlo = {"doktor1": a.id, "doktor2": b.id, "druh": "nesmi_spolu"}
                self.projekt.dvojice.append(pravidlo)
                _p("Přidáno: " + self._popis_dvojice(pravidlo))
                self.uloz()
            elif volba in ("v", "w"):
                a = self.vyber_doktora("První lékař dvojice")
                if a is None:
                    continue
                b = self.vyber_doktora("Druhý lékař dvojice", vyloucit=[a.id])
                if b is None:
                    continue
                dny = self.nacti_rozsah("Spolu jen: [v] víkend / [vs] všední dny / [a] všechny dny (Enter = víkend):",
                                        vychozi="vikend")
                if dny == "vse":
                    _p("Poznámka: 'všechny dny' znamená, že spolu mohou být kdykoli (žádné omezení).")
                pravidlo = {"doktor1": a.id, "doktor2": b.id, "druh": "spolu_jen", "dny": dny}
                self.projekt.dvojice.append(pravidlo)
                _p("Přidáno: " + self._popis_dvojice(pravidlo))
                self.uloz()
            elif volba in ("s",):
                a = self.vyber_doktora("Lékař, který může být jen s někým z uvedených")
                if a is None:
                    continue
                ostatni = [d for d in self.projekt.doktori if d.id != a.id]
                if not ostatni:
                    _p("Nejsou tu žádní další lékaři.")
                    continue
                # Pro společníky chceme prázdný vstup = zrušit, proto vlastní načtení.
                for i, d in enumerate(ostatni, start=1):
                    _p("  %d) %s" % (i, d.nazev))
                while True:
                    text = self.cti("Čísla společníků (např. 1,3 nebo 1-3; Enter = zpět):")
                    if not text:
                        vybrani = None
                        break
                    try:
                        indexy = self.parsuj_vyber(text, len(ostatni), vychozi_vse=False)
                        vybrani = [ostatni[i] for i in indexy]
                        break
                    except ValueError as chyba:
                        _p("CHYBA: %s" % chyba)
                if not vybrani:
                    continue
                pravidlo = {"doktor": a.id, "spolecnici": [d.id for d in vybrani]}
                self.projekt.spolecnici.append(pravidlo)
                _p("Přidáno: " + self._popis_spolecnika(pravidlo))
                self.uloz()
            elif volba in ("p", "w"):
                self.vypis_vztahy()
            elif volba in ("x", "-"):
                self.smazat_vztah()
            elif volba in ("z", ""):
                return
            else:
                _p("Neznámá volba.")

    def vypis_vztahy(self):
        if not self.projekt.dvojice and not self.projekt.spolecnici:
            _p("Žádné vztahy mezi lékaři.")
            return
        if self.projekt.dvojice:
            _p("Dvojice:")
            for i, p in enumerate(self.projekt.dvojice, start=1):
                _p("  %d) %s" % (i, self._popis_dvojice(p)))
        if self.projekt.spolecnici:
            _p("Společníci:")
            for i, p in enumerate(self.projekt.spolecnici, start=1):
                _p("  %d) %s" % (i, self._popis_spolecnika(p)))

    def smazat_vztah(self):
        polozky = []
        for i, p in enumerate(self.projekt.dvojice):
            polozky.append(("dvojice", i, self._popis_dvojice(p)))
        for i, p in enumerate(self.projekt.spolecnici):
            polozky.append(("spolecnik", i, self._popis_spolecnika(p)))
        if not polozky:
            _p("Žádné vztahy ke smazání.")
            return
        for i, (_, _, popis) in enumerate(polozky, start=1):
            _p("  %d) %s" % (i, popis))
        cislo = self.nacti_int_s_nulou("Číslo vztahu ke smazání (Enter = zpět): ", len(polozky))
        if cislo == 0:
            return
        druh, index, popis = polozky[cislo - 1]
        if druh == "dvojice":
            self.projekt.dvojice.pop(index)
        else:
            self.projekt.spolecnici.pop(index)
        _p("Smazáno: " + popis)
        self.uloz()

    def vyber_kvalifikaci(self):
        """Výběr z pevného číselného katalogu kvalifikací (žádný volný text)."""
        self.vypis_katalog()
        while True:
            text = self.cti("Vyber kvalifikaci (číslo 1–%d, Enter = zpět): " % len(KATALOG_KVALIFIKACI))
            if not text:
                return None
            try:
                cislo = int(text)
                if 1 <= cislo <= len(KATALOG_KVALIFIKACI):
                    kvalifikace = KATALOG_KVALIFIKACI[cislo - 1]
                    if not any(kvalifikace in d.kvalifikace for d in self.projekt.doktori):
                        _p("Pozor: kvalifikaci '%s' nemá zatím žádný lékař – požadavek na ni "
                           "půjde splnit jen tehdy, když ji nějakému lékaři přidáš (L → U)." % kvalifikace)
                    return kvalifikace
            except ValueError:
                pass
            _p("Zadej číslo 1 až %d." % len(KATALOG_KVALIFIKACI))

    def popis_pozadavku(self, p):
        smena = "denní" if p["smena"] == "DENNI" else "noční"
        return "Na %s směně (%s) alespoň %s s kvalifikací '%s'" % (
            smena, NAZVY_ROZSAHU.get(p.get("dny", "vse"), "?"), text_lekaru(p["minimum"]), p["kvalifikace"])

    def menu_kvalifikace(self):
        while True:
            _p("\n--- POŽADAVEK NA KVALIFIKACI NA SMĚNĚ ---")
            _p("  [P] Přidat požadavek (např. na každé směně alespoň 1 chirurg)")
            _p("  [V] Vypsat požadavky")
            _p("  [S] Smazat požadavek")
            _p("  [Z] Zpět")
            volba = _klic(self.cti())
            if volba in ("p", "+"):
                kval = self.vyber_kvalifikaci()
                if kval is None:
                    continue
                smena = "DENNI" if self.nacti_smenu("Na které směně? [d/n]:") == DENNI else "NOCNI"
                dny = self.nacti_rozsah("Ve které dny? [v = vše / vs = všední / vi = víkend] (Enter = vše):")
                minimum = self.nacti_int("Alespoň kolik lékařů s kvalifikací '%s'? [1]: " % kval, vychozi=1, minimum=1, maximum=50)
                p = {"smena": smena, "dny": dny, "kvalifikace": kval, "minimum": minimum}
                self.projekt.pozadavky.append(p)
                _p("Přidáno: " + self.popis_pozadavku(p))
                self.uloz()
            elif volba in ("v", "w"):
                if not self.projekt.pozadavky:
                    _p("Žádné požadavky na kvalifikaci.")
                else:
                    for i, p in enumerate(self.projekt.pozadavky, start=1):
                        _p("  %d) %s" % (i, self.popis_pozadavku(p)))
            elif volba in ("s", "-"):
                if not self.projekt.pozadavky:
                    _p("Žádné požadavky na kvalifikaci.")
                    continue
                for i, p in enumerate(self.projekt.pozadavky, start=1):
                    _p("  %d) %s" % (i, self.popis_pozadavku(p)))
                cislo = self.nacti_int_s_nulou("Číslo požadavku ke smazání (Enter = zpět): ", len(self.projekt.pozadavky))
                if cislo == 0:
                    continue
                smazano = self.projekt.pozadavky.pop(cislo - 1)
                _p("Smazáno: " + self.popis_pozadavku(smazano))
                self.uloz()
            elif volba in ("z", ""):
                return
            else:
                _p("Neznámá volba.")

    def popis_preference(self, p):
        doktor = self.projekt.najdi_doktora(p["doktor"])
        jmeno = doktor.nazev if doktor else "?"
        smena = "denní" if p["smena"] == "DENNI" else "noční"
        return "%s preferuje %s směnu (%s)" % (jmeno, smena, NAZVY_ROZSAHU.get(p.get("dny", "vse"), "?"))

    def menu_preference(self):
        while True:
            _p("\n--- PREFERENCE LÉKAŘŮ (skóre) ---")
            _p("  [P] Přidat preferenci (např. Ivan preferuje noční směny)")
            _p("  [V] Vypsat preference")
            _p("  [S] Smazat preferenci")
            _p("  [Z] Zpět")
            volba = _klic(self.cti())
            if volba in ("p", "+"):
                doktor = self.vyber_doktora("Který lékař má preferenci")
                if doktor is None:
                    continue
                smena = "DENNI" if self.nacti_smenu("Kterou směnu preferuje? [d/n]:") == DENNI else "NOCNI"
                dny = self.nacti_rozsah("Ve které dny? [v = vše / vs = všední / vi = víkend] (Enter = vše):")
                p = {"doktor": doktor.id, "smena": smena, "dny": dny}
                self.projekt.preference.append(p)
                _p("Přidáno: " + self.popis_preference(p))
                self.uloz()
            elif volba in ("v", "w"):
                if not self.projekt.preference:
                    _p("Žádné preference.")
                else:
                    for i, p in enumerate(self.projekt.preference, start=1):
                        _p("  %d) %s" % (i, self.popis_preference(p)))
            elif volba in ("s", "-"):
                if not self.projekt.preference:
                    _p("Žádné preference.")
                    continue
                for i, p in enumerate(self.projekt.preference, start=1):
                    _p("  %d) %s" % (i, self.popis_preference(p)))
                cislo = self.nacti_int_s_nulou("Číslo preference ke smazání (Enter = zpět): ", len(self.projekt.preference))
                if cislo == 0:
                    continue
                smazano = self.projekt.preference.pop(cislo - 1)
                _p("Smazáno: " + self.popis_preference(smazano))
                self.uloz()
            elif volba in ("z", ""):
                return
            else:
                _p("Neznámá volba.")

    def vypis_pravidla(self):
        p = self.projekt
        _p("\nPRAVIDLA PROJEKTU '%s'" % p.nazev)
        _p("  Obsazení směn: denní všední %d, denní víkend %d, noční všední %d, noční víkend %d" % (
            p.obsazeni["DENNI"]["vsedni"], p.obsazeni["DENNI"]["vikend"],
            p.obsazeni["NOCNI"]["vsedni"], p.obsazeni["NOCNI"]["vikend"]))
        _p("  Max. služeb lékaře na den: %s" % p.max_denne)
        _p("  Zákaz denní služby po noční: %s" % ("ANO" if p.po_noci else "NE"))
        _p("  Počet procesů při generování: %d" % p.procesy)
        if p.pocty:
            _p("  Počty služeb:")
            for x in p.pocty:
                _p("    - " + self.popis_poctu(x))
        if p.serie:
            _p("  Série:")
            for x in p.serie:
                _p("    - " + self.popis_serie(x))
        if p.dvojice or p.spolecnici:
            _p("  Vztahy:")
            for x in p.dvojice:
                _p("    - " + self._popis_dvojice(x))
            for x in p.spolecnici:
                _p("    - " + self._popis_spolecnika(x))
        if p.pozadavky:
            _p("  Kvalifikační požadavky:")
            for x in p.pozadavky:
                _p("    - " + self.popis_pozadavku(x))
        if p.preference:
            _p("  Preference:")
            for x in p.preference:
                _p("    - " + self.popis_preference(x))

    # ------------------------------------------------------------------
    # Rozpisy
    # ------------------------------------------------------------------

    def menu_rozpisy(self):
        while True:
            _p("\n--- ROZPISY (celkem %d) ---" % len(self.projekt.rozpisy))
            _p("  [N] Nový rozpis (vygenerovat)")
            _p("  [V] Zobrazit rozpis")
            _p("  [U] Upravit rozpis ručně")
            _p("  [E] Exportovat (HTML / PDF, CSV, kalendáře .ics)")
            _p("  [S] Smazat rozpis")
            _p("  [Z] Zpět")
            volba = _klic(self.cti())
            if volba in ("n", "+"):
                self.novy_rozpis()
            elif volba in ("v", "w"):
                self.zobrazit_rozpis()
            elif volba == "u":
                self.upravit_rozpis()
            elif volba in ("e", "export"):
                self.exportovat_rozpis()
            elif volba in ("s", "-"):
                self.smazat_rozpis()
            elif volba in ("z", ""):
                return
            else:
                _p("Neznámá volba.")

    def vyber_obdobi(self):
        dnes = date.today()
        dalsi_pondeli = dnes + timedelta(days=(7 - dnes.weekday()) % 7 or 7)
        if dnes.month == 12:
            prvni_dalsi_mesic = date(dnes.year + 1, 1, 1)
        else:
            prvni_dalsi_mesic = date(dnes.year, dnes.month + 1, 1)
        if prvni_dalsi_mesic.month == 12:
            prvni_dalsi_dalsi = date(prvni_dalsi_mesic.year + 1, 1, 1)
        else:
            prvni_dalsi_dalsi = date(prvni_dalsi_mesic.year, prvni_dalsi_mesic.month + 1, 1)
        pocet_dni_mesice = (prvni_dalsi_dalsi - prvni_dalsi_mesic).days

        _p("\nNa jaké období chceš rozpis vytvořit?")
        _p("  [1] Příští týden (pondělí–neděle, 7 dní: %s)" % format_obdobi(dalsi_pondeli, 7))
        _p("  [2] Další 2 týdny (14 dní od %s)" % format_datum(dalsi_pondeli))
        _p("  [3] Příští měsíc (%s, %d dní)" % (format_obdobi(prvni_dalsi_mesic, pocet_dni_mesice), pocet_dni_mesice))
        _p("  [4] Vlastní období (zadat začátek a počet dní)")
        _p("  [Z] Zpět")
        volba = _klic(self.cti("Volba [1-4] (Enter = 1): ")) or "1"
        if volba in ("z",):
            return None
        if volba == "1":
            return dalsi_pondeli, 7
        if volba == "2":
            return dalsi_pondeli, 14
        if volba == "3":
            return prvni_dalsi_mesic, pocet_dni_mesice
        if volba == "4":
            start = self.nacti_datum(
                "Začátek období (např. 2026-01-05; Enter = příští pondělí %s): " % format_datum(dalsi_pondeli),
                vychozi=dalsi_pondeli)
            pocet = self.nacti_int("Počet dní (1–366) [7]: ", vychozi=7, minimum=1, maximum=366)
            return start, pocet
        _p("Neplatná volba.")
        return None

    def nacti_max_ulozit(self):
        while True:
            text = self.cti("Kolik řešení nejvýš ukládat? [Enter = 100, 'vsechny' = bez omezení]: ")
            if not text:
                return 100
            if _klic(text) in ("v", "vse", "vsechny", "all"):
                return None
            try:
                hodnota = int(text)
                if hodnota >= 0:
                    return hodnota
            except ValueError:
                pass
            _p("Zadej nezáporné celé číslo, 'vsechny' nebo Enter.")

    def novy_rozpis(self):
        if not self.projekt.doktori:
            _p("Nejdřív přidej lékaře (L → P) a nastav jim dostupnost (D).")
            return
        obdobi = self.vyber_obdobi()
        if obdobi is None:
            return
        start, pocet_dni = obdobi
        _p("\nKteří lékaři mají být v rozpisu? (Enter = všichni)")
        vybrani = self.vyber_vice_doktoru(
            self.projekt.doktori, "Čísla lékařů (např. 1,3-5; Enter = všichni; Z = zpět): ", vychozi_vse=True)
        if not vybrani:
            return
        vybrani_ids = [d.id for d in vybrani]
        _p("\nPřipravuji rozpis:")
        _p("  Období: %s (%s)" % (format_obdobi(start, pocet_dni), text_dni(pocet_dni)))
        _p("  Lékaři (%d): %s" % (len(vybrani), ", ".join(d.nazev for d in vybrani)))
        _p("  Obsazení: denní všední %d / víkend %d | noční všední %d / víkend %d" % (
            self.projekt.obsazeni["DENNI"]["vsedni"], self.projekt.obsazeni["DENNI"]["vikend"],
            self.projekt.obsazeni["NOCNI"]["vsedni"], self.projekt.obsazeni["NOCNI"]["vikend"]))
        _p("  Pravidla: max. %d služba na den, po noční %s, procesy: %d" % (
            self.projekt.max_denne, "zákaz denní" if self.projekt.po_noci else "bez omezení",
            self.projekt.procesy))
        if not self.ano("Spustit generování? [A/n]: ", True):
            _p("Zrušeno.")
            return

        _p("\nZpůsob hledání:")
        _p("  [1] Najít první platný rozpis (nejrychlejší, výchozí)")
        _p("  [2] Najít N různých rozpisů (LIMIT N)")
        _p("  [3] Najít všechny rozpisy (BEZ OMEZENÍ)")
        _p("  [4] Hledat jen po zadaný čas (TIMEOUT X sekund)")
        volba = _klic(self.cti("Volba [1-4] (Enter = 1): ")) or "1"
        if volba == "1":
            rezim = ("LIMIT", 1)
            max_ulozit = None
        elif volba == "2":
            n = self.nacti_int("Kolik různých rozpisů hledat? [3]: ", vychozi=3, minimum=1, maximum=100000)
            rezim = ("LIMIT", n)
            max_ulozit = None
        elif volba == "3":
            rezim = ("BEZ", None)
            max_ulozit = self.nacti_max_ulozit()
            if max_ulozit is None:
                _p("Pozor: ukládání všech řešení může u velkých úloh zaplnit paměť. "
                   "Když bude výpočet dlouhý, použij menší limit nebo režim TIMEOUT.")
        elif volba == "4":
            x = self.nacti_float("Časový limit v sekundách (např. 10 nebo 2,5) [10]: ", vychozi=10.0)
            rezim = ("TIMEOUT", x)
            max_ulozit = self.nacti_max_ulozit()
        else:
            _p("Neplatná volba.")
            return

        try:
            konfigurace = self.projekt.sestav_konfiguraci(start, pocet_dni, vybrani_ids, procesy=self.projekt.procesy)
        except ValueError as chyba:
            _p("CHYBA: %s" % chyba)
            return
        konfigurace.zdroj = "Projekt: %s | %s" % (self.projekt.nazev, format_obdobi(start, pocet_dni))
        konfigurace.nastaveni = {"rezim": rezim, "procesy": self.projekt.procesy}
        if rezim[0] in ("BEZ", "TIMEOUT"):
            konfigurace.nastaveni["max_ulozit"] = max_ulozit
        self.ridici.priprav_beh(konfigurace)
        _p("\nSpouštím generování… (může to chvíli trvat)")
        odpoved = self.ridici.zahaj_beh()
        if odpoved:
            _p(odpoved)
        if self.ridici.stav in ("BEZI", "PAUZA"):
            _p("Během generování můžeš psát: s = stav, p = pauza, o = pokračuj, r = restart, "
               "x = přerušit a vrátit se do menu, k = konec aplikace.")
            self.cekej_na_generovani()
        if self.ridici.beh is None:
            return
        beh = self.ridici.beh
        stored = list(beh.ulozene)
        nalezeno = beh.nalezeno_celkem
        if not stored:
            _p("\nŽádný úplný rozpis se nepodařilo najít (nalezeno %d řešení)." % nalezeno)
            _p("Kde chybí lékaři nebo co brání rozpisu:")
            for radek in diagnostika_pokryti(konfigurace):
                _p("  - " + radek)
            _p("Můžeš upravit dostupnost (D), pravidla (P) nebo přidat další lékaře (L).")
            return
        _p("\nNalezeno celkem %d řešení, uloženo %d." % (nalezeno, len(stored)))
        if beh.nastaveni.max_ulozit is not None and beh.nastaveni.rezim != "LIMIT" and nalezeno > len(stored):
            _p("Pozn.: všech %d řešení bylo spočítáno, ale kvůli limitu ukládání se jich uložilo prvních %d." % (
                nalezeno, len(stored)))
        prvni = stored[0]
        try:
            rozpis = self.projekt.pridej_rozpis_ze_vysledku(
                start, pocet_dni, vybrani_ids, prvni[0], skore=prvni[1], zdroj="vygenerováno")
        except ValueError as chyba:
            _p("CHYBA při ukládání výsledku: %s" % chyba)
            return
        self.uloz()
        _p("Uložen jako rozpis č. %d." % rozpis.id)
        _p("")
        _p(vypis_tabulku(self.projekt, rozpis))
        if not rozpis.platny:
            _p("Upozornění:")
            for problem in rozpis.problemy:
                _p("  - " + problem)
        dalsi = stored[1:]
        if dalsi:
            if self.ano("Uložit i dalších %d nalezených řešení jako samostatné rozpisy? [a/N]: " % len(dalsi), False):
                ulozeno = 0
                for tymy, skore in dalsi:
                    try:
                        self.projekt.pridej_rozpis_ze_vysledku(
                            start, pocet_dni, vybrani_ids, tymy, skore=skore, zdroj="vygenerováno")
                        ulozeno += 1
                    except ValueError as chyba:
                        _p("CHYBA: %s" % chyba)
                        break
                self.uloz()
                _p("Uloženo dalších %d rozpisů." % ulozeno)

    def cekej_na_generovani(self):
        """Čeká na výsledek a přitom zpracovává krátké příkazy pro ovládání výpočtu."""
        print("> ", end="", flush=True)
        while self.ridici.stav in ("BEZI", "PAUZA"):
            try:
                radek = self.fronta.get(timeout=0.1)
            except queue.Empty:
                self.ridici.zkontroluj_beh()
                continue
            self.ridici.zkontroluj_beh()
            if radek is None:
                self.ridici.shutdown()
                raise UkoncitAplikaci("Konec vstupu")
            prikaz = _klic(radek)
            if prikaz in ("s", "stav"):
                _p(self.ridici.stav_text())
            elif prikaz in ("p", "pauza"):
                _p(self.ridici.pauza())
            elif prikaz in ("o", "pokracuj", "resume"):
                _p(self.ridici.pokracuj())
            elif prikaz in ("r", "restart"):
                _p(self.ridici.restart())
            elif prikaz in ("x", "prerusit", "zrusit", "stop"):
                self.ridici.zastav_aktivni(poznamka="uzivatel prerusil", duvod="PRERUSENO")
                _p("Generování přerušeno. Můžeš upravit lékaře, dostupnost nebo pravidla a zkusit to znovu.")
                return
            elif prikaz in ("k", "konec", "exit", "quit"):
                self.ridici.shutdown()
                raise UkoncitAplikaci("Konec")
            elif not prikaz:
                pass
            else:
                _p("Běží generování. Příkazy: s = stav, p = pauza, o = pokračuj, r = restart, "
                   "x = přerušit, k = konec aplikace.")
            if self.ridici.stav in ("BEZI", "PAUZA"):
                print("> ", end="", flush=True)
        _p("")

    def vyber_rozpis(self, vyzva="Vyber rozpis"):
        if not self.projekt.rozpisy:
            _p("Zatím žádné rozpisy. Vytvoř nový přes R → N.")
            return None
        for i, r in enumerate(self.projekt.rozpisy, start=1):
            stav = "v pořádku" if r.platny else "s upozorněními (%d)" % len(r.problemy)
            _p("  %d) %s – %s | %s | stav: %s" % (
                i, r.nazev, r.obdobi_text, text_dni(r.pocet_dni), stav))
        while True:
            text = self.cti(vyzva + " (číslo, Enter = zpět):")
            if not text:
                return None
            try:
                cislo = int(text)
                if 1 <= cislo <= len(self.projekt.rozpisy):
                    return self.projekt.rozpisy[cislo - 1]
            except ValueError:
                pass
            _p("Zadej číslo 1 až %d." % len(self.projekt.rozpisy))

    def zobrazit_rozpis(self):
        rozpis = self.vyber_rozpis("Který rozpis zobrazit")
        if rozpis is None:
            return
        problemy = self.projekt.zkontroluj_rozpis(rozpis)
        self.uloz()
        _p("")
        _p(vypis_tabulku(self.projekt, rozpis))
        if problemy:
            _p("Upozornění (%d):" % len(problemy))
            for problem in problemy:
                _p("  - " + problem)
        else:
            _p("Stav: v pořádku – všechna pravidla jsou splněna.")
        if rozpis.skore:
            _p("Skóre preferencí: %d" % rozpis.skore)

    def smazat_rozpis(self):
        rozpis = self.vyber_rozpis("Který rozpis smazat")
        if rozpis is None:
            return
        if not self.ano("Opravdu smazat rozpis č. %d (%s)? [a/N]: " % (rozpis.id, rozpis.obdobi_text), False):
            _p("Nesmazáno.")
            return
        self.projekt.smaz_rozpis(rozpis.id)
        _p("Rozpis smazán.")
        self.uloz()

    def exportovat_rozpis(self):
        rozpis = self.vyber_rozpis("Který rozpis exportovat")
        if rozpis is None:
            return
        self.projekt.zkontroluj_rozpis(rozpis)
        if rozpis.problemy:
            _p("Pozor: rozpis má upozornění (%d) – v exportu budou vyznačena." % len(rozpis.problemy))
        try:
            vysledek = exportuj_rozpis(self.projekt, rozpis, self.vystupy_dir)
        except OSError as chyba:
            _p("CHYBA při exportu: %s" % chyba)
            return
        self.uloz()
        _p("\nExport rozpisu č. %d uložen do složky: %s" % (rozpis.id, vysledek["adresar"]))
        _p("  HTML přehled: %s" % vysledek["html"])
        _p("  CSV tabulka:  %s" % vysledek["csv"])
        _p("  Kalendáře .ics: %d souborů ve složce %s" % (
            len(vysledek["kalendare"]), os.path.join(vysledek["adresar"], "kalendar")))
        _p("PDF: otevři HTML přehled v prohlížeči a klikni na tlačítko „Vytisknout / uložit jako PDF“, "
           "pak zvol „Uložit jako PDF“.")
        if self.ano("Otevřít HTML přehled v prohlížeči? [A/n]: ", True):
            otevri_v_prohlizeci(vysledek["html"])

    def upravit_rozpis(self):
        rozpis = self.vyber_rozpis("Který rozpis upravit")
        if rozpis is None:
            return
        while True:
            problemy = self.projekt.zkontroluj_rozpis(rozpis)
            _p("")
            _p(vypis_tabulku(self.projekt, rozpis))
            if problemy:
                _p("Upozornění (%d):" % len(problemy))
                for problem in problemy:
                    _p("  - " + problem)
            _p("Úprava rozpisu:")
            _p("  [P] Přidat lékaře na směnu")
            _p("  [O] Odebrat lékaře ze směny")
            _p("  [V] Vyměnit lékaře na směně")
            _p("  [Z] Zpět (změny jsou uložené)")
            volba = _klic(self.cti())
            if volba in ("p", "+"):
                self.upravit_smenu(rozpis, "pridat")
            elif volba in ("o", "-"):
                self.upravit_smenu(rozpis, "odebrat")
            elif volba in ("v", "w"):
                self.upravit_smenu(rozpis, "vymenit")
            elif volba in ("z", ""):
                self.projekt.zkontroluj_rozpis(rozpis)
                self.uloz()
                return
            else:
                _p("Neznámá volba.")

    def upravit_smenu(self, rozpis, akce):
        text = self.cti("Den (1–%d, Enter = zpět): " % rozpis.pocet_dni)
        if not text:
            return
        try:
            den = int(text)
        except ValueError:
            _p("Zadej číslo dne.")
            return
        if den < 1 or den > rozpis.pocet_dni:
            _p("Den musí být 1 až %d." % rozpis.pocet_dni)
            return
        smena = self.nacti_smenu("Směna [d/n] (Enter = zpět): ", povolit_prazdne=True)
        if smena is None:
            return
        index = 2 * (den - 1) + smena
        datum = rozpis.start + timedelta(days=den - 1)
        pozadovano = self.projekt.pocet_pozadovany(datum, smena)
        tym = rozpis.tymy[index]
        nazev_smeny = "denní" if smena == DENNI else "noční"
        _p("\nDen %d (%s, %s) – %s směna | požadováno %s" % (
            den, format_datum(datum), ["pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle"][datum.weekday()],
            nazev_smeny, text_lekaru(pozadovano)))
        _p("Aktuálně na směně: %s" % (", ".join(
            self.projekt.najdi_doktora(i).nazev if self.projekt.najdi_doktora(i) else "?" for i in tym) or "nikdo"))

        if akce == "pridat":
            if len(tym) >= pozadovano:
                _p("Směna je už plná (požadováno %d). Nejdřív někoho odeber nebo použij výměnu." % pozadovano)
                return
            doktor = self.vyber_doktora("Kterého lékaře přidat")
            if doktor is None:
                return
            if doktor.id in tym:
                _p("Tento lékař už na směně je.")
                return
            self._zkus_upravu(rozpis, lambda: tym.append(doktor.id),
                              "Přidán %s na %s směnu dne %d." % (doktor.nazev, nazev_smeny, den))
        elif akce == "odebrat":
            if not tym:
                _p("Na směně nikdo není.")
                return
            for i, id_doktora in enumerate(tym, start=1):
                d = self.projekt.najdi_doktora(id_doktora)
                _p("  %d) %s" % (i, d.nazev if d else "?"))
            cislo = self.nacti_int_s_nulou("Koho odebrat? (číslo, Enter = zpět): ", len(tym))
            if cislo == 0:
                return
            id_doktora = tym[cislo - 1]
            d = self.projekt.najdi_doktora(id_doktora)
            jmeno = d.nazev if d else "?"
            self._zkus_upravu(rozpis, lambda: tym.pop(cislo - 1),
                              "Odebrán %s z %s směny dne %d." % (jmeno, nazev_smeny, den))
        else:
            if not tym:
                _p("Na směně nikdo není – nejdřív někoho přidej.")
                return
            _p("Koho vyměnit:")
            for i, id_doktora in enumerate(tym, start=1):
                d = self.projekt.najdi_doktora(id_doktora)
                _p("  %d) %s" % (i, d.nazev if d else "?"))
            cislo = self.nacti_int_s_nulou("Číslo lékaře, kterého vyměnit (Enter = zpět): ", len(tym))
            if cislo == 0:
                return
            stary_id = tym[cislo - 1]
            _p("Vyber nového lékaře (místo %s):" % (
                self.projekt.najdi_doktora(stary_id).nazev if self.projekt.najdi_doktora(stary_id) else "?"))
            novy = self.vyber_doktora("Nový lékař", vyloucit=[i for i in tym if i != stary_id])
            if novy is None:
                return
            if novy.id in tym:
                _p("Tento lékař už na směně je.")
                return
            stary = self.projekt.najdi_doktora(stary_id)
            jmeno_stare = stary.nazev if stary else "?"
            self._zkus_upravu(rozpis, lambda: tym.__setitem__(cislo - 1, novy.id),
                              "Vyměněn %s za %s na %s směně dne %d." % (jmeno_stare, novy.nazev, nazev_smeny, den))

    def _zkus_upravu(self, rozpis, uprava, popis):
        puvodni = [list(t) for t in rozpis.tymy]
        uprava()
        problemy = self.projekt.zkontroluj_rozpis(rozpis)
        if problemy:
            _p("Po úpravě má rozpis upozornění:")
            for problem in problemy:
                _p("  - " + problem)
            if not self.ano("Ponechat úpravu i s upozorněním? [A/N]: ", False):
                rozpis.tymy = puvodni
                self.projekt.zkontroluj_rozpis(rozpis)
                _p("Úprava zrušena.")
                return False
            rozpis.zdroj = "ručně upraveno"
            _p("Uloženo i s upozorněním: " + popis)
        else:
            rozpis.zdroj = "ručně upraveno"
            _p(popis)
        self.projekt.zkontroluj_rozpis(rozpis)
        self.uloz()
        return True

    # ------------------------------------------------------------------
    # Projekt (ukládání, načítání)
    # ------------------------------------------------------------------

    def menu_projekt(self):
        while True:
            _p("\n--- PROJEKT ---")
            _p("  Název: %s" % self.projekt.nazev)
            _p("  Soubor: %s" % self.cesta_projektu)
            _p("  Data se ukládají automaticky po každé změně.")
            _p("  [P] Přejmenovat projekt")
            _p("  [U] Uložit jako jiný soubor")
            _p("  [N] Načíst jiný projekt")
            _p("  [V] Vytvořit nový prázdný projekt")
            _p("  [Z] Zpět")
            volba = _klic(self.cti())
            if volba == "p":
                nazev = self.cti("Nový název projektu (Enter = ponechat):")
                if nazev:
                    self.projekt.nazev = nazev
                    self.uloz()
                    _p("Přejmenováno na: %s" % nazev)
            elif volba == "u":
                nazev = self.cti("Název souboru (bez .json, např. moje_nemocnice):")
                if not nazev:
                    _p("Zrušeno.")
                    continue
                cesta = os.path.join(self.data_dir, bezpecny_nazev_souboru(nazev) + ".json")
                if os.path.exists(cesta) and os.path.abspath(cesta) != os.path.abspath(self.cesta_projektu):
                    if not self.ano("Soubor %s už existuje. Přepsat? [a/N]: " % os.path.basename(cesta), False):
                        _p("Zrušeno.")
                        continue
                try:
                    self.projekt.uloz(cesta)
                    self.cesta_projektu = cesta
                    _p("Uloženo do: %s" % cesta)
                except OSError as chyba:
                    _p("CHYBA: %s" % chyba)
            elif volba == "n":
                self.nacist_projekt()
            elif volba == "v":
                if not self.ano("Vytvořit nový prázdný projekt? Stávající data zůstanou uložená ve svém souboru. [a/N]: ", False):
                    _p("Zrušeno.")
                    continue
                nazev = self.cti("Název souboru nového projektu [novy_projekt]: ") or "novy_projekt"
                cesta = os.path.join(self.data_dir, bezpecny_nazev_souboru(nazev) + ".json")
                if os.path.exists(cesta) and not self.ano("Soubor %s už existuje. Přepsat? [a/N]: " % os.path.basename(cesta), False):
                    _p("Zrušeno.")
                    continue
                self.projekt = Projekt()
                self.cesta_projektu = cesta
                self.uloz()
                _p("Vytvořen nový prázdný projekt a uložen do: %s" % cesta)
            elif volba in ("z", ""):
                return
            else:
                _p("Neznámá volba.")

    def nacist_projekt(self):
        soubory = seznam_projektu(self.data_dir)
        if not soubory:
            _p("Ve složce %s nejsou žádné uložené projekty (.json)." % self.data_dir)
            return
        for i, cesta in enumerate(soubory, start=1):
            _p("  %d) %s" % (i, os.path.basename(cesta)))
        while True:
            text = self.cti("Který projekt načíst? (číslo, Enter = zpět):")
            if not text:
                return
            try:
                cislo = int(text)
                if 1 <= cislo <= len(soubory):
                    break
            except ValueError:
                pass
            _p("Zadej číslo 1 až %d." % len(soubory))
        cesta = soubory[cislo - 1]
        try:
            projekt = Projekt.nacti(cesta)
        except ValueError as chyba:
            _p("CHYBA: %s" % chyba)
            return
        self.projekt = projekt
        self.cesta_projektu = cesta
        self.nacteny_projekt = True
        _p("Načten projekt: %s (%d lékařů, %d rozpisů) ze souboru %s" % (
            projekt.nazev, len(projekt.doktori), len(projekt.rozpisy), cesta))


def spustit_aplikaci():
    """Spustí interaktivní aplikaci (vstupní bod z main.py)."""
    data_dir = os.environ.get("PLANOVANI_DATA_DIR") or os.path.join(KOREN_PROJEKTU, "data")
    logy_dir = os.environ.get("PLANOVANI_LOGY_DIR") or os.path.join(KOREN_PROJEKTU, "logy")
    vystupy_dir = os.environ.get("PLANOVANI_VYSTUPY_DIR") or os.path.join(KOREN_PROJEKTU, "vystupy")
    fronta = queue.Queue()
    vlakno = threading.Thread(target=_vstupni_vlak, args=(fronta,), name="VstupniVlakno", daemon=True)
    vlakno.start()
    rozhrani = Rozhrani(data_dir, logy_dir, vystupy_dir, fronta)
    try:
        rozhrani.spustit()
    except UkoncitAplikaci:
        pass
    except KeyboardInterrupt:
        _p("\nAplikace ukončena (Ctrl+C).")
    finally:
        rozhrani.ridici.shutdown()
    _p("Aplikace ukončena.")


if __name__ == "__main__":
    # Přímé spuštění souboru src/aplikace.py (např. v PyCharmu).
    spustit_aplikaci()
