# Plánování služeb lékařů v malé nemocnici

Školní programátorský projekt – **interaktivní aplikace** pro plánování denních a nočních služeb lékařů v nemocnici.

- **Autorka:** Anastasiia Liashenko
- **Škola:** Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30
- **Kontakt:** GitHub [nastiiimici](https://github.com/nastiiimici)
- **Repozitář:** <https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici>
- **Školní rok:** 2026/2027
- **Jazyk:** Python 3.8 nebo novější, pouze standardní knihovna (žádné knihovny třetích stran)

Podrobná dokumentace je v souboru [doc/documentation.md](doc/documentation.md).

## Jak aplikace funguje

Aplikace je konzolová, ovládá se **krátkými příkazy** (jedno písmeno / číslo) v přehledném menu. Po spuštění je **prázdná – neobsahuje žádná předvyplněná data ani ukázkové rozpisy**. Všechno si uživatel vytváří sám:

1. **Lékaři (L)** – přidání lékaře: jméno, příjmení, **telefon** a **e-mail** (zvlášť, oba povinné – žádný Instagram), nepovinně kvalifikace a **maximum hodin týdně** (úvazek, násobek 12; Enter = bez maxima). Nový lékař má **minimum hodin týdně výchozí 24 h** (0 = bez minima). Kvalifikace se neopisují ručně: aplikace nabídne **číslovaný katalog** (1 chirurgie, 2 intenzivní medicína, 3 anesteziologie, …) a zadáš jen čísla těch, které lékař má. **Nový lékař může pracovat všechny dny (denní i noční)** a hned po přidání se aplikace zeptá, jestli chceš dny upravit. Při úpravě lékaře (`L → U`) se zobrazí **číslované menu polí** (1 jméno, 2 příjmení, 3 telefon, 4 e-mail, 5 kvalifikace, 6 minimum, 7 maximum, 8 dostupnost, Z zpět) – měníš jen to pole, které zvolíš, a ostatní zůstanou beze změny.
2. **Dostupnost (D)** – výběr **dnů a směn, které lékař může pracovat**: čísla 1–7 = denní pondělí–neděle, 8–14 = noční pondělí–neděle. Zadáš jen čísla dnů, které může (např. `1,2,3,8,9` nebo `1-5,8-12`); `Enter` ponechá současnou dostupnost, `Z` zruší. Lze vybrat jen denní nebo jen noční směnu, ale ne prázdný výběr – lékař musí mít alespoň jeden den alespoň na jedné směně. Přidat lze i volno / dovolenou na konkrétní dny (třeba 8. 1. – 14. 1.).
3. **Pravidla (P)** – nepovinná pravidla: obsazení směn (kolik lékařů denně/nocně, všední/víkend), max. služeb na den, zákaz denní služby po noční, počty služeb lékaře (min/max, týden/celkem, denní/noční), série dnů/nocí po sobě, dvojice (nesmějí spolu / spolu jen o víkendu), společníci, požadavky na kvalifikaci (výběr číslem z katalogu), preference a počet procesů. Výchozí je 1 lékař na denní i noční směnu, max. 1 služba na den a zákaz denní služby po noční. **Minimum i maximum hodin týdně se nastavuje u každého lékaře zvlášť v `L → P`/`L → U`.**
4. **Rozpisy (R)** – vytvoření rozpisu na **příští týden**, **další 2 týdny**, **příští měsíc** nebo vlastní období; vybere se, kteří lékaři mají být v rozpisu, a spustí se hledání. **Úvazek (minimum a maximum hodin týdně) platí pro každý plný 7denní týden a počítá se pro každého lékaře podle jeho hodnot**; aplikace nejdřív naplní minima, pak spravedlivě rozdělí zbylé směny do maxim a zbytek dá lékařům bez maxima. Když minimum nejde splnit všem, rozdělí směny spravedlivě a upozorní na to (červeně v reportu i v konzoli). Rozpis lze zobrazit (včetně **počtu hodin celkem i po týdnech**), **ručně upravit** (přidat / odebrat / vyměnit lékaře na směně – aplikace okamžitě upozorní na porušená pravidla a chybějící lékaře), exportovat a smazat.
5. **Export (R → E)** – aplikace se zeptá, co exportovat: `[H]` jen HTML přehled (tisk / PDF), nebo `[K]` HTML přehled + kalendáře **`.ics`** pro každého lékaře. HTML obsahuje tlačítko **„Vytisknout / uložit jako PDF“** (v prohlížeči pak stačí zvolit Uložit jako PDF) a tabulku **Počet hodin** (minimum/maximum týdně, hodiny v jednotlivých týdnech, zbylé dny, denní/noční celkem a celkem; 1 směna = 12 h, pod minimem / nad maximem červeně). CSV se neexportuje. HTML se po exportu automaticky otevře v prohlížeči.
6. **Projekt (S)** – více projektů (různé nemocnice): uložit jako, načíst jiný, vytvořit nový prázdný. Data se automaticky ukládají do `data/project.json` (JSON se necommituje do Gitu).

Když úplný rozpis neexistuje (např. někdo chybí), aplikace vypíše **konkrétní dny a směny, kde lékaři chybí** – kdo je k dispozici, kolik lékařů chybí a proč (nedostupnost, kvalifikace, max. 1 služba na den…).

## Rychlé spuštění

Není potřeba nic instalovat (kromě Pythonu 3.8+). Žádné `pip install`, databáze ani PyCharm.

### Windows

1. Stáhni nebo naklonuj repozitář a rozbal ho do obyčejné složky.
2. Dvojklikem spusť `bin\run.bat` (nebo v příkazové řádce ve složce projektu napiš `bin\run.bat`).
3. `run.bat` sám zkusí `py -3`, a když není, tak `python`.

Ručně: `py -3 main.py` (případně `python main.py`).

### macOS / Linux

```bash
bin/run.sh
```

nebo `python3 main.py`.

### V PyCharmu (jen pro vývoj a ladění)

- Otevři celou složku projektu a spusť **`main.py`** (pravé tlačítko → Run 'main'), případně použij připravenou konfiguraci **Spustit aplikaci** vpravo nahoře.
- **Nespouštěj `src/__init__.py` ani `src/app.py` přímo** – spouštěj vždy `main.py` (nebo připravenou konfiguraci / `bin/run.*`).
- Při ladění je potřeba spouštět celý soubor, ne jednotlivé řádky v Python Console (pracovní procesy potřebují normální spuštění souboru).

## Rychlý přehled ovládání

Hlavní menu:

```text
[L] Lékaři       – přidat, upravit, smazat, vypsat
[D] Dostupnost   – dny a směny, volno / dovolená
[P] Pravidla     – obsazení směn, počty služeb, vztahy, kvalifikace, preference
[R] Rozpisy      – vytvořit nový rozpis, zobrazit, upravit, exportovat
[S] Projekt      – uložit jako, načíst jiný, nový prázdný projekt
[N] Nápověda
[K] Konec
```

V podmenu všude funguje `Z` = zpět a `Enter` často znamená výchozí hodnotu (např. ponechat současné). Čísla lékařů se zadávají podle zobrazeného seznamu.

Příklad první práce s aplikací:

```text
L → P   Adam / Novák / +420 777 123 456 / adam@email.cz / 1 (katalog: chirurgie) / 84 (max. 84 h/týden) → n (nechat všechny dny)
L → P   Barbora / Svobodová / 777 654 321 / barbora@email.cz / Enter (žádná kvalifikace) / Enter (bez maxima) → n
L → U   1 (Adam Novák) → 8 (dostupnost) → 1,2,4,5,6,7 (denní po,út,čt,pá,so,ne; noční nic) → Z
         (v číslovaném menu lze změnit i pole 1–7, např. 6 = minimum 36 h/týden, 0 = bez minima)
R → N   4 → 2026-01-05 → 7 → Enter (všichni lékaři) → Enter (spustit generování)
R → V   1 (zobrazit)
R → U   1 → O (odebrat lékaře) → 1 → d → 1 → a (ponechat i s upozorněním)
R → E   1 – soubory vzniknou ve outputs/schedule-1/ a HTML se otevře v prohlížeči
K       konec
```

## Jak se rozpis hledá

Při vytváření nového rozpisu (R → N) se uživatel **na žádnou technologii neptá**. Aplikace po potvrzení sama automaticky spustí hledání prvního platného rozpisu (rychlé a pro běžného uživatele srozumitelné). Pokud žádný rozpis neexistuje, vypíše důvody a chybějící směny.

**Úvazek (minimum a maximum hodin týdně):** u každého lékaře se nastavuje zvlášť (minimum výchozí 24 h, 0 = bez minima; maximum nepovinné) a platí jen pro plné 7denní týdny od začátku období. V každém plném týdnu se nejdřív naplní minima všech lékařů, pak se zbylé směny spravedlivě rozdělují mezi všechny lékaře (dokud nedosáhnou svého maxima) a zbytek dostanou lékaři bez maxima. Když minimum nejde splnit všem (málo směn nebo to nedovolí dostupnost/ostatní pravidla), aplikace zkusí spravedlivé rozdělení, rozpis označí jako „s upozorněními“ a vypíše červené upozornění v konzoli i v HTML reportu. Když součet maxim všech lékařů nestačí na pokrytí směn v týdnu, aplikace vypíše důvod a rozpis nevytvoří. Při změně úvazku nebo pravidel se existující rozpisy při uložení i načtení znovu zkontrolují.

Hledání je zrychlené: prořezává větve podle toho, kolik směn ještě který lékař může stihnout (dostupnost + max. služeb na den), a sestavy zkouší přednostně s lékaři, kteří mají nejméně možností. Před spuštěním navíc staticky ověří, zda vůbec někdo může splnit týdenní/celková minima (např. pravidlo `P → C` na poslední neúplný týden) a zda si u některého lékaře neodporují minima s maximy (např. minimum 3 směny týdně proti pravidlu `P → C` max. 2 směny týdně) – když ano, hned vypíše konkrétní důvod. První pokus (ideálně spravedlivé rozdělení) má časový limit 3 s, záložní pokusy 8 s aktivního času (bez pauzy), takže se aplikace nikdy nezasekne a v nejhorším přejde na záložní rozpis s upozorněním.

Režimy hledání (LIMIT / BEZ OMEZENÍ / TIMEOUT) zůstávají jen jako vnitřní možnost pro testy a odborné použití, v menu se neobjevují.

Během generování (běží skutečné paralelní pracovní procesy) lze psát krátké příkazy:

| Příkaz | Význam |
|---|---|
| `s` | stav výpočtu a tabulka pracovních procesů |
| `p` | pauza |
| `o` | pokračuj |
| `r` | restart výpočtu od začátku |
| `x` | přerušit výpočet a vrátit se do menu (můžeš upravit zadání) |
| `k` | okamžitě ukončit celou aplikaci i všechny procesy |

## Co je „něco navíc“

- **Export do kalendáře `.ics`** pro každého lékaře (lze importovat do Google Kalendáře, Outlooku, Apple Kalendáře). Jde o ruční zápis textu podle RFC 5545 bez knihovny třetích stran.
- **HTML přehled s tlačítkem pro tisk / uložení jako PDF** – rozpis lze poslat lékařům jako PDF; HTML se po exportu automaticky otevře v prohlížeči.
- **Diagnostika chybějících směn** – když úplný rozpis nejde sestavit, aplikace ukáže konkrétní den, směnu, počet chybějících lékařů a dostupné lékaře.
- **Týdenní úvazky a spravedlivé rozdělení směn** – minimum i maximum hodin týdně lze nastavit každému lékaři zvlášť a aplikace podle nich automaticky rozdělí směny.

## Struktura projektu

```text
main.py                  vstupní bod aplikace
src/
  app.py                 hlavní třída App, spuštění, hlavní menu, nápověda a menu projektu
  menu_base.py           vstupy a pomocné metody, menu lékařů, menu dostupnosti a volna
  menu_rules.py          menu pravidel, počtů, sérií, vztahů, kvalifikací a preferencí
  menu_schedules.py      menu rozpisů, generování, export a ruční úprava
  project.py             lékaři, úvazky, dostupnost, pravidla, rozpisy, ukládání do JSON
  configuration.py       datový model Config, Rule a pomocné funkce
  validation.py          detailní kontrola rozpisu a diagnostika chybějících směn
  schedule_export.py     textová tabulka, počet hodin, HTML (tisk/PDF), volitelné .ics a otevření prohlížeče
  output.py              HTML escapování, formát času, generování .ics kalendářů
  solver.py              backtracking, pravidla, rozdělení hledání na úkoly
  worker.py              pracovní proces (multiprocessing.Process)
  controller.py          řízení běhu, fronty, časovač, logy, výsledky
  controller_status.py   průběžný stav běhu a tabulka pracovních procesů
  run_messages.py        zpracování zpráv od pracovních procesů
  log_manager.py         zápis logů
data/                    sem se ukládají tvoje projekty (data/*.json; výchozí data/project.json)
test/                    automatické testy (unittest); scénáře ze zadání v test/helpers.py
doc/documentation.md     podrobná dokumentace projektu
bin/                     run.bat/run.sh, test.bat/test.sh
.run/                    připravená run konfigurace pro PyCharm
logs/                    vytváří se za běhu – logy jednotlivých běhů
outputs/                 vytváří se za běhu – exporty rozpisů (HTML, případně .ics)
```

Všechny názvy tříd, funkcí, proměnných, souborů a složek v kódu jsou anglicky; texty a hlášky aplikace jsou česky.

## Logy a výstupy

- **Logy** jsou v `logs/run-<datum>-<cas>/` (případně s pořadovým číslem): `main.log` (řídicí proces) a `worker-N.log` (jednotlivé pracovní procesy). Klíčové události se ukládají na disk okamžitě (`flush()`), takže jde dohledat průběh i po pádu nebo restartu PC.
- **Exporty** příkaz R → E ukládá do `outputs/schedule-<ID>/`:
  - `overview.html` – přehledný rozpis s tabulkou **Počet hodin** (minimum/maximum týdně, hodiny po týdnech, zbylé dny, denní/noční celkem a celkem; pod minimem / nad maximem červeně), oddělenými sloupci **Telefon** a **E-mail** a tlačítkem „Vytisknout / uložit jako PDF“ (po exportu se automaticky otevře v prohlížeči). Volba `[H]` vytvoří jen tento HTML soubor,
  - `calendar/Jmeno_Prijmeni.ics` – kalendáře pro lékaře (jen při volbě `[K]`).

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

Testy ověřují model projektu (telefon a e-mail zvlášť, katalog kvalifikací, dostupnost a volna), týdenní úvazky a spravedlivé rozdělení směn (`test/test_workload.py`), pravidla, hledač, detailní validaci a diagnostiku, exporty (HTML/`.ics`), skutečné paralelní procesy, vnitřní režimy LIMIT/TIMEOUT, pauzu/pokračování/restart, logy a živý běh interaktivní aplikace (přidání lékařů → vygenerování → zobrazení → ruční úprava → export). Ukázkové situace ze zadání (VO1, VT2, VU3, O4V, R5X) jsou sestavené v `test/helpers.py` pomocí modelu `Project`, takže v `data/` nezůstávají žádná předvyplněná data. Aktuálně je v sadě **111 testů**.

## Použité konstrukce z výuky

Projekt záměrně používá jen konstrukce z probraných témat PV (Moodle kurz PV C4abc): základy, výjimky, kolekce, řetězce, OOP, closure, moduly, dědičnost (mixiny), generátory, `unittest`, paralelní programování (`Process`, `Queue`, `Event`, `Value`, `Thread`, `queue.Queue`) a práci se soubory (text, JSON, `os`, `shutil`). Nepoužívá regulární výrazy, `itertools`, `deque`, `unicodedata`, `traceback`, `html`, `pathlib`, `tempfile`, `subprocess`, `pickle`, binární soubory, XML, databázi ani síť. Pro automatické otevření exportovaného HTML v prohlížeči používá standardní modul `webbrowser`. Podrobný přehled konstrukcí a jejich vysvětlení je v kapitole 5.5 dokumentace.

## Dokumentace, licence a známé chyby

- Podrobná dokumentace: [doc/documentation.md](doc/documentation.md)
- Projekt nepoužívá databázi, síť ani externí služby – jen standardní knihovnu Pythonu.
- **Autorství a AI:** při tvorbě projektu byla použita AI. Přesné rozdělení, které části kódu jsou dílem AI a které odpovídají úrovni a schopnostem autorky, je v kapitole 6.2 dokumentace; další informace v kapitolách 5.5 a 13. Před odevzdáním si kód projdi a nauč se ho vysvětlit – škola hodnotí porozumění.
- Známá omezení a nápady na rozšíření jsou v dokumentaci (kapitola 11).
