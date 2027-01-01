# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import os
import shutil
import sys
import time
from datetime import date, timedelta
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
from src.configuration import DAY, NIGHT
from src.project import Project, Doctor
from src.solver import prepare_candidates, schedule_is_valid
DEFAULT_START = date(2026, 1, 5)
def add_test_doctor(project, first_name, last_name="Test", phone="", email="",
                    qualifications=None, availability=None, days_off=None,
                    max_hours=None, min_hours=24):
    doctor_id_value = max([doctor.id for doctor in project.doctors], default=0) + 1
    doctor = Doctor(
        doctor_id_value, first_name, last_name, phone, email,
        qualifications=qualifications or [], availability=availability,
        days_off=days_off, max_hours=max_hours, min_hours=min_hours,
    )
    project.doctors.append(doctor)
    return doctor
def set_availability(project, doctor_id_value, day_shift, night_shift):
    doctor = project.find_doctor(doctor_id_value)
    if doctor is None:
        raise ValueError("Lékař s číslem %s neexistuje." % doctor_id_value)
    day_shift = set(day_shift)
    night_shift = set(night_shift)
    if not day_shift and not night_shift:
        raise ValueError("Musíš vybrat alespoň jeden den alespoň pro denní nebo noční směnu.")
    doctor.availability = [day_shift, night_shift]
    return doctor
def add_test_day_off(project, doctor_id_value, date_from, date_to, shift=None):
    doctor = project.find_doctor(doctor_id_value)
    if doctor is None:
        raise ValueError("Lékař s číslem %s neexistuje." % doctor_id_value)
    if date_to < date_from:
        raise ValueError("Konec volna je před začátkem.")
    doctor.days_off.append({"od": date_from, "do": date_to, "smena": shift})
    return doctor
def make_project(names, quals=None, after_night=False, max_per_day=1,
                 day_weekday=1, day_weekend=1, night_weekday=1, night_weekend=1, min_hours=0):
    project = Project("Testovaci nemocnice")
    for index, name in enumerate(names, start=1):
        qualifications = (quals or {}).get(name, [])
        add_test_doctor(
            project, name, "Test", "+420 777 123 45%d" % index,
            "%s@test.cz" % name.lower(), qualifications, min_hours=min_hours,
        )
    project.after_night = after_night
    project.max_per_day = max_per_day
    project.staffing = {
        "DENNI": {"vsedni": day_weekday, "vikend": day_weekend},
        "NOCNI": {"vsedni": night_weekday, "vikend": night_weekend},
    }
    return project
def doctor_id(project, name):
    for doctor in project.doctors:
        if doctor.first_name == name:
            return doctor.id
    raise ValueError(name)
def set_unavailable(project, name, days, shift=None):
    doctor = project.find_doctor(doctor_id(project, name))
    shifts = (DAY, NIGHT) if shift is None else (shift,)
    for shift_value in shifts:
        doctor.availability[shift_value] = doctor.availability[shift_value] - set(days)
def set_only_shift(project, name, shift):
    doctor = project.find_doctor(doctor_id(project, name))
    doctor.availability[1 - shift] = set()
def build_config(project, days=1, start=DEFAULT_START, processes=2,
                 mode=("BEZ", None), max_store=None):
    config = project.build_config(start, days, [d.id for d in project.doctors], processes=processes)
    config.settings = {"rezim": mode, "procesy": processes, "max_ulozit": max_store}
    prepare_candidates(config)
    return config
def add_count(project, name, kind, number, area="tyden", type_value="vse"):
    project.shift_counts.append({
        "doktor": doctor_id(project, name), "druh": kind, "cislo": number,
        "oblast": area, "typ": type_value,
    })
def vo1_config(mode=("BEZ", None), max_store=None, processes=2):
    project = make_project(["Adam", "Barbora"])
    return build_config(project, days=2, processes=processes, mode=mode, max_store=max_store)
def r5x_config():
    project = make_project(
        ["Adam", "Barbora", "Cyril", "David", "Eva", "Filip"],
        day_weekday=2, day_weekend=2, night_weekday=2, night_weekend=2,
    )
    for name in ("Adam", "Barbora", "Cyril", "David"):
        set_unavailable(project, name, [4])
    return build_config(project, days=7)
