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
| Datum vypracování | 29. 12. 2026 – 1. 1. 2027 |
| Verze | 1.0 |
| Programovací jazyk | Python 3.8 nebo novější, pouze standardní knihovna |
| Dokument | `doc/dokumentace.md` |

Prohlašuji, že tento projekt jsem vypracovala sama, vlastními silami a s porozuměním každému řádku odevzdaného kódu. Veškerý kód je můj vlastní; nepoužívám žádné knihovny třetích stran ani převzaté části kódu. Při výuce a tvorbě mi byly oporou školní materiály k vláknům a procesům v Pythonu (`komunikace_python`) a oficiální dokumentace standardní knihovny Pythonu; všechny zdroje jsou uvedeny v kapitole 13.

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
- **Informace o charakteru práce:** jedná se o školní programátorský projekt předmětu programování; aplikace je odevzdávána jako samostatný program spustitelný bez vývojového prostředí.
- **Verze aplikace:** 1.0
- **Licence:** vlastní kód autorky určený pro školní účely (podrobnosti v kapitole 6).

---

# 2. Specifikace požadavků

## 2.1 Cíl a rozsah

Cílem je vytvořit univerzální konzolovou aplikaci, která pro různé nemocnice generuje a vyhledává přípustné rozpisy služeb lékařů. Služby jsou denní a noční, dvanáctihodinové. Nemocnice se mohou lišit počtem lékařů, jejich kvalifikacemi, délkou plánovaného období, požadavky na obsazení směn, dostupností lékařů, vztahy mezi lékaři a dalšími pravidly.

Aplikace musí:

- být konfigurovatelná bez zásahu do zdrojového kódu,
- používat **skutečné fyzicky paralelní zpracování** (více souběžně počítajících procesů),
- podporovat tři režimy hledání (BEZ OMEZENÍ, LIMIT N, TIMEOUT X),
- zůstat interaktivně ovladatelná během výpočtu,
- zaznamenávat průběh pro zpětnou analýzu (i po pádu nebo restartu PC),
- obsahovat něco navíc oproti zadání.

## 2.2 Funkční požadavky

| ID | Požadavek | Jak je splněn |
|---|---|---|
| FR1 | Načíst zadání nemocnice z textového souboru a zkontrolovat ho | Třída `Konfigurace` v `src/konfigurace.py`; každá chyba má text a číslo řádku. |
| FR2 | Reprezentovat lékaře, kvalifikace, období, denní/noční směny a počty lékařů na směnách | Datový model `Konfigurace`, `Pravidlo`; řádky `lekar`, `kvalifikace`, `obdobi`, `pokryti`, `pozadavek`. |
| FR3 | Podporovat různá pravidla plánování a jejich kombinace | Pravidla `max_denne`, `po_noci_zadna_denni`, `zakaz`, `jen_smena`, `zakaz_smena`, `pocet`, `serie`, `dvojice`, `spolecnik`, `preference`; podrobný výčet v kapitole 7. |
| FR4 | Režim BEZ OMEZENÍ – vyhledat všechna přípustná řešení | Prohledá všechny větve; všechna řešení počítá; ukládá je podle `max_ulozit` (volba `vsechny` = bez omezení). |
| FR5 | Režim LIMIT N – nejvýše N různých řešení | Sdílený stav hlídá počet přijatých řešení; po dosažení N se pracovní procesy zastaví. Pokud řešení není N, skončí po prohledání všech větví. |
| FR6 | Režim TIMEOUT X – nejvýše X sekund | Hlavní proces hlídá čas od startu; po vypršení nastaví ukončovací příznak a výsledky uzavře. |
| FR7 | Po spuštění aplikace se nic nepočítá samo | Aplikace čeká na `nacti` a potom na `start`; `start` je vždy až příkaz uživatele. |
| FR8 | Interaktivní ovládání během výpočtu: start, stav, pauza, pokračování, restart, ukončení | Hlavní smyčka v `src/aplikace.py` běží odděleně od pracovních procesů; vstup čte pomocné vlákno; příkazy `start`, `stav`, `pauza`, `pokracuj`, `restart`, `konec`. |
| FR9 | Zobrazení průběžného stavu a činnosti jednotlivých pracovních procesů | Příkaz `stav` vypíše režim, čas, počty řešení a tabulku procesů (PID, stav, úloha, uzly, řešení). |
| FR10 | Skutečné paralelní zpracování a konfigurovatelný počet pracovníků | `N` samostatných procesů `multiprocessing.Process`; počet lze zadat v konfiguraci nebo příkazem `procesy N`. |
| FR11 | Změna zadání i během běhu aplikace | Příkaz `nacti` při běžícím výpočtu nejdřív ověří nový soubor, potom starý výpočet bezpečně zastaví, načte nový a čeká na `start`. Neplatný soubor běžící výpočet nezastaví. |
| FR12 | Logování průběhu, které přežije pád/restart PC | Samostatný hlavní log a log každého pracovního procesu v `logy/beh-…/`; klíčové události se ihned ukládají na disk (`fsync`); při startu se detekují běhy bez řádku `KONEC`. |
| FR13 | Výstupy srozumitelné lékařům | Textová tabulka v konzoli, HTML přehled s tabulkami po dnech, CSV pro Excel. |
| FR14 | Něco navíc oproti zadání | Export služeb do kalendáře `.ics` pro každého lékaře. |
| FR15 | Ošetření chybových stavů | Chyby konfigurace s číslem řádku, chyby příkazů, chyby pracovního procesu, timeout, pád procesu, chyby zápisu; kapitola 9. |
| FR16 | Možnost spustit dvě instance programu najednou | Každý běh má jedinečné ID (čas + PID) a vlastní složku logů i výstupů; instance se neovlivňují (kapitola 8.7). |

## 2.3 Nefunkční požadavky

| ID | Požadavek | Poznámka |
|---|---|---|
| NFR1 | Jednoduchost a pochopitelnost kódu | Konzolová aplikace, žádné frameworky, jednoduché třídy a funkce, české komentáře; každý použitý prostředek je vysvětlen v této dokumentaci. |
| NFR2 | Bez knihoven třetích stran | Pouze standardní knihovna Pythonu; není potřeba `pip install`, Maven ani jiný správce balíčků. |
| NFR3 | Přenositelnost a spuštění bez IDE | Python 3.8+; `bin/run.bat` pro Windows, `bin/run.sh` pro macOS/Linux; hlavní soubor `main.py`. |
| NFR4 | Rychlost a efektivita | Předpočítané sestavy kandidátů, průběžné ořezávání větví, dávkové posílání řešení, skutečný paralelní běh; VT2 (4 066 278 řešení) zvládnou 4 procesy přibližně za 4 s. |
| NFR5 | Žádná duplicitní práce | Disjunktní rozdělení hledacího stromu, kombinace místo permutací, každý úkol odebírá právě jeden proces. |
| NFR6 | Bez uváznutí (deadlocku) | Hlavní proces nepřetržitě odebírá výsledky z fronty; nikdy nečeká na `join()` pracovníka, dokud jsou ve frontě nevybraná data; po timeoutu následuje `terminate()`/`kill()`. |
| NFR7 | Spolehlivost při pádu | Logy se průběžně ukládají na disk; výsledky se ukládají až po dávkách; chybový stav se hlásí a loguje. |
| NFR8 | Jednoznačná autorská identifikace | Hlavičky zdrojových souborů, README, tato dokumentace a Git historie. |

## 2.4 Aktéři a případy užití

Jediným aktérem je **uživatel** (plánovač služeb, případně učitel při testování). Uživatel komunikuje s aplikací příkazy v konzoli.

```mermaid
flowchart LR
    U["Uživatel (plánovač / učitel)"]
    subgraph APP["Aplikace Plánování služeb lékařů"]
        UC1(["Načíst a zkontrolovat konfiguraci"])
        UC2(["Zobrazit dostupné konfigurace"])
        UC3(["Spustit výpočet"])
        UC4(["Zobrazit průběžný stav"])
        UC5(["Pozastavit / obnovit výpočet"])
        UC6(["Restartovat výpočet"])
        UC7(["Ukončit aplikaci a procesy"])
        UC8(["Změnit režim / procesy / max_ulozit"])
        UC9(["Zobrazit výsledný rozpis"])
        UC10(["Uložit HTML, CSV a kalendáře .ics"])
        UC11(["Prohlédnout logy běhu"])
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

| Případ užití | Hlavní scénář | Alternativní / chybový scénář |
|---|---|---|
| Načíst konfiguraci | `nacti data/VO1.txt` → kontrola syntaxe a pravidel → výpis obsahu → čeká na `start`. | Chybný soubor → výpis `CHYBA v konfiguraci` s řádkem; předchozí běžící výpočet pokračuje; předchozí načtená konfigurace zůstává. |
| Spustit výpočet | `start` → příprava kandidátů, rozdělení úkolů, spuštění procesů → průběžné vybírání výsledků. | Bez načtené konfigurace → výzva k `nacti`; už běžící výpočet → výzva k `restart`. |
| Zobrazit stav | `stav` → tabulka stavu a pracovních procesů. | Bez běhu → zobrazení připraveného nastavení. |
| Pozastavit / obnovit | `pauza` → pracovníci se zastaví na kontrolním bodě; `pokracuj` → pokračují. | Pauza mimo běh → sdělení; `pokracuj` bez pauzy → sdělení. |
| Restartovat | `restart` → zastavení starého běhu (včetně procesů), založení nového běhu se stejným zadáním. | Bez konfigurace → výzva k `nacti`. |
| Ukončit | `konec` → zastavení pracovníků, uzavření logů, ukončení aplikace. | Pracovník nereaguje → po 2 s `terminate()`, po 3,5 s `kill()`. |
| Změnit nastavení | `rezim LIMIT 10`, `procesy 4`, `max_ulozit 100` → uloží se připravené nastavení. | Běží výpočet → změna se použije až po `restart`. |
| Zobrazit výsledek | `vypis 1` / `vypis vse` → tabulky po dnech. | Neexistující číslo → chyba s počtem uložených řešení. |
| Uložit výstupy | `uloz [slozka]` → HTML + CSV + `.ics` pro rozpis č. 1; `kalendar [cislo]` → `.ics` pro zvolený rozpis. | Bez výsledků → sdělení; chyba zápisu → hláška `CHYBA při ukládání…`. |
| Prohlédnout logy | `log` → poslední řádky hlavního a pracovních logů. | Zatím žádný běh → sdělení. |

## 2.5 Mapování na ukázky ze zadání

Všechny ukázky ze zadání jsou v repozitáři připraveny jako konfigurační soubory ve složce `data/`. Nejde o jediné možné situace – formát pravidel je obecný a kombinovatelný.

| Situace | Konfigurační soubor | Použitá pravidla | Ověřený výsledek |
|---|---|---|---|
| VO1 – Jednoduché plánování | `data/VO1.txt` | `pokryti` 1+1, `max_denne 1` | **4** přípustné rozpisy |
| VT2 – Individuální dostupnost | `data/VT2.txt` | `zakaz` dny, `zakaz` víkend, `jen_smena`, `pocet` min/max za týden, `max_denne`, `po_noci_zadna_denni` | **4 066 278** přípustných rozpisů (ukládá se prvních 100) |
| VU3 – Kvalifikace a vztahy | `data/VU3.txt` | `kvalifikace`, `pozadavek` min, `spolecnik`, `dvojice nesmi_spolu`, `zakaz` dny, `zakaz` víkend, `serie max_noci`, `jen_smena`, `max_denne` | režim LIMIT 10 → **10** různých platných rozpisů |
| O4V – Změny v průběhu období | `data/O4V.txt` | `pokryti` podle druhu dne, `zakaz` včetně `krome posledni_pondeli_mesice`, `zakaz_smena`, `pocet` max celkem, `dvojice spolu_jen vikend`, `serie max_dni`, `pocet` min týdně, `preference`, `max_denne` | režim LIMIT 1 → **1** platný rozpis |
| R5X – Nedostatek personálu | `data/R5X.txt` | `pokryti` 2+2, `zakaz` čtyřem lékařům v pátek, `max_denne 1` | **0** řešení; aplikace ihned vysvětlí, že v pátek neexistuje kombinace denní a noční sestavy |
| Demonstrace paralelního běhu | `data/UKAZKA.txt` | 6 lékařů, 7 dní, denní 2 / noční 1, `max_denne 1`, `po_noci_zadna_denni`, dva limity počtu | režim TIMEOUT 20 s → **14 377 869** nalezených řešení, uloženo prvních 200, vše ověřeno |

## 2.6 Přehled podporovaných pravidel

| Druh pravidla | Řádky konfigurace | Lze vyjádřit například |
|---|---|---|
| Obsazení směn | `pokryti` | počet lékařů na denní/noční směně podle druhu dne nebo konkrétních dní |
| Kvalifikace | `kvalifikace`, `pozadavek` | „na každé směně alespoň jeden chirurg“, „alespoň jeden anesteziolog“ |
| Dostupnost | `zakaz`, `zakaz_smena`, `jen_smena` | dovolená, volné dny, zákaz víkendů, pouze noční služby, pouze denní služby, pouze všední dny, výjimka z pravidla |
| Počty služeb | `pravidlo pocet` | min/max za celé období nebo za každý týden, zvlášť denní/noční/vše |
| Návaznosti | `pravidlo max_denne`, `pravidlo po_noci_zadna_denni` | max. jedna služba denně, zákaz denní služby po noční |
| Série | `pravidlo serie` | max. počet dní po sobě, max. počet nocí po sobě |
| Vztahy dvojic | `dvojice … nesmi_spolu`, `dvojice … spolu_jen` | dva lékaři nesmějí být na stejné směně; mohou být spolu jen o víkendu |
| Společník | `spolecnik` | lékař smí sloužit jen s někým z uvedené skupiny |
| Preference | `preference` | měkké přání („preferuje noční“); neovlivňuje přípustnost, pouze skóre |

---

# 3. Architektura aplikace

## 3.1 Přehled komponent

Aplikace běží jako **jeden hlavní proces** (řídicí centrum a uživatelské rozhraní), ve kterém je jedno pomocné vlákno pro čtení klávesnice, a **N pracovních procesů**, které skutečně paralelně hledají rozpisy. Komunikace mezi procesy je pouze lokální (fronty a sdílené příznaky standardní knihovny); aplikace nepoužívá síť, databázi ani externí služby.

```mermaid
flowchart TB
    subgraph MAIN["Hlavní proces (ředitel)"]
        UI["Konzolové rozhraní<br/>src/aplikace.py"]
        IN["Pomocné vlákno<br/>čtení vstupu (threading.Thread)"]
        CTRL["Řídicí centrum<br/>src/ridici.py (třída Ridici)"]
        STATE["Stav běhu<br/>třída Beh"]
        SPLIT["Dělení hledacího stromu<br/>hledac.priprav_ukoly"]
        LOGM["Hlavní log<br/>logy/beh-…/hlavni.log"]
        OUT["Výstupy<br/>src/vystup.py"]
    end

    subgraph WORKERS["Pracovní procesy (N × multiprocessing.Process)"]
        W1["Pracovník 1<br/>src/pracovnik.py"]
        W2["Pracovník 2"]
        WN["Pracovník N"]
    end

    CFG["Konfigurační soubory<br/>data/*.txt"]
    TQ[["Fronta úkolů<br/>multiprocessing.Queue"]]
    RQ[["Fronta výsledků<br/>multiprocessing.Queue"]]
    EV["Sdílené příznaky<br/>Event pauza / konec, RawValue misto"]
    WLOG["Logy pracovníků<br/>pracovnik-1.log, …"]
    FILES["Soubory výstupů<br/>HTML, CSV, .ics"]

    IN -->|"fronta příkazů (queue.Queue)"| UI
    UI --> CTRL
    CTRL --> STATE
    CTRL --> SPLIT
    CFG -->|"nacti"| CTRL
    SPLIT -->|"úkoly (prefixy)"| TQ
    TQ --> W1
    TQ --> W2
    TQ --> WN
    W1 -->|"dávky řešení, stav"| RQ
    W2 --> RQ
    WN --> RQ
    RQ -->|"průběžné vybírání"| CTRL
    EV <--> CTRL
    EV <--> W1
    EV <--> W2
    EV <--> WN
    CTRL --> LOGM
    W1 --> WLOG
    CTRL --> OUT
    OUT --> FILES
