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

from .configuration import strip_diacritics, DAY, NIGHT, doctors_text
from .validation import diagnose_coverage
from .controller import PROJECT_ROOT, Controller, mode_description
from .project import (
    Project, parse_date, parse_weekdays, weekday_text, parse_day_range,
    format_date, format_period, days_text, safe_filename, list_projects,
    TYPE_NAMES, AREA_NAMES, RANGE_NAMES, DAY_ABBREVIATIONS,
    QUALIFICATION_CATALOG, qualification_catalog_text, parse_numbers, parse_qualifications,
    validate_phone, validate_email,
)
from .schedule_export import format_table, export_schedule, open_in_browser


class ExitApplication(Exception):
    """Ukončení celé aplikace (příkaz konec, EOF nebo Ctrl+C)."""


def _print(text=""):
    print(text, flush=True)


def _normalize_key(text):
    """Normalizace krátkého příkazu: malá písmena, bez diakritiky a mezer."""
    return strip_diacritics((text or "").strip()).lower()


def _input_thread(message_queue):
    """Pomocné vlákno: čte řádky z klávesnice bez výzvy (výzvu tiskne hlavní vlákno)."""
    while True:
        try:
            line = input()
        except (EOFError, KeyboardInterrupt):
            message_queue.put(None)
            return
        message_queue.put(line)


