from .configuration import DAY, med_doctors
from .project import TYPE_NAMES, AREA_NAMES, RANGE_NAMES, med_min_hours
from .menu_base import _normalize_key
class RuleMenu:
    def menu_rules(self):
        while True:
            print("\n--- PRAVIDLA ---")
            print("  [O] Obsazení směn (kolik lékařů denně/nocně, všední/víkend)")
            print("  [Ú] Minimální počet hodin týdně na lékaře (nyní: %s)" % (
                "%d h/týden" % self.project.min_hours if self.project.min_hours else "bez minima"))
            print("  [M] Max. služeb lékaře na den (nyní: %s)" % self.project.max_per_day)
            print("  [N] Zákaz denní služby po noční (nyní: %s)" % ("ANO" if self.project.after_night else "NE"))
            print("  [C] Počty služeb lékaře (min/max, týden/celkem, denní/noční)")
            print("  [S] Série dnů / nocí po sobě")
            print("  [D] Dvojice a společníci")
            print("  [K] Požadavek na kvalifikaci na směně")
            print("  [F] Preference lékaře (skóre)")
            print("  [P] Počet procesů při generování (nyní: %d)" % self.project.processes)
            print("  [V] Výpis všech pravidel")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice == "o":
                self.set_staffing()
            elif choice in ("u", "uvazek", "min_hodiny"):
                self.set_min_hours()
            elif choice == "m":
                self.set_max_day()
            elif choice == "n":
                self.set_after_night()
            elif choice == "c":
                self.menu_counts()
            elif choice == "s":
                self.menu_series()
            elif choice == "d":
                self.menu_relations()
            elif choice == "k":
                self.menu_quals()
            elif choice == "f":
                self.menu_prefs()
            elif choice == "p":
                self.project.processes = self.ask_int(
                    "Počet pracovních procesů při generování (1–128) [%d]: " % self.project.processes,
                    default_value=self.project.processes, minimum=1, maximum=128)
                print("Počet procesů nastaven na %d." % self.project.processes)
                self.save()
            elif choice == "v":
                self.show_rules()
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
    def set_staffing(self):
        print("Aktuální obsazení: denní všední %d, denní víkend %d, noční všední %d, noční víkend %d" % (
            self.project.staffing["DENNI"]["vsedni"], self.project.staffing["DENNI"]["vikend"],
            self.project.staffing["NOCNI"]["vsedni"], self.project.staffing["NOCNI"]["vikend"]))
        print("Zadej, kolik lékařů má být na směně (0 = směna se neobsazuje). Enter = ponechat.")
        for shift, name in (("DENNI", "Denní"), ("NOCNI", "Noční")):
            for weekday, day_name in (("vsedni", "všední dny"), ("vikend", "víkend")):
                current = self.project.staffing[shift][weekday]
                value = self.ask_int("%s směna, %s [%d]: " % (name, day_name, current),
                                         default_value=current, minimum=0, maximum=50)
                self.project.staffing[shift][weekday] = value
        print("Nové obsazení: denní všední %d, denní víkend %d, noční všední %d, noční víkend %d" % (
            self.project.staffing["DENNI"]["vsedni"], self.project.staffing["DENNI"]["vikend"],
            self.project.staffing["NOCNI"]["vsedni"], self.project.staffing["NOCNI"]["vikend"]))
        self.save()
    def set_min_hours(self):
        current = self.project.min_hours
        while True:
            text = self.read_line(
                "Minimální počet hodin týdně na lékaře (násobek 12; 0 = bez minima) [%d]: " % current)
            if not text:
                hours = current
            else:
                try:
                    hours = med_min_hours(text)
                except ValueError as error:
                    print(error)
                    continue
            try:
                self.project.set_min_hours(hours)
            except ValueError as error:
                print(error)
                continue
            if hours:
                print("Nastaveno: každý vybraný lékař musí mít alespoň %d h/týden." % hours)
            else:
                print("Nastaveno: bez minima (0 h).")
            self.save()
            return
    def set_max_day(self):
        value = self.ask_int(
            "Max. počet služeb jednoho lékaře v jeden den [%d]: " % self.project.max_per_day,
            default_value=self.project.max_per_day, minimum=1, maximum=10)
        self.project.max_per_day = value
        print("Nastaveno: max. %d služba(y) na den." % value)
        self.save()
    def set_after_night(self):
        self.project.after_night = self.ask(
            "Zakázat lékaři denní službu hned následující den po noční? [A/n] (nyní %s): " % (
                "ANO" if self.project.after_night else "NE"), default_value=self.project.after_night)
        print("Nastaveno: zákaz denní po noční = %s." % ("ANO" if self.project.after_night else "NE"))
        self.save()
    def count_text(self, rule):
        doctor = self.project.find_doctor(rule["doktor"])
        first_name = doctor.name if doctor else "?";
        verb = "alespoň" if rule["druh"] == "min" else "nejvýše"
        return "%s: %s %d (%s, %s)" % (
            first_name, verb, rule["cislo"], AREA_NAMES[rule["oblast"]],
            TYPE_NAMES[rule["typ"]])
    def menu_counts(self):
        while True:
            print("\n--- POČTY SLUŽEB LÉKAŘE ---")
            print("  [P] Přidat pravidlo (např. David min. 2 služby týdně, Eva max. 3 týdně)")
            print("  [V] Vypsat pravidla")
            print("  [S] Smazat pravidlo")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                doctor = self.pick_doctor("Kterému lékaři nastavit počet služeb")
                if doctor is None:
                    continue
                while True:
                    kind = _normalize_key(self.read_line("Omezení: [min] alespoň / [max] nejvýše: "))
                    if kind in ("min", "alespon", "a", "m"):
                        kind = "min"; break
                    if kind in ("max", "nejvyse", "n"):
                        kind = "max"; break
                    print("Napiš min nebo max.")
                number = self.ask_int("Počet služeb: ", minimum=0, maximum=366)
                while True:
                    area = _normalize_key(self.read_line("Období: [t] každý týden / [c] celé období: "))
                    if area in ("t", "tyden", "tydne", "týden"):
                        area = "tyden"; break
                    if area in ("c", "celkem", "obdobi", "cele"):
                        area = "celkem"; break
                    print("Napiš t (týden) nebo c (celkem).")
                while True:
                    type_value = _normalize_key(self.read_line("Typ služeb: [v] všechny / [d] denní / [n] noční: "))
                    if type_value in ("v", "vse", "vsechny"):
                        type_value = "vse"; break
                    if type_value in ("d", "denni", "den"):
                        type_value = "DENNI"; break
                    if type_value in ("n", "nocni", "noc"):
                        type_value = "NOCNI"; break
                    print("Napiš v, d nebo n.")
                rule = {"doktor": doctor.id, "druh": kind, "cislo": number, "oblast": area, "typ": type_value}
                self.project.shift_counts.append(rule)
                print("Přidáno: " + self.count_text(rule))
                self.save()
            elif choice in ("v", "w"):
                if not self.project.shift_counts:
                    print("Žádná pravidla počtů.")
                else:
                    for i, p in enumerate(self.project.shift_counts, start=1):
                        print("  %d) %s" % (i, self.count_text(p)))
            elif choice in ("s", "-"):
                if not self.project.shift_counts:
                    print("Žádná pravidla počtů.")
                    continue
                for i, p in enumerate(self.project.shift_counts, start=1):
                    print("  %d) %s" % (i, self.count_text(p)))
                number = self.ask_int0(
                    "Číslo pravidla ke smazání (Enter = zpět): ", len(self.project.shift_counts))
                if number == 0:
                    continue
                deleted = self.project.shift_counts.pop(number - 1)
                print("Smazáno: " + self.count_text(deleted))
                self.save()
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
    def series_text(self, rule):
        doctor = self.project.find_doctor(rule["doktor"])
        first_name = doctor.name if doctor else "?"
        co = "dní po sobě" if rule["druh"] == "max_dni" else "nocí po sobě"
        return "%s: nejvýše %d %s" % (first_name, rule["cislo"], co)
    def menu_series(self):
        while True:
            print("\n--- SÉRIE DNŮ / NOCÍ PO SOBĚ ---")
            print("  [P] Přidat pravidlo (např. Gabriela max. 1 noc po sobě, max. 3 dny po sobě)")
            print("  [V] Vypsat pravidla")
            print("  [S] Smazat pravidlo")
            print("  [Z] Zpět")
            choice = _normalize_key(self.read_line())
            if choice in ("p", "+"):
                doctor = self.pick_doctor("Kterému lékaři nastavit sérii")
                if doctor is None:
                    continue
                while True:
                    kind = _normalize_key(self.read_line("Série: [d] dní po sobě / [n] nocí po sobě: "))
                    if kind in ("d", "den", "dni", "max_dni"):
                        kind = "max_dni"; break
                    if kind in ("n", "noc", "noci", "max_noci"):
                        kind = "max_noci"; break
                    print("Napiš d (dny) nebo n (noci).")
                number = self.ask_int("Maximální počet po sobě: ", minimum=0, maximum=366)
                rule = {"doktor": doctor.id, "druh": kind, "cislo": number}
                self.project.series.append(rule)
                print("Přidáno: " + self.series_text(rule))
                self.save()
            elif choice in ("v", "w"):
                if not self.project.series:
                    print("Žádná pravidla sérií.")
                else:
                    for i, p in enumerate(self.project.series, start=1):
                        print("  %d) %s" % (i, self.series_text(p)))
            elif choice in ("s", "-"):
                if not self.project.series:
                    print("Žádná pravidla sérií.")
                    continue
                for i, p in enumerate(self.project.series, start=1):
                    print("  %d) %s" % (i, self.series_text(p)))
                number = self.ask_int0("Číslo pravidla ke smazání (Enter = zpět): ", len(self.project.series))
                if number == 0:
                    continue
                deleted = self.project.series.pop(number - 1)
                print("Smazáno: " + self.series_text(deleted))
                self.save()
            elif choice in ("z", ""):
                return
            else:
                print("Neznámá volba.")
    def show_rules(self):
        p = self.project
        print("\nPRAVIDLA PROJEKTU '%s'" % p.name)
        print("  Obsazení směn: denní všední %d, denní víkend %d, noční všední %d, noční víkend %d" % (
            p.staffing["DENNI"]["vsedni"], p.staffing["DENNI"]["vikend"],
            p.staffing["NOCNI"]["vsedni"], p.staffing["NOCNI"]["vikend"]))
        print("  Minimum hodin týdně na lékaře: %s" % (
            "%d h/týden" % p.min_hours if p.min_hours else "bez minima"))
        print("  Max. služeb lékaře na den: %s" % p.max_per_day)
        print("  Zákaz denní služby po noční: %s" % ("ANO" if p.after_night else "NE"))
        print("  Počet procesů při generování: %d" % p.processes)
        maxima = [d for d in p.doctors if d.max_hours is not None]
        if maxima:
            print("  Maxima hodin týdně:")
            for d in maxima:
                print("    - %s: max. %d h/týden" % (d.name, d.max_hours))
        if p.shift_counts:
            print("  Počty služeb:")
            for x in p.shift_counts:
                print("    - " + self.count_text(x))
        if p.series:
            print("  Série:")
            for x in p.series:
                print("    - " + self.series_text(x))
        if p.pairs or p.companions:
            print("  Vztahy:")
            for x in p.pairs:
                print("    - " + self._pair_text(x))
            for x in p.companions:
                print("    - " + self._companion_text(x))
        if p.requirements:
            print("  Kvalifikační požadavky:")
            for x in p.requirements:
                print("    - " + self.req_text(x))
        if p.preferences:
            print("  Preference:")
            for x in p.preferences:
                print("    - " + self.pref_text(x))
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
