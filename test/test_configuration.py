"""Testy načítání a kontroly konfigurace.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import unittest

from test.helpers import load_fixture, load_from_text, fixture_path
from src.configuration import (
    ConfigurationError, med_load_configuration, med_load_day_expression, med_parse_mode, med_strip_diacritics
)

BASE_CONFIGURATION = """obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
"""


class TestConfiguration(unittest.TestCase):

    def test_all_sample_configurations_load(self):
        for name, number_of_doctors, number_of_days in [
            ("VO1.txt", 2, 2), ("VT2.txt", 5, 7), ("VU3.txt", 8, 7),
            ("O4V.txt", 10, 28), ("R5X.txt", 6, 7), ("SAMPLE.txt", 6, 7),
        ]:
            k = load_fixture(name)
            self.assertEqual(len(k.doctor_list), number_of_doctors, name)
            self.assertEqual(k.number_of_days, number_of_days, name)
            self.assertEqual(len(k.candidates), 2 * number_of_days, name)
            # Každá sestava musí být setříděná a bez duplicit.
            for teams in k.candidates:
                for team in teams:
                    self.assertEqual(list(team), sorted(team))
                    self.assertEqual(len(set(team)), len(team))

    def test_sample_settings(self):
        self.assertEqual(load_fixture("VU3.txt").settings["rezim"], ("LIMIT", 10))
        self.assertEqual(load_fixture("VU3.txt").settings["procesy"], 4)
        self.assertEqual(load_fixture("O4V.txt").settings["rezim"], ("LIMIT", 1))
        self.assertEqual(load_fixture("SAMPLE.txt").settings["max_ulozit"], 200)
        self.assertEqual(load_fixture("VO1.txt").settings["max_ulozit"], None)

    def test_error_sample_reports_line(self):
        with self.assertRaises(ConfigurationError) as context:
            med_load_configuration(fixture_path("error_sample.txt"))
        text = str(context.exception)
        self.assertIn("řádek 13", text)
        self.assertIn("Petr", text)

    def test_unknown_file(self):
        with self.assertRaises(ConfigurationError):
            med_load_configuration("data/neexistuje.txt")

    def test_comments_and_blank_lines(self):
        k = load_from_text("# komentar\n\n" + BASE_CONFIGURATION + "\n   # dalsi komentar\n")
        self.assertEqual(k.doctor_list, ["Adam", "Barbora"])
        self.assertEqual(k.number_of_days, 2)

    def test_requirement_can_precede_qualification(self):
        text = """obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pozadavek DENNI vse chirurgie min 1
kvalifikace Adam chirurgie
"""
        k = load_from_text(text)
        self.assertIn("chirurgie", k.qualifications[0])
        self.assertEqual(k.candidates[0], [(0,)])

    def test_line_order_doctors_can_be_at_end(self):
        text = """obdobi 2026-01-05 1
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo zakaz Adam pondeli
lekar Adam
lekar Barbora
"""
        k = load_from_text(text)
        self.assertEqual(k.doctor_list, ["Adam", "Barbora"])
        self.assertEqual(k.rules[0].type_value, "zakaz")

    def test_missing_period(self):
        with self.assertRaises(ConfigurationError):
            load_from_text("lekar Adam\n")

    def test_missing_doctor(self):
        with self.assertRaises(ConfigurationError):
            load_from_text("obdobi 2026-01-05 1\n")

    def test_unknown_command(self):
        with self.assertRaises(ConfigurationError) as k:
            load_from_text(BASE_CONFIGURATION + "blbost 1\n")
        self.assertIn("Neznámý příkaz", str(k.exception))

    def test_duplicate_doctor(self):
        with self.assertRaises(ConfigurationError):
            load_from_text(BASE_CONFIGURATION + "lekar Adam\n")

    def test_unknown_doctor_in_rule(self):
        with self.assertRaises(ConfigurationError):
            load_from_text(BASE_CONFIGURATION + "pravidlo zakaz Petr pondeli\n")

    def test_duplicate_period(self):
        with self.assertRaises(ConfigurationError):
            load_from_text(BASE_CONFIGURATION + "obdobi 2026-01-05 2\n")

    def test_invalid_date(self):
        with self.assertRaises(ConfigurationError):
            load_from_text(BASE_CONFIGURATION.replace("2026-01-05", "05.01.2026"))

    def test_invalid_day_count(self):
        with self.assertRaises(ConfigurationError):
            load_from_text(BASE_CONFIGURATION.replace("2026-01-05 2", "2026-01-05 0"))

    def test_missing_coverage(self):
        with self.assertRaises(ConfigurationError) as k:
            load_from_text("""obdobi 2026-01-05 2
lekar Adam
pokryti DENNI vse 1
""")
        self.assertIn("NOCNI", str(k.exception))

    def test_overlapping_coverage(self):
        with self.assertRaises(ConfigurationError) as k:
            load_from_text("""obdobi 2026-01-05 2
lekar Adam
pokryti DENNI vse 1
pokryti DENNI pondeli 1
pokryti NOCNI vse 1
""")
        self.assertIn("překrývá", str(k.exception))

    def test_too_many_doctors_on_shift(self):
        with self.assertRaises(ConfigurationError):
            load_from_text("""obdobi 2026-01-05 1
lekar Adam
pokryti DENNI vse 2
pokryti NOCNI vse 0
""")

    def test_invalid_shift(self):
        with self.assertRaises(ConfigurationError):
            load_from_text("""obdobi 2026-01-05 1
