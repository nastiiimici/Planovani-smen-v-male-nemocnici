# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import unittest
from datetime import date
from test.helpers import make_project, build_config, doctor_id, set_unavailable
from src.validation import check_teams, diagnose
from src.solver import prepare_candidates
def base_config():
    return build_config(make_project(["Adam", "Barbora"], after_night=True), days=2)
class TestValidation(unittest.TestCase):
    def errors(self, config, teams):
        return "\n".join(check_teams(config, teams))
    def test_valid_and_invalid_schedule(self):
        k = base_config()
        self.assertEqual(check_teams(k, ((1,), (0,), (1,), (0,))), [])
        errors = self.errors(k, ((1,), (0,), (0,), (1,)))
        self.assertIn("Po noční službě", errors)
        self.assertIn("nemůže", errors)
    def test_missing_and_extra_doctor(self):
        k = base_config()
        errors = self.errors(k, ((), (0,), (1,), (0,)))
        self.assertIn("chybí 1 lékař", errors)
        errors = self.errors(k, ((1, 0), (0,), (1,), (0,)))
        self.assertIn("příliš mnoho lékařů", errors)
        self.assertIn("maximum na den je 1", errors)
    def test_duplicate_and_invalid_index(self):
        project = make_project(["Adam", "Barbora"], day_weekday=2, day_weekend=2, night_weekday=0, night_weekend=0)
        k = build_config(project, days=1)
        errors = self.errors(k, ((0, 0), ()))
        self.assertIn("vícekrát", errors)
        errors = self.errors(k, ((0, 99), ()))
        self.assertIn("neplatný lékař", errors)
    def test_max_per_day(self):
        k = build_config(make_project(["Adam", "Barbora"]), days=1)
        errors = self.errors(k, ((0,), (0,)))
        self.assertIn("má 2 služby", errors)
        self.assertIn("maximum na den je 1", errors)
        self.assertEqual(check_teams(k, ((0,), (1,))), [])
    def test_ban_day(self):
        project = make_project(["Adam", "Barbora"], night_weekday=0, night_weekend=0)
        set_unavailable(project, "Adam", [0])
        k = build_config(project, days=2)
        errors = self.errors(k, ((0,), (), (1,), ()))
        self.assertIn("Adam Test na tuto směnu nemůže", errors)
        errors = self.errors(k, ((1,), (), (0,), ()))
        self.assertNotIn("nemůže", errors)
    def test_qualifications(self):
        project = make_project(
            ["Adam", "Barbora", "Cyril"], quals={"Adam": ["chirurgie"]},
            day_weekday=2, day_weekend=2, night_weekday=0, night_weekend=0,
        )
        project.requirements.append({"smena": "DENNI", "dny": "vse", "kvalifikace": "chirurgie", "minimum": 1})
        k = build_config(project, days=1)
        errors = self.errors(k, ((1, 2), ()))
        self.assertIn("chybí lékař s kvalifikací 'chirurgie'", errors)
        self.assertEqual(check_teams(k, ((0, 1), ())), [])
    def test_pairs_and_companion(self):
        project = make_project(["Adam", "Barbora", "David"], day_weekday=2, day_weekend=2, night_weekday=0, night_weekend=0)
        project.pairs.append({"doktor1": 1, "doktor2": 2, "druh": "nesmi_spolu"})
        k = build_config(project, days=1)
        self.assertIn("nesmějí být na stejné směně", self.errors(k, ((0, 1), ())))
        project2 = make_project(["Adam", "Barbora"], day_weekday=2, day_weekend=2, night_weekday=0, night_weekend=0)
        project2.pairs.append({"doktor1": 1, "doktor2": 2, "druh": "spolu_jen", "dny": "vikend"})
        k2 = build_config(project2, days=1)
        self.assertIn("mohou být spolu jen", self.errors(k2, ((0, 1), ())))
        k3 = build_config(project2, days=1, start=date(2026, 1, 10))
        self.assertEqual(check_teams(k3, ((0, 1), ())), [])
        project3 = make_project(["Adam", "David", "Barbora"], day_weekday=2, day_weekend=2, night_weekday=0, night_weekend=0)
        project3.companions.append({"doktor": doctor_id(project3, "David"), "spolecnici": [doctor_id(project3, "Adam")]})
        k4 = build_config(project3, days=1)
        self.assertIn("David Test smí být na směně jen s někým z: Adam Test", self.errors(k4, ((1, 2), ())))
        self.assertEqual(check_teams(k4, ((0, 1), ())), [])
    def test_shift_counts_total_and_week(self):
        project = make_project(["Adam", "Barbora"], night_weekday=0, night_weekend=0)
        project.shift_counts.append({"doktor": 1, "druh": "min", "cislo": 2, "oblast": "celkem", "typ": "vse"})
        k = build_config(project, days=2)
        self.assertIn("musí mít alespoň 2", self.errors(k, ((1,), (), (1,), ())))
        self.assertEqual(check_teams(k, ((0,), (), (0,), ())), [])
        project2 = make_project(["Adam", "Barbora"], night_weekday=0, night_weekend=0)
        project2.shift_counts.append({"doktor": 1, "druh": "max", "cislo": 1, "oblast": "tyden", "typ": "vse"})
        k2 = build_config(project2, days=2)
        self.assertIn("maximum je 1", self.errors(k2, ((0,), (), (0,), ())))
        self.assertEqual(check_teams(k2, ((0,), (), (1,), ())), [])
        project3 = make_project(["Adam", "Barbora"])
        project3.shift_counts.append({"doktor": 1, "druh": "max", "cislo": 0, "oblast": "celkem", "typ": "NOCNI"})
        k3 = build_config(project3, days=1)
        self.assertIn("max", self.errors(k3, ((1,), (0,))).lower())
        self.assertEqual(check_teams(k3, ((0,), (1,))), [])
    def test_series(self):
        project = make_project(["Adam", "Barbora"], night_weekday=0, night_weekend=0)
        project.series.append({"doktor": 1, "druh": "max_dni", "cislo": 2})
        k = build_config(project, days=3)
        self.assertEqual(check_teams(k, ((0,), (), (0,), (), (1,), ())), [])
        errors = self.errors(k, ((0,), (), (0,), (), (0,), ()))
        self.assertIn("3 dní po sobě", errors)
        project2 = make_project(["Adam", "Barbora"], day_weekday=0, day_weekend=0)
        project2.series.append({"doktor": 1, "druh": "max_noci", "cislo": 1})
        k2 = build_config(project2, days=2)
        self.assertIn("2 nocí po sobě", self.errors(k2, ((), (0,), (), (0,))))
        self.assertEqual(check_teams(k2, ((), (0,), (), (1,))), [])
    def test_diagnostics_qualification(self):
        project = make_project(
            ["Adam", "Barbora"], quals={"Adam": ["chirurgie"]},
            day_weekday=1, day_weekend=1, night_weekday=0, night_weekend=0,
        )
        set_unavailable(project, "Adam", range(7))
        project.requirements.append({"smena": "DENNI", "dny": "vse", "kvalifikace": "chirurgie", "minimum": 1})
        k = build_config(project, days=1)
        problems = diagnose(k)
        text = "\n".join(problems)
        self.assertIn("chybí kvalifikace 'chirurgie'", text)
        self.assertIn("Barbora Test", text)
    def test_diagnostics_weekend_without_operator(self):
        k = build_config(make_project(["Adam"]), days=1, start=date(2026, 1, 10))
        prepare_candidates(k)
        problems = diagnose(k)
        text = "\n".join(problems)
        self.assertIn("sobota", text)
        self.assertIn("chybí", text)
if __name__ == "__main__":
    unittest.main()
