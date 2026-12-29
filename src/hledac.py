"""Hledání přípustných rozpisů služeb (backtracking).

Modul obsahuje:
- kontrolu jedné sestavy lékaři na směně (kandidáti),
- přírůstkové přidávání/odebírání směny během backtrackingu,
- úplnou kontrolu hotového rozpisu,
- rozdělení hledacího stromu na nezávislé úkoly pro pracovní procesy.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import time
from collections import deque
from datetime import timedelta
from itertools import combinations

from .konfigurace import DENNI, NOCNI, SMENY, NAZVY_DNU


class StavHledani:
    """Rozpracovaný rozpis a pomocné počítadla pro rychlé kontroly."""

    def __init__(self, konfigurace):
        pocet_dni = konfigurace.pocet_dni
        pocet_lek = len(konfigurace.lekari)
        self.pocet_smen = 2 * pocet_dni
        self.pocet_tydnu = (pocet_dni + 6) // 7
        self.rozpis = [None] * self.pocet_smen
        # pocet_den[doktor][den] = kolik má lékař služeb v daný den
        self.pocet_den = [[0] * pocet_dni for _ in range(pocet_lek)]
        # pracuje[doktor][den][smena] = zda lékař pracuje na dané směně
        self.pracuje = [[[False, False] for _ in range(pocet_dni)] for _ in range(pocet_lek)]
        # celkem[doktor][smena] = počet služeb daného typu za celé období
        self.celkem = [[0, 0] for _ in range(pocet_lek)]
        # tyden[doktor][tyden][smena] = počet služeb daného typu v týdnu
        self.tyden = [[[0, 0] for _ in range(self.pocet_tydnu)] for _ in range(pocet_lek)]


def _skupiny_pravidel(konfigurace):
    """Vrátí slovníček pravidel podle typu (vytvoří ho jen jednou)."""
    skupiny = getattr(konfigurace, "_skupiny_pravidel", None)
    if skupiny is None:
        skupiny = {}
        for pravidlo in konfigurace.pravidla:
            skupiny.setdefault(pravidlo.typ, []).append(pravidlo)
        konfigurace._skupiny_pravidel = skupiny
        maxima = [p.udaje["maximum"] for p in skupiny.get("max_denne", [])]
        konfigurace._max_denne = min(maxima) if maxima else None
    return skupiny


def _typ_kod(typ):
    """Převede typ směny na index pro tabulku zbyvajicich slotu (0=vse, 1=DENNI, 2=NOCNI)."""
    if typ is None:
        return 0
    if typ == DENNI:
        return 1
    return 2


def _priprav_zbyva(konfigurace):
    """Předpočítá, kolik směn ještě zbývá po každé pozici (pro minimum počtů)."""
    if getattr(konfigurace, "_zbyva_celkem", None) is not None:
        return
    pocet_dni = konfigurace.pocet_dni
    pocet_smen = 2 * pocet_dni
    zbyva_celkem = []
    zbyva_tyden = []
    for index in range(pocet_smen):
        celkem = [0, 0, 0]
        tyden = [0, 0, 0]
        den = index // 2
        konec_tydne = 2 * min(pocet_dni, (den // 7 + 1) * 7) - 1
        for j in range(index + 1, pocet_smen):
            typ = j % 2
            celkem[0] += 1
            celkem[1 + typ] += 1
            if j <= konec_tydne:
                tyden[0] += 1
                tyden[1 + typ] += 1
        zbyva_celkem.append(celkem)
        zbyva_tyden.append(tyden)
    konfigurace._zbyva_celkem = zbyva_celkem
    konfigurace._zbyva_tyden = zbyva_tyden


def doktor_muze_na_smenu(konfigurace, doktor, den, smena):
    """Zkontroluje statické pravidla dostupnosti lékaře na daný den a směnu."""
    skupiny = _skupiny_pravidel(konfigurace)
    for pravidlo in skupiny.get("zakaz", []):
        if pravidlo.udaje["doktor"] == doktor and den in pravidlo.udaje["dny"]:
            return False
    for pravidlo in skupiny.get("jen_smena", []):
        if pravidlo.udaje["doktor"] == doktor and smena != pravidlo.udaje["smena"]:
            return False
    for pravidlo in skupiny.get("zakaz_smena", []):
        if (pravidlo.udaje["doktor"] == doktor
                and smena == pravidlo.udaje["smena"]
                and den in pravidlo.udaje["dny"]):
            return False
    return True


def tym_vyhovuje(konfigurace, index, tym):
    """Zkontroluje, zda sestava lékařů vyhovuje pravidlům pro jednu směnu.

    Kontrolují se jen pravidla, která se dají rozhodnout z jedné směny:
    dostupnost, kvalifikace, dvojice a společníci. Počty a návaznosti
    mezi dny se kontrolují až při sestavování celého rozpisu.
    """
    if len(set(tym)) != len(tym):
        return False
    den = index // 2
    smena = index % 2
    for doktor in tym:
        if not doktor_muze_na_smenu(konfigurace, doktor, den, smena):
            return False

    for pozadavek in konfigurace.pozadavky:
        if pozadavek["smena"] == smena and den in pozadavek["dny"]:
            pocet = 0
            for doktor in tym:
                if pozadavek["kvalifikace"] in konfigurace.kvalifikace[doktor]:
                    pocet += 1
            if pocet < pozadavek["minimum"]:
                return False

    skupiny = _skupiny_pravidel(konfigurace)
    tym_set = set(tym)
    for pravidlo in skupiny.get("nesmi_spolu", []):
        if pravidlo.udaje["doktor1"] in tym_set and pravidlo.udaje["doktor2"] in tym_set:
            return False
    for pravidlo in skupiny.get("spolu_jen", []):
        if (pravidlo.udaje["doktor1"] in tym_set
                and pravidlo.udaje["doktor2"] in tym_set
                and den not in pravidlo.udaje["dny"]):
            return False
    for pravidlo in skupiny.get("spolecnik", []):
        if pravidlo.udaje["doktor"] in tym_set:
            najdeny = False
            for spolecnik in pravidlo.udaje["spolecnici"]:
                if spolecnik in tym_set:
                    najdeny = True
                    break
            if not najdeny:
                return False
    return True


def priprav_kandidaty(konfigurace):
    """Pro každou směnu připraví všechny povolené sestavy lékařů (kombinace).

    Kombinace jsou setříděné podle indexů lékařů, takže stejná skupina
    lékařů nevznikne v různém pořadí vícekrát.
    """
    _skupiny_pravidel(konfigurace)
    _priprav_zbyva(konfigurace)
    pocet_dni = konfigurace.pocet_dni
    pocet_lek = len(konfigurace.lekari)
    kandidati = []
    for index in range(2 * pocet_dni):
        den = index // 2
        smena = index % 2
        pozadovano = konfigurace.pocty[den][smena]
        if pozadovano == 0:
            kandidati.append([()])
            continue
        vhodni = [
            doktor for doktor in range(pocet_lek)
            if doktor_muze_na_smenu(konfigurace, doktor, den, smena)
        ]
        tymy = []
        if len(vhodni) >= pozadovano:
            for tym in combinations(vhodni, pozadovano):
                if tym_vyhovuje(konfigurace, index, tym):
                    tymy.append(tym)
        kandidati.append(tymy)
    konfigurace.kandidati = kandidati
    return kandidati


def _odeber_zmeny(konfigurace, stav, index, tym):
    """Vrátí změny provedené funkcí pridat_tym zpět."""
    den = index // 2
    smena = index % 2
    tyden = den // 7
    for doktor in tym:
        stav.pocet_den[doktor][den] -= 1
        stav.pracuje[doktor][den][smena] = False
        stav.celkem[doktor][smena] -= 1
        stav.tyden[doktor][tyden][smena] -= 1
    stav.rozpis[index] = None


def _porusuje_po_pridani(konfigurace, stav, index, tym, tyden):
    """Zkontroluje pravidla, která mohou selhat po přidání sestavy na směnu."""
    skupiny = _skupiny_pravidel(konfigurace)
    # Počty služeb: maximum hned, u minima ověříme, kolik ještě může lékař stihnout.
    for pravidlo in skupiny.get("pocet", []):
        udaje = pravidlo.udaje
        doktor = udaje["doktor"]
        typ = udaje["typ"]
        if udaje["oblast"] == "celkem":
            if typ is None:
                hodnota = stav.celkem[doktor][0] + stav.celkem[doktor][1]
            else:
                hodnota = stav.celkem[doktor][typ]
            zbyva = konfigurace._zbyva_celkem[index][_typ_kod(typ)]
        else:
            if typ is None:
                hodnota = stav.tyden[doktor][tyden][0] + stav.tyden[doktor][tyden][1]
            else:
                hodnota = stav.tyden[doktor][tyden][typ]
            zbyva = konfigurace._zbyva_tyden[index][_typ_kod(typ)]
        if udaje["druh"] == "max":
            if hodnota > udaje["cislo"]:
                return True
        else:
            if hodnota + zbyva < udaje["cislo"]:
                return True

    # Série dnů nebo nocí po sobě: kontrolujeme jen lékaře z právě přidané sestavy.
    for pravidlo in skupiny.get("serie", []):
        udaje = pravidlo.udaje
        doktor = udaje["doktor"]
        if doktor not in tym:
            continue
        den = index // 2
        serie = 0
        if udaje["druh"] == "max_dni":
            x = den
            while x >= 0 and stav.pocet_den[doktor][x] > 0:
                serie += 1
                x -= 1
        else:
            x = den
            while x >= 0 and stav.pracuje[doktor][x][NOCNI]:
                serie += 1
                x -= 1
        if serie > udaje["maximum"]:
            return True
    return False


def pridat_tym(konfigurace, stav, index, tym):
    """Zkusí přidat sestavu na směnu index. Při poruše vrátí False beze změny."""
    den = index // 2
    smena = index % 2
    tyden = den // 7
    skupiny = _skupiny_pravidel(konfigurace)

    maximum_denne = konfigurace._max_denne
    if maximum_denne is not None:
        for doktor in tym:
            if stav.pocet_den[doktor][den] + 1 > maximum_denne:
                return False

    if skupiny.get("po_noci") and smena == DENNI and den > 0:
        for doktor in tym:
            if stav.pracuje[doktor][den - 1][NOCNI]:
                return False

    stav.rozpis[index] = tym
    for doktor in tym:
        stav.pocet_den[doktor][den] += 1
        stav.pracuje[doktor][den][smena] = True
        stav.celkem[doktor][smena] += 1
        stav.tyden[doktor][tyden][smena] += 1

    if _porusuje_po_pridani(konfigurace, stav, index, tym, tyden):
        _odeber_zmeny(konfigurace, stav, index, tym)
        return False
    return True


def odebrat_tym(konfigurace, stav, index, tym):
    """Odebere dříve přidanou sestavu (krok zpět při backtrackingu)."""
    _odeber_zmeny(konfigurace, stav, index, tym)


def zkontroluj_rozpis(konfigurace, rozpis):
    """Úplná nezávislá kontrola hotového rozpisu proti všem pravidlům."""
    pocet_dni = konfigurace.pocet_dni
    pocet_smen = 2 * pocet_dni
    pocet_lek = len(konfigurace.lekari)
    if len(rozpis) != pocet_smen:
        return False

    for index, tym in enumerate(rozpis):
        if tym is None:
            return False
        den = index // 2
        smena = index % 2
        if len(tym) != konfigurace.pocty[den][smena]:
            return False
        if not tym_vyhovuje(konfigurace, index, tym):
            return False

    pocet_tydnu = (pocet_dni + 6) // 7
    pocet_den = [[0] * pocet_dni for _ in range(pocet_lek)]
    pracuje = [[[False, False] for _ in range(pocet_dni)] for _ in range(pocet_lek)]
    celkem = [[0, 0] for _ in range(pocet_lek)]
    tyden = [[[0, 0] for _ in range(pocet_tydnu)] for _ in range(pocet_lek)]
    for index, tym in enumerate(rozpis):
        den = index // 2
        smena = index % 2
        w = den // 7
        for doktor in tym:
            pocet_den[doktor][den] += 1
            pracuje[doktor][den][smena] = True
            celkem[doktor][smena] += 1
            tyden[doktor][w][smena] += 1

    skupiny = _skupiny_pravidel(konfigurace)
    maximum_denne = konfigurace._max_denne
    if maximum_denne is not None:
        for doktor in range(pocet_lek):
            for den in range(pocet_dni):
                if pocet_den[doktor][den] > maximum_denne:
                    return False

    if skupiny.get("po_noci"):
        for doktor in range(pocet_lek):
            for den in range(1, pocet_dni):
                if pracuje[doktor][den - 1][NOCNI] and pracuje[doktor][den][DENNI]:
                    return False

    for pravidlo in skupiny.get("pocet", []):
        udaje = pravidlo.udaje
        doktor = udaje["doktor"]
        typ = udaje["typ"]
        hranice = udaje["cislo"]
        if udaje["oblast"] == "celkem":
            if typ is None:
                hodnota = celkem[doktor][0] + celkem[doktor][1]
            else:
                hodnota = celkem[doktor][typ]
            if udaje["druh"] == "min" and hodnota < hranice:
                return False
            if udaje["druh"] == "max" and hodnota > hranice:
                return False
        else:
            for w in range(pocet_tydnu):
                if typ is None:
                    hodnota = tyden[doktor][w][0] + tyden[doktor][w][1]
                else:
                    hodnota = tyden[doktor][w][typ]
                if udaje["druh"] == "min" and hodnota < hranice:
                    return False
                if udaje["druh"] == "max" and hodnota > hranice:
                    return False

    for pravidlo in skupiny.get("serie", []):
        udaje = pravidlo.udaje
        doktor = udaje["doktor"]
        maximum = udaje["maximum"]
        serie = 0
        for den in range(pocet_dni):
            if udaje["druh"] == "max_dni":
                pracovni = pocet_den[doktor][den] > 0
            else:
                pracovni = pracuje[doktor][den][NOCNI]
            if pracovni:
                serie += 1
                if serie > maximum:
                    return False
            else:
                serie = 0

    return True


def ohodnot_rozpis(konfigurace, rozpis):
    """Vrátí skóre podle měkkých preferencí (čím více, tím lépe)."""
    skupiny = _skupiny_pravidel(konfigurace)
    preference = skupiny.get("preference", [])
    skore = 0
    for index, tym in enumerate(rozpis):
        den = index // 2
        smena = index % 2
        for pravidlo in preference:
            udaje = pravidlo.udaje
            if udaje["smena"] == smena and den in udaje["dny"] and udaje["doktor"] in tym:
                skore += 1
    return skore


def _nacti_stav_z_prefixu(konfigurace, prefix):
    """Sestaví StavHledani z pevně zadaného začátku rozpisu (prefixu)."""
    stav = StavHledani(konfigurace)
    if len(prefix) > 2 * konfigurace.pocet_dni:
        return None
    for index, tym in enumerate(prefix):
        if not pridat_tym(konfigurace, stav, index, tym):
            return None
    return stav


def projdi_prefix(konfigurace, prefix=(), konec=None, pauza=None,
                  stav_callback=None, interval_stavu=2000, overuj_konci=False):
    """Projde hledací strom od zadaného prefixu a vydává platné rozpisy.

    konec a pauza jsou volitelné objekty s metodou is_set() (multiprocessing.Event).
    stav_callback(index, uzly) se volá zhruba po každých interval_stavu krocích.
    Při overuj_konci=True se každý hotový rozpis ještě jednou zkontroluje
    funkcí zkontroluj_rozpis (pomalejší, ale nezávislé ověření).
    """
    if konfigurace.kandidati is None:
        priprav_kandidaty(konfigurace)
    if _staticky_duvod(konfigurace) is not None:
        return
    pocet_smen = 2 * konfigurace.pocet_dni
    stav = _nacti_stav_z_prefixu(konfigurace, prefix)
    if stav is None:
        return

    uzly = [0]
    posledni_hlaseni = [0]
    # Sdílené Event objekty jsou mezi procesy poměrně drahé, proto je čteme
    # jen zhruba po každých 256 krocích (a hned na začátku). Reakce na pauzu
    # nebo konec je tak stále okamžitá (do zlomku milisekundy).
    krok_ke_kontrole = [256]

    def zkontroluj_ovladani():
        krok_ke_kontrole[0] += 1
        if krok_ke_kontrole[0] < 256:
            return True
        krok_ke_kontrole[0] = 0
        if konec is not None and konec.is_set():
            return False
        if pauza is not None and pauza.is_set():
            while pauza.is_set():
                if konec is not None and konec.is_set():
                    return False
                time.sleep(0.05)
        return True

    def hledej(index):
        if not zkontroluj_ovladani():
            return
        uzly[0] += 1
        if stav_callback is not None and uzly[0] - posledni_hlaseni[0] >= interval_stavu:
            posledni_hlaseni[0] = uzly[0]
            stav_callback(index, uzly[0])
        if index == pocet_smen:
            rozpis = tuple(stav.rozpis)
            if overuj_konci:
                if zkontroluj_rozpis(konfigurace, rozpis):
                    yield rozpis
            else:
                # Všechna pravidla už byla zkontrolována průběžně při přidávání směn.
                yield rozpis
            return
        for tym in konfigurace.kandidati[index]:
            if not zkontroluj_ovladani():
                return
            if not pridat_tym(konfigurace, stav, index, tym):
                continue
            for vysledek in hledej(index + 1):
                yield vysledek
            odebrat_tym(konfigurace, stav, index, tym)
            if krok_ke_kontrole[0] == 0 and konec is not None and konec.is_set():
                return

    for vysledek in hledej(len(prefix)):
        yield vysledek
    if stav_callback is not None and (konec is None or not konec.is_set()):
        stav_callback(pocet_smen, uzly[0])


def najdi_vsechny(konfigurace, prefix=(), limit=None, timeout=None):
    """Pomocná synchronní verze hledání (používá se v testech)."""
    vysledky = []
    zacatek = time.monotonic()
    for rozpis in projdi_prefix(konfigurace, prefix=prefix):
        vysledky.append(rozpis)
        if limit is not None and len(vysledky) >= limit:
            break
        if timeout is not None and time.monotonic() - zacatek >= timeout:
            break
    return vysledky


def _den_je_mozny(konfigurace, den):
    """Zkontroluje, zda pro daný den existuje alespoň jedna kombinace denní a noční sestavy."""
    denne = konfigurace.kandidati[2 * den]
    nocni = konfigurace.kandidati[2 * den + 1]
    if not denne or not nocni:
        return False
    maximum_denne = konfigurace._max_denne
    # Během dne jsou jen dvě směny. Při maximu 2 a více na den je každá dvojice sestav přípustná.
    if maximum_denne is None or maximum_denne >= 2:
        return True
    for tym_denni in denne:
        for tym_nocni in nocni:
            if set(tym_denni).isdisjoint(tym_nocni):
                return True
    return False


def _staticky_duvod(konfigurace):
    """Najde důvod, proč už před hledáním nemůže existovat žádný rozpis."""
    if getattr(konfigurace, "_staticky_duvod_cache", False) is not False:
        return konfigurace._staticky_duvod_cache
    vysledek = None
    for index, tymy in enumerate(konfigurace.kandidati):
        if not tymy:
            den = index // 2
            smena = index % 2
            datum = konfigurace.zacatek + timedelta(days=den)
            vysledek = (
                "Pro směnu %s dne %d (%s, %s) neexistuje žádná povolená sestava lékařů."
                % (SMENY[smena], den + 1, datum.strftime("%d.%m.%Y"), NAZVY_DNU[datum.weekday()])
            )
            break
    if vysledek is None:
        for den in range(konfigurace.pocet_dni):
            if not _den_je_mozny(konfigurace, den):
                datum = konfigurace.zacatek + timedelta(days=den)
                vysledek = (
                    "Pro den %d (%s, %s) neexistuje žádná kombinace denní a noční sestavy, "
                    "která by splnila pravidlo max_denne %s."
                    % (den + 1, datum.strftime("%d.%m.%Y"), NAZVY_DNU[datum.weekday()],
                       konfigurace._max_denne)
                )
                break
    konfigurace._staticky_duvod_cache = vysledek
    return vysledek


def duvod_bez_reseni(konfigurace):
    """Vrátí srozumitelné vysvětlení, proč neexistuje žádný přípustný rozpis."""
    duvod = _staticky_duvod(konfigurace)
    if duvod is not None:
        return duvod
    return "Žádný rozpis nevyhovuje všem pravidlům (všechny větve hledání byly neúspěšné)."


def priprav_ukoly(konfigurace, cil_ukolu=16, max_expansi=None):
    """Rozdělí hledací strom na nezávislé úkoly (prefixy) pro pracovní procesy.

    Vrací trojici (ukoly, hotove_rozpisy, duvod_bez_reseni).
    Jednotlivé prefixy jsou disjunktní části stromu, takže se žádný rozpis
    nemůže objevit ve dvou úkolech. Rozpisy, které se stihnou dokončit už
    při dělení stromu, vrátíme zvlášť v hotove_rozpisy.
    """
    if konfigurace.kandidati is None:
        priprav_kandidaty(konfigurace)
    staticky_duvod = _staticky_duvod(konfigurace)
    if staticky_duvod is not None:
        return [], [], staticky_duvod
    if max_expansi is None:
        max_expansi = max(2, cil_ukolu // 2)
    pocet_smen = 2 * konfigurace.pocet_dni
    fronta = deque([()])
    hotove = []
    expanze = 0

    while fronta and len(fronta) < cil_ukolu and expanze < max_expansi:
        prefix = fronta.popleft()
        expanze += 1
        index = len(prefix)
        stav = _nacti_stav_z_prefixu(konfigurace, prefix)
        if stav is None:
            continue
        deti = []
        for tym in konfigurace.kandidati[index]:
            if not pridat_tym(konfigurace, stav, index, tym):
                continue
            novy_prefix = prefix + (tym,)
            if index + 1 == pocet_smen:
                rozpis = tuple(stav.rozpis)
                if zkontroluj_rozpis(konfigurace, rozpis):
                    hotove.append(rozpis)
            else:
                deti.append(novy_prefix)
            odebrat_tym(konfigurace, stav, index, tym)
        fronta.extend(deti)

    ukoly = list(fronta)
    duvod = None
    if not ukoly and not hotove:
        duvod = duvod_bez_reseni(konfigurace)
    return ukoly, hotove, duvod
