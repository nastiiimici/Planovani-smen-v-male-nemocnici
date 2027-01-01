# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import json
from .configuration import DAY, NIGHT, normalize_text
from .project import (
    Project, Doctor, parse_date, validate_phone, validate_email, normalize_qualifications,
    parse_min_hours, parse_max_hours, normalize_range, normalize_qualification,
)
TOP_KEYS = {
    "nazev", "obdobi", "vybrani_doktori", "vystup", "procesy", "obsazeni",
    "max_sluzeb_denne", "zakaz_denni_po_nocni", "doktori", "pravidla",
    "rezim", "spravedlive_rozdeleni", "max_ulozit",
}
DOCTOR_KEYS = {
    "id", "jmeno", "prijmeni", "telefon", "email", "kvalifikace",
    "minimum_hodin_tydne", "maximum_hodin_tydne", "dostupnost", "volno",
}
RULE_KEYS = {
    "pocty", "serie", "dvojice", "spolecnici", "pozadavky", "preference",
}
def _fail(path, message):
    raise ValueError("Chyba v JSONu – %s: %s" % (path, message))
def _object(value, path):
    if not isinstance(value, dict):
        _fail(path, "musí to být objekt {...}.")
    return value
def _list(value, path):
    if not isinstance(value, list):
        _fail(path, "musí to být seznam [...].")
    return value
def _check_keys(data, allowed, path):
    for key in data:
        if key not in allowed:
            _fail(path, "neznámý klíč '%s'. Povolené klíče: %s." % (
                key, ", ".join(sorted(allowed))))
def _string(value, path, allow_empty=False):
    if not isinstance(value, str):
        _fail(path, "musí to být text v uvozovkách.")
    value = value.strip()
    if not value and not allow_empty:
        _fail(path, "nesmí být prázdné.")
    return value
