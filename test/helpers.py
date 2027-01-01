import os
import shutil
import sys
import time
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def create_temp_dir():
    base = os.path.join(PROJECT_DIR, "test", "_tmp")
    if not os.path.isdir(base):
        os.mkdir(base)
    number = 1
    while True:
        path_value = os.path.join(base, "tmp-%d-%d" % (int(time.time()), number))
        if not os.path.exists(path_value):
            os.mkdir(path_value)
            return path_value
        number += 1
def remove_temp_dir(path_value):
    if os.path.isdir(path_value):
        shutil.rmtree(path_value)
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)
from src.configuration import med_load_text
from src.solver import med_candidates, med_check
def fixture_path(name):
    return os.path.join(PROJECT_DIR, "test", "data", name)
def load_from_text(text):
    config = med_load_text(text.strip().splitlines(), "<test>")
    med_candidates(config)
    return config
def load_fixture(name):
    from src.configuration import med_load_file
    config = med_load_file(fixture_path(name))
    med_candidates(config)
    return config
def wait_until_done(controller, timeout=30):
    start = time.time()
    while controller.state in ("BEZI", "PAUZA") and time.time() - start < timeout:
        controller.check_run()
        time.sleep(0.01)
    controller.check_run()
    return controller.state == "HOTOVO"
def wait_for_condition(controller, condition_value, timeout=20):
    start = time.time()
    while controller.state in ("BEZI", "PAUZA") and time.time() - start < timeout:
        controller.check_run()
        if condition_value(controller):
            return True
        time.sleep(0.01)
    return False
def all_valid(config, stored):
    return all(med_check(config, schedule) for schedule, _ in stored)
