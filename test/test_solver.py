"""Testy hledače rozpisů, pravidel a rozdělení práce na úkoly.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import unittest

from test.helpers import load_fixture, load_from_text
from src.solver import (
    med_prepare_candidates, med_prepare_tasks, med_find_all_solutions, med_search_prefix,
    med_validate_schedule, med_score_schedule, med_reason_no_solution,
)


class TestSolver(unittest.TestCase):

    def test_vo1_exact_count_4(self):
        k = load_fixture("VO1.txt")
        result_values = med_find_all_solutions(k)
        self.assertEqual(len(result_values), 4)
        self.assertEqual(len(set(result_values)), 4)
        for schedule in result_values:
            self.assertTrue(med_validate_schedule(k, schedule))

    def test_r5x_no_solution_immediately(self):
        k = load_fixture("R5X.txt")
        tasks, completed, reason = med_prepare_tasks(k, target_tasks=8, max_expansions=4)
        self.assertEqual(tasks, [])
        self.assertEqual(completed, [])
        self.assertIn("pátek", reason)
        self.assertIn("max_denne", reason)
        self.assertEqual(med_find_all_solutions(k), [])

    def test_vu3_limit_10(self):
        k = load_fixture("VU3.txt")
        result_values = med_find_all_solutions(k, limit=10)
        self.assertEqual(len(result_values), 10)
        self.assertEqual(len(set(result_values)), 10)
        for schedule in result_values:
            self.assertTrue(med_validate_schedule(k, schedule))

    def test_o4v_one_schedule_meets_rules(self):
        k = load_fixture("O4V.txt")
        result_values = med_find_all_solutions(k, limit=1)
        self.assertEqual(len(result_values), 1)
        schedule = result_values[0]
        self.assertTrue(med_validate_schedule(k, schedule))
        # Hana musí mít každý týden alespoň jednu denní službu.
        hana_name = k.doctor_index["Hana"]
        for w in range(4):
            day_shift = sum(1 for day in range(w * 7, w * 7 + 7) if hana_name in schedule[2 * day])
            self.assertGreaterEqual(day_shift, 1, "týden %d" % (w + 1))
        # Adam nesmí mít službu během druhého týdne (dny 8-14).
        adam_name = k.doctor_index["Adam"]
        for index in range(14, 28):
            self.assertNotIn(adam_name, schedule[index])

    def test_vt2_first_five_solutions(self):
        k = load_fixture("VT2.txt")
        result_values = med_find_all_solutions(k, limit=5)
        self.assertEqual(len(result_values), 5)
        self.assertEqual(len(set(result_values)), 5)
        for schedule in result_values:
            self.assertTrue(med_validate_schedule(k, schedule))

    def test_prepared_tasks_are_disjoint_and_cover_all(self):
        k = load_from_text("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
lekar Cyril
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
""")
        all_items = med_find_all_solutions(k)
        self.assertEqual(len(all_items), 36)  # 6 možností na den, 2 dny
        tasks, completed, reason = med_prepare_tasks(k, target_tasks=4, max_expansions=10)
        self.assertIsNone(reason)
        self.assertGreaterEqual(len(tasks) + len(completed), 1)
        joined = list(completed)
        for prefix in tasks:
            joined.extend(med_find_all_solutions(k, prefix=prefix))
        self.assertEqual(len(joined), len(set(joined)))
        self.assertEqual(set(joined), set(all_items))

    def test_validate_schedule_after_night(self):
        k = load_from_text("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo po_noci_zadna_denni
""")
        # Platné: den 1 Barbora/Adam, den 2 Barbora/Adam (Adam je vždy jen v noci).
        is_valid = ((1,), (0,), (1,), (0,))
        self.assertTrue(med_validate_schedule(k, is_valid))
        # Neplatné: Adam noční den 1 a denní den 2.
        invalid_value = ((1,), (0,), (0,), (1,))
        self.assertFalse(med_validate_schedule(k, invalid_value))
        # Po noční nesmí lékař následující den na denní; zůstávají 2 platné rozpisy.
        self.assertEqual(len(med_find_all_solutions(k)), 2)

    def test_validate_schedule_various_rules(self):
        # Dvojice nesmi_spolu a pocet poli.
        k = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora nesmi_spolu
""")
        self.assertFalse(med_validate_schedule(k, ((0, 1), ())))
        # Kvalifikace: alespon jeden chirurg.
        k2 = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
