import multiprocessing
import os
import time
from datetime import datetime
from .configuration import med_mkdir
from .solver import med_candidates, med_tasks, med_score
from .log_manager import Log
from .worker import med_worker
from .output import med_time
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PEN_GUINE_MODE = "LIMIT 1"
class Settings:
    def __init__(self, mode="BEZ", limit=None, timeout=None, processes=None, max_store=None):
        self.mode = mode
        self.limit = limit
        self.timeout = timeout
        if processes is None:
            processes = 2
        self.processes = processes
        self.max_store = max_store
    def copy_items(self):
        return Settings(self.mode, self.limit, self.timeout, self.processes, self.max_store)
def med_settings(config):
    settings = Settings()
    data_values = config.settings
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
    def __init__(self, run_id, log_dir, config_path, settings):
        self.run_id = run_id
        self.log_dir = log_dir
        self.config_path = config_path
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
        self.med_reason = None
        self.limit_announced = False
        self.limit_reached = False
        self.timer_expired = False
        self.error_text = None
        self.stopping_since = None
        self.done = False
        self.terminated = False
        self.disconnected = False
    @property
    def nocturnalCounter(self):
        return self.found_total
from .run_messages import MessageMixin
from .controller_status import StatusMixin, med_text, med_max_text, med_mode_text
class Controller(MessageMixin, StatusMixin):
    def __init__(self, logs_dir=None, outputs_dir=None):
        self.logs_dir = logs_dir if logs_dir is not None else os.path.join(PROJECT_ROOT, "logs")
        self.outputs_dir = outputs_dir if outputs_dir is not None else os.path.join(PROJECT_ROOT, "outputs")
        self.config = None
        self.settings = Settings()
        self.state = "BEZ_KONFIGURACE"
        self.run = None
        self.last_log_dir = None
    def prepare_run(self, config):
        if self.state in ("BEZI", "PAUZA"):
            self.stop_active(note="nova konfigurace", reason="PRERUSENO")
        self.config = config
        self.settings = med_settings(config)
        self.run = None
        self.state = "PRIPRAVENO"
        return self.settings
    def _create_run_id(self):
        base_config = datetime.now().strftime("%Y%m%d-%H%M%S")
        candidate = base_config
        number = 2
        while os.path.exists(os.path.join(self.logs_dir, "run-" + candidate)):
            candidate = "%s-%d" % (base_config, number)
            number += 1
        return candidate
    def _stop_processes(self, run, time_value=1.5):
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
    def _determine_reason(self, run):
        if run.error_text is not None:
            return "CHYBA"
        if run.limit_reached:
            return "LIMIT"
        if run.timer_expired:
            return "TIMEOUT"
        if run.found_total == 0 and run.med_reason:
            return "BEZ_RESENI"
        return "HOTOVO"
    def _reason_text(self, run, reason):
        if reason == "LIMIT":
            return "Dosažen limit %d nalezených řešení." % run.settings.limit
        if reason == "TIMEOUT":
            return "Vypršel časový limit %s s." % med_text(run.settings.timeout)
        if reason == "CHYBA":
            return "Výpočet byl ukončen kvůli chybě pracovního procesu."
        if reason == "BEZ_RESENI":
            return "Žádné přípustné řešení neexistuje."
        if reason == "PRERUSENO":
            return "Výpočet byl přerušen."
        return "Prohledány všechny větve hledání."
    def _close_run(self, run, reason):
        if run.end is None:
            run.end = time.time()
        run.time_value = max(0.0, run.end - run.start)
        self._close_queues(run)
        for worker_id, state in run.worker_states.items():
            if state["stav"] not in ("hotovo", "chyba"):
                state["stav"] = "hotovo"
            state["uloha"] = None
        reason_text = self._reason_text(run, reason)
        notes = []
        if reason == "BEZ_RESENI" and run.med_reason:
            notes.append(run.med_reason)
        if reason == "TIMEOUT":
            notes.append("Počítají se jen řešení nalezená do vypršení limitu (pauza se do času počítá).")
        if run.settings.mode == "BEZ" and run.settings.max_store is not None:
            if run.found_total > len(run.stored):
                notes.append(
                    "Uloženo bylo jen prvních %d řešení (max_ulozit=%s); ostatní byla spočítána, ale neuložena."
                    % (len(run.stored), med_max_text(run.settings.max_store))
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
                    reason, run.found_total, len(run.stored), med_time(run.time_value), run.note
                ),
            )
            run.log.close()
            run.log = None
        return self._completion_text(run)
    def _completion_text(self, run):
        lines = ["HOTOVO – " + run.reason_text]
        lines.append("Nalezeno celkem: %d řešení, uloženo: %d, doba výpočtu: %s." % (
            run.found_total, len(run.stored), med_time(run.time_value or 0.0)
        ))
        if run.note:
            lines.append(run.note)
        lines.append("Logy běhu: %s" % run.log_dir)
        return "\n".join(lines)
    def start_run(self):
        if self.config is None:
            return "Není načtená žádná konfigurace. Napiš např. 'nacti data/VO1.txt'."
        if self.config.candidates is None:
            med_candidates(self.config)
        run_id = self._create_run_id()
        log_dir = os.path.join(self.logs_dir, "run-" + run_id)
        try:
            med_mkdir(self.logs_dir)
            med_mkdir(log_dir)
        except OSError as error:
            return "Nepodařilo se vytvořit složku pro logy '%s': %s" % (log_dir, error)
        log = Log(os.path.join(log_dir, "main.log"), "main")
        if log.error:
            return "Nepodařilo se otevřít log '%s': %s" % (log.path_value, log.error)
        run = Run(run_id, log_dir, self.config.source, self.settings)
        run.log = log
        self.run = run
        log.write_entry(
            "START",
            "konfigurace=%s | rezim=%s | procesy=%d | max_ulozit=%s" % (
                run.config_path, med_mode_text(run.settings), run.settings.processes,
                med_max_text(run.settings.max_store)
            ),
        )
        target_tasks = max(8, run.settings.processes * 4)
        try:
            tasks, completed, no_reason = med_tasks(self.config, target_tasks=target_tasks)
        except Exception as error:
            run.error_text = str(error)
            run.start = time.time()
            log.write_entry("CHYBA", run.error_text)
            return self._close_run(run, "CHYBA")
        run.total_tasks = len(tasks)
        run.med_reason = no_reason
        if no_reason:
            log.write_entry("BEZ_RESENI", no_reason)
        log.write_entry("ROZDELENI", "ukolu=%d hotovych=%d duvod=%s" % (
            len(tasks), len(completed), no_reason or "-"
        ))
        run.start = time.time()
        if run.settings.mode == "TIMEOUT":
            run.end_limit = run.start + run.settings.timeout
        for schedule in completed:
            self._initial_solutions(run, schedule, med_score(self.config, schedule))
        if not tasks or run.limit_reached:
            if run.limit_reached:
                reason = "LIMIT"
            elif run.found_total == 0 and no_reason:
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
        worker_count = min(run.settings.processes, len(tasks))
        for _ in range(worker_count):
            run.tasks.put(None)
        started = 0
        try:
            for i in range(1, worker_count + 1):
                process = multiprocessing.Process(
                    target=med_worker,
                    args=(
                        self.config, run.tasks, run.result_values, run.pause_event, run.end_event,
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
            len(tasks), started, med_mode_text(run.settings)
        )
        if completed:
            message += " Při dělení úkolů se rovnou našlo %d řešení." % len(completed)
        message += "\nPříkazy během výpočtu: stav | pauza | pokracuj | restart | konec"
        return message
    def start(self):
        if self.config is None:
            return "Není načtená žádná konfigurace. Napiš např. 'nacti data/VO1.txt'."
        if self.state in ("BEZI", "PAUZA"):
            return "Výpočet už běží. Pro spuštění od začátku použij 'restart'."
        return self.start_run()
    def restart(self):
        if self.config is None:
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
        self.state = "PRIPRAVENO" if self.config is not None else "BEZ_KONFIGURACE"
    def check_run(self):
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
                run.log.write_entry("TIMEOUT", "vyprsel casovy limit %s s" % med_text(run.settings.timeout))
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
            print("\n" + message)
    def shutdown(self):
        if self.state in ("BEZI", "PAUZA"):
            self.stop_active(note="ukonceni aplikace", reason="PRERUSENO")
        if self.run is not None and self.run.log is not None:
            self.run.log.close()
            self.run.log = None
hospitalOctopus = Controller
