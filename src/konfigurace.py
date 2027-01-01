"""Načítání a kontrola textové konfigurace nemocnice.

Konfigurace je obyčejný textový soubor (UTF-8). Řádky začínající znakem #
jsou komentáře. Chyby se hlásí spolu s číslem řádku, aby se dal soubor
snadno opravit.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import unicodedata
from datetime import date, timedelta

# Typy směn mají v programu pevné pořadí: 0 = denní, 1 = noční.
SMENY = ("DENNI", "NOCNI")
DENNI = 0
NOCNI = 1

# České názvy dnů v týdnu bez diakritiky (pondělí = 0, ...).
DNY_V_TYDNU = {
    "pondeli": 0,
    "utery": 1,
    "streda": 2,
    "ctvrtek": 3,
    "patek": 4,
    "sobota": 5,
    "nedele": 6,
}

NAZVY_DNU = ("pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle")


class ChybaKonfigurace(Exception):
    """Chyba v konfiguračním souboru nebo při jeho načítání."""

    def __init__(self, zprava, radek=None, soubor=None):
        self.zprava = zprava
        self.radek = radek
        self.soubor = soubor
        casti = []
        if soubor:
            casti.append(str(soubor))
        if radek is not None:
            casti.append("řádek %d" % radek)
        if casti:
            super().__init__("%s: %s" % (": ".join(casti), zprava))
        else:
            super().__init__(zprava)


class Pravidlo:
    """Jedno pravidlo nebo požadavek načtený z konfigurace.

    Význam hodnot v self.udaje závisí na typu pravidla (self.typ).
    """

    def __init__(self, typ_pravidla, popis, radek, **udaje):
        self.typ = typ_pravidla
        self.popis = popis
        self.radek = radek
        self.udaje = udaje


class Konfigurace:
    """Datový model zadání: lékaři, období, obsazení směn a pravidla."""

    def __init__(self, cesta, zacatek, pocet_dni):
        self.zdroj = cesta
        self.zacatek = zacatek
        self.pocet_dni = pocet_dni
        self.lekari = []
        self.index_lekari = {}
        self.kvalifikace = []
        self.pokryti = []
        self.pozadavky = []
        self.pravidla = []
        self.pocty = [[0, 0] for _ in range(pocet_dni)]
        self.nastaveni = {}
        self.popisy_pokryti = []
        self.popisy_pozadavku = []
        # Naplní funkce priprav_kandidaty() v modulu hledac.py.
        self.kandidati = None

    def popis(self):
        """Vrátí přehledné řádky s obsahem načtené konfigurace."""
        konec = self.zacatek + timedelta(days=self.pocet_dni - 1)
        if self.pocet_dni == 1:
            pocet_text = "1 den"
        elif self.pocet_dni <= 4:
            pocet_text = "%d dny" % self.pocet_dni
        else:
            pocet_text = "%d dní" % self.pocet_dni
        radky = [
            "Konfigurace: %s" % self.zdroj,
            "Období: %s až %s (%s)" % (
                self.zacatek.strftime("%d.%m.%Y"),
                konec.strftime("%d.%m.%Y"),
                pocet_text,
            ),
        ]
        lekari_text = []
        for i, jmeno in enumerate(self.lekari):
            kval = sorted(self.kvalifikace[i])
            if kval:
                lekari_text.append("%s (%s)" % (jmeno, ", ".join(kval)))
            else:
                lekari_text.append(jmeno)
        radky.append("Lékaři (%d): %s" % (len(self.lekari), ", ".join(lekari_text)))
        if self.popisy_pokryti:
            radky.append("Pokrytí směn:")
            for popis in self.popisy_pokryti:
                radky.append("  " + popis)
        if self.popisy_pozadavku:
            radky.append("Požadavky na kvalifikaci:")
            for popis in self.popisy_pozadavku:
                radky.append("  " + popis)
        if self.pravidla:
            radky.append("Pravidla (%d):" % len(self.pravidla))
            for i, pravidlo in enumerate(self.pravidla, start=1):
                radky.append("  %d) %s" % (i, pravidlo.popis))
        else:
            radky.append("Pravidla: žádná")
        return radky


def bez_diakritiky(text):
    """Vrátí text malými písmeny a bez diakritiky (pro klíčová slova)."""
    rozlozeny = unicodedata.normalize("NFD", str(text))
    return "".join(znak for znak in rozlozeny if unicodedata.category(znak) != "Mn").lower()


def text_lekaru(pocet):
    """Správný český tvar: 1 lékař, 2 lékaři, 5 lékařů."""
    pocet = int(pocet)
    if pocet == 1:
        return "1 lékař"
    if 2 <= pocet <= 4:
        return "%d lékaři" % pocet
    return "%d lékařů" % pocet


def _doktor_index(konfigurace, jmeno, cislo_radku, text_radku):
    if jmeno not in konfigurace.index_lekari:
        raise ChybaKonfigurace(
            "Neznámý lékař '%s' (musí být zadán řádkem 'lekar %s')." % (jmeno, jmeno),
            cislo_radku,
            konfigurace.zdroj,
        )
    return konfigurace.index_lekari[jmeno]


def _smena_index(token, cislo_radku, soubor):
    klic = bez_diakritiky(token)
    if klic == "denni":
        return DENNI
    if klic == "nocni":
        return NOCNI
    raise ChybaKonfigurace(
        "Neznámá směna '%s' (povolené hodnoty: DENNI, NOCNI)." % token,
        cislo_radku,
        soubor,
    )


def _dny_ze_seznamu(tokeny, zacatek, pocet_dni, cislo_radku, soubor):
    """Převede seznam tokenů (bez 'krome') na množinu indexů dní 0..N-1."""
    vysledek = set()
    for puvodni in tokeny:
        token = bez_diakritiky(puvodni)
        if token == "vse":
            vysledek.update(range(pocet_dni))
        elif token in DNY_V_TYDNU:
            pozadovany_den = DNY_V_TYDNU[token]
            for i in range(pocet_dni):
                if (zacatek + timedelta(days=i)).weekday() == pozadovany_den:
                    vysledek.add(i)
        elif token == "vikend":
            for i in range(pocet_dni):
                if (zacatek + timedelta(days=i)).weekday() >= 5:
                    vysledek.add(i)
        elif token == "vsedni":
            for i in range(pocet_dni):
                if (zacatek + timedelta(days=i)).weekday() <= 4:
                    vysledek.add(i)
        elif token.startswith("den:"):
            hodnota = token[4:]
            if not hodnota.isdigit():
                raise ChybaKonfigurace(
                    "Neplatný výraz dne '%s' (správně např. den:5)." % puvodni,
                    cislo_radku, soubor,
                )
            den = int(hodnota)
            if den < 1 or den > pocet_dni:
                raise ChybaKonfigurace(
                    "Den %d je mimo období 1..%d." % (den, pocet_dni),
                    cislo_radku, soubor,
                )
            vysledek.add(den - 1)
        elif token.startswith("dny:"):
            hodnota = token[4:]
            casti = hodnota.split("-")
            if len(casti) != 2 or not casti[0].isdigit() or not casti[1].isdigit():
                raise ChybaKonfigurace(
                    "Neplatný výraz dne '%s' (správně např. dny:8-14)." % puvodni,
                    cislo_radku, soubor,
                )
            od = int(casti[0])
            do = int(casti[1])
            if od < 1 or do < od or do > pocet_dni:
                raise ChybaKonfigurace(
                    "Rozsah dní %d-%d je mimo období 1..%d." % (od, do, pocet_dni),
                    cislo_radku, soubor,
                )
            vysledek.update(range(od - 1, do))
        elif token.startswith("tyden:"):
            hodnota = token[6:]
            if not hodnota.isdigit() or int(hodnota) < 1:
                raise ChybaKonfigurace(
                    "Neplatný výraz dne '%s' (správně např. tyden:2)." % puvodni,
                    cislo_radku, soubor,
                )
            tyden = int(hodnota)
            od = (tyden - 1) * 7 + 1
            if od > pocet_dni:
                raise ChybaKonfigurace(
                    "Týden %d je mimo období (%d dní)." % (tyden, pocet_dni),
                    cislo_radku, soubor,
                )
            do = min(tyden * 7, pocet_dni)
            vysledek.update(range(od - 1, do))
        elif token.startswith("posledni_") and token.endswith("_mesice"):
            nazev_dne = token[len("posledni_"):-len("_mesice")]
            if nazev_dne not in DNY_V_TYDNU:
                raise ChybaKonfigurace(
                    "Neznámý výraz dne '%s'." % puvodni,
                    cislo_radku, soubor,
                )
            pozadovany_den = DNY_V_TYDNU[nazev_dne]
            for i in range(pocet_dni):
                datum = zacatek + timedelta(days=i)
                dalsi_tyden = datum + timedelta(days=7)
                if datum.weekday() == pozadovany_den and dalsi_tyden.month != datum.month:
                    vysledek.add(i)
        else:
            raise ChybaKonfigurace(
                "Neznámý výraz dne '%s' (použij např. pondeli, vikend, vsedni, "
                "den:5, dny:8-14, tyden:2, vse, posledni_pondeli_mesice)." % puvodni,
                cislo_radku, soubor,
            )
    return vysledek


def nacti_vyraz_dnu(tokeny, zacatek, pocet_dni, cislo_radku=None, soubor=None):
    """Převede výraz dne (i s částí 'krome') na množinu indexů dní."""
    if not tokeny:
        raise ChybaKonfigurace("Chybí výraz dne.", cislo_radku, soubor)
    male = [bez_diakritiky(t) for t in tokeny]
    if "krome" in male:
        if male.count("krome") > 1:
            raise ChybaKonfigurace("Slovo 'krome' může být ve výrazu dne jen jednou.", cislo_radku, soubor)
        pozice = male.index("krome")
        zaklad = tokeny[:pozice]
        vyjimky = tokeny[pozice + 1:]
        if not zaklad or not vyjimky:
            raise ChybaKonfigurace("Výraz 'krome' musí mít dny před i po sobě (např. pondeli krome den:22).", cislo_radku, soubor)
        return (_dny_ze_seznamu(zaklad, zacatek, pocet_dni, cislo_radku, soubor)
                - _dny_ze_seznamu(vyjimky, zacatek, pocet_dni, cislo_radku, soubor))
    return _dny_ze_seznamu(tokeny, zacatek, pocet_dni, cislo_radku, soubor)


def parsuj_rezim(tokeny, cislo_radku=None, soubor=None):
    """Převede tokeny 'rezim ...' na dvojici (rezim, hodnota)."""
    if len(tokeny) < 2:
        raise ChybaKonfigurace("Režim musí být: rezim BEZ | rezim LIMIT N | rezim TIMEOUT X.", cislo_radku, soubor)
    druh = bez_diakritiky(tokeny[1])
    if druh == "bez":
        if len(tokeny) != 2:
            raise ChybaKonfigurace("Režim BEZ nemá žádný další parametr.", cislo_radku, soubor)
        return ("BEZ", None)
    if druh == "limit":
        if len(tokeny) != 3:
            raise ChybaKonfigurace("Režim LIMIT musí mít tvar: rezim LIMIT N.", cislo_radku, soubor)
        try:
            hodnota = int(tokeny[2])
        except ValueError:
            raise ChybaKonfigurace("Limit N musí být kladné celé číslo.", cislo_radku, soubor)
        if hodnota < 1:
            raise ChybaKonfigurace("Limit N musí být alespoň 1.", cislo_radku, soubor)
        return ("LIMIT", hodnota)
    if druh == "timeout":
        if len(tokeny) != 3:
            raise ChybaKonfigurace("Režim TIMEOUT musí mít tvar: rezim TIMEOUT X.", cislo_radku, soubor)
        try:
            hodnota = float(tokeny[2].replace(",", "."))
        except ValueError:
            raise ChybaKonfigurace("Timeout X musí být kladné číslo (v sekundách).", cislo_radku, soubor)
        if hodnota <= 0:
            raise ChybaKonfigurace("Timeout X musí být větší než 0.", cislo_radku, soubor)
        return ("TIMEOUT", hodnota)
    raise ChybaKonfigurace("Neznámý režim '%s' (povolené: BEZ, LIMIT, TIMEOUT)." % tokeny[1], cislo_radku, soubor)


def nacti_konfiguraci(cesta):
    """Načte a zkontroluje konfigurační soubor. Vrátí objekt Konfigurace."""
    try:
        with open(cesta, "r", encoding="utf-8") as soubor:
            radky = soubor.readlines()
    except FileNotFoundError:
        raise ChybaKonfigurace("Soubor '%s' neexistuje." % cesta)
    except UnicodeDecodeError:
        raise ChybaKonfigurace("Soubor '%s' není uložen v kódování UTF-8." % cesta)
    except OSError as chyba:
        raise ChybaKonfigurace("Soubor '%s' se nepodařilo přečíst: %s" % (cesta, chyba))
    return nacti_konfiguraci_z_textu(radky, cesta)


def nacti_konfiguraci_z_textu(radky, cesta="<text>"):
    """Stejné jako nacti_konfiguraci, ale vstupem je seznam řádků."""
    # Převedeme na dvojice (číslo řádku, text bez komentáře a okrajových mezer).
    obsah = []
    for cislo, radek in enumerate(radky, start=1):
        text = radek.split("#", 1)[0].strip()
        if text:
            obsah.append((cislo, text))

    zacatek = None
    pocet_dni = None
    lekari = []
    index_lekari = {}
    nastaveni = {}

    # První průchod: období, lékaři a výchozí nastavení běhu.
    for cislo, text in obsah:
        tokeny = text.split()
        klic = bez_diakritiky(tokeny[0])
        if klic == "obdobi":
            if zacatek is not None:
                raise ChybaKonfigurace("Řádek 'obdobi' může být v souboru jen jednou.", cislo, cesta)
            if len(tokeny) != 3:
                raise ChybaKonfigurace("Období musí být: obdobi RRRR-MM-DD N (např. obdobi 2026-01-05 7).", cislo, cesta)
            try:
                zacatek = date.fromisoformat(tokeny[1])
            except ValueError:
                raise ChybaKonfigurace("Neplatné datum '%s' (správně např. 2026-01-05)." % tokeny[1], cislo, cesta)
            try:
                pocet_dni = int(tokeny[2])
            except ValueError:
                raise ChybaKonfigurace("Počet dní musí být kladné celé číslo.", cislo, cesta)
            if pocet_dni < 1 or pocet_dni > 366:
                raise ChybaKonfigurace("Počet dní musí být v rozmezí 1 až 366.", cislo, cesta)
        elif klic == "lekar":
            if len(tokeny) != 2:
                raise ChybaKonfigurace("Lékař musí být: lekar Jmeno (bez mezer).", cislo, cesta)
            jmeno = tokeny[1]
            if jmeno in index_lekari:
                raise ChybaKonfigurace("Lékař '%s' je v souboru uveden vícekrát." % jmeno, cislo, cesta)
            index_lekari[jmeno] = len(lekari)
            lekari.append(jmeno)
        elif klic == "rezim":
            if "rezim" in nastaveni:
                raise ChybaKonfigurace("Řádek 'rezim' může být v souboru jen jednou.", cislo, cesta)
            nastaveni["rezim"] = parsuj_rezim(tokeny, cislo, cesta)
        elif klic == "procesy":
            if "procesy" in nastaveni:
                raise ChybaKonfigurace("Řádek 'procesy' může být v souboru jen jednou.", cislo, cesta)
            if len(tokeny) != 2:
                raise ChybaKonfigurace("Počet procesů musí být: procesy N.", cislo, cesta)
            try:
                pocet_procesu = int(tokeny[1])
            except ValueError:
                raise ChybaKonfigurace("Počet procesů musí být celé číslo.", cislo, cesta)
            if pocet_procesu < 1 or pocet_procesu > 128:
                raise ChybaKonfigurace("Počet procesů musí být v rozmezí 1 až 128.", cislo, cesta)
            nastaveni["procesy"] = pocet_procesu
        elif klic == "max_ulozit":
            if "max_ulozit" in nastaveni:
                raise ChybaKonfigurace("Řádek 'max_ulozit' může být v souboru jen jednou.", cislo, cesta)
            if len(tokeny) != 2:
                raise ChybaKonfigurace("Maximální počet uložených řešení musí být: max_ulozit vsechny | N.", cislo, cesta)
            if bez_diakritiky(tokeny[1]) == "vsechny":
                nastaveni["max_ulozit"] = None
            else:
                try:
                    maximum = int(tokeny[1])
                except ValueError:
                    raise ChybaKonfigurace("Hodnota max_ulozit musí být 'vsechny' nebo nezáporné celé číslo.", cislo, cesta)
                if maximum < 0:
                    raise ChybaKonfigurace("Hodnota max_ulozit nesmí být záporná.", cislo, cesta)
                nastaveni["max_ulozit"] = maximum
        elif klic in ("kvalifikace", "pokryti", "pozadavek", "pravidlo", "dvojice", "spolecnik", "preference"):
            # Tyto řádky zpracujeme ve druhém průchodu (potřebují už znát všechny lékaře).
            pass
        else:
            raise ChybaKonfigurace("Neznámý příkaz '%s'." % tokeny[0], cislo, cesta)

    if zacatek is None:
        raise ChybaKonfigurace("Chybí řádek 'obdobi RRRR-MM-DD N'.", None, cesta)
    if not lekari:
        raise ChybaKonfigurace("Není zadán žádný lékař (řádek 'lekar Jmeno').", None, cesta)

    konfigurace = Konfigurace(cesta, zacatek, pocet_dni)
    konfigurace.lekari = lekari
    konfigurace.index_lekari = index_lekari
    konfigurace.kvalifikace = [set() for _ in lekari]
    konfigurace.nastaveni = nastaveni

    # Nejprve načteme všechny kvalifikace, aby na jejich pořadí v souboru nezáleželo.
    for cislo, text in obsah:
        tokeny = text.split()
        if bez_diakritiky(tokeny[0]) != "kvalifikace":
            continue
        if len(tokeny) < 3:
            raise ChybaKonfigurace("Kvalifikace musí být: kvalifikace Jmeno Kval1 [Kval2 ...].", cislo, cesta)
        index = _doktor_index(konfigurace, tokeny[1], cislo, text)
        for kval in tokeny[2:]:
            konfigurace.kvalifikace[index].add(kval)

    # Druhý průchod: obsazení, pravidla a preference.
    for cislo, text in obsah:
        tokeny = text.split()
        klic = bez_diakritiky(tokeny[0])
        if klic in ("obdobi", "lekar", "rezim", "procesy", "max_ulozit", "kvalifikace"):
            continue

        if klic == "pokryti":
            # pokryti SMENA dny... pocet
            if len(tokeny) < 4:
                raise ChybaKonfigurace("Pokrytí musí být: pokryti DENNI|NOCNI dny... pocet.", cislo, cesta)
            smena = _smena_index(tokeny[1], cislo, cesta)
            try:
                pocet = int(tokeny[-1])
            except ValueError:
                raise ChybaKonfigurace("Počet lékařů na směně musí být celé číslo.", cislo, cesta)
            if pocet < 0:
                raise ChybaKonfigurace("Počet lékařů na směně nesmí být záporný.", cislo, cesta)
            if pocet > len(lekari):
                raise ChybaKonfigurace(
                    "Na směnu je požadováno %d lékařů, ale v nemocnici je jen %d." % (pocet, len(lekari)),
                    cislo, cesta,
                )
            dny = nacti_vyraz_dnu(tokeny[2:-1], zacatek, pocet_dni, cislo, cesta)
            if not dny:
                # Prázdný výraz (např. vše kromě všeho) není užitečný, ale není to chyba.
                pass
            konfigurace.pokryti.append({
                "smena": smena, "dny": dny, "pocet": pocet, "radek": cislo, "popis": text,
            })
            konfigurace.popisy_pokryti.append(text)

        elif klic == "pozadavek":
            # pozadavek SMENA dny... KVALIFIKACE min N
            if len(tokeny) < 6:
                raise ChybaKonfigurace(
                    "Požadavek musí být: pozadavek DENNI|NOCNI dny... KVALIFIKACE min N.", cislo, cesta
                )
            smena = _smena_index(tokeny[1], cislo, cesta)
            if bez_diakritiky(tokeny[-2]) != "min":
                raise ChybaKonfigurace("Požadavek musí končit slovy 'min N'.", cislo, cesta)
            kvalifikace = tokeny[-3]
            try:
                minimum = int(tokeny[-1])
            except ValueError:
                raise ChybaKonfigurace("Počet lékařů s kvalifikací musí být celé číslo.", cislo, cesta)
            if minimum < 0:
                raise ChybaKonfigurace("Počet lékařů s kvalifikací nesmí být záporný.", cislo, cesta)
            if not any(kvalifikace in s for s in konfigurace.kvalifikace):
                raise ChybaKonfigurace(
                    "Kvalifikaci '%s' nemá žádný lékař (zkontroluj řádky 'kvalifikace')." % kvalifikace,
                    cislo, cesta,
                )
            dny = nacti_vyraz_dnu(tokeny[2:-3], zacatek, pocet_dni, cislo, cesta)
            konfigurace.pozadavky.append({
                "smena": smena, "dny": dny, "kvalifikace": kvalifikace,
                "minimum": minimum, "radek": cislo, "popis": text,
            })
            konfigurace.popisy_pozadavku.append(text)

        elif klic == "pravidlo":
            if len(tokeny) < 2:
                raise ChybaKonfigurace("Pravidlo musí mít název (např. pravidlo max_denne 1).", cislo, cesta)
            podtyp = bez_diakritiky(tokeny[1])
            if podtyp == "max_denne":
                if len(tokeny) != 3:
                    raise ChybaKonfigurace("Pravidlo musí být: pravidlo max_denne N.", cislo, cesta)
                try:
                    maximum = int(tokeny[2])
                except ValueError:
                    raise ChybaKonfigurace("Maximum služeb na den musí být celé číslo.", cislo, cesta)
                if maximum < 1:
                    raise ChybaKonfigurace("Maximum služeb na den musí být alespoň 1.", cislo, cesta)
                konfigurace.pravidla.append(Pravidlo("max_denne", text, cislo, maximum=maximum))
            elif podtyp == "po_noci_zadna_denni":
                if len(tokeny) != 2:
                    raise ChybaKonfigurace("Pravidlo 'po_noci_zadna_denni' nemá žádný parametr.", cislo, cesta)
                konfigurace.pravidla.append(Pravidlo("po_noci", text, cislo))
            elif podtyp == "zakaz":
                if len(tokeny) < 4:
                    raise ChybaKonfigurace("Pravidlo musí být: pravidlo zakaz Jmeno dny....", cislo, cesta)
                doktor = _doktor_index(konfigurace, tokeny[2], cislo, text)
                dny = nacti_vyraz_dnu(tokeny[3:], zacatek, pocet_dni, cislo, cesta)
                konfigurace.pravidla.append(Pravidlo("zakaz", text, cislo, doktor=doktor, dny=dny))
            elif podtyp == "jen_smena":
                if len(tokeny) != 4:
                    raise ChybaKonfigurace("Pravidlo musí být: pravidlo jen_smena Jmeno DENNI|NOCNI.", cislo, cesta)
                doktor = _doktor_index(konfigurace, tokeny[2], cislo, text)
                smena = _smena_index(tokeny[3], cislo, cesta)
                konfigurace.pravidla.append(Pravidlo("jen_smena", text, cislo, doktor=doktor, smena=smena))
            elif podtyp == "zakaz_smena":
                if len(tokeny) < 5:
                    raise ChybaKonfigurace("Pravidlo musí být: pravidlo zakaz_smena Jmeno DENNI|NOCNI dny....", cislo, cesta)
                doktor = _doktor_index(konfigurace, tokeny[2], cislo, text)
                smena = _smena_index(tokeny[3], cislo, cesta)
                dny = nacti_vyraz_dnu(tokeny[4:], zacatek, pocet_dni, cislo, cesta)
                konfigurace.pravidla.append(Pravidlo("zakaz_smena", text, cislo, doktor=doktor, smena=smena, dny=dny))
            elif podtyp == "pocet":
                if len(tokeny) != 7:
                    raise ChybaKonfigurace(
                        "Pravidlo musí být: pravidlo pocet Jmeno min|max N celkem|tyden vse|DENNI|NOCNI.", cislo, cesta
                    )
                doktor = _doktor_index(konfigurace, tokeny[2], cislo, text)
                druh = bez_diakritiky(tokeny[3])
                if druh not in ("min", "max"):
                    raise ChybaKonfigurace("Druh počtu musí být 'min' nebo 'max'.", cislo, cesta)
                try:
                    cislo_poctu = int(tokeny[4])
                except ValueError:
                    raise ChybaKonfigurace("Počet služeb musí být celé číslo.", cislo, cesta)
                if cislo_poctu < 0:
                    raise ChybaKonfigurace("Počet služeb nesmí být záporný.", cislo, cesta)
                oblast = bez_diakritiky(tokeny[5])
                if oblast not in ("celkem", "tyden"):
                    raise ChybaKonfigurace("Oblast počtu musí být 'celkem' nebo 'tyden'.", cislo, cesta)
                typ_text = bez_diakritiky(tokeny[6])
                if typ_text == "vse":
                    typ = None
                elif typ_text == "denni":
                    typ = DENNI
                elif typ_text == "nocni":
                    typ = NOCNI
                else:
                    raise ChybaKonfigurace("Typ služeb musí být 'vse', 'DENNI' nebo 'NOCNI'.", cislo, cesta)
                konfigurace.pravidla.append(Pravidlo(
                    "pocet", text, cislo, doktor=doktor, druh=druh, cislo=cislo_poctu, oblast=oblast, typ=typ
                ))
            elif podtyp == "serie":
                if len(tokeny) != 5:
                    raise ChybaKonfigurace("Pravidlo musí být: pravidlo serie Jmeno max_dni|max_noci N.", cislo, cesta)
                doktor = _doktor_index(konfigurace, tokeny[2], cislo, text)
                druh = bez_diakritiky(tokeny[3])
                if druh not in ("max_dni", "max_noci"):
                    raise ChybaKonfigurace("Druh série musí být 'max_dni' nebo 'max_noci'.", cislo, cesta)
                try:
                    maximum = int(tokeny[4])
                except ValueError:
                    raise ChybaKonfigurace("Maximum série musí být celé číslo.", cislo, cesta)
                if maximum < 0:
                    raise ChybaKonfigurace("Maximum série nesmí být záporné.", cislo, cesta)
                konfigurace.pravidla.append(Pravidlo("serie", text, cislo, doktor=doktor, druh=druh, maximum=maximum))
            else:
                raise ChybaKonfigurace("Neznámé pravidlo '%s'." % tokeny[1], cislo, cesta)

        elif klic == "dvojice":
            if len(tokeny) < 4:
                raise ChybaKonfigurace("Dvojice musí být: dvojice A B nesmi_spolu | dvojice A B spolu_jen dny....", cislo, cesta)
            doktor1 = _doktor_index(konfigurace, tokeny[1], cislo, text)
            doktor2 = _doktor_index(konfigurace, tokeny[2], cislo, text)
            if doktor1 == doktor2:
                raise ChybaKonfigurace("Dvojice musí být dva různí lékaři.", cislo, cesta)
            druh = bez_diakritiky(tokeny[3])
            if druh == "nesmi_spolu":
                if len(tokeny) != 4:
                    raise ChybaKonfigurace("Dvojice 'nesmi_spolu' nemá další parametry.", cislo, cesta)
                konfigurace.pravidla.append(Pravidlo("nesmi_spolu", text, cislo, doktor1=doktor1, doktor2=doktor2))
            elif druh == "spolu_jen":
                if len(tokeny) < 5:
                    raise ChybaKonfigurace("Dvojice 'spolu_jen' musí mít dny (např. spolu_jen vikend).", cislo, cesta)
                dny = nacti_vyraz_dnu(tokeny[4:], zacatek, pocet_dni, cislo, cesta)
                konfigurace.pravidla.append(Pravidlo(
                    "spolu_jen", text, cislo, doktor1=doktor1, doktor2=doktor2, dny=dny
                ))
            else:
                raise ChybaKonfigurace("Druh dvojice musí být 'nesmi_spolu' nebo 'spolu_jen'.", cislo, cesta)

        elif klic == "spolecnik":
            if len(tokeny) < 3:
                raise ChybaKonfigurace("Společník musí být: spolecnik Jmeno Spolecnik1 [Spolecnik2 ...].", cislo, cesta)
            doktor = _doktor_index(konfigurace, tokeny[1], cislo, text)
            spolecnici = []
            for jmeno in tokeny[2:]:
                index = _doktor_index(konfigurace, jmeno, cislo, text)
                if index == doktor:
                    raise ChybaKonfigurace("Lékař '%s' nemůže být společnikem sám sobě." % jmeno, cislo, cesta)
                if index in spolecnici:
                    raise ChybaKonfigurace("Společník '%s' je uveden vícekrát." % jmeno, cislo, cesta)
                spolecnici.append(index)
            konfigurace.pravidla.append(Pravidlo(
                "spolecnik", text, cislo, doktor=doktor, spolecnici=tuple(spolecnici)
            ))

        elif klic == "preference":
            if len(tokeny) < 3:
                raise ChybaKonfigurace("Preference musí být: preference Jmeno DENNI|NOCNI [dny...].", cislo, cesta)
            doktor = _doktor_index(konfigurace, tokeny[1], cislo, text)
            smena = _smena_index(tokeny[2], cislo, cesta)
            if len(tokeny) == 3:
                dny = set(range(pocet_dni))
            else:
                dny = nacti_vyraz_dnu(tokeny[3:], zacatek, pocet_dni, cislo, cesta)
            konfigurace.pravidla.append(Pravidlo(
                "preference", text, cislo, doktor=doktor, smena=smena, dny=dny
            ))

        else:
            raise ChybaKonfigurace("Neznámý příkaz '%s'." % tokeny[0], cislo, cesta)

    # Z pokrytí sestavíme pro každý den a typ směny přesně požadovaný počet lékařů.
    for den in range(pocet_dni):
        datum = zacatek + timedelta(days=den)
        for smena in (DENNI, NOCNI):
            nalezy = [
                p for p in konfigurace.pokryti
                if p["smena"] == smena and den in p["dny"]
            ]
            popis_dne = "den %d (%s, %s)" % (den + 1, datum.strftime("%d.%m.%Y"), NAZVY_DNU[datum.weekday()])
            if not nalezy:
                raise ChybaKonfigurace(
                    "Pro směnu %s není zadáno pokrytí pro %s." % (SMENY[smena], popis_dne),
                    None, cesta,
                )
            if len(nalezy) > 1:
                radky = ", ".join(str(p["radek"]) for p in nalezy)
                raise ChybaKonfigurace(
                    "Pokrytí směny %s se pro %s překrývá (řádky %s)." % (SMENY[smena], popis_dne, radky),
                    None, cesta,
                )
            konfigurace.pocty[den][smena] = nalezy[0]["pocet"]

    return konfigurace
