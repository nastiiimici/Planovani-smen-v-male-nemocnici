# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import time
from datetime import timedelta
from .configuration import DAY, NIGHT, SHIFTS, DAY_NAMES
def combinations(items, size):
    if size == 0:
        yield ()
        return
    for index in range(len(items) - size + 1):
        for rest in combinations(items[index + 1:], size - 1):
            yield (items[index],) + rest
class State:
    def __init__(self, config):
        day_count = config.day_count
        doctor_count = len(config.doctor_list)
        self.number_of_shifts = 2 * day_count
        self.number_of_weeks = (day_count + 6) // 7
        self.schedule = [None] * self.number_of_shifts
        self.days_value = [[0] * day_count for _ in range(doctor_count)]
        self.works = [[[False, False] for _ in range(day_count)] for _ in range(doctor_count)]
        self.total = [[0, 0] for _ in range(doctor_count)]
        self.week = [[[0, 0] for _ in range(self.number_of_weeks)] for _ in range(doctor_count)]
def _rule_groups(config):
    groups = config._rule_groups
    if groups is None:
        groups = {}
        for rule in config.rules:
            groups.setdefault(rule.type_value, []).append(rule)
        config._rule_groups = groups
        maxima_values = [p.data_values["maximum"] for p in groups.get("max_denne", [])]
        config._max_day = min(maxima_values) if maxima_values else None
    return groups
def _type_code(type_value):
    if type_value is None:
        return 0
    if type_value == DAY:
        return 1
    return 2
