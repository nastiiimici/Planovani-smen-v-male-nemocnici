import json
import os
from datetime import date, datetime, timedelta
from .configuration import Config, Rule, DAY, NIGHT, SHIFTS, SHIFT_HOURS, med_strip, med_mkdir
from .solver import med_score
from .validation import med_check_teams
QUALIFICATION_CATALOG = (
    "chirurgie",
    "intenzivní medicína",
    "anesteziologie",
    "vnitřní lékařství",
    "všeobecné lékařství",
    "pediatrie",
    "gynekologie a porodnictví",
    "ortopedie a traumatologie",
    "kardiologie",
    "neurologie",
)
DAY_ABBREVIATIONS = ("po", "út", "st", "čt", "pá", "so", "ne")
TYPE_NAMES = {"vse": "všechny služby", "DENNI": "denní služby", "NOCNI": "noční služby"}
AREA_NAMES = {"celkem": "za celé období", "tyden": "v každém týdnu"}
RANGE_NAMES = {"vse": "všechny dny", "vsedni": "všední dny", "vikend": "víkend"}
def med_date(date_value):
    return date_value.strftime("%d.%m.%Y")
def med_period(start, day_count):
    end = start + timedelta(days=day_count - 1)
    if day_count == 1:
        return med_date(start)
    return "%s – %s" % (med_date(start), med_date(end))
def med_days(count):
    if count == 1:
        return "1 den"
    if 2 <= count <= 4:
        return "%d dny" % count
    return "%d dní" % count
def med_to_date(text):
    text = text.strip()
    try:
        if "-" in text:
            parts = text.split("-")
            if len(parts) != 3:
                raise ValueError
            year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
        elif "." in text:
            parts = text.split(".")
            if len(parts) != 3:
                raise ValueError
            day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
            if len(parts[2]) <= 2:
                year += 2000 if year <= 68 else 1900
        elif "/" in text:
            parts = text.split("/")
            if len(parts) != 3:
                raise ValueError
            day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
        else:
            raise ValueError
        return date(year, month, day)
    except ValueError:
        raise ValueError("Neplatné datum '%s'. Použij např. 2026-01-05 nebo 5.1.2026." % text)
def med_day_names(days):
    days = set(days)
    if days == set(range(7)):
        return "všechny dny"
    if not days:
        return "žádné dny"
    return ", ".join(DAY_ABBREVIATIONS[i] for i in sorted(days))
def med_range(text):
    t = med_strip(text).strip()
    if t in ("", "v", "vse", "vsechny", "vsechno", "all"):
        return "vse"
    if t in ("vs", "vsedni", "vsednich", "pracovni"):
        return "vsedni"
    if t in ("vi", "vikend", "vikendy", "so", "ne"):
        return "vikend"
    raise ValueError("Nerozumím rozsahu '%s'. Použij: vse, vsedni nebo vikend." % text)
def med_range_days(config, range_value):
    result_value = set()
    for day in range(config.day_count):
        date_value = config.start + timedelta(days=day)
        if range_value == "vse":
            result_value.add(day)
        elif range_value == "vsedni" and date_value.weekday() < 5:
            result_value.add(day)
        elif range_value == "vikend" and date_value.weekday() >= 5:
            result_value.add(day)
    return result_value
def med_qual(text):
    if not isinstance(text, str):
        raise ValueError("Kvalifikace musí být název z katalogu.")
    t = text.strip()
    if not t:
        raise ValueError("Prázdný název kvalifikace.")
    for qualifications in QUALIFICATION_CATALOG:
        if med_strip(t) == med_strip(qualifications):
            return qualifications
    raise ValueError(
        "Kvalifikace '%s' není v katalogu. Povolené jsou jen kvalifikace z číselného seznamu." % text
    )
def med_catalog():
    return "\n".join("  %2d) %s" % (i, k) for i, k in enumerate(QUALIFICATION_CATALOG, start=1))
def med_numbers(text, count, default_all=False):
    t = _normalize_key(text)
    if not t:
        if default_all:
            return list(range(count))
        raise ValueError("Nic není vybráno.")
    if t in ("vse", "vsechny", "vsechno", "all"):
        return list(range(count))
    result_value = []
    for token in str(text).replace(";", ",").replace(" ", ",").split(","):
        token = token.strip()
        if not token:
            continue
        if "-" in token:
            parts = token.split("-")
            if len(parts) != 2 or not parts[0].strip().isdigit() or not parts[1].strip().isdigit():
                raise ValueError("Neplatný rozsah '%s'." % token)
            date_from, date_to = int(parts[0]), int(parts[1])
            if date_from > date_to:
                raise ValueError("Rozsah '%s' je pozpátku." % token)
            numbers = list(range(date_from, date_to + 1))
        else:
            if not token.isdigit():
                raise ValueError("Neplatné číslo '%s'." % token)
            numbers = [int(token)]
        for number in numbers:
            if number < 1 or number > count:
                raise ValueError("Číslo %d není v nabídce (1 až %d)." % (number, count))
            result_value.append(number - 1)
    if not result_value:
        raise ValueError("Nic není vybráno.")
    return sorted(set(result_value))
