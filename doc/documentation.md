# Plánování služeb lékařů v malé nemocnici

**Dokumentace školního programátorského projektu – verze 2.4 (interaktivní aplikace)**

| Položka | Údaj |
|---|---|
| Název projektu | Plánování služeb lékařů v malé nemocnici |
| Autorka | Anastasiia Liashenko |
| Kontakt | GitHub: [nastiiimici](https://github.com/nastiiimici) |
| Repozitář | <https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici> |
| Škola | Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30 |
| Typ práce | školní programátorský projekt |
| Datum vypracování | 29. 12. 2026 – 1. 1. 2027 |
| Verze | 2.4 |
| Programovací jazyk | Python 3.8 nebo novější, pouze standardní knihovna |
| Dokument | `doc/documentation.md` |

Na tvorbě projektu se podílela autorka Anastasiia Liashenko s využitím AI. Projekt nepoužívá knihovny třetích stran ani převzatý kód třetích stran. Všechny použité konstrukce jazyka Python odpovídají probraným tématům PV – jejich přehled je v kapitole 5.5; zdroje a informace o AI jsou v kapitolách 6 a 13. Před odevzdáním musí být autorka schopna každou část kódu vysvětlit (pravidlo kurzu).

> **Poznámka k verzi 2.4:** Aplikace je plně interaktivní. Po spuštění je **prázdná** – neobsahuje žádné předvyplněné lékaře, rozpisy ani ukázková data. Uživatel si sám vytváří lékaře (jméno, příjmení, **telefon a e-mail zvlášť**, kvalifikace z číselného katalogu), jejich dostupnost (přepínání jednotlivých dnů a směn), pravidla a rozpisy. Ukázkové situace ze zadání (VO1, VT2, VU3, O4V, R5X) jsou použity **pouze v testech** ve složce `test/data/`, nikoli v aplikaci.

---

## Obsah

1. [Základní údaje](#1-základní-údaje)
2. [Specifikace požadavků](#2-specifikace-požadavků)
3. [Architektura aplikace](#3-architektura-aplikace)
4. [Popis běhu aplikace](#4-popis-běhu-aplikace)
5. [Rozhraní, protokoly a závislosti](#5-rozhraní-protokoly-a-závislosti)
6. [Právní a licenční aspekty](#6-právní-a-licenční-aspekty)
7. [Konfigurace](#7-konfigurace)
8. [Instalace, spuštění a návod k použití](#8-instalace-spuštění-a-návod-k-použití)
9. [Chybové stavy a jejich řešení](#9-chybové-stavy-a-jejich-řešení)
10. [Ověření, testování a validace](#10-ověření-testování-a-validace)
11. [Přehled verzí a známé chyby](#11-přehled-verzí-a-známé-chyby)
12. [Kontrola požadavků na dokumentaci](#12-kontrola-požadavků-na-dokumentaci)
13. [Použité zdroje](#13-použité-zdroje)

---

# 1. Základní údaje

- **Název:** Plánování služeb lékařů v malé nemocnici
- **Autorka:** Anastasiia Liashenko
- **Kontaktní údaje:** GitHub [nastiiimici](https://github.com/nastiiimici); repozitář <https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici>
- **Datum vypracování:** 29. 12. 2026 – 1. 1. 2027
- **Název školy:** Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30
- **Informace o charakteru práce:** školní programátorský projekt; aplikace je odevzdávána jako samostatný program spustitelný bez vývojového prostředí.
- **Verze aplikace:** 2.4 (interaktivní aplikace s prázdným startem)
- **Licence:** vlastní kód autorky určený pro školní účely (kapitola 6).

---

# 2. Specifikace požadavků

## 2.1 Cíl a rozsah

Cílem je vytvořit univerzální **interaktivní konzolovou aplikaci**, ve které si uživatel sám vytvoří lékaře, nastaví jejich dostupnost a pravidla a nechá vygenerovat rozpis denních a nočních (dvanáctihodinových) služeb. Rozpis lze ručně upravit, zobrazit, exportovat do HTML (tisk/PDF), CSV a kalendářů `.ics`.

Aplikace musí:

- být **prázdná při startu** – žádná předvyplněná data, žádné ukázkové scenáře v aplikaci,
- umožnit vytváření, úpravu a mazání lékařů včetně jména, příjmení, **telefonu a e-mailu zvlášť** (žádný Instagram) a kvalifikací vybíraných **jen čísly z pevného katalogu**,
- umožnit přepínat **jednotlivé dny a směny** dostupnosti lékaře (např. pondělí–středa ano, středa ne, čtvrtek ano), vypnout celou denní nebo celou noční směnu, ale **neumožnit lékaře, který nemůže nikdy pracovat** (obě směny úplně zakázané), a zadat konkrétní volna/dovolené,
- umět rozpisy na příští týden, další dva týdny, příští měsíc nebo vlastní období,
- nechat uživatele vybrat, kteří lékaři mají být v rozpisu,
- používat **skutečné fyzicky paralelní zpracování** (více souběžně počítajících procesů),
- podporovat režimy BEZ OMEZENÍ, LIMIT N a TIMEOUT X,
- zůstat interaktivně ovladatelná během výpočtu (stav, pauza, pokračování, restart, přerušení, ukončení),
- pokud úplný rozpis neexistuje, **vypočítat a vypsat, na kterých dnech a směnách lékaři chybí**,
- umět rozpis **ručně editovat** (přidat / odebrat / vyměnit lékaře na směně) a upozornit na porušená pravidla a chybějící lékaře,
- exportovat rozpis do HTML s tiskem/uložením jako PDF, do CSV a do `.ics` kalendářů pro lékaře,
- ukládat vytvořená data (projekty) a průběh výpočtu (logy).

## 2.2 Funkční požadavky

| ID | Požadavek | Jak je splněn |
|---|---|---|
| FR1 | Prázdný start bez předvyplněných dat | `Application.__init__` načte jen existující uživatelský `data/project.json`; pokud není, je projekt prázdný. Ve složce `data/` nejsou žádné ukázkové soubory. |
| FR2 | Vytvoření, úprava, výpis a mazání lékařů | Menu `L`: jméno, příjmení, **telefon** a **e-mail** (dva samostatné povinné údaje, validované; žádný Instagram), kvalifikace pouze **čísly z číselného katalogu** (1 chirurgie, 2 intenzivní medicína, 3 anesteziologie, …). Duplicitní jméno je odmítnuto; lékaře používaného v rozpisu nelze smazat. Při úpravě lékaře (`L → U`) lze rovnou upravit i jeho dostupnost. |
| FR3 | Přepínání dostupnosti jednotlivých dnů a směn | Menu `D → U` (i v rámci `L → U`): mřížka 14 položek – čísla 1–7 = denní směna (pondělí–neděle), 8–14 = noční směna; zadaná čísla se přepnou ANO/NE (např. `3` vypne středu denní, `4` zapne čtvrtek denní, `8-14` vypne celou noční). `V` = vše ano, `Z` = vše ne, `Q` = zrušit, Enter = uložit. Lze zakázat celou denní nebo celou noční směnu, ale **ne obě** – při obou prázdných aplikace uložení odmítne. |
| FR4 | Volno / dovolená na konkrétní dny | Menu `D → V`, `D → S`: období od–do, volitelně jen denní nebo noční směna. |
| FR5 | Pravidla projektu | Menu `P`: obsazení směn (všední/víkend, denní/noční), max. služeb na den, zákaz denní po noční, počty služeb (min/max, týden/celkem, typ), série dnů/nocí, dvojice, společníci, požadavky na kvalifikaci (výběr číslem z katalogu), preference, počet procesů. |
| FR6 | Volba období rozpisu | Menu `R → N`: příští týden (7 dní), další 2 týdny (14 dní), příští měsíc (celý kalendářní měsíc), vlastní období (začátek + 1–366 dní). |
| FR7 | Volba lékařů v rozpisu | Po výběru období se zobrazí seznam lékařů; Enter = všichni, jinak čísla / rozsahy (např. `1,3-5`). |
| FR8 | Paralelní generování | `N` pracovních procesů `multiprocessing.Process`; výchozí počet jsou 2 procesy a lze ho změnit v `P → P`. |
| FR9 | Automatické hledání bez volby technologie | Po potvrzení `R → N` aplikace sama hledá první platný rozpis (LIMIT 1); uživatel se neptá na režim ani technologii. Režimy LIMIT N / BEZ OMEZENÍ / TIMEOUT zůstávají jen jako vnitřní možnost enginu a testů. |
| FR10 | Ovládání během generování | Krátké příkazy: `s` stav, `p` pauza, `o` pokračuj, `r` restart, `x` přerušit a vrátit se do menu, `k` ukončit celou aplikaci. |
| FR11 | Diagnostika chybějících směn | Když není nalezen úplný rozpis, `med_diagnose_coverage` vypíše konkrétní den, směnu, počet chybějících lékařů, dostupné lékaře a důvod (nedostupnost, kvalifikace, max. 1 služba/den…). |
| FR12 | Ruční úprava rozpisu | Menu `R → U`: přidat / odebrat / vyměnit lékaře na zvoleném dni a směně; po úpravě se okamžitě zobrazí upozornění a uživatel může změnu potvrdit nebo zrušit. |
| FR13 | Zobrazení výsledku | `R → V`: tabulka po dnech (datum, den v týdnu, denní a noční služba), stav, skóre preferencí, upozornění. Chybějící lékaři jsou označeni `CHYBÍ`. |
| FR14 | Export a PDF | `R → E`: HTML přehled s tlačítkem „Vytisknout / uložit jako PDF“ (tiskový dialog prohlížeče), CSV, kalendáře `.ics` pro každého lékaře. |
| FR15 | Ukládání více projektů | Automatické ukládání do `data/project.json`, menu `S`: přejmenovat, uložit jako, načíst jiný, vytvořit nový prázdný projekt. |
| FR16 | Logování průběhu | Hlavní log + log každého pracovního procesu v `logs/run-…/`; každý zápis se rovnou ukládá metodou `flush()` a při startu se detekují běhy bez řádku `KONEC`. |
| FR17 | Něco navíc | Export `.ics` kalendářů, tlačítko tisk/PDF v HTML a diagnostika konkrétních chybějících směn. |
| FR18 | Ošetření chybových stavů | Kontrola vstupů (telefon, e-mail, čísla z katalogu, dny v týdnu, alespoň jedna směna s nějakou dostupností), srozumitelné české chyby, varování při neúplné úpravě, ošetření chyb souborů, pracovních procesů a časového limitu (kapitola 9). |
| FR19 | Dvě instance | Každý běh má vlastní ID (čas + PID), vlastní logy a exporty; instance si nepřekážejí (kapitola 8.7). |
| FR20 | Testy bez zásahu do dat aplikace | Ukázkové situace ze zadání jsou pouze ve `test/data/`; testy ověřují engine i celou interaktivní aplikaci. |

## 2.3 Nefunkční požadavky

| ID | Požadavek | Poznámka |
|---|---|---|
| NFR1 | Jednoduchost a pochopitelnost | Konzolové menu s krátkými příkazy, žádné frameworky, jednoduché třídy a funkce, české komentáře. |
| NFR2 | Bez knihoven třetích stran | Pouze standardní knihovna Pythonu; žádné `pip install`. |
| NFR3 | Spuštění bez IDE | Python 3.8+; `bin/run.bat` (Windows), `bin/run.sh` (macOS/Linux), `main.py`. |
| NFR4 | Rychlost a efektivita | Předpočítané kandidátské sestavy, ořezávání větví, dávkové odesílání řešení, skutečný paralelní běh. |
| NFR5 | Žádná duplicitní práce | Disjunktní rozdělení hledacího stromu, kombinace místo permutací, každý úkol odebírá právě jeden proces. |
| NFR6 | Bez uváznutí | Hlavní proces průběžně odebírá výsledky z fronty; `join()` až po vybrání fronty a smrti procesů; po timeoutu `terminate()`/`kill()`. |
| NFR7 | Spolehlivost a perzistence | Projekt se ukládá do JSON souboru, logy se průběžně ukládají na disk. |
| NFR8 | Přenositelnost | Windows i macOS/Linux; na Windows je v `main.py` ochrana `if __name__ == "__main__":` kvůli `spawn` (spouští se vždy přes `main.py`). |
| NFR9 | Autorství | Hlavičky zdrojových souborů, README, dokumentace, Git historie. |

## 2.4 Aktéři a případ užití

Aktérem je **uživatel** (plánovač služeb, učitel při testování). Komunikuje s aplikací krátkými příkazy v konzoli.

```mermaid
flowchart LR
    U["Uživatel (plánovač / učitel)"]
    subgraph APP["Interaktivní aplikace Plánování služeb lékařů"]
        UC1(["Spravovat lékaře (jméno, telefon, e-mail, kvalifikace z katalogu)"])
        UC2(["Přepínat dostupnost dnů/směn a volna"])
        UC3(["Nastavit pravidla projektu"])
        UC4(["Vytvořit rozpis (období, lékaři, režim)"])
        UC5(["Ovládat generování (stav, pauza, restart, přerušení)"])
        UC6(["Zobrazit rozpis a diagnostiku chybějících směn"])
        UC7(["Ručně upravit rozpis"])
        UC8(["Exportovat HTML/PDF, CSV, .ics"])
        UC9(["Uložit / načíst projekt"])
        UC10(["Prohlédnout logy"])
    end
    U --> UC1
    U --> UC2
    U --> UC3
    U --> UC4
    U --> UC5
    U --> UC6
    U --> UC7
    U --> UC8
    U --> UC9
    U --> UC10
```

| Případ užití | Hlavní scénář | Chybový / alternativní scénář |
|---|---|---|
| Spravovat lékaře | `L → P` zadá jméno, příjmení, telefon, e-mail, čísla kvalifikací z katalogu; `L → U` úprava včetně dostupnosti; `L → S` smazání. | Duplicitní jméno, neplatný telefon/e-mail, nečíselná kvalifikace → chyba a opakování dotazu; lékař v rozpisu nelze smazat → výzva smazat nejdřív rozpis. |
| Nastavit dostupnost | `D → U` přepíná čísla 1–14 (1–7 denní, 8–14 noční) v mřížce; `D → V` přidá volno od–do. | Všechny dny vypnuté → při uložení chyba „Lékař nemůže pracovat ani na jedné směně…“; konec před začátkem → chyba. |
| Vytvořit rozpis | `R → N` → období → lékaři → potvrzení → režim → paralelní hledání → uložení prvního rozpisu. | Žádní lékaři → výzva k jejich přidání; žádné řešení → diagnostika chybějících směn. |
| Ovládat generování | Během běhu `s`, `p`, `o`, `r`, `x`, `k`. | `x` vrátí do menu bez uložení; `k` ukončí celou aplikaci a procesy. |
| Upravit rozpis | `R → U` → den → směna → přidat / odebrat / vyměnit. | Porušení pravidel / chybějící lékař → varování, uživatel potvrdí nebo zruší. |
| Exportovat | `R → E` → HTML s tiskem/PDF, CSV, `.ics`; volitelně otevřít prohlížeč. | Chyba zápisu → hláška; neúplný rozpis → v exportu červeně vyznačen. |
| Uložit / načíst projekt | Automatické ukládání; `S → U` uložit jako, `S → N` načíst, `S → V` nový. | Poškozený JSON → chyba, aplikace nespadne. |

## 2.5 Vztah k ukázkám ze zadání

Aplikace **neobsahuje** žádná data z ukázek. Ukázky jsou použity jen jako testovací fixtures v `test/data/` (soubory `VO1.txt`, `VT2.txt`, `VU3.txt`, `O4V.txt`, `R5X.txt`, `SAMPLE.txt`, `error_sample.txt`) a ověřují, že pravidlový a paralelní engine zvládne všechny typy situací ze zadání. Stejné situace si uživatel může kdykoli vytvořit v interaktivní aplikaci (lékaři, dostupnost, pravidla).

| Situace ze zadání | Ověření v testech | Výsledek |
|---|---|---|
| VO1 – Jednoduché plánování | `test_solver`, `test_parallel` (fixture `VO1.txt`) | 4 rozpisy |
| VT2 – Individuální dostupnost | `test_parallel` (fixture `VT2.txt`, 4 procesy) | 4 066 278 řešení (ukládá se 100) |
| VU3 – Kvalifikace a vztahy | `test_solver`, `test_parallel` (fixture `VU3.txt`) | LIMIT 10 → 10 platných různých rozpisů |
| O4V – Změny v průběhu období | `test_solver`, `test_parallel` (fixture `O4V.txt`) | LIMIT 1 → 1 platný 28denní rozpis |
| R5X – Nedostatek personálu | `test_solver`, `test_parallel` (fixture `R5X.txt`) | 0 řešení s vysvětlením pro pátek |
| Demonstrace paralelního běhu | `SAMPLE.txt` (fixture pro testy) | TIMEOUT 20 s → miliony nalezených řešení, uloženo 200 |

## 2.6 Přehled pravidel dostupných v menu `P`

| Pravidlo | Menu | Výchozí hodnota | Lze vyjádřit například |
|---|---|---|---|
| Obsazení směn | `P → O` | 1 denní + 1 noční každý den | denní všední 3, denní víkend 2, noční vždy 2 |
| Max. služeb lékaře na den | `P → M` | 1 | žádný lékař nesmí mít více služeb v jeden den |
| Zákaz denní služby po noční | `P → N` | ANO | po noční nesmí následující den denní služba |
| Počty služeb lékaře | `P → C` | žádné | David min. 2 týdně; Eva max. 3 týdně; David max. 8 celkem; Hana min. 1 denní týdně |
| Série dnů / nocí po sobě | `P → S` | žádné | Gabriela max. 1 noc po sobě; max. 3 dny po sobě |
| Dvojice a společníci | `P → D` | žádné | Barbora a Cyril nesmějí spolu; Eva a Filip spolu jen o víkendu; David jen s Adamem nebo Gabrielou |
| Požadavek na kvalifikaci | `P → K` | žádné | na každé denní/noční směně alespoň 1 chirurg |
| Preference lékaře | `P → F` | žádné | Ivan preferuje noční, Jana denní (skóre, neomezuje přípustnost) |
| Počet procesů | `P → P` | 2 | 1–128 pracovních procesů |

---

# 3. Architektura aplikace

## 3.1 Přehled komponent

Aplikace běží jako **jeden hlavní proces** (interaktivní menu, řídicí centrum) s jedním pomocným **vláknem pro čtení vstupu** a s **N pracovními procesy**, které paralelně hledají rozpisy. Komunikace je lokální (fronty, příznaky, sdílená hodnota); nepoužívá se síť, databáze ani externí služby.

```mermaid
flowchart TB
    subgraph MAIN["Hlavní proces"]
        UI["Interaktivní menu<br/>src/app.py (třída Application)"]
        IN["Vstupní vlákno<br/>threading.Thread"]
        PROJ["Project<br/>src/project.py<br/>Doctor, Rule, Schedule"]
        KONT["Kontrola a diagnostika<br/>src/validation.py"]
        CTRL["Řídicí centrum<br/>src/controller.py (Controller, Run)"]
        SPLIT["Dělení hledacího stromu<br/>solver.med_prepare_tasks"]
        EXP["Exporty<br/>src/schedule_export.py"]
        LOGM["Hlavní log<br/>logs/run-…/main.log"]
    end

    subgraph WORKERS["Pracovní procesy (N × multiprocessing.Process)"]
        W1["Pracovník 1<br/>src/worker.py"]
        W2["Pracovník 2"]
        WN["Pracovník N"]
    end

    JSON[("data/project.json<br/>(uživatelská data)")]
    TQ[["Fronta úkolů<br/>multiprocessing.Queue"]]
    RQ[["Fronta výsledků<br/>multiprocessing.Queue"]]
    EV["Event pauza / konec<br/>Value slot"]
    WLOG["Logy pracovníků<br/>worker-N.log"]
    FILES["outputs/schedule-ID/<br/>overview.html, schedule.csv, calendar/*.ics"]

    IN -->|"queue.Queue příkazů"| UI
    UI --> PROJ
    UI --> KONT
    UI --> CTRL
    PROJ -->|"build_configuration()"| CTRL
    JSON <-->|"load_action / save_action"| PROJ
    CTRL --> SPLIT
    SPLIT -->|"úkoly (prefixy)"| TQ
    TQ --> W1
    TQ --> W2
    TQ --> WN
    W1 -->|"dávky, stav"| RQ
    W2 --> RQ
    WN --> RQ
    RQ -->|"průběžné vybírání"| CTRL
    EV <--> CTRL
    EV <--> W1
    EV <--> W2
    EV <--> WN
    CTRL --> LOGM
    W1 --> WLOG
    UI -->|"vysledek -> add_schedule()"| PROJ
    UI --> EXP
    EXP --> FILES
    JSON -->|"projekt pro export"| EXP
```

**Deployment:** vše běží na jednom počítači. Hlavní proces spouští pracovní procesy jako potomky; po skončení nebo ukončení aplikace nezůstávají žádné procesy běžet. Data projektu jsou v `data/*.json`, logy v `logs/`, exporty ve `outputs/`. Žádné síťové porty, server ani databáze.

## 3.2 Moduly

| Soubor | Zodpovědnost | Klíčové třídy / funkce |
|---|---|---|
| `main.py` | Vstupní bod, ochrana `if __name__ == "__main__":`. | – |
| `src/app.py` | Interaktivní menu, krátké příkazy, načítání vstupu, ovládání generování, ukládání/načítání projektů. | `Application`, `ExitApplication`, `med_run_application` |
| `src/project.py` | Uživatelský model: lékaři (telefon, e-mail, kvalifikace z katalogu), dostupnost, volna, pravidla, rozpisy, JSON, převod na `Konfiguraci`. | `Doctor`, `Schedule`, `Project`, `QUALIFICATION_CATALOG`, `med_parse_qualifications`, `med_validate_phone`, `med_validate_email`, `set_availability`, … |
| `src/validation.py` | Detailní kontrola (i neúplného) rozpisu a diagnostika chybějících směn. | `med_validate_teams`, `med_diagnose_coverage` |
| `src/schedule_export.py` | Textová tabulka, HTML s tiskem/PDF, CSV, kalendáře `.ics`. | `med_format_table`, `med_export_schedule` |
| `src/configuration.py` | Datový model `Configuration`, `Rule`; parser textových fixtures pro testy. | `Configuration`, `Rule`, `med_load_configuration`, `med_doctors_text` |
| `src/solver.py` | Kandidáti, přírůstkové přidávání/odebírání, backtracking, úplný validátor, dělení úkolů, skóre. | `SearchState`, `med_prepare_candidates`, `med_add_team`, `med_search_prefix`, `med_prepare_tasks`, `med_validate_schedule` |
| `src/worker.py` | Kód pracovního procesu: odebírá úkoly, hledá, posílá dávky a stav. | `med_worker_main` |
| `src/controller.py` | Řízení běhu: fronty, procesy, časovač, limity, logy, výsledky. | `Controller`, `Run`, `RunSettings` |
| `src/log_manager.py` | Zápis událostí, hledání nedokončených běhů. | `LogManager`, `med_find_incomplete_runs` |
| `src/output.py` | Pomocné výstupy (tabulka, HTML/CSV starší cesty) a generování `.ics`. | `med_save_calendar`, … |
| `test/` | Automatické testy (vestavěný `unittest`), fixtures v `test/data/`. | viz kapitola 10 |
| `data/` | Prázdné – pouze `.gitkeep`; uživatelské `*.json` se ignorují v Gitu. | – |
| `bin/` | Spouštěcí skripty bez IDE. | `run.bat`, `run.sh`, `test.bat`, `test.sh` |

## 3.3 Třídy a datový model

```mermaid
classDiagram
    class Application {
        +project: Project
        +controller: Controller
        +project_path: str
        +start_action()
        +menu_doctors()
        +menu_availability()
        +menu_rules()
        +menu_schedules()
        +menu_project()
        +new_schedule()
        +wait_for_generation()
        +prompt_edit_schedule()
        +prompt_export_schedule()
    }
    class Project {
        +name: str
        +doctors: list
        +max_per_day: int
        +ban_day_after_night: bool
        +staffing: dict
        +shift_counts: list
        +series: list
        +pairs: list
        +companions: list
        +requirements: list
        +preferences: list
        +processes: int
        +schedules: list
        +add_doctor(first_name, last_name, phone, email, qualifications)
        +update_doctor(id, ..., phone, email, qualifications)
        +delete_doctor(id)
        +set_availability(id, day_availability, night_availability)
        +build_configuration(start, number_of_days, ids, processes)
        +add_schedule_from_result(...)
        +med_validate_schedule(schedule)
        +save_action(path)
        +load_action(path)$
    }
    class Doctor {
        +id: int
        +first_name: str
        +last_name: str
        +phone: str
        +email: str
        +qualifications: list
        +availability: list
        +days_off: list
        +name: str
        +phone_text: str
        +email_text: str
        +is_available(date_value, shift)
        +availability_description()
    }
    class Schedule {
        +id: int
        +name: str
        +start: date
        +number_of_days: int
        +selected_ids: list
        +teams: list
        +problems: list
        +score: int
        +is_valid: bool
    }
    class Controller {
        +configuration: Configuration
        +settings: RunSettings
        +state: str
        +run: Run
        +prepare_run(configuration)
        +start_run()
        +check_run()
        +pause()
        +resume()
        +restart()
        +stop_active(...)
        +shutdown()
    }
    class Run {
        +run_id: str
        +log_dir: str
        +processes: list
        +tasks: Queue
        +result_values: Queue
        +pause_event: Event
        +end_event: Event
        +slot: Value
        +stored: list
        +found_total: int
        +worker_states: dict
    }
    class Configuration {
        +start: date
        +number_of_days: int
        +doctor_list: list
        +qualifications: list
        +shift_counts: list
        +rules: list
        +candidates: list
    }
    class Rule {
        +type_value: str
        +data_values: dict
    }
    class SearchState {
        +schedule: list
        +number_of_days_value: list
        +works: list
        +total: list
        +week: list
    }

    Application "1" --> "1" Project : spravuje
    Application "1" --> "1" Controller : ovládá
    Project "1" *-- "0..N" Doctor
    Project "1" *-- "0..N" Schedule
    Project ..> Configuration : build_configuration()
    Configuration "1" *-- "0..N" Rule
    Controller "1" --> "0..1" Run
    Controller ..> SearchState : prostřednictvím solveru
    Schedule ..> Configuration : validace přes validation.med_validate_teams
```

**Vysvětlení modelu:**

- `Project` je kořen uživatelských dat (jedna nemocnice). Obsahuje seznam `doctors`, pravidla projektu a seznam `schedules`. Všechny vazby mezi pravidly a lékaři používají stabilní číselná **ID lékařů** (ne indexy v seznamu), takže přejmenování ani mazání jiného lékaře pravidla nerozbije.
- `Doctor` nese jméno, příjmení, **telefon** a **e-mail** (dva samostatné validované údaje), kvalifikace (jen názvy z `QUALIFICATION_CATALOG`), týdenní dostupnost (`availability[0]` = denní směna, `availability[1]` = noční směna; množiny čísel 0 = pondělí … 6 = neděle) a seznam volna (`days_off`: položky `od`, `do`, `smena` = `None`/0/1). Platí invariant: alespoň jedna z množin `availability[0]`, `availability[1]` je neprázdná – lékař nesmí mít zakázané obě směny úplně.
- `Schedule` je uložený výsledek: období (`start`, `number_of_days`), vybraní lékaři (`selected_ids`), sestavy `teams` (seznam délek 2×D; každá sestava je seznam ID lékařů – po ruční úpravě může být neúplná), `problems` (seznam upozornění), `score`, `source` (`vygenerováno` / `ručně upraveno`).
- `Configuration` je datový model, kterému rozumí hledač. Vzniká z projektu pomocí `Project.build_configuration(start, number_of_days, selected_ids)`:
  - vybere jen zvolené lékaře (v pořadí projektu),
  - z obsazení spočítá `shift_counts[day][shift]` podle toho, zda je den všední nebo víkend,
  - dostupnost lékařů (týdenní dny + volna) převede na pravidla `zakaz_smena`,
  - projektová pravidla převede na pravidla hledače (`max_denne`, `ban_day_after_night`, `pocet`, `serie`, `nesmi_spolu`, `spolu_jen`, `spolecnik`, `preference`) a `requirements` na kvalifikaci,
  - pravidla odkazující na nevybrané lékaře se pro daný výpočet vynechají.
- `SearchState` je pomocná struktura jednoho rekurzivního hledání (rozpracovaný rozpis a průběžné počty), díky které se pravidla kontrolují přírůstkově.
- `Controller` a `Run` obsluhují výpočetní běh (fronty, procesy, časovač, výsledky); nevědí nic o lékařích, telefonech ani e-mailech – dostanou hotovou `Konfiguraci`.
- `validation.med_validate_teams` a `validation.med_diagnose_coverage` jsou oddělené funkce nad `Konfigurací` (validace a diagnostika); `schedule_export` pracuje přímo s `Projektem` a `Rozpisem`.

## 3.4 Návrhové vzory a principy

| Vzor / princip | Kde se projevuje | Proč |
|---|---|---|
| **Model–View–Controller** (oddělení dat, logiky a rozhraní) | `projekt.py` (data), `solver.py` + `controller.py` + `validation.py` (logika), `app.py` + `schedule_export.py` (zobrazení) | Jednotlivé části se dají vysvětlit, testovat a měnit samostatně. |
| **Adaptér / převodník** | `Project.build_configuration()` převádí uživatelský projekt na `Konfiguraci` hledače | Hledač zůstává obecný a nezávislý na uživatelském modelu; lze ho použít i pro textové fixtures. |
| **Master–Worker** | `Controller` spouští N procesů `med_worker_main` | Skutečný paralelní výpočet bez sdílené paměti; hlavní proces zůstává ovladatelný. |
| **Producer–Consumer** | Fronta úkolů `tasks` (ředitel → pracovníci), fronta výsledků `result_values` (pracovníci → ředitel) | Přirozené oddělení rozdělení práce, výpočtu a sběru výsledků. |
| **Snímek nastavení (snapshot)** | `RunSettings.copy_items()` do `Run.settings` | Změna připraveného nastavení neovlivní právě běžící výpočet. |
| **Hodnotové objekty** | hotový rozpis = n-tice sestav; sestava = n-tice indexů lékařů | Bezpečné předávání mezi procesy, snadné porovnání. |
| **Repository / serializace** | `Project.save_action`, `Project.load_action`, `med_list_projects` | Jedno místo pro ukládání a načítání JSON. |
| **Monitor / sdílený stav** | `Run` vlastní jen hlavní proces; pracovníci mají fronty, `Event`, `Value` | Žádné složité zámky nad výsledky. |
| **Rozvětvení podle typu pravidla** | `Rule.type_value` + obsluha v `solver.py` a `validation.py` | Jednoduché rozšíření o nový typ pravidla. |

## 3.5 Paralelní zpracování a synchronizace

### 3.5.1 Procesy a pomocné vlákno

Python používá GIL, takže vlákna jednoho interpretu nevykonávají Python bytecode skutečně současně. Pro výpočetně náročné hledání proto aplikace používá **procesy** (`multiprocessing.Process`) – každý má vlastní paměť a běží skutečně paralelně na jiném jádře. V hlavním procesu je jedno **pomocné vlákno** `VstupniVlakno` (daemon), které pouze blokujícím `input()` čte řádky a vkládá je do `queue.Queue`; hlavní vlákno tak nikdy nečeká na klávesnici a může průběžně volat `Controller.check_run()`, obsluhovat příkazy `s/p/o/r/x/k` a vykreslovat výstup.

### 3.5.2 Rozdělení práce na nezávislé úkoly

Hledání tvoří strom (v každém uzlu se vybere sestava pro další směnu). `solver.med_prepare_tasks(configuration, target_tasks)` ho rozdělí na **disjunktní prefixy**:

1. Začne seznamem `message_queue = [()]` (prázdný prefix).
2. Dokud je fronta menší než `target_tasks` a nepřekročil se počet expanzí `max_expansions`, vezme první prefix, sestaví jeho stav a zkusí všechny kandidátské sestavy další směny.
3. Když rozšíření vytvoří **hotový rozpis** (prefix měl všech 2×D směn), ověří se a uloží do `completed`; do fronty se nevrací.
4. Jinak se nové prefixy přidají do fronty. Původní prefix zmizel a byl nahrazen potomky – množina prefixů je stále **disjunktní pokrytí** neprohledané části stromu.
5. Prefixy ve frontě se vloží do `tasks` jako `(task_id, prefix)`, ředitel přidá `None` sentinely a spustí `min(procesy, len(ukoly))` pracovníků.

V `Controller.start_run` se používá `cil_ukolu = max(8, procesy * 4)` a výchozí `max_expansi = max(2, cil_ukolu // 2)`. Díky tomu vznikne pro větší úlohy více menších úkolů a pracovníci se lépe vytíží; malé části se mohou dokončit už při dělení.

**Proč žádná práce dvakrát:** prefixy jsou disjunktní; hotové rozpisy z dělení se z fronty odstranily; sestava je kombinace vytvořená vlastní funkcí `med_make_combinations` a setříděná podle indexů, takže nevzniká v různém pořadí; každý úkol z `multiprocessing.Queue` dostane právě jeden pracovník.

### 3.5.3 Hledání a průběžná kontrola pravidel

1. **Kandidátské sestavy** (`med_prepare_candidates`): pro každou směnu se předpočítají kombinace lékařů požadovaného počtu splňující statická pravidla: dostupnost (`zakaz`, `zakaz_smena`, `jen_smena`), kvalifikační požadavky, dvojice (`nesmi_spolu`, `spolu_jen`) a společníci (`spolecnik`).
2. **Backtracking** (`med_search_prefix`): rekurzivní `search_action(index)` zkouší kandidáty směny `index`; `med_add_team` přírůstkově zkontroluje `max_denne`, `ban_day_after_night`, `pocet` (max hned, min s výpočtem zbývajících směn v rozsahu – tabulky `remaining_total`/`remaining_week`) a `serie`. Při selhání vrátí `False` a změny vrátí; po rekurzi se sestava odebere (`med_remove_team`).
3. **List stromu:** všechny směny jsou obsazené. Protože kandidáti prošli statickými pravidly a každé přidání dynamickými, je rozpis platný. Volitelný `check_ends=True` navíc pustí nezávislý validátor; produkční hledání ho kvůli rychlosti vynechává.
4. **Úplný validátor** `med_validate_schedule` je nezávislá kontrola celého rozpisu; používají ho testy a `check_ends=True`.
5. **Detailní kontrola pro uživatele** (`validation.med_validate_teams`) pracuje i s neúplnými sestavami po ruční úpravě a vrací konkrétní české zprávy (chybějící lékař, kvalifikace, dvojice, max. služeb, po noční, počty, série…).

### 3.5.4 Komunikace mezi procesy

| Mechanismus | Směr | Význam |
|---|---|---|
| `multiprocessing.Queue` `tasks` | ředitel → pracovníci | `(task_id, prefix)`; `None` = ukončovací značka. Všechny úkoly se vloží před spuštěním procesů. |
| `multiprocessing.Queue` `result_values` | pracovníci → ředitel | Zprávy `batch`, `state`, `uloha_hotova`, `error` (kapitola 5.2). |
| `multiprocessing.Event` `pause_event` | ředitel → pracovníci | Nastaveno = pozastavit. |
| `multiprocessing.Event` `end` | ředitel → pracovníci | Nastaveno = ukončit práci (limit, timeout, chyba, restart, přerušení). |
| `multiprocessing.Value("i", …)` `slot` | ředitel ↔ pracovníci | Počet míst pro ukládání řešení: `-1` = vše, `0` = jen počítat, kladné = zbývající kapacita. Sdílené celé číslo (třída `Value` z učiva 12.12). |
| `Process.join/terminate/kill` | ředitel → pracovníci | Řádné čekání; tvrdé ukončení při timeoutu/chybě. |

**Dávkování řešení:** při velkém počtu řešení by posílání každého zvlášť bylo pomalé. Pracovník řešení shromažďuje do dávky `(schedule, score)` a odešle ji, když má 200 položek nebo uplyne 0,15 s. Ke každé dávce přikládá **kumulativní počet** `total_in_task` řešení v dané úloze; ředitel si pro úlohu pamatuje poslední hodnotu (`Run.number_of_tasks`) a přičte jen rozdíl. Tím se nic nezapočítá dvakrát a započítají se i řešení, která se už neposílají kvůli naplněnému `max_ulozit` (pracovník pak posílá prázdné dávky s novým kumulativním počtem).

**Proč hlavní proces neuvízne na frontě:** `join()` by se mohl zablokovat, pokud by pracovník čekal na místo v rouře a ředitel data neodebíral. Proto `check_run()` při každém průchodu vybírá **všechny** dostupné zprávy (`get_nowait()` v cyklu) a `join()` volá až po smrti všech procesů a vybrání fronty. Při zastavování (`stop_active`) se výsledky průběžně odebírají a zahazují, jen aby se uvolnila roura.

### 3.5.5 Ovládání během výpočtu

- **Pauza:** `pause_event()` nastaví `Event pause_event` a stav `PAUZA`; pracovníci kontrolují příznaky uvnitř hledání. Aby čtení sdíleného `Event` nebylo při každém kroku pomalé, čtou se příznaky jen zhruba po každých **256 krocích** (a hned na začátku) – reakce je do zlomku milisekundy. Při pauze pracovník čeká v cyklu `time.sleep(0.05)`, dokud se pauza nezruší nebo nepřijde `end`.
- **Pokračování:** `resume()` zruší `pause_event`; pracovníci pokračují tam, kde přestali.
- **Limit N:** ředitel přijímá řešení z dávek; po dosažení N nastaví `limit_reached`, `Event end`, zruší `pause_event`, nastaví `slot = 0` a poznamená čas zastavování. Pracovníci se do 256 kroků zastaví; další dávky ředitel ignoruje. Výsledkem je přesně N různých platných řešení.
- **Timeout X:** ředitel si uloží `end_limit = start + X` a v `check_run()` porovnává `time.monotonic()`; po vypršení nastaví `timer_expired`, `Event end`, zruší `pause_event` a čeká na doběhnutí pracovníků. Pauza se do času počítá. Ještě se přijmou dávky odeslané před zastavením.
- **Přerušení / restart / konec v interaktivní aplikaci:** během generování obsluhuje `Application.wait_for_generation` příkazy `s` (stav), `p` (pauza), `o` (pokračuj), `r` (restart), `x` (přerušit výpočet a vrátit se do menu) a `k` (ukončit celou aplikaci). `x` i `k` volají `stop_active`/`shutdown`: nastaví `end`, zruší `pause_event`, průběžně odebírají frontu, čekají až 1,5 s na řádné skončení, pak `terminate()` a případně `kill()`, uzavřou fronty a zapíší `KONEC`.
- **Chyba pracovníka:** pracovník výjimku zachytí, zapíše její text (`str(error)`) do svého logu a pošle zprávu `chyba`. Ředitel nastaví `end` pro ostatní, poznamená chybu a běh uzavře s důvodem `CHYBA`. Pád procesu bez zprávy se pozná podle nenulového `exitcode`.

### 3.5.6 Životní cyklus běhu

```mermaid
stateDiagram-v2
    [*] --> PRIPRAVENO
    PRIPRAVENO --> BEZI : zahaj_beh (zahájení generování)
    BEZI --> PAUZA : pauza
    PAUZA --> BEZI : resume
    BEZI --> HOTOVO : vše prohledáno / LIMIT / TIMEOUT / CHYBA
    PAUZA --> HOTOVO : TIMEOUT / CHYBA
    BEZI --> PRIPRAVENO : x (přerušit) / restart (zastavení starého)
    PAUZA --> PRIPRAVENO : x / restart
    HOTOVO --> BEZI : nové generování
    BEZI --> [*] : k / konec aplikace
    PAUZA --> [*] : k
    PRIPRAVENO --> [*] : k
    HOTOVO --> [*] : k
```

Stav pracovního procesu v tabulce `state`:

| Stav | Význam |
|---|---|
| `startuje` | Proces byl vytvořen, ještě neposlal první zprávu. |
| `čeká` | Nemá rozpracovanou úlohu. |
| `hledá` | Zpracovává úlohu (v tabulce je ID úlohy, počet uzlů, přijatá řešení). |
| `pause_event` | Zobrazeno, když je globální stav `PAUZA` a proces je naživu. |
| `done` | Proces řádně skončil. |
| `error` | Proces ohlásil výjimku nebo skončil s nenulovým kódem. |

### 3.5.7 Diagnostika chybějících směn

`validation.med_diagnose_coverage(configuration)` se volá, když hledání nenajde žádný úplný rozpis (nebo ho už při dělení nejde sestavit). Pro každý den a směnu:

- Pokud neexistuje žádná kandidátská sestava:
  - při nedostatku staticky dostupných lékařů vypíše, kolik lékařů chybí a kdo je k dispozici (např. „Den 5 (09.01.2026, pátek) – denní: chybí 2 lékaři (požadováno 2, dostupných 0: nikdo)“),
  - pokud je dostupných lékařů dost, ale žádná sestava nevyhoví, uvede důvod – chybějící kvalifikaci („chybí kvalifikace 'chirurgie' (min. 1, mezi dostupnými 0)“) nebo pravidla vztahů/společníků.
- Pokud obě směny dne samostatně možné jsou, ale nejdou sladit dohromady (např. max. 1 služba na den), spočítá celkovou potřebu a počet dostupných lékařů a vypíše např. „Den 5 (09.01.2026, pátek): na obě směny chybí 2 lékaři (potřeba 4, k dispozici 2: Eva Test, Filip Test; max. 1 služba na den).“
- Pokud žádný takový problém není (každá směna i den zvlášť vypadají pokrytelně), vrátí obecné vysvětlení, že úplný rozpis nejde sestavit kvůli kombinaci pravidel (počty služeb, návaznosti, kvalifikace…).

## 3.6 Logování a ukládání dat

- **Hlavní log** `logs/run-<ID>/main.log`: `START`, `ROZDELENI`, `SPUSTENI`, `ULOHA_HOTOVA`, `LIMIT_DOSAZEN`, `TIMEOUT`, `PAUZA`, `POKRACUJ`, `CHYBA`, `KONEC`.
- **Log pracovníka** `worker-N.log`: `START`, `ULOHA_START`, vybraná `RESENI` (prvních 50 a pak každé tisící), `ULOZENI_PLNE`, `ULOHA_KONEC`/`ULOHA_PRERUSENA`, `CHYBA`, `KONEC`.
- **Formát řádku:** `RRRR-MM-DD HH:MM:SS.mmm | <proces> | <UDALOST> | <text>`; každý zápis se ihned odesílá na disk metodou `flush()`.
- **Detekce nedokončeného běhu:** `med_find_incomplete_runs("logs")` hledá složky `run-*`, jejichž `main.log` neobsahuje `| KONEC |`; aplikace na ně při startu upozorní.
- **Projekt:** `Project.save_action(path_value)` zapíše JSON přímo do souboru `path_value` pomocí `with open(...)`. Při každé změně v menu aplikace automaticky ukládá do aktuálního souboru (výchozí `data/project.json`). Poškozený JSON se odmítne s chybou a aplikace začne prázdným projektem (původní soubor nepřepíše, dokud uživatel neprovede změnu).

## 3.7 Rozšiřitelnost

- **Nové pravidlo:** přidat položku do `Project` / JSON, převod v `build_configuration`, obsluhu v `solver.py` (statická do `med_team_is_valid`, dynamická do `med_add_team`/`_violates_after_add`) a kontrolu v `med_validate_schedule` i `validation.med_validate_teams`, případně položku v menu `P`.
- **Nový výstup:** přidat funkci do `schedule_export.py` a zavolat z `Application.prompt_export_schedule`.
- **Změna kalendářních časů:** časy jsou na jednom místě v `output._ics_event` (`07:00`, `19:00`).
- **Běžné variace bez zásahu do kódu:** jiní lékaři, telefony/e-maily, výběr kvalifikací z katalogu, dostupnost, volna, počty na směnách, vztahy, preference i období se mění jen v interaktivním menu. Pro přidání nové kvalifikace do nabídky se doplní položka do `QUALIFICATION_CATALOG` v `src/project.py`.

---

# 4. Popis běhu aplikace

## 4.1 Spuštění a načtení projektu

`main.py` zavolá `app.med_run_application()`. Ta zjistí složky (`data`, `logs`, `outputs`; volitelně lze jako tři argumenty příkazové řádky předat jiné cesty – používají to testy), spustí vstupní vlákno a vytvoří `Application`. To se podívá na `data/project.json`: pokud existuje, načte projekt; jinak začne prázdný projekt **bez jakýchkoli dat**. Následuje úvodní obrazovka a hlavní menu. Po startu se nic nepočítá.

## 4.2 Vytvoření rozpisu (hlavní scénář)

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant R as Application (app.py)
    participant P as Project
    participant C as Controller
    participant W as Pracovní procesy
    participant H as Hledač / Kontrola
    U->>R: R → N, období, výběr lékařů, potvrzení, režim
    R->>P: build_configuration(start, pocet_dni, vybrani_ids, procesy)
    P-->>R: Configuration (shift_counts, pravidla, požadavky, dostupnost)
    R->>R: nastaví konfigurace.nastaveni (rezim, procesy, max_ulozit)
    R->>C: prepare_run(konfigurace)
    R->>C: zahaj_beh()
    C->>H: med_prepare_candidates(konfigurace), med_prepare_tasks(konfigurace, cil, max_expansi)
    H-->>C: kandidáti, úkoly (prefixy), hotové rozpisy, případný důvod
    alt nejsou úkoly nebo je hned dosažen limit
        C-->>R: souhrn HOTOVO (BEZ_RESENI / LIMIT / HOTOVO)
    else existují úkoly
        C->>W: Process.start() pro N pracovníků, fronta úkolů + sentinely
        loop dokud běží (wait_for_generation)
            U->>R: s / p / o / r / x / k
            R->>C: state_text_value / pauza / resume / restart / stop_active / shutdown
            C->>W: Event pauza / konec
            W->>C: dávky řešení, stav, uloha_hotova (fronta vysledky)
            C->>C: check_run() – odebírání zpráv, timeout, limit, konec
        end
        C-->>R: souhrn HOTOVO
    end
    alt bylo nalezeno řešení
        R->>P: add_schedule_from_result(start, dni, ids, prvni_tym, skore)
        P->>H: med_validate_schedule (med_validate_teams)
        P-->>R: Schedule (uloženo, zkontrolováno)
        R->>P: uloz() → data/project.json
        R-->>U: tabulka rozpisu + nabídka uložit další řešení
    else žádné řešení
        R->>H: med_diagnose_coverage(konfigurace)
        H-->>R: seznam chybějících směn a důvodů
        R-->>U: výpis „Kde chybí lékaři…“ (rozpis se neukládá)
    end
```

Po dokončení se `Controller.run.stored` projde: první řešení se vždy uloží jako nový `Schedule` (s ID, názvem „Rozpis č. N“, obdobím, vybranými lékaři, sestavami a skóre). Protože aplikace vždy automaticky hledá první platný rozpis (LIMIT 1), ukládá se právě jedno řešení.

## 4.3 Ovládání během generování

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant R as Application.wait_for_generation
    participant C as Controller
    participant W as Pracovní procesy
    U->>R: s
    R->>C: state_text_value()
    C-->>U: Stav: BĚŽÍ + tabulka (PID, stav, úloha, uzly, řešení)
    U->>R: p
    R->>C: pauza() → pauza.set(), stav = PAUZA
    W->>W: při nejbližším kontrolním kroku (do 256 kroků) čekají
    U->>R: s
    C-->>U: Stav: POZASTAVENO + procesy „pauza“
    U->>R: o
    R->>C: resume() → pauza.clear(), stav = BEZI
    W->>W: pokračují od rozpracovaného stavu
    U->>R: r
    R->>C: restart() – zastaví starý běh a spustí nový od začátku
    U->>R: x
    R->>C: stop_active() – konec.set(), pauza.clear(), odebírání fronty, terminate/kill po 1,5 s
    C-->>R: stav PRIPRAVENO, beh = None
    R-->>U: „Generování přerušeno…“ + menu Rozpisy
    U->>R: k
    R->>C: shutdown() → zastaví procesy, zapíše KONEC
    R-->>U: aplikace se ukončí (kód 0)
```

Během generování může uživatel měnit zadání tak, že výpočet přeruší příkazem `x`, upraví lékaře/dostupnost/pravidla v menu a spustí nové generování. Rozpracovaný výpočet se nepřenáší.

## 4.4 Ruční úprava a validace

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant R as Application
    participant P as Project
    participant K as validation.med_validate_teams
    U->>R: R → U → rozpis → P/O/V → den → směna → lékař
    R->>R: upraví kopii sestavy (přidání / odebrání / výměna)
    R->>P: med_validate_schedule(rozpis)
    P->>P: build_configuration(aktualni pravidla)
    P->>K: med_validate_teams(konfigurace, tymy)
    K-->>P: seznam konkrétních chyb a upozornění
    P-->>R: problemy, skore
    alt problemy nejsou
        R->>P: uloz() → data/project.json
        R-->>U: „Přidán / odebrán / vyměněn…“ + nová tabulka
    else problemy jsou
        R-->>U: výpis upozornění + otázka „Ponechat úpravu i s upozorněním? [A/N]“
        alt uživatel potvrdí A
            R->>P: uloz() → data/project.json (zdroj = ručně upraveno)
            R-->>U: tabulka s „CHYBÍ“ / upozorněními
        else uživatel zvolí N
            R->>P: obnoví původní sestavy, znovu zkontroluje
            R-->>U: „Úprava zrušena.“
        end
    end
```

Validátor `validation.med_validate_teams` kontroluje: počet lékařů na směně (chybí / přebytek), duplicity v sestavě, dostupnost a zákazy, kvalifikační požadavky, dvojice `nesmi_spolu` a `spolu_jen`, společníky, `max_denne`, zákaz denní po noční, počty služeb (`celkem`/`tyden`, `vse`/`DENNI`/`NOCNI`) a série (`max_dni`, `max_noci`). Při zobrazení, úpravě a exportu rozpisu se validace spustí znovu podle **aktuálních** pravidel projektu – pokud uživatel pravidla později změnil, upozornění se objeví.

## 4.5 Export a PDF

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant R as Application.prompt_export_schedule
    participant P as Project
    participant E as schedule_export
    participant V as output.med_save_calendar
    U->>R: R → E → rozpis
    R->>P: med_validate_schedule(schedule)
    R->>E: med_export_schedule(project, schedule, outputs_dir)
    E->>E: smaže starou složku outputs/schedule-ID, vytvoří novou
    E->>E: med_write_html (HTML s tlačítkem window.print()), med_write_csv
    E->>V: med_save_calendar pro všechny lékaře projektu
    V-->>E: calendar/Jmeno_Prijmeni.ics
    E-->>R: cesty k souborům
    R-->>U: výpis cest + návod k PDF (HTML si uživatel otevře ručně)
```

HTML obsahuje tlačítko **„Vytisknout / uložit jako PDF“** (`onclick="window.print()"`) a tiskové CSS (`@page`, skrytí tlačítka při tisku). V prohlížeči uživatel zvolí tisk → „Uložit jako PDF“. Tím vznikne PDF se správnou češtinou bez potřeby knihovny třetích stran.

## 4.6 Typické situace

- **První spuštění:** prázdný projekt, hlavní menu, tip „začni volbou L → P“. Žádná data se neukážou, dokud je uživatel sám nevytvoří.
- **Vytvoření lékařů:** `L → P` postupně přidá jméno, příjmení, telefon (validovaný, 6–15 číslic, povolené `+`, mezery, pomlčky, závorky), e-mail (validovaný tvar `jmeno@domena.tld`) a čísla kvalifikací z tištěného katalogu (Enter = žádné). Po přidání se zeptá na okamžité nastavení dostupnosti (`A/n`).
- **Dostupnost:** `D → U` (nebo `L → U`) otevře mřížku: denní 1–7 (pondělí–neděle) a noční 8–14. Zadáním čísel se jednotlivé dny přepínají ANO/NE (např. `3` vypne středu denní, `4` zapne čtvrtek denní), `8-14` vypne celou noční směnu; `V` = vše ano, `Z` = vše ne, `Q` = zrušit, Enter = uložit. Při obou prázdných směnách uložení odmítne. `D → V` přidá volno (např. 6. 1. 2026 pro Barboru); `D → P` zobrazí přehled všech lékařů.
- **Pravidla:** `P → O` nastaví obsazení (např. denní všední 2, víkend 1, noční 2); `P → C` přidá např. David min. 2 týdně, Eva max. 3 týdně; `P → K` přidá požadavek „na denní směně alespoň 1 chirurg“; `P → D` přidá dvojici „Adam a Cyril nesmějí spolu“; `P → F` přidá preferenci; `P → V` vypíše vše.
- **Nový rozpis:** `R → N`, např. `4 → 2026-01-05 → 2 → Enter → Enter → 1` vygeneruje první platný rozpis na 2 dny se všemi lékaři. Po uložení se hned vypíše tabulka.
- **Žádné řešení:** pokud některý den/ směna nemá dostupné lékaře, aplikace vypíše „Žádný úplný rozpis se nepodařilo najít“ a seznam problémů (např. pátek: chybí 2 lékaři, k dispozici Eva a Filip, max. 1 služba na den). Uživatel může upravit dostupnost (`D`), pravidla (`P`) nebo přidat lékaře (`L`).
- **Ruční úprava:** `R → U` → `O` (odebrat) → den → směna → číslo lékaře → varování „chybí 1 lékař“ → `a` ponechat → tabulka ukáže `CHYBÍ (1)`. Později lze `P` (přidat) nebo `V` (vyměnit) doplnit jiného lékaře; pokud je úprava platná, uloží se bez varování.
- **Export a PDF:** `R → E` → číslo rozpisu; vznikne `outputs/schedule-ID/overview.html`, `schedule.csv`, `calendar/*.ics`. HTML se po exportu automaticky otevře v prohlížeči a lze v něm uložit PDF.
- **Více projektů:** `S → U` uloží jako `data/moje_nemocnice.json` a přepne aktuální soubor; `S → N` načte jiný; `S → V` vytvoří nový prázdný.
- **Dvě instance:** druhé spuštění dostane jiné ID (jiný PID), vytvoří vlastní logy a exporty; instance spolu nekomunikují.

---

# 5. Rozhraní, protokoly a závislosti

## 5.1 Jazyk a knihovny

- **Python 3.8+.** Ověřeno na Pythonu 3.13 (macOS) a 3.14.7 (prostředí PyCharm).
- **Knihovny třetích stran: žádné.** Žádný `pip install`, virtuální prostředí není podmínkou (v `.venv` v PyCharmu funguje).
- **Použité moduly standardní knihovny:**

| Modul | Použití |
|---|---|
| `multiprocessing` | `Process`, `Queue`, `Event`, `Value` – pracovní procesy, fronty a synchronizace (téma 12). |
| `queue` | `queue.Queue` pro příkazy vstupního vlákna; `queue.Empty` při čekání s timeoutem. |
| `threading` | Vstupní vlákno `Thread` pro čtení klávesnice během výpočtu (téma 12). |
| `time` | Měření času (`time.time`), timeout, krátké pauzy (`sleep`). |
| `datetime` | Datum, dny v týdnu, kalendářní výpočty, čas logů a `.ics` (ukázka v tématu 13.6). |
| `json` | Ukládání a načítání projektu (`data/*.json`) – téma 13.9. |
| `csv` | Export tabulky rozpisu – téma 13.8. |
| `os`, `sys` | Soubory, složky, cesty (`os.path`, `os.mkdir`, `os.listdir` – téma 13.7); `sys.argv` – téma 7.6. |
| `shutil` | Smazání staré složky exportu (`shutil.rmtree` – téma 13.7). |
| `webbrowser` | Automatické otevření exportovaného `overview.html` v prohlížeči (standardní modul Pythonu). |
| `unittest` | Automatické testy – téma 11. |

**Nepoužívané (odstraněné) moduly:** `re`, `itertools`, `collections`, `unicodedata`, `traceback`, `html`, `pathlib`, `tempfile`, `subprocess`, `contextlib`, `pickle`. Projekt nepoužívá binární soubory ani databázi. Pro otevření HTML v prohlížeči používá standardní modul `webbrowser`.

## 5.2 Interní protokol mezi procesy

### Fronta úkolů `tasks`

| Položka | Význam |
|---|---|
| `(task_id, prefix)` | `task_id` = 1..M; `prefix` = n-tice sestav pro první směny (sestava = n-tice indexů lékařů v `Konfiguraci`). |
| `None` | Ukončovací značka pro jednoho pracovníka (vložena po všech úkolech). |

### Fronta výsledků `result_values`

| Zpráva | Kdo posílá | Význam |
|---|---|---|
| `("davka", id_pracovnika, id_ulohy, davka, celkem_v_ulaze)` | pracovník | `batch` = seznam dvojic `(schedule, score)` (může být prázdný – jen aktualizace počtu); `total_in_task` = kumulativní počet řešení v úloze. |
| `("stav", id_pracovnika, udaje)` | pracovník | `data_values`: `state` (`ceka`/`hleda`/`done`), `task_item`, `nodes`, `found_count`. Ředitel pro tabulku používá vlastní přijaté počty. |
| `("uloha_hotova", id_pracovnika, id_ulohy)` | pracovník | Úloha dokončena normálně (nikoli přerušena); ředitel zvýší `tasks_done`. |
| `("chyba", id_pracovnika, text)` | pracovník | Text výjimky (`str(error)`); ředitel zastaví ostatní a běh ukončí s důvodem `CHYBA`. |

### Sdílené objekty

| Objekt | Typ | Význam |
|---|---|---|
| `pause_event` | `multiprocessing.Event` | Nastaveno = pozastaveno. |
| `end` | `multiprocessing.Event` | Nastaveno = ukončit práci (limit, timeout, chyba, restart, přerušení, konec). |
| `slot` | `multiprocessing.Value("i", …)` | `-1` = ukládat vše; `0` = jen počítat; kladné = zbývající kapacita. |

### Datové formáty souborů

- **Projekt** `data/*.json`: UTF-8 JSON, schéma v kapitole 7.6.
- **Log:** text UTF-8, řádky `čas | PID | process | vlákno | UDÁLOST | text`.
- **HTML:** `overview.html`, UTF-8, inline CSS, tiskové tlačítko, tabulky po dnech a přehled lékařů se **samostatnými sloupci Telefon a E-mail**.
- **CSV:** `schedule.csv`, UTF-8 s BOM (`utf-8-sig`), oddělovač středník, hlavička `cislo_rozpisu;nazev;den;datum;den_v_tydnu;smena;pozadovano;pocet;chybi;lekari;telefony;emaily`; jeden řádek na rozpis–den–směnu; telefony a e-maily jsou oddělené sloupce.
- **ICS:** `calendar/Jmeno_Prijmeni.ics`, UTF-8 s CRLF, `VCALENDAR` pro každého lékaře projektu, události `VEVENT` s `UID`, `DTSTAMP`, `DTSTART`, `DTEND`, `SUMMARY`, `DESCRIPTION`; plovoucí místní čas (bez `Z`/`TZID`), denní 07:00–19:00, noční 19:00–07:00 následujícího dne.
- **Textové fixtures pro testy** `test/data/*.txt`: starší textový formát pro `med_load_configuration` (řádky `obdobi`, `lekar`, `pokryti`, `pravidlo`, …); používají se jen v testech, běžný uživatel se s ním nesetká.

## 5.3 Platforma a spouštění

- **Windows:** `bin\run.bat` přepne kódovou stránku na UTF-8 (`chcp 65001`), nastaví `PYTHONIOENCODING`/`PYTHONUTF8`, zkusí `py -3`, jinak `python`. Procesy se spouštějí metodou `spawn` – proto je v `main.py` blok `if __name__ == "__main__":`; projekt se spouští vždy přes `main.py` (ne přímo `src/app.py`). Předávané objekty jsou jednoduché třídy a datové struktury, které Python umí mezi procesy předat. Žádné pevné cesty k diskům.
- **macOS/Linux:** `bin/run.sh` použije `python3`/`python`; výchozí metoda na macOS je také `spawn`, takže chování je stejné jako na Windows a bylo možné ho testovat.
- **Cesty:** výchozí složky se počítají z umístění zdrojových souborů (`PROJECT_ROOT` v `src/controller.py`), takže aplikace funguje bez ohledu na aktuální pracovní složku. `bin` skripty se navíc samy přesunou do kořene projektu. Projekt se spouští souborem `main.py` (v PyCharmu nebo přes `bin/run.*`), ne přímo `src/app.py`.
- **Kódování:** všechny textové soubory UTF-8; JSON se čte/zapisuje s `encoding="utf-8"`.

## 5.4 Co projekt nepoužívá

- **Databáze:** nepoužívá se. Data jsou v JSON souborech; výsledky v paměti a v exportech. Nemá smysl uvádět E-R model ani DDL.
- **Síťová komunikace:** nepoužívá se. Žádné sokety, porty, adresy, firewall. Komunikace mezi procesy je lokální (fronty, sdílená paměť OS).
- **Externí služby, hardware, webový server:** nepoužívají se. HTML je statický soubor bez serveru; otevírá se v systémovém prohlížeči.
- **Import/export:** vstupem jsou data zadaná v menu (ukládaná do JSON); výstupem HTML, CSV, `.ics` (formáty výše a v kapitole 8.5).

## 5.5 Přehled použitých konstrukcí z výuky

Tato podkapitola shrnuje, které konstrukce jazyka Python projekt používá a odkud jsou z výuky PV (kurz PV C4abc, Moodle). Všechny jsou na úrovni probraných témat; žádný kód nepoužívá knihovny ani konstrukce mimo výuku.

| Téma Moodle | Konkrétní konstrukce v projektu | Kde v kódu |
|---|---|---|
| 1. Basics | proměnné, podmínky `if/elif/else`, cykly `for`/`while`, `range()`, `input()`, `print()`, formátování `%`, funkce | `app.py`, `configuration.py`, `project.py` |
| 2. Errors and Exceptions | `try/except`, `raise ValueError(...)`, vlastní výjimky `ConfigurationError`, `ExitApplication`, validace vstupů | `configuration.py`, `app.py`, `project.py` |
| 3. Collections | `list`, `tuple`, `set`, `dict`, seznamové/slovníkové/množinové komprehenze, `sorted`, `min`, `max`, `sum`, `any` | `project.py`, `solver.py`, `validation.py`, `app.py` |
| 4. String processing | metody řetězců (`strip`, `split`, `join`, `replace`, `lower`, `startswith`, `isdigit`) – regulární výrazy ani SQL se nepoužívají | `project.py`, `configuration.py`, `output.py` |
| 5. Object oriented programming | třídy, `__init__`, atributy, metody, `@property`, `@classmethod`, `isinstance`, přetížené operátory nepoužíváme | `project.py`, `configuration.py`, `controller.py`, `solver.py` |
| 6. Closure | vnořené funkce uvnitř `med_worker_main` a `Controller` (používají proměnné z okolí, např. `send_state`, `send_lines`, `state_callback`) | `worker.py`, `controller.py` |
| 7. Modul, Package | balíček `src/`, importy mezi moduly, `if __name__ == "__main__":` v `main.py`, `sys.argv` pro volitelné cesty v testech | `main.py`, `app.py`, `src/__init__.py` |
| 8. Dědičnost, Interface | dědění vlastních výjimek od `Exception`, volání `super().__init__`; vícenásobnou dědičnost ani interface nepoužíváme | `configuration.py`, `app.py` |
| 9. Coroutine, Generator | generátory `yield` při hledání a vlastní generátor kombinací `med_make_combinations`; coroutiny nepoužíváme | `solver.py` |
| 10. Lambda | `map(str, ...)` na jednom místě; `lambda` se v kódu nepoužívá | `project.py` |
| 11. Unit testing | `unittest.TestCase`, `setUp/tearDown`, `assertEqual`, `assertRaises`, 110 testů | `test/` |
| 12. Parallel programming | `multiprocessing.Process`, `Queue`, `Event`, `Value` (téma 12.12), `threading.Thread`, `queue.Queue`, pauza/restart/ukončení, sdílený `Value` pro počet volných míst | `controller.py`, `worker.py`, `app.py`, `log_manager.py` |
| 13. Práce se souborovým systémem | textové soubory `with open(...)`, `json`, `csv`, `os.path`, `os.mkdir`, `os.listdir`, `shutil.rmtree`; binární soubory, `pickle`, XML ani databáze nepoužíváme | `project.py`, `output.py`, `schedule_export.py`, `log_manager.py` |

**Vysvětlení několika drobných detailů (pro obhajobu):**

- **`queue.get(timeout=0.2)` a `queue.Empty`:** fronta se ptá na další řádek nebo zprávu nejvýše 0,2 s. Když nic nepřijde, Python vyhodí výjimku `queue.Empty`; aplikace ji zachytí a mezitím zkontroluje, jestli výpočet ještě běží. Nečeká tedy napevno a program nezamrzne.
- **`thread.daemon = True`:** vstupní vlákno čte klávesnici po celou dobu běhu programu. Označení `daemon` znamená, že když skončí hlavní program, nesmí toto pomocné vlákno blokovat ukončení aplikace. Je to obyčejná vlastnost objektu `threading.Thread`.
- **`timedelta`:** slouží k přičítání dnů k datu (např. `start + timedelta(days=7)` = za týden). Datum se ukládá jako objekt `date`, textově se vypisuje přes `strftime` a načítá přes `strptime` (ukázka `datetime` je v Moodle v tématu 13.6).
- **`multiprocessing.Value("i", hodnota)`:** sdílené celé číslo mezi procesy (téma 12.12). Používá se pouze pro počítadlo volných míst `slot`; hodnota se čte a zapisuje vlastností `.value`.
- **`multiprocessing.Event`:** synchronizační příznak (téma 12.13). `pause_event.is_set()` znamená pauzu, `end.is_set()` znamená konec; pracovníci se podle toho zastaví.
- **`multiprocessing.Queue` a `queue.Queue`:** fronta zpráv. `multiprocessing.Queue` spojuje hlavní proces s pracovními procesy (téma 12.12/12.13), `queue.Queue` spojuje vstupní vlákno s hlavním vláknem (téma 12.14 – producent a konzument).
- **`@property` a `@classmethod`:** `@property` umožňuje číst hodnotu jako atribut (např. `doctor.name`), i když se počítá metodou; `@classmethod` je metoda třídy (`Project.load_action(...)`). Obě anotace jsou z Moodle 5.19–5.22.
- **`with open(...) as file_name:`:** bezpečné otevření souboru, které ho po skončení bloku samo zavře (téma 13.1–13.2).

**Pracovní názvy podle zadání:** veřejné funkce v modulech mají jednotný prefix `med_` (např. `med_validate_schedule`, `med_export_schedule`), v kódu jsou dále `hospitalOctopus` (alias třídy `Controller` a atribut v `Application`), `PEN_GUINE_MODE` (výchozí `"LIMIT 1"`), `nocturnalCounter` (vlastnost běhu vracející `found_total`), metody stavu s prefixem `dem_` (`dem_status`, `dem_workers`), jméno pracovního procesu `_stethoscope_worker_N` a komentář `Parallel Hippocrates Protocol` v místě spouštění a synchronizace procesů.

- **Automatické otevření HTML (`webbrowser`):** po exportu se `overview.html` sám otevře v systémovém prohlížeči pomocí standardního modulu `webbrowser` (řádky `med_open_in_browser` v `schedule_export.py`). Je to jediná funkce nad rámec výukových témat, kterou uživatel výslovně vyžaduje; modul je součástí standardní knihovny Pythonu.

**Co projekt záměrně nepoužívá:** regulární výrazy, `itertools`, `collections.deque`, `unicodedata`, `traceback`, `html`, `pathlib`, `tempfile`, `subprocess`, `contextlib`, `pickle`, binární soubory, XML, databázi, síť ani asyncio. Všechny tyto části byly při zjednodušení odstraněny nebo nahrazeny jednoduchými prostředky z výuky (např. vlastní převod diakritiky slovníkem, vlastní generátor kombinací, vlastní `med_escape_html` pomocí `replace`).

---

# 6. Právní a licenční aspekty

- **Autorství a AI:** Projekt zpracovala Anastasiia Liashenko jako školní práci s využitím AI. Při návrhu, refaktoringu a vysvětlování kódu byla použita AI (umělá inteligence) jako nástroj; nejde o převzatý kód třetí strany. Autorka projektu nese za kód odpovědnost podle pravidel kurzu (Moodle: „Používání AI“) a před odevzdáním si musí být schopna každou část kódu vysvětlit.
- **Převzatý kód:** projekt neobsahuje žádný převzatý kód třetích stran ani knihovny třetích stran, proto není potřeba složka `/lib` ani `/vendor`. Myšlenka použití `multiprocessing` a synchronizačních primitiv vychází ze školního tématu 12 (Paralelní programování); všechny řádky kódu byly napsány a upraveny přímo pro tento projekt.
- **Licence standardní knihovny:** standardní knihovna Pythonu je distribuována pod licencí PSF (Python Software Foundation License); Python samotný není součástí odevzdávaného projektu.
- **Účel použití:** projekt vznikl jako školní práce; kód lze použít pro studijní a výukové účely, další použití je možné pouze se souhlasem autorky.
- **Osobní údaje:** aplikace ukládá jen to, co do ní uživatel sám zadá (jméno, příjmení, telefon, e-mail, kvalifikace, dostupnost). Telefon a e-mail jsou osobní údaje – ukládají se pouze lokálně do `data/*.json` a do exportovaného HTML/CSV (kde jsou v samostatných sloupcích); nikam se neodesílají. Jména a kontakty v testech jsou smyšlené/ilustrativní.
- **Ochrana souborů:** aplikace zapisuje jen do složek `data/`, `logs/`, `outputs/` (a do uživatelem zadané složky pro export) v rámci projektu; nesahá na systémové soubory. Cesta k souboru projektu se sanitizuje (`med_safe_filename`).
- **Odpovědnost:** program je školní ukázka plánování; pravidla jsou modelová a nemusejí odpovídat skutečným zdravotnickým ani pracovněprávním předpisům. Autorka neodpovídá za použití výstupů v reálném provozu.
- **Ochranné známky:** Windows, Google, Outlook, Apple Kalendář apod. jsou ochrannými známkami svých vlastníků; jsou zmíněny jen pro vysvětlení, kam lze `.ics` importovat.
- **Známé chyby a omezení:** viz kapitola 11.

---

# 7. Konfigurace

## 7.1 Obecně

Hlavní způsob konfigurace je **interaktivní menu** (kapitola 8.4). Vše, co uživatel zadá, se ukládá do projektu `data/project.json`; při dalším spuštění se projekt automaticky načte. Před spuštěním aplikace nejsou v `data/` žádná data – vytvářejí se až prací uživatele.

Obecná pravidla zadávání:

- Klávesy menu a krátké příkazy se porovnávají **bez ohledu na velikost písmen a diakritiku** (`_normalize_key`).
- Jména a příjmení lékařů se ukládají tak, jak je uživatel zadá (trimované); dvojice jméno+příjmení musí být v projektu **unikátní** (porovnává se bez diakritiky a velikosti písmen). Prázdné jméno/příjmení není povoleno.
- **Telefon a e-mail jsou dva samostatné povinné údaje** (žádný Instagram). Telefon se validuje (`med_validate_phone`: jen číslice, `+`, mezery, pomlčky, závorky; 6–15 číslic), e-mail se validuje (`med_validate_email`: tvar `jmeno@domena.tld`). Při úpravě lékaře prázdný vstup znamená **ponechat** současnou hodnotu; neplatný vstup se odmítne a dotaz se opakuje.
- **Kvalifikace se nikdy nepíší ručně** – vybírají se jen čísly z pevného katalogu `QUALIFICATION_CATALOG` v `src/project.py`:

  | Číslo | Kvalifikace |
  |---|---|
  | 1 | chirurgie |
  | 2 | intenzivní medicína |
  | 3 | anesteziologie |
  | 4 | vnitřní lékařství |
  | 5 | všeobecné lékařství |
  | 6 | pediatrie |
  | 7 | gynekologie a porodnictví |
  | 8 | ortopedie a traumatologie |
  | 9 | kardiologie |
  | 10 | neurologie |

  Při přidání lékaře: čísla oddělená čárkou/mezerou nebo rozsah (např. `1,3`, `1-2`), Enter = žádné kvalifikace. Při úpravě: Enter = ponechat, `-` = smazat vše. Libovolný nečíselný text (např. `chirurgie`) nebo číslo mimo katalog se odmítne. Stejný číselný výběr se používá i u požadavku na kvalifikaci v `P → K`.
- Data se ukládají automaticky po každé změně; hláška `POZOR: projekt se nepodařilo uložit` znamená problém se zápisem (práva/disk).

## 7.2 Formáty vstupů v menu

| Vstup | Přijímané hodnoty | Příklady |
|---|---|---|
| Datum | `RRRR-MM-DD`, `D.M.RRRR`, `DD.MM.RRRR`, `D/M/RRRR` | `2026-01-05`, `5.1.2026`, `05.01.2026` |
| Telefon | neprázdný; číslice, `+`, mezery, pomlčky, závorky; 6–15 číslic | `+420 777 123 456`, `777-123-456` |
| E-mail | neprázdný; tvar `něco@něco.tečka` | `adam@email.cz` |
| Kvalifikace | čísla z katalogu 1–10, čárky/mezery, rozsahy; Enter = žádné (při přidání) / ponechat (při úpravě); `-` = smazat | `1`, `1,3`, `2-4` |
| Přepínání dostupnosti | čísla 1–14 (1–7 denní po–ne, 8–14 noční po–ne), rozsahy; `v` = vše ano, `z` = vše ne, `q` = zrušit, Enter = uložit | `3` (středa denní), `4` (čtvrtek denní), `8-14` (celá noční), `1 8` |
| Rozsah dnů pro pravidla | `v`/`vse` = všechny dny, `vs`/`vsedni` = všední dny, `vi`/`vikend` = víkend | `vse`, `vsedni`, `vikend` |
| Směna | `d`/`day_shift` = denní (index 0), `n`/`night_shift` = noční (index 1) | `d`, `n` |
| Volba lékařů | čísla ze zobrazeného seznamu, rozsahy, čárky; Enter = všichni (kde je to výchozí) | `1`, `1,3`, `1-3`, `2,4-5` |
| Volba v menu | jedno písmeno/číslo podle nabídky; `z` = zpět; Enter = výchozí hodnota (kde je uvedena) | `l`, `r`, `n`, `z` |

## 7.3 Lékaři a dostupnost

- `Doctor.availability[0]` = množina dnů v týdnu (0 = pondělí … 6 = neděle) pro **denní** směnu; `Doctor.availability[1]` pro **noční** směnu. Výchozí hodnota po přidání lékaře je `{0..6}` pro obě směny (může pracovat kdykoli).
- **Invariant:** alespoň jedna z množin `availability[0]`, `availability[1]` musí být neprázdná. Jinak by lékař nemohl pracovat nikdy; `Project.set_availability` (i `set_doctor_availability`) takovou změnu odmítne výjimkou `ValueError` a editor dostupnosti ji nedovolí uložit. Naopak jedna směna může být prázdná úplně (např. lékař nemůže nikdy na noční – `8-14` vypnuto, denní dny zůstanou).
- Editor dostupnosti (`D → U` nebo `L → U`) zobrazí mřížku: `Denní: 1 po=ANO, 2 út=ANO, … 7 ne=NE` a `Noční: 8 po=ANO, … 14 ne=ANO`. Zadaná čísla (1–7 denní, 8–14 noční) se v množině přepnou (bylo-li číslo v množině, odebere se, jinak se přidá). `V` nastaví obě množiny na `{0..6}`, `Z` na prázdné (následně nelze uložit, dokud uživatel nějaký den nezapne), `Q` zruší editaci bez uložení, Enter ověří invariant a uloží.
- `Doctor.days_off` = seznam položek `{od: date, do: date, smena: None | 0 | 1}`; `smena = None` znamená volno na všechny směny, 0 jen denní, 1 jen noční. Volno se aplikuje na všechny dny v rozsahu `od`–`do` včetně.
- `Doctor.is_available(date_value, shift)` = den v týdnu je v `availability[shift]` **a** datum neleží v žádném volnu odpovídající směny.
- Při převodu na `Konfiguraci` se každý zakázaný den (ať už kvůli týdenní dostupnosti, nebo volnu) převede na pravidlo `zakaz_smena` pro daného lékaře a typ směny. Pravidlo `jen_smena` v interaktivním projektu není potřeba – stačí v editoru vypnout všechny dny dané směny (např. `8-14` pro noční).

## 7.4 Pravidla projektu – přesný význam

| Pravidlo v projektu | Odpovídající pravidlo hledače | Význam a okrajové případy |
|---|---|---|
| `obsazeni["DENNI"]["vsedni"/"vikend"]`, `obsazeni["NOCNI"][...]` | `shift_counts[day][shift]` | Počet lékařů na směně. Všední den = pondělí–pátek, víkend = sobota–neděle (podle skutečného data dne). `0` = směna se neobsazuje. |
| `max_denne` | `max_denne` (maximum = hodnota) | Max. počet služeb jednoho lékaře v jeden den. V menu `P → M` povoleno 1–10. |
| `ban_day_after_night` | `ban_day_after_night` | Pokud `True`: kdo má noční službu v den D, nesmí mít denní službu v den D+1. Další noční služba následující den zakázaná není (lze omezit sérií). |
| `shift_counts` | `pocet` | `{"doktor": id, "druh": "min"/"max", "cislo": N, "oblast": "tyden"/"celkem", "typ": "vse"/"DENNI"/"NOCNI"}`. `tyden` = každý sedmidenní blok od začátku období (včetně posledního neúplného); `celkem` = celé období; `type_value` omezuje na denní/noční služby. `min` i `max` mohou být 0. |
| `serie` | `serie` | `{"doktor": id, "druh": "max_dni"/"max_noci", "cislo": N}`: nejvýše N po sobě jdoucích kalendářních dnů se službou (`max_dni`, jakýkoli typ) nebo N po sobě jdoucích nocí (`max_noci`). 0 = nesmí mít takovou službu vůbec. |
| `dvojice` | `nesmi_spolu` / `spolu_jen` | `{"doktor1": id, "doktor2": id, "druh": "nesmi_spolu"}` – nesmějí být ve stejné sestavě (stejná směna). `{"dvojice", "druh": "spolu_jen", "dny": "vikend"/"vsedni"/"vse"}` – mohou být spolu jen ve zvolené dny. Na různých směnách stejného dne se `nesmi_spolu` neuplatní (to řeší `max_denne`). |
| `companions` | `spolecnik` | `{"doktor": id, "spolecnici": [id, …]}`: pokud je lékař v sestavě, musí tam být alespoň jeden z uvedených společníků. Prázdný seznam společníků není v UI povolen. |
| `requirements` | `requirements` | `{"smena": "DENNI"/"NOCNI", "dny": "vse"/"vsedni"/"vikend", "kvalifikace": "<název z katalogu>", "minimum": N}`: v každé sestavě dané směny a dnů musí být alespoň N lékařů s danou kvalifikací. Kvalifikace se v menu `P → K` vybírá jen číslem z katalogu (1–10); pokud ji nemá žádný lékař, aplikace na to upozorní. |
| `preference` | `preference` | `{"doktor": id, "smena": "DENNI"/"NOCNI", "dny": "vse"/"vsedni"/"vikend"}`: měkké pravidlo; za každou takovou službu se přičte 1 bod skóre. Neovlivňuje přípustnost. |

Pravidla odkazující na lékaře, kteří nejsou vybráni pro daný rozpis, se při sestavení `Configuration` vynechají (např. počet služeb nevybraného lékaře se neřeší).

## 7.5 Nastavení generování

| Nastavení | Kde se zadává | Hodnoty / výchozí |
|---|---|---|
| Počet procesů | `P → P` (nebo v `project.json` `procesy`) | 1–128; výchozí 2 |
| Počet dní | Při `R → N → 4` | 1–366 (výchozí 7) |
| Volba lékařů | Při `R → N` | všichni (Enter) nebo čísla/rozsahy; alespoň jeden |

Interaktivní aplikace vždy automaticky hledá první platný rozpis (`LIMIT 1`) a nic dalšího se neptá. Režimy `LIMIT N`, `BEZ` a `TIMEOUT` s `max_ulozit` umí engine a používají je jen testy; v menu se nevolí. Při režimu TIMEOUT se do času počítá i pauza.

## 7.6 Ukázka projektu v JSON

```json
{
  "verze": 1,
  "nazev": "Moje nemocnice",
  "dalsi_id_doktora": 3,
  "dalsi_id_rozpisu": 2,
  "doktori": [
    {
      "id": 1, "jmeno": "Adam", "prijmeni": "Novák",
      "telefon": "+420 777 123 456", "email": "adam@email.cz",
      "kvalifikace": ["chirurgie", "intenzivní medicína"],
      "dostupnost": [[0, 1, 2, 3, 4], []],
      "volna": [{"od": "2026-01-06", "do": "2026-01-06", "smena": null}]
    },
    {
      "id": 2, "jmeno": "Barbora", "prijmeni": "Svobodová",
      "telefon": "777 123 456", "email": "barbora@email.cz",
      "kvalifikace": [], "dostupnost": [[0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 4, 5, 6]], "volna": []
    }
  ],
  "max_denne": 1,
  "po_noci": true,
  "obsazeni": {
    "DENNI": {"vsedni": 1, "vikend": 1},
    "NOCNI": {"vsedni": 1, "vikend": 1}
  },
  "pocty": [],
  "serie": [],
  "dvojice": [],
  "spolecnici": [],
  "pozadavky": [],
  "preference": [],
  "procesy": 4,
  "rozpisy": [
    {
      "id": 1, "nazev": "Rozpis č. 1", "vytvoreno": "2027-01-01T12:00:00",
      "start": "2026-01-05", "pocet_dni": 2, "vybrani_ids": [1, 2],
      "tymy": [[1], [2], [2], [1]], "problemy": [], "skore": 0, "zdroj": "vygenerováno"
    }
  ]
}
```

Význam polí: `phone` a `email` jsou samostatné řetězce; `kvalifikace` obsahuje jen názvy z `QUALIFICATION_CATALOG`; `availability[0]`/`[1]` = dny v týdnu pro denní/noční směnu (0 = pondělí … 6 = neděle), alespoň jedna z množin musí být neprázdná; `days_off[].shift` = `null` (vše), `0` (denní), `1` (noční); `teams` = seznam 2×`number_of_days` sestav, každá sestava je seznam ID lékařů; `problems` = upozornění po ruční úpravě (prázdné = platný rozpis). Soubor se dá upravit i ručně v textovém editoru, ale běžně ho spravuje aplikace. Při načítání staršího JSON s jediným polem `contact` se hodnota migruje (e-mail podle `@`, jinak telefon) a staré zápisy kvalifikací se normalizují na katalog.

## 7.7 Textový formát fixtures (jen pro testy)

Modul `src/configuration.py` obsahuje také parser jednoduchého textového formátu (řádky `obdobi`, `lekar`, `kvalifikace`, `pokryti`, `pozadavek`, `pravidlo`, `dvojice`, `spolecnik`, `preference`, `rezim`, `procesy`, `max_ulozit`, komentáře `#`). Tento formát používají **pouze testovací fixtures** v `test/data/*.txt` a starší testy enginu; interaktivní aplikace ho nepoužívá a v `data/` žádné takové soubory nejsou. Dokumentace tohoto formátu není pro uživatele aplikace potřebná; ukázky jsou přímo v souborech `test/data/`.

---

# 8. Instalace, spuštění a návod k použití

## 8.1 Požadavky a instalace

- **Python 3.8+** (na školním PC stačí nainstalovaný Python 3; aplikace nepoužívá externí balíčky).
- **Žádné `pip install`**, žádné virtuální prostředí, databáze ani server.
- Projekt se získá stažením ZIPu z GitHubu nebo `git clone https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici.git`.
- Ověření verze: `py -3 --version` (Windows) nebo `python3 --version` (macOS/Linux).

## 8.2 Spuštění bez vývojového prostředí

**Windows:** otevři složku projektu a spusť `bin\run.bat` (dvojklikem nebo v příkazové řádce). Skript přepne konzoli do UTF-8, najde `py -3` nebo `python` a spustí `main.py`. Ručně: `py -3 main.py` (případně `python main.py`).

**macOS/Linux:** `bin/run.sh` nebo `python3 main.py`.

**PyCharm (jen vývoj/ladění):** otevři celou složku projektu, spusť `main.py` (pravé tlačítko → Run 'main') nebo připravenou konfiguraci **Spustit aplikaci** (`.run/Run app.run.xml`). `src/__init__.py` je jen pomocný soubor balíčku; `src/app.py` se přímo nespouští. Procesy potřebují spuštění celého souboru, ne řádky v Python Console.

## 8.3 První kroky

Po spuštění se objeví hlavní menu a prázdný projekt. Doporučený postup:

1. `L → P` přidat lékaře (jméno, příjmení, telefon, e-mail, čísla kvalifikací z katalogu) – u každého se aplikace zeptá, zda hned nastavit dostupnost. Při úpravě (`L → U`) lze změnit i telefon, e-mail, kvalifikace a dostupnost.
2. `D → U` přepínat jednotlivé dny a směny v mřížce (čísla 1–7 denní, 8–14 noční) a případně `D → V` (volno/dovolená).
3. `P → O` zkontrolovat/nastavit obsazení směn; ostatní pravidla jsou nepovinná.
4. `R → N` vytvořit rozpis: období → lékaři → potvrzení (aplikace sama najde první platný rozpis).
5. `R → V` zobrazit, `R → U` ručně upravit, `R → E` exportovat (HTML/PDF, CSV, `.ics`).

## 8.4 Přehled příkazů

Hlavní menu: `L` Lékaři, `D` Dostupnost, `P` Pravidla, `R` Rozpisy, `S` Projekt, `N` Nápověda, `K` Konec (fungují i delší slova jako `lekari`, `dostupnost`, `pravidla`, `rozpisy`, `projekt`, `napoveda`, `konec`, `exit`, `quit`).

| Menu | Příkazy |
|---|---|
| `L` Lékaři | `P` přidat (jméno, příjmení, telefon, e-mail, čísla kvalifikací z katalogu), `V` vypsat, `U` upravit (včetně dostupnosti), `S` smazat, `Z` zpět |
| `D` Dostupnost | `U` upravit dostupnost v mřížce (čísla 1–14 přepínají dny/směny, `V` vše ano, `Z` vše ne, `Q` zrušit, Enter uložit), `V` přidat volno, `S` smazat volno, `P` přehled, `Z` zpět |
| `P` Pravidla | `O` obsazení, `M` max. na den, `N` zákaz denní po noční, `C` počty služeb (podmenu `P`/`V`/`S`/`Z`), `S` série (podmenu), `D` dvojice a společníci (podmenu `D`/`V`/`S`/`P`/`X`/`Z`), `K` kvalifikace (podmenu), `F` preference (podmenu), `P` počet procesů, `V` výpis pravidel, `Z` zpět |
| `R` Rozpisy | `N` nový rozpis, `V` zobrazit, `U` upravit ručně (podmenu `P`/`O`/`V`/`Z`), `E` exportovat, `S` smazat, `Z` zpět |
| `S` Projekt | `P` přejmenovat, `U` uložit jako, `N` načíst jiný, `V` nový prázdný, `Z` zpět |
| Během generování | `s` stav, `p` pauza, `o` pokračuj, `r` restart, `x` přerušit a vrátit se do menu, `k` ukončit celou aplikaci |

## 8.5 Výstupy a PDF

Adresář `outputs/schedule-<ID>/` obsahuje:

- `overview.html` – hlavička (projekt, období, rozpis, čas, skóre, stav), tabulka po dnech (u jmen lékařů malým písmem telefon a e-mail), přehled lékařů se **samostatnými sloupci Telefon a E-mail**, tlačítko **„Vytisknout / uložit jako PDF“** (skryté při tisku), upozornění a červené zvýraznění chybějících směn (`CHYBÍ – chybí N`). Tiskový styl je připraven na A4.
- `schedule.csv` – dlouhý formát pro Excel (UTF-8 s BOM, středník, hlavička a řádky viz kapitola 5.2), včetně sloupců `pozadovano`, `pocet`, `chybi`, `lekari`, `telefony`, `emaily` (telefon a e-mail zvlášť).
- `calendar/<Jmeno>_<Prijmeni>.ics` – pro každého lékaře projektu; denní služba 07:00–19:00, noční 19:00–07:00 následujícího dne, `UID` obsahuje ID rozpisu, lékaře, den a směnu. Import: Google Kalendář „Nastavení → Importovat a exportovat → Importovat“, Outlook „Přidat kalendář → Ze souboru“, Apple Kalendář „Soubor → Importovat“.

**PDF:** HTML se po exportu automaticky otevře v prohlížeči; klikni na tlačítko „Vytisknout / uložit jako PDF“ a v tiskovém dialogu zvol „Uložit jako PDF“ (Save as PDF). Vznikne PDF se správnou češtinou a tabulkou rozpisu.

## 8.6 Logy

- `logs/run-<RRRRMMDD>-<HHMMSS>-<PID>[-<pořadí>]/main.log` a `worker-N.log`.
- Každý řádek se ihned ukládá na disk metodou `flush()`.
- Při startu aplikace se vypíše upozornění na běhy bez `KONEC` (pád, restart PC nebo jiná běžící instance).
- Běh po `x` (přerušení) nebo `k` během generování zapíše `KONEC PRERUSENO`.

## 8.7 Dvě instance

Lze spustit dvě instance programu najednou (dvě okna konzole). Každá má vlastní hlavní proces, pracovní procesy, složku logů (ID obsahuje čas a případně pořadové číslo) a exporty; instance spolu nekomunikují a nepřepisují si soubory. Výchozí počet procesů jsou 2, takže není potřeba nic snižovat. Pokud druhá instance právě běží, může ji první při startu uvést mezi „nedokončenými běhy“ (její log ještě nemá `KONEC`); po skončení se to srovná.

---

# 9. Chybové stavy a jejich řešení

Aplikace používá české texty; hlavní kategorie: `CHYBA: …` (zachycená chyba v menu), `CHYBA v konfiguraci: …` (u starších textových fixtures), `POZOR: …` (varování). Uživatelské chyby v menu se vypisují a aplikace běží dál.

| Situace | Chování aplikace | Řešení |
|---|---|---|
| Start bez lékařů, volba `R → N` | „Nejdřív přidej lékaře (L → P)…“ | Přidat lékaře. |
| Duplicitní jméno a příjmení lékaře | `CHYBA: Lékař '…' už v projektu je…` | Zadat jiné jméno (např. střední). |
| Prázdné jméno / příjmení | `CHYBA: Jméno / Příjmení nesmí být prázdné.` | Zadat neprázdnou hodnotu. |
| Chybějící / neplatný telefon | `CHYBA: Telefon nesmí být prázdný.` / `Neplatný phone…` (jen číslice, `+`, mezery, pomlčky, závorky; 6–15 číslic); dotaz se opakuje | Zadat platný telefon, např. `+420 777 123 456`. |
| Chybějící / neplatný e-mail | `CHYBA: E-mail nesmí být prázdný.` / `Neplatný e-mail…`; dotaz se opakuje | Zadat tvar `jmeno@domena.cz`. |
| Kvalifikace zadaná textem / mimo katalog | `CHYBA: Neplatné číslo 'chirurgie'.` / `Číslo 11 není v nabídce (1 až 10).`; katalog se vypíše znovu | Zadávat jen čísla z katalogu (1–10). |
| Všechny dny dostupnosti vypnuté (obě směny) | V editoru se zobrazí `CHYBA: Lékař nemůže pracovat ani na jedné směně…` a editor pokračuje; model (`set_availability`) změnu odmítne výjimkou | Zapnout alespoň jeden den alespoň pro jednu směnu (např. `1` = pondělí denní). |
| Neplatné datum / číslo | `CHYBA: Neplatné datum…` / `Zadej celé číslo…`, prompt se opakuje | Zadat platnou hodnotu. |
| Konec volna před začátkem | `CHYBA: Konec volna … je před začátkem …` | Opravit rozsah. |
| Smazání lékaře použitého v rozpisu | `CHYBA: Lékař je použit v rozpisu č. … Nejdřív tyto rozpisy smaž (R → S).` | Smazat rozpisy nebo lékaře nechat. |
| Smazání lékaře – pravidla | Pravidla odkazující na lékaře se odstraní, aplikace vypíše jejich počet. | – |
| Žádný úplný rozpis | „Žádný úplný rozpis se nepodařilo najít…“ + diagnostika konkrétních dnů/směn (chybí lékaři, kvalifikace, max. 1 služba/den…) | Upravit dostupnost (`D`), pravidla (`P`) nebo přidat lékaře (`L`). |
| Limit N, ale existuje méně řešení | Uloží se všechna nalezená řešení, žádná chyba; režim skončí po prohledání všech větví. | Není chyba. |
| TIMEOUT vyprší během pauzy | Pracovníci se probudí a skončí; důvod TIMEOUT. | Pauza se počítá do limitu; prodloužit limit. |
| `max_ulozit` naplněn | Řešení se dál počítají, ukládání se zastaví; aplikace upozorní. | Zvýšit limit / `vsechny` (pozor na paměť). |
| Ruční úprava poruší pravidla / chybí lékař | Výpis upozornění + otázka „Ponechat úpravu i s upozorněním? [A/N]“; `A` uloží (stav „s upozorněními“), `N` vrátí původní sestavy. | Potvrdit (chci díru) nebo zrušit a upravit jinak. |
| Zobrazení/úprava/export rozpisu po změně pravidel | Validace podle aktuálních pravidel může ukázat nová upozornění. | Upravit rozpis nebo pravidla. |
| Neplatný vstup v podmenu | `Neznámá choice.` / `CHYBA: …`, menu pokračuje. | Řídit se nabídkou / `N` nápověda. |
| Poškozený / nečitelný `data/project.json` | `POZOR: Soubor projektu … se nepodařilo načíst…`; aplikace začne prázdný projekt, původní soubor nepřepíše, dokud uživatel neprovede změnu. | Opravit/odstranit soubor nebo začít nový. |
| Chyba zápisu projektu (disková chyba, práva) | `POZOR: projekt se nepodařilo uložit: …`; aplikace běží dál. | Zkontrolovat práva/místo; data v paměti lze uložit jinam (`S → U`). |
| Chyba exportu | `CHYBA při exportu: …` | Zkontrolovat složku `outputs/` a práva. |
| Výjimka pracovního procesu | Traceback do logu pracovníka i hlavního logu, ostatní procesy se zastaví, souhrn `CHYBA`. | Prohlédnout `worker-N.log` a `main.log`. |
| Pád pracovního procesu (nenulový `exitcode`) | Stejné jako výše, hláška obsahuje kód ukončení. | Prohlédnout logy, zkusit méně procesů. |
| Pracovník nereaguje na `end` | Po 2 s `terminate()`, po 3,5 s `kill()`; běh se dokončí. | Nemělo by nastat. |
| Neplatný soubor při načítání projektu | `CHYBA: Soubor projektu … je poškozený / neexistuje.` | Vybrat jiný soubor. |
| Konec vstupu / Ctrl+C | `ExitApplication`: `shutdown()` zastaví procesy, zapíše `KONEC`, aplikace skončí. | – |
| Dvě instance | Žádná chyba; každá má vlastní ID, logy a exporty. | Snížit počet procesů. |
| Starší Python než 3.8 | Aplikace se nemusí spustit. | Nainstalovat Python 3.8+ (na školním PC `py -3`). |
| Chybí Python / `run.bat` ho nenajde | `Python 3 nebyl nalezen…` a čekání na stisk klávesy. | Nainstalovat Python / použít jiný PC. |
| Log po pádu/restartu PC | Při startu upozornění `POZOR: nalezeny nedokoncene behy…`; logy zůstávají v `logs/`. | Prohlédnout `main.log` a `worker-N.log`. |

---

# 10. Ověření, testování a validace

## 10.1 Způsob testování

- **Jednotkové testy** (`unittest`) pro model projektu, parsování vstupů, pravidla, validátor, diagnostiku, exporty a pomocné funkce rozhraní.
- **Integrační testy** se skutečnými pracovními procesy (`multiprocessing.Process`) pro režimy, pauzu, pokračování, restart, změnu konfigurace, logy, exporty a přesný počet řešení VT2.
- **Test živého průchodu aplikací** (`test_app.py`): volá skutečné metody `Application` (přidání lékařů → vygenerování rozpisu → zobrazení → export) bez podprocesů; ověřuje i to, že v `data/` nejsou předvyplněná data.
- **Ověření proti nezávislému validátoru:** každý uložený rozpis lze zkontrolovat `med_validate_schedule` / `med_validate_teams`.
- **Srovnání 1 vs. 4 procesy:** VT2 dává shodný počet 4 066 278 řešení.
- **Manuální zkušební protokol** (10.5) a zkouška obhajoby.

## 10.2 Automatické testy

Spuštění:

```text
bin\test.bat                       (Windows)
bin/test.sh                        (macOS/Linux)
python -m unittest discover -s test -t . -v
```

| Soubor | Co ověřuje |
|---|---|
| `test/test_project.py` | Parsování dat/dnů/rozsahů, přidání/úprava/mazání lékařů, **validace telefonu a e-mailu zvlášť**, číselný katalog kvalifikací (volný text odmítnut), přepínání dostupnosti a odmítnutí lékaře s oběma směnami prázdnými, volna, převod projektu na `Konfiguraci` (obsazení, dostupnost, všechny typy pravidel), výběr podmnožiny lékařů, generování a ukládání rozpisu, ruční úprava a validace, změna pravidel, diagnostika R5X a chybějících směn, JSON roundtrip, nová ID, prázdná `data/` bez ukázek. |
| `test/test_validation.py` | Detailní validator: platný/neplatný rozpis, chybějící/přebývající/duplicitní/neplatný lékař, `max_denne`, zákaz dne, kvalifikace, dvojice (nesmí spolu / spolu jen o víkendu), společník, počty (celkem/týden/typ), série (dny/noci), diagnostika kvalifikace a víkendu bez personálu. |
| `test/test_schedule_export.py` | Textová tabulka včetně `CHYBÍ`, HTML (tlačítko PDF, oddělené sloupce Telefon a E-mail, escapování, upozornění, žádný Instagram), CSV (BOM, středník, hlavička se `telefony` a `emaily`, počty), `.ics` (počty událostí, UID, názvy souborů, CRLF), přepis staré exportní složky. |
| `test/test_app.py` | Pomocné funkce `Application`: prázdný start bez dat, `_normalize_key`, `parse_selection`, `read_line`/`ask_yes_no`, uložení a načtení projektu, `choose_period`, ruční úprava s varováním a zrušením, editor dostupnosti (přepínání jednotlivých dnů, zákaz uložení obou prázdných směn, zrušení Q), načítání kvalifikací jen čísly, úprava lékaře včetně dostupnosti; živý průchod přes metody `Application`: přidání 2 lékařů (telefon, e-mail, kvalifikace číslem) → vygenerování → zobrazení → export (HTML/CSV/2× `.ics`) → bez `Traceback`/`CHYBA`. |
| `test/test_configuration.py` | Parser starších textových fixtures: všechny vzorové konfigurace, chyby s číslem řádku, výrazy dnů, režimy, nastavení. |
| `test/test_solver.py` | Hledač a pravidla na fixtures: VO1 = 4, R5X = 0 s důvodem, VU3 = 10 validních, O4V = 1 validní, VT2 prvních 5, disjunktnost a úplnost rozdělení na úkoly (36 = 36), validátor různých pravidel, preference, prázdný kandidát, 12³ bez duplicit. |
| `test/test_output.py` | Textová tabulka, HTML, CSV a `.ics` (starší cesta `output.py`) – escapování, formáty, čas nočních směn. |
| `test/test_parallel.py` | Skutečné procesy: VO1, R5X, VU3 LIMIT 10, LIMIT větší než počet řešení, O4V LIMIT 1, TIMEOUT 0,4 s, pauza (počet se nesmí měnit), pokračování, restart, `load_action` za běhu, VT2 přesný počet 4 066 278, logy a nedokončené běhy, příkazy `vypis`/`uloz`/`kalendar`/`log` řadiče. |

**Výsledek posledního spuštění (autorčin Mac):**

- Python 3.13: `Ran 110 tests ... OK`, přibližně 15–30 s.
- Python 3.14.7 ve `.venv` PyCharmu: `Ran 110 tests ... OK`, přibližně 15–30 s.

Všechny testy jsou bez závislostí na knihovnách třetích stran; celá sada trvá přibližně 15–30 s. Na pomalejším školním PC může být delší, proto je v testu VT2 timeout 120 s.

## 10.3 Ověření ukázkových situací (fixtures)

| Scénář | Režim / procesy | Nalezeno | Uloženo | Ověření |
|---|---|---|---|---|
| VO1 | BEZ / 2 | 4 | 4 | validní, unikátní |
| VT2 | BEZ / 4, `max_ulozit 100` | **4 066 278** | 100 | validní, unikátní; 1 proces dává stejný počet 4 066 278 |
| VU3 | LIMIT 10 / 4 | 10 | 10 | validní, unikátní |
| O4V | LIMIT 1 / 4 | 1 | 1 | validní, 28denní |
| R5X | BEZ / 2 | 0 | 0 | okamžitě s vysvětlením pro pátek |
| UKAZKA | TIMEOUT 20 / 4, `max_ulozit 200` | miliony | 200 | uložené validní a unikátní (dříve naměřeno 14 377 869) |

## 10.4 Ověření interaktivní aplikace (nad rámec unittestů)

Při vývoji byla aplikace ověřena živými skriptovanými běhy (stejné postupy jsou pokryté i v `test/test_app.py`):

- **Hlavní scénář (37/37 kontrol):** prázdný `data/` → přidání 3 lékařů s odděleným telefonem a e-mailem (Adam Novák `+420 777 123 456`, `adam@email.cz`; Barbora Svobodová `777 654 321`, `barbora@email.cz`; Cyril Dvořák `+420 601 222 333`, `cyril@email.cz`), kvalifikace čísly z katalogu (`1` = chirurgie) → ověření číslovaného katalogu a nepřítomnosti Instagramu → přepnutí dostupnosti Adama v mřížce (`8-14` vypne celou noční, denní zůstane) → volno Barbory 6. 1. 2026 → kvalifikační požadavek na denní směnu (výběr číslem) → dvojice Adam + Cyril nesmějí spolu → preference Barbory (noční) → výpis pravidel → vygenerování rozpisu na 2 dny → zobrazení → odebrání lékaře (varování, potvrzení) → zobrazení `CHYBÍ (1)` → přidání lékaře zpět (platná úprava) → export (HTML s tlačítkem PDF, oddělenými sloupci Telefon/E-mail a bez Instagramu; CSV; 3× `.ics`) → uložení jako `skolni_test.json` → ukončení kódem 0, bez `Traceback`/`CHYBA`.
- **Testy rozhraní navíc:** přepínání jednotlivých dnů v editoru dostupnosti (středa denní vypnuta, ostatní dny zůstanou), odmítnutí uložení při obou prázdných směnách, zrušení editace `Q`, načtení kvalifikací jen čísly (volný text `chirurgie` je odmítnut), úprava lékaře včetně telefonu, e-mailu, kvalifikací a dostupnosti.
- **Ovládání během generování (13/13 kontrol):** TIMEOUT 20 s na velké úloze (6 lékařů, 7 dní, denní 2 / noční 1, 2 procesy): `s` stav BĚŽÍ → `p` pauza → `s` POZASTAVENO → `o` pokračuj → `r` restart → `x` přerušení a návrat do menu → `K` ukončení; logy obsahují `KONEC`.
- **Žádné řešení:** projekt 6 lékařů, první 4 nemohou v pátek, obsazení 2+2, max. 1 služba/den → aplikace vypíše „Žádný úplný rozpis…“ a „Den 5 (09.01.2026, pátek): na obě směny chybí 2 lékaři (potřeba 4, k dispozici 2: Eva Test, Filip Test; max. 1 služba na den).“ a vrátí se do menu; žádný rozpis se neuloží.
- **Ruční úprava s mezerou:** odebrání lékaře → varování „chybí 1 lékař“ + případně chybějící kvalifikace → po potvrzení tabulka `CHYBÍ (1)`, v HTML červeně `CHYBÍ – chybí 1`, v CSV `chybi=1`.

## 10.5 Ruční zkušební protokol (školní PC bez IDE)

1. Spustit `bin\run.bat`. Ověřit úvodní obrazovku, prázdný projekt a hlavní menu.
2. `L → P` přidat 2–3 lékaře – telefon a e-mail zvlášť, kvalifikace čísly z katalogu; zkusit neplatný telefon/e-mail a nečíselnou kvalifikaci (musí odmítnout a opakovat dotaz); `L → U` upravit lékaře včetně dostupnosti; `L → V` zkontrolovat výpis.
3. `D → U` v mřížce přepnout jednotlivé dny (např. `3` vypne středu denní, `4` čtvrtek denní; `8-14` vypne celou noční), zkusit `Z` a Enter (musí odmítnout uložení, dokud nějaký den nezapneš), `Q` zruší editaci; `D → V` přidat volno; `D → P` zkontrolovat přehled.
4. `P → O` nastavit obsazení; `P → K` přidat požadavek na kvalifikaci; `P → D` přidat dvojici; `P → V` zkontrolovat výpis.
5. `R → N` vygenerovat rozpis na příští týden / vlastní období; ověřit tabulku a uložení.
6. Během delšího generování (větší počet lékařů/dní nebo více procesů) postupně zadat `s`, `p`, `s`, `o`, `r`, `x`; ověřit reakce a návrat do menu.
7. `R → U` odebrat lékaře ze směny, potvrdit upozornění, ověřit `CHYBÍ (1)`; přidat jiného lékaře; případně zrušit neplatnou úpravu.
8. `R → E` exportovat; otevřít `overview.html`, kliknout na „Vytisknout / uložit jako PDF“ a uložit PDF; zkontrolovat `schedule.csv` a import `.ics` v kalendáři.
9. Vytvořit situaci, kdy nikdo nemůže (např. u všech lékařů zakázat jeden den a dát obsazení 2+2), spustit generování a ověřit výpis chybějících směn.
10. `S → U` uložit projekt jako jiný soubor, `S → V` nový prázdný projekt, `S → N` načíst původní; `K` ukončit. Znovu spustit a ověřit, že se projekt načetl.
11. Otevřít `logs/` – zkontrolovat `main.log` a `worker-N.log`; zkusit ukončení během generování a ověřit, že v Správci úloh nezůstaly procesy Pythonu.

## 10.6 Argument správnosti a úplnosti

- **Žádné duplicity:** kombinační výběr bez permutací; disjunktní prefixy; každý úkol zpracuje právě jeden proces; ředitel počítá kumulativní přírůstky po úlohách. V režimu LIMIT přijme nejvýše N řešení.
- **Úplnost:** každý přípustný rozpis má jednoznačnou posloupnost sestav. Při dělení stromu každý prefix buď skončí v `completed`, nebo jako úkol v `tasks`, nebo je vyřazen jako neplatný (žádné rozšíření neplatného prefixu nemůže být platné, protože pravidla jsou dědičné). Pracovník projde celý podstrom prefixu.
- **Platnost:** kandidáti splňují statická pravidla, každé přidání směny dynamická pravidla; nezávislý validátor a `validation.med_validate_teams` kontrolují celý rozpis.
- **Diagnostika:** pokud neexistuje kandidát na směnu nebo nelze sladit denní+noční sestavu dne, `med_diagnose_coverage` to najde přímo z dostupnosti, kvalifikací a `max_denne`; obecné kombinace pravidel vrátí obecné vysvětlení.

---

# 11. Přehled verzí a známé chyby

## 11.1 Historie verzí

| Verze | Datum | Změny |
|---|---|---|
| 1.0 | 29. 12. 2026 | První vydání: konfigurace v textových souborech, hledač, paralelní procesy, režimy, ovládání, logy, exporty, testy. |
| 2.0 | 1. 1. 2027 | **Interaktivní aplikace s prázdným startem:** lékaři s kontakty a kvalifikacemi, týdenní dostupnost a volna, pravidla v menu, vytváření rozpisů na týden/2 týdny/měsíc/vlastní období, výběr lékařů, diagnostika chybějících směn, ruční úprava s okamžitou validací, HTML s tiskem/PDF, JSON projekty (více projektů), samostatné `test/data` fixtures (v `data/` žádné ukázky), nové testy. |
| 2.1 | 1. 1. 2027 | **Telefon a e-mail zvlášť** (oba povinné a validované, bez Instagramu); **editor dostupnosti přepíná jednotlivé dny a směny** (1–7 denní, 8–14 noční) a je dostupný i při úpravě lékaře (`L → U`); nelze vytvořit/uložit lékaře s oběma směnami úplně zakázanými; **kvalifikace jen čísly z pevného katalogu** (1 chirurgie … 10 neurologie), volný text je odmítnut; export HTML/CSV se samostatnými sloupci Telefon a E-mail (CSV `telefony`, `emaily`); nové testy (celkem 110). |
| 2.2 | 1. 1. 2027 | **Automatické hledání bez otázky na technologii:** `R → N` se uživatele neptá na režim, sám najde první platný rozpis. **Kód přejmenován do angličtiny:** třídy, funkce, proměnné, moduly, soubory, složky i výstupní adresáře (`src/app.py`, `solver.py`, `controller.py`, `logs/`, `outputs/`, `outputs/schedule-<ID>/overview.html`, `schedule.csv`, `calendar/`); české texty a hlášky zůstávají. Nový výchozí soubor projektu `data/project.json` (starší `projekt.json` se automaticky migruje). |
| 2.3 | 1. 1. 2027 | **Zjednodušení podle učiva:** odstraněny moduly a konstrukce mimo probraná témata (`re`, `itertools`, `collections.deque`, `unicodedata`, `traceback`, `html`, `pathlib`, `tempfile`, `subprocess`, `contextlib`, `RawValue`); nahrazeny vlastními jednoduchými funkcemi (převod diakritiky, generátor kombinací, `med_escape_html`). `RawValue` → `Value` (téma 12.12), `os.replace`/`fsync` odstraněny, výchozí počet procesů 2. Živý test aplikace je bez podprocesů. Doplněna kapitola 5.5 s přehledem použitých konstrukcí z výuky a přiznaná AI asistence v kapitole 6. |
| 2.4 | 1. 1. 2027 | **HTML se po exportu automaticky otevírá v prohlížeči** (standardní modul `webbrowser`, `med_open_in_browser`). V dokumentaci je uvedeno pouze obecné „AI“. |

**Opravy a vylepšení během vývoje (verze 2.0):**

- Nový model `Project` / `Doctor` / `Schedule` a převod na `Konfiguraci` (`build_configuration`), včetně automatického převodu dostupnosti a volna na pravidla `zakaz_smena`.
- Nové `validation.med_validate_teams` (detailní české zprávy i pro neúplné rozpisy) a `med_diagnose_coverage` (chybějící lékaři po dnech a směnách).
- Nový `schedule_export.py` (HTML s tiskovým tlačítkem, CSV s kontakty, `.ics` pro všechny lékaře) a `Project` JSON ukládání.
- Přepracované rozhraní `src/app.py` na krátké příkazy s prázdným startem; ovládání generování `s/p/o/r/x/k`; `Controller.prepare_run` pro předání hotové `Configuration`.
- Opraveno: cesty nezávislé na pracovní složce (`PROJECT_ROOT`); spouštění je vždy přes `main.py`.
- Opraveno: české tvary množství („1 lékař“, „2 lékaři“, „5 lékařů“, „2 služby“), název rozpisu bez duplicitního období, skrytí starých příkazových nápověd ze souhrnu generování.
- Původní ukázková data přesunuta z `data/` do `test/data/`; aplikace startuje prázdná.

**Změny ve verzi 2.1:**

- `Doctor`: místo jednoho pole `contact` má samostatné `phone` a `email`; obě jsou povinné a validované (`med_validate_phone`, `med_validate_email`). Starší JSON s polem `contact` se při načtení migruje.
- `QUALIFICATION_CATALOG` + `med_parse_qualifications` (jen čísla/rozsahy z katalogu), `med_qualification_catalog_text`, `med_normalize_qualification`; model i rozhraní odmítají volný text; výběr kvalifikace v `P → K` je také jen číselný.
- `Project.set_availability` a `edit_availability_editor`: mřížka 14 přepínatelných položek, invariant alespoň jedné dostupné směny; editor je součástí `D → U` i nabídky po `L → U`.
- Export HTML/CSV přepracován na oddělené telefonní a e-mailové sloupce; aktualizovány testy, README a tato dokumentace.

## 11.2 Známá omezení a otevřené problémy

1. **Pevné typy směn:** pouze `DENNI` a `NOCNI` (dvanáctihodinové), jak odpovídá zadání. Jiné typy směn by vyžadovaly úpravu kódu.
2. **Pevné časy v kalendáři:** denní 07:00–19:00, noční 19:00–07:00 (v zadání nejsou určeny); změna na jednom místě v `src/output.py`.
3. **PDF se vytváří přes prohlížeč:** aplikace negeneruje PDF soubor přímo (bez knihoven třetích stran); HTML obsahuje tlačítko „Vytisknout / uložit jako PDF“, které v prohlížeči otevře tiskový dialog. HTML soubor se po exportu automaticky otevře v systémovém prohlížeči (standardní modul `webbrowser`); pokud se otevření nepodaří, aplikace vypíše cestu k ručnímu otevření.
4. **Týdny jsou bloky od začátku období:** pravidla `pocet … tyden` počítají sedmidenní bloky od prvního dne rozpisu (včetně posledního neúplného), nikoli kalendářní týdny podle data. Při začátku v pondělí splývají.
5. **Volno je jen na souvislý rozsah dnů:** v `D → V` lze zadat jedno období od–do (volitelně jen denní/noční); nelze jedním krokem zadat nesouvislý seznam jednotlivých dnů (lze přidat více volna za sebou). Týdenní dostupnost pokrývá pravidelné dny.
6. **Omezená množina typů pravidel a pevný katalog kvalifikací:** interaktivní menu nabízí všechny druhy pravidel ze zadání a jejich kombinace; zcela nový druh pravidla (např. „po noční alespoň 24 hodin volna“ nebo podmíněná pravidla „když A, tak B“) vyžaduje doplnění kódu podle kapitoly 3.7. Kvalifikace jsou pevně dané číselným katalogem `QUALIFICATION_CATALOG` (10 položek); novou kvalifikaci lze přidat jen doplněním položky do tohoto katalogu v `src/project.py` (záměrně, aby uživatel nemohl zadávat nesmysly).
7. **Telefon a e-mail jsou povinné:** bez platného telefonu (6–15 číslic) a e-mailu ve tvaru `jmeno@domena.tld` nelze lékaře přidat; e-mail se kontroluje jednoduše metodami řetězce (bez regulárních výrazů). Starší projekty s prázdnými kontaktními údaji lze načíst, ale při úpravě je třeba je doplnit.
8. **Změna zadání během generování jen přes `x`:** běžící výpočet se nepřepočítává za chodu; uživatel příkazem `x` výpočet přeruší, upraví data a spustí nové generování. `r` restartuje se stejným zadáním.
9. **Ruční úpravy mohou být neplatné:** uživatel může po varování potvrdit i neúplný rozpis (chybějící lékař) nebo rozpis porušující pravidla; takový rozpis je zřetelně označen (`CHYBÍ`, „s upozorněními“) a při zobrazení/úpravě/exportu se validuje znovu. Je to záměr (umožňuje ručně řešit výjimky), není to tichá chyba.
10. **Pořadí řešení v LIMIT N:** které konkrétní N řešení se najde, závisí na časování procesů; všechna jsou platná a různá, ale výběr není deterministický. Reprodukovatelný výběr lze získat s `procesy 1`.
11. **Automatické hledání:** interaktivní aplikace vždy hledá první platný rozpis (LIMIT 1), takže se uživatel nesetká s volbou režimu ani s ukládáním milionů řešení. Režimy BEZ/LIMIT/TIMEOUT a `max_ulozit` zůstávají jen ve vnitřním enginu a testech.
12. **Žádné obnovení výpočtu po pádu:** logy umožňují analýzu, ale rozdělané úkoly se po pádu začínají znovu; není to checkpointování.
13. **Stav pracovníků je přibližný:** počet uzlů se aktualizuje po 5000 krocích; `úkoly hotové: 0/N` těsně po dosažení limitu znamená, že úlohy byly přerušeny, ne dokončeny.
14. **Logování řešení je výběrové:** u velkých úloh se logují první řešení a pak každé tisící; přesné počty jsou na konci úloh a v hlavním logu. Každý řádek se ihned `flush()`uje, ale bez `fsync` může po tvrdém pádu chybět poslední zápis operačního systému.
15. **Dvě instance bez koordinace:** nesdílejí nastavení počtu procesů; výchozí počet jsou 2 procesy, lze změnit v `P → P`.
16. **Windows nebyl při vývoji fyzicky k dispozici:** vývoj a testy proběhly na macOS s Pythonem 3.13 a 3.14.7 (macOS používá stejnou metodu `spawn` jako Windows, takže chování procesů je ověřené). `bin\run.bat` a kódování jsou připraveny pro Windows; před odevzdáním je vhodné ověřit spuštění na školním PC (kapitola 10.5).
17. **Vzhled konzole:** po dokončení generování se souhrn vypíše asynchronně, takže se výzva `>` může vizuálně objevit před ním; je to kosmetická záležitost konzole.
18. **Projekty jsou lokální:** JSON soubory v `data/` se necommitují do Gitu (ignoruje je `.gitignore`); pro přenos mezi počítači je třeba soubor zkopírovat (nebo použít ZIP projektu).
19. **Bez databáze a sítě:** záměrné rozhodnutí (jednoduchost, přenositelnost). Sdílení mezi více počítači není podporováno.

## 11.3 Nápady na rozšíření

- Více typů směn a konfigurovatelné časy začátku/konce.
- Vážené preference a výběr nejlepšího rozpisu podle skóre.
- Samostatný seznam nesouvislých volných dnů (kalendářní výběr).
- Přímé generování PDF (s vestavěnou knihovnou/embedovaným fontem) místo tisku z prohlížeče.
- Checkpointování úkolů a navázání po pádu.
- Grafické rozhraní (Tkinter je součástí standardní knihovny).
- Další pravidla: minimální odpočinek v hodinách, podmíněná pravidla, párové/trojové požadavky.

---

# 12. Kontrola požadavků na dokumentaci

| Požadavek z `dokumentace.md` | Kde je splněn |
|---|---|
| Název projektu, autor, kontakt, datum, škola, informace o školním projektu | Kapitola 1, hlavička dokumentu, README, hlavičky zdrojových souborů |
| Specifikace požadavků (business/functional requirements, use cases) | Kapitola 2 (FR/NFR, aktéři, use cases, vztah k ukázkám) |
| Popis architektury pomocí návrhových vzorů, UML diagramů nebo schématu komponent | Kapitola 3 (diagram komponent, diagram tříd, tabulka vzorů a modulů) |
| Popis běhu v typických situacích pomocí behaviorálních diagramů | Kapitola 4 (sekvenční diagramy, stavový diagram, typické situace) |
| Specifikace rozhraní, protokolů, závislostí; seznam knihoven třetích stran, verzí, externích služeb | Kapitola 5 (žádné knihovny třetích stran, tabulka stdlib modulů, interní protokol, formáty, platforma) |
| Právní a licenční aspekty, autorská omezení | Kapitola 6 |
| Popis konfigurace, přípustných hodnot a jejich významu | Kapitola 7 (formáty vstupů, pravidla, nastavení, JSON schéma) + menu `N` v aplikaci |
| Postup instalace a spuštění, návod k základním funkcím, odkaz na README | Kapitola 8 + `README.md` |
| Popis chybových stavů, případně kódů a řešení | Kapitola 9 |
| Ověření, testování, validace, popis testů, výsledků, zhodnocení | Kapitola 10 + `test/` |
| Přehled verzí a známých chyb / otevřených problémů | Kapitola 11 |
| Databáze – E-R model, tabulky, klíče, integritní omezení | Nepoužívá se; výslovně uvedeno v kapitolách 5.4 a 2.3 |
| Síťová komunikace – schéma, adresy, porty, konfigurace | Nepoužívá se; výslovně uvedeno v kapitole 5.4 (komunikace jen lokální mezi procesy) |
| Externí služby, hardware, software – konfigurace | Nepoužívá se; kapitola 5.4; jediným požadavkem je Python 3.8+ |
| Import/export dat – specifikace formátů, povinné/nepovinné položky | Kapitoly 5.2, 7.6, 8.5 |
| Jeden soubor PDF/Markdown/HTML | Tento soubor `doc/documentation.md` (Markdown) |

---

# 13. Použité zdroje

- **Zadání projektu:** Moodle SPŠE Ječná, kurz PV C4abc 2026/2027 – stránka „I. Plánování směn v malé nemocnici“ (<https://moodle.spsejecna.cz/mod/page/view.php?id=20328>), pravidla projektu „Jak zpracovat programátorský projekt nebo jeho část?“, „Jak zpracovat dokumentaci?“, „Co a jak se bude hodnotit?“ a „Jaké platí povinnosti a jaká jsou omezení?“.
- **Výuková témata PV (Moodle, kurz PV C4abc 2026/2027, <https://moodle.spsejecna.cz/course/view.php?id=314>):**
  - 1 Basics (proměnné, vstupy, podmínky, cykly, formátování řetězců),
  - 2 Errors and Exceptions (kontrola vstupu, výjimky),
  - 3 Collections (list, tuple, set, dict),
  - 4 String processing (metody řetězců; regulární výrazy jsme v projektu nepoužili),
  - 5 Object oriented programming (třídy, konstruktory, `@property`, `@classmethod`, statické metody),
  - 6 Closure (vnořené funkce),
  - 7 Modul, Package and code management (`sys.argv`, `if __name__ == "__main__"`),
  - 8 Dědičnost, Interface (dědičnost výjimek, `super()`),
  - 9 Coroutine, Generator (`yield`),
  - 10 Lambda (pouze `map`; `lambda` v projektu není),
  - 11 Unit testing (`unittest`),
  - 12 Parallel programming (`multiprocessing.Process`, `Queue`, `Event`, `Value`, `threading.Thread`, `queue.Queue`),
  - 13 Práce se souborovým systémem (textové soubory, CSV, JSON, `os`, `shutil`).
- **Oficiální dokumentace Pythonu (standardní knihovna):**
  - `multiprocessing` – <https://docs.python.org/3/library/multiprocessing.html>
  - `threading`, `queue` – <https://docs.python.org/3/library/threading.html>, <https://docs.python.org/3/library/queue.html>
  - `datetime` – <https://docs.python.org/3/library/datetime.html>
  - `json`, `csv`, `unittest` – <https://docs.python.org/3/library/json.html>, <https://docs.python.org/3/library/csv.html>, <https://docs.python.org/3/library/unittest.html>
  - Formát iCalendar (`.ics`) – RFC 5545 (veřejná specifikace).
- **AI:** Při návrhu, refaktoringu a vysvětlování kódu byla použita AI (umělá inteligence) jako nástroj. Nejde o převzatý kód třetích stran; autorka projektu za výsledný kód odpovídá podle pravidel kurzu.

---

*Konec dokumentace.*
