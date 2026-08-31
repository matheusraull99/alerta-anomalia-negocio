# -*- coding: utf-8 -*-
"""Calendário: feriados fixos, móveis derivados da Páscoa e o modo sem nacionais."""
from __future__ import annotations

import datetime as dt
import unittest

import apoio  # noqa: F401  (ajusta o sys.path)

from anomalia.calendario import (Calendario, domingo_de_pascoa, feriados_moveis)


class TestPascoa(unittest.TestCase):
    """A conta de feriado móvel reaproveitada do projeto 18 da série."""

    def test_pascoa_de_anos_conhecidos(self):
        esperado = {
            2024: dt.date(2024, 3, 31),
            2025: dt.date(2025, 4, 20),
            2026: dt.date(2026, 4, 5),
            2027: dt.date(2027, 3, 28),
        }
        for ano, dia in esperado.items():
            self.assertEqual(domingo_de_pascoa(ano), dia, "Pascoa de %d" % ano)

    def test_pascoa_cai_sempre_em_domingo(self):
        for ano in range(2020, 2041):
            self.assertEqual(domingo_de_pascoa(ano).weekday(), 6)

    def test_moveis_saem_das_distancias_certas_da_pascoa(self):
        moveis = feriados_moveis(2026)
        pascoa = dt.date(2026, 4, 5)
        self.assertEqual(moveis[pascoa - dt.timedelta(days=47)], "Carnaval")
        self.assertEqual(moveis[pascoa - dt.timedelta(days=2)], "Sexta-feira Santa")
        self.assertEqual(moveis[pascoa + dt.timedelta(days=60)], "Corpus Christi")


class TestCalendario(unittest.TestCase):

    def setUp(self):
        self.cal = Calendario()

    def test_feriado_fixo_e_dia_util(self):
        self.assertTrue(self.cal.eh_feriado(dt.date(2026, 9, 7)))
        self.assertEqual(self.cal.nome_do_feriado(dt.date(2026, 9, 7)),
                         "Independencia do Brasil")
        self.assertFalse(self.cal.eh_feriado(dt.date(2026, 9, 8)))

    def test_feriado_movel_entra_no_ano_certo(self):
        self.assertTrue(self.cal.eh_feriado(dt.date(2026, 2, 17)))   # Carnaval 2026
        self.assertFalse(self.cal.eh_feriado(dt.date(2025, 2, 17)))  # nao em 2025

    def test_feriado_local_declarado_soma_aos_nacionais(self):
        cal = Calendario({dt.date(2026, 6, 24): "aniversario da cidade"})
        self.assertTrue(cal.eh_feriado(dt.date(2026, 6, 24)))
        self.assertTrue(cal.eh_feriado(dt.date(2026, 12, 25)))

    def test_sem_nacionais_so_valem_os_locais(self):
        """Negócio que abre em feriado — e a ablação do demo."""
        cal = Calendario({dt.date(2026, 6, 24): "recesso proprio"}, nacionais=False)
        self.assertFalse(cal.eh_feriado(dt.date(2026, 12, 25)))
        self.assertTrue(cal.eh_feriado(dt.date(2026, 6, 24)))


if __name__ == "__main__":
    unittest.main()
