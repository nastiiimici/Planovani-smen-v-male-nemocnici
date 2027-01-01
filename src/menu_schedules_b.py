from datetime import timedelta
from .configuration import DAY, med_doctors
from .project import med_date
from .schedule_export import med_table
from .menu_base import _normalize_key
class EditMenu:
    def edit_schedule(self):
        schedule = self.pick_schedule("Který rozpis upravit")
        if schedule is None:
            return
        while True:
            problems = self.project.med_check(schedule)
            print("")
            print(med_table(self.project, schedule))
            if problems:
                print("Upozornění (%d):" % len(problems))
                for problem in problems:
                    print("  - " + problem)
            print("Úprava rozpisu:")
            print("  [P] Přidat lékaře na směnu")
            print("  [O] Odebrat lékaře ze směny")
            print("  [V] Vyměnit lékaře na směně")
            print("  [Z] Zpět (změny jsou uložené)")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                self.edit_shift(schedule, "pridat")
            elif choice in ("o", "-"):
                self.edit_shift(schedule, "odebrat")
            elif choice in ("v", "w"):
                self.edit_shift(schedule, "vymenit")
            elif choice in ("z", ""):
                self.project.med_check(schedule)
                self.save()
                return
            else:
                print("Neznámá volba.")
    def edit_shift(self, schedule, action):
        text = self.read_line("Den (1–%d, Enter = zpět): " % schedule.day_count)
        if not text:
            return
        try:
            day = int(text)
        except ValueError:
            print("Zadej číslo dne.")
            return
        if day < 1 or day > schedule.day_count:
            print("Den musí být 1 až %d." % schedule.day_count)
            return
        shift = self.ask_shift("Směna [d/n] (Enter = zpět): ", allow_empty=True)
        if shift is None:
            return
        index = 2 * (day - 1) + shift
        date_value = schedule.start + timedelta(days=day - 1)
        required = self.project.required_for(date_value, shift)
        team = schedule.teams[index]
        shift_name = "denní" if shift == DAY else "noční"
        print("\nDen %d (%s, %s) – %s směna | požadováno %s" % (
            day, med_date(date_value), ["pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle"][date_value.weekday()],
            shift_name, med_doctors(required)))
        print("Aktuálně na směně: %s" % (", ".join(
            self.project.find_doctor(i).name if self.project.find_doctor(i) else "?" for i in team) or "nikdo"))
        if action == "pridat":
            if len(team) >= required:
                print("Směna je už plná (požadováno %d). Nejdřív někoho odeber nebo použij výměnu." % required)
                return
            doctor = self.pick_doctor("Kterého lékaře přidat")
            if doctor is None:
                return
            if doctor.id in team:
                print("Tento lékař už na směně je.")
                return
            original = [list(team_item) for team_item in schedule.teams]
            team.append(doctor.id)
            self._confirm(schedule, original,
                               "Přidán %s na %s směnu dne %d." % (doctor.name, shift_name, day))
        elif action == "odebrat":
            if not team:
                print("Na směně nikdo není.")
                return
            for i, doctor_id in enumerate(team, start=1):
                d = self.project.find_doctor(doctor_id)
                print("  %d) %s" % (i, d.name if d else "?"))
            number = self.ask_int0("Koho odebrat? (číslo, Enter = zpět): ", len(team))
            if number == 0:
                return
            doctor_id = team[number - 1]
            d = self.project.find_doctor(doctor_id)
            first_name = d.name if d else "?"
            original = [list(team_item) for team_item in schedule.teams]
            team.pop(number - 1)
            self._confirm(schedule, original,
                               "Odebrán %s z %s směny dne %d." % (first_name, shift_name, day))
        else:
            if not team:
                print("Na směně nikdo není – nejdřív někoho přidej.")
                return
            print("Koho vyměnit:")
            for i, doctor_id in enumerate(team, start=1):
                d = self.project.find_doctor(doctor_id)
                print("  %d) %s" % (i, d.name if d else "?"))
            number = self.ask_int0("Číslo lékaře, kterého vyměnit (Enter = zpět): ", len(team))
            if number == 0:
                return
            old_id = team[number - 1]
            print("Vyber nového lékaře (místo %s):" % (
                self.project.find_doctor(old_id).name if self.project.find_doctor(old_id) else "?"))
            new_value = self.pick_doctor("Nový lékař", exclude=[i for i in team if i != old_id])
            if new_value is None:
                return
            if new_value.id in team:
                print("Tento lékař už na směně je.")
                return
            old_value = self.project.find_doctor(old_id)
            old_first_name = old_value.name if old_value else "?"
            original = [list(team_item) for team_item in schedule.teams]
            team[number - 1] = new_value.id
            self._confirm(schedule, original,
                               "Vyměněn %s za %s na %s směně dne %d." % (
                                   old_first_name, new_value.name, shift_name, day))
    def _confirm(self, schedule, original, description):
        problems = self.project.med_check(schedule)
        if problems:
            print("Po úpravě má rozpis upozornění:")
            for problem in problems:
                print("  - " + problem)
            if not self.ask("Ponechat úpravu i s upozorněním? [A/N]: ", False):
                schedule.teams = original
                self.project.med_check(schedule)
                print("Úprava zrušena.")
                return False
            schedule.source = "ručně upraveno"
            print("Uloženo i s upozorněním: " + description)
        else:
            schedule.source = "ručně upraveno"
            print(description)
        self.project.med_check(schedule)
        self.save()
        return True
