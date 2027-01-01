"""Prezentace výsledků: konzolová tabulka, HTML, CSV a kalendáře .ics.

Všechny výstupy se vytvářejí jen pomocí standardní knihovny Pythonu.
Součástí projektu je navíc export služeb do kalendáře (.ics) pro každého
lékaře, který si rozpis může naimportovat do kalendáře v telefonu či PC.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import csv
import os
from datetime import datetime, timedelta

from .configuration import DAY_NAMES, SHIFTS, DAY, NIGHT, med_ensure_directory


def med_escape_html(value):
    """Jednoduché ošetření textu pro HTML pomocí metod řetězce."""
    text = str(value)
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    text = text.replace("'", "&#x27;")
    return text


def med_format_time(seconds):
    """Převede počet sekund na text s tisícinami."""
    return ("%.3f s" % seconds).replace(".", ",")


def med_day_date(configuration, day):
    """Vrátí datum (objekt date) pro index dne 0..N-1."""
    return configuration.start + timedelta(days=day)


def med_team_text(configuration, team):
    """Vrátí jména lékařů v sestavě oddělená čárkou."""
    if not team:
        return "-"
    return ", ".join(configuration.doctor_list[doctor] for doctor in team)


def med_format_table(configuration, schedule, number=None, score=None):
    """Vytvoří přehlednou textovou tabulku rozpisu (po dnech)."""
    lines = []
    if number is not None:
        if score is None:
            lines.append("Rozpis č. %d" % number)
        else:
            lines.append("Rozpis č. %d (skóre preferencí: %d)" % (number, score))
    header = ["Den", "Datum", "Den v týdnu", "Denní služba", "Noční služba"]
    data = []
    for day in range(configuration.number_of_days):
        date_value = med_day_date(configuration, day)
        data.append([
            str(day + 1),
            date_value.strftime("%d.%m.%Y"),
            DAY_NAMES[date_value.weekday()],
            med_team_text(configuration, schedule[2 * day]),
            med_team_text(configuration, schedule[2 * day + 1]),
        ])
    widths = [len(header[i]) for i in range(5)]
    for line in data:
        for i in range(5):
            widths[i] = max(widths[i], len(line[i]))
    header_text = " | ".join(header[i].ljust(widths[i]) for i in range(5))
    delimiter = "-+-".join("-" * widths[i] for i in range(5))
    lines.append(header_text)
    lines.append(delimiter)
    for line in data:
        lines.append(" | ".join(line[i].ljust(widths[i]) for i in range(5)))
    return "\n".join(lines)


def _html_page(configuration, run_info, stored, export_time):
    """Vytvoří obsah HTML přehledu."""
    esc = med_escape_html
    parts = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="cs">')
    parts.append("<head>")
    parts.append('<meta charset="utf-8">')
    parts.append("<title>Plánování služeb – přehled rozpisů</title>")
    parts.append(
        "<style>"
        "body{font-family:Arial,Helvetica,sans-serif;margin:24px;color:#1f2933;background:#f7f9fb;}"
        "h1{color:#12355b;margin-bottom:4px;} h2{color:#12355b;margin-top:28px;}"
        ".info{background:#fff;border:1px solid #d5dde5;border-radius:6px;padding:12px 16px;margin:12px 0;}"
        ".info p{margin:4px 0;}"
        "table{border-collapse:collapse;width:100%;background:#fff;margin:10px 0 20px 0;}"
        "th,td{border:1px solid #c8d1da;padding:6px 9px;text-align:left;vertical-align:top;}"
        "th{background:#e7eef5;}"
        "td.denni{background:#fff8e1;} td.nocni{background:#e8eefb;}"
        ".skore{color:#52606d;font-weight:normal;font-size:0.9em;}"
        ".paticka{margin-top:28px;color:#52606d;font-size:0.85em;}"
        "@media print{body{background:#fff;margin:8mm;} .info{break-inside:avoid;}"
        "h2{break-after:avoid;} table{break-inside:auto;} tr{break-inside:avoid;}}"
        "</style>"
    )
    parts.append("</head>")
    parts.append("<body>")
    parts.append("<h1>Plánování služeb lékařů – přehled rozpisů</h1>")
    parts.append('<div class="info">')
    parts.append("<p><strong>Konfigurace:</strong> %s</p>" % esc(str(run_info.get("konfigurace", ""))))
    parts.append("<p><strong>Běh:</strong> %s</p>" % esc(str(run_info.get("run_id", ""))))
    parts.append("<p><strong>Režim:</strong> %s</p>" % esc(str(run_info.get("rezim_text", ""))))
    parts.append("<p><strong>Stav výpočtu:</strong> %s</p>" % esc(str(run_info.get("duvod_text", ""))))
    parts.append("<p><strong>Nalezeno celkem:</strong> %d, <strong>uloženo v tomto přehledu:</strong> %d</p>"
                 % (int(run_info.get("nalezeno_celkem", 0)), len(stored)))
    parts.append("<p><strong>Doba výpočtu:</strong> %s</p>" % esc(med_format_time(run_info.get("cas", 0.0))))
    if run_info.get("poznamka"):
        parts.append("<p><strong>Poznámka:</strong> %s</p>" % esc(str(run_info.get("poznamka"))))
    parts.append("</div>")

    if not stored:
        parts.append("<p><strong>Žádný rozpis k zobrazení.</strong></p>")
    for order, (schedule, score) in enumerate(stored, start=1):
        parts.append("<h2>Rozpis č. %d <span class=\"skore\">(skóre preferencí: %d)</span></h2>" % (order, score))
        parts.append("<table>")
        parts.append("<thead><tr><th>Den</th><th>Datum</th><th>Den v týdnu</th>"
                     "<th>Denní služba</th><th>Noční služba</th></tr></thead>")
        parts.append("<tbody>")
        for day in range(configuration.number_of_days):
            date_value = med_day_date(configuration, day)
            parts.append(
                "<tr><td>%d</td><td>%s</td><td>%s</td><td class=\"denni\">%s</td><td class=\"nocni\">%s</td></tr>"
                % (day + 1, date_value.strftime("%d.%m.%Y"), esc(DAY_NAMES[date_value.weekday()]),
                   esc(med_team_text(configuration, schedule[2 * day])),
                   esc(med_team_text(configuration, schedule[2 * day + 1])))
            )
        parts.append("</tbody></table>")
    parts.append('<p class="paticka">Vygenerováno: %s. Školní projekt – plánování služeb lékařů.</p>'
                 % esc(export_time.strftime("%d.%m.%Y %H:%M:%S")))
    parts.append("</body></html>")
    return "\n".join(parts)


def med_write_html(path_value, configuration, run_info, stored):
    """Uloží HTML přehled všech uložených rozpisů."""
    export_time = datetime.now()
    content = _html_page(configuration, run_info, stored, export_time)
    with open(path_value, "w", encoding="utf-8", newline="\n") as file_name:
        file_name.write(content)
    return path_value


def med_write_csv(path_value, configuration, stored):
    """Uloží všechny uložené rozpisy do CSV (dlouhý formát, vhodný pro Excel)."""
    with open(path_value, "w", encoding="utf-8-sig", newline="") as file_name:
        writer = csv.writer(file_name, delimiter=";")
        writer.writerow(["cislo_rozpisu", "skore", "den", "datum", "den_v_tydnu", "smena", "lekari"])
        for order, (schedule, score) in enumerate(stored, start=1):
            for day in range(configuration.number_of_days):
                date_value = med_day_date(configuration, day)
                for shift in (DAY, NIGHT):
                    writer.writerow([
                        order,
                        score,
                        day + 1,
                        date_value.strftime("%Y-%m-%d"),
                        DAY_NAMES[date_value.weekday()],
                        SHIFTS[shift],
                        med_team_text(configuration, schedule[2 * day + shift]),
                    ])
    return path_value


def _ics_text_value(text):
    """Ošetří text pro hodnoty v souboru .ics."""
    text = str(text).replace("\\", "\\\\")
    text = text.replace(";", "\\;").replace(",", "\\,")
    text = text.replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")
    return text


def _safe_name(text):
    """Vytvoří bezpečný název souboru z křestního jména lékaře."""
    characters = []
    for character in text:
        if character in '\\/:*?"<>|' or character.isspace():
            characters.append("_")
        else:
            characters.append(character)
    name = "".join(characters).strip(".")
    return name or "lekar"


def _ics_event(configuration, shift_index, doctor, first_name, number, run_id, dtstamp):
    """Vytvoří řádky jedné události kalendáře pro lékaře na dané směně."""
    day = shift_index // 2
    shift = shift_index % 2
    date_value = med_day_date(configuration, day)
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
    # Plovoucí místní čas (bez Z) se při importu zobrazí ve správném místním čase.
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


def med_save_calendar(configuration, schedule, directory, number=1, run_id=""):
    """Uloží pro každého lékaře soubor .ics s jeho službami z daného rozpisu."""
    med_ensure_directory(directory)
    dtstamp = datetime.now().strftime("%Y%m%dT%H%M%SZ")
    created = []
    for doctor, first_name in enumerate(configuration.doctor_list):
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Planovani smen//Nemocnice//CS",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "X-WR-CALNAME:%s" % _ics_text_value("Služby – " + first_name),
        ]
        for index in range(2 * configuration.number_of_days):
            if doctor in schedule[index]:
                lines.extend(_ics_event(configuration, index, doctor, first_name, number, run_id, dtstamp))
        lines.append("END:VCALENDAR")
        path_value = os.path.join(directory, _safe_name(first_name) + ".ics")
        with open(path_value, "w", encoding="utf-8", newline="") as file_name:
            file_name.write("\r\n".join(lines) + "\r\n")
        created.append(path_value)
    return created


def med_save_outputs(configuration, run_info, stored, directory):
    """Uloží HTML přehled, CSV a kalendáře .ics pro první rozpis.

    Vrací slovníček s cestami k vytvořeným souborům.
    """
    med_ensure_directory(directory)
    html_path = os.path.join(directory, "overview.html")
    csv_path = os.path.join(directory, "schedule.csv")
    med_write_html(html_path, configuration, run_info, stored)
    med_write_csv(csv_path, configuration, stored)
    calendars = []
    if stored:
        calendar_directory = os.path.join(directory, "calendar")
        calendars = med_save_calendar(
            configuration, stored[0][0], calendar_directory, number=1, run_id=run_info.get("run_id", "")
        )
    return {
        "directory": directory,
        "html": html_path,
        "csv": csv_path,
        "calendars": calendars,
    }
