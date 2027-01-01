"""Testy příkazů konzolového rozhraní a nastavení.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from test.pomocne import CESTA_PROJEKTU, cesta_data
from src.aplikace import zpracuj_prikaz, NAPOVEDA
from src.ridici import Ridici


class TestAplikace(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ridici = Ridici(
            logy_dir=os.path.join(self.tmp.name, "logy"),
            vystupy_dir=os.path.join(self.tmp.name, "vystupy"),
            tisk=lambda text: None,
        )

    def tearDown(self):
        self.ridici.shutdown()
        self.tmp.cleanup()

    def prikaz(self, text):
        return zpracuj_prikaz(self.ridici, text)

    def test_prazdny_prikaz(self):
        self.assertEqual(self.prikaz("   "), ("", False))

    def test_data_vypise_konfigurace(self):
        odpoved, ukoncit = self.prikaz("data")
        self.assertFalse(ukoncit)
        self.assertIn("VO1.txt", odpoved)
        self.assertIn("VU3.txt", odpoved)
        self.assertIn("O4V.txt", odpoved)

    def test_nacti_bez_cesty_a_bez_pripony(self):
        for prikaz in ("nacti VO1", "nacti VO1.txt", "nacti data/VO1.txt"):
            with self.subTest(prikaz=prikaz):
                odpoved, _ = self.prikaz(prikaz)
                self.assertIn("Načtena konfigurace", odpoved)
                self.assertIn("Lékaři (2)", odpoved)
                self.assertEqual(self.ridici.stav, "PRIPRAVENO")

    def test_nacti_neexistujici_a_chybna(self):
        odpoved, _ = self.prikaz("nacti neexistuje.txt")
        self.assertIn("CHYBA", odpoved)
        odpoved, _ = self.prikaz("nacti data/chyba_ukazka.txt")
        self.assertIn("CHYBA v konfiguraci", odpoved)
        self.assertIn("řádek 13", odpoved)
        self.assertEqual(self.ridici.stav, "BEZ_KONFIGURACE")

    def test_start_bez_konfigurace(self):
        odpoved, _ = self.prikaz("start")
        self.assertIn("Není načtená žádná konfigurace", odpoved)

    def test_nastaveni_rezimu_procesu_a_ulozeni(self):
        self.prikaz("nacti VO1")
        odpoved, _ = self.prikaz("rezim LIMIT 25")
        self.assertIn("LIMIT 25", odpoved)
        self.assertEqual(self.ridici.nastaveni.rezim, "LIMIT")
        self.assertEqual(self.ridici.nastaveni.limit, 25)
        odpoved, _ = self.prikaz("rezim TIMEOUT 1,5")
        self.assertIn("TIMEOUT 1,5 s", odpoved)
        self.assertAlmostEqual(self.ridici.nastaveni.timeout, 1.5)
        odpoved, _ = self.prikaz("rezim BEZ")
        self.assertIn("BEZ OMEZENÍ", odpoved)
        odpoved, _ = self.prikaz("procesy 3")
        self.assertIn("3", odpoved)
        self.assertEqual(self.ridici.nastaveni.procesy, 3)
        odpoved, _ = self.prikaz("max_ulozit 50")
        self.assertIn("50", odpoved)
        self.assertEqual(self.ridici.nastaveni.max_ulozit, 50)
        odpoved, _ = self.prikaz("max_ulozit vsechny")
        self.assertIsNone(self.ridici.nastaveni.max_ulozit)
        odpoved, _ = self.prikaz("nastaveni")
        self.assertIn("Připravené nastavení", odpoved)
        self.assertIn("Počet procesů: 3", odpoved)

    def test_chybna_nastaveni(self):
        self.prikaz("nacti VO1")
        for prikaz in ("rezim", "rezim NECO", "rezim LIMIT 0", "rezim TIMEOUT -5",
                       "procesy 0", "procesy 129", "procesy abc", "procesy",
                       "max_ulozit -1", "max_ulozit nic", "max_ulozit"):
            with self.subTest(prikaz=prikaz):
                odpoved, _ = self.prikaz(prikaz)
                self.assertIn("CHYBA", odpoved)

    def test_nacti_prepise_nastaveni_ze_souboru(self):
        self.prikaz("nacti VO1")
        self.prikaz("procesy 7")
        self.prikaz("rezim LIMIT 5")
        self.prikaz("nacti VU3")
        self.assertEqual(self.ridici.nastaveni.rezim, "LIMIT")
        self.assertEqual(self.ridici.nastaveni.limit, 10)
        self.assertEqual(self.ridici.nastaveni.procesy, 4)

    def test_napoveda_a_neznany_prikaz(self):
        odpoved, _ = self.prikaz("napoveda")
        self.assertIn("nacti", odpoved)
        self.assertIn("pauza", odpoved)
        self.assertIn("TIMEOUT", odpoved)
        odpoved, _ = self.prikaz("neexistuje")
        self.assertIn("Neznámý příkaz", odpoved)
        self.assertEqual(NAPOVEDA, self.prikaz("pomoc")[0])

    def test_vypis_bez_behu(self):
        odpoved, _ = self.prikaz("vypis")
        self.assertIn("žádný výpočet", odpoved.lower())
        odpoved, _ = self.prikaz("uloz")
        self.assertIn("Není co uložit", odpoved)
        odpoved, _ = self.prikaz("kalendar")
        self.assertIn("Není co exportovat", odpoved)

    def test_konec(self):
        odpoved, ukoncit = self.prikaz("konec")
        self.assertTrue(ukoncit)
        self.assertIn("ukončena", odpoved)

    def test_dostupne_konfigurace(self):
        soubory = self.ridici.dostupne_konfigurace()
        jmena = [os.path.basename(s) for s in soubory]
        self.assertIn("VO1.txt", jmena)
        self.assertEqual(jmena, sorted(jmena))

    def test_prime_spusteni_aplikace_z_jineho_adresare(self):
        # Simuluje spuštění src/aplikace.py přímo z PyCharmu (jiná pracovní složka).
        # Ověřuje i fungování pracovních procesů (spawn) při přímém spuštění.
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        with tempfile.TemporaryDirectory() as tmp:
            proces = subprocess.Popen(
                [sys.executable, os.path.join(CESTA_PROJEKTU, "src", "aplikace.py")],
                cwd=tmp, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", bufsize=1, env=env,
            )
            radky = []
            hotovo = threading.Event()

            def ctej():
                for radek in proces.stdout:
                    radky.append(radek.rstrip("\n"))
                    if "HOTOVO" in radek:
                        hotovo.set()

            vlakno = threading.Thread(target=ctej, daemon=True)
            vlakno.start()
            try:
                time.sleep(0.5)
                proces.stdin.write("data\n")
                proces.stdin.write("nacti VO1\n")
                proces.stdin.flush()
                time.sleep(0.5)
                proces.stdin.write("start\n")
                proces.stdin.flush()
                self.assertTrue(hotovo.wait(15), "Aplikace nedokončila výpočet VO1.")
                proces.stdin.write("konec\n")
                proces.stdin.flush()
                proces.wait(timeout=10)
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
            vystup = "\n".join(radky)
            self.assertEqual(proces.returncode, 0, vystup)
            self.assertIn("Dostupné konfigurace", vystup)
            self.assertIn("Načtena konfigurace", vystup)
            self.assertIn("Nalezeno celkem: 4 řešení", vystup)
            self.assertNotIn("CHYBA", vystup)


if __name__ == "__main__":
    unittest.main()
