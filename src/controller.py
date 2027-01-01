"""Řídicí část aplikace: běh výpočtu, pracovní procesy, příkazy a výstupy.

Hlavní proces (ředitel) spravuje konfiguraci, nastavení režimu, fronty
úkolů a výsledků, pracovní procesy, časový limit a ukládání výsledků.
Pracovní procesy jsou v modulu worker.py.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import multiprocessing
import os
import queue
import time
from datetime import datetime

from .configuration import ConfigurationError, med_load_configuration, med_parse_mode, med_strip_diacritics, med_ensure_directory
from .solver import med_prepare_candidates, med_prepare_tasks, med_score_schedule
from .log_manager import LogManager, med_tail_lines_value
from .worker import med_worker_main
from .output import med_format_time, med_format_table, med_save_outputs, med_save_calendar

# Kořen projektu (složka, ve které je main.py). Díky tomu aplikace najde data,
# logy a výstupy i v případě, že ji spustíme z jiné pracovní složky (např. přímo
# soubor src/app.py v PyCharmu).
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Pracovní název režimu podle zadání (běžný uživatel hledá první platný rozpis).
PEN_GUINE_MODE = "LIMIT 1"


def med_number_text(value):
    """Vrátí číslo jako text s českou desetinnou čárkou."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).replace(".", ",")


def med_max_store_text(max_store):
    """Vrátí textový popis nastavení max_ulozit."""
    if max_store is None:
        return "všechny"
    return str(max_store)


def med_mode_description(settings):
    """Vrátí přehledný popis režimu a jeho parametru."""
    if settings.mode == "LIMIT":
        return "LIMIT %d" % settings.limit
    if settings.mode == "TIMEOUT":
        return "TIMEOUT %s s" % med_number_text(settings.timeout)
    return "BEZ OMEZENÍ (ukládat: %s)" % med_max_store_text(settings.max_store)


def med_effective_store_text(settings):
    """Jak se v daném režimu chová ukládání řešení."""
    if settings.mode == "LIMIT":
        return "podle limitu (max. %d)" % settings.limit
    return med_max_store_text(settings.max_store)


class RunSettings:
    """Nastavení běhu: režim, počet procesů a maximální počet uložených řešení."""

    def __init__(self, mode="BEZ", limit=None, timeout=None, processes=None, max_store=None):
        self.mode = mode
        self.limit = limit
        self.timeout = timeout
        if processes is None:
            processes = 2
        self.processes = processes
        self.max_store = max_store

    def copy_items(self):
        return RunSettings(self.mode, self.limit, self.timeout, self.processes, self.max_store)


def med_settings_from_configuration(configuration):
    """Vytvoří nastavení běhu z výchozích hodnot a řádků v konfiguraci."""
    settings = RunSettings()
    data_values = configuration.settings
    if "rezim" in data_values:
        mode, value = data_values["rezim"]
        settings.mode = mode
        if mode == "LIMIT":
            settings.limit = value
            settings.timeout = None
        elif mode == "TIMEOUT":
            settings.timeout = value
            settings.limit = None
        else:
            settings.limit = None
            settings.timeout = None
    if "procesy" in data_values:
        settings.processes = data_values["procesy"]
    if "max_ulozit" in data_values:
        settings.max_store = data_values["max_ulozit"]
    return settings


class Run:
    """Data jednoho běhu výpočtu (od startu po dokončení)."""

    def __init__(self, run_id, log_dir, configuration_path, settings):
        self.run_id = run_id
        self.log_dir = log_dir
        self.configuration_path = configuration_path
        self.settings = settings.copy_items()
        self.start = None
        self.end = None
        self.time_value = None
        self.end_limit = None
        self.processes = []
        self.pids = {}
        self.tasks = None
        self.result_values = None
        self.pause_event = None
        self.end_event = None
        self.slot = None
        self.log = None
        self.total_tasks = 0
        self.tasks_done = 0
        self.worker_states = {}
        self.stored = []
        self.found_total = 0
        self.number_of_tasks = {}
        self.reason = None
        self.reason_text = ""
        self.note = ""
        self.med_reason_no_solution = None
        self.store_limit_announced = False
        self.limit_reached = False
        self.timer_expired = False
        self.error_text = None
        self.stopping_since = None
        self.done = False
        self.terminated = False
        self.disconnected = False

    @property
    def nocturnalCounter(self):
        """Požadovaný název počítadla nalezených rozpisů (vrací found_total)."""
        return self.found_total


