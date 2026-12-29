"""Testy hledače rozpisů, pravidel a rozdělení práce na úkoly.

Autorka: Anastasiia Liashenko, školní projekt 2026.
"""

import unittest

from test.pomocne import nacti_data, nacti_ze_textu
from src.hledac import (
    priprav_kandidaty, priprav_ukoly, najdi_vsechny, projdi_prefix,
    zkontroluj_rozpis, ohodnot_rozpis, duvod_bez_reseni,
)


class TestHledac(unittest.TestCase):

    def test_vo1_presny_pocet_4(self):
        k = nacti_data("VO1.txt")
        vysledky = najdi_vsechny(k)
        self.assertEqual(len(vysledky), 4)
        self.assertEqual(len(set(vysledky)), 4)
        for rozpis in vysledky:
            self.assertTrue(zkontroluj_rozpis(k, rozpis))

    def test_r5x_nema_reseni_okamzite(self):
        k = nacti_data("R5X.txt")
        ukoly, hotove, duvod = priprav_ukoly(k, cil_ukolu=8, max_expansi=4)
        self.assertEqual(ukoly, [])
        self.assertEqual(hotove, [])
        self.assertIn("pátek", duvod)
        self.assertIn("max_denne", duvod)
        self.assertEqual(najdi_vsechny(k), [])

    def test_vu3_limit_10(self):
        k = nacti_data("VU3.txt")
        vysledky = najdi_vsechny(k, limit=10)
        self.assertEqual(len(vysledky), 10)
        self.assertEqual(len(set(vysledky)), 10)
        for rozpis in vysledky:
            self.assertTrue(zkontroluj_rozpis(k, rozpis))

    def test_o4v_jeden_rozpis_splnuje_pravidla(self):
        k = nacti_data("O4V.txt")
        vysledky = najdi_vsechny(k, limit=1)
        self.assertEqual(len(vysledky), 1)
        rozpis = vysledky[0]
        self.assertTrue(zkontroluj_rozpis(k, rozpis))
        # Hana musí mít každý týden alespoň jednu denní službu.
        hana = k.index_lekari["Hana"]
        for w in range(4):
            denni = sum(1 for den in range(w * 7, w * 7 + 7) if hana in rozpis[2 * den])
            self.assertGreaterEqual(denni, 1, "týden %d" % (w + 1))
        # Adam nesmí mít službu během druhého týdne (dny 8-14).
        adam = k.index_lekari["Adam"]
        for index in range(14, 28):
            self.assertNotIn(adam, rozpis[index])

    def test_vt2_prvnich_pet_reseni(self):
        k = nacti_data("VT2.txt")
        vysledky = najdi_vsechny(k, limit=5)
        self.assertEqual(len(vysledky), 5)
        self.assertEqual(len(set(vysledky)), 5)
        for rozpis in vysledky:
            self.assertTrue(zkontroluj_rozpis(k, rozpis))

    def test_priprav_ukoly_jsou_disjunktni_a_pokryvaji_vse(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
lekar Cyril
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
""")
        vsechny = najdi_vsechny(k)
        self.assertEqual(len(vsechny), 36)  # 6 možností na den, 2 dny
        ukoly, hotove, duvod = priprav_ukoly(k, cil_ukolu=4, max_expansi=10)
        self.assertIsNone(duvod)
        self.assertGreaterEqual(len(ukoly) + len(hotove), 1)
        spojene = list(hotove)
        for prefix in ukoly:
            spojene.extend(najdi_vsechny(k, prefix=prefix))
        self.assertEqual(len(spojene), len(set(spojene)))
        self.assertEqual(set(spojene), set(vsechny))

    def test_zkontroluj_rozpis_po_noci(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo po_noci_zadna_denni
""")
        # Platné: den 1 Barbora/Adam, den 2 Barbora/Adam (Adam je vždy jen v noci).
        platny = ((1,), (0,), (1,), (0,))
        self.assertTrue(zkontroluj_rozpis(k, platny))
        # Neplatné: Adam noční den 1 a denní den 2.
        neplatny = ((1,), (0,), (0,), (1,))
        self.assertFalse(zkontroluj_rozpis(k, neplatny))
        # Po noční nesmí lékař následující den na denní; zůstávají 2 platné rozpisy.
        self.assertEqual(len(najdi_vsechny(k)), 2)

    def test_zkontroluj_rozpis_ruzne_pravidla(self):
        # Dvojice nesmi_spolu a pocet poli.
        k = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora nesmi_spolu
