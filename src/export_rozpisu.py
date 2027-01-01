"""Export rozpisu z interaktivního projektu: HTML (tisk/PDF), CSV a .ics.

HTML přehled obsahuje tlačítko „Vytisknout / uložit jako PDF“ – stačí ho
otevřít v prohlížeči a v tiskovém dialogu zvolit „Uložit jako PDF“.
Kalendáře .ics se vytvářejí pro každého lékaře z projektu.

Autor: Anastasiia Liashenko
Školní projekt, 2026
"""

import csv
import html
import os
import shutil
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

from .konfigurace import Konfigurace, NAZVY_DNU, DENNI, NOCNI, SMENY
from .vystup import uloz_kalendar


def _lekar(projekt, id_doktora):
    doktor = projekt.najdi_doktora(id_doktora)
    return doktor.nazev if doktor is not None else "Neznámý lékař #%s" % id_doktora


def _datum(rozpis, den):
    return rozpis.start + timedelta(days=den)


def _hodnoty_bunky(projekt, rozpis, index):
    """Vrátí (seznam lékařů, požadováno, chybí, text pro konzoli)."""
    den = index // 2
    smena = index % 2
    datum = _datum(rozpis, den)
    pozadovano = projekt.pocet_pozadovany(datum, smena)
    ids = list(rozpis.tymy[index])
    jmena = [_lekar(projekt, i) for i in ids]
    chybi = max(0, pozadovano - len(ids))
    if pozadovano == 0 and not jmena:
        text = "-"
    elif not jmena:
        text = "CHYBÍ (%d)" % chybi
    else:
        text = ", ".join(jmena)
        if chybi:
            text += "  [CHYBÍ %d]" % chybi
    return jmena, pozadovano, chybi, text


def vypis_tabulku(projekt, rozpis):
    """Textová tabulka rozpisu po dnech (i s vyznačením chybějících lékařů)."""
    radky = []
    stav = "v pořádku" if rozpis.platny else "s upozorněními (%d)" % len(rozpis.problemy)
    radky.append("Rozpis č. %d – %s" % (rozpis.id, rozpis.obdobi_text))
    radky.append("Stav: %s | skóre preferencí: %d" % (stav, rozpis.skore))
    hlavicka = ["Den", "Datum", "Den v týdnu", "Denní služba", "Noční služba"]
    data = []
    for den in range(rozpis.pocet_dni):
        datum = _datum(rozpis, den)
        data.append([
            str(den + 1),
            datum.strftime("%d.%m.%Y"),
            NAZVY_DNU[datum.weekday()],
            _hodnoty_bunky(projekt, rozpis, 2 * den)[3],
            _hodnoty_bunky(projekt, rozpis, 2 * den + 1)[3],
        ])
    sirky = [len(hlavicka[i]) for i in range(5)]
    for radek in data:
        for i in range(5):
            sirky[i] = max(sirky[i], len(radek[i]))
    radky.append(" | ".join(hlavicka[i].ljust(sirky[i]) for i in range(5)))
    radky.append("-+-".join("-" * sirky[i] for i in range(5)))
    for radek in data:
        radky.append(" | ".join(radek[i].ljust(sirky[i]) for i in range(5)))
    return "\n".join(radky)


