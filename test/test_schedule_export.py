"""Testy exportu rozpisu projektu: textová tabulka, HTML (tisk/PDF), CSV a .ics."""

import csv
import os
import tempfile
import unittest
from datetime import date

from src.project import Project
from src.schedule_export import format_table, write_html, write_csv, export_schedule


class TestExportSchedule(unittest.TestCase):

    def setUp(self):
        self.p = Project("Nemocnice U Sv. Anny")
        self.a = self.p.add_doctor("Adam", "Novák", "+420 777 123 456", "adam@email.cz", "1")
        self.b = self.p.add_doctor("Barbora", "Svobodová", "777 123 456", "barbora@email.cz", [])
        self.c = self.p.add_doctor("Cyril", "Dvořák", "601 222 333", "cyril@email.cz", ["1"])
        self.start = date(2026, 1, 5)
        ids = [self.a.id, self.b.id, self.c.id]
        # Platný rozpis na 2 dny: den 1 Adam / Barbora, den 2 Cyril / Adam.
        self.schedule = self.p.add_schedule(
            self.start, 2, ids,
            [[self.a.id], [self.b.id], [self.c.id], [self.a.id]],
        )
        self.assertEqual(self.schedule.problems, [])

    def test_text_table(self):
        text = format_table(self.p, self.schedule)
        self.assertIn("Rozpis č. 1 – 05.01.2026 – 06.01.2026", text)
        self.assertIn("Stav: v pořádku", text)
        self.assertIn("Adam Novák", text)
        self.assertIn("Barbora Svobodová", text)
        self.assertIn("Cyril Dvořák", text)
        self.assertIn("pondělí", text)
        self.assertIn("úterý", text)
        self.assertNotIn("CHYBÍ", text)

    def test_text_table_missing(self):
        self.schedule.teams[0] = []
        self.p.validate_schedule(self.schedule)
        text = format_table(self.p, self.schedule)
        self.assertIn("CHYBÍ (1)", text)
        self.assertIn("Stav: s upozorněními", text)

    def test_html_and_csv_valid_schedule(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = os.path.join(tmp, "vystup")
            result_value = export_schedule(self.p, self.schedule, directory)
            self.assertEqual(result_value["directory"], os.path.join(directory, "schedule-1"))
            self.assertTrue(os.path.isfile(result_value["html"]))
            self.assertTrue(os.path.isfile(result_value["csv"]))
            self.assertEqual(len(result_value["calendars"]), 3)
            with open(result_value["html"], encoding="utf-8") as f:
                html_text_value = f.read()
            self.assertIn("<!DOCTYPE html>", html_text_value)
            self.assertIn("Nemocnice U Sv. Anny", html_text_value)
            self.assertIn("Vytisknout / uložit jako PDF", html_text_value)
            self.assertIn("window.print()", html_text_value)
            self.assertIn("Adam Novák", html_text_value)
            self.assertIn("+420 777 123 456", html_text_value)
            self.assertIn("adam@email.cz", html_text_value)
            self.assertIn("<th>Telefon</th><th>E-mail</th>", html_text_value)
            self.assertIn("777 123 456", html_text_value)
            self.assertIn("barbora@email.cz", html_text_value)
            self.assertIn("05.01.2026", html_text_value)
            self.assertIn("Stav:", html_text_value)
            self.assertNotIn("CHYBÍ", html_text_value)
            self.assertNotIn("Upozornění k rozpisu", html_text_value)
            self.assertNotIn("instagram", html_text_value.lower())
            # CSV
            with open(result_value["csv"], "rb") as f:
                self.assertEqual(f.read(3), b"\xef\xbb\xbf")
            with open(result_value["csv"], "r", encoding="utf-8-sig", newline="") as f:
                lines = list(csv.reader(f, delimiter=";"))
            self.assertEqual(lines[0], [
                "cislo_rozpisu", "nazev", "den", "datum", "den_v_tydnu", "smena",
                "pozadovano", "pocet", "chybi", "lekari", "telefony", "emaily",
            ])
            self.assertEqual(len(lines), 1 + 2 * 2)
            self.assertEqual(lines[1][0], "1")
            self.assertEqual(lines[1][5], "DENNI")
            self.assertEqual(lines[1][6:9], ["1", "1", "0"])
            self.assertEqual(lines[1][9], "Adam Novák")
            self.assertEqual(lines[1][10], "+420 777 123 456")
            self.assertEqual(lines[1][11], "adam@email.cz")
            self.assertEqual(lines[2][5], "NOCNI")
            self.assertEqual(lines[2][9], "Barbora Svobodová")
            self.assertEqual(lines[2][10], "777 123 456")
            self.assertEqual(lines[2][11], "barbora@email.cz")

    def test_calendar_ics(self):
        with tempfile.TemporaryDirectory() as tmp:
            result_value = export_schedule(self.p, self.schedule, tmp)
            name_list = sorted(os.path.basename(c) for c in result_value["calendars"])
            self.assertEqual(name_list, ["Adam_Novák.ics", "Barbora_Svobodová.ics", "Cyril_Dvořák.ics"])
            all_uids = set()
            for doctor, first_name in enumerate(self.p.doctors):
                path_value = os.path.join(tmp, "schedule-1", "calendar", first_name.name.replace(" ", "_") + ".ics")
                with open(path_value, "rb") as f:
                    content = f.read()
                self.assertIn(b"\r\n", content)
                text = content.decode("utf-8")
                self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n"))
                self.assertIn("X-WR-CALNAME:Služby – " + first_name.name, text)
                expected = sum(1 for team in self.schedule.teams if first_name.id in team)
                self.assertEqual(text.count("BEGIN:VEVENT"), expected)
                self.assertEqual(text.count("END:VEVENT"), expected)
                for line in text.split("\r\n"):
                    if line.startswith("UID:"):
                        self.assertNotIn(line, all_uids)
                        all_uids.add(line)
            self.assertEqual(len(all_uids), 4)

    def test_html_missing_and_escaping(self):
        p = Project("Nemocnice <Test> & syn")
        a = p.add_doctor("Adam", "<Novák>", "777 123 456", "adam&syn@email.cz")
        b = p.add_doctor("Barbora", "Svobodová", "777 654 321", "barbora@email.cz")
        schedule = p.add_schedule(date(2026, 1, 5), 1, [a.id, b.id], [[a.id], []])
        # Schválně necháme chybět noční směnu.
        with tempfile.TemporaryDirectory() as tmp:
            path_value = os.path.join(tmp, "x.html")
            write_html(path_value, p, schedule)
            with open(path_value, encoding="utf-8") as f:
                text = f.read()
            self.assertIn("Nemocnice &lt;Test&gt; &amp; syn", text)
            self.assertIn("Adam &lt;Novák&gt;", text)
            self.assertIn("adam&amp;syn@email.cz", text)
            self.assertIn("CHYBÍ – chybí 1", text)
            self.assertIn("Upozornění k rozpisu", text)
            csv_path = os.path.join(tmp, "x.csv")
            write_csv(csv_path, p, schedule)
            with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
                lines = list(csv.reader(f, delimiter=";"))
            self.assertEqual(len(lines), 3)  # hlavička + 1 den × 2 směny
            self.assertEqual(lines[2][6:9], ["1", "0", "1"])  # noční: požadováno 1, přiřazeno 0, chybí 1

    def test_export_keeps_existing_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = os.path.join(tmp, "outputs")
            os.makedirs(os.path.join(directory, "schedule-1", "old"), exist_ok=True)
            with open(os.path.join(directory, "schedule-1", "old", "file.txt"), "w") as f:
                f.write("x")
            result_value = export_schedule(self.p, self.schedule, directory)
            self.assertFalse(os.path.exists(os.path.join(directory, "schedule-1", "old")))
            self.assertTrue(os.path.isfile(result_value["html"]))


if __name__ == "__main__":
    unittest.main()