```

**Deployment (rozmístění):** vše běží na jednom počítači uživatele. Hlavní proces spouští pracovní procesy jako své potomky; po skončení nebo ukončení aplikace nezůstávají žádné procesy běžet. Logy a výstupy jsou obyčejné soubory v pracovní složce projektu. Žádné síťové porty, žádný server, žádná databáze.

## 3.2 Moduly a jejich odpovědnosti

| Soubor | Hlavní zodpovědnost | Klíčové třídy / funkce |
|---|---|---|
| `main.py` | Vstupní bod; ochrana `if __name__ == "__main__":` kvůli Windows (spawn). | – |
| `src/aplikace.py` | Konzolové menu, čtení příkazů v pomocném vlákně, hlavní smyčka, nápověda. | `spustit_aplikaci`, `zpracuj_prikaz`, `_vstupni_vlak`, `NAPOVEDA` |
| `src/konfigurace.py` | Načtení textového souboru, parsování řádků, výrazy dnů, kontrola a výpis konfigurace. | `Konfigurace`, `Pravidlo`, `ChybaKonfigurace`, `nacti_konfiguraci`, `nacti_vyraz_dnu`, `parsuj_rezim` |
| `src/hledac.py` | Kandidáti na směny, přírůstkové přidávání/odebírání, backtracking, úplný validátor, rozdělení na úkoly, skóre preferencí. | `StavHledani`, `priprav_kandidaty`, `tym_vyhovuje`, `pridat_tym`, `odebrat_tym`, `projdi_prefix`, `zkontroluj_rozpis`, `priprav_ukoly` |
| `src/pracovnik.py` | Kód jednoho pracovního procesu: odebírá úkoly, hledá, posílá dávky výsledků a stav. | `prace_pracovnika` |
| `src/ridici.py` | Řízení běhu, nastavení, front, procesů, časovače, limitů, příkazů, výsledků a exportů. | `Ridici`, `Beh`, `Nastaveni`, `nastaveni_z_konfigurace`, `popis_rezimu` |
| `src/logovani.py` | Zápis událostí s časem, PID, názvem procesu a vlákna; hledání nedokončených běhů. | `Logovani`, `najdi_nedokoncene_behy`, `posledni_radky` |
| `src/vystup.py` | Textová tabulka, HTML, CSV, kalendáře `.ics`, pomocné formátování. | `vypis_tabulku`, `zapis_html`, `zapis_csv`, `uloz_kalendar`, `uloz_vystupy` |
| `test/` | Automatické testy (vestavěný `unittest`). | `test_konfigurace.py`, `test_hledac.py`, `test_vystup.py`, `test_paralelne.py`, `test_aplikace.py` |
| `data/` | Vzorové konfigurace ze zadání a demonstrační úloha. | `VO1.txt`, `VT2.txt`, `VU3.txt`, `O4V.txt`, `R5X.txt`, `UKAZKA.txt`, `chyba_ukazka.txt` |
| `bin/` | Spouštěcí skripty bez IDE. | `run.bat`, `run.sh`, `testy.bat`, `testy.sh` |

## 3.3 Třídy a datový model

```mermaid
classDiagram
    class Ridici {
        +konfigurace: Konfigurace
        +nastaveni: Nastaveni
        +stav: str
        +beh: Beh
        +nacti(cesta)
        +start()
        +restart()
        +pauza()
        +pokracuj()
        +zkontroluj_beh()
        +stav_text()
        +prikaz_vypis(arg)
        +prikaz_uloz(adresa)
        +prikaz_kalendar(tokeny)
        +prikaz_log()
        +shutdown()
    }
    class Beh {
        +run_id: str
        +log_dir: str
        +nastaveni: Nastaveni
        +procesy: list
        +pids: dict
        +ukoly: Queue
        +vysledky: Queue
        +pauza: Event
        +konec_event: Event
        +misto: RawValue
        +ulozene: list
        +nalezeno_celkem: int
        +stav_pracovniku: dict
        +hotovo: bool
        +duvod: str
    }
    class Nastaveni {
        +rezim: str
        +limit: int
        +timeout: float
        +procesy: int
        +max_ulozit: int/None
        +zkopiruj()
    }
    class Konfigurace {
        +zdroj: str
        +zacatek: date
        +pocet_dni: int
        +lekari: list
        +index_lekari: dict
        +kvalifikace: list
        +pocty: list
        +pravidla: list
        +kandidati: list
        +nastaveni: dict
        +popis()
    }
    class Pravidlo {
        +typ: str
        +popis: str
        +radek: int
        +udaje: dict
    }
    class StavHledani {
        +rozpis: list
        +pocet_den: list
        +pracuje: list
        +celkem: list
        +tyden: list
    }
    class Logovani {
        +cesta: str
        +chyba: str
        +zapis(udalost, text, sync)
        +close()
    }
    class Pracovnik {
        <<funkce modulu>>
        +prace_pracovnika(konfigurace, ukoly, vysledky, pauza, konec, misto, log_dir, run_id, id)
    }

    Ridici "1" --> "0..1" Beh : řídí
    Ridici "1" --> "1" Konfigurace : načtená
    Ridici "1" --> "1" Nastaveni : připravené
    Beh "1" --> "1" Nastaveni : snímek běhu
    Beh "1" --> "0..N" Logovani : hlavní log
    Konfigurace "1" --> "0..N" Pravidlo : pravidla
    Konfigurace "1" --> "0..N" StavHledani : kandidáti
    Pracovnik ..> Konfigurace : čte
    Pracovnik ..> StavHledani : vytváří
    Pracovnik ..> Logovani : vlastní log
```

**Vysvětlení datového modelu:**

- `Konfigurace` je neměnná po načtení (jen se k ní jednou doplní `kandidati`). Obsahuje jména lékařů v pořadí, ve kterém byli zadáni (index lékaře = pozice v seznamu), jejich kvalifikace jako množiny řetězců, matici požadovaných počtů `pocty[den][smena]`, seznam `pravidla` a seznam požadavků na kvalifikaci `pozadavky`. Index směny `0 = DENNI`, `1 = NOCNI`; směna s pořadovým číslem `index` patří dni `index // 2` a typu `index % 2`.
- `Pravidlo` je jeden záznam z konfigurace: `typ` rozhoduje, jak se pravidlo vyhodnocuje, `udaje` nesou parametry (například index lékaře, množinu dní, číslo). `popis` a `radek` slouží pro výpis a ladění.
- `StavHledani` je pomocná struktura jednoho rekurzivního hledání: rozpracovaný `rozpis`, počty služeb lékaře v jednotlivých dnech, příznaky denní/noční služby, počty za týden a za celé období. Díky ní se pravidla kontrolují v konstantním čase bez procházení celého rozpisu.
- `Nastaveni` je oddělené od `Konfigurace`: udržuje připravený režim, počet procesů a `max_ulozit`. Při startu se vytvoří **snímek** (`Beh.nastaveni`), takže změna připraveného nastavení během běhu neovlivní právě běžící výpočet, ale až následující `restart`.
- `Beh` sdružuje vše k jednomu běhu: ID, složku logů, procesy, fronty, příznaky, výsledky, stav pracovníků a důvod ukončení.
- `Logovani` obaluje jeden otevřený textový soubor; zapisuje čas, PID, název procesu, název vlákna, událost a text.
- Pracovní proces není třída, ale funkce `prace_pracovnika`; její parametry jsou předány při vytvoření `multiprocessing.Process`. To je jednodušší a odpovídá školním ukázkám.

## 3.4 Návrhové vzory a principy

| Vzor / princip | Kde se projevuje | Proč je použit |
|---|---|---|
| **Master–Worker** (řídicí proces a pracovníci) | `Ridici` vytváří N procesů `prace_pracovnika` | Skutečný paralelní výpočet bez sdílené paměti; hlavní proces zůstává ovladatelný. |
| **Producer–Consumer** | Fronta úkolů `ukoly` (producent = ředitel, konzumenti = pracovníci) a fronta výsledků `vysledky` (producenti = pracovníci, konzument = ředitel) | Přirozeně odděluje rozdělení práce, výpočet a sběr výsledků; fronty jsou bezpečné mezi procesy. |
| **Oddělení modelu, logiky a zobrazení** (separation of concerns) | `konfigurace.py` (data), `hledac.py` + `ridici.py` (logika), `aplikace.py` + `vystup.py` (zobrazení) | Každá část se dá vysvětlit, otestovat a měnit samostatně. |
| **Snímek nastavení (immutable snapshot)** | `Nastaveni.zkopiruj()` do `Beh.nastaveni` | Během výpočtu lze měnit připravené nastavení, ale běžící výpočet se nezmění. |
| **Hodnotové objekty** | hotový rozpis = neměnná `tuple` sestav; sestava = `tuple` indexů lékařů | Bezpečné předávání mezi procesy, snadné porovnání a ukládání do množiny. |
| **Monitor / sdílený stav** | `Beh` vlastní hlavní proces; pracovníci dostávají jen fronty, `Event` a `RawValue` | Žádná složitá sdílená paměť; žádné zámky nad výsledky. |
| **Tovární funkce** | `nastaveni_z_konfigurace`, `priprav_kandidaty`, `nastaveni.zkopiruj` | Jedno místo, kde vzniká nastavení / kandidáti / kopie. |
| **Rozvětvení podle typu pravidla** | `Pravidlo.typ` + obsluha v `hledac.py` | Jednoduché a čitelné rozšíření o nový typ pravidla bez složité hierarchie tříd. |

## 3.5 Paralelní zpracování a synchronizace

### 3.5.1 Proč procesy a proč jedno vlákno

Python používá globální zámek interpretu (GIL): vlákna jednoho interpretu se sice střídají, ale v jedné chvíli vykonává Python bytecode jen jedno z nich. Pro **výpočetně náročné hledání** proto vlákna nepřinesou skutečné zrychlení. Řešením je více **procesů** (`multiprocessing.Process`), z nichž každý má vlastní paměť a běží skutečně současně na jiném jádře procesoru. To přesně odpovídá školnímu pravidlu „vlákno na čekání, proces na počítání“.

V hlavním procesu je jedno **pomocné vlákno** `VstupniVlakno` (daemon), které pouze blokujícím `input()` čte řádky z klávesnice a vkládá je do `queue.Queue`. Hlavní vlákno tak nikdy nečeká na klávesnici: ve smyčce po 0,1 s kontroluje frontu příkazů, a když nic nepřijde, volá `Ridici.zkontroluj_beh()`, který průběžně odebírá výsledky, hlídá timeout a dokončení. Díky tomu je aplikace ovladatelná i během intenzivního výpočtu.

### 3.5.2 Rozdělení práce na nezávislé úkoly

Hledání tvoří strom: v každém uzlu se vybere sestava pro další směnu a pokračuje se na další směnu. Funkce `priprav_ukoly(konfigurace, cil_ukolu)` rozdělí tento strom na **disjunktní prefixy**:

1. Začne se prázdným prefixem (fronta `fronta = deque([()])`).
2. Dokud je fronta menší než `cil_ukolu` a nepřekročil se počet expanzí `max_expansi`, vezme se první prefix, znovu se sestaví jeho stav a zkusí se všechny kandidátské sestavy pro další směnu.
3. Pokud rozšířením vznikne **hotový rozpis** (prefix měl už všech `2 × D` směn), ověří se a uloží se do `hotove`; do fronty se nevrací.
4. Jinak se nové prefixy přidají do fronty. Původní prefix z fronty zmizel a byl nahrazen svými potomky – množina prefixů ve frontě je stále **disjunktní pokrytí** dosud neprohledané části stromu.
5. Po skončení cyklu jsou prefixy ve frontě zadány jako úkoly `(id_ulohy, prefix)` do fronty `ukoly`. Ředitel spočítá `pocet_pracovniku = min(procesy, len(ukoly))`, přidá do fronty pro každého pracovníka ukončovací značku `None` a spustí procesy.

Parametry v `Ridici.zahaj_beh`: `cil_ukolu = max(8, procesy * 4)`, výchozí `max_expansi = max(2, cil_ukolu // 2)`. Díky tomu vznikne pro větší úlohy dostatek menších úkolů (např. pro VU3 19 úkolů, pro O4V několik desítek) a pracovníci se lépe vyrovnají. Pro malé úlohy se část řešení může najít už při dělení (`hotove`), zbytek dostanou pracovníci.

**Proč se práce nedělá dvakrát:**

