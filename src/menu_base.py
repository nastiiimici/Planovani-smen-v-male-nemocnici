import queue
from .configuration import med_strip, DAY, NIGHT
from .project import (
    med_to_date, med_range, QUALIFICATION_CATALOG, med_catalog, med_numbers, med_quals,
    med_phone, med_email, med_date, med_min_hours, med_max_hours, DAY_ABBREVIATIONS,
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
        for schedule in self.project.schedules:
            self.project.med_check(schedule)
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
    def ask_max_hours(self, prompt, current=None, allow_back=False, min_hours=24):
        while True:
            text = self.read_line(prompt)
            if not text:
                return current
            if allow_back and _normalize_key(text) in ("z", "zpet"):
                return "back"
            try:
                hours = None if text.strip() == "-" else med_max_hours(text)
            except ValueError as error:
                print(error)
                continue
            if hours is not None and min_hours > 0 and hours < min_hours:
                print("Maximum (%d h/týden) nesmí být menší než minimum lékaře (%d h/týden)." % (
                    hours, min_hours))
                continue
            return hours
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
            print("     Úvazek: %s" % self.project.doctor_workload_text(d))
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
        max_hours = self.ask_max_hours(
            "Maximální počet hodin týdně (násobek 12; Enter = bez maxima; Z = zrušit): ",
            None, allow_back=True, min_hours=24)
        if max_hours == "back":
            print("Zrušeno.")
            return
        doctor = self.project.add_doctor(
            first_name, last_name, phone, email, qualifications, max_hours=max_hours)
        print("Přidán lékař č. %d: %s" % (len(self.project.doctors), doctor.name))
        print("  Telefon: %s | E-mail: %s" % (doctor.phone_text, doctor.email_text))
        print("  Kvalifikace: %s" % doctor.quals_text)
        print("  Úvazek: %s" % self.project.doctor_workload_text(doctor))
        print("  Nový lékař může pracovat všechny dny – denní i noční směny.")
        self.save()
        if self.ask("Chceš upravit dny, které může pracovat? [a/N]:", False):
            self.edit_availability(doctor)
    def edit_doctor(self):
        doctor = self.pick_doctor("Kterého lékaře upravit")
        if doctor is None:
            return
        while True:
            print("\n--- ÚPRAVA LÉKAŘE: %s ---" % doctor.name)
            print("  Jméno a příjmení: %s" % doctor.name)
            print("  Telefon: %s | E-mail: %s" % (doctor.phone_text, doctor.email_text))
            print("  Kvalifikace: %s" % doctor.quals_text)
            print("  Úvazek: %s" % self.project.doctor_workload_text(doctor))
            print("  Dostupnost: %s" % doctor.availability_text())
            print("  [1] Jméno")
            print("  [2] Příjmení")
            print("  [3] Telefon")
            print("  [4] E-mail")
            print("  [5] Kvalifikace")
            print("  [6] Minimum hodin týdně (nyní: %s)" % (
                "%d h/týden" % doctor.min_hours if doctor.min_hours else "bez minima"))
            print("  [7] Maximum hodin týdně (nyní: %s)" % doctor.max_hours_text)
            print("  [8] Dostupnost – dny a směny")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("z", ""):
                return
            if choice == "1":
                first_name = self.read_line("Nové jméno (Enter = ponechat):")
                if not first_name:
                    continue
                try:
                    self.project.update_doctor(doctor.id, first_name=first_name)
                except ValueError as error:
                    print(error)
                    continue
                print("Uloženo: %s" % doctor.name)
                self.save()
            elif choice == "2":
                last_name = self.read_line("Nové příjmení (Enter = ponechat):")
                if not last_name:
                    continue
                try:
                    self.project.update_doctor(doctor.id, last_name=last_name)
                except ValueError as error:
                    print(error)
                    continue
                print("Uloženo: %s" % doctor.name)
                self.save()
            elif choice == "3":
                phone = self.ask_contact(
                    "Telefon", med_phone,
                    "Nový telefon (Enter = ponechat): ", default_value=doctor.phone)
                try:
                    self.project.update_doctor(doctor.id, phone=phone)
                except ValueError as error:
                    print(error)
                    continue
                print("Uloženo: telefon %s" % doctor.phone_text)
                self.save()
            elif choice == "4":
                email = self.ask_contact(
                    "E-mail", med_email,
                    "Nový e-mail (Enter = ponechat): ", default_value=doctor.email)
                try:
                    self.project.update_doctor(doctor.id, email=email)
                except ValueError as error:
                    print(error)
                    continue
                print("Uloženo: e-mail %s" % doctor.email_text)
                self.save()
            elif choice == "5":
                print("Nynější kvalifikace: %s" % doctor.quals_text)
                qualifications = self.ask_quals(
                    "Nové kvalifikace – čísla z katalogu (Enter = ponechat, '-' = smazat): ",
                    default_value=list(doctor.qualifications))
                try:
                    self.project.update_doctor(doctor.id, qualifications=qualifications)
                except ValueError as error:
                    print(error)
                    continue
                print("Uloženo: kvalifikace %s" % doctor.quals_text)
                self.save()
            elif choice == "6":
                while True:
                    text = self.read_line(
                        "Nové minimum hodin týdně (násobek 12; 0 = bez minima; Enter = ponechat):")
                    if not text:
                        break
                    try:
                        hours = med_min_hours(text)
                        self.project.set_min_hours(doctor.id, hours)
                    except ValueError as error:
                        print(error)
                        continue
                    print("Minimum nastaveno: %s" % ("%d h/týden" % hours if hours else "bez minima"))
                    self.save()
                    break
            elif choice == "7":
                max_hours = self.ask_max_hours(
                    "Nové maximum hodin týdně (násobek 12; Enter = ponechat, '-' = bez maxima): ",
                    current=doctor.max_hours, min_hours=doctor.min_hours)
                self.project.set_max_hours(doctor.id, max_hours)
                print("Maximum nastaveno: %s" % doctor.max_hours_text)
                self.save()
            elif choice == "8":
                self.edit_availability(doctor)
            else:
                print("Neznámá volba.")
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
            print("  [U] Upravit dny, které může lékař pracovat")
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
    def edit_availability(self, doctor):
        print("\nDOSTUPNOST LÉKAŘE – %s" % doctor.name)
        print("  Denní směna (1–7):  " + ", ".join(
            "%d = %s" % (i + 1, DAY_ABBREVIATIONS[i]) for i in range(7)))
        print("  Noční směna (8–14): " + ", ".join(
            "%d = %s" % (i + 8, DAY_ABBREVIATIONS[i]) for i in range(7)))
        print("Nyní může pracovat: %s" % doctor.availability_text())
        while True:
            text = self.read_line(
                "Zadej čísla dnů a směn, které lékař MŮŽE pracovat (např. 1,2,3,8,9; Enter = ponechat; Z = zrušit):")
            if not text:
                print("Dostupnost ponechána: %s" % doctor.availability_text())
                return False
            if _normalize_key(text) in ("z", "zpet", "zrusit", "q"):
                print("Zrušeno (dostupnost zůstala beze změny).")
                return False
            try:
                indexes = med_numbers(text, 14, default_all=False)
            except ValueError as error:
                print(error)
                continue
            day_shift = {index for index in indexes if index < 7}
            night_shift = {index - 7 for index in indexes if index >= 7}
            try:
                self.project.set_availability(doctor.id, day_shift, night_shift)
            except ValueError as error:
                print(error)
                continue
            print("Dostupnost uložena: %s" % doctor.availability_text())
            self.save()
            return True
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
