"""Testy uživatelského modelu projektu: lékaři, dostupnost, pravidla, rozpisy, JSON."""

import os
import tempfile
import unittest
from datetime import date

from test.pomocne import CESTA_PROJEKTU
from src.projekt import (
    Projekt, parsuj_datum, parsuj_dny_v_tydnu, text_dnu_v_tydnu, parsuj_rozsah_dnu,
    parsuj_kvalifikace, parsuj_cisla, normalizuj_kvalifikaci, text_katalogu_kvalifikaci,
    validuj_telefon, validuj_email, format_datum, format_obdobi, text_dni,
    bezpecny_nazev_souboru, seznam_projektu, KATALOG_KVALIFIKACI,
)
from src.konfigurace import DENNI, NOCNI, bez_diakritiky, text_lekaru
from src.hledac import priprav_kandidaty, najdi_vsechny
from src.kontrola import diagnostika_pokryti
from src.export_rozpisu import vypis_tabulku


class TestProjekt(unittest.TestCase):

    def setUp(self):
        self.p = Projekt("Nemocnice Test")
        self.a = self.p.pridej_doktora("Adam", "Novák", "+420 777 123 456", "adam@email.cz", "1")
        self.b = self.p.pridej_doktora("Barbora", "Svobodová", "777 123 456", "barbora@email.cz", [])
        self.c = self.p.pridej_doktora("Cyril", "Dvořák", "+420 601 222 333", "cyril@email.cz", ["1"])

    # ------------------------------------------------------------------
    # Pomocné parsování
    # ------------------------------------------------------------------

    def test_parsuj_datum(self):
        self.assertEqual(parsuj_datum("2026-01-05"), date(2026, 1, 5))
        self.assertEqual(parsuj_datum("5.1.2026"), date(2026, 1, 5))
        self.assertEqual(parsuj_datum("05.01.2026"), date(2026, 1, 5))
        self.assertEqual(parsuj_datum("5/1/2026"), date(2026, 1, 5))
        for spatne in ("", "abc", "32.1.2026", "2026-13-01"):
            with self.assertRaises(ValueError):
                parsuj_datum(spatne)

    def test_parsuj_dny_v_tydnu(self):
        self.assertEqual(parsuj_dny_v_tydnu("po út st čt pá"), {0, 1, 2, 3, 4})
        self.assertEqual(parsuj_dny_v_tydnu("1-5"), {0, 1, 2, 3, 4})
        self.assertEqual(parsuj_dny_v_tydnu("po-pa"), {0, 1, 2, 3, 4})
        self.assertEqual(parsuj_dny_v_tydnu("vse"), set(range(7)))
        self.assertEqual(parsuj_dny_v_tydnu("všechny"), set(range(7)))
        self.assertEqual(parsuj_dny_v_tydnu("zadne"), set())
        self.assertEqual(parsuj_dny_v_tydnu("žádné"), set())
        self.assertEqual(parsuj_dny_v_tydnu("vsedni"), {0, 1, 2, 3, 4})
        self.assertEqual(parsuj_dny_v_tydnu("víkend"), {5, 6})
        self.assertEqual(parsuj_dny_v_tydnu("pondělí, středa; pátek"), {0, 2, 4})
        self.assertEqual(parsuj_dny_v_tydnu("so,ne"), {5, 6})
        self.assertEqual(parsuj_dny_v_tydnu("1,3,5-7"), {0, 2, 4, 5, 6})
        self.assertEqual(parsuj_dny_v_tydnu("po-st"), {0, 1, 2})
        for spatne in ("", "   ", "xyz", "1-8", "so-po", "5-1", "po-"):
            with self.assertRaises(ValueError):
                parsuj_dny_v_tydnu(spatne)

    def test_text_dnu_a_rozsah(self):
        self.assertEqual(text_dnu_v_tydnu(range(7)), "všechny dny")
        self.assertEqual(text_dnu_v_tydnu(set()), "žádné dny")
        self.assertEqual(text_dnu_v_tydnu({0, 1, 2, 3, 4}), "po, út, st, čt, pá")
        self.assertEqual(parsuj_rozsah_dnu(""), "vse")
        self.assertEqual(parsuj_rozsah_dnu("v"), "vse")
        self.assertEqual(parsuj_rozsah_dnu("vs"), "vsedni")
        self.assertEqual(parsuj_rozsah_dnu("všední"), "vsedni")
        self.assertEqual(parsuj_rozsah_dnu("vi"), "vikend")
        self.assertEqual(parsuj_rozsah_dnu("víkend"), "vikend")
        with self.assertRaises(ValueError):
            parsuj_rozsah_dnu("neco")

    def test_dalsi_pomocne(self):
        self.assertEqual(parsuj_kvalifikace("1,2;1"), ["chirurgie", "intenzivní medicína"])
        self.assertEqual(parsuj_kvalifikace("1-3"), ["chirurgie", "intenzivní medicína", "anesteziologie"])
        self.assertEqual(parsuj_kvalifikace(""), [])
        self.assertEqual(parsuj_kvalifikace("-"), [])
        self.assertEqual(parsuj_kvalifikace(["chirurgie", "anesteziologie"]), ["chirurgie", "anesteziologie"])
        self.assertEqual(parsuj_kvalifikace([]), [])
        # Volný text kvalifikací není povolený.
        for spatne in ("chirurgie", "nesmysl", "1,nesmysl", "11", "0", "1-11"):
            with self.assertRaises(ValueError):
                parsuj_kvalifikace(spatne)
        with self.assertRaises(ValueError):
            parsuj_kvalifikace(["vymyšlená kvalifikace"])
        self.assertEqual(normalizuj_kvalifikaci("intenzivni_medicina"), "intenzivní medicína")
        self.assertEqual(normalizuj_kvalifikaci("chirurgie"), "chirurgie")
        self.assertEqual(normalizuj_kvalifikaci("Chirurgie"), "chirurgie")
        with self.assertRaises(ValueError):
            normalizuj_kvalifikaci("nesmysl")
        self.assertIn("1) chirurgie", text_katalogu_kvalifikaci())
        self.assertIn("2) intenzivní medicína", text_katalogu_kvalifikaci())
        self.assertGreaterEqual(len(KATALOG_KVALIFIKACI), 8)
        self.assertEqual(parsuj_cisla("1,3-4", 5), [0, 2, 3])
        self.assertEqual(parsuj_cisla("", 3, vychozi_vse=True), [0, 1, 2])
        with self.assertRaises(ValueError):
            parsuj_cisla("", 3, vychozi_vse=False)
        with self.assertRaises(ValueError):
            parsuj_cisla("6", 5)
        # Telefon a e-mail zvlášť, s validací.
        self.assertEqual(validuj_telefon(" +420 777 123 456 "), "+420 777 123 456")
        self.assertEqual(validuj_telefon("777-123-456"), "777-123-456")
        self.assertEqual(validuj_email(" adam@email.cz "), "adam@email.cz")
        for spatny_telefon in ("", "abc", "123", "12345678901234567", "777@email.cz"):
            with self.assertRaises(ValueError):
                validuj_telefon(spatny_telefon)
        for spatny_email in ("", "adam", "adam@", "@email.cz", "adam@email", "adam@email.c z"):
            with self.assertRaises(ValueError):
                validuj_email(spatny_email)
        self.assertEqual(format_datum(date(2026, 1, 5)), "05.01.2026")
        self.assertEqual(format_obdobi(date(2026, 1, 5), 7), "05.01.2026 – 11.01.2026")
        self.assertEqual(format_obdobi(date(2026, 1, 5), 1), "05.01.2026")
        self.assertEqual(text_dni(1), "1 den")
        self.assertEqual(text_dni(2), "2 dny")
        self.assertEqual(text_dni(5), "5 dní")
        self.assertEqual(bezpecny_nazev_souboru("Moje nemocnice 2026!"), "Moje_nemocnice_2026")
        self.assertEqual(bezpecny_nazev_souboru("///"), "projekt")
        self.assertEqual(text_lekaru(1), "1 lékař")
        self.assertEqual(text_lekaru(3), "3 lékaři")
        self.assertEqual(text_lekaru(5), "5 lékařů")

    # ------------------------------------------------------------------
    # Lékaři
    # ------------------------------------------------------------------

    def test_pridani_doktoru(self):
        self.assertEqual([d.id for d in self.p.doktori], [1, 2, 3])
        self.assertEqual(self.a.nazev, "Adam Novák")
        self.assertEqual(self.a.telefon, "+420 777 123 456")
        self.assertEqual(self.a.email, "adam@email.cz")
        self.assertEqual(self.a.telefon_text, "+420 777 123 456")
        self.assertEqual(self.a.email_text, "adam@email.cz")
        self.assertEqual(self.a.kvalifikace, ["chirurgie"])
        self.assertEqual(self.b.kvalifikace, [])
        self.assertEqual(self.b.kvalifikace_text, "-")
        self.assertEqual(self.b.telefon, "777 123 456")
        self.assertEqual(self.b.email, "barbora@email.cz")
        self.assertEqual(self.a.dostupnost, [set(range(7)), set(range(7))])
        self.assertIn("denní: všechny dny", self.a.popis_dostupnosti())
        self.assertNotIn("instagram", (self.a.telefon + self.a.email).lower())

    def test_duplicitni_jmeno_a_neplatni_telefon_email(self):
        with self.assertRaises(ValueError):
            self.p.pridej_doktora("Adam", "Novák", "777 111 222", "jiny@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.pridej_doktora("adam", "novak", "777 111 222", "jiny@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.pridej_doktora("", "Něco", "777 111 222", "jiny@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.pridej_doktora("Něco", "   ", "777 111 222", "jiny@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.pridej_doktora("Nový", "Lékař", "", "novy@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.pridej_doktora("Nový", "Lékař", "abc", "novy@email.cz", "")
        with self.assertRaises(ValueError):
            self.p.pridej_doktora("Nový", "Lékař", "777 111 222", "nesmysl", "")
        with self.assertRaises(ValueError):
            self.p.pridej_doktora("Nový", "Lékař", "777 111 222", "novy@email.cz", "chirurgie")

    def test_uprava_doktora(self):
        self.p.uprav_doktora(
            self.a.id, jmeno="Adam", prijmeni="Novák-Hořejší",
            telefon="+420 111 222 333", email="novy@email.cz", kvalifikace="2,3")
        self.assertEqual(self.a.nazev, "Adam Novák-Hořejší")
        self.assertEqual(self.a.telefon, "+420 111 222 333")
        self.assertEqual(self.a.email, "novy@email.cz")
        self.assertEqual(self.a.kvalifikace, ["intenzivní medicína", "anesteziologie"])
        self.p.uprav_doktora(self.a.id, kvalifikace=[])
        self.assertEqual(self.a.kvalifikace, [])
        self.p.uprav_doktora(self.a.id, kvalifikace=["chirurgie", "kardiologie"])
        self.assertEqual(self.a.kvalifikace, ["chirurgie", "kardiologie"])
        with self.assertRaises(ValueError):
            self.p.uprav_doktora(self.a.id, jmeno="Barbora", prijmeni="Svobodová")
        with self.assertRaises(ValueError):
            self.p.uprav_doktora(self.a.id, email="nesmysl")
        with self.assertRaises(ValueError):
            self.p.uprav_doktora(self.a.id, telefon="abc")
        with self.assertRaises(ValueError):
            self.p.uprav_doktora(self.a.id, kvalifikace="neco")
        with self.assertRaises(ValueError):
            self.p.uprav_doktora(999, jmeno="X", prijmeni="Y")

    def test_dostupnost_a_volna(self):
        self.p.dostupnost_doktora(self.a.id, DENNI, {0, 1, 2, 3, 4})
        self.p.dostupnost_doktora(self.a.id, NOCNI, set())
        self.assertTrue(self.a.je_dostupny(date(2026, 1, 5), DENNI))   # pondělí
        self.assertFalse(self.a.je_dostupny(date(2026, 1, 10), DENNI))  # sobota
        self.assertFalse(self.a.je_dostupny(date(2026, 1, 5), NOCNI))
        self.p.pridej_volno(self.a.id, date(2026, 1, 6), date(2026, 1, 7), DENNI)
        self.assertFalse(self.a.je_dostupny(date(2026, 1, 6), DENNI))
        self.assertFalse(self.a.je_dostupny(date(2026, 1, 7), DENNI))
        # Volno jen na denní směnu neovlivní noční dostupnost.
        self.p.dostupnost_doktora(self.a.id, NOCNI, set(range(7)))
        self.assertTrue(self.a.je_dostupny(date(2026, 1, 6), NOCNI))
        self.assertIn("volno:", self.a.popis_dostupnosti())
        self.p.pridej_volno(self.a.id, date(2026, 1, 12), date(2026, 1, 12), None)
        self.assertFalse(self.a.je_dostupny(date(2026, 1, 12), NOCNI))
        with self.assertRaises(ValueError):
            self.p.pridej_volno(self.a.id, date(2026, 1, 10), date(2026, 1, 9), None)
        with self.assertRaises(ValueError):
            self.p.pridej_volno(self.a.id, date(2026, 1, 10), date(2026, 1, 11), 5)
        self.assertEqual(len(self.a.volna), 2)
        smazano = self.p.smaz_volno(self.a.id, 1)
        self.assertEqual(smazano["od"], date(2026, 1, 6))
        self.assertEqual(len(self.a.volna), 1)
        with self.assertRaises(ValueError):
            self.p.smaz_volno(self.a.id, 5)
        # Lékař nesmí mít zakázané obě směny úplně (nemohl by nikdy pracovat).
        with self.assertRaises(ValueError):
            self.p.nastav_dostupnost(self.a.id, set(), set())
        self.p.nastav_dostupnost(self.a.id, {0, 2, 4}, set())
        self.assertEqual(self.a.dostupnost[DENNI], {0, 2, 4})
        self.assertEqual(self.a.dostupnost[NOCNI], set())
        with self.assertRaises(ValueError):
            self.p.dostupnost_doktora(self.a.id, DENNI, set())  # obě prázdné -> chyba

    def test_smazani_doktora_a_pravidel(self):
        self.p.pocty.append({"doktor": self.a.id, "druh": "max", "cislo": 3, "oblast": "tyden", "typ": "vse"})
        self.p.serie.append({"doktor": self.a.id, "druh": "max_noci", "cislo": 1})
        self.p.dvojice.append({"doktor1": self.a.id, "doktor2": self.b.id, "druh": "nesmi_spolu"})
        self.p.spolecnici.append({"doktor": self.b.id, "spolecnici": [self.a.id, self.c.id]})
        self.p.preference.append({"doktor": self.a.id, "smena": "NOCNI", "dny": "vse"})
        smazano = self.p.smaz_doktora(self.a.id)
        self.assertEqual(smazano, 4)  # pocty, serie, dvojice, preference; spolecnik zustava s C
        self.assertNotIn(self.a, self.p.doktori)
        self.assertEqual(self.p.pocty, [])
        self.assertEqual(self.p.serie, [])
        self.assertEqual(self.p.dvojice, [])
        self.assertEqual(self.p.preference, [])
        self.assertEqual(self.p.spolecnici, [{"doktor": self.b.id, "spolecnici": [self.c.id]}])
        self.p.smaz_doktora(self.c.id)
        self.assertEqual(self.p.spolecnici, [])
        with self.assertRaises(ValueError):
            self.p.smaz_doktora(999)

    def test_doktora_v_rozpisu_nesmazat(self):
        rozpis = self.p.pridej_rozpis(
            date(2026, 1, 5), 1, [self.a.id, self.b.id],
            [[self.a.id], [self.b.id]], nazev="Testovací",
        )
        self.assertIsNotNone(rozpis)
        with self.assertRaises(ValueError) as kontext:
            self.p.smaz_doktora(self.a.id)
        self.assertIn("rozpisu", str(kontext.exception))

    # ------------------------------------------------------------------
    # Konfigurace pro hledač
    # ------------------------------------------------------------------

    def test_sestav_konfiguraci_a_pravidla(self):
        self.p.obsazeni = {
            "DENNI": {"vsedni": 2, "vikend": 1},
            "NOCNI": {"vsedni": 1, "vikend": 2},
        }
        self.p.max_denne = 1
        self.p.po_noci = True
        self.p.dostupnost_doktora(self.a.id, NOCNI, set())
        self.p.pridej_volno(self.a.id, date(2026, 1, 6), date(2026, 1, 6), None)
        self.p.pocty.append({"doktor": self.a.id, "druh": "max", "cislo": 3, "oblast": "tyden", "typ": "vse"})
        self.p.serie.append({"doktor": self.b.id, "druh": "max_noci", "cislo": 1})
        self.p.dvojice.append({"doktor1": self.a.id, "doktor2": self.b.id, "druh": "nesmi_spolu"})
        self.p.dvojice.append({"doktor1": self.b.id, "doktor2": self.c.id, "druh": "spolu_jen", "dny": "vikend"})
        self.p.spolecnici.append({"doktor": self.c.id, "spolecnici": [self.a.id]})
        self.p.pozadavky.append({"smena": "DENNI", "dny": "vsedni", "kvalifikace": "chirurgie", "minimum": 1})
        self.p.preference.append({"doktor": self.b.id, "smena": "NOCNI", "dny": "vse"})
        self.p.procesy = 3
        k = self.p.sestav_konfiguraci(date(2026, 1, 5), 7, [self.a.id, self.b.id, self.c.id])
        self.assertEqual(k.lekari, ["Adam Novák", "Barbora Svobodová", "Cyril Dvořák"])
        self.assertEqual(k.pocet_dni, 7)
        self.assertEqual(k.pocty[0], [2, 1])   # pondělí
        self.assertEqual(k.pocty[5], [1, 2])   # sobota
        self.assertEqual(k.nastaveni, {"procesy": 3})
        typy = [p.typ for p in k.pravidla]
        self.assertIn("max_denne", typy)
        self.assertIn("po_noci", typy)
        self.assertIn("pocet", typy)
        self.assertIn("serie", typy)
        self.assertIn("nesmi_spolu", typy)
        self.assertIn("spolu_jen", typy)
        self.assertIn("spolecnik", typy)
        self.assertIn("preference", typy)
        # Dostupnost Adama: zákaz nočních všech 7 dní + úterý 6. 1. (den 1) úplně.
        zakazy = [p for p in k.pravidla if p.typ == "zakaz_smena" and p.udaje["doktor"] == 0]
        self.assertEqual(len(zakazy), 2)
        self.assertTrue(any(p.udaje["smena"] == NOCNI and p.udaje["dny"] == set(range(7)) for p in zakazy))
        self.assertTrue(any(p.udaje["smena"] == DENNI and p.udaje["dny"] == {1} for p in zakazy))
        self.assertEqual(len(k.pozadavky), 1)
        self.assertEqual(k.pozadavky[0]["smena"], DENNI)
        self.assertEqual(k.pozadavky[0]["dny"], {0, 1, 2, 3, 4})
        self.assertEqual(k.pozadavky[0]["kvalifikace"], "chirurgie")
        self.assertEqual(k.pozadavky[0]["minimum"], 1)
        spolu_jen = [p for p in k.pravidla if p.typ == "spolu_jen"][0]
        self.assertEqual(spolu_jen.udaje["dny"], {5, 6})
        preference = [p for p in k.pravidla if p.typ == "preference"][0]
        self.assertEqual(preference.udaje["dny"], set(range(7)))

    def test_vyber_podmnoziny_a_ignorovani_pravidel(self):
        self.p.pocty.append({"doktor": self.c.id, "druh": "min", "cislo": 2, "oblast": "tyden", "typ": "vse"})
        self.p.dvojice.append({"doktor1": self.a.id, "doktor2": self.c.id, "druh": "nesmi_spolu"})
        self.p.spolecnici.append({"doktor": self.c.id, "spolecnici": [self.a.id]})
        k = self.p.sestav_konfiguraci(date(2026, 1, 5), 2, [self.a.id, self.b.id])
        self.assertEqual(k.lekari, ["Adam Novák", "Barbora Svobodová"])
        typy = [p.typ for p in k.pravidla]
        self.assertNotIn("pocet", typy)
        self.assertNotIn("nesmi_spolu", typy)
        self.assertNotIn("spolecnik", typy)
        with self.assertRaises(ValueError):
            self.p.sestav_konfiguraci(date(2026, 1, 5), 2, [])
        with self.assertRaises(ValueError):
            self.p.sestav_konfiguraci(date(2026, 1, 5), 2, [999])
        with self.assertRaises(ValueError):
            self.p.sestav_konfiguraci(date(2026, 1, 5), 0, [self.a.id])

    def test_pocet_pozadovany(self):
        self.assertEqual(self.p.pocet_pozadovany(date(2026, 1, 5), DENNI), 1)
        self.assertEqual(self.p.pocet_pozadovany(date(2026, 1, 10), NOCNI), 1)
        self.p.obsazeni["DENNI"]["vikend"] = 3
        self.assertEqual(self.p.pocet_pozadovany(date(2026, 1, 10), DENNI), 3)
        self.assertEqual(self.p.pocet_pozadovany(date(2026, 1, 9), DENNI), 1)

    # ------------------------------------------------------------------
    # Rozpisy, validace, diagnostika
    # ------------------------------------------------------------------

    def _vytvor_rozpis(self, start=date(2026, 1, 5), dni=2):
        self.p.obsazeni = {
            "DENNI": {"vsedni": 1, "vikend": 1},
            "NOCNI": {"vsedni": 1, "vikend": 1},
        }
        self.p.dostupnost_doktora(self.a.id, NOCNI, set())
        ids = [self.a.id, self.b.id, self.c.id]
        k = self.p.sestav_konfiguraci(start, dni, ids)
        priprav_kandidaty(k)
        vysledky = najdi_vsechny(k, limit=1)
        self.assertEqual(len(vysledky), 1)
        return self.p.pridej_rozpis_ze_vysledku(start, dni, ids, vysledky[0])

    def test_vygenerovany_rozpis_je_platny(self):
        rozpis = self._vytvor_rozpis()
        self.assertTrue(rozpis.platny)
        self.assertEqual(rozpis.problemy, [])
        self.assertEqual(rozpis.zdroj, "vygenerováno")
        self.assertIn("Rozpis č. 1", rozpis.nazev)
        self.assertEqual(len(rozpis.tymy), 4)
        text = vypis_tabulku(self.p, rozpis)
        self.assertIn("Stav: v pořádku", text)
        self.assertIn("05.01.2026", text)
        self.assertIn("Adam Novák", text)

    def test_rucni_uprava_a_zkontroluj_rozpis(self):
        rozpis = self._vytvor_rozpis()
        # Odebrání lékaře z první směny -> chybí lékař.
        rozpis.tymy[0] = []
        problemy = self.p.zkontroluj_rozpis(rozpis)
        self.assertTrue(any("chybí 1 lékař" in p for p in problemy))
        self.assertFalse(rozpis.platny)
        self.assertIn("CHYBÍ", vypis_tabulku(self.p, rozpis))
        # Přidání lékaře na plnou směnu -> příliš mnoho.
        rozpis.tymy[0] = [self.a.id]
        puvodni_druhy = rozpis.tymy[1][0]
        if puvodni_druhy == self.b.id:
            rozpis.tymy[1] = [self.b.id, self.c.id]
        else:
            rozpis.tymy[1] = [self.c.id, self.b.id]
        problemy = self.p.zkontroluj_rozpis(rozpis)
        self.assertTrue(any("příliš mnoho" in p for p in problemy))
        # Obnovení platného stavu.
        k = self.p.sestav_konfiguraci(rozpis.start, rozpis.pocet_dni, rozpis.vybrani_ids)
        priprav_kandidaty(k)
        vysledek = najdi_vsechny(k, limit=1)[0]
        rozpis.tymy = [[self.p.doktori[i].id for i in tym] for tym in vysledek]
        self.assertEqual(self.p.zkontroluj_rozpis(rozpis), [])
        self.assertTrue(rozpis.platny)

    def test_zkontroluj_rozpis_po_zmene_pravidel(self):
        rozpis = self._vytvor_rozpis()
        self.assertTrue(rozpis.platny)
        # Přidáme pravidlo, které aktuální rozpis porušuje: lékař z první směny nesmí mít žádnou službu.
        prvni_doktor = rozpis.tymy[0][0]
        self.p.pocty.append({"doktor": prvni_doktor, "druh": "max", "cislo": 0, "oblast": "celkem", "typ": "vse"})
        problemy = self.p.zkontroluj_rozpis(rozpis)
        self.assertTrue(any("maximum je 0" in p for p in problemy), problemy)
        self.assertFalse(rozpis.platny)

    def test_smaz_rozpisu(self):
        rozpis = self._vytvor_rozpis()
        self.p.smaz_rozpis(rozpis.id)
        self.assertEqual(self.p.rozpisy, [])
        with self.assertRaises(ValueError):
            self.p.smaz_rozpis(999)

    def test_diagnostika_r5x(self):
        p = Projekt("R5X")
        doktori = [p.pridej_doktora(j, "Test", "777 111 222", "%s@test.cz" % j.lower())
                   for j in ("Adam", "Barbora", "Cyril", "David", "Eva", "Filip")]
        p.obsazeni = {"DENNI": {"vsedni": 2, "vikend": 2}, "NOCNI": {"vsedni": 2, "vikend": 2}}
        for d in doktori[:4]:
            p.dostupnost_doktora(d.id, DENNI, {0, 1, 2, 3, 5, 6})  # bez pátku
            p.dostupnost_doktora(d.id, NOCNI, {0, 1, 2, 3, 5, 6})
        k = p.sestav_konfiguraci(date(2026, 1, 5), 7, [d.id for d in doktori])
        priprav_kandidaty(k)
        problemy = diagnostika_pokryti(k)
        self.assertTrue(any("Den 5" in x and "pátek" in x for x in problemy), problemy)
        self.assertTrue(any("chybí 2 lékaři" in x and "Eva Test" in x and "Filip Test" in x for x in problemy), problemy)
        self.assertFalse(any("Den 6" in x or "Den 7" in x for x in problemy), problemy)

    def test_diagnostika_chybejici_smena(self):
        p = Projekt("Nedostatek")
        a = p.pridej_doktora("Adam", "Novák", "777 111 222", "adam@test.cz")
        b = p.pridej_doktora("Barbora", "Nováková", "777 111 333", "barbora@test.cz")
        p.dostupnost_doktora(a.id, NOCNI, set())  # Adam nemůže na noc
        p.dostupnost_doktora(b.id, NOCNI, set())  # ani Barbora
        k = p.sestav_konfiguraci(date(2026, 1, 5), 1, [a.id, b.id])
        priprav_kandidaty(k)
        problemy = diagnostika_pokryti(k)
        self.assertTrue(any("noční" in x and "chybí 1 lékař" in x for x in problemy), problemy)

    def test_diagnostika_obecna(self):
        p = Projekt("Obecne")
        a = p.pridej_doktora("Adam", "Novák", "777 111 222", "adam@test.cz")
        b = p.pridej_doktora("Barbora", "Nováková", "777 111 333", "barbora@test.cz")
        # Každý den 2 služby (denní+noční) po jednom, oba mohou všude, ale max. služeb
        # na den 1 a týdenní minimum 10 pro Adama -> nejde splnit, žádná směna ale není prázdná.
        p.pocty.append({"doktor": a.id, "druh": "min", "cislo": 10, "oblast": "tyden", "typ": "vse"})
        k = p.sestav_konfiguraci(date(2026, 1, 5), 2, [a.id, b.id])
        priprav_kandidaty(k)
        problemy = diagnostika_pokryti(k)
        self.assertTrue(any("kombinaci pravidel" in x for x in problemy), problemy)

    # ------------------------------------------------------------------
    # JSON
    # ------------------------------------------------------------------

    def test_json_roundtrip(self):
        # Nejprve vytvoříme platný rozpis (id 1), potom přidáme různá pravidla a data
        # a ověříme, že se celý projekt věrně uloží a načte.
        rozpis = self._vytvor_rozpis()
        self.p.obsazeni["DENNI"]["vsedni"] = 2
        self.p.po_noci = False
        self.p.procesy = 4
        self.p.dostupnost_doktora(self.a.id, NOCNI, {0, 2})
        self.p.pridej_volno(self.a.id, date(2026, 1, 6), date(2026, 1, 8), None)
        self.p.pocty.append({"doktor": self.a.id, "druh": "max", "cislo": 4, "oblast": "tyden", "typ": "DENNI"})
        self.p.serie.append({"doktor": self.b.id, "druh": "max_dni", "cislo": 3})
        self.p.dvojice.append({"doktor1": self.a.id, "doktor2": self.b.id, "druh": "spolu_jen", "dny": "vikend"})
        self.p.spolecnici.append({"doktor": self.c.id, "spolecnici": [self.a.id, self.b.id]})
        self.p.pozadavky.append({"smena": "DENNI", "dny": "vsedni", "kvalifikace": "chirurgie", "minimum": 1})
        self.p.preference.append({"doktor": self.b.id, "smena": "NOCNI", "dny": "vse"})
        with tempfile.TemporaryDirectory() as tmp:
            cesta = os.path.join(tmp, "projekt.json")
            self.p.uloz(cesta)
            nacteny = Projekt.nacti(cesta)
            self.assertEqual(nacteny.to_dict(), self.p.to_dict())
            self.assertEqual(nacteny.nazev, "Nemocnice Test")
            self.assertEqual(len(nacteny.doktori), 3)
            self.assertEqual(nacteny.doktori[0].telefon, "+420 777 123 456")
            self.assertEqual(nacteny.doktori[0].email, "adam@email.cz")
            self.assertEqual(nacteny.doktori[0].kvalifikace, ["chirurgie"])
            self.assertEqual(nacteny.doktori[0].volna[0]["od"], date(2026, 1, 6))
            self.assertEqual(nacteny.rozpisy[0].tymy, rozpis.tymy)
            self.assertEqual(nacteny.rozpisy[0].start, date(2026, 1, 5))
            self.assertEqual(seznam_projektu(tmp), [cesta])
            # Poškozený a neexistující soubor
            with self.assertRaises(ValueError):
                Projekt.nacti(os.path.join(tmp, "neexistuje.json"))
            with open(os.path.join(tmp, "rozbity.json"), "w", encoding="utf-8") as f:
                f.write("{tohle neni json")
            with self.assertRaises(ValueError):
                Projekt.nacti(os.path.join(tmp, "rozbity.json"))
            with open(os.path.join(tmp, "spatny.json"), "w", encoding="utf-8") as f:
                f.write('{"doktori": "neco"}')
            with self.assertRaises(ValueError):
                Projekt.nacti(os.path.join(tmp, "spatny.json"))

    def test_nove_id_po_nacteni(self):
        with tempfile.TemporaryDirectory() as tmp:
            cesta = os.path.join(tmp, "p.json")
            self.p.uloz(cesta)
            nacteny = Projekt.nacti(cesta)
            novy = nacteny.pridej_doktora("David", "Nový", "777 000 111", "david@email.cz")
            self.assertEqual(novy.id, 4)
            self.assertEqual(nacteny.dalsi_id_doktora, 5)

    def test_data_ve_slozce_projektu_neobsahuji_ukazky(self):
        data_dir = os.path.join(CESTA_PROJEKTU, "data")
        if os.path.isdir(data_dir):
            txt = [n for n in os.listdir(data_dir) if n.lower().endswith(".txt")]
            self.assertEqual(txt, [], "V data/ nemaji byt predvyplnene ukazkove konfigurace.")
            for nazev in ("VO1.txt", "VT2.txt", "VU3.txt", "O4V.txt", "R5X.txt"):
                self.assertFalse(os.path.exists(os.path.join(data_dir, nazev)))


if __name__ == "__main__":
    unittest.main()