def _normalize_key(text):
    return med_strip((text or "").strip()).lower()
def med_quals(value):
    if value is None:
        return []
    if isinstance(value, str):
        if not value.strip() or value.strip() == "-":
            return []
        indexes = med_numbers(value, len(QUALIFICATION_CATALOG), default_all=False)
        return [QUALIFICATION_CATALOG[i] for i in indexes]
    if isinstance(value, (list, tuple, set)):
        result_value = set()
        for item in value:
            if isinstance(item, bool):
                raise ValueError("Neplatná kvalifikace.")
            if isinstance(item, int) or (isinstance(item, str) and item.strip().isdigit()):
                number = int(item)
                if 1 <= number <= len(QUALIFICATION_CATALOG):
                    result_value.add(QUALIFICATION_CATALOG[number - 1])
                else:
                    raise ValueError("Číslo kvalifikace %s není v katalogu (1 až %d)." % (
                        item, len(QUALIFICATION_CATALOG)))
            else:
                result_value.add(med_qual(item))
        return [k for k in QUALIFICATION_CATALOG if k in result_value]
    raise ValueError("Kvalifikace musí být zadané čísly z katalogu.")
def _safe_quals(entries):
    result_value = []
    for item in entries or []:
        try:
            qualification = med_qual(item)
        except ValueError:
            continue
        if qualification not in result_value:
            result_value.append(qualification)
    return [k for k in QUALIFICATION_CATALOG if k in result_value]
_PHONE_CHARS = set("+0123456789 -()")
def med_phone(text):
    phone = (text or "").strip()
    if not phone:
        raise ValueError("Telefon nesmí být prázdný.")
    if any(character not in _PHONE_CHARS for character in phone):
        raise ValueError("Neplatný telefon '%s'. Povolené jsou jen číslice, +, mezery, pomlčky a závorky." % phone)
    number_of_digits = sum(1 for character in phone if character.isdigit())
    if number_of_digits < 6 or number_of_digits > 15:
        raise ValueError("Telefon musí mít 6 až 15 číslic (např. +420 777 123 456).")
    return phone
def med_email(text):
    email = (text or "").strip()
    if not email:
        raise ValueError("E-mail nesmí být prázdný.")
    valid = True
    if " " in email or "\t" in email or "\n" in email or email.count("@") != 1:
        valid = False
    else:
        local_part, domain = email.split("@")
        if not local_part or "." not in domain:
            valid = False
        elif domain.startswith(".") or domain.endswith("."):
            valid = False
    if not valid:
        raise ValueError("Neplatný e-mail '%s'. Použij tvar jmeno@example.cz." % email)
    return email
def med_file(text, default_value="projekt"):
    characters = []
    for character in text.strip():
        if character.isalnum() or character in ("-", "_"):
            characters.append(character)
        elif character.isspace():
            characters.append("_")
    name = "".join(characters).strip("._")
    return name or default_value
def med_min_hours(value):
    if isinstance(value, bool):
        raise ValueError("Minimum hodin týdně musí být násobek 12 (0 až 168; 0 = bez minima).")
    try:
        hours = int(value)
    except (TypeError, ValueError):
        raise ValueError("Minimum hodin týdně musí být násobek 12 (0 až 168; 0 = bez minima).")
    if hours < 0 or hours > 168 or hours % SHIFT_HOURS != 0:
        raise ValueError("Minimum hodin týdně musí být násobek 12 (0 až 168; 0 = bez minima).")
    return hours
def med_max_hours(value):
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("Maximum hodin týdně musí být násobek 12 (12 až 168), nebo prázdné = bez maxima.")
    try:
        hours = int(value)
    except (TypeError, ValueError):
        raise ValueError("Maximum hodin týdně musí být násobek 12 (12 až 168), nebo prázdné = bez maxima.")
    if hours < SHIFT_HOURS or hours > 168 or hours % SHIFT_HOURS != 0:
        raise ValueError("Maximum hodin týdně musí být násobek 12 (12 až 168), nebo prázdné = bez maxima.")
    return hours
