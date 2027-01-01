# Plánování služeb lékařů v malé nemocnici

Školní programátorský projekt – aplikace pro plánování denních a nočních služeb lékařů v nemocnici.

- **Autorka:** Anastasiia Liashenko
- **Škola:** Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30
- **Kontakt:** GitHub [nastiiimici](https://github.com/nastiiimici)
- **Repozitář:** <https://github.com/nastiiimici/Planovani-smen-v-male-nemocnici>
- **Rok:** 2026
- **Jazyk:** Python 3.8 nebo novější, pouze standardní knihovna (žádné knihovny třetích stran)

Podrobná dokumentace je v souboru [doc/dokumentace.md](doc/dokumentace.md).

## Co aplikace umí

- Načte zadání nemocnice z přehledného textového souboru (lékaři, kvalifikace, období, obsazení směn, pravidla).
- Hledá přípustné rozpisy služeb skutečně paralelně ve více pracovních procesech.
- Umí tři režimy: **BEZ OMEZENÍ** (všechna řešení), **LIMIT N** (nejvýše N řešení) a **TIMEOUT X** (nejvýše X sekund).
- Během výpočtu ji lze ovládat: zobrazit stav, pozastavit, pokračovat, restartovat, ukončit.
- Počítá průběh do logů (hlavní log a log každého pracovního procesu zvlášť), takže jde zpětně zjistit, co se dělo i po pádu nebo restartu PC.
- Výsledky umí vypsat v konzoli, uložit do HTML přehledu a CSV.
- **Něco navíc:** export služeb do kalendáře `.ics` pro každého lékaře (lze naimportovat do Google/Outlook/Apple Kalendáře).

## Rychlé spuštění

Není potřeba nic instalovat (kromě Pythonu 3.8+). Nepoužívají se žádné externí knihovny, takže není potřeba `pip install`.

### Windows

1. Stáhni nebo naklonuj tento repozitář.
2. Dvojklikem spusť `bin\run.bat` (nebo v příkazové řádce ve složce projektu napiš `bin\run.bat`).
3. `run.bat` sám zkusí `py -3`, a když není, tak `python`.

Ruční spuštění bez `.bat`:

```text
py -3 main.py
```

(pokud `py` nefunguje, použij `python main.py`)

### macOS / Linux

```text
bin/run.sh
```

nebo

```text
python3 main.py
```

Aplikace se ovládá příkazy v konzoli. Po spuštění se **žádný výpočet sám nespustí** – nejdřív je potřeba načíst konfiguraci a zadat `start`.

### V PyCharmu (jen pro vývoj a ladění)

1. Otevři v PyCharmu celou složku projektu.
2. Spusť soubor **`main.py`** v kořeni projektu (pravé tlačítko → Run 'main'), případně použij připravenou konfiguraci **Spustit aplikaci** vpravo nahoře.
3. Lze spustit i `src/aplikace.py` přímo – cesty k datům, logům a výstupům se najdou automaticky bez ohledu na pracovní složku.
4. **Nespouštěj `src/__init__.py`** – to je jen pomocný soubor balíčku, aplikace se z něj nespouští (jen ukáže radu, co otevřít).
5. Pozor: při spouštění v PyCharmu je potřeba spouštět soubor `main.py` (nebo `src/aplikace.py`), ne jednotlivé řádky v Python Console – pracovní procesy potřebují normální spuštění souboru.

## První kroky

Po spuštění můžeš napsat:

```text
data
nacti data/VO1.txt
start
stav
vypis 1
uloz
kalendar 1
log
konec
```

- `data` vypíše dostupné ukázkové konfigurace.
- `nacti data/VO1.txt` načte zadání a vypíše, co přečetlo.
- `start` spustí výpočet.
- `stav` kdykoli během výpočtu ukáže stav a tabulku pracovních procesů.
- `pauza` / `pokracuj` výpočet pozastaví a obnoví.
- `restart` zastaví výpočet a spustí ho znovu od začátku.
- `konec` okamžitě ukončí celou aplikaci i všechny pracovní procesy.
- `vypis 1` vypíše první rozpis (nebo `vypis vse` všechny uložené).
- `uloz` uloží HTML přehled, CSV a kalendáře `.ics` do složky `vystupy/`.
- `kalendar 2` uloží kalendáře `.ics` pro druhý rozpis.
- `log` ukáže poslední řádky logů aktuálního nebo posledního běhu.

Kompletní přehled příkazů vypíše `napoveda`.

## Ukázkové konfigurace v `data/`

| Soubor | Situace | Očekávaný výsledek |
|---|---|---|
| `VO1.txt` | Jednoduché plánování (Adam, Barbora, 2 dny) | 4 řešení |
| `VT2.txt` | Individuální dostupnost lékařů (5 lékařů, týden) | 4 066 278 řešení (ukládá se prvních 100) |
| `VU3.txt` | Kvalifikace a vztahy mezi lékaři (8 lékařů, týden) | režim LIMIT 10 → 10 řešení |
| `O4V.txt` | Změny v průběhu období (10 lékařů, 4 týdny) | režim LIMIT 1 → 1 řešení |
| `R5X.txt` | Nedostatek personálu (6 lékařů, pátek) | 0 řešení (vysvětlí proč) |
| `UKAZKA.txt` | Demonstrace paralelního hledání | režim TIMEOUT 20 s, ukládá prvních 200 řešení |
| `chyba_ukazka.txt` | Ukázka chybné konfigurace | chyba s číslem řádku (neznámý lékař Petr) |

Konfigurace se dají volně upravovat v libovolném textovém editoru (Poznámkový blok, VS Code, PyCharm…). Formát je popsaný v dokumentaci a přímo v komentářích ukázkových souborů.

## Režimy a nastavení

Režim, počet pracovních procesů a maximální počet ukládaných řešení lze zadat přímo v konfiguračním souboru:

```text
rezim LIMIT 10
procesy 4
max_ulozit vsechny
```

a kdykoli před spuštěním (nebo pro příští `restart`) je změnit i příkazy:

```text
rezim BEZ
rezim LIMIT 10
rezim TIMEOUT 30
procesy 4
max_ulozit vsechny
max_ulozit 100
```

- **BEZ OMEZENÍ** prohledá všechny větve. Řešení se všechna počítají; ukládá se jich tolik, kolik dovolí `max_ulozit` (`vsechny` = bez omezení, číslo = jen prvních N kvůli paměti).
- **LIMIT N** skončí, jakmile je nalezeno N řešení (nebo dřív, pokud jich tolik neexistuje). V tomto režimu se ukládají všechna nalezená řešení (maximálně N).
- **TIMEOUT X** skončí po X sekundách. Do času se počítá i pauza.

Změny `rezim`, `procesy` a `max_ulozit` u běžícího výpočtu se projeví až po příkazu `restart`.

## Struktura projektu

```text
main.py                  vstupní bod aplikace
src/
  aplikace.py            konzolové rozhraní, příkazy, pomocné vlákno pro vstup
  konfigurace.py         načítání a kontrola textové konfigurace, výrazy dnů
  hledac.py              backtracking, pravidla, rozdělení hledání na úkoly
  pracovnik.py           pracovní proces (multiprocessing.Process)
  ridici.py              řízení běhu, fronty, režimy, časovač, výsledky, exporty
  logovani.py            zápis logů a hledání nedokončených běhů
  vystup.py              konzolová tabulka, HTML, CSV, kalendáře .ics
data/                    ukázkové konfigurace
test/                    automatické testy (unittest)
doc/dokumentace.md       podrobná dokumentace projektu
bin/                     spouštěcí skripty run.bat/run.sh a testy.bat/testy.sh
.run/                    připravená run konfigurace pro PyCharm („Spustit aplikaci“)
logy/                    vytváří se za běhu – logy jednotlivých běhů
vystupy/                 vytváří se za běhu – HTML, CSV, .ics
```

## Logy a výstupy

- **Logy** se ukládají do `logy/beh-<datum>-<cas>-<PID>/`:
  - `hlavni.log` – řídicí proces (start, rozdělení úkolů, spuštění procesů, limit, timeout, konec),
  - `pracovnik-1.log`, `pracovnik-2.log`, … – činnost jednotlivých pracovních procesů.
- Při dalším spuštění aplikace pozná, že některý předchozí běh nemá v logu řádek `KONEC` (např. po pádu nebo restartu PC), a upozorní na to.
- **Výstupy** příkaz `uloz` ukládá do `vystupy/beh-<id>/`:
  - `prehled.html` – přehledné tabulky všech uložených rozpisů (vhodné i pro tisk),
  - `rozpisy.csv` – tabulka pro Excel (středník, kódování UTF-8 s BOM),
  - `kalendar/Jmeno.ics` – kalendář pro každého lékaře (první rozpis).
- Příkaz `kalendar [cislo] [slozka]` vytvoří `.ics` kalendáře pro zvolený rozpis.

## Testy

Automatické testy používají vestavěný modul `unittest` (žádná knihovna navíc). Spustíš je:

```text
bin\testy.bat          (Windows)
bin/testy.sh           (macOS/Linux)
```

nebo ručně:

```text
python -m unittest discover -s test -t . -v
```

Testy ověřují načítání a chyby konfigurace, pravidla a hledač, výstupy (HTML, CSV, `.ics`), skutečné paralelní procesy, režimy LIMIT/TIMEOUT, pauzu/pokračování/restart, změnu konfigurace za běhu, logy a přesný počet řešení u VT2 (4 066 278).

## Dokumentace, licence a známé chyby

- Podrobná dokumentace: [doc/dokumentace.md](doc/dokumentace.md)
- Projekt nepoužívá databázi, síť ani externí služby. Používá pouze standardní knihovnu Pythonu.
- Kód je vlastním dílem autorky; podrobnosti o licenci a autorských právech jsou v dokumentaci.
- Známá omezení a nápady na rozšíření jsou rovněž v dokumentaci.
