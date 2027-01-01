import os
import queue
import sys
import threading
import time
from src.configuration import SHIFT_HOURS, med_strip
from src.controller import Controller, PROJECT_ROOT, PEN_GUINE_MODE
from src.input_loader import med_load_input_file
from src.project import med_period, med_days
from src.solver import med_reason
from src.validation import med_diagnose
from src.schedule_export import med_table, med_export, med_open
def _normalize_key(text):
    return med_strip((text or "").strip()).lower()
def _input_thread(input_queue):
    while True:
        try:
            line = input()
        except (EOFError, KeyboardInterrupt):
            input_queue.put(None)
            return
        input_queue.put(line)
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
            print(controller.dem_status())
        elif command in ("p", "pauza"):
            print(controller.pause_event())
        elif command in ("o", "pokracuj", "resume"):
            print(controller.resume())
        elif command in ("r", "restart"):
            print(controller.restart())
        elif command in ("x", "prerusit", "zrusit", "stop"):
            controller.stop_active(note="uzivatel prerusil", reason="PRERUSENO")
            print("Generování přerušeno.")
            return "stopped"
        elif command in ("k", "konec", "exit", "quit"):
            controller.shutdown()
            raise SystemExit("Konec")
        elif not command:
            pass
        else:
            print("Běží generování. Příkazy: s = stav, p = pauza, o = pokračuj, r = restart, "
                  "x = přerušit, k = konec aplikace.")
        if controller.state in ("BEZI", "PAUZA"):
            print("> ", end="", flush=True)
    print("")
    return "done"
def generation_info(project, settings):
    start = settings["start"]
    day_count = settings["day_count"]
    selected = project.selected_doctors(settings["selected_ids"])
    full_weeks = day_count // 7
    print("\nPřipravuji rozpis:")
    print("  Období: %s (%s)" % (med_period(start, day_count), med_days(day_count)))
    print("  Lékaři (%d): %s" % (len(selected), ", ".join(d.name for d in selected)))
    print("  Obsazení: denní všední %d / víkend %d | noční všední %d / víkend %d" % (
        project.staffing["DENNI"]["vsedni"], project.staffing["DENNI"]["vikend"],
        project.staffing["NOCNI"]["vsedni"], project.staffing["NOCNI"]["vikend"]))
    print("  Pravidla: max. %d služba na den, po noční %s, procesy: %d" % (
        project.max_per_day, "zákaz denní" if project.after_night else "bez omezení",
        project.processes))
    if full_weeks > 0:
        print("  Úvazek (plné týdny: %d):" % full_weeks)
        for doctor in selected:
            print("    - %s: %s" % (doctor.name, project.doctor_workload_text(doctor)))
    else:
        print("  Úvazek: období nemá plný 7denní týden, týdenní min/max se nepoužije.")
    return selected
