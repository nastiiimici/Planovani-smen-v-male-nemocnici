"""Načítání a kontrola textové konfigurace nemocnice.

Konfigurace je obyčejný textový soubor (UTF-8). Řádky začínající znakem #
jsou komentáře. Chyby se hlásí spolu s číslem řádku, aby se dal soubor
snadno opravit.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import os
from datetime import date, timedelta

# Typy směn mají v programu pevné pořadí: 0 = denní, 1 = noční.
SHIFTS = ("DENNI", "NOCNI")
DAY = 0
NIGHT = 1

# České názvy dnů v týdnu bez diakritiky (pondělí = 0, ...).
DAYS_IN_WEEK = {
    "pondeli": 0,
    "utery": 1,
    "streda": 2,
    "ctvrtek": 3,
    "patek": 4,
    "sobota": 5,
    "nedele": 6,
}

DAY_NAMES = ("pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle")


class ConfigurationError(Exception):
    """Chyba v konfiguračním souboru nebo při jeho načítání."""

    def __init__(self, message, line=None, file_name=None):
        self.message = message
        self.line = line
        self.file_name = file_name
        parts = []
        if file_name:
            parts.append(str(file_name))
        if line is not None:
            parts.append("řádek %d" % line)
        if parts:
            super().__init__("%s: %s" % (": ".join(parts), message))
        else:
            super().__init__(message)


class Rule:
    """Jedno pravidlo nebo požadavek načtený z konfigurace.

    Význam hodnot v self.udaje závisí na typu pravidla (self.typ).
    """

    def __init__(self, rule_type, description, line, **data_values):
        self.type_value = rule_type
        self.description = description
        self.line = line
        self.data_values = data_values


class Configuration:
    """Datový model zadání: lékaři, období, obsazení směn a pravidla."""

    def __init__(self, path_value, start, number_of_days):
        self.source = path_value
        self.start = start
        self.number_of_days = number_of_days
        self.doctor_list = []
        self.doctor_index = {}
        self.qualifications = []
        self.coverage = []
        self.requirements = []
        self.rules = []
        self.shift_counts = [[0, 0] for _ in range(number_of_days)]
        self.settings = {}
        self.coverage_descriptions = []
        self.requirement_descriptions = []
        # Pomocné hodnoty, které naplní solver během přípravy výpočtu.
        self.candidates = None
        self._rule_groups = None
        self._max_per_day_value = None
        self._remaining_total = None
        self._remaining_week = None
        self._static_reason_cache = False

    def description(self):
        """Vrátí přehledné řádky s obsahem načtené konfigurace."""
        end = self.start + timedelta(days=self.number_of_days - 1)
        if self.number_of_days == 1:
            count_text = "1 den"
        elif self.number_of_days <= 4:
            count_text = "%d dny" % self.number_of_days
        else:
            count_text = "%d dní" % self.number_of_days
        lines = [
            "Konfigurace: %s" % self.source,
            "Období: %s až %s (%s)" % (
                self.start.strftime("%d.%m.%Y"),
                end.strftime("%d.%m.%Y"),
                count_text,
            ),
        ]
        doctor_list_text = []
        for i, first_name in enumerate(self.doctor_list):
            qualification = sorted(self.qualifications[i])
            if qualification:
                doctor_list_text.append("%s (%s)" % (first_name, ", ".join(qualification)))
            else:
                doctor_list_text.append(first_name)
        lines.append("Lékaři (%d): %s" % (len(self.doctor_list), ", ".join(doctor_list_text)))
        if self.coverage_descriptions:
            lines.append("Pokrytí směn:")
            for description in self.coverage_descriptions:
                lines.append("  " + description)
        if self.requirement_descriptions:
            lines.append("Požadavky na kvalifikaci:")
            for description in self.requirement_descriptions:
                lines.append("  " + description)
        if self.rules:
            lines.append("Pravidla (%d):" % len(self.rules))
            for i, rule in enumerate(self.rules, start=1):
                lines.append("  %d) %s" % (i, rule.description))
        else:
            lines.append("Pravidla: žádná")
        return lines


DIACRITICS = {
    "á": "a", "č": "c", "ď": "d", "é": "e", "ě": "e", "í": "i",
    "ň": "n", "ó": "o", "ř": "r", "š": "s", "ť": "t", "ú": "u",
    "ů": "u", "ý": "y", "ž": "z", "ä": "a", "ö": "o", "ü": "u",
}


def med_strip_diacritics(text):
    """Vrátí text malými písmeny a bez české diakritiky (pro klíčová slova)."""
    result = []
    for character in str(text).lower():
        result.append(DIACRITICS.get(character, character))
    return "".join(result)


def med_ensure_directory(path_value):
    """Vytvoří složku (i chybějící rodiče), pokud ještě neexistuje."""
    if not path_value or os.path.isdir(path_value):
        return
    parent = os.path.dirname(path_value)
    if parent and not os.path.isdir(parent):
        med_ensure_directory(parent)
    os.mkdir(path_value)


def med_doctors_text(count):
    """Správný český tvar: 1 lékař, 2 lékaři, 5 lékařů."""
    count = int(count)
    if count == 1:
        return "1 lékař"
    if 2 <= count <= 4:
        return "%d lékaři" % count
    return "%d lékařů" % count


def _doctor_index(configuration, first_name, line_number, line_text):
    if first_name not in configuration.doctor_index:
        raise ConfigurationError(
            "Neznámý lékař '%s' (musí být zadán řádkem 'lekar %s')." % (first_name, first_name),
            line_number,
            configuration.source,
        )
    return configuration.doctor_index[first_name]


def _shift_index(token, line_number, file_name):
    key_value = med_strip_diacritics(token)
    if key_value == "denni":
        return DAY
    if key_value == "nocni":
        return NIGHT
    raise ConfigurationError(
        "Neznámá směna '%s' (povolené hodnoty: DENNI, NOCNI)." % token,
        line_number,
        file_name,
    )


def _days_from_list(tokens, start, number_of_days, line_number, file_name):
    """Převede seznam tokenů (bez 'krome') na množinu indexů dní 0..N-1."""
    result_value = set()
    for original in tokens:
        token = med_strip_diacritics(original)
        if token == "vse":
            result_value.update(range(number_of_days))
        elif token in DAYS_IN_WEEK:
            required_day = DAYS_IN_WEEK[token]
            for i in range(number_of_days):
                if (start + timedelta(days=i)).weekday() == required_day:
                    result_value.add(i)
        elif token == "vikend":
            for i in range(number_of_days):
                if (start + timedelta(days=i)).weekday() >= 5:
                    result_value.add(i)
        elif token == "vsedni":
            for i in range(number_of_days):
                if (start + timedelta(days=i)).weekday() <= 4:
                    result_value.add(i)
        elif token.startswith("den:"):
            value = token[4:]
            if not value.isdigit():
                raise ConfigurationError(
                    "Neplatný výraz dne '%s' (správně např. den:5)." % original,
                    line_number, file_name,
                )
            day = int(value)
            if day < 1 or day > number_of_days:
                raise ConfigurationError(
                    "Den %d je mimo období 1..%d." % (day, number_of_days),
                    line_number, file_name,
                )
            result_value.add(day - 1)
        elif token.startswith("dny:"):
            value = token[4:]
            parts = value.split("-")
            if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
                raise ConfigurationError(
                    "Neplatný výraz dne '%s' (správně např. dny:8-14)." % original,
                    line_number, file_name,
                )
            date_from = int(parts[0])
            date_to = int(parts[1])
            if date_from < 1 or date_to < date_from or date_to > number_of_days:
                raise ConfigurationError(
                    "Rozsah dní %d-%d je mimo období 1..%d." % (date_from, date_to, number_of_days),
                    line_number, file_name,
                )
            result_value.update(range(date_from - 1, date_to))
        elif token.startswith("tyden:"):
            value = token[6:]
            if not value.isdigit() or int(value) < 1:
                raise ConfigurationError(
                    "Neplatný výraz dne '%s' (správně např. tyden:2)." % original,
                    line_number, file_name,
                )
            week = int(value)
            date_from = (week - 1) * 7 + 1
            if date_from > number_of_days:
                raise ConfigurationError(
                    "Týden %d je mimo období (%d dní)." % (week, number_of_days),
                    line_number, file_name,
                )
            date_to = min(week * 7, number_of_days)
            result_value.update(range(date_from - 1, date_to))
        elif token.startswith("posledni_") and token.endswith("_mesice"):
            day_name = token[len("posledni_"):-len("_mesice")]
            if day_name not in DAYS_IN_WEEK:
                raise ConfigurationError(
                    "Neznámý výraz dne '%s'." % original,
                    line_number, file_name,
                )
            required_day = DAYS_IN_WEEK[day_name]
            for i in range(number_of_days):
                date_value = start + timedelta(days=i)
                next_week = date_value + timedelta(days=7)
                if date_value.weekday() == required_day and next_week.month != date_value.month:
                    result_value.add(i)
        else:
            raise ConfigurationError(
                "Neznámý výraz dne '%s' (použij např. pondeli, vikend, vsedni, "
                "den:5, dny:8-14, tyden:2, vse, posledni_pondeli_mesice)." % original,
                line_number, file_name,
            )
    return result_value


def med_load_day_expression(tokens, start, number_of_days, line_number=None, file_name=None):
    """Převede výraz dne (i s částí 'krome') na množinu indexů dní."""
    if not tokens:
        raise ConfigurationError("Chybí výraz dne.", line_number, file_name)
    small_value = [med_strip_diacritics(t) for t in tokens]
    if "krome" in small_value:
        if small_value.count("krome") > 1:
            raise ConfigurationError("Slovo 'krome' může být ve výrazu dne jen jednou.", line_number, file_name)
        position = small_value.index("krome")
        base_config = tokens[:position]
        exceptions = tokens[position + 1:]
        if not base_config or not exceptions:
            raise ConfigurationError("Výraz 'krome' musí mít dny před i po sobě (např. pondeli krome den:22).", line_number, file_name)
        return (_days_from_list(base_config, start, number_of_days, line_number, file_name)
                - _days_from_list(exceptions, start, number_of_days, line_number, file_name))
    return _days_from_list(tokens, start, number_of_days, line_number, file_name)


def med_parse_mode(tokens, line_number=None, file_name=None):
    """Převede tokeny 'rezim ...' na dvojici (rezim, hodnota)."""
    if len(tokens) < 2:
        raise ConfigurationError("Režim musí být: rezim BEZ | rezim LIMIT N | rezim TIMEOUT X.", line_number, file_name)
    kind = med_strip_diacritics(tokens[1])
    if kind == "bez":
        if len(tokens) != 2:
            raise ConfigurationError("Režim BEZ nemá žádný další parametr.", line_number, file_name)
        return ("BEZ", None)
    if kind == "limit":
        if len(tokens) != 3:
            raise ConfigurationError("Režim LIMIT musí mít tvar: rezim LIMIT N.", line_number, file_name)
        try:
            value = int(tokens[2])
        except ValueError:
            raise ConfigurationError("Limit N musí být kladné celé číslo.", line_number, file_name)
        if value < 1:
            raise ConfigurationError("Limit N musí být alespoň 1.", line_number, file_name)
        return ("LIMIT", value)
    if kind == "timeout":
        if len(tokens) != 3:
            raise ConfigurationError("Režim TIMEOUT musí mít tvar: rezim TIMEOUT X.", line_number, file_name)
        try:
            value = float(tokens[2].replace(",", "."))
        except ValueError:
            raise ConfigurationError("Timeout X musí být kladné číslo (v sekundách).", line_number, file_name)
        if value <= 0:
            raise ConfigurationError("Timeout X musí být větší než 0.", line_number, file_name)
        return ("TIMEOUT", value)
    raise ConfigurationError("Neznámý režim '%s' (povolené: BEZ, LIMIT, TIMEOUT)." % tokens[1], line_number, file_name)


def med_load_configuration(path_value):
    """Načte a zkontroluje konfigurační soubor. Vrátí objekt Configuration."""
    try:
        with open(path_value, "r", encoding="utf-8") as file_name:
            lines = file_name.readlines()
    except FileNotFoundError:
        raise ConfigurationError("Soubor '%s' neexistuje." % path_value)
    except UnicodeDecodeError:
        raise ConfigurationError("Soubor '%s' není uložen v kódování UTF-8." % path_value)
    except OSError as error:
        raise ConfigurationError("Soubor '%s' se nepodařilo přečíst: %s" % (path_value, error))
    return med_load_configuration_from_text(lines, path_value)


def med_load_configuration_from_text(lines, path_value="<text>"):
    """Stejné jako load_configuration, ale vstupem je seznam řádků."""
    # Převedeme na dvojice (číslo řádku, text bez komentáře a okrajových mezer).
    content = []
    for number, line in enumerate(lines, start=1):
        text = line.split("#", 1)[0].strip()
        if text:
            content.append((number, text))

    start = None
    number_of_days = None
    doctor_list = []
    doctor_index = {}
    settings = {}

    # První průchod: období, lékaři a výchozí nastavení běhu.
    for number, text in content:
        tokens = text.split()
        key_value = med_strip_diacritics(tokens[0])
        if key_value == "obdobi":
            if start is not None:
                raise ConfigurationError("Řádek 'obdobi' může být v souboru jen jednou.", number, path_value)
            if len(tokens) != 3:
                raise ConfigurationError("Období musí být: obdobi RRRR-MM-DD N (např. obdobi 2026-01-05 7).", number, path_value)
            try:
                parts = tokens[1].split("-")
                if len(parts) != 3:
                    raise ValueError
                start = date(int(parts[0]), int(parts[1]), int(parts[2]))
            except ValueError:
                raise ConfigurationError("Neplatné datum '%s' (správně např. 2026-01-05)." % tokens[1], number, path_value)
            try:
                number_of_days = int(tokens[2])
            except ValueError:
                raise ConfigurationError("Počet dní musí být kladné celé číslo.", number, path_value)
            if number_of_days < 1 or number_of_days > 366:
                raise ConfigurationError("Počet dní musí být v rozmezí 1 až 366.", number, path_value)
        elif key_value == "lekar":
            if len(tokens) != 2:
                raise ConfigurationError("Lékař musí být: lekar Jmeno (bez mezer).", number, path_value)
            first_name = tokens[1]
            if first_name in doctor_index:
                raise ConfigurationError("Lékař '%s' je v souboru uveden vícekrát." % first_name, number, path_value)
            doctor_index[first_name] = len(doctor_list)
            doctor_list.append(first_name)
        elif key_value == "rezim":
            if "rezim" in settings:
                raise ConfigurationError("Řádek 'rezim' může být v souboru jen jednou.", number, path_value)
            settings["rezim"] = med_parse_mode(tokens, number, path_value)
        elif key_value == "procesy":
            if "procesy" in settings:
                raise ConfigurationError("Řádek 'procesy' může být v souboru jen jednou.", number, path_value)
            if len(tokens) != 2:
                raise ConfigurationError("Počet procesů musí být: procesy N.", number, path_value)
            try:
                number_of_processes = int(tokens[1])
            except ValueError:
                raise ConfigurationError("Počet procesů musí být celé číslo.", number, path_value)
            if number_of_processes < 1 or number_of_processes > 128:
                raise ConfigurationError("Počet procesů musí být v rozmezí 1 až 128.", number, path_value)
            settings["procesy"] = number_of_processes
        elif key_value == "max_ulozit":
            if "max_ulozit" in settings:
                raise ConfigurationError("Řádek 'max_ulozit' může být v souboru jen jednou.", number, path_value)
            if len(tokens) != 2:
                raise ConfigurationError("Maximální počet uložených řešení musí být: max_ulozit vsechny | N.", number, path_value)
            if med_strip_diacritics(tokens[1]) == "vsechny":
                settings["max_ulozit"] = None
            else:
                try:
                    maximum = int(tokens[1])
                except ValueError:
                    raise ConfigurationError("Hodnota max_ulozit musí být 'vsechny' nebo nezáporné celé číslo.", number, path_value)
                if maximum < 0:
                    raise ConfigurationError("Hodnota max_ulozit nesmí být záporná.", number, path_value)
                settings["max_ulozit"] = maximum
        elif key_value in ("kvalifikace", "pokryti", "pozadavek", "pravidlo", "dvojice", "spolecnik", "preference"):
            # Tyto řádky zpracujeme ve druhém průchodu (potřebují už znát všechny lékaře).
            pass
        else:
            raise ConfigurationError("Neznámý příkaz '%s'." % tokens[0], number, path_value)

    if start is None:
        raise ConfigurationError("Chybí řádek 'obdobi RRRR-MM-DD N'.", None, path_value)
    if not doctor_list:
        raise ConfigurationError("Není zadán žádný lékař (řádek 'lekar Jmeno').", None, path_value)

    configuration = Configuration(path_value, start, number_of_days)
    configuration.doctor_list = doctor_list
    configuration.doctor_index = doctor_index
    configuration.qualifications = [set() for _ in doctor_list]
    configuration.settings = settings

    # Nejprve načteme všechny kvalifikace, aby na jejich pořadí v souboru nezáleželo.
    for number, text in content:
        tokens = text.split()
        if med_strip_diacritics(tokens[0]) != "kvalifikace":
            continue
        if len(tokens) < 3:
            raise ConfigurationError("Kvalifikace musí být: kvalifikace Jmeno Kval1 [Kval2 ...].", number, path_value)
        index = _doctor_index(configuration, tokens[1], number, text)
        for qualification in tokens[2:]:
            configuration.qualifications[index].add(qualification)

    # Druhý průchod: obsazení, pravidla a preference.
    for number, text in content:
        tokens = text.split()
        key_value = med_strip_diacritics(tokens[0])
        if key_value in ("obdobi", "lekar", "rezim", "procesy", "max_ulozit", "kvalifikace"):
            continue

        if key_value == "pokryti":
            # pokryti SMENA dny... pocet
            if len(tokens) < 4:
                raise ConfigurationError("Pokrytí musí být: pokryti DENNI|NOCNI dny... pocet.", number, path_value)
            shift = _shift_index(tokens[1], number, path_value)
            try:
                count = int(tokens[-1])
            except ValueError:
                raise ConfigurationError("Počet lékařů na směně musí být celé číslo.", number, path_value)
            if count < 0:
                raise ConfigurationError("Počet lékařů na směně nesmí být záporný.", number, path_value)
            if count > len(doctor_list):
                raise ConfigurationError(
                    "Na směnu je požadováno %d lékařů, ale v nemocnici je jen %d." % (count, len(doctor_list)),
                    number, path_value,
                )
            days = med_load_day_expression(tokens[2:-1], start, number_of_days, number, path_value)
            if not days:
                # Prázdný výraz (např. vše kromě všeho) není užitečný, ale není to chyba.
                pass
            configuration.coverage.append({
                "smena": shift, "dny": days, "pocet": count, "radek": number, "popis": text,
            })
            configuration.coverage_descriptions.append(text)

        elif key_value == "pozadavek":
            # pozadavek SMENA dny... KVALIFIKACE min N
            if len(tokens) < 6:
                raise ConfigurationError(
                    "Požadavek musí být: pozadavek DENNI|NOCNI dny... KVALIFIKACE min N.", number, path_value
                )
            shift = _shift_index(tokens[1], number, path_value)
            if med_strip_diacritics(tokens[-2]) != "min":
                raise ConfigurationError("Požadavek musí končit slovy 'min N'.", number, path_value)
            qualifications = tokens[-3]
            try:
                minimum = int(tokens[-1])
            except ValueError:
                raise ConfigurationError("Počet lékařů s kvalifikací musí být celé číslo.", number, path_value)
            if minimum < 0:
                raise ConfigurationError("Počet lékařů s kvalifikací nesmí být záporný.", number, path_value)
            if not any(qualifications in s for s in configuration.qualifications):
                raise ConfigurationError(
                    "Kvalifikaci '%s' nemá žádný lékař (zkontroluj řádky 'kvalifikace')." % qualifications,
                    number, path_value,
                )
            days = med_load_day_expression(tokens[2:-3], start, number_of_days, number, path_value)
            configuration.requirements.append({
                "smena": shift, "dny": days, "kvalifikace": qualifications,
                "minimum": minimum, "radek": number, "popis": text,
            })
            configuration.requirement_descriptions.append(text)

        elif key_value == "pravidlo":
            if len(tokens) < 2:
                raise ConfigurationError("Pravidlo musí mít název (např. pravidlo max_denne 1).", number, path_value)
            subtype = med_strip_diacritics(tokens[1])
            if subtype == "max_denne":
                if len(tokens) != 3:
                    raise ConfigurationError("Pravidlo musí být: pravidlo max_denne N.", number, path_value)
                try:
                    maximum = int(tokens[2])
                except ValueError:
                    raise ConfigurationError("Maximum služeb na den musí být celé číslo.", number, path_value)
                if maximum < 1:
                    raise ConfigurationError("Maximum služeb na den musí být alespoň 1.", number, path_value)
                configuration.rules.append(Rule("max_denne", text, number, maximum=maximum))
            elif subtype == "po_noci_zadna_denni":
                if len(tokens) != 2:
                    raise ConfigurationError("Pravidlo 'po_noci_zadna_denni' nemá žádný parametr.", number, path_value)
                configuration.rules.append(Rule("po_noci", text, number))
            elif subtype == "zakaz":
                if len(tokens) < 4:
                    raise ConfigurationError("Pravidlo musí být: pravidlo zakaz Jmeno dny....", number, path_value)
                doctor = _doctor_index(configuration, tokens[2], number, text)
                days = med_load_day_expression(tokens[3:], start, number_of_days, number, path_value)
                configuration.rules.append(Rule("zakaz", text, number, doctor=doctor, days=days))
            elif subtype == "jen_smena":
                if len(tokens) != 4:
                    raise ConfigurationError("Pravidlo musí být: pravidlo jen_smena Jmeno DENNI|NOCNI.", number, path_value)
                doctor = _doctor_index(configuration, tokens[2], number, text)
                shift = _shift_index(tokens[3], number, path_value)
                configuration.rules.append(Rule("jen_smena", text, number, doctor=doctor, shift=shift))
            elif subtype == "zakaz_smena":
                if len(tokens) < 5:
                    raise ConfigurationError("Pravidlo musí být: pravidlo zakaz_smena Jmeno DENNI|NOCNI dny....", number, path_value)
                doctor = _doctor_index(configuration, tokens[2], number, text)
                shift = _shift_index(tokens[3], number, path_value)
                days = med_load_day_expression(tokens[4:], start, number_of_days, number, path_value)
                configuration.rules.append(Rule("zakaz_smena", text, number, doctor=doctor, shift=shift, days=days))
            elif subtype == "pocet":
                if len(tokens) != 7:
                    raise ConfigurationError(
                        "Pravidlo musí být: pravidlo pocet Jmeno min|max N celkem|tyden vse|DENNI|NOCNI.", number, path_value
                    )
                doctor = _doctor_index(configuration, tokens[2], number, text)
                kind = med_strip_diacritics(tokens[3])
                if kind not in ("min", "max"):
                    raise ConfigurationError("Druh počtu musí být 'min' nebo 'max'.", number, path_value)
                try:
                    count_number = int(tokens[4])
                except ValueError:
                    raise ConfigurationError("Počet služeb musí být celé číslo.", number, path_value)
                if count_number < 0:
                    raise ConfigurationError("Počet služeb nesmí být záporný.", number, path_value)
                area = med_strip_diacritics(tokens[5])
                if area not in ("celkem", "tyden"):
                    raise ConfigurationError("Oblast počtu musí být 'celkem' nebo 'tyden'.", number, path_value)
                type_text = med_strip_diacritics(tokens[6])
                if type_text == "vse":
                    type_value = None
                elif type_text == "denni":
                    type_value = DAY
                elif type_text == "nocni":
                    type_value = NIGHT
                else:
                    raise ConfigurationError("Typ služeb musí být 'vse', 'DENNI' nebo 'NOCNI'.", number, path_value)
                configuration.rules.append(Rule(
                    "pocet", text, number, doctor=doctor, kind=kind, number=count_number, area=area, type_value=type_value
                ))
            elif subtype == "serie":
                if len(tokens) != 5:
                    raise ConfigurationError("Pravidlo musí být: pravidlo serie Jmeno max_dni|max_noci N.", number, path_value)
                doctor = _doctor_index(configuration, tokens[2], number, text)
                kind = med_strip_diacritics(tokens[3])
                if kind not in ("max_dni", "max_noci"):
                    raise ConfigurationError("Druh série musí být 'max_dni' nebo 'max_noci'.", number, path_value)
                try:
                    maximum = int(tokens[4])
                except ValueError:
                    raise ConfigurationError("Maximum série musí být celé číslo.", number, path_value)
                if maximum < 0:
                    raise ConfigurationError("Maximum série nesmí být záporné.", number, path_value)
                configuration.rules.append(Rule("serie", text, number, doctor=doctor, kind=kind, maximum=maximum))
            else:
                raise ConfigurationError("Neznámé pravidlo '%s'." % tokens[1], number, path_value)

        elif key_value == "dvojice":
            if len(tokens) < 4:
                raise ConfigurationError("Dvojice musí být: dvojice A B nesmi_spolu | dvojice A B spolu_jen dny....", number, path_value)
            doctor1 = _doctor_index(configuration, tokens[1], number, text)
            doctor2 = _doctor_index(configuration, tokens[2], number, text)
            if doctor1 == doctor2:
                raise ConfigurationError("Dvojice musí být dva různí lékaři.", number, path_value)
            kind = med_strip_diacritics(tokens[3])
            if kind == "nesmi_spolu":
                if len(tokens) != 4:
                    raise ConfigurationError("Dvojice 'nesmi_spolu' nemá další parametry.", number, path_value)
                configuration.rules.append(Rule("nesmi_spolu", text, number, doctor1=doctor1, doctor2=doctor2))
            elif kind == "spolu_jen":
                if len(tokens) < 5:
                    raise ConfigurationError("Dvojice 'spolu_jen' musí mít dny (např. spolu_jen vikend).", number, path_value)
                days = med_load_day_expression(tokens[4:], start, number_of_days, number, path_value)
                configuration.rules.append(Rule(
                    "spolu_jen", text, number, doctor1=doctor1, doctor2=doctor2, days=days
                ))
            else:
                raise ConfigurationError("Druh dvojice musí být 'nesmi_spolu' nebo 'spolu_jen'.", number, path_value)

        elif key_value == "spolecnik":
            if len(tokens) < 3:
                raise ConfigurationError("Společník musí být: spolecnik Jmeno Spolecnik1 [Spolecnik2 ...].", number, path_value)
            doctor = _doctor_index(configuration, tokens[1], number, text)
            companions = []
            for first_name in tokens[2:]:
                index = _doctor_index(configuration, first_name, number, text)
                if index == doctor:
                    raise ConfigurationError("Lékař '%s' nemůže být společnikem sám sobě." % first_name, number, path_value)
                if index in companions:
                    raise ConfigurationError("Společník '%s' je uveden vícekrát." % first_name, number, path_value)
                companions.append(index)
            configuration.rules.append(Rule(
                "spolecnik", text, number, doctor=doctor, companions=tuple(companions)
            ))

        elif key_value == "preference":
            if len(tokens) < 3:
                raise ConfigurationError("Preference musí být: preference Jmeno DENNI|NOCNI [dny...].", number, path_value)
            doctor = _doctor_index(configuration, tokens[1], number, text)
            shift = _shift_index(tokens[2], number, path_value)
            if len(tokens) == 3:
                days = set(range(number_of_days))
            else:
                days = med_load_day_expression(tokens[3:], start, number_of_days, number, path_value)
            configuration.rules.append(Rule(
                "preference", text, number, doctor=doctor, shift=shift, days=days
            ))

        else:
            raise ConfigurationError("Neznámý příkaz '%s'." % tokens[0], number, path_value)

    # Z pokrytí sestavíme pro každý den a typ směny přesně požadovaný počet lékařů.
    for day in range(number_of_days):
        date_value = start + timedelta(days=day)
        for shift in (DAY, NIGHT):
            findings = [
                p for p in configuration.coverage
                if p["smena"] == shift and day in p["dny"]
            ]
            day_description = "den %d (%s, %s)" % (day + 1, date_value.strftime("%d.%m.%Y"), DAY_NAMES[date_value.weekday()])
            if not findings:
                raise ConfigurationError(
                    "Pro směnu %s není zadáno pokrytí pro %s." % (SHIFTS[shift], day_description),
                    None, path_value,
                )
            if len(findings) > 1:
                lines = ", ".join(str(p["radek"]) for p in findings)
                raise ConfigurationError(
                    "Pokrytí směny %s se pro %s překrývá (řádky %s)." % (SHIFTS[shift], day_description, lines),
                    None, path_value,
                )
            configuration.shift_counts[day][shift] = findings[0]["pocet"]

    return configuration
