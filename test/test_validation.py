"""Testy detailní kontroly rozpisu a diagnostiky chybějících směn."""

import unittest

from test.helpers import load_from_text
from src.configuration import DAY, NIGHT
from src.validation import med_validate_teams, med_diagnose_coverage
from src.solver import med_prepare_candidates

BASE_CONFIGURATION = """obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo po_noci_zadna_denni
"""


class TestValidation(unittest.TestCase):

    def errors(self, configuration, teams):
        return "\n".join(med_validate_teams(configuration, teams))

    def test_valid_and_invalid_schedule(self):
        k = load_from_text(BASE_CONFIGURATION)
        self.assertEqual(med_validate_teams(k, ((1,), (0,), (1,), (0,))), [])
        errors = self.errors(k, ((1,), (0,), (0,), (1,)))
        self.assertIn("Po noční službě", errors)
        self.assertIn("nemůže", errors)  # Adam v den 2 denní po noční
        # Obsazení po dnech: den 1 Barbora denní + Adam noční; den 2 Adam denní po noční += porušení.

    def test_missing_and_extra_doctor(self):
        k = load_from_text(BASE_CONFIGURATION)
        errors = self.errors(k, ((), (0,), (1,), (0,)))
        self.assertIn("chybí 1 lékař", errors)
        errors = self.errors(k, ((1, 0), (0,), (1,), (0,)))
        self.assertIn("příliš mnoho lékařů", errors)
        # Max. 1 služba na den je také porušeno (Barbora i Adam toho dne).
        self.assertIn("maximum na den je 1", errors)

    def test_duplicate_and_invalid_index(self):
        k = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
""")
        errors = self.errors(k, ((0, 0), ()))
        self.assertIn("vícekrát", errors)
        errors = self.errors(k, ((0, 99), ()))
        self.assertIn("neplatný lékař", errors)

    def test_max_per_day(self):
        k = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
""")
        errors = self.errors(k, ((0,), (0,)))
        self.assertIn("má 2 služby", errors)
        self.assertIn("maximum na den je 1", errors)
        self.assertEqual(med_validate_teams(k, ((0,), (1,))), [])

    def test_ban_day(self):
        k = load_from_text("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo zakaz Adam pondeli
""")
        errors = self.errors(k, ((0,), (), (1,), ()))
        self.assertIn("Adam na tuto směnu nemůže", errors)
        errors = self.errors(k, ((1,), (), (0,), ()))
        self.assertNotIn("nemůže", errors)

    def test_qualifications(self):
        k = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
lekar Cyril
kvalifikace Adam chirurgie
pokryti DENNI vse 2
pokryti NOCNI vse 0
pozadavek DENNI vse chirurgie min 1
""")
        errors = self.errors(k, ((1, 2), ()))
        self.assertIn("chybí lékař s kvalifikací 'chirurgie'", errors)
        self.assertEqual(med_validate_teams(k, ((0, 1), ())), [])

    def test_pairs_and_companion(self):
        k = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
lekar David
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora nesmi_spolu
""")
        self.assertIn("nesmějí být na stejné směně", self.errors(k, ((0, 1), ())))
        k2 = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora spolu_jen vikend
""")
        self.assertIn("mohou být spolu jen", self.errors(k2, ((0, 1), ())))
        k3 = load_from_text("""obdobi 2026-01-10 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora spolu_jen vikend
""")
        self.assertEqual(med_validate_teams(k3, ((0, 1), ())), [])
        k4 = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar David
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
spolecnik David Adam
""")
        self.assertIn("David smí být na směně jen s někým z: Adam", self.errors(k4, ((1, 2), ())))
        self.assertEqual(med_validate_teams(k4, ((0, 1), ())), [])

    def test_shift_counts_total_and_week(self):
        k = load_from_text("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo pocet Adam min 2 celkem vse
""")
        self.assertIn("musí mít alespoň 2", self.errors(k, ((1,), (), (1,), ())))
        self.assertEqual(med_validate_teams(k, ((0,), (), (0,), ())), [])
        k2 = load_from_text("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo pocet Adam max 1 tyden vse
""")
        self.assertIn("maximum je 1", self.errors(k2, ((0,), (), (0,), ())))
        self.assertEqual(med_validate_teams(k2, ((0,), (), (1,), ())), [])
        k3 = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo pocet Adam max 0 celkem NOCNI
""")
        self.assertIn("max", self.errors(k3, ((1,), (0,))).lower())
        self.assertEqual(med_validate_teams(k3, ((0,), (1,))), [])

    def test_series(self):
        k = load_from_text("""obdobi 2026-01-05 3
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo serie Adam max_dni 2
""")
        self.assertEqual(med_validate_teams(k, ((0,), (), (0,), (), (1,), ())), [])
        errors = self.errors(k, ((0,), (), (0,), (), (0,), ()))
        self.assertIn("3 dní po sobě", errors)
        k2 = load_from_text("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 0
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo serie Adam max_noci 1
""")
        self.assertIn("2 nocí po sobě", self.errors(k2, ((), (0,), (), (0,))))
        self.assertEqual(med_validate_teams(k2, ((), (0,), (), (1,))), [])

    def test_diagnostics_qualification(self):
        k = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
kvalifikace Adam chirurgie
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo zakaz Adam vse
pozadavek DENNI vse chirurgie min 1
""")
        med_prepare_candidates(k)
        problems = med_diagnose_coverage(k)
        text = "\n".join(problems)
        self.assertIn("chybí kvalifikace 'chirurgie'", text)
        self.assertIn("Barbora", text)

    def test_diagnostics_weekend_without_operator(self):
        k = load_from_text("""obdobi 2026-01-10 1
lekar Adam
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
""")
        med_prepare_candidates(k)
        problems = med_diagnose_coverage(k)
        text = "\n".join(problems)
        self.assertIn("sobota", text)
        self.assertIn("chybí", text)


if __name__ == "__main__":
    unittest.main()
