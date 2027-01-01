import queue
from .configuration import med_strip, DAY, NIGHT
from .project import med_to_date, med_range, QUALIFICATION_CATALOG, med_catalog, med_numbers, med_quals
def _normalize_key(text):
    return med_strip((text or "").strip()).lower()
class MenuBase:
    def read_line(self, prompt=None):
        if prompt:
            print(prompt)
        print("> ", end="", flush=True)
        while True:
            try:
                line = self.input_queue.get(timeout=0.2)
            except queue.Empty:
                continue
            if line is None:
                raise SystemExit("Konec vstupu")
            return line.strip()
    def ask(self, question, default_value=True):
        while True:
            answer = _normalize_key(self.read_line(question))
            if not answer:
                return default_value
            if answer in ("a", "ano", "y", "yes", "1"):
                return True
            if answer in ("n", "ne", "no", "0"):
                return False
            print("Odpověz A (ano) nebo N (ne).")
    def ask_int(self, prompt, default_value=None, minimum=None, maximum=None):
        while True:
            text = self.read_line(prompt)
            if not text:
                if default_value is not None:
                    return default_value
                print("Zadej celé číslo.")
                continue
            try:
                value = int(text)
            except ValueError:
                print("Zadej celé číslo.")
                continue
            if minimum is not None and value < minimum:
                print("Hodnota musí být alespoň %d." % minimum)
                continue
            if maximum is not None and value > maximum:
                print("Hodnota musí být nejvýše %d." % maximum)
                continue
            return value
    def ask_date(self, prompt, default_value=None):
        while True:
            text = self.read_line(prompt)
            if not text:
                if default_value is not None:
                    return default_value
                print("Zadej datum.")
                continue
            try:
                return med_to_date(text)
            except ValueError as error:
                print(error)
    def ask_shift(self, prompt="Směna [d/n]:", allow_empty=False):
        while True:
            t = _normalize_key(self.read_line(prompt))
            if not t and allow_empty:
                return None
            if t in ("d", "denni", "den"):
                return DAY
            if t in ("n", "nocni", "noc"):
                return NIGHT
            print("Napiš d (denní) nebo n (noční).")
    def ask_range(self, prompt="Dny [v = vše / vs = všední / vi = víkend] (Enter = vše):", default_value="vse"):
        while True:
            text = self.read_line(prompt)
            try:
                if not text:
                    return default_value
                return med_range(text)
            except ValueError as error:
                print(error)
    def parse_choice(self, text, count, default_all=True):
        return med_numbers(text, count, default_all=default_all)
    def save(self):
        try:
            self.project.save(self.project_path)
            self.project_loaded = True
            return True
        except OSError as error:
            print("POZOR: projekt se nepodařilo uložit: %s" % error)
            return False
    def pick_doctor(self, prompt="Vyber lékaře", exclude=None):
        if not self.project.doctors:
            print("Zatím žádní lékaři. Přidej je přes L → P.")
            return None
        exclude = set(exclude or [])
        candidates = [d for d in self.project.doctors if d.id not in exclude]
        if not candidates:
            print("Žádný další lékař k dispozici.")
            return None
        for i, d in enumerate(candidates, start=1):
            print("  %d) %s" % (i, d.name))
        while True:
            text = self.read_line(prompt + " (číslo, Enter = zpět):")
            if not text:
                return None
            try:
                number = int(text)
            except ValueError:
                print("Zadej číslo ze seznamu.")
                continue
            if 1 <= number <= len(candidates):
                return candidates[number - 1]
            print("Číslo musí být 1 až %d." % len(candidates))
    def pick_doctors(self, candidates, prompt, default_all=True):
        for i, d in enumerate(candidates, start=1):
            print("  %d) %s" % (i, d.name))
        while True:
            text = self.read_line(prompt)
            if text in ("z", "Z"):
                return None
            try:
                indexes = self.parse_choice(text, len(candidates), default_all=default_all)
                return [candidates[i] for i in indexes]
            except ValueError as error:
                print(error)
    def show_catalog(self):
        print("Katalog kvalifikací (vybírá se jen čísly):")
        print(med_catalog())
    def ask_contact(self, name, validator, prompt, default_value=None, disable_back=False):
        while True:
            text = self.read_line(prompt)
            if not text:
                if default_value is not None:
                    return default_value
                print("%s nesmí být prázdný." % name)
                continue
            if disable_back and _normalize_key(text) == "z":
                return None
            try:
                return validator(text)
            except ValueError as error:
                print(error)
    def ask_quals(self, prompt, default_value=None, disable_back=False):
        self.show_catalog()
        while True:
            text = self.read_line(prompt)
            if disable_back and _normalize_key(text) in ("z", "zpet"):
                return None
            if not text:
                return list(default_value) if default_value is not None else []
            if text.strip() == "-":
                return []
            try:
                return med_quals(text)
            except ValueError as error:
                print(error)
    def ask_int0(self, prompt, maximum):
        while True:
            text = self.read_line(prompt)
            if not text:
                return 0
            try:
                value = int(text)
            except ValueError:
                print("Zadej číslo.")
                continue
            if 1 <= value <= maximum:
                return value
            print("Číslo musí být 1 až %d (Enter = zpět)." % maximum)
    def pick_qual(self):
        self.show_catalog()
        while True:
            text = self.read_line("Vyber kvalifikaci (číslo 1–%d, Enter = zpět): " % len(QUALIFICATION_CATALOG))
            if not text:
                return None
            try:
                number = int(text)
                if 1 <= number <= len(QUALIFICATION_CATALOG):
                    qualifications = QUALIFICATION_CATALOG[number - 1]
                    if not any(qualifications in d.qualifications for d in self.project.doctors):
                        print("Pozor: kvalifikaci '%s' nemá zatím žádný lékař – požadavek na ni "
                           "půjde splnit jen tehdy, když ji nějakému lékaři přidáš (L → U)." % qualifications)
                    return qualifications
            except ValueError:
                pass
            print("Zadej číslo 1 až %d." % len(QUALIFICATION_CATALOG))