def _prepare_rest(config):
    if config._remaining_total is not None:
        return
    day_count = config.day_count
    number_of_shifts = 2 * day_count
    remaining_total = []
    remaining_week = []
    for index in range(number_of_shifts):
        total = [0, 0, 0]
        week = [0, 0, 0]
        day = index // 2
        week_end = 2 * min(day_count, (day // 7 + 1) * 7) - 1
        for j in range(index + 1, number_of_shifts):
            type_value = j % 2
            total[0] += 1
            total[1 + type_value] += 1
            if j <= week_end:
                week[0] += 1
                week[1 + type_value] += 1
        remaining_total.append(total)
        remaining_week.append(week)
    config._remaining_total = remaining_total
    config._remaining_week = remaining_week
def _prepare_doctor_rest(config):
    if config._remaining_doctor_week is not None:
        return
    groups = _rule_groups(config)
    day_count = config.day_count
    doctor_count = len(config.doctor_list)
    max_per_day_value = config._max_day if config._max_day is not None else 2
    day_caps = [[[0, 0, 0] for _ in range(day_count)] for _ in range(doctor_count)]
    for doctor in range(doctor_count):
        for day in range(day_count):
            allowed_day = 1 if can_work(config, doctor, day, DAY) else 0
            allowed_night = 1 if can_work(config, doctor, day, NIGHT) else 0
            day_caps[doctor][day][0] = min(allowed_day + allowed_night, max_per_day_value)
            day_caps[doctor][day][1] = allowed_day
            day_caps[doctor][day][2] = allowed_night
    week_rem = [[[0, 0, 0] for _ in range(doctor_count)] for _ in range(2 * day_count)]
    total_rem = [[[0, 0, 0] for _ in range(doctor_count)] for _ in range(2 * day_count)]
    number_of_weeks = (day_count + 6) // 7
    for doctor in range(doctor_count):
        total_suffix = [[0, 0, 0] for _ in range(day_count + 1)]
        for day in range(day_count - 1, -1, -1):
            for code in range(3):
                total_suffix[day][code] = total_suffix[day + 1][code] + day_caps[doctor][day][code]
        for week_index in range(number_of_weeks):
            week_start = week_index * 7
            week_end = min(day_count, week_start + 7) - 1
            week_suffix = [[0, 0, 0] for _ in range(week_end + 2)]
            for day in range(week_end, week_start - 1, -1):
                for code in range(3):
                    week_suffix[day][code] = week_suffix[day + 1][code] + day_caps[doctor][day][code]
            for day in range(week_start, week_end + 1):
                for shift in (DAY, NIGHT):
                    index = 2 * day + shift
                    same_day = [0, 0, 0]
                    if shift == DAY and day_caps[doctor][day][2]:
                        same_day[0] = 1
                        same_day[2] = 1
                    for code in range(3):
                        week_rem[index][doctor][code] = week_suffix[day + 1][code] + same_day[code]
                        total_rem[index][doctor][code] = total_suffix[day + 1][code] + same_day[code]
    config._doctor_day_caps = day_caps
    config._remaining_doctor_week = week_rem
    config._remaining_doctor_total = total_rem
def _prepare_priorities(config):
    if config._doctor_priorities is not None:
        return config._doctor_priorities
    _prepare_doctor_rest(config)
    groups = _rule_groups(config)
    day_count = config.day_count
    doctor_count = len(config.doctor_list)
    full_weeks = day_count // 7
    number_of_weeks = (day_count + 6) // 7
    priorities = []
    for week in range(number_of_weeks):
        week_start = week * 7
        week_end = min(day_count, week_start + 7)
        possible = [[0, 0, 0] for _ in range(doctor_count)]
        for doctor in range(doctor_count):
            for day in range(week_start, week_end):
                for code in range(3):
                    possible[doctor][code] += config._doctor_day_caps[doctor][day][code]
        need_all = [0] * doctor_count
        need_day = [0] * doctor_count
        need_night = [0] * doctor_count
        for rule in groups.get("pocet", []):
            data_values = rule.data_values
            if data_values["area"] != "tyden" or data_values["kind"] != "min":
                continue
            if data_values.get("full_weeks") and week >= full_weeks:
                continue
            doctor = data_values["doctor"]
            type_value = data_values["type_value"]
            number = data_values["number"]
            if type_value is None:
                need_all[doctor] = max(need_all[doctor], number)
            elif type_value == DAY:
                need_day[doctor] = max(need_day[doctor], number)
            else:
                need_night[doctor] = max(need_night[doctor], number)
        for shift in (DAY, NIGHT):
            scores = []
            for doctor in range(doctor_count):
                possible_all, possible_day, possible_night = possible[doctor]
                score = 0.0
                if possible_all > 0:
                    score += need_all[doctor] / float(possible_all) + 0.02 / float(possible_all)
                if shift == DAY and possible_day > 0:
                    score += need_day[doctor] / float(possible_day)
                if shift == NIGHT and possible_night > 0:
                    score += need_night[doctor] / float(possible_night)
                scores.append(score)
            priorities.append(scores)
    config._doctor_priorities = priorities
    return priorities
def can_work(config, doctor, day, shift):
    groups = _rule_groups(config)
    for rule in groups.get("zakaz_smena", []):
        if (rule.data_values["doctor"] == doctor
                and shift == rule.data_values["shift"]
                and day in rule.data_values["days"]):
            return False
    return True
def team_ok(config, index, team):
    if len(set(team)) != len(team):
        return False
    day = index // 2
    shift = index % 2
    for doctor in team:
        if not can_work(config, doctor, day, shift):
            return False
    for requirement in config.requirements:
        if requirement["smena"] == shift and day in requirement["dny"]:
            count = 0
            for doctor in team:
                if requirement["kvalifikace"] in config.qualifications[doctor]:
                    count += 1
            if count < requirement["minimum"]:
                return False
    groups = _rule_groups(config)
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
def prepare_candidates(config):
    _rule_groups(config)
    _prepare_rest(config)
    _prepare_doctor_rest(config)
    priorities = _prepare_priorities(config)
    day_count = config.day_count
    doctor_count = len(config.doctor_list)
    candidates = []
    for index in range(2 * day_count):
        day = index // 2
        shift = index % 2
        week = day // 7
        required = config.shift_counts[day][shift]
        if required == 0:
            candidates.append([()])
            continue
        suitable = [
            doctor for doctor in range(doctor_count)
            if can_work(config, doctor, day, shift)
        ]
        teams = []
        if len(suitable) >= required:
            for team in combinations(suitable, required):
                if team_ok(config, index, team):
                    teams.append(team)
        scores = priorities[week * 2 + shift]
        teams.sort(key=lambda team: sum(scores[doctor] for doctor in team), reverse=True)
        candidates.append(teams)
    config.candidates = candidates
    return candidates
def _remove_changes(config, state, index, team):
    day = index // 2
    shift = index % 2
    week = day // 7
    for doctor in team:
        state.days_value[doctor][day] -= 1
        state.works[doctor][day][shift] = False
        state.total[doctor][shift] -= 1
        state.week[doctor][week][shift] -= 1
    state.schedule[index] = None
def _check_add(config, state, index, team, week):
    groups = _rule_groups(config)
    if config._remaining_doctor_week is None:
        _prepare_doctor_rest(config)
    for rule in groups.get("pocet", []):
        data_values = rule.data_values
        doctor = data_values["doctor"]
        type_value = data_values["type_value"]
        code = _type_code(type_value)
        if data_values["area"] == "celkem":
            if type_value is None:
                value = state.total[doctor][0] + state.total[doctor][1]
            else:
                value = state.total[doctor][type_value]
            remaining = config._remaining_doctor_total[index][doctor][code]
        else:
            if data_values.get("full_weeks") and week >= config.day_count // 7:
                continue
            if type_value is None:
                value = state.week[doctor][week][0] + state.week[doctor][week][1]
            else:
                value = state.week[doctor][week][type_value]
            remaining = config._remaining_doctor_week[index][doctor][code]
        if data_values["kind"] == "max":
            if value > data_values["number"]:
                return True
        else:
            if value + remaining < data_values["number"]:
                return True
    for rule in groups.get("serie", []):
        data_values = rule.data_values
        doctor = data_values["doctor"]
        if doctor not in team:
            continue
        day = index // 2
        series = 0
        if data_values["kind"] == "max_dni":
            x = day
            while x >= 0 and state.days_value[doctor][x] > 0:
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
def add_team(config, state, index, team):
    day = index // 2
    shift = index % 2
    week = day // 7
    groups = _rule_groups(config)
    max_per_day_value = config._max_day
    if max_per_day_value is not None:
        for doctor in team:
            if state.days_value[doctor][day] + 1 > max_per_day_value:
                return False
    if groups.get("po_noci") and shift == DAY and day > 0:
        for doctor in team:
            if state.works[doctor][day - 1][NIGHT]:
                return False
    state.schedule[index] = team
    for doctor in team:
        state.days_value[doctor][day] += 1
        state.works[doctor][day][shift] = True
        state.total[doctor][shift] += 1
        state.week[doctor][week][shift] += 1
    if _check_add(config, state, index, team, week):
        _remove_changes(config, state, index, team)
        return False
    return True
def remove_team(config, state, index, team):
    _remove_changes(config, state, index, team)
def schedule_is_valid(config, schedule):
    day_count = config.day_count
    number_of_shifts = 2 * day_count
    doctor_count = len(config.doctor_list)
    if len(schedule) != number_of_shifts:
        return False
    for index, team in enumerate(schedule):
        if team is None:
            return False
        day = index // 2
        shift = index % 2
        if len(team) != config.shift_counts[day][shift]:
            return False
        if not team_ok(config, index, team):
            return False
    number_of_weeks = (day_count + 6) // 7
    days_value = [[0] * day_count for _ in range(doctor_count)]
    works = [[[False, False] for _ in range(day_count)] for _ in range(doctor_count)]
    total = [[0, 0] for _ in range(doctor_count)]
    week = [[[0, 0] for _ in range(number_of_weeks)] for _ in range(doctor_count)]
    for index, team in enumerate(schedule):
        day = index // 2
        shift = index % 2
        w = day // 7
        for doctor in team:
            days_value[doctor][day] += 1
            works[doctor][day][shift] = True
            total[doctor][shift] += 1
            week[doctor][w][shift] += 1
    groups = _rule_groups(config)
    max_per_day_value = config._max_day
    if max_per_day_value is not None:
        for doctor in range(doctor_count):
            for day in range(day_count):
                if days_value[doctor][day] > max_per_day_value:
                    return False
    if groups.get("po_noci"):
        for doctor in range(doctor_count):
            for day in range(1, day_count):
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
                if data_values.get("full_weeks") and w >= day_count // 7:
                    continue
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
        for day in range(day_count):
            if data_values["kind"] == "max_dni":
                working = days_value[doctor][day] > 0
            else:
                working = works[doctor][day][NIGHT]
            if working:
                series += 1
                if series > maximum:
                    return False
            else:
                series = 0
    return True
def schedule_score(config, schedule):
    groups = _rule_groups(config)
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
def _load_state(config, prefix):
    state = State(config)
    if len(prefix) > 2 * config.day_count:
        return None
    for index, team in enumerate(prefix):
        if not add_team(config, state, index, team):
            return None
    return state
def search_schedules(config, prefix=(), end=None, pause_event=None,
                  state_callback=None, state_interval=2000, check_ends=False):
    if config.candidates is None:
        prepare_candidates(config)
    if _static_reason(config) is not None:
        return
    number_of_shifts = 2 * config.day_count
    state = _load_state(config, prefix)
    if state is None:
        return
    nodes = [0]
    last_report = [0]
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
                if schedule_is_valid(config, schedule):
                    yield schedule
            else:
                yield schedule
            return
        for team in config.candidates[index]:
            if not check_controls():
                return
            if not add_team(config, state, index, team):
                continue
            for result_value in search_action(index + 1):
                yield result_value
            remove_team(config, state, index, team)
            if check_step[0] == 0 and end is not None and end.is_set():
                return
    for result_value in search_action(len(prefix)):
        yield result_value
    if state_callback is not None and (end is None or not end.is_set()):
        state_callback(number_of_shifts, nodes[0])
def find_all_schedules(config, prefix=(), limit=None, timeout=None):
    result_values = []
    start = time.time()
    for schedule in search_schedules(config, prefix=prefix):
        result_values.append(schedule)
        if limit is not None and len(result_values) >= limit:
            break
        if timeout is not None and time.time() - start >= timeout:
            break
    return result_values
def day_possible(config, day):
    per_day = config.candidates[2 * day]
    night_shift = config.candidates[2 * day + 1]
    if not per_day or not night_shift:
        return False
    max_per_day_value = config._max_day
    if max_per_day_value is None or max_per_day_value >= 2:
        return True
    for day_team in per_day:
        for night_team in night_shift:
            if set(day_team).isdisjoint(night_team):
                return True
    return False
def _shift_count_text(count):
    if count == 1:
        return "1 směnu"
    if 2 <= count <= 4:
        return "%d směny" % count
    return "%d směn" % count
def _limit_conflict(values, week, full_weeks):
    min_all = 0
    min_day = 0
    min_night = 0
    max_all = None
    max_day = None
    max_night = None
    for data_values in values:
        if data_values["area"] == "celkem":
            if week is not None:
                continue
        else:
            if week is None:
                continue
            if data_values.get("full_weeks") and week >= full_weeks:
                continue
        type_value = data_values["type_value"]
        number = data_values["number"]
        if data_values["kind"] == "min":
            if type_value is None:
                min_all = max(min_all, number)
            elif type_value == DAY:
                min_day = max(min_day, number)
            else:
                min_night = max(min_night, number)
        else:
            if type_value is None:
                max_all = number if max_all is None else min(max_all, number)
            elif type_value == DAY:
                max_day = number if max_day is None else min(max_day, number)
            else:
                max_night = number if max_night is None else min(max_night, number)
    if max_all is not None and min_all > max_all:
        return min_all, max_all
    if max_day is not None and min_day > max_day:
        return min_day, max_day
    if max_night is not None and min_night > max_night:
        return min_night, max_night
    if max_day is not None and max_night is not None and min_all > max_day + max_night:
        return min_all, max_day + max_night
    if max_all is not None and min_day + min_night > max_all:
        return min_day + min_night, max_all
    return None
def _limit_reason(config):
    groups = _rule_groups(config)
    values = [rule.data_values for rule in groups.get("pocet", [])]
    if not values:
        return None
    full_weeks = config.day_count // 7
    number_of_weeks = (config.day_count + 6) // 7
    for doctor in range(len(config.doctor_list)):
        doctor_values = [value for value in values if value["doctor"] == doctor]
        if not doctor_values:
            continue
        pair = _limit_conflict(doctor_values, None, full_weeks)
        if pair is not None:
            return (
                "Lékař %s musí za celé období mít alespoň %s, "
                "ale jeho maximum dovoluje nejvýše %s."
                % (config.doctor_list[doctor], _shift_count_text(pair[0]), _shift_count_text(pair[1]))
            )
        for week in range(number_of_weeks):
            pair = _limit_conflict(doctor_values, week, full_weeks)
            if pair is not None:
                date_from = (config.start + timedelta(days=week * 7)).strftime("%d.%m.%Y")
                return (
                    "Lékař %s musí v %d. týdnu (od %s) mít alespoň %s, "
                    "ale jeho maximum dovoluje nejvýše %s."
                    % (config.doctor_list[doctor], week + 1, date_from,
                       _shift_count_text(pair[0]), _shift_count_text(pair[1]))
                )
    return None
def _count_reason(config):
    conflict = _limit_reason(config)
    if conflict is not None:
        return conflict
    _prepare_doctor_rest(config)
    groups = _rule_groups(config)
    day_count = config.day_count
    full_weeks = day_count // 7
    number_of_weeks = (day_count + 6) // 7
    for rule in groups.get("pocet", []):
        data_values = rule.data_values
        if data_values["kind"] != "min":
            continue
        doctor = data_values["doctor"]
        type_value = data_values["type_value"]
        number = data_values["number"]
        code = _type_code(type_value)
        kind_text = "všechny směny" if code == 0 else ("denní směny" if code == 1 else "noční směny")
        if data_values["area"] == "celkem":
            possible = 0
            for day in range(day_count):
                possible += config._doctor_day_caps[doctor][day][code]
            if possible < number:
                return (
                    "Lékař %s může za celé období odpracovat nejvýše %s, "
                    "ale pravidlo vyžaduje alespoň %d (%s)."
                    % (config.doctor_list[doctor], _shift_count_text(possible), number, kind_text)
                )
        else:
            for week in range(number_of_weeks):
                if data_values.get("full_weeks") and week >= full_weeks:
                    continue
                week_start = week * 7
                week_end = min(day_count, week_start + 7)
                possible = 0
                for day in range(week_start, week_end):
                    possible += config._doctor_day_caps[doctor][day][code]
                if possible < number:
                    source_text = "úvazek" if data_values.get("full_weeks") else "pravidlo"
                    if data_values.get("full_weeks"):
                        return (
                            "Lékař %s může v %d. týdnu odpracovat nejvýše %s, "
                            "ale %s vyžaduje alespoň %d (%s)."
                            % (config.doctor_list[doctor], week + 1, _shift_count_text(possible),
                               source_text, number, kind_text)
                        )
                    date_from = (config.start + timedelta(days=week_start)).strftime("%d.%m.%Y")
                    return (
                        "Lékař %s může v %d. týdnu (od %s) odpracovat nejvýše %s, "
                        "ale %s vyžaduje alespoň %d (%s)."
                        % (config.doctor_list[doctor], week + 1, date_from, _shift_count_text(possible),
                           source_text, number, kind_text)
                    )
    return None
def _static_reason(config):
    if config._reason_cache is not False:
        return config._reason_cache
    result_value = None
    for index, teams in enumerate(config.candidates):
        if not teams:
            day = index // 2
            shift = index % 2
            date_value = config.start + timedelta(days=day)
            result_value = (
                "Pro směnu %s dne %d (%s, %s) neexistuje žádná povolená sestava lékařů."
                % (SHIFTS[shift], day + 1, date_value.strftime("%d.%m.%Y"), DAY_NAMES[date_value.weekday()])
            )
            break
    if result_value is None:
        for day in range(config.day_count):
            if not day_possible(config, day):
                date_value = config.start + timedelta(days=day)
                result_value = (
                    "Pro den %d (%s, %s) neexistuje žádná kombinace denní a noční sestavy, "
                    "která by splnila pravidlo max_denne %s."
                    % (day + 1, date_value.strftime("%d.%m.%Y"), DAY_NAMES[date_value.weekday()],
                       config._max_day)
                )
                break
    if result_value is None:
        result_value = _count_reason(config)
    config._reason_cache = result_value
    return result_value
def no_solution_reason(config):
    reason = _static_reason(config)
    if reason is not None:
        return reason
    return "Žádný rozpis nevyhovuje všem pravidlům (všechny větve hledání byly neúspěšné)."
def split_tasks(config, target_tasks=16, max_expansions=None):
    if config.candidates is None:
        prepare_candidates(config)
    static_reason = _static_reason(config)
    if static_reason is not None:
        return [], [], static_reason
    if max_expansions is None:
        max_expansions = max(2, target_tasks // 2)
    number_of_shifts = 2 * config.day_count
    input_queue = [()]
    completed = []
    expansions = 0
    while input_queue and len(input_queue) < target_tasks and expansions < max_expansions:
        prefix = input_queue.pop(0)
        expansions += 1
        index = len(prefix)
        state = _load_state(config, prefix)
        if state is None:
            continue
        children = []
        for team in config.candidates[index]:
            if not add_team(config, state, index, team):
                continue
            new_prefix = prefix + (team,)
            if index + 1 == number_of_shifts:
                schedule = tuple(state.schedule)
                if schedule_is_valid(config, schedule):
                    completed.append(schedule)
            else:
                children.append(new_prefix)
            remove_team(config, state, index, team)
        input_queue.extend(children)
    tasks = list(input_queue)
    reason = None
    if not tasks and not completed:
        reason = no_solution_reason(config)
    return tasks, completed, reason