- Prefixy ve frontě jsou navzájem disjunktní – každý hotový rozpis má právě jeden prefix (svou počáteční část) a ten je právě v jednom úkolu.
- `hotove` obsahuje jen rozpisy, které už byly celé sestavené při dělení, a ty se z fronty odstranily.
- Sestava na směně je kombinace (`itertools.combinations`) setříděná podle indexů lékařů, takže stejná skupina lékařů nevznikne v různém pořadí.
- Každý úkol z `multiprocessing.Queue` dostane právě jeden pracovník.

### 3.5.3 Hledání a průběžná kontrola pravidel

1. **Kandidátské sestavy** (`priprav_kandidaty`): pro každou směnu se předpočítají všechny kombinace lékařů požadovaného počtu, které splňují statická pravidla:
   - lékař může na daný den a typ směny (`zakaz`, `zakaz_smena`, `jen_smena`),
   - sestava splňuje všechny `pozadavek` na kvalifikaci,
   - ve dvojici nejsou lékaři, kteří nesmějí být spolu (`nesmi_spolu`),
   - dvojice `spolu_jen` je povolena jen v povolené dny,
   - lékař s pravidlem `spolecnik` má v sestavě alespoň jednoho uvedeného společníka.
2. **Backtracking** (`projdi_prefix`): rekurzivní funkce `hledej(index)` zkouší kandidáty pro směnu `index`. Při přidání sestavy (`pridat_tym`) se přírůstkově zkontrolují dynamická pravidla:
   - `max_denne` – počet služeb lékaře v daný den,
   - `po_noci_zadna_denni` – zda lékař nebyl včera v noci,
   - `pocet` – okamžitě max; u min se ověří, zda zbývající počet směn v daném rozsahu ještě stačí na dosažení minima (tabulky `zbyva_celkem` a `zbyva_tyden`),
   - `serie` – počet dnů/nocí po sobě jdoucích končících aktuálním dnem.
   Když pravidlo selže, `pridat_tym` vrátí `False` a změny se vrátí; jinak se rekurzivně pokračuje další směnou a po návratu se sestava odebere (`odebrat_tym`).
3. **List stromu:** všechny směny jsou obsazené. Protože každá kandidátská sestava prošla statickými pravidly a každé přidání prošlo dynamickými pravidly, je hotový rozpis platný. Volitelný parametr `overuj_konci=True` navíc pustí nezávislý validátor `zkontroluj_rozpis`. Produkční hledání tento krok vynechává kvůli rychlosti (u milionů řešení by šlo o zbytečnou práci navíc); nezávislý validátor používají testy a ruční kontrola.
4. **Úplný validátor** `zkontroluj_rozpis(konfigurace, rozpis)` je nezávislá kontrola celého rozpisu proti všem pravidlům. Používají ho testy, `overuj_konci=True` a lze ho použít i pro ruční ověření libovolného rozpisu. Díky němu je možné kdykoli dokázat, že výsledky odpovídají zadání.

### 3.5.4 Komunikace mezi procesy

| Mechanismus | Směr | Význam |
|---|---|---|
| `multiprocessing.Queue` `ukoly` | ředitel → pracovníci | Položka `(id_ulohy, prefix)`; `None` je ukončovací značka (sentinel). Všechny úkoly se vloží před spuštěním procesů, proto každý pracovník dříve či později dostane `None` a skončí. |
| `multiprocessing.Queue` `vysledky` | pracovníci → ředitel | Zprávy typu `davka`, `stav`, `uloha_hotova`, `chyba` (viz kapitola 5.2). |
| `multiprocessing.Event` `pauza` | ředitel → pracovníci | Nastavený = pracovníci se mají zastavit. |
| `multiprocessing.Event` `konec` | ředitel → pracovníci | Nastavený = pracovníci mají co nejdříve ukončit práci (limit, timeout, chyba, ukončení). |
| `multiprocessing.RawValue("i", …)` `misto` | ředitel ↔ pracovníci | Počet míst pro ukládání řešení: `-1` = ukládat všechny, `0` = už neukládat (jen počítat), kladné číslo = zbývající kapacita. Bez zámku – jde o jedno celé číslo, přesnost stačí na úrovni dávek. |
| `multiprocessing.Process.join/terminate/kill` | ředitel → pracovníci | Čekání na řádné skončení; tvrdé ukončení při timeoutu nebo chybě. |

**Dávkování řešení:** Při velkém počtu řešení (např. VT2 má přes 4 miliony) by posílání každého řešení zvlášť přes frontu bylo pomalé. Pracovník proto řešení shromažďuje do dávky `davka` (seznam dvojic `(rozpis, skore)`) a odešle ji, když má 200 položek nebo uplyne 0,15 s. Ke každé dávce přikládá **kumulativní počet** `celkem_v_ulaze` řešení nalezených v dané úloze. Ředitel si pro každou úlohu pamatuje poslední kumulativní hodnotu (`Beh.pocet_uloh`) a k celkovému počtu přičte jen rozdíl. Tím je zaručeno, že se žádné řešení nezapočítá dvakrát a že se započítají i řešení, která se už neposílají kvůli naplněnému `max_ulozit`.

Když je `max_ulozit` naplněn (sdílené `misto` klesne na 0), pracovník dál normálně prohledává, ale řešení už nebere do dávky (necomputuje ani skóre preferencí) a přibližně každých 0,25 s pošle prázdnou dávku s novým kumulativním počtem. Ředitel tak dostává přesné počty, aniž by musel přenášet miliony rozpisu.

**Proč hlavní proces nedojde k uváznutí na frontě:** `join()` na pracovníka by se mohl zablokovat, pokud by jeho pomocné vlákno fronty čekalo na místo v rouře a ředitel data neodebíral (upozornění přímo v školním README k `multiprocessing.Queue`). Proto `zkontroluj_beh()` při každém průchodu vybere **všechny** dostupné zprávy (`get_nowait()` v cyklu) a `join()` volá až ve chvíli, kdy jsou všichni pracovníci mrtví a fronta je vybraná. Při zastavení (`zastav_aktivni`) se výsledky také průběžně odebírají a zahazují, jen aby se uvolnila roura.

### 3.5.5 Ovládání během výpočtu

- **Pauza:** `pauza()` nastaví `Event` `pauza` a přepne stav na `PAUZA`. Pracovníci kontrolují příznaky uvnitř hledání. Aby čtení sdíleného `Event` nebylo při každém kroku pomalé (zámek uvnitř `Event` by se mezi procesy srážel), čtou se příznaky jen zhruba po každých **256 krocích** (a hned na začátku). Při rychlosti stovek tisíc kroků za sekundu je reakce do zlomku milisekundy. Když je `pauza` nastavená, pracovník čeká v cyklu `time.sleep(0.05)`, dokud se pauza nezruší nebo nepřijde `konec`.
- **Pokračování:** `pokracuj()` zruší `pauza`; pracovníci pokračují přesně tam, kde přestali (rozpracovaný stav zůstává v jejich paměti).
- **Limit N:** Ředitel přijímá řešení z dávek. Když počet uložených dosáhne `N`, nastaví `dosazeno_limitu`, `Event konec`, zruší `pauza` (aby se probudili i pozastavení pracovníci), nastaví `misto = 0` a poznamená čas zastavování. Pracovníci se do 256 kroků zastaví; případné další dávky už ředitel ignoruje. Výsledkem je přesně `N` různých platných řešení.
- **Timeout X:** Ředitel si při startu uloží `konec_limit = zacatek + X`. V `zkontroluj_beh()` porovnává `time.monotonic()` s limitem; po vypršení nastaví `casovac_vyprsel`, `Event konec`, zruší `pauza` a dál jen čeká na doběhnutí pracovníků. Pauza se do času počítá (zadání říká „max po určený časový limit“, čas běží od startu). Po vypršení se ještě přijmou dávky, které pracovníci stihli odeslat před zastavením.
- **Restart / `nacti` / `konec`:** Ředitel nastaví `Event konec`, zruší `pauza`, průběžně odebírá frontu výsledků (aby se pracovníci nezablokovali na `put`), čeká až 1,5 s na řádné skončení, pak zavolá `terminate()` a případně `kill()`. Následně uzavře fronty (`cancel_join_thread`, `close`), zapíše `KONEC` do hlavního logu a uvolní procesy. Teprve potom může začít nový běh nebo aplikace skončit.
- **Chyba pracovníka:** Pracovník chybu zachytí, zapíše traceback do svého logu a pošle zprávu `chyba`. Ředitel nastaví `konec` pro ostatní, poznamená chybu a po jejich skončení uzavře běh s důvodem `CHYBA`. Stejně se pozná pád procesu podle nenulového `exitcode` (např. segfault nebo vynucené ukončení).

### 3.5.6 Životní cyklus běhu a pracovního procesu

```mermaid
stateDiagram-v2
    [*] --> BEZ_KONFIGURACE
    BEZ_KONFIGURACE --> PRIPRAVENO : nacti (platny soubor)
    PRIPRAVENO --> BEZI : start / restart
    BEZI --> PAUZA : pauza
    PAUZA --> BEZI : pokracuj
    BEZI --> HOTOVO : vsechny vetve / LIMIT / TIMEOUT / CHYBA
    PAUZA --> HOTOVO : TIMEOUT / CHYBA
    BEZI --> PRIPRAVENO : nacti (jiny soubor) / restart (zastaveni stareho)
    PAUZA --> PRIPRAVENO : nacti / restart
    HOTOVO --> BEZI : start / restart (novy beh)
    HOTOVO --> PRIPRAVENO : nacti
    PRIPRAVENO --> BEZ_KONFIGURACE : (jen před načtením)
    BEZI --> [*] : konec
    PAUZA --> [*] : konec
    PRIPRAVENO --> [*] : konec
    HOTOVO --> [*] : konec
    BEZ_KONFIGURACE --> [*] : konec
```

Stav pracovního procesu v tabulce `stav`:

| Stav | Význam |
|---|---|
| `startuje` | Proces byl vytvořen, ještě neposlal první zprávu. |
| `čeká` | Nemá rozpracovanou úlohu (čeká na `ukoly.get()` nebo skončil úlohu). |
| `hledá` | Zpracovává úlohu; v tabulce je vidět její ID, počet uzlů a přijatá řešení. |
| `pauza` | Zobrazeno v tabulce, když je globální stav `PAUZA` a proces je naživu. |
| `hotovo` | Proces řádně skončil. |
| `chyba` | Proces ohlásil výjimku nebo skončil s nenulovým kódem. |

### 3.5.7 Ochrana proti chybám a konzistence

- Hlavní proces jako jediný mění `Beh` (výsledky, počty, stav pracovníků) – odpadá potřeba zámků nad sdílenými objekty.
- Pracovníci nikdy nepřistupují k `Beh`; dostanou jen konfiguraci (kopii přes pickle), fronty, příznaky a `RawValue`.
- Příznaky `Event` jsou mezi procesy bezpečné; jejich čtení je jen zředěné kvůli rychlosti.
- `RawValue` `misto` je jediné celé číslo; případné drobné zpoždění (např. dva pracovníci ještě pošlou dávku poté, co ředitel nastavil 0) nevadí – ředitel ukládá jen do kapacity a počty bere z kumulativních hodnot.
- Při výjimce v pracovníkovi se neztratí informace: traceback jde do jeho logu i zprávou řediteli; ředitel chybu vypíše v souhrnu a uloží do hlavního logu.
- Po každém dokončeném nebo přerušeném běhu se uzavřou fronty a spojí se všechny procesy; testy kontrolují, že po `restart`, `nacti` a `konec` nezůstávají živé procesy.

## 3.6 Logování a zpracování chyb

- **Hlavní log** `logy/beh-<ID>/hlavni.log` zachycuje: `START` (konfigurace, režim, procesy, `max_ulozit`), `ROZDELENI` (počet úkolů, hotových řešení, případný důvod bez řešení), `BEZ_RESENI`, `SPUSTENI`, `ULOHA_HOTOVA`, `LIMIT_DOSAZEN`, `TIMEOUT`, `LIMIT_ULOZENI`, `CHYBA`, `PAUZA`, `POKRACUJ`, `KONEC` (důvod, počty, čas, poznámka).
- **Log pracovníka** `pracovnik-N.log` zachycuje: `START`, `ULOHA_START`, vybrané `RESENI` (prvních 50 a pak každé tisící – aby log nebyl obrovský), `ULOZENI_PLNE` (když se přestala ukládat řešení), `ULOHA_KONEC` / `ULOHA_PRERUSENA`, `CHYBA`, `KONEC`.
- **Formát řádku:** `RRRR-MM-DD HH:MM:SS.mmm | PID <pid> | <název procesu> | <název vlákna> | <UDALOST> | <text>`. Díky PID, názvu procesu a vlákna lze zpětně rekonstruovat činnost každého procesu i hlavního vlákna.
- **Trvanlivost:** každý zápis se ihned `flush()`uje; důležité události (`START`, `SPUSTENI`, `KONEC`, `CHYBA`, `PAUZA`, `POKRACUJ`, `LIMIT_DOSAZEN`, `TIMEOUT`, `ULOHA_START`, `ULOHA_KONEC`, …) a nejméně jednou za sekundu se volá `os.fsync()`, takže data přežijí pád procesu i restart operačního systému (ztratí se nanejvýš poslední sekunda běžných řádků).
- **Detekce nedokončeného běhu:** `najdi_nedokoncene_behy("logy")` projde složky `beh-*` a hledá v `hlavni.log` řetězec `| KONEC |`. Když chybí, běh se při startu aplikace vypíše jako nedokončený (pravděpodobný pád, restart PC nebo jiná běžící instance).
- **Chyby zápisu:** pokud se log nepodaří otevřít, start výpočtu se nezahájí a vypíše se `CHYBA: Nepodařilo se otevřít log…`. Pokud zápis selže během běhu (např. plný disk), běh pokračuje a chyba se objeví v poznámce na konci; aplikace nespadne.

## 3.7 Rozšiřitelnost

- **Nový typ pravidla:** přidat větev v `nacti_konfiguraci_z_textu` (parsování na `Pravidlo`), doplnit statickou kontrolu do `tym_vyhovuje` (pokud se rozhoduje z jedné sestavy) nebo dynamickou do `pridat_tym` / `_porusuje_po_pridani`, a doplnit kontrolu do `zkontroluj_rozpis`. Hledač, ředitel ani rozhraní se nemění.
- **Nový typ výstupu:** přidat funkci do `src/vystup.py` a zavolat ji z příkazu v `Ridici`.
- **Změna kalendářních časů:** časy jsou na jednom místě v `_ics_udalost` (`07:00`, `19:00`).
- **Konfigurovatelnost bez zásahu do kódu:** všechny ukázky i běžné variace (jiní lékaři, jiné kvalifikace, délka období, počty na směnách, dostupnost, vztahy, preference) se řeší jen změnou textového souboru v `data/`.

