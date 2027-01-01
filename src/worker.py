"""Pracovní proces, který hledá rozpisy z přidělené fronty úkolů.

Každý pracovník je samostatný proces (multiprocessing.Process). S hlavním
procesem komunikuje přes fronty:
- ukoly: dostává dvojice (id_ulohy, prefix),
- vysledky: posílá dávky nalezených řešení, stav a ukončení úlohy.

Aby komunikace nebyla pomalá při velkém počtu řešení, posílají se řešení
v dávkách. Když je již plná paměť na ukládání řešení (sdílená hodnota misto
klesne na 0), pracovník dál jen počítá a posílá už jen počty.

Pauza a ukončení se předávají pomocí sdílených příznaků Event.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import os
import queue
import time
import traceback

from .solver import search_prefix, score_schedule
from .log_manager import LogManager

# Kolik řešení nejvýše putuje v jedné zprávě a jak často se dávka posílá.
BATCH_SIZE = 200
BATCH_INTERVAL = 0.15
COUNT_INTERVAL = 0.25


def worker_main(configuration, tasks, result_values, pause_event, end, slot, log_dir, run_id, worker_id):
    """Hlavní funkce jednoho pracovního procesu."""
    log_path = os.path.join(log_dir, "worker-%d.log" % worker_id)
    log = LogManager(log_path)
    log.write_entry("START", "pracovnik %d, beh %s" % (worker_id, run_id), sync=True)

    visited_nodes = [0]
    total_solutions = 0
    last_nodes = [0]

    def send_state(state, task_id, nodes):
        try:
            result_values.put(("stav", worker_id, {
                "stav": state,
                "uloha": task_id,
                "uzly": nodes,
                "nalezeno": total_solutions,
            }))
        except (OSError, ValueError):
            pass

    def send_lines(message):
        try:
            result_values.put(message)
        except (OSError, ValueError):
            pass

    send_state("ceka", None, 0)
    try:
        while not end.is_set():
            try:
                item = tasks.get(timeout=0.2)
            except queue.Empty:
                continue
            except (EOFError, OSError):
                break
            if item is None:
                break
            task_id, prefix = item
            log.write_entry("ULOHA_START", "uloha %d, prefix %d" % (task_id, len(prefix)), sync=True)
            send_state("hleda", task_id, visited_nodes[0])
            last_nodes[0] = 0

            def state_callback(index, nodes):
                last_nodes[0] = nodes
                send_state("hleda", task_id, visited_nodes[0] + nodes)

            count_in_task = 0
            batch = []
            sent_in_batches = 0
            last_sent = time.monotonic()
            slot_full_announced = False
            for schedule in search_prefix(
                configuration,
                prefix=prefix,
                end=end,
                pause_event=pause_event,
                state_callback=state_callback,
                state_interval=5000,
            ):
                count_in_task += 1
                total_solutions += 1
                # Řešení posíláme v dávce, jen dokud je kam ho ukládat.
                # misto == -1 znamená "ukládat všechny", 0 znamená "už neukládat".
                if slot is None or slot.value != 0:
                    batch.append((schedule, score_schedule(configuration, schedule)))
                elif not slot_full_announced:
                    slot_full_announced = True
                    log.write_entry(
                        "ULOZENI_PLNE",
                        "uloha %d: uloziste je plne, dalsi reseni se jen pocitaji" % task_id,
                        sync=True,
                    )
                now_value = time.monotonic()
                if len(batch) >= BATCH_SIZE or now_value - last_sent >= BATCH_INTERVAL:
                    send_lines(("davka", worker_id, task_id, batch, count_in_task))
                    sent_in_batches += len(batch)
                    batch = []
                    last_sent = now_value
                if total_solutions <= 50 or total_solutions % 1000 == 0:
                    log.write_entry("RESENI", "uloha %d, reseni %d" % (task_id, total_solutions))

            # Po skončení (i přerušení) úlohy pošleme zbytek dávky a celkový počet.
            if batch or count_in_task > sent_in_batches or end.is_set():
                send_lines(("davka", worker_id, task_id, batch, count_in_task))
                sent_in_batches += len(batch)
                batch = []

            interrupted = end.is_set()
            if not interrupted:
                visited_nodes[0] += last_nodes[0]
                send_lines(("uloha_hotova", worker_id, task_id))
                log.write_entry(
                    "ULOHA_KONEC",
                    "uloha %d, uzly %d, reseni v ulaze %d, celkem reseni %d" % (
                        task_id, visited_nodes[0], count_in_task, total_solutions
                    ),
                    sync=True,
                )
                send_state("ceka", None, visited_nodes[0])
            else:
                visited_nodes[0] += last_nodes[0]
                log.write_entry(
                    "ULOHA_PRERUSENA",
                    "uloha %d, uzly %d, reseni v ulaze %d, celkem reseni %d" % (
                        task_id, visited_nodes[0], count_in_task, total_solutions
                    ),
                    sync=True,
                )
                break
    except KeyboardInterrupt:
        log.write_entry("PRERUSENO", "pracovnik prerusen", sync=True)
    except Exception:
        text = traceback.format_exc()
        log.write_entry("CHYBA", text, sync=True)
        send_lines(("chyba", worker_id, text))
    finally:
        log.write_entry(
            "KONEC",
            "pracovnik %d, celkem reseni %d, uzly %d" % (worker_id, total_solutions, visited_nodes[0]),
            sync=True,
        )
        log.close()
        send_state("hotovo", None, visited_nodes[0])
