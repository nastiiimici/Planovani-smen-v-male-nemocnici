"""Testy načítání a kontroly konfigurace.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import unittest

from test.pomocne import nacti_data, nacti_ze_textu, cesta_data
from src.konfigurace import (
    ChybaKonfigurace, nacti_konfiguraci, nacti_vyraz_dnu, parsuj_rezim, bez_diakritiky
)

ZAKLAD = """obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
"""


class TestKonfigurace(unittest.TestCase):

    def test_vsechny_vzorove_konfigurace_se_nactnou(self):
        for nazev, pocet_lek, pocet_dni in [
            ("VO1.txt", 2, 2), ("VT2.txt", 5, 7), ("VU3.txt", 8, 7),
            ("O4V.txt", 10, 28), ("R5X.txt", 6, 7), ("UKAZKA.txt", 6, 7),
        ]:
            k = nacti_data(nazev)
            self.assertEqual(len(k.lekari), pocet_lek, nazev)
            self.assertEqual(k.pocet_dni, pocet_dni, nazev)
            self.assertEqual(len(k.kandidati), 2 * pocet_dni, nazev)
            # Každá sestava musí být setříděná a bez duplicit.
            for tymy in k.kandidati:
                for tym in tymy:
                    self.assertEqual(list(tym), sorted(tym))
                    self.assertEqual(len(set(tym)), len(tym))

    def test_vzorova_nastaveni(self):
        self.assertEqual(nacti_data("VU3.txt").nastaveni["rezim"], ("LIMIT", 10))
        self.assertEqual(nacti_data("VU3.txt").nastaveni["procesy"], 4)
        self.assertEqual(nacti_data("O4V.txt").nastaveni["rezim"], ("LIMIT", 1))
        self.assertEqual(nacti_data("UKAZKA.txt").nastaveni["max_ulozit"], 200)
        self.assertEqual(nacti_data("VO1.txt").nastaveni["max_ulozit"], None)

    def test_chybna_ukazka_hlasi_radek(self):
        with self.assertRaises(ChybaKonfigurace) as kontext:
            nacti_konfiguraci(cesta_data("chyba_ukazka.txt"))
        text = str(kontext.exception)
        self.assertIn("řádek 13", text)
        self.assertIn("Petr", text)

    def test_neznamy_soubor(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_konfiguraci("data/neexistuje.txt")

    def test_komentare_a_prazdne_radky(self):
        k = nacti_ze_textu("# komentar\n\n" + ZAKLAD + "\n   # dalsi komentar\n")
        self.assertEqual(k.lekari, ["Adam", "Barbora"])
        self.assertEqual(k.pocet_dni, 2)

    def test_pozadavek_muze_byt_pred_kvalifikaci(self):
        text = """obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pozadavek DENNI vse chirurgie min 1
kvalifikace Adam chirurgie
"""
        k = nacti_ze_textu(text)
        self.assertIn("chirurgie", k.kvalifikace[0])
        self.assertEqual(k.kandidati[0], [(0,)])

    def test_poradi_radku_lekari_mohou_byt_az_na_konci(self):
        text = """obdobi 2026-01-05 1
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo zakaz Adam pondeli
lekar Adam
lekar Barbora
"""
        k = nacti_ze_textu(text)
        self.assertEqual(k.lekari, ["Adam", "Barbora"])
        self.assertEqual(k.pravidla[0].typ, "zakaz")

    def test_chybejici_obdobi(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_ze_textu("lekar Adam\n")

    def test_chybejici_lekar(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_ze_textu("obdobi 2026-01-05 1\n")

    def test_neznamy_prikaz(self):
        with self.assertRaises(ChybaKonfigurace) as k:
            nacti_ze_textu(ZAKLAD + "blbost 1\n")
        self.assertIn("Neznámý příkaz", str(k.exception))

    def test_duplicitni_lekar(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_ze_textu(ZAKLAD + "lekar Adam\n")

    def test_neznamy_lekar_v_pravidle(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_ze_textu(ZAKLAD + "pravidlo zakaz Petr pondeli\n")

    def test_duplicitni_obdobi(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_ze_textu(ZAKLAD + "obdobi 2026-01-05 2\n")

    def test_spatne_datum(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_ze_textu(ZAKLAD.replace("2026-01-05", "05.01.2026"))

    def test_spatny_pocet_dni(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_ze_textu(ZAKLAD.replace("2026-01-05 2", "2026-01-05 0"))

    def test_chybejici_pokryti(self):
        with self.assertRaises(ChybaKonfigurace) as k:
            nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
pokryti DENNI vse 1
""")
        self.assertIn("NOCNI", str(k.exception))

    def test_prekryvajici_se_pokryti(self):
        with self.assertRaises(ChybaKonfigurace) as k:
            nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
