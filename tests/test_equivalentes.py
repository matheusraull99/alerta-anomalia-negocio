# -*- coding: utf-8 -*-
"""Os "hoje equivalentes": dia da semana, dia do mês, feriado e evento declarado."""
from __future__ import annotations

import datetime as dt
import unittest

from apoio import evento, serie

from anomalia.calendario import Calendario
from anomalia.equivalentes import (MINIMO, MINIMO_FERIADO, em_evento,
                                   fatores_dia_mes, selecionar)
from anomalia.robusta import mediana

SEGUNDA = dt.date(2026, 1, 5)
FRACO_NO_FIM_DE_SEMANA = {5: 0.8, 6: 0.5}
PICO_DIA_5 = {5: 1.5}


class TestDiaDaSemana(unittest.TestCase):
    """Sazonalidade 1: o esperado de um domingo vem dos domingos."""

    def setUp(self):
        self.cal = Calendario()
        self.regs = serie(SEGUNDA, 240, por_dia_semana=FRACO_NO_FIM_DE_SEMANA)

    def test_equivalentes_de_domingo_sao_so_domingos(self):
        alvo = dt.date(2026, 7, 5)
        self.assertEqual(alvo.weekday(), 6)
        eq = selecionar(self.regs, alvo, self.cal, (), {})
        self.assertTrue(eq.datas, "deveria achar equivalentes")
        self.assertTrue(all(d.weekday() == 6 for d in eq.datas))

    def test_esperado_do_domingo_e_o_domingo_e_nao_a_media_geral(self):
        alvo = dt.date(2026, 7, 5)
        eq = selecionar(self.regs, alvo, self.cal, (), {})
        geral = mediana([r.vendas for r in self.regs if r.data < alvo])
        self.assertAlmostEqual(mediana(eq.valores), 500.0, delta=1.0)
        self.assertGreater(geral, 900.0)

    def test_nunca_olha_o_futuro(self):
        alvo = dt.date(2026, 5, 10)
        eq = selecionar(self.regs, alvo, self.cal, (), {})
        self.assertTrue(all(d < alvo for d in eq.datas))

    def test_regime_de_dia_comum_e_normal(self):
        eq = selecionar(self.regs, dt.date(2026, 7, 6), self.cal, (), {})
        self.assertEqual(eq.regime, "normal")
        self.assertEqual(eq.minimo, MINIMO)


class TestDiaDoMes(unittest.TestCase):
    """Sazonalidade 2: o dia 5 tem pico de pagamento e isso não é anomalia."""

    def setUp(self):
        self.cal = Calendario()
        self.regs = serie(SEGUNDA, 400, por_dia_semana=FRACO_NO_FIM_DE_SEMANA,
                          por_dia_mes=PICO_DIA_5)

    def test_fator_do_dia_5_e_descoberto_sem_ninguem_declarar(self):
        fatores = fatores_dia_mes(self.regs, self.cal, ())
        self.assertAlmostEqual(fatores[5], 1.5, delta=0.05)
        self.assertAlmostEqual(fatores[20], 1.0, delta=0.05)

    def test_equivalente_que_caiu_no_dia_5_e_descontado(self):
        """Uma terça dia 5 não pode prever uma terça dia 20 sem desconto."""
        fatores = fatores_dia_mes(self.regs, self.cal, ())
        alvo = dt.date(2027, 1, 19)          # terça, dia comum
        self.assertEqual(alvo.weekday(), 1)
        eq = selecionar(self.regs, alvo, self.cal, (), fatores)
        crus = {r.data: r.vendas for r in self.regs}
        dias_5 = [d for d in eq.datas if d.day == 5]
        self.assertTrue(dias_5, "a janela precisa conter alguma terca dia 5")
        for d in dias_5:
            bruto = crus[d]
            ajustado = eq.valores[eq.datas.index(d)]
            self.assertLess(ajustado, bruto * 0.8)
        self.assertAlmostEqual(mediana(eq.valores), 1000.0, delta=20.0)

    def test_sem_o_ajuste_o_dia_5_contamina_o_esperado(self):
        fatores = fatores_dia_mes(self.regs, self.cal, ())
        alvo = dt.date(2027, 1, 19)
        com = selecionar(self.regs, alvo, self.cal, (), fatores)
        sem = selecionar(self.regs, alvo, self.cal, (), fatores, usar_dia_mes=False)
        self.assertGreater(max(sem.valores), max(com.valores))

    def test_prever_o_proprio_dia_5_puxa_os_equivalentes_para_cima(self):
        fatores = fatores_dia_mes(self.regs, self.cal, ())
        alvo = dt.date(2027, 1, 5)
        eq = selecionar(self.regs, alvo, self.cal, (), fatores)
        self.assertAlmostEqual(mediana(eq.valores), 1500.0, delta=40.0)


