import os
from datetime import date, timedelta
SHIFTS = ("DENNI", "NOCNI")
DAY = 0
NIGHT = 1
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
class Rule:
    def __init__(self, rule_type, description, line, **data_values):
        self.type_value = rule_type
        self.description = description
        self.line = line
        self.data_values = data_values
class Config:
    def __init__(self, path_value, start, day_count):
        self.source = path_value
        self.start = start
        self.day_count = day_count
        self.doctor_list = []
        self.doctor_index = {}
        self.qualifications = []
        self.coverage = []
        self.requirements = []
        self.rules = []
        self.shift_counts = [[0, 0] for _ in range(day_count)]
        self.settings = {}
        self.cover_texts = []
        self.req_texts = []
        self.candidates = None
        self._rule_groups = None
        self._max_day = None
        self._remaining_total = None
        self._remaining_week = None
        self._reason_cache = False
    def description(self):
        end = self.start + timedelta(days=self.day_count - 1)
        if self.day_count == 1:
            count_text = "1 den"
        elif self.day_count <= 4:
            count_text = "%d dny" % self.day_count
        else:
            count_text = "%d dní" % self.day_count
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
        if self.cover_texts:
            lines.append("Pokrytí směn:")
            for description in self.cover_texts:
                lines.append("  " + description)
        if self.req_texts:
            lines.append("Požadavky na kvalifikaci:")
            for description in self.req_texts:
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
def med_strip(text):
    result = []
    for character in str(text).lower():
        result.append(DIACRITICS.get(character, character))
    return "".join(result)
def med_mkdir(path_value):
    if not path_value or os.path.isdir(path_value):
        return
    parent = os.path.dirname(path_value)
    if parent and not os.path.isdir(parent):
        med_mkdir(parent)
    os.mkdir(path_value)
def med_doctors(count):
    count = int(count)
    if count == 1:
        return "1 lékař"
    if 2 <= count <= 4:
        return "%d lékaři" % count
    return "%d lékařů" % count
def _doctor_index(config, first_name, line_number, line_text):
    if first_name not in config.doctor_index:
        raise ValueError("Neznámý lékař '%s' (musí být zadán řádkem 'lekar %s')." % (first_name, first_name))
    return config.doctor_index[first_name]
def _shift_index(token, line_number, file_name):
    key_value = med_strip(token)
    if key_value == "denni":
        return DAY
    if key_value == "nocni":
        return NIGHT
    raise ValueError("Neznámá směna '%s' (povolené hodnoty: DENNI, NOCNI)." % token)
def _days_from_list(tokens, start, day_count, line_number, file_name):
    result_value = set()
    for original in tokens:
        token = med_strip(original)
        if token == "vse":
            result_value.update(range(day_count))
        elif token in DAYS_IN_WEEK:
            required_day = DAYS_IN_WEEK[token]
            for i in range(day_count):
                if (start + timedelta(days=i)).weekday() == required_day:
                    result_value.add(i)
        elif token == "vikend":
            for i in range(day_count):
                if (start + timedelta(days=i)).weekday() >= 5:
                    result_value.add(i)
        elif token == "vsedni":
            for i in range(day_count):
                if (start + timedelta(days=i)).weekday() <= 4:
                    result_value.add(i)
        elif token.startswith("den:"):
            value = token[4:]
            if not value.isdigit():
                raise ValueError("Neplatný výraz dne '%s' (správně např. den:5)." % original)
            day = int(value)
            if day < 1 or day > day_count:
                raise ValueError('Den %d je mimo období 1..%d.' % (day, day_count))
            result_value.add(day - 1)
        elif token.startswith("dny:"):
            value = token[4:]
            parts = value.split("-")
            if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
                raise ValueError("Neplatný výraz dne '%s' (správně např. dny:8-14)." % original)
            date_from = int(parts[0])
            date_to = int(parts[1])
            if date_from < 1 or date_to < date_from or date_to > day_count:
                raise ValueError('Rozsah dní %d-%d je mimo období 1..%d.' % (date_from, date_to, day_count))
            result_value.update(range(date_from - 1, date_to))
        elif token.startswith("tyden:"):
            value = token[6:]
            if not value.isdigit() or int(value) < 1:
                raise ValueError("Neplatný výraz dne '%s' (správně např. tyden:2)." % original)
            week = int(value)
            date_from = (week - 1) * 7 + 1
            if date_from > day_count:
                raise ValueError('Týden %d je mimo období (%d dní).' % (week, day_count))
            date_to = min(week * 7, day_count)
            result_value.update(range(date_from - 1, date_to))
        elif token.startswith("posledni_") and token.endswith("_mesice"):
            day_name = token[len("posledni_"):-len("_mesice")]
            if day_name not in DAYS_IN_WEEK:
                raise ValueError("Neznámý výraz dne '%s'." % original)
            required_day = DAYS_IN_WEEK[day_name]
            for i in range(day_count):
                date_value = start + timedelta(days=i)
                next_week = date_value + timedelta(days=7)
                if date_value.weekday() == required_day and next_week.month != date_value.month:
                    result_value.add(i)
        else:
            raise ValueError("Neznámý výraz dne '%s' (použij např. pondeli, vikend, vsedni, den:5, dny:8-14, tyden:2, vse, posledni_pondeli_mesice)." % original)
    return result_value
