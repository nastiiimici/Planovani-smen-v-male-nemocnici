import os
import time
from .output import med_time
def med_text(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).replace(".", ",")
def med_max_text(max_store):
    if max_store is None:
        return "všechny"
    return str(max_store)
def med_mode_text(settings):
    if settings.mode == "LIMIT":
        return "LIMIT %d" % settings.limit
    if settings.mode == "TIMEOUT":
        return "TIMEOUT %s s" % med_text(settings.timeout)
    return "BEZ OMEZENÍ (ukládat: %s)" % med_max_text(settings.max_store)
def med_store_text(settings):
    if settings.mode == "LIMIT":
        return "podle limitu (max. %d)" % settings.limit
    return med_max_text(settings.max_store)
class StatusMixin:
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
            if self.config is None:
                lines.append("Stav: čekám na načtení konfigurace")
                lines.append("Konfigurace: žádná (napiš např. 'nacti data/VO1.txt')")
            else:
                lines.append("Stav: připraveno (výpočet ještě neběží)")
                lines.append("Konfigurace: %s" % self.config.source)
            lines.append("Nastavení: %s | procesy: %d | max. uložit: %s" % (
                med_mode_text(self.settings), self.settings.processes,
                med_max_text(self.settings.max_store),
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
        lines.append("Konfigurace: %s" % run.config_path)
        lines.append("Režim: %s | procesy: %d (spuštěno %d) | max. uložit: %s" % (
            med_mode_text(run.settings), run.settings.processes, len(run.pids),
            med_store_text(run.settings),
        ))
        lines.append("Čas: %s%s" % (
            med_time(self._continuous_time(run)),
            (" / limit %s s" % med_text(run.settings.timeout))
            if run.settings.mode == "TIMEOUT" else "",
        ))
        if run.settings.mode == "TIMEOUT" and not run.done and run.end_limit is not None:
            lines.append("Zbývá do limitu: %s" % med_time(max(0.0, run.end_limit - time.time())))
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
        return self.state_text_value()
    def dem_workers(self, run):
        return self._worker_table(run)
