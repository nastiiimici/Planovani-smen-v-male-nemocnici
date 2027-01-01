"""Testy výstupů: textová tabulka, HTML, CSV a kalendáře .ics.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import csv
import os
import unittest

from test.helpers import load_fixture
from test.helpers import create_temp_dir, remove_temp_dir
from src.solver import med_find_all_solutions, med_validate_schedule
from src.output import (
    med_format_table, med_write_html, med_write_csv, med_save_calendar, med_save_outputs, med_format_time
)


class TestOutput(unittest.TestCase):

    def setUp(self):
        self.k = load_fixture("VO1.txt")
        self.schedule = med_find_all_solutions(self.k, limit=1)[0]
        self.stored = [(self.schedule, 0)]
        self.info = {
            "run_id": "test-123",
            "konfigurace": "data/VO1.txt",
            "rezim_text": "BEZ OMEZENÍ (ukládat: všechny)",
            "duvod_text": "Prohledány všechny větve hledání.",
            "nalezeno_celkem": 4,
            "cas": 0.123,
            "poznamka": "",
        }

    def test_format_time(self):
        self.assertEqual(med_format_time(1.2356), "1,236 s")

    def test_text_table(self):
        text = med_format_table(self.k, self.schedule, number=1, score=0)
        lines = text.splitlines()
        self.assertEqual(lines[0], "Rozpis č. 1 (skóre preferencí: 0)")
        self.assertIn("Denní služba", lines[1])
        self.assertIn("Noční služba", lines[1])
        self.assertEqual(len(lines), 5)  # nadpis + hlavička + oddělovač + 2 dny
        self.assertIn("05.01.2026", text)
        self.assertIn("06.01.2026", text)
        self.assertIn("pondělí", text)
        self.assertIn("úterý", text)
        self.assertTrue("Adam" in text and "Barbora" in text)

    def test_html_and_csv(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        html_path = os.path.join(tmp, "overview.html")
        csv_path = os.path.join(tmp, "schedule.csv")
        med_write_html(html_path, self.k, self.info, self.stored)
        med_write_csv(csv_path, self.k, self.stored)
        with open(html_path, encoding="utf-8") as f:
            html_text_value = f.read()
        self.assertIn("<!DOCTYPE html>", html_text_value)
        self.assertIn("Plánování služeb lékařů", html_text_value)
        self.assertIn("data/VO1.txt", html_text_value)
        self.assertIn("Rozpis č. 1", html_text_value)
        self.assertIn("<table>", html_text_value)
        self.assertIn("Adam", html_text_value)
        self.assertIn("05.01.2026", html_text_value)
        # CSV s BOM, středníkem a správným počtem řádků.
        with open(csv_path, "rb") as f:
            start = f.read(3)
        self.assertEqual(start, b"\xef\xbb\xbf")
        with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
            lines = list(csv.reader(f, delimiter=";"))
        self.assertEqual(lines[0], [
            "cislo_rozpisu", "skore", "den", "datum", "den_v_tydnu", "smena", "lekari"
        ])
        self.assertEqual(len(lines), 1 + 2 * 2)  # hlavička + 2 dny × 2 směny
        self.assertEqual(lines[1][0], "1")
        self.assertEqual(lines[1][5], "DENNI")
        self.assertIn("Adam", lines[1][6] + lines[2][6])

    def test_html_escaping(self):
        # Jméno s znakem < se musí v HTML escapovat.
        k = load_fixture("VO1.txt")
        k2 = k
        k2.doctor_list = ["Adam<test>", "Barbora & syn"]
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        path_value = os.path.join(tmp, "x.html")
        med_write_html(path_value, k2, self.info, [(self.schedule, 0)])
        with open(path_value, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("Adam&lt;test&gt;", text)
        self.assertIn("Barbora &amp; syn", text)
        self.assertNotIn("Adam<test>", text)

    def test_calendar_ics_test_kalenda(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        file_names = med_save_calendar(self.k, self.schedule, tmp, number=1, run_id="test-123")
        self.assertEqual(len(file_names), 2)
        name_list = sorted(os.path.basename(c) for c in file_names)
        self.assertEqual(name_list, ["Adam.ics", "Barbora.ics"])
        all_uids = set()
        for doctor, first_name in enumerate(self.k.doctor_list):
            path_value = os.path.join(tmp, first_name + ".ics")
            with open(path_value, "rb") as f:
                content = f.read()
            self.assertIn(b"\r\n", content)
            text = content.decode("utf-8")
            self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n"))
            self.assertTrue(text.endswith("END:VCALENDAR\r\n"))
            lines = text.split("\r\n")
            self.assertIn("VERSION:2.0", lines)
            self.assertIn("X-WR-CALNAME:Služby – " + first_name, lines)
            events = text.count("BEGIN:VEVENT")
            expected = sum(1 for team in self.schedule if doctor in team)
            self.assertEqual(events, expected, first_name)
            self.assertEqual(text.count("END:VEVENT"), expected)
            # Zkontrolujeme první událost: správný čas podle typu směny.
            for index, team in enumerate(self.schedule):
                if doctor in team:
                    shift = index % 2
                    day = index // 2
                    if shift == 0:
                        dtstart = "DTSTART:2026010%dT070000" % (5 + day)
                        dtend = "DTEND:2026010%dT190000" % (5 + day)
                    else:
                        dtstart = "DTSTART:2026010%dT190000" % (5 + day)
                        dtend = "DTEND:2026010%dT070000" % (6 + day)
                    self.assertIn(dtstart, lines)
                    self.assertIn(dtend, lines)
            for line in lines:
                if line.startswith("UID:"):
                    self.assertNotIn(line, all_uids)
                    all_uids.add(line)
        # Dohromady 4 služby (2 dny × 2 směny).
        self.assertEqual(len(all_uids), 4)

    def test_save_outputs(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        directory = os.path.join(tmp, "vystup")
        result_value = med_save_outputs(self.k, self.info, self.stored, directory)
        self.assertTrue(os.path.isfile(result_value["html"]))
        self.assertTrue(os.path.isfile(result_value["csv"]))
        self.assertEqual(len(result_value["calendars"]), 2)
        self.assertTrue(os.path.isdir(os.path.join(directory, "calendar")))
        # Bez uložených řešení se vytvoří HTML/CSV, ale žádné kalendáře.
        result_value2 = med_save_outputs(self.k, self.info, [], os.path.join(tmp, "prazdny"))
        self.assertEqual(result_value2["calendars"], [])
        with open(result_value2["html"], encoding="utf-8") as f:
            self.assertIn("Žádný rozpis k zobrazení", f.read())


if __name__ == "__main__":
    unittest.main()
