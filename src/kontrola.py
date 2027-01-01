"""Detailní kontrola rozpisu a diagnostika chybějících směn.

Modul doplňuje hledač o dvě věci pro interaktivní aplikaci:
1. zkontroluj_tymy() – u ručně upraveného (i neúplného) rozpisu vypíše
   konkrétní porušená pravidla a chybějící lékaře na směnách,
2. diagnostika_pokryti() – když neexistuje úplný rozpis, najde dny a směny,
   na kterých lékař chybí, a srozumitelně to vysvětlí.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

from datetime import timedelta

from .konfigurace import DENNI, NOCNI, NAZVY_DNU, text_lekaru
from .hledac import doktor_muze_na_smenu, priprav_kandidaty


def popis_smeny(konfigurace, index):
    """Vrátí lidsky čitelný popis směny (den, datum, den v týdnu, typ)."""
    den = index // 2
    smena = index % 2
    datum = konfigurace.zacatek + timedelta(days=den)
    typ = "denní" if smena == DENNI else "noční"
    return "Den %d (%s, %s) – %s" % (
        den + 1, datum.strftime("%d.%m.%Y"), NAZVY_DNU[datum.weekday()], typ
    )


def _skupiny(konfigurace):
    skupiny = {}
    for pravidlo in konfigurace.pravidla:
        skupiny.setdefault(pravidlo.typ, []).append(pravidlo)
    return skupiny


def _jmena(konfigurace, indexy):
    jmena = [konfigurace.lekari[i] for i in sorted(set(indexy)) if 0 <= i < len(konfigurace.lekari)]
    return ", ".join(jmena) if jmena else "nikdo"


def _popis_typu(typ):
    if typ is None:
        return "všech služeb"
    return "denních služeb" if typ == DENNI else "nočních služeb"


def _text_sluzeb(pocet):
    """Správný český tvar: 1 službu, 2 služby, 5 služeb (4. pád)."""
    if pocet == 1:
        return "1 službu"
    if 2 <= pocet <= 4:
        return "%d služby" % pocet
    return "%d služeb" % pocet


def zkontroluj_tymy(konfigurace, tymy):
    """Vrátí seznam chyb a upozornění pro (i neúplný) rozpis.

    tymy je seznam 2*D sestav; každá sestava je posloupnost indexů lékařů
    v konfiguraci. Prázdný seznam znamená, že na směně nikdo není.
    Prázdný návratový seznam znamená, že rozpis splňuje všechna pravidla.
    """
    chyby = []
    pocet_dni = konfigurace.pocet_dni
    pocet_smen = 2 * pocet_dni
    pocet_lek = len(konfigurace.lekari)
    if len(tymy) != pocet_smen:
        return ["Rozpis nemá správný počet směn (očekáváno %d, zadáno %d)." % (pocet_smen, len(tymy))]

    skupiny = _skupiny(konfigurace)
    ciste_tymy = []
    for index, tym in enumerate(tymy):
        tym = tuple(tym)
        ciste_tymy.append(tym)
        den = index // 2
        smena = index % 2
        popis = popis_smeny(konfigurace, index)
        pozadovano = konfigurace.pocty[den][smena]
        platni = [i for i in tym if 0 <= i < pocet_lek]
        for i in tym:
            if i < 0 or i >= pocet_lek:
                chyby.append("%s: neplatný lékař (index %s)." % (popis, i))
        if len(tym) < pozadovano:
            chyby.append("%s: chybí %s (požadováno %d, přiřazeno %d)." % (
                popis, text_lekaru(pozadovano - len(tym)), pozadovano, len(tym)))
        elif len(tym) > pozadovano:
            chyby.append("%s: příliš mnoho lékařů (požadováno %d, přiřazeno %d)." % (
                popis, pozadovano, len(tym)))
        if len(set(tym)) != len(tym):
            chyby.append("%s: stejný lékař je na směně uveden vícekrát." % popis)

        for i in platni:
            if not doktor_muze_na_smenu(konfigurace, i, den, smena):
                chyby.append("%s: %s na tuto směnu nemůže (nedostupnost nebo zákaz)." % (
                    popis, konfigurace.lekari[i]))

        for pozadavek in konfigurace.pozadavky:
            if pozadavek["smena"] == smena and den in pozadavek["dny"]:
                pocet = sum(
                    1 for i in set(platni)
                    if pozadavek["kvalifikace"] in konfigurace.kvalifikace[i]
                )
                if pocet < pozadavek["minimum"]:
                    chyby.append("%s: chybí lékař s kvalifikací '%s' (min. %d, přítomno %d)." % (
                        popis, pozadavek["kvalifikace"], pozadavek["minimum"], pocet))

        tym_set = set(platni)
        for pravidlo in skupiny.get("nesmi_spolu", []):
            a = pravidlo.udaje["doktor1"]
            b = pravidlo.udaje["doktor2"]
            if a in tym_set and b in tym_set:
                chyby.append("%s: %s a %s nesmějí být na stejné směně." % (
                    popis, konfigurace.lekari[a], konfigurace.lekari[b]))
        for pravidlo in skupiny.get("spolu_jen", []):
            a = pravidlo.udaje["doktor1"]
            b = pravidlo.udaje["doktor2"]
            if a in tym_set and b in tym_set and den not in pravidlo.udaje["dny"]:
                chyby.append("%s: %s a %s mohou být spolu jen v povolené dny." % (
                    popis, konfigurace.lekari[a], konfigurace.lekari[b]))
        for pravidlo in skupiny.get("spolecnik", []):
            doktor = pravidlo.udaje["doktor"]
            if doktor in tym_set:
                spolecnici = pravidlo.udaje["spolecnici"]
                if not any(s in tym_set for s in spolecnici):
                    seznam = ", ".join(konfigurace.lekari[s] for s in spolecnici) or "nikdo"
                    chyby.append("%s: %s smí být na směně jen s někým z: %s." % (
                        popis, konfigurace.lekari[doktor], seznam))

    # Souhrnné počítadla za celý rozpis (i neúplný).
    pocet_tydnu = (pocet_dni + 6) // 7
    pocet_den = [[0] * pocet_dni for _ in range(pocet_lek)]
    pracuje = [[[False, False] for _ in range(pocet_dni)] for _ in range(pocet_lek)]
    celkem = [[0, 0] for _ in range(pocet_lek)]
    tyden = [[[0, 0] for _ in range(pocet_tydnu)] for _ in range(pocet_lek)]
    for index, tym in enumerate(ciste_tymy):
        den = index // 2
        smena = index % 2
        w = den // 7
        for i in set(tym):
            if 0 <= i < pocet_lek:
                pocet_den[i][den] += 1
                pracuje[i][den][smena] = True
                celkem[i][smena] += 1
                tyden[i][w][smena] += 1

    maximum_denne = getattr(konfigurace, "_max_denne", None)
    if maximum_denne is None:
        maxima = [p.udaje["maximum"] for p in skupiny.get("max_denne", [])]
        maximum_denne = min(maxima) if maxima else None
    if maximum_denne is not None:
        for doktor in range(pocet_lek):
            for den in range(pocet_dni):
                if pocet_den[doktor][den] > maximum_denne:
                    datum = konfigurace.zacatek + timedelta(days=den)
                    chyby.append(
                        "Den %d (%s): %s má %s (maximum na den je %d)." % (
                            den + 1, datum.strftime("%d.%m.%Y"), konfigurace.lekari[doktor],
                            _text_sluzeb(pocet_den[doktor][den]), maximum_denne))

    if skupiny.get("po_noci"):
        for doktor in range(pocet_lek):
            for den in range(1, pocet_dni):
                if pracuje[doktor][den - 1][NOCNI] and pracuje[doktor][den][DENNI]:
                    datum1 = konfigurace.zacatek + timedelta(days=den - 1)
                    datum2 = konfigurace.zacatek + timedelta(days=den)
                    chyby.append(
                        "Po noční službě %s (den %d, %s) nemůže %s nastoupit na denní službu "
                        "den %d (%s)." % (
                            konfigurace.lekari[doktor], den, datum1.strftime("%d.%m.%Y"),
                            konfigurace.lekari[doktor], den + 1, datum2.strftime("%d.%m.%Y")))

    for pravidlo in skupiny.get("pocet", []):
        udaje = pravidlo.udaje
        doktor = udaje["doktor"]
        typ = udaje["typ"]
        hranice = udaje["cislo"]
        if udaje["oblast"] == "celkem":
            hodnota = celkem[doktor][0] + celkem[doktor][1] if typ is None else celkem[doktor][typ]
            if udaje["druh"] == "min" and hodnota < hranice:
                chyby.append("Lékař %s má za celé období %d %s, ale musí mít alespoň %d." % (
                    konfigurace.lekari[doktor], hodnota, _popis_typu(typ), hranice))
            elif udaje["druh"] == "max" and hodnota > hranice:
                chyby.append("Lékař %s má za celé období %d %s, maximum je %d." % (
                    konfigurace.lekari[doktor], hodnota, _popis_typu(typ), hranice))
        else:
            for w in range(pocet_tydnu):
                hodnota = tyden[doktor][w][0] + tyden[doktor][w][1] if typ is None else tyden[doktor][w][typ]
                if udaje["druh"] == "min" and hodnota < hranice:
                    chyby.append("Lékař %s má v týdnu %d jen %d %s, ale musí mít alespoň %d." % (
                        konfigurace.lekari[doktor], w + 1, hodnota, _popis_typu(typ), hranice))
                elif udaje["druh"] == "max" and hodnota > hranice:
                    chyby.append("Lékař %s má v týdnu %d %d %s, maximum je %d." % (
                        konfigurace.lekari[doktor], w + 1, hodnota, _popis_typu(typ), hranice))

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
                    co = "dní po sobě" if udaje["druh"] == "max_dni" else "nocí po sobě"
                    chyby.append("Lékař %s má %d %s (maximum je %d), končí dnem %d (%s)." % (
                        konfigurace.lekari[doktor], serie, co, maximum, den + 1,
                        (konfigurace.zacatek + timedelta(days=den)).strftime("%d.%m.%Y")))
                    break
            else:
                serie = 0

    return chyby


def _den_kompatibilni(konfigurace, den):
    """Zda existuje alespoň jedna dvojice denní+noční sestavy splňující max_denne."""
    denne = konfigurace.kandidati[2 * den]
    nocni = konfigurace.kandidati[2 * den + 1]
    if not denne or not nocni:
        return False
    maximum = getattr(konfigurace, "_max_denne", None)
    if maximum is None or maximum >= 2:
        return True
    for tym_denni in denne:
        for tym_nocni in nocni:
            if set(tym_denni).isdisjoint(tym_nocni):
                return True
    return False


def diagnostika_pokryti(konfigurace):
    """Najde a vysvětlí chybějící lékaře na směnách, pokud neexistuje řešení.

    Vrací seznam textových zpráv; prázdný seznam nenastane (když nejsou
    zjevné problémy, vrátí obecné vysvětlení).
    """
    if konfigurace.kandidati is None:
        priprav_kandidaty(konfigurace)
    maximum = getattr(konfigurace, "_max_denne", None)
    pocet_dni = konfigurace.pocet_dni
    pocet_lek = len(konfigurace.lekari)
    problemy = []

    for den in range(pocet_dni):
        datum = konfigurace.zacatek + timedelta(days=den)
        popis_dne = "Den %d (%s, %s)" % (den + 1, datum.strftime("%d.%m.%Y"), NAZVY_DNU[datum.weekday()])
        for smena in (DENNI, NOCNI):
            index = 2 * den + smena
            pozadovano = konfigurace.pocty[den][smena]
            if pozadovano == 0:
                continue
            if not konfigurace.kandidati[index]:
                vhodni = [
                    i for i in range(pocet_lek)
                    if doktor_muze_na_smenu(konfigurace, i, den, smena)
                ]
                popis = popis_smeny(konfigurace, index)
                if len(vhodni) < pozadovano:
                    chybi = pozadovano - len(vhodni)
                    problemy.append(
                        "%s: chybí %s (požadováno %d, dostupných %d: %s)." % (
                            popis, text_lekaru(chybi), pozadovano, len(vhodni), _jmena(konfigurace, vhodni)))
                else:
                    duvody = []
                    for pozadavek in konfigurace.pozadavky:
                        if pozadavek["smena"] == smena and den in pozadavek["dny"]:
                            pocet = sum(
                                1 for i in vhodni
                                if pozadavek["kvalifikace"] in konfigurace.kvalifikace[i]
                            )
                            if pocet < pozadavek["minimum"]:
                                duvody.append("chybí kvalifikace '%s' (min. %d, mezi dostupnými %d)" % (
                                    pozadavek["kvalifikace"], pozadavek["minimum"], pocet))
                    if not duvody:
                        duvody.append("brání pravidla vztahů nebo společníků")
                    problemy.append("%s: z dostupných lékařů (%s) nelze sestavit tým – %s." % (
                        popis, _jmena(konfigurace, vhodni), "; ".join(duvody)))

        # Pokud jsou obě směny v tento den samostatně možné, ale nejdou sladit dohromady.
        if (konfigurace.kandidati[2 * den] and konfigurace.kandidati[2 * den + 1]
                and not _den_kompatibilni(konfigurace, den)):
            pozadovano_celkem = konfigurace.pocty[den][DENNI] + konfigurace.pocty[den][NOCNI]
            vhodni_denni = {
                i for i in range(pocet_lek)
                if doktor_muze_na_smenu(konfigurace, i, den, DENNI)
            }
            vhodni_nocni = {
                i for i in range(pocet_lek)
                if doktor_muze_na_smenu(konfigurace, i, den, NOCNI)
            }
            vsichni = vhodni_denni | vhodni_nocni
            if maximum == 1:
                chybi = max(0, pozadovano_celkem - len(vsichni))
                if chybi > 0:
                    problemy.append(
                        "%s: na obě směny chybí %s (potřeba %d, k dispozici %d: %s; "
                        "max. 1 služba na den)." % (
                            popis_dne, text_lekaru(chybi), pozadovano_celkem, len(vsichni),
                            _jmena(konfigurace, vsichni)))
                else:
                    problemy.append(
                        "%s: denní a noční směnu nejde sladit dohromady (pravidla vztahů, "
                        "společníků nebo max. služeb na den)." % popis_dne)
            else:
                problemy.append(
                    "%s: denní a noční směnu nejde sladit dohromady podle pravidel." % popis_dne)

    # Odstranění případných duplicit při zachování pořadí.
    vysledek = []
    for zprava in problemy:
        if zprava not in vysledek:
            vysledek.append(zprava)
    if not vysledek:
        vysledek.append(
            "Každá směna i den zvlášť vypadají pokrytelně, ale úplný rozpis nejde sestavit "
            "kvůli kombinaci pravidel (např. počty služeb, návaznosti nebo kvalifikace). "
            "Zkus uvolnit nějaké pravidlo v menu P nebo dostupnost v menu D."
        )
    return vysledek
