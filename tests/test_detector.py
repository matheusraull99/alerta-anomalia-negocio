# -*- coding: utf-8 -*-
"""Varredura, níveis, supressão, "sem base para julgar" e o contexto do alerta."""
from __future__ import annotations

import datetime as dt
import unittest

from apoio import evento, serie

from anomalia.calendario import Calendario
from anomalia.detector import (ALARME, AVISO, SUSTENTADA_MIN, agrupar, avaliar,
                               ingenuo, varrer)
from anomalia.notificacao import formatar
from anomalia.registro import Registro

SEGUNDA = dt.date(2026, 1, 5)
FRACO_NO_FIM_DE_SEMANA = {5: 0.8, 6: 0.5}


def _veredito(regs, cal, eventos, alvo):
    reg = [r for r in regs if r.data == alvo][0]
    anteriores = [r for r in regs if r.data < alvo]
    return avaliar(anteriores, reg, cal, eventos)


class TestDiaNormal(unittest.TestCase):

    def setUp(self):
        self.cal = Calendario()
        self.regs = serie(SEGUNDA, 300, por_dia_semana=FRACO_NO_FIM_DE_SEMANA)

    def test_domingo_comum_nao_vira_alerta(self):
        """O domingo é 50% da segunda e mesmo assim não é anomalia."""
        v = _veredito(self.regs, self.cal, (), dt.date(2026, 8, 30))
        self.assertEqual(v.data.weekday(), 6)
        self.assertEqual(v.status, "ok")

    def test_serie_limpa_nao_gera_episodio_nenhum(self):
        self.assertEqual(agrupar(varrer(self.regs, self.cal, ())), [])


class TestPicoESustentada(unittest.TestCase):
    """Um dia estranho é aviso; três dias seguidos é alarme."""

    def setUp(self):
        self.cal = Calendario()

    def _com_queda(self, dias):
        inicio = dt.date(2026, 9, 14)
        ajustes = {inicio + dt.timedelta(days=i): 0.5 for i in range(dias)}
        return serie(SEGUNDA, 300, por_dia_semana=FRACO_NO_FIM_DE_SEMANA,
                     ajustes=ajustes)

    def test_um_dia_fora_e_pico_com_nivel_aviso(self):
        eps = agrupar(varrer(self._com_queda(1), self.cal, ()))
        self.assertEqual(len(eps), 1)
        self.assertEqual(eps[0].tipo, "pico")
        self.assertEqual(eps[0].nivel, AVISO)
        self.assertEqual(len(eps[0].dias), 1)

    def test_dois_dias_ainda_sao_pico(self):
        eps = agrupar(varrer(self._com_queda(2), self.cal, ()))
        self.assertEqual(len(eps), 1)
        self.assertEqual(eps[0].tipo, "pico")
        self.assertEqual(eps[0].nivel, AVISO)

    def test_tres_dias_seguidos_viram_alarme_sustentado(self):
        eps = agrupar(varrer(self._com_queda(SUSTENTADA_MIN), self.cal, ()))
        self.assertEqual(len(eps), 1)
        self.assertEqual(eps[0].tipo, "sustentada")
        self.assertEqual(eps[0].nivel, ALARME)
        self.assertEqual(len(eps[0].dias), SUSTENTADA_MIN)

    def test_pico_e_alarme_tem_destinatarios_diferentes(self):
        pico = agrupar(varrer(self._com_queda(1), self.cal, ()))[0]
        sustentada = agrupar(varrer(self._com_queda(4), self.cal, ()))[0]
        self.assertNotEqual(pico.destinatario, sustentada.destinatario)
        self.assertIn("analista", pico.destinatario)
        self.assertIn("gestao", sustentada.destinatario)

    def test_dias_soltos_nao_se_juntam_em_sustentada(self):
        """Três quedas espalhadas são três avisos, não um alarme."""
        ajustes = {dt.date(2026, 9, 14): 0.5, dt.date(2026, 9, 21): 0.5,
                   dt.date(2026, 9, 28): 0.5}
        regs = serie(SEGUNDA, 300, por_dia_semana=FRACO_NO_FIM_DE_SEMANA,
                     ajustes=ajustes)
        eps = agrupar(varrer(regs, self.cal, ()))
        self.assertEqual(len(eps), 3)
        self.assertTrue(all(e.nivel == AVISO for e in eps))

    def test_queda_e_alta_coladas_nao_viram_o_mesmo_episodio(self):
        ajustes = {dt.date(2026, 9, 14): 0.5, dt.date(2026, 9, 15): 1.8}
        regs = serie(SEGUNDA, 300, por_dia_semana=FRACO_NO_FIM_DE_SEMANA,
                     ajustes=ajustes)
        eps = agrupar(varrer(regs, self.cal, ()))
        self.assertEqual(len(eps), 2)
        self.assertEqual({e.direcao for e in eps}, {"queda", "alta"})


