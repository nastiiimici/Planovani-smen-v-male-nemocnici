"""Testy exportu rozpisu projektu: textová tabulka, HTML (tisk/PDF), CSV a .ics."""

import csv
import os
import tempfile
import unittest
from datetime import date

from src.projekt import Projekt
from src.export_rozpisu import vypis_tabulku, zapis_html, zapis_csv, exportuj_rozpis


class TestExportRozpisu(unittest.TestCase):

    def setUp(self):
        self.p = Projekt("Nemocnice U Sv. Anny")
        self.a = self.p.pridej_doktora("Adam", "Novák", "+420 777 123 456", "adam@email.cz", "1")
        self.b = self.p.pridej_doktora("Barbora", "Svobodová", "777 123 456", "barbora@email.cz", [])
        self.c = self.p.pridej_doktora("Cyril", "Dvořák", "601 222 333", "cyril@email.cz", ["1"])
        self.start = date(2026, 1, 5)
        ids = [self.a.id, self.b.id, self.c.id]
        # Platný rozpis na 2 dny: den 1 Adam / Barbora, den 2 Cyril / Adam.
        self.rozpis = self.p.pridej_rozpis(
            self.start, 2, ids,
            [[self.a.id], [self.b.id], [self.c.id], [self.a.id]],
        )
        self.assertEqual(self.rozpis.problemy, [])

    def test_textova_tabulka(self):
        text = vypis_tabulku(self.p, self.rozpis)
        self.assertIn("Rozpis č. 1 – 05.01.2026 – 06.01.2026", text)
        self.assertIn("Stav: v pořádku", text)
        self.assertIn("Adam Novák", text)
        self.assertIn("Barbora Svobodová", text)
        self.assertIn("Cyril Dvořák", text)
        self.assertIn("pondělí", text)
        self.assertIn("úterý", text)
        self.assertNotIn("CHYBÍ", text)

    def test_textova_tabulka_chybejici(self):
        self.rozpis.tymy[0] = []
        self.p.zkontroluj_rozpis(self.rozpis)
        text = vypis_tabulku(self.p, self.rozpis)
        self.assertIn("CHYBÍ (1)", text)
        self.assertIn("Stav: s upozorněními", text)

    def test_html_a_csv_platneho_rozpisu(self):
        with tempfile.TemporaryDirectory() as tmp:
            adresar = os.path.join(tmp, "vystup")
            vysledek = exportuj_rozpis(self.p, self.rozpis, adresar)
            self.assertEqual(vysledek["adresar"], os.path.join(adresar, "rozpis-1"))
            self.assertTrue(os.path.isfile(vysledek["html"]))
            self.assertTrue(os.path.isfile(vysledek["csv"]))
            self.assertEqual(len(vysledek["kalendare"]), 3)
            with open(vysledek["html"], encoding="utf-8") as f:
                html_text = f.read()
            self.assertIn("<!DOCTYPE html>", html_text)
            self.assertIn("Nemocnice U Sv. Anny", html_text)
            self.assertIn("Vytisknout / uložit jako PDF", html_text)
            self.assertIn("window.print()", html_text)
            self.assertIn("Adam Novák", html_text)
            self.assertIn("+420 777 123 456", html_text)
            self.assertIn("adam@email.cz", html_text)
            self.assertIn("<th>Telefon</th><th>E-mail</th>", html_text)
            self.assertIn("777 123 456", html_text)
            self.assertIn("barbora@email.cz", html_text)
            self.assertIn("05.01.2026", html_text)
            self.assertIn("Stav:", html_text)
            self.assertNotIn("CHYBÍ", html_text)
            self.assertNotIn("Upozornění k rozpisu", html_text)
            self.assertNotIn("instagram", html_text.lower())
            # CSV
            with open(vysledek["csv"], "rb") as f:
                self.assertEqual(f.read(3), b"\xef\xbb\xbf")
            with open(vysledek["csv"], "r", encoding="utf-8-sig", newline="") as f:
                radky = list(csv.reader(f, delimiter=";"))
            self.assertEqual(radky[0], [
                "cislo_rozpisu", "nazev", "den", "datum", "den_v_tydnu", "smena",
                "pozadovano", "pocet", "chybi", "lekari", "telefony", "emaily",
            ])
            self.assertEqual(len(radky), 1 + 2 * 2)
            self.assertEqual(radky[1][0], "1")
            self.assertEqual(radky[1][5], "DENNI")
            self.assertEqual(radky[1][6:9], ["1", "1", "0"])
            self.assertEqual(radky[1][9], "Adam Novák")
            self.assertEqual(radky[1][10], "+420 777 123 456")
            self.assertEqual(radky[1][11], "adam@email.cz")
            self.assertEqual(radky[2][5], "NOCNI")
            self.assertEqual(radky[2][9], "Barbora Svobodová")
            self.assertEqual(radky[2][10], "777 123 456")
            self.assertEqual(radky[2][11], "barbora@email.cz")

    def test_calendare_ics(self):
        with tempfile.TemporaryDirectory() as tmp:
            vysledek = exportuj_rozpis(self.p, self.rozpis, tmp)
            jmena = sorted(os.path.basename(c) for c in vysledek["kalendare"])
            self.assertEqual(jmena, ["Adam_Novák.ics", "Barbora_Svobodová.ics", "Cyril_Dvořák.ics"])
            vsechny_uid = set()
            for doktor, jmeno in enumerate(self.p.doktori):
                cesta = os.path.join(tmp, "rozpis-1", "kalendar", jmeno.nazev.replace(" ", "_") + ".ics")
                with open(cesta, "rb") as f:
                    obsah = f.read()
                self.assertIn(b"\r\n", obsah)
                text = obsah.decode("utf-8")
                self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n"))
                self.assertIn("X-WR-CALNAME:Služby – " + jmeno.nazev, text)
                ocekavane = sum(1 for tym in self.rozpis.tymy if jmeno.id in tym)
                self.assertEqual(text.count("BEGIN:VEVENT"), ocekavane)
                self.assertEqual(text.count("END:VEVENT"), ocekavane)
                for radek in text.split("\r\n"):
                    if radek.startswith("UID:"):
                        self.assertNotIn(radek, vsechny_uid)
                        vsechny_uid.add(radek)
            self.assertEqual(len(vsechny_uid), 4)

    def test_html_chybejici_a_escapovani(self):
        p = Projekt("Nemocnice <Test> & syn")
        a = p.pridej_doktora("Adam", "<Novák>", "777 123 456", "adam&syn@email.cz")
        b = p.pridej_doktora("Barbora", "Svobodová", "777 654 321", "barbora@email.cz")
        rozpis = p.pridej_rozpis(date(2026, 1, 5), 1, [a.id, b.id], [[a.id], []])
        # Schválně necháme chybět noční směnu.
        with tempfile.TemporaryDirectory() as tmp:
            cesta = os.path.join(tmp, "x.html")
            zapis_html(cesta, p, rozpis)
            with open(cesta, encoding="utf-8") as f:
                text = f.read()
            self.assertIn("Nemocnice &lt;Test&gt; &amp; syn", text)
            self.assertIn("Adam &lt;Novák&gt;", text)
            self.assertIn("adam&amp;syn@email.cz", text)
            self.assertIn("CHYBÍ – chybí 1", text)
            self.assertIn("Upozornění k rozpisu", text)
            cesta_csv = os.path.join(tmp, "x.csv")
            zapis_csv(cesta_csv, p, rozpis)
            with open(cesta_csv, "r", encoding="utf-8-sig", newline="") as f:
                radky = list(csv.reader(f, delimiter=";"))
            self.assertEqual(len(radky), 3)  # hlavička + 1 den × 2 směny
            self.assertEqual(radky[2][6:9], ["1", "0", "1"])  # noční: požadováno 1, přiřazeno 0, chybí 1

    def test_export_hold_and_existing_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            adresar = os.path.join(tmp, "vystupy")
            os.makedirs(os.path.join(adresar, "rozpis-1", "stary"), exist_ok=True)
            with open(os.path.join(adresar, "rozpis-1", "stary", "soubor.txt"), "w") as f:
                f.write("x")
            vysledek = exportuj_rozpis(self.p, self.rozpis, adresar)
            self.assertFalse(os.path.exists(os.path.join(adresar, "rozpis-1", "stary")))
            self.assertTrue(os.path.isfile(vysledek["html"]))


if __name__ == "__main__":
    unittest.main()
