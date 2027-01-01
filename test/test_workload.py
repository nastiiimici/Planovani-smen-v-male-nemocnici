# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import unittest
from datetime import date
from test.helpers import add_test_doctor, set_availability
from src.project import Project, parse_min_hours, parse_max_hours, week_bounds
from src.solver import prepare_candidates, find_all_schedules, no_solution_reason, split_tasks
class TestWorkloadHelpers(unittest.TestCase):
    def test_week_bounds_fair_distribution(self):
        self.assertEqual(week_bounds(14, 2, [2, 4, 3, None]), [(2, 2), (4, 4), (3, 3), (5, 6)])
        self.assertEqual(week_bounds(16, 2, [2, 4, 3, None]), [(2, 2), (4, 4), (3, 3), (7, 8)])
        self.assertEqual(week_bounds(12, 2, [2, 4, 3, None]), [(2, 2), (3, 4), (3, 3), (3, 4)])
        self.assertEqual(week_bounds(5, 0, [2, 4, 3, None]), [(1, 2), (1, 2), (1, 2), (1, 2)])
        self.assertEqual(week_bounds(12, 2, [None, None]), [(6, 7), (6, 7)])
        self.assertEqual(week_bounds(10, [1, 2, 5], [None, None, None]),
                         [(2, 3), (2, 3), (5, 5)])
        self.assertEqual(week_bounds(10, [1, 2, 5], [2, None, None]),
                         [(2, 2), (3, 4), (5, 5)])
    def test_week_bounds_impossible(self):
        self.assertIsNone(week_bounds(14, 2, [2, 2, 2, 2]))
        self.assertIsNone(week_bounds(3, 2, [None, None]))
        self.assertIsNone(week_bounds(7, 0, [2, 3]))
    def test_hours_validation(self):
        self.assertEqual(parse_min_hours(0), 0)
        self.assertEqual(parse_min_hours("24"), 24)
        for bad_value in (-12, 20, 180, "abc", True):
            with self.assertRaises(ValueError):
                parse_min_hours(bad_value)
        self.assertIsNone(parse_max_hours(None))
        self.assertIsNone(parse_max_hours(""))
        self.assertEqual(parse_max_hours("48"), 48)
        for bad_value in (0, -12, 13, 180, "abc", True):
            with self.assertRaises(ValueError):
                parse_max_hours(bad_value)
    def test_static_reason_min_max_conflict(self):
        p = Project("Test")
        a = add_test_doctor(p, "Adam", "X", "777 111 111", "adam@x.cz")
        p.after_night = False
        p.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        p.shift_counts.append({
            "doktor": a.id, "druh": "max", "cislo": 1, "oblast": "tyden", "typ": "vse",
        })
        start = date(2026, 1, 5)
        cfg = p.build_config(start, 7, [a.id])
        prepare_candidates(cfg)
        reason = no_solution_reason(cfg)
        self.assertIn("Lékař Adam X musí v 1. týdnu", reason)
        self.assertIn("alespoň 2 směny", reason)
        self.assertIn("nejvýše 1 směnu", reason)
        attempts = p.build_attempts(start, 7, [a.id])
        self.assertEqual(len(attempts), 4)
        for config, warning in attempts[:3]:
            prepare_candidates(config)
            reason = no_solution_reason(config)
            self.assertIn("musí v 1. týdnu", reason)
            self.assertIn("nejvýše 1 směnu", reason)
            self.assertEqual(find_all_schedules(config, limit=1), [])
        prepare_candidates(attempts[3][0])
        self.assertNotIn("musí v 1. týdnu", no_solution_reason(attempts[3][0]))
        p2 = Project("Test2")
        b = add_test_doctor(p2, "Barbora", "Y", "777 111 112", "b@x.cz", min_hours=24)
        p2.after_night = False
        p2.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        p2.shift_counts.append({
            "doktor": b.id, "druh": "min", "cislo": 3, "oblast": "tyden", "typ": "DENNI",
        })
        p2.shift_counts.append({
            "doktor": b.id, "druh": "max", "cislo": 2, "oblast": "tyden", "typ": "DENNI",
        })
        cfg2 = p2.build_config(start, 7, [b.id])
        prepare_candidates(cfg2)
        reason2 = no_solution_reason(cfg2)
        self.assertIn("musí v 1. týdnu", reason2)
        self.assertIn("alespoň 3 směny", reason2)
        self.assertIn("nejvýše 2 směny", reason2)