def vu3_config(processes=4, mode=("LIMIT", 10), max_store=None):
    project = make_project(
        ["Adam", "Barbora", "Cyril", "David", "Eva", "Filip", "Gabriela", "Hana"],
        quals={
            "Adam": ["chirurgie"], "Barbora": ["chirurgie"], "Cyril": ["chirurgie"],
            "Gabriela": ["chirurgie", "intenzivní medicína"], "Hana": ["anesteziologie"],
        },
        day_weekday=2, day_weekend=2, night_weekday=2, night_weekend=2,
    )
    for shift_name in ("DENNI", "NOCNI"):
        project.requirements.append({
            "smena": shift_name, "dny": "vse", "kvalifikace": "chirurgie", "minimum": 1,
        })
    project.companions.append({
        "doktor": doctor_id(project, "David"),
        "spolecnici": [doctor_id(project, "Adam"), doctor_id(project, "Gabriela")],
    })
    project.pairs.append({
        "doktor1": doctor_id(project, "Barbora"), "doktor2": doctor_id(project, "Cyril"),
        "druh": "nesmi_spolu",
    })
    set_unavailable(project, "Eva", [1, 3])
    set_unavailable(project, "Filip", [5, 6])
    project.series.append({"doktor": doctor_id(project, "Gabriela"), "druh": "max_noci", "cislo": 1})
    set_only_shift(project, "Hana", DAY)
    return build_config(project, days=7, processes=processes, mode=mode, max_store=max_store)
def o4v_config(processes=4, mode=("LIMIT", 1), max_store=None):
    names = ["Adam", "Barbora", "Cyril", "David", "Eva", "Filip", "Gabriela", "Hana", "Ivan", "Jana"]
    project = make_project(
        names, day_weekday=3, day_weekend=2, night_weekday=2, night_weekend=2,
    )
    add_test_day_off(
        project, doctor_id(project, "Adam"),
        DEFAULT_START + timedelta(days=7), DEFAULT_START + timedelta(days=13),
    )
    set_unavailable(project, "Barbora", [0])
    add_test_day_off(project, doctor_id(project, "Barbora"), date(2026, 1, 26), date(2026, 1, 26))
    add_test_day_off(
        project, doctor_id(project, "Cyril"), DEFAULT_START, DEFAULT_START + timedelta(days=13), NIGHT,
    )
    add_count(project, "David", "max", 8, area="celkem")
    project.pairs.append({
        "doktor1": doctor_id(project, "Eva"), "doktor2": doctor_id(project, "Filip"),
        "druh": "spolu_jen", "dny": "vikend",
    })
    project.series.append({"doktor": doctor_id(project, "Gabriela"), "druh": "max_dni", "cislo": 3})
    add_count(project, "Hana", "min", 1, area="tyden", type_value="DENNI")
    project.preferences.append({"doktor": doctor_id(project, "Ivan"), "smena": "NOCNI", "dny": "vse"})
    project.preferences.append({"doktor": doctor_id(project, "Jana"), "smena": "DENNI", "dny": "vse"})
    return build_config(project, days=28, processes=processes, mode=mode, max_store=max_store)
def vt2_config(processes=4, mode=("BEZ", None), max_store=100):
    project = make_project(["Adam", "Barbora", "Cyril", "David", "Eva"], after_night=True)
    set_unavailable(project, "Adam", [0, 2])
    set_unavailable(project, "Barbora", [5, 6])
    set_only_shift(project, "Cyril", NIGHT)
    add_count(project, "David", "min", 2)
    add_count(project, "Eva", "max", 3)
    return build_config(project, days=7, processes=processes, mode=mode, max_store=max_store)
def sample_config(processes=4, mode=("TIMEOUT", 20), max_store=200):
    project = make_project(
        ["Adam", "Barbora", "Cyril", "David", "Eva", "Filip"],
        after_night=True, day_weekday=2, day_weekend=2,
    )
    add_count(project, "Adam", "max", 3)
    add_count(project, "Barbora", "max", 3)
    return build_config(project, days=7, processes=processes, mode=mode, max_store=max_store)
def large_config(mode=("BEZ", None), processes=2, max_store=10):
    project = make_project(
        ["Adam", "Barbora", "Cyril", "David", "Eva", "Filip"],
        after_night=True, day_weekday=2, day_weekend=2,
    )
    return build_config(project, days=7, processes=processes, mode=mode, max_store=max_store)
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
    return all(schedule_is_valid(config, schedule) for schedule, _ in stored)
