"""Integrační testy: skutečné pracovní procesy, režimy, ovládání, logy a exporty.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import os
import tempfile
import time
import unittest

from test.pomocne import (
    CESTA_PROJEKTU, cekej_do_konce, cekej_na_podminku, nacti_data,
    vsechny_validni, cesta_data,
)
from src.hledac import zkontroluj_rozpis
from src.logovani import najdi_nedokoncene_behy
from src.ridici import Ridici

VELKA_KONFIGURACE = """# Velká úloha pro testování ovládání
obdobi 2026-01-05 7
lekar Adam
lekar Barbora
lekar Cyril
lekar David
lekar Eva
lekar Filip
pokryti DENNI vse 2
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo po_noci_zadna_denni
rezim {rezim}
procesy {procesy}
max_ulozit {max_ulozit}
"""


class TestParalelne(unittest.TestCase):

    def vytvor_ridici(self, tmp):
        vystup = []
        r = Ridici(
            logy_dir=os.path.join(tmp, "logy"),
            vystupy_dir=os.path.join(tmp, "vystupy"),
            tisk=vystup.append,
        )
        r._test_vystup = vystup
        return r

    def zapis_konfiguraci(self, tmp, nazev, text):
        cesta = os.path.join(tmp, nazev)
        with open(cesta, "w", encoding="utf-8") as f:
            f.write(text)
        return cesta

    def test_vo1_paralelne(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.vytvor_ridici(tmp)
            try:
                r.nacti(cesta_data("VO1.txt"))
                self.assertEqual(r.stav, "PRIPRAVENO")
                self.assertIn("Spuštěn výpočet", r.start())
                self.assertTrue(cekej_do_konce(r, 30))
                self.assertEqual(r.stav, "HOTOVO")
                self.assertEqual(r.beh.duvod, "HOTOVO")
                self.assertEqual(r.beh.nalezeno_celkem, 4)
                self.assertEqual(len(r.beh.ulozene), 4)
                self.assertEqual(len(set(x[0] for x in r.beh.ulozene)), 4)
                self.assertTrue(vsechny_validni(r.konfigurace, r.beh.ulozene))
                self.assertIn("HOTOVO", r._test_vystup[-1])
            finally:
                r.shutdown()

    def test_r5x_bez_reseni(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.vytvor_ridici(tmp)
            try:
                r.nacti(cesta_data("R5X.txt"))
                vystup = r.start()
                self.assertIn("Žádné přípustné řešení", vystup)
                self.assertIn("pátek", vystup)
                self.assertEqual(r.stav, "HOTOVO")
                self.assertEqual(r.beh.duvod, "BEZ_RESENI")
                self.assertEqual(r.beh.nalezeno_celkem, 0)
                self.assertEqual(r.beh.ulozene, [])
                self.assertEqual(r.beh.pidy, {})  # žádné procesy nebyly potřeba
            finally:
                r.shutdown()

    def test_vu3_limit_10(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.vytvor_ridici(tmp)
            try:
                r.nacti(cesta_data("VU3.txt"))
                r.start()
                self.assertTrue(cekej_do_konce(r, 30))
                self.assertEqual(r.beh.duvod, "LIMIT")
                self.assertEqual(r.beh.nalezeno_celkem, 10)
                self.assertEqual(len(r.beh.ulozene), 10)
                self.assertEqual(len(set(x[0] for x in r.beh.ulozene)), 10)
                self.assertTrue(vsechny_validni(r.konfigurace, r.beh.ulozene))
            finally:
                r.shutdown()

    def test_limit_vetsi_nez_pocet_reseni(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(cesta_data("VO1.txt"), encoding="utf-8") as f:
                text = f.read().replace("rezim BEZ", "rezim LIMIT 10")
            cesta = self.zapis_konfiguraci(tmp, "vo1_limit.txt", text)
            r = self.vytvor_ridici(tmp)
            try:
                r.nacti(cesta)
                r.start()
                self.assertTrue(cekej_do_konce(r, 30))
                self.assertEqual(r.beh.duvod, "HOTOVO")
                self.assertEqual(r.beh.nalezeno_celkem, 4)
                self.assertEqual(len(r.beh.ulozene), 4)
                self.assertEqual(r.beh.nastaveni.rezim, "LIMIT")
                self.assertEqual(r.beh.nastaveni.limit, 10)
            finally:
                r.shutdown()

    def test_o4v_limit_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.vytvor_ridici(tmp)
            try:
                r.nacti(cesta_data("O4V.txt"))
                r.start()
                self.assertTrue(cekej_do_konce(r, 30))
                self.assertEqual(r.beh.duvod, "LIMIT")
                self.assertEqual(r.beh.nalezeno_celkem, 1)
                self.assertEqual(len(r.beh.ulozene), 1)
                self.assertTrue(zkontroluj_rozpis(r.konfigurace, r.beh.ulozene[0][0]))
            finally:
                r.shutdown()

    def test_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            cesta = self.zapis_konfiguraci(
                tmp, "velka_timeout.txt",
                VELKA_KONFIGURACE.format(rezim="TIMEOUT 0.4", procesy=2, max_ulozit=10),
            )
            r = self.vytvor_ridici(tmp)
            try:
                r.nacti(cesta)
                r.start()
                self.assertTrue(cekej_do_konce(r, 15))
                self.assertEqual(r.beh.duvod, "TIMEOUT")
                self.assertGreaterEqual(r.beh.cas, 0.35)
                self.assertLess(r.beh.cas, 8.0)
                self.assertGreater(r.beh.nalezeno_celkem, 0)
                self.assertLessEqual(len(r.beh.ulozene), 10)
                self.assertTrue(vsechny_validni(r.konfigurace, r.beh.ulozene))
                self.assertIn("Vypršel časový limit", r._test_vystup[-1])
            finally:
                r.shutdown()

    def test_pauza_pokracuj_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            cesta = self.zapis_konfiguraci(
                tmp, "velka.txt",
                VELKA_KONFIGURACE.format(rezim="BEZ", procesy=2, max_ulozit=10),
            )
            r = self.vytvor_ridici(tmp)
            procesy_prvniho = []
            try:
                r.nacti(cesta)
                r.start()
                self.assertTrue(cekej_na_podminku(r, lambda rr: rr.beh.nalezeno_celkem >= 500, 10))
                self.assertIn("pozastaven", r.pauza())
                self.assertEqual(r.stav, "PAUZA")
                # Počkáme, až dorazí případné již odeslané dávky, a pak ověříme, že se počet nemění.
                time.sleep(0.2)
                posledni = -1
                stabilni_od = time.monotonic()
                while time.monotonic() - stabilni_od < 0.5:
                    r.zkontroluj_beh()
                    if r.beh.nalezeno_celkem != posledni:
                        posledni = r.beh.nalezeno_celkem
                        stabilni_od = time.monotonic()
                    time.sleep(0.02)
                n1 = r.beh.nalezeno_celkem
                time.sleep(0.4)
                r.zkontroluj_beh()
                n2 = r.beh.nalezeno_celkem
                self.assertEqual(n1, n2, "Během pauzy nesmí přibývat řešení.")
                text_stavu = r.stav_text()
                self.assertIn("POZASTAVENO", text_stavu)
                self.assertIn("pauza", text_stavu)
                self.assertIn("pokračuje", r.pokracuj())
                self.assertTrue(cekej_na_podminku(r, lambda rr: rr.beh.nalezeno_celkem > n2 + 100, 10))
                procesy_prvniho = list(r.beh.procesy)
                stary_run = r.beh.run_id
                vystup = r.restart()
                self.assertIn("Restartuji", vystup)
                self.assertEqual(r.stav, "BEZI")
                self.assertNotEqual(r.beh.run_id, stary_run)
                time.sleep(0.2)
                self.assertTrue(all(not p.is_alive() for p in procesy_prvniho))
                procesy_druheho = list(r.beh.procesy)
                r.shutdown()
                self.assertTrue(all(not p.is_alive() for p in procesy_druheho))
            finally:
                r.shutdown()

    def test_nacti_behem_behu(self):
        with tempfile.TemporaryDirectory() as tmp:
            cesta = self.zapis_konfiguraci(
                tmp, "velka.txt",
                VELKA_KONFIGURACE.format(rezim="BEZ", procesy=2, max_ulozit=10),
            )
            chybna = self.zapis_konfiguraci(tmp, "chybna.txt", "obdobi 2026-01-05 2\nlekar Adam\n")
            r = self.vytvor_ridici(tmp)
            try:
                r.nacti(cesta)
                r.start()
                self.assertTrue(cekej_na_podminku(r, lambda rr: rr.beh.nalezeno_celkem > 100, 10))
                procesy = list(r.beh.procesy)
                # Neplatná konfigurace nesmí zastavit běžící výpočet.
                odpoved = r.nacti(chybna)
                self.assertIn("CHYBA", odpoved)
                self.assertEqual(r.stav, "BEZI")
                self.assertTrue(all(p.is_alive() for p in procesy))
                # Platná konfigurace starý výpočet zastaví a čeká na start.
                odpoved = r.nacti(cesta_data("VO1.txt"))
                self.assertIn("Načtena konfigurace", odpoved)
                self.assertIn("zastaven", odpoved)
                self.assertEqual(r.stav, "PRIPRAVENO")
                self.assertTrue(all(not p.is_alive() for p in procesy))
                r.start()
                self.assertTrue(cekej_do_konce(r, 30))
                self.assertEqual(r.beh.nalezeno_celkem, 4)
            finally:
                r.shutdown()

    def test_vt2_vsechny_reseni_presny_pocet(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.vytvor_ridici(tmp)
            try:
                r.nacti(cesta_data("VT2.txt"))
                r.start()
                self.assertTrue(cekej_do_konce(r, 120))
                self.assertEqual(r.beh.duvod, "HOTOVO")
                self.assertEqual(r.beh.nalezeno_celkem, 4066278)
                self.assertEqual(len(r.beh.ulozene), 100)
                self.assertEqual(len(set(x[0] for x in r.beh.ulozene)), 100)
                self.assertTrue(vsechny_validni(r.konfigurace, r.beh.ulozene))
            finally:
                r.shutdown()

    def test_logy_a_exporty(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.vytvor_ridici(tmp)
            try:
                r.nacti(cesta_data("VO1.txt"))
                r.start()
                self.assertTrue(cekej_do_konce(r, 30))
                # Logy
                log_dir = r.beh.log_dir
                with open(os.path.join(log_dir, "hlavni.log"), encoding="utf-8") as f:
                    hlavni = f.read()
                self.assertIn("| START |", hlavni)
                self.assertIn("| SPUSTENI |", hlavni)
                self.assertIn("| KONEC |", hlavni)
                self.assertIn("HOTOVO", hlavni)
                for i in (1, 2):
                    cesta = os.path.join(log_dir, "pracovnik-%d.log" % i)
                    self.assertTrue(os.path.isfile(cesta))
                    with open(cesta, encoding="utf-8") as f:
                        obsah = f.read()
                    self.assertIn("| START |", obsah)
                    self.assertIn("| KONEC |", obsah)
                self.assertEqual(najdi_nedokoncene_behy(os.path.join(tmp, "logy")), [])
                # Simulace nedokončeného běhu (bez řádku KONEC).
                falesny = os.path.join(tmp, "logy", "beh-nedokonceny")
                os.makedirs(falesny)
                with open(os.path.join(falesny, "hlavni.log"), "w", encoding="utf-8") as f:
                    f.write("2026-01-01 10:00:00.000 | PID 1 | MainProcess | MainThread | START | x\n")
                nedokoncene = najdi_nedokoncene_behy(os.path.join(tmp, "logy"))
                self.assertEqual(len(nedokoncene), 1)
                self.assertEqual(nedokoncene[0][0], "beh-nedokonceny")
                # Výpis, uložení a kalendář
                self.assertIn("Rozpis č. 1", r.prikaz_vypis("1"))
                self.assertIn("Celkem uloženo 4", r.prikaz_vypis("vse"))
                self.assertIn("CHYBA", r.prikaz_vypis("99"))
                adresa = os.path.join(tmp, "export")
                vystup = r.prikaz_uloz(adresa)
                self.assertIn("HTML přehled", vystup)
                self.assertTrue(os.path.isfile(os.path.join(adresa, "prehled.html")))
                self.assertTrue(os.path.isfile(os.path.join(adresa, "rozpisy.csv")))
                self.assertEqual(len(os.listdir(os.path.join(adresa, "kalendar"))), 2)
                adresa_kal = os.path.join(tmp, "kal")
                vystup = r.prikaz_kalendar(["kalendar", "1", adresa_kal])
                self.assertIn("Vytvořeno 2 souborů", vystup)
                self.assertTrue(os.path.isfile(os.path.join(adresa_kal, "Adam.ics")))
                self.assertIn("Logy běhu", r.prikaz_log())
            finally:
                r.shutdown()


if __name__ == "__main__":
    unittest.main()