class Controller:
    """Řídí celý životní cyklus aplikace a výpočtu."""

    def __init__(self, logs_dir=None, outputs_dir=None, printer=None):
        self.logs_dir = logs_dir if logs_dir is not None else os.path.join(PROJECT_ROOT, "logs")
        self.outputs_dir = outputs_dir if outputs_dir is not None else os.path.join(PROJECT_ROOT, "outputs")
        self.printer = printer if printer is not None else print
        self.configuration = None
        self.settings = RunSettings()
        self.state = "BEZ_KONFIGURACE"
        self.run = None
        self.last_log_dir = None

    # ------------------------------------------------------------------
    # Načítání konfigurace
    # ------------------------------------------------------------------

    def _find_file(self, path_value):
        path_value = path_value.strip().strip('"').strip("'")
        if not path_value:
            return None
        candidates = [
            path_value,
            os.path.join("data", path_value),
            os.path.join(PROJECT_ROOT, path_value),
            os.path.join(PROJECT_ROOT, "data", path_value),
        ]
        if not path_value.lower().endswith(".txt"):
            candidates.extend([
                path_value + ".txt",
                os.path.join("data", path_value + ".txt"),
                os.path.join(PROJECT_ROOT, path_value + ".txt"),
                os.path.join(PROJECT_ROOT, "data", path_value + ".txt"),
            ])
        for candidate in candidates:
            if os.path.isfile(candidate):
                return candidate
        return None

    def available_configurations(self, folder=None):
        """Vrátí seřazený seznam konfiguračních souborů ve složce data."""
        if folder is None:
            folder = os.path.join(PROJECT_ROOT, "data")
        if not os.path.isdir(folder):
            return []
        return sorted(
            os.path.join(folder, name)
            for name in os.listdir(folder)
            if name.lower().endswith(".txt") and os.path.isfile(os.path.join(folder, name))
        )

    def load_action(self, path_value):
        """Načte konfiguraci. Při chybě nechá běžící výpočet běžet dál."""
        real_path = self._find_file(path_value)
        if real_path is None:
            return "CHYBA: Soubor '%s' neexistuje. Dostupné soubory najdeš příkazem 'data'." % path_value.strip()
        try:
            new_value_f = med_load_configuration(real_path)
            if new_value_f.candidates is None:
                med_prepare_candidates(new_value_f)
        except ConfigurationError as error:
            return "CHYBA v konfiguraci:\n%s" % error
        except Exception as error:
            return "CHYBA při přípravě konfigurace: %s" % error

        note = ""
        if self.state in ("BEZI", "PAUZA"):
            self.stop_active(note="nacteni nove konfigurace", reason="PRERUSENO")
            note = "Předchozí běžící výpočet byl zastaven.\n"

        self.configuration = new_value_f
        self.settings = med_settings_from_configuration(new_value_f)
        self.run = None
        self.state = "PRIPRAVENO"
        lines = ["[OK] Načtena konfigurace: %s" % real_path]
        lines.extend(new_value_f.description())
        lines.append("Nastavení běhu: %s | procesy: %d | max. uložit: %s" % (
            med_mode_description(self.settings), self.settings.processes,
            med_effective_store_text(self.settings),
        ))
        lines.append("Připraveno. Napiš 'start' pro spuštění výpočtu (nebo 'napoveda').")
        return note + "\n".join(lines)

    def prepare_run(self, configuration):
        """Připraví výpočet z již hotového objektu Configuration.

        Používá ho interaktivní aplikace, která sestaví Konfiguraci z lékařů,
        dostupností a pravidel projektu (bez načítání textového souboru).
        """
        if self.state in ("BEZI", "PAUZA"):
            self.stop_active(note="nova konfigurace", reason="PRERUSENO")
        self.configuration = configuration
        self.settings = med_settings_from_configuration(configuration)
        self.run = None
        self.state = "PRIPRAVENO"
        return self.settings

    # ------------------------------------------------------------------
    # Spuštění a průběh výpočtu
    # ------------------------------------------------------------------

    def _create_run_id(self):
        base_config = datetime.now().strftime("%Y%m%d-%H%M%S")
        candidate = base_config
        number = 2
        while os.path.exists(os.path.join(self.logs_dir, "run-" + candidate)):
            candidate = "%s-%d" % (base_config, number)
            number += 1
        return candidate

    def _receive_initial_solutions(self, run, schedule, score):
        """Zpracuje řešení nalezené ještě při dělení úkolů (před spuštěním procesů)."""
        settings = run.settings
        if settings.mode == "LIMIT" and run.found_total >= settings.limit:
            return
        if settings.mode == "LIMIT":
            save_action_ulozit = True
        else:
            save_action_ulozit = settings.max_store is None or len(run.stored) < settings.max_store
        if save_action_ulozit:
            run.stored.append((schedule, score))
        elif not run.store_limit_announced:
            run.store_limit_announced = True
            if run.log is not None:
                run.log.write_entry(
                    "LIMIT_ULOZENI",
                    "dalsi reseni se pocitaji, ale neukladaji (max_ulozit=%s)" % settings.max_store,
                )
        run.found_total += 1
        if settings.mode == "LIMIT" and run.found_total >= settings.limit:
            run.limit_reached = True
            if run.log is not None:
                run.log.write_entry("LIMIT_DOSAZEN", "nalezeno %d reseni" % run.found_total)

    def _receive_batch(self, run, worker_id, task_id, batch, total_in_task):
        """Zpracuje dávku řešení od pracovního procesu.

        celkem_v_ulaze je kumulativní počet řešení nalezených v této úloze
        (včetně těch, která se už neposílají kvůli naplněnému max_ulozit).
        """
        if not isinstance(batch, list):
            batch = []
        if not isinstance(total_in_task, int) or total_in_task < 0:
            return
        settings = run.settings

        if settings.mode == "LIMIT":
            if run.limit_reached:
                return
            for item in batch:
                if run.limit_reached:
                    break
                if not isinstance(item, (tuple, list)) or len(item) != 2:
                    continue
                if len(run.stored) >= settings.limit:
                    break
                schedule, score = item
                run.stored.append((schedule, score))
                run.found_total += 1
                if worker_id in run.worker_states:
                    run.worker_states[worker_id]["nalezeno"] += 1
                if run.found_total >= settings.limit:
                    run.limit_reached = True
                    if run.end_event is not None:
                        run.end_event.set()
                        run.pause_event.clear()
                        if run.stopping_since is None:
                            run.stopping_since = time.time()
                    if run.slot is not None:
                        run.slot.value = 0
                    if run.log is not None:
                        run.log.write_entry(
                            "LIMIT_DOSAZEN",
                            "nalezeno %d reseni, zastavuji pracovniky" % run.found_total,
                        )
            return

        # Režim BEZ OMEZENÍ: všechny nalezené řešení počítáme podle kumulativních počtů.
        old_value = run.number_of_tasks.get(task_id, 0)
        if total_in_task > old_value:
            difference = total_in_task - old_value
            run.number_of_tasks[task_id] = total_in_task
            run.found_total += difference
            if worker_id in run.worker_states:
                run.worker_states[worker_id]["nalezeno"] += difference

        store_limit = settings.max_store
        for item in batch:
            if store_limit is not None and len(run.stored) >= store_limit:
                break
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                continue
            schedule, score = item
            run.stored.append((schedule, score))

        if (store_limit is not None and len(run.stored) >= store_limit
                and run.found_total > len(run.stored)
                and not run.store_limit_announced):
            run.store_limit_announced = True
            if run.log is not None:
                run.log.write_entry(
                    "LIMIT_ULOZENI",
                    "dalsi reseni se pocitaji, ale neukladaji (max_ulozit=%s)" % store_limit,
                )
        if run.slot is not None:
            if store_limit is None:
                value = -1
            else:
                value = max(0, store_limit - len(run.stored))
            run.slot.value = value

    def _process_message(self, run, message):
        """Zpracuje jednu zprávu z fronty výsledků."""
        if not isinstance(message, tuple) or not message:
            return
        type_value = message[0]
        if type_value == "davka" and len(message) == 5:
            _, worker_id, task_id, batch, total_in_task = message
            self._receive_batch(run, worker_id, task_id, batch, total_in_task)
        elif type_value == "stav" and len(message) == 3 and isinstance(message[2], dict):
            worker_id = message[1]
            data_values = message[2]
            old_value = run.worker_states.get(worker_id, {
                "stav": "startuje", "uloha": None, "uzly": 0, "nalezeno": 0,
            })
            new_state = data_values.get("stav", old_value["stav"])
            if old_value["stav"] == "chyba" and new_state == "hotovo":
                new_state = "chyba"
            run.worker_states[worker_id] = {
                "stav": new_state,
                "uloha": data_values.get("uloha", None),
                "uzly": data_values.get("uzly", old_value.get("uzly", 0)),
                # Počet řešení bereme z hlavního procesu (přijatá řešení),
                # aby čísla v tabulce souhlasila s celkovým počtem.
                "nalezeno": old_value.get("nalezeno", 0),
            }
        elif type_value == "uloha_hotova" and len(message) == 3:
            _, worker_id, task_id = message
            run.tasks_done += 1
            if run.log is not None:
                run.log.write_entry(
                    "ULOHA_HOTOVA",
                    "pracovnik %d dokoncil ulohu %d (%d/%d)" % (
                        worker_id, task_id, run.tasks_done, run.total_tasks
                    ),
                )
        elif type_value == "chyba" and len(message) == 3:
            _, worker_id, text = message
            run.error_text = str(text)
            if worker_id in run.worker_states:
                run.worker_states[worker_id]["stav"] = "chyba"
            if run.log is not None:
                run.log.write_entry("CHYBA", "pracovnik %d: %s" % (worker_id, text))
            if run.end_event is not None:
                run.end_event.set()
                run.pause_event.clear()
                if run.stopping_since is None:
                    run.stopping_since = time.time()

    def _select_message(self, run):
        """Vytáhne z fronty všechny aktuálně dostupné zprávy."""
        if run.result_values is None:
            return
        while True:
            try:
                message = run.result_values.get_nowait()
            except queue.Empty:
                break
            except (EOFError, OSError, ValueError):
                break
            self._process_message(run, message)

    def _stop_processes(self, run, time_value=1.5):
        """Zastaví pracovní procesy: nejdřív slušně, po timeoutu tvrdě."""
        if run.end_event is not None:
            run.end_event.set()
        if run.pause_event is not None:
            run.pause_event.clear()
        start = time.time()
        while True:
            self._select_message(run)
            live = [p for p in run.processes if p.is_alive()]
            if not live:
                break
            if time.time() - start > time_value:
                for p in live:
                    try:
                        p.terminate()
                    except Exception:
                        pass
                for p in live:
                    try:
                        p.join(timeout=0.5)
                    except Exception:
                        pass
                for p in live:
                    if p.is_alive():
                        try:
                            p.kill()
                        except Exception:
                            pass
                break
            time.sleep(0.02)
        for p in run.processes:
            try:
                p.join(timeout=0.5)
            except Exception:
                pass
        self._select_message(run)

    def _close_queues(self, run):
        """Uzavře fronty po skončení nebo zastavení běhu."""
        if run.disconnected:
            return
        run.disconnected = True
        if run.tasks is not None:
            try:
                run.tasks.cancel_join_thread()
            except Exception:
                pass
            try:
                run.tasks.close()
            except Exception:
                pass
            run.tasks = None
        if run.result_values is not None:
            try:
                run.result_values.close()
            except Exception:
                pass
            try:
                run.result_values.join_thread()
            except Exception:
                pass
            run.result_values = None

    def _check_exit_codes(self, run):
        """Zkontroluje, zda některý pracovní proces nespadl bez zprávy o chybě."""
        if run.limit_reached or run.timer_expired or run.stopping_since is not None:
            return
        for order, process in enumerate(run.processes, start=1):
            if process.exitcode not in (0, None) and run.error_text is None:
                run.error_text = "Pracovní proces č. %d skončil s kódem %s." % (order, process.exitcode)
                if run.log is not None:
                    run.log.write_entry("CHYBA", run.error_text)

    def _determine_reason(self, run):
        if run.error_text is not None:
            return "CHYBA"
        if run.limit_reached:
            return "LIMIT"
        if run.timer_expired:
            return "TIMEOUT"
        if run.found_total == 0 and run.med_reason_no_solution:
            return "BEZ_RESENI"
        return "HOTOVO"

    def _reason_description(self, run, reason):
        if reason == "LIMIT":
            return "Dosažen limit %d nalezených řešení." % run.settings.limit
        if reason == "TIMEOUT":
            return "Vypršel časový limit %s s." % med_number_text(run.settings.timeout)
        if reason == "CHYBA":
            return "Výpočet byl ukončen kvůli chybě pracovního procesu."
        if reason == "BEZ_RESENI":
            return "Žádné přípustné řešení neexistuje."
        if reason == "PRERUSENO":
            return "Výpočet byl přerušen."
        return "Prohledány všechny větve hledání."

    def _close_run(self, run, reason):
        """Dokončí běh, zapíše log, uvolní prostředky a vrátí textový souhrn."""
        if run.end is None:
            run.end = time.time()
        run.time_value = max(0.0, run.end - run.start)
        self._close_queues(run)
        for worker_id, state in run.worker_states.items():
            if state["stav"] not in ("hotovo", "chyba"):
                state["stav"] = "hotovo"
            state["uloha"] = None
        reason_text = self._reason_description(run, reason)
        notes = []
        if reason == "BEZ_RESENI" and run.med_reason_no_solution:
            notes.append(run.med_reason_no_solution)
        if reason == "TIMEOUT":
            notes.append("Počítají se jen řešení nalezená do vypršení limitu (pauza se do času počítá).")
        if run.settings.mode == "BEZ" and run.settings.max_store is not None:
            if run.found_total > len(run.stored):
                notes.append(
                    "Uloženo bylo jen prvních %d řešení (max_ulozit=%s); ostatní byla spočítána, ale neuložena."
                    % (len(run.stored), med_max_store_text(run.settings.max_store))
                )
        if run.error_text:
            error_lines = [r for r in run.error_text.strip().splitlines() if r.strip()]
            short_text = error_lines[-1] if error_lines else run.error_text
            notes.append("Chyba: %s (podrobnosti jsou v logu)." % short_text[:300])
        if run.log is not None and run.log.error:
            notes.append("Pozor: zápis logu selhal: %s" % run.log.error)

        run.reason = reason
        run.reason_text = reason_text
        run.note = " ".join(notes)
        run.done = True
        self.state = "HOTOVO"
        self.last_log_dir = run.log_dir

        if run.log is not None:
            run.log.write_entry(
                "KONEC",
                "%s | nalezeno=%d | ulozeno=%d | cas=%s | poznámka=%s" % (
                    reason, run.found_total, len(run.stored), med_format_time(run.time_value), run.note
                ),
            )
            run.log.close()
            run.log = None
        return self._completion_text(run)

    def _completion_text(self, run):
        lines = ["HOTOVO – " + run.reason_text]
        lines.append("Nalezeno celkem: %d řešení, uloženo: %d, doba výpočtu: %s." % (
            run.found_total, len(run.stored), med_format_time(run.time_value or 0.0)
        ))
        if run.note:
            lines.append(run.note)
        lines.append("Logy běhu: %s" % run.log_dir)
        return "\n".join(lines)

    def start_run(self):
        """Vytvoří nový běh podle aktuální konfigurace a nastavení."""
        if self.configuration is None:
            return "Není načtená žádná konfigurace. Napiš např. 'nacti data/VO1.txt'."
        if self.configuration.candidates is None:
            med_prepare_candidates(self.configuration)

        run_id = self._create_run_id()
        log_dir = os.path.join(self.logs_dir, "run-" + run_id)
        try:
            med_ensure_directory(self.logs_dir)
            med_ensure_directory(log_dir)
        except OSError as error:
            return "CHYBA: Nepodařilo se vytvořit složku pro logy '%s': %s" % (log_dir, error)
        log = LogManager(os.path.join(log_dir, "main.log"), "main")
        if log.error:
            return "CHYBA: Nepodařilo se otevřít log '%s': %s" % (log.path_value, log.error)

        run = Run(run_id, log_dir, self.configuration.source, self.settings)
        run.log = log
        self.run = run
        log.write_entry(
            "START",
            "konfigurace=%s | rezim=%s | procesy=%d | max_ulozit=%s" % (
                run.configuration_path, med_mode_description(run.settings), run.settings.processes,
                med_max_store_text(run.settings.max_store)
            ),
        )

        target_tasks = max(8, run.settings.processes * 4)
        try:
            tasks, completed, no_solution_reason = med_prepare_tasks(self.configuration, target_tasks=target_tasks)
        except Exception as error:
            run.error_text = str(error)
            run.start = time.time()
            log.write_entry("CHYBA", run.error_text)
            return self._close_run(run, "CHYBA")

        run.total_tasks = len(tasks)
        run.med_reason_no_solution = no_solution_reason
        if no_solution_reason:
            log.write_entry("BEZ_RESENI", no_solution_reason)
        log.write_entry("ROZDELENI", "ukolu=%d hotovych=%d duvod=%s" % (
            len(tasks), len(completed), no_solution_reason or "-"
        ))

        run.start = time.time()
        if run.settings.mode == "TIMEOUT":
            run.end_limit = run.start + run.settings.timeout
        for schedule in completed:
            self._receive_initial_solutions(run, schedule, med_score_schedule(self.configuration, schedule))

        if not tasks or run.limit_reached:
            if run.limit_reached:
                reason = "LIMIT"
            elif run.found_total == 0 and no_solution_reason:
                reason = "BEZ_RESENI"
            else:
                reason = "HOTOVO"
            return self._close_run(run, reason)

        try:
            run.tasks = multiprocessing.Queue()
            run.result_values = multiprocessing.Queue()
            run.pause_event = multiprocessing.Event()
            run.end_event = multiprocessing.Event()
            if run.settings.mode == "LIMIT":
                initial_slot = max(0, run.settings.limit - len(run.stored))
            elif run.settings.max_store is None:
                initial_slot = -1
            else:
                initial_slot = max(0, run.settings.max_store - len(run.stored))
            run.slot = multiprocessing.Value("i", initial_slot)
        except Exception as error:
            run.error_text = str(error)
            log.write_entry("CHYBA", run.error_text)
            return self._close_run(run, "CHYBA")

        for order, prefix in enumerate(tasks, start=1):
            run.tasks.put((order, prefix))
        number_of_workers = min(run.settings.processes, len(tasks))
        for _ in range(number_of_workers):
            run.tasks.put(None)

        started = 0
        # Parallel Hippocrates Protocol – spuštění a synchronizace pracovních procesů.
        try:
            for i in range(1, number_of_workers + 1):
                process = multiprocessing.Process(
                    target=med_worker_main,
                    args=(
                        self.configuration, run.tasks, run.result_values, run.pause_event, run.end_event,
                        run.slot, run.log_dir, run.run_id, i,
                    ),
                    name="_stethoscope_worker_%d" % i,
                )
                process.start()
                run.processes.append(process)
                run.pids[i] = process.pid
                run.worker_states[i] = {"stav": "startuje", "uloha": None, "uzly": 0, "nalezeno": 0}
                started += 1
        except Exception as error:
            run.error_text = str(error)
            log.write_entry("CHYBA", run.error_text)
            self._stop_processes(run)
            return self._close_run(run, "CHYBA")

        self.state = "BEZI"
        log.write_entry(
            "SPUSTENI",
            "pracovniku=%d ukolu=%d hotovych=%d" % (started, len(tasks), len(completed)),
        )
        message = "Spuštěn výpočet: %d úkolů, %d pracovních procesů, režim %s." % (
            len(tasks), started, med_mode_description(run.settings)
        )
        if completed:
            message += " Při dělení úkolů se rovnou našlo %d řešení." % len(completed)
        message += "\nPříkazy během výpočtu: stav | pauza | pokracuj | restart | konec"
        return message

    def start(self):
        if self.configuration is None:
            return "Není načtená žádná konfigurace. Napiš např. 'nacti data/VO1.txt'."
        if self.state in ("BEZI", "PAUZA"):
            return "Výpočet už běží. Pro spuštění od začátku použij 'restart'."
        return self.start_run()

    def restart(self):
        if self.configuration is None:
            return "Není načtená žádná konfigurace. Napiš např. 'nacti data/VO1.txt'."
        was_active = self.state in ("BEZI", "PAUZA")
        if was_active:
            self.stop_active(note="restart", reason="PRERUSENO")
        text = self.start_run()
        if was_active:
            return "Restartuji výpočet...\n" + text
        return text

    def pause_event(self):
        if self.state == "BEZI" and self.run is not None:
            self.run.pause_event.set()
            self.state = "PAUZA"
            if self.run.log is not None:
                self.run.log.write_entry("PAUZA", "vypocet pozastaven")
            return "Výpočet pozastaven (pauza). Pro pokračování napiš 'pokracuj'."
        if self.state == "PAUZA":
            return "Výpočet už je pozastavený."
        if self.state == "HOTOVO":
            return "Výpočet už skončil, není co pozastavit."
        return "Zrovna neběží žádný výpočet."

    def resume(self):
        if self.state == "PAUZA" and self.run is not None:
            self.run.pause_event.clear()
            self.state = "BEZI"
            if self.run.log is not None:
                self.run.log.write_entry("POKRACUJ", "vypocet obnoven")
            return "Výpočet pokračuje."
        if self.state == "BEZI":
            return "Výpočet běží, není pozastavený."
        if self.state == "HOTOVO":
            return "Výpočet už skončil."
        return "Zrovna neběží žádný výpočet."

    def stop_active(self, note="", reason="PRERUSENO"):
        """Zastaví běžící výpočet a uvolní prostředky (bez výpisu souhrnu)."""
        if self.run is None or self.state not in ("BEZI", "PAUZA"):
            return
        run = self.run
        end = time.time()
        self._stop_processes(run)
        self._close_queues(run)
        if run.log is not None:
            run.log.write_entry(
                "KONEC",
                "%s | %s | nalezeno=%d | ulozeno=%d" % (
                    reason, note, run.found_total, len(run.stored)
                ),
            )
            run.log.close()
            run.log = None
        run.done = True
        run.reason = reason
        run.end = end
        self.last_log_dir = run.log_dir
        self.run = None
        self.state = "PRIPRAVENO" if self.configuration is not None else "BEZ_KONFIGURACE"

    def check_run(self):
        """Pravidelně volaná metoda: vybírá výsledky, hlídá timeout a konec."""
        run = self.run
        if run is None or self.state not in ("BEZI", "PAUZA"):
            return
        self._select_message(run)
        if self.state not in ("BEZI", "PAUZA"):
            return

        if (run.settings.mode == "TIMEOUT" and not run.timer_expired
                and run.end_limit is not None and time.time() >= run.end_limit):
            run.timer_expired = True
            if run.end_event is not None:
                run.end_event.set()
                run.pause_event.clear()
            if run.stopping_since is None:
                run.stopping_since = time.time()
            if run.log is not None:
                run.log.write_entry("TIMEOUT", "vyprsel casovy limit %s s" % med_number_text(run.settings.timeout))

        # Když některý proces spadl (např. segfault) a ještě není důvod k zastavení,
        # ukončíme celý výpočet s chybou a nezasekneme se na čekání ostatních.
        if run.stopping_since is None and run.error_text is None:
            for order, process in enumerate(run.processes, start=1):
                if not process.is_alive() and process.exitcode not in (0, None):
                    run.error_text = "Pracovní proces č. %d skončil s kódem %s." % (order, process.exitcode)
                    if run.end_event is not None:
                        run.end_event.set()
                        run.pause_event.clear()
                    run.stopping_since = time.time()
                    if run.log is not None:
                        run.log.write_entry("CHYBA", run.error_text)
                    break

        live = [p for p in run.processes if p.is_alive()]
        if run.stopping_since is not None and live:
            elapsed = time.time() - run.stopping_since
            if elapsed > 2.0 and not run.terminated:
                run.terminated = True
                for p in live:
                    try:
                        p.terminate()
                    except Exception:
                        pass
            if elapsed > 3.5:
                for p in live:
                    if p.is_alive():
                        try:
                            p.kill()
                        except Exception:
                            pass

        if not live:
            self._select_message(run)
            for p in run.processes:
                try:
                    p.join(timeout=1.0)
                except Exception:
                    pass
            self._select_message(run)
            self._check_exit_codes(run)
            reason = self._determine_reason(run)
            message = self._close_run(run, reason)
            self.printer("\n" + message)

    # ------------------------------------------------------------------
    # Příkazy pro nastavení a zobrazení stavu
    # ------------------------------------------------------------------

    def command_mode(self, tokens):
        try:
            mode, value = med_parse_mode(tokens)
        except ConfigurationError as error:
            return "CHYBA: %s" % error
        self.settings.mode = mode
        if mode == "LIMIT":
            self.settings.limit = value
            self.settings.timeout = None
        elif mode == "TIMEOUT":
            self.settings.timeout = value
            self.settings.limit = None
        else:
            self.settings.limit = None
            self.settings.timeout = None
        text = "Režim nastaven na: %s." % med_mode_description(self.settings)
        if self.state in ("BEZI", "PAUZA"):
            text += " Změna se projeví až po příkazu 'restart' (aktuální běh pokračuje podle původního nastavení)."
        elif self.configuration is None:
            text += " Po načtení konfigurace se nastavení převezme ze souboru."
        return text

    def command_processes(self, value_text):
        try:
            count = int(value_text)
        except ValueError:
            return "CHYBA: Počet procesů musí být celé číslo v rozmezí 1 až 128."
        if count < 1 or count > 128:
            return "CHYBA: Počet procesů musí být v rozmezí 1 až 128."
        self.settings.processes = count
        text = "Počet pracovních procesů nastaven na %d." % count
        if self.state in ("BEZI", "PAUZA"):
            text += " Změna se projeví až po příkazu 'restart'."
        return text

    def command_max_store(self, value_text):
        value = value_text.strip()
        if med_strip_diacritics(value) == "vsechny":
            self.settings.max_store = None
            text = "Maximální počet uložených řešení nastaven na: všechny."
        else:
            try:
                maximum = int(value)
            except ValueError:
                return "CHYBA: Hodnota musí být 'vsechny' nebo nezáporné celé číslo."
            if maximum < 0:
                return "CHYBA: Hodnota nesmí být záporná."
            self.settings.max_store = maximum
            text = "Maximální počet uložených řešení nastaven na: %d." % maximum
        if self.state in ("BEZI", "PAUZA"):
            text += " Změna se projeví až po příkazu 'restart'."
        return text

    def _worker_table(self, run):
        if not run.worker_states:
            return "  (žádné pracovní procesy)"
        lines = ["  #   PID     Stav      Úloha   Uzly       Řešení"]
        translation = {
            "hleda": "hledá", "ceka": "čeká", "hotovo": "hotovo",
            "startuje": "startuje", "chyba": "chyba", "pauza": "pauza",
        }
        for worker_id in sorted(run.worker_states):
            state = run.worker_states[worker_id]
            displayed = state["stav"]
            if self.state == "PAUZA" and not run.done and displayed in ("hleda", "ceka", "startuje"):
                displayed = "pauza"
            task_item = "-" if state.get("uloha") is None else str(state["uloha"])
            pid = run.pids.get(worker_id, "-")
            lines.append("  %-3d %-7s %-9s %-7s %-10s %d" % (
                worker_id, str(pid), translation.get(displayed, displayed), task_item,
                str(state.get("uzly", 0)), state.get("nalezeno", 0),
            ))
        return "\n".join(lines)

    def _continuous_time(self, run):
        if run.time_value is not None:
            return run.time_value
        if run.start is None:
            return 0.0
        return max(0.0, time.time() - run.start)

    def state_text_value(self):
        lines = []
        if self.run is None:
            if self.configuration is None:
                lines.append("Stav: čekám na načtení konfigurace")
                lines.append("Konfigurace: žádná (napiš např. 'nacti data/VO1.txt')")
            else:
                lines.append("Stav: připraveno (výpočet ještě neběží)")
                lines.append("Konfigurace: %s" % self.configuration.source)
            lines.append("Nastavení: %s | procesy: %d | max. uložit: %s" % (
                med_mode_description(self.settings), self.settings.processes,
                med_max_store_text(self.settings.max_store),
            ))
            return "\n".join(lines)

        run = self.run
        if self.state == "BEZI":
            word = "BĚŽÍ"
            if run.limit_reached or run.timer_expired or run.stopping_since is not None:
                word += " (ukončuji se)"
        elif self.state == "PAUZA":
            word = "POZASTAVENO"
        else:
            word = "HOTOVO"
        lines.append("Stav: %s" % word)
        lines.append("Konfigurace: %s" % run.configuration_path)
        lines.append("Režim: %s | procesy: %d (spuštěno %d) | max. uložit: %s" % (
            med_mode_description(run.settings), run.settings.processes, len(run.pids),
            med_effective_store_text(run.settings),
        ))
        lines.append("Čas: %s%s" % (
            med_format_time(self._continuous_time(run)),
            (" / limit %s s" % med_number_text(run.settings.timeout))
            if run.settings.mode == "TIMEOUT" else "",
        ))
        if run.settings.mode == "TIMEOUT" and not run.done and run.end_limit is not None:
            lines.append("Zbývá do limitu: %s" % med_format_time(max(0.0, run.end_limit - time.time())))
        lines.append("Nalezeno celkem: %d řešení | uloženo: %d | úkoly hotové: %d/%d" % (
            run.found_total, len(run.stored), run.tasks_done, run.total_tasks
        ))
        if run.done:
            lines.append("Ukončení: %s" % run.reason_text)
            if run.note:
                lines.append("Poznámka: %s" % run.note)
            lines.append("Logy: %s" % run.log_dir)
        lines.append("Pracovní procesy:")
        lines.append(self._worker_table(run))
        return "\n".join(lines)

    def dem_status(self):
        """Požadovaný prefix dem_ pro metody zobrazení stavu."""
        return self.state_text_value()

    def dem_workers(self, run):
        """Požadovaný prefix dem_ pro tabulku pracovních procesů."""
        return self._worker_table(run)

    def settings_text(self):
        lines = [
            "Připravené nastavení:",
            "  Režim: %s" % med_mode_description(self.settings),
            "  Počet procesů: %d" % self.settings.processes,
            "  Max. uložit řešení: %s" % med_effective_store_text(self.settings),
        ]
        if self.state in ("BEZI", "PAUZA") and self.run is not None:
            lines.append("Aktuální běh používá: %s | procesy: %d." % (
                med_mode_description(self.run.settings), self.run.settings.processes
            ))
            lines.append("Změny nastavení se projeví až po příkazu 'restart'.")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Výsledky, exporty a logy
    # ------------------------------------------------------------------

    def _run_info(self, run):
        if run.reason_text:
            reason_text = run.reason_text
        elif self.state in ("BEZI", "PAUZA"):
            reason_text = "Výpočet stále běží (výstupy jsou průběžný stav)."
        else:
            reason_text = ""
        return {
            "run_id": run.run_id,
            "konfigurace": run.configuration_path,
            "rezim_text": med_mode_description(run.settings),
            "duvod_text": reason_text,
            "nalezeno_celkem": run.found_total,
            "cas": self._continuous_time(run),
            "poznamka": run.note,
        }

    def command_list(self, argument_text):
        if self.run is None:
            return "Zatím není k dispozici žádný výpočet. Načti konfiguraci a spusť 'start'."
        run = self.run
        argument = med_strip_diacritics(argument_text.strip())
        if not run.stored:
            if run.found_total > 0:
                return "Celkem bylo nalezeno %d řešení, ale žádné nebylo uloženo (max_ulozit=%s)." % (
                    run.found_total, med_max_store_text(run.settings.max_store)
                )
            return "Zatím nebylo nalezeno žádné řešení."
        if argument == "vse":
            parts = ["Celkem uloženo %d řešení:" % len(run.stored)]
            for order, (schedule, score) in enumerate(run.stored, start=1):
                parts.append("")
                parts.append(med_format_table(self.configuration, schedule, number=order, score=score))
            return "\n".join(parts)
        if argument == "":
            number = 1
        else:
            try:
                number = int(argument)
            except ValueError:
                return "CHYBA: Použití: vypis [cislo|vse] (např. vypis 1 nebo vypis vse)."
        if number < 1 or number > len(run.stored):
            if number >= 1 and number <= run.found_total:
                return "Rozpis č. %d není uložen (uloženo je jen prvních %d z celkem %d řešení)." % (
                    number, len(run.stored), run.found_total
                )
            return "CHYBA: Rozpis č. %d není k dispozici (uloženo je %d řešení)." % (number, len(run.stored))
        schedule, score = run.stored[number - 1]
        return med_format_table(self.configuration, schedule, number=number, score=score)

    def command_save(self, address_text):
        if self.run is None or self.configuration is None:
            return "Není co uložit. Nejdřív načti konfiguraci a spusť výpočet."
        run = self.run
        address = address_text.strip().strip('"').strip("'")
        if not address:
            address = os.path.join(self.outputs_dir, "run-" + run.run_id)
        try:
            result_value = med_save_outputs(self.configuration, self._run_info(run), run.stored, address)
        except OSError as error:
            return "CHYBA při ukládání výstupů: %s" % error
        lines = ["Výstupy uloženy do složky: %s" % result_value["directory"]]
        lines.append("  HTML přehled: %s" % result_value["html"])
        lines.append("  CSV tabulka:  %s" % result_value["csv"])
        if result_value["calendars"]:
            lines.append("  Kalendáře .ics: %d souborů (pro rozpis č. 1) ve složce %s" % (
                len(result_value["calendars"]), os.path.join(address, "calendar")
            ))
        else:
            lines.append("  Kalendáře .ics: žádné (nebylo uloženo žádné řešení)")
        if self.state in ("BEZI", "PAUZA"):
            lines.append("Pozn.: výpočet stále běží, výstupy zachycují stav v okamžiku uložení.")
        return "\n".join(lines)

    def command_calendar(self, tokens):
        if self.run is None or self.configuration is None:
            return "Není co exportovat. Nejdřív načti konfiguraci a spusť výpočet."
        run = self.run
        if not run.stored:
            return "Zatím není uloženo žádné řešení, není co exportovat do kalendáře."
        number = 1
        address = ""
        if len(tokens) >= 2:
            if tokens[1].isdigit():
                number = int(tokens[1])
                address = " ".join(tokens[2:]).strip()
            else:
                address = " ".join(tokens[1:]).strip()
        address = address.strip('"').strip("'")
        if number < 1 or number > len(run.stored):
            return "CHYBA: Rozpis č. %d není uložen (uloženo je %d řešení)." % (number, len(run.stored))
        if not address:
            address = os.path.join(self.outputs_dir, "run-" + run.run_id, "calendar-%d" % number)
        try:
            file_names = med_save_calendar(
                self.configuration, run.stored[number - 1][0], address, number=number, run_id=run.run_id
            )
        except OSError as error:
            return "CHYBA při ukládání kalendářů: %s" % error
        lines = ["Kalendáře .ics pro rozpis č. %d uloženy do složky: %s" % (number, address)]
        lines.append("Vytvořeno %d souborů (pro každého lékaře jeden):" % len(file_names))
        for path_value in file_names[:12]:
            lines.append("  " + path_value)
        if len(file_names) > 12:
            lines.append("  ... a další")
        lines.append("Soubor .ics lze otevřít v kalendáři (Google, Outlook, Apple Kalendář apod.).")
        return "\n".join(lines)

    def command_log(self):
        log_dir = self.run.log_dir if self.run is not None else self.last_log_dir
        if log_dir is None or not os.path.isdir(log_dir):
            return "Zatím nejsou k dispozici žádné logy (spusť výpočet příkazem 'start')."
        paths = []
        for name in ("main.log",):
            path_value = os.path.join(log_dir, name)
            if os.path.isfile(path_value):
                paths.append(path_value)
        for name in sorted(os.listdir(log_dir)):
            if name.startswith("worker-") and name.endswith(".log"):
                paths.append(os.path.join(log_dir, name))
        lines = ["Logy běhu: %s" % log_dir]
        lines.append("Soubory: %s" % ", ".join(os.path.basename(c) for c in paths))
        lines.extend(med_tail_lines_value(paths, count=10))
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Úklid při ukončení aplikace
    # ------------------------------------------------------------------

    def shutdown(self):
        """Ukončí případný běžící výpočet a uvolní všechny procesy."""
        if self.state in ("BEZI", "PAUZA"):
            self.stop_active(note="ukonceni aplikace", reason="PRERUSENO")
        if self.run is not None and self.run.log is not None:
            self.run.log.close()
            self.run.log = None


# Pracovní název hlavní řídicí komponenty podle zadání.
hospitalOctopus = Controller
