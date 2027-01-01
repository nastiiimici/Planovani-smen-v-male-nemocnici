"""Testy detailní kontroly rozpisu a diagnostiky chybějících směn."""

import unittest

from test.pomocne import nacti_ze_textu
from src.konfigurace import DENNI, NOCNI
from src.kontrola import zkontroluj_tymy, diagnostika_pokryti
from src.hledac import priprav_kandidaty

ZAKLAD = """obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo po_noci_zadna_denni
"""


class TestKontrola(unittest.TestCase):

    def chyby(self, konfigurace, tymy):
        return "\n".join(zkontroluj_tymy(konfigurace, tymy))

    def test_platny_a_neplatny_rozpis(self):
        k = nacti_ze_textu(ZAKLAD)
        self.assertEqual(zkontroluj_tymy(k, ((1,), (0,), (1,), (0,))), [])
        chyby = self.chyby(k, ((1,), (0,), (0,), (1,)))
        self.assertIn("Po noční službě", chyby)
        self.assertIn("nemůže", chyby)  # Adam v den 2 denní po noční
        # Obsazení po dnech: den 1 Barbora denní + Adam noční; den 2 Adam denní po noční += porušení.

    def test_chybejici_a_prebyvajici_lekar(self):
        k = nacti_ze_textu(ZAKLAD)
        chyby = self.chyby(k, ((), (0,), (1,), (0,)))
        self.assertIn("chybí 1 lékař", chyby)
        chyby = self.chyby(k, ((1, 0), (0,), (1,), (0,)))
        self.assertIn("příliš mnoho lékařů", chyby)
        # Max. 1 služba na den je také porušeno (Barbora i Adam toho dne).
        self.assertIn("maximum na den je 1", chyby)

    def test_duplicitni_a_neplatny_index(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
""")
        chyby = self.chyby(k, ((0, 0), ()))
        self.assertIn("vícekrát", chyby)
        chyby = self.chyby(k, ((0, 99), ()))
        self.assertIn("neplatný lékař", chyby)

    def test_max_denne(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
""")
        chyby = self.chyby(k, ((0,), (0,)))
        self.assertIn("má 2 služby", chyby)
        self.assertIn("maximum na den je 1", chyby)
        self.assertEqual(zkontroluj_tymy(k, ((0,), (1,))), [])

    def test_zakaz_dne(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo zakaz Adam pondeli
""")
        chyby = self.chyby(k, ((0,), (), (1,), ()))
        self.assertIn("Adam na tuto směnu nemůže", chyby)
        chyby = self.chyby(k, ((1,), (), (0,), ()))
        self.assertNotIn("nemůže", chyby)

    def test_kvalifikace(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
lekar Cyril
kvalifikace Adam chirurgie
pokryti DENNI vse 2
pokryti NOCNI vse 0
pozadavek DENNI vse chirurgie min 1
""")
        chyby = self.chyby(k, ((1, 2), ()))
        self.assertIn("chybí lékař s kvalifikací 'chirurgie'", chyby)
        self.assertEqual(zkontroluj_tymy(k, ((0, 1), ())), [])

    def test_dvojice_a_spolecnik(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
lekar David
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora nesmi_spolu
""")
        self.assertIn("nesmějí být na stejné směně", self.chyby(k, ((0, 1), ())))
        k2 = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora spolu_jen vikend
""")
        self.assertIn("mohou být spolu jen", self.chyby(k2, ((0, 1), ())))
        k3 = nacti_ze_textu("""obdobi 2026-01-10 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora spolu_jen vikend
""")
        self.assertEqual(zkontroluj_tymy(k3, ((0, 1), ())), [])
        k4 = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar David
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
spolecnik David Adam
""")
        self.assertIn("David smí být na směně jen s někým z: Adam", self.chyby(k4, ((1, 2), ())))
        self.assertEqual(zkontroluj_tymy(k4, ((0, 1), ())), [])

    def test_pocty_celkem_a_tyden(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo pocet Adam min 2 celkem vse
""")
        self.assertIn("musí mít alespoň 2", self.chyby(k, ((1,), (), (1,), ())))
        self.assertEqual(zkontroluj_tymy(k, ((0,), (), (0,), ())), [])
        k2 = nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo pocet Adam max 1 tyden vse
""")
        self.assertIn("maximum je 1", self.chyby(k2, ((0,), (), (0,), ())))
        self.assertEqual(zkontroluj_tymy(k2, ((0,), (), (1,), ())), [])
        k3 = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo pocet Adam max 0 celkem NOCNI
""")
        self.assertIn("max", self.chyby(k3, ((1,), (0,))).lower())
        self.assertEqual(zkontroluj_tymy(k3, ((0,), (1,))), [])

    def test_serie(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 3
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo serie Adam max_dni 2
""")
        self.assertEqual(zkontroluj_tymy(k, ((0,), (), (0,), (), (1,), ())), [])
        chyby = self.chyby(k, ((0,), (), (0,), (), (0,), ()))
        self.assertIn("3 dní po sobě", chyby)
        k2 = nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 0
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo serie Adam max_noci 1
""")
        self.assertIn("2 nocí po sobě", self.chyby(k2, ((), (0,), (), (0,))))
        self.assertEqual(zkontroluj_tymy(k2, ((), (0,), (), (1,))), [])

    def test_diagnostika_kvalifikace(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
kvalifikace Adam chirurgie
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo zakaz Adam vse
pozadavek DENNI vse chirurgie min 1
""")
        priprav_kandidaty(k)
        problemy = diagnostika_pokryti(k)
        text = "\n".join(problemy)
        self.assertIn("chybí kvalifikace 'chirurgie'", text)
        self.assertIn("Barbora", text)

    def test_diagnostika_vikend_bez_operatoru(self):
        k = nacti_ze_textu("""obdobi 2026-01-10 1
lekar Adam
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
""")
        priprav_kandidaty(k)
        problemy = diagnostika_pokryti(k)
        text = "\n".join(problemy)
        self.assertIn("sobota", text)
        self.assertIn("chybí", text)


if __name__ == "__main__":
    unittest.main()
