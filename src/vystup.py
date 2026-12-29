"""Prezentace výsledků: konzolová tabulka, HTML, CSV a kalendáře .ics.

Všechny výstupy se vytvářejí jen pomocí standardní knihovny Pythonu.
Součástí projektu je navíc export služeb do kalendáře (.ics) pro každého
lékaře, který si rozpis může naimportovat do kalendáře v telefonu či PC.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import csv
import html
import os
from datetime import datetime, time, timedelta, timezone

from .konfigurace import NAZVY_DNU, SMENY, DENNI, NOCNI


def format_cas(sekundy):
    """Převede počet sekund na text s tisícinami."""
    return ("%.3f s" % sekundy).replace(".", ",")


def datum_dne(konfigurace, den):
    """Vrátí datum (objekt date) pro index dne 0..N-1."""
    return konfigurace.zacatek + timedelta(days=den)


def text_sestavy(konfigurace, tym):
    """Vrátí jména lékařů v sestavě oddělená čárkou."""
    if not tym:
        return "-"
    return ", ".join(konfigurace.lekari[doktor] for doktor in tym)


def vypis_tabulku(konfigurace, rozpis, cislo=None, skore=None):
    """Vytvoří přehlednou textovou tabulku rozpisu (po dnech)."""
    radky = []
    if cislo is not None:
        if skore is None:
            radky.append("Rozpis č. %d" % cislo)
        else:
            radky.append("Rozpis č. %d (skóre preferencí: %d)" % (cislo, skore))
    hlavicka = ["Den", "Datum", "Den v týdnu", "Denní služba", "Noční služba"]
    data = []
    for den in range(konfigurace.pocet_dni):
        datum = datum_dne(konfigurace, den)
        data.append([
            str(den + 1),
            datum.strftime("%d.%m.%Y"),
            NAZVY_DNU[datum.weekday()],
            text_sestavy(konfigurace, rozpis[2 * den]),
            text_sestavy(konfigurace, rozpis[2 * den + 1]),
        ])
    sirky = [len(hlavicka[i]) for i in range(5)]
    for radek in data:
        for i in range(5):
            sirky[i] = max(sirky[i], len(radek[i]))
    hlavicka_text = " | ".join(hlavicka[i].ljust(sirky[i]) for i in range(5))
    oddelovac = "-+-".join("-" * sirky[i] for i in range(5))
    radky.append(hlavicka_text)
    radky.append(oddelovac)
    for radek in data:
        radky.append(" | ".join(radek[i].ljust(sirky[i]) for i in range(5)))
    return "\n".join(radky)


def _html_stranka(konfigurace, beh_info, ulozene, cas_exportu):
    """Vytvoří obsah HTML přehledu."""
    esc = html.escape
    casti = []
    casti.append("<!DOCTYPE html>")
    casti.append('<html lang="cs">')
    casti.append("<head>")
    casti.append('<meta charset="utf-8">')
    casti.append("<title>Plánování služeb – přehled rozpisů</title>")
    casti.append(
        "<style>"
        "body{font-family:Arial,Helvetica,sans-serif;margin:24px;color:#1f2933;background:#f7f9fb;}"
        "h1{color:#12355b;margin-bottom:4px;} h2{color:#12355b;margin-top:28px;}"
        ".info{background:#fff;border:1px solid #d5dde5;border-radius:6px;padding:12px 16px;margin:12px 0;}"
        ".info p{margin:4px 0;}"
        "table{border-collapse:collapse;width:100%;background:#fff;margin:10px 0 20px 0;}"
        "th,td{border:1px solid #c8d1da;padding:6px 9px;text-align:left;vertical-align:top;}"
        "th{background:#e7eef5;}"
        "td.denni{background:#fff8e1;} td.nocni{background:#e8eefb;}"
        ".skore{color:#52606d;font-weight:normal;font-size:0.9em;}"
        ".paticka{margin-top:28px;color:#52606d;font-size:0.85em;}"
        "@media print{body{background:#fff;margin:8mm;} .info{break-inside:avoid;}"
        "h2{break-after:avoid;} table{break-inside:auto;} tr{break-inside:avoid;}}"
        "</style>"
    )
    casti.append("</head>")
    casti.append("<body>")
    casti.append("<h1>Plánování služeb lékařů – přehled rozpisů</h1>")
    casti.append('<div class="info">')
    casti.append("<p><strong>Konfigurace:</strong> %s</p>" % esc(str(beh_info.get("konfigurace", ""))))
    casti.append("<p><strong>Běh:</strong> %s</p>" % esc(str(beh_info.get("run_id", ""))))
    casti.append("<p><strong>Režim:</strong> %s</p>" % esc(str(beh_info.get("rezim_text", ""))))
    casti.append("<p><strong>Stav výpočtu:</strong> %s</p>" % esc(str(beh_info.get("duvod_text", ""))))
    casti.append("<p><strong>Nalezeno celkem:</strong> %d, <strong>uloženo v tomto přehledu:</strong> %d</p>"
                 % (int(beh_info.get("nalezeno_celkem", 0)), len(ulozene)))
    casti.append("<p><strong>Doba výpočtu:</strong> %s</p>" % esc(format_cas(beh_info.get("cas", 0.0))))
    if beh_info.get("poznamka"):
        casti.append("<p><strong>Poznámka:</strong> %s</p>" % esc(str(beh_info.get("poznamka"))))
    casti.append("</div>")

    if not ulozene:
        casti.append("<p><strong>Žádný rozpis k zobrazení.</strong></p>")
    for poradi, (rozpis, skore) in enumerate(ulozene, start=1):
        casti.append("<h2>Rozpis č. %d <span class=\"skore\">(skóre preferencí: %d)</span></h2>" % (poradi, skore))
        casti.append("<table>")
        casti.append("<thead><tr><th>Den</th><th>Datum</th><th>Den v týdnu</th>"
                     "<th>Denní služba</th><th>Noční služba</th></tr></thead>")
        casti.append("<tbody>")
        for den in range(konfigurace.pocet_dni):
            datum = datum_dne(konfigurace, den)
            casti.append(
                "<tr><td>%d</td><td>%s</td><td>%s</td><td class=\"denni\">%s</td><td class=\"nocni\">%s</td></tr>"
                % (den + 1, datum.strftime("%d.%m.%Y"), esc(NAZVY_DNU[datum.weekday()]),
                   esc(text_sestavy(konfigurace, rozpis[2 * den])),
                   esc(text_sestavy(konfigurace, rozpis[2 * den + 1])))
            )
        casti.append("</tbody></table>")
    casti.append('<p class="paticka">Vygenerováno: %s. Školní projekt – plánování služeb lékařů.</p>'
                 % esc(cas_exportu.strftime("%d.%m.%Y %H:%M:%S")))
    casti.append("</body></html>")
    return "\n".join(casti)


def zapis_html(cesta, konfigurace, beh_info, ulozene):
    """Uloží HTML přehled všech uložených rozpisů."""
    cas_exportu = datetime.now()
    obsah = _html_stranka(konfigurace, beh_info, ulozene, cas_exportu)
    with open(cesta, "w", encoding="utf-8", newline="\n") as soubor:
        soubor.write(obsah)
    return cesta


def zapis_csv(cesta, konfigurace, ulozene):
    """Uloží všechny uložené rozpisy do CSV (dlouhý formát, vhodný pro Excel)."""
    with open(cesta, "w", encoding="utf-8-sig", newline="") as soubor:
        zapisovac = csv.writer(soubor, delimiter=";")
        zapisovac.writerow(["cislo_rozpisu", "skore", "den", "datum", "den_v_tydnu", "smena", "lekari"])
        for poradi, (rozpis, skore) in enumerate(ulozene, start=1):
            for den in range(konfigurace.pocet_dni):
                datum = datum_dne(konfigurace, den)
                for smena in (DENNI, NOCNI):
                    zapisovac.writerow([
                        poradi,
                        skore,
                        den + 1,
                        datum.strftime("%Y-%m-%d"),
                        NAZVY_DNU[datum.weekday()],
                        SMENY[smena],
                        text_sestavy(konfigurace, rozpis[2 * den + smena]),
                    ])
    return cesta


def _ics_text(text):
    """Ošetří text pro hodnoty v souboru .ics."""
    text = str(text).replace("\\", "\\\\")
    text = text.replace(";", "\\;").replace(",", "\\,")
    text = text.replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")
    return text


def _bezpecny_nazev(text):
    """Vytvoří bezpečný název souboru z křestního jména lékaře."""
    znaky = []
    for znak in text:
        if znak in '\\/:*?"<>|' or znak.isspace():
            znaky.append("_")
        else:
            znaky.append(znak)
    nazev = "".join(znaky).strip(".")
    return nazev or "lekar"


def _ics_udalost(konfigurace, index_smeny, doktor, jmeno, cislo, run_id, dtstamp):
    """Vytvoří řádky jedné události kalendáře pro lékaře na dané směně."""
    den = index_smeny // 2
    smena = index_smeny % 2
    datum = datum_dne(konfigurace, den)
    if smena == DENNI:
        zacatek = datetime.combine(datum, time(7, 0))
        konec = datetime.combine(datum, time(19, 0))
        nazev = "Denní služba"
    else:
        zacatek = datetime.combine(datum, time(19, 0))
        konec = datetime.combine(datum + timedelta(days=1), time(7, 0))
        nazev = "Noční služba"
    popis = "Rozpis č. %d, 12hodinová směna" % cislo
    uid = "rozpis-%s-%d-%d-%d@planovani-smen" % (run_id or "0", doktor, den, smena)
    # Plovoucí místní čas (bez Z) se při importu zobrazí ve správném místním čase.
    return [
        "BEGIN:VEVENT",
        "UID:%s" % _ics_text(uid),
        "DTSTAMP:%s" % dtstamp,
        "DTSTART:%s" % zacatek.strftime("%Y%m%dT%H%M%S"),
        "DTEND:%s" % konec.strftime("%Y%m%dT%H%M%S"),
        "SUMMARY:%s" % _ics_text(nazev + " – " + jmeno),
        "DESCRIPTION:%s" % _ics_text(popis),
        "END:VEVENT",
    ]


def uloz_kalendar(konfigurace, rozpis, adresar, cislo=1, run_id=""):
    """Uloží pro každého lékaře soubor .ics s jeho službami z daného rozpisu."""
    os.makedirs(adresar, exist_ok=True)
    dtstamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    vytvorene = []
    for doktor, jmeno in enumerate(konfigurace.lekari):
        radky = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Planovani smen//Nemocnice//CS",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "X-WR-CALNAME:%s" % _ics_text("Služby – " + jmeno),
        ]
        for index in range(2 * konfigurace.pocet_dni):
            if doktor in rozpis[index]:
                radky.extend(_ics_udalost(konfigurace, index, doktor, jmeno, cislo, run_id, dtstamp))
        radky.append("END:VCALENDAR")
        cesta = os.path.join(adresar, _bezpecny_nazev(jmeno) + ".ics")
        with open(cesta, "w", encoding="utf-8", newline="") as soubor:
            soubor.write("\r\n".join(radky) + "\r\n")
        vytvorene.append(cesta)
    return vytvorene


def uloz_vystupy(konfigurace, beh_info, ulozene, adresar):
    """Uloží HTML přehled, CSV a kalendáře .ics pro první rozpis.

    Vrací slovníček s cestami k vytvořeným souborům.
    """
    os.makedirs(adresar, exist_ok=True)
    cesta_html = os.path.join(adresar, "prehled.html")
    cesta_csv = os.path.join(adresar, "rozpisy.csv")
    zapis_html(cesta_html, konfigurace, beh_info, ulozene)
    zapis_csv(cesta_csv, konfigurace, ulozene)
    kalendare = []
    if ulozene:
        adresar_kalendar = os.path.join(adresar, "kalendar")
        kalendare = uloz_kalendar(
            konfigurace, ulozene[0][0], adresar_kalendar, cislo=1, run_id=beh_info.get("run_id", "")
        )
    return {
        "adresar": adresar,
        "html": cesta_html,
        "csv": cesta_csv,
        "kalendare": kalendare,
    }
