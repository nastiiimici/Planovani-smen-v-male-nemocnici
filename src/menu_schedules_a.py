import os
import queue
from datetime import date, timedelta
from .configuration import med_mode
from .validation import med_diagnose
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
            print("  [E] Exportovat (HTML / PDF, CSV, kalendáře .ics)")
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
        print("\nPřipravuji rozpis:")
        print("  Období: %s (%s)" % (med_period(start, day_count), med_days(day_count)))
        print("  Lékaři (%d): %s" % (len(selected), ", ".join(d.name for d in selected)))
        print("  Obsazení: denní všední %d / víkend %d | noční všední %d / víkend %d" % (
            self.project.staffing["DENNI"]["vsedni"], self.project.staffing["DENNI"]["vikend"],
            self.project.staffing["NOCNI"]["vsedni"], self.project.staffing["NOCNI"]["vikend"]))
        print("  Pravidla: max. %d služba na den, po noční %s, procesy: %d" % (
            self.project.max_per_day, "zákaz denní" if self.project.after_night else "bez omezení",
            self.project.processes))
        if not self.ask("Spustit generování? [A/n]: ", True):
            print("Zrušeno.")
            return
        mode = med_mode(["rezim"] + PEN_GUINE_MODE.split())
        try:
            config = self.project.build_config(start, day_count, selected_ids, processes=self.project.processes)
        except ValueError as error:
            print(error)
            return
        config.source = "Projekt: %s | %s" % (self.project.name, med_period(start, day_count))
        config.settings = {"rezim": mode, "procesy": self.project.processes}
        self.controller.prepare_run(config)
        print("\nSpouštím generování… (může to chvíli trvat)")
        answer = self.controller.start_run()
        if answer:
            print(answer)
        if self.controller.state in ("BEZI", "PAUZA"):
            print("Během generování můžeš psát: s = stav, p = pauza, o = pokračuj, r = restart, "
               "x = přerušit a vrátit se do menu, k = konec aplikace.")
            self.wait_run()
        if self.controller.run is None:
            return
        run = self.controller.run
        stored = list(run.stored)
        found_count = run.found_total
        if not stored:
            print("\nŽádný úplný rozpis se nepodařilo najít (nalezeno %d řešení)." % found_count)
            print("Kde chybí lékaři nebo co brání rozpisu:")
            for line in med_diagnose(config):
                print("  - " + line)
            print("Můžeš upravit dostupnost (D), pravidla (P) nebo přidat další lékaře (L).")
            return
        print("\nNalezeno celkem %d řešení, uloženo %d." % (found_count, len(stored)))
        first = stored[0]
        try:
            schedule = self.project.add_result(
                start, day_count, selected_ids, first[0], score=first[1], source="vygenerováno")
        except ValueError as error:
            print(error)
            return
        self.save()
        print("Uložen jako rozpis č. %d." % schedule.id)
        print("")
        print(med_table(self.project, schedule))
        if not schedule.is_valid:
            print("Upozornění:")
            for problem in schedule.problems:
                print("  - " + problem)
    def wait_run(self):
        print("> ", end="", flush=True)
        while self.controller.state in ("BEZI", "PAUZA"):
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
                print(self.controller.state_text_value())
            elif command in ("p", "pauza"):
                print(self.controller.pause_event())
            elif command in ("o", "pokracuj", "resume"):
                print(self.controller.resume())
            elif command in ("r", "restart"):
                print(self.controller.restart())
            elif command in ("x", "prerusit", "zrusit", "stop"):
                self.controller.stop_active(note="uzivatel prerusil", reason="PRERUSENO")
                print("Generování přerušeno. Můžeš upravit lékaře, dostupnost nebo pravidla a zkusit to znovu.")
                return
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
        self.project.med_check(schedule)
        if schedule.problems:
            print("Pozor: rozpis má upozornění (%d) – v exportu budou vyznačena." % len(schedule.problems))
        try:
            result_value = med_export(self.project, schedule, self.outputs_dir)
        except OSError as error:
            print(error)
            return
        self.save()
        print("\nExport rozpisu č. %d uložen do složky: %s" % (schedule.id, result_value["directory"]))
        print("  HTML přehled: %s" % result_value["html"])
        print("  CSV tabulka:  %s" % result_value["csv"])
        print("  Kalendáře .ics: %d souborů ve složce %s" % (
            len(result_value["calendars"]), os.path.join(result_value["directory"], "calendar")))
        print("PDF: v otevřeném HTML přehledu klikni na tlačítko „Vytisknout / uložit jako PDF“, "
           "pak zvol „Uložit jako PDF“.")
        print("Otevírám HTML přehled v prohlížeči…")
        if not med_open(result_value["html"]):
            print("HTML přehled se nepodařilo automaticky otevřít; otevři ho ručně: %s" % result_value["html"])