def _int_value(value, path, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(path, "musí to být celé číslo.")
    if value < minimum or value > maximum:
        _fail(path, "musí být od %d do %d." % (minimum, maximum))
    return value
def _bool_value(value, path):
    if not isinstance(value, bool):
        _fail(path, "musí být true nebo false.")
    return value
def _choice(value, path, choices):
    if not isinstance(value, str) or value.strip().lower() not in choices:
        _fail(path, "povolené hodnoty jsou: %s." % ", ".join(sorted(choices)))
    return value.strip().lower()
def _parse_days(value, path):
    days = set()
    for index, day in enumerate(_list(value, path), start=1):
        if isinstance(day, bool) or not isinstance(day, int) or day < 0 or day > 6:
            _fail("%s[%d]" % (path, index), "den musí být celé číslo 0–6 (0 = pondělí, 6 = neděle).")
        days.add(day)
    return days
def _doctor_label(index, data):
    first_name = data.get("jmeno", "")
    last_name = data.get("prijmeni", "")
    if isinstance(first_name, str) and isinstance(last_name, str):
        full_name = ("%s %s" % (first_name, last_name)).strip()
        if full_name:
            return "doktor %d (%s)" % (index, full_name)
    return "doktor %d" % index
def _load_doctor(project, data, index, used_ids):
    label = _doctor_label(index, data)
    _object(data, label)
    _check_keys(data, DOCTOR_KEYS, label)
    if "id" not in data:
        _fail(label, "chybí 'id'.")
    doctor_id = _int_value(data["id"], label + ".id", 1, 100000)
    if doctor_id in used_ids:
        _fail(label, "id %d už používá jiný lékař." % doctor_id)
    used_ids.add(doctor_id)
    if "jmeno" not in data:
        _fail(label, "chybí 'jmeno'.")
    first_name = _string(data["jmeno"], label + ".jmeno")
    if "prijmeni" not in data:
        _fail(label, "chybí 'prijmeni'.")
    last_name = _string(data["prijmeni"], label + ".prijmeni")
    new_name = normalize_text(("%s %s" % (first_name, last_name)).strip()).lower()
    for doctor in project.doctors:
        if normalize_text(doctor.name).lower() == new_name:
            _fail(label, "lékař '%s %s' už v projektu je. Použij jiné jméno." % (
                first_name, last_name))
    phone_value = data.get("telefon", "")
    if phone_value is None:
        phone_value = ""
    phone_value = _string(phone_value, label + ".telefon", allow_empty=True)
    if phone_value:
        try:
            phone = validate_phone(phone_value)
        except ValueError as error:
            _fail(label + ".telefon", str(error))
    else:
        phone = ""
    email_value = data.get("email", "")
    if email_value is None:
        email_value = ""
    email_value = _string(email_value, label + ".email", allow_empty=True)
    if email_value:
        try:
            email = validate_email(email_value)
        except ValueError as error:
            _fail(label + ".email", str(error))
    else:
        email = ""
    qualifications_value = data.get("kvalifikace", [])
    try:
        qualifications = normalize_qualifications(qualifications_value)
    except ValueError as error:
        _fail(label + ".kvalifikace", str(error))
    try:
        min_hours = parse_min_hours(data.get("minimum_hodin_tydne", 0))
        max_hours = parse_max_hours(data.get("maximum_hodin_tydne"))
        if max_hours is not None and min_hours > 0 and max_hours < min_hours:
            _fail(label, "maximum lékaře (%d h/týden) je menší než jeho minimum (%d h/týden)." % (
                max_hours, min_hours))
    except ValueError as error:
        if str(error).startswith("Chyba v JSONu"):
            raise
        _fail(label, str(error))
    availability_value = data.get("dostupnost")
    if availability_value is None:
        day_days = set(range(7))
        night_days = set(range(7))
    else:
        availability_value = _object(availability_value, label + ".dostupnost")
        _check_keys(availability_value, {"denni", "nocni"}, label + ".dostupnost")
        day_days = _parse_days(availability_value.get("denni", []), label + ".dostupnost.denni")
        night_days = _parse_days(availability_value.get("nocni", []), label + ".dostupnost.nocni")
        if not day_days and not night_days:
            _fail(label + ".dostupnost", "musí mít alespoň jeden den pro denní nebo noční směnu.")
    days_off = []
    for number, item in enumerate(_list(data.get("volno", []), label + ".volno"), start=1):
        item_path = "%s.volno %d" % (label, number)
        item = _object(item, item_path)
        _check_keys(item, {"od", "do", "smena"}, item_path)
        if "od" not in item:
            _fail(item_path, "chybí 'od'.")
        try:
            date_from = parse_date(item["od"])
            date_to = parse_date(item.get("do", item["od"]))
        except ValueError as error:
            _fail(item_path, str(error))
        if date_to < date_from:
            _fail(item_path, "konec volna nesmí být před začátkem.")
        shift_name = _choice(item.get("smena", "vse"), item_path + ".smena", {"vse", "denni", "nocni"})
        shift = None if shift_name == "vse" else (DAY if shift_name == "denni" else NIGHT)
        days_off.append({"od": date_from, "do": date_to, "smena": shift})
    doctor = Doctor(
        doctor_id, first_name, last_name, phone, email, qualifications=qualifications,
        availability=[day_days, night_days], days_off=days_off,
        max_hours=max_hours, min_hours=min_hours,
    )
    project.doctors.append(doctor)
    return doctor
def _load_rules(project, data, doctor_ids):
    rules = _object(data, "pravidla")
    _check_keys(rules, RULE_KEYS, "pravidla")
    for number, rule in enumerate(_list(rules.get("pocty", []), "pravidla.pocty"), start=1):
        path = "pravidla.pocty %d" % number
        rule = _object(rule, path)
        _check_keys(rule, {"doktor", "druh", "pocet", "oblast", "smena"}, path)
        doctor_id = _doctor_id(rule, path, doctor_ids)
        kind = _choice(rule.get("druh"), path + ".druh", {"min", "max"})
        count = _int_value(rule.get("pocet"), path + ".pocet", 0, 366)
        area = _choice(rule.get("oblast", "tyden"), path + ".oblast", {"tyden", "celkem"})
        shift = _choice(rule.get("smena", "vse"), path + ".smena", {"vse", "denni", "nocni"})
        project.shift_counts.append({
            "doktor": doctor_id, "druh": kind, "cislo": count,
            "oblast": area, "typ": "vse" if shift == "vse" else shift.upper(),
        })
    for number, rule in enumerate(_list(rules.get("serie", []), "pravidla.serie"), start=1):
        path = "pravidla.serie %d" % number
        rule = _object(rule, path)
        _check_keys(rule, {"doktor", "druh", "pocet"}, path)
        doctor_id = _doctor_id(rule, path, doctor_ids)
        kind = _choice(rule.get("druh"), path + ".druh", {"max_dni", "max_noci"})
        count = _int_value(rule.get("pocet"), path + ".pocet", 0, 366)
        project.series.append({"doktor": doctor_id, "druh": kind, "cislo": count})
    for number, rule in enumerate(_list(rules.get("dvojice", []), "pravidla.dvojice"), start=1):
        path = "pravidla.dvojice %d" % number
        rule = _object(rule, path)
        _check_keys(rule, {"doktor1", "doktor2", "druh", "dny"}, path)
        doctor1 = _doctor_id(rule, path, doctor_ids, "doktor1")
        doctor2 = _doctor_id(rule, path, doctor_ids, "doktor2")
        if doctor1 == doctor2:
            _fail(path, "dvojice musí být dva různí lékaři.")
        kind = _choice(rule.get("druh"), path + ".druh", {"nesmi_spolu", "spolu_jen"})
        days = rule.get("dny", "vse")
        try:
            days = normalize_range(days)
        except ValueError as error:
            _fail(path + ".dny", str(error))
        item = {"doktor1": doctor1, "doktor2": doctor2, "druh": kind}
        if kind == "spolu_jen":
            item["dny"] = days
        project.pairs.append(item)
    for number, rule in enumerate(_list(rules.get("spolecnici", []), "pravidla.spolecnici"), start=1):
        path = "pravidla.spolecnici %d" % number
        rule = _object(rule, path)
        _check_keys(rule, {"doktor", "spolecnici"}, path)
        doctor_id = _doctor_id(rule, path, doctor_ids)
        companions_value = _list(rule.get("spolecnici"), path + ".spolecnici")
        companions = []
        for companion_index, companion in enumerate(companions_value, start=1):
            companion_id = _int_value(companion, "%s.spolecnici[%d]" % (path, companion_index), 1, 100000)
            if companion_id not in doctor_ids:
                _fail("%s.spolecnici[%d]" % (path, companion_index), "lékař s id %d neexistuje." % companion_id)
            if companion_id == doctor_id:
                _fail("%s.spolecnici[%d]" % (path, companion_index), "lékař nemůže být společnik sám sobě.")
            if companion_id not in companions:
                companions.append(companion_id)
        if not companions:
            _fail(path + ".spolecnici", "musí obsahovat alespoň jednoho jiného lékaře.")
        project.companions.append({"doktor": doctor_id, "spolecnici": companions})
    for number, rule in enumerate(_list(rules.get("pozadavky", []), "pravidla.pozadavky"), start=1):
        path = "pravidla.pozadavky %d" % number
        rule = _object(rule, path)
        _check_keys(rule, {"smena", "dny", "kvalifikace", "minimum"}, path)
        shift_name = _choice(rule.get("smena"), path + ".smena", {"denni", "nocni"})
        try:
            days = normalize_range(rule.get("dny", "vse"))
        except ValueError as error:
            _fail(path + ".dny", str(error))
        try:
            qualification = normalize_qualification(rule.get("kvalifikace"))
        except ValueError as error:
            _fail(path + ".kvalifikace", str(error))
        minimum = _int_value(rule.get("minimum"), path + ".minimum", 0, 366)
        project.requirements.append({
            "smena": shift_name.upper(), "dny": days,
            "kvalifikace": qualification, "minimum": minimum,
        })
    for number, rule in enumerate(_list(rules.get("preference", []), "pravidla.preference"), start=1):
        path = "pravidla.preference %d" % number
        rule = _object(rule, path)
        _check_keys(rule, {"doktor", "smena", "dny"}, path)
        doctor_id = _doctor_id(rule, path, doctor_ids)
        shift_name = _choice(rule.get("smena"), path + ".smena", {"denni", "nocni"})
        try:
            days = normalize_range(rule.get("dny", "vse"))
        except ValueError as error:
            _fail(path + ".dny", str(error))
        project.preferences.append({
            "doktor": doctor_id, "smena": shift_name.upper(), "dny": days,
        })
def _doctor_id(rule, path, doctor_ids, key="doktor"):
    if key not in rule:
        _fail(path, "chybí '%s'." % key)
    doctor_id = _int_value(rule[key], "%s.%s" % (path, key), 1, 100000)
    if doctor_id not in doctor_ids:
        _fail("%s.%s" % (path, key), "lékař s id %d neexistuje." % doctor_id)
    return doctor_id
def _load_mode(data):
    mode_data = data.get("rezim", {"typ": "LIMIT", "limit": 1})
    mode_data = _object(mode_data, "rezim")
    _check_keys(mode_data, {"typ", "limit", "timeout"}, "rezim")
    mode_type = _choice(mode_data.get("typ", "LIMIT"), "rezim.typ", {"bez", "limit", "timeout"}).upper()
    if mode_type == "LIMIT":
        limit = _int_value(mode_data.get("limit", 1), "rezim.limit", 1, 1000000)
        return ("LIMIT", limit)
    if mode_type == "TIMEOUT":
        timeout = mode_data.get("timeout")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            _fail("rezim.timeout", "musí to být kladné číslo (sekundy).")
        if timeout > 86400:
            _fail("rezim.timeout", "musí být nejvýše 86400 sekund.")
        return ("TIMEOUT", float(timeout))
    return ("BEZ", None)
def load_input(data):
    _object(data, "nejvyšší úroveň")
    _check_keys(data, TOP_KEYS, "nejvyšší úroveň")
    name = _string(data.get("nazev", "Moje nemocnice"), "nazev")
    if "obdobi" not in data:
        _fail("obdobi", "chybí část 'obdobi' s 'od' a 'dni'.")
    period = _object(data["obdobi"], "obdobi")
    _check_keys(period, {"od", "dni"}, "obdobi")
    if "od" not in period:
        _fail("obdobi.od", "chybí datum začátku.")
    try:
        start = parse_date(period["od"])
    except ValueError as error:
        _fail("obdobi.od", str(error))
    if "dni" not in period:
        _fail("obdobi.dni", "chybí počet dní.")
    day_count = _int_value(period["dni"], "obdobi.dni", 1, 366)
    processes = _int_value(data.get("procesy", 2), "procesy", 1, 128)
    output = _object(data.get("vystup", {}), "vystup")
    _check_keys(output, {"ics", "otevrit_html"}, "vystup")
    ics = _bool_value(output.get("ics", False), "vystup.ics")
    open_html = _bool_value(output.get("otevrit_html", True), "vystup.otevrit_html")
    mode = _load_mode(data)
    fair = _bool_value(data.get("spravedlive_rozdeleni", False), "spravedlive_rozdeleni")
    max_store = _int_value(data.get("max_ulozit", 100), "max_ulozit", 1, 100000)
    if mode[0] == "LIMIT":
        max_store = None
    project = Project(name)
    project.processes = processes
    project.max_per_day = _int_value(data.get("max_sluzeb_denne", 1), "max_sluzeb_denne", 1, 10)
    project.after_night = _bool_value(
        data.get("zakaz_denni_po_nocni", False), "zakaz_denni_po_nocni")
    staffing = _object(data.get("obsazeni", {}), "obsazeni")
    _check_keys(staffing, {"vsedni", "vikend"}, "obsazeni")
    for period_name in ("vsedni", "vikend"):
        part = _object(staffing.get(period_name, {}), "obsazeni." + period_name)
        _check_keys(part, {"denni", "nocni"}, "obsazeni." + period_name)
        for shift_name, shift_key in (("denni", "DENNI"), ("nocni", "NOCNI")):
            value = _int_value(part.get(shift_name, 1), "obsazeni.%s.%s" % (period_name, shift_name), 0, 50)
            project.staffing[shift_key][period_name] = value
    if "doktori" not in data:
        _fail("doktori", "chybí seznam lékařů.")
    doctors_data = _list(data["doktori"], "doktori")
    if not doctors_data:
        _fail("doktori", "musí obsahovat alespoň jednoho lékaře.")
    used_ids = set()
    for index, doctor_data in enumerate(doctors_data, start=1):
        _load_doctor(project, doctor_data, index, used_ids)
    selected_value = data.get("vybrani_doktori", "vse")
    if isinstance(selected_value, str):
        if selected_value.strip().lower() not in ("vse", "vsechny", "vše", "všechny", "all", ""):
            _fail("vybrani_doktori", "zadej 'vse' nebo seznam ID lékařů, např. [1, 2].")
        selected_ids = [doctor.id for doctor in project.doctors]
    else:
        selected_list = _list(selected_value, "vybrani_doktori")
        if not selected_list:
            _fail("vybrani_doktori", "seznam nesmí být prázdný.")
        selected_ids = []
        for index, item in enumerate(selected_list, start=1):
            doctor_id = _int_value(item, "vybrani_doktori[%d]" % index, 1, 100000)
            if doctor_id not in used_ids:
                _fail("vybrani_doktori[%d]" % index, "lékař s id %d neexistuje." % doctor_id)
            if doctor_id not in selected_ids:
                selected_ids.append(doctor_id)
    _load_rules(project, data.get("pravidla", {}), used_ids)
    settings = {
        "start": start,
        "day_count": day_count,
        "selected_ids": selected_ids,
        "ics": ics,
        "open_html": open_html,
        "mode": mode,
        "fair": fair,
        "max_store": max_store,
    }
    return project, settings
def load_input_file(path_value):
    try:
        with open(path_value, "r", encoding="utf-8") as file_name:
            data = json.load(file_name)
    except FileNotFoundError:
        raise ValueError(
            "Soubor projektu '%s' neexistuje. Vytvoř ho podle vzoru ukazka_projektu.json nebo návodu v README." % path_value)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("Soubor projektu '%s' se nepodařilo načíst: %s" % (path_value, error))
    return load_input(data)
