from datetime import date, datetime, timedelta
from .configuration import Config, Rule, DAY, NIGHT, SHIFTS, SHIFT_HOURS, med_strip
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
    if isinstance(text, date):
        return text
    if not isinstance(text, str):
        raise ValueError("Neplatné datum '%s'. Použij např. 2026-01-05." % text)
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
    for qualification in QUALIFICATION_CATALOG:
        if med_strip(t) == med_strip(qualification):
            return qualification
    raise ValueError(
        "Kvalifikace '%s' není v katalogu. Povolené jsou: %s." % (
            text, ", ".join(QUALIFICATION_CATALOG))
    )
def med_quals(value):
    if value is None:
        return []
    if not isinstance(value, (list, tuple, set)):
        raise ValueError("Kvalifikace musí být seznam názvů z katalogu, např. [\"chirurgie\"].")
    result_value = set()
    for item in value:
        result_value.add(med_qual(item))
    return [q for q in QUALIFICATION_CATALOG if q in result_value]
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
        raise ValueError("Maximum hodin týdně musí být násobek 12 (12 až 168), nebo null = bez maxima.")
    try:
        hours = int(value)
    except (TypeError, ValueError):
        raise ValueError("Maximum hodin týdně musí být násobek 12 (12 až 168), nebo null = bez maxima.")
    if hours < SHIFT_HOURS or hours > 168 or hours % SHIFT_HOURS != 0:
        raise ValueError("Maximum hodin týdně musí být násobek 12 (12 až 168), nebo null = bez maxima.")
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
        self.qualifications = med_quals(qualifications or [])
        self.min_hours = med_min_hours(min_hours)
        self.max_hours = med_max_hours(max_hours)
        if availability is None:
            self.availability = [set(range(7)), set(range(7))]
        else:
            self.availability = [set(availability[0]), set(availability[1])]
        self.days_off = []
        for item in days_off or []:
            self.days_off.append({"od": item["od"], "do": item["do"], "smena": item.get("smena")})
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
class Schedule:
    def __init__(self, id, name, created_at, start, day_count, selected_ids, teams,
                 problems=None, score=0, source="vygenerováno", notes=None):
        self.id = int(id)
        self.name = name
        self.created_at = created_at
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
class Project:
    def __init__(self, name="Moje nemocnice"):
        self.name = name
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
    def doctor_workload_text(self, doctor):
        min_text = "%d h/týden" % doctor.min_hours if doctor.min_hours else "bez minima"
        return "min. %s | max. %s" % (min_text, doctor.max_hours_text)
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
            if (doctor.max_hours is not None and doctor.min_hours > 0
                    and doctor.max_hours < doctor.min_hours):
                raise ValueError(
                    "Maximum lékaře (%d h/týden) je menší než jeho minimum (%d h/týden)." % (
                        doctor.max_hours, doctor.min_hours))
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
