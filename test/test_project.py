"""Testy uživatelského modelu projektu: lékaři, dostupnost, pravidla, rozpisy, JSON."""

import os
import unittest
from datetime import date

from test.helpers import PROJECT_DIR
from test.helpers import create_temp_dir, remove_temp_dir
from src.project import (
    Project, med_parse_date, med_parse_weekdays, med_weekday_text, med_parse_day_range,
    med_parse_qualifications, med_parse_numbers, med_normalize_qualification, med_qualification_catalog_text,
    med_validate_phone, med_validate_email, med_format_date, med_format_period, med_days_text,
    med_safe_filename, med_list_projects, QUALIFICATION_CATALOG,
)
from src.configuration import DAY, NIGHT, med_strip_diacritics, med_doctors_text
from src.solver import med_prepare_candidates, med_find_all_solutions
from src.validation import med_diagnose_coverage
from src.schedule_export import med_format_table


class TestProject(unittest.TestCase):

    def setUp(self):
        self.p = Project("Nemocnice Test")
        self.a = self.p.add_doctor("Adam", "Novák", "+420 777 123 456", "adam@email.cz", "1")
        self.b = self.p.add_doctor("Barbora", "Svobodová", "777 123 456", "barbora@email.cz", [])
        self.c = self.p.add_doctor("Cyril", "Dvořák", "+420 601 222 333", "cyril@email.cz", ["1"])

    # ------------------------------------------------------------------
    # Pomocné parsování
    # ------------------------------------------------------------------

    def test_parse_date(self):
        self.assertEqual(med_parse_date("2026-01-05"), date(2026, 1, 5))
        self.assertEqual(med_parse_date("5.1.2026"), date(2026, 1, 5))
        self.assertEqual(med_parse_date("05.01.2026"), date(2026, 1, 5))
        self.assertEqual(med_parse_date("5/1/2026"), date(2026, 1, 5))
        for bad_items in ("", "abc", "32.1.2026", "2026-13-01"):
            with self.assertRaises(ValueError):
                med_parse_date(bad_items)

    def test_parse_weekdays(self):
        self.assertEqual(med_parse_weekdays("po út st čt pá"), {0, 1, 2, 3, 4})
        self.assertEqual(med_parse_weekdays("1-5"), {0, 1, 2, 3, 4})
        self.assertEqual(med_parse_weekdays("po-pa"), {0, 1, 2, 3, 4})
        self.assertEqual(med_parse_weekdays("vse"), set(range(7)))
        self.assertEqual(med_parse_weekdays("všechny"), set(range(7)))
        self.assertEqual(med_parse_weekdays("zadne"), set())
        self.assertEqual(med_parse_weekdays("žádné"), set())
        self.assertEqual(med_parse_weekdays("vsedni"), {0, 1, 2, 3, 4})
        self.assertEqual(med_parse_weekdays("víkend"), {5, 6})
        self.assertEqual(med_parse_weekdays("pondělí, středa; pátek"), {0, 2, 4})
        self.assertEqual(med_parse_weekdays("so,ne"), {5, 6})
        self.assertEqual(med_parse_weekdays("1,3,5-7"), {0, 2, 4, 5, 6})
        self.assertEqual(med_parse_weekdays("po-st"), {0, 1, 2})
        for bad_items in ("", "   ", "xyz", "1-8", "so-po", "5-1", "po-"):
            with self.assertRaises(ValueError):
                med_parse_weekdays(bad_items)

    def test_day_text_and_range(self):
        self.assertEqual(med_weekday_text(range(7)), "všechny dny")
        self.assertEqual(med_weekday_text(set()), "žádné dny")
        self.assertEqual(med_weekday_text({0, 1, 2, 3, 4}), "po, út, st, čt, pá")
        self.assertEqual(med_parse_day_range(""), "vse")
        self.assertEqual(med_parse_day_range("v"), "vse")
        self.assertEqual(med_parse_day_range("vs"), "vsedni")
        self.assertEqual(med_parse_day_range("všední"), "vsedni")
        self.assertEqual(med_parse_day_range("vi"), "vikend")
        self.assertEqual(med_parse_day_range("víkend"), "vikend")
        with self.assertRaises(ValueError):
            med_parse_day_range("neco")

    def test_more_helpers(self):
        self.assertEqual(med_parse_qualifications("1,2;1"), ["chirurgie", "intenzivní medicína"])
        self.assertEqual(med_parse_qualifications("1-3"), ["chirurgie", "intenzivní medicína", "anesteziologie"])
        self.assertEqual(med_parse_qualifications(""), [])
        self.assertEqual(med_parse_qualifications("-"), [])
        self.assertEqual(med_parse_qualifications(["chirurgie", "anesteziologie"]), ["chirurgie", "anesteziologie"])
        self.assertEqual(med_parse_qualifications([]), [])
        # Volný text kvalifikací není povolený.
        for bad_items in ("chirurgie", "nesmysl", "1,nesmysl", "11", "0", "1-11"):
            with self.assertRaises(ValueError):
                med_parse_qualifications(bad_items)
        with self.assertRaises(ValueError):
            med_parse_qualifications(["vymyšlená kvalifikace"])
        self.assertEqual(med_normalize_qualification("intenzivni_medicina"), "intenzivní medicína")
        self.assertEqual(med_normalize_qualification("chirurgie"), "chirurgie")
        self.assertEqual(med_normalize_qualification("Chirurgie"), "chirurgie")
        with self.assertRaises(ValueError):
            med_normalize_qualification("nesmysl")
        self.assertIn("1) chirurgie", med_qualification_catalog_text())
        self.assertIn("2) intenzivní medicína", med_qualification_catalog_text())
        self.assertGreaterEqual(len(QUALIFICATION_CATALOG), 8)
        self.assertEqual(med_parse_numbers("1,3-4", 5), [0, 2, 3])
        self.assertEqual(med_parse_numbers("", 3, default_all=True), [0, 1, 2])
        with self.assertRaises(ValueError):
            med_parse_numbers("", 3, default_all=False)
        with self.assertRaises(ValueError):
            med_parse_numbers("6", 5)
        # Telefon a e-mail zvlášť, s validací.
        self.assertEqual(med_validate_phone(" +420 777 123 456 "), "+420 777 123 456")
        self.assertEqual(med_validate_phone("777-123-456"), "777-123-456")
        self.assertEqual(med_validate_email(" adam@email.cz "), "adam@email.cz")
        for invalid_phone in ("", "abc", "123", "12345678901234567", "777@email.cz"):
            with self.assertRaises(ValueError):
                med_validate_phone(invalid_phone)
        for invalid_email in ("", "adam", "adam@", "@email.cz", "adam@email", "adam@email.c z"):
            with self.assertRaises(ValueError):
                med_validate_email(invalid_email)
        self.assertEqual(med_format_date(date(2026, 1, 5)), "05.01.2026")
        self.assertEqual(med_format_period(date(2026, 1, 5), 7), "05.01.2026 – 11.01.2026")
        self.assertEqual(med_format_period(date(2026, 1, 5), 1), "05.01.2026")
        self.assertEqual(med_days_text(1), "1 den")
        self.assertEqual(med_days_text(2), "2 dny")
        self.assertEqual(med_days_text(5), "5 dní")
        self.assertEqual(med_safe_filename("Moje nemocnice 2026!"), "Moje_nemocnice_2026")
        self.assertEqual(med_safe_filename("///"), "projekt")
        self.assertEqual(med_doctors_text(1), "1 lékař")
        self.assertEqual(med_doctors_text(3), "3 lékaři")
        self.assertEqual(med_doctors_text(5), "5 lékařů")

    # ------------------------------------------------------------------
    # Lékaři
    # ------------------------------------------------------------------

    def test_add_doctors(self):
        self.assertEqual([d.id for d in self.p.doctors], [1, 2, 3])
        self.assertEqual(self.a.name, "Adam Novák")
        self.assertEqual(self.a.phone, "+420 777 123 456")
        self.assertEqual(self.a.email, "adam@email.cz")
        self.assertEqual(self.a.phone_text, "+420 777 123 456")
        self.assertEqual(self.a.email_text, "adam@email.cz")
        self.assertEqual(self.a.qualifications, ["chirurgie"])
        self.assertEqual(self.b.qualifications, [])
        self.assertEqual(self.b.qualifications_text, "-")
        self.assertEqual(self.b.phone, "777 123 456")
        self.assertEqual(self.b.email, "barbora@email.cz")
        self.assertEqual(self.a.availability, [set(range(7)), set(range(7))])
        self.assertIn("denní: všechny dny", self.a.availability_description())
        self.assertNotIn("instagram", (self.a.phone + self.a.email).lower())

    def test_duplicate_name_and_invalid_phone_email(self):
        with self.assertRaises(ValueError):
            self.p.add_doctor("Adam", "Novák", "777 111 222", "jiny@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.add_doctor("adam", "novak", "777 111 222", "jiny@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.add_doctor("", "Něco", "777 111 222", "jiny@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.add_doctor("Něco", "   ", "777 111 222", "jiny@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.add_doctor("Nový", "Lékař", "", "novy@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.add_doctor("Nový", "Lékař", "abc", "novy@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.add_doctor("Nový", "Lékař", "777 111 222", "nesmysl", "")
        with self.assertRaises(ValueError):
            self.p.add_doctor("Nový", "Lékař", "777 111 222", "novy@email.cz", "chirurgie")

    def test_edit_doctor(self):
        self.p.update_doctor(
            self.a.id, first_name="Adam", last_name="Novák-Hořejší",
            phone="+420 111 222 333", email="novy@email.cz", qualifications="2,3")
        self.assertEqual(self.a.name, "Adam Novák-Hořejší")
        self.assertEqual(self.a.phone, "+420 111 222 333")
        self.assertEqual(self.a.email, "novy@email.cz")
        self.assertEqual(self.a.qualifications, ["intenzivní medicína", "anesteziologie"])
        self.p.update_doctor(self.a.id, qualifications=[])
        self.assertEqual(self.a.qualifications, [])
        self.p.update_doctor(self.a.id, qualifications=["chirurgie", "kardiologie"])
        self.assertEqual(self.a.qualifications, ["chirurgie", "kardiologie"])
        with self.assertRaises(ValueError):
            self.p.update_doctor(self.a.id, first_name="Barbora", last_name="Svobodová")
        with self.assertRaises(ValueError):
            self.p.update_doctor(self.a.id, email="nesmysl")
        with self.assertRaises(ValueError):
            self.p.update_doctor(self.a.id, phone="abc")
        with self.assertRaises(ValueError):
            self.p.update_doctor(self.a.id, qualifications="neco")
        with self.assertRaises(ValueError):
            self.p.update_doctor(999, first_name="X", last_name="Y")

    def test_availability_and_days_off(self):
        self.p.set_doctor_availability(self.a.id, DAY, {0, 1, 2, 3, 4})
        self.p.set_doctor_availability(self.a.id, NIGHT, set())
        self.assertTrue(self.a.is_available(date(2026, 1, 5), DAY))   # pondělí
        self.assertFalse(self.a.is_available(date(2026, 1, 10), DAY))  # sobota
        self.assertFalse(self.a.is_available(date(2026, 1, 5), NIGHT))
        self.p.add_day_off(self.a.id, date(2026, 1, 6), date(2026, 1, 7), DAY)
        self.assertFalse(self.a.is_available(date(2026, 1, 6), DAY))
        self.assertFalse(self.a.is_available(date(2026, 1, 7), DAY))
        # Volno jen na denní směnu neovlivní noční dostupnost.
        self.p.set_doctor_availability(self.a.id, NIGHT, set(range(7)))
        self.assertTrue(self.a.is_available(date(2026, 1, 6), NIGHT))
        self.assertIn("volno:", self.a.availability_description())
        self.p.add_day_off(self.a.id, date(2026, 1, 12), date(2026, 1, 12), None)
        self.assertFalse(self.a.is_available(date(2026, 1, 12), NIGHT))
        with self.assertRaises(ValueError):
            self.p.add_day_off(self.a.id, date(2026, 1, 10), date(2026, 1, 9), None)
        with self.assertRaises(ValueError):
            self.p.add_day_off(self.a.id, date(2026, 1, 10), date(2026, 1, 11), 5)
        self.assertEqual(len(self.a.days_off), 2)
        deleted = self.p.delete_day_off(self.a.id, 1)
        self.assertEqual(deleted["od"], date(2026, 1, 6))
        self.assertEqual(len(self.a.days_off), 1)
        with self.assertRaises(ValueError):
            self.p.delete_day_off(self.a.id, 5)
        # Lékař nesmí mít zakázané obě směny úplně (nemohl by nikdy pracovat).
        with self.assertRaises(ValueError):
            self.p.set_availability(self.a.id, set(), set())
        self.p.set_availability(self.a.id, {0, 2, 4}, set())
        self.assertEqual(self.a.availability[DAY], {0, 2, 4})
        self.assertEqual(self.a.availability[NIGHT], set())
        with self.assertRaises(ValueError):
            self.p.set_doctor_availability(self.a.id, DAY, set())  # obě prázdné -> chyba

    def test_delete_doctor_and_rules(self):
        self.p.shift_counts.append({"doktor": self.a.id, "druh": "max", "cislo": 3, "oblast": "tyden", "typ": "vse"})
        self.p.series.append({"doktor": self.a.id, "druh": "max_noci", "cislo": 1})
        self.p.pairs.append({"doktor1": self.a.id, "doktor2": self.b.id, "druh": "nesmi_spolu"})
        self.p.companions.append({"doktor": self.b.id, "spolecnici": [self.a.id, self.c.id]})
        self.p.preferences.append({"doktor": self.a.id, "smena": "NOCNI", "dny": "vse"})
        deleted = self.p.delete_doctor(self.a.id)
        self.assertEqual(deleted, 4)  # pocty, serie, dvojice, preference; spolecnik zustava s C
        self.assertNotIn(self.a, self.p.doctors)
        self.assertEqual(self.p.shift_counts, [])
        self.assertEqual(self.p.series, [])
        self.assertEqual(self.p.pairs, [])
        self.assertEqual(self.p.preferences, [])
        self.assertEqual(self.p.companions, [{"doktor": self.b.id, "spolecnici": [self.c.id]}])
        self.p.delete_doctor(self.c.id)
        self.assertEqual(self.p.companions, [])
        with self.assertRaises(ValueError):
            self.p.delete_doctor(999)

    def test_cannot_delete_doctor_in_schedule(self):
        schedule = self.p.add_schedule(
            date(2026, 1, 5), 1, [self.a.id, self.b.id],
            [[self.a.id], [self.b.id]], name="Testovací",
        )
        self.assertIsNotNone(schedule)
        with self.assertRaises(ValueError) as context:
            self.p.delete_doctor(self.a.id)
        self.assertIn("rozpisu", str(context.exception))

    # ------------------------------------------------------------------
    # Konfigurace pro hledač
    # ------------------------------------------------------------------

    def test_build_configuration_and_rules(self):
        self.p.staffing = {
            "DENNI": {"vsedni": 2, "vikend": 1},
            "NOCNI": {"vsedni": 1, "vikend": 2},
        }
        self.p.max_per_day = 1
        self.p.ban_day_after_night = True
        self.p.set_doctor_availability(self.a.id, NIGHT, set())
        self.p.add_day_off(self.a.id, date(2026, 1, 6), date(2026, 1, 6), None)
        self.p.shift_counts.append({"doktor": self.a.id, "druh": "max", "cislo": 3, "oblast": "tyden", "typ": "vse"})
        self.p.series.append({"doktor": self.b.id, "druh": "max_noci", "cislo": 1})
        self.p.pairs.append({"doktor1": self.a.id, "doktor2": self.b.id, "druh": "nesmi_spolu"})
        self.p.pairs.append({"doktor1": self.b.id, "doktor2": self.c.id, "druh": "spolu_jen", "dny": "vikend"})
        self.p.companions.append({"doktor": self.c.id, "spolecnici": [self.a.id]})
        self.p.requirements.append({"smena": "DENNI", "dny": "vsedni", "kvalifikace": "chirurgie", "minimum": 1})
        self.p.preferences.append({"doktor": self.b.id, "smena": "NOCNI", "dny": "vse"})
        self.p.processes = 3
        k = self.p.build_configuration(date(2026, 1, 5), 7, [self.a.id, self.b.id, self.c.id])
        self.assertEqual(k.doctor_list, ["Adam Novák", "Barbora Svobodová", "Cyril Dvořák"])
        self.assertEqual(k.number_of_days, 7)
        self.assertEqual(k.shift_counts[0], [2, 1])   # pondělí
        self.assertEqual(k.shift_counts[5], [1, 2])   # sobota
        self.assertEqual(k.settings, {"procesy": 3})
        types = [p.type_value for p in k.rules]
        self.assertIn("max_denne", types)
        self.assertIn("po_noci", types)
        self.assertIn("pocet", types)
        self.assertIn("serie", types)
        self.assertIn("nesmi_spolu", types)
        self.assertIn("spolu_jen", types)
        self.assertIn("spolecnik", types)
        self.assertIn("preference", types)
        # Dostupnost Adama: zákaz nočních všech 7 dní + úterý 6. 1. (den 1) úplně.
        forbidden_ranges = [p for p in k.rules if p.type_value == "zakaz_smena" and p.data_values["doctor"] == 0]
        self.assertEqual(len(forbidden_ranges), 2)
        self.assertTrue(any(p.data_values["shift"] == NIGHT and p.data_values["days"] == set(range(7)) for p in forbidden_ranges))
        self.assertTrue(any(p.data_values["shift"] == DAY and p.data_values["days"] == {1} for p in forbidden_ranges))
        self.assertEqual(len(k.requirements), 1)
        self.assertEqual(k.requirements[0]["smena"], DAY)
        self.assertEqual(k.requirements[0]["dny"], {0, 1, 2, 3, 4})
        self.assertEqual(k.requirements[0]["kvalifikace"], "chirurgie")
        self.assertEqual(k.requirements[0]["minimum"], 1)
        together_only = [p for p in k.rules if p.type_value == "spolu_jen"][0]
        self.assertEqual(together_only.data_values["days"], {5, 6})
        preferences = [p for p in k.rules if p.type_value == "preference"][0]
        self.assertEqual(preferences.data_values["days"], set(range(7)))

    def test_subset_selection_and_ignoring_rules(self):
        self.p.shift_counts.append({"doktor": self.c.id, "druh": "min", "cislo": 2, "oblast": "tyden", "typ": "vse"})
        self.p.pairs.append({"doktor1": self.a.id, "doktor2": self.c.id, "druh": "nesmi_spolu"})
        self.p.companions.append({"doktor": self.c.id, "spolecnici": [self.a.id]})
        k = self.p.build_configuration(date(2026, 1, 5), 2, [self.a.id, self.b.id])
        self.assertEqual(k.doctor_list, ["Adam Novák", "Barbora Svobodová"])
        types = [p.type_value for p in k.rules]
        self.assertNotIn("pocet", types)
        self.assertNotIn("nesmi_spolu", types)
        self.assertNotIn("spolecnik", types)
        with self.assertRaises(ValueError):
            self.p.build_configuration(date(2026, 1, 5), 2, [])
        with self.assertRaises(ValueError):
            self.p.build_configuration(date(2026, 1, 5), 2, [999])
        with self.assertRaises(ValueError):
            self.p.build_configuration(date(2026, 1, 5), 0, [self.a.id])

    def test_required_count(self):
        self.assertEqual(self.p.required_count_for(date(2026, 1, 5), DAY), 1)
        self.assertEqual(self.p.required_count_for(date(2026, 1, 10), NIGHT), 1)
        self.p.staffing["DENNI"]["vikend"] = 3
        self.assertEqual(self.p.required_count_for(date(2026, 1, 10), DAY), 3)
        self.assertEqual(self.p.required_count_for(date(2026, 1, 9), DAY), 1)

    # ------------------------------------------------------------------
    # Rozpisy, validace, diagnostika
    # ------------------------------------------------------------------

    def _create_schedule(self, start=date(2026, 1, 5), day_count=2):
        self.p.staffing = {
            "DENNI": {"vsedni": 1, "vikend": 1},
            "NOCNI": {"vsedni": 1, "vikend": 1},
        }
        self.p.set_doctor_availability(self.a.id, NIGHT, set())
        ids = [self.a.id, self.b.id, self.c.id]
        k = self.p.build_configuration(start, day_count, ids)
        med_prepare_candidates(k)
        result_values = med_find_all_solutions(k, limit=1)
        self.assertEqual(len(result_values), 1)
        return self.p.add_schedule_from_result(start, day_count, ids, result_values[0])

    def test_generated_schedule_is_valid(self):
        schedule = self._create_schedule()
        self.assertTrue(schedule.is_valid)
        self.assertEqual(schedule.problems, [])
        self.assertEqual(schedule.source, "vygenerováno")
        self.assertIn("Rozpis č. 1", schedule.name)
        self.assertEqual(len(schedule.teams), 4)
        text = med_format_table(self.p, schedule)
        self.assertIn("Stav: v pořádku", text)
        self.assertIn("05.01.2026", text)
        self.assertIn("Adam Novák", text)

    def test_manual_edit_and_validate_schedule(self):
        schedule = self._create_schedule()
        # Odebrání lékaře z první směny -> chybí lékař.
        schedule.teams[0] = []
        problems = self.p.med_validate_schedule(schedule)
        self.assertTrue(any("chybí 1 lékař" in p for p in problems))
        self.assertFalse(schedule.is_valid)
        self.assertIn("CHYBÍ", med_format_table(self.p, schedule))
        # Přidání lékaře na plnou směnu -> příliš mnoho.
        schedule.teams[0] = [self.a.id]
        original_second = schedule.teams[1][0]
        if original_second == self.b.id:
            schedule.teams[1] = [self.b.id, self.c.id]
        else:
            schedule.teams[1] = [self.c.id, self.b.id]
        problems = self.p.med_validate_schedule(schedule)
        self.assertTrue(any("příliš mnoho" in p for p in problems))
        # Obnovení platného stavu.
        k = self.p.build_configuration(schedule.start, schedule.number_of_days, schedule.selected_ids)
        med_prepare_candidates(k)
        result_value = med_find_all_solutions(k, limit=1)[0]
        schedule.teams = [[self.p.doctors[i].id for i in team] for team in result_value]
        self.assertEqual(self.p.med_validate_schedule(schedule), [])
        self.assertTrue(schedule.is_valid)

    def test_validate_schedule_after_rule_change(self):
        schedule = self._create_schedule()
        self.assertTrue(schedule.is_valid)
        # Přidáme pravidlo, které aktuální rozpis porušuje: lékař z první směny nesmí mít žádnou službu.
        first_doctor = schedule.teams[0][0]
        self.p.shift_counts.append({"doktor": first_doctor, "druh": "max", "cislo": 0, "oblast": "celkem", "typ": "vse"})
        problems = self.p.med_validate_schedule(schedule)
        self.assertTrue(any("maximum je 0" in p for p in problems), problems)
        self.assertFalse(schedule.is_valid)

    def test_delete_schedule(self):
        schedule = self._create_schedule()
        self.p.delete_schedule(schedule.id)
        self.assertEqual(self.p.schedules, [])
        with self.assertRaises(ValueError):
            self.p.delete_schedule(999)

    def test_diagnostics_r5x(self):
        p = Project("R5X")
        doctors = [p.add_doctor(j, "Test", "777 111 222", "%s@test.cz" % j.lower())
                   for j in ("Adam", "Barbora", "Cyril", "David", "Eva", "Filip")]
        p.staffing = {"DENNI": {"vsedni": 2, "vikend": 2}, "NOCNI": {"vsedni": 2, "vikend": 2}}
        for d in doctors[:4]:
            p.set_doctor_availability(d.id, DAY, {0, 1, 2, 3, 5, 6})  # bez pátku
            p.set_doctor_availability(d.id, NIGHT, {0, 1, 2, 3, 5, 6})
        k = p.build_configuration(date(2026, 1, 5), 7, [d.id for d in doctors])
        med_prepare_candidates(k)
        problems = med_diagnose_coverage(k)
        self.assertTrue(any("Den 5" in x and "pátek" in x for x in problems), problems)
        self.assertTrue(any("chybí 2 lékaři" in x and "Eva Test" in x and "Filip Test" in x for x in problems), problems)
        self.assertFalse(any("Den 6" in x or "Den 7" in x for x in problems), problems)

    def test_diagnostics_missing_shift(self):
        p = Project("Nedostatek")
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        b = p.add_doctor("Barbora", "Nováková", "777 111 333", "barbora@test.cz")
        p.set_doctor_availability(a.id, NIGHT, set())  # Adam nemůže na noc
        p.set_doctor_availability(b.id, NIGHT, set())  # ani Barbora
        k = p.build_configuration(date(2026, 1, 5), 1, [a.id, b.id])
        med_prepare_candidates(k)
        problems = med_diagnose_coverage(k)
        self.assertTrue(any("noční" in x and "chybí 1 lékař" in x for x in problems), problems)

    def test_diagnostics_general(self):
        p = Project("Obecne")
        a = p.add_doctor("Adam", "Novák", "777 111 222", "adam@test.cz")
        b = p.add_doctor("Barbora", "Nováková", "777 111 333", "barbora@test.cz")
        # Každý den 2 služby (denní+noční) po jednom, oba mohou všude, ale max. služeb
        # na den 1 a týdenní minimum 10 pro Adama -> nejde splnit, žádná směna ale není prázdná.
        p.shift_counts.append({"doktor": a.id, "druh": "min", "cislo": 10, "oblast": "tyden", "typ": "vse"})
        k = p.build_configuration(date(2026, 1, 5), 2, [a.id, b.id])
        med_prepare_candidates(k)
        problems = med_diagnose_coverage(k)
        self.assertTrue(any("kombinaci pravidel" in x for x in problems), problems)

    # ------------------------------------------------------------------
    # JSON
    # ------------------------------------------------------------------

    def test_json_roundtrip(self):
        # Nejprve vytvoříme platný rozpis (id 1), potom přidáme různá pravidla a data
        # a ověříme, že se celý projekt věrně uloží a načte.
        schedule = self._create_schedule()
        self.p.staffing["DENNI"]["vsedni"] = 2
        self.p.ban_day_after_night = False
        self.p.processes = 4
        self.p.set_doctor_availability(self.a.id, NIGHT, {0, 2})
        self.p.add_day_off(self.a.id, date(2026, 1, 6), date(2026, 1, 8), None)
        self.p.shift_counts.append({"doktor": self.a.id, "druh": "max", "cislo": 4, "oblast": "tyden", "typ": "DENNI"})
        self.p.series.append({"doktor": self.b.id, "druh": "max_dni", "cislo": 3})
        self.p.pairs.append({"doktor1": self.a.id, "doktor2": self.b.id, "druh": "spolu_jen", "dny": "vikend"})
        self.p.companions.append({"doktor": self.c.id, "spolecnici": [self.a.id, self.b.id]})
        self.p.requirements.append({"smena": "DENNI", "dny": "vsedni", "kvalifikace": "chirurgie", "minimum": 1})
        self.p.preferences.append({"doktor": self.b.id, "smena": "NOCNI", "dny": "vse"})
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        path_value = os.path.join(tmp, "project.json")
        self.p.save_action(path_value)
        loaded = Project.load_action(path_value)
        self.assertEqual(loaded.to_dict(), self.p.to_dict())
        self.assertEqual(loaded.name, "Nemocnice Test")
        self.assertEqual(len(loaded.doctors), 3)
        self.assertEqual(loaded.doctors[0].phone, "+420 777 123 456")
        self.assertEqual(loaded.doctors[0].email, "adam@email.cz")
        self.assertEqual(loaded.doctors[0].qualifications, ["chirurgie"])
        self.assertEqual(loaded.doctors[0].days_off[0]["od"], date(2026, 1, 6))
        self.assertEqual(loaded.schedules[0].teams, schedule.teams)
        self.assertEqual(loaded.schedules[0].start, date(2026, 1, 5))
        self.assertEqual(med_list_projects(tmp), [path_value])
        # Poškozený a neexistující soubor
        with self.assertRaises(ValueError):
            Project.load_action(os.path.join(tmp, "neexistuje.json"))
        with open(os.path.join(tmp, "rozbity.json"), "w", encoding="utf-8") as f:
            f.write("{tohle neni json")
        with self.assertRaises(ValueError):
            Project.load_action(os.path.join(tmp, "rozbity.json"))
        with open(os.path.join(tmp, "spatny.json"), "w", encoding="utf-8") as f:
            f.write('{"doktori": "neco"}')
        with self.assertRaises(ValueError):
            Project.load_action(os.path.join(tmp, "spatny.json"))

    def test_new_id_after_load(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        path_value = os.path.join(tmp, "p.json")
        self.p.save_action(path_value)
        loaded = Project.load_action(path_value)
        new_value = loaded.add_doctor("David", "Nový", "777 000 111", "david@email.cz")
        self.assertEqual(new_value.id, 4)
        self.assertEqual(loaded.next_doctor_id, 5)

    def test_data_folder_has_no_samples(self):
        data_dir = os.path.join(PROJECT_DIR, "data")
        if os.path.isdir(data_dir):
            txt = [n for n in os.listdir(data_dir) if n.lower().endswith(".txt")]
            self.assertEqual(txt, [], "V data/ nemaji byt predvyplnene ukazkove konfigurace.")
            for name in ("VO1.txt", "VT2.txt", "VU3.txt", "O4V.txt", "R5X.txt"):
                self.assertFalse(os.path.exists(os.path.join(data_dir, name)))


if __name__ == "__main__":
    unittest.main()