def med_week_bounds(total_shifts, min_shifts, caps):
    doctor_count = len(caps)
    if isinstance(min_shifts, (list, tuple)):
        mins = [int(value) for value in min_shifts]
    else:
        mins = [int(min_shifts)] * doctor_count
    if len(mins) != doctor_count or doctor_count == 0 or total_shifts < sum(mins):
        return None
    for cap, minimum in zip(caps, mins):
        if cap is not None and cap < minimum:
            return None
    if all(cap is not None for cap in caps) and sum(caps) < total_shifts:
        return None
    def lower_at(level):
        result_value = 0
        for cap, minimum in zip(caps, mins):
            value = level if cap is None else min(cap, level)
            result_value += max(minimum, value)
        return result_value
    level = 0
    while lower_at(level + 1) <= total_shifts:
        level += 1
    bounds = []
    for cap, minimum in zip(caps, mins):
        if cap is not None and cap <= level:
            bounds.append((cap, cap))
        elif minimum > level:
            bounds.append((minimum, minimum))
        else:
            bounds.append((level, level + 1))
    return bounds
class Doctor:
    def __init__(self, id, first_name, last_name, phone="", email="", qualifications=None,
                 availability=None, days_off=None, max_hours=None, min_hours=24):
        self.id = int(id)
        self.first_name = first_name
        self.last_name = last_name
        self.phone = phone or ""
        self.email = email or ""
        self.qualifications = _safe_quals(qualifications or [])
        self.min_hours = med_min_hours(min_hours)
        self.max_hours = med_max_hours(max_hours)
        if availability is None:
            self.availability = [set(range(7)), set(range(7))]
        else:
            self.availability = [set(availability[0]), set(availability[1])]
        self.days_off = []
        for item in days_off or []:
            date_from = item["od"]
            date_to = item["do"]
            if isinstance(date_from, str):
                date_from = med_to_date(date_from)
            if isinstance(date_to, str):
                date_to = med_to_date(date_to)
            shift = item.get("smena")
            if shift is not None:
                shift = int(shift)
            self.days_off.append({"od": date_from, "do": date_to, "smena": shift})
    @property
    def name(self):
        return ("%s %s" % (self.first_name, self.last_name)).strip()
    @property
    def phone_text(self):
        return self.phone if self.phone else "neuveden"
    @property
    def email_text(self):
        return self.email if self.email else "neuveden"
    @property
    def quals_text(self):
        return ", ".join(self.qualifications) if self.qualifications else "-"
    @property
    def max_hours_text(self):
        return "%d h/týden" % self.max_hours if self.max_hours is not None else "bez maxima"
    def is_available(self, date_value, shift):
        if date_value.weekday() not in self.availability[shift]:
            return False
        for day_off in self.days_off:
            if day_off["od"] <= date_value <= day_off["do"] and day_off["smena"] in (None, shift):
                return False
        return True
    def availability_text(self):
        if self.availability[DAY] == set(range(7)) and self.availability[NIGHT] == set(range(7)):
            base_config = "všechny dny (denní i noční)"
        else:
            base_config = "denní: %s | noční: %s" % (
                med_day_names(self.availability[DAY]),
                med_day_names(self.availability[NIGHT]),
            )
        if self.days_off:
            days_off_text = []
            for v in self.days_off:
                if v["smena"] is None:
                    shift = "vše"
                else:
                    shift = "denní" if v["smena"] == DAY else "noční"
                if v["od"] == v["do"]:
                    period = med_date(v["od"])
                else:
                    period = "%s – %s" % (med_date(v["od"]), med_date(v["do"]))
                days_off_text.append("%s (%s)" % (period, shift))
            base_config += " | volno: " + ", ".join(days_off_text)
        return base_config
    def to_dict(self):
        return {
            "id": self.id,
            "jmeno": self.first_name,
            "prijmeni": self.last_name,
            "telefon": self.phone,
            "email": self.email,
            "kvalifikace": list(self.qualifications),
            "min_hodiny": self.min_hours,
            "max_hodiny": self.max_hours,
            "dostupnost": [sorted(self.availability[DAY]), sorted(self.availability[NIGHT])],
            "volna": [
                {"od": v["od"].strftime("%Y-%m-%d"), "do": v["do"].strftime("%Y-%m-%d"), "smena": v["smena"]}
                for v in self.days_off
            ],
        }
    @classmethod
    def from_dict(cls, data, default_min_hours=24):
        return cls(
            data["id"], data.get("jmeno", ""), data.get("prijmeni", ""),
            data.get("telefon", ""), data.get("email", ""), data.get("kvalifikace", []),
            data.get("dostupnost"), data.get("volna", []), data.get("max_hodiny"),
            data.get("min_hodiny", default_min_hours),
        )
