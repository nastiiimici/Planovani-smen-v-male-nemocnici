from .configuration import DAY, med_doctors
from .project import RANGE_NAMES
from .menu_base import _normalize_key
class RelationMenu:
    def _pair_text(self, rule):
        a = self.project.find_doctor(rule["doktor1"])
        b = self.project.find_doctor(rule["doktor2"])
        name_list = "%s + %s" % (a.name if a else "?", b.name if b else "?")
        if rule["druh"] == "nesmi_spolu":
            return name_list + " – nesmějí být spolu"
        return "%s – spolu jen: %s" % (name_list, RANGE_NAMES.get(rule.get("dny", "vse"), "?"))
    def _companion_text(self, rule):
        a = self.project.find_doctor(rule["doktor"])
        name_list = ", ".join(
            self.project.find_doctor(i).name if self.project.find_doctor(i) else "?"
            for i in rule["spolecnici"]
        )
        return "%s – jen s někým z: %s" % (a.name if a else "?", name_list or "nikdo")
    def menu_relations(self):
        while True:
            print("\n--- DVOJICE A SPOLEČNÍCI ---")
            print("  [D] Přidat dvojici, která nesmí být spolu na směně")
            print("  [V] Přidat dvojici, která může být spolu jen o víkendu / ve všední dny")
            print("  [S] Přidat lékaře, který může být jen s někým z uvedených")
            print("  [P] Vypsat vztahy")
            print("  [X] Smazat vztah")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("d", "+"):
                a = self.pick_doctor("První lékař dvojice")
                if a is None:
                    continue
                b = self.pick_doctor("Druhý lékař dvojice", exclude=[a.id])
                if b is None:
                    continue
                rule = {"doktor1": a.id, "doktor2": b.id, "druh": "nesmi_spolu"}
                self.project.pairs.append(rule)
                print("Přidáno: " + self._pair_text(rule))
                self.save()
            elif choice in ("v", "w"):
                a = self.pick_doctor("První lékař dvojice")
                if a is None:
                    continue
                b = self.pick_doctor("Druhý lékař dvojice", exclude=[a.id])
                if b is None:
                    continue
                days = self.ask_range("Spolu jen: [v] víkend / [vs] všední dny / [a] všechny dny (Enter = víkend):",
                                        default_value="vikend")
                if days == "vse":
                    print("Poznámka: 'všechny dny' znamená, že spolu mohou být kdykoli (žádné omezení).")
                rule = {"doktor1": a.id, "doktor2": b.id, "druh": "spolu_jen", "dny": days}
                self.project.pairs.append(rule)
                print("Přidáno: " + self._pair_text(rule))
                self.save()
            elif choice in ("s",):
                a = self.pick_doctor("Lékař, který může být jen s někým z uvedených")
                if a is None:
                    continue
                others = [d for d in self.project.doctors if d.id != a.id]
                if not others:
                    print("Nejsou tu žádní další lékaři.")
                    continue
                for i, d in enumerate(others, start=1):
                    print("  %d) %s" % (i, d.name))
                while True:
                    text = self.read_line("Čísla společníků (např. 1,3 nebo 1-3; Enter = zpět):")
                    if not text:
                        selected = None
                        break
                    try:
                        indexes = self.parse_choice(text, len(others), default_all=False)
                        selected = [others[i] for i in indexes]
                        break
                    except ValueError as error:
                        print(error)
                if not selected:
                    continue
                rule = {"doktor": a.id, "spolecnici": [d.id for d in selected]}
                self.project.companions.append(rule)
                print("Přidáno: " + self._companion_text(rule))
                self.save()
            elif choice in ("p", "w"):
                self.show_relations()
            elif choice in ("x", "-"):
                self.delete_relation()
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
    def show_relations(self):
        if not self.project.pairs and not self.project.companions:
            print("Žádné vztahy mezi lékaři.")
            return
        if self.project.pairs:
            print("Dvojice:")
            for i, p in enumerate(self.project.pairs, start=1):
                print("  %d) %s" % (i, self._pair_text(p)))
        if self.project.companions:
            print("Společníci:")
            for i, p in enumerate(self.project.companions, start=1):
                print("  %d) %s" % (i, self._companion_text(p)))
    def delete_relation(self):
        items = []
        for i, p in enumerate(self.project.pairs):
            items.append(("dvojice", i, self._pair_text(p)))
        for i, p in enumerate(self.project.companions):
            items.append(("spolecnik", i, self._companion_text(p)))
        if not items:
            print("Žádné vztahy ke smazání.")
            return
        for i, (_, _, description) in enumerate(items, start=1):
            print("  %d) %s" % (i, description))
        number = self.ask_int0("Číslo vztahu ke smazání (Enter = zpět): ", len(items))
        if number == 0:
            return
        kind, index, description = items[number - 1]
        if kind == "dvojice":
            self.project.pairs.pop(index)
        else:
            self.project.companions.pop(index)
        print("Smazáno: " + description)
        self.save()
    def req_text(self, p):
        shift = "denní" if p["smena"] == "DENNI" else "noční"
        return "Na %s směně (%s) alespoň %s s kvalifikací '%s'" % (
            shift, RANGE_NAMES.get(p.get("dny", "vse"), "?"), med_doctors(p["minimum"]), p["kvalifikace"])
    def menu_quals(self):
        while True:
            print("\n--- POŽADAVEK NA KVALIFIKACI NA SMĚNĚ ---")
            print("  [P] Přidat požadavek (např. na každé směně alespoň 1 chirurg)")
            print("  [V] Vypsat požadavky")
            print("  [S] Smazat požadavek")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                qualification = self.pick_qual()
                if qualification is None:
                    continue
                shift = "DENNI" if self.ask_shift("Na které směně? [d/n]:") == DAY else "NOCNI"
                days = self.ask_range("Ve které dny? [v = vše / vs = všední / vi = víkend] (Enter = vše):")
                minimum = self.ask_int("Alespoň kolik lékařů s kvalifikací '%s'? [1]: " % qualification, default_value=1, minimum=1, maximum=50)
                p = {"smena": shift, "dny": days, "kvalifikace": qualification, "minimum": minimum}
                self.project.requirements.append(p)
                print("Přidáno: " + self.req_text(p))
                self.save()
            elif choice in ("v", "w"):
                if not self.project.requirements:
                    print("Žádné požadavky na kvalifikaci.")
                else:
                    for i, p in enumerate(self.project.requirements, start=1):
                        print("  %d) %s" % (i, self.req_text(p)))
            elif choice in ("s", "-"):
                if not self.project.requirements:
                    print("Žádné požadavky na kvalifikaci.")
                    continue
                for i, p in enumerate(self.project.requirements, start=1):
                    print("  %d) %s" % (i, self.req_text(p)))
                number = self.ask_int0("Číslo požadavku ke smazání (Enter = zpět): ", len(self.project.requirements))
                if number == 0:
                    continue
                deleted = self.project.requirements.pop(number - 1)
                print("Smazáno: " + self.req_text(deleted))
                self.save()
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
    def pref_text(self, p):
        doctor = self.project.find_doctor(p["doktor"])
        first_name = doctor.name if doctor else "?"
        shift = "denní" if p["smena"] == "DENNI" else "noční"
        return "%s preferuje %s směnu (%s)" % (first_name, shift, RANGE_NAMES.get(p.get("dny", "vse"), "?"))
    def menu_prefs(self):
        while True:
            print("\n--- PREFERENCE LÉKAŘŮ (skóre) ---")
            print("  [P] Přidat preferenci (např. Ivan preferuje noční směny)")
            print("  [V] Vypsat preference")
            print("  [S] Smazat preferenci")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                doctor = self.pick_doctor("Který lékař má preferenci")
                if doctor is None:
                    continue
                shift = "DENNI" if self.ask_shift("Kterou směnu preferuje? [d/n]:") == DAY else "NOCNI"
                days = self.ask_range("Ve které dny? [v = vše / vs = všední / vi = víkend] (Enter = vše):")
                p = {"doktor": doctor.id, "smena": shift, "dny": days}
                self.project.preferences.append(p)
                print("Přidáno: " + self.pref_text(p))
                self.save()
            elif choice in ("v", "w"):
                if not self.project.preferences:
                    print("Žádné preference.")
                else:
                    for i, p in enumerate(self.project.preferences, start=1):
                        print("  %d) %s" % (i, self.pref_text(p)))
            elif choice in ("s", "-"):
                if not self.project.preferences:
                    print("Žádné preference.")
                    continue
                for i, p in enumerate(self.project.preferences, start=1):
                    print("  %d) %s" % (i, self.pref_text(p)))
                number = self.ask_int0("Číslo preference ke smazání (Enter = zpět): ", len(self.project.preferences))
                if number == 0:
                    continue
                deleted = self.project.preferences.pop(number - 1)
                print("Smazáno: " + self.pref_text(deleted))
                self.save()
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
