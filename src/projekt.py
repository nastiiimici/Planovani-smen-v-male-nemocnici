"""Uživatelský datový model interaktivní aplikace: lékaři, pravidla, rozpisy.

Projekt se ukládá do souboru JSON ve složce data/ (výchozí data/projekt.json).
Z projektu se při generování sestaví objekt Konfigurace pro hledač
(src/hledac.py), takže veškeré paralelní hledání a pravidla zůstávají stejné.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import json
import os
import re
from datetime import date, datetime, timedelta

from .konfigurace import (
    Konfigurace, Pravidlo, DENNI, NOCNI, SMENY, NAZVY_DNU, bez_diakritiky
)
from .hledac import ohodnot_rozpis
from .kontrola import zkontroluj_tymy

# Pevný číselný katalog kvalifikací. Uživatel nikdy nepíše kvalifikaci ručně,
# vybírá jen čísla z tohoto seznamu (aby nevznikaly překlepy a nesmysly).
KATALOG_KVALIFIKACI = (
    "chirurgie",
    "intenzivní medicína",
    "anesteziologie",
    "vnitřní lékařství",
    "všeobecné lékařství",
    "pediatrie",
    "gynekologie a porodnictví",
    "ortopedie a traumatologie",
    "kardiologie",
    "neurologie",
)

DNY_ZKRATKY = ("po", "út", "st", "čt", "pá", "so", "ne")
DNY_MAP = {
    "po": 0, "pon": 0, "pondeli": 0,
    "ut": 1, "u": 1, "utery": 1,
    "st": 2, "stred": 2, "streda": 2,
    "ct": 3, "ctvrtek": 3,
    "pa": 4, "pat": 4, "patek": 4,
    "so": 5, "sob": 5, "sobota": 5,
    "ne": 6, "ned": 6, "nedele": 6,
}
NAZVY_TYPU = {"vse": "všechny služby", "DENNI": "denní služby", "NOCNI": "noční služby"}
NAZVY_OBLASTI = {"celkem": "za celé období", "tyden": "v každém týdnu"}
NAZVY_ROZSAHU = {"vse": "všechny dny", "vsedni": "všední dny", "vikend": "víkend"}


def format_datum(datum):
    return datum.strftime("%d.%m.%Y")


def format_obdobi(start, pocet_dni):
    konec = start + timedelta(days=pocet_dni - 1)
    if pocet_dni == 1:
        return format_datum(start)
    return "%s – %s" % (format_datum(start), format_datum(konec))


def text_dni(pocet):
    """Správný český tvar: 1 den, 2 dny, 5 dní."""
    if pocet == 1:
        return "1 den"
    if 2 <= pocet <= 4:
        return "%d dny" % pocet
    return "%d dní" % pocet


def parsuj_datum(text):
    """Přijme 2026-01-05, 5.1.2026, 05.01.2026 nebo 5/1/2026."""
    text = text.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise ValueError("Neplatné datum '%s'. Použij např. 2026-01-05 nebo 5.1.2026." % text)


def _den_z_tokenu(token):
    t = bez_diakritiky(token).strip()
    if t in DNY_MAP:
        return DNY_MAP[t]
    if t.isdigit() and 1 <= int(t) <= 7:
        return int(t) - 1
    raise ValueError(t)


def parsuj_dny_v_tydnu(text):
    """Převede text na množinu dnů v týdnu (0 = pondělí … 6 = neděle).

    Podporuje: vse, zadne, vsedni, vikend, po út st čt pá so ne, čísla 1-7,
    rozsahy 1-5, po-pa, a jejich kombinace oddělené mezerami nebo čárkami.
    """
    nahrazeny = text.replace(",", " ").replace(";", " ").strip()
    if not nahrazeny:
        raise ValueError("Zadej dny, např. 'po út st čt pá' nebo 'vse' nebo 'zadne'.")
    vysledek = set()
    for token in nahrazeny.split():
        t = bez_diakritiky(token).strip()
        if t in ("vse", "vsechny", "vsechno", "all", "*"):
            vysledek.update(range(7))
        elif t in ("zadne", "zadny", "zadnou", "nikdy", "zadne_dny", "-"):
            continue
        elif t == "vsedni":
            vysledek.update(range(0, 5))
        elif t == "vikend":
            vysledek.update((5, 6))
        elif "-" in t:
            casti = t.split("-")
            if len(casti) != 2 or not casti[0] or not casti[1]:
                raise ValueError("Nerozumím rozsahu dnů '%s'. Použij např. 1-5 nebo po-pa." % token)
            zacatek = _den_z_tokenu(casti[0])
            konec = _den_z_tokenu(casti[1])
            if zacatek > konec:
                raise ValueError("Rozsah dnů '%s' je pozpátku (např. 1-5, ne 5-1)." % token)
            vysledek.update(range(zacatek, konec + 1))
        else:
            try:
                vysledek.add(_den_z_tokenu(t))
            except ValueError:
                raise ValueError(
                    "Nerozumím dni '%s'. Použij např. po út st čt pá, 1-5, vsedni, vikend, vse nebo zadne." % token
                )
    return vysledek


def text_dnu_v_tydnu(dny):
    dny = set(dny)
    if dny == set(range(7)):
        return "všechny dny"
    if not dny:
        return "žádné dny"
    return ", ".join(DNY_ZKRATKY[i] for i in sorted(dny))


def parsuj_rozsah_dnu(text):
    """Převede text na 'vse', 'vsedni' nebo 'vikend'."""
    t = bez_diakritiky(text).strip()
    if t in ("", "v", "vse", "vsechny", "vsechno", "all"):
        return "vse"
    if t in ("vs", "vsedni", "vsednich", "pracovni"):
        return "vsedni"
    if t in ("vi", "vikend", "vikendy", "so", "ne"):
        return "vikend"
    raise ValueError("Nerozumím rozsahu '%s'. Použij: vse, vsedni nebo vikend." % text)


def rozsah_na_dny(konfigurace, rozsah):
    """Vrátí množinu indexů dní období pro rozsah 'vse'/'vsedni'/'vikend'."""
    vysledek = set()
    for den in range(konfigurace.pocet_dni):
        datum = konfigurace.zacatek + timedelta(days=den)
        if rozsah == "vse":
            vysledek.add(den)
        elif rozsah == "vsedni" and datum.weekday() < 5:
            vysledek.add(den)
        elif rozsah == "vikend" and datum.weekday() >= 5:
            vysledek.add(den)
    return vysledek


_LEGACY_KVALIFIKACE = {
    "intenzivni_medicina": "intenzivní medicína",
    "intenzivni_medicina_": "intenzivní medicína",
    "vseobecne_lekarstvi": "všeobecné lékařství",
    "vnitrni_lekarstvi": "vnitřní lékařství",
    "gynekologie_a_porodnictvi": "gynekologie a porodnictví",
    "ortopedie_a_traumatologie": "ortopedie a traumatologie",
}


def normalizuj_kvalifikaci(text):
    """Převede název/starý zápis kvalifikace na položku katalogu; jinak chyba."""
    if not isinstance(text, str):
        raise ValueError("Kvalifikace musí být název z katalogu.")
    t = text.strip()
    if not t:
        raise ValueError("Prázdný název kvalifikace.")
    for klic, hodnota in _LEGACY_KVALIFIKACE.items():
        if bez_diakritiky(t) == klic:
            return hodnota
    for kvalifikace in KATALOG_KVALIFIKACI:
        if bez_diakritiky(t) == bez_diakritiky(kvalifikace):
            return kvalifikace
    raise ValueError(
        "Kvalifikace '%s' není v katalogu. Povolené jsou jen kvalifikace z číselného seznamu." % text
    )


def text_katalogu_kvalifikaci():
    """Vrátí naformátovaný číselný seznam kvalifikací."""
    return "\n".join("  %2d) %s" % (i, k) for i, k in enumerate(KATALOG_KVALIFIKACI, start=1))


def parsuj_cisla(text, pocet, vychozi_vse=False):
    """Převede '1,3-5' na seřazený seznam indexů 0..pocet-1.

    Prázdný vstup znamená všechny (vychozi_vse=True), jinak chybu.
    """
    t = _klic(text)
    if not t:
        if vychozi_vse:
            return list(range(pocet))
        raise ValueError("Nic není vybráno.")
    if t in ("vse", "vsechny", "vsechno", "all"):
        return list(range(pocet))
    vysledek = []
    for token in str(text).replace(";", ",").replace(" ", ",").split(","):
        token = token.strip()
        if not token:
            continue
        if "-" in token:
            casti = token.split("-")
            if len(casti) != 2 or not casti[0].strip().isdigit() or not casti[1].strip().isdigit():
                raise ValueError("Neplatný rozsah '%s'." % token)
            od, do = int(casti[0]), int(casti[1])
            if od > do:
                raise ValueError("Rozsah '%s' je pozpátku." % token)
            cisla = list(range(od, do + 1))
        else:
            if not token.isdigit():
                raise ValueError("Neplatné číslo '%s'." % token)
            cisla = [int(token)]
        for cislo in cisla:
            if cislo < 1 or cislo > pocet:
                raise ValueError("Číslo %d není v nabídce (1 až %d)." % (cislo, pocet))
            vysledek.append(cislo - 1)
    if not vysledek:
        raise ValueError("Nic není vybráno.")
    return sorted(set(vysledek))


def _klic(text):
    return bez_diakritiky((text or "").strip()).lower()


def parsuj_kvalifikace(hodnota):
    """Převede čísla z katalogu (např. '1,3') nebo seznam názvů na kvalifikace.

    Řetězec musí obsahovat jen čísla / rozsahy z číselného katalogu; volný text
    není povolen. Prázdný řetězec znamená žádné kvalifikace.
    """
    if hodnota is None:
        return []
    if isinstance(hodnota, str):
        if not hodnota.strip() or hodnota.strip() == "-":
            return []
        indexy = parsuj_cisla(hodnota, len(KATALOG_KVALIFIKACI), vychozi_vse=False)
        return [KATALOG_KVALIFIKACI[i] for i in indexy]
    if isinstance(hodnota, (list, tuple, set)):
        vysledek = set()
        for polozka in hodnota:
            if isinstance(polozka, bool):
                raise ValueError("Neplatná kvalifikace.")
            if isinstance(polozka, int) or (isinstance(polozka, str) and polozka.strip().isdigit()):
                cislo = int(polozka)
                if 1 <= cislo <= len(KATALOG_KVALIFIKACI):
                    vysledek.add(KATALOG_KVALIFIKACI[cislo - 1])
                else:
                    raise ValueError("Číslo kvalifikace %s není v katalogu (1 až %d)." % (
                        polozka, len(KATALOG_KVALIFIKACI)))
            else:
                vysledek.add(normalizuj_kvalifikaci(polozka))
        return [k for k in KATALOG_KVALIFIKACI if k in vysledek]
    raise ValueError("Kvalifikace musí být zadané čísly z katalogu.")


def _kvalifikace_bezpecne(seznam):
    """Normalizuje kvalifikace z JSON; neznámé (staré) hodnoty přeskočí."""
    vysledek = []
    for polozka in seznam or []:
        try:
            kval = normalizuj_kvalifikaci(polozka)
        except ValueError:
            continue
        if kval not in vysledek:
            vysledek.append(kval)
    return [k for k in KATALOG_KVALIFIKACI if k in vysledek]


_TELEFON_ZNAKY = set("+0123456789 -()")


def validuj_telefon(text):
    """Zkontroluje telefon (jen číslice, +, mezery, pomlčky, závorky; min. 6 číslic)."""
    telefon = (text or "").strip()
    if not telefon:
        raise ValueError("Telefon nesmí být prázdný.")
    if any(znak not in _TELEFON_ZNAKY for znak in telefon):
        raise ValueError("Neplatný telefon '%s'. Povolené jsou jen číslice, +, mezery, pomlčky a závorky." % telefon)
    pocet_cislic = sum(1 for znak in telefon if znak.isdigit())
    if pocet_cislic < 6 or pocet_cislic > 15:
        raise ValueError("Telefon musí mít 6 až 15 číslic (např. +420 777 123 456).")
    return telefon


_EMAIL_VZOR = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validuj_email(text):
    """Základní kontrola e-mailu (něco@neco.tečka)."""
    email = (text or "").strip()
    if not email:
        raise ValueError("E-mail nesmí být prázdný.")
    if not _EMAIL_VZOR.match(email):
        raise ValueError("Neplatný e-mail '%s'. Použij tvar jmeno@example.cz." % email)
    return email


def bezpecny_nazev_souboru(text, vychozi="projekt"):
    znaky = []
    for znak in text.strip():
        if znak.isalnum() or znak in ("-", "_"):
            znaky.append(znak)
        elif znak.isspace():
            znaky.append("_")
    nazev = "".join(znaky).strip("._")
    return nazev or vychozi


class Doktor:
    """Jeden lékař včetně telefonu, e-mailu, kvalifikací, dostupnosti a volna."""

    def __init__(self, id, jmeno, prijmeni, telefon="", email="", kvalifikace=None,
                 dostupnost=None, volna=None):
        self.id = int(id)
        self.jmeno = jmeno
        self.prijmeni = prijmeni
        self.telefon = telefon or ""
        self.email = email or ""
        self.kvalifikace = _kvalifikace_bezpecne(kvalifikace or [])
        if dostupnost is None:
            self.dostupnost = [set(range(7)), set(range(7))]
        else:
            self.dostupnost = [set(dostupnost[0]), set(dostupnost[1])]
        self.volna = []
        for polozka in volna or []:
            od = polozka["od"]
            do = polozka["do"]
            if isinstance(od, str):
                od = parsuj_datum(od)
            if isinstance(do, str):
                do = parsuj_datum(do)
            smena = polozka.get("smena")
            if smena is not None:
                smena = int(smena)
            self.volna.append({"od": od, "do": do, "smena": smena})

    @property
    def nazev(self):
        return ("%s %s" % (self.jmeno, self.prijmeni)).strip()

    @property
    def telefon_text(self):
        return self.telefon if self.telefon else "neuveden"

    @property
    def email_text(self):
        return self.email if self.email else "neuveden"

    @property
    def kvalifikace_text(self):
        return ", ".join(self.kvalifikace) if self.kvalifikace else "-"

    def je_dostupny(self, datum, smena):
        """Zda může lékař v dané datum na daný typ směny (0=denní, 1=noční)."""
        if datum.weekday() not in self.dostupnost[smena]:
            return False
        for volno in self.volna:
            if volno["od"] <= datum <= volno["do"] and volno["smena"] in (None, smena):
                return False
        return True

    def popis_dostupnosti(self):
        zaklad = "denní: %s | noční: %s" % (
            text_dnu_v_tydnu(self.dostupnost[DENNI]),
            text_dnu_v_tydnu(self.dostupnost[NOCNI]),
        )
        if self.volna:
            volna_text = []
            for v in self.volna:
                if v["smena"] is None:
                    smena = "vše"
                else:
                    smena = "denní" if v["smena"] == DENNI else "noční"
                if v["od"] == v["do"]:
                    obdobi = format_datum(v["od"])
                else:
                    obdobi = "%s – %s" % (format_datum(v["od"]), format_datum(v["do"]))
                volna_text.append("%s (%s)" % (obdobi, smena))
            zaklad += " | volno: " + ", ".join(volna_text)
        return zaklad

    def to_dict(self):
        return {
            "id": self.id,
            "jmeno": self.jmeno,
            "prijmeni": self.prijmeni,
            "telefon": self.telefon,
            "email": self.email,
            "kvalifikace": list(self.kvalifikace),
            "dostupnost": [sorted(self.dostupnost[DENNI]), sorted(self.dostupnost[NOCNI])],
            "volna": [
                {"od": v["od"].isoformat(), "do": v["do"].isoformat(), "smena": v["smena"]}
                for v in self.volna
            ],
        }

    @classmethod
    def from_dict(cls, data):
        telefon = data.get("telefon", "")
        email = data.get("email", "")
        if not telefon and not email and data.get("kontakt"):
            # Migrace staršího formátu s jedním kontaktem (rozpozná e-mail / telefon).
            stary = str(data.get("kontakt", "")).strip()
            if "@" in stary:
                email = stary
            elif any(znak.isdigit() for znak in stary):
                telefon = stary
        return cls(
            data["id"], data.get("jmeno", ""), data.get("prijmeni", ""),
            telefon, email, data.get("kvalifikace", []),
            data.get("dostupnost"), data.get("volna", []),
        )


class Rozpis:
    """Vygenerovaný nebo ručně upravený rozpis uložený v projektu."""

    def __init__(self, id, nazev, vytvoreno, start, pocet_dni, vybrani_ids, tymy,
                 problemy=None, skore=0, zdroj="vygenerováno"):
        self.id = int(id)
        self.nazev = nazev
        if isinstance(vytvoreno, str):
            try:
                vytvoreno = datetime.fromisoformat(vytvoreno)
            except ValueError:
                vytvoreno = datetime.now()
        self.vytvoreno = vytvoreno
        if isinstance(start, str):
            start = date.fromisoformat(start)
        self.start = start
        self.pocet_dni = int(pocet_dni)
        self.vybrani_ids = [int(i) for i in vybrani_ids]
        self.tymy = [list(tym) for tym in tymy]
        while len(self.tymy) < 2 * self.pocet_dni:
            self.tymy.append([])
        self.tymy = self.tymy[:2 * self.pocet_dni]
        self.problemy = list(problemy or [])
        self.skore = int(skore)
        self.zdroj = zdroj

    @property
    def platny(self):
        return not self.problemy

    @property
    def obdobi_text(self):
        return format_obdobi(self.start, self.pocet_dni)

    def to_dict(self):
        return {
            "id": self.id,
            "nazev": self.nazev,
            "vytvoreno": self.vytvoreno.isoformat(timespec="seconds"),
            "start": self.start.isoformat(),
            "pocet_dni": self.pocet_dni,
            "vybrani_ids": list(self.vybrani_ids),
            "tymy": [list(t) for t in self.tymy],
            "problemy": list(self.problemy),
            "skore": self.skore,
            "zdroj": self.zdroj,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            data["id"], data.get("nazev", ""), data.get("vytvoreno", datetime.now()),
            data["start"], data["pocet_dni"], data.get("vybrani_ids", []),
            data.get("tymy", []), data.get("problemy", []), data.get("skore", 0),
            data.get("zdroj", "vygenerováno"),
        )


class Projekt:
    """Celý uživatelský projekt (nemocnice): lékaři, pravidla a rozpisy."""

    VERZE = 1

    def __init__(self, nazev="Moje nemocnice"):
        self.nazev = nazev
        self.dalsi_id_doktora = 1
        self.dalsi_id_rozpisu = 1
        self.doktori = []
        self.max_denne = 1
        self.po_noci = True
        self.obsazeni = {
            "DENNI": {"vsedni": 1, "vikend": 1},
            "NOCNI": {"vsedni": 1, "vikend": 1},
        }
        self.pocty = []       # počty služeb lékařů (min/max, týden/celkem, typ)
        self.serie = []       # max. dny/noci po sobě
        self.dvojice = []     # nesmi_spolu / spolu_jen
        self.spolecnici = []  # lékař A jen s někým z uvedených
        self.pozadavky = []   # požadavky na kvalifikaci na směně
        self.preference = []  # měkké preference (skóre)
        self.procesy = max(1, min(8, os.cpu_count() or 2))
        self.rozpisy = []

    # ------------------------------------------------------------------
    # Lékaři
    # ------------------------------------------------------------------

    def najdi_doktora(self, id_doktora):
        for doktor in self.doktori:
            if doktor.id == id_doktora:
                return doktor
        return None

    def najdi_rozpis(self, id_rozpisu):
        for rozpis in self.rozpisy:
            if rozpis.id == id_rozpisu:
                return rozpis
        return None

    def _kontrola_jmena(self, jmeno, prijmeni, id_vynaty=None):
        jmeno = jmeno.strip()
        prijmeni = prijmeni.strip()
        if not jmeno:
            raise ValueError("Jméno nesmí být prázdné.")
        if not prijmeni:
            raise ValueError("Příjmení nesmí být prázdné.")
        nove = bez_diakritiky(("%s %s" % (jmeno, prijmeni)).strip()).lower()
        for doktor in self.doktori:
            if doktor.id == id_vynaty:
                continue
            stavajici = bez_diakritiky(doktor.nazev).lower()
            if stavajici == nove:
                raise ValueError("Lékař '%s %s' už v projektu je. Použij jiné jméno (třeba střední jméno)." % (
                    jmeno, prijmeni))
        return jmeno, prijmeni

    def pridej_doktora(self, jmeno, prijmeni, telefon="", email="", kvalifikace=None):
        jmeno, prijmeni = self._kontrola_jmena(jmeno, prijmeni)
        telefon = validuj_telefon(telefon)
        email = validuj_email(email)
        kvalifikace = parsuj_kvalifikace(kvalifikace) if kvalifikace is not None else []
        doktor = Doktor(
            self.dalsi_id_doktora, jmeno, prijmeni, telefon, email, kvalifikace=kvalifikace,
        )
        self.dalsi_id_doktora += 1
        self.doktori.append(doktor)
        return doktor

    def uprav_doktora(self, id_doktora, jmeno=None, prijmeni=None, telefon=None, email=None,
                      kvalifikace=None):
        doktor = self.najdi_doktora(id_doktora)
        if doktor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % id_doktora)
        nove_jmeno = doktor.jmeno if jmeno is None else jmeno
        nove_prijmeni = doktor.prijmeni if prijmeni is None else prijmeni
        nove_jmeno, nove_prijmeni = self._kontrola_jmena(nove_jmeno, nove_prijmeni, id_vynaty=id_doktora)
        novy_telefon = doktor.telefon if telefon is None else validuj_telefon(telefon)
        novy_email = doktor.email if email is None else validuj_email(email)
        nove_kvalifikace = doktor.kvalifikace if kvalifikace is None else parsuj_kvalifikace(kvalifikace)
        doktor.jmeno = nove_jmeno
        doktor.prijmeni = nove_prijmeni
        doktor.telefon = novy_telefon
        doktor.email = novy_email
        doktor.kvalifikace = list(nove_kvalifikace)
        return doktor

    def rozpisy_s_doktorem(self, id_doktora):
        return [r for r in self.rozpisy if any(id_doktora in tym for tym in r.tymy)]

    def smaz_doktora(self, id_doktora):
        """Smaže lékaře i pravidla, která na něj odkazují. Vrátí počet smazaných pravidel."""
        doktor = self.najdi_doktora(id_doktora)
        if doktor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % id_doktora)
        pouziti = self.rozpisy_s_doktorem(id_doktora)
        if pouziti:
            raise ValueError(
                "Lékař je použit v rozpisu č. %s. Nejdřív tyto rozpisy smaž (R → S)." %
                ", ".join(str(r.id) for r in pouziti)
            )
        smazano = 0
        for seznam in (self.pocty, self.serie, self.dvojice, self.spolecnici, self.preference):
            novy = []
            for pravidlo in seznam:
                if pravidlo.get("doktor") == id_doktora or pravidlo.get("doktor1") == id_doktora \
                        or pravidlo.get("doktor2") == id_doktora:
                    smazano += 1
                    continue
                if "spolecnici" in pravidlo and id_doktora in pravidlo["spolecnici"]:
                    pravidlo["spolecnici"] = [i for i in pravidlo["spolecnici"] if i != id_doktora]
                    if not pravidlo["spolecnici"]:
                        smazano += 1
                        continue
                novy.append(pravidlo)
            if seznam is self.pocty:
                self.pocty = novy
            elif seznam is self.serie:
                self.serie = novy
            elif seznam is self.dvojice:
                self.dvojice = novy
            elif seznam is self.spolecnici:
                self.spolecnici = novy
            else:
                self.preference = novy
        self.doktori.remove(doktor)
        return smazano

    def nastav_dostupnost(self, id_doktora, denni, nocni):
        """Nastaví obě směny najednou. Lékař nesmí mít obě směny úplně zakázané."""
        doktor = self.najdi_doktora(id_doktora)
        if doktor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % id_doktora)
        denni = set(denni)
        nocni = set(nocni)
        for dny in (denni, nocni):
            for den in dny:
                if not isinstance(den, int) or den < 0 or den > 6:
                    raise ValueError("Neplatný den v týdnu (0 = pondělí až 6 = neděle).")
        if not denni and not nocni:
            raise ValueError(
                "Lékař nemůže pracovat ani na jedné směně. Povol mu alespoň jeden den "
                "alespoň pro denní nebo noční směnu."
            )
        doktor.dostupnost[DENNI] = denni
        doktor.dostupnost[NOCNI] = nocni
        return doktor

    def dostupnost_doktora(self, id_doktora, smena, dny):
        """Změní dostupnost jen jedné směny; druhá zůstane, jak byla."""
        doktor = self.najdi_doktora(id_doktora)
        if doktor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % id_doktora)
        if smena not in (DENNI, NOCNI):
            raise ValueError("Neplatná směna.")
        denni = set(dny) if smena == DENNI else set(doktor.dostupnost[DENNI])
        nocni = set(dny) if smena == NOCNI else set(doktor.dostupnost[NOCNI])
        return self.nastav_dostupnost(id_doktora, denni, nocni)

    def pridej_volno(self, id_doktora, od, do, smena=None):
        doktor = self.najdi_doktora(id_doktora)
        if doktor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % id_doktora)
        if do < od:
            raise ValueError("Konec volna (%s) je před začátkem (%s)." % (format_datum(do), format_datum(od)))
        if smena is not None and smena not in (DENNI, NOCNI):
            raise ValueError("Neplatný typ směny.")
        doktor.volna.append({"od": od, "do": do, "smena": smena})
        return doktor.volna[-1]

    def smaz_volno(self, id_doktora, poradi):
        doktor = self.najdi_doktora(id_doktora)
        if doktor is None:
            raise ValueError("Lékař s číslem %s neexistuje." % id_doktora)
        if poradi < 1 or poradi > len(doktor.volna):
            raise ValueError("Volno s číslem %d neexistuje." % poradi)
        return doktor.volna.pop(poradi - 1)

    # ------------------------------------------------------------------
    # Výběr lékařů, obsazení a převody na Konfiguraci
    # ------------------------------------------------------------------

    def vybrani_doktori(self, vybrani_ids):
        mnozina = set(vybrani_ids)
        vybrani = [d for d in self.doktori if d.id in mnozina]
        if len(vybrani) != len(mnozina):
            raise ValueError("Někteří vybraní lékaři v projektu neexistují.")
        if not vybrani:
            raise ValueError("Musíš vybrat alespoň jednoho lékaře.")
        return vybrani

    def pocet_pozadovany(self, datum, smena):
        den_v_tydnu = "vikend" if datum.weekday() >= 5 else "vsedni"
        return int(self.obsazeni[SMENY[smena]][den_v_tydnu])

    def sestav_konfiguraci(self, start, pocet_dni, vybrani_ids, procesy=None):
        """Převede projekt a zvolené období na Konfiguraci pro hledač.

        Dostupnost lékařů (týdenní dny i volna) se převede na pravidla
        zakaz_smena, projektová pravidla na pravidla hledače.
        """
        if not isinstance(start, date):
            raise ValueError("Začátek období musí být datum.")
        if pocet_dni < 1 or pocet_dni > 366:
            raise ValueError("Počet dní musí být 1 až 366.")
        vybrani = self.vybrani_doktori(vybrani_ids)
        popis = "Projekt: %s | %s" % (self.nazev, format_obdobi(start, pocet_dni))
        k = Konfigurace(popis, start, pocet_dni)
        k.lekari = [d.nazev for d in vybrani]
        k.index_lekari = {d.nazev: i for i, d in enumerate(vybrani)}
        k.kvalifikace = [set(d.kvalifikace) for d in vybrani]
        for den in range(pocet_dni):
            datum = start + timedelta(days=den)
            k.pocty[den][DENNI] = self.pocet_pozadovany(datum, DENNI)
            k.pocty[den][NOCNI] = self.pocet_pozadovany(datum, NOCNI)
        k.popisy_pokryti = [
            "Denní směna: všední %d, víkend %d" % (
                self.obsazeni["DENNI"]["vsedni"], self.obsazeni["DENNI"]["vikend"]),
            "Noční směna: všední %d, víkend %d" % (
                self.obsazeni["NOCNI"]["vsedni"], self.obsazeni["NOCNI"]["vikend"]),
        ]

        pravidla = []
        if self.max_denne:
            pravidla.append(Pravidlo("max_denne", "max. %d služba na den" % self.max_denne, 0, maximum=self.max_denne))
        if self.po_noci:
            pravidla.append(Pravidlo("po_noci", "po noční žádná denní", 0))

        # Dostupnost: týdenní dny + konkrétní volna.
        for index, doktor in enumerate(vybrani):
            for smena in (DENNI, NOCNI):
                zakazane = set()
                for den in range(pocet_dni):
                    datum = start + timedelta(days=den)
                    if not doktor.je_dostupny(datum, smena):
                        zakazane.add(den)
                if zakazane:
                    pravidla.append(Pravidlo(
                        "zakaz_smena", "dostupnost %s (%s)" % (doktor.nazev, SMENY[smena]), 0,
                        doktor=index, smena=smena, dny=zakazane,
                    ))

        index_podle_id = {d.id: i for i, d in enumerate(vybrani)}
        for pravidlo in self.pocty:
            if pravidlo["doktor"] not in index_podle_id:
                continue
            typ = None if pravidlo["typ"] == "vse" else (DENNI if pravidlo["typ"] == "DENNI" else NOCNI)
            pravidla.append(Pravidlo(
                "pocet", "počet služeb (%s)" % self.najdi_doktora(pravidlo["doktor"]).nazev, 0,
                doktor=index_podle_id[pravidlo["doktor"]], druh=pravidlo["druh"],
                cislo=int(pravidlo["cislo"]), oblast=pravidlo["oblast"], typ=typ,
            ))
        for pravidlo in self.serie:
            if pravidlo["doktor"] not in index_podle_id:
                continue
            pravidla.append(Pravidlo(
                "serie", "série (%s)" % self.najdi_doktora(pravidlo["doktor"]).nazev, 0,
                doktor=index_podle_id[pravidlo["doktor"]], druh=pravidlo["druh"],
                maximum=int(pravidlo["cislo"]),
            ))
        for pravidlo in self.dvojice:
            if pravidlo["doktor1"] not in index_podle_id or pravidlo["doktor2"] not in index_podle_id:
                continue
            i1 = index_podle_id[pravidlo["doktor1"]]
            i2 = index_podle_id[pravidlo["doktor2"]]
            if pravidlo["druh"] == "nesmi_spolu":
                pravidla.append(Pravidlo("nesmi_spolu", "dvojice nesmí spolu", 0, doktor1=i1, doktor2=i2))
            else:
                dny = rozsah_na_dny(k, pravidlo.get("dny", "vse"))
                pravidla.append(Pravidlo(
                    "spolu_jen", "dvojice spolu jen (%s)" % NAZVY_ROZSAHU.get(pravidlo.get("dny", "vse")), 0,
                    doktor1=i1, doktor2=i2, dny=dny,
                ))
        for pravidlo in self.spolecnici:
            if pravidlo["doktor"] not in index_podle_id:
                continue
            spolecnici = tuple(index_podle_id[i] for i in pravidlo["spolecnici"] if i in index_podle_id)
            pravidla.append(Pravidlo(
                "spolecnik", "společník (%s)" % self.najdi_doktora(pravidlo["doktor"]).nazev, 0,
                doktor=index_podle_id[pravidlo["doktor"]], spolecnici=spolecnici,
            ))
        for pravidlo in self.pozadavky:
            smena = DENNI if pravidlo["smena"] == "DENNI" else NOCNI
            dny = rozsah_na_dny(k, pravidlo.get("dny", "vse"))
            k.pozadavky.append({
                "smena": smena, "dny": dny, "kvalifikace": pravidlo["kvalifikace"],
                "minimum": int(pravidlo["minimum"]), "radek": 0,
                "popis": "pozadavek %s %s %s min %d" % (
                    pravidlo["smena"], pravidlo.get("dny", "vse"), pravidlo["kvalifikace"],
                    int(pravidlo["minimum"])),
            })
            k.popisy_pozadavku.append(k.pozadavky[-1]["popis"])
        for pravidlo in self.preference:
            if pravidlo["doktor"] not in index_podle_id:
                continue
            smena = DENNI if pravidlo["smena"] == "DENNI" else NOCNI
            dny = rozsah_na_dny(k, pravidlo.get("dny", "vse"))
            pravidla.append(Pravidlo(
                "preference", "preference (%s)" % self.najdi_doktora(pravidlo["doktor"]).nazev, 0,
                doktor=index_podle_id[pravidlo["doktor"]], smena=smena, dny=dny,
            ))

        k.pravidla = pravidla
        k.nastaveni = {"procesy": int(procesy or self.procesy)}
        return k

    # ------------------------------------------------------------------
    # Rozpisy
    # ------------------------------------------------------------------

    def _tymy_ids_na_indexy(self, tymy_ids, vybrani_ids):
        vybrani = self.vybrani_doktori(vybrani_ids)
        index_podle_id = {d.id: i for i, d in enumerate(vybrani)}
        tymy = []
        chybi = set()
        for tym in tymy_ids:
            indexy = []
            for id_doktora in tym:
                if id_doktora in index_podle_id:
                    indexy.append(index_podle_id[id_doktora])
                else:
                    chybi.add(id_doktora)
            tymy.append(tuple(indexy))
        return tymy, chybi

    def _tymy_indexu_na_id(self, tymy_index, vybrani_ids):
        vybrani = self.vybrani_doktori(vybrani_ids)
        return [[vybrani[i].id for i in tym] for tym in tymy_index]

    def pridej_rozpis(self, start, pocet_dni, vybrani_ids, tymy_ids, skore=0,
                      zdroj="vygenerováno", nazev=None):
        if nazev is None:
            nazev = "Rozpis č. %d" % self.dalsi_id_rozpisu
        rozpis = Rozpis(
            self.dalsi_id_rozpisu, nazev, datetime.now(), start, pocet_dni,
            vybrani_ids, tymy_ids, problemy=[], skore=skore, zdroj=zdroj,
        )
        self.dalsi_id_rozpisu += 1
        self.rozpisy.append(rozpis)
        self.zkontroluj_rozpis(rozpis)
        return rozpis

    def pridej_rozpis_ze_vysledku(self, start, pocet_dni, vybrani_ids, tymy_index, skore=0, zdroj="vygenerováno"):
        tymy_ids = self._tymy_indexu_na_id(tymy_index, vybrani_ids)
        return self.pridej_rozpis(start, pocet_dni, vybrani_ids, tymy_ids, skore=skore, zdroj=zdroj)

    def smaz_rozpis(self, id_rozpisu):
        rozpis = self.najdi_rozpis(id_rozpisu)
        if rozpis is None:
            raise ValueError("Rozpis s číslem %s neexistuje." % id_rozpisu)
        self.rozpisy.remove(rozpis)

    def zkontroluj_rozpis(self, rozpis):
        """Aktualizuje rozpis.problemy a rozpis.skore podle aktuálních pravidel."""
        try:
            k = self.sestav_konfiguraci(rozpis.start, rozpis.pocet_dni, rozpis.vybrani_ids)
            tymy_index, chybi = self._tymy_ids_na_indexy(rozpis.tymy, rozpis.vybrani_ids)
        except ValueError as chyba:
            rozpis.problemy = [str(chyba)]
            return rozpis.problemy
        problemy = []
        if chybi:
            problemy.append("Rozpis obsahuje neexistujícího lékaře (ID %s)." % ", ".join(map(str, sorted(chybi))))
        problemy.extend(zkontroluj_tymy(k, tymy_index))
        rozpis.problemy = problemy
        rozpis.skore = ohodnot_rozpis(k, tymy_index)
        return problemy

    # ------------------------------------------------------------------
    # Uložení a načtení projektu (JSON)
    # ------------------------------------------------------------------

    def to_dict(self):
        return {
            "verze": self.VERZE,
            "nazev": self.nazev,
            "dalsi_id_doktora": self.dalsi_id_doktora,
            "dalsi_id_rozpisu": self.dalsi_id_rozpisu,
            "doktori": [d.to_dict() for d in self.doktori],
            "max_denne": self.max_denne,
            "po_noci": self.po_noci,
            "obsazeni": self.obsazeni,
            "pocty": self.pocty,
            "serie": self.serie,
            "dvojice": self.dvojice,
            "spolecnici": self.spolecnici,
            "pozadavky": self.pozadavky,
            "preference": self.preference,
            "procesy": self.procesy,
            "rozpisy": [r.to_dict() for r in self.rozpisy],
        }

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Soubor projektu nemá správný formát.")
        projekt = cls(nazev=data.get("nazev", "Moje nemocnice"))
        projekt.doktori = [Doktor.from_dict(d) for d in data.get("doktori", [])]
        projekt.dalsi_id_doktora = max(
            int(data.get("dalsi_id_doktora", 1)),
            max((d.id for d in projekt.doktori), default=0) + 1,
        )
        projekt.rozpisy = [Rozpis.from_dict(r) for r in data.get("rozpisy", [])]
        projekt.dalsi_id_rozpisu = max(
            int(data.get("dalsi_id_rozpisu", 1)),
            max((r.id for r in projekt.rozpisy), default=0) + 1,
        )
        projekt.max_denne = int(data.get("max_denne", 1))
        projekt.po_noci = bool(data.get("po_noci", True))
        obsazeni = data.get("obsazeni", {})
        for smena in ("DENNI", "NOCNI"):
            for den_v_tydnu in ("vsedni", "vikend"):
                hodnota = 1
                if isinstance(obsazeni.get(smena), dict):
                    hodnota = int(obsazeni[smena].get(den_v_tydnu, 1))
                projekt.obsazeni[smena][den_v_tydnu] = hodnota
        projekt.pocty = list(data.get("pocty", []))
        projekt.serie = list(data.get("serie", []))
        projekt.dvojice = list(data.get("dvojice", []))
        projekt.spolecnici = list(data.get("spolecnici", []))
        projekt.pozadavky = []
        for pozadavek in data.get("pozadavky", []):
            pozadavek = dict(pozadavek)
            try:
                pozadavek["kvalifikace"] = normalizuj_kvalifikaci(pozadavek.get("kvalifikace", ""))
            except ValueError:
                continue
            projekt.pozadavky.append(pozadavek)
        projekt.preference = list(data.get("preference", []))
        projekt.procesy = max(1, min(128, int(data.get("procesy", projekt.procesy))))
        return projekt

    def uloz(self, cesta):
        slozka = os.path.dirname(os.path.abspath(cesta))
        if slozka:
            os.makedirs(slozka, exist_ok=True)
        docasna = cesta + ".tmp"
        with open(docasna, "w", encoding="utf-8") as soubor:
            json.dump(self.to_dict(), soubor, ensure_ascii=False, indent=2)
            soubor.write("\n")
        os.replace(docasna, cesta)

    @classmethod
    def nacti(cls, cesta):
        try:
            with open(cesta, "r", encoding="utf-8") as soubor:
                data = json.load(soubor)
        except FileNotFoundError:
            raise ValueError("Soubor projektu '%s' neexistuje." % cesta)
        except (OSError, json.JSONDecodeError) as chyba:
            raise ValueError("Soubor projektu '%s' se nepodařilo načíst: %s" % (cesta, chyba))
        try:
            return cls.from_dict(data)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as chyba:
            raise ValueError("Soubor projektu '%s' je poškozený: %s" % (cesta, chyba))


def seznam_projektu(slozka):
    """Vrátí seřazené cesty k souborům projektů (.json) ve složce."""
    if not os.path.isdir(slozka):
        return []
    return sorted(
        os.path.join(slozka, nazev)
        for nazev in os.listdir(slozka)
        if nazev.lower().endswith(".json") and os.path.isfile(os.path.join(slozka, nazev))
    )