class TestWorkloadGeneration(unittest.TestCase):
    def make_project(self, names, min_hours=24, max_hours=None, after_night=False, max_per_day=1):
        p = Project("Test")
        p.after_night = after_night
        p.max_per_day = max_per_day
        doctors = []
        for index, name in enumerate(names):
            max_value = max_hours.get(name) if max_hours else None
            minimum = min_hours.get(name, 24) if isinstance(min_hours, dict) else min_hours
            doctors.append(add_test_doctor(
                p, name, "X", "777 111 11%d" % index, name.lower() + "@x.cz",
                max_hours=max_value, min_hours=minimum))
        return p, doctors
    def counts(self, config, schedule):
        result = {index: 0 for index in range(len(config.doctor_list))}
        for team in schedule:
            for index in team:
                result[index] += 1
        return result
    def test_fair_generation_minima_then_caps_then_unlimited(self):
        p, doctors = self.make_project(
            ["Adam", "Barbora", "Cyril", "David"],
            max_hours={"Adam": 24, "Barbora": 48, "Cyril": 36},
        )
        ids = [d.id for d in doctors]
        attempts = p.build_attempts(date(2026, 1, 5), 7, ids)
        self.assertIsNone(attempts[0][1])
        schedule = find_all_schedules(attempts[0][0], limit=1)[0]
        self.assertEqual(self.counts(attempts[0][0], schedule), {0: 2, 1: 4, 2: 3, 3: 5})
        created = p.add_result(date(2026, 1, 5), 7, ids, schedule)
        self.assertTrue(created.is_valid)
        self.assertEqual(created.problems, [])
    def test_insufficient_shifts_uses_fair_fallback_with_warning(self):
        p, doctors = self.make_project(["Adam", "Barbora", "Cyril", "David"])
        p.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        ids = [d.id for d in doctors]
        attempts = p.build_attempts(date(2026, 1, 5), 7, ids)
        self.assertTrue(all(warning for config, warning in attempts))
        schedule = find_all_schedules(attempts[0][0], limit=1)[0]
        counts = self.counts(attempts[0][0], schedule)
        self.assertEqual(sum(counts.values()), 7)
        self.assertEqual(sorted(counts.values()), [1, 2, 2, 2])
        created = p.add_result(
            date(2026, 1, 5), 7, ids, schedule, notes=[attempts[0][1]])
        self.assertFalse(created.is_valid)
        self.assertIn(attempts[0][1], created.problems)
        self.assertTrue(any("minimum je 24 h/týden" in problem for problem in created.problems))
    def test_relaxed_fair_when_rules_prevent_ideal_bounds(self):
        p, doctors = self.make_project(["Adam", "Barbora"], max_per_day=2)
        a, b = doctors
        set_availability(p, b.id, {0, 1}, {0, 1})
        ids = [a.id, b.id]
        attempts = p.build_attempts(date(2026, 1, 5), 7, ids)
        self.assertIsNone(attempts[0][1])
        self.assertEqual(find_all_schedules(attempts[0][0], limit=1), [])
        self.assertIsNotNone(attempts[1][1])
        schedule = find_all_schedules(attempts[1][0], limit=1)[0]
        counts = self.counts(attempts[1][0], schedule)
        self.assertEqual(sum(counts.values()), 14)
        self.assertTrue(all(value >= 2 for value in counts.values()))
        created = p.add_result(date(2026, 1, 5), 7, ids, schedule, notes=[attempts[1][1]])
        self.assertEqual(created.problems, [attempts[1][1]])
    def test_per_doctor_minima_and_caps_are_used(self):
        p, doctors = self.make_project(
            ["Adam", "Barbora", "Cyril", "David"],
            min_hours={"Adam": 12, "Barbora": 24, "Cyril": 36, "David": 0},
            max_hours={"Adam": 24, "Barbora": 36},
            after_night=False,
        )
        ids = [d.id for d in doctors]
        attempts = p.build_attempts(date(2026, 1, 5), 7, ids)
        self.assertIsNone(attempts[0][1])
        schedule = find_all_schedules(attempts[0][0], limit=1)[0]
        counts = self.counts(attempts[0][0], schedule)
        self.assertEqual(counts[0], 2)
        self.assertEqual(counts[1], 3)
        self.assertEqual(sorted([counts[2], counts[3]]), [4, 5])
        self.assertTrue(counts[0] >= 1 and counts[1] >= 2 and counts[2] >= 3)
        self.assertEqual(counts[3] >= 0, True)
    def test_zero_minima_use_fair_attempt_without_warning(self):
        p, doctors = self.make_project(["Adam", "Barbora"], min_hours=0)
        ids = [d.id for d in doctors]
        attempts = p.build_attempts(date(2026, 1, 5), 7, ids)
        self.assertEqual(len(attempts), 2)
        self.assertIsNone(attempts[0][1])
        self.assertIsNotNone(attempts[1][1])
    def test_caps_too_small_returns_no_attempts(self):
        p, doctors = self.make_project(
            ["Adam", "Barbora"], min_hours=0, max_hours={"Adam": 12, "Barbora": 12})
        self.assertEqual(p.build_attempts(date(2026, 1, 5), 7, [d.id for d in doctors]), [])
    def test_no_full_week_workload_not_applied(self):
        p, doctors = self.make_project(["Adam", "Barbora"])
        p.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        attempts = p.build_attempts(date(2026, 1, 5), 6, [d.id for d in doctors])
        self.assertEqual(len(attempts), 1)
        self.assertIsNone(attempts[0][1])
        self.assertFalse(any(rule.data_values.get("full_weeks") for rule in attempts[0][0].rules))
    def test_full_weeks_only_in_validation(self):
        p, doctors = self.make_project(
            ["Adam", "Barbora"], max_per_day=2, max_hours={"Adam": 24})
        a, b = doctors
        ids = [a.id, b.id]
        teams = []
        for day in range(8):
            if day in (0, 1):
                teams.extend([[a.id], [b.id]])
            elif day == 7:
                teams.extend([[a.id], [a.id]])
            else:
                teams.extend([[b.id], [b.id]])
        schedule = p.add_schedule(date(2026, 1, 5), 8, ids, teams)
        self.assertEqual(schedule.problems, [])
        schedule.teams[3] = [a.id]
        self.assertTrue(any("maximum je 24 h/týden" in problem for problem in p.check_schedule(schedule)))
        p2, doctors2 = self.make_project(["Adam", "Barbora"], max_per_day=2)
        a2, b2 = doctors2
        ids2 = [a2.id, b2.id]
        teams2 = []
        for day in range(10):
            if day < 7:
                teams2.extend([[b2.id], [b2.id]])
            else:
                teams2.extend([[a2.id], [a2.id]])
        schedule2 = p2.add_schedule(date(2026, 1, 5), 10, ids2, teams2)
        minimum_errors = [problem for problem in schedule2.problems if "minimum je 24 h/týden" in problem]
        self.assertEqual(minimum_errors, ["Lékař Adam X má v 1. týdnu 0 h, ale minimum je 24 h/týden."])
    def test_static_reason_for_weekly_rule_in_partial_week(self):
        p, doctors = self.make_project(["Adam", "Barbora"], min_hours=0)
        p.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        a, b = doctors
        set_availability(p, a.id, {0, 2}, {0, 2})
        p.shift_counts.append({
            "doktor": a.id, "druh": "min", "cislo": 2, "oblast": "tyden", "typ": "DENNI",
        })
        start = date(2026, 1, 5)
        cfg = p.build_config(start, 8, [a.id, b.id], processes=2)
        prepare_candidates(cfg)
        tasks, completed, reason = split_tasks(cfg, target_tasks=4)
        self.assertEqual(tasks, [])
        self.assertEqual(completed, [])
        self.assertIn("nejvýše 1 směnu", reason)
        self.assertIn("pravidlo vyžaduje alespoň 2", reason)
        self.assertEqual(find_all_schedules(cfg, limit=1), [])
    def test_limited_availability_seven_doctors_found_quickly(self):
        names = ["Adam", "Barbora", "Cyril", "David", "Eva", "Filip", "Gabriela"]
        p, doctors = self.make_project(names, after_night=True, min_hours=24)
        p.staffing = {"DENNI": {"vsedni": 2, "vikend": 2}, "NOCNI": {"vsedni": 1, "vikend": 1}}
        set_availability(p, doctors[0].id, {0, 2, 4}, {5, 6})
        set_availability(p, doctors[1].id, {1, 2, 3}, {1, 4, 6})
        set_availability(p, doctors[2].id, {0, 5}, {0, 2, 5})
        ids = [d.id for d in doctors]
        attempts = p.build_attempts(date(2026, 1, 5), 7, ids)
        self.assertIsNone(attempts[0][1])
        schedule = find_all_schedules(attempts[0][0], limit=1)[0]
        self.assertEqual(self.counts(attempts[0][0], schedule), {index: 3 for index in range(7)})
        attempts14 = p.build_attempts(date(2026, 1, 5), 14, ids)
        self.assertIsNone(attempts14[0][1])
        schedule14 = find_all_schedules(attempts14[0][0], limit=1)[0]
        self.assertEqual(len(schedule14), 28)
if __name__ == "__main__":
    unittest.main()
