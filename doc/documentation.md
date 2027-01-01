# Plánování služeb lékařů v malé nemocnici

**Dokumentace školního programátorského projektu (interaktivní aplikace)**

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

Projekt vytvořila Anastasiia Liashenko s využitím AI; přesné rozdělení, které části kódu jsou dílem AI a které odpovídají úrovni a schopnostem autorky, je v kapitole 6.2. Projekt nepoužívá knihovny třetích stran ani převzatý kód třetích stran. Všechny použité konstrukce jazyka Python odpovídají probraným tématům PV – jejich přehled je v kapitole 5.5; zdroje a informace o AI jsou v kapitolách 6 a 13. Před odevzdáním musí být autorka schopna každou část kódu vysvětlit (pravidlo kurzu).

> **Poznámka:** Aplikace je plně interaktivní. Po spuštění je **prázdná** – neobsahuje žádné předvyplněné lékaře, rozpisy ani ukázková data. Uživatel si sám vytváří lékaře (jméno, příjmení, **telefon a e-mail zvlášť**, kvalifikace z číselného katalogu, minimum a nepovinné maximum hodin týdně), jejich dostupnost (výběr dnů, které lékař může pracovat), pravidla a rozpisy. Ukázkové situace ze zadání (VO1, VT2, VU3, O4V, R5X) jsou použity **pouze v testech** – sestavují se v `test/helpers.py` pomocí třídy `Project`, nikoli v aplikaci.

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
11. [Známá omezení a otevřené problémy](#11-známá-omezení-a-otevřené-problémy)
12. [Kontrola požadavků na dokumentaci](#12-kontrola-požadavků-na-dokumentaci)
13. [Použité zdroje](#13-použité-zdroje)

---

# 1. Základní údaje

- **Název:** Plánování služeb lékařů v malé nemocnici
- **Autorka:** Anastasiia Liashenko
- **Kontaktní údaje:** GitHub [nastiiimici](https://github.com/nastiiimici); repozitář <https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici>
- **Datum vypracování:** 15. 12. 2026 – 1. 1. 2027
- **Název školy:** Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30
- **Informace o charakteru práce:** školní programátorský projekt; aplikace je odevzdávána jako samostatný program spustitelný bez vývojového prostředí.
- **Licence:** vlastní kód autorky určený pro školní účely (kapitola 6).

---

# 2. Specifikace požadavků

## 2.1 Cíl a rozsah

Cílem je vytvořit univerzální **interaktivní konzolovou aplikaci**, ve které si uživatel sám vytvoří lékaře, nastaví jejich dostupnost a pravidla a nechá vygenerovat rozpis denních a nočních (dvanáctihodinových) služeb. Rozpis lze ručně upravit, zobrazit a exportovat do HTML (tisk/PDF), případně i do kalendářů `.ics`.

Aplikace musí:

- být **prázdná při startu** – žádná předvyplněná data, žádné ukázkové scenáře v aplikaci,
- umožnit vytváření, úpravu a mazání lékařů včetně jména, příjmení, **telefonu a e-mailu zvlášť** (žádný Instagram) a kvalifikací vybíraných **jen čísly z pevného katalogu**,
- umožnit **vybrat dny a směny, které lékař může pracovat** (nový lékař může ze začátku všechny dny – denní i noční; lze omezit jen denní nebo jen noční směnu, ale **neumožnit lékaře, který nemůže nikdy pracovat** – prázdný výběr), a zadat konkrétní volna/dovolené,
- podporovat **týdenní úvazky u každého lékaře zvlášť**: minimum hodin týdně (výchozí 24 h, 0 = bez minima) a nepovinné maximum hodin týdně; v každém plném 7denním týdnu nejdřív naplnit minima, pak směny spravedlivě rozdělit do maxim a zbytek dát lékařům bez maxima,
- umět rozpisy na příští týden, další dva týdny, příští měsíc nebo vlastní období,
- nechat uživatele vybrat, kteří lékaři mají být v rozpisu,
- používat **skutečné fyzicky paralelní zpracování** (více souběžně počítajících procesů),
- podporovat režimy BEZ OMEZENÍ, LIMIT N a TIMEOUT X,
- zůstat interaktivně ovladatelná během výpočtu (stav, pauza, pokračování, restart, přerušení, ukončení),
- pokud úplný rozpis neexistuje, **vypočítat a vypsat, na kterých dnech a směnách lékaři chybí**,
- umět rozpis **ručně editovat** (přidat / odebrat / vyměnit lékaře na směně) a upozornit na porušená pravidla a chybějící lékaře,
- exportovat rozpis do HTML s tiskem/uložením jako PDF, a to buď jen HTML přehled, nebo HTML přehled společně s `.ics` kalendáři pro lékaře,
- ukládat vytvořená data (projekty) a průběh výpočtu (logy).

## 2.2 Funkční požadavky

| ID | Požadavek | Jak je splněn |
|---|---|---|
| FR1 | Prázdný start bez předvyplněných dat | `App.__init__` načte jen existující uživatelský `data/project.json`; pokud není, je projekt prázdný. Ve složce `data/` nejsou žádné ukázkové soubory. |
| FR2 | Vytvoření, úprava, výpis a mazání lékařů | Menu `L`: jméno, příjmení, **telefon** a **e-mail** (dva samostatné povinné údaje, validované; žádný Instagram), kvalifikace pouze **čísly z číselného katalogu** (1 chirurgie, 2 intenzivní medicína, 3 anesteziologie, …), **minimum hodin týdně** (u nového lékaře výchozí 24 h, násobek 12, 0 = bez minima) a nepovinné **maximum hodin týdně** (násobek 12, prázdné = bez maxima). **Nový lékař může pracovat všechny dny – denní i noční směny**; hned po přidání se aplikace zeptá `Chceš upravit dny, které může pracovat? [a/N]:` (výchozí ne). Duplicitní jméno je odmítnuto; lékaře používaného v rozpisu nelze smazat. Při úpravě lékaře (`L → U`) se zobrazí **číslované menu polí**: `1` jméno, `2` příjmení, `3` telefon, `4` e-mail, `5` kvalifikace, `6` minimum, `7` maximum, `8` dostupnost, `Z` zpět; mění se jen zvolené pole a každá změna se hned uloží (`-` u maxima = bez maxima). |
| FR3 | Výběr dnů a směn, které lékař může pracovat | Menu `D → U` (i po přidání lékaře nebo v rámci `L → U`): seznam 14 položek – čísla 1–7 = denní směna (pondělí–neděle), 8–14 = noční směna. Uživatel zadá čísla (případně rozsahy) dnů, které lékař **může** pracovat – např. `1,2,3,8,9` znamená denní po–st a noční po–út; nic se nepřepíná, zadaný výběr nahradí předchozí dostupnost. `Enter` = ponechat současnou dostupnost, `Z` = zrušit. Lze vybrat jen denní nebo jen noční směnu, ale **ne prázdný výběr** – lékař musí mít alespoň jeden den alespoň na jedné směně. |
| FR4 | Volno / dovolená na konkrétní dny | Menu `D → V`, `D → S`: období od–do, volitelně jen denní nebo noční směna. |
| FR5 | Pravidla projektu | Menu `P`: obsazení směn (všední/víkend, denní/noční), max. služeb na den, zákaz denní po noční, počty služeb (min/max, týden/celkem, typ), série dnů/nocí, dvojice, společníci, požadavky na kvalifikaci (výběr číslem z katalogu), preference, počet procesů. Minimum a maximum hodin týdně jsou u každého lékaře zvlášť (`L → P` / `L → U`), v menu `P` žádná společná položka úvazku není. |
| FR6 | Volba období rozpisu | Menu `R → N`: příští týden (7 dní), další 2 týdny (14 dní), příští měsíc (celý kalendářní měsíc), vlastní období (začátek + 1–366 dní). |
| FR7 | Volba lékařů v rozpisu | Po výběru období se zobrazí seznam lékařů; Enter = všichni, jinak čísla / rozsahy (např. `1,3-5`). |
| FR8 | Paralelní generování | `N` pracovních procesů `multiprocessing.Process`; výchozí počet jsou 2 procesy a lze ho změnit v `P → P`. |
| FR9 | Automatické hledání bez volby technologie | Po potvrzení `R → N` aplikace sama hledá první platný rozpis (LIMIT 1); uživatel se neptá na režim ani technologii. Režimy LIMIT N / BEZ OMEZENÍ / TIMEOUT zůstávají jen jako vnitřní možnost enginu a testů. |
| FR10 | Ovládání během generování | Krátké příkazy: `s` stav, `p` pauza, `o` pokračuj, `r` restart, `x` přerušit a vrátit se do menu, `k` ukončit celou aplikaci. |
| FR11 | Diagnostika chybějících směn | Když není nalezen úplný rozpis, `med_diagnose` vypíše konkrétní den, směnu, počet chybějících lékařů, dostupné lékaře a důvod (nedostupnost, kvalifikace, max. 1 služba/den…). |
| FR12 | Ruční úprava rozpisu | Menu `R → U`: přidat / odebrat / vyměnit lékaře na zvoleném dni a směně; po úpravě se okamžitě zobrazí upozornění a uživatel může změnu potvrdit nebo zrušit. |
| FR13 | Zobrazení výsledku | `R → V`: tabulka po dnech (datum, den v týdnu, denní a noční služba), stav, skóre preferencí, upozornění a přehled **počtu hodin** jednotlivých lékařů (celkem, po týdnech, minimum/maximum týdně; u pod-minima značka `[POD MINIMEM]`). Chybějící lékaři jsou označeni `CHYBÍ`. |
| FR14 | Export a PDF | `R → E`: nejdřív se zvolí `[H]` jen HTML přehled, nebo `[K]` HTML přehled + kalendáře `.ics` pro každého lékaře. HTML obsahuje tlačítko „Vytisknout / uložit jako PDF“ (tiskový dialog prohlížeče) a tabulku **Počet hodin** (minimum/maximum týdně, 1. týden, 2. týden, …, zbylé dny, denní/noční celkem, celkem; 1 směna = 12 h, pod minimem / nad maximem červeně) a po exportu se automaticky otevře v prohlížeči. CSV se neexportuje. |
| FR15 | Ukládání více projektů | Automatické ukládání do `data/project.json`, menu `S`: přejmenovat, uložit jako, načíst jiný, vytvořit nový prázdný projekt. |
| FR16 | Logování průběhu | Hlavní log + log každého pracovního procesu v `logs/run-…/`; každý zápis se ihned ukládá na disk metodou `flush()`. |
| FR17 | Něco navíc | Export `.ics` kalendářů, tlačítko tisk/PDF v HTML, automatické otevření HTML v prohlížeči, diagnostika konkrétních chybějících směn a přehled hodin po týdnech. |
| FR18 | Ošetření chybových stavů | Kontrola vstupů (telefon, e-mail, čísla z katalogu, dny v týdnu, alespoň jedna směna s nějakou dostupností), srozumitelné české chyby, varování při neúplné úpravě, ošetření chyb souborů, pracovních procesů a časového limitu (kapitola 9). |
| FR19 | Dvě instance | Každý běh má vlastní ID (čas + případné pořadové číslo), vlastní logy a exporty; instance si nepřekážejí (kapitola 8.7). |
| FR20 | Testy bez zásahu do dat aplikace | Ukázkové situace ze zadání jsou sestavené v `test/helpers.py` pomocí modelu `Project`; testy ověřují engine i celou interaktivní aplikaci a nezasahují do `data/`. |
| FR21 | Týdenní úvazek a spravedlivé rozdělení | Minimum (výchozí 24 h/týden, 0 = bez minima) a nepovinné maximum hodin týdně u každého lékaře zvlášť (`L → P`/`L → U`); platí jen pro plné 7denní týdny. V každém plném týdnu se nejdřív naplní minima, pak se zbylé směny spravedlivě rozdělí mezi všechny lékaře až do jejich maxim a zbytek dostanou lékaři bez maxima (`med_week_bounds` s individuálními minimy, `Project.build_attempts`). Když minimum nejde splnit všem, aplikace zkusí spravedlivé rozdělení, rozpis označí „s upozorněními“ a vypíše červené upozornění v konzoli i v HTML. Když součet maxim nestačí na pokrytí směn v týdnu, vypíše důvod a rozpis nevytvoří. Před hledáním se staticky ověří, zda každý lékař vůbec může splnit týdenní/celková minima podle dostupnosti a maxima na den a zda si jeho minima a maxima neodporují (`_count_reason`, `_limit_reason`); první (ideálně spravedlivý) pokus má časový limit 3 s, záložní 8 s, takže aplikace nezamrzne a přejde na další pokus. Při uložení a načtení projektu se existující rozpisy znovu zvalidují podle aktuálních úvazků a pravidel. |

## 2.3 Nefunkční požadavky

| ID | Požadavek | Poznámka |
|---|---|---|
| NFR1 | Jednoduchost a pochopitelnost | Konzolové menu s krátkými příkazy, žádné frameworky, jednoduché třídy a funkce, české texty a hlášky, anglické názvy v kódu. |
| NFR2 | Bez knihoven třetích stran | Pouze standardní knihovna Pythonu; žádné `pip install`. |
| NFR3 | Spuštění bez IDE | Python 3.8+; `bin/run.bat` (Windows), `bin/run.sh` (macOS/Linux), `main.py`. |
| NFR4 | Rychlost a efektivita | Předpočítané kandidátské sestavy, ořezávání větví, dávkové odesílání řešení, skutečný paralelní běh. |
| NFR5 | Žádná duplicitní práce | Disjunktní rozdělení hledacího stromu, kombinace místo permutací, každý úkol odebírá právě jeden proces. |
| NFR6 | Bez uváznutí | Hlavní proces průběžně odebírá výsledky z fronty; `join()` až po vybrání fronty a smrti procesů; po timeoutu `terminate()`/`kill()`. |
| NFR7 | Spolehlivost a perzistence | Projekt se ukládá do JSON souboru, logy se průběžně ukládají na disk. |
| NFR8 | Přenositelnost | Windows i macOS/Linux; na Windows je v `main.py` ochrana `if __name__ == "__main__":` kvůli `spawn` (spouští se vždy přes `main.py`). |
| NFR9 | Autorství | Dokumentace, README, Git historie; podíl AI je popsán v kapitole 6.2. |

## 2.4 Aktéři a případ užití

Aktérem je **uživatel** (plánovač služeb, učitel při testování). Komunikuje s aplikací krátkými příkazy v konzoli.

```mermaid
flowchart LR
    U["Uživatel (plánovač / učitel)"]
    subgraph APP["Interaktivní aplikace Plánování služeb lékařů"]
        UC1(["Spravovat lékaře (jméno, telefon, e-mail, kvalifikace z katalogu)"])
        UC2(["Vybrat dny, které lékař může pracovat, a volna"])
        UC3(["Nastavit pravidla projektu"])
        UC4(["Vytvořit rozpis (období, lékaři)"])
        UC5(["Ovládat generování (stav, pauza, restart, přerušení)"])
        UC6(["Zobrazit rozpis a diagnostiku chybějících směn"])
        UC7(["Ručně upravit rozpis"])
        UC8(["Exportovat HTML/PDF, případně .ics"])
        UC9(["Uložit / načíst projekt"])
        UC10(["Prohlédnout logy"])
        UC11(["Nastavit úvazek (min/max hodin týdně)"])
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
    U --> UC11
```

| Případ užití | Hlavní scénář | Chybový / alternativní scénář |
|---|---|---|
| Spravovat lékaře | `L → P` zadá jméno, příjmení, telefon, e-mail, čísla kvalifikací z katalogu; nový lékař může pracovat všechny dny, aplikace se zeptá, zda chceš dny upravit; `L → U` úprava včetně dostupnosti; `L → S` smazání. | Duplicitní jméno, neplatný telefon/e-mail, nečíselná kvalifikace → chyba a opakování dotazu; lékař v rozpisu nelze smazat → výzva smazat nejdřív rozpis. |
| Nastavit dostupnost | `D → U` (nebo hned po přidání / v `L → U`) → zadáš čísla dnů, které lékař může pracovat (1–7 denní, 8–14 noční); `D → V` přidá volno od–do. | Neplatné číslo → chyba a opakování dotazu; prázdný výběr model odmítne („Musíš vybrat alespoň jeden den…“); konec před začátkem → chyba. |
| Vytvořit rozpis | `R → N` → období → lékaři → potvrzení → paralelní hledání (s týdenními úvazky) → uložení prvního rozpisu. | Žádní lékaři → výzva k jejich přidání; minimum nejde splnit všem → spravedlivé rozdělení s červeným upozorněním; žádné řešení → diagnostika chybějících směn. |
| Nastavit úvazek | `L → P`/`L → U` minimum i maximum hodin týdně jednotlivého lékaře (nový lékař má minimum výchozí 24 h, 0 = bez minima; maximum nepovinné). | Hodnota není násobek 12 / je mimo rozsah → chyba a opakování; maximum < minimum lékaře → chyba; min/max platí jen pro plné 7denní týdny. |
| Ovládat generování | Během běhu `s`, `p`, `o`, `r`, `x`, `k`. | `x` vrátí do menu bez uložení; `k` ukončí celou aplikaci a procesy. |
| Upravit rozpis | `R → U` → den → směna → přidat / odebrat / vyměnit. | Porušení pravidel / chybějící lékař → varování, uživatel potvrdí nebo zruší. |
| Exportovat | `R → E` → `[H]` jen HTML s tiskem/PDF, nebo `[K]` HTML + `.ics`; HTML se samo otevře v prohlížeči. | Chyba zápisu → hláška; neúplný rozpis → v exportu červeně vyznačen. |
| Uložit / načíst projekt | Automatické ukládání; `S → U` uložit jako, `S → N` načíst, `S → V` nový. | Poškozený JSON → chyba, aplikace nespadne. |

## 2.5 Vztah k ukázkám ze zadání

Aplikace **neobsahuje** žádná data z ukázek. Situace ze zadání jsou v testech sestavené přímo přes třídu `Project` v `test/helpers.py` (funkce `vo1_config()`, `vt2_config()`, `vu3_config()`, `o4v_config()`, `r5x_config()`, `sample_config()`, `large_config()`). Testuje se tedy stejná cesta, kterou používá interaktivní aplikace, a v projektu nejsou žádné textové soubory s ukázkami. Stejné situace si uživatel může kdykoli vytvořit v interaktivní aplikaci (lékaři, dostupnost, pravidla).

| Situace ze zadání | Ověření v testech | Výsledek |
|---|---|---|
| VO1 – Jednoduché plánování | `test_solver`, `test_parallel` (`vo1_config()`) | 4 rozpisy |
| VT2 – Individuální dostupnost | `test_solver`, `test_parallel` (`vt2_config()`, 4 procesy) | 4 066 278 řešení (ukládá se 100) |
| VU3 – Kvalifikace a vztahy | `test_solver`, `test_parallel` (`vu3_config()`) | LIMIT 10 → 10 platných různých rozpisů |
| O4V – Změny v průběhu období | `test_solver`, `test_parallel` (`o4v_config()`) | LIMIT 1 → 1 platný 28denní rozpis |
| R5X – Nedostatek personálu | `test_solver`, `test_parallel` (`r5x_config()`) | 0 řešení s vysvětlením pro pátek |
| SAMPLE – demonstrace paralelního běhu | `sample_config()` v `test/helpers.py` (TIMEOUT 20 s, max. 200 řešení) | slouží k ručnímu vyzkoušení pauzy, stavu a restartu; automatické testy časového limitu používají `large_config()` s TIMEOUT 0,4 s |

## 2.6 Přehled pravidel v menu `P` a úvazků lékařů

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
| Úvazek – minimum týdně | `L → P` / `L → U` (pole 6) | 24 h/týden (0 = bez minima) | každý lékař může mít jiné minimum, např. 12 h, 24 h nebo 36 h týdně |
| Úvazek – maximum týdně | `L → P` / `L → U` (pole 7) | bez maxima | stážista max. 24 h/týden, jiný 36 h, fulltime 48 h; kdo nemá maximum, dostane zbytek směn |

---

# 3. Architektura aplikace

## 3.1 Přehled komponent

Aplikace běží jako **jeden hlavní proces** (interaktivní menu, řídicí centrum) s jedním pomocným **vláknem pro čtení vstupu** a s **N pracovními procesy**, které paralelně hledají rozpisy. Komunikace je lokální (fronty, příznaky, sdílená hodnota); nepoužívá se síť, databáze ani externí služby.

```mermaid
flowchart TB
    subgraph MAIN["Hlavní proces"]
        UI["Interaktivní menu<br/>src/app.py (třída App)<br/>menu_base.py, menu_rules.py, menu_schedules.py"]
        IN["Vstupní vlákno<br/>threading.Thread (_input_thread)"]
        PROJ["Project<br/>src/project.py<br/>Doctor, Schedule<br/>Rule (z configuration.py)"]
        KONT["Kontrola a diagnostika<br/>src/validation.py"]
        CTRL["Řídicí centrum<br/>src/controller.py (Controller, Run)<br/>MessageMixin, StatusMixin"]
        SPLIT["Dělení hledacího stromu<br/>solver.med_tasks"]
        EXP["Exporty<br/>src/schedule_export.py<br/>src/output.py (.ics, HTML pomůcky)"]
        LOGM["Hlavní log<br/>Log (src/log_manager.py)<br/>logs/run-…/main.log"]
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
    FILES["outputs/schedule-ID/<br/>overview.html, případně calendar/*.ics"]

    IN -->|"queue.Queue příkazů"| UI
    UI --> PROJ
    UI --> KONT
    UI --> CTRL
    PROJ -->|"build_config()"| CTRL
    JSON <-->|"load / save"| PROJ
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
    UI -->|"vysledek -> add_result()"| PROJ
    UI --> EXP
    EXP --> FILES
    JSON -->|"projekt pro export"| EXP
```

**Deployment:** vše běží na jednom počítači. Hlavní proces spouští pracovní procesy jako potomky; po skončení nebo ukončení aplikace nezůstávají žádné procesy běžet. Data projektu jsou v `data/*.json`, logy v `logs/`, exporty ve `outputs/`. Žádné síťové porty, server ani databáze.

## 3.2 Moduly

| Soubor | Zodpovědnost | Klíčové třídy / funkce |
|---|---|---|
| `main.py` | Vstupní bod, ochrana `if __name__ == "__main__":`. | – |
| `src/app.py` | Hlavní třída `App` (spuštění, hlavní menu, nápověda, menu projektu), vstupní vlákno a `run_app`. Dědí mixiny menu. | `App`, `run_app`, `_input_thread` |
| `src/menu_base.py` | Společné vstupy a pomocné metody menu, menu lékařů (včetně individuálního minima a maxima hodin týdně a číslovaného menu úpravy), menu dostupnosti a volna (jedna třída `MenuBase`). | `MenuBase`, `read_line`, `ask`, `ask_int`, `ask_date`, `ask_max_hours`, `menu_doctors`, `add_doctor`, `edit_doctor`, `menu_availability`, `edit_availability`, `add_day_off`, … |
| `src/menu_rules.py` | Menu pravidel (obsazení, počty, série, dvojice a společníci, kvalifikační požadavky, preference) a výpis úvazků lékařů (jedna třída `RuleMenu`). | `RuleMenu`, `menu_rules`, `set_staffing`, `menu_counts`, `menu_series`, `menu_relations`, `menu_quals`, `menu_prefs`, `show_rules` |
| `src/menu_schedules.py` | Menu rozpisů, generování (včetně pokusů o spravedlivé rozdělení podle úvazků), ovládání běhu, zobrazení, export a ruční úprava (jedna třída `ScheduleMenu`). | `ScheduleMenu`, `pick_period`, `new_schedule`, `wait_run`, `export`, `edit_schedule`, `edit_shift` |
| `src/project.py` | Uživatelský model: lékaři (telefon, e-mail, kvalifikace z katalogu, minimum a maximum hodin týdně), dostupnost, volna, pravidla, rozpisy, JSON (včetně migrace starého společného minima), převod na `Config`, plán pokusů o spravedlivé rozdělení. | `Doctor`, `Schedule`, `Project`, `QUALIFICATION_CATALOG`, `med_quals`, `med_phone`, `med_email`, `med_min_hours`, `med_max_hours`, `med_week_bounds`, `med_to_date`, `med_numbers`, `set_availability`, `set_min_hours`, `set_max_hours`, `doctor_workload_text`, `build_config`, `build_attempts`, `med_check` |
| `src/configuration.py` | Datový model `Config`, `Rule` a jednoduché pomocné funkce. | `Config`, `Rule`, `med_strip`, `med_mkdir`, `med_doctors`, `DAY`, `NIGHT`, `SHIFTS`, `DAY_NAMES` |
| `src/validation.py` | Detailní kontrola (i neúplného) rozpisu včetně týdenních úvazků (minimum/maximum hodin) a diagnostika chybějících směn. | `med_check_teams`, `med_diagnose` |
| `src/solver.py` | Kandidáti, přírůstkové přidávání/odebírání, backtracking, úplný validátor, statická kontrola minima a rozporu min/max, dělení úkolů, skóre. | `State`, `med_candidates`, `med_add_team`, `med_search`, `med_tasks`, `med_check`, `med_score`, `med_day_possible`, `_count_reason`, `_limit_reason` |
| `src/worker.py` | Kód pracovního procesu: odebírá úkoly, hledá, posílá dávky a stav. | `med_worker`, `BATCH_SIZE`, `BATCH_INTERVAL` |
| `src/controller.py` | Řízení běhu: fronty, procesy, časovač, limity, logy, výsledky. | `Controller`, `Run`, `Settings`, `med_settings`, `PROJECT_ROOT`, `PEN_GUINE_MODE` |
| `src/controller_status.py` | Textový stav běhu a tabulka pracovních procesů. | `StatusMixin`, `dem_status`, `dem_workers`, `med_mode_text` |
| `src/run_messages.py` | Zpracování zpráv od pracovních procesů (dávky, stav, chyby, dokončené úlohy). | `MessageMixin` |
| `src/log_manager.py` | Zápis událostí do logu (open, write, flush, close). | `Log` |
| `src/output.py` | Pomocné výstupy: HTML escapování, formát času a generování `.ics` kalendářů (RFC 5545). | `med_html`, `med_time`, `med_calendar`, `_ics_event`, `_safe_name` |
| `src/schedule_export.py` | Textová tabulka, přehled počtu hodin (celkem, po týdnech, min/max), HTML s tiskem/PDF, volitelné `.ics` kalendáře, orchestrace exportu a automatické otevření HTML v prohlížeči. | `med_table`, `med_hours`, `med_export`, `med_open`, `med_write_html`, `SHIFT_HOURS` |
| `test/` | Automatické testy (vestavěný `unittest`); ukázkové situace sestavuje `test/helpers.py` přes `Project`. | viz kapitola 10 |
| `data/` | Prázdné – pouze `.gitkeep`; uživatelské `*.json` se ignorují v Gitu. | – |
| `bin/` | Spouštěcí skripty bez IDE. | `run.bat`, `run.sh`, `test.bat`, `test.sh` |

## 3.3 Třídy a datový model

```mermaid
classDiagram
    class App {
        +project: Project
        +controller: Controller
        +project_path: str
        +run()
        +menu_project()
        +load_project()
        +help()
    }
    class MenuBase {
        +read_line()
        +ask()
        +menu_doctors()
        +add_doctor()
        +edit_doctor()
        +menu_availability()
        +edit_availability()
        +add_day_off()
    }
    class RuleMenu {
        +menu_rules()
        +set_staffing()
        +menu_counts()
        +menu_series()
        +menu_relations()
        +menu_quals()
        +menu_prefs()
        +show_rules()
    }
    class ScheduleMenu {
        +menu_schedules()
        +pick_period()
        +new_schedule()
        +wait_run()
        +show_schedule()
        +export()
        +edit_schedule()
    }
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
        +add_doctor(first_name, last_name, phone, email, qualifications, max_hours, min_hours)
        +update_doctor(id, ..., phone, email, qualifications)
        +delete_doctor(id)
        +set_availability(id, day_availability, night_availability)
        +set_min_hours(id, min_hours)
        +set_max_hours(id, max_hours)
        +doctor_workload_text(doctor)
        +build_config(start, day_count, ids, processes, include_min, include_max, fair_bounds)
        +build_attempts(start, day_count, ids, processes)
        +add_result(...)
        +med_check(schedule)
        +save(path)
        +load(path)$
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
        +phone_text: str
        +email_text: str
        +max_hours_text: str
        +is_available(date_value, shift)
        +availability_text()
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
    }
    class Controller {
        +config: Config
        +settings: Settings
        +state: str
        +run: Run
        +prepare_run(config)
        +start_run()
        +check_run()
        +pause_event()
        +resume()
        +restart()
        +stop_active(...)
        +shutdown()
        +dem_status()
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
    class Config {
        +source: str
        +start: date
        +day_count: int
        +doctor_list: list
        +qualifications: list
        +shift_counts: list
        +rules: list
        +requirements: list
        +settings: dict
        +candidates: list
    }
    class Rule {
        +type_value: str
        +data_values: dict
    }
    class State {
        +schedule: list
        +days_value: list
        +works: list
        +total: list
        +week: list
    }

    App --|> MenuBase : dědí
    App --|> RuleMenu : dědí
    App --|> ScheduleMenu : dědí
    App "1" --> "1" Project : spravuje
    App "1" --> "1" Controller : ovládá
    Project "1" *-- "0..N" Doctor
    Project "1" *-- "0..N" Schedule
    Project ..> Config : build_config()
    Config "1" *-- "0..N" Rule
    Controller "1" --> "0..1" Run
    Controller ..> State : prostřednictvím solveru
    Schedule ..> Config : validace přes validation.med_check_teams
```

**Vysvětlení modelu:**

- `Project` je kořen uživatelských dat (jedna nemocnice). Obsahuje seznam `doctors`, pravidla projektu a seznam `schedules`. Všechny vazby mezi pravidly a lékaři používají stabilní číselná **ID lékařů** (ne indexy v seznamu), takže přejmenování ani mazání jiného lékaře pravidla nerozbije.
- `Project` nedrží žádné společné minimum hodin; úvazek je vlastností každého lékaře. `set_min_hours(doctor_id, min_hours)`, `set_max_hours(doctor_id, max_hours)` a `add_doctor(..., max_hours, min_hours)` hlídají, aby hodnoty byly násobky 12 v povoleném rozsahu a maximum lékaře nebylo menší než jeho minimum (`_check_hours_pair`). Metoda `build_attempts` připraví seznam pokusů o rozpis (ideální spravedlivé rozdělení podle individuálních úvazků → minima a maxima bez přesné spravedlnosti → spravedlivé rozdělení bez minim → jen maxima) s upozorněním pro každý záložní pokus.
- `Doctor` nese jméno, příjmení, **telefon** a **e-mail** (dva samostatné validované údaje), kvalifikace (jen názvy z `QUALIFICATION_CATALOG`), **minimum hodin týdně** `min_hours` (výchozí 24 h, 0 = bez minima; nový lékař ho dostane automaticky, při přidání se neptá), nepovinné **maximum hodin týdně** `max_hours` (`None` = bez maxima; `max_hours_text`), týdenní dostupnost (`availability[0]` = denní směna, `availability[1]` = noční směna; množiny čísel 0 = pondělí … 6 = neděle) a seznam volna (`days_off`: položky `od`, `do`, `smena` = `None`/0/1). Platí invariant: alespoň jedna z množin `availability[0]`, `availability[1]` je neprázdná – lékař nesmí mít zakázané obě směny úplně.
- `Schedule` je uložený výsledek: období (`start`, `day_count`), vybraní lékaři (`selected_ids`), sestavy `teams` (seznam délek 2×D; každá sestava je seznam ID lékařů – po ruční úpravě může být neúplná), `problems` (seznam upozornění včetně poznámek), `notes` (trvalé poznámky o záložním spravedlivém rozdělení, ukládané v JSON jako `poznamky`), `score` (skóre preferencí), `created_at` (čas vytvoření) a `source` (`vygenerováno` / `ručně upraveno`).
- `Config` je datový model, kterému rozumí hledač. Vzniká z projektu pomocí `Project.build_config(start, day_count, selected_ids, processes, include_min=True, include_max=True, fair_bounds=None)`:
  - vybere jen zvolené lékaře (v pořadí projektu),
  - z obsazení spočítá `shift_counts[day][shift]` podle toho, zda je den všední nebo víkend,
  - dostupnost lékařů (týdenní dny + volna) převede na pravidla `zakaz_smena`,
  - projektová pravidla převede na pravidla hledače (`max_denne`, `po_noci`, `pocet`, `serie`, `nesmi_spolu`, `spolu_jen`, `spolecnik`, `preference`) a `requirements` na kvalifikační požadavky,
  - pro plné 7denní týdny (`day_count // 7`) přidá pravidla `pocet` s `full_weeks=True` pro minimum každého lékaře (`doctor.min_hours`), jeho maximum (`doctor.max_hours`) a volitelně i cílové meze spravedlivého rozdělení `fair_bounds` (ty se používají jen při generování, ne při následné validaci),
  - pravidla odkazující na nevybrané lékaře se pro daný výpočet vynechají.
- `med_week_bounds(total_shifts, min_shifts, caps)` spočítá pro jeden plný týden meze `(low, high)` počtu směn jednotlivých lékařů tak, aby každý měl alespoň své minimum, žádný nepřekročil maximum a zbylé směny byly rozdělené co nejrovnoměrněji (water-filling). `min_shifts` může být jedno číslo (stejné minimum pro všechny), nebo seznam individuálních minim lékařů; lékař s vyšším minimem než vodní hladina dostane pevně své minimum. Vrací `None`, když minima nejdou splnit nebo součet maxim nestačí na pokrytí směn.
- `Rule` má jen `type_value` (typ pravidla) a `data_values` (slovník parametrů); hledač i validátor se podle typu rozhodují stejně. Pravidla `pocet` s `full_weeks=True` se vztahují jen na plné týdny (poslední neúplný blok se ignoruje).
- `State` je pomocná struktura jednoho rekurzivního hledání (rozpracovaný rozpis a průběžné počty), díky které se pravidla kontrolují přírůstkově.
- `Controller` a `Run` obsluhují výpočetní běh (fronty, procesy, časovač, výsledky); nevědí nic o lékařích, telefonech ani e-mailech – dostanou hotový `Config`. `Settings` drží režim, limit, timeout, počet procesů a `max_store`.
- `validation.med_check_teams` a `validation.med_diagnose` jsou oddělené funkce nad `Config` (validace a diagnostika); `schedule_export` pracuje přímo s `Project` a `Schedule`.
- `App` nedědí datové třídy, ale tři mixiny menu (`MenuBase`, `RuleMenu`, `ScheduleMenu`) – každý soubor s menu drží jednu třídu, takže jsou všechny zdrojové soubory krátké a přehledné.

## 3.4 Návrhové vzory a principy

| Vzor / princip | Kde se projevuje | Proč |
|---|---|---|
| **Model–View–Controller** (oddělení dat, logiky a rozhraní) | `project.py` (data), `solver.py` + `controller.py` + `validation.py` (logika), `app.py` + menu soubory + `schedule_export.py` (zobrazení) | Jednotlivé části se dají vysvětlit, testovat a měnit samostatně. |
| **Adaptér / převodník** | `Project.build_config()` převádí uživatelský projekt na `Config` hledače | Hledač zůstává obecný a nezávislý na uživatelském modelu. |
| **Master–Worker** | `Controller` spouští N procesů `med_worker` | Skutečný paralelní výpočet bez sdílené paměti; hlavní proces zůstává ovladatelný. |
| **Producer–Consumer** | Fronta úkolů `tasks` (ředitel → pracovníci), fronta výsledků `result_values` (pracovníci → ředitel) | Přirozené oddělení rozdělení práce, výpočtu a sběru výsledků. |
| **Snímek nastavení (snapshot)** | `Settings.copy_items()` do `Run.settings` | Změna připraveného nastavení neovlivní právě běžící výpočet. |
| **Hodnotové objekty** | hotový rozpis = n-tice sestav; sestava = n-tice indexů lékařů | Bezpečné předávání mezi procesy, snadné porovnání. |
| **Repository / serializace** | `Project.save`, `Project.load`, `med_projects` | Jedno místo pro ukládání a načítání JSON. |
| **Monitor / sdílený stav** | `Run` vlastní jen hlavní proces; pracovníci mají fronty, `Event`, `Value` | Žádné složité zámky nad výsledky. |
| **Rozvětvení podle typu pravidla** | `Rule.type_value` + obsluha v `solver.py` a `validation.py` | Jednoduché rozšíření o nový typ pravidla (slovník `data_values`). |
| **Water-filling / spravedlivé rozdělení s maximy** | `med_week_bounds` + `Project.build_attempts` + `ScheduleMenu.new_schedule` | Rovnoměrné rozdělení směn nad individuální minima až do maxim lékařů, zbytek lékařům bez maxima; záložní pokusy s upozorněním, když to jiná pravidla nedovolí. |
| **Mixiny (vícenásobná dědičnost)** | `App` dědí `MenuBase`, `RuleMenu`, `ScheduleMenu`; `Controller` dědí `MessageMixin`, `StatusMixin` | Velké třídy jsou rozdělené do menších souborů, aniž by vznikal složitý strom dědičnosti. |

## 3.5 Paralelní zpracování a synchronizace

### 3.5.1 Procesy a pomocné vlákno

Python používá GIL, takže vlákna jednoho interpretu nevykonávají Python bytecode skutečně současně. Pro výpočetně náročné hledání proto aplikace používá **procesy** (`multiprocessing.Process`) – každý má vlastní paměť a běží skutečně paralelně na jiném jádře. V hlavním procesu je jedno **pomocné vlákno** `_input_thread` (daemon), které pouze blokujícím `input()` čte řádky a vkládá je do `queue.Queue`; hlavní vlákno tak nikdy nečeká na klávesnici a může průběžně volat `Controller.check_run()`, obsluhovat příkazy `s/p/o/r/x/k` a vykreslovat výstup.

### 3.5.2 Rozdělení práce na nezávislé úkoly

Hledání tvoří strom (v každém uzlu se vybere sestava pro další směnu). `solver.med_tasks(config, target_tasks)` ho rozdělí na **disjunktní prefixy**:

1. Začne seznamem `input_queue = [()]` (prázdný prefix).
2. Dokud je fronta menší než `target_tasks` a nepřekročil se počet expanzí `max_expansions`, vezme první prefix, sestaví jeho stav a zkusí všechny kandidátské sestavy další směny.
3. Když rozšíření vytvoří **hotový rozpis** (prefix měl všech 2×D směn), ověří se a uloží do `completed`; do fronty se nevrací.
4. Jinak se nové prefixy přidají do fronty. Původní prefix zmizel a byl nahrazen potomky – množina prefixů je stále **disjunktní pokrytí** neprohledané části stromu.
5. Prefixy ve frontě se vloží do `tasks` jako `(order, prefix)`, ředitel přidá `None` sentinely a spustí `min(procesy, len(ukoly))` pracovníků.

V `Controller.start_run` se používá `target_tasks = max(8, processes * 4)` a výchozí `max_expansions = max(2, target_tasks // 2)`. Díky tomu vznikne pro větší úlohy více menších úkolů a pracovníci se lépe vytíží; malé části se mohou dokončit už při dělení.

**Proč žádná práce dvakrát:** prefixy jsou disjunktní; hotové rozpisy z dělení se z fronty odstranily; sestava je kombinace vytvořená vlastní funkcí `med_combinations` a setříděná podle indexů, takže nevzniká v různém pořadí; každý úkol z `multiprocessing.Queue` dostane právě jeden pracovník.

### 3.5.3 Hledání a průběžná kontrola pravidel

1. **Kandidátské sestavy** (`med_candidates`): pro každou směnu se předpočítají kombinace lékařů požadovaného počtu splňující statická pravidla: dostupnost a zákazy (`zakaz_smena`), kvalifikační požadavky, dvojice (`nesmi_spolu`, `spolu_jen`) a společníky (`spolecnik`). Pomocná funkce `med_can_work` rozhoduje, zda lékař může na daný den a směnu vůbec nastoupit; `med_team_ok` kontroluje celou sestavu.
2. **Backtracking** (`med_search`): rekurzivní `search_action(index)` zkouší kandidáty směny `index`; `med_add_team` přírůstkově zkontroluje `max_denne`, `po_noci`, `pocet` (max hned, min s výpočtem zbývajících možností lékaře) a `serie`. Před hledáním `_prepare_doctor_rest` předpočítá pro každého lékaře a den, kolik směn vůbec může vzít (dostupnost + max. služeb na den), a pro každý index zbývající kapacitu v týdnu a v celém období; minima se pak porovnávají s touto **kapacitou konkrétního lékaře** (`_remaining_doctor_week`, `_remaining_doctor_total`), takže větev se zastaví hned, jakmile lékař nemůže minimum stihnout. Pravidla `pocet` s `full_weeks=True` (týdenní úvazek a cíle spravedlivého rozdělení) se kontrolují jen v plných týdnech. Při selhání vrátí `False` a změny vrátí (`_remove_changes`); po rekurzi se sestava odebere (`med_remove_team`).
   - **Pořadí kandidátů** (`_prepare_priorities`): sestavy na každé směně se setřídí podle naléhavosti lékařů (potřebné minimum děleno počtem možných směn v týdnu, zvlášť pro denní/noční pravidla) – nejdřív se zkoušejí sestavy s lékaři, kteří mají nejméně možností (např. lékař dostupný jen 3 dny v týdnu). Pořadí jen zrychluje nalezení řešení, množinu přípustných rozpisů nemění.
   - **Statická kontrola** (`_count_reason`, `_limit_reason`): ještě před spuštěním procesů se ověří, zda každý lékař podle dostupnosti a maxima na den může vůbec splnit všechna minima (`pocet` min pro týden/celkem, včetně individuálního úvazku) a zda si jeho minima a maxima neodporují (např. minimum 3 směny týdně proti pravidlu `P → C` max. 2 směny týdně); když ne, hledání se vůbec nespustí a vypíše se konkrétní důvod.
3. **List stromu:** všechny směny jsou obsazené. Protože kandidáti prošli statickými pravidly a každé přidání dynamickými, je rozpis platný. Volitelný `check_ends=True` navíc pustí nezávislý validátor; produkční hledání ho kvůli rychlosti vynechává.
4. **Úplný validátor** `med_check` je nezávislá kontrola celého rozpisu; používají ho testy a kontrola hotových rozpisů při dělení (`med_tasks`).
5. **Rychlá kontrola pokrytí dne** `med_day_possible` zjistí, zda se denní a noční sestava dne dají sladit (využívá se při dělení i v diagnostice).
6. **Detailní kontrola pro uživatele** (`validation.med_check_teams`) pracuje i s neúplnými sestavami po ruční úpravě a vrací konkrétní české zprávy (chybějící lékař, kvalifikace, dvojice, max. služeb, po noční, počty, série…).

### 3.5.4 Komunikace mezi procesy

| Mechanismus | Směr | Význam |
|---|---|---|
| `multiprocessing.Queue` `tasks` | ředitel → pracovníci | `(order, prefix)`; `None` = ukončovací značka. Všechny úkoly se vloží před spuštěním procesů. |
| `multiprocessing.Queue` `result_values` | pracovníci → ředitel | Zprávy `davka`, `stav`, `uloha_hotova`, `chyba` (kapitola 5.2). |
| `multiprocessing.Event` `pause_event` | ředitel → pracovníci | Nastaveno = pozastavit. |
| `multiprocessing.Event` `end_event` | ředitel → pracovníci | Nastaveno = ukončit práci (limit, timeout, chyba, restart, přerušení). |
| `multiprocessing.Value("i", …)` `slot` | ředitel ↔ pracovníci | Počet míst pro ukládání řešení: `-1` = vše, `0` = jen počítat, kladné = zbývající kapacita. Sdílené celé číslo (téma 12.12). |
| `Process.join/terminate/kill` | ředitel → pracovníci | Řádné čekání; tvrdé ukončení při timeoutu/chybě. |

**Dávkování řešení:** při velkém počtu řešení by posílání každého zvlášť bylo pomalé. Pracovník řešení shromažďuje do dávky `(schedule, score)` a odešle ji, když má 200 položek (`BATCH_SIZE`) nebo uplyne 0,15 s (`BATCH_INTERVAL`). Ke každé dávce přikládá **kumulativní počet** `count_in_task` řešení v dané úloze; ředitel si pro úlohu pamatuje poslední hodnotu (`Run.number_of_tasks`) a přičte jen rozdíl. Tím se nic nezapočítá dvakrát a započítají se i řešení, která se už neposílají kvůli naplněnému `max_store` (pracovník pak posílá prázdné dávky s novým kumulativním počtem).

**Proč hlavní proces neuvízne na frontě:** `join()` by se mohl zablokovat, pokud by pracovník čekal na místo v rouře a ředitel data neodebíral. Proto `check_run()` při každém průchodu vybírá **všechny** dostupné zprávy (`get_nowait()` v cyklu) a `join()` volá až po smrti všech procesů a vybrání fronty. Při zastavování (`_stop_processes`) se výsledky průběžně odebírají a zahazují, jen aby se uvolnila roura.

### 3.5.5 Ovládání během výpočtu

- **Pauza:** `pause_event()` nastaví `Event pause_event` a stav `PAUZA`; pracovníci kontrolují příznaky uvnitř hledání. Aby čtení sdíleného `Event` nebylo při každém kroku pomalé, čtou se příznaky jen zhruba po každých **256 krocích** (a hned na začátku) – reakce je do zlomku milisekundy. Při pauze pracovník čeká v cyklu `time.sleep(0.05)`, dokud se pauza nezruší nebo nepřijde konec.
- **Pokračování:** `resume()` zruší `pause_event`; pracovníci pokračují tam, kde přestali.
- **Limit N:** ředitel přijímá řešení z dávek; po dosažení N nastaví `limit_reached`, `end_event`, zruší `pause_event`, nastaví `slot.value = 0` a poznamená čas zastavování. Pracovníci se do 256 kroků zastaví; další dávky ředitel ignoruje. Výsledkem je přesně N různých platných řešení.
- **Timeout X:** ředitel si uloží `end_limit = start + X` a v `check_run()` porovnává `time.time()`; po vypršení nastaví `timer_expired`, `end_event`, zruší `pause_event` a čeká na doběhnutí pracovníků. Pauza se do času počítá. Ještě se přijmou dávky odeslané před zastavením.
- **Přerušení / restart / konec v interaktivní aplikaci:** během generování obsluhuje `ScheduleMenu.wait_run` příkazy `s` (stav), `p` (pauza), `o` (pokračuj), `r` (restart), `x` (přerušit výpočet a vrátit se do menu) a `k` (ukončit celou aplikaci). `x` i `k` volají `stop_active`/`shutdown`: nastaví `end_event`, zruší `pause_event`, průběžně odebírají frontu, čekají až 1,5 s na řádné skončení, pak `terminate()` a případně `kill()`, uzavřou fronty a zapíší `KONEC`.
- **Chyba pracovníka:** pracovník výjimku zachytí, zapíše její text (`str(error)`) do svého logu a pošle zprávu `chyba`. Ředitel nastaví konec pro ostatní, poznamená chybu a běh uzavře s důvodem `CHYBA`. Pád procesu bez zprávy se pozná podle nenulového `exitcode`.

### 3.5.6 Životní cyklus běhu

```mermaid
stateDiagram-v2
    [*] --> BEZ_KONFIGURACE
    BEZ_KONFIGURACE --> PRIPRAVENO : prepare_run
    PRIPRAVENO --> BEZI : start_run
    BEZI --> PAUZA : pause_event
    PAUZA --> BEZI : resume
    BEZI --> HOTOVO : vše prohledáno / LIMIT / TIMEOUT / CHYBA
    PAUZA --> HOTOVO : TIMEOUT / CHYBA
    BEZI --> PRIPRAVENO : x (stop_active) / restart
    PAUZA --> PRIPRAVENO : x / restart
    HOTOVO --> BEZI : nové generování
    HOTOVO --> PRIPRAVENO : nové prepare_run
    BEZI --> [*] : k / shutdown
    PAUZA --> [*] : k
    PRIPRAVENO --> [*] : k
    HOTOVO --> [*] : k
```

Stav pracovního procesu v tabulce (`dem_workers`):

| Stav (zobrazený) | Význam |
|---|---|
| `startuje` | Proces byl vytvořen, ještě neposlal první zprávu. |
| `čeká` | Nemá rozpracovanou úlohu. |
| `hledá` | Zpracovává úlohu (v tabulce je ID úlohy, počet uzlů, přijatá řešení). |
| `pauza` | Zobrazeno, když je globální stav `PAUZA` a proces je naživu. |
| `hotovo` | Proces řádně skončil. |
| `chyba` | Proces ohlásil výjimku nebo skončil s nenulovým kódem. |

### 3.5.7 Diagnostika chybějících směn

`validation.med_diagnose(config)` se volá, když hledání nenajde žádný úplný rozpis (nebo ho už při dělení nejde sestavit). Pro každý den a směnu:

- Pokud neexistuje žádná kandidátská sestava:
  - při nedostatku staticky dostupných lékařů vypíše, kolik lékařů chybí a kdo je k dispozici (např. „Den 5 (09.01.2026, pátek) – denní: chybí 2 lékaři (požadováno 2, dostupných 0: nikdo)“),
  - pokud je dostupných lékařů dost, ale žádná sestava nevyhoví, uvede důvod – chybějící kvalifikaci („chybí kvalifikace 'chirurgie' (min. 1, mezi dostupnými 0)“) nebo pravidla vztahů/společníků.
- Pokud obě směny dne samostatně možné jsou, ale nejdou sladit dohromady (např. max. 1 služba na den), spočítá celkovou potřebu a počet dostupných lékařů a vypíše např. „Den 5 (09.01.2026, pátek): na obě směny chybí 2 lékaři (potřeba 4, k dispozici 2: Eva Test, Filip Test; max. 1 služba na den).“
- Pokud žádný takový problém není (každá směna i den zvlášť vypadají pokrytelně), vrátí obecné vysvětlení, že úplný rozpis nejde sestavit kvůli kombinaci pravidel (počty služeb, návaznosti, kvalifikace…).

## 3.6 Logování a ukládání dat

- **Hlavní log** `logs/run-<ID>/main.log`: `START`, `BEZ_RESENI`, `ROZDELENI`, `SPUSTENI`, `ULOHA_HOTOVA`, `LIMIT_DOSAZEN`, `LIMIT_ULOZENI`, `TIMEOUT`, `PAUZA`, `POKRACUJ`, `CHYBA`, `KONEC`.
- **Log pracovníka** `worker-N.log`: `START`, `ULOHA_START`, vybraná `RESENI` (prvních 50 a pak každé tisící), `ULOZENI_PLNE`, `ULOHA_KONEC`/`ULOHA_PRERUSENA`, `CHYBA`, `KONEC`.
- **Formát řádku:** `RRRR-MM-DD HH:MM:SS.mmm | <proces> | <UDALOST> | <text>`; každý zápis se ihned odesílá na disk metodou `flush()`. Logy tříd `Log` (`src/log_manager.py`) zůstávají ve složce `logs/` k nahlédnutí; po úspěšném dokončení je na konci `KONEC`.
- **Projekt:** `Project.save(path_value)` zapíše JSON přímo do souboru `path_value` pomocí `with open(...)`. Při každé změně v menu aplikace automaticky ukládá do aktuálního souboru (výchozí `data/project.json`); `MenuBase.save()` před zápisem znovu zvaliduje všechny existující rozpisy (`Project.med_check`), takže změna minima, maxima nebo pravidel se hned projeví v jejich stavu. Při načtení `Project.from_dict` rozpisy také znovu zvaliduje (i když byl soubor upraven ručně). Poškozený JSON se odmítne s chybou a aplikace začne prázdným projektem (původní soubor nepřepíše, dokud uživatel neprovede změnu).

## 3.7 Rozšiřitelnost

- **Nové pravidlo:** přidat položku do `Project` / JSON, převod v `build_config`, obsluhu v `solver.py` (statická do `med_team_ok`, dynamická do `med_add_team`/`_check_add`) a kontrolu v `med_check` i `validation.med_check_teams`, případně položku v menu `P` (`RuleMenu`).
- **Nový výstup:** přidat funkci do `schedule_export.py` a zavolat z `ScheduleMenu.export`.
- **Změna kalendářních časů:** časy jsou na jednom místě v `output._ics_event` (`07:00`, `19:00`).
- **Běžné variace bez zásahu do kódu:** jiní lékaři, telefony/e-maily, výběr kvalifikací z katalogu, dostupnost, volna, individuální týdenní úvazky (minimum a maximum každého lékaře), počty na směnách, vztahy, preference i období se mění jen v interaktivním menu. Pro přidání nové kvalifikace do nabídky se doplní položka do `QUALIFICATION_CATALOG` v `src/project.py`.

---

# 4. Popis běhu aplikace

## 4.1 Spuštění a načtení projektu

`main.py` zavolá `app.run_app()`. Ta zjistí složky (`data`, `logs`, `outputs`; volitelně lze jako tři argumenty příkazové řádky předat jiné cesty – používají to testy), spustí vstupní vlákno `_input_thread` a vytvoří `App`. To se podívá na `data/project.json`: pokud existuje, načte projekt; jinak začne prázdný projekt **bez jakýchkoli dat**. Následuje úvodní obrazovka a hlavní menu. Po startu se nic nepočítá.

## 4.2 Vytvoření rozpisu (hlavní scénář)

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant R as ScheduleMenu (menu_schedules.py)
    participant P as Project
    participant C as Controller
    participant W as Pracovní procesy
    participant H as Hledač / Kontrola
    U->>R: R → N, období, výběr lékařů, potvrzení
    R->>P: build_attempts(start, day_count, selected_ids, processes)
    P-->>R: seznam pokusů (Config + případné upozornění)
    loop za každý pokus, dokud nenajde řešení
        R->>R: config.settings = {"rezim": ("LIMIT", 1), "procesy": N}
        R->>C: prepare_run(config), start_run()
        C->>H: med_candidates(config), med_tasks(config, target_tasks)
        H-->>C: kandidáti, úkoly (prefixy), hotové rozpisy, případný důvod
        alt nejsou úkoly nebo je hned dosažen limit
            C-->>R: souhrn HOTOVO (BEZ_RESENI / LIMIT / HOTOVO)
        else existují úkoly
            C->>W: Process.start() pro N pracovníků, fronta úkolů + sentinely
            loop dokud běží (wait_run)
                U->>R: s / p / o / r / x / k
                R->>C: dem_status / pause_event / resume / restart / stop_active / shutdown
                C->>W: Event pauza / konec
                W->>C: dávky řešení, stav, uloha_hotova (fronta výsledků)
                C->>C: check_run() – odebírání zpráv, timeout, limit, konec
            end
            C-->>R: souhrn HOTOVO
        end
    end
    alt bylo nalezeno řešení
        R->>P: add_result(start, day_count, selected_ids, první tým, skóre, notes=[upozornění])
        P->>H: med_check (přes validation.med_check_teams)
        P-->>R: Schedule (uloženo, zkontrolováno)
        R->>P: save() → data/project.json
        R-->>U: tabulka rozpisu (včetně červeného upozornění, pokud je)
    else žádné řešení ani po záložních pokusech
        R->>H: med_diagnose(poslední config)
        H-->>R: seznam chybějících směn a důvodů
        R-->>U: výpis „Kde chybí lékaři…“ (rozpis se neukládá)
    end
```

Po dokončení se `run.stored` projde: první řešení se vždy uloží jako nový `Schedule` (s ID, názvem „Rozpis č. N“, obdobím, vybranými lékaři, sestavami, skóre a případnými poznámkami `notes`). Protože aplikace vždy automaticky hledá první platný rozpis (LIMIT 1), ukládá se právě jedno řešení. Počet nalezených řešení se zobrazí z vlastnosti `run.nocturnalCounter`.

Při plných týdnech `build_attempts` připraví až čtyři pokusy: (1) ideální spravedlivé rozdělení podle individuálních úvazků (minima + cílové meze z `med_week_bounds`), (2) rozpis jen s dodržením minim a maxim (bez přesné spravedlnosti), (3) spravedlivé rozdělení bez minim (když minima nejdou splnit všem) a (4) rozpis jen s maximy. Každý záložní pokus nese upozornění, které se uloží do `Schedule.notes` a zobrazí se červeně v konzoli i v HTML reportu.

Každý pokus má časový limit (první ideální pokus 3 s, záložní 8 s **aktivního** času, bez pauzy): když vyprší a ještě není uložené žádné řešení, `wait_run` pokus přeruší (`stop_active`, důvod `TIMEOUT`) a `new_schedule` zkouší další způsob rozdělení. Pokud před hledáním `_count_reason` zjistí, že někdo nemůže splnit minimum (např. pravidlo `P → C` „min. 2 denní služby týdně“ u lékaře, který v posledním neúplném týdnu může jen jednou), nebo že si minima a maxima lékaře odporují (`_limit_reason`, např. minimum 3 směny proti pravidlu `P → C` max. 2 směny), pokus skončí okamžitě bez spuštění procesů.

## 4.3 Ovládání během generování

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant R as ScheduleMenu.wait_run
    participant C as Controller
    participant W as Pracovní procesy
    U->>R: s
    R->>C: dem_status()
    C-->>U: Stav: BĚŽÍ + tabulka (PID, stav, úloha, uzly, řešení)
    U->>R: p
    R->>C: pause_event() → pause_event.set(), stav = PAUZA
    W->>W: při nejbližším kontrolním kroku (do 256 kroků) čekají
    U->>R: s
    C-->>U: Stav: POZASTAVENO + procesy „pauza“
    U->>R: o
    R->>C: resume() → pause_event.clear(), stav = BEZI
    W->>W: pokračují od rozpracovaného stavu
    U->>R: r
    R->>C: restart() – zastaví starý běh a spustí nový od začátku
    U->>R: x
    R->>C: stop_active() – end_event.set(), pause_event.clear(), odebírání fronty, terminate/kill po 1,5 s
    C-->>R: stav PRIPRAVENO, run = None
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
    participant R as ScheduleMenu
    participant P as Project
    participant K as validation.med_check_teams
    U->>R: R → U → rozpis → P/O/V → den → směna → lékař
    R->>R: upraví kopii sestavy (přidání / odebrání / výměna)
    R->>P: med_check(rozpis)
    P->>P: build_config(aktuální pravidla)
    P->>K: med_check_teams(config, tymy)
    K-->>P: seznam konkrétních chyb a upozornění
    P-->>R: problems, score
    alt problems nejsou
        R->>P: save() → data/project.json
        R-->>U: „Přidán / odebrán / vyměněn…“ + nová tabulka
    else problems jsou
        R-->>U: výpis upozornění + otázka „Ponechat úpravu i s upozorněním? [A/N]“
        alt uživatel potvrdí A
            R->>P: save() → data/project.json (zdroj = ručně upraveno)
            R-->>U: tabulka s „CHYBÍ“ / upozorněními
        else uživatel zvolí N
            R->>P: obnoví původní sestavy, znovu zkontroluje
            R-->>U: „Úprava zrušena.“
        end
    end
```

Validátor `validation.med_check_teams` kontroluje: počet lékařů na směně (chybí / přebytek), duplicity v sestavě, dostupnost a zákazy, kvalifikační požadavky, dvojice `nesmi_spolu` a `spolu_jen`, společníky, `max_denne`, zákaz denní po noční, počty služeb (`celkem`/`tyden`, `vse`/`DENNI`/`NOCNI`), série (`max_dni`, `max_noci`) a **týdenní úvazky** – v každém plném týdnu minimum a maximum hodin každého lékaře (`Lékař … má v 1. týdnu 12 h, ale minimum je 24 h/týden.`). Při uložení projektu, načtení projektu, zobrazení, úpravě a exportu rozpisu se validace spustí znovu podle **aktuálních** úvazků a pravidel projektu – pokud uživatel minimum, maximum nebo pravidla později změnil, upozornění se okamžitě přepočítá; poznámky `notes` (o záložním spravedlivém rozdělení) se zachovají a jsou součástí `problems`.

## 4.5 Export a PDF

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant R as ScheduleMenu.export
    participant P as Project
    participant E as schedule_export
    participant V as output.med_calendar
    U->>R: R → E → rozpis → [H] jen HTML / [K] HTML + .ics
    R->>P: med_check(schedule)
    R->>E: med_export(project, schedule, outputs_dir, with_calendars)
    E->>E: smaže starou složku outputs/schedule-ID, vytvoří novou
    E->>E: med_write_html (HTML s tlačítkem window.print())
    E->>V: med_calendar pro všechny lékaře (jen při volbě K)
    V-->>E: calendar/Jmeno_Prijmeni.ics
    E-->>R: cesty k souborům (HTML, případně kalendáře)
    R->>E: med_open(html)
    E-->>U: HTML se otevře v systémovém prohlížeči
    R-->>U: výpis cest + návod k PDF
```

HTML obsahuje tlačítko **„Vytisknout / uložit jako PDF“** (`onclick="window.print()"`) a tiskové CSS (`@page`, skrytí tlačítka při tisku). V prohlížeči uživatel zvolí tisk → „Uložit jako PDF“. Tím vznikne PDF se správnou češtinou bez potřeby knihovny třetích stran. HTML se po exportu automaticky otevře pomocí standardního modulu `webbrowser` (funkce `med_open`); pokud se otevření nepodaří, aplikace vypíše cestu k ručnímu otevření.

## 4.6 Typické situace

- **První spuštění:** prázdný projekt, hlavní menu, tip „začni volbou L → P“. Žádná data se neukážou, dokud je uživatel sám nevytvoří.
- **Vytvoření lékařů:** `L → P` postupně přidá jméno, příjmení, telefon (validovaný, 6–15 číslic, povolené `+`, mezery, pomlčky, závorky), e-mail (validovaný tvar `jmeno@domena.tld`), čísla kvalifikací z tištěného katalogu (Enter = žádné) a maximum hodin týdně (násobek 12; Enter = bez maxima); minimum hodin týdně má nový lékař výchozí 24 h (0 = bez minima lze nastavit v `L → U`). Aplikace vypíše úvazek `min. 24 h/týden | max. …` a že **nový lékař může pracovat všechny dny – denní i noční směny**, a zeptá se `Chceš upravit dny, které může pracovat? [a/N]:` (výchozí ne = zůstanou všechny dny).
- **Dostupnost:** `D → U` (nebo hned po přidání, případně `L → U`) zobrazí seznam: denní směna 1–7 (pondělí–neděle) a noční směna 8–14 (pondělí–neděle). Uživatel zadá čísla dnů a směn, které lékař **může** pracovat (např. `1,2,3,8,9`, případně rozsahy `1-5,8-12`); zadaný výběr nahradí předchozí dostupnost – nic se nepřepíná. `Enter` ponechá současnou dostupnost, `Z` editaci zruší. Lze vybrat jen denní (např. `1-7`) nebo jen noční směnu (`8-14`), ale ne prázdný výběr. `D → V` přidá volno (např. 6. 1. 2026 pro Barboru); `D → P` zobrazí přehled všech lékařů.
- **Úprava lékaře a úvazek:** `L → U` nabídne číslované menu polí (1 jméno, 2 příjmení, 3 telefon, 4 e-mail, 5 kvalifikace, 6 minimum, 7 maximum, 8 dostupnost, `Z` zpět); změní se jen zvolené pole a hned se uloží. Minimum má nový lékař výchozí 24 h (0 = bez minima), maximum je nepovinné (`Enter` = ponechat, `-` = bez maxima); hodnoty musí být násobky 12 a maximum nesmí být menší než minimum téhož lékaře.
- **Pravidla:** `P → O` nastaví obsazení (např. denní všední 2, víkend 1, noční 2); `P → C` přidá např. David min. 2 týdně, Eva max. 3 týdně; `P → K` přidá požadavek „na denní směně alespoň 1 chirurg“; `P → D` přidá dvojici „Adam a Cyril nesmějí spolu“; `P → F` přidá preferenci; `P → V` vypíše úvazky lékařů a všechna pravidla. V menu `P` není žádná položka pro celkové minimum hodin.
- **Nový rozpis:** `R → N`, např. `4 → 2026-01-05 → 7 → Enter → Enter` vygeneruje první platný rozpis na 7 dní (jeden plný týden) se všemi lékaři (čtvrtá volba = vlastní období, dále začátek, počet dní, výběr lékařů a potvrzení). Po uložení se hned vypíše tabulka a počet hodin. Pro období kratší než 7 dní se týdenní úvazek nepoužije.
- **Úvazky a spravedlivé rozdělení:** například 4 lékaři, minimum 24 h/týden, maxima 24 / 48 / 36 / bez maxima, 14 směn v týdnu → 24 / 48 / 36 / 60 h (minima se naplní, pak se rozděluje spravedlivě do maxim, zbytek dostane lékař bez maxima). Když je v týdnu méně směn než lékaři × minimum (např. 4 lékaři, minimum 24 h, jen 7 směn), aplikace rozdělí směny rovnoměrně, označí rozpis „s upozorněními“ a červeně označí lékaře pod minimem.
- **Žádné řešení:** pokud některý den/směna nemá dostupné lékaře nebo součet maxim všech lékařů nestačí na pokrytí směn v plném týdnu, aplikace vypíše důvod (např. „V plném týdnu je potřeba 14 směn (168 h), ale součet maxim všech lékařů je jen 12 směn (144 h).“) nebo seznam problémů (např. pátek: chybí 2 lékaři). Uživatel může upravit dostupnost (`D`), pravidla (`P`), maxima lékařů (`L → U`) nebo přidat lékaře (`L`).
- **Ruční úprava:** `R → U` → `O` (odebrat) → den → směna → číslo lékaře → varování „chybí 1 lékař“ → `a` ponechat → tabulka ukáže `CHYBÍ (1)`. Později lze `P` (přidat) nebo `V` (vyměnit) doplnit jiného lékaře; pokud je úprava platná, uloží se bez varování. Po úpravě se znovu zkontrolují i týdenní minima a maxima.
- **Export a PDF:** `R → E` → číslo rozpisu → `[H]` jen HTML přehled (tisk/PDF), nebo `[K]` HTML přehled + kalendáře `.ics`; vznikne `outputs/schedule-ID/overview.html` a při volbě `K` i `calendar/*.ics`. HTML obsahuje tabulku **Počet hodin** (minimum/maximum týdně, hodiny po týdnech, zbylé dny, denní/noční celkem a celkem; pod minimem / nad maximem červeně) a případná červená upozornění, po exportu se automaticky otevře v prohlížeči a lze v něm uložit PDF. CSV se neexportuje.
- **Více projektů:** `S → U` uloží jako `data/moje_nemocnice.json` a přepne aktuální soubor; `S → N` načte jiný; `S → V` vytvoří nový prázdný.
- **Dvě instance:** druhé spuštění dostane jiné ID (čas + případné pořadové číslo), vytvoří vlastní logy a exporty; instance spolu nekomunikují.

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
| `os`, `sys` | Soubory, složky, cesty (`os.path`, `os.mkdir`, `os.listdir` – téma 13.7); `sys.argv` – téma 7.6. |
| `shutil` | Smazání staré složky exportu (`shutil.rmtree` – téma 13.7). |
| `webbrowser` | Automatické otevření exportovaného `overview.html` v prohlížeči (standardní modul Pythonu). |
| `unittest` | Automatické testy – téma 11 (jen ve složce `test/`). |

**Nepoužívané (odstraněné) moduly:** `re`, `itertools`, `collections`, `unicodedata`, `traceback`, `html`, `pathlib`, `tempfile`, `subprocess`, `contextlib`, `pickle`. Projekt nepoužívá binární soubory ani databázi. Pro otevření HTML v prohlížeči používá standardní modul `webbrowser`.

## 5.2 Interní protokol mezi procesy

### Fronta úkolů `tasks`

| Položka | Význam |
|---|---|
| `(order, prefix)` | `order` = 1..M; `prefix` = n-tice sestav pro první směny (sestava = n-tice indexů lékařů v `Config`). |
| `None` | Ukončovací značka pro jednoho pracovníka (vložena po všech úkolech). |

### Fronta výsledků `result_values`

| Zpráva | Kdo posílá | Význam |
|---|---|---|
| `("davka", worker_id, task_id, batch, total_in_task)` | pracovník | `batch` = seznam dvojic `(schedule, score)` (může být prázdný – jen aktualizace počtu); `total_in_task` = kumulativní počet řešení v úloze. |
| `("stav", worker_id, data_values)` | pracovník | `data_values`: `stav` (`ceka`/`hleda`/`hotovo`), `uloha`, `uzly`, `nalezeno`. Ředitel pro tabulku používá vlastní přijaté počty. |
| `("uloha_hotova", worker_id, task_id)` | pracovník | Úloha dokončena normálně (nikoli přerušena); ředitel zvýší `tasks_done`. |
| `("chyba", worker_id, text)` | pracovník | Text výjimky (`str(error)`); ředitel zastaví ostatní a běh ukončí s důvodem `CHYBA`. |

### Sdílené objekty

| Objekt | Typ | Význam |
|---|---|---|
| `pause_event` | `multiprocessing.Event` | Nastaveno = pozastaveno. |
| `end_event` | `multiprocessing.Event` | Nastaveno = ukončit práci (limit, timeout, chyba, restart, přerušení, konec). |
| `slot` | `multiprocessing.Value("i", …)` | `-1` = ukládat vše; `0` = jen počítat; kladné = zbývající kapacita. |

### Datové formáty souborů

- **Projekt** `data/*.json`: UTF-8 JSON, schéma v kapitole 7.6.
- **Log:** text UTF-8, řádky `čas | proces | UDÁLOST | text`.
- **HTML:** `overview.html`, UTF-8, inline CSS, tiskové tlačítko, tabulky po dnech, tabulka **Počet hodin** (Lékař, Minimum/týden, Maximum/týden, 1. týden, 2. týden, …, Zbylé dny, Denní celkem, Noční celkem, Celkem hodin; pod minimem / nad maximem červeně), červený box s upozorněním (`notes`) a přehled lékařů se **samostatnými sloupci Telefon a E-mail**.
- **ICS:** `calendar/Jmeno_Prijmeni.ics` (mezery ve jméně jsou nahrazeny podtržítkem), UTF-8 s CRLF, `VCALENDAR` pro každého lékaře projektu, události `VEVENT` s `UID`, `DTSTAMP`, `DTSTART`, `DTEND`, `SUMMARY`, `DESCRIPTION`; plovoucí místní čas (bez `Z`/`TZID`), denní 07:00–19:00, noční 19:00–07:00 následujícího dne. Jde o ruční zápis textu podle RFC 5545 bez externí knihovny.

## 5.3 Platforma a spouštění

- **Windows:** `bin\run.bat` přepne kódovou stránku na UTF-8 (`chcp 65001`), nastaví `PYTHONIOENCODING`/`PYTHONUTF8`, zkusí `py -3`, jinak `python`. Procesy se spouštějí metodou `spawn` – proto je v `main.py` blok `if __name__ == "__main__":`; projekt se spouští vždy přes `main.py` (ne přímo `src/app.py`). Předávané objekty jsou jednoduché třídy a datové struktury, které Python umí mezi procesy předat. Žádné pevné cesty k diskům.
- **macOS/Linux:** `bin/run.sh` použije `python3`/`python`; výchozí metoda na macOS je také `spawn`, takže chování je stejné jako na Windows a bylo možné ho testovat.
- **Cesty:** výchozí složky se počítají z umístění zdrojových souborů (`PROJECT_ROOT` v `src/controller.py`), takže aplikace funguje bez ohledu na aktuální pracovní složku. `bin` skripty se navíc samy přesunou do kořene projektu. Projekt se spouští souborem `main.py` (v PyCharmu nebo přes `bin/run.*`), ne přímo `src/app.py`.
- **Kódování:** všechny textové soubory UTF-8; JSON se čte/zapisuje s `encoding="utf-8"`.

## 5.4 Co projekt nepoužívá

- **Databáze:** nepoužívá se. Data jsou v JSON souborech; výsledky v paměti a v exportech. Nemá smysl uvádět E-R model ani DDL.
- **Síťová komunikace:** nepoužívá se. Žádné sockety, porty, adresy, firewall. Komunikace mezi procesy je lokální (fronty, sdílená paměť OS).
- **Externí služby, hardware, webový server:** nepoužívají se. HTML je statický soubor bez serveru; otevírá se v systémovém prohlížeči.
- **Import/export:** vstupem jsou data zadaná v menu (ukládaná do JSON); výstupem HTML a případně `.ics` (formáty výše a v kapitole 8.5).

## 5.5 Přehled použitých konstrukcí z výuky

Tato podkapitola shrnuje, které konstrukce jazyka Python projekt používá a odkud jsou z výuky PV (kurz PV C4abc, Moodle). Všechny jsou na úrovni probraných témat; žádný kód nepoužívá knihovny ani konstrukce mimo výuku.

| Téma Moodle | Konkrétní konstrukce v projektu | Kde v kódu |
|---|---|---|
| 1. Basics | proměnné, podmínky `if/elif/else`, cykly `for`/`while`, `range()`, `input()`, `print()`, formátování `%`, funkce | `app.py`, `menu_base.py`, `menu_rules.py`, `menu_schedules.py`, `project.py` |
| 2. Errors and Exceptions | `try/except`, `raise ValueError(...)`, `SystemExit`, `print(error)`, validace vstupů; vlastní třídy výjimek se nepoužívají | `project.py`, `menu_base.py`, `app.py`, `controller.py` |
| 3. Collections | `list`, `tuple`, `set`, `dict`, seznamové/slovníkové/množinové komprehenze, `sorted`, `min`, `max`, `sum`, `any` | `project.py`, `solver.py`, `validation.py`, `controller.py` |
| 4. String processing | metody řetězců (`strip`, `split`, `join`, `replace`, `lower`, `startswith`, `isdigit`), vlastní převod diakritiky slovníkem `DIACRITICS`; regulární výrazy ani SQL se nepoužívají | `configuration.py`, `project.py`, `menu_*.py`, `output.py` |
| 5. Object oriented programming | třídy, `__init__`, atributy, metody, `@property`, `@classmethod`, `isinstance` | `project.py`, `configuration.py`, `controller.py`, `solver.py`, `schedule_export.py` |
| 6. Closure | vnořené funkce: `check_controls` a `search_action` v `med_search`, `send_state`, `send_lines` a `state_callback` v `med_worker` (používají proměnné z okolí) | `solver.py`, `worker.py` |
| 7. Modul, Package | balíček `src/`, importy mezi moduly, `if __name__ == "__main__":` v `main.py`, `sys.argv` pro volitelné cesty v `run_app` | `main.py`, `app.py`, `src/__init__.py` |
| 8. Dědičnost, Interface | vícenásobná dědičnost mixinů: `App(MenuBase, RuleMenu, ScheduleMenu)` a `Controller(MessageMixin, StatusMixin)`; `super()` se nepoužívá | `app.py`, `controller.py`, `menu_base.py`, `menu_rules.py`, `menu_schedules.py`, `controller_status.py`, `run_messages.py` |
| 9. Coroutine, Generator | generátory `yield` při hledání a vlastní generátor kombinací `med_combinations`; coroutiny se nepoužívají | `solver.py` |
| 10. Lambda | `map(str, ...)` na jednom místě; `lambda` se v kódu nepoužívá | `project.py` |
| 11. Unit testing | `unittest.TestCase`, `setUp/tearDown`, `assertEqual`, `assertRaises`, `subTest`, 111 testů | `test/` |
| 12. Parallel programming | `multiprocessing.Process`, `Queue`, `Event`, `Value` (téma 12.12), `threading.Thread`, `queue.Queue`, pauza/restart/ukončení, sdílený `Value` pro počet volných míst | `controller.py`, `controller_status.py`, `run_messages.py`, `worker.py`, `app.py` |
| 13. Práce se souborovým systémem | textové soubory `with open(...)`, `json`, `os.path`, `os.mkdir`, `os.listdir`, `shutil.rmtree`; binární soubory, `pickle`, XML ani databáze se nepoužívají | `project.py`, `output.py`, `schedule_export.py`, `log_manager.py`, `configuration.py` |

**Vysvětlení několika drobných detailů (pro obhajobu):**

- **`queue.get(timeout=0.2)` a `queue.Empty`:** fronta se ptá na další řádek nebo zprávu nejvýše 0,2 s (v `wait_run` 0,1 s). Když nic nepřijde, Python vyhodí výjimku `queue.Empty`; aplikace ji zachytí a mezitím zkontroluje, jestli výpočet ještě běží. Nečeká tedy napevno a program nezamrzne.
- **`thread.daemon = True`:** vstupní vlákno čte klávesnici po celou dobu běhu programu. Označení `daemon` znamená, že když skončí hlavní program, nesmí toto pomocné vlákno blokovat ukončení aplikace. Je to obyčejná vlastnost objektu `threading.Thread`.
- **`timedelta`:** slouží k přičítání dnů k datu (např. `start + timedelta(days=7)` = za týden). Datum se ukládá jako objekt `date`, textově se vypisuje přes `strftime` a načítá přes `strptime` (ukázka `datetime` je v Moodle v tématu 13.6).
- **`multiprocessing.Value("i", hodnota)`:** sdílené celé číslo mezi procesy (téma 12.12). Používá se pouze pro počítadlo volných míst `slot`; hodnota se čte a zapisuje vlastností `.value`.
- **`multiprocessing.Event`:** synchronizační příznak (téma 12.13). `pause_event.is_set()` znamená pauzu, `end_event.is_set()` znamená konec; pracovníci se podle toho zastaví.
- **`multiprocessing.Queue` a `queue.Queue`:** fronta zpráv. `multiprocessing.Queue` spojuje hlavní proces s pracovními procesy (téma 12.12/12.13), `queue.Queue` spojuje vstupní vlákno s hlavním vláknem (téma 12.14 – producent a konzument).
- **`@property` a `@classmethod`:** `@property` umožňuje číst hodnotu jako atribut (např. `doctor.name`, `schedule.is_valid`, `run.nocturnalCounter`), i když se počítá metodou; `@classmethod` je metoda třídy (`Project.load(...)`, `Doctor.from_dict(...)`). Obě anotace jsou z Moodle 5.19–5.22.
- **`with open(...) as file_name:`:** bezpečné otevření souboru, které ho po skončení bloku samo zavře (téma 13.1–13.2).
- **Automatické otevření HTML (`webbrowser`):** po exportu se `overview.html` sám otevře v systémovém prohlížeči pomocí standardního modulu `webbrowser` (funkce `med_open` v `schedule_export.py`). Je to jediná funkce nad rámec výukových témat, kterou uživatel výslovně vyžaduje; modul je součástí standardní knihovny Pythonu.

**Pracovní názvy podle zadání:** veřejné funkce v modulech mají jednotný prefix `med_` (např. `med_check`, `med_export`), v kódu jsou dále `hospitalOctopus` (alias třídy `Controller` a atribut v `App`), `PEN_GUINE_MODE` (výchozí `"LIMIT 1"`, v `new_schedule` se z něj sestaví režim), `nocturnalCounter` (vlastnost běhu vracející `found_total`, použitá v `new_schedule`), metody stavu s prefixem `dem_` (`dem_status`, `dem_workers`) a jméno pracovního procesu `_stethoscope_worker_N`.

**Co projekt záměrně nepoužívá:** regulární výrazy, `itertools`, `collections.deque`, `unicodedata`, `traceback`, `html`, `pathlib`, `tempfile`, `subprocess`, `contextlib`, `pickle`, binární soubory, XML, databázi, síť ani asyncio. Všechny tyto části byly při zjednodušení odstraněny nebo nahrazeny jednoduchými prostředky z výuky (např. vlastní převod diakritiky slovníkem, vlastní generátor kombinací, vlastní `med_html` pomocí `replace`).

---

# 6. Právní a licenční aspekty

## 6.1 Obecné právní a licenční aspekty

- **Autorství a AI:** Projekt zpracovala Anastasiia Liashenko jako školní práci s využitím AI. Při návrhu, refaktoringu a vysvětlování kódu byla použita AI (umělá inteligence) jako nástroj; nejde o převzatý kód třetí strany. Autorka projektu nese za kód odpovědnost podle pravidel kurzu (Moodle: „Používání AI“) a před odevzdáním si musí být schopna každou část kódu vysvětlit. Přesné rozdělení podílu AI a autorky je v kapitole 6.2.
- **Převzatý kód:** projekt neobsahuje žádný převzatý kód třetích stran ani knihovny třetích stran, proto není potřeba složka `/lib` ani `/vendor`. Myšlenka použití `multiprocessing` a synchronizačních primitiv vychází ze školního tématu 12 (Paralelní programování); všechny řádky kódu byly napsány a upraveny přímo pro tento projekt.
- **Licence standardní knihovny:** standardní knihovna Pythonu je distribuována pod licencí PSF (Python Software Foundation License); Python samotný není součástí odevzdávaného projektu.
- **Účel použití:** projekt vznikl jako školní práce; kód lze použít pro studijní a výukové účely, další použití je možné pouze se souhlasem autorky.
- **Osobní údaje:** aplikace ukládá jen to, co do ní uživatel sám zadá (jméno, příjmení, telefon, e-mail, kvalifikace, dostupnost). Telefon a e-mail jsou osobní údaje – ukládají se pouze lokálně do `data/*.json` a do exportovaného HTML (kde jsou v samostatných sloupcích); nikam se neodesílají. Jména a kontakty v testech jsou smyšlené/ilustrativní.
- **Ochrana souborů:** aplikace zapisuje jen do složek `data/`, `logs/`, `outputs/` (a do uživatelem zadané složky pro export) v rámci projektu; nesahá na systémové soubory. Název souboru projektu se čistí funkcí `med_file`.
- **Odpovědnost:** program je školní ukázka plánování; pravidla jsou modelová a nemusejí odpovídat skutečným zdravotnickým ani pracovněprávním předpisům. Autorka neodpovídá za použití výstupů v reálném provozu.
- **Ochranné známky:** Windows, Google, Outlook, Apple Kalendář apod. jsou ochrannými známkami svých vlastníků; jsou zmíněny jen pro vysvětlení, kam lze `.ics` importovat.
- **Známá omezení:** viz kapitola 11.

## 6.2 Přesné rozdělení: co je dílem AI a co odpovídá schopnostem autorky

Celý výsledný kód prošel AI: AI pomáhala s návrhem architektury, psala a přepisovala kód (refaktoring, zjednodušování, odstraňování nepotřebných částí) a sestavovala testy. Autorka projektu zadávala požadavky, rozhodovala o podobě aplikace, ověřovala chování, upravovala texty a dokumentaci a je odpovědná za vysvětlení kódu. Proto žádný soubor nelze označit jako „napsaný zcela bez AI“. Níže je ale přesně rozděleno, které části přesahují úroveň, kterou autorka zvládá sama podle učiva Moodle (jsou tedy dílem AI), a které části by autorka naopak dokázala napsat sama a rozumí jim.

### A. Části, které jsou dílem AI a přesahují samostatné schopnosti autorky

Tyto části jsou nad rámec běžného učiva PV (témata 1–13) a jejich algoritmus či technické detaily byly vytvořeny AI. Autorka jim rozumí na obecné úrovni (co dělají a proč), ale neměla by tvrdit, že je napsala sama:

| Soubor | Konkrétní funkce / metody | Proč je to dílem AI |
|---|---|---|
| `src/solver.py` | celý soubor: `med_combinations`, `State`, `_rule_groups`, `_prepare_rest`, `_prepare_doctor_rest`, `_prepare_priorities`, `_limit_conflict`, `_limit_reason`, `_count_reason`, `_shift_count_text`, `med_can_work`, `med_team_ok`, `med_candidates`, `_check_add`, `med_add_team`, `med_remove_team`, `med_check`, `med_score`, `med_search`, `med_find_all`, `med_day_possible`, `_static_reason`, `med_reason`, `med_tasks` | Backtracking s přírůstkovým počítáním pravidel, prořezáváním větví podle kapacity konkrétního lékaře, prioritním pořadím kandidátů, statickou kontrolou splnitelnosti minim a rozporu min/max a dělením stromu na disjunktní úlohy je algoritmicky náročný a nad úroveň běžných cvičení z Moodle. |
| `src/worker.py` | `med_worker` (celý soubor) | Pracovní proces s frontami, dávkováním řešení, sdíleným počítadlem `slot`, průběžným hlášením stavu a ošetřením přerušení. |
| `src/controller.py` | `Settings`, `med_settings`, `Run`, `Controller` (zejména `prepare_run`, `start_run`, `_stop_processes`, `_close_queues`, `_close_run`, `check_run`, `stop_active`, `shutdown`, `_determine_reason`) | Řízení paralelních procesů, časovač a timeout, limit počtu řešení, bezpečné zastavení (`terminate`/`kill`), uzavírání front, skládání souhrnu běhu. |
| `src/run_messages.py` | `MessageMixin` (`_initial_solutions`, `_receive_batch`, `_process_message`, `_select_message`, `_check_exit_codes`) | Protokol zpráv mezi procesy, kumulativní počítání řešení, naplnění `max_store`, reakce na chyby a pád procesu. |
| `src/controller_status.py` | `StatusMixin` (`dem_status`, `dem_workers`), `med_text`, `med_max_text`, `med_mode_text`, `med_store_text` | Formátování průběžného stavu běhu a tabulky pracovních procesů. |
| `src/validation.py` | `med_check_teams`, `med_diagnose` (celý soubor) | Rozsáhlý validátor všech pravidel (včetně týdenních úvazků) a diagnostika chybějících směn s konkrétními českými hláškami. |
| `src/schedule_export.py` | `_html_page`, `med_write_html`, `_calendar_config`, `med_export`, `med_open` | HTML stránka s CSS a tiskovým tlačítkem, tabulka hodin po týdnech s červeným zvýrazněním a červenými upozorněními, orchestrace exportu (volitelné kalendáře) a otevření prohlížeče. |
| `src/menu_schedules.py` | `ScheduleMenu.new_schedule` – řízení pokusů o spravedlivé rozdělení podle úvazků, záložní pokusy a ukládání upozornění | Automatické zkoušení několika způsobů rozdělení (spravedlivé meze → minima a maxima → spravedlivé bez minim → jen maxima) a rozhodování, kdy zobrazit červené upozornění. |
| `src/output.py` | `med_calendar`, `_ics_event`, `_ics_text_value`, `_safe_name`, `med_day_date` | Ruční zápis kalendáře `.ics` podle RFC 5545 – escapování textu, CRLF, `UID`, plovoucí místní časy. |
| `src/project.py` | `Project.build_config` (převod projektu na pravidla hledače včetně individuálních týdenních úvazků), `med_week_bounds` (water-filling spravedlivé rozdělení s individuálními minimy a maximy), `Project.build_attempts` (plán záložních pokusů), `_ids_to_indexes`, `_indexes_to_ids`, `med_check`, `med_range_days`, `Project.from_dict` (včetně migrace starého globálního minima a revalidace rozpisů) | Mapování uživatelských pravidel na vnitřní pravidla hledače, výpočet spravedlivých mezí s různými minimy a plánování záložních pokusů je složitější logika. |
| `src/configuration.py` | `Config`, `Rule` | Datový model, kterému rozumí hledač (včetně pomocných cache pro solver). |
| `test/helpers.py`, `test/test_solver.py`, `test/test_parallel.py`, `test/test_validation.py`, `test/test_workload.py` | scénáře VO1, VT2, VU3, O4V, R5X, `large_config`, testy paralelního běhu, validátoru a spravedlivého rozdělení podle úvazků | Testovací scénáře a testy složitého enginu a algoritmu rozdělení byly sestaveny s AI. |

### B. Části na úrovni učiva Moodle, které autorka zvládá vysvětlit a mohla by napsat sama

Tyto části používají jen konstrukce z probraných témat (proměnné, podmínky, cykly, kolekce, řetězce, jednoduché třídy, výjimky, soubory, základy `unittest`) a odpovídají úrovni dosavadních školních projektů autorky. V odevzdaném kódu byly také napsány nebo upraveny s AI, takže správná formulace je: „těmto částem rozumím a dokázala bych je napsat sama“, nikoli „napsala jsem je bez pomoci“:

| Soubor | Konkrétní části | Co to vyžaduje za znalosti |
|---|---|---|
| `src/project.py` | `Doctor`, `Schedule` a jednoduché metody `Project`: `find_doctor`, `find_schedule`, `_validate_names`, `_check_hours_pair`, `add_doctor`, `update_doctor`, `delete_doctor`, `set_availability`, `set_shift`, `set_min_hours`, `set_max_hours`, `doctor_workload_text`, `add_day_off`, `delete_day_off`, `required_for`, `med_date`, `med_period`, `med_days`, `med_to_date`, `med_day_names`, `med_range`, `med_qual`, `med_catalog`, `med_numbers`, `med_quals`, `med_phone`, `med_email`, `med_file`, `med_min_hours`, `med_max_hours` | Třídy a objekty, seznamy, slovníky, množiny, podmínky, cykly, práce s řetězci a datumy, jednoduché validační funkce s `raise ValueError`. |
| `src/project.py` | `Project.save`, `Project.load`, `to_dict`, `from_dict` (jednoduché načtení/uložení JSON), `med_projects` | Práce se soubory (`with open`), modul `json`, modul `os`. |
| `src/configuration.py` | `med_strip`, `med_mkdir`, `med_doctors`, slovník `DIACRITICS` | Cykly, slovník, řetězce, rekurze při vytváření složky. |
| `src/menu_base.py` | vstupní a pomocné metody `read_line`, `ask`, `ask_int`, `ask_date`, `ask_shift`, `ask_range`, `ask_max_hours`, `parse_choice`, `save`, `pick_doctor`, `pick_doctors`, `show_catalog`, `ask_contact`, `ask_quals`, `ask_int0`, `pick_qual`; menu lékařů (`menu_doctors`, `show_doctors`, `add_doctor`, `edit_doctor`, `delete_doctor`); menu dostupnosti (`menu_availability`, `edit_availability`, `add_day_off`, `delete_day_off`, `show_availability`) | Smyčky menu, `input()` přes frontu, podmínky, formátování výstupu, výběr dnů do množiny. |
| `src/menu_rules.py` | celý soubor (`RuleMenu`: menu pravidel, počtů, sérií, vztahů, kvalifikací a preferencí, výpis úvazků lékařů) | Ukládání pravidel do seznamů slovníků, výběr čísly, výpis a mazání podle pořadí. |
| `src/menu_schedules.py` | `menu_schedules`, `pick_period`, `pick_schedule`, `show_schedule`, `delete_schedule`, `export` (výpis a export), `edit_schedule`, `edit_shift` (jednoduchá úprava seznamu sestav) | Práce s datem (`date`, `timedelta`), seznamy, podmínky, jednoduchý výběr z menu. |
| `src/app.py` | `_input_thread`, `App.__init__` (načtení projektu), `intro`, `menu`, `run`, `help`, `menu_project`, `load_project`, `run_app` | Základní smyčka programu, `try/except`, práce se soubory a složkami, `sys.argv`, vlákno `threading.Thread` (základní použití). |
| `src/log_manager.py` | `Log` (`__init__`, `write_entry`, `close`) | Otevření souboru, zápis řádku, `flush()`, zavření souboru. |
| `src/schedule_export.py` | `med_table`, `med_hours`, `_export_doctor`, `_date_value`, `_cell_values` (textová tabulka rozpisu a počty hodin) | Seznamy, cykly, zarovnávání řetězců, podmínky, jednoduché počítání hodin (počet směn × 12 h). |
| `src/output.py` | `med_html`, `med_time` | Řetězcové metody `replace`, formátování času. |
| `test/` | `test_project.py` (validace vstupů, JSON roundtrip, pomocné funkce), `test_app.py` (menu, dostupnost, úvazek, průchod aplikací), `test_output.py`, `test_schedule_export.py` | `unittest.TestCase`, `assertEqual`, `assertRaises`, příprava dočasné složky. |

**Zvlášť ke kalendáři `.ics`:** generování kalendářů v `src/output.py` (`med_calendar`, `_ics_event`, `_ics_text_value`, `_safe_name`, `med_day_date`) je dílem AI. Ruční zápis formátu RFC 5545 včetně escapování textu, CRLF řádků, `UID` a plovoucího místního času není součástí učiva Moodle. Autorka rozumí tomu, že výsledkem je textový soubor `BEGIN:VCALENDAR` … `BEGIN:VEVENT` … `END:VCALENDAR`, který lze importovat do kalendáře, ale kód samotný byl vytvořen AI.

**Doporučení k obhajobě:** u částí z tabulky A je správné říci, že vznikly s AI a autorka jim rozumí na úrovni „co to dělá a proč“; u částí z tabulky B může autorka vysvětlit každý řádek a případně je předvést i bez AI. Dokumentace ani kód netvrdí, že konkrétní soubor napsala autorka zcela sama.

---

# 7. Konfigurace

## 7.1 Obecně

Hlavní způsob konfigurace je **interaktivní menu** (kapitola 8.4). Vše, co uživatel zadá, se ukládá do projektu `data/project.json`; při dalším spuštění se projekt automaticky načte. Před spuštěním aplikace nejsou v `data/` žádná data – vytvářejí se až prací uživatele.

Obecná pravidla zadávání:

- Klávesy menu a krátké příkazy se porovnávají **bez ohledu na velikost písmen a diakritiku** (`_normalize_key` v `src/menu_base.py` používá `med_strip`; stejnou normalizaci používá i `med_numbers` v `src/project.py`).
- Jména a příjmení lékařů se ukládají tak, jak je uživatel zadá (trimované); dvojice jméno+příjmení musí být v projektu **unikátní** (porovnává se bez diakritiky a velikosti písmen). Prázdné jméno/příjmení není povoleno.
- **Telefon a e-mail jsou dva samostatné povinné údaje** (žádný Instagram). Telefon se validuje (`med_phone`: jen číslice, `+`, mezery, pomlčky, závorky; 6–15 číslic), e-mail se validuje (`med_email`: tvar `jmeno@domena.tld`). Při úpravě lékaře prázdný vstup znamená **ponechat** současnou hodnotu; neplatný vstup se odmítne a dotaz se opakuje.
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
- **Úvazek:** každý lékař má vlastní **minimum hodin týdně** `min_hours` (výchozí 24 h, násobek 12, 0 = bez minima) a nepovinné **maximum hodin týdně** `max_hours` (`L → P` nového lékaře, `L → U` pole 6 a 7; násobek 12, prázdné/`-` = bez maxima). Maximum lékaře nesmí být menší než jeho minimum; při změně minima aplikace odmítne hodnotu, která by byla větší než maximum téhož lékaře (`Maximum lékaře (… h/týden) je menší než jeho minimum (… h/týden).`). Obojí platí jen pro plné 7denní týdny od začátku období (viz 7.5). Staré projekty s globálním `min_hodiny` se při načtení převedou: lékaři bez vlastního `min_hodiny` dostanou hodnotu ze starého společného minima (nový lékař vždy výchozí 24 h).
- Data se ukládají automaticky po každé změně; hláška `POZOR: projekt se nepodařilo uložit` znamená problém se zápisem (práva/disk).

## 7.2 Formáty vstupů v menu

| Vstup | Přijímané hodnoty | Příklady |
|---|---|---|
| Datum | `RRRR-MM-DD`, `D.M.RRRR`, `DD.MM.RRRR`, `D/M/RRRR` | `2026-01-05`, `5.1.2026`, `05.01.2026` |
| Telefon | neprázdný; číslice, `+`, mezery, pomlčky, závorky; 6–15 číslic | `+420 777 123 456`, `777-123-456` |
| E-mail | neprázdný; tvar `něco@něco.tečka` | `adam@email.cz` |
| Kvalifikace | čísla z katalogu 1–10, čárky/mezery, rozsahy; Enter = žádné (při přidání) / ponechat (při úpravě); `-` = smazat | `1`, `1,3`, `2-4` |
| Minimum hodin týdně | násobek 12 od 0 do 168 (0 = bez minima); Enter = ponechat současné | `24`, `36`, `0` |
| Maximum hodin týdně | násobek 12 od 12 do 168, nejméně minimum téhož lékaře; Enter = ponechat / bez maxima (při přidání), `-` = bez maxima (při úpravě) | `24`, `48`, `-` |
| Výběr dnů, které lékař může | čísla 1–14 (1–7 denní po–ne, 8–14 noční po–ne), rozsahy; Enter = ponechat současnou dostupnost, `z` = zrušit | `1,2,3,8,9` (denní po–st, noční po–út), `1-5,8-12` (všední dny i noci), `8-14` (jen noční) |
| Rozsah dnů pro pravidla | `v`/`vse` = všechny dny, `vs`/`vsedni` = všední dny, `vi`/`vikend` = víkend | `vse`, `vsedni`, `vikend` |
| Směna | `d`/`day_shift` = denní (index 0), `n`/`night_shift` = noční (index 1) | `d`, `n` |
| Volba lékařů | čísla ze zobrazeného seznamu, rozsahy, čárky; Enter = všichni (kde je to výchozí) | `1`, `1,3`, `1-3`, `2,4-5` |
| Volba v menu | jedno písmeno/číslo podle nabídky; `z` = zpět; Enter = výchozí hodnota (kde je uvedena) | `l`, `r`, `n`, `z` |

## 7.3 Lékaři a dostupnost

- `Doctor.availability[0]` = množina dnů v týdnu (0 = pondělí … 6 = neděle) pro **denní** směnu; `Doctor.availability[1]` pro **noční** směnu. Výchozí hodnota po přidání lékaře je `{0..6}` pro obě směny (může pracovat kdykoli); `availability_text()` proto pro výchozí stav vypíše „všechny dny (denní i noční)“.
- **Invariant:** alespoň jedna z množin `availability[0]`, `availability[1]` musí být neprázdná. Jinak by lékař nemohl pracovat nikdy; `Project.set_availability` (i `set_shift`) takovou změnu odmítne výjimkou `ValueError` („Musíš vybrat alespoň jeden den alespoň pro denní nebo noční směnu.“). Naopak jedna směna může být prázdná úplně (např. lékař může jen denní – vybere se `1-7`, noční zůstane prázdná).
- Editor dostupnosti (`D → U`, hned po přidání lékaře nebo `L → U`) zobrazí seznam: `Denní směna (1–7): 1 = po, 2 = út, …, 7 = ne` a `Noční směna (8–14): 8 = po, …, 14 = ne`, plus řádek „Nyní může pracovat: …“. Uživatel zadá čísla (1–7 denní, 8–14 noční, případně rozsahy) dnů, které lékař **může** pracovat; zadaný výběr nahradí předchozí dostupnost. `Enter` ponechá současnou dostupnost (u nového lékaře tedy všechny dny), `Z` (nebo `Q`) editaci zruší bez uložení. Prázdný výběr není možné zadat (prázdný vstup znamená ponechat); neplatné číslo se vypíše a dotaz se opakuje.
- Po přidání lékaře aplikace nejdřív vypíše, že nový lékař může pracovat všechny dny – denní i noční směny – a teprve potom se zeptá `Chceš upravit dny, které může pracovat? [a/N]:` (výchozí `N` = ponechat všechny dny). Při úpravě lékaře v `L → U` se zobrazí číslované menu polí (1 jméno, 2 příjmení, 3 telefon, 4 e-mail, 5 kvalifikace, 6 minimum, 7 maximum, 8 dostupnost, `Z` zpět); dostupnost se mění volbou `8` a po návratu `Z` se vracíš do hlavního menu. Nový lékař má minimum výchozí 24 h; při přidání se zadává jen maximum.
- `Doctor.days_off` = seznam položek `{od: date, do: date, smena: None | 0 | 1}`; `smena = None` znamená volno na všechny směny, 0 jen denní, 1 jen noční. Volno se aplikuje na všechny dny v rozsahu `od`–`do` včetně.
- `Doctor.is_available(date_value, shift)` = den v týdnu je v `availability[shift]` **a** datum neleží v žádném volnu odpovídající směny.
- Při převodu na `Config` se každý zakázaný den (ať už kvůli týdenní dostupnosti, nebo volnu) převede na pravidlo `zakaz_smena` pro daného lékaře a typ směny. Pokud lékař nemá vybraný žádný den pro noční směnu, nemůže na ni nikdy nastoupit.

## 7.4 Pravidla projektu – přesný význam

| Pravidlo v projektu | Odpovídající pravidlo hledače | Význam a okrajové případy |
|---|---|---|
| `obsazeni["DENNI"]["vsedni"/"vikend"]`, `obsazeni["NOCNI"][...]` (`staffing`) | `shift_counts[day][shift]` | Počet lékařů na směně. Všední den = pondělí–pátek, víkend = sobota–neděle (podle skutečného data dne). `0` = směna se neobsazuje. |
| `max_denne` (`max_per_day`) | `max_denne` (maximum = hodnota) | Max. počet služeb jednoho lékaře v jeden den. V menu `P → M` povoleno 1–10. |
| `po_noci` (`after_night`) | `po_noci` | Pokud je pravidlo zapnuté: kdo má noční službu v den D, nesmí mít denní službu v den D+1. Další noční služba následující den zakázaná není (lze omezit sérií). |
| `shift_counts` (`pocty`) | `pocet` | `{"doktor": id, "druh": "min"/"max", "cislo": N, "oblast": "tyden"/"celkem", "typ": "vse"/"DENNI"/"NOCNI"}`. `tyden` = každý sedmidenní blok od začátku období (včetně posledního neúplného); `celkem` = celé období; `typ` omezuje na denní/noční služby. `min` i `max` mohou být 0. |
| `series` (`serie`) | `serie` | `{"doktor": id, "druh": "max_dni"/"max_noci", "cislo": N}`: nejvýše N po sobě jdoucích kalendářních dnů se službou (`max_dni`, jakýkoli typ) nebo N po sobě jdoucích nocí (`max_noci`). 0 = nesmí mít takovou službu vůbec. |
| `pairs` (`dvojice`) | `nesmi_spolu` / `spolu_jen` | `{"doktor1": id, "doktor2": id, "druh": "nesmi_spolu"}` – nesmějí být ve stejné sestavě (stejná směna). `{"doktor1": id, "doktor2": id, "druh": "spolu_jen", "dny": "vikend"/"vsedni"/"vse"}` – mohou být spolu jen ve zvolené dny. Na různých směnách stejného dne se `nesmi_spolu` neuplatní (to řeší `max_denne`). |
| `companions` (`spolecnici`) | `spolecnik` | `{"doktor": id, "spolecnici": [id, …]}`: pokud je lékař v sestavě, musí tam být alespoň jeden z uvedených společníků. Prázdný seznam společníků není v UI povolen. |
| `requirements` (`pozadavky`) | `requirements` | `{"smena": "DENNI"/"NOCNI", "dny": "vse"/"vsedni"/"vikend", "kvalifikace": "<název z katalogu>", "minimum": N}`: v každé sestavě dané směny a dnů musí být alespoň N lékařů s danou kvalifikací. Kvalifikace se v menu `P → K` vybírá jen číslem z katalogu (1–10); pokud ji nemá žádný lékař, aplikace na to upozorní. |
| `preferences` (`preference`) | `preference` | `{"doktor": id, "smena": "DENNI"/"NOCNI", "dny": "vse"/"vsedni"/"vikend"}`: měkké pravidlo; za každou takovou službu se přičte 1 bod skóre. Neovlivňuje přípustnost. |
| `min_hodiny` (`min_hours` lékaře) | `pocet` (min, `oblast="tyden"`, `typ="vse"`, `full_weeks=True`) | Minimum hodin týdně jednotlivého lékaře (výchozí 24 h = 2 směny; 0 = bez minima). Přidá se jen pro plné 7denní týdny vybraných lékařů; poslední neúplný blok se nepočítá. |
| `max_hodiny` (`max_hours` lékaře) | `pocet` (max, `oblast="tyden"`, `typ="vse"`, `full_weeks=True`) | Maximum hodin týdně jednotlivého lékaře (`null` = bez maxima). Musí být ≥ jeho vlastního minima. Přidá se jen pro plné 7denní týdny. |

Pravidla odkazující na lékaře, kteří nejsou vybráni pro daný rozpis, se při sestavení `Config` vynechají (např. počet služeb nevybraného lékaře se neřeší). Cílové meze spravedlivého rozdělení (`fair_bounds` z `med_week_bounds`) jsou jen dočasná pravidla `pocet` s `full_weeks=True` a `fair=True` při generování; do projektu ani do validace se neukládají.

## 7.5 Nastavení generování

| Nastavení | Kde se zadává | Hodnoty / výchozí |
|---|---|---|
| Počet procesů | `P → P` (nebo v `project.json` `procesy`) | 1–128; výchozí 2 |
| Počet dní | Při `R → N → 4` | 1–366 (výchozí 7) |
| Volba lékařů | Při `R → N` | všichni (Enter) nebo čísla/rozsahy; alespoň jeden |
| Minimum hodin týdně lékaře | `L → P` (výchozí 24 h), `L → U` pole 6 (`min_hodiny`) | násobek 12 od 0 do 168; 0 = bez minima |
| Maximum hodin týdně lékaře | `L → P`, `L → U` pole 7 (`max_hodiny`) | násobek 12 od 12 do 168, ≥ jeho minimum, nebo `null` = bez maxima |

**Týdenní úvazek a spravedlivé rozdělení:** úvazek platí jen pro plné 7denní týdny od začátku období (`plne_tydny = pocet_dni // 7`). Když je období kratší než 7 dní (žádný plný týden), úvazek se nepoužije vůbec; zbylé dny po posledním plném týdnu (např. u 31denního měsíce) se řídí jen ostatními pravidly a v reportu se ukážou ve sloupci „Zbylé dny“.

Pro každý plný týden se spočítá celkový počet potřebných směn `S` (součet obsazení všech denních a nočních směn v týdnu) a cílové meze z `med_week_bounds(S, min_shifts, caps)`, kde `min_shifts` je seznam individuálních minim lékařů (`doctor.min_hours / 12`) a `caps` jejich maxim (`doctor.max_hours / 12` nebo `None`):
1. každý vybraný lékař dostane alespoň své minimum (`doctor.min_hours / 12`),
2. zbylé směny se rozdělují spravedlivě mezi všechny lékaře (i bez maxima); kdo dosáhne svého maxima (`doctor.max_hours / 12`), přestane směny dostávat,
3. co zbyde po naplnění všech maxim, rozdělí se rovnoměrně mezi lékaře bez maxima.

`Project.build_attempts` připraví pokusy v tomto pořadí (první, který najde řešení, se použije):
1. ideální spravedlivé meze + minima + maxima (bez upozornění),
2. jen minima + maxima (bez přesné spravedlnosti) – s upozorněním,
3. spravedlivé rozdělení bez minim (když minima nejdou splnit všem, např. málo směn nebo to nedovolí dostupnost) – s upozorněním,
4. jen maxima (bez minim a bez spravedlnosti) – s upozorněním.

Když mají všichni lékaři minimum 0, použijí se první dva pokusy (spravedlivé rozdělení bez upozornění a jen maxima s upozorněním). Každý záložní pokus uloží do rozpisu poznámku (`notes`/`poznamky`), která se zobrazí červeně v konzoli i v HTML reportu. První pokus má časový limit 3 s, záložní 8 s aktivního času (bez pauzy); po vypršení se pokus přeruší a zkouší se další. Před hledáním `_count_reason` ověří splnitelnost minim podle dostupnosti a maxima na den a `_limit_reason` ověří, zda si minima a maxima jednotlivého lékaře neodporují (např. minimum 3 směny týdně proti pravidlu `P → C` max. 2 směny týdně); když někdo minimum vůbec nemůže stihnout, pokus skončí okamžitě s vysvětlením. Jestliže všichni lékaři mají maximum a jejich součet je menší než `S`, aplikace rozpis nevytvoří a vypíše důvod. Při uložení a načtení projektu se všechny existující rozpisy znovu zvalidují podle aktuálních individuálních úvazků a pravidel. Interaktivní aplikace vždy automaticky hledá první platný rozpis (`LIMIT 1`) a nic dalšího se neptá. Režimy `LIMIT N`, `BEZ` a `TIMEOUT` a nastavení `max_store` (v `config.settings` klíč `max_ulozit`) umí engine a používají je jen testy; v menu se nevolí. Při režimu TIMEOUT se do času počítá i pauza.

## 7.6 Ukázka projektu v JSON

```json
{
  "nazev": "Moje nemocnice",
  "dalsi_id_doktora": 3,
  "dalsi_id_rozpisu": 2,
  "doktori": [
    {
      "id": 1, "jmeno": "Adam", "prijmeni": "Novák",
      "telefon": "+420 777 123 456", "email": "adam@email.cz",
      "kvalifikace": ["chirurgie", "intenzivní medicína"],
      "min_hodiny": 24, "max_hodiny": 48,
      "dostupnost": [[0, 1, 2, 3, 4], []],
      "volna": [{"od": "2026-01-06", "do": "2026-01-06", "smena": null}]
    },
    {
      "id": 2, "jmeno": "Barbora", "prijmeni": "Svobodová",
      "telefon": "777 123 456", "email": "barbora@email.cz",
      "kvalifikace": [], "min_hodiny": 0, "max_hodiny": null,
      "dostupnost": [[0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 4, 5, 6]], "volna": []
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
      "tymy": [[1], [2], [2], [1]], "problemy": [], "poznamky": [],
      "skore": 0, "zdroj": "vygenerováno"
    }
  ]
}
```

Význam polí: `telefon` a `email` jsou samostatné řetězce; `kvalifikace` obsahuje jen názvy z `QUALIFICATION_CATALOG`; `min_hodiny` = minimum hodin týdně lékaře (výchozí 24, 0 = bez minima; při přidání se nastaví 24 h); `max_hodiny` = maximum hodin týdně lékaře (`null` = bez maxima); `dostupnost[0]`/`[1]` = dny v týdnu pro denní/noční směnu (0 = pondělí … 6 = neděle), alespoň jedna z množin musí být neprázdná; `volna[].smena` = `null` (vše), `0` (denní), `1` (noční); `tymy` = seznam 2×`pocet_dni` sestav, každá sestava je seznam ID lékařů; `problemy` = upozornění (prázdné = platný rozpis); `poznamky` = trvalé poznámky o záložním spravedlivém rozdělení (zobrazují se červeně a jsou součástí `problemy`). Soubor se dá upravit i ručně v textovém editoru, ale běžně ho spravuje aplikace (při každé změně se přepíše). Starší soubory mohou mít místo `min_hodiny` u lékařů jedno společné `min_hodiny` na nejvyšší úrovni; při načtení se jeho hodnota použije pro lékaře, kteří vlastní `min_hodiny` nemají, a při dalším uložení se zapíše už jen u jednotlivých lékařů.

---

# 8. Instalace, spuštění a návod k použití

## 8.1 Požadavky a instalace

- **Python 3.8+** (na školním PC stačí nainstalovaný Python 3; aplikace nepoužívá externí balíčky).
- **Žádné `pip install`**, žádné virtuální prostředí, databáze ani server.
- Projekt se získá stažením ZIPu z GitHubu nebo `git clone https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici.git`.
- Kontrola Pythonu: `py -3 --version` (Windows) nebo `python3 --version` (macOS/Linux).

## 8.2 Spuštění bez vývojového prostředí

**Windows:** otevři složku projektu a spusť `bin\run.bat` (dvojklikem nebo v příkazové řádce). Skript přepne konzoli do UTF-8, najde `py -3` nebo `python` a spustí `main.py`. Ručně: `py -3 main.py` (případně `python main.py`).

**macOS/Linux:** `bin/run.sh` nebo `python3 main.py`.

**PyCharm (jen vývoj/ladění):** otevři celou složku projektu, spusť `main.py` (pravé tlačítko → Run 'main') nebo připravenou konfiguraci **Spustit aplikaci** (`.run/Run app.run.xml`). `src/__init__.py` je jen pomocný soubor balíčku; `src/app.py` se přímo nespouští. Procesy potřebují spuštění celého souboru, ne řádky v Python Console.

## 8.3 První kroky

Po spuštění se objeví hlavní menu a prázdný projekt. Doporučený postup:

1. `L → P` přidat lékaře (jméno, příjmení, telefon, e-mail, čísla kvalifikací z katalogu, maximum hodin týdně – nepovinné; minimum má nový lékař výchozí 24 h) – u každého se aplikace zeptá, zda hned nastavit dostupnost. Při úpravě (`L → U`) se zobrazí číslované menu polí (1 jméno, 2 příjmení, 3 telefon, 4 e-mail, 5 kvalifikace, 6 minimum, 7 maximum, 8 dostupnost, `Z` zpět) a mění se jen zvolené pole.
2. `D → U` vybrat dny a směny, které lékař může pracovat (čísla 1–7 denní, 8–14 noční; nový lékař může ze začátku všechny dny) a případně `D → V` (volno/dovolená).
3. `L → U` pole 6 a 7 upravit minimum a maximum hodin týdně jednotlivých lékařů (minimum výchozí 24 h, 0 = bez minima); `P → O` zkontrolovat/nastavit obsazení směn; ostatní pravidla v `P` jsou nepovinná.
4. `R → N` vytvořit rozpis: období → lékaři → potvrzení (aplikace sama najde první platný rozpis; úvazek platí pro plné 7denní týdny, každý lékař podle svého minima a maxima).
5. `R → V` zobrazit, `R → U` ručně upravit, `R → E` exportovat (HTML/PDF, případně `.ics`).

## 8.4 Přehled příkazů

Hlavní menu: `L` Lékaři, `D` Dostupnost, `P` Pravidla, `R` Rozpisy, `S` Projekt, `N` Nápověda, `K` Konec (fungují i delší slova jako `lekari`, `dostupnost`, `pravidla`, `rozpisy`, `projekt`, `napoveda`, `konec`, `exit`, `quit`).

| Menu | Příkazy |
|---|---|
| `L` Lékaři | `P` přidat (jméno, příjmení, telefon, e-mail, čísla kvalifikací z katalogu, maximum hodin týdně; minimum výchozí 24 h), `V` vypsat, `U` upravit v číslovaném menu polí (`1` jméno, `2` příjmení, `3` telefon, `4` e-mail, `5` kvalifikace, `6` minimum, `7` maximum, `8` dostupnost, `Z` zpět), `S` smazat, `Z` zpět |
| `D` Dostupnost | `U` vybrat dny, které lékař může pracovat (čísla 1–14 = 1–7 denní, 8–14 noční; Enter ponechá současné, `Z` zruší), `V` přidat volno, `S` smazat volno, `P` přehled, `Z` zpět |
| `P` Pravidla | `O` obsazení, `M` max. na den, `N` zákaz denní po noční, `C` počty služeb (podmenu `P`/`V`/`S`/`Z`), `S` série (podmenu), `D` dvojice a společníci (podmenu `D`/`V`/`S`/`P`/`X`/`Z`), `K` kvalifikace (podmenu), `F` preference (podmenu), `P` počet procesů, `V` výpis pravidel a úvazků lékařů, `Z` zpět |
| `R` Rozpisy | `N` nový rozpis, `V` zobrazit, `U` upravit ručně (podmenu `P`/`O`/`V`/`Z`), `E` exportovat, `S` smazat, `Z` zpět |
| `S` Projekt | `P` přejmenovat, `U` uložit jako, `N` načíst jiný, `V` nový prázdný, `Z` zpět |
| Během generování | `s` stav, `p` pauza, `o` pokračuj, `r` restart, `x` přerušit a vrátit se do menu, `k` ukončit celou aplikaci |

## 8.5 Výstupy a PDF

Při `R → E` se aplikace zeptá: `[H]` jen HTML přehled (tisk / PDF), `[K]` HTML přehled + kalendáře `.ics`, `[Z]` zpět (výchozí je `H`). Adresář `outputs/schedule-<ID>/` obsahuje:

- `overview.html` – hlavička (projekt, období, rozpis, čas, skóre, stav), tabulka po dnech (u jmen lékařů malým písmem telefon a e-mail), tabulka **Počet hodin** (Lékař, Minimum/týden a Maximum/týden každého lékaře, 1. týden, 2. týden, …, Zbylé dny, Denní celkem, Noční celkem, Celkem hodin; každá směna = 12 h; hodnoty pod individuálním minimem / nad maximem červeně), přehled lékařů se **samostatnými sloupci Telefon a E-mail**, tlačítko **„Vytisknout / uložit jako PDF“** (skryté při tisku), oranžový box s upozorněními, červený box **„Důležité upozornění“** (záložní spravedlivé rozdělení podle úvazků) a červené zvýraznění chybějících směn (`CHYBÍ – chybí N`). Tiskový styl je připraven na A4.
- `calendar/<Jmeno>_<Prijmeni>.ics` – jen při volbě `[K]`, pro každého lékaře projektu; denní služba 07:00–19:00, noční 19:00–07:00 následujícího dne, `UID` obsahuje ID rozpisu, lékaře, den a směnu. Import: Google Kalendář „Nastavení → Importovat a exportovat → Importovat“, Outlook „Přidat kalendář → Ze souboru“, Apple Kalendář „Soubor → Importovat“.

CSV soubor se neexportuje.

**PDF:** HTML se po exportu automaticky otevře v prohlížeči; klikni na tlačítko „Vytisknout / uložit jako PDF“ a v tiskovém dialogu zvol „Uložit jako PDF“ (Save as PDF). Vznikne PDF se správnou češtinou a tabulkou rozpisu. Pokud se HTML nepodaří automaticky otevřít, aplikace vypíše cestu k ručnímu otevření.

## 8.6 Logy

- `logs/run-<RRRRMMDD>-<HHMMSS>[-<pořadí>]/main.log` a `worker-N.log`.
- Každý řádek se ihned ukládá na disk metodou `flush()`.
- Logy zůstávají ve složce `logs/` k nahlédnutí; po řádném skončení běhu končí `main.log` řádkem s událostí `KONEC`.
- Běh po `x` (přerušení) nebo `k` během generování zapíše `KONEC` s důvodem `PRERUSENO`.
- Při plném týdnu s úvazkem může generování vyzkoušet více způsobů rozdělení (až 4 pokusy); každý pokus má vlastní složku `run-…` s logem.

## 8.7 Dvě instance

Lze spustit dvě instance programu najednou (dvě okna konzole). Každá má vlastní hlavní proces, pracovní procesy, složku logů (ID obsahuje čas a případně pořadové číslo) a exporty; instance spolu nekomunikují a nepřepisují si soubory. Výchozí počet procesů jsou 2, takže není potřeba nic snižovat.

---

# 9. Chybové stavy a jejich řešení

Aplikace používá české texty. Chyby zachycené v menu se vypisují přímo (`print(error)`), aplikace běží dál; varování začínají `POZOR:`. Chyby vstupů se hlásí výjimkou `ValueError`, kterou menu zachytí a vypíše její text.

| Situace | Chování aplikace | Řešení |
|---|---|---|
| Start bez lékařů, volba `R → N` | „Nejdřív přidej lékaře (L → P) a nastav jim dostupnost (D).“ | Přidat lékaře. |
| Duplicitní jméno a příjmení lékaře | `Lékař '…' už v projektu je. Použij jiné jméno (třeba střední jméno).` | Zadat jiné jméno (např. střední). |
| Prázdné jméno / příjmení | `Jméno nesmí být prázdné.` / `Příjmení nesmí být prázdné.` | Zadat neprázdnou hodnotu. |
| Chybějící / neplatný telefon | `Telefon nesmí být prázdný.` / `Neplatný telefon '…'. Povolené jsou jen číslice, +, mezery, pomlčky a závorky.` / `Telefon musí mít 6 až 15 číslic (např. +420 777 123 456).`; dotaz se opakuje | Zadat platný telefon, např. `+420 777 123 456`. |
| Chybějící / neplatný e-mail | `E-mail nesmí být prázdný.` / `Neplatný e-mail '…'. Použij tvar jmeno@example.cz.`; dotaz se opakuje | Zadat tvar `jmeno@domena.cz`. |
| Kvalifikace zadaná textem / mimo katalog | `Neplatné číslo 'chirurgie'.` / `Číslo 11 není v nabídce (1 až 10).`; katalog se vypíše znovu | Zadávat jen čísla z katalogu (1–10). |
| Neplatný výběr dostupnosti | V editoru se vypíše chyba (`Neplatné číslo…`, `Číslo … není v nabídce`) a dotaz se opakuje; prázdný vstup znamená ponechat současnou dostupnost. Model (`set_availability`) odmítne prázdný výběr výjimkou `ValueError` („Musíš vybrat alespoň jeden den alespoň pro denní nebo noční směnu.“). | Zadávat jen čísla 1–14, případně rozsahy; vybrat alespoň jeden den/směnu (např. `1` = pondělí denní). |
| Neplatné datum / číslo | `Neplatné datum '…' Použij např. 2026-01-05 nebo 5.1.2026.` / `Zadej celé číslo.` / `Hodnota musí být alespoň …`; dotaz se opakuje | Zadat platnou hodnotu. |
| Neplatné minimum / maximum hodin | `Minimum hodin týdně musí být násobek 12 (0 až 168; 0 = bez minima).` / `Maximum hodin týdně musí být násobek 12 (12 až 168), nebo prázdné = bez maxima.`; dotaz se opakuje | Zadávat násobky 12 v povoleném rozsahu. |
| Maximum menší než minimum | `Maximum (12 h/týden) nesmí být menší než minimum lékaře (24 h/týden).` (při zadávání maxima lékaře) / `Maximum lékaře (36 h/týden) je menší než jeho minimum (48 h/týden).` (při změně minima lékaře); hodnota se neuloží | Snížit minimum nebo zvýšit maximum téhož lékaře (`L → U` pole 6 a 7). |
| Rozpor minima a maxima nebo minima s pravidlem | Statická kontrola `_limit_reason` hledání vůbec nespustí a vypíše např. `Lékař Edik Shiran musí v 1. týdnu (od 04.01.2027) mít alespoň 3 směny, ale jeho maximum dovoluje nejvýše 2 směny.` nebo `Lékař Jan Zabal musí v 1. týdnu (od 04.01.2027) mít alespoň 2 směny, ale jeho maximum dovoluje nejvýše 1 směnu.` | Snížit minimum lékaře (`L → U` pole 6), zvýšit jeho maximum (pole 7) nebo upravit pravidlo (`P → C`). |
| Součet maxim nestačí na směny v týdnu | `Rozpis nejde sestavit: v plném týdnu je potřeba 14 směn (168 h), ale součet maxim všech lékařů je jen 12 směn (144 h).`; rozpis se nevytvoří | Zvýšit maxima lékařů (`L → U`) nebo snížit obsazení směn (`P → O`). |
| Minimum nejde splnit všem | Aplikace zkusí spravedlivé rozdělení bez minim, uloží rozpis s poznámkou `notes` (červené upozornění „Spravedlivé rozdělení podle úvazků se nepodařilo přesně dodržet – zkontroluj tabulku Počet hodin.“) a validace doplní konkrétní lékaře pod minimem (`Lékař … má v 1. týdnu 12 h, ale minimum je 24 h/týden.`); rozpis je „s upozorněními“ | Snížit minimum lékaře (`L → U` pole 6, 0 = bez minima), upravit dostupnost (`D`), pravidla (`P`) nebo přidat lékaře (`L`). |
| Týdenní minimum nelze vůbec splnit | Statická kontrola `_count_reason` hledání vůbec nespustí a vypíše důvod, např. `Lékař Jan Zabal může v 5. týdnu (od 01.02.2027) odpracovat nejvýše 1 směnu, ale pravidlo vyžaduje alespoň 2 (denní směny).` (typicky pravidlo `P → C` na poslední neúplný týden) | Upravit pravidlo (`P → C`), minimum lékaře (`L → U` pole 6), dostupnost (`D`) nebo zvolit období, jehož poslední týden je celý. |
| Pokus vyprší časový limit | `Časový limit pro tento způsob rozdělení vypršel – zkouším další možnost…`; první pokus 3 s, záložní 8 s aktivního času; pokud ani další pokus neuspěje, výpis obsahuje `Některé pokusy byly ukončeny po časovém limitu.` | Zkusit generování znovu, upravit pravidla/dostupnost nebo zvolit méně lékařů. |
| Konec volna před začátkem | `Konec volna (…) je před začátkem (…).` | Opravit rozsah. |
| Smazání lékaře použitého v rozpisu | `Lékař je použit v rozpisu č. … Nejdřív tyto rozpisy smaž (R → S).` | Smazat rozpisy nebo lékaře nechat. |
| Smazání lékaře – pravidla | Pravidla odkazující na lékaře se odstraní, aplikace vypíše jejich počet. | – |
| Žádný úplný rozpis | „Žádný úplný rozpis se nepodařilo najít ani se spravedlivým rozdělením.“ + diagnostika konkrétních dnů/směn (chybí lékaři, kvalifikace, max. 1 služba/den…) a upozornění na úvazek (`L → U`, položky Minimum a Maximum) | Upravit dostupnost (`D`), pravidla (`P`), úvazek lékařů (`L → U`) nebo přidat lékaře (`L`). |
| Limit N, ale existuje méně řešení | Uloží se všechna nalezená řešení, žádná chyba; běh skončí po prohledání všech větví (`HOTOVO`). | Není chyba (vnitřní režim/testy). |
| TIMEOUT vyprší během pauzy | Pracovníci se probudí a skončí; důvod `TIMEOUT`. | Pauza se počítá do limitu (vnitřní režim/testy). |
| `max_store` naplněn | Řešení se dál počítají, ukládání se zastaví (`LIMIT_ULOZENI` v logu, poznámka v souhrnu). | Vnitřní režim/testy. |
| Ruční úprava poruší pravidla / chybí lékař | Výpis upozornění + otázka `Ponechat úpravu i s upozorněním? [A/N]:`; `A` uloží (zdroj „ručně upraveno“), `N` vrátí původní sestavy | Potvrdit (chci díru) nebo zrušit a upravit jinak. |
| Zobrazení/úprava/export rozpisu po změně pravidel nebo úvazku | Validace podle aktuálních pravidel se přepočítá při uložení i načtení projektu a může ukázat nová upozornění (např. starší rozpis překročí nově nastavené maximum lékaře). | Upravit rozpis, úvazek lékaře (`L → U`) nebo pravidla. |
| Neplatný vstup v podmenu | `Neznámá volba.`, menu pokračuje. | Řídit se nabídkou / `N` nápověda. |
| Poškozený / nečitelný `data/project.json` | `POZOR: …` a „Spouštím prázdný projekt; původní soubor přepíšu až při první změně.“ | Opravit/odstranit soubor nebo začít nový. |
| Chyba zápisu projektu (disková chyba, práva) | `POZOR: projekt se nepodařilo uložit: …`; aplikace běží dál. | Zkontrolovat práva/místo; data v paměti lze uložit jinam (`S → U`). |
| Chyba exportu | Výjimka `OSError` se vypíše přímo; aplikace běží dál. | Zkontrolovat složku `outputs/` a práva. |
| Výjimka pracovního procesu | Text výjimky do logu pracovníka i hlavního logu, ostatní procesy se zastaví, souhrn `CHYBA`. | Prohlédnout `worker-N.log` a `main.log`. |
| Pád pracovního procesu (nenulový `exitcode`) | Stejné jako výše, hláška obsahuje kód ukončení. | Prohlédnout logy, zkusit méně procesů. |
| Pracovník nereaguje na `end_event` | Při zastavování se čeká 1,5 s, pak `terminate()` a případně `kill()`; v `check_run()` se po 2,0 s volá `terminate()` a po 3,5 s `kill()`. | Nemělo by nastat. |
| Neplatný soubor při načítání projektu | `Soubor projektu '…' neexistuje.` / `… se nepodařilo načíst: …` / `… je poškozený: …` | Vybrat jiný soubor. |
| Konec vstupu / Ctrl+C | `_input_thread` vloží `None`, `read_line`/`wait_run` ukončí aplikaci přes `SystemExit`; `run_app` v `finally` zavolá `shutdown()` (zastaví procesy, zapíše `KONEC`) a vypíše „Aplikace ukončena.“ | – |
| Dvě instance | Žádná chyba; každá má vlastní ID, logy a exporty. | Není potřeba nic měnit. |
| Starší Python než 3.8 | Aplikace se nemusí spustit. | Nainstalovat Python 3.8+ (na školním PC `py -3`). |
| Chybí Python / `run.bat` ho nenajde | `Python 3 nebyl nalezen. Nainstalujte Python 3.8 nebo novejsi a zkuste to znovu.` a čekání na stisk klávesy. | Nainstalovat Python / použít jiný PC. |
| Log po pádu/restartu PC | Logy zůstávají v `logs/run-…/`; pokud běh neskončil řádně, `main.log` nemá řádek `KONEC`. | Prohlédnout `main.log` a `worker-N.log`. |

---

# 10. Ověření, testování a validace

## 10.1 Způsob testování

- **Jednotkové testy** (`unittest`) pro model projektu, parsování vstupů, týdenní úvazky a spravedlivé rozdělení (`test_workload.py`), pravidla, validátor, diagnostiku, exporty a pomocné funkce rozhraní.
- **Integrační testy** se skutečnými pracovními procesy (`multiprocessing.Process`) pro režimy, pauzu, pokračování, restart, logy, exporty a přesný počet řešení VT2.
- **Test živého průchodu aplikací** (`test_app.py`): volá skutečné metody `App` (přidání lékařů → vygenerování rozpisu → zobrazení → export) bez podprocesů; ověřuje i to, že v `data/` nejsou předvyplněná data.
- **Ověření proti nezávislému validátoru:** každý uložený rozpis lze zkontrolovat `med_check` / `med_check_teams`.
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
| `test/helpers.py` | Pomocné funkce pro testy: dočasná složka, čekání na doběhnutí běhu, kontrola platnosti rozpisů a stavba scénářů ze zadání přes třídu `Project` (`vo1_config`, `vt2_config`, `vu3_config`, `o4v_config`, `r5x_config`, `sample_config`, `large_config`). |
| `test/test_project.py` | Parsování dat/dnů/rozsahů, přidání/úprava/mazání lékařů, **validace telefonu a e-mailu zvlášť**, číselný katalog kvalifikací (volný text odmítnut), výchozí dostupnost nového lékaře (všechny dny), výběr dnů dostupnosti a odmítnutí prázdného výběru, volna, převod projektu na `Config` (obsazení, dostupnost, všechny typy pravidel), výběr podmnožiny lékařů, generování a ukládání rozpisu, ruční úprava a validace, změna pravidel, diagnostika R5X a chybějících směn, JSON roundtrip, nová ID, prázdná `data/` bez ukázek. |
| `test/test_validation.py` | Detailní validator: platný/neplatný rozpis, chybějící/přebývající/duplicitní/neplatný lékař, `max_denne`, zákaz dne, kvalifikace, dvojice (nesmí spolu / spolu jen o víkendu), společník, počty (celkem/týden/typ), série (dny/noci), diagnostika kvalifikace a víkendu bez personálu. |
| `test/test_workload.py` | Týdenní úvazky: výpočet spravedlivých mezí `med_week_bounds` (minima → rovnoměrně do maxim → zbytek lékařům bez maxima, včetně individuálních minim), validace min/max u každého lékaře (výchozí minimum 24 h, 0 = bez minima), JSON roundtrip (`min_hodiny` a `max_hodiny` u lékaře, `poznamky`, bez globálního minima), migrace starého společného minima, spravedlivé generování (24/48/36/60 h), generování s různými minimy a maximy lékařů, fallback při málo směnách (2/2/2/1 směny, červené upozornění), pokusy bez upozornění při nulových minimech, relaxované rozdělení při omezené dostupnosti, příliš malý součet maxim, úvazek jen pro plné týdny (validace 8 a 10 dní), statický důvod pro nesplnitelné týdenní pravidlo v neúplném týdnu, statický důvod pro rozpor minima a maxima (`_limit_reason`), revalidace starého rozpisu při načtení po změně maxima a rychlé nalezení rozvrhu pro 7 lékařů s omezenou dostupností (7 a 14 dní). |
| `test/test_schedule_export.py` | Textová tabulka včetně `CHYBÍ` a počtu hodin po týdnech s minimem/maximem, výpočet hodin (`med_hours` – týdny, zbylé dny, denní/noční/celkem, i ručně upravené sestavy), HTML (tlačítko PDF, tabulka Počet hodin s min/max/týdny/červeným zvýrazněním, červený box s upozorněním, oddělené sloupce Telefon a E-mail, escapování, žádný Instagram), export jen HTML bez kalendářů (`with_calendars=False`), `.ics` (počty událostí, UID, názvy souborů, CRLF), přepis staré exportní složky, žádný `schedule.csv`. |
| `test/test_app.py` | Pomocné funkce `App`: prázdný start bez dat, `_normalize_key`, `parse_choice`, `read_line`/`ask`, uložení a načtení projektu, `pick_period`, ruční úprava s varováním a zrušením, editor dostupnosti (výběr dnů, které lékař může; ponechání Enter, zrušení Z, chyba a opakování u neplatného čísla), průběh přidání lékaře (výchozí všechny dny + otázka na úpravu, maximum hodin, výchozí minimum 24 h), **číslované menu úpravy lékaře** (změna jen zvoleného pole, úprava minima a maxima včetně kontroly proti sobě navzájem, 0 = bez minima, `-` = bez maxima, dostupnost polem 8), revalidace existujících rozpisů při `save()` po změně maxima, výpis pravidel a nápovědy bez globálního minima, menu pravidel bez položky `[Ú]`, generování na plný týden se spravedlivým rozdělením a s upozorněním při nemožném minimu; živý průchod přes metody `App`: přidání 2 lékařů (telefon, e-mail, kvalifikace číslem) → vygenerování (včetně počtu hodin) → zobrazení → export `[H]` jen HTML a `[K]` HTML + 2× `.ics` → bez `Traceback`/`CHYBA`. |
| `test/test_solver.py` | Hledač a pravidla na scénářích ze zadání: VO1 = 4, R5X = 0 s důvodem, VU3 = 10 validních, O4V = 1 validní, VT2 prvních 5, disjunktnost a úplnost rozdělení na úkoly (36 = 36), validátor různých pravidel, preference, prázdný kandidát, 12³ bez duplicit. |
| `test/test_output.py` | Formát času `med_time` a generování `.ics` kalendářů (počty souborů, událostí a UID). |
| `test/test_parallel.py` | Skutečné procesy: VO1, R5X, VU3 LIMIT 10, LIMIT větší než počet řešení, O4V LIMIT 1, TIMEOUT 0,4 s, pauza (počet se nesmí měnit), pokračování, restart, VT2 přesný počet 4 066 278, logy běhu. |

**Výsledek posledního spuštění (autorčin Mac):**

- Python 3.13: `Ran 111 tests ... OK`, přibližně 11 s.
- Python 3.14.7 ve `.venv` PyCharmu: `Ran 111 tests ... OK`, přibližně 13 s.

Všechny testy jsou bez závislostí na knihovnách třetích stran. Na pomalejším školním PC může být sada delší, proto je v testu VT2 timeout 120 s.

## 10.3 Ověření ukázkových situací

Situace jsou v testech sestavené funkcí `build_config` v `test/helpers.py` přes `Project.build_config` – tedy stejnou cestou, jakou je sestavuje interaktivní aplikace.

| Scénář | Režim / procesy | Nalezeno | Uloženo | Ověření |
|---|---|---|---|---|
| VO1 | BEZ / 2 | 4 | 4 | validní, unikátní |
| VT2 | BEZ / 4, `max_store=100` | **4 066 278** | 100 | validní, unikátní |
| VU3 | LIMIT 10 / 4 | 10 | 10 | validní, unikátní |
| O4V | LIMIT 1 / 4 | 1 | 1 | validní, 28denní |
| R5X | BEZ / 2 | 0 | 0 | okamžitě s vysvětlením pro pátek |

Scénář `SAMPLE` (`sample_config()`, TIMEOUT 20 s, max. 200 řešení) a `large_config()` slouží k ručnímu vyzkoušení pauzy, pokračování a restartu; automatické testy časového limitu používají `large_config()` s TIMEOUT 0,4 s.

## 10.4 Ověření interaktivní aplikace (nad rámec unittestů)

Při vývoji byla aplikace ověřena živými skriptovanými běhy (stejné postupy jsou pokryté i v `test/test_app.py`):

- **Hlavní scénář:** prázdný `data/` → přidání 3 lékařů s odděleným telefonem a e-mailem (Adam Novák `+420 777 123 456`, `adam@email.cz`; Barbora Svobodová `777 654 321`, `barbora@email.cz`; Cyril Dvořák `+420 601 222 333`, `cyril@email.cz`), kvalifikace čísly z katalogu (`1` = chirurgie) a maximum hodin týdně → ověření číslovaného katalogu a nepřítomnosti Instagramu → výběr dostupnosti Adama (`1-7` = jen denní směna, celá noční vypnutá) → volno Barbory 6. 1. 2026 → kvalifikační požadavek na denní směnu (výběr číslem) → dvojice Adam + Cyril nesmějí spolu → preference Barbory (noční) → výpis pravidel → vygenerování rozpisu na 2 dny → zobrazení → odebrání lékaře (varování, potvrzení) → zobrazení `CHYBÍ (1)` → přidání lékaře zpět (platná úprava) → export (`[H]` jen HTML s tlačítkem PDF, oddělenými sloupci Telefon/E-mail a bez Instagramu; `[K]` HTML + 3× `.ics`; žádné CSV) → uložení jako `skolni_test.json` → ukončení kódem 0, bez `Traceback`/`CHYBA`.
- **Testy úvazků navíc:** zadání maxima u lékaře (včetně odmítnutí hodnoty menší než minimum lékaře), číslované menu úpravy lékaře (změna jen zvoleného pole), úprava minima a maxima lékaře s obousměrnou kontrolou (`Maximum lékaře (36 h/týden) je menší než jeho minimum (48 h/týden).`), `0` = bez minima, `-` = bez maxima, výpis pravidel a nápovědy bez globálního minima, vygenerování 7denního rozpisu se spravedlivým rozdělením (2 lékaři, 7 denních směn, minimum 24 h → 36 h a 48 h), vygenerování situace, kdy minimum nejde splnit všem (4 lékaři, 7 denních směn → spravedlivé rozdělení 2/2/2/1 směny, červené upozornění a `[POD MINIMEM]`), rychlé odmítnutí rozporu minima a maxima (minimum 24 h proti pravidlu `P → C` max. 1 směna týdně) a přepočet starého rozpisu po změně maxima při uložení i načtení.
- **Testy rozhraní navíc:** výběr dnů v editoru dostupnosti (zadání `1,2,4,5,6,7` = denní bez středy, noční nic; zadání `8-14` = jen noční), ponechání dostupnosti Enterem, zrušení editace `Z`, opakování dotazu po neplatném čísle, průběh přidání lékaře (výchozí všechny dny, otázka na úpravu, výběr `1,2,8`), načtení kvalifikací jen čísly (volný text `chirurgie` je odmítnut), úprava lékaře v číslovaném menu polí (telefon, e-mail, kvalifikace, minimum, maximum, dostupnost).
- **Rychlé hledání (7 lékařů, obsazení 2+1, zákaz po noční, max. 1/den, min. 24 h/týden):** na modelovém projektu 7 lékařů s omezenou dostupností se 7denní i 14denní rozpis s ideálním spravedlivým rozdělením najde téměř okamžitě; 30denní období s pravidlem „Jan min. 2 denní služby týdně“ skončí okamžitě s vysvětlením, že v posledním neúplném týdnu (od 1. 2. 2027) může Jan odpracovat nejvýše 1 denní směnu. Rozpor minima a maxima (např. minimum 24 h proti pravidlu max. 1 směna týdně) se odmítne ještě před spuštěním hledání.
- **Ovládání během generování:** na velké úloze nebo testovacím režimu TIMEOUT: `s` stav BĚŽÍ → `p` pauza → `s` POZASTAVENO → `o` pokračuj → `r` restart → `x` přerušení a návrh do menu → `K` ukončení; logy obsahují `KONEC`.
- **Žádné řešení:** projekt 6 lékařů, první 4 nemohou v pátek, obsazení 2+2, max. 1 služba/den → aplikace vypíše „Žádný úplný rozpis…“ a „Den 5 (09.01.2026, pátek): na obě směny chybí 2 lékaři (potřeba 4, k dispozici 2: Eva Test, Filip Test; max. 1 služba na den).“ a vrátí se do menu; žádný rozpis se neuloží.
- **Ruční úprava s mezerou:** odebrání lékaře → varování „chybí 1 lékař“ + případně chybějící kvalifikace → po potvrzení tabulka `CHYBÍ (1)` a v HTML červeně `CHYBÍ – chybí 1`.

## 10.5 Ruční zkušební protokol (školní PC bez IDE)

1. Spustit `bin\run.bat`. Ověřit úvodní obrazovku, prázdný projekt a hlavní menu.
2. `L → P` přidat 2–3 lékaře – telefon a e-mail zvlášť, kvalifikace čísly z katalogu, maximum hodin týdně (zkusit neplatné maximum `12` nebo `25` – musí odmítnout a opakovat dotaz, Enter = bez maxima; nový lékař má minimum výchozí 24 h); zkusit neplatný telefon/e-mail a nečíselnou kvalifikaci; `L → U` ověřit číslované menu polí (1–8, `Z`) a upravit jen jedno pole (např. `7` maximum: `-` = bez maxima; `6` minimum: `0` = bez minima, zkusit `48` proti maximu `36` – musí odmítnout; `8` dostupnost); `L → V` zkontrolovat výpis (minimum | maximum).
3. `D → U` vyzkoušet výběr dnů, které lékař může: zadat např. `1-5` (jen denní všední dny), pak `8-14` (jen noční), pak `Z` (zruší editaci) a Enter (ponechá současnou dostupnost); ověřit, že po zadání `abc` nebo `15` se vypíše chyba a dotaz se opakuje; `D → V` přidat volno; `D → P` zkontrolovat přehled. Při přidání nového lékaře ověřit, že aplikace nejdřív oznámí, že může pracovat všechny dny, a zeptá se `Chceš upravit dny, které může pracovat? [a/N]:`.
4. `P → O` nastavit obsazení; `P → K` přidat požadavek na kvalifikaci; `P → D` přidat dvojici; `P → V` zkontrolovat výpis (úvazky lékařů, ostatní pravidla). Ověřit, že v menu `P` není žádná položka `Ú` ani globální minimum. Zkusit rozpor: lékaři s minimem 24 h přidat v `P → C` max. 1 směnu týdně a spustit generování – aplikace musí ihned vypsat, že lékař musí mít alespoň 2 směny, ale maximum dovoluje nejvýše 1 směnu.
5. `R → N` vygenerovat rozpis na příští týden (7 dní, plný týden) a zkontrolovat spravedlivé rozdělení a tabulku **Počet hodin** (individuální min/max, 1. týden, celkem); pak zkusit vlastní období 10 dní a ověřit, že úvazek platí jen pro první plný týden a zbylé 3 dny jsou ve sloupci „Zbylé dny“. Zkusit různá minima lékařů (např. 12, 24, 36 h) a situaci s málo směny (např. 4 lékaři, obsazení jen denní 1, minimum 24 h) – musí vygenerovat spravedlivé rozdělení s červeným upozorněním a `[POD MINIMEM]`.
6. Během delšího generování (větší počet lékařů/dní nebo více procesů) postupně zadat `s`, `p`, `s`, `o`, `r`, `x`; ověřit reakce a návrat do menu.
7. `R → U` odebrat lékaře ze směny, potvrdit upozornění, ověřit `CHYBÍ (1)`; přidat jiného lékaře; případně zrušit neplatnou úpravu.
8. `R → E` exportovat: zkusit `[H]` (vznikne jen `overview.html` bez složky `calendar` a bez CSV), pak `[K]` (HTML + `.ics`); otevřít `overview.html`, zkontrolovat tabulku **Počet hodin** (minimum/maximum týdně, hodiny po týdnech, zbylé dny, denní/noční celkem a celkem, červené zvýraznění a červený box s upozorněním), kliknout na „Vytisknout / uložit jako PDF“ a uložit PDF; importovat `.ics` v kalendáři.
9. Vytvořit situaci, kdy nikdo nemůže (např. u všech lékařů zakázat jeden den a dát obsazení 2+2), spustit generování a ověřit výpis chybějících směn.
10. `S → U` uložit projekt jako jiný soubor, `S → V` nový prázdný projekt, `S → N` načíst původní; `K` ukončit. Znovu spustit a ověřit, že se projekt načetl.
11. Otevřít `logs/` – zkontrolovat `main.log` a `worker-N.log`; zkusit ukončení během generování a ověřit, že ve Správci úloh nezůstaly procesy Pythonu.

## 10.6 Argument správnosti a úplnosti

- **Žádné duplicity:** kombinační výběr bez permutací; disjunktní prefixy; každý úkol zpracuje právě jeden proces; ředitel počítá kumulativní přírůstky po úlohách. V režimu LIMIT přijme nejvýše N řešení.
- **Úplnost:** každý přípustný rozpis má jednoznačnou posloupnost sestav. Při dělení stromu každý prefix buď skončí v `completed`, nebo jako úkol v `tasks`, nebo je vyřazen jako neplatný (žádné rozšíření neplatného prefixu nemůže být platné, protože pravidla jsou dědičná). Pracovník projde celý podstrom prefixu.
- **Platnost:** kandidáti splňují statická pravidla, každé přidání směny dynamická pravidla; nezávislý validátor a `validation.med_check_teams` kontrolují celý rozpis (včetně týdenních minim a maxim hodin v plných týdnech).
- **Spravedlivé rozdělení podle úvazků:** `med_week_bounds` pro celkový počet směn v týdnu `S`, individuální minima `m_i` a maxima `cap_i` najde nejvyšší „vodní hladinu“ `L` takovou, že součet `max(m_i, min(cap_i, L)) ≤ S`. Lékaři s maximem `cap_i ≤ L` dostanou přesně `cap_i`, lékaři s minimem `m_i > L` dostanou přesně `m_i` a ostatní mají povolené rozmezí `(L, L+1)`; protože součet směn v týdnu je pevně `S`, každý rozpis splňující tyto meze má počty směn co nejrovnoměrnější (mezi neomezenými se liší nejvýše o 1). Když `S < sum(m_i)`, minimum nejde splnit všem a používají se meze s `m_i = 0`; když všichni mají maximum a součet všech maxim `< S`, řešení neexistuje a aplikace to vypíše.
- **Prořezávání a pořadí kandidátů:** `_prepare_doctor_rest` spočítá pro každého lékaře a index nejvýše kolik směn ještě může v týdnu/celém období stihnout podle dostupnosti a `max_denne`; minima se porovnávají s touto konkrétní kapacitou, takže neplatná větev se ukončí dřív, než by ji hledač musel projít celou. `_prepare_priorities` seřadí kandidátské sestavy podle naléhavosti (potřebné minimum / možné směny) – lékaři s nejmenší dostupností se zkoušejí první. Obě úpravy jen zrychlují hledání, nemění množinu přípustných rozpisů (ověřeno testy včetně přesného počtu 4 066 278 řešení VT2). Statická kontrola `_count_reason` navíc před spuštěním procesů pozná, že někdo nemůže splnit minimum (např. týdenní pravidlo `P → C` v posledním neúplném týdnu), a `_limit_reason` pozná rozpor minima a maxima lékaře (včetně týdenních pravidel `P → C`); hledání se vůbec nespustí a vypíše se konkrétní důvod. Časové limity pokusů (3 s první, 8 s záložní) jsou jen pojistka proti zaseknutí; pokud první pokus vyprší, použije se záložní rozpis s upozorněním.
- **Diagnostika:** pokud neexistuje kandidát na směnu nebo nelze sladit denní+noční sestavu dne, `med_diagnose` to najde přímo z dostupnosti, kvalifikací a `max_denne` (stejnou pomocnou funkci `med_day_possible` používá i hledač); obecné kombinace pravidel vrátí obecné vysvětlení.

---

# 11. Známá omezení a otevřené problémy

1. **Pevné typy směn:** pouze `DENNI` a `NOCNI` (dvanáctihodinové), jak odpovídá zadání. Počet hodin v reportu i týdenní úvazky se proto počítají jako počet směn × 12 h (`SHIFT_HOURS = 12` v `src/configuration.py`); minimum i maximum musí být násobek 12. Jiné typy směn by vyžadovaly úpravu kódu.
2. **Pevné časy v kalendáři:** denní 07:00–19:00, noční 19:00–07:00 (v zadání nejsou určeny); změna na jednom místě v `src/output.py` (`_ics_event`).
3. **PDF se vytváří přes prohlížeč:** aplikace negeneruje PDF soubor přímo (bez knihoven třetích stran); HTML obsahuje tlačítko „Vytisknout / uložit jako PDF“, které v prohlížeči otevře tiskový dialog. HTML soubor se po exportu automaticky otevře v systémovém prohlížeči (standardní modul `webbrowser`); pokud se otevření nepodaří, aplikace vypíše cestu k ručnímu otevření.
4. **Týdny jsou bloky od začátku období:** pravidla `P → C` (`pocet … tyden`) počítají sedmidenní bloky od prvního dne rozpisu (včetně posledního neúplného), nikoli kalendářní týdny podle data. Při začátku v pondělí splývají. **Týdenní úvazek** (minimum a maximum hodin každého lékaře) se naopak počítá jen pro plné 7denní týdny (`pocet_dni // 7`); poslední kratší část se řídí jen ostatními pravidly a v reportu je ve sloupci „Zbylé dny“. Období kratší než 7 dní úvazek vůbec nepoužije. Pravidlo `P → C` na neúplný poslední týden může být nesplnitelné (např. „min. 2 denní služby týdně“ u lékaře, který v posledním týdnu může jen jednou) – aplikace to pozná předem a vypíše konkrétní důvod.
5. **Volno je jen na souvislý rozsah dnů:** v `D → V` lze zadat jedno období od–do (volitelně jen denní/noční); nelze jedním krokem zadat nesouvislý seznam jednotlivých dnů (lze přidat více volna za sebou). Týdenní dostupnost pokrývá pravidelné dny.
6. **Omezená množina typů pravidel a pevný katalog kvalifikací:** interaktivní menu nabízí všechny druhy pravidel ze zadání a jejich kombinace; zcela nový druh pravidla (např. „po noční alespoň 24 hodin volna“ nebo podmíněná pravidla „když A, tak B“) vyžaduje doplnění kódu podle kapitoly 3.7. Kvalifikace jsou pevně dané číselným katalogem `QUALIFICATION_CATALOG` (10 položek); novou kvalifikaci lze přidat jen doplněním položky do tohoto katalogu v `src/project.py` (záměrně, aby uživatel nemohl zadávat nesmysly).
7. **Telefon a e-mail jsou povinné:** bez platného telefonu (6–15 číslic) a e-mailu ve tvaru `jmeno@domena.tld` nelze lékaře přidat; e-mail se kontroluje jednoduše metodami řetězce (bez regulárních výrazů).
8. **Změna zadání během generování jen přes `x`:** běžící výpočet se nepřepočítává za chodu; uživatel příkazem `x` výpočet přeruší, upraví data a spustí nové generování. `r` restartuje se stejným zadáním.
9. **Ruční úpravy mohou být neplatné:** uživatel může po varování potvrdit i neúplný rozpis (chybějící lékař) nebo rozpis porušující pravidla; takový rozpis je zřetelně označen (`CHYBÍ`, „s upozorněními“) a při zobrazení/úpravě/exportu se validuje znovu. Je to záměr (umožňuje ručně řešit výjimky), není to tichá chyba.
10. **Pořadí řešení v LIMIT N:** které konkrétní N řešení se najde, závisí na časování procesů; všechna jsou platná a různá, ale výběr není deterministický. Reprodukovatelný výběr lze získat s `procesy 1`.
11. **Automatické hledání:** interaktivní aplikace vždy hledá první platný rozpis (LIMIT 1), takže se uživatel nesetká s volbou režimu ani s ukládáním milionů řešení. Režimy BEZ/LIMIT/TIMEOUT a `max_store` zůstávají jen ve vnitřním enginu a testech.
12. **Žádné obnovení výpočtu po pádu:** logy umožňují analýzu, ale rozdělané úkoly se po pádu začínají znovu; není to checkpointování.
13. **Stav pracovníků je přibližný:** počet uzlů se aktualizuje po 5000 krocích; `úkoly hotové: 0/N` těsně po dosažení limitu znamená, že úlohy byly přerušeny, ne dokončeny.
14. **Logování řešení je výběrové:** u velkých úloh se logují první řešení a pak každé tisící; přesné počty jsou na konci úloh a v hlavním logu. Každý řádek se ihned `flush()`uje, ale bez `fsync` může po tvrdém pádu chybět poslední zápis operačního systému.
15. **Dvě instance bez koordinace:** nesdílejí nastavení počtu procesů; výchozí počet jsou 2 procesy, lze změnit v `P → P`.
16. **Windows nebyl při vývoji fyzicky k dispozici:** vývoj a testy proběhly na macOS s Pythonem 3.13 a 3.14.7 (macOS používá stejnou metodu `spawn` jako Windows, takže chování procesů je ověřené). `bin\run.bat` a kódování jsou připraveny pro Windows; před odevzdáním je vhodné ověřit spuštění na školním PC (kapitola 10.5).
17. **Vzhled konzole:** po dokončení generování se souhrn vypíše asynchronně, takže se výzva `>` může vizuálně objevit před ním; je to kosmetická záležitost konzole.
18. **Projekty jsou lokální:** JSON soubory v `data/` se necommitují do Gitu (ignoruje je `.gitignore`); pro přenos mezi počítači je třeba soubor zkopírovat (nebo použít ZIP projektu).
19. **Bez databáze a sítě:** záměrné rozhodnutí (jednoduchost, přenositelnost). Sdílení mezi více počítači není podporováno.
20. **Spravedlivé rozdělení nemusí být přesně rovné:** pokud přesné meze z `med_week_bounds` nejdou splnit kvůli dostupnosti, kvalifikacím nebo jiným pravidlům, aplikace zkusí záložní pokus (minima a maxima bez přesné spravedlnosti, případně spravedlivé rozdělení bez minim) a rozpis označí červeným upozorněním. Když všichni lékaři mají maximum a jeho součet je menší než počet potřebných směn v plném týdnu, rozpis nevznikne.
21. **Úvazek je jen týdenní a celkový:** minimum i maximum každého lékaře se počítají za celý plný týden (denní + noční dohromady); nelze zadat samostatné minimum pro denní a noční směny (na to slouží stávající `P → C`).
22. **Časové limity pokusů:** první (ideálně spravedlivý) pokus má limit 3 s, záložní pokusy 8 s aktivního času (bez pauzy). Když první pokus vyprší, aplikace použije záložní rozpis s červeným upozorněním – může být méně spravedlivý, než jaký by se našel při delším hledání. Prořezávání a pořadí kandidátů množinu řešení nemění, jen hledání zrychlují.
23. **Změna úvazku přepočítá staré rozpisy:** při uložení projektu v menu i při načtení ze souboru se všechny existující rozpisy znovu zvalidují podle aktuálních individuálních minim a maxim. Starší rozpis, který novým hodnotám nevyhovuje (např. lékař překročil nově nastavené maximum nebo nesplňuje zvýšené minimum), se označí jako „s upozorněními“; je potřeba ho upravit nebo smazat a vygenerovat nový.

## 11.1 Nápady na rozšíření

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
| Název projektu, autor, kontakt, datum, škola, informace o školním projektu | Kapitola 1, hlavička dokumentu, README, `bin/` skripty |
| Specifikace požadavků (business/functional requirements, use cases) | Kapitola 2 (FR/NFR, aktéři, use cases, vztah k ukázkám) |
| Popis architektury pomocí návrhových vzorů, UML diagramů nebo schématu komponent | Kapitola 3 (diagram komponent, diagram tříd, tabulka vzorů a modulů) |
| Popis běhu v typických situacích pomocí behaviorálních diagramů | Kapitola 4 (sekvenční diagramy, stavový diagram, typické situace) |
| Specifikace rozhraní, protokolů, závislostí; seznam knihoven třetích stran, verzí, externích služeb | Kapitola 5 (žádné knihovny třetích stran, tabulka stdlib modulů, interní protokol, formáty, platforma) |
| Právní a licenční aspekty, autorská omezení | Kapitola 6 (6.1 právní aspekty, 6.2 přesné rozdělení AI vs. autorka) |
| Popis konfigurace, přípustných hodnot a jejich významu | Kapitola 7 (formáty vstupů, pravidla, nastavení, JSON schéma) + menu `N` v aplikaci |
| Postup instalace a spuštění, návod k základním funkcím, odkaz na README | Kapitola 8 + `README.md` |
| Popis chybových stavů, případně kódů a řešení | Kapitola 9 |
| Ověření, testování, validace, popis testů, výsledků, zhodnocení | Kapitola 10 + `test/` |
| Přehled známých chyb / otevřených problémů | Kapitola 11 (známá omezení a otevřené problémy) |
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
  - 4 String processing (metody řetězců; regulární výrazy nejsou v projektu použity),
  - 5 Object oriented programming (třídy, konstruktory, `@property`, `@classmethod`, statické metody),
  - 6 Closure (vnořené funkce),
  - 7 Modul, Package and code management (`sys.argv`, `if __name__ == "__main__"`),
  - 8 Dědičnost, Interface (vícenásobná dědičnost mixinů),
  - 9 Coroutine, Generator (`yield`),
  - 10 Lambda (pouze `map`; `lambda` v projektu není),
  - 11 Unit testing (`unittest`),
  - 12 Parallel programming (`multiprocessing.Process`, `Queue`, `Event`, `Value`, `threading.Thread`, `queue.Queue`),
  - 13 Práce se souborovým systémem (textové soubory, JSON, `os`, `shutil`).
- **Oficiální dokumentace Pythonu (standardní knihovna):**
  - `multiprocessing` – <https://docs.python.org/3/library/multiprocessing.html>
  - `threading`, `queue` – <https://docs.python.org/3/library/threading.html>, <https://docs.python.org/3/library/queue.html>
  - `datetime` – <https://docs.python.org/3/library/datetime.html>
  - `json`, `unittest` – <https://docs.python.org/3/library/json.html>, <https://docs.python.org/3/library/unittest.html>
  - Formát iCalendar (`.ics`) – RFC 5545 (veřejná specifikace).
- **AI:** Při návrhu, refaktoringu, testování a vysvětlování kódu byla použita AI (umělá inteligence) jako nástroj. Nejde o převzatý kód třetích stran; autorka projektu za výsledný kód odpovídá podle pravidel kurzu. Přesné rozdělení částí kódu, které jsou dílem AI, a částí na úrovni schopností autorky je v kapitole 6.2.

---

*Konec dokumentace.*
