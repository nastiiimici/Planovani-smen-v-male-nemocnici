# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import os
import shutil
import webbrowser
from datetime import datetime, timedelta
from .configuration import Config, DAY_NAMES, DAY, NIGHT, SHIFT_HOURS, make_dir, safe_filename
from .output import write_calendars, escape_html
def _export_doctor(project, doctor_id):
    doctor = project.find_doctor(doctor_id)
    return doctor.name if doctor is not None else "Neznámý lékař #%s" % doctor_id
def _date_value(schedule, day):
    return schedule.start + timedelta(days=day)
def _cell_values(project, schedule, index):
    day = index // 2
    shift = index % 2
    date_value = _date_value(schedule, day)
    required = project.required_for(date_value, shift)
    ids = list(schedule.teams[index])
    name_list = [_export_doctor(project, i) for i in ids]
    missing = max(0, required - len(ids))
    if required == 0 and not name_list:
        text = "-"
    elif not name_list:
        text = "CHYBÍ (%d)" % missing
    else:
        text = ", ".join(name_list)
        if missing:
            text += "  [CHYBÍ %d]" % missing
    return name_list, required, missing, text
def schedule_hours(project, schedule):
    included = set(schedule.selected_ids)
    for team in schedule.teams:
        included.update(team)
    full_weeks = schedule.day_count // 7
    rows = []
    for doctor in project.doctors:
        if doctor.id not in included:
            continue
        weeks = []
        for week_index in range(full_weeks):
            week_hours = 0
            for day in range(week_index * 7, week_index * 7 + 7):
                week_hours += schedule.teams[2 * day].count(doctor.id) * SHIFT_HOURS
                week_hours += schedule.teams[2 * day + 1].count(doctor.id) * SHIFT_HOURS
            weeks.append(week_hours)
        rest_hours = 0
        for day in range(full_weeks * 7, schedule.day_count):
            rest_hours += schedule.teams[2 * day].count(doctor.id) * SHIFT_HOURS
            rest_hours += schedule.teams[2 * day + 1].count(doctor.id) * SHIFT_HOURS
        day_hours = 0
        night_hours = 0
        for day in range(schedule.day_count):
            day_hours += schedule.teams[2 * day].count(doctor.id) * SHIFT_HOURS
            night_hours += schedule.teams[2 * day + 1].count(doctor.id) * SHIFT_HOURS
        rows.append((doctor, weeks, rest_hours, day_hours, night_hours, day_hours + night_hours))
    return rows
def schedule_table(project, schedule):
    lines = []
    state = "v pořádku" if schedule.is_valid else "s upozorněními (%d)" % len(schedule.problems)
    lines.append("Rozpis č. %d – %s" % (schedule.id, schedule.period_text))
    lines.append("Stav: %s | skóre preferencí: %d" % (state, schedule.score))
    header = ["Den", "Datum", "Den v týdnu", "Denní služba", "Noční služba"]
    data = []
    for day in range(schedule.day_count):
        date_value = _date_value(schedule, day)
        data.append([
            str(day + 1),
            date_value.strftime("%d.%m.%Y"),
            DAY_NAMES[date_value.weekday()],
            _cell_values(project, schedule, 2 * day)[3],
            _cell_values(project, schedule, 2 * day + 1)[3],
        ])
    widths = [len(header[i]) for i in range(5)]
    for line in data:
        for i in range(5):
            widths[i] = max(widths[i], len(line[i]))
    lines.append(" | ".join(header[i].ljust(widths[i]) for i in range(5)))
    lines.append("-+-".join("-" * widths[i] for i in range(5)))
    for line in data:
        lines.append(" | ".join(line[i].ljust(widths[i]) for i in range(5)))
    lines.append("")
    lines.append("Počet hodin:")
    for doctor, weeks, rest_hours, day_hours, night_hours, total_hours in schedule_hours(project, schedule):
        parts = ["%d. týden %d h" % (index + 1, hours) for index, hours in enumerate(weeks)]
        if schedule.day_count % 7:
            parts.append("zbytek %d h" % rest_hours)
        min_hours = doctor.min_hours
        min_text = "%d h/týden" % min_hours if min_hours else "bez minima"
        line = "  %s: celkem %d h (%s) | min. %s, max. %s" % (
            doctor.name, total_hours, ", ".join(parts) if parts else "bez plného týdne",
            min_text, doctor.max_hours_text)
        if min_hours and any(hours < min_hours for hours in weeks):
            line += "  [POD MINIMEM]"
        lines.append(line)
    return "\n".join(lines)
