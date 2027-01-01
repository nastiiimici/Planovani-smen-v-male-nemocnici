"""Uživatelský datový model interaktivní aplikace: lékaři, pravidla, rozpisy.

Projekt se ukládá do souboru JSON ve složce data/ (výchozí data/project.json).
Z projektu se při generování sestaví objekt Configuration pro hledač
(src/solver.py), takže veškeré paralelní hledání a pravidla zůstávají stejné.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import json
import os
from datetime import date, datetime, timedelta

from .configuration import (
    Configuration, Rule, DAY, NIGHT, SHIFTS, DAY_NAMES, med_strip_diacritics,
    med_ensure_directory,
)
from .solver import med_score_schedule
from .validation import med_validate_teams

# Pevný číselný katalog kvalifikací. Uživatel nikdy nepíše kvalifikaci ručně,
# vybírá jen čísla z tohoto seznamu (aby nevznikaly překlepy a nesmysly).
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
DAY_MAP = {
    "po": 0, "pon": 0, "pondeli": 0,
    "ut": 1, "u": 1, "utery": 1,
    "st": 2, "stred": 2, "streda": 2,
    "ct": 3, "ctvrtek": 3,
    "pa": 4, "pat": 4, "patek": 4,
    "so": 5, "sob": 5, "sobota": 5,
    "ne": 6, "ned": 6, "nedele": 6,
}
TYPE_NAMES = {"vse": "všechny služby", "DENNI": "denní služby", "NOCNI": "noční služby"}
AREA_NAMES = {"celkem": "za celé období", "tyden": "v každém týdnu"}
RANGE_NAMES = {"vse": "všechny dny", "vsedni": "všední dny", "vikend": "víkend"}


def med_format_date(date_value):
    return date_value.strftime("%d.%m.%Y")


def med_format_period(start, number_of_days):
    end = start + timedelta(days=number_of_days - 1)
    if number_of_days == 1:
        return med_format_date(start)
    return "%s – %s" % (med_format_date(start), med_format_date(end))


def med_days_text(count):
    """Správný český tvar: 1 den, 2 dny, 5 dní."""
    if count == 1:
        return "1 den"
    if 2 <= count <= 4:
        return "%d dny" % count
    return "%d dní" % count


def med_parse_date(text):
    """Přijme 2026-01-05, 5.1.2026, 05.01.2026 nebo 5/1/2026."""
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


def _day_from_token(token):
    t = med_strip_diacritics(token).strip()
    if t in DAY_MAP:
        return DAY_MAP[t]
    if t.isdigit() and 1 <= int(t) <= 7:
        return int(t) - 1
    raise ValueError(t)


def med_parse_weekdays(text):
    """Převede text na množinu dnů v týdnu (0 = pondělí … 6 = neděle).

    Podporuje: vse, zadne, vsedni, vikend, po út st čt pá so ne, čísla 1-7,
    rozsahy 1-5, po-pa, a jejich kombinace oddělené mezerami nebo čárkami.
    """
    replaced = text.replace(",", " ").replace(";", " ").strip()
    if not replaced:
        raise ValueError("Zadej dny, např. 'po út st čt pá' nebo 'vse' nebo 'zadne'.")
    result_value = set()
    for token in replaced.split():
        t = med_strip_diacritics(token).strip()
        if t in ("vse", "vsechny", "vsechno", "all", "*"):
            result_value.update(range(7))
        elif t in ("zadne", "zadny", "zadnou", "nikdy", "zadne_dny", "-"):
            continue
        elif t == "vsedni":
            result_value.update(range(0, 5))
        elif t == "vikend":
            result_value.update((5, 6))
        elif "-" in t:
            parts = t.split("-")
            if len(parts) != 2 or not parts[0] or not parts[1]:
                raise ValueError("Nerozumím rozsahu dnů '%s'. Použij např. 1-5 nebo po-pa." % token)
            start = _day_from_token(parts[0])
            end = _day_from_token(parts[1])
            if start > end:
                raise ValueError("Rozsah dnů '%s' je pozpátku (např. 1-5, ne 5-1)." % token)
            result_value.update(range(start, end + 1))
        else:
            try:
                result_value.add(_day_from_token(t))
            except ValueError:
                raise ValueError(
                    "Nerozumím dni '%s'. Použij např. po út st čt pá, 1-5, vsedni, vikend, vse nebo zadne." % token
                )
    return result_value


def med_weekday_text(days):
    days = set(days)
    if days == set(range(7)):
        return "všechny dny"
    if not days:
        return "žádné dny"
    return ", ".join(DAY_ABBREVIATIONS[i] for i in sorted(days))


def med_parse_day_range(text):
    """Převede text na 'vse', 'vsedni' nebo 'vikend'."""
    t = med_strip_diacritics(text).strip()
    if t in ("", "v", "vse", "vsechny", "vsechno", "all"):
        return "vse"
    if t in ("vs", "vsedni", "vsednich", "pracovni"):
        return "vsedni"
    if t in ("vi", "vikend", "vikendy", "so", "ne"):
        return "vikend"
    raise ValueError("Nerozumím rozsahu '%s'. Použij: vse, vsedni nebo vikend." % text)


def med_range_to_days(configuration, range_value):
    """Vrátí množinu indexů dní období pro rozsah 'vse'/'vsedni'/'vikend'."""
    result_value = set()
    for day in range(configuration.number_of_days):
        date_value = configuration.start + timedelta(days=day)
        if range_value == "vse":
            result_value.add(day)
        elif range_value == "vsedni" and date_value.weekday() < 5:
            result_value.add(day)
        elif range_value == "vikend" and date_value.weekday() >= 5:
            result_value.add(day)
    return result_value


_LEGACY_QUALIFICATIONS = {
    "intenzivni_medicina": "intenzivní medicína",
    "intenzivni_medicina_": "intenzivní medicína",
    "vseobecne_lekarstvi": "všeobecné lékařství",
    "vnitrni_lekarstvi": "vnitřní lékařství",
    "gynekologie_a_porodnictvi": "gynekologie a porodnictví",
    "ortopedie_a_traumatologie": "ortopedie a traumatologie",
}


def med_normalize_qualification(text):
    """Převede název/starý zápis kvalifikace na položku katalogu; jinak chyba."""
    if not isinstance(text, str):
        raise ValueError("Kvalifikace musí být název z katalogu.")
    t = text.strip()
    if not t:
        raise ValueError("Prázdný název kvalifikace.")
    for key_value, value in _LEGACY_QUALIFICATIONS.items():
        if med_strip_diacritics(t) == key_value:
            return value
    for qualifications in QUALIFICATION_CATALOG:
        if med_strip_diacritics(t) == med_strip_diacritics(qualifications):
            return qualifications
    raise ValueError(
        "Kvalifikace '%s' není v katalogu. Povolené jsou jen kvalifikace z číselného seznamu." % text
    )


def med_qualification_catalog_text():
    """Vrátí naformátovaný číselný seznam kvalifikací."""
    return "\n".join("  %2d) %s" % (i, k) for i, k in enumerate(QUALIFICATION_CATALOG, start=1))


def med_parse_numbers(text, count, default_all=False):
    """Převede '1,3-5' na seřazený seznam indexů 0..pocet-1.

    Prázdný vstup znamená všechny (vychozi_vse=True), jinak chybu.
    """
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
    return med_strip_diacritics((text or "").strip()).lower()


def med_parse_qualifications(value):
    """Převede čísla z katalogu (např. '1,3') nebo seznam názvů na kvalifikace.

    Řetězec musí obsahovat jen čísla / rozsahy z číselného katalogu; volný text
    není povolen. Prázdný řetězec znamená žádné kvalifikace.
    """
    if value is None:
        return []
    if isinstance(value, str):
        if not value.strip() or value.strip() == "-":
            return []
        indexes = med_parse_numbers(value, len(QUALIFICATION_CATALOG), default_all=False)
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
                result_value.add(med_normalize_qualification(item))
        return [k for k in QUALIFICATION_CATALOG if k in result_value]
    raise ValueError("Kvalifikace musí být zadané čísly z katalogu.")


def _safe_qualifications(entries):
    """Normalizuje kvalifikace z JSON; neznámé (staré) hodnoty přeskočí."""
    result_value = []
    for item in entries or []:
        try:
            qualification = med_normalize_qualification(item)
        except ValueError:
            continue
        if qualification not in result_value:
            result_value.append(qualification)
    return [k for k in QUALIFICATION_CATALOG if k in result_value]


_PHONE_CHARS = set("+0123456789 -()")


def med_validate_phone(text):
    """Zkontroluje telefon (jen číslice, +, mezery, pomlčky, závorky; min. 6 číslic)."""
    phone = (text or "").strip()
    if not phone:
        raise ValueError("Telefon nesmí být prázdný.")
    if any(character not in _PHONE_CHARS for character in phone):
        raise ValueError("Neplatný telefon '%s'. Povolené jsou jen číslice, +, mezery, pomlčky a závorky." % phone)
    number_of_digits = sum(1 for character in phone if character.isdigit())
    if number_of_digits < 6 or number_of_digits > 15:
        raise ValueError("Telefon musí mít 6 až 15 číslic (např. +420 777 123 456).")
    return phone


def med_validate_email(text):
    """Základní kontrola e-mailu (něco@neco.tečka) pomocí metod řetězce."""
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


def med_safe_filename(text, default_value="projekt"):
    characters = []
    for character in text.strip():
        if character.isalnum() or character in ("-", "_"):
            characters.append(character)
        elif character.isspace():
            characters.append("_")
    name = "".join(characters).strip("._")
    return name or default_value


class Doctor:
    """Jeden lékař včetně telefonu, e-mailu, kvalifikací, dostupnosti a volna."""

    def __init__(self, id, first_name, last_name, phone="", email="", qualifications=None,
                 availability=None, days_off=None):
        self.id = int(id)
        self.first_name = first_name
        self.last_name = last_name
        self.phone = phone or ""
        self.email = email or ""
        self.qualifications = _safe_qualifications(qualifications or [])
        if availability is None:
            self.availability = [set(range(7)), set(range(7))]
        else:
            self.availability = [set(availability[0]), set(availability[1])]
        self.days_off = []
        for item in days_off or []:
            date_from = item["od"]
            date_to = item["do"]
            if isinstance(date_from, str):
                date_from = med_parse_date(date_from)
            if isinstance(date_to, str):
                date_to = med_parse_date(date_to)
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
    def qualifications_text(self):
        return ", ".join(self.qualifications) if self.qualifications else "-"

    def is_available(self, date_value, shift):
        """Zda může lékař v dané datum na daný typ směny (0=denní, 1=noční)."""
        if date_value.weekday() not in self.availability[shift]:
            return False
        for day_off in self.days_off:
            if day_off["od"] <= date_value <= day_off["do"] and day_off["smena"] in (None, shift):
                return False
        return True

    def availability_description(self):
        base_config = "denní: %s | noční: %s" % (
            med_weekday_text(self.availability[DAY]),
            med_weekday_text(self.availability[NIGHT]),
        )
        if self.days_off:
            days_off_text = []
            for v in self.days_off:
                if v["smena"] is None:
                    shift = "vše"
                else:
                    shift = "denní" if v["smena"] == DAY else "noční"
                if v["od"] == v["do"]:
                    period = med_format_date(v["od"])
                else:
                    period = "%s – %s" % (med_format_date(v["od"]), med_format_date(v["do"]))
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
            "dostupnost": [sorted(self.availability[DAY]), sorted(self.availability[NIGHT])],
            "volna": [
                {"od": v["od"].strftime("%Y-%m-%d"), "do": v["do"].strftime("%Y-%m-%d"), "smena": v["smena"]}
                for v in self.days_off
            ],
        }

    @classmethod
    def from_dict(cls, data):
        phone = data.get("telefon", "")
        email = data.get("email", "")
        if not phone and not email and data.get("kontakt"):
            # Migrace staršího formátu s jedním kontaktem (rozpozná e-mail / telefon).
            old_value = str(data.get("kontakt", "")).strip()
            if "@" in old_value:
                email = old_value
            elif any(character.isdigit() for character in old_value):
                phone = old_value
        return cls(
            data["id"], data.get("jmeno", ""), data.get("prijmeni", ""),
            phone, email, data.get("kvalifikace", []),
            data.get("dostupnost"), data.get("volna", []),
        )


class Schedule:
    """Vygenerovaný nebo ručně upravený rozpis uložený v projektu."""

    def __init__(self, id, name, created_at, start, number_of_days, selected_ids, teams,
                 problems=None, score=0, source="vygenerováno"):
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
            start = med_parse_date(start)
        self.start = start
        self.number_of_days = int(number_of_days)
        self.selected_ids = [int(i) for i in selected_ids]
        self.teams = [list(team) for team in teams]
        while len(self.teams) < 2 * self.number_of_days:
            self.teams.append([])
        self.teams = self.teams[:2 * self.number_of_days]
        self.problems = list(problems or [])
        self.score = int(score)
        self.source = source

    @property
    def is_valid(self):
        return not self.problems

    @property
    def period_text(self):
        return med_format_period(self.start, self.number_of_days)

    def to_dict(self):
        return {
            "id": self.id,
            "nazev": self.name,
            "vytvoreno": self.created_at.strftime("%Y-%m-%dT%H:%M:%S"),
            "start": self.start.strftime("%Y-%m-%d"),
            "pocet_dni": self.number_of_days,
            "vybrani_ids": list(self.selected_ids),
            "tymy": [list(t) for t in self.teams],
            "problemy": list(self.problems),
            "skore": self.score,
            "zdroj": self.source,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            data["id"], data.get("nazev", ""), data.get("vytvoreno", datetime.now()),
            data["start"], data["pocet_dni"], data.get("vybrani_ids", []),
            data.get("tymy", []), data.get("problemy", []), data.get("skore", 0),
            data.get("zdroj", "vygenerováno"),
        )


class Project:
    """Celý uživatelský projekt (nemocnice): lékaři, pravidla a rozpisy."""

    VERSION = 1

    def __init__(self, name="Moje nemocnice"):
        self.name = name
        self.next_doctor_id = 1
        self.next_schedule_id = 1
        self.doctors = []
        self.max_per_day = 1
        self.ban_day_after_night = True
        self.staffing = {
            "DENNI": {"vsedni": 1, "vikend": 1},
            "NOCNI": {"vsedni": 1, "vikend": 1},
        }
        self.shift_counts = []       # počty služeb lékařů (min/max, týden/celkem, typ)
        self.series = []       # max. dny/noci po sobě
        self.pairs = []     # nesmi_spolu / spolu_jen
        self.companions = []  # lékař A jen s někým z uvedených
        self.requirements = []   # požadavky na kvalifikaci na směně
        self.preferences = []  # měkké preference (skóre)
        self.processes = 2
        self.schedules = []

    # ------------------------------------------------------------------
    # Lékaři
    # ------------------------------------------------------------------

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
        new_items = med_strip_diacritics(("%s %s" % (first_name, last_name)).strip()).lower()
        for doctor in self.doctors:
            if doctor.id == excluded_id:
                continue
            existing = med_strip_diacritics(doctor.name).lower()
            if existing == new_items:
                raise ValueError("Lékař '%s %s' už v projektu je. Použij jiné jméno (třeba střední jméno)." % (
                    first_name, last_name))
        return first_name, last_name

    def add_doctor(self, first_name, last_name, phone="", email="", qualifications=None):
        first_name, last_name = self._validate_names(first_name, last_name)
        phone = med_validate_phone(phone)
        email = med_validate_email(email)
        qualifications = med_parse_qualifications(qualifications) if qualifications is not None else []
        doctor = Doctor(
            self.next_doctor_id, first_name, last_name, phone, email, qualifications=qualifications,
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
        new_phone = doctor.phone if phone is None else med_validate_phone(phone)
        new_email = doctor.email if email is None else med_validate_email(email)
        new_qualifications = doctor.qualifications if qualifications is None else med_parse_qualifications(qualifications)
        doctor.first_name = new_first_name
        doctor.last_name = new_last_name
        doctor.phone = new_phone
        doctor.email = new_email
        doctor.qualifications = list(new_qualifications)
        return doctor

    def schedules_with_doctor(self, doctor_id):
        return [r for r in self.schedules if any(doctor_id in team for team in r.teams)]

    def delete_doctor(self, doctor_id):
        """Smaže lékaře i pravidla, která na něj odkazují. Vrátí počet smazaných pravidel."""
        doctor = self.find_doctor(doctor_id)
        if doctor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % doctor_id)
        usage = self.schedules_with_doctor(doctor_id)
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
        """Nastaví obě směny najednou. Lékař nesmí mít obě směny úplně zakázané."""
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
                "Lékař nemůže pracovat ani na jedné směně. Povol mu alespoň jeden den "
                "alespoň pro denní nebo noční směnu."
            )
        doctor.availability[DAY] = day_shift
        doctor.availability[NIGHT] = night_shift
        return doctor

    def set_doctor_availability(self, doctor_id, shift, days):
        """Změní dostupnost jen jedné směny; druhá zůstane, jak byla."""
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
            raise ValueError("Konec volna (%s) je před začátkem (%s)." % (med_format_date(date_to), med_format_date(date_from)))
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

    # ------------------------------------------------------------------
    # Výběr lékařů, obsazení a převody na Konfiguraci
    # ------------------------------------------------------------------

    def selected_doctors(self, selected_ids):
        set_value = set(selected_ids)
        selected = [d for d in self.doctors if d.id in set_value]
        if len(selected) != len(set_value):
            raise ValueError("Někteří vybraní lékaři v projektu neexistují.")
        if not selected:
            raise ValueError("Musíš vybrat alespoň jednoho lékaře.")
        return selected

    def required_count_for(self, date_value, shift):
        weekday = "vikend" if date_value.weekday() >= 5 else "vsedni"
        return int(self.staffing[SHIFTS[shift]][weekday])

    def build_configuration(self, start, number_of_days, selected_ids, processes=None):
        """Převede projekt a zvolené období na Konfiguraci pro hledač.

        Dostupnost lékařů (týdenní dny i volna) se převede na pravidla
        zakaz_smena, projektová pravidla na pravidla hledače.
        """
        if not isinstance(start, date):
            raise ValueError("Začátek období musí být datum.")
        if number_of_days < 1 or number_of_days > 366:
            raise ValueError("Počet dní musí být 1 až 366.")
        selected = self.selected_doctors(selected_ids)
        description = "Projekt: %s | %s" % (self.name, med_format_period(start, number_of_days))
        k = Configuration(description, start, number_of_days)
        k.doctor_list = [d.name for d in selected]
        k.doctor_index = {d.name: i for i, d in enumerate(selected)}
        k.qualifications = [set(d.qualifications) for d in selected]
        for day in range(number_of_days):
            date_value = start + timedelta(days=day)
            k.shift_counts[day][DAY] = self.required_count_for(date_value, DAY)
            k.shift_counts[day][NIGHT] = self.required_count_for(date_value, NIGHT)
        k.coverage_descriptions = [
            "Denní směna: všední %d, víkend %d" % (
                self.staffing["DENNI"]["vsedni"], self.staffing["DENNI"]["vikend"]),
            "Noční směna: všední %d, víkend %d" % (
                self.staffing["NOCNI"]["vsedni"], self.staffing["NOCNI"]["vikend"]),
        ]

        rules = []
        if self.max_per_day:
            rules.append(Rule("max_denne", "max. %d služba na den" % self.max_per_day, 0, maximum=self.max_per_day))
        if self.ban_day_after_night:
            rules.append(Rule("po_noci", "po noční žádná denní", 0))

        # Dostupnost: týdenní dny + konkrétní volna.
        for index, doctor in enumerate(selected):
            for shift in (DAY, NIGHT):
                forbidden = set()
                for day in range(number_of_days):
                    date_value = start + timedelta(days=day)
                    if not doctor.is_available(date_value, shift):
                        forbidden.add(day)
                if forbidden:
                    rules.append(Rule(
                        "zakaz_smena", "dostupnost %s (%s)" % (doctor.name, SHIFTS[shift]), 0,
                        doctor=index, shift=shift, days=forbidden,
                    ))

        index_by_id = {d.id: i for i, d in enumerate(selected)}
        for rule in self.shift_counts:
            if rule["doktor"] not in index_by_id:
                continue
            type_value = None if rule["typ"] == "vse" else (DAY if rule["typ"] == "DENNI" else NIGHT)
            rules.append(Rule(
                "pocet", "počet služeb (%s)" % self.find_doctor(rule["doktor"]).name, 0,
                doctor=index_by_id[rule["doktor"]], kind=rule["druh"],
                number=int(rule["cislo"]), area=rule["oblast"], type_value=type_value,
            ))
        for rule in self.series:
            if rule["doktor"] not in index_by_id:
                continue
            rules.append(Rule(
                "serie", "série (%s)" % self.find_doctor(rule["doktor"]).name, 0,
                doctor=index_by_id[rule["doktor"]], kind=rule["druh"],
                maximum=int(rule["cislo"]),
            ))
        for rule in self.pairs:
            if rule["doktor1"] not in index_by_id or rule["doktor2"] not in index_by_id:
                continue
            i1 = index_by_id[rule["doktor1"]]
            i2 = index_by_id[rule["doktor2"]]
            if rule["druh"] == "nesmi_spolu":
                rules.append(Rule("nesmi_spolu", "dvojice nesmí spolu", 0, doctor1=i1, doctor2=i2))
            else:
                days = med_range_to_days(k, rule.get("dny", "vse"))
                rules.append(Rule(
                    "spolu_jen", "dvojice spolu jen (%s)" % RANGE_NAMES.get(rule.get("dny", "vse")), 0,
                    doctor1=i1, doctor2=i2, days=days,
                ))
        for rule in self.companions:
            if rule["doktor"] not in index_by_id:
                continue
            companions = tuple(index_by_id[i] for i in rule["spolecnici"] if i in index_by_id)
            rules.append(Rule(
                "spolecnik", "společník (%s)" % self.find_doctor(rule["doktor"]).name, 0,
                doctor=index_by_id[rule["doktor"]], companions=companions,
            ))
        for rule in self.requirements:
            shift = DAY if rule["smena"] == "DENNI" else NIGHT
            days = med_range_to_days(k, rule.get("dny", "vse"))
            k.requirements.append({
                "smena": shift, "dny": days, "kvalifikace": rule["kvalifikace"],
                "minimum": int(rule["minimum"]), "radek": 0,
                "popis": "pozadavek %s %s %s min %d" % (
                    rule["smena"], rule.get("dny", "vse"), rule["kvalifikace"],
                    int(rule["minimum"])),
            })
            k.requirement_descriptions.append(k.requirements[-1]["popis"])
        for rule in self.preferences:
            if rule["doktor"] not in index_by_id:
                continue
            shift = DAY if rule["smena"] == "DENNI" else NIGHT
            days = med_range_to_days(k, rule.get("dny", "vse"))
            rules.append(Rule(
                "preference", "preference (%s)" % self.find_doctor(rule["doktor"]).name, 0,
                doctor=index_by_id[rule["doktor"]], shift=shift, days=days,
            ))

        k.rules = rules
        k.settings = {"procesy": int(processes or self.processes)}
        return k

    # ------------------------------------------------------------------
    # Rozpisy
    # ------------------------------------------------------------------

    def _team_ids_to_indexes(self, team_ids, selected_ids):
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

    def _team_indexes_to_ids(self, team_indexes, selected_ids):
        selected = self.selected_doctors(selected_ids)
        return [[selected[i].id for i in team] for team in team_indexes]

    def add_schedule(self, start, number_of_days, selected_ids, team_ids, score=0,
                      source="vygenerováno", name=None):
        if name is None:
            name = "Rozpis č. %d" % self.next_schedule_id
        schedule = Schedule(
            self.next_schedule_id, name, datetime.now(), start, number_of_days,
            selected_ids, team_ids, problems=[], score=score, source=source,
        )
        self.next_schedule_id += 1
        self.schedules.append(schedule)
        self.med_validate_schedule(schedule)
        return schedule

    def add_schedule_from_result(self, start, number_of_days, selected_ids, team_indexes, score=0, source="vygenerováno"):
        team_ids = self._team_indexes_to_ids(team_indexes, selected_ids)
        return self.add_schedule(start, number_of_days, selected_ids, team_ids, score=score, source=source)

    def delete_schedule(self, schedule_id):
        schedule = self.find_schedule(schedule_id)
        if schedule is None:
            raise ValueError("Rozpis s číslem %s neexistuje." % schedule_id)
        self.schedules.remove(schedule)

    def med_validate_schedule(self, schedule):
        """Aktualizuje rozpis.problemy a rozpis.skore podle aktuálních pravidel."""
        try:
            k = self.build_configuration(schedule.start, schedule.number_of_days, schedule.selected_ids)
            team_indexes, missing = self._team_ids_to_indexes(schedule.teams, schedule.selected_ids)
        except ValueError as error:
            schedule.problems = [str(error)]
            return schedule.problems
        problems = []
        if missing:
            problems.append("Rozpis obsahuje neexistujícího lékaře (ID %s)." % ", ".join(map(str, sorted(missing))))
        problems.extend(med_validate_teams(k, team_indexes))
        schedule.problems = problems
        schedule.score = med_score_schedule(k, team_indexes)
        return problems

    # ------------------------------------------------------------------
    # Uložení a načtení projektu (JSON)
    # ------------------------------------------------------------------

    def to_dict(self):
        return {
            "verze": self.VERSION,
            "nazev": self.name,
            "dalsi_id_doktora": self.next_doctor_id,
            "dalsi_id_rozpisu": self.next_schedule_id,
            "doktori": [d.to_dict() for d in self.doctors],
            "max_denne": self.max_per_day,
            "po_noci": self.ban_day_after_night,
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
        project.doctors = [Doctor.from_dict(d) for d in data.get("doktori", [])]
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
        project.ban_day_after_night = bool(data.get("po_noci", True))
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
                requirement["kvalifikace"] = med_normalize_qualification(requirement.get("kvalifikace", ""))
            except ValueError:
                continue
            project.requirements.append(requirement)
        project.preferences = list(data.get("preference", []))
        project.processes = max(1, min(128, int(data.get("procesy", project.processes))))
        return project

    def save_action(self, path_value):
        folder = os.path.dirname(os.path.abspath(path_value))
        med_ensure_directory(folder)
        with open(path_value, "w", encoding="utf-8") as file_name:
            json.dump(self.to_dict(), file_name, ensure_ascii=False, indent=2)
            file_name.write("\n")

    @classmethod
    def load_action(cls, path_value):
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


def med_list_projects(folder):
    """Vrátí seřazené cesty k souborům projektů (.json) ve složce."""
    if not os.path.isdir(folder):
        return []
    return sorted(
        os.path.join(folder, name)
        for name in os.listdir(folder)
        if name.lower().endswith(".json") and os.path.isfile(os.path.join(folder, name))
    )