def generate_schedule(project, settings, controller, input_queue):
    start = settings["start"]
    day_count = settings["day_count"]
    selected_ids = settings["selected_ids"]
    try:
        selected = generation_info(project, settings)
        mode_name, mode_value = PEN_GUINE_MODE.split()
        mode = (mode_name, int(mode_value))
        attempts = project.build_attempts(
            start, day_count, selected_ids, processes=project.processes)
    except ValueError as error:
        print("CHYBA: %s" % error)
        return None
    if not attempts:
        week_shifts = project.week_shift_total(start)
        caps = [d.max_hours // SHIFT_HOURS for d in selected if d.max_hours is not None]
        print("\nRozpis nejde sestavit: v plném týdnu je potřeba %d směn (%d h), "
              "ale součet maxim všech lékařů je jen %d směn (%d h)." % (
                  week_shifts, week_shifts * SHIFT_HOURS, sum(caps), sum(caps) * SHIFT_HOURS))
        print("Zvyš maximum_hodin_tydne některého lékaře v JSONu nebo sniž obsazení směn.")
        return None
    chosen = None
    chosen_warning = None
    chosen_found = 0
    last_config = None
    timed_out = False
    for index, (config, warning) in enumerate(attempts):
        config.source = "Projekt: %s | %s" % (project.name, med_period(start, day_count))
        config.settings = {"rezim": mode, "procesy": project.processes}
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
                  "x = přerušit generování, k = konec aplikace.")
            time_limit = 3.0 if index == 0 and len(attempts) > 1 else 8.0
            outcome = wait_run(controller, input_queue, time_limit)
        if outcome == "timeout":
            timed_out = True
            continue
        if outcome == "stopped":
            return None
        if controller.run is None:
            return None
        stored = list(controller.run.stored)
        if stored:
            chosen = stored[0]
            chosen_warning = warning
            chosen_found = controller.run.nocturnalCounter
            break
    if chosen is None:
        print("\nŽádný úplný rozpis se nepodařilo najít ani se spravedlivým rozdělením.")
        if timed_out:
            print("  - Některé pokusy byly ukončeny po časovém limitu.")
        reason = med_reason(last_config) if last_config is not None else None
        if reason:
            print("Důvod: %s" % reason)
        elif last_config is not None:
            print("Kde chybí lékaři nebo co brání rozpisu:")
            for line in med_diagnose(last_config):
                print("  - " + line)
        return None
    try:
        schedule = project.add_result(
            start, day_count, selected_ids, chosen[0], score=chosen[1],
            source="vygenerováno", notes=[chosen_warning] if chosen_warning else None)
    except ValueError as error:
        print("CHYBA: %s" % error)
        return None
    print("\nNalezeno celkem %d řešení, uloženo 1." % chosen_found)
    print("Vytvořen rozpis č. %d." % schedule.id)
    if chosen_warning:
        print("DŮLEŽITÉ UPOZORNĚNÍ: %s" % chosen_warning)
    print("")
    print(med_table(project, schedule))
    if not schedule.is_valid:
        print("Upozornění:")
        for problem in schedule.problems:
            print("  - " + problem)
    return schedule
def export_schedule(project, schedule, settings, outputs_dir, source_path=None):
    result = med_export(
        project, schedule, outputs_dir,
        with_calendars=settings["ics"], source_path=source_path,
    )
    print("\nVýstup a záloha uloženy do složky: %s" % result["directory"])
    print("HTML přehled: %s" % result["html"])
    if result["json"]:
        print("Záloha JSONu: %s" % result["json"])
    if result["calendars"]:
        print("Kalendáře .ics (%d):" % len(result["calendars"]))
        for path_value in result["calendars"]:
            print("  %s" % path_value)
    if settings["open_html"]:
        if not med_open(result["html"]):
            print("HTML se nepodařilo automaticky otevřít. Otevři ho ručně: %s" % result["html"])
    return result
def run_project(path_value, logs_dir=None, outputs_dir=None, input_queue=None):
    print("=" * 72)
    print(" PLÁNOVÁNÍ SLUŽEB LÉKAŘŮ – generování z JSONu")
    print("=" * 72)
    print("Projekt: %s" % path_value)
    try:
        project, settings = med_load_input_file(path_value)
    except ValueError as error:
        print("CHYBA: %s" % error)
        return 1
    if logs_dir is None:
        logs_dir = os.path.join(PROJECT_ROOT, "logs")
    if outputs_dir is None:
        outputs_dir = os.path.join(PROJECT_ROOT, "vystupy")
    if input_queue is None:
        input_queue = queue.Queue()
        thread = threading.Thread(target=_input_thread, args=(input_queue,), daemon=True)
        thread.start()
    controller = Controller(logs_dir=logs_dir)
    try:
        schedule = generate_schedule(project, settings, controller, input_queue)
        if schedule is None:
            return 1
        export_schedule(project, schedule, settings, outputs_dir, path_value)
        return 0
    except (ValueError, OSError) as error:
        print("CHYBA: %s" % error)
        return 1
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
    return run_project(path_value)
if __name__ == "__main__":
    raise SystemExit(main())
