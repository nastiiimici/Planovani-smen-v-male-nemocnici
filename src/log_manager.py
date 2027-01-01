"""Jednoduché logování průběhu výpočtu do textových souborů.

Každý běh má vlastní složku v logs/. Hlavní proces píše do main.log,
každý pracovní proces do svého souboru worker-N.log. Díky tomu se
zápisy z různých procesů nemíchají a po pádu nebo restartu PC jde
dohledat, co který proces dělal.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import os
from datetime import datetime


class LogManager:
    """Zapisovač událostí do jednoho textového souboru."""

    def __init__(self, path_value, process_name="main"):
        self.path_value = path_value
        self.process_name = process_name
        self.error = None
        self._file_name = None
        try:
            self._file_name = open(path_value, "a", encoding="utf-8")
        except OSError as error:
            self.error = str(error)

    def write_entry(self, event, text=""):
        """Zapíše řádek s časem, názvem procesu, událostí a textem."""
        if self._file_name is None:
            return
        time_value = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        line = "%s | %s | %s | %s\n" % (
            time_value, self.process_name, event, str(text).replace("\n", " ")
        )
        try:
            self._file_name.write(line)
            self._file_name.flush()
        except OSError as error:
            self.error = str(error)

    def close(self):
        """Uzavře soubor."""
        if self._file_name is not None:
            try:
                self._file_name.close()
            except OSError:
                pass
            self._file_name = None


def med_find_incomplete_runs(logs_dir="logs"):
    """Najde složky běhů, jejichž hlavní log neobsahuje řádek KONEC."""
    result_values = []
    if not os.path.isdir(logs_dir):
        return result_values
    try:
        names = sorted(os.listdir(logs_dir))
    except OSError:
        return result_values
    for name in names:
        path_value = os.path.join(logs_dir, name, "main.log")
        if not os.path.isfile(path_value):
            continue
        try:
            with open(path_value, "r", encoding="utf-8", errors="replace") as file_name:
                content = file_name.read()
        except OSError:
            continue
        if "| KONEC |" not in content:
            result_values.append((name, path_value))
    return result_values


def med_tail_lines_value(paths, count=15):
    """Vrátí posledních několik řádků ze souborů (pro příkaz 'log')."""
    lines = []
    for path_value in paths:
        if not os.path.isfile(path_value):
            continue
        try:
            with open(path_value, "r", encoding="utf-8", errors="replace") as file_name:
                content = file_name.readlines()
        except OSError:
            continue
        lines.append("--- %s ---" % path_value)
        for line in content[-count:]:
            lines.append(line.rstrip("\n"))
    return lines
