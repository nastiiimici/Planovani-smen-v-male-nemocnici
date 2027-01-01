"""Pomocné funkce pro testy.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import os
import sys
import time

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from src.configuration import load_configuration_from_text  # noqa: E402
from src.solver import prepare_candidates, validate_schedule  # noqa: E402


def fixture_path(name):
    # Ukázkové konfigurace pro testy jsou ve složce test/data, aby v data/
    # nezůstala žádná předvyplněná data pro uživatele.
    return os.path.join(PROJECT_DIR, "test", "data", name)


def load_from_text(text):
    """Načte konfiguraci z víceřádkového textu (bez souboru)."""
    configuration = load_configuration_from_text(text.strip().splitlines(), "<test>")
    prepare_candidates(configuration)
    return configuration


def load_fixture(name):
    from src.configuration import load_configuration
    configuration = load_configuration(fixture_path(name))
    prepare_candidates(configuration)
    return configuration


def wait_until_done(controller, timeout=30):
    """Volá check_run, dokud výpočet neskončí nebo nevyprší timeout."""
    start = time.monotonic()
    while controller.state in ("BEZI", "PAUZA") and time.monotonic() - start < timeout:
        controller.check_run()
        time.sleep(0.01)
    controller.check_run()
    return controller.state == "HOTOVO"


def wait_for_condition(controller, condition_value, timeout=20):
    start = time.monotonic()
    while controller.state in ("BEZI", "PAUZA") and time.monotonic() - start < timeout:
        controller.check_run()
        if condition_value(controller):
            return True
        time.sleep(0.01)
    return False


def all_valid(configuration, stored):
    return all(validate_schedule(configuration, schedule) for schedule, _ in stored)
