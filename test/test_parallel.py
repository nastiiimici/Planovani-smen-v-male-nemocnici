# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import os
import time
import unittest
from test.helpers import (
    create_temp_dir, remove_temp_dir, wait_until_done, wait_for_condition, all_valid,
    vo1_config, r5x_config, vu3_config, o4v_config, vt2_config, large_config,
)
from src.solver import schedule_is_valid
from src.controller import Controller
class TestParallel(unittest.TestCase):
    def create_controller(self, tmp):
        return Controller(logs_dir=os.path.join(tmp, "logs"))
    def test_vo1(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        r = self.create_controller(tmp)
        try:
            r.prepare_run(vo1_config())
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
            r.prepare_run(r5x_config())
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
            r.prepare_run(vu3_config())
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
        r = self.create_controller(tmp)
        try:
            r.prepare_run(vo1_config(mode=("LIMIT", 10)))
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
            r.prepare_run(o4v_config())
            r.start_run()
            self.assertTrue(wait_until_done(r, 30))
            self.assertEqual(r.run.reason, "LIMIT")
            self.assertEqual(r.run.found_total, 1)
            self.assertEqual(len(r.run.stored), 1)
            self.assertTrue(schedule_is_valid(r.config, r.run.stored[0][0]))
        finally:
            r.shutdown()
    def test_timeout(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        r = self.create_controller(tmp)
        try:
            r.prepare_run(large_config(mode=("TIMEOUT", 0.4), processes=2, max_store=10))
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
        r = self.create_controller(tmp)
        try:
            r.prepare_run(large_config(mode=("BEZ", None), processes=2, max_store=10))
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
            text = r.status_text()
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
            r.prepare_run(vt2_config())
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
            r.prepare_run(vo1_config())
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
