"""Pomocné funkce pro testy.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import os
import shutil
import sys
import time

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def create_temp_dir():
    """Vytvoří dočasnou složku pro test."""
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
    """Smaže dočasnou složku včetně obsahu (shutil.rmtree je z učiva 13.7)."""
    if os.path.isdir(path_value):
        shutil.rmtree(path_value)
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from src.configuration import med_load_configuration_from_text  # noqa: E402
from src.solver import med_prepare_candidates, med_validate_schedule  # noqa: E402


def fixture_path(name):
    # Ukázkové konfigurace pro testy jsou ve složce test/data, aby v data/
    # nezůstala žádná předvyplněná data pro uživatele.
    return os.path.join(PROJECT_DIR, "test", "data", name)


def load_from_text(text):
    """Načte konfiguraci z víceřádkového textu (bez souboru)."""
    configuration = med_load_configuration_from_text(text.strip().splitlines(), "<test>")
    med_prepare_candidates(configuration)
    return configuration


def load_fixture(name):
    from src.configuration import med_load_configuration
    configuration = med_load_configuration(fixture_path(name))
    med_prepare_candidates(configuration)
    return configuration


def wait_until_done(controller, timeout=30):
    """Volá check_run, dokud výpočet neskončí nebo nevyprší timeout."""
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


def all_valid(configuration, stored):
    return all(med_validate_schedule(configuration, schedule) for schedule, _ in stored)
