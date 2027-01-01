# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import unittest
from datetime import date
from test.helpers import add_test_doctor, set_availability, add_test_day_off
from src.project import (
    Project, parse_date, normalize_range, normalize_qualifications, normalize_qualification,
    validate_phone, validate_email, format_date, period_text, days_text,
)
from src.configuration import DAY, NIGHT, doctors_text
from src.solver import prepare_candidates, find_all_schedules
from src.validation import diagnose
from src.schedule_export import schedule_table
class TestProject(unittest.TestCase):
    def setUp(self):
        self.p = Project("Nemocnice Test")
        self.a = add_test_doctor(self.p, "Adam", "Novák", "+420 777 123 456", "adam@email.cz", ["chirurgie"])
        self.b = add_test_doctor(self.p, "Barbora", "Svobodová", "777 123 456", "barbora@email.cz", [])
        self.c = add_test_doctor(self.p, "Cyril", "Dvořák", "+420 601 222 333", "cyril@email.cz", ["chirurgie"])
    def test_parse_date(self):
        self.assertEqual(parse_date("2026-01-05"), date(2026, 1, 5))
        self.assertEqual(parse_date("5.1.2026"), date(2026, 1, 5))
        self.assertEqual(parse_date("05.01.2026"), date(2026, 1, 5))
        self.assertEqual(parse_date("5/1/2026"), date(2026, 1, 5))
        for bad_items in ("", "abc", "32.1.2026", "2026-13-01"):
            with self.assertRaises(ValueError):
                parse_date(bad_items)
    def test_day_range(self):
        self.assertEqual(normalize_range(""), "vse")
        self.assertEqual(normalize_range("v"), "vse")
        self.assertEqual(normalize_range("vs"), "vsedni")
        self.assertEqual(normalize_range("všední"), "vsedni")
        self.assertEqual(normalize_range("vi"), "vikend")
        self.assertEqual(normalize_range("víkend"), "vikend")
        with self.assertRaises(ValueError):
            normalize_range("neco")
    def test_helpers(self):
        self.assertEqual(normalize_qualifications(["Chirurgie", "  Urologie ", "chirurgie"]),
                         ["chirurgie", "urologie"])
        self.assertEqual(normalize_qualifications([]), [])
        with self.assertRaises(ValueError):
            normalize_qualifications(["  "])
        with self.assertRaises(ValueError):
            normalize_qualifications("chirurgie")
        self.assertEqual(normalize_qualification("chirurgie"), "chirurgie")
        self.assertEqual(normalize_qualification("Chirurgie"), "chirurgie")
        self.assertEqual(normalize_qualification("  Nová   specializace "), "nová specializace")
        for invalid in ("", "   ", 5, None):
            with self.assertRaises(ValueError):
                normalize_qualification(invalid)
        self.assertEqual(validate_phone(" +420 777 123 456 "), "+420 777 123 456")
        self.assertEqual(validate_email(" adam@email.cz "), "adam@email.cz")
        for invalid_phone in ("", "abc", "123", "12345678901234567", "777@email.cz"):
            with self.assertRaises(ValueError):
                validate_phone(invalid_phone)
        for invalid_email in ("", "adam", "adam@", "@email.cz", "adam@email", "adam@email.c z"):
            with self.assertRaises(ValueError):
                validate_email(invalid_email)
        self.assertEqual(format_date(date(2026, 1, 5)), "05.01.2026")
        self.assertEqual(period_text(date(2026, 1, 5), 7), "05.01.2026 – 11.01.2026")
        self.assertEqual(days_text(1), "1 den")
        self.assertEqual(days_text(2), "2 dny")
        self.assertEqual(days_text(5), "5 dní")
        self.assertEqual(doctors_text(1), "1 lékař")
        self.assertEqual(doctors_text(3), "3 lékaři")
        self.assertEqual(doctors_text(5), "5 lékařů")
    def test_doctor_properties(self):
        self.assertEqual(self.a.name, "Adam Novák")
        self.assertEqual(self.a.phone_text, "+420 777 123 456")
        self.assertEqual(self.a.email_text, "adam@email.cz")
        self.assertEqual(self.a.quals_text, "chirurgie")
        self.assertEqual(self.b.quals_text, "-")
        self.assertEqual(self.a.max_hours_text, "bez maxima")
        self.assertEqual(self.a.min_hours, 24)
    def test_availability_and_days_off(self):
        set_availability(self.p, self.a.id, {0, 1, 2, 3, 4}, set(range(7)))
        self.assertTrue(self.a.is_available(date(2026, 1, 5), DAY))
        self.assertFalse(self.a.is_available(date(2026, 1, 10), DAY))
        self.assertTrue(self.a.is_available(date(2026, 1, 5), NIGHT))
        add_test_day_off(self.p, self.a.id, date(2026, 1, 6), date(2026, 1, 7), DAY)
        self.assertFalse(self.a.is_available(date(2026, 1, 6), DAY))
        self.assertTrue(self.a.is_available(date(2026, 1, 6), NIGHT))
        with self.assertRaises(ValueError):
            set_availability(self.p, self.a.id, set(), set())
        with self.assertRaises(ValueError):
            add_test_day_off(self.p, self.a.id, date(2026, 1, 10), date(2026, 1, 9), None)
    def test_build_configuration_and_rules(self):
        self.p.staffing = {
            "DENNI": {"vsedni": 2, "vikend": 1},
            "NOCNI": {"vsedni": 1, "vikend": 2},
        }
        self.p.max_per_day = 1
        self.p.after_night = True
        set_availability(self.p, self.a.id, set(range(7)), set())
        add_test_day_off(self.p, self.a.id, date(2026, 1, 6), date(2026, 1, 6), None)
        self.p.shift_counts.append({"doktor": self.a.id, "druh": "max", "cislo": 3, "oblast": "tyden", "typ": "vse"})
        self.p.series.append({"doktor": self.b.id, "druh": "max_noci", "cislo": 1})
        self.p.pairs.append({"doktor1": self.a.id, "doktor2": self.b.id, "druh": "nesmi_spolu"})
        self.p.pairs.append({"doktor1": self.b.id, "doktor2": self.c.id, "druh": "spolu_jen", "dny": "vikend"})
        self.p.companions.append({"doktor": self.c.id, "spolecnici": [self.a.id]})
        self.p.requirements.append({"smena": "DENNI", "dny": "vsedni", "kvalifikace": "chirurgie", "minimum": 1})
        self.p.preferences.append({"doktor": self.b.id, "smena": "NOCNI", "dny": "vse"})
        self.p.processes = 3
        k = self.p.build_config(date(2026, 1, 5), 7, [self.a.id, self.b.id, self.c.id])
        self.assertEqual(k.doctor_list, ["Adam Novák", "Barbora Svobodová", "Cyril Dvořák"])
        self.assertEqual(k.day_count, 7)
        self.assertEqual(k.shift_counts[0], [2, 1])
        self.assertEqual(k.shift_counts[5], [1, 2])
        self.assertEqual(k.settings, {"procesy": 3})
        types = [p.type_value for p in k.rules]
        for expected in ("max_denne", "po_noci", "pocet", "serie", "nesmi_spolu",
                         "spolu_jen", "spolecnik", "preference"):
            self.assertIn(expected, types)
        forbidden_ranges = [p for p in k.rules if p.type_value == "zakaz_smena" and p.data_values["doctor"] == 0]
        self.assertTrue(any(p.data_values["shift"] == NIGHT and p.data_values["days"] == set(range(7)) for p in forbidden_ranges))
        self.assertTrue(any(p.data_values["shift"] == DAY and p.data_values["days"] == {1} for p in forbidden_ranges))
        self.assertEqual(len(k.requirements), 1)
        self.assertEqual(k.requirements[0]["smena"], DAY)
        self.assertEqual(k.requirements[0]["dny"], {0, 1, 2, 3, 4})
        together_only = [p for p in k.rules if p.type_value == "spolu_jen"][0]
        self.assertEqual(together_only.data_values["days"], {5, 6})
    def test_subset_selection_and_ignoring_rules(self):
        self.p.shift_counts.append({"doktor": self.c.id, "druh": "min", "cislo": 2, "oblast": "tyden", "typ": "vse"})
        self.p.pairs.append({"doktor1": self.a.id, "doktor2": self.c.id, "druh": "nesmi_spolu"})
        self.p.companions.append({"doktor": self.c.id, "spolecnici": [self.a.id]})
        k = self.p.build_config(date(2026, 1, 5), 2, [self.a.id, self.b.id])
        self.assertEqual(k.doctor_list, ["Adam Novák", "Barbora Svobodová"])
        types = [p.type_value for p in k.rules]
        self.assertNotIn("pocet", types)
        self.assertNotIn("nesmi_spolu", types)
        self.assertNotIn("spolecnik", types)
        with self.assertRaises(ValueError):
            self.p.build_config(date(2026, 1, 5), 2, [])
        with self.assertRaises(ValueError):
            self.p.build_config(date(2026, 1, 5), 2, [999])
        with self.assertRaises(ValueError):
            self.p.build_config(date(2026, 1, 5), 0, [self.a.id])
    def test_required_count(self):
        self.assertEqual(self.p.required_for(date(2026, 1, 5), DAY), 1)
        self.assertEqual(self.p.required_for(date(2026, 1, 10), NIGHT), 1)
        self.p.staffing["DENNI"]["vikend"] = 3
        self.assertEqual(self.p.required_for(date(2026, 1, 10), DAY), 3)
        self.assertEqual(self.p.required_for(date(2026, 1, 9), DAY), 1)
    def _create_schedule(self, start=date(2026, 1, 5), day_count=2):
        self.p.staffing = {
            "DENNI": {"vsedni": 1, "vikend": 1},
            "NOCNI": {"vsedni": 1, "vikend": 1},
        }
        set_availability(self.p, self.a.id, {0, 1, 2, 3, 4, 5, 6}, set())
        ids = [self.a.id, self.b.id, self.c.id]
        k = self.p.build_config(start, day_count, ids)
        prepare_candidates(k)
        result_values = find_all_schedules(k, limit=1)
        self.assertEqual(len(result_values), 1)
        return self.p.add_result(start, day_count, ids, result_values[0])
    def test_generated_schedule_is_valid(self):
        schedule = self._create_schedule()
        self.assertTrue(schedule.is_valid)
        self.assertEqual(schedule.problems, [])
        self.assertIn("Rozpis č. 1", schedule.name)
        self.assertEqual(len(schedule.teams), 4)
        text = schedule_table(self.p, schedule)
        self.assertIn("Stav: v pořádku", text)
        self.assertIn("Adam Novák", text)
    def test_schedule_edit_and_validate(self):
        schedule = self._create_schedule()
        schedule.teams[0] = []
        problems = self.p.check_schedule(schedule)
        self.assertTrue(any("chybí 1 lékař" in p for p in problems))
        self.assertFalse(schedule.is_valid)
        schedule.teams[0] = [self.a.id]
        schedule.teams[1] = [self.b.id, self.c.id]
        problems = self.p.check_schedule(schedule)
        self.assertTrue(any("příliš mnoho" in p for p in problems))
        k = self.p.build_config(schedule.start, schedule.day_count, schedule.selected_ids)
        prepare_candidates(k)
        result_value = find_all_schedules(k, limit=1)[0]
        schedule.teams = [[self.p.doctors[i].id for i in team] for team in result_value]
        self.assertEqual(self.p.check_schedule(schedule), [])
        self.assertTrue(schedule.is_valid)
    def test_validate_schedule_after_rule_change(self):
        schedule = self._create_schedule()
        first_doctor = schedule.teams[0][0]
        self.p.shift_counts.append({"doktor": first_doctor, "druh": "max", "cislo": 0, "oblast": "celkem", "typ": "vse"})
        problems = self.p.check_schedule(schedule)
        self.assertTrue(any("maximum je 0" in p for p in problems), problems)
        self.assertFalse(schedule.is_valid)
    def test_diagnostics_r5x(self):
        p = Project("R5X")
        doctors = [add_test_doctor(p, j, "Test", "777 111 222", "%s@test.cz" % j.lower())
                   for j in ("Adam", "Barbora", "Cyril", "David", "Eva", "Filip")]
        p.staffing = {"DENNI": {"vsedni": 2, "vikend": 2}, "NOCNI": {"vsedni": 2, "vikend": 2}}
        for d in doctors[:4]:
            set_availability(p, d.id, {0, 1, 2, 3, 5, 6}, {0, 1, 2, 3, 5, 6})
        k = p.build_config(date(2026, 1, 5), 7, [d.id for d in doctors])
        prepare_candidates(k)
        problems = diagnose(k)
        self.assertTrue(any("Den 5" in x and "pátek" in x for x in problems), problems)
        self.assertTrue(any("chybí 2 lékaři" in x and "Eva Test" in x and "Filip Test" in x for x in problems), problems)
        self.assertFalse(any("Den 6" in x or "Den 7" in x for x in problems), problems)
    def test_diagnostics_missing_shift(self):
        p = Project("Nedostatek")
        a = add_test_doctor(p, "Adam", "Novák", "777 111 222", "adam@test.cz")
        b = add_test_doctor(p, "Barbora", "Nováková", "777 111 333", "barbora@test.cz")
        set_availability(p, a.id, {0, 1, 2, 3, 4, 5, 6}, set())
        set_availability(p, b.id, {0, 1, 2, 3, 4, 5, 6}, set())
        k = p.build_config(date(2026, 1, 5), 1, [a.id, b.id])
        prepare_candidates(k)
        problems = diagnose(k)
        self.assertTrue(any("noční" in x and "chybí 1 lékař" in x for x in problems), problems)
    def test_diagnostics_general(self):
        p = Project("Obecne")
        a = add_test_doctor(p, "Adam", "Novák", "777 111 222", "adam@test.cz")
        b = add_test_doctor(p, "Barbora", "Nováková", "777 111 333", "barbora@test.cz")
        p.shift_counts.append({"doktor": a.id, "druh": "min", "cislo": 10, "oblast": "tyden", "typ": "vse"})
        k = p.build_config(date(2026, 1, 5), 2, [a.id, b.id])
        prepare_candidates(k)
        problems = diagnose(k)
        self.assertTrue(any("kombinaci pravidel" in x for x in problems), problems)
if __name__ == "__main__":
    unittest.main()