def _html_stranka(projekt, rozpis, cas_exportu):
    esc = html.escape
    stav_text = "V pořádku – všechna pravidla jsou splněna." if rozpis.platny else \
        "Nutná kontrola – rozpis má %d upozornění (viz níže)." % len(rozpis.problemy)
    casti = []
    casti.append("<!DOCTYPE html>")
    casti.append('<html lang="cs">')
    casti.append("<head>")
    casti.append('<meta charset="utf-8">')
    casti.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    casti.append("<title>Rozpis služeb – %s</title>" % esc(projekt.nazev))
    casti.append(
        "<style>"
        "*{box-sizing:border-box;}"
        "body{font-family:Arial,Helvetica,sans-serif;margin:24px;color:#1f2933;background:#f4f7fa;}"
        ".stranka{max-width:1000px;margin:0 auto;background:#fff;padding:26px 30px;border-radius:10px;"
        "box-shadow:0 2px 10px rgba(0,0,0,0.08);}"
        ".tisk{display:flex;justify-content:flex-end;margin-bottom:8px;}"
        "button.tlacitko-tisk{background:#1d4ed8;color:#fff;border:none;border-radius:6px;padding:10px 18px;"
        "font-size:15px;cursor:pointer;} button.tlacitko-tisk:hover{background:#1e40af;}"
        "h1{color:#12355b;margin:0 0 4px 0;font-size:26px;}"
        ".podnadpis{color:#52606d;margin:0 0 16px 0;font-size:15px;}"
        ".info{display:grid;grid-template-columns:1fr 1fr;gap:4px 24px;background:#f8fafc;border:1px solid #d5dde5;"
        "border-radius:8px;padding:12px 16px;margin-bottom:16px;font-size:14px;}"
        ".info p{margin:3px 0;}"
        ".stav-ok{color:#15803d;font-weight:bold;} .stav-chyba{color:#b91c1c;font-weight:bold;}"
        "h2{color:#12355b;font-size:19px;margin:22px 0 8px 0;}"
        "table{border-collapse:collapse;width:100%;margin:8px 0 18px 0;font-size:14px;}"
        "th,td{border:1px solid #c8d1da;padding:8px 10px;text-align:left;vertical-align:top;}"
        "th{background:#e7eef5;color:#12355b;} td.denni{background:#fffbeb;} td.nocni{background:#eef4ff;}"
        "td.mala{width:74px;text-align:center;} td.den{width:92px;text-align:center;} td.datum{width:104px;}"
        ".osoba{margin-bottom:3px;} .kontakt{color:#64748b;font-size:12px;margin-left:4px;}"
        ".chybi{color:#b91c1c;font-weight:bold;} td.cell-chybi{background:#fef2f2 !important;}"
        ".upozorneni{background:#fff7ed;border:1px solid #fdba74;border-radius:8px;padding:10px 14px;margin:12px 0;}"
        ".upozorneni ul{margin:6px 0 0 20px;padding:0;} .upozorneni li{margin:2px 0;}"
        ".paticka{margin-top:24px;color:#64748b;font-size:12px;border-top:1px solid #e2e8f0;padding-top:10px;}"
        "@media(max-width:700px){.info{grid-template-columns:1fr;} body{margin:10px;} .stranka{padding:16px;}}"
        "@page{size:A4 portrait;margin:12mm;}"
        "@media print{body{background:#fff;margin:0;} .stranka{box-shadow:none;padding:0;max-width:none;}"
        ".tisk{display:none !important;} table{break-inside:auto;} tr{break-inside:avoid;}"
        "thead{display:table-header-group;} h2{break-after:avoid;}}"
        "</style>"
    )
    casti.append("</head>")
    casti.append("<body>")
    casti.append('<div class="stranka">')
    casti.append('<div class="tisk"><button class="tlacitko-tisk" onclick="window.print()">'
                 'Vytisknout / uložit jako PDF</button></div>')
    casti.append("<h1>Rozpis služeb – %s</h1>" % esc(projekt.nazev))
    casti.append('<p class="podnadpis">%s · %s</p>' % (esc(rozpis.nazev), esc(rozpis.obdobi_text)))
    casti.append('<div class="info">')
    casti.append("<p><strong>Období:</strong> %s</p>" % esc(rozpis.obdobi_text))
    casti.append("<p><strong>Vytvořeno:</strong> %s</p>" % esc(rozpis.vytvoreno.strftime("%d.%m.%Y %H:%M")))
    casti.append("<p><strong>Rozpis č.:</strong> %d (%s)</p>" % (rozpis.id, esc(rozpis.zdroj)))
    casti.append("<p><strong>Skóre preferencí:</strong> %d</p>" % rozpis.skore)
    stav_trida = "stav-ok" if rozpis.platny else "stav-chyba"
    casti.append('<p><strong>Stav:</strong> <span class="%s">%s</span></p>' % (stav_trida, esc(stav_text)))
    casti.append("</div>")

    if rozpis.problemy:
        casti.append('<div class="upozorneni"><strong>Upozornění k rozpisu:</strong><ul>')
        for problem in rozpis.problemy:
            casti.append("<li>%s</li>" % esc(problem))
        casti.append("</ul></div>")

    # Tabulka rozpisu
    casti.append("<h2>Rozpis podle dnů</h2>")
    casti.append("<table>")
    casti.append("<thead><tr><th>Den</th><th>Datum</th><th>Den v týdnu</th>"
                 "<th>Denní služba</th><th>Noční služba</th></tr></thead>")
    casti.append("<tbody>")
    for den in range(rozpis.pocet_dni):
        datum = _datum(rozpis, den)
        bunky = []
        for smena in (DENNI, NOCNI):
            index = 2 * den + smena
            jmena, pozadovano, chybi, _ = _hodnoty_bunky(projekt, rozpis, index)
            trida = "denni" if smena == DENNI else "nocni"
            if chybi > 0 or (pozadovano > 0 and not jmena):
                trida += " cell-chybi"
            obsah = []
            ids = rozpis.tymy[index]
            if ids:
                for id_doktora in ids:
                    doktor = projekt.najdi_doktora(id_doktora)
                    if doktor is None:
                        obsah.append('<div class="osoba chybi">Neznámý lékař #%s</div>' % id_doktora)
                    else:
                        kontakty = []
                        if doktor.telefon:
                            kontakty.append("tel. " + doktor.telefon)
                        if doktor.email:
                            kontakty.append(doktor.email)
                        kontakt = ""
                        if kontakty:
                            kontakt = '<span class="kontakt">%s</span>' % esc(" · ".join(kontakty))
                        obsah.append('<div class="osoba">%s%s</div>' % (esc(doktor.nazev), kontakt))
            elif pozadovano == 0:
                obsah.append('<div class="osoba">–</div>')
            if chybi > 0:
                obsah.append('<div class="chybi">CHYBÍ – chybí %d</div>' % chybi)
            bunky.append('<td class="%s">%s</td>' % (trida, "".join(obsah)))
        casti.append("<tr><td class=\"den\">%d</td><td class=\"datum\">%s</td><td>%s</td>%s%s</tr>" % (
            den + 1, datum.strftime("%d.%m.%Y"), esc(NAZVY_DNU[datum.weekday()]), bunky[0], bunky[1]))
    casti.append("</tbody></table>")

    # Přehled lékařů a kontaktů (telefon a e-mail zvlášť)
    casti.append("<h2>Lékaři a kontakty</h2>")
    casti.append("<table><thead><tr><th>Lékař</th><th>Telefon</th><th>E-mail</th>"
                 "<th>Kvalifikace</th></tr></thead><tbody>")
    for id_doktora in rozpis.vybrani_ids:
        doktor = projekt.najdi_doktora(id_doktora)
        if doktor is None:
            continue
        casti.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            esc(doktor.nazev), esc(doktor.telefon_text), esc(doktor.email_text),
            esc(doktor.kvalifikace_text)))
    casti.append("</tbody></table>")

    casti.append('<p class="paticka">Vygenerováno %s · Plánování služeb lékařů · '
                 'tlačítkem „Vytisknout / uložit jako PDF“ lze rozpis uložit jako PDF a poslat lékařům.</p>'
                 % esc(cas_exportu.strftime("%d.%m.%Y %H:%M:%S")))
    casti.append("</div>")
    casti.append("</body></html>")
    return "\n".join(casti)


