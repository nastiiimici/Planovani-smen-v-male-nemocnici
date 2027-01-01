# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import os
import queue
import sys
import threading
import time
from src.configuration import SHIFT_HOURS, normalize_text
from src.controller import Controller, PROJECT_ROOT
from src.input_loader import load_input_file
from src.project import period_text, days_text
from src.solver import no_solution_reason
from src.validation import diagnose
from src.schedule_export import schedule_table, export_schedules, open_in_browser
def _normalize_key(text):
    return normalize_text((text or "").strip()).lower()
def _input_thread(input_queue):
    while True:
        try:
            line = input()
        except (EOFError, KeyboardInterrupt):
            input_queue.put(None)
            return
        input_queue.put(line)
def _read_command(input_queue):
    while True:
        try:
            line = input_queue.get(timeout=0.2)
        except queue.Empty:
            continue
        if line is None:
            return "k"
        return _normalize_key(line)
def wait_run(controller, input_queue, time_limit=None):
    print("> ", end="", flush=True)
    active_time = 0.0
    last_time = time.time()
    input_closed = False
    while controller.state in ("BEZI", "PAUZA"):
        now = time.time()
        if controller.state == "BEZI":
            active_time += now - last_time
        last_time = now
        if (time_limit is not None and controller.state == "BEZI"
                and active_time >= time_limit):
            controller.check_run()
            if (controller.state in ("BEZI", "PAUZA")
                    and controller.run is not None and not controller.run.stored):
                controller.stop_active(note="casovy limit pokusu", reason="TIMEOUT")
                print("\nČasový limit pro tento způsob rozdělení vypršel – zkouším další možnost…")
                return "timeout"
        if input_closed:
            controller.check_run()
            time.sleep(0.05)
            continue
        try:
            line = input_queue.get(timeout=0.1)
        except queue.Empty:
            controller.check_run()
            continue
        controller.check_run()
        if line is None:
            input_closed = True
            continue
        command = _normalize_key(line)
        if command in ("s", "stav"):
            print(controller.status_text())
        elif command in ("p", "pauza"):
            print(controller.pause_event())
        elif command in ("o", "pokracuj", "resume"):
            print(controller.resume())
        elif command in ("r", "restart"):
            print(controller.restart())
        elif command in ("x", "prerusit", "zrusit", "stop"):
            controller.stop_active(note="uzivatel prerusil", reason="PRERUSENO")
            print("Generování přerušeno. Vracím se do hlavního menu.")
            return "stopped"
        elif command in ("k", "konec", "exit", "quit"):
            controller.shutdown()
            print("Konec aplikace.")
            return "exit"
        elif not command:
            pass
        else:
            print("Běží generování. Příkazy: s = stav, p = pauza, o = pokračuj, r = restart, "
                  "x = přerušit a vrátit se do menu, k = konec aplikace.")
        if controller.state in ("BEZI", "PAUZA"):
            print("> ", end="", flush=True)
    print("")
    return "done"
def mode_text(mode):
    if mode[0] == "LIMIT":
        return "LIMIT %d" % mode[1]
    if mode[0] == "TIMEOUT":
        return "TIMEOUT %s s" % mode[1]
    return "BEZ OMEZENÍ"
def generation_info(project, settings):
    start = settings["start"]
    day_count = settings["day_count"]
    selected = project.selected_doctors(settings["selected_ids"])
    full_weeks = day_count // 7
    print("\nPřipravuji rozpis:")
    print("  Období: %s (%s)" % (period_text(start, day_count), days_text(day_count)))
    print("  Lékaři (%d): %s" % (len(selected), ", ".join(d.name for d in selected)))
    print("  Obsazení: denní všední %d / víkend %d | noční všední %d / víkend %d" % (
        project.staffing["DENNI"]["vsedni"], project.staffing["DENNI"]["vikend"],
        project.staffing["NOCNI"]["vsedni"], project.staffing["NOCNI"]["vikend"]))
    print("  Pravidla: max. %d služba na den, po noční %s, procesy: %d" % (
        project.max_per_day, "zákaz denní" if project.after_night else "bez omezení",
        project.processes))
    print("  Režim: %s | spravedlivé rozdělení: %s" % (
        mode_text(settings["mode"]), "ANO" if settings["fair"] else "NE"))
    if full_weeks > 0:
        print("  Úvazek (plné týdny: %d):" % full_weeks)
        for doctor in selected:
            print("    - %s: %s" % (doctor.name, project.doctor_workload_text(doctor)))
    else:
        print("  Úvazek: období nemá plný 7denní týden, týdenní min/max se nepoužije.")
    return selected
