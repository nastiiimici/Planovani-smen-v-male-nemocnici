import builtins
import json
import os
import queue
import unittest
from datetime import date, timedelta
from test.helpers import create_temp_dir, remove_temp_dir
from src import menu_schedules
from src.app import App, _normalize_key
from src.schedule_export import med_hours
class TestApplicationHelpers(unittest.TestCase):
    def setUp(self):
        self.output_lines = []
        self._old_print = builtins.print
        def collect(*args, **kwargs):
            self.output_lines.append(" ".join(str(a) for a in args))
        builtins.print = collect
        self.tmp_path = create_temp_dir()
        self.addCleanup(remove_temp_dir, self.tmp_path)
        self.input_queue = queue.Queue()
        self.application = App(
            os.path.join(self.tmp_path, "data"),
            os.path.join(self.tmp_path, "logs"),
            os.path.join(self.tmp_path, "outputs"),
            self.input_queue,
        )
    def tearDown(self):
        self.application.controller.shutdown()
        builtins.print = self._old_print
    def test_empty_start_without_prefilled_data(self):
        self.assertEqual(self.application.project.doctors, [])
        self.assertEqual(self.application.project.schedules, [])
        self.assertFalse(os.path.exists(self.application.project_path))
        self.assertEqual(os.listdir(self.application.data_dir), [])
    def test_normalize_key(self):
        self.assertEqual(_normalize_key(" PŘEHLED "), "prehled")
        self.assertEqual(_normalize_key("Konec"), "konec")
        self.assertEqual(_normalize_key(""), "")
    def test_parse_selection(self):
        p = self.application.parse_choice
        self.assertEqual(p("", 4), [0, 1, 2, 3])
        self.assertEqual(p("1", 4), [0])
        self.assertEqual(p("1,3", 4), [0, 2])
        self.assertEqual(p("1-3", 4), [0, 1, 2])
        self.assertEqual(p("1, 3-4", 4), [0, 2, 3])
        self.assertEqual(p("vse", 4), [0, 1, 2, 3])
        self.assertEqual(p("2,2,2", 4), [1])
        with self.assertRaises(ValueError):
            p("", 4, default_all=False)
        for bad_items in ("0", "5", "1-5", "3-1", "a", "1,x"):
            with self.assertRaises(ValueError):
                p(bad_items, 4)
    def test_read_line_and_yes_no(self):
        self.input_queue.put("")
        self.input_queue.put("")
        self.input_queue.put("n")
        self.input_queue.put("mozna")
        self.input_queue.put("a")
        self.assertEqual(self.application.read_line(), "")
        self.assertTrue(self.application.ask("Otázka?", True))
        self.assertFalse(self.application.ask("Otázka?", True))
        self.assertTrue(self.application.ask("Otázka?", False))
        self.input_queue.put(None)
        with self.assertRaises(SystemExit):
            self.application.read_line()
    def test_save_and_load_project(self):
        self.application.project.add_doctor("Adam", "Novák", "777 123 456", "adam@email.cz", "1")
        self.assertTrue(self.application.save())
        self.assertTrue(os.path.isfile(self.application.project_path))
        other_item = App(
            os.path.join(self.tmp_path, "data"),
            os.path.join(self.tmp_path, "logs"),
            os.path.join(self.tmp_path, "outputs"),
            queue.Queue(),
        )
        try:
            self.assertTrue(other_item.project_loaded)
            self.assertEqual(len(other_item.project.doctors), 1)
            self.assertEqual(other_item.project.doctors[0].name, "Adam Novák")
            self.assertEqual(other_item.project.doctors[0].phone, "777 123 456")
            self.assertEqual(other_item.project.doctors[0].email, "adam@email.cz")
            self.assertEqual(other_item.project.doctors[0].qualifications, ["chirurgie"])
        finally:
            other_item.controller.shutdown()
    def test_choose_period(self):
        today = date.today()
        next_monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
        self.input_queue.put("1")
        self.assertEqual(self.application.pick_period(), (next_monday, 7))
        self.input_queue.put("2")
        self.assertEqual(self.application.pick_period(), (next_monday, 14))
        self.input_queue.put("3")
        start, day_count = self.application.pick_period()
        self.assertEqual(start.day, 1)
        self.assertGreaterEqual(day_count, 28)
        self.assertLessEqual(day_count, 31)
        self.input_queue.put("4")
        self.input_queue.put("2026-01-05")
        self.input_queue.put("3")
        self.assertEqual(self.application.pick_period(), (date(2026, 1, 5), 3))
        self.input_queue.put("z")
        self.assertIsNone(self.application.pick_period())
    def test_schedule_edit_changes_teams(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        b = p.add_doctor("Barbora", "Svobodová", "777 333 444", "barbora@test.cz")
        c = p.add_doctor("Cyril", "Dvořák", "777 555 666", "cyril@test.cz")
        schedule = p.add_schedule(date(2026, 1, 5), 1, [a.id, b.id, c.id], [[a.id], [b.id]])
        self.assertTrue(schedule.is_valid)
        self.input_queue.put("1")
        self.input_queue.put("d")
        self.application.edit_shift(schedule, "pridat")
        self.assertEqual(schedule.teams[0], [a.id])
        self.input_queue.put("1")
        self.input_queue.put("d")
        self.input_queue.put("1")
        self.input_queue.put("a")
        self.application.edit_shift(schedule, "odebrat")
        self.assertEqual(schedule.teams[0], [])
        self.assertFalse(schedule.is_valid)
        self.assertTrue(any("chybí 1 lékař" in x for x in schedule.problems))
        schedule.teams[0] = [a.id]
        p.med_check(schedule)
        self.input_queue.put("1")
        self.input_queue.put("d")
        self.input_queue.put("1")
        self.input_queue.put("2")
        self.input_queue.put("n")
        self.application.edit_shift(schedule, "vymenit")
        self.assertEqual(schedule.teams[0], [a.id])
        self.assertTrue(schedule.is_valid)
    def test_availability_editor_selects_allowed_days(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        self.input_queue.put("1,2,4,5,6,7")
        self.assertTrue(self.application.edit_availability(a))
        self.assertEqual(a.availability[0], {0, 1, 3, 4, 5, 6})
        self.assertEqual(a.availability[1], set())
        self.input_queue.put("8-14")
        self.assertTrue(self.application.edit_availability(a))
        self.assertEqual(a.availability[0], set())
        self.assertEqual(a.availability[1], set(range(7)))
        self.input_queue.put("z")
        self.assertFalse(self.application.edit_availability(a))
        self.assertEqual(a.availability[0], set())
        self.assertEqual(a.availability[1], set(range(7)))
        self.input_queue.put("")
        self.assertFalse(self.application.edit_availability(a))
        self.assertEqual(a.availability[0], set())
        self.assertEqual(a.availability[1], set(range(7)))
    def test_availability_editor_invalid_input_repeats(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        self.input_queue.put("abc")
        self.input_queue.put("15")
        self.input_queue.put("1")
        self.assertTrue(self.application.edit_availability(a))
        self.assertEqual(a.availability[0], {0})
        self.assertEqual(a.availability[1], set())
        text = "\n".join(self.output_lines)
        self.assertIn("Neplatné číslo", text)
        self.assertIn("není v nabídce", text)
    def test_add_doctor_availability_flow(self):
        for value in ("Adam", "Novák", "777 111 222", "adam@test.cz", "", "", "a", "1,2,8"):
            self.input_queue.put(value)
        self.application.add_doctor()
        doctor = self.application.project.doctors[0]
        self.assertEqual(doctor.availability[0], {0, 1})
        self.assertEqual(doctor.availability[1], {0})
        text = "\n".join(self.output_lines)
        self.assertIn("Nový lékař může pracovat všechny dny", text)
        self.assertIn("Chceš upravit dny, které může pracovat? [a/N]:", text)
        for value in ("Barbora", "Nováková", "777 333 444", "barbora@test.cz", "", "", ""):
            self.input_queue.put(value)
        self.application.add_doctor()
        doctor2 = self.application.project.doctors[1]
        self.assertEqual(doctor2.availability[0], set(range(7)))
        self.assertEqual(doctor2.availability[1], set(range(7)))
    def test_edit_doctor_field_menu_edits_only_chosen_field(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz", "1", max_hours=48)
        for value in ("1", "3", "abc", "888 999 000", "Z"):
            self.input_queue.put(value)
        self.application.edit_doctor()
        self.assertEqual(a.first_name, "Adam")
        self.assertEqual(a.last_name, "Novák")
        self.assertEqual(a.phone, "888 999 000")
        self.assertEqual(a.email, "adam@test.cz")
        self.assertEqual(a.qualifications, ["chirurgie"])
        self.assertEqual(a.min_hours, 24)
        self.assertEqual(a.max_hours, 48)
        text = "\n".join(self.output_lines)
        self.assertIn("--- ÚPRAVA LÉKAŘE: Adam Novák ---", text)
        for item in ("[1] Jméno", "[2] Příjmení", "[3] Telefon", "[4] E-mail",
                     "[5] Kvalifikace", "[6] Minimum hodin týdně", "[7] Maximum hodin týdně",
                     "[8] Dostupnost"):
            self.assertIn(item, text)
    def test_edit_doctor_field_menu_availability(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz", "1")
        for value in ("1", "8", "1,2,4,5,6,7,9-14", "Z"):
            self.input_queue.put(value)
        self.application.edit_doctor()
        self.assertEqual(a.phone, "777 111 222")
        self.assertEqual(a.email, "adam@test.cz")
        self.assertEqual(a.qualifications, ["chirurgie"])
        self.assertEqual(a.availability[0], {0, 1, 3, 4, 5, 6})
        self.assertEqual(a.availability[1], {1, 2, 3, 4, 5, 6})
    def test_edit_doctor_field_menu_contacts_and_quals(self):
        p = self.application.project
        b = p.add_doctor("Barbora", "Svobodová", "777 333 444", "barbora@test.cz", [])
        for value in ("1", "3", "abc", "888 999 000",
                      "4", "nesmysl", "barbora@nova.cz",
                      "5", "nesmysl", "2", "Z"):
            self.input_queue.put(value)
        self.application.edit_doctor()
        self.assertEqual(b.phone, "888 999 000")
        self.assertEqual(b.email, "barbora@nova.cz")
        self.assertEqual(b.qualifications, ["intenzivní medicína"])
    def test_add_doctor_with_max_hours(self):
        for value in ("Adam", "Novák", "777 111 222", "adam@test.cz", "", "12", "48", "n"):
            self.input_queue.put(value)
        self.application.add_doctor()
        doctor = self.application.project.doctors[0]
        self.assertEqual(doctor.min_hours, 24)
        self.assertEqual(doctor.max_hours, 48)
        text = "\n".join(self.output_lines)
        self.assertIn("Maximum (12 h/týden) nesmí být menší než minimum lékaře (24 h/týden).", text)
        self.assertIn("Úvazek: min. 24 h/týden | max. 48 h/týden", text)
    def test_edit_doctor_clears_max_hours(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz", "1", max_hours=48)
        for value in ("1", "7", "-", "Z"):
            self.input_queue.put(value)
        self.application.edit_doctor()
        self.assertIsNone(a.max_hours)
        text = "\n".join(self.output_lines)
        self.assertIn("Maximum nastaveno: bez maxima", text)
        self.assertIn("Úvazek: min. 24 h/týden | max. bez maxima", text)
    def test_edit_doctor_minimum_checks_doctor_max(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz", max_hours=36)
        for value in ("1", "6", "48", "abc", "36", "Z"):
            self.input_queue.put(value)
        self.application.edit_doctor()
        self.assertEqual(a.min_hours, 36)
        self.assertEqual(a.max_hours, 36)
        text = "\n".join(self.output_lines)
        self.assertIn("Maximum lékaře (36 h/týden) je menší než jeho minimum (48 h/týden).", text)
        self.assertIn("Minimum hodin týdně musí být násobek 12", text)
        self.assertIn("Minimum nastaveno: 36 h/týden", text)
    def test_edit_doctor_maximum_checks_doctor_minimum(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz", min_hours=36)
        for value in ("1", "7", "12", "48", "Z"):
            self.input_queue.put(value)
        self.application.edit_doctor()
        self.assertEqual(a.min_hours, 36)
        self.assertEqual(a.max_hours, 48)
        text = "\n".join(self.output_lines)
        self.assertIn("Maximum (12 h/týden) nesmí být menší než minimum lékaře (36 h/týden).", text)
        self.assertIn("Maximum nastaveno: 48 h/týden", text)
    def test_edit_doctor_minimum_zero_means_no_minimum(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz", max_hours=36)
        for value in ("1", "6", "0", "Z"):
            self.input_queue.put(value)
        self.application.edit_doctor()
        self.assertEqual(a.min_hours, 0)
        self.assertEqual(a.max_hours, 36)
        self.assertIn("Minimum nastaveno: bez minima", "\n".join(self.output_lines))
    def test_save_revalidates_schedules_after_max_change(self):
        p = self.application.project
        p.after_night = False
        p.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        b = p.add_doctor("Barbora", "Nováková", "777 333 444", "barbora@test.cz")
        teams = []
        for day in range(7):
            teams.append([a.id if day < 5 else b.id])
            teams.append([])
        schedule = p.add_schedule(date(2026, 1, 5), 7, [a.id, b.id], teams)
        self.assertEqual(schedule.problems, [])
        p.set_max_hours(a.id, 48)
        self.assertTrue(self.application.save())
        self.assertTrue(any("maximum je 48 h/týden" in problem for problem in schedule.problems))
        with open(self.application.project_path, encoding="utf-8") as file_name:
            data = json.load(file_name)
        self.assertTrue(any("maximum je 48 h/týden" in problem for problem in data["rozpisy"][0]["problemy"]))
        p.set_max_hours(a.id, 60)
        self.assertTrue(self.application.save())
        self.assertEqual(schedule.problems, [])
    def test_show_rules_and_help_contain_workload(self):
        p = self.application.project
        p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz", max_hours=48)
        self.application.show_rules()
        self.application.help()
        text = "\n".join(self.output_lines)
        self.assertIn("Úvazky lékařů (minimum | maximum hodin týdně):", text)
        self.assertIn("Adam Novák: min. 24 h/týden | max. 48 h/týden", text)
        self.assertIn("L → U", text)
        self.assertNotIn("P → " + "Ú", text)
        self.assertNotIn("Minimum hodin týdně na lékaře", text)
    def test_show_rules_menu_has_no_global_minimum(self):
        self.application.project.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        self.input_queue.put("z")
        self.application.menu_rules()
        text = "\n".join(self.output_lines)
        self.assertNotIn("[Ú]", text)
    def test_new_schedule_weekly_workload_fair_distribution(self):
        p = self.application.project
        p.after_night = False
        p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        p.add_doctor("Barbora", "Svobodová", "777 333 444", "barbora@test.cz")
        p.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        for value in ("4", "2026-01-05", "7", "", ""):
            self.input_queue.put(value)
        self.application.new_schedule()
        self.assertEqual(len(p.schedules), 1)
        schedule = p.schedules[0]
        self.assertTrue(schedule.is_valid)
        self.assertEqual(schedule.problems, [])
        self.assertEqual(schedule.notes, [])
        hours = sorted(row[1][0] for row in med_hours(p, schedule))
        self.assertEqual(hours, [36, 48])
        text = "\n".join(self.output_lines)
        self.assertIn("1. týden", text)
        self.assertIn("Počet hodin:", text)
    def test_new_schedule_warns_when_minimum_impossible(self):
        p = self.application.project
        p.after_night = False
        for name in ("Adam", "Barbora", "Cyril", "David"):
            p.add_doctor(name, "Novák", "777 111 222", name.lower() + "@test.cz")
        p.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        for value in ("4", "2026-01-05", "7", "", ""):
            self.input_queue.put(value)
        self.application.new_schedule()
        self.assertEqual(len(p.schedules), 1)
        schedule = p.schedules[0]
        self.assertFalse(schedule.is_valid)
        self.assertEqual(len(schedule.notes), 1)
        self.assertIn("Spravedlivé rozdělení podle úvazků", schedule.notes[0])
        self.assertTrue(any("minimum je 24 h/týden" in problem for problem in schedule.problems))
        text = "\n".join(self.output_lines)
        self.assertIn("DŮLEŽITÉ UPOZORNĚNÍ:", text)
        self.assertIn("[POD MINIMEM]", text)
    def test_prompt_qualifications_numbers_only(self):
        self.input_queue.put("chirurgie")
        self.input_queue.put("1,3")
        self.assertEqual(self.application.ask_quals("Kvalifikace: "),
                         ["chirurgie", "anesteziologie"])
        self.input_queue.put("z")
        self.assertIsNone(self.application.ask_quals("Kvalifikace: ", disable_back=True))
        self.input_queue.put("2")
        self.assertEqual(self.application.pick_qual(), "intenzivní medicína")
class TestApplicationFlow(unittest.TestCase):
    def test_application_from_setup_to_export(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        data_dir = os.path.join(tmp, "data")
        logs_dir = os.path.join(tmp, "logs")
        outputs_dir = os.path.join(tmp, "outputs")
        input_queue = queue.Queue()
        output_lines = []
        old_print = builtins.print
        def collect(*args, **kwargs):
            output_lines.append(" ".join(str(a) for a in args))
        builtins.print = collect
        opened_in_browser = []
        old_open = menu_schedules.med_open
        def fake_open_in_browser(path_value):
            opened_in_browser.append(path_value)
            return True
        menu_schedules.med_open = fake_open_in_browser
        application = App(data_dir, logs_dir, outputs_dir, input_queue)
        try:
            for value in ("Adam", "Novák", "777 123 456", "adam@email.cz", "1", "", "n"):
                input_queue.put(value)
            application.add_doctor()
            for value in ("Barbora", "Svobodová", "777 654 321", "barbora@email.cz", "", "", "n"):
                input_queue.put(value)
            application.add_doctor()
            self.assertTrue(os.path.isfile(os.path.join(data_dir, "project.json")))
            self.assertEqual(os.listdir(os.path.join(data_dir)), ["project.json"])
            with open(os.path.join(data_dir, "project.json"), encoding="utf-8") as file_name:
                data = json.load(file_name)
            self.assertEqual(data["doktori"][0]["telefon"], "777 123 456")
            self.assertEqual(data["doktori"][0]["email"], "adam@email.cz")
            self.assertEqual(data["doktori"][0]["kvalifikace"], ["chirurgie"])
            self.assertNotIn("kontakt", data["doktori"][0])
            for value in ("4", "2026-01-05", "2", "", ""):
                input_queue.put(value)
            application.new_schedule()
            text = "\n".join(output_lines)
            self.assertIn("Uložen jako rozpis č. 1", text)
            self.assertIn("Stav: v pořádku", text)
            self.assertIn("Počet hodin:", text)
            self.assertNotIn("Způsob hledání", text)
            self.assertNotIn("Kolik různých rozpisů", text)
            input_queue.put("1")
            application.show_schedule()
            self.assertIn("Stav: v pořádku – všechna pravidla jsou splněna.", "\n".join(output_lines))
            input_queue.put("1")
            input_queue.put("h")
            application.export()
            export_dir = os.path.join(outputs_dir, "schedule-1")
            self.assertTrue(os.path.isfile(os.path.join(export_dir, "overview.html")))
            self.assertFalse(os.path.exists(os.path.join(export_dir, "calendar")))
            self.assertFalse(os.path.exists(os.path.join(export_dir, "schedule.csv")))
            input_queue.put("1")
            input_queue.put("k")
            application.export()
            self.assertIn("Export rozpisu č. 1 uložen do složky", "\n".join(output_lines))
            self.assertEqual(len(opened_in_browser), 2)
            self.assertIn("overview.html", opened_in_browser[0])
            self.assertEqual(len(os.listdir(os.path.join(export_dir, "calendar"))), 2)
            with open(os.path.join(export_dir, "overview.html"), encoding="utf-8") as file_name:
                html_text_value = file_name.read()
            self.assertIn("Vytisknout / uložit jako PDF", html_text_value)
            self.assertIn("Počet hodin", html_text_value)
            self.assertIn("777 123 456", html_text_value)
            self.assertIn("adam@email.cz", html_text_value)
            complete_output = "\n".join(output_lines)
            self.assertNotIn("Traceback", complete_output)
            self.assertNotIn("CHYBA", complete_output)
        finally:
            application.controller.shutdown()
            builtins.print = old_print
            menu_schedules.med_open = old_open
if __name__ == "__main__":
    unittest.main()
