# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
from datetime import timedelta
from .configuration import DAY, NIGHT, DAY_NAMES, SHIFT_HOURS, doctors_text
from .solver import can_work, prepare_candidates, day_possible
def shift_text(config, index):
    day = index // 2
    shift = index % 2
    date_value = config.start + timedelta(days=day)
    type_value = "denní" if shift == DAY else "noční"
    return "Den %d (%s, %s) – %s" % (
        day + 1, date_value.strftime("%d.%m.%Y"), DAY_NAMES[date_value.weekday()], type_value
    )
def _groups(config):
    groups = {}
    for rule in config.rules:
        groups.setdefault(rule.type_value, []).append(rule)
    return groups
def _names(config, indexes):
    name_list = [config.doctor_list[i] for i in sorted(set(indexes)) if 0 <= i < len(config.doctor_list)]
    return ", ".join(name_list) if name_list else "nikdo"
def _type_description(type_value):
    if type_value is None:
        return "všech služeb"
    return "denních služeb" if type_value == DAY else "nočních služeb"
def _services_text(count):
    if count == 1:
        return "1 službu"
    if 2 <= count <= 4:
        return "%d služby" % count
    return "%d služeb" % count
def check_teams(config, teams):
    errors = []
    day_count = config.day_count
    number_of_shifts = 2 * day_count
    doctor_count = len(config.doctor_list)
    if len(teams) != number_of_shifts:
        return ["Rozpis nemá správný počet směn (očekáváno %d, zadáno %d)." % (number_of_shifts, len(teams))]
    groups = _groups(config)
    clean_teams = []
    for index, team in enumerate(teams):
        team = tuple(team)
        clean_teams.append(team)
        day = index // 2
        shift = index % 2
        description = shift_text(config, index)
        required = config.shift_counts[day][shift]
        valid_items = [i for i in team if 0 <= i < doctor_count]
        for i in team:
            if i < 0 or i >= doctor_count:
                errors.append("%s: neplatný lékař (index %s)." % (description, i))
        if len(team) < required:
            errors.append("%s: chybí %s (požadováno %d, přiřazeno %d)." % (
                description, doctors_text(required - len(team)), required, len(team)))
        elif len(team) > required:
            errors.append("%s: příliš mnoho lékařů (požadováno %d, přiřazeno %d)." % (
                description, required, len(team)))
        if len(set(team)) != len(team):
            errors.append("%s: stejný lékař je na směně uveden vícekrát." % description)
        for i in valid_items:
            if not can_work(config, i, day, shift):
                errors.append("%s: %s na tuto směnu nemůže (nedostupnost nebo zákaz)." % (
                    description, config.doctor_list[i]))
        for requirement in config.requirements:
            if requirement["smena"] == shift and day in requirement["dny"]:
                count = sum(
                    1 for i in set(valid_items)
                    if requirement["kvalifikace"] in config.qualifications[i]
                )
                if count < requirement["minimum"]:
                    errors.append("%s: chybí lékař s kvalifikací '%s' (min. %d, přítomno %d)." % (
                        description, requirement["kvalifikace"], requirement["minimum"], count))
        team_set = set(valid_items)
        for rule in groups.get("nesmi_spolu", []):
            a = rule.data_values["doctor1"]
            b = rule.data_values["doctor2"]
            if a in team_set and b in team_set:
                errors.append("%s: %s a %s nesmějí být na stejné směně." % (
                    description, config.doctor_list[a], config.doctor_list[b]))
        for rule in groups.get("spolu_jen", []):
            a = rule.data_values["doctor1"]
            b = rule.data_values["doctor2"]
            if a in team_set and b in team_set and day not in rule.data_values["days"]:
                errors.append("%s: %s a %s mohou být spolu jen v povolené dny." % (
                    description, config.doctor_list[a], config.doctor_list[b]))
        for rule in groups.get("spolecnik", []):
            doctor = rule.data_values["doctor"]
            if doctor in team_set:
                companions = rule.data_values["companions"]
                if not any(s in team_set for s in companions):
                    entries = ", ".join(config.doctor_list[s] for s in companions) or "nikdo"
                    errors.append("%s: %s smí být na směně jen s někým z: %s." % (
                        description, config.doctor_list[doctor], entries))
    number_of_weeks = (day_count + 6) // 7
    days_value = [[0] * day_count for _ in range(doctor_count)]
    works = [[[False, False] for _ in range(day_count)] for _ in range(doctor_count)]
    total = [[0, 0] for _ in range(doctor_count)]
    week = [[[0, 0] for _ in range(number_of_weeks)] for _ in range(doctor_count)]
    for index, team in enumerate(clean_teams):
        day = index // 2
        shift = index % 2
        w = day // 7
        for i in set(team):
            if 0 <= i < doctor_count:
                days_value[i][day] += 1
                works[i][day][shift] = True
                total[i][shift] += 1
                week[i][w][shift] += 1
    max_per_day_value = config._max_day
    if max_per_day_value is None:
        maxima_values = [p.data_values["maximum"] for p in groups.get("max_denne", [])]
        max_per_day_value = min(maxima_values) if maxima_values else None
    if max_per_day_value is not None:
        for doctor in range(doctor_count):
            for day in range(day_count):
                if days_value[doctor][day] > max_per_day_value:
                    date_value = config.start + timedelta(days=day)
                    errors.append(
                        "Den %d (%s): %s má %s (maximum na den je %d)." % (
                            day + 1, date_value.strftime("%d.%m.%Y"), config.doctor_list[doctor],
                            _services_text(days_value[doctor][day]), max_per_day_value))
    if groups.get("po_noci"):
        for doctor in range(doctor_count):
            for day in range(1, day_count):
                if works[doctor][day - 1][NIGHT] and works[doctor][day][DAY]:
                    date1 = config.start + timedelta(days=day - 1)
                    date2 = config.start + timedelta(days=day)
                    errors.append(
                        "Po noční službě %s (den %d, %s) nemůže %s nastoupit na denní službu "
                        "den %d (%s)." % (
                            config.doctor_list[doctor], day, date1.strftime("%d.%m.%Y"),
                            config.doctor_list[doctor], day + 1, date2.strftime("%d.%m.%Y")))
    for rule in groups.get("pocet", []):
        data_values = rule.data_values
        doctor = data_values["doctor"]
        type_value = data_values["type_value"]
        boundary = data_values["number"]
        if data_values["area"] == "celkem":
            value = total[doctor][0] + total[doctor][1] if type_value is None else total[doctor][type_value]
            if data_values["kind"] == "min" and value < boundary:
                errors.append("Lékař %s má za celé období %d %s, ale musí mít alespoň %d." % (
                    config.doctor_list[doctor], value, _type_description(type_value), boundary))
            elif data_values["kind"] == "max" and value > boundary:
                errors.append("Lékař %s má za celé období %d %s, maximum je %d." % (
                    config.doctor_list[doctor], value, _type_description(type_value), boundary))
        else:
            for w in range(number_of_weeks):
                if data_values.get("full_weeks") and w >= day_count // 7:
                    continue
                value = week[doctor][w][0] + week[doctor][w][1] if type_value is None else week[doctor][w][type_value]
                hours_rule = data_values.get("full_weeks") and type_value is None
                if data_values["kind"] == "min" and value < boundary:
                    if hours_rule:
                        errors.append("Lékař %s má v %d. týdnu %d h, ale minimum je %d h/týden." % (
                            config.doctor_list[doctor], w + 1, value * SHIFT_HOURS, boundary * SHIFT_HOURS))
                    else:
                        errors.append("Lékař %s má v týdnu %d jen %d %s, ale musí mít alespoň %d." % (
                            config.doctor_list[doctor], w + 1, value, _type_description(type_value), boundary))
                elif data_values["kind"] == "max" and value > boundary:
                    if hours_rule:
                        errors.append("Lékař %s má v %d. týdnu %d h, maximum je %d h/týden." % (
                            config.doctor_list[doctor], w + 1, value * SHIFT_HOURS, boundary * SHIFT_HOURS))
                    else:
                        errors.append("Lékař %s má v týdnu %d %d %s, maximum je %d." % (
                            config.doctor_list[doctor], w + 1, value, _type_description(type_value), boundary))
    for rule in groups.get("serie", []):
        data_values = rule.data_values
        doctor = data_values["doctor"]
        maximum = data_values["maximum"]
        series = 0
        for day in range(day_count):
            if data_values["kind"] == "max_dni":
                working = days_value[doctor][day] > 0
            else:
                working = works[doctor][day][NIGHT]
            if working:
                series += 1
                if series > maximum:
                    co = "dní po sobě" if data_values["kind"] == "max_dni" else "nocí po sobě"
                    errors.append("Lékař %s má %d %s (maximum je %d), končí dnem %d (%s)." % (
                        config.doctor_list[doctor], series, co, maximum, day + 1,
                        (config.start + timedelta(days=day)).strftime("%d.%m.%Y")))
                    break
            else:
                series = 0
    return errors