class Schedule:
    def __init__(self, id, name, created_at, start, day_count, selected_ids, teams,
                 problems=None, score=0, source="vygenerováno", notes=None):
        self.id = int(id)
        self.name = name
        if isinstance(created_at, str):
            try:
                date_part, time_part = created_at.split("T")
                year, month, day = [int(x) for x in date_part.split("-")]
                hour, minute, second = [int(x) for x in time_part.split(":")]
                created_at = datetime(year, month, day, hour, minute, second)
            except ValueError:
                created_at = datetime.now()
        self.created_at = created_at
        if isinstance(start, str):
            start = med_to_date(start)
        self.start = start
        self.day_count = int(day_count)
        self.selected_ids = [int(i) for i in selected_ids]
        self.teams = [list(team) for team in teams]
        while len(self.teams) < 2 * self.day_count:
            self.teams.append([])
        self.teams = self.teams[:2 * self.day_count]
        self.problems = list(problems or [])
        self.notes = list(notes or [])
        self.score = int(score)
        self.source = source
    @property
    def is_valid(self):
        return not self.problems
    @property
    def period_text(self):
        return med_period(self.start, self.day_count)
    def to_dict(self):
        return {
            "id": self.id,
            "nazev": self.name,
            "vytvoreno": self.created_at.strftime("%Y-%m-%dT%H:%M:%S"),
            "start": self.start.strftime("%Y-%m-%d"),
            "pocet_dni": self.day_count,
            "vybrani_ids": list(self.selected_ids),
            "tymy": [list(t) for t in self.teams],
            "problemy": list(self.problems),
            "poznamky": list(self.notes),
            "skore": self.score,
            "zdroj": self.source,
        }
    @classmethod
    def from_dict(cls, data):
        return cls(
            data["id"], data.get("nazev", ""), data.get("vytvoreno", datetime.now()),
            data["start"], data["pocet_dni"], data.get("vybrani_ids", []),
            data.get("tymy", []), data.get("problemy", []), data.get("skore", 0),
            data.get("zdroj", "vygenerováno"), data.get("poznamky", []),
        )
