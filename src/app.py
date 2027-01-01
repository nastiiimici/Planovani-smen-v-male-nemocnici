import os
import queue
import sys
import threading
from .configuration import med_mkdir
from .controller import PROJECT_ROOT, Controller
from .project import Project, med_file, med_projects
from .menu_base import MenuBase, _normalize_key
from .menu_rules import RuleMenu
from .menu_schedules import ScheduleMenu
def _input_thread(input_queue):
    while True:
        try:
            line = input()
        except (EOFError, KeyboardInterrupt):
            input_queue.put(None)
            return
        input_queue.put(line)
class App(MenuBase, RuleMenu, ScheduleMenu):
    def __init__(self, data_dir, logs_dir, outputs_dir, input_queue):
        self.data_dir = data_dir
        self.logs_dir = logs_dir
        self.outputs_dir = outputs_dir
        self.input_queue = input_queue
        med_mkdir(self.data_dir)
        self.project_path = os.path.join(self.data_dir, "project.json")
        self.hospitalOctopus = Controller(logs_dir=self.logs_dir, outputs_dir=self.outputs_dir)
        self.controller = self.hospitalOctopus
        self.project = Project()
        self.project_loaded = False
        if os.path.isfile(self.project_path):
            try:
                self.project = Project.load(self.project_path)
                self.project_loaded = True
            except ValueError as error:
                print("POZOR: %s" % error)
                print("Spouštím prázdný projekt; původní soubor přepíšu až při první změně.")
    def intro(self):
        print("=" * 72)
        print(" PLÁNOVÁNÍ SLUŽEB LÉKAŘŮ")
        print(" Školní projekt – Python, pouze standardní knihovna")
        print("=" * 72)
        if self.project_loaded:
            print("Načten projekt: %s (%d lékařů, %d rozpisů)" % (
                self.project.name, len(self.project.doctors), len(self.project.schedules)))
        else:
            print("Vítej! Zatím tu nejsou žádní lékaři ani rozpisy – všechno si vytvoříš sám/sama.")
        print("Data se automaticky ukládají do: %s" % self.project_path)
        print("Nápověda kdykoli: N (v menu)")
    def menu(self):
        print("")
        print("-" * 72)
        print(" HLAVNÍ MENU   |   Projekt: %s   |   Lékaři: %d   |   Rozpisy: %d" % (
            self.project.name, len(self.project.doctors), len(self.project.schedules)))
        print("-" * 72)
        print("  [L] Lékaři       – přidat, upravit, smazat, vypsat (jméno, telefon, e-mail, kvalifikace)")
        print("  [D] Dostupnost   – které dny a směny může kdo pracovat, volno / dovolená")
        print("  [P] Pravidla     – obsazení směn, počty služeb, vztahy, kvalifikace, preference")
        print("  [R] Rozpisy      – vytvořit nový rozpis, zobrazit, upravit, exportovat")
        print("  [S] Projekt      – uložit jako, načíst jiný, nový prázdný projekt")
        print("  [N] Nápověda")
        print("  [K] Konec")
        if not self.project.doctors:
            print("  Tip: začni volbou L → P (přidat lékaře).")
    def run(self):
        self.intro()
        while True:
            self.menu()
            choice = _normalize_key(self.read_line())
            try:
                if choice in ("l", "lekari", "doktori"):
                    self.menu_doctors()
                elif choice in ("d", "dostupnost"):
                    self.menu_availability()
                elif choice in ("p", "pravidla"):
                    self.menu_rules()
                elif choice in ("r", "rozpisy", "rozpis"):
                    self.menu_schedules()
                elif choice in ("s", "projekt", "soubory"):
                    self.menu_project()
                elif choice in ("n", "napoveda", "pomoc", "?"):
                    self.help()
                elif choice in ("k", "konec", "exit", "quit"):
                    raise SystemExit("Konec")
                elif not choice:
                    continue
                else:
                    print("Neznámá volba '%s'. Napiš N pro nápovědu." % choice)
            except SystemExit:
                raise
            except (ValueError, OSError) as error:
                print(error)
            except Exception as error:
                print("Neočekávaná chyba: %s" % error)
    def help(self):
        print("""
NÁPOVĚDA – jak na to
  1. L → P  Přidej lékaře: jméno, příjmení, telefon, e-mail (zvlášť, oba povinné),
            kvalifikace se vybírají jen čísly z katalogu (nepovinné) a maximum
            hodin týdně (nepovinné – prázdné = bez maxima). Minimum hodin týdně
            má nový lékař výchozí 24 h (0 = bez minima).
     L → U  Uprav lékaře: vyber číslo pole (1 jméno, 2 příjmení, 3 telefon,
            4 e-mail, 5 kvalifikace, 6 minimum, 7 maximum, 8 dostupnost).
  2. D → U  Vyber dny a směny, které může lékař pracovat (čísla 1–7 = denní,
            8–14 = noční; Enter = ponechat, Z = zrušit). Nový lékař může vždy
            všechny dny – upravit to jde hned po přidání nebo tady.
     D → V  Přidej volno / dovolenou na konkrétní dny (třeba 8. 1. – 14. 1.).
  3. P → O  Nastav obsazení směn (kolik lékařů denně/nocně, všední/víkend).
     Ostatní pravidla (P) jsou nepovinná – výchozí je max. 1 služba na den
     a zákaz denní služby hned po noční. Úvazek (minimum a maximum hodin
     týdně) se nastavuje u každého lékaře zvlášť v L → U a platí pro celé
     7denní týdny.
  4. R → N  Vytvoř nový rozpis: vyber období (příští týden, měsíc, vlastní),
            vyber lékaře a potvrď generování. Aplikace sama najde první platný rozpis.
  5. R → V  Zobraz rozpis (včetně počtu hodin), R → U ho ručně uprav,
            R → E exportuj HTML přehled (tisk / PDF), případně kalendáře .ics.
  6. S      Ulož projekt jinam, načti jiný nebo vytvoř nový prázdný projekt.
BĚHEM GENEROVÁNÍ můžeš psát:
  s = stav výpočtu, p = pauza, o = pokračuj, r = restart,
  x = přerušit výpočet a vrátit se do menu, k = konec celé aplikace.
KRÁTKÉ PŘÍKAZY: všude funguje Z = zpět, Enter u otázek často znamená výchozí
hodnotu (např. ponechat současnou). Čísla lékařů se zadávají podle seznamu.
""")
    def menu_project(self):
        while True:
            print("\n--- PROJEKT ---")
            print("  Název: %s" % self.project.name)
            print("  Soubor: %s" % self.project_path)
            print("  Data se ukládají automaticky po každé změně.")
            print("  [P] Přejmenovat projekt")
            print("  [U] Uložit jako jiný soubor")
            print("  [N] Načíst jiný projekt")
            print("  [V] Vytvořit nový prázdný projekt")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice == "p":
                name = self.read_line("Nový název projektu (Enter = ponechat):")
                if name:
                    self.project.name = name
                    self.save()
                    print("Přejmenováno na: %s" % name)
            elif choice == "u":
                name = self.read_line("Název souboru (bez .json, např. moje_nemocnice):")
                if not name:
                    print("Zrušeno.")
                    continue
                path_value = os.path.join(self.data_dir, med_file(name) + ".json")
                if os.path.exists(path_value) and os.path.abspath(path_value) != os.path.abspath(self.project_path):
                    if not self.ask("Soubor %s už existuje. Přepsat? [a/N]: " % os.path.basename(path_value), False):
                        print("Zrušeno.")
                        continue
                try:
                    self.project.save(path_value)
                    self.project_path = path_value
                    print("Uloženo do: %s" % path_value)
                except OSError as error:
                    print(error)
            elif choice == "n":
                self.load_project()
            elif choice == "v":
                if not self.ask("Vytvořit nový prázdný projekt? Stávající data zůstanou uložená ve svém souboru. [a/N]: ", False):
                    print("Zrušeno.")
                    continue
                name = self.read_line("Název souboru nového projektu [novy_projekt]: ") or "novy_projekt"
                path_value = os.path.join(self.data_dir, med_file(name) + ".json")
                if os.path.exists(path_value) and not self.ask("Soubor %s už existuje. Přepsat? [a/N]: " % os.path.basename(path_value), False):
                    print("Zrušeno.")
                    continue
                self.project = Project()
                self.project_path = path_value
                self.save()
                print("Vytvořen nový prázdný projekt a uložen do: %s" % path_value)
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
    def load_project(self):
        file_names = med_projects(self.data_dir)
        if not file_names:
            print("Ve složce %s nejsou žádné uložené projekty (.json)." % self.data_dir)
            return
        for i, path_value in enumerate(file_names, start=1):
            print("  %d) %s" % (i, os.path.basename(path_value)))
        while True:
            text = self.read_line("Který projekt načíst? (číslo, Enter = zpět):")
            if not text:
                return
            try:
                number = int(text)
                if 1 <= number <= len(file_names):
                    break
            except ValueError:
                pass
            print("Zadej číslo 1 až %d." % len(file_names))
        path_value = file_names[number - 1]
        try:
            project = Project.load(path_value)
        except ValueError as error:
            print(error)
            return
        self.project = project
        self.project_path = path_value
        self.project_loaded = True
        print("Načten projekt: %s (%d lékařů, %d rozpisů) ze souboru %s" % (
            project.name, len(project.doctors), len(project.schedules), path_value))
def run_app():
    data_dir = os.path.join(PROJECT_ROOT, "data")
    logs_dir = os.path.join(PROJECT_ROOT, "logs")
    outputs_dir = os.path.join(PROJECT_ROOT, "outputs")
    if len(sys.argv) >= 4:
        data_dir = sys.argv[1]
        logs_dir = sys.argv[2]
        outputs_dir = sys.argv[3]
    input_queue = queue.Queue()
    thread = threading.Thread(target=_input_thread, args=(input_queue,))
    thread.daemon = True
    thread.start()
    application = App(data_dir, logs_dir, outputs_dir, input_queue)
    try:
        application.run()
    except SystemExit:
        pass
    except KeyboardInterrupt:
        print("\nAplikace ukončena (Ctrl+C).")
    finally:
        application.controller.shutdown()
    print("Aplikace ukončena.")
