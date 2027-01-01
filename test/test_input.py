# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import builtins
import copy
import json
import os
import queue
import threading
import time
import unittest
from datetime import date
from test.helpers import PROJECT_DIR, create_temp_dir, remove_temp_dir
import main
from src.configuration import safe_filename
from src.input_loader import load_input, load_input_file
from src.project import Project
from src.solver import find_all_schedules
RUN_BASE = "Nemocnice_Test_2026-01-05_2026-01-11"
def base_input():
    return {
        "nazev": "Nemocnice Test",
        "obdobi": {"od": "2026-01-05", "dni": 7},
        "vybrani_doktori": "vse",
        "vystup": {"ics": False, "otevrit_html": False},
        "procesy": 1,
        "rezim": {"typ": "LIMIT", "limit": 1},
        "spravedlive_rozdeleni": False,
        "max_ulozit": 100,
        "obsazeni": {
            "vsedni": {"denni": 1, "nocni": 1},
            "vikend": {"denni": 1, "nocni": 1},
        },
        "max_sluzeb_denne": 1,
        "zakaz_denni_po_nocni": False,
        "doktori": [
            {
                "id": 1, "jmeno": "Adam", "prijmeni": "Novák",
                "telefon": "777 111 222", "email": "adam@test.cz",
                "kvalifikace": ["chirurgie"],
                "minimum_hodin_tydne": 24, "maximum_hodin_tydne": 48,
                "dostupnost": {"denni": [0, 1, 2, 3, 4], "nocni": [0, 1, 2, 3, 4]},
                "volno": [{"od": "2026-01-08", "do": "2026-01-08", "smena": "vse"}],
            },
            {
                "id": 2, "jmeno": "Barbora", "prijmeni": "Svobodová",
                "minimum_hodin_tydne": 0, "maximum_hodin_tydne": None,
                "dostupnost": {"denni": [0, 1, 2, 3, 4, 5, 6], "nocni": [0, 1, 2, 3, 4, 5, 6]},
                "volno": [],
            },
        ],
        "pravidla": {
            "pocty": [
                {"doktor": 1, "druh": "max", "pocet": 3, "oblast": "tyden", "smena": "vse"},
            ],
            "serie": [
                {"doktor": 2, "druh": "max_noci", "pocet": 1},
            ],
            "dvojice": [
                {"doktor1": 1, "doktor2": 2, "druh": "spolu_jen", "dny": "vikend"},
            ],
            "spolecnici": [
                {"doktor": 1, "spolecnici": [2]},
            ],
            "pozadavky": [
                {"smena": "denni", "dny": "vsedni", "kvalifikace": "chirurgie", "minimum": 1},
            ],
            "preference": [
                {"doktor": 2, "smena": "nocni", "dny": "vse"},
            ],
        },
    }