class Project:
    def __init__(self, name="Moje nemocnice"):
        self.name = name
        self.next_doctor_id = 1
        self.next_schedule_id = 1
        self.doctors = []
        self.max_per_day = 1
        self.after_night = True
        self.staffing = {
            "DENNI": {"vsedni": 1, "vikend": 1},
            "NOCNI": {"vsedni": 1, "vikend": 1},
        }
        self.shift_counts = []
        self.series = []
        self.pairs = []
        self.companions = []
        self.requirements = []
        self.preferences = []
        self.processes = 2
        self.schedules = []
    def find_doctor(self, doctor_id):
        for doctor in self.doctors:
            if doctor.id == doctor_id:
                return doctor
        return None
    def find_schedule(self, schedule_id):
        for schedule in self.schedules:
            if schedule.id == schedule_id:
                return schedule
        return None
    def _validate_names(self, first_name, last_name, excluded_id=None):
        first_name = first_name.strip()
        last_name = last_name.strip()
        if not first_name:
            raise ValueError("Jméno nesmí být prázdné.")
        if not last_name:
            raise ValueError("Příjmení nesmí být prázdné.")
        new_items = med_strip(("%s %s" % (first_name, last_name)).strip()).lower()
        for doctor in self.doctors:
            if doctor.id == excluded_id:
                continue
            existing = med_strip(doctor.name).lower()
            if existing == new_items:
                raise ValueError("Lékař '%s %s' už v projektu je. Použij jiné jméno (třeba střední jméno)." % (
                    first_name, last_name))
        return first_name, last_name
    def _check_hours_pair(self, min_hours, max_hours):
        if max_hours is not None and min_hours > 0 and max_hours < min_hours:
            raise ValueError(
                "Maximum lékaře (%d h/týden) je menší než jeho minimum (%d h/týden)." % (
                    max_hours, min_hours))
    def set_min_hours(self, doctor_id, min_hours):
        doctor = self.find_doctor(doctor_id)
        if doctor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % doctor_id)
        hours = med_min_hours(min_hours)
        self._check_hours_pair(hours, doctor.max_hours)
        doctor.min_hours = hours
        return doctor
    def set_max_hours(self, doctor_id, max_hours):
        doctor = self.find_doctor(doctor_id)
        if doctor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % doctor_id)
        hours = med_max_hours(max_hours)
        self._check_hours_pair(doctor.min_hours, hours)
        doctor.max_hours = hours
        return doctor
    def doctor_workload_text(self, doctor):
        min_text = "%d h/týden" % doctor.min_hours if doctor.min_hours else "bez minima"
        return "min. %s | max. %s" % (min_text, doctor.max_hours_text)
    def add_doctor(self, first_name, last_name, phone="", email="", qualifications=None,
                   max_hours=None, min_hours=24):
        first_name, last_name = self._validate_names(first_name, last_name)
        phone = med_phone(phone)
        email = med_email(email)
        qualifications = med_quals(qualifications) if qualifications is not None else []
        min_value = med_min_hours(min_hours)
        hours = med_max_hours(max_hours)
        self._check_hours_pair(min_value, hours)
        doctor = Doctor(
            self.next_doctor_id, first_name, last_name, phone, email, qualifications=qualifications,
            max_hours=hours, min_hours=min_value,
        )
        self.next_doctor_id += 1
        self.doctors.append(doctor)
        return doctor
    def update_doctor(self, doctor_id, first_name=None, last_name=None, phone=None, email=None,
                      qualifications=None):
        doctor = self.find_doctor(doctor_id)
        if doctor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % doctor_id)
        new_first_name = doctor.first_name if first_name is None else first_name
        new_last_name = doctor.last_name if last_name is None else last_name
        new_first_name, new_last_name = self._validate_names(new_first_name, new_last_name, excluded_id=doctor_id)
        new_phone = doctor.phone if phone is None else med_phone(phone)
        new_email = doctor.email if email is None else med_email(email)
        new_quals = doctor.qualifications if qualifications is None else med_quals(qualifications)
        doctor.first_name = new_first_name
        doctor.last_name = new_last_name
        doctor.phone = new_phone
        doctor.email = new_email
        doctor.qualifications = list(new_quals)
        return doctor
    def doctor_schedules(self, doctor_id):
        return [r for r in self.schedules if any(doctor_id in team for team in r.teams)]
    def delete_doctor(self, doctor_id):
        doctor = self.find_doctor(doctor_id)
        if doctor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % doctor_id)
        usage = self.doctor_schedules(doctor_id)
        if usage:
            raise ValueError(
                "Lékař je použit v rozpisu č. %s. Nejdřív tyto rozpisy smaž (R → S)." %
                ", ".join(str(r.id) for r in usage)
            )
        deleted = 0
        for entries in (self.shift_counts, self.series, self.pairs, self.companions, self.preferences):
            new_value = []
            for rule in entries:
                if rule.get("doktor") == doctor_id or rule.get("doktor1") == doctor_id \
                        or rule.get("doktor2") == doctor_id:
                    deleted += 1
                    continue
                if "spolecnici" in rule and doctor_id in rule["spolecnici"]:
                    rule["spolecnici"] = [i for i in rule["spolecnici"] if i != doctor_id]
                    if not rule["spolecnici"]:
                        deleted += 1
                        continue
                new_value.append(rule)
            if entries is self.shift_counts:
                self.shift_counts = new_value
            elif entries is self.series:
                self.series = new_value
            elif entries is self.pairs:
                self.pairs = new_value
            elif entries is self.companions:
                self.companions = new_value
            else:
                self.preferences = new_value
        self.doctors.remove(doctor)
        return deleted
    def set_availability(self, doctor_id, day_shift, night_shift):
        doctor = self.find_doctor(doctor_id)
        if doctor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % doctor_id)
        day_shift = set(day_shift)
        night_shift = set(night_shift)
        for days in (day_shift, night_shift):
            for day in days:
                if not isinstance(day, int) or day < 0 or day > 6:
                    raise ValueError("Neplatný den v týdnu (0 = pondělí až 6 = neděle).")
        if not day_shift and not night_shift:
            raise ValueError(
                "Musíš vybrat alespoň jeden den alespoň pro denní nebo noční směnu."
            )
        doctor.availability[DAY] = day_shift
        doctor.availability[NIGHT] = night_shift
        return doctor
    def set_shift(self, doctor_id, shift, days):
        doctor = self.find_doctor(doctor_id)
        if doctor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % doctor_id)
        if shift not in (DAY, NIGHT):
            raise ValueError("Neplatná směna.")
        day_shift = set(days) if shift == DAY else set(doctor.availability[DAY])
        night_shift = set(days) if shift == NIGHT else set(doctor.availability[NIGHT])
        return self.set_availability(doctor_id, day_shift, night_shift)
    def add_day_off(self, doctor_id, date_from, date_to, shift=None):
        doctor = self.find_doctor(doctor_id)
        if doctor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % doctor_id)
        if date_to < date_from:
            raise ValueError("Konec volna (%s) je před začátkem (%s)." % (med_date(date_to), med_date(date_from)))
        if shift is not None and shift not in (DAY, NIGHT):
            raise ValueError("Neplatný typ směny.")
        doctor.days_off.append({"od": date_from, "do": date_to, "smena": shift})
        return doctor.days_off[-1]
    def delete_day_off(self, doctor_id, order):
        doctor = self.find_doctor(doctor_id)
        if doctor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % doctor_id)
        if order < 1 or order > len(doctor.days_off):
            raise ValueError("Volno s číslem %d neexistuje." % order)
        return doctor.days_off.pop(order - 1)
    def selected_doctors(self, selected_ids):
        set_value = set(selected_ids)
        selected = [d for d in self.doctors if d.id in set_value]
        if len(selected) != len(set_value):
            raise ValueError("Někteří vybraní lékaři v projektu neexistují.")
        if not selected:
            raise ValueError("Musíš vybrat alespoň jednoho lékaře.")
        return selected
    def required_for(self, date_value, shift):
        weekday = "vikend" if date_value.weekday() >= 5 else "vsedni"
        return int(self.staffing[SHIFTS[shift]][weekday])
    def week_shift_total(self, start):
        total = 0
        for day in range(7):
            date_value = start + timedelta(days=day)
            total += self.required_for(date_value, DAY) + self.required_for(date_value, NIGHT)
        return total
    def build_config(self, start, day_count, selected_ids, processes=None,
                     include_min=True, include_max=True, fair_bounds=None):
        if not isinstance(start, date):
            raise ValueError("Začátek období musí být datum.")
        if day_count < 1 or day_count > 366:
            raise ValueError("Počet dní musí být 1 až 366.")
        selected = self.selected_doctors(selected_ids)
        description = "Projekt: %s | %s" % (self.name, med_period(start, day_count))
        k = Config(description, start, day_count)
        k.doctor_list = [d.name for d in selected]
        k.qualifications = [set(d.qualifications) for d in selected]
        for day in range(day_count):
            date_value = start + timedelta(days=day)
            k.shift_counts[day][DAY] = self.required_for(date_value, DAY)
            k.shift_counts[day][NIGHT] = self.required_for(date_value, NIGHT)
        rules = []
        if self.max_per_day:
            rules.append(Rule("max_denne", maximum=self.max_per_day))
        if self.after_night:
            rules.append(Rule("po_noci"))
        for index, doctor in enumerate(selected):
            for shift in (DAY, NIGHT):
                forbidden = set()
                for day in range(day_count):
                    date_value = start + timedelta(days=day)
                    if not doctor.is_available(date_value, shift):
                        forbidden.add(day)
                if forbidden:
                    rules.append(Rule("zakaz_smena", doctor=index, shift=shift, days=forbidden))
        index_by_id = {d.id: i for i, d in enumerate(selected)}
        for rule in self.shift_counts:
            if rule["doktor"] not in index_by_id:
                continue
            type_value = None if rule["typ"] == "vse" else (DAY if rule["typ"] == "DENNI" else NIGHT)
            rules.append(Rule(
                "pocet", doctor=index_by_id[rule["doktor"]], kind=rule["druh"],
                number=int(rule["cislo"]), area=rule["oblast"], type_value=type_value,
            ))
        for rule in self.series:
            if rule["doktor"] not in index_by_id:
                continue
            rules.append(Rule(
                "serie", doctor=index_by_id[rule["doktor"]], kind=rule["druh"],
                maximum=int(rule["cislo"]),
            ))
        for rule in self.pairs:
            if rule["doktor1"] not in index_by_id or rule["doktor2"] not in index_by_id:
                continue
            i1 = index_by_id[rule["doktor1"]]
            i2 = index_by_id[rule["doktor2"]]
            if rule["druh"] == "nesmi_spolu":
                rules.append(Rule("nesmi_spolu", doctor1=i1, doctor2=i2))
            else:
                days = med_range_days(k, rule.get("dny", "vse"))
                rules.append(Rule("spolu_jen", doctor1=i1, doctor2=i2, days=days))
        for rule in self.companions:
            if rule["doktor"] not in index_by_id:
                continue
            companions = tuple(index_by_id[i] for i in rule["spolecnici"] if i in index_by_id)
            rules.append(Rule(
                "spolecnik", doctor=index_by_id[rule["doktor"]], companions=companions,
            ))
        for rule in self.requirements:
            shift = DAY if rule["smena"] == "DENNI" else NIGHT
            days = med_range_days(k, rule.get("dny", "vse"))
            k.requirements.append({
                "smena": shift, "dny": days, "kvalifikace": rule["kvalifikace"],
                "minimum": int(rule["minimum"]),
            })
        for rule in self.preferences:
            if rule["doktor"] not in index_by_id:
                continue
            shift = DAY if rule["smena"] == "DENNI" else NIGHT
            days = med_range_days(k, rule.get("dny", "vse"))
            rules.append(Rule(
                "preference", doctor=index_by_id[rule["doktor"]], shift=shift, days=days,
            ))
        full_weeks = day_count // 7
        for doctor in selected:
            self._check_hours_pair(doctor.min_hours, doctor.max_hours)
        if full_weeks > 0:
            if include_min:
                for index, doctor in enumerate(selected):
                    min_shifts = doctor.min_hours // SHIFT_HOURS
                    if min_shifts > 0:
                        rules.append(Rule(
                            "pocet", doctor=index, kind="min", number=min_shifts,
                            area="tyden", type_value=None, full_weeks=True,
                        ))
            if include_max:
                for index, doctor in enumerate(selected):
                    if doctor.max_hours is not None:
                        rules.append(Rule(
                            "pocet", doctor=index, kind="max",
                            number=doctor.max_hours // SHIFT_HOURS,
                            area="tyden", type_value=None, full_weeks=True,
                        ))
            if fair_bounds is not None:
                for index, (low, high) in enumerate(fair_bounds):
                    rules.append(Rule(
                        "pocet", doctor=index, kind="min", number=low,
                        area="tyden", type_value=None, full_weeks=True, fair=True,
                    ))
                    rules.append(Rule(
                        "pocet", doctor=index, kind="max", number=high,
                        area="tyden", type_value=None, full_weeks=True, fair=True,
                    ))
        k.rules = rules
        k.settings = {"procesy": int(processes or self.processes)}
        return k
    def build_attempts(self, start, day_count, selected_ids, processes=None):
        selected = self.selected_doctors(selected_ids)
        full_weeks = day_count // 7
        if full_weeks == 0:
            return [(self.build_config(start, day_count, selected_ids, processes), None)]
        mins = [doctor.min_hours // SHIFT_HOURS for doctor in selected]
        caps = [
            doctor.max_hours // SHIFT_HOURS if doctor.max_hours is not None else None
            for doctor in selected
        ]
        week_shifts = self.week_shift_total(start)
        if all(cap is not None for cap in caps) and sum(caps) < week_shifts:
            return []
        min_possible = week_shifts >= sum(mins)
        warning = "Spravedlivé rozdělení podle úvazků se nepodařilo přesně dodržet – zkontroluj tabulku Počet hodin."
        attempts = []
        if not any(mins):
            bounds = med_week_bounds(week_shifts, mins, caps)
            if bounds is not None:
                attempts.append((self.build_config(
                    start, day_count, selected_ids, processes, fair_bounds=bounds), None))
            attempts.append((self.build_config(
                start, day_count, selected_ids, processes, include_min=False), warning))
            return attempts
        if min_possible:
            bounds = med_week_bounds(week_shifts, mins, caps)
            if bounds is not None:
                attempts.append((self.build_config(
                    start, day_count, selected_ids, processes, fair_bounds=bounds), None))
            attempts.append((self.build_config(start, day_count, selected_ids, processes), warning))
        bounds_zero = med_week_bounds(week_shifts, [0] * len(selected), caps)
        if bounds_zero is not None:
            attempts.append((self.build_config(
                start, day_count, selected_ids, processes, include_min=False,
                fair_bounds=bounds_zero), warning))
        attempts.append((self.build_config(
            start, day_count, selected_ids, processes, include_min=False), warning))
        return attempts
    def _ids_to_indexes(self, team_ids, selected_ids):
        selected = self.selected_doctors(selected_ids)
        index_by_id = {d.id: i for i, d in enumerate(selected)}
        teams = []
        missing = set()
        for team in team_ids:
            indexes = []
            for doctor_id in team:
                if doctor_id in index_by_id:
                    indexes.append(index_by_id[doctor_id])
                else:
                    missing.add(doctor_id)
            teams.append(tuple(indexes))
        return teams, missing
    def _indexes_to_ids(self, team_indexes, selected_ids):
        selected = self.selected_doctors(selected_ids)
        return [[selected[i].id for i in team] for team in team_indexes]
    def add_schedule(self, start, day_count, selected_ids, team_ids, score=0,
                      source="vygenerováno", name=None, notes=None):
        if name is None:
            name = "Rozpis č. %d" % self.next_schedule_id
        schedule = Schedule(
            self.next_schedule_id, name, datetime.now(), start, day_count,
            selected_ids, team_ids, problems=[], score=score, source=source, notes=notes,
        )
        self.next_schedule_id += 1
        self.schedules.append(schedule)
        self.med_check(schedule)
        return schedule
    def add_result(self, start, day_count, selected_ids, team_indexes, score=0, source="vygenerováno",
                   notes=None):
        team_ids = self._indexes_to_ids(team_indexes, selected_ids)
        return self.add_schedule(
            start, day_count, selected_ids, team_ids, score=score, source=source, notes=notes)
    def delete_schedule(self, schedule_id):
        schedule = self.find_schedule(schedule_id)
        if schedule is None:
            raise ValueError("Rozpis s číslem %s neexistuje." % schedule_id)
        self.schedules.remove(schedule)
    def med_check(self, schedule):
        try:
            k = self.build_config(schedule.start, schedule.day_count, schedule.selected_ids)
            team_indexes, missing = self._ids_to_indexes(schedule.teams, schedule.selected_ids)
        except ValueError as error:
            schedule.problems = [str(error)]
            for note in schedule.notes:
                if note not in schedule.problems:
                    schedule.problems.append(note)
            return schedule.problems
        problems = []
        if missing:
            problems.append("Rozpis obsahuje neexistujícího lékaře (ID %s)." % ", ".join(map(str, sorted(missing))))
        problems.extend(med_check_teams(k, team_indexes))
        for note in schedule.notes:
            if note not in problems:
                problems.append(note)
        schedule.problems = problems
        schedule.score = med_score(k, team_indexes)
        return problems
    def to_dict(self):
        return {
            "nazev": self.name,
            "dalsi_id_doktora": self.next_doctor_id,
            "dalsi_id_rozpisu": self.next_schedule_id,
            "doktori": [d.to_dict() for d in self.doctors],
            "max_denne": self.max_per_day,
            "po_noci": self.after_night,
            "obsazeni": self.staffing,
            "pocty": self.shift_counts,
            "serie": self.series,
            "dvojice": self.pairs,
            "spolecnici": self.companions,
            "pozadavky": self.requirements,
            "preference": self.preferences,
            "procesy": self.processes,
            "rozpisy": [r.to_dict() for r in self.schedules],
        }
    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Soubor projektu nemá správný formát.")
        project = cls(name=data.get("nazev", "Moje nemocnice"))
        default_min_hours = med_min_hours(data.get("min_hodiny", 24))
        project.doctors = [
            Doctor.from_dict(doctor_data, default_min_hours)
            for doctor_data in data.get("doktori", [])
        ]
        project.next_doctor_id = max(
            int(data.get("dalsi_id_doktora", 1)),
            max((d.id for d in project.doctors), default=0) + 1,
        )
        project.schedules = [Schedule.from_dict(r) for r in data.get("rozpisy", [])]
        project.next_schedule_id = max(
            int(data.get("dalsi_id_rozpisu", 1)),
            max((r.id for r in project.schedules), default=0) + 1,
        )
        project.max_per_day = int(data.get("max_denne", 1))
        project.after_night = bool(data.get("po_noci", True))
        staffing = data.get("obsazeni", {})
        for shift in ("DENNI", "NOCNI"):
            for weekday in ("vsedni", "vikend"):
                value = 1
                if isinstance(staffing.get(shift), dict):
                    value = int(staffing[shift].get(weekday, 1))
                project.staffing[shift][weekday] = value
        project.shift_counts = list(data.get("pocty", []))
        project.series = list(data.get("serie", []))
        project.pairs = list(data.get("dvojice", []))
        project.companions = list(data.get("spolecnici", []))
        project.requirements = []
        for requirement in data.get("pozadavky", []):
            requirement = dict(requirement)
            try:
                requirement["kvalifikace"] = med_qual(requirement.get("kvalifikace", ""))
            except ValueError:
                continue
            project.requirements.append(requirement)
        project.preferences = list(data.get("preference", []))
        project.processes = max(1, min(128, int(data.get("procesy", project.processes))))
        for schedule in project.schedules:
            project.med_check(schedule)
        return project
    def save(self, path_value):
        folder = os.path.dirname(os.path.abspath(path_value))
        med_mkdir(folder)
        with open(path_value, "w", encoding="utf-8") as file_name:
            json.dump(self.to_dict(), file_name, ensure_ascii=False, indent=2)
            file_name.write("\n")
    @classmethod
    def load(cls, path_value):
        try:
            with open(path_value, "r", encoding="utf-8") as file_name:
                data = json.load(file_name)
        except FileNotFoundError:
            raise ValueError("Soubor projektu '%s' neexistuje." % path_value)
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError("Soubor projektu '%s' se nepodařilo načíst: %s" % (path_value, error))
        try:
            return cls.from_dict(data)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as error:
            raise ValueError("Soubor projektu '%s' je poškozený: %s" % (path_value, error))
def med_projects(folder):
    if not os.path.isdir(folder):
        return []
    return sorted(
        os.path.join(folder, name)
        for name in os.listdir(folder)
        if name.lower().endswith(".json") and os.path.isfile(os.path.join(folder, name))
    )
