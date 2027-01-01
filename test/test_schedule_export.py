# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import os
import unittest
from datetime import date
from test.helpers import create_temp_dir, remove_temp_dir, add_test_doctor
from src.project import Project
from src.schedule_export import schedule_table, schedule_hours, write_html, export_schedule
BASE_NAME = "Nemocnice_U_Sv_Anny_2026-01-05_2026-01-06"
def hours_map(project, schedule):
    return {
        doctor.name: (weeks, rest_hours, day_hours, night_hours, total_hours)
        for doctor, weeks, rest_hours, day_hours, night_hours, total_hours in schedule_hours(project, schedule)
    }
class TestExportSchedule(unittest.TestCase):
    def setUp(self):
        self.p = Project("Nemocnice U Sv. Anny")
        self.a = add_test_doctor(self.p, "Adam", "Novák", "+420 777 123 456", "adam@email.cz", ["chirurgie"])
        self.b = add_test_doctor(self.p, "Barbora", "Svobodová", "777 123 456", "barbora@email.cz", [])
        self.c = add_test_doctor(self.p, "Cyril", "Dvořák", "601 222 333", "cyril@email.cz", ["chirurgie"])
        self.start = date(2026, 1, 5)
        ids = [self.a.id, self.b.id, self.c.id]
        self.schedule = self.p.add_schedule(
            self.start, 2, ids,
            [[self.a.id], [self.b.id], [self.c.id], [self.a.id]],
        )
        self.assertEqual(self.schedule.problems, [])
    def test_text_table(self):
        text = schedule_table(self.p, self.schedule)
        self.assertIn("Rozpis č. 1 – 05.01.2026 – 06.01.2026", text)
        self.assertIn("Stav: v pořádku", text)
        self.assertIn("Adam Novák", text)
        self.assertIn("Barbora Svobodová", text)
        self.assertIn("Cyril Dvořák", text)
        self.assertIn("pondělí", text)
        self.assertIn("úterý", text)
        self.assertNotIn("CHYBÍ", text)
        self.assertIn("Počet hodin:", text)
        self.assertIn("Adam Novák: celkem 24 h (zbytek 24 h) | min. 24 h/týden, max. bez maxima", text)
        self.assertIn("Barbora Svobodová: celkem 12 h (zbytek 12 h) | min. 24 h/týden, max. bez maxima", text)
        self.assertIn("Cyril Dvořák: celkem 12 h (zbytek 12 h) | min. 24 h/týden, max. bez maxima", text)
    def test_doctor_hours(self):
        hours = hours_map(self.p, self.schedule)
        self.assertEqual(hours, {
            "Adam Novák": ([], 24, 12, 12, 24),
            "Barbora Svobodová": ([], 12, 0, 12, 12),
            "Cyril Dvořák": ([], 12, 12, 0, 12),
        })
        self.schedule.teams[0] = []
        self.schedule.teams[1] = [self.b.id, self.b.id]
        hours = hours_map(self.p, self.schedule)
        self.assertEqual(hours["Adam Novák"], ([], 12, 0, 12, 12))
        self.assertEqual(hours["Barbora Svobodová"], ([], 24, 0, 24, 24))
    def test_week_hours_and_remainder(self):
        p = Project("Nemocnice")
        p.after_night = False
        a = add_test_doctor(p, "Adam", "Novák", "777 123 456", "adam@email.cz")
        b = add_test_doctor(p, "Barbora", "Svobodová", "777 654 321", "barbora@email.cz")
        teams = []
        for day in range(10):
            if day < 7:
                teams.append([a.id])
                teams.append([b.id])
            else:
                teams.append([b.id])
                teams.append([a.id])
        schedule = p.add_schedule(date(2026, 1, 5), 10, [a.id, b.id], teams)
        hours = hours_map(p, schedule)
        self.assertEqual(hours["Adam Novák"], ([84], 36, 84, 36, 120))
        self.assertEqual(hours["Barbora Svobodová"], ([84], 36, 36, 84, 120))
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        path_value = os.path.join(tmp, "tydny.html")
        write_html(path_value, p, schedule)
        with open(path_value, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("<th>1. týden</th><th>Zbylé dny</th>", text)
        self.assertNotIn("<th>2. týden</th>", text)
        self.assertIn("<tr><td>Adam Novák</td><td>24 h</td><td>bez maxima</td>"
                      "<td>84 h</td><td>36 h</td><td>84 h</td><td>36 h</td><td><strong>120 h</strong></td></tr>", text)
    def test_text_table_missing(self):
        self.schedule.teams[0] = []
        self.p.check_schedule(self.schedule)
        text = schedule_table(self.p, self.schedule)
        self.assertIn("CHYBÍ (1)", text)
        self.assertIn("Stav: s upozorněními", text)
    def test_html_valid_schedule(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        directory = os.path.join(tmp, "vystup")
        result_value = export_schedule(self.p, self.schedule, directory)
        self.assertEqual(result_value["directory"], os.path.join(directory, BASE_NAME))
        self.assertEqual(result_value["html"], os.path.join(directory, BASE_NAME, BASE_NAME + ".html"))
        self.assertTrue(os.path.isfile(result_value["html"]))
        self.assertFalse(os.path.exists(os.path.join(result_value["directory"], "schedule.csv")))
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
        self.assertIn("<h2>Počet hodin</h2>", html_text_value)
        self.assertIn("<th>Lékař</th><th>Minimum/týden</th><th>Maximum/týden</th>"
                      "<th>Zbylé dny</th><th>Denní celkem</th><th>Noční celkem</th>"
                      "<th>Celkem hodin</th>", html_text_value)
        self.assertIn("<tr><td>Adam Novák</td><td>24 h</td><td>bez maxima</td>"
                      "<td>24 h</td><td>12 h</td><td>12 h</td><td><strong>24 h</strong></td></tr>", html_text_value)
        self.assertIn("<tr><td>Barbora Svobodová</td><td>24 h</td><td>bez maxima</td>"
                      "<td>12 h</td><td>0 h</td><td>12 h</td><td><strong>12 h</strong></td></tr>", html_text_value)
        self.assertIn("<tr><td>Cyril Dvořák</td><td>24 h</td><td>bez maxima</td>"
                      "<td>12 h</td><td>12 h</td><td>0 h</td><td><strong>12 h</strong></td></tr>", html_text_value)
        self.assertNotIn("CHYBÍ", html_text_value)
        self.assertNotIn("Upozornění k rozpisu", html_text_value)
        self.assertNotIn("instagram", html_text_value.lower())
    def test_html_weekly_hours_and_warnings(self):
        p = Project("Nemocnice")
        p.after_night = False
        a = add_test_doctor(p, "Adam", "Novák", "777 123 456", "adam@email.cz", max_hours=24)
        b = add_test_doctor(p, "Barbora", "Svobodová", "777 654 321", "barbora@email.cz")
        c = add_test_doctor(p, "Cyril", "Dvořák", "601 222 333", "cyril@email.cz")
        teams = []
        for day in range(7):
            teams.append([a.id])
            teams.append([b.id])
        note = "Spravedlivé rozdělení podle úvazků se nepodařilo přesně dodržet – zkontroluj tabulku Počet hodin."
        schedule = p.add_schedule(date(2026, 1, 5), 7, [a.id, b.id, c.id], teams, notes=[note])
        text = schedule_table(p, schedule)
        self.assertIn("Adam Novák: celkem 84 h (1. týden 84 h) | min. 24 h/týden, max. 24 h/týden", text)
        self.assertIn("Cyril Dvořák: celkem 0 h (1. týden 0 h) | min. 24 h/týden, max. bez maxima  [POD MINIMEM]", text)
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        path_value = os.path.join(tmp, "tydny.html")
        write_html(path_value, p, schedule)
        with open(path_value, encoding="utf-8") as f:
            html_text_value = f.read()
        self.assertIn("<th>Lékař</th><th>Minimum/týden</th><th>Maximum/týden</th>"
                      "<th>1. týden</th><th>Denní celkem</th><th>Noční celkem</th>"
                      "<th>Celkem hodin</th>", html_text_value)
        self.assertIn("<tr><td>Adam Novák</td><td>24 h</td><td>24 h/týden</td>"
                      "<td class=\"cell-chybi\">84 h</td>", html_text_value)
        self.assertIn("<tr><td>Barbora Svobodová</td><td>24 h</td><td>bez maxima</td>"
                      "<td>84 h</td>", html_text_value)
        self.assertIn("<tr><td>Cyril Dvořák</td><td>24 h</td><td>bez maxima</td>"
                      "<td class=\"cell-chybi\">0 h</td>", html_text_value)
        self.assertIn('<div class="upozorneni upozorneni-chyba"><strong>Důležité upozornění:</strong>', html_text_value)
        self.assertIn(note, html_text_value)
        self.assertIn("Lékař Cyril Dvořák má v 1. týdnu 0 h, ale minimum je 24 h/týden.", html_text_value)
        self.assertIn("Lékař Adam Novák má v 1. týdnu 84 h, maximum je 24 h/týden.", html_text_value)
    def test_export_only_html(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        result_value = export_schedule(self.p, self.schedule, tmp, with_calendars=False)
        self.assertTrue(os.path.isfile(result_value["html"]))
        self.assertEqual(result_value["calendars"], [])
        self.assertEqual(os.listdir(result_value["directory"]), [BASE_NAME + ".html"])
    def test_calendar_ics(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        result_value = export_schedule(self.p, self.schedule, tmp)
        name_list = sorted(os.path.basename(c) for c in result_value["calendars"])
        self.assertEqual(name_list, [
            BASE_NAME + "_Adam_Novak.ics",
            BASE_NAME + "_Barbora_Svobodova.ics",
            BASE_NAME + "_Cyril_Dvorak.ics",
        ])
        all_uids = set()
        for doctor, path_value in zip(self.p.doctors, result_value["calendars"]):
            with open(path_value, "rb") as f:
                content = f.read()
            self.assertIn(b"\r\n", content)
            text = content.decode("utf-8")
            self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n"))
            self.assertIn("X-WR-CALNAME:Služby – " + doctor.name, text)
            expected = sum(1 for team in self.schedule.teams if doctor.id in team)
            self.assertEqual(text.count("BEGIN:VEVENT"), expected)
            self.assertEqual(text.count("END:VEVENT"), expected)
            for line in text.split("\r\n"):
                if line.startswith("UID:"):
                    self.assertNotIn(line, all_uids)
                    all_uids.add(line)
        self.assertEqual(len(all_uids), 4)
    def test_html_missing_and_escaping(self):
        p = Project("Nemocnice <Test> & syn")
        a = add_test_doctor(p, "Adam", "<Novák>", "777 123 456", "adam&syn@email.cz")
        b = add_test_doctor(p, "Barbora", "Svobodová", "777 654 321", "barbora@email.cz")
        schedule = p.add_schedule(date(2026, 1, 5), 1, [a.id, b.id], [[a.id], []])
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        path_value = os.path.join(tmp, "x.html")
        write_html(path_value, p, schedule)
        with open(path_value, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("Nemocnice &lt;Test&gt; &amp; syn", text)
        self.assertIn("Adam &lt;Novák&gt;", text)
        self.assertIn("adam&amp;syn@email.cz", text)
        self.assertIn("CHYBÍ – chybí 1", text)
        self.assertIn("Upozornění k rozpisu", text)
        self.assertIn("<tr><td>Adam &lt;Novák&gt;</td><td>24 h</td><td>bez maxima</td>"
                      "<td>12 h</td><td>12 h</td><td>0 h</td><td><strong>12 h</strong></td></tr>", text)
        self.assertIn("<tr><td>Barbora Svobodová</td><td>24 h</td><td>bez maxima</td>"
                      "<td>0 h</td><td>0 h</td><td>0 h</td><td><strong>0 h</strong></td></tr>", text)
    def test_duplicate_run_creates_suffix_and_json_backup(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        source = os.path.join(tmp, "muj_projekt.json")
        with open(source, "w", encoding="utf-8") as f:
            f.write('{"nazev": "test"}\n')
        outputs = os.path.join(tmp, "vystupy")
        first = export_schedule(self.p, self.schedule, outputs, with_calendars=False, source_path=source)
        second = export_schedule(self.p, self.schedule, outputs, with_calendars=False, source_path=source)
        self.assertEqual(os.path.basename(first["directory"]), BASE_NAME)
        self.assertEqual(os.path.basename(second["directory"]), BASE_NAME + "_2")
        self.assertEqual(os.path.basename(first["json"]), BASE_NAME + ".json")
        self.assertEqual(os.path.basename(second["json"]), BASE_NAME + "_2.json")
        self.assertEqual(os.path.basename(first["html"]), BASE_NAME + ".html")
        self.assertEqual(os.path.basename(second["html"]), BASE_NAME + "_2.html")
        with open(first["json"], encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"nazev": "test"}\n')
        self.assertTrue(os.path.isfile(os.path.join(first["directory"], BASE_NAME + ".html")))
        self.assertTrue(os.path.isfile(os.path.join(second["directory"], BASE_NAME + "_2.html")))
if __name__ == "__main__":
    unittest.main()