def _html_page(project, schedule, export_time):
    esc = escape_html
    state_text_value = "V pořádku – všechna pravidla jsou splněna." if schedule.is_valid else \
        "Nutná kontrola – rozpis má %d upozornění (viz níže)." % len(schedule.problems)
    parts = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="cs">')
    parts.append("<head>")
    parts.append('<meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    parts.append("<title>Rozpis služeb – %s</title>" % esc(project.name))
    parts.append(
        "<style>"
        "*{box-sizing:border-box;}"
        "body{font-family:Arial,Helvetica,sans-serif;margin:24px;color:#1f2933;background:#f4f7fa;}"
        ".stranka{max-width:1000px;margin:0 auto;background:#fff;padding:26px 30px;border-radius:10px;"
        "box-shadow:0 2px 10px rgba(0,0,0,0.08);}"
        ".tisk{display:flex;justify-content:flex-end;margin-bottom:8px;}"
        "button.tlacitko-tisk{background:#1d4ed8;color:#fff;border:none;border-radius:6px;padding:10px 18px;"
        "font-size:15px;cursor:pointer;} button.tlacitko-tisk:hover{background:#1e40af;}"
        "h1{color:#12355b;margin:0 0 4px 0;font-size:26px;}"
        ".podnadpis{color:#52606d;margin:0 0 16px 0;font-size:15px;}"
        ".info{display:grid;grid-template-columns:1fr 1fr;gap:4px 24px;background:#f8fafc;border:1px solid #d5dde5;"
        "border-radius:8px;padding:12px 16px;margin-bottom:16px;font-size:14px;}"
        ".info p{margin:3px 0;}"
        ".stav-ok{color:#15803d;font-weight:bold;} .stav-chyba{color:#b91c1c;font-weight:bold;}"
        "h2{color:#12355b;font-size:19px;margin:22px 0 8px 0;}"
        "table{border-collapse:collapse;width:100%;margin:8px 0 18px 0;font-size:14px;}"
        "th,td{border:1px solid #c8d1da;padding:8px 10px;text-align:left;vertical-align:top;}"
        "th{background:#e7eef5;color:#12355b;} td.denni{background:#fffbeb;} td.nocni{background:#eef4ff;}"
        "td.mala{width:74px;text-align:center;} td.den{width:92px;text-align:center;} td.datum{width:104px;}"
        ".osoba{margin-bottom:3px;} .kontakt{color:#64748b;font-size:12px;margin-left:4px;}"
        ".chybi{color:#b91c1c;font-weight:bold;} td.cell-chybi{background:#fef2f2 !important;}"
        ".upozorneni{background:#fff7ed;border:1px solid #fdba74;border-radius:8px;padding:10px 14px;margin:12px 0;}"
        ".upozorneni-chyba{background:#fef2f2;border:1px solid #f87171;color:#b91c1c;}"
        ".upozorneni ul{margin:6px 0 0 20px;padding:0;} .upozorneni li{margin:2px 0;}"
        ".paticka{margin-top:24px;color:#64748b;font-size:12px;border-top:1px solid #e2e8f0;padding-top:10px;}"
        "@media(max-width:700px){.info{grid-template-columns:1fr;} body{margin:10px;} .stranka{padding:16px;}}"
        "@page{size:A4 portrait;margin:12mm;}"
        "@media print{body{background:#fff;margin:0;} .stranka{box-shadow:none;padding:0;max-width:none;}"
        ".tisk{display:none !important;} table{break-inside:auto;} tr{break-inside:avoid;}"
        "thead{display:table-header-group;} h2{break-after:avoid;}}"
        "</style>"
    )
    parts.append("</head>")
    parts.append("<body>")
    parts.append('<div class="stranka">')
    parts.append('<div class="tisk"><button class="tlacitko-tisk" onclick="window.print()">'
                 'Vytisknout / uložit jako PDF</button></div>')
    parts.append("<h1>Rozpis služeb – %s</h1>" % esc(project.name))
    parts.append('<p class="podnadpis">%s · %s</p>' % (esc(schedule.name), esc(schedule.period_text)))
    parts.append('<div class="info">')
    parts.append("<p><strong>Období:</strong> %s</p>" % esc(schedule.period_text))
    parts.append("<p><strong>Vytvořeno:</strong> %s</p>" % esc(schedule.created_at.strftime("%d.%m.%Y %H:%M")))
    parts.append("<p><strong>Rozpis č.:</strong> %d (%s)</p>" % (schedule.id, esc(schedule.source)))
    parts.append("<p><strong>Skóre preferencí:</strong> %d</p>" % schedule.score)
    state_class = "stav-ok" if schedule.is_valid else "stav-chyba"
    parts.append('<p><strong>Stav:</strong> <span class="%s">%s</span></p>' % (state_class, esc(state_text_value)))
    parts.append("</div>")
    if schedule.notes:
        parts.append('<div class="upozorneni upozorneni-chyba"><strong>Důležité upozornění:</strong><ul>')
        for note in schedule.notes:
            parts.append("<li>%s</li>" % esc(note))
        parts.append("</ul></div>")
    other_problems = [problem for problem in schedule.problems if problem not in schedule.notes]
    if other_problems:
        parts.append('<div class="upozorneni"><strong>Upozornění k rozpisu:</strong><ul>')
        for problem in other_problems:
            parts.append("<li>%s</li>" % esc(problem))
        parts.append("</ul></div>")
    parts.append("<h2>Rozpis podle dnů</h2>")
    parts.append("<table>")
    parts.append("<thead><tr><th>Den</th><th>Datum</th><th>Den v týdnu</th>"
                 "<th>Denní služba</th><th>Noční služba</th></tr></thead>")
    parts.append("<tbody>")
    for day in range(schedule.day_count):
        date_value = _date_value(schedule, day)
        cells = []
        for shift in (DAY, NIGHT):
            index = 2 * day + shift
            name_list, required, missing, _ = _cell_values(project, schedule, index)
            class_name = "denni" if shift == DAY else "nocni"
            if missing > 0 or (required > 0 and not name_list):
                class_name += " cell-chybi"
            content = []
            ids = schedule.teams[index]
            if ids:
                for doctor_id in ids:
                    doctor = project.find_doctor(doctor_id)
                    if doctor is None:
                        content.append('<div class="osoba chybi">Neznámý lékař #%s</div>' % doctor_id)
                    else:
                        contacts = []
                        if doctor.phone:
                            contacts.append("tel. " + doctor.phone)
                        if doctor.email:
                            contacts.append(doctor.email)
                        contact = ""
                        if contacts:
                            contact = '<span class="kontakt">%s</span>' % esc(" · ".join(contacts))
                        content.append('<div class="osoba">%s%s</div>' % (esc(doctor.name), contact))
            elif required == 0:
                content.append('<div class="osoba">–</div>')
            if missing > 0:
                content.append('<div class="chybi">CHYBÍ – chybí %d</div>' % missing)
            cells.append('<td class="%s">%s</td>' % (class_name, "".join(content)))
        parts.append("<tr><td class=\"den\">%d</td><td class=\"datum\">%s</td><td>%s</td>%s%s</tr>" % (
            day + 1, date_value.strftime("%d.%m.%Y"), esc(DAY_NAMES[date_value.weekday()]), cells[0], cells[1]))
    parts.append("</tbody></table>")
    parts.append("<h2>Počet hodin</h2>")
    full_weeks = schedule.day_count // 7
    has_rest = schedule.day_count % 7 > 0
    hours_header = "<tr><th>Lékař</th><th>Minimum/týden</th><th>Maximum/týden</th>"
    for week_index in range(full_weeks):
        hours_header += "<th>%d. týden</th>" % (week_index + 1)
    if has_rest:
        hours_header += "<th>Zbylé dny</th>"
    hours_header += "<th>Denní celkem</th><th>Noční celkem</th><th>Celkem hodin</th></tr>"
    parts.append("<table><thead>" + hours_header + "</thead><tbody>")
    for doctor, weeks, rest_hours, day_hours, night_hours, total_hours in schedule_hours(project, schedule):
        min_hours = doctor.min_hours
        cells = []
        cells.append("<td>%s</td>" % esc(doctor.name))
        cells.append("<td>%s</td>" % ("%d h" % min_hours if min_hours else "bez minima"))
        cells.append("<td>%s</td>" % doctor.max_hours_text)
        for hours in weeks:
            class_name = ""
            if (min_hours and hours < min_hours) or (doctor.max_hours is not None and hours > doctor.max_hours):
                class_name = ' class="cell-chybi"'
            cells.append("<td%s>%d h</td>" % (class_name, hours))
        if has_rest:
            cells.append("<td>%d h</td>" % rest_hours)
        cells.append("<td>%d h</td><td>%d h</td><td><strong>%d h</strong></td>" % (
            day_hours, night_hours, total_hours))
        parts.append("<tr>" + "".join(cells) + "</tr>")
    parts.append("</tbody></table>")
    parts.append("<h2>Lékaři a kontakty</h2>")
    parts.append("<table><thead><tr><th>Lékař</th><th>Telefon</th><th>E-mail</th>"
                 "<th>Kvalifikace</th></tr></thead><tbody>")
    for doctor_id in schedule.selected_ids:
        doctor = project.find_doctor(doctor_id)
        if doctor is None:
            continue
        parts.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            esc(doctor.name), esc(doctor.phone_text), esc(doctor.email_text),
            esc(doctor.quals_text)))
    parts.append("</tbody></table>")
    parts.append('<p class="paticka">Vygenerováno %s · Plánování služeb lékařů · '
                 'tlačítkem „Vytisknout / uložit jako PDF“ lze rozpis uložit jako PDF a poslat lékařům.</p>'
                 % esc(export_time.strftime("%d.%m.%Y %H:%M:%S")))
    parts.append("</div>")
    parts.append("</body></html>")
    return "\n".join(parts)
