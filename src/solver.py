"""Hledání přípustných rozpisů služeb (backtracking).

Modul obsahuje:
- kontrolu jedné sestavy lékaři na směně (kandidáti),
- přírůstkové přidávání/odebírání směny během backtrackingu,
- úplnou kontrolu hotového rozpisu,
- rozdělení hledacího stromu na nezávislé úkoly pro pracovní procesy.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import time
from datetime import timedelta

from .configuration import DAY, NIGHT, SHIFTS, DAY_NAMES


def med_make_combinations(items, size):
    """Vlastní generátor kombinací (bez hotové knihovny)."""
    if size == 0:
        yield ()
        return
    for index in range(len(items) - size + 1):
        for rest in med_make_combinations(items[index + 1:], size - 1):
            yield (items[index],) + rest


class SearchState:
    """Rozpracovaný rozpis a pomocné počítadla pro rychlé kontroly."""

    def __init__(self, configuration):
        number_of_days = configuration.number_of_days
        number_of_doctors = len(configuration.doctor_list)
        self.number_of_shifts = 2 * number_of_days
        self.number_of_weeks = (number_of_days + 6) // 7
        self.schedule = [None] * self.number_of_shifts
        # pocet_den[doktor][den] = kolik má lékař služeb v daný den
        self.number_of_days_value = [[0] * number_of_days for _ in range(number_of_doctors)]
        # pracuje[doktor][den][smena] = zda lékař pracuje na dané směně
        self.works = [[[False, False] for _ in range(number_of_days)] for _ in range(number_of_doctors)]
        # celkem[doktor][smena] = počet služeb daného typu za celé období
        self.total = [[0, 0] for _ in range(number_of_doctors)]
        # tyden[doktor][tyden][smena] = počet služeb daného typu v týdnu
        self.week = [[[0, 0] for _ in range(self.number_of_weeks)] for _ in range(number_of_doctors)]


def _rule_groups(configuration):
    """Vrátí slovníček pravidel podle typu (vytvoří ho jen jednou)."""
    groups = configuration._rule_groups
    if groups is None:
        groups = {}
        for rule in configuration.rules:
            groups.setdefault(rule.type_value, []).append(rule)
        configuration._rule_groups = groups
        maxima_values = [p.data_values["maximum"] for p in groups.get("max_denne", [])]
        configuration._max_per_day_value = min(maxima_values) if maxima_values else None
    return groups


def _type_code(type_value):
    """Převede typ směny na index pro tabulku zbyvajicich slotu (0=vse, 1=DENNI, 2=NOCNI)."""
    if type_value is None:
        return 0
    if type_value == DAY:
        return 1
    return 2


def _prepare_remaining(configuration):
    """Předpočítá, kolik směn ještě zbývá po každé pozici (pro minimum počtů)."""
    if configuration._remaining_total is not None:
        return
    number_of_days = configuration.number_of_days
    number_of_shifts = 2 * number_of_days
    remaining_total = []
    remaining_week = []
    for index in range(number_of_shifts):
        total = [0, 0, 0]
        week = [0, 0, 0]
        day = index // 2
        week_end = 2 * min(number_of_days, (day // 7 + 1) * 7) - 1
        for j in range(index + 1, number_of_shifts):
            type_value = j % 2
            total[0] += 1
            total[1 + type_value] += 1
            if j <= week_end:
                week[0] += 1
                week[1 + type_value] += 1
        remaining_total.append(total)
        remaining_week.append(week)
    configuration._remaining_total = remaining_total
    configuration._remaining_week = remaining_week


def med_doctor_can_work_shift(configuration, doctor, day, shift):
    """Zkontroluje statické pravidla dostupnosti lékaře na daný den a směnu."""
    groups = _rule_groups(configuration)
    for rule in groups.get("zakaz", []):
        if rule.data_values["doctor"] == doctor and day in rule.data_values["days"]:
            return False
    for rule in groups.get("jen_smena", []):
        if rule.data_values["doctor"] == doctor and shift != rule.data_values["shift"]:
            return False
    for rule in groups.get("zakaz_smena", []):
        if (rule.data_values["doctor"] == doctor
                and shift == rule.data_values["shift"]
                and day in rule.data_values["days"]):
            return False
    return True


def med_team_is_valid(configuration, index, team):
    """Zkontroluje, zda sestava lékařů vyhovuje pravidlům pro jednu směnu.

    Kontrolují se jen pravidla, která se dají rozhodnout z jedné směny:
    dostupnost, kvalifikace, dvojice a společníci. Počty a návaznosti
    mezi dny se kontrolují až při sestavování celého rozpisu.
    """
    if len(set(team)) != len(team):
        return False
    day = index // 2
    shift = index % 2
    for doctor in team:
        if not med_doctor_can_work_shift(configuration, doctor, day, shift):
            return False

    for requirement in configuration.requirements:
        if requirement["smena"] == shift and day in requirement["dny"]:
            count = 0
            for doctor in team:
                if requirement["kvalifikace"] in configuration.qualifications[doctor]:
                    count += 1
            if count < requirement["minimum"]:
                return False

    groups = _rule_groups(configuration)
    team_set = set(team)
    for rule in groups.get("nesmi_spolu", []):
        if rule.data_values["doctor1"] in team_set and rule.data_values["doctor2"] in team_set:
            return False
    for rule in groups.get("spolu_jen", []):
        if (rule.data_values["doctor1"] in team_set
                and rule.data_values["doctor2"] in team_set
                and day not in rule.data_values["days"]):
            return False
    for rule in groups.get("spolecnik", []):
        if rule.data_values["doctor"] in team_set:
            found = False
            for companion in rule.data_values["companions"]:
                if companion in team_set:
                    found = True
                    break
            if not found:
                return False
    return True


def med_prepare_candidates(configuration):
    """Pro každou směnu připraví všechny povolené sestavy lékařů (kombinace).

    Kombinace jsou setříděné podle indexů lékařů, takže stejná skupina
    lékařů nevznikne v různém pořadí vícekrát.
    """
    _rule_groups(configuration)
    _prepare_remaining(configuration)
    number_of_days = configuration.number_of_days
    number_of_doctors = len(configuration.doctor_list)
    candidates = []
    for index in range(2 * number_of_days):
        day = index // 2
        shift = index % 2
        required = configuration.shift_counts[day][shift]
        if required == 0:
            candidates.append([()])
            continue
        suitable = [
            doctor for doctor in range(number_of_doctors)
            if med_doctor_can_work_shift(configuration, doctor, day, shift)
        ]
        teams = []
        if len(suitable) >= required:
            for team in med_make_combinations(suitable, required):
                if med_team_is_valid(configuration, index, team):
                    teams.append(team)
        candidates.append(teams)
    configuration.candidates = candidates
    return candidates


def _remove_changes(configuration, state, index, team):
    """Vrátí změny provedené funkcí pridat_tym zpět."""
    day = index // 2
    shift = index % 2
    week = day // 7
    for doctor in team:
        state.number_of_days_value[doctor][day] -= 1
        state.works[doctor][day][shift] = False
        state.total[doctor][shift] -= 1
        state.week[doctor][week][shift] -= 1
    state.schedule[index] = None


def _violates_after_add(configuration, state, index, team, week):
    """Zkontroluje pravidla, která mohou selhat po přidání sestavy na směnu."""
    groups = _rule_groups(configuration)
    # Počty služeb: maximum hned, u minima ověříme, kolik ještě může lékař stihnout.
    for rule in groups.get("pocet", []):
        data_values = rule.data_values
        doctor = data_values["doctor"]
        type_value = data_values["type_value"]
        if data_values["area"] == "celkem":
            if type_value is None:
                value = state.total[doctor][0] + state.total[doctor][1]
            else:
                value = state.total[doctor][type_value]
            remaining = configuration._remaining_total[index][_type_code(type_value)]
        else:
            if type_value is None:
                value = state.week[doctor][week][0] + state.week[doctor][week][1]
            else:
                value = state.week[doctor][week][type_value]
            remaining = configuration._remaining_week[index][_type_code(type_value)]
        if data_values["kind"] == "max":
            if value > data_values["number"]:
                return True
        else:
            if value + remaining < data_values["number"]:
                return True

    # Série dnů nebo nocí po sobě: kontrolujeme jen lékaře z právě přidané sestavy.
    for rule in groups.get("serie", []):
        data_values = rule.data_values
        doctor = data_values["doctor"]
        if doctor not in team:
            continue
        day = index // 2
        series = 0
        if data_values["kind"] == "max_dni":
            x = day
            while x >= 0 and state.number_of_days_value[doctor][x] > 0:
                series += 1
                x -= 1
        else:
            x = day
            while x >= 0 and state.works[doctor][x][NIGHT]:
                series += 1
                x -= 1
        if series > data_values["maximum"]:
            return True
    return False


def med_add_team(configuration, state, index, team):
    """Zkusí přidat sestavu na směnu index. Při poruše vrátí False beze změny."""
    day = index // 2
    shift = index % 2
    week = day // 7
    groups = _rule_groups(configuration)

    max_per_day_value = configuration._max_per_day_value
    if max_per_day_value is not None:
        for doctor in team:
            if state.number_of_days_value[doctor][day] + 1 > max_per_day_value:
                return False

    if groups.get("po_noci") and shift == DAY and day > 0:
        for doctor in team:
            if state.works[doctor][day - 1][NIGHT]:
                return False

    state.schedule[index] = team
    for doctor in team:
        state.number_of_days_value[doctor][day] += 1
        state.works[doctor][day][shift] = True
        state.total[doctor][shift] += 1
        state.week[doctor][week][shift] += 1

    if _violates_after_add(configuration, state, index, team, week):
        _remove_changes(configuration, state, index, team)
        return False
    return True


def med_remove_team(configuration, state, index, team):
    """Odebere dříve přidanou sestavu (krok zpět při backtrackingu)."""
    _remove_changes(configuration, state, index, team)


def med_validate_schedule(configuration, schedule):
    """Úplná nezávislá kontrola hotového rozpisu proti všem pravidlům."""
    number_of_days = configuration.number_of_days
    number_of_shifts = 2 * number_of_days
    number_of_doctors = len(configuration.doctor_list)
    if len(schedule) != number_of_shifts:
        return False

    for index, team in enumerate(schedule):
        if team is None:
            return False
        day = index // 2
        shift = index % 2
        if len(team) != configuration.shift_counts[day][shift]:
            return False
        if not med_team_is_valid(configuration, index, team):
            return False

    number_of_weeks = (number_of_days + 6) // 7
    number_of_days_value = [[0] * number_of_days for _ in range(number_of_doctors)]
    works = [[[False, False] for _ in range(number_of_days)] for _ in range(number_of_doctors)]
    total = [[0, 0] for _ in range(number_of_doctors)]
    week = [[[0, 0] for _ in range(number_of_weeks)] for _ in range(number_of_doctors)]
    for index, team in enumerate(schedule):
        day = index // 2
        shift = index % 2
        w = day // 7
        for doctor in team:
            number_of_days_value[doctor][day] += 1
            works[doctor][day][shift] = True
            total[doctor][shift] += 1
            week[doctor][w][shift] += 1

    groups = _rule_groups(configuration)
    max_per_day_value = configuration._max_per_day_value
    if max_per_day_value is not None:
        for doctor in range(number_of_doctors):
            for day in range(number_of_days):
                if number_of_days_value[doctor][day] > max_per_day_value:
                    return False

    if groups.get("po_noci"):
        for doctor in range(number_of_doctors):
            for day in range(1, number_of_days):
                if works[doctor][day - 1][NIGHT] and works[doctor][day][DAY]:
                    return False

    for rule in groups.get("pocet", []):
        data_values = rule.data_values
        doctor = data_values["doctor"]
        type_value = data_values["type_value"]
        boundary = data_values["number"]
        if data_values["area"] == "celkem":
            if type_value is None:
                value = total[doctor][0] + total[doctor][1]
            else:
                value = total[doctor][type_value]
            if data_values["kind"] == "min" and value < boundary:
                return False
            if data_values["kind"] == "max" and value > boundary:
                return False
        else:
            for w in range(number_of_weeks):
                if type_value is None:
                    value = week[doctor][w][0] + week[doctor][w][1]
                else:
                    value = week[doctor][w][type_value]
                if data_values["kind"] == "min" and value < boundary:
                    return False
                if data_values["kind"] == "max" and value > boundary:
                    return False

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
                    return False
            else:
                series = 0

    return True


def med_score_schedule(configuration, schedule):
    """Vrátí skóre podle měkkých preferencí (čím více, tím lépe)."""
    groups = _rule_groups(configuration)
    preferences = groups.get("preference", [])
    score = 0
    for index, team in enumerate(schedule):
        day = index // 2
        shift = index % 2
        for rule in preferences:
            data_values = rule.data_values
            if data_values["shift"] == shift and day in data_values["days"] and data_values["doctor"] in team:
                score += 1
    return score


def _load_state_from_prefix(configuration, prefix):
    """Sestaví StavHledani z pevně zadaného začátku rozpisu (prefixu)."""
    state = SearchState(configuration)
    if len(prefix) > 2 * configuration.number_of_days:
        return None
    for index, team in enumerate(prefix):
        if not med_add_team(configuration, state, index, team):
            return None
    return state


def med_search_prefix(configuration, prefix=(), end=None, pause_event=None,
                  state_callback=None, state_interval=2000, check_ends=False):
    """Projde hledací strom od zadaného prefixu a vydává platné rozpisy.

    konec a pauza jsou volitelné objekty s metodou is_set() (multiprocessing.Event).
    stav_callback(index, uzly) se volá zhruba po každých interval_stavu krocích.
    Při verify_completion=True se každý hotový rozpis ještě jednou zkontroluje
    funkcí validate_schedule (pomalejší, ale nezávislé ověření).
    """
    if configuration.candidates is None:
        med_prepare_candidates(configuration)
    if _static_reason(configuration) is not None:
        return
    number_of_shifts = 2 * configuration.number_of_days
    state = _load_state_from_prefix(configuration, prefix)
    if state is None:
        return

    nodes = [0]
    last_report = [0]
    # Sdílené Event objekty jsou mezi procesy poměrně drahé, proto je čteme
    # jen zhruba po každých 256 krocích (a hned na začátku). Reakce na pauzu
    # nebo konec je tak stále okamžitá (do zlomku milisekundy).
    check_step = [256]

    def check_controls():
        check_step[0] += 1
        if check_step[0] < 256:
            return True
        check_step[0] = 0
        if end is not None and end.is_set():
            return False
        if pause_event is not None and pause_event.is_set():
            while pause_event.is_set():
                if end is not None and end.is_set():
                    return False
                time.sleep(0.05)
        return True

    def search_action(index):
        if not check_controls():
            return
        nodes[0] += 1
        if state_callback is not None and nodes[0] - last_report[0] >= state_interval:
            last_report[0] = nodes[0]
            state_callback(index, nodes[0])
        if index == number_of_shifts:
            schedule = tuple(state.schedule)
            if check_ends:
                if med_validate_schedule(configuration, schedule):
                    yield schedule
            else:
                # Všechna pravidla už byla zkontrolována průběžně při přidávání směn.
                yield schedule
            return
        for team in configuration.candidates[index]:
            if not check_controls():
                return
            if not med_add_team(configuration, state, index, team):
                continue
            for result_value in search_action(index + 1):
                yield result_value
            med_remove_team(configuration, state, index, team)
            if check_step[0] == 0 and end is not None and end.is_set():
                return

    for result_value in search_action(len(prefix)):
        yield result_value
    if state_callback is not None and (end is None or not end.is_set()):
        state_callback(number_of_shifts, nodes[0])


def med_find_all_solutions(configuration, prefix=(), limit=None, timeout=None):
    """Pomocná synchronní verze hledání (používá se v testech)."""
    result_values = []
    start = time.time()
    for schedule in med_search_prefix(configuration, prefix=prefix):
        result_values.append(schedule)
        if limit is not None and len(result_values) >= limit:
            break
        if timeout is not None and time.time() - start >= timeout:
            break
    return result_values


def _day_is_possible(configuration, day):
    """Zkontroluje, zda pro daný den existuje alespoň jedna kombinace denní a noční sestavy."""
    per_day = configuration.candidates[2 * day]
    night_shift = configuration.candidates[2 * day + 1]
    if not per_day or not night_shift:
        return False
    max_per_day_value = configuration._max_per_day_value
    # Během dne jsou jen dvě směny. Při maximu 2 a více na den je každá dvojice sestav přípustná.
    if max_per_day_value is None or max_per_day_value >= 2:
        return True
    for day_team in per_day:
        for night_team in night_shift:
            if set(day_team).isdisjoint(night_team):
                return True
    return False


def _static_reason(configuration):
    """Najde důvod, proč už před hledáním nemůže existovat žádný rozpis."""
    if configuration._static_reason_cache is not False:
        return configuration._static_reason_cache
    result_value = None
    for index, teams in enumerate(configuration.candidates):
        if not teams:
            day = index // 2
            shift = index % 2
            date_value = configuration.start + timedelta(days=day)
            result_value = (
                "Pro směnu %s dne %d (%s, %s) neexistuje žádná povolená sestava lékařů."
                % (SHIFTS[shift], day + 1, date_value.strftime("%d.%m.%Y"), DAY_NAMES[date_value.weekday()])
            )
            break
    if result_value is None:
        for day in range(configuration.number_of_days):
            if not _day_is_possible(configuration, day):
                date_value = configuration.start + timedelta(days=day)
                result_value = (
                    "Pro den %d (%s, %s) neexistuje žádná kombinace denní a noční sestavy, "
                    "která by splnila pravidlo max_denne %s."
                    % (day + 1, date_value.strftime("%d.%m.%Y"), DAY_NAMES[date_value.weekday()],
                       configuration._max_per_day_value)
                )
                break
    configuration._static_reason_cache = result_value
    return result_value


def med_reason_no_solution(configuration):
    """Vrátí srozumitelné vysvětlení, proč neexistuje žádný přípustný rozpis."""
    reason = _static_reason(configuration)
    if reason is not None:
        return reason
    return "Žádný rozpis nevyhovuje všem pravidlům (všechny větve hledání byly neúspěšné)."


def med_prepare_tasks(configuration, target_tasks=16, max_expansions=None):
    """Rozdělí hledací strom na nezávislé úkoly (prefixy) pro pracovní procesy.

    Vrací trojici (ukoly, hotove_rozpisy, duvod_bez_reseni).
    Jednotlivé prefixy jsou disjunktní části stromu, takže se žádný rozpis
    nemůže objevit ve dvou úkolech. Rozpisy, které se stihnou dokončit už
    při dělení stromu, vrátíme zvlášť v hotove_rozpisy.
    """
    if configuration.candidates is None:
        med_prepare_candidates(configuration)
    static_reason = _static_reason(configuration)
    if static_reason is not None:
        return [], [], static_reason
    if max_expansions is None:
        max_expansions = max(2, target_tasks // 2)
    number_of_shifts = 2 * configuration.number_of_days
    message_queue = [()]
    completed = []
    expansions = 0

    while message_queue and len(message_queue) < target_tasks and expansions < max_expansions:
        prefix = message_queue.pop(0)
        expansions += 1
        index = len(prefix)
        state = _load_state_from_prefix(configuration, prefix)
        if state is None:
            continue
        children = []
        for team in configuration.candidates[index]:
            if not med_add_team(configuration, state, index, team):
                continue
            new_prefix = prefix + (team,)
            if index + 1 == number_of_shifts:
                schedule = tuple(state.schedule)
                if med_validate_schedule(configuration, schedule):
                    completed.append(schedule)
            else:
                children.append(new_prefix)
            med_remove_team(configuration, state, index, team)
        message_queue.extend(children)

    tasks = list(message_queue)
    reason = None
    if not tasks and not completed:
        reason = med_reason_no_solution(configuration)
    return tasks, completed, reason