""")
        self.assertFalse(zkontroluj_rozpis(k, ((0, 1), ())))
        # Kvalifikace: alespon jeden chirurg.
        k2 = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
lekar Cyril
kvalifikace Adam chirurgie
pokryti DENNI vse 2
pokryti NOCNI vse 0
pozadavek DENNI vse chirurgie min 1
""")
        self.assertFalse(zkontroluj_rozpis(k2, ((1, 2), ())))
        self.assertTrue(zkontroluj_rozpis(k2, ((0, 1), ())))
        # Spolecnik: David jen s Adamem nebo Gabrielou.
        k3 = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar David
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
spolecnik David Adam
""")
        self.assertFalse(zkontroluj_rozpis(k3, ((1, 2), ())))
        self.assertTrue(zkontroluj_rozpis(k3, ((0, 1), ())))
        # Spolu jen o vikendu.
        k4 = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora spolu_jen vikend
""")
        self.assertFalse(zkontroluj_rozpis(k4, ((0, 1), ())))
        k5 = nacti_ze_textu(k4_text_sobota())
        self.assertTrue(zkontroluj_rozpis(k5, ((0, 1), ())))

    def test_zkontroluj_rozpis_pocty_a_serie(self):
        # Min/Max počty za období.
        k = nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo pocet Adam min 2 celkem vse
""")
        self.assertTrue(zkontroluj_rozpis(k, ((0,), (), (0,), ())))
        self.assertFalse(zkontroluj_rozpis(k, ((0,), (), (1,), ())))
        self.assertFalse(zkontroluj_rozpis(k, ((1,), (), (1,), ())))
        # Max počty.
        k2 = nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo pocet Adam max 1 tyden vse
""")
        self.assertFalse(zkontroluj_rozpis(k2, ((0,), (), (0,), ())))
        self.assertTrue(zkontroluj_rozpis(k2, ((0,), (), (1,), ())))
        # Série dnů po sobě.
        k3 = nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo serie Adam max_dni 1
""")
        self.assertFalse(zkontroluj_rozpis(k3, ((0,), (), (0,), ())))
        self.assertTrue(zkontroluj_rozpis(k3, ((0,), (), (1,), ())))
        # Série nocí po sobě.
        k4 = nacti_ze_textu("""obdobi 2026-01-05 2
lekar Adam
lekar Barbora
pokryti DENNI vse 0
pokryti NOCNI vse 1
pravidlo max_denne 1
pravidlo serie Adam max_noci 1
""")
        self.assertFalse(zkontroluj_rozpis(k4, ((), (0,), (), (0,))))
        self.assertTrue(zkontroluj_rozpis(k4, ((), (0,), (), (1,))))

    def test_zkontroluj_rozpis_tydenni_minimum(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 8
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo max_denne 1
pravidlo pocet Adam min 1 tyden vse
""")
        # Týden 1 (dny 1-7): Adam dny 1-4, Barbora dny 5-7; týden 2 (den 8): Adam.
        platny = tuple([(0,), ()] * 4 + [(1,), ()] * 3 + [(0,), ()])
        self.assertTrue(zkontroluj_rozpis(k, platny))
        # Druhý týden (den 8) Adam nemá službu -> neplatné.
        neplatny = tuple([(0,), ()] * 4 + [(1,), ()] * 3 + [(1,), ()])
        self.assertFalse(zkontroluj_rozpis(k, neplatny))

    def test_preference_skore(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
lekar Barbora
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
preference Adam DENNI
preference Adam DENNI
""")
        vse = najdi_vsechny(k)
        self.assertEqual(len(vse), 2)
        skore = {r: ohodnot_rozpis(k, r) for r in vse}
        self.assertEqual(sorted(skore.values()), [0, 2])

    def test_staticky_duvod_prazdny_kandidat(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
pokryti DENNI vse 1
pokryti NOCNI vse 0
pravidlo zakaz Adam vse
""")
        self.assertEqual(k.kandidati[0], [])
        self.assertIn("neexistuje žádná povolená sestava", duvod_bez_reseni(k))
        ukoly, hotove, duvod = priprav_ukoly(k)
        self.assertEqual(ukoly, [])
        self.assertEqual(hotove, [])
        self.assertIn("neexistuje žádná povolená sestava", duvod)

    def test_kandidati_max_denne_2_neni_omezeni(self):
        k = nacti_ze_textu("""obdobi 2026-01-05 1
lekar Adam
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 2
""")
        self.assertEqual(len(k.kandidati[0]), 1)
        self.assertEqual(len(k.kandidati[1]), 1)
        self.assertEqual(len(najdi_vsechny(k)), 1)

    def test_velky_pocet_reseni_neni_duplicitni(self):
        # Malá úloha, kde lze všechna řešení snadno spočítat: 4 lékaři, 3 dny, 1+1 služba.
        k = nacti_ze_textu("""obdobi 2026-01-05 3
lekar Adam
lekar Barbora
lekar Cyril
lekar David
pokryti DENNI vse 1
pokryti NOCNI vse 1
pravidlo max_denne 1
""")
        vysledky = najdi_vsechny(k)
        self.assertEqual(len(vysledky), 12 ** 3)  # 4*3 = 12 možností na den
        self.assertEqual(len(set(vysledky)), len(vysledky))
        self.assertTrue(all(zkontroluj_rozpis(k, r) for r in vysledky))


def k4_text_sobota():
    return """obdobi 2026-01-10 1
lekar Adam
lekar Barbora
pokryti DENNI vse 2
pokryti NOCNI vse 0
dvojice Adam Barbora spolu_jen vikend
"""


if __name__ == "__main__":
    unittest.main()
