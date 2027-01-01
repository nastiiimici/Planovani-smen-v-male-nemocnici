# Plánování služeb lékařů v malé nemocnici

Školní programátorský projekt – **konzolová aplikace**, která načte projekt ze souboru JSON, paralelně vygeneruje rozpis denních a nočních služeb lékařů a uloží ho jako HTML přehled (tisk/PDF), případně i kalendáře `.ics`.

- **Autorka:** Anastasiia Liashenko
- **Škola:** Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30
- **Kontakt:** GitHub [nastiiimici](https://github.com/nastiiimici)
- **Repozitář:** <https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici>
- **Školní rok:** 2026/2027
- **Jazyk:** Python 3.8 nebo novější, pouze standardní knihovna (žádné knihovny třetích stran)

Podrobná dokumentace je v souboru [doc/documentation.md](doc/documentation.md).

## Jak aplikace funguje

Všechna data se zapisují do **JSON souboru** – žádné dlouhé menu v konzoli. Program postupuje takto:

1. načte JSON soubor s lékaři, dostupnostmi, úvazky, obsazením směn a pravidly,
2. zkontroluje data a vypíše srozumitelnou českou chybu, když v JSONu něco chybí nebo nesedí,
3. spustí **paralelní hledání** rozpisu (více pracovních procesů najednou),
4. vypíše nalezený rozpis a tabulku počtu hodin,
5. uloží **výstup i zálohu** do nové složky v `vystupy/`:
   - `<nazev>_<od>_<do>.json` – přesná kopie vstupního JSONu, ze kterého se rozpis generoval,
   - `<nazev>_<od>_<do>.html` – rozpis s tlačítkem **Vytisknout / uložit jako PDF** (HTML se automaticky otevře v prohlížeči, pokud není v JSONu vypnuté),
   - `<nazev>_<od>_<do>_<Jmeno>_<Prijmeni>.ics` – kalendáře pro jednotlivé lékaře, když je `"ics": true`.

**Ruční úprava rozpisu ani interaktivní menu nejsou součástí této zjednodušené verze.** Při generování lze ale do konzole pořád psát příkazy `s`, `p`, `o`, `r`, `x`, `k`.

## Rychlé spuštění

Není potřeba nic instalovat (kromě Pythonu 3.8+). Žádné `pip install`, databáze ani PyCharm.

### Příprava vstupního souboru

- **`data/muj_projekt.json`** – tvůj aktivní projekt, načítá se při spuštění bez parametru.
- **`ukazka_projektu.json`** – ukázkový projekt v kořeni (můžeš ho spustit přímo nebo si ho zkopírovat jako `data/muj_projekt.json`).
- **`data/stary_projekt_puvodni_format.json`** – archiv původního formátu, aplikace ho nepoužívá.

Spuštění s výchozím `data/muj_projekt.json`:

```bash
python3 main.py
```

Spuštění ukázky nebo jiného projektu:

```bash
python3 main.py ukazka_projektu.json
python3 main.py data/jiny_projekt.json
```

Data v `data/*.json` se necommitují do Gitu.

### Windows

1. Stáhni nebo naklonuj repozitář a rozbal ho do obyčejné složky.
2. Dvojklikem spusť `bin\run.bat` (nebo v příkazové řádce ve složce projektu napiš `bin\run.bat`).
3. Skript sám najde `py -3` nebo `python` a spustí `main.py`.
4. Jiný vlastní JSON můžeš předat jako parametr: `bin\run.bat ukazka_projektu.json`.

Ručně: `py -3 main.py` (případně `python main.py`).

### macOS / Linux

```bash
bin/run.sh
```

nebo:

```bash
python3 main.py ukazka_projektu.json
```

### V PyCharmu (jen pro vývoj a ladění)

- Otevři celou složku projektu a spusť **`main.py`** (pravé tlačítko → Run 'main'), případně použij připravenou konfiguraci **Spustit aplikaci** vpravo nahoře.
- **Nespouštěj `src/__init__.py` ani jednotlivé moduly v `src/` přímo** – spouštěj vždy `main.py`.
- Pro paralelní pracovní procesy je potřeba spouštět celý soubor `main.py`, ne jednotlivé řádky v Python Console.

## Názvy výstupů a záloh

Každé spuštění vytvoří novou složku v `vystupy/`. Její název se skládá z **názvu projektu** a **období**:

```text
Moje_nemocnice_2027-01-04_2027-01-10/
```

Pravidla názvů:

- mezery se změní na `_`, diakritika se převede na ASCII znaky (`Novák` → `Novak`),
- období je `RRRR-MM-DD_RRRR-MM-DD` (začátek_konec),
- když už složka se stejným názvem existuje, vytvoří se `..._2`, `..._3` atd.; nic se nepřepíše.

Příklad kompletní složky:

```text
vystupy/
  Moje_nemocnice_2027-01-04_2027-01-10/
    Moje_nemocnice_2027-01-04_2027-01-10.json
    Moje_nemocnice_2027-01-04_2027-01-10.html
    Moje_nemocnice_2027-01-04_2027-01-10_Jan_Zabal.ics
    Moje_nemocnice_2027-01-04_2027-01-10_Eva_Farna.ics
    ...
```

JSON uvnitř složky je záloha vstupu – dá se z něj kdykoli znovu spustit generování:

```bash
python3 main.py vystupy/Moje_nemocnice_2027-01-04_2027-01-10/Moje_nemocnice_2027-01-04_2027-01-10.json
```

## Struktura JSONu

Ukázka je v souboru [`ukazka_projektu.json`](ukazka_projektu.json). Hlavní části:

```json
{
  "nazev": "Moje nemocnice",
  "obdobi": { "od": "2027-01-04", "dni": 7 },
  "vybrani_doktori": "vse",
  "vystup": { "ics": false, "otevrit_html": true },
  "procesy": 2,
  "obsazeni": {
    "vsedni": { "denni": 1, "nocni": 1 },
    "vikend": { "denni": 1, "nocni": 1 }
  },
  "max_sluzeb_denne": 1,
  "zakaz_denni_po_nocni": false,
  "doktori": [
    {
      "id": 1,
      "jmeno": "Adam",
      "prijmeni": "Novák",
      "telefon": "777 123 456",
      "email": "adam@email.cz",
      "kvalifikace": ["chirurgie"],
      "minimum_hodin_tydne": 24,
      "maximum_hodin_tydne": 48,
      "dostupnost": {
        "denni": [0, 1, 2, 3, 4, 5, 6],
        "nocni": [0, 1, 2, 3, 4, 5, 6]
      },
      "volno": []
    }
  ],
  "pravidla": {
    "pocty": [],
    "serie": [],
    "dvojice": [],
    "spolecnici": [],
    "pozadavky": [],
    "preference": []
  }
}
```

### Přehled polí

| Pole | Význam |
|---|---|
| `nazev` | Název projektu / nemocnice (používá se i v názvu výstupní složky). |
| `obdobi.od`, `obdobi.dni` | Začátek období (např. `2027-01-04`) a počet dní 1–366. |
| `vybrani_doktori` | `"vse"` (nebo klíč vynech) = všichni lékaři; jinak seznam ID, např. `[1, 2, 3]`. |
| `vystup.ics` | `true` = HTML + kalendáře `.ics`; `false` = jen HTML/PDF. |
| `vystup.otevrit_html` | `true` = po exportu automaticky otevřít HTML v prohlížeči. |
| `procesy` | Počet paralelních pracovních procesů (1–128, výchozí 2). |
| `obsazeni` | Počet lékařů na denní/noční směně ve všední den a o víkendu. |
| `max_sluzeb_denne` | Maximum služeb jednoho lékaře v jeden den (výchozí 1). |
| `zakaz_denni_po_nocni` | `true` = po noční nesmí lékař následující den na denní směnu. |
| `doktori` | Seznam lékařů; povinné je `id`, `jmeno`, `prijmeni`; ostatní údaje jsou nepovinné nebo mají výchozí hodnoty. |
| `doktori[].telefon`, `email` | Nepovinné kontakty (když jsou uvedené, validují se; objeví se v HTML). |
| `doktori[].kvalifikace` | Seznam názvů z katalogu kvalifikací (viz dokumentace). |
| `doktori[].minimum_hodin_tydne` | Výchozí 24 h, násobek 12, `0` = bez minima. |
| `doktori[].maximum_hodin_tydne` | Nepovinné maximum, násobek 12, `null` = bez maxima; nesmí být menší než minimum. |
| `doktori[].dostupnost.denni`, `nocni` | Seznamy dnů `0` = pondělí … `6` = neděle, které lékař může pracovat. Když `dostupnost` vynecháš, může všechny dny. |
| `doktori[].volno` | Seznam období `{"od": "...", "do": "...", "smena": "vse" / "denni" / "nocni"}`. |
| `pravidla.pocty` | Počty služeb: `{"doktor": id, "druh": "min"/"max", "pocet": N, "oblast": "tyden"/"celkem", "smena": "vse"/"denni"/"nocni"}`. |
| `pravidla.serie` | Série: `{"doktor": id, "druh": "max_dni"/"max_noci", "pocet": N}`. |
| `pravidla.dvojice` | Dvojice: `{"doktor1": id, "doktor2": id, "druh": "nesmi_spolu"/"spolu_jen", "dny": "vse"/"vsedni"/"vikend"}`. |
| `pravidla.spolecnici` | Společníci: `{"doktor": id, "spolecnici": [id, ...]}`. |
| `pravidla.pozadavky` | Kvalifikace: `{"smena": "denni"/"nocni", "dny": "vse"/"vsedni"/"vikend", "kvalifikace": "chirurgie", "minimum": N}`. |
| `pravidla.preference` | Preference: `{"doktor": id, "smena": "denni"/"nocni", "dny": "vse"/"vsedni"/"vikend"}`. |

Když je v JSONu překlep nebo neplatná hodnota, aplikace vypíše např.:

```text
CHYBA: Chyba v JSONu – doktor 2 (Edik Shiran): maximum lékaře (12 h/týden) je menší než jeho minimum (24 h/týden).
```

## Jak se rozpis hledá

- **Úvazek** (minimum a maximum hodin týdně) se nastavuje u každého lékaře zvlášť a platí jen pro plné 7denní týdny.
- V každém plném týdnu se nejdřív naplní minima, pak se zbylé směny spravedlivě rozdělují do maxim a zbytek dostanou lékaři bez maxima.
- Když minimum nejde splnit všem, aplikace zkusí spravedlivé rozdělení bez minim, uloží rozpis s upozorněním a vypíše ho červeně v HTML.
- Když součet maxim všech lékařů nestačí na pokrytí směn v týdnu, vypíše důvod a rozpis nevytvoří.
- Před spuštěním se staticky ověří, jestli někdo vůbec může splnit minima podle dostupnosti a zda si minima a maxima neodporují (např. minimum 3 směny proti pravidlu `pocty` max. 2 směny).
- Hledání používá skutečné paralelní procesy; první pokus má časový limit 3 s, záložní 8 s aktivního času.

Režimy `LIMIT`, `BEZ OMEZENÍ` a `TIMEOUT` zůstávají jen jako vnitřní možnost pro testy; interaktivní aplikace vždy hledá první platný rozpis.

Během generování můžeš psát:

| Příkaz | Význam |
|---|---|
| `s` | stav výpočtu a tabulka pracovních procesů |
| `p` | pauza |
| `o` | pokračuj |
| `r` | restart výpočtu od začátku |
| `x` | přerušit generování |
| `k` | okamžitě ukončit celou aplikaci i všechny procesy |

## Výstupy a logy

- `vystupy/<nazev>_<od>_<do>/<nazev>_<od>_<do>.json` – záloha vstupního JSONu.
- `vystupy/<nazev>_<od>_<do>/<nazev>_<od>_<do>.html` – přehledný rozpis s tabulkou **Počet hodin** (minimum/maximum týdně, hodiny po týdnech, zbylé dny, denní/noční celkem, celkem; pod minimem / nad maximem červeně), kontakty na lékaře a tlačítkem **Vytisknout / uložit jako PDF**.
- `vystupy/<nazev>_<od>_<do>/<nazev>_<od>_<do>_<Jmeno>_<Prijmeni>.ics` – jen když je `"ics": true`; denní služba 07:00–19:00, noční 19:00–07:00.
- `logs/run-<datum>-<cas>/main.log` a `worker-N.log` – průběh běhu a pracovních procesů.

CSV se neexportuje.

## Struktura projektu

```text
main.py                  vstupní bod: načtení JSONu, generování, výpis, export a záloha
ukazka_projektu.json     ukázkový vstupní JSON
src/
  input_loader.py        načtení a důkladná kontrola JSONu
  project.py             lékaři, úvazky, pravidla, rozpisy, převod na pravidla hledače
  configuration.py       datový model Config, Rule a pomocné funkce (i bezpečné názvy souborů)
  validation.py          detailní kontrola rozpisu a diagnostika chybějících směn
  schedule_export.py     textová tabulka, počet hodin, HTML (tisk/PDF), .ics, výstupy a zálohy
  output.py              HTML escapování, formát času, generování .ics kalendářů
  solver.py              backtracking, pravidla, dělení hledání na úkoly
  worker.py              pracovní proces (multiprocessing.Process)
  controller.py          řízení běhu, fronty, časovač, logy, výsledky
  controller_status.py   průběžný stav běhu a tabulka pracovních procesů
  run_messages.py        zpracování zpráv od pracovních procesů
  log_manager.py         zápis logů
data/                    uživatelské JSON projekty (data/*.json; výchozí data/muj_projekt.json)
test/                    automatické testy (unittest)
doc/documentation.md     podrobná dokumentace projektu
bin/                     run.bat/run.sh, test.bat/test.sh
.run/                    připravená run konfigurace pro PyCharm
logs/                    vytváří se za běhu – logy jednotlivých běhů
vystupy/                 vytváří se za běhu – výstupy a zálohy JSONů
```

Všechny názvy tříd, funkcí, proměnných, souborů a složek v kódu jsou anglicky; texty a hlášky aplikace jsou česky.

## Testy

Automatické testy používají vestavěný modul `unittest` (žádná knihovna navíc). Spustíš je:

```text
bin\test.bat           (Windows)
bin/test.sh            (macOS/Linux)
```

nebo ručně:

```text
python -m unittest discover -s test -t . -v
```

Testy ověřují model projektu, JSON načítání a chyby v JSONu, týdenní úvazky a spravedlivé rozdělení směn, pravidla, hledač, detailní validaci a diagnostiku, exporty (HTML/`.ics`), názvy výstupů a zálohu JSONu, skutečné paralelní procesy, vnitřní režimy LIMIT/TIMEOUT, pauzu/pokračování/restart, logy a živý průběh `main.py` od JSONu po export. Ukázkové situace ze zadání (VO1, VT2, VU3, O4V, R5X) jsou sestavené v `test/helpers.py` pomocí modelu `Project`. Aktuálně je v sadě **83 testů**.

## Použité konstrukce z výuky

Projekt záměrně používá jen konstrukce z probraných témat PV (Moodle kurz PV C4abc): základy, výjimky, kolekce, řetězce, OOP, closure, moduly, dědičnost (mixiny), generátory, `unittest`, paralelní programování (`Process`, `Queue`, `Event`, `Value`, `Thread`, `queue.Queue`) a práci se soubory (text, JSON, `os`, `shutil`). Nepoužívá regulární výrazy, `itertools`, `deque`, `unicodedata`, `traceback`, `html`, `pathlib`, `tempfile`, `subprocess`, `pickle`, binární soubory, XML, databázi ani síť. Pro automatické otevření exportovaného HTML v prohlížeči používá standardní modul `webbrowser`.

## Dokumentace, licence a známé chyby

- Podrobná dokumentace: [doc/documentation.md](doc/documentation.md)
- Projekt nepoužívá databázi, síť ani externí služby – jen standardní knihovnu Pythonu.
- **Autorství a AI:** při tvorbě projektu byla použita AI. Přesné rozdělení, které části kódu jsou dílem AI a které odpovídají úrovni a schopnostem autorky, je v kapitole 6.2 dokumentace. Před odevzdáním si kód projdi a nauč se ho vysvětlit – škola hodnotí porozumění.
- Známá omezení a nápady na rozšíření jsou v dokumentaci (kapitola 11).