class TestFeriadoNoDetector(unittest.TestCase):
    """Feriado comum cala; feriado anormal fala."""

    def setUp(self):
        self.cal = Calendario()
        # feriado rende 40% de um dia comum — regime próprio, não anomalia
        self.ajustes = {d: 0.4 for d in _feriados_ate(dt.date(2026, 1, 5), 700)}

    def test_feriado_normal_nao_alarma_apesar_de_cair_60_por_cento(self):
        regs = serie(SEGUNDA, 700, por_dia_semana=FRACO_NO_FIM_DE_SEMANA,
                     ajustes=self.ajustes)
        v = _veredito(regs, self.cal, (), dt.date(2027, 9, 7))
        self.assertEqual(v.regime, "feriado")
        self.assertEqual(v.status, "ok")

    def test_feriado_anormal_alarma_comparado_com_os_outros_feriados(self):
        ajustes = dict(self.ajustes)
        ajustes[dt.date(2027, 9, 7)] = 0.4 * 0.5      # metade do feriado esperado
        regs = serie(SEGUNDA, 700, por_dia_semana=FRACO_NO_FIM_DE_SEMANA,
                     ajustes=ajustes)
        v = _veredito(regs, self.cal, (), dt.date(2027, 9, 7))
        self.assertEqual(v.status, "fora")
        self.assertEqual(v.regime, "feriado")
        self.assertEqual(v.direcao, "queda")

    def test_sem_regime_o_mesmo_feriado_comum_viraria_alarme_falso(self):
        """A prova de que o regime de feriado paga o próprio custo."""
        regs = serie(SEGUNDA, 700, por_dia_semana=FRACO_NO_FIM_DE_SEMANA,
                     ajustes=self.ajustes)
        cego = Calendario(nacionais=False)
        v = _veredito(regs, cego, (), dt.date(2027, 9, 7))
        self.assertEqual(v.status, "fora")


class TestSupressao(unittest.TestCase):
    """Alarme esperado é ruído: evento declarado não acorda ninguém."""

    def setUp(self):
        self.cal = Calendario()
        self.bf = evento("Black Friday", dt.date(2026, 11, 27), dt.date(2026, 11, 29))
        self.regs = serie(SEGUNDA, 400, por_dia_semana=FRACO_NO_FIM_DE_SEMANA,
                          ajustes={dt.date(2026, 11, 27): 3.0,
                                   dt.date(2026, 11, 28): 2.2,
                                   dt.date(2026, 11, 29): 1.9})

    def test_sem_declarar_o_evento_a_black_friday_alarma(self):
        eps = agrupar(varrer(self.regs, self.cal, ()))
        self.assertTrue(any(e.inicio == dt.date(2026, 11, 27) for e in eps))

    def test_declarado_o_evento_some_dos_episodios(self):
        eps = agrupar(varrer(self.regs, self.cal, [self.bf]))
        self.assertFalse(any(e.inicio == dt.date(2026, 11, 27) for e in eps))

    def test_dia_de_evento_fica_marcado_como_suprimido_e_diz_o_motivo(self):
        v = _veredito(self.regs, self.cal, [self.bf], dt.date(2026, 11, 28))
        self.assertEqual(v.status, "suprimido")
        self.assertIn("Black Friday", v.motivo)

    def test_supressao_termina_junto_com_o_evento(self):
        v = _veredito(self.regs, self.cal, [self.bf], dt.date(2026, 11, 30))
        self.assertNotEqual(v.status, "suprimido")


