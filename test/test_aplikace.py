"""Testy interaktivního rozhraní: pomocné funkce, prázdný start a živý běh aplikace."""

import contextlib
import io
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, timedelta

from test.pomocne import CESTA_PROJEKTU
from src.aplikace import Rozhrani, UkoncitAplikaci, _klic


class TestRozhraniPomocne(unittest.TestCase):

    def setUp(self):
        self._vystup = contextlib.redirect_stdout(io.StringIO())
        self._vystup.__enter__()
        self.tmp = tempfile.TemporaryDirectory()
        self.fronta = queue.Queue()
        self.rozhrani = Rozhrani(
            os.path.join(self.tmp.name, "data"),
            os.path.join(self.tmp.name, "logy"),
            os.path.join(self.tmp.name, "vystupy"),
            self.fronta,
        )

    def tearDown(self):
        self.rozhrani.ridici.shutdown()
        self.tmp.cleanup()
        self._vystup.__exit__(None, None, None)

    def test_prazdny_start_bez_predvyplnenych_dat(self):
        self.assertEqual(self.rozhrani.projekt.doktori, [])
        self.assertEqual(self.rozhrani.projekt.rozpisy, [])
        self.assertFalse(os.path.exists(self.rozhrani.cesta_projektu))
        self.assertEqual(os.listdir(self.rozhrani.data_dir), [])

    def test_klic(self):
        self.assertEqual(_klic(" PŘEHLED "), "prehled")
        self.assertEqual(_klic("Konec"), "konec")
        self.assertEqual(_klic(""), "")

    def test_parsuj_vyber(self):
        p = self.rozhrani.parsuj_vyber
        self.assertEqual(p("", 4), [0, 1, 2, 3])
        self.assertEqual(p("1", 4), [0])
        self.assertEqual(p("1,3", 4), [0, 2])
        self.assertEqual(p("1-3", 4), [0, 1, 2])
        self.assertEqual(p("1, 3-4", 4), [0, 2, 3])
        self.assertEqual(p("vse", 4), [0, 1, 2, 3])
        self.assertEqual(p("2,2,2", 4), [1])
        with self.assertRaises(ValueError):
            p("", 4, vychozi_vse=False)
        for spatne in ("0", "5", "1-5", "3-1", "a", "1,x"):
            with self.assertRaises(ValueError):
                p(spatne, 4)

    def test_cti_a_ano(self):
        self.fronta.put("")
        self.fronta.put("")
        self.fronta.put("n")
        self.fronta.put("mozna")
        self.fronta.put("a")
        self.assertEqual(self.rozhrani.cti(), "")
        self.assertTrue(self.rozhrani.ano("Otázka?", True))  # prázdné = výchozí True
        self.assertFalse(self.rozhrani.ano("Otázka?", True))  # n = False
        self.assertTrue(self.rozhrani.ano("Otázka?", False))  # "mozna" -> znovu, "a" = True
        self.fronta.put(None)
        with self.assertRaises(UkoncitAplikaci):
            self.rozhrani.cti()

    def test_ulozeni_a_nacteni_projektu(self):
        self.rozhrani.projekt.pridej_doktora("Adam", "Novák", "@adam", "chirurgie")
        self.assertTrue(self.rozhrani.uloz())
        self.assertTrue(os.path.isfile(self.rozhrani.cesta_projektu))
        jiny = Rozhrani(
            os.path.join(self.tmp.name, "data"),
            os.path.join(self.tmp.name, "logy"),
            os.path.join(self.tmp.name, "vystupy"),
            queue.Queue(),
        )
        try:
            self.assertTrue(jiny.nacteny_projekt)
            self.assertEqual(len(jiny.projekt.doktori), 1)
            self.assertEqual(jiny.projekt.doktori[0].nazev, "Adam Novák")
            self.assertEqual(jiny.projekt.doktori[0].kontakt, "@adam")
        finally:
            jiny.ridici.shutdown()

    def test_vyber_obdobi(self):
        dnes = date.today()
        dalsi_pondeli = dnes + timedelta(days=(7 - dnes.weekday()) % 7 or 7)
        self.fronta.put("1")
        self.assertEqual(self.rozhrani.vyber_obdobi(), (dalsi_pondeli, 7))
        self.fronta.put("2")
        self.assertEqual(self.rozhrani.vyber_obdobi(), (dalsi_pondeli, 14))
        self.fronta.put("3")
        start, dni = self.rozhrani.vyber_obdobi()
        self.assertEqual(start.day, 1)
        self.assertGreaterEqual(dni, 28)
        self.assertLessEqual(dni, 31)
        self.fronta.put("4")
        self.fronta.put("2026-01-05")
        self.fronta.put("3")
        self.assertEqual(self.rozhrani.vyber_obdobi(), (date(2026, 1, 5), 3))
        self.fronta.put("z")
        self.assertIsNone(self.rozhrani.vyber_obdobi())

    def test_uprava_rozpisu_meni_tymy(self):
        p = self.rozhrani.projekt
        a = p.pridej_doktora("Adam", "Novák", "", "")
        b = p.pridej_doktora("Barbora", "Svobodová", "", "")
        c = p.pridej_doktora("Cyril", "Dvořák", "", "")
        rozpis = p.pridej_rozpis(date(2026, 1, 5), 1, [a.id, b.id, c.id], [[a.id], [b.id]])
        self.assertTrue(rozpis.platny)
        # Přidání na plnou denní směnu -> hláška, beze změny (na výběr lékaře se ani nedojde).
        self.fronta.put("1")
        self.fronta.put("d")
        self.rozhrani.upravit_smenu(rozpis, "pridat")
        self.assertEqual(rozpis.tymy[0], [a.id])
        # Odebrání Adama -> upozornění, potvrzení "a" -> zůstane prázdná směna.
        self.fronta.put("1")
        self.fronta.put("d")
        self.fronta.put("1")
        self.fronta.put("a")
        self.rozhrani.upravit_smenu(rozpis, "odebrat")
        self.assertEqual(rozpis.tymy[0], [])
        self.assertFalse(rozpis.platny)
        self.assertTrue(any("chybí 1 lékař" in x for x in rozpis.problemy))
        # Výměna: místo Adama na denní směně dáme Cyrila; nejdřív ho ale vrátíme.
        rozpis.tymy[0] = [a.id]
        p.zkontroluj_rozpis(rozpis)
        self.fronta.put("1")
        self.fronta.put("d")
        self.fronta.put("1")  # koho vyměnit: Adam
        self.fronta.put("2")  # nový lékař: Barbora? ta je na noční -> warning? max 1/den
        # Zrušíme varování "n" -> změna se neuloží
        self.fronta.put("n")
        self.rozhrani.upravit_smenu(rozpis, "vymenit")
        self.assertEqual(rozpis.tymy[0], [a.id])
        self.assertTrue(rozpis.platny)