pokryti DENNI vse 1
pokryti DENNI pondeli 1
pokryti NOCNI vse 1
""")
        self.assertIn("překrývá", str(k.exception))

    def test_prilis_mnoho_lekaru_na_smene(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
pokryti DENNI vse 2
pokryti NOCNI vse 0
""")

    def test_spatna_smena(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
pokryti ODPOLEDNI vse 1
pokryti NOCNI vse 1
""")

    def test_neznama_kvalifikace_v_pozadavku(self):
        with self.assertRaises(ChybaKonfigurace):
            nacti_ze_textu(ZAKLAD.replace("pravidlo max_denne 1", "pozadavek DENNI vse chirurgie min 1"))

    def test_spatna_pravidla(self):
        spatna = [
            "pravidlo max_denne 0",
            "pravidlo max_denne",
            "pravidlo po_noci_zadna_denni 1",
            "pravidlo zakaz Adam",
            "pravidlo jen_smena Adam ODPOLEDNI",
            "pravidlo zakaz_smena Adam NOCNI",
            "pravidlo pocet Adam min 2 tyden",
            "pravidlo pocet Adam vice 2 tyden vse",
            "pravidlo pocet Adam min 2 mesic vse",
            "pravidlo pocet Adam min 2 tyden odpoledni",
            "pravidlo serie Adam max_dni",
            "pravidlo serie Adam max_hodin 3",
            "dvojice Adam Barbora",
            "dvojice Adam Adam nesmi_spolu",
            "dvojice Adam Barbora spolu_jen",
            "spolecnik Adam Adam",
            "spolecnik Adam Barbora Barbora",
            "preference Adam ODPOLEDNI",
            "preference Petr DENNI",
            "pravidlo neexistuje 1",
        ]
        for radek in spatna:
            with self.subTest(radek=radek):
                with self.assertRaises(ChybaKonfigurace):
                    nacti_ze_textu(ZAKLAD + radek + "\n")

    def test_rezim_a_nastaveni(self):
        text = ZAKLAD + "rezim LIMIT 10\nprocesy 3\nmax_ulozit 50\n"
        k = nacti_ze_textu(text)
        self.assertEqual(k.nastaveni["rezim"], ("LIMIT", 10))
        self.assertEqual(k.nastaveni["procesy"], 3)
        self.assertEqual(k.nastaveni["max_ulozit"], 50)

    def test_spatna_nastaveni(self):
        for radek in [
            "rezim", "rezim NECO", "rezim BEZ 1", "rezim LIMIT 0", "rezim LIMIT x",
            "rezim TIMEOUT 0", "rezim TIMEOUT -1", "rezim TIMEOUT x",
            "procesy 0", "procesy 129", "procesy x",
            "max_ulozit -1", "max_ulozit x",
            "rezim BEZ\nrezim LIMIT 1",
        ]:
            with self.subTest(radek=radek):
                with self.assertRaises(ChybaKonfigurace):
                    nacti_ze_textu(ZAKLAD + radek + "\n")

    def test_parsuj_rezim(self):
        self.assertEqual(parsuj_rezim(["rezim", "BEZ"]), ("BEZ", None))
        self.assertEqual(parsuj_rezim(["rezim", "limit", "5"]), ("LIMIT", 5))
        self.assertEqual(parsuj_rezim(["rezim", "TIMEOUT", "1,5"]), ("TIMEOUT", 1.5))
        with self.assertRaises(ChybaKonfigurace):
            parsuj_rezim(["rezim", "TIMEOUT", "0"])

    def test_vyrazy_dnu(self):
        from datetime import date
        zacatek = date(2026, 1, 5)  # pondělí
        d = 28
        vikend = nacti_vyraz_dnu(["vikend"], zacatek, d)
        self.assertEqual(vikend, {5, 6, 12, 13, 19, 20, 26, 27})
        vsedni = nacti_vyraz_dnu(["vsedni"], zacatek, d)
        self.assertEqual(len(vsedni), 20)
        self.assertEqual(nacti_vyraz_dnu(["pondeli"], zacatek, d), {0, 7, 14, 21})
        self.assertEqual(nacti_vyraz_dnu(["pondeli", "krome", "posledni_pondeli_mesice"], zacatek, d), {0, 7, 14})
        self.assertEqual(nacti_vyraz_dnu(["posledni_pondeli_mesice"], zacatek, d), {21})
        self.assertEqual(nacti_vyraz_dnu(["posledni_patek_mesice"], zacatek, d), {25})
        self.assertEqual(nacti_vyraz_dnu(["dny:8-14"], zacatek, d), set(range(7, 14)))
        self.assertEqual(nacti_vyraz_dnu(["tyden:2"], zacatek, d), set(range(7, 14)))
        self.assertEqual(nacti_vyraz_dnu(["den:1"], zacatek, d), {0})
        self.assertEqual(nacti_vyraz_dnu(["vse"], zacatek, 3), {0, 1, 2})
        # Diakritika v názvech dnů a slovesech je povolená.
        self.assertEqual(nacti_vyraz_dnu(["pondělí"], zacatek, 7), {0})
        self.assertEqual(nacti_vyraz_dnu(["víkend"], zacatek, 7), {5, 6})
        self.assertEqual(nacti_vyraz_dnu(["vše", "kromě", "víkend"], zacatek, 7), {0, 1, 2, 3, 4})

    def test_spatne_vyrazy_dnu(self):
        from datetime import date
        zacatek = date(2026, 1, 5)
        for tokeny in [
            [], ["neexistuje"], ["den:0"], ["den:99"], ["dny:5-2"], ["dny:1-x"],
            ["tyden:0"], ["tyden:5"], ["krome", "pondeli"], ["pondeli", "krome"],
            ["pondeli", "krome", "den:1", "krome", "den:2"], ["posledni_foo_mesice"],
        ]:
            with self.subTest(tokeny=tokeny):
                with self.assertRaises(ChybaKonfigurace):
                    nacti_vyraz_dnu(tokeny, zacatek, 14)

    def test_bez_diakritiky(self):
        self.assertEqual(bez_diakritiky("Pondělí"), "pondeli")
        self.assertEqual(bez_diakritiky("VŠECHNY"), "vsechny")

    def test_popis_obsahuje_lekare_a_pravidla(self):
        k = nacti_data("VT2.txt")
        text = "\n".join(k.popis())
        self.assertIn("Adam", text)
        self.assertIn("pravidlo po_noci_zadna_denni", text)
        self.assertIn("05.01.2026", text)


if __name__ == "__main__":
    unittest.main()