class TestFeriado(unittest.TestCase):
    """Regime próprio: feriado se compara com feriado."""

    def setUp(self):
        self.cal = Calendario()
        self.regs = serie(SEGUNDA, 620, por_dia_semana=FRACO_NO_FIM_DE_SEMANA)

    def test_equivalentes_de_feriado_sao_so_feriados(self):
        alvo = dt.date(2027, 9, 7)
        self.assertTrue(self.cal.eh_feriado(alvo))
        eq = selecionar(self.regs, alvo, self.cal, (), {})
        self.assertEqual(eq.regime, "feriado")
        self.assertEqual(eq.minimo, MINIMO_FERIADO)
        self.assertTrue(all(self.cal.eh_feriado(d) for d in eq.datas))

    def test_dia_comum_nunca_recebe_feriado_como_equivalente(self):
        alvo = dt.date(2027, 9, 8)   # quarta comum
        eq = selecionar(self.regs, alvo, self.cal, (), {})
        self.assertFalse(any(self.cal.eh_feriado(d) for d in eq.datas))

    def test_feriado_de_domingo_e_trazido_ao_dia_da_semana_de_hoje(self):
        """Feriado no domingo rende menos que feriado na segunda: o ajuste corrige."""
        alvo = dt.date(2027, 9, 7)   # terça
        eq = selecionar(self.regs, alvo, self.cal, (), {})
        crus = {r.data: r.vendas for r in self.regs}
        domingos = [d for d in eq.datas if d.weekday() == 6]
        self.assertTrue(domingos, "a janela precisa conter feriado em domingo")
        for d in domingos:
            self.assertGreater(eq.valores[eq.datas.index(d)], crus[d] * 1.5)


class TestEvento(unittest.TestCase):

    def setUp(self):
        self.cal = Calendario()
        self.bf = evento("Black Friday", dt.date(2026, 11, 27), dt.date(2026, 11, 29))
        self.regs = serie(SEGUNDA, 420, por_dia_semana=FRACO_NO_FIM_DE_SEMANA,
                          ajustes={dt.date(2026, 11, 27): 3.0})

    def test_em_evento_reconhece_as_bordas(self):
        self.assertEqual(em_evento(dt.date(2026, 11, 27), [self.bf]), "Black Friday")
        self.assertEqual(em_evento(dt.date(2026, 11, 29), [self.bf]), "Black Friday")
        self.assertIsNone(em_evento(dt.date(2026, 11, 26), [self.bf]))

    def test_dia_de_evento_declarado_nao_entra_como_equivalente(self):
        alvo = dt.date(2026, 12, 25 - 21)   # sexta comum de dezembro
        eq = selecionar(self.regs, alvo, self.cal, [self.bf], {})
        self.assertNotIn(dt.date(2026, 11, 27), eq.datas)
        self.assertLess(max(eq.valores), 2000)


class TestSemBase(unittest.TestCase):
    """Sem histórico suficiente o robô cala em vez de chutar."""

    def test_poucos_equivalentes_nao_sao_suficientes(self):
        cal = Calendario()
        regs = serie(SEGUNDA, 21)
        eq = selecionar(regs, dt.date(2026, 1, 26), cal, (), {})
        self.assertLess(len(eq.valores), MINIMO)
        self.assertFalse(eq.suficiente)

    def test_historico_longo_passa_do_minimo(self):
        cal = Calendario()
        regs = serie(SEGUNDA, 200)
        eq = selecionar(regs, dt.date(2026, 7, 20), cal, (), {})
        self.assertGreaterEqual(len(eq.valores), MINIMO)
        self.assertTrue(eq.suficiente)


if __name__ == "__main__":
    unittest.main()