def med_load_expr(tokens, start, day_count, line_number=None, file_name=None):
    if not tokens:
        raise ValueError('Chybí výraz dne.')
    small_value = [med_strip(t) for t in tokens]
    if "krome" in small_value:
        if small_value.count("krome") > 1:
            raise ValueError("Slovo 'krome' může být ve výrazu dne jen jednou.")
        position = small_value.index("krome")
        base_config = tokens[:position]
        exceptions = tokens[position + 1:]
        if not base_config or not exceptions:
            raise ValueError("Výraz 'krome' musí mít dny před i po sobě (např. pondeli krome den:22).")
        return (_days_from_list(base_config, start, day_count, line_number, file_name)
                - _days_from_list(exceptions, start, day_count, line_number, file_name))
    return _days_from_list(tokens, start, day_count, line_number, file_name)
def med_mode(tokens, line_number=None, file_name=None):
    if len(tokens) < 2:
        raise ValueError('Režim musí být: rezim BEZ | rezim LIMIT N | rezim TIMEOUT X.')
    kind = med_strip(tokens[1])
    if kind == "bez":
        if len(tokens) != 2:
            raise ValueError('Režim BEZ nemá žádný další parametr.')
        return ("BEZ", None)
    if kind == "limit":
        if len(tokens) != 3:
            raise ValueError('Režim LIMIT musí mít tvar: rezim LIMIT N.')
        try:
            value = int(tokens[2])
        except ValueError:
            raise ValueError('Limit N musí být kladné celé číslo.')
        if value < 1:
            raise ValueError('Limit N musí být alespoň 1.')
        return ("LIMIT", value)
    if kind == "timeout":
        if len(tokens) != 3:
            raise ValueError('Režim TIMEOUT musí mít tvar: rezim TIMEOUT X.')
        try:
            value = float(tokens[2].replace(",", "."))
        except ValueError:
            raise ValueError('Timeout X musí být kladné číslo (v sekundách).')
        if value <= 0:
            raise ValueError('Timeout X musí být větší než 0.')
        return ("TIMEOUT", value)
    raise ValueError("Neznámý režim '%s' (povolené: BEZ, LIMIT, TIMEOUT)." % tokens[1])
def med_load_file(path_value):
    try:
        with open(path_value, "r", encoding="utf-8") as file_name:
            lines = file_name.readlines()
    except FileNotFoundError:
        raise ValueError("Soubor '%s' neexistuje." % path_value)
    except UnicodeDecodeError:
        raise ValueError("Soubor '%s' není uložen v kódování UTF-8." % path_value)
    except OSError as error:
        raise ValueError("Soubor '%s' se nepodařilo přečíst: %s" % (path_value, error))
    return med_load_text(lines, path_value)
