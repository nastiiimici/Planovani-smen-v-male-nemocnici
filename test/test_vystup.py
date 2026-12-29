"""Testy výstupů: textová tabulka, HTML, CSV a kalendáře .ics.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import csv
import os
import tempfile
import unittest

from test.pomocne import nacti_data
from src.hledac import najdi_vsechny, zkontroluj_rozpis
from src.vystup import (
    vypis_tabulku, zapis_html, zapis_csv, uloz_kalendar, uloz_vystupy, format_cas
)


class TestVystup(unittest.TestCase):

    def setUp(self):
        self.k = nacti_data("VO1.txt")
        self.rozpis = najdi_vsechny(self.k, limit=1)[0]
        self.ulozene = [(self.rozpis, 0)]
        self.info = {
            "run_id": "test-123",
            "konfigurace": "data/VO1.txt",
            "rezim_text": "BEZ OMEZENÍ (ukládat: všechny)",
            "duvod_text": "Prohledány všechny větve hledání.",
            "nalezeno_celkem": 4,
            "cas": 0.123,
            "poznamka": "",
        }

    def test_format_casu(self):
        self.assertEqual(format_cas(1.2356), "1,236 s")

    def test_textova_tabulka(self):
        text = vypis_tabulku(self.k, self.rozpis, cislo=1, skore=0)
        radky = text.splitlines()
        self.assertEqual(radky[0], "Rozpis č. 1 (skóre preferencí: 0)")
        self.assertIn("Denní služba", radky[1])
        self.assertIn("Noční služba", radky[1])
        self.assertEqual(len(radky), 5)  # nadpis + hlavička + oddělovač + 2 dny
        self.assertIn("05.01.2026", text)
        self.assertIn("06.01.2026", text)
        self.assertIn("pondělí", text)
        self.assertIn("úterý", text)
        self.assertTrue("Adam" in text and "Barbora" in text)

    def test_html_a_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            cesta_html = os.path.join(tmp, "prehled.html")
            cesta_csv = os.path.join(tmp, "rozpisy.csv")
            zapis_html(cesta_html, self.k, self.info, self.ulozene)
            zapis_csv(cesta_csv, self.k, self.ulozene)
            with open(cesta_html, encoding="utf-8") as f:
                html_text = f.read()
            self.assertIn("<!DOCTYPE html>", html_text)
            self.assertIn("Plánování služeb lékařů", html_text)
            self.assertIn("data/VO1.txt", html_text)
            self.assertIn("Rozpis č. 1", html_text)
            self.assertIn("<table>", html_text)
            self.assertIn("Adam", html_text)
            self.assertIn("05.01.2026", html_text)
            # CSV s BOM, středníkem a správným počtem řádků.
            with open(cesta_csv, "rb") as f:
                zacatek = f.read(3)
            self.assertEqual(zacatek, b"\xef\xbb\xbf")
            with open(cesta_csv, "r", encoding="utf-8-sig", newline="") as f:
                radky = list(csv.reader(f, delimiter=";"))
            self.assertEqual(radky[0], [
                "cislo_rozpisu", "skore", "den", "datum", "den_v_tydnu", "smena", "lekari"
            ])
            self.assertEqual(len(radky), 1 + 2 * 2)  # hlavička + 2 dny × 2 směny
            self.assertEqual(radky[1][0], "1")
            self.assertEqual(radky[1][5], "DENNI")
            self.assertIn("Adam", radky[1][6] + radky[2][6])

    def test_html_escapovani(self):
        # Jméno s znakem < se musí v HTML escapovat.
        k = nacti_data("VO1.txt")
        k2 = k
        k2.lekari = ["Adam<test>", "Barbora & syn"]
        with tempfile.TemporaryDirectory() as tmp:
            cesta = os.path.join(tmp, "x.html")
            zapis_html(cesta, k2, self.info, [(self.rozpis, 0)])
            with open(cesta, encoding="utf-8") as f:
                text = f.read()
            self.assertIn("Adam&lt;test&gt;", text)
            self.assertIn("Barbora &amp; syn", text)
            self.assertNotIn("Adam<test>", text)

    def test_kalendar_ics(self):
        with tempfile.TemporaryDirectory() as tmp:
            soubory = uloz_kalendar(self.k, self.rozpis, tmp, cislo=1, run_id="test-123")
            self.assertEqual(len(soubory), 2)
            jmena = sorted(os.path.basename(c) for c in soubory)
            self.assertEqual(jmena, ["Adam.ics", "Barbora.ics"])
            vsechny_uid = set()
            for doktor, jmeno in enumerate(self.k.lekari):
                cesta = os.path.join(tmp, jmeno + ".ics")
                with open(cesta, "rb") as f:
                    obsah = f.read()
                self.assertIn(b"\r\n", obsah)
                text = obsah.decode("utf-8")
                self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n"))
                self.assertTrue(text.endswith("END:VCALENDAR\r\n"))
                radky = text.split("\r\n")
                self.assertIn("VERSION:2.0", radky)
                self.assertIn("X-WR-CALNAME:Služby – " + jmeno, radky)
                udalosti = text.count("BEGIN:VEVENT")
                ocekavane = sum(1 for tym in self.rozpis if doktor in tym)
                self.assertEqual(udalosti, ocekavane, jmeno)
                self.assertEqual(text.count("END:VEVENT"), ocekavane)
                # Zkontrolujeme první událost: správný čas podle typu směny.
                for index, tym in enumerate(self.rozpis):
                    if doktor in tym:
                        smena = index % 2
                        den = index // 2
                        if smena == 0:
                            dtstart = "DTSTART:2026010%dT070000" % (5 + den)
                            dtend = "DTEND:2026010%dT190000" % (5 + den)
                        else:
                            dtstart = "DTSTART:2026010%dT190000" % (5 + den)
                            dtend = "DTEND:2026010%dT070000" % (6 + den)
                        self.assertIn(dtstart, radky)
                        self.assertIn(dtend, radky)
                for radek in radky:
                    if radek.startswith("UID:"):
                        self.assertNotIn(radek, vsechny_uid)
                        vsechny_uid.add(radek)
            # Dohromady 4 služby (2 dny × 2 směny).
            self.assertEqual(len(vsechny_uid), 4)

    def test_uloz_vystupy(self):
        with tempfile.TemporaryDirectory() as tmp:
            adresar = os.path.join(tmp, "vystup")
            vysledek = uloz_vystupy(self.k, self.info, self.ulozene, adresar)
            self.assertTrue(os.path.isfile(vysledek["html"]))
            self.assertTrue(os.path.isfile(vysledek["csv"]))
            self.assertEqual(len(vysledek["kalendare"]), 2)
            self.assertTrue(os.path.isdir(os.path.join(adresar, "kalendar")))
            # Bez uložených řešení se vytvoří HTML/CSV, ale žádné kalendáře.
            vysledek2 = uloz_vystupy(self.k, self.info, [], os.path.join(tmp, "prazdny"))
            self.assertEqual(vysledek2["kalendare"], [])
            with open(vysledek2["html"], encoding="utf-8") as f:
                self.assertIn("Žádný rozpis k zobrazení", f.read())


if __name__ == "__main__":
    unittest.main()
