import os
import queue
import time
from datetime import date, timedelta
from .configuration import DAY, SHIFT_HOURS, med_doctors
from .validation import med_diagnose
from .solver import med_reason
from .controller import PEN_GUINE_MODE
from .project import med_date, med_period, med_days
from .schedule_export import med_table, med_export, med_open
from .menu_base import _normalize_key
class ScheduleMenu:
    def menu_schedules(self):
        while True:
            print("\n--- ROZPISY (celkem %d) ---" % len(self.project.schedules))
            print("  [N] Nový rozpis (vygenerovat)")
            print("  [V] Zobrazit rozpis")
            print("  [U] Upravit rozpis ručně")
            print("  [E] Exportovat (HTML / PDF, případně kalendáře .ics)")
            print("  [S] Smazat rozpis")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("n", "+"):
                self.new_schedule()
            elif choice in ("v", "w"):
                self.show_schedule()
            elif choice == "u":
                self.edit_schedule()
            elif choice in ("e", "export"):
                self.export()
            elif choice in ("s", "-"):
                self.delete_schedule()
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
    def pick_period(self):
        today = date.today()
        next_monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
        if today.month == 12:
            next_month_first = date(today.year + 1, 1, 1)
        else:
            next_month_first = date(today.year, today.month + 1, 1)
        if next_month_first.month == 12:
            next_next_month = date(next_month_first.year + 1, 1, 1)
        else:
            next_next_month = date(next_month_first.year, next_month_first.month + 1, 1)
        days_in_month = (next_next_month - next_month_first).days
        print("\nNa jaké období chceš rozpis vytvořit?")
        print("  [1] Příští týden (pondělí–neděle, 7 dní: %s)" % med_period(next_monday, 7))
        print("  [2] Další 2 týdny (14 dní od %s)" % med_date(next_monday))
        print("  [3] Příští měsíc (%s, %d dní)" % (med_period(next_month_first, days_in_month), days_in_month))
        print("  [4] Vlastní období (zadat začátek a počet dní)")
        print("  [Z] Zpět")
        choice = _normalize_key(self.read_line("Volba [1-4] (Enter = 1): ")) or "1"
        if choice in ("z",):
            return None
        if choice == "1":
            return next_monday, 7
        if choice == "2":
            return next_monday, 14
        if choice == "3":
            return next_month_first, days_in_month
        if choice == "4":
            start = self.ask_date(
                "Začátek období (např. 2026-01-05; Enter = příští pondělí %s): " % med_date(next_monday),
                default_value=next_monday)
            count = self.ask_int("Počet dní (1–366) [7]: ", default_value=7, minimum=1, maximum=366)
            return start, count
        print("Neplatná volba.")
        return None
    def new_schedule(self):
        if not self.project.doctors:
            print("Nejdřív přidej lékaře (L → P) a nastav jim dostupnost (D).")
            return
        period = self.pick_period()
        if period is None:
            return
        start, day_count = period
        print("\nKteří lékaři mají být v rozpisu? (Enter = všichni)")
        selected = self.pick_doctors(
            self.project.doctors, "Čísla lékařů (např. 1,3-5; Enter = všichni; Z = zpět): ", default_all=True)
        if not selected:
            return
        selected_ids = [d.id for d in selected]
        full_weeks = day_count // 7
        print("\nPřipravuji rozpis:")
        print("  Období: %s (%s)" % (med_period(start, day_count), med_days(day_count)))
        print("  Lékaři (%d): %s" % (len(selected), ", ".join(d.name for d in selected)))
        print("  Obsazení: denní všední %d / víkend %d | noční všední %d / víkend %d" % (
            self.project.staffing["DENNI"]["vsedni"], self.project.staffing["DENNI"]["vikend"],
            self.project.staffing["NOCNI"]["vsedni"], self.project.staffing["NOCNI"]["vikend"]))
        print("  Pravidla: max. %d služba na den, po noční %s, procesy: %d" % (
            self.project.max_per_day, "zákaz denní" if self.project.after_night else "bez omezení",
            self.project.processes))
        if full_weeks > 0:
            maxima = ["%s: %s" % (d.name, d.max_hours_text) for d in selected if d.max_hours is not None]
            print("  Úvazek (plné týdny: %d): min. %s | max. %s" % (
                full_weeks,
                "%d h/týden" % self.project.min_hours if self.project.min_hours else "bez minima",
                ", ".join(maxima) if maxima else "bez omezení"))
        else:
            print("  Úvazek: období nemá plný 7denní týden, týdenní min/max se nepoužije.")
        if not self.ask("Spustit generování? [A/n]: ", True):
            print("Zrušeno.")
            return
        mode_name, mode_value = PEN_GUINE_MODE.split()
        mode = (mode_name, int(mode_value))
        try:
            attempts = self.project.build_attempts(
                start, day_count, selected_ids, processes=self.project.processes)
        except ValueError as error:
            print(error)
            return
        if not attempts:
            week_shifts = self.project.week_shift_total(start)
            caps = [d.max_hours // SHIFT_HOURS for d in selected if d.max_hours is not None]
            print("\nRozpis nejde sestavit: v plném týdnu je potřeba %d směn (%d h), "
                  "ale součet maxim všech lékařů je jen %d směn (%d h)." % (
                      week_shifts, week_shifts * SHIFT_HOURS, sum(caps), sum(caps) * SHIFT_HOURS))
            print("Zvyš maxima lékařů (L → U) nebo sniž obsazení směn (P → O).")
            return
        chosen = None
        chosen_warning = None
        chosen_found = 0
        last_config = None
        timed_out = False
        for index, (config, warning) in enumerate(attempts):
            config.source = "Projekt: %s | %s" % (self.project.name, med_period(start, day_count))
            config.settings = {"rezim": mode, "procesy": self.project.processes}
            last_config = config
            if index > 0:
                print("\nZkouším další způsob rozdělení (%d/%d)…" % (index + 1, len(attempts)))
            self.controller.prepare_run(config)
            print("\nSpouštím generování… (může to chvíli trvat)")
            answer = self.controller.start_run()
            if answer and index == 0:
                print(answer)
            outcome = "done"
            if self.controller.state in ("BEZI", "PAUZA"):
                print("Během generování můžeš psát: s = stav, p = pauza, o = pokračuj, r = restart, "
                   "x = přerušit a vrátit se do menu, k = konec aplikace.")
                time_limit = 3.0 if index == 0 and len(attempts) > 1 else 8.0
                outcome = self.wait_run(time_limit)
            if outcome == "timeout":
                timed_out = True
                continue
            if self.controller.run is None:
                return
            stored = list(self.controller.run.stored)
            if stored:
                chosen = stored[0]
                chosen_warning = warning
                chosen_found = self.controller.run.nocturnalCounter
                break
        if chosen is None:
            print("\nŽádný úplný rozpis se nepodařilo najít ani se spravedlivým rozdělením.")
            if timed_out:
                print("  - Některé pokusy byly ukončeny po časovém limitu.")
            reason = med_reason(last_config)
            if reason:
                print("Důvod: %s" % reason)
            else:
                if full_weeks > 0 and self.project.min_hours > 0:
                    print("  - Zkontroluj úvazek (P → Ú, maxima lékařů v L → U).")
                print("Kde chybí lékaři nebo co brání rozpisu:")
                for line in med_diagnose(last_config):
                    print("  - " + line)
            print("Můžeš upravit dostupnost (D), pravidla (P) nebo přidat další lékaře (L).")
            return
        try:
            schedule = self.project.add_result(
                start, day_count, selected_ids, chosen[0], score=chosen[1],
                source="vygenerováno", notes=[chosen_warning] if chosen_warning else None)
        except ValueError as error:
            print(error)
            return
        self.save()
        print("\nNalezeno celkem %d řešení, uloženo 1." % chosen_found)
        print("Uložen jako rozpis č. %d." % schedule.id)
        if chosen_warning:
            print("DŮLEŽITÉ UPOZORNĚNÍ: %s" % chosen_warning)
        print("")
        print(med_table(self.project, schedule))
        if not schedule.is_valid:
            print("Upozornění:")
            for problem in schedule.problems:
                print("  - " + problem)
    def wait_run(self, time_limit=None):
        print("> ", end="", flush=True)
        active_time = 0.0
        last_time = time.time()
        while self.controller.state in ("BEZI", "PAUZA"):
            now = time.time()
            if self.controller.state == "BEZI":
                active_time += now - last_time
            last_time = now
            if (time_limit is not None and self.controller.state == "BEZI"
                    and active_time >= time_limit):
                self.controller.check_run()
                if (self.controller.state in ("BEZI", "PAUZA")
                        and self.controller.run is not None and not self.controller.run.stored):
                    self.controller.stop_active(note="casovy limit pokusu", reason="TIMEOUT")
                    print("\nČasový limit pro tento způsob rozdělení vypršel – zkouším další možnost…")
                    return "timeout"
            try:
                line = self.input_queue.get(timeout=0.1)
            except queue.Empty:
                self.controller.check_run()
                continue
            self.controller.check_run()
            if line is None:
                self.controller.shutdown()
                raise SystemExit("Konec vstupu")
            command = _normalize_key(line)
            if command in ("s", "stav"):
                print(self.controller.dem_status())
            elif command in ("p", "pauza"):
                print(self.controller.pause_event())
            elif command in ("o", "pokracuj", "resume"):
                print(self.controller.resume())
            elif command in ("r", "restart"):
                print(self.controller.restart())
            elif command in ("x", "prerusit", "zrusit", "stop"):
                self.controller.stop_active(note="uzivatel prerusil", reason="PRERUSENO")
                print("Generování přerušeno. Můžeš upravit lékaře, dostupnost nebo pravidla a zkusit to znovu.")
                return "stopped"
            elif command in ("k", "konec", "exit", "quit"):
                self.controller.shutdown()
                raise SystemExit("Konec")
            elif not command:
                pass
            else:
                print("Běží generování. Příkazy: s = stav, p = pauza, o = pokračuj, r = restart, "
                   "x = přerušit, k = konec aplikace.")
            if self.controller.state in ("BEZI", "PAUZA"):
                print("> ", end="", flush=True)
        print("")
        return "done"
    def pick_schedule(self, prompt="Vyber rozpis"):
        if not self.project.schedules:
            print("Zatím žádné rozpisy. Vytvoř nový přes R → N.")
            return None
        for i, r in enumerate(self.project.schedules, start=1):
            state = "v pořádku" if r.is_valid else "s upozorněními (%d)" % len(r.problems)
            print("  %d) %s – %s | %s | stav: %s" % (
                i, r.name, r.period_text, med_days(r.day_count), state))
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
            print("Zadej číslo 1 až %d." % len(self.project.schedules))
    def show_schedule(self):
        schedule = self.pick_schedule("Který rozpis zobrazit")
        if schedule is None:
            return
        problems = self.project.med_check(schedule)
        self.save()
        print("")
        print(med_table(self.project, schedule))
        if problems:
            print("Upozornění (%d):" % len(problems))
            for problem in problems:
                print("  - " + problem)
        else:
            print("Stav: v pořádku – všechna pravidla jsou splněna.")
        if schedule.score:
            print("Skóre preferencí: %d" % schedule.score)
    def delete_schedule(self):
        schedule = self.pick_schedule("Který rozpis smazat")
        if schedule is None:
            return
        if not self.ask("Opravdu smazat rozpis č. %d (%s)? [a/N]: " % (schedule.id, schedule.period_text), False):
            print("Nesmazáno.")
            return
        self.project.delete_schedule(schedule.id)
        print("Rozpis smazán.")
        self.save()
    def export(self):
        schedule = self.pick_schedule("Který rozpis exportovat")
        if schedule is None:
            return
        print("\nCo chceš exportovat?")
        print("  [H] jen HTML přehled (tisk / PDF)")
        print("  [K] HTML přehled + kalendáře .ics")
        print("  [Z] Zpět")
        choice = _normalize_key(self.read_line("Volba [H/K] (Enter = H): ")) or "h"
        if choice in ("z", "zpet"):
            print("Zrušeno.")
            return
        if choice not in ("h", "html", "k", "kalendare", "ics"):
            print("Neznámá volba.")
            return
        with_calendars = choice != "h"
        self.project.med_check(schedule)
        if schedule.problems:
            print("Pozor: rozpis má upozornění (%d) – v exportu budou vyznačena." % len(schedule.problems))
        try:
            result_value = med_export(
                self.project, schedule, self.outputs_dir, with_calendars=with_calendars)
        except OSError as error:
            print(error)
            return
        self.save()
        print("\nExport rozpisu č. %d uložen do složky: %s" % (schedule.id, result_value["directory"]))
        print("  HTML přehled: %s" % result_value["html"])
        if result_value["calendars"]:
            print("  Kalendáře .ics: %d souborů ve složce %s" % (
                len(result_value["calendars"]), os.path.join(result_value["directory"], "calendar")))
        print("PDF: v otevřeném HTML přehledu klikni na tlačítko „Vytisknout / uložit jako PDF“, "
           "pak zvol „Uložit jako PDF“.")
        print("Otevírám HTML přehled v prohlížeči…")
        if not med_open(result_value["html"]):
            print("HTML přehled se nepodařilo automaticky otevřít; otevři ho ručně: %s" % result_value["html"])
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