class TestInputLoader(unittest.TestCase):
    def test_valid_input_mapping(self):
        project, settings = load_input(base_input())
        self.assertIsInstance(project, Project)
        self.assertEqual(project.name, "Nemocnice Test")
        self.assertEqual(project.processes, 1)
        self.assertFalse(project.after_night)
        self.assertEqual(project.max_per_day, 1)
        self.assertEqual(project.staffing["DENNI"]["vsedni"], 1)
        self.assertEqual(project.staffing["NOCNI"]["vikend"], 1)
        self.assertEqual(len(project.doctors), 2)
        a, b = project.doctors
        self.assertEqual(a.id, 1)
        self.assertEqual(a.name, "Adam Novák")
        self.assertEqual(a.phone, "777 111 222")
        self.assertEqual(a.email, "adam@test.cz")
        self.assertEqual(a.qualifications, ["chirurgie"])
        self.assertEqual(a.min_hours, 24)
        self.assertEqual(a.max_hours, 48)
        self.assertEqual(a.availability[0], {0, 1, 2, 3, 4})
        self.assertEqual(a.availability[1], {0, 1, 2, 3, 4})
        self.assertEqual(a.days_off[0]["od"], date(2026, 1, 8))
        self.assertIsNone(a.days_off[0]["smena"])
        self.assertEqual(b.min_hours, 0)
        self.assertIsNone(b.max_hours)
        self.assertEqual(b.phone, "")
        self.assertEqual(b.email, "")
        self.assertEqual(project.shift_counts, [
            {"doktor": 1, "druh": "max", "cislo": 3, "oblast": "tyden", "typ": "vse"},
        ])
        self.assertEqual(project.series, [{"doktor": 2, "druh": "max_noci", "cislo": 1}])
        self.assertEqual(project.pairs, [
            {"doktor1": 1, "doktor2": 2, "druh": "spolu_jen", "dny": "vikend"},
        ])
        self.assertEqual(project.companions, [{"doktor": 1, "spolecnici": [2]}])
        self.assertEqual(project.requirements, [
            {"smena": "DENNI", "dny": "vsedni", "kvalifikace": "chirurgie", "minimum": 1},
        ])
        self.assertEqual(project.preferences, [
            {"doktor": 2, "smena": "NOCNI", "dny": "vse"},
        ])
        self.assertEqual(settings["start"], date(2026, 1, 5))
        self.assertEqual(settings["day_count"], 7)
        self.assertEqual(settings["selected_ids"], [1, 2])
        self.assertFalse(settings["ics"])
        self.assertFalse(settings["open_html"])
        self.assertEqual(settings["mode"], ("LIMIT", 1))
        self.assertFalse(settings["fair"])
        self.assertIsNone(settings["max_store"])
    def test_defaults_and_selected_doctors(self):
        data = base_input()
        del data["nazev"]
        del data["vystup"]
        del data["procesy"]
        del data["obsazeni"]
        del data["max_sluzeb_denne"]
        del data["zakaz_denni_po_nocni"]
        del data["pravidla"]
        del data["rezim"]
        del data["spravedlive_rozdeleni"]
        del data["max_ulozit"]
        data["vybrani_doktori"] = [2]
        data["doktori"][0].pop("telefon")
        data["doktori"][0].pop("email")
        data["doktori"][0].pop("kvalifikace")
        data["doktori"][0].pop("minimum_hodin_tydne")
        data["doktori"][0].pop("maximum_hodin_tydne")
        data["doktori"][0].pop("dostupnost")
        data["doktori"][0].pop("volno")
        project, settings = load_input(data)
        self.assertEqual(project.name, "Moje nemocnice")
        self.assertEqual(project.processes, 2)
        self.assertFalse(project.after_night)
        self.assertEqual(project.max_per_day, 1)
        self.assertEqual(project.staffing["DENNI"]["vsedni"], 1)
        self.assertEqual(project.shift_counts, [])
        self.assertEqual(settings["selected_ids"], [2])
        self.assertFalse(settings["ics"])
        self.assertTrue(settings["open_html"])
        self.assertEqual(settings["mode"], ("LIMIT", 1))
        self.assertFalse(settings["fair"])
        self.assertIsNone(settings["max_store"])
        doctor = project.doctors[0]
        self.assertEqual(doctor.min_hours, 0)
        self.assertIsNone(doctor.max_hours)
        self.assertEqual(doctor.phone, "")
        self.assertEqual(doctor.email, "")
        self.assertEqual(doctor.qualifications, [])
        self.assertEqual(doctor.availability, [set(range(7)), set(range(7))])
        self.assertEqual(doctor.days_off, [])
    def test_invalid_inputs(self):
        cases = []
        def add_case(label, modifier):
            data = copy.deepcopy(base_input())
            modifier(data)
            cases.append((label, data))
        add_case("unknown top", lambda d: d.update({"neco": 1}))
        add_case("missing period", lambda d: d.pop("obdobi"))
        add_case("bad date", lambda d: d["obdobi"].update({"od": "nesmysl"}))
        add_case("bad days", lambda d: d["obdobi"].update({"dni": 0}))
        add_case("bad processes", lambda d: d.update({"procesy": 0}))
        add_case("bad ics", lambda d: d["vystup"].update({"ics": "ano"}))
        add_case("bad staffing", lambda d: d["obsazeni"]["vsedni"].update({"denni": -1}))
        add_case("missing doctors", lambda d: d.pop("doktori"))
        add_case("empty doctors", lambda d: d.update({"doktori": []}))
        add_case("duplicate doctor id", lambda d: d["doktori"][1].update({"id": 1}))
        add_case("duplicate doctor name", lambda d: d["doktori"][1].update({"jmeno": "Adam", "prijmeni": "Novák"}))
        add_case("empty first name", lambda d: d["doktori"][0].update({"jmeno": " "}))
        add_case("bad phone", lambda d: d["doktori"][0].update({"telefon": "abc"}))
        add_case("bad email", lambda d: d["doktori"][0].update({"email": "nesmysl"}))
        add_case("bad qualification", lambda d: d["doktori"][0].update({"kvalifikace": [""]}))
        add_case("bad mode type", lambda d: d["rezim"].update({"typ": "neco"}))
        add_case("bad mode limit", lambda d: d["rezim"].update({"limit": 0}))
        add_case("bad mode timeout", lambda d: d.update({"rezim": {"typ": "TIMEOUT", "timeout": 0}}))
        add_case("bad mode keys", lambda d: d["rezim"].update({"neco": 1}))
        add_case("bad fair", lambda d: d.update({"spravedlive_rozdeleni": "ano"}))
        add_case("bad max ulozit", lambda d: d.update({"max_ulozit": 0}))
        add_case("bad min", lambda d: d["doktori"][0].update({"minimum_hodin_tydne": 13}))
        add_case("bad max", lambda d: d["doktori"][0].update({"maximum_hodin_tydne": 12}))
        add_case("bad availability", lambda d: d["doktori"][0]["dostupnost"].update({"denni": [7]}))
        add_case("empty availability", lambda d: d["doktori"][0].update({"dostupnost": {"denni": [], "nocni": []}}))
        add_case("bad day off", lambda d: d["doktori"][0].update({
            "volno": [{"od": "2026-01-10", "do": "2026-01-05"}]}))
        add_case("bad selected", lambda d: d.update({"vybrani_doktori": [99]}))
        add_case("empty selected", lambda d: d.update({"vybrani_doktori": []}))
        add_case("unknown rule section", lambda d: d["pravidla"].update({"neco": []}))
        add_case("rule unknown doctor", lambda d: d["pravidla"]["pocty"][0].update({"doktor": 99}))
        add_case("rule bad count", lambda d: d["pravidla"]["pocty"][0].update({"pocet": -1}))
        add_case("rule bad kind", lambda d: d["pravidla"]["pocty"][0].update({"druh": "neco"}))
        add_case("rule bad shift", lambda d: d["pravidla"]["pocty"][0].update({"smena": "neco"}))
        add_case("same pair doctor", lambda d: d["pravidla"]["dvojice"][0].update({"doktor2": 1}))
        add_case("empty companion", lambda d: d["pravidla"]["spolecnici"][0].update({"spolecnici": []}))
        add_case("self companion", lambda d: d["pravidla"]["spolecnici"][0].update({"spolecnici": [1]}))
        add_case("bad qualification requirement", lambda d: d["pravidla"]["pozadavky"][0].update({
            "kvalifikace": ""}))
        for label, data in cases:
            with self.subTest(label=label):
                with self.assertRaises(ValueError):
                    load_input(data)
    def test_ukazka_file_is_valid_and_safe_names(self):
        project, settings = load_input_file(os.path.join(PROJECT_DIR, "ukazka_projektu.json"))
        self.assertEqual(len(project.doctors), 3)
        self.assertEqual(settings["day_count"], 7)
        self.assertEqual(settings["selected_ids"], [1, 2, 3])
        self.assertEqual(settings["mode"], ("LIMIT", 1))
        self.assertFalse(settings["fair"])
        self.assertIsNone(settings["max_store"])
        self.assertEqual(project.shift_counts[0]["cislo"], 4)
        self.assertEqual(project.requirements[0]["kvalifikace"], "chirurgie")
        self.assertEqual(safe_filename("Moje nemocnice"), "Moje_nemocnice")
        self.assertEqual(safe_filename("Novák"), "Novak")
        self.assertEqual(safe_filename("Nemocnice U Sv. Anny"), "Nemocnice_U_Sv_Anny")
        self.assertEqual(safe_filename("///"), "projekt")
    def test_mode_parsing(self):
        cases = [
            ({"typ": "LIMIT", "limit": 5}, ("LIMIT", 5), None),
            ({"typ": "BEZ"}, ("BEZ", None), 100),
            ({"typ": "TIMEOUT", "timeout": 2.5}, ("TIMEOUT", 2.5), 100),
            ({"typ": "BEZ"}, ("BEZ", None), 7),
        ]
        for mode_data, expected_mode, expected_store in cases:
            data = base_input()
            data["rezim"] = mode_data
            if expected_store == 7:
                data["max_ulozit"] = 7
            project, settings = load_input(data)
            self.assertEqual(settings["mode"], expected_mode)
            self.assertEqual(settings["max_store"], expected_store)
    def test_default_rules_do_not_change_vo1_result(self):
        data = {
            "obdobi": {"od": "2026-01-05", "dni": 2},
            "obsazeni": {
                "vsedni": {"denni": 1, "nocni": 1},
                "vikend": {"denni": 1, "nocni": 1},
            },
            "max_sluzeb_denne": 1,
            "doktori": [
                {"id": 1, "jmeno": "Adam", "prijmeni": "T"},
                {"id": 2, "jmeno": "Barbora", "prijmeni": "T"},
            ],
        }
        project, settings = load_input(data)
        self.assertFalse(project.after_night)
        self.assertEqual(project.doctors[0].min_hours, 0)
        config = project.build_config(
            settings["start"], settings["day_count"], settings["selected_ids"],
            processes=project.processes)
        self.assertEqual(len(find_all_schedules(config)), 4)
    def test_missing_or_broken_file(self):
        tmp = create_temp_dir()
        self.addCleanup(remove_temp_dir, tmp)
        with self.assertRaises(ValueError):
            load_input_file(os.path.join(tmp, "neexistuje.json"))
        bad_path = os.path.join(tmp, "rozbity.json")
        with open(bad_path, "w", encoding="utf-8") as file_name:
            file_name.write("{tohle neni json")
        with self.assertRaises(ValueError):
            load_input_file(bad_path)