---

# 4. Popis běhu aplikace

## 4.1 Spuštění a načtení konfigurace

Po spuštění `main.py` se vypíše úvodní obrazovka s dostupnými soubory v `data/` a upozorněním na případné nedokončené běhy. Spustí se pomocné vlákno pro čtení vstupu. Hlavní smyčka čeká na příkazy; žádný výpočet nezačne sám.

Při příkazu `nacti`:

1. `Ridici._najdi_soubor` zkusí cestu přímo, pak ji doplní o `data/` a případně `.txt`.
2. `nacti_konfiguraci` přečte soubor (UTF-8), první průchod zpracuje `obdobi`, `lekar` a volitelné nastavení, další průchody kvalifikace, pokrytí, požadavky a pravidla. Chyba obsahuje číslo řádku.
3. Ověří se, že pro každý den a typ směny existuje právě jedno `pokryti`.
4. `priprav_kandidaty` předpočítá kandidátské sestavy pro všechny směny.
5. Pokud je vše v pořádku a nějaký výpočet právě běží, zavolá se `zastav_aktivni` (starý běh se ukončí a zapíše `KONEC PRERUSENO`); poté se uloží nová konfigurace a nastavení z ní. Stav je `PRIPRAVENO` a aplikace čeká na `start`.

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant A as Hlavní smyčka (aplikace.py)
    participant R as Ridici
    participant K as Konfigurace
    U->>A: nacti data/VO1.txt
    A->>R: nacti("data/VO1.txt")
    R->>K: nacti_konfiguraci(cesta)
    K-->>R: Konfigurace (nebo ChybaKonfigurace s řádkem)
    R->>R: priprav_kandidaty(konfigurace)
    alt soubor je platný
        opt právě běží výpočet
            R->>R: zastav_aktivni("nacteni nove konfigurace")
        end
        R-->>A: výpis obsahu a nastavení, stav PRIPRAVENO
        A-->>U: [OK] Načtena konfigurace… Připraveno. Napiš start.
    else soubor je neplatný
        R-->>A: CHYBA v konfiguraci (řádek …)
        A-->>U: chybová hláška; běžící výpočet pokračuje dál
    end
```

## 4.2 Spuštění výpočtu

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant A as Hlavní smyčka
    participant R as Ridici
    participant H as Hledač (priprav_ukoly)
    participant W as Pracovní procesy (N)
    U->>A: start
    A->>R: start()
    R->>R: zkontroluj konfiguraci a stav
    R->>H: priprav_ukoly(konfigurace, cil_ukolu, max_expansi)
    H-->>R: ukoly (prefixy), hotove (hotové rozpisy), duvod
    R->>R: založí složku logů a hlavní log, START, ROZDELENI
    R->>R: přijme řešení z hotove (počítá, ukládá podle max_ulozit)
    alt nejsou žádné úkoly nebo už je dosažen limit
        R->>R: uzavři běh (BEZ_RESENI / LIMIT / HOTOVO)
        R-->>A: souhrn HOTOVO
    else existují úkoly
        R->>R: vytvoří Queue ukoly, Queue vysledky, Eventy, RawValue misto
        R->>R: vloží úkoly a N sentinelů None do fronty ukoly
        R->>W: Process.start() pro každého pracovníka
        W->>W: prace_pracovnika – čeká na úkoly
        R-->>A: Spuštěn výpočet: X úkolů, N procesů…
        A-->>U: hláška o spuštění
    end
```

Po startu běží v hlavní smyčce cyklus: zkusit přečíst příkaz (`fronta_vstupu.get(timeout=0.1)`), když nic nepřišlo, zavolat `Ridici.zkontroluj_beh()`. Ten při každém průchodu vybere dostupné zprávy z `vysledky`, zpracuje dávky, zkontroluje timeout, případně ukončí mrtvé procesy a při dokončení vypíše souhrn. Po dokončení všech pracovníků se stav přepne na `HOTOVO` a výsledky zůstanou k dispozici pro `vypis`, `uloz`, `kalendar` a `log`.

## 4.3 Pauza, pokračování, limit, timeout

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant R as Ridici
    participant E as Event pauza / konec, RawValue misto
    participant W as Pracovní procesy
    participant F as Fronta výsledků
    Note over W,F: Běžící výpočet posílá dávky (davka, stav, uloha_hotova)
    U->>R: pauza
    R->>E: pauza.set(), stav = PAUZA, log PAUZA
    W->>W: při nejbližším kontrolním kroku (do 256 kroků) čeká
    U->>R: stav
    R->>F: vybere již odeslané dávky
    R-->>U: POZASTAVENO + tabulka (pauza)
    U->>R: pokracuj
    R->>E: pauza.clear(), stav = BEZI, log POKRACUJ
    W->>W: pokračují od rozpracovaného stavu
    alt dosažen LIMIT N
        R->>R: při přijetí N-tého řešení: dosazeno_limitu, konec.set(), pauza.clear(), misto=0
        W->>W: zastaví se, pošlou zbytek dávky, skončí
        R->>R: po smrti všech procesů uzavře běh (LIMIT)
    else vyprší TIMEOUT X
        R->>R: v zkontroluj_beh: casovac_vyprsel, konec.set(), pauza.clear()
        W->>W: zastaví se, pošlou zbytek dávky, skončí
        R->>R: uzavře běh (TIMEOUT)
    end
```

Detailní chování při dosažení limitu: ředitel přijímá řešení po jednom z dávky. Jakmile by počet přesáhl `N`, uloží jen do `N` a zbytek dávky i všechny další dávky ignoruje; `nalezeno_celkem` zůstane přesně `N`. Pracovníci se zastaví na základě `Event konec` (nejpozději do 256 kroků) a ředitel jejich procesy spojí.

## 4.4 Restart a změna konfigurace za běhu

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant R as Ridici
    participant W as Pracovní procesy
    U->>R: restart
    R->>W: konec.set(), pauza.clear()
    loop dokud jsou procesy živé (max 1,5 s)
        R->>R: odebírá a zahazuje výsledky z fronty
    end
    opt procesy ještě žijí
        R->>W: terminate(), případně kill()
    end
    R->>R: uzavře fronty, zapíše KONEC PRERUSENO do starého logu
    R->>R: zahaj_beh() – nový run_id, nový log, nové fronty a procesy
    R-->>U: Restartuji výpočet… + hláška o spuštění
```

Při příkazu `nacti` za běhu se nejdřív nový soubor načte a zkontroluje. Teprve když je platný, starý výpočet se zastaví stejně jako u restartu a nahradí se novou konfigurací; aplikace pak čeká na `start` (sama nezačne). Když je nový soubor chybný, vypíše se chyba a starý výpočet běží dál bez přerušení.

## 4.5 Průběh jednoho úkolu v pracovním procesu

```mermaid
flowchart TD
    A["Pracovník spuštěn<br/>START do vlastního logu"] --> B["stav: čeká"]
    B --> C{"ukoly.get(timeout=0,2)"}
    C -->|"timeout a konec není nastaven"| B
    C -->|"None (sentinel)"| Z["stav: hotovo, KONEC, konec procesu"]
    C -->|"None a konec je nastaven"| Z
    C -->|"(id_ulohy, prefix)"| D["stav: hledá<br/>sestav StavHledani z prefixu"]
    D --> E["projdi_prefix: rekurzivní backtracking"]
    E --> F{"další platný rozpis?"}
    F -->|"ano"| G{"misto != 0?"}
    G -->|"ano"| H["přidat (rozpis, skóre) do dávky"]
    G -->|"ne"| I["jen zvýšit počet v úloze"]
    H --> J{"dávka ≥ 200 nebo uplynulo 0,15 s?"}
    I --> J
    J -->|"ano"| K["poslat zprávu davka s kumulativním počtem"]
    J -->|"ne"| L{"konec je nastaven?"}
    K --> L
    L -->|"ne"| E
    L -->|"ano"| M["poslat zbytek dávky, ULOHA_PRERUSENA, konec"]
    F -->|"ne (konec stromu)"| N["poslat zbytek dávky"]
    N --> O{"konec je nastaven?"}
    O -->|"ne"| P["uloha_hotova, stav: čeká, další úloha"]
    P --> C
    O -->|"ano"| M
    E -.->|"každých 5000 uzlů"| Q["zpráva stav (uzly)"]
```

## 4.6 Typické situace

- **VO1:** 2 dny, 2 lékaři. Při dělení vzniknou 3 úkoly; pracovníci najdou celkem 4 rozpisy, všechny se uloží. Výpis `vypis 1` ukáže tabulku dvou dnů.
- **VT2:** 5 lékařů, 7 dní, mnoho kombinací. Při dělení vznikne 16 úkolů; 4 procesy počítají paralelně. Po prvních dávkách se naplní `max_ulozit 100`, pracovníci dál jen počítají. Po prohledání všech větví je výsledek 4 066 278 řešení, uloženo 100.
- **VU3:** režim LIMIT 10. Pracovníci posílají dávky; jakmile ředitel přijme 10. řešení, nastaví `konec`; běh skončí s důvodem LIMIT a 10 různými rozpisy.
- **O4V:** režim LIMIT 1, 28 dní. Dělení vytvoří desítky úkolů; první pracovník, který najde platný rozpis, pošle dávku; ředitel přijme první řešení a zastaví ostatní.
- **R5X:** už při přípravě kandidátů a denní kontrole se zjistí, že v pátek jsou jen dva dostupní lékaři (Eva, Filip) a obě směny vyžadují dva lékaře; žádná dvojice sestav nesplní `max_denne 1`. `priprav_ukoly` vrátí prázdné úkoly a srozumitelný důvod; žádné procesy se nespouštějí, stav je `HOTOVO` s důvodem `BEZ_RESENI`.
- **Pauza a restart:** při dlouhém běhu (např. `UKAZKA.txt`) lze sledovat `stav`, zastavit `pauza`, ověřit, že počet řešení se nemění, pokračovat `pokracuj` a začít znovu `restart`. Logy obsahují `PAUZA`, `POKRACUJ` a `KONEC PRERUSENO` starého běhu.
- **Dvě instance:** druhé spuštění aplikace dostane jiné ID (jiný PID) a vytvoří vlastní složky logů a výstupů; obě instance počítají nezávisle. Výchozí počet procesů je počet jader, takže při dvou instancích je vhodné snížit `procesy` (např. na polovinu).

---

# 5. Rozhraní, protokoly a závislosti

## 5.1 Programovací jazyk a knihovny

- **Jazyk:** Python 3.8 a novější (školní materiály `komunikace_python` uvádějí „Stačí Python 3.8 nebo novější“). Ověřeno na Pythonu 3.13 (macOS) a v prostředí PyCharm na Pythonu 3.14.7 (tam 71 testů prošlo za 7,18 s).
- **Knihovny třetích stran:** **žádné.** Není potřeba žádný `pip install`, virtuální prostředí ani správce balíčků.
- **Použité moduly standardní knihovny:**

| Modul | Použití |
|---|---|
| `multiprocessing` | `Process`, `Queue`, `Event`, `RawValue`, `current_process` – pracovní procesy a komunikace. |
| `queue` | `queue.Queue` pro příkazy mezi vstupním vláknem a hlavní smyčkou; `queue.Empty` při neblokujícím čtení front. |
| `threading` | Pomocné vlákno `VstupniVlakno`; `current_thread` pro logování. |
| `time` | Měření času, timeout, monotónní čas, krátké pauzy ve smyčkách. |
| `datetime` | Datum začátku, výpočet dnů v týdnu, kalendářní výpočty, čas logů a `.ics`. |
| `unicodedata` | Normalizace klíčových slov bez diakritiky (`pondělí` → `pondeli`). |
| `itertools` | `combinations` pro sestavy lékařů bez duplicit a v setříděném pořadí. |
| `collections` | `deque` pro frontu prefixů při dělení úkolů. |
| `os`, `sys` | Práce se soubory, PID, složky, ukončení. |
| `traceback` | Zápis výjimek do logu a do chybových hlášek. |
| `csv` | Export tabulky rozpisů. |
| `html` | Escapování hodnot v HTML výstupu. |
| `unittest` | Automatické testy. |

**Interní rozhraní modulů:** funkce a třídy uvedené v tabulce 3.2; mezi moduly se předávají objekty `Konfigurace`, `Pravidlo`, `Nastaveni`, `Ridici`, `Beh`, seznamy dvojic `(rozpis, skore)`. Žádné síťové API, žádný protokol mimo lokální fronty a soubory.

## 5.2 Interní protokol mezi procesy

### Fronta úkolů `ukoly`

| Položka | Význam |
|---|---|
| `(id_ulohy, prefix)` | `id_ulohy` je kladné celé číslo (1..M); `prefix` je n-tice sestav pro první směny (každá sestava je n-tice indexů lékařů). |
| `None` | Ukončovací značka pro jednoho pracovníka. Vkládá se po všech úkolech; každý pracovník, který ji dostane, řádně skončí. |

### Fronta výsledků `vysledky`

| Zpráva (n-tice) | Kdo posílá | Význam |
|---|---|---|
| `("davka", id_pracovnika, id_ulohy, davka, celkem_v_ulaze)` | pracovník | `davka` je seznam dvojic `(rozpis, skore)` (může být prázdný – pak jde jen o aktualizaci počtu); `celkem_v_ulaze` je kumulativní počet řešení nalezených v této úloze od jejího začátku. |
| `("stav", id_pracovnika, udaje)` | pracovník | `udaje` je slovník s klíči `stav` (`ceka`/`hleda`/`hotovo`), `uloha` (ID nebo `None`), `uzly` (počet navštívených uzlů), `nalezeno` (celkový počet řešení pracovníka; ředitel pro tabulku používá vlastní přijaté počty). |
| `("uloha_hotova", id_pracovnika, id_ulohy)` | pracovník | Úloha byla dokončena normálně (nikoli přerušena). Ředitel zvýší `hotovo_ukolu`. |
| `("chyba", id_pracovnika, text)` | pracovník | V pracovníkovi nastala výjimka; `text` obsahuje traceback. Ředitel zastaví ostatní a běh ukončí s důvodem `CHYBA`. |

### Sdílené objekty

