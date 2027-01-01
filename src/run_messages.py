# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import queue
import time


class MessageMixin:
    def _initial_solutions(self, run, schedule, score):
        settings = run.settings
        if settings.mode == "LIMIT" and run.found_total >= settings.limit:
            return
        if settings.mode == "LIMIT":
            can_save = True
        else:
            can_save = settings.max_store is None or len(run.stored) < settings.max_store
        if can_save:
            run.stored.append((schedule, score))
        elif not run.limit_announced:
            run.limit_announced = True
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
                and not run.limit_announced):
            run.limit_announced = True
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
    def _check_exit_codes(self, run):
        if run.limit_reached or run.timer_expired or run.stopping_since is not None:
            return
        for order, process in enumerate(run.processes, start=1):
            if process.exitcode not in (0, None) and run.error_text is None:
                run.error_text = "Pracovní proces č. %d skončil s kódem %s." % (order, process.exitcode)
                if run.log is not None:
                    run.log.write_entry("CHYBA", run.error_text)
