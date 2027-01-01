from .configuration import DAY, NIGHT
from .project import med_date, DAY_ABBREVIATIONS, med_numbers
from .menu_base import _normalize_key
class AvailabilityMenu:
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