class Application:
    """Interaktivní menu nad projektem, hledačem a exporty."""

    def __init__(self, data_dir, logs_dir, outputs_dir, input_queue):
        self.data_dir = data_dir
        self.logs_dir = logs_dir
        self.outputs_dir = outputs_dir
        self.message_queue = input_queue
        os.makedirs(self.data_dir, exist_ok=True)
        self.project_path = os.path.join(self.data_dir, "project.json")
        legacy_path = os.path.join(self.data_dir, "projekt.json")
        if not os.path.isfile(self.project_path) and os.path.isfile(legacy_path):
            # Migrace staršího názvu souboru projektu.
            try:
                os.replace(legacy_path, self.project_path)
            except OSError:
                self.project_path = legacy_path
        self.controller = Controller(logs_dir=self.logs_dir, outputs_dir=self.outputs_dir, printer=_print)
        self.project = Project()
        self.project_loaded = False
        if os.path.isfile(self.project_path):
            try:
                self.project = Project.load_action(self.project_path)
                self.project_loaded = True
            except ValueError as error:
                _print("POZOR: %s" % error)
                _print("Spouštím prázdný projekt; původní soubor přepíšu až při první změně.")

    # ------------------------------------------------------------------
    # Vstup a pomocné funkce
    # ------------------------------------------------------------------

    def read_line(self, prompt=None):
        """Vypíše výzvu a přečte řádek. Při EOF/None ukončí aplikaci."""
        if prompt:
            _print(prompt)
        print("> ", end="", flush=True)
        while True:
            try:
                line = self.message_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            if line is None:
                raise ExitApplication("Konec vstupu")
            return line.strip()

    def ask_yes_no(self, question, default_value=True):
        while True:
            answer = _normalize_key(self.read_line(question))
            if not answer:
                return default_value
            if answer in ("a", "ano", "y", "yes", "1"):
                return True
            if answer in ("n", "ne", "no", "0"):
                return False
            _print("Odpověz A (ano) nebo N (ne).")

    def prompt_int(self, prompt, default_value=None, minimum=None, maximum=None):
        while True:
            text = self.read_line(prompt)
            if not text:
                if default_value is not None:
                    return default_value
                _print("Zadej celé číslo.")
                continue
            try:
                value = int(text)
            except ValueError:
                _print("CHYBA: Zadej celé číslo.")
                continue
            if minimum is not None and value < minimum:
                _print("CHYBA: Hodnota musí být alespoň %d." % minimum)
                continue
            if maximum is not None and value > maximum:
                _print("CHYBA: Hodnota musí být nejvýše %d." % maximum)
                continue
            return value

    def prompt_float(self, prompt, default_value, minimum=0.001):
        while True:
            text = self.read_line(prompt)
            if not text:
                return default_value
            try:
                value = float(text.replace(",", "."))
            except ValueError:
                _print("CHYBA: Zadej číslo (např. 10 nebo 2,5).")
                continue
            if value < minimum:
                _print("CHYBA: Hodnota musí být alespoň %s." % minimum)
                continue
            return value

    def prompt_date(self, prompt, default_value=None):
        while True:
            text = self.read_line(prompt)
            if not text:
                if default_value is not None:
                    return default_value
                _print("Zadej datum.")
                continue
            try:
                return parse_date(text)
            except ValueError as error:
                _print("CHYBA: %s" % error)

    def prompt_weekdays(self, prompt, default_text=None):
        """Přečte dny v týdnu; prázdný vstup vrátí None (ponechat)."""
        while True:
            text = self.read_line(prompt)
            if not text:
                return None
            try:
                return parse_weekdays(text)
            except ValueError as error:
                _print("CHYBA: %s" % error)

    def prompt_shift(self, prompt="Směna [d/n]:", allow_empty=False):
        while True:
            t = _normalize_key(self.read_line(prompt))
            if not t and allow_empty:
                return None
            if t in ("d", "denni", "den"):
                return DAY
            if t in ("n", "nocni", "noc"):
                return NIGHT
            _print("Napiš d (denní) nebo n (noční).")

    def prompt_range(self, prompt="Dny [v = vše / vs = všední / vi = víkend] (Enter = vše):", default_value="vse"):
        while True:
            text = self.read_line(prompt)
            try:
                if not text:
                    return default_value
                return parse_day_range(text)
            except ValueError as error:
                _print("CHYBA: %s" % error)

    def parse_selection(self, text, count, default_all=True):
        """Převede '1,3-5' na seznam indexů 0..pocet-1; prázdné = vše (nebo chyba)."""
        return parse_numbers(text, count, default_all=default_all)

    def save_action(self):
        try:
            self.project.save_action(self.project_path)
            self.project_loaded = True
            return True
        except OSError as error:
            _print("POZOR: projekt se nepodařilo uložit: %s" % error)
            return False

    # ------------------------------------------------------------------
    # Hlavní smyčka a menu
    # ------------------------------------------------------------------

    def intro(self):
        _print("=" * 72)
        _print(" PLÁNOVÁNÍ SLUŽEB LÉKAŘŮ")
        _print(" Školní projekt – Python, pouze standardní knihovna")
        _print("=" * 72)
        if self.project_loaded:
            _print("Načten projekt: %s (%d lékařů, %d rozpisů)" % (
                self.project.name, len(self.project.doctors), len(self.project.schedules)))
        else:
            _print("Vítej! Zatím tu nejsou žádní lékaři ani rozpisy – všechno si vytvoříš sám/sama.")
        _print("Data se automaticky ukládají do: %s" % self.project_path)
        _print("Nápověda kdykoli: N (v menu)")

    def show_menu(self):
        _print("")
        _print("-" * 72)
        _print(" HLAVNÍ MENU   |   Projekt: %s   |   Lékaři: %d   |   Rozpisy: %d" % (
            self.project.name, len(self.project.doctors), len(self.project.schedules)))
        _print("-" * 72)
        _print("  [L] Lékaři       – přidat, upravit, smazat, vypsat (jméno, telefon, e-mail, kvalifikace)")
        _print("  [D] Dostupnost   – které dny a směny může kdo pracovat, volno / dovolená")
        _print("  [P] Pravidla     – obsazení směn, počty služeb, vztahy, kvalifikace, preference")
        _print("  [R] Rozpisy      – vytvořit nový rozpis, zobrazit, upravit, exportovat")
        _print("  [S] Projekt      – uložit jako, načíst jiný, nový prázdný projekt")
        _print("  [N] Nápověda")
        _print("  [K] Konec")
        if not self.project.doctors:
            _print("  Tip: začni volbou L → P (přidat lékaře).")

    def start_action(self):
        self.intro()
        while True:
            self.show_menu()
            choice = _normalize_key(self.read_line())
            try:
                if choice in ("l", "lekari", "doktori"):
                    self.menu_doctors()
                elif choice in ("d", "dostupnost"):
                    self.menu_availability()
                elif choice in ("p", "pravidla"):
                    self.menu_rules()
                elif choice in ("r", "rozpisy", "rozpis"):
                    self.menu_schedules()
                elif choice in ("s", "projekt", "soubory"):
                    self.menu_project()
                elif choice in ("n", "napoveda", "pomoc", "?"):
                    self.show_help()
                elif choice in ("k", "konec", "exit", "quit"):
                    raise ExitApplication("Konec")
                elif not choice:
                    continue
                else:
                    _print("Neznámá volba '%s'. Napiš N pro nápovědu." % choice)
            except ExitApplication:
                raise
            except (ValueError, OSError) as error:
                _print("CHYBA: %s" % error)
            except Exception:
                _print("Neočekávaná chyba:\n%s" % traceback.format_exc())

    def show_help(self):
        _print("""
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
            vyber lékaře a potvrď generování. Aplikace sama najde první platný rozpis.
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

    def menu_doctors(self):
        while True:
            _print("\n--- LÉKAŘI (celkem %d) ---" % len(self.project.doctors))
            _print("  [P] Přidat lékaře")
            _print("  [V] Vypsat lékaře")
            _print("  [U] Upravit lékaře")
            _print("  [S] Smazat lékaře")
            _print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                self.prompt_add_doctor()
            elif choice in ("v", "w"):
                self.list_doctors()
            elif choice in ("u", "e"):
                self.prompt_edit_doctor()
            elif choice in ("s", "-", "d"):
                self.prompt_delete_doctor()
            elif choice in ("z", ""):
                return
            else:
                _print("Neznámá volba.")

    def list_doctors(self):
        if not self.project.doctors:
            _print("Zatím žádní lékaři. Přidej je přes L → P.")
            return
        _print("\nLÉKAŘI (celkem %d):" % len(self.project.doctors))
        for i, d in enumerate(self.project.doctors, start=1):
            _print("  %d) %s" % (i, d.name))
            _print("     Telefon: %s | E-mail: %s" % (d.phone_text, d.email_text))
            _print("     Kvalifikace: %s" % d.qualifications_text)
            _print("     Dostupnost: %s" % d.availability_description())

    def choose_doctor(self, prompt="Vyber lékaře", exclude=None):
        if not self.project.doctors:
            _print("Zatím žádní lékaři. Přidej je přes L → P.")
            return None
        exclude = set(exclude or [])
        candidates = [d for d in self.project.doctors if d.id not in exclude]
        if not candidates:
            _print("Žádný další lékař k dispozici.")
            return None
        for i, d in enumerate(candidates, start=1):
            _print("  %d) %s" % (i, d.name))
        while True:
            text = self.read_line(prompt + " (číslo, Enter = zpět):")
            if not text:
                return None
            try:
                number = int(text)
            except ValueError:
                _print("Zadej číslo ze seznamu.")
                continue
            if 1 <= number <= len(candidates):
                return candidates[number - 1]
            _print("Číslo musí být 1 až %d." % len(candidates))

    def choose_multiple_doctors(self, candidates, prompt, default_all=True):
        for i, d in enumerate(candidates, start=1):
            _print("  %d) %s" % (i, d.name))
        while True:
            text = self.read_line(prompt)
            if text in ("z", "Z"):
                return None
            try:
                indexes = self.parse_selection(text, len(candidates), default_all=default_all)
                return [candidates[i] for i in indexes]
            except ValueError as error:
                _print("CHYBA: %s" % error)

    def list_catalog(self):
        _print("Katalog kvalifikací (vybírá se jen čísly):")
        _print(qualification_catalog_text())

    def prompt_contact(self, name, validator, prompt, default_value=None, disable_back=False):
        """Načte telefon/e-mail a opakuje dotaz, dokud není hodnota platná."""
        while True:
            text = self.read_line(prompt)
            if not text:
                if default_value is not None:
                    return default_value
                _print("CHYBA: %s nesmí být prázdný." % name)
                continue
            if disable_back and _normalize_key(text) == "z":
                return None
            try:
                return validator(text)
            except ValueError as error:
                _print("CHYBA: %s" % error)

    def prompt_qualifications(self, prompt, default_value=None, disable_back=False):
        """Načte čísla kvalifikací z katalogu. Prázdné = výchozí / žádné."""
        self.list_catalog()
        while True:
            text = self.read_line(prompt)
            if disable_back and _normalize_key(text) in ("z", "zpet"):
                return None
            if not text:
                return list(default_value) if default_value is not None else []
            if text.strip() == "-":
                return []
            try:
                return parse_qualifications(text)
            except ValueError as error:
                _print("CHYBA: %s" % error)

    def prompt_add_doctor(self):
        first_name = self.read_line("Jméno (Enter = zrušit):")
        if not first_name:
            _print("Zrušeno.")
            return
        last_name = self.read_line("Příjmení (Enter = zrušit):")
        if not last_name:
            _print("Zrušeno.")
            return
        phone = self.prompt_contact(
            "Telefon", validate_phone,
            "Telefon (povinný, např. +420 777 123 456; Z = zrušit): ", disable_back=True)
        if phone is None:
            _print("Zrušeno.")
            return
        email = self.prompt_contact(
            "E-mail", validate_email,
            "E-mail (povinný, např. adam@email.cz; Z = zrušit): ", disable_back=True)
        if email is None:
            _print("Zrušeno.")
            return
        qualifications = self.prompt_qualifications(
            "Čísla kvalifikací, které lékař má (např. 1,3; Enter = žádné; Z = zrušit): ",
            disable_back=True)
        if qualifications is None:
            _print("Zrušeno.")
            return
        doctor = self.project.add_doctor(first_name, last_name, phone, email, qualifications)
        _print("Přidán lékař č. %d: %s" % (len(self.project.doctors), doctor.name))
        _print("  Telefon: %s | E-mail: %s" % (doctor.phone_text, doctor.email_text))
        _print("  Kvalifikace: %s | Dostupnost: %s" % (doctor.qualifications_text, doctor.availability_description()))
        self.save_action()
        if self.ask_yes_no("Nastavit dostupnost hned? (můžeš přepínat jednotlivé dny a směny) [A/n]:", True):
            self.edit_availability_editor(doctor)

    def prompt_edit_doctor(self):
        doctor = self.choose_doctor("Kterého lékaře upravit")
        if doctor is None:
            return
        _print("Aktuální údaje:")
        _print("  Jméno a příjmení: %s" % doctor.name)
        _print("  Telefon: %s | E-mail: %s" % (doctor.phone_text, doctor.email_text))
        _print("  Kvalifikace: %s" % doctor.qualifications_text)
        _print("  Dostupnost: %s" % doctor.availability_description())
        first_name = self.read_line("Nové jméno (Enter = ponechat):")
        last_name = self.read_line("Nové příjmení (Enter = ponechat):")
        phone = self.prompt_contact(
            "Telefon", validate_phone,
            "Nový telefon (Enter = ponechat): ", default_value=doctor.phone)
        email = self.prompt_contact(
            "E-mail", validate_email,
            "Nový e-mail (Enter = ponechat): ", default_value=doctor.email)
        _print("Nynější kvalifikace: %s" % doctor.qualifications_text)
        qualifications = self.prompt_qualifications(
            "Nové kvalifikace – čísla z katalogu (Enter = ponechat, '-' = smazat): ",
            default_value=list(doctor.qualifications))
        self.project.update_doctor(
            doctor.id, first_name=first_name or None, last_name=last_name or None,
            phone=phone, email=email, qualifications=qualifications,
        )
        _print("Uloženo: %s | telefon: %s | e-mail: %s | kvalifikace: %s" % (
            doctor.name, doctor.phone_text, doctor.email_text, doctor.qualifications_text))
        self.save_action()
        if self.ask_yes_no("Upravit dostupnost lékaře (jednotlivé dny a směny)? [A/n]:", True):
            self.edit_availability_editor(doctor)

    def prompt_delete_doctor(self):
        doctor = self.choose_doctor("Kterého lékaře smazat")
        if doctor is None:
            return
        if not self.ask_yes_no("Opravdu smazat lékaře %s? [a/N]: " % doctor.name, False):
            _print("Nesmazáno.")
            return
        deleted = self.project.delete_doctor(doctor.id)
        _print("Lékař smazán. Zároveň bylo smazáno pravidel, která na něj odkazovala: %d." % deleted)
        self.save_action()

    # ------------------------------------------------------------------
    # Dostupnost
    # ------------------------------------------------------------------

    def menu_availability(self):
        while True:
            _print("\n--- DOSTUPNOST ---")
            _print("  [U] Upravit dostupnost lékaře (přepínat jednotlivé dny a směny)")
            _print("  [V] Přidat volno / dovolenou (konkrétní dny)")
            _print("  [S] Smazat volno / dovolenou")
            _print("  [P] Přehled dostupnosti všech lékařů")
            _print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("u", "e"):
                doctor = self.choose_doctor("Kterému lékaři upravit dostupnost")
                if doctor is not None:
                    self.set_doctor_availability_legacy(doctor)
            elif choice in ("v", "+"):
                self.prompt_add_day_off()
            elif choice in ("s", "-"):
                self.prompt_delete_day_off()
            elif choice in ("p", "w"):
                self.availability_overview()
            elif choice in ("z", ""):
                return
            else:
                _print("Neznámá volba.")

    def availability_grid_description(self, day_shift, night_shift):
        day_parts = []
        night_parts = []
        for i in range(7):
            day_parts.append("%d %s=%s" % (i + 1, DAY_ABBREVIATIONS[i], "ANO" if i in day_shift else "NE"))
            night_parts.append("%d %s=%s" % (i + 8, DAY_ABBREVIATIONS[i], "ANO" if i in night_shift else "NE"))
        return "  Denní: " + ", ".join(day_parts) + "\n  Noční: " + ", ".join(night_parts)

    def edit_availability_editor(self, doctor):
        """Přepínání jednotlivých dnů a směn lékaře (ANO/NE) po jednom."""
        day_shift = set(doctor.availability[DAY])
        night_shift = set(doctor.availability[NIGHT])
        _print("\nDOSTUPNOST LÉKAŘE – %s" % doctor.name)
        _print("Čísla 1–7 = denní směna (1 = pondělí … 7 = neděle), 8–14 = noční směna (8 = pondělí … 14 = neděle).")
        while True:
            _print("")
            _print(self.availability_grid_description(day_shift, night_shift))
            _print("Zadej čísla pro přepnutí (např. '3' přepne středu denní, '4' čtvrtek denní, '8-14' celou noční).")
            _print("  [V] všechny dny na obou směnách ANO | [Z] všechny dny na obou směnách NE | [Q] zrušit | Enter = uložit")
            text = self.read_line("Volba: ")
            if not text:
                if not day_shift and not night_shift:
                    _print("CHYBA: Lékař nemůže pracovat ani na jedné směně – musí mít alespoň jeden den "
                       "na denní nebo noční směně. Zkus to znovu.")
                    continue
                self.project.set_availability(doctor.id, day_shift, night_shift)
                _print("Dostupnost uložena: %s" % doctor.availability_description())
                self.save_action()
                return True
            key_value = _normalize_key(text)
            if key_value in ("q", "zpet", "zrusit"):
                _print("Zrušeno (dostupnost zůstala beze změny).")
                return False
            if key_value in ("v", "vse", "vsechny"):
                day_shift = set(range(7))
                night_shift = set(range(7))
                continue
            if key_value in ("z", "zadne", "zadny"):
                day_shift = set()
                night_shift = set()
                _print("Všechny dny vypnuty. Teď nějaký den zapni (např. '1' = pondělí denní), "
                   "jinak nepůjde dostupnost uložit.")
                continue
            try:
                indexes = parse_numbers(text, 14, default_all=False)
            except ValueError as error:
                _print("CHYBA: %s" % error)
                continue
            for index in indexes:
                if index < 7:
                    if index in day_shift:
                        day_shift.remove(index)
                    else:
                        day_shift.add(index)
                else:
                    day = index - 7
                    if day in night_shift:
                        night_shift.remove(day)
                    else:
                        night_shift.add(day)

    def set_doctor_availability_legacy(self, doctor):
        return self.edit_availability_editor(doctor)

    def prompt_add_day_off(self):
        doctor = self.choose_doctor("Komu přidat volno / dovolenou")
        if doctor is None:
            return
        _print("Zadej období volna (může být i jeden den, od = do).")
        date_from = self.prompt_date("Volno od (např. 2026-01-08 nebo 8.1.2026):")
        date_to = self.prompt_date("Volno do (např. 2026-01-14):", default_value=date_from)
        choice = _normalize_key(self.read_line("Které směny se volno týká? [v = všechny / d = denní / n = noční] (Enter = všechny):"))
        if choice in ("", "v", "vse", "vsechny"):
            shift = None
        elif choice in ("d", "denni"):
            shift = DAY
        elif choice in ("n", "nocni"):
            shift = NIGHT
        else:
            _print("Nerozumím volbě, použiji všechny směny.")
            shift = None
        self.project.add_day_off(doctor.id, date_from, date_to, shift)
        _print("Přidáno volno pro %s: %s" % (doctor.name, doctor.availability_description()))
        self.save_action()

    def prompt_delete_day_off(self):
        doctor = self.choose_doctor("Komu smazat volno")
        if doctor is None:
            return
        if not doctor.days_off:
            _print("Tento lékař nemá žádné volno.")
            return
        for i, v in enumerate(doctor.days_off, start=1):
            if v["smena"] is None:
                shift = "všechny směny"
            else:
                shift = "denní" if v["smena"] == DAY else "noční"
            _print("  %d) %s – %s (%s)" % (i, format_date(v["od"]), format_date(v["do"]), shift))
        number = self.prompt_int_or_zero("Číslo volna ke smazání (Enter = zpět): ", len(doctor.days_off))
        if number == 0:
            return
        deleted = self.project.delete_day_off(doctor.id, number)
        _print("Smazáno volno %s – %s." % (format_date(deleted["od"]), format_date(deleted["do"])))
        self.save_action()

    def availability_overview(self):
        if not self.project.doctors:
            _print("Zatím žádní lékaři.")
            return
        _print("\nPřehled dostupnosti:")
        for i, d in enumerate(self.project.doctors, start=1):
            _print("  %d) %s – %s" % (i, d.name, d.availability_description()))

    # ------------------------------------------------------------------
    # Pravidla
    # ------------------------------------------------------------------

    def menu_rules(self):
        while True:
            _print("\n--- PRAVIDLA ---")
            _print("  [O] Obsazení směn (kolik lékařů denně/nocně, všední/víkend)")
            _print("  [M] Max. služeb lékaře na den (nyní: %s)" % self.project.max_per_day)
            _print("  [N] Zákaz denní služby po noční (nyní: %s)" % ("ANO" if self.project.ban_day_after_night else "NE"))
            _print("  [C] Počty služeb lékaře (min/max, týden/celkem, denní/noční)")
            _print("  [S] Série dnů / nocí po sobě")
            _print("  [D] Dvojice a společníci")
            _print("  [K] Požadavek na kvalifikaci na směně")
            _print("  [F] Preference lékaře (skóre)")
            _print("  [P] Počet procesů při generování (nyní: %d)" % self.project.processes)
            _print("  [V] Výpis všech pravidel")
            _print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice == "o":
                self.rule_staffing()
            elif choice == "m":
                self.rule_max_per_day()
            elif choice == "n":
                self.rule_after_night()
            elif choice == "c":
                self.menu_counts()
            elif choice == "s":
                self.menu_series()
            elif choice == "d":
                self.menu_relations()
            elif choice == "k":
                self.menu_qualifications()
            elif choice == "f":
                self.menu_preferences()
            elif choice == "p":
                self.project.processes = self.prompt_int(
                    "Počet pracovních procesů při generování (1–128) [%d]: " % self.project.processes,
                    default_value=self.project.processes, minimum=1, maximum=128)
                _print("Počet procesů nastaven na %d." % self.project.processes)
                self.save_action()
            elif choice == "v":
                self.list_rules()
            elif choice in ("z", ""):
                return
            else:
                _print("Neznámá volba.")

    def rule_staffing(self):
        _print("Aktuální obsazení: denní všední %d, denní víkend %d, noční všední %d, noční víkend %d" % (
            self.project.staffing["DENNI"]["vsedni"], self.project.staffing["DENNI"]["vikend"],
            self.project.staffing["NOCNI"]["vsedni"], self.project.staffing["NOCNI"]["vikend"]))
        _print("Zadej, kolik lékařů má být na směně (0 = směna se neobsazuje). Enter = ponechat.")
        for shift, name in (("DENNI", "Denní"), ("NOCNI", "Noční")):
            for weekday, day_name in (("vsedni", "všední dny"), ("vikend", "víkend")):
                current = self.project.staffing[shift][weekday]
                value = self.prompt_int("%s směna, %s [%d]: " % (name, day_name, current),
                                         default_value=current, minimum=0, maximum=50)
                self.project.staffing[shift][weekday] = value
        _print("Nové obsazení: denní všední %d, denní víkend %d, noční všední %d, noční víkend %d" % (
            self.project.staffing["DENNI"]["vsedni"], self.project.staffing["DENNI"]["vikend"],
            self.project.staffing["NOCNI"]["vsedni"], self.project.staffing["NOCNI"]["vikend"]))
        self.save_action()

    def rule_max_per_day(self):
        value = self.prompt_int(
            "Max. počet služeb jednoho lékaře v jeden den [%d]: " % self.project.max_per_day,
            default_value=self.project.max_per_day, minimum=1, maximum=10)
        self.project.max_per_day = value
        _print("Nastaveno: max. %d služba(y) na den." % value)
        self.save_action()

    def rule_after_night(self):
        self.project.ban_day_after_night = self.ask_yes_no(
            "Zakázat lékaři denní službu hned následující den po noční? [A/n] (nyní %s): " % (
                "ANO" if self.project.ban_day_after_night else "NE"), default_value=self.project.ban_day_after_night)
        _print("Nastaveno: zákaz denní po noční = %s." % ("ANO" if self.project.ban_day_after_night else "NE"))
        self.save_action()

    def count_description(self, rule):
        doctor = self.project.find_doctor(rule["doktor"])
        first_name = doctor.name if doctor else "?";
        verb = "alespoň" if rule["druh"] == "min" else "nejvýše"
        return "%s: %s %d (%s, %s)" % (
            first_name, verb, rule["cislo"], AREA_NAMES[rule["oblast"]],
            TYPE_NAMES[rule["typ"]])

    def menu_counts(self):
        while True:
            _print("\n--- POČTY SLUŽEB LÉKAŘE ---")
            _print("  [P] Přidat pravidlo (např. David min. 2 služby týdně, Eva max. 3 týdně)")
            _print("  [V] Vypsat pravidla")
            _print("  [S] Smazat pravidlo")
            _print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                doctor = self.choose_doctor("Kterému lékaři nastavit počet služeb")
                if doctor is None:
                    continue
                while True:
                    kind = _normalize_key(self.read_line("Omezení: [min] alespoň / [max] nejvýše: "))
                    if kind in ("min", "alespon", "a", "m"):
                        kind = "min"; break
                    if kind in ("max", "nejvyse", "n"):
                        kind = "max"; break
                    _print("Napiš min nebo max.")
                number = self.prompt_int("Počet služeb: ", minimum=0, maximum=366)
                while True:
                    area = _normalize_key(self.read_line("Období: [t] každý týden / [c] celé období: "))
                    if area in ("t", "tyden", "tydne", "týden"):
                        area = "tyden"; break
                    if area in ("c", "celkem", "obdobi", "cele"):
                        area = "celkem"; break
                    _print("Napiš t (týden) nebo c (celkem).")
                while True:
                    type_value = _normalize_key(self.read_line("Typ služeb: [v] všechny / [d] denní / [n] noční: "))
                    if type_value in ("v", "vse", "vsechny"):
                        type_value = "vse"; break
                    if type_value in ("d", "denni", "den"):
                        type_value = "DENNI"; break
                    if type_value in ("n", "nocni", "noc"):
                        type_value = "NOCNI"; break
                    _print("Napiš v, d nebo n.")
                rule = {"doktor": doctor.id, "druh": kind, "cislo": number, "oblast": area, "typ": type_value}
                self.project.shift_counts.append(rule)
                _print("Přidáno: " + self.count_description(rule))
                self.save_action()
            elif choice in ("v", "w"):
                if not self.project.shift_counts:
                    _print("Žádná pravidla počtů.")
                else:
                    for i, p in enumerate(self.project.shift_counts, start=1):
                        _print("  %d) %s" % (i, self.count_description(p)))
            elif choice in ("s", "-"):
                if not self.project.shift_counts:
                    _print("Žádná pravidla počtů.")
                    continue
                for i, p in enumerate(self.project.shift_counts, start=1):
                    _print("  %d) %s" % (i, self.count_description(p)))
                number = self.prompt_int_or_zero(
                    "Číslo pravidla ke smazání (Enter = zpět): ", len(self.project.shift_counts))
                if number == 0:
                    continue
                deleted = self.project.shift_counts.pop(number - 1)
                _print("Smazáno: " + self.count_description(deleted))
                self.save_action()
            elif choice in ("z", ""):
                return
            else:
                _print("Neznámá volba.")

    def prompt_int_or_zero(self, prompt, maximum):
        """Jako prompt_int, ale Enter (prázdné) znamená 0 = zpět."""
        while True:
            text = self.read_line(prompt)
            if not text:
                return 0
            try:
                value = int(text)
            except ValueError:
                _print("Zadej číslo.")
                continue
            if 1 <= value <= maximum:
                return value
            _print("Číslo musí být 1 až %d (Enter = zpět)." % maximum)

    def series_description(self, rule):
        doctor = self.project.find_doctor(rule["doktor"])
        first_name = doctor.name if doctor else "?"
        co = "dní po sobě" if rule["druh"] == "max_dni" else "nocí po sobě"
        return "%s: nejvýše %d %s" % (first_name, rule["cislo"], co)

    def menu_series(self):
        while True:
            _print("\n--- SÉRIE DNŮ / NOCÍ PO SOBĚ ---")
            _print("  [P] Přidat pravidlo (např. Gabriela max. 1 noc po sobě, max. 3 dny po sobě)")
            _print("  [V] Vypsat pravidla")
            _print("  [S] Smazat pravidlo")
            _print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                doctor = self.choose_doctor("Kterému lékaři nastavit sérii")
                if doctor is None:
                    continue
                while True:
                    kind = _normalize_key(self.read_line("Série: [d] dní po sobě / [n] nocí po sobě: "))
                    if kind in ("d", "den", "dni", "max_dni"):
                        kind = "max_dni"; break
                    if kind in ("n", "noc", "noci", "max_noci"):
                        kind = "max_noci"; break
                    _print("Napiš d (dny) nebo n (noci).")
                number = self.prompt_int("Maximální počet po sobě: ", minimum=0, maximum=366)
                rule = {"doktor": doctor.id, "druh": kind, "cislo": number}
                self.project.series.append(rule)
                _print("Přidáno: " + self.series_description(rule))
                self.save_action()
            elif choice in ("v", "w"):
                if not self.project.series:
                    _print("Žádná pravidla sérií.")
                else:
                    for i, p in enumerate(self.project.series, start=1):
                        _print("  %d) %s" % (i, self.series_description(p)))
            elif choice in ("s", "-"):
                if not self.project.series:
                    _print("Žádná pravidla sérií.")
                    continue
                for i, p in enumerate(self.project.series, start=1):
                    _print("  %d) %s" % (i, self.series_description(p)))
                number = self.prompt_int_or_zero("Číslo pravidla ke smazání (Enter = zpět): ", len(self.project.series))
                if number == 0:
                    continue
                deleted = self.project.series.pop(number - 1)
                _print("Smazáno: " + self.series_description(deleted))
                self.save_action()
            elif choice in ("z", ""):
                return
            else:
                _print("Neznámá volba.")

    def _pair_description(self, rule):
        a = self.project.find_doctor(rule["doktor1"])
        b = self.project.find_doctor(rule["doktor2"])
        name_list = "%s + %s" % (a.name if a else "?", b.name if b else "?")
        if rule["druh"] == "nesmi_spolu":
            return name_list + " – nesmějí být spolu"
        return "%s – spolu jen: %s" % (name_list, RANGE_NAMES.get(rule.get("dny", "vse"), "?"))

    def _companion_description(self, rule):
        a = self.project.find_doctor(rule["doktor"])
        name_list = ", ".join(
            self.project.find_doctor(i).name if self.project.find_doctor(i) else "?"
            for i in rule["spolecnici"]
        )
        return "%s – jen s někým z: %s" % (a.name if a else "?", name_list or "nikdo")

    def menu_relations(self):
        while True:
            _print("\n--- DVOJICE A SPOLEČNÍCI ---")
            _print("  [D] Přidat dvojici, která nesmí být spolu na směně")
            _print("  [V] Přidat dvojici, která může být spolu jen o víkendu / ve všední dny")
            _print("  [S] Přidat lékaře, který může být jen s někým z uvedených")
            _print("  [P] Vypsat vztahy")
            _print("  [X] Smazat vztah")
            _print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("d", "+"):
                a = self.choose_doctor("První lékař dvojice")
                if a is None:
                    continue
                b = self.choose_doctor("Druhý lékař dvojice", exclude=[a.id])
                if b is None:
                    continue
                rule = {"doktor1": a.id, "doktor2": b.id, "druh": "nesmi_spolu"}
                self.project.pairs.append(rule)
                _print("Přidáno: " + self._pair_description(rule))
                self.save_action()
            elif choice in ("v", "w"):
                a = self.choose_doctor("První lékař dvojice")
                if a is None:
                    continue
                b = self.choose_doctor("Druhý lékař dvojice", exclude=[a.id])
                if b is None:
                    continue
                days = self.prompt_range("Spolu jen: [v] víkend / [vs] všední dny / [a] všechny dny (Enter = víkend):",
                                        default_value="vikend")
                if days == "vse":
                    _print("Poznámka: 'všechny dny' znamená, že spolu mohou být kdykoli (žádné omezení).")
                rule = {"doktor1": a.id, "doktor2": b.id, "druh": "spolu_jen", "dny": days}
                self.project.pairs.append(rule)
                _print("Přidáno: " + self._pair_description(rule))
                self.save_action()
            elif choice in ("s",):
                a = self.choose_doctor("Lékař, který může být jen s někým z uvedených")
                if a is None:
                    continue
                others = [d for d in self.project.doctors if d.id != a.id]
                if not others:
                    _print("Nejsou tu žádní další lékaři.")
                    continue
                # Pro společníky chceme prázdný vstup = zrušit, proto vlastní načtení.
                for i, d in enumerate(others, start=1):
                    _print("  %d) %s" % (i, d.name))
                while True:
                    text = self.read_line("Čísla společníků (např. 1,3 nebo 1-3; Enter = zpět):")
                    if not text:
                        selected = None
                        break
                    try:
                        indexes = self.parse_selection(text, len(others), default_all=False)
                        selected = [others[i] for i in indexes]
                        break
                    except ValueError as error:
                        _print("CHYBA: %s" % error)
                if not selected:
                    continue
                rule = {"doktor": a.id, "spolecnici": [d.id for d in selected]}
                self.project.companions.append(rule)
                _print("Přidáno: " + self._companion_description(rule))
                self.save_action()
            elif choice in ("p", "w"):
                self.list_relations()
            elif choice in ("x", "-"):
                self.prompt_delete_relation()
            elif choice in ("z", ""):
                return
            else:
                _print("Neznámá volba.")

    def list_relations(self):
        if not self.project.pairs and not self.project.companions:
            _print("Žádné vztahy mezi lékaři.")
            return
        if self.project.pairs:
            _print("Dvojice:")
            for i, p in enumerate(self.project.pairs, start=1):
                _print("  %d) %s" % (i, self._pair_description(p)))
        if self.project.companions:
            _print("Společníci:")
            for i, p in enumerate(self.project.companions, start=1):
                _print("  %d) %s" % (i, self._companion_description(p)))

    def prompt_delete_relation(self):
        items = []
        for i, p in enumerate(self.project.pairs):
            items.append(("dvojice", i, self._pair_description(p)))
        for i, p in enumerate(self.project.companions):
            items.append(("spolecnik", i, self._companion_description(p)))
        if not items:
            _print("Žádné vztahy ke smazání.")
            return
        for i, (_, _, description) in enumerate(items, start=1):
            _print("  %d) %s" % (i, description))
        number = self.prompt_int_or_zero("Číslo vztahu ke smazání (Enter = zpět): ", len(items))
        if number == 0:
            return
        kind, index, description = items[number - 1]
        if kind == "dvojice":
            self.project.pairs.pop(index)
        else:
            self.project.companions.pop(index)
        _print("Smazáno: " + description)
        self.save_action()

    def choose_qualification(self):
        """Výběr z pevného číselného katalogu kvalifikací (žádný volný text)."""
        self.list_catalog()
        while True:
            text = self.read_line("Vyber kvalifikaci (číslo 1–%d, Enter = zpět): " % len(QUALIFICATION_CATALOG))
            if not text:
                return None
            try:
                number = int(text)
                if 1 <= number <= len(QUALIFICATION_CATALOG):
                    qualifications = QUALIFICATION_CATALOG[number - 1]
                    if not any(qualifications in d.qualifications for d in self.project.doctors):
                        _print("Pozor: kvalifikaci '%s' nemá zatím žádný lékař – požadavek na ni "
                           "půjde splnit jen tehdy, když ji nějakému lékaři přidáš (L → U)." % qualifications)
                    return qualifications
            except ValueError:
                pass
            _print("Zadej číslo 1 až %d." % len(QUALIFICATION_CATALOG))

    def requirement_description(self, p):
        shift = "denní" if p["smena"] == "DENNI" else "noční"
        return "Na %s směně (%s) alespoň %s s kvalifikací '%s'" % (
            shift, RANGE_NAMES.get(p.get("dny", "vse"), "?"), doctors_text(p["minimum"]), p["kvalifikace"])

    def menu_qualifications(self):
        while True:
            _print("\n--- POŽADAVEK NA KVALIFIKACI NA SMĚNĚ ---")
            _print("  [P] Přidat požadavek (např. na každé směně alespoň 1 chirurg)")
            _print("  [V] Vypsat požadavky")
            _print("  [S] Smazat požadavek")
            _print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                qualification = self.choose_qualification()
                if qualification is None:
                    continue
                shift = "DENNI" if self.prompt_shift("Na které směně? [d/n]:") == DAY else "NOCNI"
                days = self.prompt_range("Ve které dny? [v = vše / vs = všední / vi = víkend] (Enter = vše):")
                minimum = self.prompt_int("Alespoň kolik lékařů s kvalifikací '%s'? [1]: " % qualification, default_value=1, minimum=1, maximum=50)
                p = {"smena": shift, "dny": days, "kvalifikace": qualification, "minimum": minimum}
                self.project.requirements.append(p)
                _print("Přidáno: " + self.requirement_description(p))
                self.save_action()
            elif choice in ("v", "w"):
                if not self.project.requirements:
                    _print("Žádné požadavky na kvalifikaci.")
                else:
                    for i, p in enumerate(self.project.requirements, start=1):
                        _print("  %d) %s" % (i, self.requirement_description(p)))
            elif choice in ("s", "-"):
                if not self.project.requirements:
                    _print("Žádné požadavky na kvalifikaci.")
                    continue
                for i, p in enumerate(self.project.requirements, start=1):
                    _print("  %d) %s" % (i, self.requirement_description(p)))
                number = self.prompt_int_or_zero("Číslo požadavku ke smazání (Enter = zpět): ", len(self.project.requirements))
                if number == 0:
                    continue
                deleted = self.project.requirements.pop(number - 1)
                _print("Smazáno: " + self.requirement_description(deleted))
                self.save_action()
            elif choice in ("z", ""):
                return
            else:
                _print("Neznámá volba.")

    def preference_description(self, p):
        doctor = self.project.find_doctor(p["doktor"])
        first_name = doctor.name if doctor else "?"
        shift = "denní" if p["smena"] == "DENNI" else "noční"
        return "%s preferuje %s směnu (%s)" % (first_name, shift, RANGE_NAMES.get(p.get("dny", "vse"), "?"))

    def menu_preferences(self):
        while True:
            _print("\n--- PREFERENCE LÉKAŘŮ (skóre) ---")
            _print("  [P] Přidat preferenci (např. Ivan preferuje noční směny)")
            _print("  [V] Vypsat preference")
            _print("  [S] Smazat preferenci")
            _print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                doctor = self.choose_doctor("Který lékař má preferenci")
                if doctor is None:
                    continue
                shift = "DENNI" if self.prompt_shift("Kterou směnu preferuje? [d/n]:") == DAY else "NOCNI"
                days = self.prompt_range("Ve které dny? [v = vše / vs = všední / vi = víkend] (Enter = vše):")
                p = {"doktor": doctor.id, "smena": shift, "dny": days}
                self.project.preferences.append(p)
                _print("Přidáno: " + self.preference_description(p))
                self.save_action()
            elif choice in ("v", "w"):
                if not self.project.preferences:
                    _print("Žádné preference.")
                else:
                    for i, p in enumerate(self.project.preferences, start=1):
                        _print("  %d) %s" % (i, self.preference_description(p)))
            elif choice in ("s", "-"):
                if not self.project.preferences:
                    _print("Žádné preference.")
                    continue
                for i, p in enumerate(self.project.preferences, start=1):
                    _print("  %d) %s" % (i, self.preference_description(p)))
                number = self.prompt_int_or_zero("Číslo preference ke smazání (Enter = zpět): ", len(self.project.preferences))
                if number == 0:
                    continue
                deleted = self.project.preferences.pop(number - 1)
                _print("Smazáno: " + self.preference_description(deleted))
                self.save_action()
            elif choice in ("z", ""):
                return
            else:
                _print("Neznámá volba.")

    def list_rules(self):
        p = self.project
        _print("\nPRAVIDLA PROJEKTU '%s'" % p.name)
        _print("  Obsazení směn: denní všední %d, denní víkend %d, noční všední %d, noční víkend %d" % (
            p.staffing["DENNI"]["vsedni"], p.staffing["DENNI"]["vikend"],
            p.staffing["NOCNI"]["vsedni"], p.staffing["NOCNI"]["vikend"]))
        _print("  Max. služeb lékaře na den: %s" % p.max_per_day)
        _print("  Zákaz denní služby po noční: %s" % ("ANO" if p.ban_day_after_night else "NE"))
        _print("  Počet procesů při generování: %d" % p.processes)
        if p.shift_counts:
            _print("  Počty služeb:")
            for x in p.shift_counts:
                _print("    - " + self.count_description(x))
        if p.series:
            _print("  Série:")
            for x in p.series:
                _print("    - " + self.series_description(x))
        if p.pairs or p.companions:
            _print("  Vztahy:")
            for x in p.pairs:
                _print("    - " + self._pair_description(x))
            for x in p.companions:
                _print("    - " + self._companion_description(x))
        if p.requirements:
            _print("  Kvalifikační požadavky:")
            for x in p.requirements:
                _print("    - " + self.requirement_description(x))
        if p.preferences:
            _print("  Preference:")
            for x in p.preferences:
                _print("    - " + self.preference_description(x))

    # ------------------------------------------------------------------
    # Rozpisy
    # ------------------------------------------------------------------

    def menu_schedules(self):
        while True:
            _print("\n--- ROZPISY (celkem %d) ---" % len(self.project.schedules))
            _print("  [N] Nový rozpis (vygenerovat)")
            _print("  [V] Zobrazit rozpis")
            _print("  [U] Upravit rozpis ručně")
            _print("  [E] Exportovat (HTML / PDF, CSV, kalendáře .ics)")
            _print("  [S] Smazat rozpis")
            _print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("n", "+"):
                self.new_schedule()
            elif choice in ("v", "w"):
                self.show_schedule()
            elif choice == "u":
                self.prompt_edit_schedule()
            elif choice in ("e", "export"):
                self.prompt_export_schedule()
            elif choice in ("s", "-"):
                self.prompt_delete_schedule()
            elif choice in ("z", ""):
                return
            else:
                _print("Neznámá volba.")

    def choose_period(self):
        today = date.today()
        next_monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
        if today.month == 12:
            next_month_first = date(today.year + 1, 1, 1)
        else:
            next_month_first = date(today.year, today.month + 1, 1)
        if next_month_first.month == 12:
            month_after_next_first = date(next_month_first.year + 1, 1, 1)
        else:
            month_after_next_first = date(next_month_first.year, next_month_first.month + 1, 1)
        number_of_days_in_month = (month_after_next_first - next_month_first).days

        _print("\nNa jaké období chceš rozpis vytvořit?")
        _print("  [1] Příští týden (pondělí–neděle, 7 dní: %s)" % format_period(next_monday, 7))
        _print("  [2] Další 2 týdny (14 dní od %s)" % format_date(next_monday))
        _print("  [3] Příští měsíc (%s, %d dní)" % (format_period(next_month_first, number_of_days_in_month), number_of_days_in_month))
        _print("  [4] Vlastní období (zadat začátek a počet dní)")
        _print("  [Z] Zpět")
        choice = _normalize_key(self.read_line("Volba [1-4] (Enter = 1): ")) or "1"
        if choice in ("z",):
            return None
        if choice == "1":
            return next_monday, 7
        if choice == "2":
            return next_monday, 14
        if choice == "3":
            return next_month_first, number_of_days_in_month
        if choice == "4":
            start = self.prompt_date(
                "Začátek období (např. 2026-01-05; Enter = příští pondělí %s): " % format_date(next_monday),
                default_value=next_monday)
            count = self.prompt_int("Počet dní (1–366) [7]: ", default_value=7, minimum=1, maximum=366)
            return start, count
        _print("Neplatná volba.")
        return None

    def new_schedule(self):
        if not self.project.doctors:
            _print("Nejdřív přidej lékaře (L → P) a nastav jim dostupnost (D).")
            return
        period = self.choose_period()
        if period is None:
            return
        start, number_of_days = period
        _print("\nKteří lékaři mají být v rozpisu? (Enter = všichni)")
        selected = self.choose_multiple_doctors(
            self.project.doctors, "Čísla lékařů (např. 1,3-5; Enter = všichni; Z = zpět): ", default_all=True)
        if not selected:
            return
        selected_ids = [d.id for d in selected]
        _print("\nPřipravuji rozpis:")
        _print("  Období: %s (%s)" % (format_period(start, number_of_days), days_text(number_of_days)))
        _print("  Lékaři (%d): %s" % (len(selected), ", ".join(d.name for d in selected)))
        _print("  Obsazení: denní všední %d / víkend %d | noční všední %d / víkend %d" % (
            self.project.staffing["DENNI"]["vsedni"], self.project.staffing["DENNI"]["vikend"],
            self.project.staffing["NOCNI"]["vsedni"], self.project.staffing["NOCNI"]["vikend"]))
        _print("  Pravidla: max. %d služba na den, po noční %s, procesy: %d" % (
            self.project.max_per_day, "zákaz denní" if self.project.ban_day_after_night else "bez omezení",
            self.project.processes))
        if not self.ask_yes_no("Spustit generování? [A/n]: ", True):
            _print("Zrušeno.")
            return

        # Pro běžné uživatele hledáme automaticky první platný rozpis.
        # Volba technologie hledání se nezobrazuje.
        mode = ("LIMIT", 1)
        max_store = None

        try:
            configuration = self.project.build_configuration(start, number_of_days, selected_ids, processes=self.project.processes)
        except ValueError as error:
            _print("CHYBA: %s" % error)
            return
        configuration.source = "Projekt: %s | %s" % (self.project.name, format_period(start, number_of_days))
        configuration.settings = {"rezim": mode, "procesy": self.project.processes}
        if mode[0] in ("BEZ", "TIMEOUT"):
            configuration.settings["max_ulozit"] = max_store
        self.controller.prepare_run(configuration)
        _print("\nSpouštím generování… (může to chvíli trvat)")
        answer = self.controller.start_run()
        if answer:
            _print(answer)
        if self.controller.state in ("BEZI", "PAUZA"):
            _print("Během generování můžeš psát: s = stav, p = pauza, o = pokračuj, r = restart, "
               "x = přerušit a vrátit se do menu, k = konec aplikace.")
            self.wait_for_generation()
        if self.controller.run is None:
            return
        run = self.controller.run
        stored = list(run.stored)
        found_count = run.found_total
        if not stored:
            _print("\nŽádný úplný rozpis se nepodařilo najít (nalezeno %d řešení)." % found_count)
            _print("Kde chybí lékaři nebo co brání rozpisu:")
            for line in diagnose_coverage(configuration):
                _print("  - " + line)
            _print("Můžeš upravit dostupnost (D), pravidla (P) nebo přidat další lékaře (L).")
            return
        _print("\nNalezeno celkem %d řešení, uloženo %d." % (found_count, len(stored)))
        if run.settings.max_store is not None and run.settings.mode != "LIMIT" and found_count > len(stored):
            _print("Pozn.: všech %d řešení bylo spočítáno, ale kvůli limitu ukládání se jich uložilo prvních %d." % (
                found_count, len(stored)))
        first = stored[0]
        try:
            schedule = self.project.add_schedule_from_result(
                start, number_of_days, selected_ids, first[0], score=first[1], source="vygenerováno")
        except ValueError as error:
            _print("CHYBA při ukládání výsledku: %s" % error)
            return
        self.save_action()
        _print("Uložen jako rozpis č. %d." % schedule.id)
        _print("")
        _print(format_table(self.project, schedule))
        if not schedule.is_valid:
            _print("Upozornění:")
            for problem in schedule.problems:
                _print("  - " + problem)
        next_item = stored[1:]
        if next_item:
            if self.ask_yes_no("Uložit i dalších %d nalezených řešení jako samostatné rozpisy? [a/N]: " % len(next_item), False):
                stored_count = 0
                for teams, score in next_item:
                    try:
                        self.project.add_schedule_from_result(
                            start, number_of_days, selected_ids, teams, score=score, source="vygenerováno")
                        stored_count += 1
                    except ValueError as error:
                        _print("CHYBA: %s" % error)
                        break
                self.save_action()
                _print("Uloženo dalších %d rozpisů." % stored_count)

    def wait_for_generation(self):
        """Čeká na výsledek a přitom zpracovává krátké příkazy pro ovládání výpočtu."""
        print("> ", end="", flush=True)
        while self.controller.state in ("BEZI", "PAUZA"):
            try:
                line = self.message_queue.get(timeout=0.1)
            except queue.Empty:
                self.controller.check_run()
                continue
            self.controller.check_run()
            if line is None:
                self.controller.shutdown()
                raise ExitApplication("Konec vstupu")
            command = _normalize_key(line)
            if command in ("s", "stav"):
                _print(self.controller.state_text_value())
            elif command in ("p", "pauza"):
                _print(self.controller.pause_event())
            elif command in ("o", "pokracuj", "resume"):
                _print(self.controller.resume())
            elif command in ("r", "restart"):
                _print(self.controller.restart())
            elif command in ("x", "prerusit", "zrusit", "stop"):
                self.controller.stop_active(note="uzivatel prerusil", reason="PRERUSENO")
                _print("Generování přerušeno. Můžeš upravit lékaře, dostupnost nebo pravidla a zkusit to znovu.")
                return
            elif command in ("k", "konec", "exit", "quit"):
                self.controller.shutdown()
                raise ExitApplication("Konec")
            elif not command:
                pass
            else:
                _print("Běží generování. Příkazy: s = stav, p = pauza, o = pokračuj, r = restart, "
                   "x = přerušit, k = konec aplikace.")
            if self.controller.state in ("BEZI", "PAUZA"):
                print("> ", end="", flush=True)
        _print("")

    def choose_schedule(self, prompt="Vyber rozpis"):
        if not self.project.schedules:
            _print("Zatím žádné rozpisy. Vytvoř nový přes R → N.")
            return None
        for i, r in enumerate(self.project.schedules, start=1):
            state = "v pořádku" if r.is_valid else "s upozorněními (%d)" % len(r.problems)
            _print("  %d) %s – %s | %s | stav: %s" % (
                i, r.name, r.period_text, days_text(r.number_of_days), state))
        while True:
            text = self.read_line(prompt + " (číslo, Enter = zpět):")
            if not text:
                return None
            try:
                number = int(text)
                if 1 <= number <= len(self.project.schedules):
                    return self.project.schedules[number - 1]
            except ValueError:
                pass
            _print("Zadej číslo 1 až %d." % len(self.project.schedules))

    def show_schedule(self):
        schedule = self.choose_schedule("Který rozpis zobrazit")
        if schedule is None:
            return
        problems = self.project.validate_schedule(schedule)
        self.save_action()
        _print("")
        _print(format_table(self.project, schedule))
        if problems:
            _print("Upozornění (%d):" % len(problems))
            for problem in problems:
                _print("  - " + problem)
        else:
            _print("Stav: v pořádku – všechna pravidla jsou splněna.")
        if schedule.score:
            _print("Skóre preferencí: %d" % schedule.score)

    def prompt_delete_schedule(self):
        schedule = self.choose_schedule("Který rozpis smazat")
        if schedule is None:
            return
        if not self.ask_yes_no("Opravdu smazat rozpis č. %d (%s)? [a/N]: " % (schedule.id, schedule.period_text), False):
            _print("Nesmazáno.")
            return
        self.project.delete_schedule(schedule.id)
        _print("Rozpis smazán.")
        self.save_action()

    def prompt_export_schedule(self):
        schedule = self.choose_schedule("Který rozpis exportovat")
        if schedule is None:
            return
        self.project.validate_schedule(schedule)
        if schedule.problems:
            _print("Pozor: rozpis má upozornění (%d) – v exportu budou vyznačena." % len(schedule.problems))
        try:
            result_value = export_schedule(self.project, schedule, self.outputs_dir)
        except OSError as error:
            _print("CHYBA při exportu: %s" % error)
            return
        self.save_action()
        _print("\nExport rozpisu č. %d uložen do složky: %s" % (schedule.id, result_value["directory"]))
        _print("  HTML přehled: %s" % result_value["html"])
        _print("  CSV tabulka:  %s" % result_value["csv"])
        _print("  Kalendáře .ics: %d souborů ve složce %s" % (
            len(result_value["calendars"]), os.path.join(result_value["directory"], "calendar")))
        _print("PDF: otevři HTML přehled v prohlížeči a klikni na tlačítko „Vytisknout / uložit jako PDF“, "
           "pak zvol „Uložit jako PDF“.")
        if self.ask_yes_no("Otevřít HTML přehled v prohlížeči? [A/n]: ", True):
            open_in_browser(result_value["html"])

    def prompt_edit_schedule(self):
        schedule = self.choose_schedule("Který rozpis upravit")
        if schedule is None:
            return
        while True:
            problems = self.project.validate_schedule(schedule)
            _print("")
            _print(format_table(self.project, schedule))
            if problems:
                _print("Upozornění (%d):" % len(problems))
                for problem in problems:
                    _print("  - " + problem)
            _print("Úprava rozpisu:")
            _print("  [P] Přidat lékaře na směnu")
            _print("  [O] Odebrat lékaře ze směny")
            _print("  [V] Vyměnit lékaře na směně")
            _print("  [Z] Zpět (změny jsou uložené)")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                self.edit_shift(schedule, "pridat")
            elif choice in ("o", "-"):
                self.edit_shift(schedule, "odebrat")
            elif choice in ("v", "w"):
                self.edit_shift(schedule, "vymenit")
            elif choice in ("z", ""):
                self.project.validate_schedule(schedule)
                self.save_action()
                return
            else:
                _print("Neznámá volba.")

    def edit_shift(self, schedule, action):
        text = self.read_line("Den (1–%d, Enter = zpět): " % schedule.number_of_days)
        if not text:
            return
        try:
            day = int(text)
        except ValueError:
            _print("Zadej číslo dne.")
            return
        if day < 1 or day > schedule.number_of_days:
            _print("Den musí být 1 až %d." % schedule.number_of_days)
            return
        shift = self.prompt_shift("Směna [d/n] (Enter = zpět): ", allow_empty=True)
        if shift is None:
            return
        index = 2 * (day - 1) + shift
        date_value = schedule.start + timedelta(days=day - 1)
        required = self.project.required_count_for(date_value, shift)
        team = schedule.teams[index]
        shift_name = "denní" if shift == DAY else "noční"
        _print("\nDen %d (%s, %s) – %s směna | požadováno %s" % (
            day, format_date(date_value), ["pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle"][date_value.weekday()],
            shift_name, doctors_text(required)))
        _print("Aktuálně na směně: %s" % (", ".join(
            self.project.find_doctor(i).name if self.project.find_doctor(i) else "?" for i in team) or "nikdo"))

        if action == "pridat":
            if len(team) >= required:
                _print("Směna je už plná (požadováno %d). Nejdřív někoho odeber nebo použij výměnu." % required)
                return
            doctor = self.choose_doctor("Kterého lékaře přidat")
            if doctor is None:
                return
            if doctor.id in team:
                _print("Tento lékař už na směně je.")
                return
            self._try_edit(schedule, lambda: team.append(doctor.id),
                              "Přidán %s na %s směnu dne %d." % (doctor.name, shift_name, day))
        elif action == "odebrat":
            if not team:
                _print("Na směně nikdo není.")
                return
            for i, doctor_id in enumerate(team, start=1):
                d = self.project.find_doctor(doctor_id)
                _print("  %d) %s" % (i, d.name if d else "?"))
            number = self.prompt_int_or_zero("Koho odebrat? (číslo, Enter = zpět): ", len(team))
            if number == 0:
                return
            doctor_id = team[number - 1]
            d = self.project.find_doctor(doctor_id)
            first_name = d.name if d else "?"
            self._try_edit(schedule, lambda: team.pop(number - 1),
                              "Odebrán %s z %s směny dne %d." % (first_name, shift_name, day))
        else:
            if not team:
                _print("Na směně nikdo není – nejdřív někoho přidej.")
                return
            _print("Koho vyměnit:")
            for i, doctor_id in enumerate(team, start=1):
                d = self.project.find_doctor(doctor_id)
                _print("  %d) %s" % (i, d.name if d else "?"))
            number = self.prompt_int_or_zero("Číslo lékaře, kterého vyměnit (Enter = zpět): ", len(team))
            if number == 0:
                return
            old_id = team[number - 1]
            _print("Vyber nového lékaře (místo %s):" % (
                self.project.find_doctor(old_id).name if self.project.find_doctor(old_id) else "?"))
            new_value = self.choose_doctor("Nový lékař", exclude=[i for i in team if i != old_id])
            if new_value is None:
                return
            if new_value.id in team:
                _print("Tento lékař už na směně je.")
                return
            old_value = self.project.find_doctor(old_id)
            old_first_name = old_value.name if old_value else "?"
            self._try_edit(schedule, lambda: team.__setitem__(number - 1, new_value.id),
                              "Vyměněn %s za %s na %s směně dne %d." % (old_first_name, new_value.name, shift_name, day))

    def _try_edit(self, schedule, edit_value, description):
        original = [list(t) for t in schedule.teams]
        edit_value()
        problems = self.project.validate_schedule(schedule)
        if problems:
            _print("Po úpravě má rozpis upozornění:")
            for problem in problems:
                _print("  - " + problem)
            if not self.ask_yes_no("Ponechat úpravu i s upozorněním? [A/N]: ", False):
                schedule.teams = original
                self.project.validate_schedule(schedule)
                _print("Úprava zrušena.")
                return False
            schedule.source = "ručně upraveno"
            _print("Uloženo i s upozorněním: " + description)
        else:
            schedule.source = "ručně upraveno"
            _print(description)
        self.project.validate_schedule(schedule)
        self.save_action()
        return True

    # ------------------------------------------------------------------
    # Projekt (ukládání, načítání)
    # ------------------------------------------------------------------

    def menu_project(self):
        while True:
            _print("\n--- PROJEKT ---")
            _print("  Název: %s" % self.project.name)
            _print("  Soubor: %s" % self.project_path)
            _print("  Data se ukládají automaticky po každé změně.")
            _print("  [P] Přejmenovat projekt")
            _print("  [U] Uložit jako jiný soubor")
            _print("  [N] Načíst jiný projekt")
            _print("  [V] Vytvořit nový prázdný projekt")
            _print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice == "p":
                name = self.read_line("Nový název projektu (Enter = ponechat):")
                if name:
                    self.project.name = name
                    self.save_action()
                    _print("Přejmenováno na: %s" % name)
            elif choice == "u":
                name = self.read_line("Název souboru (bez .json, např. moje_nemocnice):")
                if not name:
                    _print("Zrušeno.")
                    continue
                path_value = os.path.join(self.data_dir, safe_filename(name) + ".json")
                if os.path.exists(path_value) and os.path.abspath(path_value) != os.path.abspath(self.project_path):
                    if not self.ask_yes_no("Soubor %s už existuje. Přepsat? [a/N]: " % os.path.basename(path_value), False):
                        _print("Zrušeno.")
                        continue
                try:
                    self.project.save_action(path_value)
                    self.project_path = path_value
                    _print("Uloženo do: %s" % path_value)
                except OSError as error:
                    _print("CHYBA: %s" % error)
            elif choice == "n":
                self.load_project_dialog()
            elif choice == "v":
                if not self.ask_yes_no("Vytvořit nový prázdný projekt? Stávající data zůstanou uložená ve svém souboru. [a/N]: ", False):
                    _print("Zrušeno.")
                    continue
                name = self.read_line("Název souboru nového projektu [novy_projekt]: ") or "novy_projekt"
                path_value = os.path.join(self.data_dir, safe_filename(name) + ".json")
                if os.path.exists(path_value) and not self.ask_yes_no("Soubor %s už existuje. Přepsat? [a/N]: " % os.path.basename(path_value), False):
                    _print("Zrušeno.")
                    continue
                self.project = Project()
                self.project_path = path_value
                self.save_action()
                _print("Vytvořen nový prázdný projekt a uložen do: %s" % path_value)
            elif choice in ("z", ""):
                return
            else:
                _print("Neznámá volba.")

    def load_project_dialog(self):
        file_names = list_projects(self.data_dir)
        if not file_names:
            _print("Ve složce %s nejsou žádné uložené projekty (.json)." % self.data_dir)
            return
        for i, path_value in enumerate(file_names, start=1):
            _print("  %d) %s" % (i, os.path.basename(path_value)))
        while True:
            text = self.read_line("Který projekt načíst? (číslo, Enter = zpět):")
            if not text:
                return
            try:
                number = int(text)
                if 1 <= number <= len(file_names):
                    break
            except ValueError:
                pass
            _print("Zadej číslo 1 až %d." % len(file_names))
        path_value = file_names[number - 1]
        try:
            project = Project.load_action(path_value)
        except ValueError as error:
            _print("CHYBA: %s" % error)
            return
        self.project = project
        self.project_path = path_value
        self.project_loaded = True
        _print("Načten projekt: %s (%d lékařů, %d rozpisů) ze souboru %s" % (
            project.name, len(project.doctors), len(project.schedules), path_value))


def run_application():
    """Spustí interaktivní aplikaci (vstupní bod z main.py)."""
    data_dir = os.environ.get("SCHEDULER_DATA_DIR") or os.path.join(PROJECT_ROOT, "data")
    logs_dir = os.environ.get("SCHEDULER_LOGS_DIR") or os.path.join(PROJECT_ROOT, "logs")
    outputs_dir = os.environ.get("SCHEDULER_OUTPUTS_DIR") or os.path.join(PROJECT_ROOT, "outputs")
    message_queue = queue.Queue()
    thread = threading.Thread(target=_input_thread, args=(message_queue,), name="InputThread", daemon=True)
    thread.start()
    application = Application(data_dir, logs_dir, outputs_dir, message_queue)
    try:
        application.start_action()
    except ExitApplication:
        pass
    except KeyboardInterrupt:
        _print("\nAplikace ukončena (Ctrl+C).")
    finally:
        application.controller.shutdown()
    _print("Aplikace ukončena.")


if __name__ == "__main__":
    # Přímé spuštění souboru src/app.py (např. v PyCharmu).
    run_application()