def build_configs(project, settings):
    start = settings["start"]
    day_count = settings["day_count"]
    selected_ids = settings["selected_ids"]
    if settings["fair"]:
        return project.build_attempts(
            start, day_count, selected_ids, processes=project.processes)
    if day_count // 7 > 0:
        selected = project.selected_doctors(selected_ids)
        caps = [
            doctor.max_hours // SHIFT_HOURS if doctor.max_hours is not None else None
            for doctor in selected
        ]
        if all(cap is not None for cap in caps) and sum(caps) < project.week_shift_total(start):
            return []
    return [(project.build_config(
        start, day_count, selected_ids, processes=project.processes), None)]
def generate_schedule(project, settings, controller, input_queue):
    start = settings["start"]
    day_count = settings["day_count"]
    selected_ids = settings["selected_ids"]
    mode = settings["mode"]
    try:
        selected = generation_info(project, settings)
        attempts = build_configs(project, settings)
    except ValueError as error:
        print("CHYBA: %s" % error)
        return "none", [], 0
    if not attempts:
        week_shifts = project.week_shift_total(start)
        caps = [d.max_hours // SHIFT_HOURS for d in selected if d.max_hours is not None]
        print("\nRozpis nejde sestavit: v plném týdnu je potřeba %d směn (%d h), "
              "ale součet maxim všech lékařů je jen %d směn (%d h)." % (
                  week_shifts, week_shifts * SHIFT_HOURS, sum(caps), sum(caps) * SHIFT_HOURS))
        print("Zvyš maximum_hodin_tydne některého lékaře v JSONu nebo sniž obsazení směn.")
        return "none", [], 0
    stored = []
    found_total = 0
    chosen_warning = None
    last_config = None
    timed_out = False
    for index, (config, warning) in enumerate(attempts):
        config.source = "Projekt: %s | %s" % (project.name, period_text(start, day_count))
        config.settings = {"rezim": mode, "procesy": project.processes}
        if settings.get("max_store") is not None:
            config.settings["max_ulozit"] = settings["max_store"]
        last_config = config
        if index > 0:
            print("\nZkouším další způsob rozdělení (%d/%d)…" % (index + 1, len(attempts)))
        controller.prepare_run(config)
        print("\nSpouštím generování… (může to chvíli trvat)")
        answer = controller.start_run()
        if answer and index == 0:
            print(answer)
        outcome = "done"
        if controller.state in ("BEZI", "PAUZA"):
            print("Během generování můžeš psát: s = stav, p = pauza, o = pokračuj, r = restart, "
                  "x = přerušit a vrátit se do menu, k = konec aplikace.")
            attempt_limit = None
            if settings["fair"] and len(attempts) > 1 and mode[0] != "TIMEOUT":
                attempt_limit = 3.0 if index == 0 else 8.0
            outcome = wait_run(controller, input_queue, attempt_limit)
        if outcome == "exit":
            return "exit", [], 0
        if outcome == "stopped":
            return "stopped", [], 0
        if outcome == "timeout":
            timed_out = True
            continue
        if controller.run is None:
            continue
        found_total = controller.run.found_total
        stored = list(controller.run.stored)
        if stored:
            chosen_warning = warning
            break
    if not stored:
        print("\nŽádný úplný rozpis se nepodařilo najít ani se spravedlivým rozdělením.")
        if timed_out:
            print("  - Některé pokusy byly ukončeny po časovém limitu.")
        reason = no_solution_reason(last_config) if last_config is not None else None
        if reason:
            print("Důvod: %s" % reason)
        elif last_config is not None:
            print("Kde chybí lékaři nebo co brání rozpisu:")
            for line in diagnose(last_config):
                print("  - " + line)
        return "none", [], 0
    stored.sort(key=lambda item: item[1], reverse=True)
    project.schedules = []
    project.next_schedule_id = 1
    schedules = []
    for team_indexes, score in stored:
        try:
            schedule = project.add_result(
                start, day_count, selected_ids, team_indexes, score=score,
                source="vygenerováno", notes=[chosen_warning] if chosen_warning else None)
        except ValueError as error:
            print("CHYBA: %s" % error)
            return "none", [], 0
        schedules.append(schedule)
    best = schedules[0]
    print("\nNalezeno celkem %d řešení, uloženo %d." % (found_total, len(schedules)))
    if len(schedules) > 1:
        print("Nejlepší řešení (skóre %d) je vypsáno níže; ostatní uložená řešení se uloží do výstupu."
              % best.score)
    if chosen_warning:
        print("DŮLEŽITÉ UPOZORNĚNÍ: %s" % chosen_warning)
    print("")
    print(schedule_table(project, best))
    if not best.is_valid:
        print("Upozornění nejlepšího řešení:")
        for problem in best.problems:
            print("  - " + problem)
    return "ok", schedules, found_total
def save_outputs(project, schedules, settings, outputs_dir, source_path=None):
    result = export_schedules(
        project, schedules, outputs_dir,
        with_calendars=settings["ics"], source_path=source_path,
    )
    print("\nVýstup a záloha uloženy do složky: %s" % result["directory"])
    print("HTML nejlepšího řešení: %s" % result["html"])
    if result["json"]:
        print("Záloha JSONu: %s" % result["json"])
    if result["others"]:
        files = result["others"]
        if len(files) <= 10:
            print("Další uložená řešení (%d):" % len(files))
            for path_value in files:
                print("  %s" % path_value)
        else:
            print("Další uložená řešení: %d souborů ve stejné složce." % len(files))
    if result["calendars"]:
        print("Kalendáře .ics nejlepšího řešení (%d):" % len(result["calendars"]))
        for path_value in result["calendars"]:
            print("  %s" % path_value)
    if settings["open_html"]:
        if not open_in_browser(result["html"]):
            print("HTML se nepodařilo automaticky otevřít. Otevři ho ručně: %s" % result["html"])
    return result
def load_project(path_value):
    try:
        return load_input_file(path_value)
    except ValueError as error:
        print("CHYBA: %s" % error)
        return None, None
def print_menu(path_value, project, settings):
    print("")
    print("-" * 72)
    print(" HLAVNÍ MENU   |   Soubor: %s" % path_value)
    if project is not None:
        print("   Projekt: %s | lékařů: %d | období: %s (%s)" % (
            project.name, len(project.doctors),
            period_text(settings["start"], settings["day_count"]),
            days_text(settings["day_count"])))
        print("   Režim: %s | spravedlivé rozdělení: %s | procesy: %d" % (
            mode_text(settings["mode"]), "ANO" if settings["fair"] else "NE",
            project.processes))
    else:
        print("   Projekt není načtený – oprav JSON a zvol N.")
    print("-" * 72)
    print("  [G] spustit generování")
    print("  [N] znovu načíst JSON")
    print("  [K] konec")
def run_project(path_value, logs_dir=None, outputs_dir=None, input_queue=None):
    print("=" * 72)
    print(" PLÁNOVÁNÍ SLUŽEB LÉKAŘŮ – generování z JSONu")
    print("=" * 72)
    print("Soubor projektu: %s" % path_value)
    if logs_dir is None:
        logs_dir = os.path.join(PROJECT_ROOT, "logs")
    if outputs_dir is None:
        outputs_dir = os.path.join(PROJECT_ROOT, "vystupy")
    if input_queue is None:
        input_queue = queue.Queue()
        thread = threading.Thread(target=_input_thread, args=(input_queue,), daemon=True)
        thread.start()
    controller = Controller(logs_dir=logs_dir)
    project, settings = load_project(path_value)
    try:
        while True:
            print_menu(path_value, project, settings)
            command = _read_command(input_queue)
            if command in ("k", "konec", "exit", "quit"):
                print("Konec aplikace.")
                return 0
            if command in ("n", "nacti", "load"):
                print("Načítám JSON znovu…")
                project, settings = load_project(path_value)
                continue
            if command in ("g", "spustit", "start"):
                if project is None:
                    print("Projekt není načtený. Nejprve oprav JSON a zvol N.")
                    continue
                try:
                    status, schedules, found_total = generate_schedule(
                        project, settings, controller, input_queue)
                    if status == "exit":
                        return 0
                    if status == "ok":
                        save_outputs(project, schedules, settings, outputs_dir, path_value)
                except (ValueError, OSError) as error:
                    print("CHYBA: %s" % error)
                continue
            if not command:
                print("Zadej G (generovat), N (znovu načíst JSON) nebo K (konec).")
            else:
                print("Neznámá volba '%s'. Zadej G, N nebo K." % command)
    finally:
        controller.shutdown()
def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) > 1:
        print("Použití: python3 main.py [cesta/k/projektu.json]")
        return 2
    if argv:
        path_value = argv[0]
    else:
        path_value = os.path.join(PROJECT_ROOT, "data", "muj_projekt.json")
        example_path = os.path.join(PROJECT_ROOT, "ukazka_projektu.json")
        if not os.path.isfile(path_value) and os.path.isfile(example_path):
            path_value = example_path
            print("Výchozí data/muj_projekt.json neexistuje – používám ukazka_projektu.json.")
    return run_project(path_value)
if __name__ == "__main__":
    raise SystemExit(main())
