"""Testy interaktivního rozhraní: pomocné funkce, prázdný start a živý běh aplikace."""

import contextlib
import io
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, timedelta

from test.helpers import PROJECT_DIR
from src.app import Application, ExitApplication, _normalize_key


class TestApplicationHelpers(unittest.TestCase):

    def setUp(self):
        self._output_value = contextlib.redirect_stdout(io.StringIO())
        self._output_value.__enter__()
        self.tmp = tempfile.TemporaryDirectory()
        self.message_queue = queue.Queue()
        self.application = Application(
            os.path.join(self.tmp.name, "data"),
            os.path.join(self.tmp.name, "logs"),
            os.path.join(self.tmp.name, "outputs"),
            self.message_queue,
        )

    def tearDown(self):
        self.application.controller.shutdown()
        self.tmp.cleanup()
        self._output_value.__exit__(None, None, None)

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
        p = self.application.parse_selection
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
        self.message_queue.put("")
        self.message_queue.put("")
        self.message_queue.put("n")
        self.message_queue.put("mozna")
        self.message_queue.put("a")
        self.assertEqual(self.application.read_line(), "")
        self.assertTrue(self.application.ask_yes_no("Otázka?", True))  # prázdné = výchozí True
        self.assertFalse(self.application.ask_yes_no("Otázka?", True))  # n = False
        self.assertTrue(self.application.ask_yes_no("Otázka?", False))  # "mozna" -> znovu, "a" = True
        self.message_queue.put(None)
        with self.assertRaises(ExitApplication):
            self.application.read_line()

    def test_save_and_load_project(self):
        self.application.project.add_doctor("Adam", "Novák", "777 123 456", "adam@email.cz", "1")
        self.assertTrue(self.application.save_action())
        self.assertTrue(os.path.isfile(self.application.project_path))
        other_item = Application(
            os.path.join(self.tmp.name, "data"),
            os.path.join(self.tmp.name, "logs"),
            os.path.join(self.tmp.name, "outputs"),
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
        self.message_queue.put("1")
        self.assertEqual(self.application.choose_period(), (next_monday, 7))
        self.message_queue.put("2")
        self.assertEqual(self.application.choose_period(), (next_monday, 14))
        self.message_queue.put("3")
        start, day_count = self.application.choose_period()
        self.assertEqual(start.day, 1)
        self.assertGreaterEqual(day_count, 28)
        self.assertLessEqual(day_count, 31)
        self.message_queue.put("4")
        self.message_queue.put("2026-01-05")
        self.message_queue.put("3")
        self.assertEqual(self.application.choose_period(), (date(2026, 1, 5), 3))
        self.message_queue.put("z")
        self.assertIsNone(self.application.choose_period())

    def test_schedule_edit_changes_teams(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        b = p.add_doctor("Barbora", "Svobodová", "777 333 444", "barbora@test.cz")
        c = p.add_doctor("Cyril", "Dvořák", "777 555 666", "cyril@test.cz")
        schedule = p.add_schedule(date(2026, 1, 5), 1, [a.id, b.id, c.id], [[a.id], [b.id]])
        self.assertTrue(schedule.is_valid)
        # Přidání na plnou denní směnu -> hláška, beze změny (na výběr lékaře se ani nedojde).
        self.message_queue.put("1")
        self.message_queue.put("d")
        self.application.edit_shift(schedule, "pridat")
        self.assertEqual(schedule.teams[0], [a.id])
        # Odebrání Adama -> upozornění, potvrzení "a" -> zůstane prázdná směna.
        self.message_queue.put("1")
        self.message_queue.put("d")
        self.message_queue.put("1")
        self.message_queue.put("a")
        self.application.edit_shift(schedule, "odebrat")
        self.assertEqual(schedule.teams[0], [])
        self.assertFalse(schedule.is_valid)
        self.assertTrue(any("chybí 1 lékař" in x for x in schedule.problems))
        # Výměna: místo Adama na denní směně dáme Cyrila; nejdřív ho ale vrátíme.
        schedule.teams[0] = [a.id]
        p.validate_schedule(schedule)
        self.message_queue.put("1")
        self.message_queue.put("d")
        self.message_queue.put("1")  # koho vyměnit: Adam
        self.message_queue.put("2")  # nový lékař: Barbora? ta je na noční -> warning? max 1/den
        # Zrušíme varování "n" -> změna se neuloží
        self.message_queue.put("n")
        self.application.edit_shift(schedule, "vymenit")
        self.assertEqual(schedule.teams[0], [a.id])
        self.assertTrue(schedule.is_valid)

    def test_availability_editor_toggles_days(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        # Výchozí: vše ano. Vypneme středu denní (3) a celou noční (8-14).
        self.message_queue.put("3")
        self.message_queue.put("8-14")
        self.message_queue.put("")
        self.assertTrue(self.application.edit_availability_editor(a))
        self.assertEqual(a.availability[0], {0, 1, 3, 4, 5, 6})
        self.assertEqual(a.availability[1], set())
        # Zrušení editorem Q nesmí změnit dostupnost.
        self.message_queue.put("v")
        self.message_queue.put("q")
        self.assertFalse(self.application.edit_availability_editor(a))
        self.assertEqual(a.availability[0], {0, 1, 3, 4, 5, 6})
        self.assertEqual(a.availability[1], set())

    def test_availability_editor_rejects_all_off(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        self.message_queue.put("z")      # všechny dny vypnout
        self.message_queue.put("")       # pokus uložit -> chyba, editor pokračuje
        self.message_queue.put("1")      # zapnout pondělí denní
        self.message_queue.put("")       # uložit
        self.assertTrue(self.application.edit_availability_editor(a))
        self.assertEqual(a.availability[0], {0})
        self.assertEqual(a.availability[1], set())

    def test_edit_doctor_including_availability(self):
        p = self.application.project
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz", "1")
        # L → U: Enter ponechá jméno, příjmení, telefon, e-mail i kvalifikace,
        # na otázku dostupnosti Enter (výchozí A) otevře editor; tam vypneme
        # středu denní (3) a pondělí noční (8), ostatní dny zůstanou.
        for value in ("1", "", "", "", "", "", "", "3", "8", ""):
            self.message_queue.put(value)
        self.application.prompt_edit_doctor()
        self.assertEqual(a.phone, "777 111 222")
        self.assertEqual(a.email, "adam@test.cz")
        self.assertEqual(a.qualifications, ["chirurgie"])
        self.assertEqual(a.availability[0], {0, 1, 3, 4, 5, 6})
        self.assertEqual(a.availability[1], {1, 2, 3, 4, 5, 6})
        # Druhá úprava: změna telefonu, e-mailu a kvalifikace (neplatné hodnoty se opakují).
        b = p.add_doctor("Barbora", "Svobodová", "777 333 444", "barbora@test.cz", [])
        for value in ("2", "", "", "abc", "888 999 000", "nesmysl", "barbora@nova.cz",
                        "nesmysl", "2", "n"):
            self.message_queue.put(value)
        self.application.prompt_edit_doctor()
        self.assertEqual(b.phone, "888 999 000")
        self.assertEqual(b.email, "barbora@nova.cz")
        self.assertEqual(b.qualifications, ["intenzivní medicína"])

    def test_prompt_qualifications_numbers_only(self):
        # Volný text je odmítnut, čísla vracejí názvy z katalogu.
        self.message_queue.put("chirurgie")
        self.message_queue.put("1,3")
        self.assertEqual(self.application.prompt_qualifications("Kvalifikace: "),
                         ["chirurgie", "anesteziologie"])
        self.message_queue.put("z")
        self.assertIsNone(self.application.prompt_qualifications("Kvalifikace: ", disable_back=True))
        # Výběr kvalifikace pro pravidlo je také jen číslem z katalogu.
        self.message_queue.put("2")
        self.assertEqual(self.application.choose_qualification(), "intenzivní medicína")


class TestAppSubprocess(unittest.TestCase):

    def test_live_app_from_setup_to_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = os.path.join(tmp, "data")
            logs_dir = os.path.join(tmp, "logs")
            outputs_dir = os.path.join(tmp, "outputs")
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"
            env["SCHEDULER_DATA_DIR"] = data_dir
            env["SCHEDULER_LOGS_DIR"] = logs_dir
            env["SCHEDULER_OUTPUTS_DIR"] = outputs_dir
            process = subprocess.Popen(
                [sys.executable, os.path.join(PROJECT_DIR, "main.py")],
                cwd=PROJECT_DIR, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", bufsize=1, env=env,
            )
            lines = []
            condition_value = threading.Condition()

            def read_stream():
                for line in process.stdout:
                    with condition_value:
                        lines.append(line.rstrip("\n"))
                        condition_value.notify_all()
                with condition_value:
                    lines.append(None)
                    condition_value.notify_all()

            thread = threading.Thread(target=read_stream, daemon=True)
            thread.start()

            def send_lines(*texts, pause_event=0.05):
                for text in texts:
                    process.stdin.write(str(text) + "\n")
                    process.stdin.flush()
                    time.sleep(pause_event)

            def wait_for(text, date_from=0, timeout=20):
                end = time.monotonic() + timeout
                with condition_value:
                    while time.monotonic() < end:
                        for i in range(date_from, len(lines)):
                            if lines[i] is None:
                                return None
                            if text in lines[i]:
                                return i
                        condition_value.wait(0.1)
                return None

            try:
                self.assertIsNotNone(wait_for("HLAVNÍ MENU", timeout=10))
                self.assertEqual(os.listdir(data_dir), [])  # žádná předvyplněná data

                # Přidání dvou lékařů (telefon a e-mail zvlášť, kvalifikace číslem z katalogu).
                date_from = len(lines)
                send_lines("L", "P", "Adam", "Novák", "777 123 456", "adam@email.cz", "1", "n")
                send_lines("P", "Barbora", "Svobodová", "777 654 321", "barbora@email.cz", "", "n")
                send_lines("Z")
                self.assertIsNotNone(wait_for("HLAVNÍ MENU", date_from=date_from, timeout=10))
                self.assertTrue(os.path.isfile(os.path.join(data_dir, "project.json")))
                with open(os.path.join(data_dir, "project.json"), encoding="utf-8") as f:
                    data = json.load(f)
                self.assertEqual(data["doktori"][0]["telefon"], "777 123 456")
                self.assertEqual(data["doktori"][0]["email"], "adam@email.cz")
                self.assertEqual(data["doktori"][0]["kvalifikace"], ["chirurgie"])
                self.assertNotIn("kontakt", data["doktori"][0])

                # Nový rozpis: vlastní období 5. 1. 2026, 2 dny, všichni, potvrdit (bez výběru technologie).
                date_from = len(lines)
                send_lines("R", "N", "4", "2026-01-05", "2", "", "")
                i = wait_for("Uložen jako rozpis č. 1", date_from=date_from, timeout=40)
                self.assertIsNotNone(i, "Rozpis se nevygeneroval")
                generation_output = "\n".join(lines[date_from:i + 5])
                self.assertNotIn("Způsob hledání", generation_output)
                self.assertNotIn("Kolik různých rozpisů", generation_output)
                self.assertIn("Stav: v pořádku", generation_output)
                self.assertIsNotNone(wait_for("ROZPISY", date_from=date_from, timeout=10))

                # Zobrazení
                date_from = len(lines)
                send_lines("V", "1")
                self.assertIsNotNone(wait_for("Stav: v pořádku – všechna pravidla jsou splněna.", date_from=date_from, timeout=10))
                self.assertIsNotNone(wait_for("ROZPISY", date_from=date_from, timeout=10))

                # Export (neotvírat prohlížeč)
                date_from = len(lines)
                send_lines("E", "1", "n")
                self.assertIsNotNone(wait_for("Export rozpisu č. 1 uložen do složky", date_from=date_from, timeout=15))
                export_dir = os.path.join(outputs_dir, "schedule-1")
                self.assertTrue(os.path.isfile(os.path.join(export_dir, "overview.html")))
                self.assertTrue(os.path.isfile(os.path.join(export_dir, "schedule.csv")))
                self.assertEqual(len(os.listdir(os.path.join(export_dir, "calendar"))), 2)
                with open(os.path.join(export_dir, "overview.html"), encoding="utf-8") as f:
                    html_text_value = f.read()
                self.assertIn("Vytisknout / uložit jako PDF", html_text_value)
                self.assertIn("777 123 456", html_text_value)
                self.assertIn("adam@email.cz", html_text_value)
                self.assertIsNotNone(wait_for("ROZPISY", date_from=date_from, timeout=10))

                # Konec
                date_from = len(lines)
                send_lines("Z", "K")
                process.wait(timeout=10)
                self.assertEqual(process.returncode, 0)
                self.assertIsNotNone(wait_for("Aplikace ukončena", date_from=date_from, timeout=5))
                # Výstup nesmí obsahovat neodchycenou chybu.
                output = "\n".join(r for r in lines if r is not None)
                self.assertNotIn("Traceback", output)
                self.assertNotIn("CHYBA", output)
            finally:
                if process.poll() is None:
                    process.kill()
                try:
                    process.stdin.close()
                except OSError:
                    pass
                thread.join(timeout=2)
                try:
                    process.stdout.close()
                except OSError:
                    pass


if __name__ == "__main__":
    unittest.main()