def write_html(path_value, project, schedule):
    with open(path_value, "w", encoding="utf-8", newline="\n") as file_name:
        file_name.write(_html_page(project, schedule, datetime.now()))
    return path_value
def _calendar_config(project, schedule):
    k = Config("Projekt: %s" % project.name, schedule.start, schedule.day_count)
    k.doctor_list = [d.name for d in project.doctors]
    index_by_id = {d.id: i for i, d in enumerate(project.doctors)}
    teams = []
    for team in schedule.teams:
        teams.append(tuple(index_by_id[i] for i in team if i in index_by_id))
    return k, tuple(teams)
def run_name(project, schedule):
    end = schedule.start + timedelta(days=schedule.day_count - 1)
    return "%s_%s_%s" % (
        safe_filename(project.name, "projekt"),
        schedule.start.strftime("%Y-%m-%d"),
        end.strftime("%Y-%m-%d"),
    )
def _unique_directory(outputs_dir, base_name):
    make_dir(outputs_dir)
    name = base_name
    number = 2
    while os.path.exists(os.path.join(outputs_dir, name)):
        name = "%s_%d" % (base_name, number)
        number += 1
    directory = os.path.join(outputs_dir, name)
    make_dir(directory)
    return name, directory
def export_schedules(project, schedules, outputs_dir, with_calendars=True, source_path=None):
    if not schedules:
        raise ValueError("Není co exportovat.")
    best = schedules[0]
    name, directory = _unique_directory(outputs_dir, run_name(project, best))
    html_path = os.path.join(directory, name + ".html")
    write_html(html_path, project, best)
    other_files = []
    for index, schedule in enumerate(schedules[1:], start=2):
        other_path = os.path.join(directory, "%s_%d.html" % (name, index))
        write_html(other_path, project, schedule)
        other_files.append(other_path)
    json_path = None
    if source_path:
        json_path = os.path.join(directory, name + ".json")
        shutil.copy2(source_path, json_path)
    calendars = []
    if with_calendars and project.doctors:
        k, teams = _calendar_config(project, best)
        calendars = write_calendars(
            k, teams, directory, number=best.id,
            run_id="project-schedule-%d" % best.id, prefix=name,
        )
    return {
        "directory": directory,
        "name": name,
        "html": html_path,
        "json": json_path,
        "others": other_files,
        "calendars": calendars,
    }
def export_schedule(project, schedule, outputs_dir, with_calendars=True, source_path=None):
    return export_schedules(
        project, [schedule], outputs_dir,
        with_calendars=with_calendars, source_path=source_path,
    )
def open_in_browser(path_value):
    absolute = os.path.abspath(path_value)
    if os.name == "nt":
        address = "file:///" + absolute.replace("\\", "/")
    else:
        address = "file://" + absolute
    try:
        return webbrowser.open(address)
    except Exception:
        return False