| Objekt | Typ | Význam |
|---|---|---|
| `pauza` | `multiprocessing.Event` | Nastaveno = pozastaveno. |
| `konec` | `multiprocessing.Event` | Nastaveno = ukončit práci (limit, timeout, chyba, restart, `nacti`, `konec`). |
| `misto` | `multiprocessing.RawValue("i", …)` | `-1` = ukládat všechna řešení; `0` = neukládat (jen počítat); kladné číslo = zbývající kapacita. |

### Formát dat v souborech

- **Konfigurace:** text UTF-8, řádky s klíčovými slovy, komentáře `#` (viz kapitola 7).
- **Log:** text UTF-8, řádky `čas | PID | proces | vlákno | UDÁLOST | text`.
- **HTML:** jeden samostatný soubor `prehled.html`, kódování UTF-8, inline CSS, tabulky po dnech.
- **CSV:** `rozpisy.csv`, kódování UTF-8 s BOM (`utf-8-sig`), oddělovač středník, hlavička `cislo_rozpisu;skore;den;datum;den_v_tydnu;smena;lekari`; jeden řádek na kombinaci rozpis–den–směna.
- **ICS:** `Jmeno.ics`, text UTF-8 s CRLF, jeden `VCALENDAR` pro každého lékaře, události `VEVENT` s `UID`, `DTSTAMP`, `DTSTART`, `DTEND`, `SUMMARY`, `DESCRIPTION`; plovoucí místní čas (bez `Z`/`TZID`), denní služba 07:00–19:00, noční 19:00–07:00 následujícího dne.

## 5.3 Platforma a spouštění

- **Windows:** `bin\run.bat` přepne kódovou stránku na UTF-8 (`chcp 65001`), nastaví `PYTHONIOENCODING` a `PYTHONUTF8`, zkusí `py -3`, jinak `python`. Procesy se na Windows spouštějí metodou `spawn` – proto je v `main.py` blok `if __name__ == "__main__":` a všechny předávané objekty (`Konfigurace`, `Pravidlo`, `Nastaveni`, fronty, `Event`, `RawValue`) jsou serializovatelné pomocí `pickle`. Žádná cesta neobsahuje pevně zadaná jména disků.
- **macOS/Linux:** `bin/run.sh` použije `python3` (nebo `python`). Na macOS je výchozí metoda také `spawn`, takže chování je stejné jako na Windows a bylo možné ho testovat.
- **Cesta ke složce projektu:** skripty se samy přesunou do kořene projektu (`cd /d "%~dp0\.."` / `cd "$(dirname "$0")/.."`), takže je lze spustit odkudkoli. Aplikace navíc počítá kořen projektu z umístění zdrojových souborů (`KOREN_PROJEKTU` v `src/ridici.py`), takže výchozí složky `logy/` a `vystupy/` i hledání souborů v `data/` fungují bez ohledu na aktuální pracovní složku (například při přímém spuštění `src/aplikace.py` v PyCharmu).
- **Kódování:** všechny textové soubory jsou UTF-8; konfigurace se čte s `encoding="utf-8"`.

## 5.4 Co projekt nepoužívá

- **Databáze:** nepoužívá se. Data jsou v textových souborech; výsledky v paměti a v exportech. Nemá tedy smysl uvádět E-R model ani DDL skripty.
- **Síťová komunikace:** nepoužívá se. Žádné sokety, porty, adresní rozsahy, firewall ani vzdálené služby. Komunikace mezi procesy je lokální přes fronty a sdílenou paměť operačního systému.
- **Externí služby, hardware, webový server:** nepoužívají se. Výstupní HTML je statický soubor, který lze otevřít v libovolném prohlížeči bez serveru.
- **Import/export dat:** vstupem je vlastní textový formát konfigurace; výstupem jsou HTML, CSV a `.ics` (formáty popsány v 5.2 a v kapitole 8.5).

---

# 6. Právní a licenční aspekty

- **Autorství:** veškerý zdrojový kód, texty, konfigurační soubory, testy a tato dokumentace jsou vlastním dílem autorky Anastasiie Liashenko. Každý zdrojový soubor nese v hlavičce jméno autorky a informaci o školním projektu.
- **Převzatý kód:** projekt neobsahuje žádný převzatý kód ani knihovny třetích stran, proto není potřeba složka `/lib` ani `/vendor`. Myšlenka použití `multiprocessing` vychází ze školních materiálů `komunikace_python`, ale všechny řádky kódu jsou napsané vlastními slovy a přizpůsobené tomuto projektu.
- **Licence standardní knihovny:** standardní knihovna Pythonu je distribuována pod licencí PSF (Python Software Foundation License); Python samotný není součástí odevzdávaného projektu a na školním PC se předpokládá jeho nainstalovaná verze.
- **Účel použití:** projekt vznikl jako školní práce. Kód lze použít pro studijní a výukové účely; jakékoli další použití je možné pouze se souhlasem autorky.
- **Data a osobní údaje:** jména lékařů (Adam, Barbora, Cyril, …) jsou převzatá z modelových ukázek zadání a nejde o reálné osobní údaje. Aplikace nepracuje s rodnými čísly, kontakty ani zdravotní dokumentací. Logy obsahují pouze technické údaje (PID, názvy procesů, počty, čas) a textové řetězce z konfigurace.
- **Ochrana souborů:** aplikace zapisuje pouze do složek `logy/` a `vystupy/` (případně do uživatelem zadané složky pro export) v rámci projektu; nesahá na systémové soubory.
- **Odpovědnost:** program je školní ukázka plánování; pravidla jsou modelová a nemusejí odpovídat skutečným zdravotnickým ani pracovněprávním předpisům. Autor neodpovídá za použití výstupů v reálném provozu.
- **Ochranné známky:** Windows, Google, Outlook, Apple Kalendář a další názvy jsou ochrannými známkami svých vlastníků; jsou zmíněny jen pro vysvětlení, kam lze soubor `.ics` importovat.
- **Známé chyby a omezení:** jsou uvedeny v kapitole 11; nejde o skryté vady, ale o dokumentovaná omezení rozsahu.

---

# 7. Konfigurace

## 7.1 Obecná pravidla

- Konfigurace je **textový soubor UTF-8**, obvykle s příponou `.txt` ve složce `data/`.
- Řádky začínající znakem `#` jsou komentáře; komentář může být i za obsahem řádku (vše od prvního `#` se ignoruje). Prázdné řádky se přeskakují.
- Klíčová slova a názvy směn se porovnávají **bez ohledu na velikost písmen a diakritiku** (`DENNI`, `denní`, `Pondělí`, `pondeli`, `krome`, `kromě`). Jména lékařů a kvalifikací se porovnávají **přesně** (záleží na velikosti písmen); doporučuje se bez mezer a diakritiky.
- Pořadí řádků je do značné míry volné: nejdřív se načtou všichni lékaři a období, potom všechny kvalifikace, potom ostatní pravidla. Lékaři tedy mohou být uvedeni až na konci souboru a `pozadavek` může být před `kvalifikace`.
- Každý soubor musí obsahovat právě jedno `obdobi` a alespoň jednoho `lekar`.
- Konfigurační soubor se načítá jen příkazem `nacti`; změna souboru na disku se za běhu sama neprojeví.

## 7.2 Řádky konfigurace

| Řádek | Význam | Příklad |
|---|---|---|
| `obdobi RRRR-MM-DD N` | Začátek období (1. den) a počet dní 1–366. | `obdobi 2026-01-05 7` |
| `lekar Jmeno` | Přidá lékaře. Jméno musí být v souboru unikátní. | `lekar Adam` |
| `kvalifikace Jmeno Kval1 [Kval2 …]` | Přidá lékaři jednu nebo více kvalifikací (atestací). | `kvalifikace Gabriela chirurgie intenzivni_medicina` |
| `pokryti SMENA dny… POCET` | Počet lékařů na dané směně v dané dny. `SMENA` je `DENNI` nebo `NOCNI`; poslední token je počet 0..počet lékařů. Pro každý den a každou směnu musí existovat právě jedno odpovídající `pokryti`. | `pokryti DENNI vsedni 3` |
| `pozadavek SMENA dny… KVALIFIKACE min N` | Na každé směně daného typu v dané dny musí být alespoň N lékařů s uvedenou kvalifikací. Lze použít více řádků (např. chirurg + anesteziolog). | `pozadavek DENNI vse chirurgie min 1` |
| `pravidlo max_denne N` | Lékař smí mít nejvýše N služeb v jednom dni. Pokud řádek chybí, počet služeb na den není omezen (kromě toho, že v jedné sestavě nemůže být lékař dvakrát). | `pravidlo max_denne 1` |
| `pravidlo po_noci_zadna_denni` | Kdo má noční službu v den D, nesmí mít následující den (D+1) denní službu. | `pravidlo po_noci_zadna_denni` |
| `pravidlo zakaz Jmeno dny…` | Lékař nesmí v uvedené dny pracovat na žádné směně (dovolená, volno, zákaz víkendů, pouze všední dny…). | `pravidlo zakaz Adam pondeli streda` |
| `pravidlo jen_smena Jmeno SMENA` | Lékař smí pracovat pouze na uvedeném typu směny. | `pravidlo jen_smena Cyril NOCNI` |
| `pravidlo zakaz_smena Jmeno SMENA dny…` | Lékař nesmí v uvedené dny pracovat na uvedeném typu směny (např. dočasný zákaz nocí). | `pravidlo zakaz_smena Cyril NOCNI dny:1-14` |
| `pravidlo pocet Jmeno min\|max N OBLAST TYP` | Počet služeb lékaře. `OBLAST` = `celkem` (celé období) nebo `tyden` (každý týden zvlášť); `TYP` = `vse`, `DENNI` nebo `NOCNI`. | `pravidlo pocet David min 2 tyden vse` |
| `pravidlo serie Jmeno max_dni\|max_noci N` | Nejvýše N po sobě jdoucích kalendářních dnů se službou (`max_dni`) nebo N po sobě jdoucích nocí (`max_noci`). | `pravidlo serie Gabriela max_noci 1` |
| `dvojice A B nesmi_spolu` | Lékaři A a B nesmějí být na stejné směně. | `dvojice Barbora Cyril nesmi_spolu` |
| `dvojice A B spolu_jen dny…` | Mohou-li být A a B na stejné směně, pak jen v uvedené dny. | `dvojice Eva Filip spolu_jen vikend` |
| `spolecnik A B [C …]` | Lékař A smí být na směně jen tehdy, je-li na stejné směně alespoň jeden z uvedených lékařů B, C, …. | `spolecnik David Adam Gabriela` |
| `preference Jmeno SMENA [dny…]` | Měkká preference: za každou službu daného typu (v dané dny, výchozí `vse`) dostane rozpis 1 bod skóre. Neovlivňuje přípustnost. | `preference Ivan NOCNI` |
| `rezim BEZ` / `rezim LIMIT N` / `rezim TIMEOUT X` | Volitelné výchozí nastavení režimu (viz 7.5). | `rezim LIMIT 10` |
| `procesy N` | Volitelný počet pracovních procesů 1–128. | `procesy 4` |
| `max_ulozit vsechny\|N` | Volitelný maximální počet ukládaných řešení v režimu BEZ (`vsechny` = bez omezení, N ≥ 0). | `max_ulozit 100` |

## 7.3 Výrazy dnů

Dny se v konfiguraci číslují **od 1** (1. den = `obdobi` začátek). Výraz dne je jeden nebo více tokenů oddělených mezerami; jejich sjednocením vznikne množina dní. Může následovat `krome` (česky i `kromě`) a výraz, jehož dny se odečtou.

| Token | Význam |
|---|---|
| `vse` (i `vše`) | Všechny dny období. |
| `pondeli`, `utery`, `streda`, `ctvrtek`, `patek`, `sobota`, `nedele` (i s diakritikou) | Všechny dny období připadající na daný den v týdnu. |
| `vikend` (i `víkend`) | Soboty a neděle. |
| `vsedni` (i `všední`) | Pondělí až pátek. |
| `den:X` | Jediný den X (1 ≤ X ≤ počet dní). |
| `dny:A-B` | Dny A až B včetně (1 ≤ A ≤ B ≤ počet dní). |
| `tyden:K` | K-tý sedmidenní blok od začátku období: dny (K−1)·7+1 až min(K·7, počet dní). Poslední neúplný týden je tedy také týden. |
| `posledni_<den>_mesice` | Všechny dny období, které jsou posledním výskytem daného dne v týdnu ve svém kalendářním měsíci (např. `posledni_pondeli_mesice` = poslední pondělí každého měsíce, které zasahuje do období). |
| `krome` / `kromě` | Oddělovač: dny před ním mínus dny za ním. Lze použít nejvýše jednou v jednom výrazu. |

Příklady (období začíná v pondělí 5. 1. 2026, 28 dní):

- `pondeli` → dny 1, 8, 15, 22.
- `pondeli krome posledni_pondeli_mesice` → dny 1, 8, 15 (den 22 je 26. 1. 2026, poslední pondělí ledna).
- `vikend` → dny 6, 7, 13, 14, 20, 21, 27, 28.
- `dny:8-14` → dny 8 až 14 (druhý týden).
- `vse krome vikend` → všechny všední dny.
- `den:1 tyden:3` → den 1 a dny 15–21.

Poznámky:

- Týdny pro `tyden:K`, pravidlo `pocet … tyden` a dělení na dávky jsou vždy **bloky 7 dní od začátku období**, nikoli kalendářní týdny podle data. Pokud období začíná v pondělí (jako všechny ukázky), splývají s kalendářními týdny.
- `posledni_<den>_mesice` se počítá podle skutečného kalendáře: pokud poslední výskyt dne v měsíci připadá až za konec zadaného období, v období žádný takový den není.
- Prázdný výraz dne (například `vse krome vse`) je povolen a znamená prázdnou množinu dní (pravidlo se pak nikdy neuplatní).

## 7.4 Přesný význam pravidel a okrajové případy