def diagnose(config):
    if config.candidates is None:
        prepare_candidates(config)
    maximum = config._max_day
    day_count = config.day_count
    doctor_count = len(config.doctor_list)
    problems = []
    for day in range(day_count):
        date_value = config.start + timedelta(days=day)
        day_description = "Den %d (%s, %s)" % (day + 1, date_value.strftime("%d.%m.%Y"), DAY_NAMES[date_value.weekday()])
        for shift in (DAY, NIGHT):
            index = 2 * day + shift
            required = config.shift_counts[day][shift]
            if required == 0:
                continue
            if not config.candidates[index]:
                suitable = [
                    i for i in range(doctor_count)
                    if can_work(config, i, day, shift)
                ]
                description = shift_text(config, index)
                if len(suitable) < required:
                    missing = required - len(suitable)
                    problems.append(
                        "%s: chybí %s (požadováno %d, dostupných %d: %s)." % (
                            description, doctors_text(missing), required, len(suitable), _names(config, suitable)))
                else:
                    reasons = []
                    for requirement in config.requirements:
                        if requirement["smena"] == shift and day in requirement["dny"]:
                            count = sum(
                                1 for i in suitable
                                if requirement["kvalifikace"] in config.qualifications[i]
                            )
                            if count < requirement["minimum"]:
                                reasons.append("chybí kvalifikace '%s' (min. %d, mezi dostupnými %d)" % (
                                    requirement["kvalifikace"], requirement["minimum"], count))
                    if not reasons:
                        reasons.append("brání pravidla vztahů nebo společníků")
                    problems.append("%s: z dostupných lékařů (%s) nelze sestavit tým – %s." % (
                        description, _names(config, suitable), "; ".join(reasons)))
        if (config.candidates[2 * day] and config.candidates[2 * day + 1]
                and not day_possible(config, day)):
            required_total = config.shift_counts[day][DAY] + config.shift_counts[day][NIGHT]
            suitable_day = {
                i for i in range(doctor_count)
                if can_work(config, i, day, DAY)
            }
            suitable_night = {
                i for i in range(doctor_count)
                if can_work(config, i, day, NIGHT)
            }
            everyone = suitable_day | suitable_night
            if maximum == 1:
                missing = max(0, required_total - len(everyone))
                if missing > 0:
                    problems.append(
                        "%s: na obě směny chybí %s (potřeba %d, k dispozici %d: %s; "
                        "max. 1 služba na den)." % (
                            day_description, doctors_text(missing), required_total, len(everyone),
                            _names(config, everyone)))
                else:
                    problems.append(
                        "%s: denní a noční směnu nejde sladit dohromady (pravidla vztahů, "
                        "společníků nebo max. služeb na den)." % day_description)
            else:
                problems.append(
                    "%s: denní a noční směnu nejde sladit dohromady podle pravidel." % day_description)
    result_value = []
    for message in problems:
        if message not in result_value:
            result_value.append(message)
    if not result_value:
        result_value.append(
            "Každá směna i den zvlášť vypadají pokrytelně, ale úplný rozpis nejde sestavit "
            "kvůli kombinaci pravidel (např. počty služeb, návaznosti nebo kvalifikace). "
            "Zkus uvolnit nějaké pravidlo nebo dostupnost v JSONu."
        )
    return result_value
