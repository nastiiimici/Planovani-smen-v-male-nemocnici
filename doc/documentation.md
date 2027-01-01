# Plánování služeb lékařů v malé nemocnici

**Dokumentace školního programátorského projektu**

| Položka | Údaj |
|---|---|
| Název projektu | Plánování služeb lékařů v malé nemocnici |
| Autorka | Anastasiia Liashenko |
| Kontakt | GitHub: [nastiiimici](https://github.com/nastiiimici) |
| Repozitář | <https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici> |
| Škola | Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30 |
| Typ práce | školní programátorský projekt |
| Datum vypracování | 15. 12. 2026 – 1. 1. 2027 |
| Programovací jazyk | Python 3.8 nebo novější, pouze standardní knihovna |
| Dokument | `doc/documentation.md` |

Projekt vytvořila Anastasiia Liashenko s využitím AI; přesné rozdělení, které části kódu jsou dílem AI a které odpovídají úrovni a schopnostem autorky, je v kapitole 6.2. Projekt nepoužívá knihovny třetích stran ani převzatý kód třetích stran. Všechny použité konstrukce jazyka Python odpovídají probraným tématům PV – jejich přehled je v kapitole 5.5; zdroje a informace o AI jsou v kapitolách 6 a 13. Před odevzdáním musí být autorka schopna každou část kódu vysvětlit.

> **Poznámka:** Data se do aplikace zadávají pomocí **JSON souboru** (výchozí `data/muj_projekt.json`, ukázka `ukazka_projektu.json`). Po spuštění aplikace se nic nepočítá automaticky – zobrazí se malé menu `G / N / K` a čeká se na příkaz uživatele. Program JSON zkontroluje, paralelně vygeneruje rozpis, vypíše jen nejlepší řešení a do nové složky v `vystupy/` uloží HTML, případně `.ics` kalendáře, ostatní nalezená řešení a zálohu vstupního JSONu. Ruční úprava rozpisu není součástí této verze.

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
11. [Známá omezení, přehled verzí a otevřené problémy](#11-známá-omezení-přehled-verzí-a-otevřené-problémy)
12. [Kontrola požadavků na dokumentaci](#12-kontrola-požadavků-na-dokumentaci)
13. [Použité zdroje](#13-použité-zdroje)

---

# 1. Základní údaje

- **Název:** Plánování služeb lékařů v malé nemocnici
- **Autorka:** Anastasiia Liashenko
- **Kontaktní údaje:** GitHub [nastiiimici](https://github.com/nastiiimici); repozitář <https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici>
- **Datum vypracování:** 15. 12. 2026 – 1. 1. 2027
- **Název školy:** Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30
- **Charakter práce:** školní programátorský projekt; konzolová aplikace spustitelná bez vývojového prostředí.
- **Licence:** vlastní kód autorky určený pro školní účely (kapitola 6).

---

# 2. Specifikace požadavků

## 2.1 Cíl a rozsah

Cílem je vytvořit **univerzální konzolovou aplikaci**, která ze souboru JSON načte lékaře, jejich dostupnost, úvazky a pravidla, dokáže podle zvoleného režimu paralelně najít první / N / všechna / časově omezená přípustná řešení rozvrhu dvanáctihodinových denních a nočních služeb, vypíše nejlepší z nich a výsledky včetně zálohy JSONu uloží do výstupní složky.

Aplikace:

- načítá data z JSON souboru a **kontroluje je srozumitelnými českými hláškami**,
- podporuje lékaře s odděleným telefonem a e-mailem, **libovolnými názvy kvalifikací**, individuálním minimem/maximem hodin týdně, dostupností po dnech a volnem,
- podporuje pravidla: obsazení směn, max. služeb lékaře na den, zákaz denní služby po noční, počty služeb, série dnů/nocí, dvojice, společníky, kvalifikační požadavky a preference,
- používá **skutečné fyzicky paralelní zpracování** (více souběžně počítajících procesů),
- **po spuštění nezačne počítat sama** – čeká na příkaz uživatele (`G`),
- podporuje režimy **BEZ OMEZENÍ**, **LIMIT N** a **TIMEOUT X**, jejichž parametry se nastavují v JSONu,
- je během výpočtu interaktivně ovladatelná příkazy `s`, `p`, `o`, `r`, `x`, `k`,
- po výpočtu vypíše jen nejlepší řešení a ostatní nalezená řešení uloží do výstupní složky,
- exportuje HTML s tlačítkem pro tisk/PDF a volitelně `.ics` kalendáře; CSV se neexportuje,
- ukládá průběh běhu do logů a zálohu vstupního JSONu do výstupní složky.

**Ruční úprava rozpisu není součástí této verze.**

## 2.2 Funkční požadavky

| ID | Požadavek | Jak je splněn |
|---|---|---|
| FR1 | Vstup dat ze souboru JSON | `main.py` načte `data/muj_projekt.json` (při chybějícím souboru automaticky `ukazka_projektu.json`) nebo cestu z příkazové řádky přes `src/input_loader.py`. |
| FR2 | Kontrola dat | `load_input` ověří strukturu, povinná pole, typy, data, ID lékařů, kontakty, kvalifikace, úvazky, dostupnost, volna, režim i všechna pravidla. |
| FR3 | Lékaři | JSON `doktori` obsahuje jméno, příjmení, volitelně telefon/e-mail/kvalifikace, minimum a maximum hodin týdně, dostupnost a volna. |
| FR4 | Dostupnost po dnech | `dostupnost.denni` a `nocni` jsou seznamy dnů 0–6 (0 = pondělí); volna jsou období od–do s typem směny. |
| FR5 | Pravidla projektu | `pravidla` obsahuje `pocty`, `serie`, `dvojice`, `spolecnici`, `pozadavky`, `preference`; dále `obsazeni`, `max_sluzeb_denne`, `zakaz_denni_po_nocni`. |
| FR6 | Volba období a lékařů | `obdobi.od` + `obdobi.dni` (1–366), `vybrani_doktori` = `"vse"` nebo seznam ID. |
| FR7 | Paralelní generování | `procesy` (1–128, výchozí 2) pracovních procesů `multiprocessing.Process`; rozdělení hledacího stromu na úlohy. |
| FR8 | Režimy generování | `rezim`: `{"typ": "LIMIT", "limit": N}`, `{"typ": "BEZ"}` nebo `{"typ": "TIMEOUT", "timeout": X}`; výchozí `LIMIT 1`. Pro `BEZ`/`TIMEOUT` lze omezit počet ukládaných řešení pomocí `max_ulozit`. |
| FR9 | Ovládání aplikace | Po startu menu `G` (generovat), `N` (znovu načíst JSON), `K` (konec); během výpočtu `s` stav, `p` pauza, `o` pokračuj, `r` restart, `x` přerušit a vrátit se do menu, `k` ukončit celou aplikaci. |
| FR10 | Týdenní úvazky | Individuální minimum (výchozí 0, 0 = bez minima) a maximum lékaře; platí pro plné 7denní týdny. Volitelně (`spravedlive_rozdeleni: true`) se zapne spravedlivé rozdělení s cílovými mezemi a záložními pokusy. |
| FR11 | Statická kontrola | Před spuštěním se ověří splnitelnost minim podle dostupnosti a rozpor minima a maxima (`_count_reason`, `_limit_reason`). |
| FR12 | Diagnostika | Při neexistenci rozpisu `diagnose` vypíše konkrétní dny, směny, chybějící lékaře a důvody. |
| FR13 | Výpis výsledku | Konzole vypíše jen nejlepší řešení (nejvyšší skóre preferencí); ostatní nalezená řešení se uloží. |
| FR14 | Export HTML/PDF, `.ics` a záloha JSONu | `vystup.ics` = `false` → jen HTML s tlačítkem „Vytisknout / uložit jako PDF“; `true` → HTML + `.ics` kalendáře nejlepšího řešení. Vždy se uloží i kopie vstupního JSONu. Vše do nové složky `vystupy/<nazev>_<od>_<do>/`; další řešení jako `..._2.html`, `..._3.html`. HTML se automaticky otevře v prohlížeči (`vystup.otevrit_html`). |
| FR15 | Více projektů | Každý JSON soubor je samostatný projekt; lze předat cestu jako argument `main.py`. |
| FR16 | Logování | `logs/run-…/main.log` a `worker-N.log`, každý zápis se ihned `flush()`uje. |
| FR17 | Testy bez zásahu do dat | Testy používají dočasné složky a model `Project`; `data/` nemění. |

## 2.3 Nefunkční požadavky

| ID | Požadavek | Poznámka |
|---|---|---|
| NFR1 | Jednoduchost a pochopitelnost | Malý počet souborů, JSON místo velkého menu, české hlášky, anglické názvy v kódu. |
| NFR2 | Bez knihoven třetích stran | Pouze standardní knihovna Pythonu; žádné `pip install`. |
| NFR3 | Spuštění bez IDE | Python 3.8+; `bin/run.bat`, `bin/run.sh`, `main.py`. |
| NFR4 | Rychlost | Předpočítané kandidátské sestavy, ořezávání větví, dávkové odesílání řešení, paralelní procesy. |
| NFR5 | Spolehlivost | Validace JSONu, ošetření chyb souborů, časové limity, logy. |
| NFR6 | Přenositelnost | Windows, macOS, Linux; `main.py` má ochranu `if __name__ == "__main__":` kvůli `spawn`. |
| NFR7 | Autorství | Hlavičky zdrojových souborů, README a kapitola 6.2 popisují autorku i podíl AI. |

## 2.4 Aktéři a případ užití

Aktérem je **uživatel** (plánovač služeb, učitel při testování). Komunikuje s aplikací příkazovou řádkou, malým menu a souborem JSON.

```mermaid
flowchart LR
    U["Uživatel (plánovač / učitel)"]
    subgraph APP["Konzolová aplikace Plánování služeb lékařů"]
        UC1(["Upravit JSON projekt (lékaři, dostupnost, pravidla, období, režim)"])
        UC2(["Spustit generování z menu G"])
        UC3(["Ovládat generování (stav, pauza, restart, přerušení)"])
        UC4(["Zobrazit nejlepší rozpis a diagnostiku"])
        UC5(["Exportovat HTML/PDF, případně .ics, a zálohu JSONu"])
        UC6(["Znovu načíst JSON (N) a ukončit aplikaci (K)"])
    end
    U --> UC1
    U --> UC2
    U --> UC3
    U --> UC4
    U --> UC5
    U --> UC6
```

| Případ užití | Hlavní scénář | Chybový / alternativní scénář |
|---|---|---|
| Připravit projekt | Uživatel upraví `data/muj_projekt.json` podle `ukazka_projektu.json`. | Chybějící/neplatné pole → česká chyba s cestou v JSONu; aplikace čeká v menu, lze opravit a dát `N`. |
| Spustit generování | `python3 main.py [soubor.json]` → načtení → menu → `G` → paralelní hledání → výpis nejlepšího → export. | Bez `G` se nic nepočítá. Žádné řešení → důvod/diagnostika. |
| Ovládat generování | Během běhu `s`, `p`, `o`, `r`, `x`, `k`. | `x` výpočet přeruší a vrátí do menu, `k` ukončí celou aplikaci. |
| Export | HTML vždy; `.ics` podle `vystup.ics`; další řešení jako další HTML. | Chyba zápisu → hláška `CHYBA: …`. |
| Změnit zadání | V menu `N` znovu načte JSON po úpravě souboru. | Neplatný JSON → chyba, menu čeká na opravu. |

## 2.5 Vztah k ukázkám ze zadání

Ukázkové situace ze zadání (VO1, VT2, VU3, O4V, R5X) jsou v testech sestavené přímo přes třídu `Project` v `test/helpers.py`; v `data/` nejsou předvyplněná ukázková data. Testuje se stejná cesta jako v aplikaci.

| Situace ze zadání | Ověření v testech | Výsledek |
|---|---|---|
| VO1 – Jednoduché plánování | `test_solver`, `test_parallel`, `test_input` | 4 rozpisy (bez implicitního zákazu po noční) |
| VT2 – Individuální dostupnost | `test_solver`, `test_parallel` | 4 066 278 řešení (ukládá se 100) |
| VU3 – Kvalifikace a vztahy | `test_solver`, `test_parallel` | LIMIT 10 → 10 platných různých rozpisů |
| O4V – Změny v průběhu období | `test_solver`, `test_parallel` | LIMIT 1 → 1 platný 28denní rozpis |
| R5X – Nedostatek personálu | `test_solver`, `test_parallel` | 0 řešení s vysvětlením pro pátek |

## 2.6 Přehled pravidel v JSONu

| Pravidlo | Klíč v JSONu | Výchozí hodnota | Příklad |
|---|---|---|---|
| Obsazení směn | `obsazeni` | 1 denní + 1 noční každý den | `vsedni.denni = 2`, `vikend.denni = 1` |
| Max. služeb lékaře na den | `max_sluzeb_denne` | 1 | žádný lékař nesmí mít více služeb v jeden den |
| Zákaz denní po noční | `zakaz_denni_po_nocni` | `false` | po noční nesmí následující den denní služba |
| Počty služeb lékaře | `pravidla.pocty` | žádné | David min. 2 týdně; Eva max. 3 týdně |
| Série dnů / nocí | `pravidla.serie` | žádné | Gabriela max. 1 noc po sobě |
| Dvojice | `pravidla.dvojice` | žádné | Barbora a Cyril nesmějí spolu; Eva a Filip spolu jen o víkendu |
| Společníci | `pravidla.spolecnici` | žádné | David jen s Adamem nebo Gabrielou |
| Kvalifikační požadavek | `pravidla.pozadavky` | žádné | na každé denní směně alespoň 1 chirurg |
| Preference | `pravidla.preference` | žádné | Ivan preferuje noční služby (skóre) |
| Úvazek lékaře | `minimum_hodin_tydne`, `maximum_hodin_tydne` | min. 0 h, max. bez omezení | stážista max. 24 h/týden, jiný 48 h |
| Počet procesů | `procesy` | 2 | 1–128 pracovních procesů |
| Režim | `rezim` | `LIMIT 1` | `BEZ`, `LIMIT N`, `TIMEOUT X` |

---

# 3. Architektura aplikace

## 3.1 Přehled komponent

Aplikace běží jako **jeden hlavní proces** (načtení JSONu, menu, řídicí centrum, výpis, export) s jedním pomocným **vláknem pro čtení vstupu** a s **N pracovními procesy**, které paralelně hledají rozpisy. Komunikace je lokální (fronty, příznaky, sdílená hodnota); nepoužívá se síť, databáze ani externí služby.

```mermaid
flowchart TB
    subgraph MAIN["Hlavní proces"]
        M["main.py<br/>menu G/N/K, JSON → generování → výpis → export"]
        IN["Vstupní vlákno<br/>threading.Thread (_input_thread)"]
        LDR["Načtení JSONu<br/>src/input_loader.py"]
        PROJ["Project<br/>src/project.py<br/>Doctor, Schedule"]
        KONT["Kontrola a diagnostika<br/>src/validation.py"]
        CTRL["Řídicí centrum<br/>src/controller.py<br/>Controller, Run"]
        SPLIT["Dělení hledacího stromu<br/>solver.split_tasks"]
        EXP["Exporty<br/>src/schedule_export.py<br/>src/output.py (.ics, HTML)"]
        LOGM["Hlavní log<br/>Log (src/log_manager.py)"]
    end
    subgraph WORKERS["Pracovní procesy (N × multiprocessing.Process)"]
        W1["Pracovník 1<br/>src/worker.py"]
        WN["Pracovník N<br/>src/worker.py"]
    end
    subgraph FILES["Soubory"]
        JSON["vstupní JSON<br/>data/muj_projekt.json / ukazka_projektu.json"]
        OUT["vystupy/&lt;nazev&gt;_&lt;od&gt;_&lt;do&gt;/<br/>JSON + HTML + *.ics"]
        LOGS["logs/run-…/"]
    end
    JSON --> LDR --> PROJ --> M
    M --> CTRL
    CTRL --> SPLIT
    SPLIT --> W1
    SPLIT --> WN
    W1 --> CTRL
    WN --> CTRL
    CTRL --> LOGM --> LOGS
    M --> EXP --> OUT
    PROJ --> KONT
    IN --> M
```

## 3.2 Moduly

| Soubor | Zodpovědnost | Klíčové třídy / funkce |
|---|---|---|
| `main.py` | Vstupní bod, menu `G/N/K`, načtení JSONu, spuštění pokusů, ovládání běhu, výpis nejlepšího řešení a export. | `main`, `run_project`, `generate_schedule`, `save_outputs`, `wait_run`, `generation_info`, `build_configs` |
| `src/input_loader.py` | Načtení a validace JSONu (včetně režimu), převod na model `Project`. | `load_input`, `load_input_file`, `_load_doctor`, `_load_rules`, `_load_mode` |
| `src/project.py` | Uživatelský model: lékaři, úvazky, dostupnost, pravidla, rozpisy, převod na `Config`, plán fair pokusů. | `Doctor`, `Schedule`, `Project`, `week_bounds`, `build_config`, `build_attempts`, `check_schedule` |
| `src/configuration.py` | Datový model `Config`, `Rule` a pomocné funkce. | `Config`, `Rule`, `normalize_text`, `safe_filename`, `make_dir`, `doctors_text` |
| `src/validation.py` | Detailní kontrola rozpisu včetně úvazků a diagnostika chybějících směn. | `check_teams`, `diagnose` |
| `src/solver.py` | Kandidáti, přírůstkové přidávání/odebírání, backtracking, validátor, statická kontrola, dělení úkolů, skóre. | `State`, `prepare_candidates`, `add_team`, `search_schedules`, `split_tasks`, `schedule_is_valid`, `_count_reason`, `_limit_reason` |
| `src/worker.py` | Pracovní proces: odebírá úkoly, hledá, posílá dávky a stav. | `worker_process` |
| `src/controller.py` | Řízení běhu: fronty, procesy, časovač, limity, logy, výsledky, režimy. | `Controller`, `Run`, `Settings`, `build_settings` |
| `src/controller_status.py` | Textový stav běhu a tabulka pracovních procesů. | `StatusMixin`, `status_text`, `workers_table` |
| `src/run_messages.py` | Zpracování zpráv od pracovních procesů. | `MessageMixin` |
| `src/log_manager.py` | Zápis událostí do logu (`open`, `write`, `flush`, `close`). | `Log` |
| `src/output.py` | HTML escapování, formát času, generování `.ics` kalendářů (RFC 5545) s názvem podle projektu a období. | `escape_html`, `format_time`, `write_calendars` |
| `src/schedule_export.py` | Textová tabulka, počet hodin, HTML s tiskem/PDF, `.ics`, výstupy a záloha JSONu do `vystupy/`. | `schedule_table`, `schedule_hours`, `export_schedule`, `export_schedules`, `open_in_browser`, `write_html`, `run_name` |
| `test/` | Automatické testy (unittest), scénáře v `test/helpers.py`. | viz kapitola 10 |
| `ukazka_projektu.json` | Ukázkový vstupní JSON. | – |
| `data/` | Uživatelské JSON projekty (ignorované Gitem). | – |
| `bin/` | Spouštěcí skripty bez IDE. | `run.bat`, `run.sh`, `test.bat`, `test.sh` |

## 3.3 Třídy a datový model

```mermaid
classDiagram
    class Project {
        +name: str
        +doctors: list
        +max_per_day: int
        +after_night: bool
        +staffing: dict
        +shift_counts: list
        +series: list
        +pairs: list
        +companions: list
        +requirements: list
        +preferences: list
        +processes: int
        +schedules: list
        +selected_doctors(ids)
        +required_for(date, shift)
        +build_config(...)
        +build_attempts(...)
        +add_result(...)
        +check_schedule(schedule)
    }
    class Doctor {
        +id: int
        +first_name: str
        +last_name: str
        +phone: str
        +email: str
        +qualifications: list
        +min_hours: int
        +max_hours: int
        +availability: list
        +days_off: list
        +name: str
        +is_available(date_value, shift)
    }
    class Schedule {
        +id: int
        +name: str
        +created_at: datetime
        +start: date
        +day_count: int
        +selected_ids: list
        +teams: list
        +problems: list
        +notes: list
        +score: int
        +source: str
        +is_valid: bool
        +period_text: str
    }
    class Config {
        +source: str
        +start: date
        +day_count: int
        +doctor_list: list
        +qualifications: list
        +requirements: list
        +rules: list
        +shift_counts: list
        +settings: dict
    }
    class Rule {
        +type_value: str
        +data_values: dict
    }
    class Controller {
        +logs_dir: str
        +state: str
        +run: Run
        +prepare_run(config)
        +start_run()
        +check_run()
        +stop_active(...)
        +shutdown()
    }
    class Run {
        +stored: list
        +found_total: int
        +processes: list
    }
    Project "1" *-- "0..N" Doctor
    Project "1" *-- "0..N" Schedule
    Project ..> Config : build_config()
    Config "1" *-- "0..N" Rule
    Controller "1" --> "0..1" Run
    Run ..> Config : prostřednictvím workerů
```

**Vysvětlení modelu:**

- `Project` je kořen dat jednoho projektu (jedna nemocnice): lékaři, pravidla, nastavení generování a seznam rozpisů vzniklých v aktuálním běhu.
- `Doctor` nese jméno, příjmení, volitelné kontakty, kvalifikace, minimum a maximum hodin týdně, dostupnost (`availability[0]` denní, `availability[1]` noční; čísla 0 = pondělí … 6 = neděle) a volna (`days_off`).
- `Schedule` je vygenerovaný rozpis: období, vybraní lékaři, sestavy `teams` (2×`day_count`), problémy `problems`, poznámky `notes`, skóre a zdroj.
- `Config` je datový model pro hledač. Vzniká v `Project.build_config`:
  - vybere jen zvolené lékaře,
  - z `obsazeni` spočítá `shift_counts[day][shift]`,
  - dostupnost a volna převede na pravidla `zakaz_smena`,
  - pravidla projektu převede na `max_denne`, `po_noci`, `pocet`, `serie`, `nesmi_spolu`, `spolu_jen`, `spolecnik`, `preference` a `requirements`,
  - pro plné 7denní týdny (`day_count // 7`) přidá pravidla `pocet` s `full_weeks=True` pro minimum (`doctor.min_hours`), maximum (`doctor.max_hours`) a volitelně cílové meze spravedlivého rozdělení `fair_bounds`.
- `week_bounds(total_shifts, min_shifts, caps)` spočítá pro plný týden meze `(low, high)` počtu směn lékařů tak, aby každý měl alespoň své minimum, žádný nepřekročil maximum a zbylé směny byly rozdělené co nejrovnoměrněji (water-filling). `min_shifts` může být číslo i seznam individuálních minim.
- `Rule` má `type_value` a slovník `data_values`; hledač i validátor se podle typu rozhodují stejně.
- `Controller` a `Run` obsluhují výpočetní běh (fronty, procesy, časovač, výsledky, režimy) a dostanou hotový `Config`.

## 3.4 Návrhové vzory

| Vzor / princip | Kde se projevuje | Proč |
|---|---|---|
| **Model–View–Controller** | `project.py` (data), `solver.py` + `controller.py` + `validation.py` (logika), `main.py` + `schedule_export.py` (zobrazení) | Oddělení dat, výpočtu a výstupu. |
| **Adaptér** | `Project.build_config()` převádí projekt na `Config` | Hledač je nezávislý na uživatelském modelu. |
| **Master–Worker** | `Controller` spouští N procesů `worker_process` | Skutečný paralelní výpočet bez sdílené paměti. |
| **Producer–Consumer** | fronta úkolů a fronta výsledků | Oddělení rozdělení práce, výpočtu a sběru výsledků. |
| **Water-filling** | `week_bounds` + `Project.build_attempts` | Volitelné spravedlivé rozdělení nad minima až do maxim. |
| **Fasáda / strategie** | `load_input`, `build_configs`, `generate_schedule`, `save_outputs` | Jednoduché oddělení načtení, výpočtu a výstupu. |

## 3.5 Logování a ukládání dat

- **Hlavní log** `logs/run-<ID>/main.log`: `START`, `BEZ_RESENI`, `ROZDELENI`, `SPUSTENI`, `ULOHA_HOTOVA`, `LIMIT_DOSAZEN`, `TIMEOUT`, `PAUZA`, `POKRACUJ`, `CHYBA`, `KONEC`.
- **Log pracovníka** `worker-N.log`: události jednoho procesu.
- Vstupní JSON se při běhu nemění (je jen ke čtení); výsledky, další řešení a záloha vstupního JSONu se zapisují do nové složky v `vystupy/`.

---

# 4. Popis běhu aplikace

## 4.1 Spuštění a načtení projektu

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant M as main.py
    participant L as input_loader
    participant P as Project
    U->>M: python3 main.py [soubor.json]
    M->>L: load_input_file(cesta)
    L->>L: otevři JSON a zkontroluj strukturu a hodnoty
    alt JSON je v pořádku
        L-->>M: (Project, settings)
        M-->>U: menu G / N / K (výpočet ještě nezačal)
    else chyba v JSONu
        L-->>M: ValueError s českou hláškou
        M-->>U: CHYBA: … + menu (opravit a stisknout N, nebo K)
    end
```

## 4.2 Generování po stisku G

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant M as main.py
    participant C as Controller
    participant W as Pracovní procesy
    participant E as Export
    U->>M: G
    M->>P: build_configs(...)
    M->>C: prepare_run(config) + start_run()
    C->>W: rozdělení úloh (fronta)
    loop dokud běží
        M->>C: check_run()
        opt uživatel zadá příkaz
            U->>M: s / p / o / r / x / k
        end
    end
    W-->>C: dávky řešení
    alt nalezeno řešení
        M->>M: seřadit podle skóre, nejlepší vypsat, ostatní připravit k uložení
        M->>E: export_schedules(project, schedules, vystupy, ...)
        E-->>U: HTML nejlepšího + další HTML + .ics + záloha JSONu
        M-->>U: návrat do menu G / N / K
    else žádné řešení
        M->>M: no_solution_reason / diagnose
        M-->>U: důvod a chybějící směny, návrat do menu
    end
```

Režimy:

- **LIMIT N**: `Controller` požádá o maximálně N řešení; pro LIMIT N se ukládají všechna nalezená řešení (nejlepší se vypíše).
- **BEZ OMEZENÍ**: počítají se všechna řešení, ukládá se prvních `max_ulozit` (výchozí 100); celkový počet je v `found_total`.
- **TIMEOUT X**: výpočet se po X sekundách zastaví (čas se měří od startu běhu); výsledky do té doby nalezené se zpracují stejně jako u `BEZ`.

Volitelné `spravedlive_rozdeleni: true` zapne `build_attempts` (ideální spravedlivé meze → minima a maxima → spravedlivé bez minim → jen maxima) s upozorněním v `Schedule.notes`. Výchozí je `false`, aby se neměnila množina přípustných řešení podle zadání.

## 4.3 Ovládání během generování

| Příkaz | Chování |
|---|---|
| `s` | vypíše stav výpočtu a tabulku pracovních procesů |
| `p` | pauza |
| `o` | pokračování |
| `r` | restart výpočtu se stejným zadáním |
| `x` | přeruší generování a vrátí se do menu `G / N / K` |
| `k` | okamžitě ukončí aplikaci i pracovní procesy |

## 4.4 Typické situace

- **Start:** `python3 main.py ukazka_projektu.json` nebo `python3 main.py` s `data/muj_projekt.json`; bez `G` se nic nepočítá.
- **Načtení dat:** JSON se zkontroluje; při chybě se vypíše `CHYBA: Chyba v JSONu – …` a menu čeká na `N` (znovu načíst) nebo `K`.
- **Prázdná data / ukázka:** když `data/muj_projekt.json` neexistuje, `main.py` použije `ukazka_projektu.json`.
- **Úvazky:** minima a maxima lékařů platí pro plné 7denní týdny; výchozí minimum je 0. Při `spravedlive_rozdeleni: true` se použijí spravedlivé meze a záložní pokusy.
- **Málo směn při fair režimu:** pokud minima nejdou splnit všem, použije se spravedlivé rozdělení bez minim s červeným upozorněním.
- **Žádné řešení:** aplikace vypíše důvod (např. rozpor minima a maxima nebo chybějící lékaře v konkrétní den), vrátí se do menu.
- **Více řešení:** `LIMIT N` / `BEZ` / `TIMEOUT` – v konzoli se vypíše jen nejlepší řešení, další se uloží jako `..._2.html`, `..._3.html` atd.
- **Export a záloha:** nová složka `vystupy/<nazev>_<od>_<do>/` obsahuje zálohu JSONu, HTML nejlepšího řešení, další HTML řešení a při `vystup.ics: true` i `.ics` kalendáře nejlepšího řešení.

---

# 5. Rozhraní, protokoly a závislosti

## 5.1 Jazyk a knihovny

- **Python 3.8+.** Ověřeno na Pythonu 3.13 a 3.14.7.
- **Knihovny třetích stran: žádné.** Aplikace nepoužívá žádné externí služby ani databázi.
- **Standardní knihovna Pythonu** (součást instalace Pythonu; žádné samostatné verze třetích knihoven):

| Modul | Použití |
|---|---|
| `json` | načítání vstupního projektu |
| `datetime` | data, časy, výpočet období |
| `os`, `shutil` | složky, cesty, kopie vstupního JSONu |
| `sys` | argumenty příkazové řádky |
| `time` | měření času a časové limity |
| `queue` | fronta vstupů z vlákna a fronty výsledků |
| `threading` | vstupní vlákno |
| `multiprocessing` | pracovní procesy, fronty, události, sdílená hodnota |
| `webbrowser` | automatické otevření HTML po exportu |
| `unittest` | automatické testy |

## 5.2 Vstupní a výstupní formáty

- **Vstup:** JSON soubor (UTF-8), struktura popsaná v kapitole 7. Povinné je `obdobi` a `doktori`; ostatní části mají výchozí hodnoty.
- **Výstup:** textová tabulka nejlepšího řešení v konzoli, `vystupy/<nazev>_<od>_<do>/` s HTML, dalšími HTML, zálohou JSONu a volitelně `.ics` (RFC 5545, CRLF).
- **Logy:** textové soubory v `logs/run-…/`.
- **Návratové kódy `main.py`:** `0` úspěšné ukončení (i po `K` nebo po chybě v JSONu, protože aplikace zůstává v menu), `2` chybné použití příkazové řádky (více argumentů).

## 5.3 Interní komunikace

Hlavní proces posílá pracovním procesům úkoly (prefixy hledacího stromu) přes `multiprocessing.Queue`; pracovníci posílají dávky nalezených řešení, stav a chyby zpět. `multiprocessing.Event` slouží pro pauzu a ukončení, `multiprocessing.Value` pro počet volných míst. Žádná síťová komunikace se nepoužívá.

## 5.4 Databáze a síť

Aplikace nepoužívá databázi, server ani síť. Vše běží lokálně na jednom počítači. Zdrojové soubory v `src/`, `test/` a `main.py` mají v hlavičce uvedenou autorku a odkaz na kapitolu 6.2 s rozdělením podílu AI.

## 5.5 Použité konstrukce z výuky

| Téma Moodle | Konkrétní konstrukce v projektu | Kde v kódu |
|---|---|---|
| 1. Basics | proměnné, podmínky, cykly, `range()`, `print()`, formátování `%`, funkce | `main.py`, `input_loader.py`, `project.py` |
| 2. Errors and Exceptions | `try/except`, `raise ValueError(...)`, `SystemExit` | `input_loader.py`, `main.py`, `project.py` |
| 3. Collections | `list`, `tuple`, `set`, `dict`, komprehenze, `sorted`, `min`, `max`, `sum`, `any` | `project.py`, `solver.py`, `validation.py` |
| 4. String processing | `strip`, `split`, `join`, `lower`, `replace`, vlastní převod diakritiky | `configuration.py`, `project.py`, `input_loader.py` |
| 5. OOP | třídy, `__init__`, atributy, metody, `@property` | `project.py`, `configuration.py`, `controller.py`, `solver.py` |
| 6. Closure | vnořené funkce v `search_schedules`, `send_state`, `state_callback` | `solver.py`, `worker.py` |
| 7. Modul, Package | balíček `src/`, importy, `if __name__ == "__main__":`, `sys.argv` | `main.py`, `src/` |
| 8. Dědičnost, Interface | mixiny `Controller(MessageMixin, StatusMixin)` | `controller.py`, `run_messages.py`, `controller_status.py` |
| 9. Coroutine, Generator | generátory `yield`, `combinations` | `solver.py` |
| 10. Lambda | `map(str, ...)` | `project.py` |
| 11. Unit testing | `unittest.TestCase`, `setUp/tearDown`, `assertEqual`, `assertRaises`, `subTest`, 89 testů | `test/` |
| 12. Parallel programming | `multiprocessing.Process`, `Queue`, `Event`, `Value`, `threading.Thread`, `queue.Queue` | `controller.py`, `worker.py`, `main.py` |
| 13. Práce se soubory | `with open(...)`, `json`, `os.path`, `os.mkdir`, `shutil.copy2` | `input_loader.py`, `schedule_export.py`, `log_manager.py` |

**Co projekt záměrně nepoužívá:** regulární výrazy, `itertools`, `collections.deque`, `unicodedata`, `traceback`, `html`, `pathlib`, `tempfile`, `subprocess`, `pickle`, binární soubory, XML, databázi, síť ani asyncio.

---

# 6. Právní a licenční aspekty

## 6.1 Obecné právní a licenční aspekty

- **Autorství a AI:** Projekt zpracovala Anastasiia Liashenko jako školní práci s využitím AI. AI byla použita jako nástroj; nejde o převzatý kód třetí strany. Autorka nese za kód odpovědnost a musí být schopna každou část vysvětlit. Přesné rozdělení je v kapitole 6.2.
- **Převzatý kód:** projekt neobsahuje kód třetích stran ani knihovny třetích stran. Myšlenka `multiprocessing` vychází ze školního tématu 12.
- **Licence standardní knihovny:** standardní knihovna Pythonu je pod licencí PSF; Python není součástí odevzdávaného projektu.
- **Osobní údaje:** aplikace ukládá jen to, co uživatel zadá do JSONu (jméno, příjmení, volitelně telefon, e-mail, kvalifikace). Data se nikam neodesílají; HTML se ukládá lokálně do `vystupy/`.
- **Ochrana souborů:** aplikace zapisuje jen do `logs/` a `vystupy/` v rámci projektu.
- **Odpovědnost:** program je školní ukázka plánování; pravidla jsou modelová a nemusejí odpovídat skutečným předpisům.

## 6.2 Přesné rozdělení: co je dílem AI a co odpovídá schopnostem autorky

Celý výsledný kód prošel AI: AI pomáhala s návrhem architektury, psala a přepisovala kód a sestavovala testy. Autorka zadávala požadavky, rozhodovala o podobě aplikace, ověřovala chování, upravovala texty a dokumentaci a je odpovědná za vysvětlení kódu. Proto žádný soubor nelze označit jako „napsaný zcela bez AI“. Níže je rozděleno, které části přesahují úroveň učiva Moodle (dílem AI), a které části autorka zvládá vysvětlit a mohla by napsat sama.

### A. Části, které jsou dílem AI a přesahují samostatné schopnosti autorky

| Soubor | Konkrétní funkce / metody | Proč je to dílem AI |
|---|---|---|
| `src/solver.py` | celý soubor: `combinations`, `State`, `_rule_groups`, `_prepare_rest`, `_prepare_doctor_rest`, `_prepare_priorities`, `_limit_conflict`, `_limit_reason`, `_count_reason`, `can_work`, `team_ok`, `prepare_candidates`, `_check_add`, `add_team`, `remove_team`, `schedule_is_valid`, `schedule_score`, `search_schedules`, `find_all_schedules`, `day_possible`, `_static_reason`, `no_solution_reason`, `split_tasks` | Backtracking s přírůstkovým počítáním pravidel, prořezáváním větví podle kapacity lékaře, prioritním pořadím kandidátů, statickou kontrolou a dělením stromu na úlohy je algoritmicky náročný a nad úroveň běžných cvičení. |
| `src/worker.py` | `worker_process` (celý soubor) | Pracovní proces s frontami, dávkováním řešení, sdíleným počítadlem a hlášením stavu. |
| `src/controller.py` | `Settings`, `build_settings`, `Run`, `Controller` (řízení procesů, časovač, timeout, zastavení, uzavírání front) | Řízení paralelních procesů, časové limity a bezpečné ukončení. |
| `src/run_messages.py` | `MessageMixin` | Protokol zpráv mezi procesy, kumulativní počítání řešení, reakce na chyby. |
| `src/controller_status.py` | `StatusMixin`, `number_text`, `max_store_text`, `mode_description`, `store_text` | Formátování průběžného stavu běhu. |
| `src/validation.py` | `check_teams`, `diagnose` (celý soubor) | Rozsáhlý validátor všech pravidel a diagnostika chybějících směn. |
| `src/schedule_export.py` | `_html_page`, `write_html`, `_calendar_config`, `run_name`, `_unique_directory`, `export_schedule`, `export_schedules`, `open_in_browser` | HTML stránka s CSS a tiskovým tlačítkem, tabulka hodin, názvy složek a souborů, více řešení, záloha JSONu. |
| `src/output.py` | `write_calendars`, `_ics_event`, `_ics_text_value`, `day_date` | Ruční zápis kalendáře `.ics` podle RFC 5545 – escapování, CRLF, `UID`, plovoucí časy. |
| `src/input_loader.py` | celý soubor (`load_input`, `load_input_file`, `_load_doctor`, `_load_rules`, `_load_mode` a pomocné validace) | Důkladná validace struktury JSONu, režimů a převod na model s českými chybami. |
| `src/project.py` | `Project.build_config`, `week_bounds`, `Project.build_attempts`, `_ids_to_indexes`, `_indexes_to_ids`, `check_schedule` | Mapování pravidel, výpočet spravedlivých mezí a plánování pokusů je složitější logika. |
| `main.py` | `generate_schedule`, `build_configs`, `wait_run`, `save_outputs`, `run_project` | Orchestrace režimů, paralelního běhu, časových limitů, menu a ukládání výsledků. |
| `test/helpers.py`, `test/test_solver.py`, `test/test_parallel.py`, `test/test_validation.py`, `test/test_workload.py`, `test/test_input.py` | scénáře VO1, VT2, VU3, O4V, R5X, testy enginu, validace, úvazků, JSONu a režimů | Testovací scénáře a testy složité logiky byly sestaveny s AI. |

### B. Části na úrovni učiva Moodle, které autorka zvládá vysvětlit a mohla by napsat sama

| Soubor | Konkrétní části | Co to vyžaduje za znalosti |
|---|---|---|
| `src/project.py` | `Doctor`, `Schedule` a jednoduché metody `Project`: `find_doctor`, `doctor_workload_text`, `selected_doctors`, `required_for`, `week_shift_total`, `add_schedule`, `add_result`, `format_date`, `period_text`, `days_text`, `parse_date`, `normalize_range`, `range_days`, `normalize_qualification`, `normalize_qualifications`, `validate_phone`, `validate_email`, `parse_min_hours`, `parse_max_hours` | Třídy a objekty, seznamy, slovníky, množiny, podmínky, cykly, práce s řetězci a datumy, validace s `raise ValueError`. |
| `src/configuration.py` | `normalize_text`, `safe_filename`, `make_dir`, `doctors_text`, slovník `DIACRITICS` | Cykly, slovník, řetězce, bezpečné názvy souborů, rekurze při vytváření složky. |
| `src/log_manager.py` | `Log` (`__init__`, `write_entry`, `close`) | Otevření souboru, zápis řádku, `flush()`, zavření. |
| `src/schedule_export.py` | `schedule_table`, `schedule_hours`, `_export_doctor`, `_date_value`, `_cell_values` (textová tabulka a počty hodin) | Seznamy, cykly, zarovnávání řetězců, podmínky, počítání hodin (směny × 12 h). |
| `src/output.py` | `escape_html`, `format_time` | Řetězcové metody `replace`, formátování času. |
| `main.py` | `main`, `_input_thread`, `_normalize_key`, `_read_command`, `generation_info`, `print_menu`, `load_project` | Smyčka programu, `try/except`, práce se soubory, `sys.argv`, základní vlákno. |
| `test/` | `test_project.py` (validace vstupů, pomocné funkce, model), `test_output.py`, `test_schedule_export.py` | `unittest.TestCase`, `assertEqual`, `assertRaises`, příprava dočasné složky. |

**Zvlášť ke kalendáři `.ics`:** generování kalendářů v `src/output.py` (`write_calendars`, `_ics_event`, `_ics_text_value`, `day_date`) je dílem AI. Ruční zápis RFC 5545 včetně escapování, CRLF, `UID` a plovoucího času není součástí učiva Moodle. Autorka rozumí tomu, že výsledkem je textový soubor `BEGIN:VCALENDAR` … `BEGIN:VEVENT` … `END:VCALENDAR`, který lze importovat do kalendáře, ale kód samotný byl vytvořen AI.

**Doporučení k obhajobě:** u částí z tabulky A je správné říci, že vznikly s AI a autorka jim rozumí na úrovni „co to dělá a proč“; u částí z tabulky B může autorka vysvětlit každý řádek a případně je předvést i bez AI. Dokumentace ani kód netvrdí, že konkrétní soubor napsala autorka zcela sama.

---

# 7. Konfigurace

## 7.1 Obecně

Konfigurace je **JSON soubor** (UTF-8). Výchozí cesta je `data/muj_projekt.json`; když neexistuje, použije se `ukazka_projektu.json`. Jiný soubor lze předat argumentem `python3 main.py cesta.json`. JSON se při běhu nemění.

Obecná pravidla:

- Klíče jsou česky, texty v uvozovkách, čísla bez uvozovek, ano/ne jako `true`/`false`, prázdno jako `null`.
- Neznámý klíč se odmítne (ochrana proti překlepu).
- Chyba obsahuje cestu k poli (např. `doktor 2 (Edik Shiran): …`, `pravidla.pocty 1: …`).
- Telefon a e-mail jsou nepovinné; pokud jsou vyplněné, validují se (`validate_phone`, `validate_email`).
- Kvalifikace jsou **libovolné názvy** (např. `"chirurgie"`, `"urologie"`); při načtení se odstraní přebytečné mezery a převedou na malá písmena.

## 7.2 Formáty hodnot

| Položka | Přijímané hodnoty | Příklady |
|---|---|---|
| Datum | `RRRR-MM-DD`, `D.M.RRRR`, `DD.MM.RRRR`, `D/M/RRRR` | `2027-01-04`, `4.1.2027` |
| Den v týdnu | celé číslo 0–6 (0 = pondělí, 6 = neděle) | `[0, 1, 2, 3, 4]` |
| Směna | `"denni"`, `"nocni"`, případně `"vse"` | `"denni"`, `"vse"` |
| Oblast počtu | `"tyden"` nebo `"celkem"` | `"tyden"` |
| Dny pravidla | `"vse"`, `"vsedni"`, `"vikend"` | `"vsedni"` |
| Minimum hodin | násobek 12 od 0 do 168; výchozí 0; `0` = bez minima | `24`, `36`, `0` |
| Maximum hodin | násobek 12 od 12 do 168, nejméně minimum lékaře, nebo `null` = bez maxima | `24`, `48`, `null` |
| Režim | `LIMIT` + `limit` (1–1 000 000), `BEZ`, `TIMEOUT` + `timeout` (0–86 400 s) | `{"typ":"TIMEOUT","timeout":10}` |
| Telefon | nepovinný; číslice, `+`, mezery, pomlčky, závorky; 6–15 číslic | `"+420 777 123 456"` |
| E-mail | nepovinný; tvar `jmeno@domena.tld` | `"adam@email.cz"` |

## 7.3 Lékaři a dostupnost

- `doktori` je seznam objektů. Povinné je `id` (unikátní kladné celé číslo), `jmeno` a `prijmeni` (dvojice jméno+příjmení musí být v projektu unikátní bez ohledu na diakritiku a velikost písmen).
- `minimum_hodin_tydne` má výchozí **0** (žádné minimum); `maximum_hodin_tydne` je nepovinné (`null` = bez maxima). Maximum nesmí být menší než minimum téhož lékaře. Obojí platí jen pro plné 7denní týdny.
- `dostupnost` má dva seznamy: `denni` a `nocni`. Když klíč `dostupnost` úplně chybí, lékař může všechny dny denní i noční. Když je uvedený, chybějící seznam znamená prázdný; dohromady musí obsahovat alespoň jeden den. Lékař tedy může mít jen denní nebo jen noční směny, ale ne žádnou.
- `volno` je seznam období `{"od": "...", "do": "...", "smena": "vse"/"denni"/"nocni"}`; `do` může být vynecháno (= stejný den jako `od`).
- Při převodu na `Config` se každý zakázaný den (týdenní dostupnost nebo volna) převede na pravidlo `zakaz_smena`.

## 7.4 Pravidla projektu

| Pravidlo v JSONu | Interní pravidlo hledače | Význam |
|---|---|---|
| `obsazeni.vsedni/vikend.denni/nocni` | `shift_counts[day][shift]` | Počet lékařů na směně; všední = pondělí–pátek, víkend = sobota–neděle. `0` = směna se neobsazuje. |
| `max_sluzeb_denne` | `max_denne` | Max. počet služeb jednoho lékaře v jeden den (1–10, výchozí 1). |
| `zakaz_denni_po_nocni` | `po_noci` | Kdo má noční službu v den D, nesmí mít denní službu v den D+1 (výchozí `false`). |
| `pravidla.pocty[]` | `pocet` | `{"doktor": id, "druh": "min"/"max", "pocet": N, "oblast": "tyden"/"celkem", "smena": "vse"/"denni"/"nocni"}`. `tyden` = každý sedmidenní blok od začátku období (včetně posledního neúplného). |
| `pravidla.serie[]` | `serie` | `{"doktor": id, "druh": "max_dni"/"max_noci", "pocet": N}`: nejvýše N po sobě jdoucích dnů se službou / nocí. |
| `pravidla.dvojice[]` | `nesmi_spolu` / `spolu_jen` | `{"doktor1": id, "doktor2": id, "druh": "nesmi_spolu"}` – nesmějí být ve stejné sestavě. `{"druh": "spolu_jen", "dny": "vikend"}` – mohou být spolu jen ve zvolené dny. |
| `pravidla.spolecnici[]` | `spolecnik` | `{"doktor": id, "spolecnici": [id, …]}`: pokud je lékař v sestavě, musí tam být alespoň jeden z uvedených společníků. |
| `pravidla.pozadavky[]` | `requirements` | `{"smena": "denni"/"nocni", "dny": "vse"/"vsedni"/"vikend", "kvalifikace": "<libovolný název>", "minimum": N}`: v sestavě musí být alespoň N lékařů s danou kvalifikací. |
| `pravidla.preference[]` | `preference` | `{"doktor": id, "smena": "denni"/"nocni", "dny": "vse"/"vsedni"/"vikend"}`: měkké pravidlo, za každou službu +1 bod skóre. |
| `minimum_hodin_tydne` lékaře | `pocet` (min, `full_weeks=True`) | Minimum hodin týdně lékaře pro každý plný 7denní týden. |
| `maximum_hodin_tydne` lékaře | `pocet` (max, `full_weeks=True`) | Maximum hodin týdně lékaře pro každý plný 7denní týden. |
| `spravedlive_rozdeleni` | volitelné `fair_bounds` | `true` = při hledání se použijí i pomocné spravedlivé meze a záložní pokusy; výchozí `false` (žádné skryté omezení). |

Pravidla odkazující na nevybrané lékaře se při sestavení `Config` vynechají. Cílové meze spravedlivého rozdělení (`fair_bounds`) jsou dočasná pravidla jen v režimu `spravedlive_rozdeleni: true`.

## 7.5 Nastavení generování a režimy

| Nastavení | Klíč v JSONu | Hodnoty / výchozí |
|---|---|---|
| Začátek a počet dní | `obdobi.od`, `obdobi.dni` | datum; 1–366 dní |
| Vybraní lékaři | `vybrani_doktori` | `"vse"` nebo seznam ID; výchozí všichni |
| Počet procesů | `procesy` | 1–128; výchozí 2 |
| Režim | `rezim` | `{"typ": "LIMIT", "limit": 1}` výchozí; dále `BEZ` nebo `TIMEOUT` s `timeout` |
| Spravedlivé rozdělení | `spravedlive_rozdeleni` | `false` / `true`; výchozí `false` |
| Limit ukládání | `max_ulozit` | 1–100 000; výchozí 100 pro `BEZ`/`TIMEOUT`; pro `LIMIT` se ukládají všechna nalezená (N) |
| Export kalendářů | `vystup.ics` | `false` / `true`; výchozí `false` |
| Otevřít HTML | `vystup.otevrit_html` | `true` / `false`; výchozí `true` |

**Týdenní úvazek:** minimum a maximum lékaře platí jen pro plné 7denní týdny od začátku období (`day_count // 7`). Když období nemá plný týden, úvazek se nepoužije; zbylé dny po posledním plném týdnu se řídí jen ostatními pravidly a v reportu jsou ve sloupci „Zbylé dny“.

**Volitelné spravedlivé rozdělení (`spravedlive_rozdeleni: true`):** pro každý plný týden se spočítá celkový počet směn `S` a cílové meze z `week_bounds(S, min_shifts, caps)`: minima → spravedlivě do maxim → zbytek lékařům bez maxima. `Project.build_attempts` připraví pokusy: ideální spravedlivé meze → jen minima a maxima → spravedlivé bez minim → jen maxima. Záložní pokusy nesou poznámku; první pokus má limit 3 s, záložní 8 s aktivního času. Ve výchozím režimu (`false`) se hledá pouze podle skutečných pravidel projektu a žádné skryté meze se nepřidávají.

**Režimy:**

- `LIMIT N`: hledání skončí po N různých řešeních; všechna se uloží, vypíše se nejlepší.
- `BEZ`: hledá všechna řešení; celkový počet je v `found_total`, ukládá se maximálně `max_ulozit` řešení (výchozí 100).
- `TIMEOUT X`: hledá maximálně X sekund (čas se měří od startu běhu); výsledky se zpracují jako u `BEZ`.

## 7.6 Ukázka vstupního JSONu

Kompletní ukázka je v souboru `ukazka_projektu.json` v kořeni projektu. Začátek:

```json
{
  "nazev": "Moje nemocnice",
  "obdobi": { "od": "2027-01-04", "dni": 7 },
  "vybrani_doktori": "vse",
  "vystup": { "ics": false, "otevrit_html": true },
  "procesy": 2,
  "rezim": { "typ": "LIMIT", "limit": 1 },
  "spravedlive_rozdeleni": false,
  "max_ulozit": 100,
  "obsazeni": {
    "vsedni": { "denni": 1, "nocni": 1 },
    "vikend": { "denni": 1, "nocni": 1 }
  },
  "max_sluzeb_denne": 1,
  "zakaz_denni_po_nocni": false,
  "doktori": [
    {
      "id": 1, "jmeno": "Adam", "prijmeni": "Novák",
      "telefon": "777 123 456", "email": "adam@email.cz",
      "kvalifikace": ["chirurgie"],
      "minimum_hodin_tydne": 24, "maximum_hodin_tydne": 48,
      "dostupnost": {
        "denni": [0, 1, 2, 3, 4, 5, 6],
        "nocni": [0, 1, 2, 3, 4, 5, 6]
      },
      "volno": []
    }
  ],
  "pravidla": {
    "pocty": [
      { "doktor": 1, "druh": "max", "pocet": 4, "oblast": "tyden", "smena": "vse" }
    ],
    "serie": [],
    "dvojice": [],
    "spolecnici": [],
    "pozadavky": [],
    "preference": []
  }
}
```

---

# 8. Instalace, spuštění a návod k použití

## 8.1 Požadavky a instalace

- **Python 3.8+**, žádné `pip install`, žádné virtuální prostředí, databáze ani server.
- Projekt se získá stažením ZIPu z GitHubu nebo `git clone https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici.git`.
- Kontrola Pythonu: `py -3 --version` (Windows) nebo `python3 --version` (macOS/Linux).

## 8.2 Spuštění bez vývojového prostředí

**Windows:** `bin\run.bat` (dvojklikem nebo z příkazové řádky); skript najde `py -3` nebo `python` a spustí `main.py`. Ručně: `py -3 main.py [soubor.json]`.

**macOS/Linux:** `bin/run.sh` nebo `python3 main.py [soubor.json]`.

**PyCharm:** otevři celou složku projektu, spusť `main.py` (pravé tlačítko → Run 'main') nebo připravenou konfiguraci **Spustit aplikaci**. Pro paralelní procesy je potřeba spouštět celý soubor, ne řádky v Python Console.

## 8.3 První kroky

1. Uprav `data/muj_projekt.json` (nebo použij `ukazka_projektu.json`).
2. V JSONu nastav období, lékaře, dostupnost, úvazky, obsazení, pravidla a případně režim.
3. Spusť `python3 main.py` (výchozí `data/muj_projekt.json`) nebo `python3 main.py ukazka_projektu.json`.
4. V menu zvol `G` pro spuštění výpočtu (bez `G` se nic nepočítá).
5. Zkontroluj výpis nejlepšího řešení a HTML v prohlížeči; soubory jsou v nové složce `vystupy/<nazev>_<od>_<do>/`.
6. Po úpravě JSONu můžeš v menu zvolit `N` pro znovu načtení a `G` pro nový výpočet; `K` ukončí aplikaci.

## 8.4 Přehled příkazů

| Kde | Příkaz | Význam |
|---|---|---|
| Menu aplikace | `G` | spustit generování podle načteného JSONu |
| Menu aplikace | `N` | znovu načíst JSON soubor (po úpravě) |
| Menu aplikace | `K` | konec aplikace |
| Během generování | `s` | stav výpočtu a tabulka procesů |
| Během generování | `p` | pauza |
| Během generování | `o` | pokračuj |
| Během generování | `r` | restart výpočtu |
| Během generování | `x` | přerušit generování a vrátit se do menu |
| Během generování | `k` | okamžitě ukončit celou aplikaci |

## 8.5 Výstupy a PDF

Každé spuštění generování vytvoří **novou složku** v `vystupy/`. Název složky i souborů vychází z názvu projektu a období:

```text
vystupy/
  Moje_nemocnice_2027-01-04_2027-01-10/
    Moje_nemocnice_2027-01-04_2027-01-10.json
    Moje_nemocnice_2027-01-04_2027-01-10.html
    Moje_nemocnice_2027-01-04_2027-01-10_2.html
    Moje_nemocnice_2027-01-04_2027-01-10_Jan_Zabal.ics
    ...
```

Pravidla názvů (`safe_filename`, `run_name`):

- mezery se nahradí `_`, diakritika se převede na ASCII (`Novák` → `Novak`),
- období má tvar `RRRR-MM-DD_RRRR-MM-DD` (začátek_konec),
- když stejná složka už existuje, použije se `..._2`, `..._3` atd.; starší výstupy se nikdy nepřepíšou.

Obsah složky:

- `<nazev>_<od>_<do>.json` – přesná kopie vstupního JSONu (záloha pro pozdější dohledání i opakované spuštění).
- `<nazev>_<od>_<do>.html` – nejlepší řešení: hlavička, tabulka po dnech s kontakty, tabulka **Počet hodin** (minimum/maximum každého lékaře, týdny, zbylé dny, denní/noční celkem, celkem; pod minimem / nad maximem červeně), tlačítko **Vytisknout / uložit jako PDF**, upozornění.
- `<nazev>_<od>_<do>_2.html`, `..._3.html`, … – další uložená řešení (seřazená podle skóre preference).
- `<nazev>_<od>_<do>_<Jmeno>_<Prijmeni>.ics` – jen při `vystup.ics: true`; kalendáře nejlepšího řešení; denní služba 07:00–19:00, noční 19:00–07:00 následujícího dne.

CSV se neexportuje. **PDF:** HTML se otevře v prohlížeči, klikni na „Vytisknout / uložit jako PDF“ a zvol Uložit jako PDF.

## 8.6 Logy

- `logs/run-<RRRRMMDD>-<HHMMSS>[-<pořadí>]/main.log` a `worker-N.log`.
- Každý řádek se ihned ukládá na disk metodou `flush()`.
- Po skončení běhu končí `main.log` událostí `KONEC`.

## 8.7 Dvě instance

Lze spustit dvě instance programu najednou (např. s různými JSON soubory); každá má vlastní složku logů a exporty. Instance spolu nekomunikují.

---

# 9. Chybové stavy a jejich řešení

Aplikace používá české texty. Chyby v JSONu se vypisují jako `CHYBA: …`; při interaktivním menu aplikace zůstane běžet a čeká na `N` (znovu načíst JSON) nebo `K`.

| Situace | Chování aplikace | Řešení |
|---|---|---|
| Chybějící soubor | `CHYBA: Soubor projektu '…' neexistuje. Vytvoř ho podle vzoru ukazka_projektu.json…` | Zkopírovat `ukazka_projektu.json` jako `data/muj_projekt.json` nebo zadat správnou cestu. |
| Poškozený JSON | `CHYBA: Soubor projektu '…' se nepodařilo načíst: …` | Opravit syntaxi JSONu (čárky, uvozovky, závorky), pak `N`. |
| Neznámý klíč | `Chyba v JSONu – …: neznámý klíč '…'` | Opravit překlep v názvu klíče. |
| Chybějící povinné pole | `chybí '…'` / `chybí část 'obdobi'` | Doplnit pole podle kapitoly 7. |
| Neplatné datum / číslo / boolean | `musí to být celé číslo` / `musí být true nebo false` / `Neplatné datum…` | Opravit hodnotu a typ. |
| Duplicitní ID nebo jméno lékaře | `id … už používá jiný lékař` / `lékař '…' už v projektu je` | Změnit ID nebo jméno. |
| Neplatný telefon / e-mail | `Neplatný telefon…` / `Neplatný e-mail…` | Opravit kontakt, nebo pole vynechat. |
| Prázdná kvalifikace | `Kvalifikace nesmí být prázdná.` | Zadát neprázdný název nebo kvalifikace vynechat. |
| Minimum/maximum hodin | `Minimum hodin týdně musí být násobek 12…` / `Maximum lékaře (12 h/týden) je menší než jeho minimum (24 h/týden).` | Zadávat násobky 12; maximum ≥ minimum lékaře. |
| Prázdná dostupnost | `musí mít alespoň jeden den pro denní nebo noční směnu` | Přidat alespoň jeden den. |
| Neplatný režim | `rezim.typ: povolené hodnoty jsou: bez, limit, timeout.` / `rezim.timeout: musí to být kladné číslo…` | Opravit `rezim` podle kapitoly 7.5. |
| Pravidlo odkazuje na neexistujícího lékaře | `pravidla.…: lékař s id … neexistuje` | Opravit ID nebo přidat lékaře. |
| Součet maxim nestačí na směny | `Rozpis nejde sestavit: v plném týdnu je potřeba … směn …, ale součet maxim všech lékařů je jen …` | Zvýšit `maximum_hodin_tydne` nebo snížit `obsazeni`. |
| Minimum nejde splnit všem (fair režim) | Aplikace zkusí spravedlivé rozdělení bez minim, uloží rozpis s poznámkou `notes` (červené upozornění) a validace doplní konkrétní lékaře pod minimem; rozpis je „s upozorněními“. | Snížit minimum lékaře, upravit dostupnost/pravidla nebo přidat lékaře. |
| Rozpor minima a maxima / minima s pravidlem | Statická kontrola vypíše např. `Lékař Edik Shiran musí v 1. týdnu (od 04.01.2027) mít alespoň 3 směny, ale jeho maximum dovoluje nejvýše 2 směny.` | Snížit minimum lékaře, zvýšit jeho maximum nebo upravit `pravidla.pocty`. |
| Týdenní minimum nelze vůbec splnit | `Lékař Jan Zabal může v 5. týdnu (od 01.02.2027) odpracovat nejvýše 1 směnu, ale pravidlo vyžaduje alespoň 2 (denní směny).` | Upravit pravidlo, minimum lékaře, dostupnost nebo zvolit delší období. |
| Žádný úplný rozpis | `Žádný úplný rozpis se nepodařilo najít ani se spravedlivým rozdělením.` + důvod nebo diagnostika konkrétních dnů/směn | Upravit dostupnost, pravidla, úvazky nebo přidat lékaře. |
| Časový limit pokusu (fair režim) | `Časový limit pro tento způsob rozdělení vypršel – zkouším další možnost…` | Zkusit znovu nebo upravit pravidla. |
| `TIMEOUT X` vyprší | Výpočet se zastaví, zpracují se dosud nalezená řešení; v logu je `TIMEOUT`. | Zvýšit `rezim.timeout` nebo `procesy`. |
| Chyba zápisu exportu | `CHYBA: …` (`OSError`) | Zkontrolovat práva a složku `vystupy/`. |

---

# 10. Ověření, testování a validace

## 10.1 Způsob ověření

- Automatické testy `unittest` v `test/`.
- Živé spuštění `main.py` na `ukazka_projektu.json` a na datech převedených do nového JSONu (menu `G`, `N`, `K`, režimy, záloha JSONu, další řešení).

## 10.2 Automatické testy

Spuštění:

```text
bin\test.bat                       (Windows)
bin/test.sh                        (macOS/Linux)
python -m unittest discover -s test -t . -v
```

| Soubor | Co ověřuje |
|---|---|
| `test/helpers.py` | Dočasná složka, čekání na doběhnutí běhu, scénáře VO1, VT2, VU3, O4V, R5X přes `Project`. |
| `test/test_input.py` | Načtení a mapování JSONu, výchozí hodnoty (minimum 0, zákaz po noční false), režimy `LIMIT`/`BEZ`/`TIMEOUT`, libovolné kvalifikace, přes 30 chybových případů JSONu, chybějící/poškozený soubor, platnost `ukazka_projektu.json`, `safe_filename`, menu `G/N/K`, čekání na `G`, načtení `N`, režim `LIMIT 3` a `BEZ` (vypíše se jen nejlepší, ostatní se uloží), záloha JSONu, chybný JSON a použití příkazové řádky. |
| `test/test_project.py` | Pomocné funkce, lékaři, dostupnost a volna, převod na `Config`, výběr podmnožiny, generování a validace, diagnostika. |
| `test/test_workload.py` | Týdenní úvazky: `week_bounds` (individuální minima, maxima), validace min/max, spravedlivé generování, fallback při málo směnách, nulová minima, příliš malý součet maxim, úvazek jen pro plné týdny, statický důvod pro nesplnitelné minimum a rozpor min/max, rychlé hledání pro 7 lékařů. |
| `test/test_validation.py` | Detailní validátor: chybějící/přebývající/duplicitní lékař, `max_denne`, zákaz dne, kvalifikace, dvojice, společník, počty, série, diagnostika. |
| `test/test_schedule_export.py` | Textová tabulka, výpočet hodin, HTML s tlačítkem PDF a tabulkou po týdnech, export jen HTML, `.ics` (UID, CRLF, názvy s projektem a obdobím), escapování, záloha JSONu, suffix `_2` při opakování, žádné CSV. |
| `test/test_solver.py` | Hledač na scénářích VO1, R5X, VU3, O4V, VT2, dělení úloh, validace pravidel, preference, bez duplicit. |
| `test/test_output.py` | Formát času a generování `.ics` kalendářů. |
| `test/test_parallel.py` | Skutečné procesy: VO1, R5X, VU3, O4V, TIMEOUT, pauza/pokračování/restart, VT2 přesný počet 4 066 278, logy. |

**Výsledek posledního spuštění (autorčin Mac):**

- Python 3.13: `Ran 89 tests ... OK`, přibližně 14 s.
- Python 3.14.7 ve `.venv` PyCharmu: `Ran 89 tests ... OK`, přibližně 17 s.

## 10.3 Scénáře ze zadání

| Scénář | Režim / procesy | Nalezeno | Uloženo | Ověření |
|---|---|---|---|---|
| VO1 | BEZ / 2 | 4 | 4 | validní, unikátní |
| VT2 | BEZ / 4, `max_store=100` | **4 066 278** | 100 | validní, unikátní |
| VU3 | LIMIT 10 / 4 | 10 | 10 | validní, unikátní |
| O4V | LIMIT 1 / 4 | 1 | 1 | validní, 28denní |
| R5X | BEZ / 2 | 0 | 0 | okamžitě s vysvětlením pro pátek |

## 10.4 Ověření aplikace

- **`ukazka_projektu.json`:** 3 lékaři, 7 dní, 14 směn → nalezen platný rozpis (4/5/5 směn, tj. 48/60/60 h), HTML i `.ics` se vytvoří; výstup v `vystupy/Moje_nemocnice_2027-01-04_2027-01-10/` se zálohou JSONu.
- **Režim LIMIT 3 / BEZ na VO1:** nalezena 3 / 4 řešení, v konzoli vypsáno jen nejlepší, ostatní uloženy jako `_2.html`, `_3.html` atd.
- **Menu:** po startu se nic nepočítá; `G` spustí výpočet, `N` znovu načte JSON, `K` ukončí aplikaci; `x` během běhu se vrátí do menu.
- **Chybný JSON:** vypíše `CHYBA: Chyba v JSONu – …`, aplikace zůstane v menu a čeká na opravu a `N`.
- **Bez řešení:** vypíše důvod a seznam chybějících směn, rozpis nevytvoří a vrátí se do menu.

## 10.5 Ruční zkušební protokol

1. Spustit `bin\run.bat` (nebo `python3 main.py ukazka_projektu.json`).
2. Ověřit, že se nic nepočítá a zobrazí se menu `G/N/K`.
3. Stisknout `G`, ověřit výpis období, lékařů, obsazení, úvazků, režimu a průběh generování.
4. Ověřit novou složku v `vystupy/Moje_nemocnice_2027-01-04_2027-01-10/` – HTML, zálohu JSONu a otevření HTML; vyzkoušet tlačítko „Vytisknout / uložit jako PDF“.
5. V JSONu přepnout `"ics": true` a `"rezim": {"typ": "BEZ"}`, stisknout `N` a `G`; ověřit další HTML soubory a `.ics` s názvem projektu a období.
6. Upravit JSON (neplatné datum, maximum menší než minimum, neznámý klíč), stisknout `N` a ověřit českou chybu; opravit a pokračovat.
7. Během delšího běhu vyzkoušet `s`, `p`, `o`, `r`, `x`, `k`.
8. Zkontrolovat `logs/run-…/main.log` a `worker-N.log`.

## 10.6 Argument správnosti a úplnosti

- **Žádné duplicity:** kombinační výběr bez permutací, disjunktní prefixy, každý úkol zpracuje právě jeden proces.
- **Úplnost:** každý přípustný rozpis má jednoznačnou posloupnost sestav; prefixy pokrývají celý strom. V režimu `spravedlive_rozdeleni: false` se nepřidávají žádná skrytá omezení.
- **Platnost:** kandidáti splňují statická pravidla, každé přidání směny dynamická pravidla; validátor kontroluje celý rozpis včetně úvazků.
- **Spravedlivé rozdělení (volitelné):** `week_bounds` najde nejvyšší hladinu `L` takovou, že součet `max(m_i, min(cap_i, L)) ≤ S`; lékaři s maximem ≤ L dostanou maximum, lékaři s minimem > L dostanou minimum, ostatní rozmezí `(L, L+1)`.
- **Statická kontrola:** `_count_reason` ověří kapacitu lékařů podle dostupnosti, `_limit_reason` ověří rozpor minima a maxima. Hledání se pak vůbec nespustí.

---

# 11. Známá omezení, přehled verzí a otevřené problémy

## 11.1 Přehled verzí

| Verze | Datum | Popis |
|---|---|---|
| 1.0 | 15. 12. 2026 | Základní konzolová aplikace s menu, lékaři, dostupností, pravidly a paralelním hledáním. |
| 1.1 | 1. 1. 2027 | Týdenní úvazky, spravedlivé rozdělení, HTML/PDF a `.ics` export, logy, zálohy. |
| 2.0 | 1. 1. 2027 | Zjednodušení: JSON vstup, malé menu `G/N/K`, režimy `LIMIT`/`BEZ`/`TIMEOUT`, libovolné kvalifikace, pojmenované výstupy, uložení dalších řešení a záloha JSONu. |

## 11.2 Známá omezení a otevřené problémy

1. **Pevné typy směn:** pouze `DENNI` a `NOCNI` (12 h); minimum i maximum musí být násobek 12.
2. **Pevné časy v kalendáři:** denní 07:00–19:00, noční 19:00–07:00.
3. **PDF přes prohlížeč:** aplikace negeneruje PDF přímo; HTML obsahuje tlačítko pro tisk/uložení jako PDF.
4. **Týdny jsou bloky od začátku období:** pravidla `tyden` počítají sedmidenní bloky od prvního dne rozpisu (včetně posledního neúplného), úvazek se počítá jen pro plné 7denní týdny.
5. **Ruční úprava není součástí této verze:** rozpis se po vygenerování jen vypíše a exportuje; změny se dělají úpravou JSONu a novým spuštěním (`N`, `G`).
6. **Obsazení jen všední/víkend:** JSON neumožňuje odlišné obsazení pro jednotlivé dny v týdnu; všechny ukázky ze zadání toto rozdělení používají.
7. **Jeden výpočet na spuštění `G`:** aplikace vždy vytvoří novou složku v `vystupy/`; starší se nepřepisují.
8. **Režim `BEZ` u milionů řešení:** ukládá se jen `max_ulozit` řešení (výchozí 100), celkový počet se počítá dál; samotné ukládání všech miliard by nebylo možné.
9. **Kalendáře `.ics` jen pro nejlepší řešení:** další řešení se ukládají jako HTML soubory.
10. **Bez databáze a sítě:** vše je lokální.
11. **Windows nebyl při vývoji fyzicky k dispozici:** ověřeno na macOS (Python 3.13 a 3.14.7); `bin\run.bat` je připraven pro Windows a před odevzdáním je vhodné ho ověřit na školním PC.
12. **JSON se při běhu nepřepisuje:** aplikace data pouze čte; uživatelské změny se dělají ručně v JSONu a načtou se přes `N`.

## 11.3 Nápady na rozšíření

- Více typů směn a konfigurovatelné časy.
- Vážené preference a výběr nejlepšího rozpisu podle skóre.
- Odlišné obsazení pro jednotlivé dny v týdnu.
- Přímé generování PDF.

---

# 12. Kontrola požadavků na dokumentaci

| Požadavek | Kde je splněn |
|---|---|
| Název, autor, kontakt, datum, škola | Kapitola 1, hlavička, README |
| Specifikace požadavků, use cases | Kapitola 2 |
| Architektura, UML diagramy | Kapitola 3 |
| Popis běhu, sekvenční diagramy | Kapitola 4 |
| Rozhraní, protokoly, závislosti, knihovny | Kapitola 5 (žádné knihovny třetích stran, standardní knihovna Pythonu 3.8+, žádné externí služby) |
| Právní a licenční aspekty, AI vs. autorka | Kapitola 6 |
| Konfigurace, formáty, JSON schéma | Kapitola 7 + `ukazka_projektu.json` |
| Instalace, spuštění, návod | Kapitola 8 + README |
| Chybové stavy, návratové kódy | Kapitola 9 + 5.2 |
| Ověření, testování, výsledky | Kapitola 10 + `test/` |
| Přehled verzí a známých chyb | Kapitola 11 |
| Databáze, síť, externí služby | Nepoužívá se; kapitoly 5.4 a 11 |
| Import/export formátů | Kapitoly 5.2, 7.6, 8.5 |

---

# 13. Použité zdroje

- **Zadání projektu:** Moodle SPŠE Ječná, kurz PV C4abc 2026/2027 – stránka „I. Plánování směn v malé nemocnici“ (<https://moodle.spsejecna.cz/mod/page/view.php?id=20328>), pravidla projektu „Jak zpracovat programátorský projekt nebo jeho část?“, „Jak zpracovat dokumentaci?“, „Co a jak se bude hodnotit?“ a „Jaké platí povinnosti a jaká jsou omezení?“.
- **Výuková témata PV (Moodle, kurz PV C4abc 2026/2027, <https://moodle.spsejecna.cz/course/view.php?id=314>):** základy, výjimky, kolekce, řetězce, OOP, closure, moduly, dědičnost, generátory, `unittest`, paralelní programování, práce se soubory.
- **Dokumentace standardní knihovny Pythonu:** `json`, `datetime`, `multiprocessing`, `threading`, `queue`, `webbrowser`, `unittest`.
- **AI:** projekt byl vypracován s využitím AI; rozdělení je popsáno v kapitole 6.2. Kalendář `.ics` byl vytvořen AI podle RFC 5545.