- **`pokryti`:** překryv dvou řádků pro stejnou směnu a stejný den je chyba konfigurace (aplikace vypíše čísla řádků). Chybějící pokrytí pro některý den a směnu je také chyba. Počet 0 znamená prázdnou sestavu `()` (směna se neobsazuje).
- **`pozadavek`:** kontroluje se pro každou sestavu zvlášť. Počet lékařů s kvalifikací musí být alespoň `min`; kvalifikace se u lékaře může opakovat (množina). Kvalifikace musí mít alespoň jeden lékař, jinak parser ohlásí chybu.
- **`max_denne`:** pokud je řádek uveden vícekrát, platí nejpřísnější (nejmenší) hodnota. Bez řádku může lékař teoreticky pracovat na denní i noční směně stejného dne (pokud to dovolí ostatní pravidla).
- **`po_noci_zadna_denni`:** zakazuje pouze denní službu hned následující kalendářní den po noční. Další noční služba následující den zakázaná není (lze omezit pomocí `serie … max_noci 1`).
- **`zakaz`, `zakaz_smena`, `jen_smena`:** všechny se kombinují (logické AND). `zakaz` zakazuje všechny směny v dané dny; `zakaz_smena` jen uvedený typ; `jen_smena` omezuje na jediný typ ve všech dnech.
- **`pocet`:** u `tyden` se podmínka vztahuje na **každý** sedmidenní blok včetně posledního neúplného. Například `min 1 tyden DENNI` znamená, že v každém bloku musí mít lékař alespoň jednu denní službu; pokud poslední blok má jen 2 dny, musí to stihnout v nich. U `celkem` jde o součet za celé období. `min` i `max` mohou být 0.
- **`serie`:** `max_dni` počítá dny, kdy má lékař alespoň jednu službu (jakéhokoli typu); `max_noci` počítá dny, kdy má noční službu. `0` znamená, že takovou službu nesmí mít vůbec.
- **`dvojice … nesmi_spolu`:** platí pro stejnou směnu (stejný den a typ). Na různých směnách stejného dne se pravidlo neuplatní (to řeší `max_denne`).
- **`dvojice … spolu_jen dny…`:** omezuje pouze situaci, kdy jsou oba na stejné směně; pokud je na směně jen jeden z nich, pravidlo nic nezakazuje.
- **`spolecnik A B C…`:** pokud je A v sestavě, musí v ní být alespoň jeden z B, C, …. Na sestavy bez A pravidlo nemá vliv. A nesmí být uveden mezi společníky.
- **`preference`:** jde o měkké pravidlo; nikdy nezpůsobí neplatnost rozpisu. Skóre se počítá jako počet přiřazení, kdy lékař má službu odpovídajícího typu v povolené dny. Zobrazuje se u rozpisu (`skóre preferencí`), například v `vypis` a HTML.
- **Pořadí lékařů:** lékaři se indexují podle pořadí řádků `lekar` (0, 1, 2, …). Sestavy jsou vždy setříděné podle těchto indexů, aby nevznikaly duplicity.

## 7.5 Nastavení běhu

Volitelné řádky v konfiguraci udávají výchozí nastavení; příkazy `rezim`, `procesy`, `max_ulozit` ho mohou před spuštěním změnit. Při načtení nové konfigurace se připravené nastavení **vždy přepíše** hodnotami ze souboru a výchozími hodnotami.

| Nastavení | Řádek v souboru | Výchozí hodnota, pokud řádek chybí | Příkaz |
|---|---|---|---|
| Režim | `rezim BEZ`, `rezim LIMIT N`, `rezim TIMEOUT X` | `BEZ` | `rezim BEZ`, `rezim LIMIT 10`, `rezim TIMEOUT 30` |
| Počet procesů | `procesy N` (1–128) | počet logických jader (`os.cpu_count()`), alespoň 1 | `procesy 4` |
| Max. uložit | `max_ulozit vsechny` nebo `max_ulozit N` (N ≥ 0) | `vsechny` | `max_ulozit vsechny`, `max_ulozit 100` |

- **`max_ulozit`** se uplatní jen v režimu BEZ. V režimu LIMIT se ukládají všechna nalezená řešení (maximálně N, takže strop N je zároveň stropem ukládání). V režimu TIMEOUT se `max_ulozit` uplatní stejně jako v BEZ (počítají se všechna řešení, ukládá se prvních N nebo všechny).
- Pokud je `max_ulozit 0`, řešení se jen počítají a neukládají (v `vypis` není co zobrazit, `uloz` vytvoří prázdný přehled).
- Pokud se příkaz `rezim`, `procesy` nebo `max_ulozit` zadá během běžícího výpočtu, změní se jen připravené nastavení; aktuální běh pokračuje podle snímku `Beh.nastaveni`. Projeví se po `restart`. Naproti tomu `nacti` načte nastavení ze souboru a čeká na `start`.

## 7.6 Chybové hlášky konfigurace

Chyby se hlásí výjimkou `ChybaKonfigurace` ve tvaru:

```text
<cesta k souboru>: řádek <číslo>: <popis chyby>
```

Například:

```text
data/chyba_ukazka.txt: řádek 13: Neznámý lékař 'Petr' (musí být zadán řádkem 'lekar Petr').
```

Kontrolované chyby (výběr): chybějící nebo nečitelný soubor, soubor není UTF-8, chybějící `obdobi`, neplatné datum, počet dní mimo 1–366, chybějící lékaři, duplicitní lékař, neznámý lékař v pravidle, neznámý příkaz, neznámý výraz dne, den mimo období, neznámá směna, překrývající se nebo chybějící `pokryti`, více lékařů na směně než je v nemocnici, neznámá kvalifikace v `pozadavek`, neplatné pravidlo (chybějící/neplatné parametry), neplatný režim, neplatný počet procesů, záporné `max_ulozit`.

## 7.7 Ukázka konfigurace (VT2)

```text
# VT2 - Individuální dostupnost lékařů
obdobi 2026-01-05 7

lekar Adam
lekar Barbora
lekar Cyril
lekar David
lekar Eva

rezim BEZ
procesy 4
max_ulozit 100

pokryti DENNI vse 1
pokryti NOCNI vse 1

pravidlo max_denne 1
pravidlo po_noci_zadna_denni
pravidlo zakaz Adam pondeli streda
pravidlo zakaz Barbora vikend
pravidlo jen_smena Cyril NOCNI
pravidlo pocet David min 2 tyden vse
pravidlo pocet Eva max 3 tyden vse
```

---

# 8. Instalace, spuštění a návod k použití

## 8.1 Požadavky a instalace

- **Python 3.8 nebo novější** (na školním PC stačí nainstalovaný Python 3; aplikace nepoužívá žádné externí balíčky).
- **Žádná instalace závislostí:** nic se neinstaluje pomocí `pip`, není potřeba virtuální prostředí, databáze ani server.
- Projekt se získá stažením ZIPu z GitHubu nebo příkazem `git clone https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici.git`.
- Ověření verze Pythonu: `py -3 --version` (Windows) nebo `python3 --version` (macOS/Linux). Musí být 3.8 a vyšší.

## 8.2 Spuštění bez vývojového prostředí

### Windows (školní PC)

1. Otevři složku projektu.
2. Spusť `bin\run.bat` (dvojklikem nebo z příkazové řádky).
3. Skript přepne konzoli do UTF-8, najde `py -3` nebo `python` a spustí `main.py` z kořene projektu.

Ručně v příkazové řádce ve složce projektu:

```text
py -3 main.py
```

### macOS / Linux

```text
bin/run.sh
```

nebo `python3 main.py` z kořene projektu.

Aplikace nepotřebuje PyCharm ani žádné jiné IDE. PyCharm lze použít jen pro pohodlné ladění během vývoje:

- Otevři celou složku projektu a spusť soubor **`main.py`** v kořeni (pravé tlačítko → Run 'main'), případně použij připravenou konfiguraci **Spustit aplikaci** ze souboru `.run/Spustit aplikaci.run.xml` (vpravo nahoře v PyCharmu).
- Lze spustit i soubor `src/aplikace.py` přímo – na začátku si doplní kořen projektu do `sys.path` a nastaví balíček `src`, takže relativní importy i pracovní procesy fungují; cesty k datům, logům a výstupům se počítají od kořene projektu (`KOREN_PROJEKTU`).
- Soubor `src/__init__.py` je jen pomocný soubor balíčku; při přímém spuštění vypíše radu, že se má spustit `main.py`. Nespouštěj ho jako aplikaci.
- Při ladění je potřeba spouštět celý soubor (`main.py` nebo `src/aplikace.py`), ne jednotlivé řádky v Python Console – pracovní procesy potřebují normální spuštění souboru kvůli metodě `spawn`.

## 8.3 První spuštění krok za krokem

1. Spusť aplikaci (`bin\run.bat` / `bin/run.sh`). Objeví se úvodní obrazovka a seznam dostupných konfigurací; výpočet sám nezačne.
2. Zadej `data` – vypíše soubory v `data/` a jejich popis.
3. Zadej `nacti data/VO1.txt` – aplikace načte konfiguraci, vypíše období, lékaře, pokrytí, pravidla a nastavení a čeká na `start`.
4. Zadej `start` – spustí se výpočet (u VO1 je hotový téměř okamžitě). Po dokončení se automaticky vypíše souhrn `HOTOVO – …`.
5. Zadej `stav` – zobrazí se stav, čas, počty a tabulka procesů.
6. Zadej `vypis 1` – vypíše první rozpis jako tabulku po dnech.
7. Zadej `uloz` – uloží HTML přehled, CSV a kalendáře `.ics` do `vystupy/beh-<ID>/`.
8. Zadej `kalendar 1` – uloží kalendáře `.ics` pro první rozpis (lze zadat i jiné číslo a jinou složku).
9. Zadej `log` – ukáže poslední řádky hlavního a pracovních logů.
10. Zadej `konec` – aplikace se ukončí.

Pro vyzkoušení ovládání během výpočtu:

```text
nacti data/UKAZKA.txt
start
stav
pauza
stav
pokracuj
stav
restart
konec
```

(`UKAZKA.txt` má timeout 20 s; při `restart` se spustí znovu od začátku.)

Pro režim LIMIT:

```text
nacti data/VU3.txt
start
stav
vypis vse
```

Pro situaci bez řešení:

```text
nacti data/R5X.txt
start
```

Aplikace okamžitě vypíše, že pro pátek neexistuje kombinace denní a noční sestavy, která by splnila `max_denne 1`.

## 8.4 Příkazy

| Příkaz | Aliasy | Kdy lze použít | Chování |
|---|---|---|---|
| `nacti <soubor>` | – | kdykoli | Načte konfiguraci (cesta přímo, v `data/`, automaticky doplní `.txt`). Běžící výpočet nejdřív ověří nový soubor; je-li platný, starý výpočet zastaví a čeká na `start`. |
| `data` | `seznam`, `konfigurace` | kdykoli | Vypíše dostupné `.txt` soubory ve složce `data/` s prvním komentářem. |
| `start` | – | připraveno / hotovo | Spustí nový výpočet podle aktuální konfigurace a připraveného nastavení. Když výpočet běží, odmítne s výzvou k `restart`. |
| `stav` | – | kdykoli | Vypíše stav (BĚŽÍ/POZASTAVENO/HOTOVO/připraveno), režim, čas, počty řešení, úkoly a tabulku pracovních procesů. |
| `pauza` | – | během výpočtu | Pozastaví pracovní procesy na nejbližším kontrolním bodě. |
| `pokracuj` | `resume` | v pauze | Obnoví pozastavený výpočet. |
| `restart` | – | s načtenou konfigurací | Zastaví běžící výpočet (pokud je) a spustí nový od začátku s aktuálním připraveným nastavením. |
| `konec` | `exit`, `quit` | kdykoli | Okamžitě ukončí celou aplikaci včetně všech pracovních procesů; zapíše `KONEC` do logu. |
| `rezim BEZ` / `rezim LIMIT N` / `rezim TIMEOUT X` | – | kdykoli | Nastaví připravený režim. Během běhu se projeví po `restart`. |
| `procesy N` | – | kdykoli | Nastaví připravený počet pracovních procesů (1–128). Během běhu po `restart`. |
| `max_ulozit vsechny\|N` | – | kdykoli | Nastaví připravený strop ukládání pro BEZ (0 a více, nebo `vsechny`). Během běhu po `restart`. |
| `nastaveni` | – | kdykoli | Vypíše připravené nastavení; u běžícího výpočtu i nastavení aktuálního běhu. |
| `vypis` / `vypis <cislo>` / `vypis vse` | – | po nalezení řešení | Vypíše rozpis č. 1, zvolený rozpis nebo všechny uložené rozpisy. |
| `uloz [slozka]` | – | po startu (nejlépe po dokončení) | Uloží `prehled.html`, `rozpisy.csv` a kalendáře `.ics` pro rozpis č. 1. Výchozí složka `vystupy/beh-<ID>/`. |
| `kalendar [cislo] [slozka]` | – | po nalezení řešení | Uloží `.ics` kalendáře pro zvolený rozpis (výchozí č. 1) do zadané složky (výchozí `vystupy/beh-<ID>/kalendar-<cislo>/`). |
| `log` | `logy` | po startu | Vypíše složku logů a poslední řádky hlavního a pracovních logů. |
| `napoveda` | `pomoc`, `help`, `?` | kdykoli | Vypíše přehled příkazů. |

Poznámka: `vypis`, `uloz`, `kalendar` lze použít i během běhu; pracují se stavem výsledků v daném okamžiku (výstupy pak odpovídají průběžnému stavu).

## 8.5 Výstupy

### HTML přehled (`prehled.html`)

Jeden samostatný soubor s inline CSS. Obsahuje hlavičku (konfigurace, ID běhu, režim, stav výpočtu, celkový počet a počet uložených řešení, doba výpočtu, případná poznámka) a pro každý uložený rozpis tabulku po dnech: den, datum, den v týdnu, denní služba, noční služba. Hodnoty jsou escapované (`html.escape`), takže se bezpečně zobrazí i jména se speciálními znaky. Styl je upraven i pro tisk.

### CSV (`rozpisy.csv`)

Kódování UTF-8 s BOM (Excel správně zobrazí českou diakritiku), oddělovač středník, dlouhý formát:

```text
cislo_rozpisu;skore;den;datum;den_v_tydnu;smena;lekari
1;0;1;2026-01-05;pondělí;DENNI;Barbora
1;0;1;2026-01-05;pondělí;NOCNI;Adam
...
```

### Kalendáře `.ics` (něco navíc)

Pro každého lékaře se vytvoří soubor `<Jmeno>.ics` (jméno je očištěné od znaků nepovolených v názvech souborů). Události:

- denní služba: 07:00–19:00 téhož dne, `SUMMARY:Denní služba – <Jmeno>`,
- noční služba: 19:00–07:00 následujícího dne, `SUMMARY:Noční služba – <Jmeno>`,
- `UID` je unikátní (obsahuje ID běhu, index lékaře, den a typ směny), `DTSTAMP` je čas vytvoření (UTC), `DESCRIPTION` obsahuje číslo rozpisu a „12hodinová směna“.
- Časy jsou uvedené jako plovoucí místní čas (bez `Z` a bez `TZID`), takže se při importu zobrazí ve správném místním čase; soubor lze importovat do Google Kalendáře, Outlooku, Apple Kalendáře apod.
- I lékař bez služeb dostane platný prázdný kalendář.