lekar Cyril
kvalifikace Adam chirurgie
pokryti DENNI vse 2
pokryti NOCNI vse 0
pozadavek DENNI vse chirurgie min 1
""")
        self.assertFalse(med_validate_schedule(k2, ((1, 2), ())))
        self.assertTrue(med_validate_schedule(k2, ((0, 1), ())))
        # Spolecnik: David jen s Adamem nebo Gabrielou.
        k3 = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar David
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
spolecnik David Adam
""")
        self.assertFalse(med_validate_schedule(k3, ((1, 2), ())))
        self.assertTrue(med_validate_schedule(k3, ((0, 1), ())))
        # Spolu jen o vikendu.
        k4 = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora spolu_jen vikend
""")
        self.assertFalse(med_validate_schedule(k4, ((0, 1), ())))
        k5 = load_from_text(k4_saturday_text())
        self.assertTrue(med_validate_schedule(k5, ((0, 1), ())))

    def test_validate_schedule_counts_and_series(self):
        # Min/Max počty za období.
        k = load_from_text("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo pocet Adam min 2 celkem vse
""")
        self.assertTrue(med_validate_schedule(k, ((0,), (), (0,), ())))
        self.assertFalse(med_validate_schedule(k, ((0,), (), (1,), ())))
        self.assertFalse(med_validate_schedule(k, ((1,), (), (1,), ())))
        # Max počty.
        k2 = load_from_text("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo pocet Adam max 1 tyden vse
""")
        self.assertFalse(med_validate_schedule(k2, ((0,), (), (0,), ())))
        self.assertTrue(med_validate_schedule(k2, ((0,), (), (1,), ())))
        # Série dnů po sobě.
        k3 = load_from_text("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo serie Adam max_dni 1
""")
        self.assertFalse(med_validate_schedule(k3, ((0,), (), (0,), ())))
        self.assertTrue(med_validate_schedule(k3, ((0,), (), (1,), ())))
        # Série nocí po sobě.
        k4 = load_from_text("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 0
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo serie Adam max_noci 1
""")
        self.assertFalse(med_validate_schedule(k4, ((), (0,), (), (0,))))
        self.assertTrue(med_validate_schedule(k4, ((), (0,), (), (1,))))

    def test_validate_schedule_weekly_minimum(self):
        k = load_from_text("""obdobi 2026-01-05 8
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo pocet Adam min 1 tyden vse
""")
        # Týden 1 (dny 1-7): Adam dny 1-4, Barbora dny 5-7; týden 2 (den 8): Adam.
        is_valid = tuple([(0,), ()] * 4 + [(1,), ()] * 3 + [(0,), ()])
        self.assertTrue(med_validate_schedule(k, is_valid))
        # Druhý týden (den 8) Adam nemá službu -> neplatné.
        invalid_value = tuple([(0,), ()] * 4 + [(1,), ()] * 3 + [(1,), ()])
        self.assertFalse(med_validate_schedule(k, invalid_value))

    def test_preference_score(self):
        k = load_from_text("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
preference Adam DENNI
preference Adam DENNI
""")
        all_days = med_find_all_solutions(k)
        self.assertEqual(len(all_days), 2)
        score = {r: med_score_schedule(k, r) for r in all_days}
        self.assertEqual(sorted(score.values()), [0, 2])

    def test_static_reason_empty_candidate(self):
        k = load_from_text("""obdobi 2026-01-05 1
lekar Adam
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo zakaz Adam vse
""")
        self.assertEqual(k.candidates[0], [])
        self.assertIn("neexistuje žádná povolená sestava", med_reason_no_solution(k))
        tasks, completed, reason = med_prepare_tasks(k)
        self.assertEqual(tasks, [])
        self.assertEqual(completed, [])
        self.assertIn("neexistuje žádná povolená sestava", reason)

    def test_candidates_max_per_day_2_not_limited(self):
        k = load_from_text("""obdobi 2026-01-05 1
lekar Adam
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 2
""")
        self.assertEqual(len(k.candidates[0]), 1)
        self.assertEqual(len(k.candidates[1]), 1)
        self.assertEqual(len(med_find_all_solutions(k)), 1)

    def test_many_solutions_not_duplicated(self):
        # Malá úloha, kde lze všechna řešení snadno spočítat: 4 lékaři, 3 dny, 1+1 služba.
        k = load_from_text("""obdobi 2026-01-05 3
lekar Adam
lekar Barbora
lekar Cyril
lekar David
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
""")
        result_values = med_find_all_solutions(k)
        self.assertEqual(len(result_values), 12 ** 3)  # 4*3 = 12 možností na den
        self.assertEqual(len(set(result_values)), len(result_values))
        self.assertTrue(all(med_validate_schedule(k, r) for r in result_values))


def k4_saturday_text():
    return """obdobi 2026-01-10 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora spolu_jen vikend
"""


if __name__ == "__main__":
    unittest.main()
