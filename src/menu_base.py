import queue
from .configuration import med_strip, DAY, NIGHT
from .project import (
    med_to_date, med_range, QUALIFICATION_CATALOG, med_catalog, med_numbers, med_quals,
    med_phone, med_email, med_date, DAY_ABBREVIATIONS,
)
def _normalize_key(text):
    return med_strip((text or "").strip()).lower()
class MenuBase:
    def read_line(self, prompt=None):
        if prompt:
            print(prompt)
        print("> ", end="", flush=True)
        while True:
            try:
                line = self.input_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            if line is None:
                raise SystemExit("Konec vstupu")
            return line.strip()
    def ask(self, question, default_value=True):
        while True:
            answer = _normalize_key(self.read_line(question))
            if not answer:
                return default_value
            if answer in ("a", "ano", "y", "yes", "1"):
                return True
            if answer in ("n", "ne", "no", "0"):
                return False
            print("Odpověz A (ano) nebo N (ne).")
    def ask_int(self, prompt, default_value=None, minimum=None, maximum=None):
        while True:
            text = self.read_line(prompt)
            if not text:
                if default_value is not None:
                    return default_value
                print("Zadej celé číslo.")
                continue
            try:
                value = int(text)
            except ValueError:
                print("Zadej celé číslo.")
                continue
            if minimum is not None and value < minimum:
                print("Hodnota musí být alespoň %d." % minimum)
                continue
            if maximum is not None and value > maximum:
                print("Hodnota musí být nejvýše %d." % maximum)
                continue
            return value
    def ask_date(self, prompt, default_value=None):
        while True:
            text = self.read_line(prompt)
            if not text:
                if default_value is not None:
                    return default_value
                print("Zadej datum.")
                continue
            try:
                return med_to_date(text)
            except ValueError as error:
                print(error)
    def ask_shift(self, prompt="Směna [d/n]:", allow_empty=False):
        while True:
            t = _normalize_key(self.read_line(prompt))
            if not t and allow_empty:
                return None
            if t in ("d", "denni", "den"):
                return DAY
            if t in ("n", "nocni", "noc"):
                return NIGHT
            print("Napiš d (denní) nebo n (noční).")
    def ask_range(self, prompt="Dny [v = vše / vs = všední / vi = víkend] (Enter = vše):", default_value="vse"):
        while True:
            text = self.read_line(prompt)
            try:
                if not text:
                    return default_value
                return med_range(text)
            except ValueError as error:
                print(error)
    def parse_choice(self, text, count, default_all=True):
        return med_numbers(text, count, default_all=default_all)
    def save(self):
        try:
            self.project.save(self.project_path)
            self.project_loaded = True
            return True
        except OSError as error:
            print("POZOR: projekt se nepodařilo uložit: %s" % error)
            return False
    def pick_doctor(self, prompt="Vyber lékaře", exclude=None):
        if not self.project.doctors:
            print("Zatím žádní lékaři. Přidej je přes L → P.")
            return None
        exclude = set(exclude or [])
        candidates = [d for d in self.project.doctors if d.id not in exclude]
        if not candidates:
            print("Žádný další lékař k dispozici.")
            return None
        for i, d in enumerate(candidates, start=1):
            print("  %d) %s" % (i, d.name))
        while True:
            text = self.read_line(prompt + " (číslo, Enter = zpět):")
            if not text:
                return None
            try:
                number = int(text)
            except ValueError:
                print("Zadej číslo ze seznamu.")
                continue
            if 1 <= number <= len(candidates):
                return candidates[number - 1]
            print("Číslo musí být 1 až %d." % len(candidates))
    def pick_doctors(self, candidates, prompt, default_all=True):
        for i, d in enumerate(candidates, start=1):
            print("  %d) %s" % (i, d.name))
        while True:
            text = self.read_line(prompt)
            if text in ("z", "Z"):
                return None
            try:
                indexes = self.parse_choice(text, len(candidates), default_all=default_all)
                return [candidates[i] for i in indexes]
            except ValueError as error:
                print(error)
    def show_catalog(self):
        print("Katalog kvalifikací (vybírá se jen čísly):")
        print(med_catalog())
    def ask_contact(self, name, validator, prompt, default_value=None, disable_back=False):
        while True:
            text = self.read_line(prompt)
            if not text:
                if default_value is not None:
                    return default_value
                print("%s nesmí být prázdný." % name)
                continue
            if disable_back and _normalize_key(text) == "z":
                return None
            try:
                return validator(text)
            except ValueError as error:
                print(error)
    def ask_quals(self, prompt, default_value=None, disable_back=False):
        self.show_catalog()
        while True:
            text = self.read_line(prompt)
            if disable_back and _normalize_key(text) in ("z", "zpet"):
                return None
            if not text:
                return list(default_value) if default_value is not None else []
            if text.strip() == "-":
                return []
            try:
                return med_quals(text)
            except ValueError as error:
                print(error)
    def ask_int0(self, prompt, maximum):
        while True:
            text = self.read_line(prompt)
            if not text:
                return 0
            try:
                value = int(text)
            except ValueError:
                print("Zadej číslo.")
                continue
            if 1 <= value <= maximum:
                return value
            print("Číslo musí být 1 až %d (Enter = zpět)." % maximum)
    def pick_qual(self):
        self.show_catalog()
        while True:
            text = self.read_line("Vyber kvalifikaci (číslo 1–%d, Enter = zpět): " % len(QUALIFICATION_CATALOG))
            if not text:
                return None
            try:
                number = int(text)
                if 1 <= number <= len(QUALIFICATION_CATALOG):
                    qualifications = QUALIFICATION_CATALOG[number - 1]
                    if not any(qualifications in d.qualifications for d in self.project.doctors):
                        print("Pozor: kvalifikaci '%s' nemá zatím žádný lékař – požadavek na ni "
                           "půjde splnit jen tehdy, když ji nějakému lékaři přidáš (L → U)." % qualifications)
                    return qualifications
            except ValueError:
                pass
            print("Zadej číslo 1 až %d." % len(QUALIFICATION_CATALOG))
    def menu_doctors(self):
        while True:
            print("\n--- LÉKAŘI (celkem %d) ---" % len(self.project.doctors))
            print("  [P] Přidat lékaře")
            print("  [V] Vypsat lékaře")
            print("  [U] Upravit lékaře")
            print("  [S] Smazat lékaře")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                self.add_doctor()
            elif choice in ("v", "w"):
                self.show_doctors()
            elif choice in ("u", "e"):
                self.edit_doctor()
            elif choice in ("s", "-", "d"):
                self.delete_doctor()
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
    def show_doctors(self):
        if not self.project.doctors:
            print("Zatím žádní lékaři. Přidej je přes L → P.")
            return
        print("\nLÉKAŘI (celkem %d):" % len(self.project.doctors))
        for i, d in enumerate(self.project.doctors, start=1):
            print("  %d) %s" % (i, d.name))
            print("     Telefon: %s | E-mail: %s" % (d.phone_text, d.email_text))
            print("     Kvalifikace: %s" % d.quals_text)
            print("     Dostupnost: %s" % d.availability_text())
    def add_doctor(self):
        first_name = self.read_line("Jméno (Enter = zrušit):")
        if not first_name:
            print("Zrušeno.")
            return
        last_name = self.read_line("Příjmení (Enter = zrušit):")
        if not last_name:
            print("Zrušeno.")
            return
        phone = self.ask_contact(
            "Telefon", med_phone,
            "Telefon (povinný, např. +420 777 123 456; Z = zrušit): ", disable_back=True)
        if phone is None:
            print("Zrušeno.")
            return
        email = self.ask_contact(
            "E-mail", med_email,
            "E-mail (povinný, např. adam@email.cz; Z = zrušit): ", disable_back=True)
        if email is None:
            print("Zrušeno.")
            return
        qualifications = self.ask_quals(
            "Čísla kvalifikací, které lékař má (např. 1,3; Enter = žádné; Z = zrušit): ",
            disable_back=True)
        if qualifications is None:
            print("Zrušeno.")
            return
        doctor = self.project.add_doctor(first_name, last_name, phone, email, qualifications)
        print("Přidán lékař č. %d: %s" % (len(self.project.doctors), doctor.name))
        print("  Telefon: %s | E-mail: %s" % (doctor.phone_text, doctor.email_text))
        print("  Kvalifikace: %s | Dostupnost: %s" % (doctor.quals_text, doctor.availability_text()))
        self.save()
        if self.ask("Nastavit dostupnost hned? (můžeš přepínat jednotlivé dny a směny) [A/n]:", True):
            self.edit_availability(doctor)
    def edit_doctor(self):
        doctor = self.pick_doctor("Kterého lékaře upravit")
        if doctor is None:
            return
        print("Aktuální údaje:")
        print("  Jméno a příjmení: %s" % doctor.name)
        print("  Telefon: %s | E-mail: %s" % (doctor.phone_text, doctor.email_text))
        print("  Kvalifikace: %s" % doctor.quals_text)
        print("  Dostupnost: %s" % doctor.availability_text())
        first_name = self.read_line("Nové jméno (Enter = ponechat):")
        last_name = self.read_line("Nové příjmení (Enter = ponechat):")
        phone = self.ask_contact(
            "Telefon", med_phone,
            "Nový telefon (Enter = ponechat): ", default_value=doctor.phone)
        email = self.ask_contact(
            "E-mail", med_email,
            "Nový e-mail (Enter = ponechat): ", default_value=doctor.email)
        print("Nynější kvalifikace: %s" % doctor.quals_text)
        qualifications = self.ask_quals(
            "Nové kvalifikace – čísla z katalogu (Enter = ponechat, '-' = smazat): ",
            default_value=list(doctor.qualifications))
        self.project.update_doctor(
            doctor.id, first_name=first_name or None, last_name=last_name or None,
            phone=phone, email=email, qualifications=qualifications,
        )
        print("Uloženo: %s | telefon: %s | e-mail: %s | kvalifikace: %s" % (
            doctor.name, doctor.phone_text, doctor.email_text, doctor.quals_text))
        self.save()
        if self.ask("Upravit dostupnost lékaře (jednotlivé dny a směny)? [A/n]:", True):
            self.edit_availability(doctor)
    def delete_doctor(self):
        doctor = self.pick_doctor("Kterého lékaře smazat")
        if doctor is None:
            return
        if not self.ask("Opravdu smazat lékaře %s? [a/N]: " % doctor.name, False):
            print("Nesmazáno.")
            return
        deleted = self.project.delete_doctor(doctor.id)
        print("Lékař smazán. Zároveň bylo smazáno pravidel, která na něj odkazovala: %d." % deleted)
        self.save()
    def menu_availability(self):
        while True:
            print("\n--- DOSTUPNOST ---")
            print("  [U] Upravit dostupnost lékaře (přepínat jednotlivé dny a směny)")
            print("  [V] Přidat volno / dovolenou (konkrétní dny)")
            print("  [S] Smazat volno / dovolenou")
            print("  [P] Přehled dostupnosti všech lékařů")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("u", "e"):
                doctor = self.pick_doctor("Kterému lékaři upravit dostupnost")
                if doctor is not None:
                    self.edit_availability(doctor)
            elif choice in ("v", "+"):
                self.add_day_off()
            elif choice in ("s", "-"):
                self.delete_day_off()
            elif choice in ("p", "w"):
                self.show_availability()
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
    def grid_text(self, day_shift, night_shift):
        day_parts = []
        night_parts = []
        for i in range(7):
            day_parts.append("%d %s=%s" % (i + 1, DAY_ABBREVIATIONS[i], "ANO" if i in day_shift else "NE"))
            night_parts.append("%d %s=%s" % (i + 8, DAY_ABBREVIATIONS[i], "ANO" if i in night_shift else "NE"))
        return "  Denní: " + ", ".join(day_parts) + "\n  Noční: " + ", ".join(night_parts)
    def edit_availability(self, doctor):
        day_shift = set(doctor.availability[DAY])
        night_shift = set(doctor.availability[NIGHT])
        print("\nDOSTUPNOST LÉKAŘE – %s" % doctor.name)
        print("Čísla 1–7 = denní směna (1 = pondělí … 7 = neděle), 8–14 = noční směna (8 = pondělí … 14 = neděle).")
        while True:
            print("")
            print(self.grid_text(day_shift, night_shift))
            print("Zadej čísla pro přepnutí (např. '3' přepne středu denní, '4' čtvrtek denní, '8-14' celou noční).")
            print("  [V] všechny dny na obou směnách ANO | [Z] všechny dny na obou směnách NE | [Q] zrušit | Enter = uložit")
            text = self.read_line("Volba: ")
            if not text:
                if not day_shift and not night_shift:
                    print("Lékař nemůže pracovat ani na jedné směně – musí mít alespoň jeden den "
                       "na denní nebo noční směně. Zkus to znovu.")
                    continue
                self.project.set_availability(doctor.id, day_shift, night_shift)
                print("Dostupnost uložena: %s" % doctor.availability_text())
                self.save()
                return True
            key_value = _normalize_key(text)
            if key_value in ("q", "zpet", "zrusit"):
                print("Zrušeno (dostupnost zůstala beze změny).")
                return False
            if key_value in ("v", "vse", "vsechny"):
                day_shift = set(range(7))
                night_shift = set(range(7))
                continue
            if key_value in ("z", "zadne", "zadny"):
                day_shift = set()
                night_shift = set()
                print("Všechny dny vypnuty. Teď nějaký den zapni (např. '1' = pondělí denní), "
                   "jinak nepůjde dostupnost uložit.")
                continue
            try:
                indexes = med_numbers(text, 14, default_all=False)
            except ValueError as error:
                print(error)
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
    def add_day_off(self):
        doctor = self.pick_doctor("Komu přidat volno / dovolenou")
        if doctor is None:
            return
        print("Zadej období volna (může být i jeden den, od = do).")
        date_from = self.ask_date("Volno od (např. 2026-01-08 nebo 8.1.2026):")
        date_to = self.ask_date("Volno do (např. 2026-01-14):", default_value=date_from)
        choice = _normalize_key(self.read_line("Které směny se volno týká? [v = všechny / d = denní / n = noční] (Enter = všechny):"))
        if choice in ("", "v", "vse", "vsechny"):
            shift = None
        elif choice in ("d", "denni"):
            shift = DAY
        elif choice in ("n", "nocni"):
            shift = NIGHT
        else:
            print("Nerozumím volbě, použiji všechny směny.")
            shift = None
        self.project.add_day_off(doctor.id, date_from, date_to, shift)
        print("Přidáno volno pro %s: %s" % (doctor.name, doctor.availability_text()))
        self.save()
    def delete_day_off(self):
        doctor = self.pick_doctor("Komu smazat volno")
        if doctor is None:
            return
        if not doctor.days_off:
            print("Tento lékař nemá žádné volno.")
            return
        for i, v in enumerate(doctor.days_off, start=1):
            if v["smena"] is None:
                shift = "všechny směny"
            else:
                shift = "denní" if v["smena"] == DAY else "noční"
            print("  %d) %s – %s (%s)" % (i, med_date(v["od"]), med_date(v["do"]), shift))
        number = self.ask_int0("Číslo volna ke smazání (Enter = zpět): ", len(doctor.days_off))
        if number == 0:
            return
        deleted = self.project.delete_day_off(doctor.id, number)
        print("Smazáno volno %s – %s." % (med_date(deleted["od"]), med_date(deleted["do"])))
        self.save()
    def show_availability(self):
        if not self.project.doctors:
            print("Zatím žádní lékaři.")
            return
        print("\nPřehled dostupnosti:")
        for i, d in enumerate(self.project.doctors, start=1):
            print("  %d) %s – %s" % (i, d.name, d.availability_text()))