class TestAplikaceSubprocess(unittest.TestCase):

    def test_zivy_bez_aplikace_od_naplneni_po_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = os.path.join(tmp, "data")
            logy_dir = os.path.join(tmp, "logy")
            vystupy_dir = os.path.join(tmp, "vystupy")
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"
            env["PLANOVANI_DATA_DIR"] = data_dir
            env["PLANOVANI_LOGY_DIR"] = logy_dir
            env["PLANOVANI_VYSTUPY_DIR"] = vystupy_dir
            proces = subprocess.Popen(
                [sys.executable, os.path.join(CESTA_PROJEKTU, "main.py")],
                cwd=CESTA_PROJEKTU, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", bufsize=1, env=env,
            )
            radky = []
            podminka = threading.Condition()

            def ctej():
                for radek in proces.stdout:
                    with podminka:
                        radky.append(radek.rstrip("\n"))
                        podminka.notify_all()
                with podminka:
                    radky.append(None)
                    podminka.notify_all()

            vlakno = threading.Thread(target=ctej, daemon=True)
            vlakno.start()

            def posli(*texty, pauza=0.05):
                for text in texty:
                    proces.stdin.write(str(text) + "\n")
                    proces.stdin.flush()
                    time.sleep(pauza)

            def cekej(text, od=0, timeout=20):
                konec = time.monotonic() + timeout
                with podminka:
                    while time.monotonic() < konec:
                        for i in range(od, len(radky)):
                            if radky[i] is None:
                                return None
                            if text in radky[i]:
                                return i
                        podminka.wait(0.1)
                return None

            try:
                self.assertIsNotNone(cekej("HLAVNÍ MENU", timeout=10))
                self.assertEqual(os.listdir(data_dir), [])  # žádná předvyplněná data

                # Přidání dvou lékařů (dostupnost hned neřešíme).
                od = len(radky)
                posli("L", "P", "Adam", "Novák", "@adam.novak", "chirurgie", "n")
                posli("P", "Barbora", "Svobodová", "777 123 456", "", "n")
                posli("Z")
                self.assertIsNotNone(cekej("HLAVNÍ MENU", od=od, timeout=10))
                self.assertTrue(os.path.isfile(os.path.join(data_dir, "projekt.json")))

                # Nový rozpis: vlastní období 5. 1. 2026, 2 dny, všichni, potvrdit, první řešení.
                od = len(radky)
                posli("R", "N", "4", "2026-01-05", "2", "", "", "1")
                i = cekej("Uložen jako rozpis č. 1", od=od, timeout=40)
                self.assertIsNotNone(i, "Rozpis se nevygeneroval")
                self.assertIn("Stav: v pořádku", "\n".join(radky[od:i + 5]))
                self.assertIsNotNone(cekej("ROZPISY", od=od, timeout=10))

                # Zobrazení
                od = len(radky)
                posli("V", "1")
                self.assertIsNotNone(cekej("Stav: v pořádku – všechna pravidla jsou splněna.", od=od, timeout=10))
                self.assertIsNotNone(cekej("ROZPISY", od=od, timeout=10))

                # Export (neotvírat prohlížeč)
                od = len(radky)
                posli("E", "1", "n")
                self.assertIsNotNone(cekej("Export rozpisu č. 1 uložen do složky", od=od, timeout=15))
                export_dir = os.path.join(vystupy_dir, "rozpis-1")
                self.assertTrue(os.path.isfile(os.path.join(export_dir, "prehled.html")))
                self.assertTrue(os.path.isfile(os.path.join(export_dir, "rozpis.csv")))
                self.assertEqual(len(os.listdir(os.path.join(export_dir, "kalendar"))), 2)
                with open(os.path.join(export_dir, "prehled.html"), encoding="utf-8") as f:
                    html_text = f.read()
                self.assertIn("Vytisknout / uložit jako PDF", html_text)
                self.assertIn("@adam.novak", html_text)
                self.assertIsNotNone(cekej("ROZPISY", od=od, timeout=10))

                # Konec
                od = len(radky)
                posli("Z", "K")
                proces.wait(timeout=10)
                self.assertEqual(proces.returncode, 0)
                self.assertIsNotNone(cekej("Aplikace ukončena", od=od, timeout=5))
                # Výstup nesmí obsahovat neodchycenou chybu.
                vystup = "\n".join(r for r in radky if r is not None)
                self.assertNotIn("Traceback", vystup)
                self.assertNotIn("CHYBA", vystup)
            finally:
                if proces.poll() is None:
                    proces.kill()
                try:
                    proces.stdin.close()
                except OSError:
                    pass
                vlakno.join(timeout=2)
                try:
                    proces.stdout.close()
                except OSError:
                    pass


if __name__ == "__main__":
    unittest.main()
