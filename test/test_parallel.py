import os
import time
import unittest
from test.helpers import create_temp_dir, remove_temp_dir, fixture_path, wait_until_done, wait_for_condition, all_valid
from src.configuration import med_load_file
from src.solver import med_check
from src.controller import Controller
LARGE_CONFIGURATION = """obdobi 2026-01-05 7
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
        return Controller(logs_dir=os.path.join(tmp, "logs"), outputs_dir=os.path.join(tmp, "outputs"))
    def load(self, controller, path):
        controller.prepare_run(med_load_file(path))
    def save_config(self, tmp, name, text):
        path = os.path.join(tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path
    def test_vo1(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        r = self.create_controller(tmp)
        try:
            self.load(r, fixture_path("VO1.txt"))
            r.start_run()
            self.assertTrue(wait_until_done(r, 30))
            self.assertEqual(r.run.reason, "HOTOVO")
            self.assertEqual(r.run.found_total, 4)
            self.assertEqual(len(r.run.stored), 4)
            self.assertEqual(len(set(x[0] for x in r.run.stored)), 4)
            self.assertTrue(all_valid(r.config, r.run.stored))
        finally:
            r.shutdown()
    def test_r5x_no_solution(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        r = self.create_controller(tmp)
        try:
            self.load(r, fixture_path("R5X.txt"))
            output = r.start_run()
            self.assertIn("pátek", output)
            self.assertEqual(r.state, "HOTOVO")
            self.assertEqual(r.run.reason, "BEZ_RESENI")
            self.assertEqual(r.run.found_total, 0)
            self.assertEqual(r.run.stored, [])
        finally:
            r.shutdown()
    def test_vu3_limit_10(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        r = self.create_controller(tmp)
        try:
            self.load(r, fixture_path("VU3.txt"))
            r.start_run()
            self.assertTrue(wait_until_done(r, 30))
            self.assertEqual(r.run.reason, "LIMIT")
            self.assertEqual(r.run.found_total, 10)
            self.assertEqual(len(r.run.stored), 10)
            self.assertEqual(len(set(x[0] for x in r.run.stored)), 10)
            self.assertTrue(all_valid(r.config, r.run.stored))
        finally:
            r.shutdown()
    def test_limit_larger_than_solution_count(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        with open(fixture_path("VO1.txt"), encoding="utf-8") as f:
            text = f.read().replace("rezim BEZ", "rezim LIMIT 10")
        path = self.save_config(tmp, "vo1_limit.txt", text)
        r = self.create_controller(tmp)
        try:
            self.load(r, path)
            r.start_run()
            self.assertTrue(wait_until_done(r, 30))
            self.assertEqual(r.run.reason, "HOTOVO")
            self.assertEqual(r.run.found_total, 4)
            self.assertEqual(len(r.run.stored), 4)
            self.assertEqual(r.run.settings.mode, "LIMIT")
            self.assertEqual(r.run.settings.limit, 10)
        finally:
            r.shutdown()
    def test_o4v_limit_1(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        r = self.create_controller(tmp)
        try:
            self.load(r, fixture_path("O4V.txt"))
            r.start_run()
            self.assertTrue(wait_until_done(r, 30))
            self.assertEqual(r.run.reason, "LIMIT")
            self.assertEqual(r.run.found_total, 1)
            self.assertEqual(len(r.run.stored), 1)
            self.assertTrue(med_check(r.config, r.run.stored[0][0]))
        finally:
            r.shutdown()
    def test_timeout(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        path = self.save_config(tmp, "timeout.txt", LARGE_CONFIGURATION.format(mode="TIMEOUT 0.4", processes=2, max_store=10))
        r = self.create_controller(tmp)
        try:
            self.load(r, path)
            r.start_run()
            self.assertTrue(wait_until_done(r, 15))
            self.assertEqual(r.run.reason, "TIMEOUT")
            self.assertGreater(r.run.found_total, 0)
            self.assertLessEqual(len(r.run.stored), 10)
            self.assertTrue(all_valid(r.config, r.run.stored))
        finally:
            r.shutdown()
    def test_pause_resume_restart(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        path = self.save_config(tmp, "big.txt", LARGE_CONFIGURATION.format(mode="BEZ", processes=2, max_store=10))
        r = self.create_controller(tmp)
        try:
            self.load(r, path)
            r.start_run()
            self.assertTrue(wait_for_condition(r, lambda rr: rr.run.found_total >= 500, 10))
            r.pause_event()
            self.assertEqual(r.state, "PAUZA")
            time.sleep(0.2)
            last = -1
            stable_since = time.time()
            while time.time() - stable_since < 0.5:
                r.check_run()
                if r.run.found_total != last:
                    last = r.run.found_total
                    stable_since = time.time()
                time.sleep(0.02)
            n1 = r.run.found_total
            time.sleep(0.4)
            r.check_run()
            self.assertEqual(n1, r.run.found_total)
            text = r.state_text_value()
            self.assertIn("POZASTAVENO", text)
            r.resume()
            self.assertTrue(wait_for_condition(r, lambda rr: rr.run.found_total > n1 + 100, 10))
            first = list(r.run.processes)
            old_id = r.run.run_id
            r.restart()
            self.assertEqual(r.state, "BEZI")
            self.assertNotEqual(r.run.run_id, old_id)
            time.sleep(0.2)
            self.assertTrue(all(not p.is_alive() for p in first))
        finally:
            r.shutdown()
    def test_vt2_all_solutions(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        r = self.create_controller(tmp)
        try:
            self.load(r, fixture_path("VT2.txt"))
            r.start_run()
            self.assertTrue(wait_until_done(r, 120))
            self.assertEqual(r.run.reason, "HOTOVO")
            self.assertEqual(r.run.found_total, 4066278)
            self.assertEqual(len(r.run.stored), 100)
            self.assertTrue(all_valid(r.config, r.run.stored))
        finally:
            r.shutdown()
    def test_logs(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        r = self.create_controller(tmp)
        try:
            self.load(r, fixture_path("VO1.txt"))
            r.start_run()
            self.assertTrue(wait_until_done(r, 30))
            log_dir = r.run.log_dir
            with open(os.path.join(log_dir, "main.log"), encoding="utf-8") as f:
                main_log = f.read()
            self.assertIn("| START |", main_log)
            self.assertIn("| KONEC |", main_log)
            for i in (1, 2):
                path = os.path.join(log_dir, "worker-%d.log" % i)
                self.assertTrue(os.path.isfile(path))
        finally:
            r.shutdown()
if __name__ == "__main__":
    unittest.main()
