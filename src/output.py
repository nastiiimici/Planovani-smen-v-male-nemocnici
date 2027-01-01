import os
from datetime import datetime, timedelta
from .configuration import DAY, med_mkdir
def med_html(value):
    text = str(value)
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    text = text.replace("'", "&#x27;")
    return text
def med_time(seconds):
    return ("%.3f s" % seconds).replace(".", ",")
def med_day_date(config, day):
    return config.start + timedelta(days=day)
def _ics_text_value(text):
    text = str(text).replace("\\", "\\\\")
    text = text.replace(";", "\\;").replace(",", "\\,")
    text = text.replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")
    return text
def _safe_name(text):
    characters = []
    for character in text:
        if character in '\\/:*?"<>|' or character.isspace():
            characters.append("_")
        else:
            characters.append(character)
    name = "".join(characters).strip(".")
    return name or "lekar"
def _ics_event(config, shift_index, doctor, first_name, number, run_id, dtstamp):
    day = shift_index // 2
    shift = shift_index % 2
    date_value = med_day_date(config, day)
    if shift == DAY:
        start = datetime(date_value.year, date_value.month, date_value.day, 7, 0)
        end = datetime(date_value.year, date_value.month, date_value.day, 19, 0)
        name = "Denní služba"
    else:
        start = datetime(date_value.year, date_value.month, date_value.day, 19, 0)
        end = start + timedelta(hours=12)
        name = "Noční služba"
    description = "Rozpis č. %d, 12hodinová směna" % number
    uid = "schedule-%s-%d-%d-%d@shift-planner" % (run_id or "0", doctor, day, shift)
    return [
        "BEGIN:VEVENT",
        "UID:%s" % _ics_text_value(uid),
        "DTSTAMP:%s" % dtstamp,
        "DTSTART:%s" % start.strftime("%Y%m%dT%H%M%S"),
        "DTEND:%s" % end.strftime("%Y%m%dT%H%M%S"),
        "SUMMARY:%s" % _ics_text_value(name + " – " + first_name),
        "DESCRIPTION:%s" % _ics_text_value(description),
        "END:VEVENT",
    ]
def med_calendar(config, schedule, directory, number=1, run_id=""):
    med_mkdir(directory)
    dtstamp = datetime.now().strftime("%Y%m%dT%H%M%SZ")
    created = []
    for doctor, first_name in enumerate(config.doctor_list):
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Planovani smen//Nemocnice//CS",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "X-WR-CALNAME:%s" % _ics_text_value("Služby – " + first_name),
        ]
        for index in range(2 * config.day_count):
            if doctor in schedule[index]:
                lines.extend(_ics_event(config, index, doctor, first_name, number, run_id, dtstamp))
        lines.append("END:VCALENDAR")
        path_value = os.path.join(directory, _safe_name(first_name) + ".ics")
        with open(path_value, "w", encoding="utf-8", newline="") as file_name:
            file_name.write("\r\n".join(lines) + "\r\n")
        created.append(path_value)
    return created
