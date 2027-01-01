"""Integrační testy: skutečné pracovní procesy, režimy, ovládání, logy a exporty.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import os
import tempfile
import time
import unittest

from test.helpers import (
    PROJECT_DIR, wait_until_done, wait_for_condition, load_fixture,
    all_valid, fixture_path,
)
from src.solver import validate_schedule
from src.log_manager import find_incomplete_runs
from src.controller import Controller

LARGE_CONFIGURATION = """# Velká úloha pro testování ovládání
obdobi 2026-01-05 7
lekar Adam
lekar Barbora
lekar Cyril
lekar David
lekar Eva
lekar Filip
pokryti DENNI vse 2
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo po_noci_zadna_denni
rezim {mode}
procesy {processes}
max_ulozit {max_store}
"""


class TestParallel(unittest.TestCase):

    def create_controller(self, tmp):
        output = []
        r = Controller(
            logs_dir=os.path.join(tmp, "logs"),
            outputs_dir=os.path.join(tmp, "outputs"),
            printer=output.append,
        )
        r._test_output = output
        return r

    def log_configuration(self, tmp, name, text):
        path_value = os.path.join(tmp, name)
        with open(path_value, "w", encoding="utf-8") as f:
            f.write(text)
        return path_value

    def test_vo1_parallel(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.create_controller(tmp)
            try:
                r.load_action(fixture_path("VO1.txt"))
                self.assertEqual(r.state, "PRIPRAVENO")
                self.assertIn("Spuštěn výpočet", r.start())
                self.assertTrue(wait_until_done(r, 30))
                self.assertEqual(r.state, "HOTOVO")
                self.assertEqual(r.run.reason, "HOTOVO")
                self.assertEqual(r.run.found_total, 4)
                self.assertEqual(len(r.run.stored), 4)
                self.assertEqual(len(set(x[0] for x in r.run.stored)), 4)
                self.assertTrue(all_valid(r.configuration, r.run.stored))
                self.assertIn("HOTOVO", r._test_output[-1])
            finally:
                r.shutdown()

    def test_r5x_no_solution(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.create_controller(tmp)
            try:
                r.load_action(fixture_path("R5X.txt"))
                output = r.start()
                self.assertIn("Žádné přípustné řešení", output)
                self.assertIn("pátek", output)
                self.assertEqual(r.state, "HOTOVO")
                self.assertEqual(r.run.reason, "BEZ_RESENI")
                self.assertEqual(r.run.found_total, 0)
                self.assertEqual(r.run.stored, [])
                self.assertEqual(r.run.pids, {})  # žádné procesy nebyly potřeba
            finally:
                r.shutdown()

    def test_vu3_limit_10(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.create_controller(tmp)
            try:
                r.load_action(fixture_path("VU3.txt"))
                r.start()
                self.assertTrue(wait_until_done(r, 30))
                self.assertEqual(r.run.reason, "LIMIT")
                self.assertEqual(r.run.found_total, 10)
                self.assertEqual(len(r.run.stored), 10)
                self.assertEqual(len(set(x[0] for x in r.run.stored)), 10)
                self.assertTrue(all_valid(r.configuration, r.run.stored))
            finally:
                r.shutdown()

    def test_limit_larger_than_solution_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(fixture_path("VO1.txt"), encoding="utf-8") as f:
                text = f.read().replace("rezim BEZ", "rezim LIMIT 10")
            path_value = self.log_configuration(tmp, "vo1_limit.txt", text)
            r = self.create_controller(tmp)
            try:
                r.load_action(path_value)
                r.start()
                self.assertTrue(wait_until_done(r, 30))
                self.assertEqual(r.run.reason, "HOTOVO")
                self.assertEqual(r.run.found_total, 4)
                self.assertEqual(len(r.run.stored), 4)
                self.assertEqual(r.run.settings.mode, "LIMIT")
                self.assertEqual(r.run.settings.limit, 10)
            finally:
                r.shutdown()

    def test_o4v_limit_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.create_controller(tmp)
            try:
                r.load_action(fixture_path("O4V.txt"))
                r.start()
                self.assertTrue(wait_until_done(r, 30))
                self.assertEqual(r.run.reason, "LIMIT")
                self.assertEqual(r.run.found_total, 1)
                self.assertEqual(len(r.run.stored), 1)
                self.assertTrue(validate_schedule(r.configuration, r.run.stored[0][0]))
            finally:
                r.shutdown()

    def test_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            path_value = self.log_configuration(
                tmp, "velka_timeout.txt",
                LARGE_CONFIGURATION.format(mode="TIMEOUT 0.4", processes=2, max_store=10),
            )
            r = self.create_controller(tmp)
            try:
                r.load_action(path_value)
                r.start()
                self.assertTrue(wait_until_done(r, 15))
                self.assertEqual(r.run.reason, "TIMEOUT")
                self.assertGreaterEqual(r.run.time_value, 0.35)
                self.assertLess(r.run.time_value, 8.0)
                self.assertGreater(r.run.found_total, 0)
                self.assertLessEqual(len(r.run.stored), 10)
                self.assertTrue(all_valid(r.configuration, r.run.stored))
                self.assertIn("Vypršel časový limit", r._test_output[-1])
            finally:
                r.shutdown()

    def test_pause_resume_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path_value = self.log_configuration(
                tmp, "velka.txt",
                LARGE_CONFIGURATION.format(mode="BEZ", processes=2, max_store=10),
            )
            r = self.create_controller(tmp)
            first_processes = []
            try:
                r.load_action(path_value)
                r.start()
                self.assertTrue(wait_for_condition(r, lambda rr: rr.run.found_total >= 500, 10))
                self.assertIn("pozastaven", r.pause_event())
                self.assertEqual(r.state, "PAUZA")
                # Počkáme, až dorazí případné již odeslané dávky, a pak ověříme, že se počet nemění.
                time.sleep(0.2)
                last = -1
                stable_since = time.monotonic()
                while time.monotonic() - stable_since < 0.5:
                    r.check_run()
                    if r.run.found_total != last:
                        last = r.run.found_total
                        stable_since = time.monotonic()
                    time.sleep(0.02)
                n1 = r.run.found_total
                time.sleep(0.4)
                r.check_run()
                n2 = r.run.found_total
                self.assertEqual(n1, n2, "Během pauzy nesmí přibývat řešení.")
                state_text = r.state_text_value()
                self.assertIn("POZASTAVENO", state_text)
                self.assertIn("pauza", state_text)
                self.assertIn("pokračuje", r.resume())
                self.assertTrue(wait_for_condition(r, lambda rr: rr.run.found_total > n2 + 100, 10))
                first_processes = list(r.run.processes)
                old_run = r.run.run_id
                output = r.restart()
                self.assertIn("Restartuji", output)
                self.assertEqual(r.state, "BEZI")
                self.assertNotEqual(r.run.run_id, old_run)
                time.sleep(0.2)
                self.assertTrue(all(not p.is_alive() for p in first_processes))
                second_processes = list(r.run.processes)
                r.shutdown()
                self.assertTrue(all(not p.is_alive() for p in second_processes))
            finally:
                r.shutdown()

    def test_load_during_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            path_value = self.log_configuration(
                tmp, "velka.txt",
                LARGE_CONFIGURATION.format(mode="BEZ", processes=2, max_store=10),
            )
            bad_sample = self.log_configuration(tmp, "chybna.txt", "obdobi 2026-01-05 2\nlekar Adam\n")
            r = self.create_controller(tmp)
            try:
                r.load_action(path_value)
                r.start()
                self.assertTrue(wait_for_condition(r, lambda rr: rr.run.found_total > 100, 10))
                processes = list(r.run.processes)
                # Neplatná konfigurace nesmí zastavit běžící výpočet.
                answer = r.load_action(bad_sample)
                self.assertIn("CHYBA", answer)
                self.assertEqual(r.state, "BEZI")
                self.assertTrue(all(p.is_alive() for p in processes))
                # Platná konfigurace starý výpočet zastaví a čeká na start.
                answer = r.load_action(fixture_path("VO1.txt"))
                self.assertIn("Načtena konfigurace", answer)
                self.assertIn("zastaven", answer)
                self.assertEqual(r.state, "PRIPRAVENO")
                self.assertTrue(all(not p.is_alive() for p in processes))
                r.start()
                self.assertTrue(wait_until_done(r, 30))
                self.assertEqual(r.run.found_total, 4)
            finally:
                r.shutdown()

    def test_vt2_all_solutions_exact_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.create_controller(tmp)
            try:
                r.load_action(fixture_path("VT2.txt"))
                r.start()
                self.assertTrue(wait_until_done(r, 120))
                self.assertEqual(r.run.reason, "HOTOVO")
                self.assertEqual(r.run.found_total, 4066278)
                self.assertEqual(len(r.run.stored), 100)
                self.assertEqual(len(set(x[0] for x in r.run.stored)), 100)
                self.assertTrue(all_valid(r.configuration, r.run.stored))
            finally:
                r.shutdown()

    def test_logs_and_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.create_controller(tmp)
            try:
                r.load_action(fixture_path("VO1.txt"))
                r.start()
                self.assertTrue(wait_until_done(r, 30))
                # Logy
                log_dir = r.run.log_dir
                with open(os.path.join(log_dir, "main.log"), encoding="utf-8") as f:
                    main_log = f.read()
                self.assertIn("| START |", main_log)
                self.assertIn("| SPUSTENI |", main_log)
                self.assertIn("| KONEC |", main_log)
                self.assertIn("HOTOVO", main_log)
                for i in (1, 2):
                    path_value = os.path.join(log_dir, "worker-%d.log" % i)
                    self.assertTrue(os.path.isfile(path_value))
                    with open(path_value, encoding="utf-8") as f:
                        content = f.read()
                    self.assertIn("| START |", content)
                    self.assertIn("| KONEC |", content)
                self.assertEqual(find_incomplete_runs(os.path.join(tmp, "logs")), [])
                # Simulace nedokončeného běhu (bez řádku KONEC).
                fake_value = os.path.join(tmp, "logs", "run-unfinished")
                os.makedirs(fake_value)
                with open(os.path.join(fake_value, "main.log"), "w", encoding="utf-8") as f:
                    f.write("2026-01-01 10:00:00.000 | PID 1 | MainProcess | MainThread | START | x\n")
                incomplete_runs_list = find_incomplete_runs(os.path.join(tmp, "logs"))
                self.assertEqual(len(incomplete_runs_list), 1)
                self.assertEqual(incomplete_runs_list[0][0], "run-unfinished")
                # Výpis, uložení a kalendář
                self.assertIn("Rozpis č. 1", r.command_list("1"))
                self.assertIn("Celkem uloženo 4", r.command_list("vse"))
                self.assertIn("CHYBA", r.command_list("99"))
                address = os.path.join(tmp, "export")
                output = r.command_save(address)
                self.assertIn("HTML přehled", output)
                self.assertTrue(os.path.isfile(os.path.join(address, "overview.html")))
                self.assertTrue(os.path.isfile(os.path.join(address, "schedule.csv")))
                self.assertEqual(len(os.listdir(os.path.join(address, "calendar"))), 2)
                calendar_address = os.path.join(tmp, "kal")
                output = r.command_calendar(["calendar", "1", calendar_address])
                self.assertIn("Vytvořeno 2 souborů", output)
                self.assertTrue(os.path.isfile(os.path.join(calendar_address, "Adam.ics")))
                self.assertIn("Logy běhu", r.command_log())
            finally:
                r.shutdown()


if __name__ == "__main__":
    unittest.main()
