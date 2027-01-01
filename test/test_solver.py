# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import unittest
from datetime import date
from test.helpers import (
    make_project, build_config, doctor_id, set_unavailable, vo1_config, r5x_config,
    vu3_config, o4v_config, vt2_config,
)
from src.solver import split_tasks, find_all_schedules, schedule_is_valid, schedule_score, no_solution_reason
class TestSolver(unittest.TestCase):
    def test_vo1_exact_count_4(self):
        k = vo1_config()
        result_values = find_all_schedules(k)
        self.assertEqual(len(result_values), 4)
        self.assertEqual(len(set(result_values)), 4)
        for schedule in result_values:
            self.assertTrue(schedule_is_valid(k, schedule))
    def test_r5x_no_solution_immediately(self):
        k = r5x_config()
        tasks, completed, reason = split_tasks(k, target_tasks=8, max_expansions=4)
        self.assertEqual(tasks, [])
        self.assertEqual(completed, [])
        self.assertIn("pátek", reason)
        self.assertIn("max_denne", reason)
        self.assertEqual(find_all_schedules(k), [])
    def test_vu3_limit_10(self):
        k = vu3_config()
        result_values = find_all_schedules(k, limit=10)
        self.assertEqual(len(result_values), 10)
        self.assertEqual(len(set(result_values)), 10)
        for schedule in result_values:
            self.assertTrue(schedule_is_valid(k, schedule))
    def test_o4v_one_schedule_meets_rules(self):
        k = o4v_config()
        result_values = find_all_schedules(k, limit=1)
        self.assertEqual(len(result_values), 1)
        schedule = result_values[0]
        self.assertTrue(schedule_is_valid(k, schedule))
        hana_name = k.doctor_list.index("Hana Test")
        for w in range(4):
            day_shift = sum(1 for day in range(w * 7, w * 7 + 7) if hana_name in schedule[2 * day])
            self.assertGreaterEqual(day_shift, 1, "týden %d" % (w + 1))
        adam_name = k.doctor_list.index("Adam Test")
        for index in range(14, 28):
            self.assertNotIn(adam_name, schedule[index])
    def test_vt2_first_five_solutions(self):
        k = vt2_config()
        result_values = find_all_schedules(k, limit=5)
        self.assertEqual(len(result_values), 5)
        self.assertEqual(len(set(result_values)), 5)
        for schedule in result_values:
            self.assertTrue(schedule_is_valid(k, schedule))
    def test_prepared_tasks_are_disjoint_and_cover_all(self):
        k = build_config(make_project(["Adam", "Barbora", "Cyril"]), days=2)
        all_items = find_all_schedules(k)
        self.assertEqual(len(all_items), 36)
        tasks, completed, reason = split_tasks(k, target_tasks=4, max_expansions=10)
        self.assertIsNone(reason)
        self.assertGreaterEqual(len(tasks) + len(completed), 1)
        joined = list(completed)
        for prefix in tasks:
            joined.extend(find_all_schedules(k, prefix=prefix))
        self.assertEqual(len(joined), len(set(joined)))
        self.assertEqual(set(joined), set(all_items))
    def test_validate_schedule_after_night(self):
        k = build_config(make_project(["Adam", "Barbora"], after_night=True), days=2)
        is_valid = ((1,), (0,), (1,), (0,))
        self.assertTrue(schedule_is_valid(k, is_valid))
        invalid_value = ((1,), (0,), (0,), (1,))
        self.assertFalse(schedule_is_valid(k, invalid_value))
        self.assertEqual(len(find_all_schedules(k)), 2)
    def test_validate_schedule_various_rules(self):
        project = make_project(["Adam", "Barbora"], day_weekday=2, day_weekend=2, night_weekday=0, night_weekend=0)
        project.pairs.append({"doktor1": 1, "doktor2": 2, "druh": "nesmi_spolu"})
        k = build_config(project, days=1)
        self.assertFalse(schedule_is_valid(k, ((0, 1), ())))
        project2 = make_project(
            ["Adam", "Barbora", "Cyril"], quals={"Adam": ["chirurgie"]},
            day_weekday=2, day_weekend=2, night_weekday=0, night_weekend=0,
        )
        project2.requirements.append({"smena": "DENNI", "dny": "vse", "kvalifikace": "chirurgie", "minimum": 1})
        k2 = build_config(project2, days=1)
        self.assertFalse(schedule_is_valid(k2, ((1, 2), ())))
        self.assertTrue(schedule_is_valid(k2, ((0, 1), ())))
        project3 = make_project(["Adam", "David", "Barbora"], day_weekday=2, day_weekend=2, night_weekday=0, night_weekend=0)
        project3.companions.append({"doktor": doctor_id(project3, "David"), "spolecnici": [doctor_id(project3, "Adam")]})
        k3 = build_config(project3, days=1)
        self.assertFalse(schedule_is_valid(k3, ((1, 2), ())))
        self.assertTrue(schedule_is_valid(k3, ((0, 1), ())))
        project4 = make_project(["Adam", "Barbora"], day_weekday=2, day_weekend=2, night_weekday=0, night_weekend=0)
        project4.pairs.append({"doktor1": 1, "doktor2": 2, "druh": "spolu_jen", "dny": "vikend"})
        k4 = build_config(project4, days=1)
        self.assertFalse(schedule_is_valid(k4, ((0, 1), ())))
        k5 = build_config(project4, days=1, start=date(2026, 1, 10))
        self.assertTrue(schedule_is_valid(k5, ((0, 1), ())))
    def test_validate_schedule_counts_and_series(self):
        project = make_project(["Adam", "Barbora"], night_weekday=0, night_weekend=0)
        project.shift_counts.append({"doktor": 1, "druh": "min", "cislo": 2, "oblast": "celkem", "typ": "vse"})
        k = build_config(project, days=2)
        self.assertTrue(schedule_is_valid(k, ((0,), (), (0,), ())))
        self.assertFalse(schedule_is_valid(k, ((0,), (), (1,), ())))
        self.assertFalse(schedule_is_valid(k, ((1,), (), (1,), ())))
        project2 = make_project(["Adam", "Barbora"], night_weekday=0, night_weekend=0)
        project2.shift_counts.append({"doktor": 1, "druh": "max", "cislo": 1, "oblast": "tyden", "typ": "vse"})
        k2 = build_config(project2, days=2)
        self.assertFalse(schedule_is_valid(k2, ((0,), (), (0,), ())))
        self.assertTrue(schedule_is_valid(k2, ((0,), (), (1,), ())))
        project3 = make_project(["Adam", "Barbora"], night_weekday=0, night_weekend=0)
        project3.series.append({"doktor": 1, "druh": "max_dni", "cislo": 1})
        k3 = build_config(project3, days=2)
        self.assertFalse(schedule_is_valid(k3, ((0,), (), (0,), ())))
        self.assertTrue(schedule_is_valid(k3, ((0,), (), (1,), ())))
        project4 = make_project(["Adam", "Barbora"], day_weekday=0, day_weekend=0)
        project4.series.append({"doktor": 1, "druh": "max_noci", "cislo": 1})
        k4 = build_config(project4, days=2)
        self.assertFalse(schedule_is_valid(k4, ((), (0,), (), (0,))))
        self.assertTrue(schedule_is_valid(k4, ((), (0,), (), (1,))))
    def test_validate_schedule_weekly_minimum(self):
        project = make_project(["Adam", "Barbora"], night_weekday=0, night_weekend=0)
        project.shift_counts.append({"doktor": 1, "druh": "min", "cislo": 1, "oblast": "tyden", "typ": "vse"})
        k = build_config(project, days=8)
        is_valid = tuple([(0,), ()] * 4 + [(1,), ()] * 3 + [(0,), ()])
        self.assertTrue(schedule_is_valid(k, is_valid))
        invalid_value = tuple([(0,), ()] * 4 + [(1,), ()] * 3 + [(1,), ()])
        self.assertFalse(schedule_is_valid(k, invalid_value))
    def test_preference_score(self):
        project = make_project(["Adam", "Barbora"])
        project.preferences.append({"doktor": 1, "smena": "DENNI", "dny": "vse"})
        project.preferences.append({"doktor": 1, "smena": "DENNI", "dny": "vse"})
        k = build_config(project, days=1)
        all_days = find_all_schedules(k)
        self.assertEqual(len(all_days), 2)
        score = {r: schedule_score(k, r) for r in all_days}
        self.assertEqual(sorted(score.values()), [0, 2])
    def test_static_reason_empty_candidate(self):
        project = make_project(["Adam"], night_weekday=0, night_weekend=0)
        set_unavailable(project, "Adam", range(7))
        k = build_config(project, days=1)
        self.assertEqual(k.candidates[0], [])
        self.assertIn("neexistuje žádná povolená sestava", no_solution_reason(k))
        tasks, completed, reason = split_tasks(k)
        self.assertEqual(tasks, [])
        self.assertEqual(completed, [])
        self.assertIn("neexistuje žádná povolená sestava", reason)
    def test_candidates_max_per_day_2_not_limited(self):
        k = build_config(make_project(["Adam"], max_per_day=2), days=1)
        self.assertEqual(len(k.candidates[0]), 1)
        self.assertEqual(len(k.candidates[1]), 1)
        self.assertEqual(len(find_all_schedules(k)), 1)
    def test_many_solutions_not_duplicated(self):
        k = build_config(make_project(["Adam", "Barbora", "Cyril", "David"]), days=3)
        result_values = find_all_schedules(k)
        self.assertEqual(len(result_values), 12 ** 3)
        self.assertEqual(len(set(result_values)), len(result_values))
        self.assertTrue(all(schedule_is_valid(k, r) for r in result_values))
if __name__ == "__main__":
    unittest.main()