def zapis_html(cesta, projekt, rozpis):
    with open(cesta, "w", encoding="utf-8", newline="\n") as soubor:
        soubor.write(_html_stranka(projekt, rozpis, datetime.now()))
    return cesta


def zapis_csv(cesta, projekt, rozpis):
    with open(cesta, "w", encoding="utf-8-sig", newline="") as soubor:
        zapisovac = csv.writer(soubor, delimiter=";")
        zapisovac.writerow([
            "cislo_rozpisu", "nazev", "den", "datum", "den_v_tydnu", "smena",
            "pozadovano", "pocet", "chybi", "lekari", "telefony", "emaily",
        ])
        for den in range(rozpis.pocet_dni):
            datum = _datum(rozpis, den)
            for smena in (DENNI, NOCNI):
                index = 2 * den + smena
                ids = list(rozpis.tymy[index])
                jmena = [_lekar(projekt, i) for i in ids]
                telefony = []
                emaily = []
                for i in ids:
                    doktor = projekt.najdi_doktora(i)
                    telefony.append(doktor.telefon if doktor is not None and doktor.telefon else "-")
                    emaily.append(doktor.email if doktor is not None and doktor.email else "-")
                pozadovano = projekt.pocet_pozadovany(datum, smena)
                chybi = max(0, pozadovano - len(ids))
                zapisovac.writerow([
                    rozpis.id, rozpis.nazev, den + 1, datum.isoformat(), NAZVY_DNU[datum.weekday()],
                    SMENY[smena], pozadovano, len(ids), chybi, ", ".join(jmena),
                    ", ".join(telefony), ", ".join(emaily),
                ])
    return cesta


def _konfigurace_pro_kalendar(projekt, rozpis):
    k = Konfigurace("Projekt: %s" % projekt.nazev, rozpis.start, rozpis.pocet_dni)
    k.lekari = [d.nazev for d in projekt.doktori]
    k.index_lekari = {d.nazev: i for i, d in enumerate(projekt.doktori)}
    index_podle_id = {d.id: i for i, d in enumerate(projekt.doktori)}
    tymy = []
    for tym in rozpis.tymy:
        tymy.append(tuple(index_podle_id[i] for i in tym if i in index_podle_id))
    return k, tuple(tymy)


def exportuj_rozpis(projekt, rozpis, vystupy_dir):
    """Vytvoří složku vystupy/rozpis-<id>/ s HTML, CSV a kalendáři .ics."""
    adresar = os.path.join(vystupy_dir, "rozpis-%d" % rozpis.id)
    if os.path.isdir(adresar):
        shutil.rmtree(adresar)
    os.makedirs(adresar, exist_ok=True)
    cesta_html = os.path.join(adresar, "prehled.html")
    cesta_csv = os.path.join(adresar, "rozpis.csv")
    zapis_html(cesta_html, projekt, rozpis)
    zapis_csv(cesta_csv, projekt, rozpis)
    adresar_kalendar = os.path.join(adresar, "kalendar")
    k, tymy = _konfigurace_pro_kalendar(projekt, rozpis)
    kalendare = []
    if projekt.doktori:
        kalendare = uloz_kalendar(
            k, tymy, adresar_kalendar, cislo=rozpis.id, run_id="projekt-rozpis-%d" % rozpis.id
        )
    return {
        "adresar": adresar,
        "html": cesta_html,
        "csv": cesta_csv,
        "kalendare": kalendare,
    }


def otevri_v_prohlizeci(cesta):
    """Otevře HTML přehled v systémovém prohlížeči (pokud je k dispozici)."""
    try:
        webbrowser.open(Path(cesta).resolve().as_uri())
        return True
    except Exception:
        return False