Import: v Google Kalendáři „Nastavení → Importovat a exportovat → Importovat“, v Outlooku „Přidat kalendář → Ze souboru“, v Apple Kalendáři „Soubor → Importovat“. Soubory se generují pro první rozpis příkazem `uloz`, pro jiný rozpis příkazem `kalendar <cislo>`.

## 8.6 Logy a jejich čtení

- Složka běhu: `logy/beh-<RRRRMMDD>-<HHMMSS>-<PID>[-<pořadí>]/`.
- `hlavni.log` – ředitel: start, rozdělení úkolů, spuštění procesů, dokončené úlohy, limit, timeout, chyby, pauza, pokračování, konec.
- `pracovnik-N.log` – každý pracovní proces: start, začátek a konec úloh, vybraná nalezená řešení, naplnění úložiště, chyby, konec.
- Po dokončení běhu obsahuje `hlavni.log` řádek `KONEC`; při dalším startu aplikace se složky bez tohoto řádku vypíšou jako nedokončené běhy.
- Příkaz `log` zobrazí posledních 10 řádků z hlavního a každého pracovního logu aktuálního (nebo posledního) běhu.

## 8.7 Dvě instance současně

Ano, lze spustit dvě instance programu najednou (například dvě okna konzole). Každá instance má vlastní hlavní proces, vlastní pracovní procesy, vlastní složku logů (ID obsahuje čas a PID) a vlastní výstupy. Instance spolu nekomunikují a nepřepisují si soubory. Protože výchozí počet pracovních procesů je roven počtu jader procesoru, je vhodné u jedné z instancí snížit `procesy` (například `procesy 2`), aby se obě instance o procesor dělily. Pokud druhá instance právě běží, může ji první instance při startu uvést mezi „nedokončenými běhy“ (její log ještě nemá `KONEC`); po skončení se to srovná.

---

# 9. Chybové stavy a jejich řešení

Aplikace nemá číselné chybové kódy; používá srozumitelné české texty. Hlavní kategorie jsou `CHYBA` (obecná/řídicí), `CHYBA v konfiguraci` (s číslem řádku), `CHYBA při…` (výstupní operace). V logu jsou události `CHYBA`, `PRERUSENO`, `LIMIT_DOSAZEN`, `TIMEOUT` apod.

| Situace | Kde se projeví | Chování aplikace | Řešení |
|---|---|---|---|
| Soubor konfigurace neexistuje | `nacti` | `CHYBA: Soubor '…' neexistuje. Dostupné soubory najdeš příkazem 'data'.` | Zkontrolovat cestu nebo napsat `data`. |
| Konfigurace není UTF-8 / nejde přečíst | `nacti` | `CHYBA v konfiguraci: Soubor … není uložen v kódování UTF-8` / `nepodařilo se přečíst` | Uložit soubor v UTF-8, zkontrolovat oprávnění. |
| Syntaktická chyba / neznámý příkaz / lékař | `nacti` | `CHYBA v konfiguraci: <soubor>: řádek N: …` | Opravit řádek podle hlášky. |
| Chybí pokrytí nebo se překrývá | `nacti` | Hláška s popisem dne/směny, případně čísly řádků. | Doplnit nebo upravit řádky `pokryti`. |
| Neplatný režim / procesy / max_ulozit | `nacti` v souboru, nebo příkaz `rezim`/`procesy`/`max_ulozit` | `CHYBA: …` s popisem povolených hodnot. | Zadat platnou hodnotu. |
| Žádné přípustné řešení | `start` / konec běhu | `HOTOVO – Žádné přípustné řešení neexistuje.` + důvod (např. konkrétní den a pravidlo). Stav `BEZ_RESENI`. | Zkontrolovat pravidla; není to pád programu. |
| LIMIT N, ale existuje méně než N řešení | konec běhu | Důvod `HOTOVO` („Prohledány všechny větve“), nalezeno méně než N. | Není chyba; zvýšit N nebo změnit zadání. |
| TIMEOUT vyprší během pauzy | konec běhu | Důvod `TIMEOUT`; pracovníci se probudí a skončí. | Pauza se do limitu počítá; prodloužit timeout. |
| Pracovník ohlásí výjimku | `zkontroluj_beh` | Zastaví ostatní, uloží traceback do logu pracovníka i hlavního logu, souhrn `HOTOVO – Výpočet byl ukončen kvůli chybě pracovního procesu.` | Prohlédnout `pracovnik-N.log` a `hlavni.log`; odstranit příčinu. |
| Pracovní proces spadne (nenulový `exitcode`) | `zkontroluj_beh` | Stejné jako výše; hláška obsahuje kód ukončení. | Prohlédnout logy; zkusit menší počet procesů. |
| Pracovník nereaguje na `konec` | `restart`, `nacti`, `konec`, timeout, limit | Po 2 s `terminate()`, po 3,5 s `kill()`; běh se dokončí. | Nemělo by nastat; pokud ano, zkontrolovat logy. |
| Nelze vytvořit složku logů / otevřít log | `start` | `CHYBA: Nepodařilo se vytvořit složku…` / `Nepodařilo se otevřít log…`; výpočet nezačne. | Zkontrolovat práva a místo na disku. |
| Zápis logu selže během běhu | konec běhu | Běh pokračuje; v poznámce `Pozor: zápis logu selhal: …`. | Uvolnit místo na disku; log pak chybí. |
| Chyba při ukládání výstupů | `uloz`, `kalendar` | `CHYBA při ukládání výstupů: …` / `CHYBA při ukládání kalendářů: …` | Zkontrolovat cestu a oprávnění. |
| Příkaz mimo povolené hodnoty | příkazy | `CHYBA: Použití: …` nebo `Neznámý příkaz…`. | Řídit se nápovědou `napoveda`. |
| `start` bez konfigurace | příkaz | Výzva k `nacti data/VO1.txt`. | Nejprve načíst konfiguraci. |
| `pauza`/`pokracuj` mimo běh | příkazy | Sdělení, že výpočet neběží / už skončil. | – |
| Neplatný soubor při `nacti` za běhu | `nacti` | Chyba se vypíše, běžící výpočet pokračuje dál. | Opravit soubor a zkusit znovu. |
| Soubor upraven na disku za běhu | – | Aplikace si změny nevšimne, dokud nezadáš `nacti` (to výpočet zastaví a načte nový). | Po úpravě zadat `nacti`. |
| Konec vstupu / Ctrl+C | hlavní smyčka | `shutdown()` – zastaví procesy, zapíše `KONEC`, ukončí aplikaci. | – |
| Dvě instance | start | Žádná chyba; každá má vlastní ID, logy a výstupy. | Doporučeno snížit `procesy`. |
| Příliš mnoho řešení s `max_ulozit vsechny` | běh | Může dojít paměť nebo zpomalení; aplikace ukládá vše. | Nastavit `max_ulozit` na rozumné číslo (např. 100–1000) nebo použít LIMIT/TIMEOUT. |
| Starší Python než 3.8 | spuštění | Aplikace se nemusí spustit (novější syntaxe knihovny). | Nainstalovat Python 3.8+; na školním PC použít `py -3`. |
| Chybí Python / `run.bat` ho nenajde | spuštění | `Python 3 nebyl nalezen…` a čekání na stisk klávesy. | Nainstalovat Python 3.8+ nebo použít jiný školní PC. |
| Log po pádu/restartu PC | start aplikace | Upozornění `POZOR: nalezeny nedokoncene behy…`; logy zůstávají v `logy/` k analýze. | Prohlédnout příslušné `hlavni.log` a `pracovnik-N.log`; uklidit staré složky. |

---

# 10. Ověření, testování a validace

## 10.1 Způsob testování

- **Jednotkové testy** (`unittest`) pro konfiguraci, výrazy dnů, pravidla, validátor, hledač, výstupy a příkazy.
- **Integrační testy** se skutečnými pracovními procesy (`multiprocessing.Process`) pro všechny režimy, pauzu, pokračování, restart, změnu konfigurace za běhu, logy a exporty.
- **Ověření proti nezávislému validátoru:** každý uložený rozpis lze zkontrolovat funkcí `zkontroluj_rozpis`, která je nezávislá na přírůstkovém hledání.
- **Srovnání 1 procesu a více procesů:** stejný přesný počet řešení (VT2: 4 066 278) při 1 procesu i při 4 procesech; bez duplicit.
- **Manuální zkušební protokol** (10.5) pro ověření na školním PC bez IDE.
- **Zkouška obhajoby:** náhodně vybrané části kódu jsou vysvětleny v kapitolách 3 a 4.

## 10.2 Automatické testy

Spuštění:

```text
bin\testy.bat                       (Windows)
bin/testy.sh                        (macOS/Linux)
python -m unittest discover -s test -t . -v
```

| Soubor | Co ověřuje |
|---|---|
| `test/test_konfigurace.py` | Načtení všech vzorových konfigurací, chybná ukázka s číslem řádku, komentáře, pořadí řádků, chybějící/duplicitní prvky, všechny chyby syntaxe a parametrů, výrazy dnů včetně diakritiky, `krome`, `posledni_*_mesice`, nastavení a režimy. |
| `test/test_hledac.py` | VO1 = přesně 4, R5X = 0 s vysvětlením, VU3 = 10 validních unikátních, O4V = 1 validní (kontrola pravidel), VT2 prvních 5 validních, disjunktnost a úplnost rozdělení na úkoly (36 = 36), validátor pro `po_noci`, dvojice, kvalifikace, společníka, počty, série, týdenní minima, preference, prázdný kandidát, velký počet bez duplicit (12³). |
| `test/test_vystup.py` | Textová tabulka, HTML (escapování, struktura), CSV (BOM, středník, počet řádků, hlavička), `.ics` (počty událostí, časy denních/nočních směn, unikátní UID, CRLF), uložení výstupů a prázdný přehled. |
| `test/test_paralelne.py` | Skutečné procesy: VO1 (4), R5X (0, bez procesů), VU3 LIMIT 10, LIMIT větší než počet řešení, O4V LIMIT 1, TIMEOUT 0,4 s, pauza (počet se nesmí měnit), pokračování, restart (nové ID, staré procesy mrtvé), `nacti` za běhu (neplatný soubor běh nezastaví, platný zastaví a čeká na start), VT2 přesný počet 4 066 278, logy včetně simulace nedokončeného běhu, výpis/uložení/kalendář/log. |
| `test/test_aplikace.py` | Příkazy rozhraní: prázdný příkaz, `data`, `nacti` bez cesty a přípony, neexistující a chybný soubor, `start` bez konfigurace, nastavení režimu/procesů/`max_ulozit`, chybná nastavení, přepsání nastavení při `nacti`, nápověda, neznámý příkaz, výpis/uložení bez běhu, `konec`; přímé spuštění `src/aplikace.py` z jiné pracovní složky včetně skutečných pracovních procesů (simulace spuštění v PyCharmu). |

**Výsledek posledního spuštění (autorčin Mac, Python 3.13; na Pythonu 3.14.7 v prostředí PyCharm: 71 testů za 7,18 s):**

```text
Ran 71 tests in 8.143s

OK
```

Všechny testy jsou bez závislosti na knihovnách třetích stran. Integrační test VT2 trvá na tomto počítači přibližně 4–5 s, celá sada přibližně 8 s. Na pomalejším školním PC může být delší, proto je v testu nastaven timeout 120 s.

## 10.3 Ověření ukázkových scénářů

Naměřené hodnoty (macOS, Python 3.13; stejné verze kódu jako v repozitáři):

| Scénář | Režim / procesy | Nalezeno | Uloženo | Ověření |
|---|---|---|---|---|
| VO1 | BEZ / 2 | 4 | 4 | všechny validní, unikátní, doba ≈ 0,07–0,15 s |
| VT2 | BEZ / 4, `max_ulozit 100` | **4 066 278** | 100 | uložené validní a unikátní, doba ≈ 4,2 s |
| VT2 | BEZ / 1, `max_ulozit 100` | **4 066 278** | 100 | stejný počet jako se 4 procesy, doba ≈ 14,6 s |
| VU3 | LIMIT 10 / 4 | 10 | 10 | validní, unikátní, doba ≈ 0,1 s |
| O4V | LIMIT 1 / 4 | 1 | 1 | validní, doba ≈ 0,1 s |
| R5X | BEZ / 2 | 0 | 0 | okamžitě s vysvětlením pro pátek, žádné procesy |
| UKAZKA | TIMEOUT 20 / 4, `max_ulozit 200` | 14 377 869 | 200 | uložené validní a unikátní; pracovníci se podíleli zhruba 3,6 milionu řešení každý |

Poznámka k VO1: výsledky 4 odpovídají zadání – každý den lze denní a noční službu přiřadit dvěma způsoby (Adam denně/Barbora nočně nebo naopak), dva dny dávají 2 × 2 = 4 možnosti. Validátor i testy to potvrzují.

Poznámka k R5X: v pátek jsou k dispozici jen Eva a Filip; každá směna potřebuje dva lékaře, takže obě směny by museli obsadit stejní dva lékaři, což pravidlo `max_denne 1` zakazuje. Aplikace to pozná ještě před spuštěním pracovních procesů.

## 10.4 Ověření paralelnosti a správnosti

- **Stejný výsledek při různém počtu procesů:** VT2 dává při 1 procesu i při 4 procesech přesně 4 066 278 řešení. To dokazuje, že rozdělení práce na úkoly nic neztratilo ani nezdvojilo.
- **Disjunktnost a úplnost úkolů:** test `test_priprav_ukoly_jsou_disjunktni_a_pokryvaji_vse` na malé úloze (3 lékaři, 2 dny, 36 řešení) ověří, že sjednocení `hotove` a výsledků všech úkolů je přesně množina všech 36 řešení a žádné se neopakuje.
- **Validita:** všechny uložené rozpisy v testech procházejí nezávislým validátorem `zkontroluj_rozpis`.
- **Paralelní činnost:** při UKAZKA jsou v logu každého pracovního procesu tisíce řádků `RESENI`, každý pracovník najde přibližně 3,6 milionu řešení; celkový počet je součtem příspěvků všech pracovníků.
- **Ovládání:** testy pauzy, pokračování, restartu a změny konfigurace ověřují, že se během pauzy nemění počet řešení, po restartu vznikne nové ID běhu, staré procesy jsou mrtvé a po `konec`/`shutdown` nezůstávají živé procesy.
- **Chybové stavy:** testy ověřují chyby konfigurace, neplatné příkazy, chybějící soubory, neexistující rozpis, nedokončené běhy v logu.