lekar Adam
pokryti ODPOLEDNI vse 1
pokryti NOCNI vse 1
""")

    def test_unknown_qualification_in_requirement(self):
        with self.assertRaises(ConfigurationError):
            load_from_text(BASE_CONFIGURATION.replace("pravidlo max_denne 1", "pozadavek DENNI vse chirurgie min 1"))

    def test_invalid_rules(self):
        bad_value = [
            "pravidlo max_denne 0",
            "pravidlo max_denne",
            "pravidlo po_noci_zadna_denni 1",
            "pravidlo zakaz Adam",
            "pravidlo jen_smena Adam ODPOLEDNI",
            "pravidlo zakaz_smena Adam NOCNI",
            "pravidlo pocet Adam min 2 tyden",
            "pravidlo pocet Adam vice 2 tyden vse",
            "pravidlo pocet Adam min 2 mesic vse",
            "pravidlo pocet Adam min 2 tyden odpoledni",
            "pravidlo serie Adam max_dni",
            "pravidlo serie Adam max_hodin 3",
            "dvojice Adam Barbora",
            "dvojice Adam Adam nesmi_spolu",
            "dvojice Adam Barbora spolu_jen",
            "spolecnik Adam Adam",
            "spolecnik Adam Barbora Barbora",
            "preference Adam ODPOLEDNI",
            "preference Petr DENNI",
            "pravidlo neexistuje 1",
        ]
        for line in bad_value:
            with self.subTest(line=line):
                with self.assertRaises(ConfigurationError):
                    load_from_text(BASE_CONFIGURATION + line + "\n")

    def test_mode_and_settings(self):
        text = BASE_CONFIGURATION + "rezim LIMIT 10\nprocesy 3\nmax_ulozit 50\n"
        k = load_from_text(text)
        self.assertEqual(k.settings["rezim"], ("LIMIT", 10))
        self.assertEqual(k.settings["procesy"], 3)
        self.assertEqual(k.settings["max_ulozit"], 50)

    def test_invalid_settings(self):
        for line in [
            "rezim", "rezim NECO", "rezim BEZ 1", "rezim LIMIT 0", "rezim LIMIT x",
            "rezim TIMEOUT 0", "rezim TIMEOUT -1", "rezim TIMEOUT x",
            "procesy 0", "procesy 129", "procesy x",
            "max_ulozit -1", "max_ulozit x",
            "rezim BEZ\nrezim LIMIT 1",
        ]:
            with self.subTest(line=line):
                with self.assertRaises(ConfigurationError):
                    load_from_text(BASE_CONFIGURATION + line + "\n")

    def test_parse_mode(self):
        self.assertEqual(med_parse_mode(["rezim", "BEZ"]), ("BEZ", None))
        self.assertEqual(med_parse_mode(["rezim", "limit", "5"]), ("LIMIT", 5))
        self.assertEqual(med_parse_mode(["rezim", "TIMEOUT", "1,5"]), ("TIMEOUT", 1.5))
        with self.assertRaises(ConfigurationError):
            med_parse_mode(["rezim", "TIMEOUT", "0"])

    def test_day_expressions(self):
        from datetime import date
        start = date(2026, 1, 5)  # pondělí
        d = 28
        weekend = med_load_day_expression(["vikend"], start, d)
        self.assertEqual(weekend, {5, 6, 12, 13, 19, 20, 26, 27})
        weekday_only = med_load_day_expression(["vsedni"], start, d)
        self.assertEqual(len(weekday_only), 20)
        self.assertEqual(med_load_day_expression(["pondeli"], start, d), {0, 7, 14, 21})
        self.assertEqual(med_load_day_expression(["pondeli", "krome", "posledni_pondeli_mesice"], start, d), {0, 7, 14})
        self.assertEqual(med_load_day_expression(["posledni_pondeli_mesice"], start, d), {21})
        self.assertEqual(med_load_day_expression(["posledni_patek_mesice"], start, d), {25})
        self.assertEqual(med_load_day_expression(["dny:8-14"], start, d), set(range(7, 14)))
        self.assertEqual(med_load_day_expression(["tyden:2"], start, d), set(range(7, 14)))
        self.assertEqual(med_load_day_expression(["den:1"], start, d), {0})
        self.assertEqual(med_load_day_expression(["vse"], start, 3), {0, 1, 2})
        # Diakritika v názvech dnů a slovesech je povolená.
        self.assertEqual(med_load_day_expression(["pondělí"], start, 7), {0})
        self.assertEqual(med_load_day_expression(["víkend"], start, 7), {5, 6})
        self.assertEqual(med_load_day_expression(["vše", "kromě", "víkend"], start, 7), {0, 1, 2, 3, 4})

    def test_invalid_day_expressions(self):
        from datetime import date
        start = date(2026, 1, 5)
        for tokens in [
            [], ["neexistuje"], ["den:0"], ["den:99"], ["dny:5-2"], ["dny:1-x"],
            ["tyden:0"], ["tyden:5"], ["krome", "pondeli"], ["pondeli", "krome"],
            ["pondeli", "krome", "den:1", "krome", "den:2"], ["posledni_foo_mesice"],
        ]:
            with self.subTest(tokens=tokens):
                with self.assertRaises(ConfigurationError):
                    med_load_day_expression(tokens, start, 14)

    def test_strip_diacritics(self):
        self.assertEqual(med_strip_diacritics("Pondělí"), "pondeli")
        self.assertEqual(med_strip_diacritics("VŠECHNY"), "vsechny")

    def test_description_contains_doctors_and_rules(self):
        k = load_fixture("VT2.txt")
        text = "\n".join(k.description())
        self.assertIn("Adam", text)
        self.assertIn("pravidlo po_noci_zadna_denni", text)
        self.assertIn("05.01.2026", text)


if __name__ == "__main__":
    unittest.main()