class TestSemBaseParaJulgar(unittest.TestCase):

    def test_historico_curto_devolve_sem_base_e_nao_chuta(self):
        cal = Calendario()
        regs = serie(SEGUNDA, 30, ajustes={dt.date(2026, 1, 30): 0.2})
        v = _veredito(regs, cal, (), dt.date(2026, 1, 30))
        self.assertEqual(v.status, "sem_base")
        self.assertIn("sem base para julgar", v.motivo)
        self.assertEqual(v.esperado, 0.0)

    def test_sem_base_nunca_entra_em_episodio(self):
        cal = Calendario()
        regs = serie(SEGUNDA, 30, ajustes={dt.date(2026, 1, 30): 0.2})
        self.assertEqual(agrupar(varrer(regs, cal, ())), [])

    def test_com_historico_o_mesmo_dia_passa_a_ser_julgado(self):
        cal = Calendario()
        regs = serie(SEGUNDA, 300, ajustes={dt.date(2026, 9, 30): 0.2})
        v = _veredito(regs, cal, (), dt.date(2026, 9, 30))
        self.assertEqual(v.status, "fora")


class TestContexto(unittest.TestCase):
    """O que mais variou junto separa problema de tráfego de problema de conversão."""

    def setUp(self):
        self.cal = Calendario()
        self.alvo = dt.date(2026, 9, 16)

    def _serie(self, fator_vendas, fator_visitas):
        regs = serie(SEGUNDA, 300, por_dia_semana=FRACO_NO_FIM_DE_SEMANA)
        saida = []
        for r in regs:
            if r.data == self.alvo:
                saida.append(Registro(r.data, round(r.vendas * fator_vendas),
                                      round(r.visitas * fator_visitas)))
            else:
                saida.append(r)
        return saida

    def test_vendas_e_visitas_caindo_junto_e_diagnostico_de_trafego(self):
        v = _veredito(self._serie(0.5, 0.5), self.cal, (), self.alvo)
        self.assertEqual(v.status, "fora")
        self.assertEqual(v.contexto["diagnostico"], "trafego")

    def test_vendas_caindo_com_visitas_normais_e_diagnostico_de_conversao(self):
        v = _veredito(self._serie(0.5, 1.0), self.cal, (), self.alvo)
        self.assertEqual(v.status, "fora")
        self.assertEqual(v.contexto["diagnostico"], "conversao")

    def test_a_notificacao_carrega_esperado_realizado_e_base_da_conta(self):
        regs = self._serie(0.5, 0.5)
        ep = agrupar(varrer(regs, self.cal, ()))[0]
        texto = "\n".join(formatar(ep))
        self.assertIn("esperado", texto)
        self.assertIn("base da conta", texto)
        self.assertIn("trafego", texto)
        self.assertIn("destinatario", texto)


class TestIngenuo(unittest.TestCase):
    """O detector de média móvel existe aqui só para servir de régua."""

    def test_ingenuo_dispara_no_domingo_e_o_bom_nao(self):
        cal = Calendario()
        regs = serie(SEGUNDA, 300, por_dia_semana=FRACO_NO_FIM_DE_SEMANA)
        domingos = {a.data for a in ingenuo(regs) if a.data.weekday() == 6}
        self.assertGreater(len(domingos), 30)
        self.assertEqual(agrupar(varrer(regs, cal, ())), [])

    def test_ingenuo_nao_opina_antes_de_encher_a_janela(self):
        regs = serie(SEGUNDA, 60)
        primeiras = [r.data for r in regs[:28]]
        self.assertFalse(any(a.data in primeiras for a in ingenuo(regs, janela=28)))


def _feriados_ate(inicio, dias):
    cal = Calendario()
    return [inicio + dt.timedelta(days=i) for i in range(dias)
            if cal.eh_feriado(inicio + dt.timedelta(days=i))]


if __name__ == "__main__":
    unittest.main()