## 10.5 Ruční zkušební protokol (na školním PC bez IDE)

1. Spustit `bin\run.bat`; zkontrolovat úvodní obrazovku a seznam `data/`.
2. `nacti data/chyba_ukazka.txt` → musí se objevit chyba s řádkem 13 a jménem Petr; nesmí dojít k pádu.
3. `nacti data/VO1.txt` → výpis konfigurace; `start` → 4 řešení; `vypis 1` → tabulka; `vypis vse` → 4 tabulky.
4. `nacti data/VU3.txt`; `start`; hned `pauza`; `stav` (stav POZASTAVENO, v tabulce pauza); chvíli počkat; `pokracuj`; `stav` (BĚŽÍ/ HOTOVO); po dokončení `vypis 1`, `uloz`, `kalendar 1`; zkontrolovat soubory ve `vystupy/` a otevřít `prehled.html`.
5. `nacti data/R5X.txt`; `start` → 0 řešení s vysvětlením.
6. `nacti data/UKAZKA.txt`; `start`; `stav` několikrát během běhu (tabulka procesů); `pauza`, `pokracuj`, `restart`; `konec` během běhu → aplikace se musí okamžitě ukončit a v okně nesmí zůstat procesy Pythonu (zkontrolovat Správcem úloh).
7. Znovu spustit aplikaci → nesmí být hlášen nedokončený běh po předchozím řádném `konec` (pokud předchozí `restart` starý běh ukončil, má `KONEC PRERUSENO`, což je v pořádku); zkontrolovat logy příkazem `log`.
8. `nacti data/O4V.txt`; `start`; po dokončení `vypis 1`; zkontrolovat, že rozpis splňuje pravidla (Hana každý týden denní, Adam druhý týden volno, Barbora žádné pondělí kromě 26. 1. 2026, David max 8 služeb…).
9. Spustit druhou instanci `bin\run.bat` vedle první, `nacti data/VO1.txt`, `start`; obě musí fungovat nezávisle.
10. Otevřít některý `*.ics` v kalendáři a ověřit správné časy a dny služeb.

## 10.6 Argument správnosti a úplnosti

- **Žádné duplicity:** kombinační výběr lékařů bez permutací; disjunktní prefixy; každý úkol zpracuje právě jeden proces; ředitel přijímá řešení z disjunktních částí. V režimu BEZ se počítají kumulativní přírůstky po úlohách, takže každé řešení se započte právě jednou.
- **Úplnost:** každý přípustný rozpis má jednoznačnou posloupnost sestav pro směny 0..2D−1. Při dělení stromu se každý prefix buď dokončí do `hotove`, nebo skončí jako úkol v `ukoly`, nebo je vyřazen jako neplatný (pak žádné jeho rozšíření nemůže být platné, protože všechna pravidla jsou dědičná – přidáním dalších směn se porušené pravidlo nemůže „spravit“). Pracovník projde celý podstrom svého prefixu. Tedy každý platný rozpis je nalezen právě jednou.
- **Platnost:** kandidátské sestavy splňují statická pravidla; každé přidání směny splňuje dynamická pravidla; nezávislý validátor kontroluje celý rozpis proti všem pravidlům a testy ho používají na všechny uložené výsledky.
- **Shoda s nezávislým počtem:** hodnoty pro VO1 (4), VT2 (4 066 278, ověřeno 1 i 4 procesy), VU3 (10 validních), O4V (1 validní), R5X (0) a malé úlohy (36, 12³) jsou v testech a odpovídají analytickým výpočtům.

---

# 11. Přehled verzí a známé chyby

## 11.1 Historie verzí

| Verze | Datum | Změny |
|---|---|---|
| 1.0 | 1. 1. 2027 | První vydání: načítání konfigurace a pravidel, backtrackingové hledání, paralelní pracovní procesy, režimy BEZ/LIMIT/TIMEOUT, interaktivní ovládání (start, stav, pauza, pokračování, restart, konec, načtení nové konfigurace), logování, HTML/CSV/`.ics` výstupy, testy a dokumentace. |

**Vývojové milníky (Git):** založení struktury a konfigurace → jednovláknový hledač a pravidla → rozdělení na úkoly a pracovní procesy → řídicí centrum a příkazy → logování → výstupy a `.ics` → testy → dokumentace.

**Opravy a vylepšení během vývoje (pro přehled):**

- Doplněna denní předkontrola (`_den_je_mozny`), aby se u R5X nemusel prohledávat obrovský strom před zjištěním, že páteční dvojice sestav neexistuje.
- Řešení se posílají v dávkách s kumulativními počty; po naplnění `max_ulozit` se posílají jen počty – rychlost VT2 vzrostla z jednotek tisíc na přibližně milion řešení za sekundu při 4 procesech.
- Sdílené příznaky `Event` se kontrolují po 256 krocích, aby se nesrážely zámky mezi procesy; `misto` je `RawValue` bez zámku.
- Parser `spolecnik` povoluje i jediného společníka; kvalifikace se načítají před ostatními pravidly, takže na pořadí řádků nezáleží.
- Opraveno počítání uzlů u přerušených úloh a zobrazení počtu řešení v tabulce pracovníků (počty přijaté ředitelem).
- Doplněno přímé spuštění `src/aplikace.py` (funguje i s pracovními procesy při metodě `spawn`), cesty k datům/logům/výstupům nezávislé na pracovní složce (`KOREN_PROJEKTU`) a připravená run konfigurace pro PyCharm (`.run/Spustit aplikaci.run.xml`).

## 11.2 Známá omezení a otevřené problémy

1. **Pevné typy směn:** aplikace zná jen `DENNI` a `NOCNI` (dvanáctihodinové), jak odpovídá zadání. Jiné typy směn (např. vícesměnný provoz) by vyžadovaly úpravu kódu.
2. **Pevné časy v kalendáři:** denní služba je v `.ics` 07:00–19:00, noční 19:00–07:00. Časy nejsou konfigurovatelné (v zadání nejsou určeny); změna je možná na jednom místě v `src/vystup.py`.
3. **Týdny jsou bloky od začátku období:** `tyden:K` a pravidla `pocet … tyden` používají sedmidenní bloky od prvního dne období, ne kalendářní týdny podle data. Při začátku v pondělí splývají; při jiném začátku se mohou lišit. Poslední neúplný blok se také počítá jako týden.
4. **Omezená množina typů pravidel:** nelze zadat libovolné pravidlo větou. Pokryté jsou všechny druhy ze zadání a jejich kombinace; zcela nový druh pravidla (např. „po noční musí mít alespoň 24 hodin volna“ nebo podmíněná pravidla „když A, tak B“) vyžaduje doplnění kódu podle kapitoly 3.7.
5. **Timeout zahrnuje pauzu:** časový limit běží od startu i během pauzy. Kdo chce měřit jen výpočetní čas, musí pauzu nepoužívat nebo si limit nastavit vyšší.
6. **Pořadí řešení v LIMIT N:** které konkrétní N řešení se najde, závisí na časování procesů (registry se liší). Všechna jsou platná a různá, ale výběr není deterministický. Pro reprodukovatelný výběr lze nastavit `procesy 1`.
7. **Paměť u BEZ s `max_ulozit vsechny`:** u úloh s miliony řešení může dojít paměť; doporučuje se číselný strop nebo LIMIT/TIMEOUT. Výchozí `max_ulozit` je `vsechny`, ukázka VT2 má 100.
8. **Žádné obnovení výpočtu po pádu:** logy umožňují zpětnou analýzu, ale rozdělané úkoly se po pádu znovu začínají od začátku; nejde o checkpointování. Není to požadavek zadání.
9. **Stav pracovníků je přibližný:** počet uzlů se aktualizuje po 5 000 krocích; počet řešení v tabulce jsou řešení přijatá ředitelem (u LIMIT/TIMEOUT mohou být rozpracované úlohy označeny jako nehotové, proto `úkoly hotové: 0/N` těsně po dosažení limitu).
10. **Logování řešení je výběrové:** u velkých úloh se logují jen první řešení a pak každé tisící (aby log nebyl obrovský); přesné počty jsou na konci úloh a v hlavním logu. Po tvrdém pádu může chybět poslední sekunda běžných řádků (klíčové události se ukládají hned).
11. **Změna konfigurace za běhu jen přes `nacti`:** aplikace nesleduje soubor na disku a neaplikuje nová pravidla do rozdělaného hledání; `nacti` výpočet zastaví a načte nové zadání. Pro běžící výpočet se změny v souboru neprojeví, dokud se `nacti` nezadá.
12. **Dvě instance bez koordinace:** nesdílejí nastavení počtu procesů; obě mohou použít všechna jádra. Doporučuje se ručně snížit `procesy`.
13. **Windows nebyl při vývoji k dispozici:** vývoj a automatické testy proběhly na macOS s Pythonem 3.13 a 3.14.7 (macOS používá stejnou metodu `spawn` jako Windows, takže chování procesů je ověřené). Skript `bin\run.bat` a kódování jsou připraveny pro Windows; před odevzdáním je vhodné ověřit spuštění na školním PC (kapitola 10.5).
14. **Vzhled konzole:** po dokončení výpočtu se souhrn vypíše asynchronně, takže se výzva `>` může vizuálně objevit před ním na předchozím řádku. Je to kosmetická záležitost konzole, neovlivňuje funkci.
15. **Bez databáze a sítě:** záměrné rozhodnutí (jednoduchost, přenositelnost, požadavky na školní PC). Sdílení výsledků mezi více počítači není podporováno.

## 11.3 Nápady na rozšíření

- Více typů směn a konfigurovatelné časy začátku/konce.
- Vážené preference a výběr nejlepšího rozpisu podle skóre.
- Živé načtení změny pravidel bez restartu (přepočet od začátku nebo obohacení stávajících výsledků).
- Checkpointování úloh a navázání po pádu.
- Grafické rozhraní (Tkinter je součástí standardní knihovny) nebo webové rozhraní bez externích knihoven.
- Export do formátu PDF nebo přímé odeslání e-mailem (mimo rozsah školního projektu).
- Další pravidla: minimální odpočinek v hodinách, podmíněná pravidla, požadavky na celé dvojice/trojice.

---

# 12. Kontrola požadavků na dokumentaci

| Požadavek z `dokumentace.md` | Kde je splněn |
|---|---|
| Název projektu, autor, kontakt, datum, škola, informace o školním projektu | Kapitola 1, hlavička dokumentu, README, hlavičky zdrojových souborů |
| Specifikace požadavků (business/functional requirements, use cases) | Kapitola 2 (FR/NFR, aktéři, use cases, mapování na zadání) |
| Popis architektury pomocí návrhových vzorů, UML diagramů nebo schématu komponent | Kapitola 3 (diagram komponent, diagram tříd, tabulka vzorů a modulů) |
| Popis běhu v typických situacích pomocí behaviorálních diagramů | Kapitola 4 (sekvenční diagramy, stavový diagram, vývojový diagram, typické situace) |
| Specifikace rozhraní, protokolů, závislostí; seznam knihoven třetích stran, verzí, externích služeb | Kapitola 5 (žádné knihovny třetích stran, tabulka stdlib modulů, interní protokol, formáty, platforma) |
| Právní a licenční aspekty, autorská omezení | Kapitola 6 |
| Popis konfigurace, přípustných hodnot a jejich významu | Kapitola 7 + komentáře v `data/` |
| Postup instalace a spuštění, návod k základním funkcím, odkaz na README | Kapitola 8 + `README.md` |
| Popis chybových stavů, případně kódů a řešení | Kapitola 9 |
| Ověření, testování, validace, popis testů, výsledků, zhodnocení | Kapitola 10 + `test/` |
| Přehled verzí a známých chyb / otevřených problémů | Kapitola 11 |
| Databáze – E-R model, tabulky, klíče, integritní omezení | Nepoužívá se; výslovně uvedeno v kapitolách 5.4 a 2.3 |
| Síťová komunikace – schéma, adresy, porty, konfigurace | Nepoužívá se; výslovně uvedeno v kapitole 5.4 (komunikace jen lokální mezi procesy) |
| Externí služby, hardware, software – konfigurace | Nepoužívá se; kapitola 5.4; jediným požadavkem je Python 3.8+ |
| Import/export dat – specifikace formátů, povinné/nepovinné položky | Kapitoly 5.2, 7 a 8.5 |
| Jeden soubor PDF/Markdown/HTML | Tento soubor `doc/dokumentace.md` (Markdown) |

---

# 13. Použité zdroje

- **Zadání projektu:** „Plánování služeb lékařů v nemocnici“ a doprovodné dokumenty `zadani.md`, `dokumentace.md`, `pokyny.md`, `pravidla.md`, `hodnoceni.md` (školní materiály).
- **Školní materiály k vláknům a procesům:** složka `komunikace_python` (README a ukázky 01–15: vlákna, `queue.Queue`, `Lock`, `Event`, `Process`, `multiprocessing.Queue`, `Pipe`, `Value`, `Array`, `Manager`). Odtud vychází základní myšlenka použití `Process`, `Queue` a `Event`; kód projektu je však vlastní.
- **Oficiální dokumentace Pythonu (standardní knihovna):**
  - `multiprocessing` – <https://docs.python.org/3/library/multiprocessing.html>
  - `threading`, `queue` – <https://docs.python.org/3/library/threading.html>, <https://docs.python.org/3/library/queue.html>
  - `datetime` – <https://docs.python.org/3/library/datetime.html>
  - `csv`, `html` – <https://docs.python.org/3/library/csv.html>, <https://docs.python.org/3/library/html.html>
  - `unittest` – <https://docs.python.org/3/library/unittest.html>
  - Formát iCalendar (`.ics`) – rodina standardů RFC 5545 (veřejná specifikace).
- **Vlastní projekty autorky** (styl kódu, komentářů a README): `DesignovaHraFinal` (textová konfigurace `svet.txt`, třída `Konfigurace`, Javadoc), `Nanoomega` (konzolové menu), cvičení v Pythonu (kolekce, testy) – použity jen jako inspirace pro styl, žádný kód nebyl převzat.

---

*Konec dokumentace.*