class TestMainFlow(unittest.TestCase):
    def setUp(self):
        self.output_lines = []
        self._old_print = builtins.print
        def collect(*args, **kwargs):
            self.output_lines.append(" ".join(str(a) for a in args))
        builtins.print = collect
        self.tmp_path = create_temp_dir()
        self.addCleanup(remove_temp_dir, self.tmp_path)
        self.path = os.path.join(self.tmp_path, "projekt.json")
        self.logs_dir = os.path.join(self.tmp_path, "logs")
        self.outputs_dir = os.path.join(self.tmp_path, "outputs")
    def tearDown(self):
        builtins.print = self._old_print
    def write_input(self, data):
        with open(self.path, "w", encoding="utf-8") as file_name:
            json.dump(data, file_name, ensure_ascii=False)
    def run_commands(self, *commands, wait_for=None):
        input_queue = queue.Queue()
        if wait_for is None:
            for command in commands:
                input_queue.put(command)
        else:
            input_queue.put(commands[0])
            rest = list(commands[1:])
            def feed_queue():
                deadline = time.time() + 30
                while time.time() < deadline:
                    if wait_for in "\n".join(self.output_lines):
                        for command in rest:
                            input_queue.put(command)
                        return
                    time.sleep(0.02)
            threading.Thread(target=feed_queue, daemon=True).start()
        return main.run_project(self.path, self.logs_dir, self.outputs_dir, input_queue)
    def test_menu_waits_for_users_g_command(self):
        data = base_input()
        data["pravidla"] = {}
        self.write_input(data)
        code = self.run_commands("k")
        self.assertEqual(code, 0)
        self.assertFalse(os.path.exists(self.outputs_dir))
        text = "\n".join(self.output_lines)
        self.assertIn("HLAVNÍ MENU", text)
        self.assertIn("[G] spustit generování", text)
        self.assertIn("[N] znovu načíst JSON", text)
        self.assertIn("[K] konec", text)
        self.assertNotIn("Spouštím generování", text)
    def test_menu_n_reloads_json(self):
        data = base_input()
        data["pravidla"] = {}
        self.write_input(data)
        code = self.run_commands("n", "k")
        self.assertEqual(code, 0)
        text = "\n".join(self.output_lines)
        self.assertIn("Načítám JSON znovu", text)
        self.assertNotIn("Spouštím generování", text)
    def test_run_project_generates_html_and_ics(self):
        data = base_input()
        data["doktori"][0].update({
            "dostupnost": {"denni": [0, 1, 2, 3, 4, 5, 6], "nocni": [0, 1, 2, 3, 4, 5, 6]},
            "volno": [],
            "maximum_hodin_tydne": None,
        })
        data["pravidla"] = {}
        data["vystup"] = {"ics": True, "otevrit_html": False}
        self.write_input(data)
        code = self.run_commands("g", "k", wait_for="Výstup a záloha")
        self.assertEqual(code, 0)
        directory = os.path.join(self.outputs_dir, RUN_BASE)
        html_path = os.path.join(directory, RUN_BASE + ".html")
        json_path = os.path.join(directory, RUN_BASE + ".json")
        self.assertTrue(os.path.isfile(html_path))
        self.assertTrue(os.path.isfile(json_path))
        self.assertTrue(os.path.isfile(os.path.join(directory, RUN_BASE + "_Adam_Novak.ics")))
        self.assertTrue(os.path.isfile(os.path.join(directory, RUN_BASE + "_Barbora_Svobodova.ics")))
        self.assertEqual(len(os.listdir(directory)), 4)
        with open(json_path, encoding="utf-8") as file_name:
            self.assertEqual(json.load(file_name), data)
        text = "\n".join(self.output_lines)
        self.assertIn("Výstup a záloha uloženy do složky", text)
        self.assertIn("Stav: v pořádku", text)
        self.assertIn("1. týden", text)
        with open(html_path, encoding="utf-8") as file_name:
            html_text = file_name.read()
        self.assertIn("Adam Novák", html_text)
        self.assertIn("Barbora Svobodová", html_text)
        self.assertIn("Vytisknout / uložit jako PDF", html_text)
    def test_limit_mode_prints_best_and_saves_other_solutions(self):
        data = base_input()
        data["obdobi"] = {"od": "2026-01-05", "dni": 2}
        data["pravidla"] = {}
        data["rezim"] = {"typ": "LIMIT", "limit": 3}
        data["doktori"][0].update({
            "dostupnost": {"denni": [0, 1, 2, 3, 4, 5, 6], "nocni": [0, 1, 2, 3, 4, 5, 6]},
            "volno": [],
        })
        self.write_input(data)
        code = self.run_commands("g", "k", wait_for="Výstup a záloha")
        self.assertEqual(code, 0)
        base = "Nemocnice_Test_2026-01-05_2026-01-06"
        directory = os.path.join(self.outputs_dir, base)
        for suffix in ("", "_2", "_3"):
            self.assertTrue(os.path.isfile(os.path.join(directory, base + suffix + ".html")))
        text = "\n".join(self.output_lines)
        self.assertIn("Nalezeno celkem 3 řešení, uloženo 3.", text)
        self.assertIn("Nejlepší řešení", text)
        self.assertEqual(text.count("Stav:"), 1)
        self.assertIn("Další uložená řešení (2):", text)
    def test_bez_mode_finds_all_and_saves_them(self):
        data = base_input()
        data["obdobi"] = {"od": "2026-01-05", "dni": 2}
        data["pravidla"] = {}
        data["rezim"] = {"typ": "BEZ"}
        data["max_ulozit"] = 10
        data["doktori"][0].update({
            "dostupnost": {"denni": [0, 1, 2, 3, 4, 5, 6], "nocni": [0, 1, 2, 3, 4, 5, 6]},
            "volno": [],
        })
        self.write_input(data)
        code = self.run_commands("g", "k", wait_for="Výstup a záloha")
        self.assertEqual(code, 0)
        base = "Nemocnice_Test_2026-01-05_2026-01-06"
        directory = os.path.join(self.outputs_dir, base)
        for suffix in ("", "_2", "_3", "_4"):
            self.assertTrue(os.path.isfile(os.path.join(directory, base + suffix + ".html")))
        text = "\n".join(self.output_lines)
        self.assertIn("Nalezeno celkem 4 řešení, uloženo 4.", text)
        self.assertIn("Další uložená řešení (3):", text)
    def test_run_project_without_solution_returns_to_menu(self):
        data = base_input()
        data["doktori"] = [data["doktori"][0]]
        data["doktori"][0].update({
            "minimum_hodin_tydne": 0,
            "maximum_hodin_tydne": 24,
            "volno": [],
            "dostupnost": {"denni": [0, 1, 2, 3, 4, 5, 6], "nocni": [0, 1, 2, 3, 4, 5, 6]},
        })
        data["obsazeni"] = {
            "vsedni": {"denni": 2, "nocni": 1},
            "vikend": {"denni": 2, "nocni": 1},
        }
        data["vybrani_doktori"] = "vse"
        data["pravidla"] = {}
        self.write_input(data)
        code = self.run_commands("g", "k", wait_for="Rozpis nejde sestavit")
        self.assertEqual(code, 0)
        text = "\n".join(self.output_lines)
        self.assertIn("Rozpis nejde sestavit", text)
        self.assertIn("součet maxim", text)
        self.assertFalse(os.path.exists(self.outputs_dir))
    def test_run_project_invalid_json_then_exit(self):
        with open(self.path, "w", encoding="utf-8") as file_name:
            file_name.write("{}")
        code = self.run_commands("g", "k")
        self.assertEqual(code, 0)
        text = "\n".join(self.output_lines)
        self.assertIn("CHYBA:", text)
        self.assertIn("chybí část 'obdobi'", text)
        self.assertIn("Projekt není načtený", text)
    def test_main_usage_and_missing_file(self):
        self.assertEqual(main.main(["a", "b"]), 2)
        input_queue = queue.Queue()
        input_queue.put("k")
        self.assertEqual(main.run_project(os.path.join(self.tmp_path, "neznamy.json"),
                                          self.logs_dir, self.outputs_dir, input_queue), 0)
        self.assertIn("neexistuje", "\n".join(self.output_lines))
if __name__ == "__main__":
    unittest.main()
