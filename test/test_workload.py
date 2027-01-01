import json
import unittest
from datetime import date
from test.helpers import create_temp_dir, remove_temp_dir
from src.project import Project, med_min_hours, med_max_hours, med_week_bounds
from src.solver import med_candidates, med_find_all, med_reason, med_tasks
class TestWorkloadHelpers(unittest.TestCase):
    def test_week_bounds_fair_distribution(self):
        self.assertEqual(med_week_bounds(14, 2, [2, 4, 3, None]), [(2, 2), (4, 4), (3, 3), (5, 6)])
        self.assertEqual(med_week_bounds(16, 2, [2, 4, 3, None]), [(2, 2), (4, 4), (3, 3), (7, 8)])
        self.assertEqual(med_week_bounds(12, 2, [2, 4, 3, None]), [(2, 2), (3, 4), (3, 3), (3, 4)])
        self.assertEqual(med_week_bounds(5, 0, [2, 4, 3, None]), [(1, 2), (1, 2), (1, 2), (1, 2)])
        self.assertEqual(med_week_bounds(12, 2, [None, None]), [(6, 7), (6, 7)])
        self.assertEqual(med_week_bounds(10, [1, 2, 5], [None, None, None]),
                         [(2, 3), (2, 3), (5, 5)])
        self.assertEqual(med_week_bounds(10, [1, 2, 5], [2, None, None]),
                         [(2, 2), (3, 4), (5, 5)])
    def test_week_bounds_impossible(self):
        self.assertIsNone(med_week_bounds(14, 2, [2, 2, 2, 2]))
        self.assertIsNone(med_week_bounds(3, 2, [None, None]))
        self.assertIsNone(med_week_bounds(7, 0, [2, 3]))
    def test_hours_validation(self):
        self.assertEqual(med_min_hours(0), 0)
        self.assertEqual(med_min_hours("24"), 24)
        for bad_value in (-12, 20, 180, "abc", True):
            with self.assertRaises(ValueError):
                med_min_hours(bad_value)
        self.assertIsNone(med_max_hours(None))
        self.assertIsNone(med_max_hours(""))
        self.assertEqual(med_max_hours("48"), 48)
        for bad_value in (0, -12, 13, 180, "abc", True):
            with self.assertRaises(ValueError):
                med_max_hours(bad_value)
    def test_min_max_validation_on_project(self):
        p = Project("Test")
        a = p.add_doctor("Adam", "A", "777 111 111", "a@x.cz")
        self.assertEqual(a.min_hours, 24)
        self.assertIsNone(a.max_hours)
        with self.assertRaises(ValueError):
            p.set_max_hours(a.id, 12)
        p.set_max_hours(a.id, 48)
        self.assertEqual(a.max_hours, 48)
        with self.assertRaises(ValueError):
            p.set_min_hours(a.id, 60)
        p.set_min_hours(a.id, 36)
        self.assertEqual(a.min_hours, 36)
        with self.assertRaises(ValueError):
            p.add_doctor("Barbora", "B", "777 111 112", "b@x.cz", max_hours=12)
        with self.assertRaises(ValueError):
            p.add_doctor("Barbora", "B", "777 111 112", "b@x.cz", max_hours=24, min_hours=36)
        b = p.add_doctor("Barbora", "B", "777 111 112", "b@x.cz", max_hours=36)
        self.assertEqual(b.min_hours, 24)
        self.assertEqual(b.max_hours, 36)
        with self.assertRaises(ValueError):
            p.set_min_hours(b.id, 48)
        p.set_min_hours(a.id, 0)
        p.set_max_hours(a.id, None)
        self.assertIsNone(a.max_hours)
        with self.assertRaises(ValueError):
            p.set_max_hours(999, 48)
    def test_json_roundtrip_min_max_notes(self):
        p = Project("Test")
        a = p.add_doctor("Adam", "A", "777 111 111", "a@x.cz", max_hours=48, min_hours=36)
        b = p.add_doctor("Barbora", "B", "777 111 112", "b@x.cz")
        schedule = p.add_schedule(
            date(2026, 1, 5), 7, [a.id, b.id], [[] for _ in range(14)],
            notes=["Spravedlivé rozdělení se nepodařilo přesně dodržet."],
        )
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        path_value = tmp + "/project.json"
        p.save(path_value)
        loaded = Project.load(path_value)
        self.assertEqual(loaded.doctors[0].min_hours, 36)
        self.assertEqual(loaded.doctors[1].min_hours, 24)
        self.assertEqual(loaded.doctors[0].max_hours, 48)
        self.assertIsNone(loaded.doctors[1].max_hours)
        self.assertEqual(loaded.schedules[0].notes, ["Spravedlivé rozdělení se nepodařilo přesně dodržet."])
        self.assertIn("poznamky", loaded.schedules[0].to_dict())
        self.assertIn("min_hodiny", loaded.doctors[0].to_dict())
        self.assertIn("max_hodiny", loaded.doctors[0].to_dict())
        self.assertNotIn("min_hodiny", loaded.to_dict())
    def test_legacy_global_min_migrates_to_doctors(self):
        data = {
            "nazev": "Stary projekt",
            "min_hodiny": 36,
            "doktori": [
                {"id": 1, "jmeno": "Adam", "prijmeni": "A"},
                {"id": 2, "jmeno": "Barbora", "prijmeni": "B", "min_hodiny": 12},
            ],
        }
        loaded = Project.from_dict(data)
        self.assertEqual(loaded.doctors[0].min_hours, 36)
        self.assertEqual(loaded.doctors[1].min_hours, 12)
        self.assertNotIn("min_hodiny", loaded.to_dict())
        self.assertEqual(loaded.to_dict()["doktori"][0]["min_hodiny"], 36)
        self.assertEqual(loaded.to_dict()["doktori"][1]["min_hodiny"], 12)
    def test_static_reason_min_max_conflict(self):
        p = Project("Test")
        a = p.add_doctor("Adam", "X", "777 111 111", "adam@x.cz")
        p.after_night = False
        p.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        p.shift_counts.append({
            "doktor": a.id, "druh": "max", "cislo": 1, "oblast": "tyden", "typ": "vse",
        })
        start = date(2026, 1, 5)
        cfg = p.build_config(start, 7, [a.id])
        med_candidates(cfg)
        reason = med_reason(cfg)
        self.assertIn("Lékař Adam X musí v 1. týdnu", reason)
        self.assertIn("alespoň 2 směny", reason)
        self.assertIn("nejvýše 1 směnu", reason)
        attempts = p.build_attempts(start, 7, [a.id])
        self.assertEqual(len(attempts), 4)
        for config, warning in attempts[:3]:
            med_candidates(config)
            reason = med_reason(config)
            self.assertIn("musí v 1. týdnu", reason)
            self.assertIn("nejvýše 1 směnu", reason)
            self.assertEqual(med_find_all(config, limit=1), [])
        med_candidates(attempts[3][0])
        self.assertNotIn("musí v 1. týdnu", med_reason(attempts[3][0]))
        p2 = Project("Test2")
        b = p2.add_doctor("Barbora", "Y", "777 111 112", "b@x.cz", min_hours=24)
        p2.after_night = False
        p2.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        p2.shift_counts.append({
            "doktor": b.id, "druh": "min", "cislo": 3, "oblast": "tyden", "typ": "DENNI",
        })
        p2.shift_counts.append({
            "doktor": b.id, "druh": "max", "cislo": 2, "oblast": "tyden", "typ": "DENNI",
        })
        cfg2 = p2.build_config(start, 7, [b.id])
        med_candidates(cfg2)
        reason2 = med_reason(cfg2)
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
            doctors.append(p.add_doctor(
                name, "X", "777 111 11%d" % index, name.lower() + "@x.cz",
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
        schedule = med_find_all(attempts[0][0], limit=1)[0]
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
        schedule = med_find_all(attempts[0][0], limit=1)[0]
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
        p.set_availability(b.id, {0, 1}, {0, 1})
        ids = [a.id, b.id]
        attempts = p.build_attempts(date(2026, 1, 5), 7, ids)
        self.assertIsNone(attempts[0][1])
        self.assertEqual(med_find_all(attempts[0][0], limit=1), [])
        self.assertIsNotNone(attempts[1][1])
        schedule = med_find_all(attempts[1][0], limit=1)[0]
        counts = self.counts(attempts[1][0], schedule)
        self.assertEqual(sum(counts.values()), 14)
        self.assertTrue(all(value >= 2 for value in counts.values()))
        created = p.add_result(date(2026, 1, 5), 7, ids, schedule, notes=[attempts[1][1]])
        self.assertEqual(created.problems, [attempts[1][1]])
    def test_load_revalidates_schedule_after_file_max_change(self):
        p, doctors = self.make_project(["Adam", "Barbora"], after_night=False)
        p.staffing = {"DENNI": {"vsedni": 1, "vikend": 1}, "NOCNI": {"vsedni": 0, "vikend": 0}}
        a, b = doctors
        teams = []
        for day in range(7):
            teams.extend([[a.id if day < 5 else b.id], []])
        schedule = p.add_schedule(date(2026, 1, 5), 7, [a.id, b.id], teams)
        self.assertEqual(schedule.problems, [])
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        path_value = tmp + "/project.json"
        p.save(path_value)
        data = p.to_dict()
        data["doktori"][0]["max_hodiny"] = 48
        with open(path_value, "w", encoding="utf-8") as file_name:
            json.dump(data, file_name, ensure_ascii=False)
        loaded = Project.load(path_value)
        self.assertTrue(any(
            "maximum je 48 h/týden" in problem
            for problem in loaded.schedules[0].problems
        ))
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
        schedule = med_find_all(attempts[0][0], limit=1)[0]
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
        self.assertTrue(any("maximum je 24 h/týden" in problem for problem in p.med_check(schedule)))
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
        p.set_availability(a.id, {0, 2}, {0, 2})
        p.shift_counts.append({
            "doktor": a.id, "druh": "min", "cislo": 2, "oblast": "tyden", "typ": "DENNI",
        })
        start = date(2026, 1, 5)
        cfg = p.build_config(start, 8, [a.id, b.id], processes=2)
        med_candidates(cfg)
        tasks, completed, reason = med_tasks(cfg, target_tasks=4)
        self.assertEqual(tasks, [])
        self.assertEqual(completed, [])
        self.assertIn("nejvýše 1 směnu", reason)
        self.assertIn("pravidlo vyžaduje alespoň 2", reason)
        self.assertEqual(med_find_all(cfg, limit=1), [])
    def test_limited_availability_seven_doctors_found_quickly(self):
        names = ["Adam", "Barbora", "Cyril", "David", "Eva", "Filip", "Gabriela"]
        p, doctors = self.make_project(names, after_night=True, min_hours=24)
        p.staffing = {"DENNI": {"vsedni": 2, "vikend": 2}, "NOCNI": {"vsedni": 1, "vikend": 1}}
        p.set_availability(doctors[0].id, {0, 2, 4}, {5, 6})
        p.set_availability(doctors[1].id, {1, 2, 3}, {1, 4, 6})
        p.set_availability(doctors[2].id, {0, 5}, {0, 2, 5})
        ids = [d.id for d in doctors]
        attempts = p.build_attempts(date(2026, 1, 5), 7, ids)
        self.assertIsNone(attempts[0][1])
        schedule = med_find_all(attempts[0][0], limit=1)[0]
        self.assertEqual(self.counts(attempts[0][0], schedule), {index: 3 for index in range(7)})
        attempts14 = p.build_attempts(date(2026, 1, 5), 14, ids)
        self.assertIsNone(attempts14[0][1])
        schedule14 = med_find_all(attempts14[0][0], limit=1)[0]
        self.assertEqual(len(schedule14), 28)
if __name__ == "__main__":
    unittest.main()
