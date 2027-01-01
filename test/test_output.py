import os
import unittest
from test.helpers import create_temp_dir, remove_temp_dir, vo1_config
from src.solver import med_find_all
from src.output import med_time, med_calendar
class TestOutput(unittest.TestCase):
    def setUp(self):
        self.k = vo1_config()
        self.schedule = med_find_all(self.k, limit=1)[0]
    def test_format_time(self):
        self.assertEqual(med_time(1.2356), "1,236 s")
    def test_calendar(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        files = med_calendar(self.k, self.schedule, tmp, number=1, run_id="test")
        self.assertEqual(len(files), 2)
        self.assertEqual(sorted(os.path.basename(x) for x in files), ["Adam_Test.ics", "Barbora_Test.ics"])
        uids = set()
        for doctor, name in enumerate(self.k.doctor_list):
            with open(os.path.join(tmp, name.replace(" ", "_") + ".ics"), encoding="utf-8") as f:
                text = f.read()
            self.assertTrue(text.startswith("BEGIN:VCALENDAR"))
            self.assertIn("VERSION:2.0", text)
            events = text.count("BEGIN:VEVENT")
            self.assertEqual(events, sum(1 for team in self.schedule if doctor in team))
            for line in text.splitlines():
                if line.startswith("UID:"):
                    self.assertNotIn(line, uids)
                    uids.add(line)
        self.assertEqual(len(uids), 4)
if __name__ == "__main__":
    unittest.main()