def med_load_text(lines, path_value="<text>"):
    content = []
    for number, line in enumerate(lines, start=1):
        text = line.split("#", 1)[0].strip()
        if text:
            content.append((number, text))
    start = None
    day_count = None
    doctor_list = []
    doctor_index = {}
    settings = {}
    for number, text in content:
        tokens = text.split()
        key_value = med_strip(tokens[0])
        if key_value == "obdobi":
            if start is not None:
                raise ValueError("Řádek 'obdobi' může být v souboru jen jednou.")
            if len(tokens) != 3:
                raise ValueError('Období musí být: obdobi RRRR-MM-DD N (např. obdobi 2026-01-05 7).')
            try:
                parts = tokens[1].split("-")
                if len(parts) != 3:
                    raise ValueError
                start = date(int(parts[0]), int(parts[1]), int(parts[2]))
            except ValueError:
                raise ValueError("Neplatné datum '%s' (správně např. 2026-01-05)." % tokens[1])
            try:
                day_count = int(tokens[2])
            except ValueError:
                raise ValueError('Počet dní musí být kladné celé číslo.')
            if day_count < 1 or day_count > 366:
                raise ValueError('Počet dní musí být v rozmezí 1 až 366.')
        elif key_value == "lekar":
            if len(tokens) != 2:
                raise ValueError('Lékař musí být: lekar Jmeno (bez mezer).')
            first_name = tokens[1]
            if first_name in doctor_index:
                raise ValueError("Lékař '%s' je v souboru uveden vícekrát." % first_name)
            doctor_index[first_name] = len(doctor_list)
            doctor_list.append(first_name)
        elif key_value == "rezim":
            if "rezim" in settings:
                raise ValueError("Řádek 'rezim' může být v souboru jen jednou.")
            settings["rezim"] = med_mode(tokens, number, path_value)
        elif key_value == "procesy":
            if "procesy" in settings:
                raise ValueError("Řádek 'procesy' může být v souboru jen jednou.")
            if len(tokens) != 2:
                raise ValueError('Počet procesů musí být: procesy N.')
            try:
                process_count = int(tokens[1])
            except ValueError:
                raise ValueError('Počet procesů musí být celé číslo.')
            if process_count < 1 or process_count > 128:
                raise ValueError('Počet procesů musí být v rozmezí 1 až 128.')
            settings["procesy"] = process_count
        elif key_value == "max_ulozit":
            if "max_ulozit" in settings:
                raise ValueError("Řádek 'max_ulozit' může být v souboru jen jednou.")
            if len(tokens) != 2:
                raise ValueError('Maximální počet uložených řešení musí být: max_ulozit vsechny | N.')
            if med_strip(tokens[1]) == "vsechny":
                settings["max_ulozit"] = None
            else:
                try:
                    maximum = int(tokens[1])
                except ValueError:
                    raise ValueError("Hodnota max_ulozit musí být 'vsechny' nebo nezáporné celé číslo.")
                if maximum < 0:
                    raise ValueError('Hodnota max_ulozit nesmí být záporná.')
                settings["max_ulozit"] = maximum
        elif key_value in ("kvalifikace", "pokryti", "pozadavek", "pravidlo", "dvojice", "spolecnik", "preference"):
            pass
        else:
            raise ValueError("Neznámý příkaz '%s'." % tokens[0])
    if start is None:
        raise ValueError("Chybí řádek 'obdobi RRRR-MM-DD N'.")
    if not doctor_list:
        raise ValueError("Není zadán žádný lékař (řádek 'lekar Jmeno').")
    config = Config(path_value, start, day_count)
    config.doctor_list = doctor_list
    config.doctor_index = doctor_index
    config.qualifications = [set() for _ in doctor_list]
    config.settings = settings
    for number, text in content:
        tokens = text.split()
        if med_strip(tokens[0]) != "kvalifikace":
            continue
        if len(tokens) < 3:
            raise ValueError('Kvalifikace musí být: kvalifikace Jmeno Kval1 [Kval2 ...].')
        index = _doctor_index(config, tokens[1], number, text)
        for qualification in tokens[2:]:
            config.qualifications[index].add(qualification)
    for number, text in content:
        tokens = text.split()
        key_value = med_strip(tokens[0])
        if key_value in ("obdobi", "lekar", "rezim", "procesy", "max_ulozit", "kvalifikace"):
            continue
        if key_value == "pokryti":
            if len(tokens) < 4:
                raise ValueError('Pokrytí musí být: pokryti DENNI|NOCNI dny... pocet.')
            shift = _shift_index(tokens[1], number, path_value)
            try:
                count = int(tokens[-1])
            except ValueError:
                raise ValueError('Počet lékařů na směně musí být celé číslo.')
            if count < 0:
                raise ValueError('Počet lékařů na směně nesmí být záporný.')
            if count > len(doctor_list):
                raise ValueError('Na směnu je požadováno %d lékařů, ale v nemocnici je jen %d.' % (count, len(doctor_list)))
            days = med_load_expr(tokens[2:-1], start, day_count, number, path_value)
            if not days:
                pass
            config.coverage.append({
                "smena": shift, "dny": days, "pocet": count, "radek": number, "popis": text,
            })
            config.cover_texts.append(text)
        elif key_value == "pozadavek":
            if len(tokens) < 6:
                raise ValueError('Požadavek musí být: pozadavek DENNI|NOCNI dny... KVALIFIKACE min N.')
            shift = _shift_index(tokens[1], number, path_value)
            if med_strip(tokens[-2]) != "min":
                raise ValueError("Požadavek musí končit slovy 'min N'.")
            qualifications = tokens[-3]
            try:
                minimum = int(tokens[-1])
            except ValueError:
                raise ValueError('Počet lékařů s kvalifikací musí být celé číslo.')
            if minimum < 0:
                raise ValueError('Počet lékařů s kvalifikací nesmí být záporný.')
            if not any(qualifications in s for s in config.qualifications):
                raise ValueError("Kvalifikaci '%s' nemá žádný lékař (zkontroluj řádky 'kvalifikace')." % qualifications)
            days = med_load_expr(tokens[2:-3], start, day_count, number, path_value)
            config.requirements.append({
                "smena": shift, "dny": days, "kvalifikace": qualifications,
                "minimum": minimum, "radek": number, "popis": text,
            })
            config.req_texts.append(text)
        elif key_value == "pravidlo":
            if len(tokens) < 2:
                raise ValueError('Pravidlo musí mít název (např. pravidlo max_denne 1).')
            subtype = med_strip(tokens[1])
            if subtype == "max_denne":
                if len(tokens) != 3:
                    raise ValueError('Pravidlo musí být: pravidlo max_denne N.')
                try:
                    maximum = int(tokens[2])
                except ValueError:
                    raise ValueError('Maximum služeb na den musí být celé číslo.')
                if maximum < 1:
                    raise ValueError('Maximum služeb na den musí být alespoň 1.')
                config.rules.append(Rule("max_denne", text, number, maximum=maximum))
            elif subtype == "po_noci_zadna_denni":
                if len(tokens) != 2:
                    raise ValueError("Pravidlo 'po_noci_zadna_denni' nemá žádný parametr.")
                config.rules.append(Rule("po_noci", text, number))
            elif subtype == "zakaz":
                if len(tokens) < 4:
                    raise ValueError('Pravidlo musí být: pravidlo zakaz Jmeno dny....')
                doctor = _doctor_index(config, tokens[2], number, text)
                days = med_load_expr(tokens[3:], start, day_count, number, path_value)
                config.rules.append(Rule("zakaz", text, number, doctor=doctor, days=days))
            elif subtype == "jen_smena":
                if len(tokens) != 4:
                    raise ValueError('Pravidlo musí být: pravidlo jen_smena Jmeno DENNI|NOCNI.')
                doctor = _doctor_index(config, tokens[2], number, text)
                shift = _shift_index(tokens[3], number, path_value)
                config.rules.append(Rule("jen_smena", text, number, doctor=doctor, shift=shift))
            elif subtype == "zakaz_smena":
                if len(tokens) < 5:
                    raise ValueError('Pravidlo musí být: pravidlo zakaz_smena Jmeno DENNI|NOCNI dny....')
                doctor = _doctor_index(config, tokens[2], number, text)
                shift = _shift_index(tokens[3], number, path_value)
                days = med_load_expr(tokens[4:], start, day_count, number, path_value)
                config.rules.append(Rule("zakaz_smena", text, number, doctor=doctor, shift=shift, days=days))
            elif subtype == "pocet":
                if len(tokens) != 7:
                    raise ValueError('Pravidlo musí být: pravidlo pocet Jmeno min|max N celkem|tyden vse|DENNI|NOCNI.')
                doctor = _doctor_index(config, tokens[2], number, text)
                kind = med_strip(tokens[3])
                if kind not in ("min", "max"):
                    raise ValueError("Druh počtu musí být 'min' nebo 'max'.")
                try:
                    count_number = int(tokens[4])
                except ValueError:
                    raise ValueError('Počet služeb musí být celé číslo.')
                if count_number < 0:
                    raise ValueError('Počet služeb nesmí být záporný.')
                area = med_strip(tokens[5])
                if area not in ("celkem", "tyden"):
                    raise ValueError("Oblast počtu musí být 'celkem' nebo 'tyden'.")
                type_text = med_strip(tokens[6])
                if type_text == "vse":
                    type_value = None
                elif type_text == "denni":
                    type_value = DAY
                elif type_text == "nocni":
                    type_value = NIGHT
                else:
                    raise ValueError("Typ služeb musí být 'vse', 'DENNI' nebo 'NOCNI'.")
                config.rules.append(Rule(
                    "pocet", text, number, doctor=doctor, kind=kind, number=count_number, area=area, type_value=type_value
                ))
            elif subtype == "serie":
                if len(tokens) != 5:
                    raise ValueError('Pravidlo musí být: pravidlo serie Jmeno max_dni|max_noci N.')
                doctor = _doctor_index(config, tokens[2], number, text)
                kind = med_strip(tokens[3])
                if kind not in ("max_dni", "max_noci"):
                    raise ValueError("Druh série musí být 'max_dni' nebo 'max_noci'.")
                try:
                    maximum = int(tokens[4])
                except ValueError:
                    raise ValueError('Maximum série musí být celé číslo.')
                if maximum < 0:
                    raise ValueError('Maximum série nesmí být záporné.')
                config.rules.append(Rule("serie", text, number, doctor=doctor, kind=kind, maximum=maximum))
            else:
                raise ValueError("Neznámé pravidlo '%s'." % tokens[1])
        elif key_value == "dvojice":
            if len(tokens) < 4:
                raise ValueError('Dvojice musí být: dvojice A B nesmi_spolu | dvojice A B spolu_jen dny....')
            doctor1 = _doctor_index(config, tokens[1], number, text)
            doctor2 = _doctor_index(config, tokens[2], number, text)
            if doctor1 == doctor2:
                raise ValueError('Dvojice musí být dva různí lékaři.')
            kind = med_strip(tokens[3])
            if kind == "nesmi_spolu":
                if len(tokens) != 4:
                    raise ValueError("Dvojice 'nesmi_spolu' nemá další parametry.")
                config.rules.append(Rule("nesmi_spolu", text, number, doctor1=doctor1, doctor2=doctor2))
            elif kind == "spolu_jen":
                if len(tokens) < 5:
                    raise ValueError("Dvojice 'spolu_jen' musí mít dny (např. spolu_jen vikend).")
                days = med_load_expr(tokens[4:], start, day_count, number, path_value)
                config.rules.append(Rule(
                    "spolu_jen", text, number, doctor1=doctor1, doctor2=doctor2, days=days
                ))
            else:
                raise ValueError("Druh dvojice musí být 'nesmi_spolu' nebo 'spolu_jen'.")
        elif key_value == "spolecnik":
            if len(tokens) < 3:
                raise ValueError('Společník musí být: spolecnik Jmeno Spolecnik1 [Spolecnik2 ...].')
            doctor = _doctor_index(config, tokens[1], number, text)
            companions = []
            for first_name in tokens[2:]:
                index = _doctor_index(config, first_name, number, text)
                if index == doctor:
                    raise ValueError("Lékař '%s' nemůže být společnikem sám sobě." % first_name)
                if index in companions:
                    raise ValueError("Společník '%s' je uveden vícekrát." % first_name)
                companions.append(index)
            config.rules.append(Rule(
                "spolecnik", text, number, doctor=doctor, companions=tuple(companions)
            ))
        elif key_value == "preference":
            if len(tokens) < 3:
                raise ValueError('Preference musí být: preference Jmeno DENNI|NOCNI [dny...].')
            doctor = _doctor_index(config, tokens[1], number, text)
            shift = _shift_index(tokens[2], number, path_value)
            if len(tokens) == 3:
                days = set(range(day_count))
            else:
                days = med_load_expr(tokens[3:], start, day_count, number, path_value)
            config.rules.append(Rule(
                "preference", text, number, doctor=doctor, shift=shift, days=days
            ))
        else:
            raise ValueError("Neznámý příkaz '%s'." % tokens[0])
    for day in range(day_count):
        date_value = start + timedelta(days=day)
        for shift in (DAY, NIGHT):
            findings = [
                p for p in config.coverage
                if p["smena"] == shift and day in p["dny"]
            ]
            day_description = "den %d (%s, %s)" % (day + 1, date_value.strftime("%d.%m.%Y"), DAY_NAMES[date_value.weekday()])
            if not findings:
                raise ValueError('Pro směnu %s není zadáno pokrytí pro %s.' % (SHIFTS[shift], day_description))
            if len(findings) > 1:
                lines = ", ".join(str(p["radek"]) for p in findings)
                raise ValueError('Pokrytí směny %s se pro %s překrývá (řádky %s).' % (SHIFTS[shift], day_description, lines))
            config.shift_counts[day][shift] = findings[0]["pocet"]
    return config
