"""Detailní kontrola rozpisu a diagnostika chybějících směn.

Modul doplňuje hledač o dvě věci pro interaktivní aplikaci:
1. validate_teams() – u ručně upraveného (i neúplného) rozpisu vypíše
   konkrétní porušená pravidla a chybějící lékaře na směnách,
2. diagnostika_pokryti() – když neexistuje úplný rozpis, najde dny a směny,
   na kterých lékař chybí, a srozumitelně to vysvětlí.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

from datetime import timedelta

from .configuration import DAY, NIGHT, DAY_NAMES, med_doctors_text
from .solver import med_doctor_can_work_shift, med_prepare_candidates


def med_shift_text(configuration, index):
    """Vrátí lidsky čitelný popis směny (den, datum, den v týdnu, typ)."""
    day = index // 2
    shift = index % 2
    date_value = configuration.start + timedelta(days=day)
    type_value = "denní" if shift == DAY else "noční"
    return "Den %d (%s, %s) – %s" % (
        day + 1, date_value.strftime("%d.%m.%Y"), DAY_NAMES[date_value.weekday()], type_value
    )


def _groups(configuration):
    groups = {}
    for rule in configuration.rules:
        groups.setdefault(rule.type_value, []).append(rule)
    return groups


def _names(configuration, indexes):
    name_list = [configuration.doctor_list[i] for i in sorted(set(indexes)) if 0 <= i < len(configuration.doctor_list)]
    return ", ".join(name_list) if name_list else "nikdo"


def _type_description(type_value):
    if type_value is None:
        return "všech služeb"
    return "denních služeb" if type_value == DAY else "nočních služeb"


def _services_text(count):
    """Správný český tvar: 1 službu, 2 služby, 5 služeb (4. pád)."""
    if count == 1:
        return "1 službu"
    if 2 <= count <= 4:
        return "%d služby" % count
    return "%d služeb" % count


def med_validate_teams(configuration, teams):
    """Vrátí seznam chyb a upozornění pro (i neúplný) rozpis.

    tymy je seznam 2*D sestav; každá sestava je posloupnost indexů lékařů
    v konfiguraci. Prázdný seznam znamená, že na směně nikdo není.
    Prázdný návratový seznam znamená, že rozpis splňuje všechna pravidla.
    """
    errors = []
    number_of_days = configuration.number_of_days
    number_of_shifts = 2 * number_of_days
    number_of_doctors = len(configuration.doctor_list)
    if len(teams) != number_of_shifts:
        return ["Rozpis nemá správný počet směn (očekáváno %d, zadáno %d)." % (number_of_shifts, len(teams))]

    groups = _groups(configuration)
    clean_teams = []
    for index, team in enumerate(teams):
        team = tuple(team)
        clean_teams.append(team)
        day = index // 2
        shift = index % 2
        description = med_shift_text(configuration, index)
        required = configuration.shift_counts[day][shift]
        valid_items = [i for i in team if 0 <= i < number_of_doctors]
        for i in team:
            if i < 0 or i >= number_of_doctors:
                errors.append("%s: neplatný lékař (index %s)." % (description, i))
        if len(team) < required:
            errors.append("%s: chybí %s (požadováno %d, přiřazeno %d)." % (
                description, med_doctors_text(required - len(team)), required, len(team)))
        elif len(team) > required:
            errors.append("%s: příliš mnoho lékařů (požadováno %d, přiřazeno %d)." % (
                description, required, len(team)))
        if len(set(team)) != len(team):
            errors.append("%s: stejný lékař je na směně uveden vícekrát." % description)

        for i in valid_items:
            if not med_doctor_can_work_shift(configuration, i, day, shift):
                errors.append("%s: %s na tuto směnu nemůže (nedostupnost nebo zákaz)." % (
                    description, configuration.doctor_list[i]))

        for requirement in configuration.requirements:
            if requirement["smena"] == shift and day in requirement["dny"]:
                count = sum(
                    1 for i in set(valid_items)
                    if requirement["kvalifikace"] in configuration.qualifications[i]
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
                    description, configuration.doctor_list[a], configuration.doctor_list[b]))
        for rule in groups.get("spolu_jen", []):
            a = rule.data_values["doctor1"]
            b = rule.data_values["doctor2"]
            if a in team_set and b in team_set and day not in rule.data_values["days"]:
                errors.append("%s: %s a %s mohou být spolu jen v povolené dny." % (
                    description, configuration.doctor_list[a], configuration.doctor_list[b]))
        for rule in groups.get("spolecnik", []):
            doctor = rule.data_values["doctor"]
            if doctor in team_set:
                companions = rule.data_values["companions"]
                if not any(s in team_set for s in companions):
                    entries = ", ".join(configuration.doctor_list[s] for s in companions) or "nikdo"
                    errors.append("%s: %s smí být na směně jen s někým z: %s." % (
                        description, configuration.doctor_list[doctor], entries))

    # Souhrnné počítadla za celý rozpis (i neúplný).
    number_of_weeks = (number_of_days + 6) // 7
    number_of_days_value = [[0] * number_of_days for _ in range(number_of_doctors)]
    works = [[[False, False] for _ in range(number_of_days)] for _ in range(number_of_doctors)]
    total = [[0, 0] for _ in range(number_of_doctors)]
    week = [[[0, 0] for _ in range(number_of_weeks)] for _ in range(number_of_doctors)]
    for index, team in enumerate(clean_teams):
        day = index // 2
        shift = index % 2
        w = day // 7
        for i in set(team):
            if 0 <= i < number_of_doctors:
                number_of_days_value[i][day] += 1
                works[i][day][shift] = True
                total[i][shift] += 1
                week[i][w][shift] += 1

    max_per_day_value = configuration._max_per_day_value
    if max_per_day_value is None:
        maxima_values = [p.data_values["maximum"] for p in groups.get("max_denne", [])]
        max_per_day_value = min(maxima_values) if maxima_values else None
    if max_per_day_value is not None:
        for doctor in range(number_of_doctors):
            for day in range(number_of_days):
                if number_of_days_value[doctor][day] > max_per_day_value:
                    date_value = configuration.start + timedelta(days=day)
                    errors.append(
                        "Den %d (%s): %s má %s (maximum na den je %d)." % (
                            day + 1, date_value.strftime("%d.%m.%Y"), configuration.doctor_list[doctor],
                            _services_text(number_of_days_value[doctor][day]), max_per_day_value))

    if groups.get("po_noci"):
        for doctor in range(number_of_doctors):
            for day in range(1, number_of_days):
                if works[doctor][day - 1][NIGHT] and works[doctor][day][DAY]:
                    date1 = configuration.start + timedelta(days=day - 1)
                    date2 = configuration.start + timedelta(days=day)
                    errors.append(
                        "Po noční službě %s (den %d, %s) nemůže %s nastoupit na denní službu "
                        "den %d (%s)." % (
                            configuration.doctor_list[doctor], day, date1.strftime("%d.%m.%Y"),
                            configuration.doctor_list[doctor], day + 1, date2.strftime("%d.%m.%Y")))

    for rule in groups.get("pocet", []):
        data_values = rule.data_values
        doctor = data_values["doctor"]
        type_value = data_values["type_value"]
        boundary = data_values["number"]
        if data_values["area"] == "celkem":
            value = total[doctor][0] + total[doctor][1] if type_value is None else total[doctor][type_value]
            if data_values["kind"] == "min" and value < boundary:
                errors.append("Lékař %s má za celé období %d %s, ale musí mít alespoň %d." % (
                    configuration.doctor_list[doctor], value, _type_description(type_value), boundary))
            elif data_values["kind"] == "max" and value > boundary:
                errors.append("Lékař %s má za celé období %d %s, maximum je %d." % (
                    configuration.doctor_list[doctor], value, _type_description(type_value), boundary))
        else:
            for w in range(number_of_weeks):
                value = week[doctor][w][0] + week[doctor][w][1] if type_value is None else week[doctor][w][type_value]
                if data_values["kind"] == "min" and value < boundary:
                    errors.append("Lékař %s má v týdnu %d jen %d %s, ale musí mít alespoň %d." % (
                        configuration.doctor_list[doctor], w + 1, value, _type_description(type_value), boundary))
                elif data_values["kind"] == "max" and value > boundary:
                    errors.append("Lékař %s má v týdnu %d %d %s, maximum je %d." % (
                        configuration.doctor_list[doctor], w + 1, value, _type_description(type_value), boundary))

    for rule in groups.get("serie", []):
        data_values = rule.data_values
        doctor = data_values["doctor"]
        maximum = data_values["maximum"]
        series = 0
        for day in range(number_of_days):
            if data_values["kind"] == "max_dni":
                working = number_of_days_value[doctor][day] > 0
            else:
                working = works[doctor][day][NIGHT]
            if working:
                series += 1
                if series > maximum:
                    co = "dní po sobě" if data_values["kind"] == "max_dni" else "nocí po sobě"
                    errors.append("Lékař %s má %d %s (maximum je %d), končí dnem %d (%s)." % (
                        configuration.doctor_list[doctor], series, co, maximum, day + 1,
                        (configuration.start + timedelta(days=day)).strftime("%d.%m.%Y")))
                    break
            else:
                series = 0

    return errors


def _day_compatible(configuration, day):
    """Zda existuje alespoň jedna dvojice denní+noční sestavy splňující max_denne."""
    per_day = configuration.candidates[2 * day]
    night_shift = configuration.candidates[2 * day + 1]
    if not per_day or not night_shift:
        return False
    maximum = configuration._max_per_day_value
    if maximum is None or maximum >= 2:
        return True
    for day_team in per_day:
        for night_team in night_shift:
            if set(day_team).isdisjoint(night_team):
                return True
    return False


def med_diagnose_coverage(configuration):
    """Najde a vysvětlí chybějící lékaře na směnách, pokud neexistuje řešení.

    Vrací seznam textových zpráv; prázdný seznam nenastane (když nejsou
    zjevné problémy, vrátí obecné vysvětlení).
    """
    if configuration.candidates is None:
        med_prepare_candidates(configuration)
    maximum = configuration._max_per_day_value
    number_of_days = configuration.number_of_days
    number_of_doctors = len(configuration.doctor_list)
    problems = []

    for day in range(number_of_days):
        date_value = configuration.start + timedelta(days=day)
        day_description = "Den %d (%s, %s)" % (day + 1, date_value.strftime("%d.%m.%Y"), DAY_NAMES[date_value.weekday()])
        for shift in (DAY, NIGHT):
            index = 2 * day + shift
            required = configuration.shift_counts[day][shift]
            if required == 0:
                continue
            if not configuration.candidates[index]:
                suitable = [
                    i for i in range(number_of_doctors)
                    if med_doctor_can_work_shift(configuration, i, day, shift)
                ]
                description = med_shift_text(configuration, index)
                if len(suitable) < required:
                    missing = required - len(suitable)
                    problems.append(
                        "%s: chybí %s (požadováno %d, dostupných %d: %s)." % (
                            description, med_doctors_text(missing), required, len(suitable), _names(configuration, suitable)))
                else:
                    reasons = []
                    for requirement in configuration.requirements:
                        if requirement["smena"] == shift and day in requirement["dny"]:
                            count = sum(
                                1 for i in suitable
                                if requirement["kvalifikace"] in configuration.qualifications[i]
                            )
                            if count < requirement["minimum"]:
                                reasons.append("chybí kvalifikace '%s' (min. %d, mezi dostupnými %d)" % (
                                    requirement["kvalifikace"], requirement["minimum"], count))
                    if not reasons:
                        reasons.append("brání pravidla vztahů nebo společníků")
                    problems.append("%s: z dostupných lékařů (%s) nelze sestavit tým – %s." % (
                        description, _names(configuration, suitable), "; ".join(reasons)))

        # Pokud jsou obě směny v tento den samostatně možné, ale nejdou sladit dohromady.
        if (configuration.candidates[2 * day] and configuration.candidates[2 * day + 1]
                and not _day_compatible(configuration, day)):
            required_total = configuration.shift_counts[day][DAY] + configuration.shift_counts[day][NIGHT]
            suitable_day = {
                i for i in range(number_of_doctors)
                if med_doctor_can_work_shift(configuration, i, day, DAY)
            }
            suitable_night = {
                i for i in range(number_of_doctors)
                if med_doctor_can_work_shift(configuration, i, day, NIGHT)
            }
            everyone = suitable_day | suitable_night
            if maximum == 1:
                missing = max(0, required_total - len(everyone))
                if missing > 0:
                    problems.append(
                        "%s: na obě směny chybí %s (potřeba %d, k dispozici %d: %s; "
                        "max. 1 služba na den)." % (
                            day_description, med_doctors_text(missing), required_total, len(everyone),
                            _names(configuration, everyone)))
                else:
                    problems.append(
                        "%s: denní a noční směnu nejde sladit dohromady (pravidla vztahů, "
                        "společníků nebo max. služeb na den)." % day_description)
            else:
                problems.append(
                    "%s: denní a noční směnu nejde sladit dohromady podle pravidel." % day_description)

    # Odstranění případných duplicit při zachování pořadí.
    result_value = []
    for message in problems:
        if message not in result_value:
            result_value.append(message)
    if not result_value:
        result_value.append(
            "Každá směna i den zvlášť vypadají pokrytelně, ale úplný rozpis nejde sestavit "
            "kvůli kombinaci pravidel (např. počty služeb, návaznosti nebo kvalifikace). "
            "Zkus uvolnit nějaké pravidlo v menu P nebo dostupnost v menu D."
        )
    return result_value
