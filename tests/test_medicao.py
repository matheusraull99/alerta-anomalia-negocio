# -*- coding: utf-8 -*-
"""Placar e ablação: o detector medido contra o gabarito da base fictícia."""
from __future__ import annotations

import datetime as dt
import unittest

import apoio  # noqa: F401

from anomalia import dados as base
from anomalia.calendario import Calendario
from anomalia.detector import ALARME, agrupar, ingenuo, varrer
from anomalia.medicao import ablacao, placar, placar_ingenuo


class Falso:
    """Episódio mínimo — o placar só precisa de início e fim."""

    def __init__(self, inicio, fim=None):
        self.inicio = inicio
        self.fim = fim or inicio


GABARITO = [{"inicio": dt.date(2026, 3, 9), "fim": dt.date(2026, 3, 11)},
            {"inicio": dt.date(2026, 8, 11), "fim": dt.date(2026, 8, 14)}]


class TestPlacar(unittest.TestCase):

    def test_acerto_por_intersecao_de_um_dia_ja_conta(self):
        p = placar([Falso(dt.date(2026, 3, 11))], GABARITO)
        self.assertEqual(p["verdadeiros"], 1)
        self.assertEqual(p["precisao"], 1.0)
        self.assertEqual(p["cobertura"], 0.5)

    def test_alerta_fora_do_gabarito_e_falso_positivo(self):
        p = placar([Falso(dt.date(2026, 5, 1))], GABARITO)
        self.assertEqual(p["falsos_positivos"], 1)
        self.assertEqual(p["precisao"], 0.0)

    def test_cobertura_cheia_com_as_duas_anomalias_achadas(self):
        p = placar([Falso(dt.date(2026, 3, 10)), Falso(dt.date(2026, 8, 12))],
                   GABARITO)
        self.assertEqual(p["cobertura"], 1.0)
        self.assertEqual(p["encontradas"], 2)

    def test_detector_mudo_tem_cobertura_zero(self):
        p = placar([], GABARITO)
        self.assertEqual(p["cobertura"], 0.0)
        self.assertEqual(p["detectados"], 0)


class TestBaseFicticia(unittest.TestCase):
    """A base de 18 meses é determinística e o detector acha o que foi plantado."""

    @classmethod
    def setUpClass(cls):
        cls.registros = base.gerar()
        cls.cal = Calendario()
        cls.episodios = agrupar(varrer(cls.registros, cls.cal, base.EVENTOS))
        cls.placar = placar(cls.episodios, base.GABARITO)

    def test_seed_fixa_gera_sempre_a_mesma_serie(self):
        outra = base.gerar()
        self.assertEqual([(r.data, r.vendas, r.visitas) for r in self.registros],
                         [(r.data, r.vendas, r.visitas) for r in outra])

    def test_cobertura_cheia_das_cinco_anomalias_plantadas(self):
        self.assertEqual(self.placar["encontradas"], len(base.GABARITO))
        self.assertEqual(self.placar["cobertura"], 1.0)

    def test_as_duas_sustentadas_viram_alarme_e_nenhuma_outra(self):
        alarmes = [e for e in self.episodios if e.nivel == ALARME]
        self.assertEqual(len(alarmes), 2)
        for ep in alarmes:
            casa = any(g["inicio"] <= ep.fim and ep.inicio <= g["fim"]
                       and g["tipo"] == "sustentada" for g in base.GABARITO)
            self.assertTrue(casa, "alarme fora do gabarito: %s" % ep.inicio)

    def test_a_anomalia_em_feriado_e_pega_no_regime_de_feriado(self):
        alvo = dt.date(2026, 9, 7)
        achado = [e for e in self.episodios if e.inicio <= alvo <= e.fim]
        self.assertEqual(len(achado), 1)
        self.assertEqual(achado[0].dias[0].regime, "feriado")

    def test_a_queda_de_trafego_e_a_de_conversao_sao_diagnosticadas_certo(self):
        """Campanha pausada = tráfego; bug no checkout = conversão."""
        por_inicio = {e.inicio: e for e in self.episodios}
        trafego = por_inicio[dt.date(2026, 3, 9)]
        conversao = por_inicio[dt.date(2026, 8, 11)]
        self.assertEqual(trafego.dias[-1].contexto["diagnostico"], "trafego")
        self.assertEqual(conversao.dias[-1].contexto["diagnostico"], "conversao")

    def test_nenhum_dia_de_evento_declarado_vira_alerta(self):
        for ep in self.episodios:
            for v in ep.dias:
                for ev in base.EVENTOS:
                    self.assertFalse(ev["inicio"] <= v.data <= ev["fim"])

    def test_o_detector_bom_ganha_do_ingenuo_em_precisao(self):
        pi = placar_ingenuo(ingenuo(self.registros), base.GABARITO)
        self.assertGreater(self.placar["precisao"], pi["precisao"] * 5)
        self.assertLess(len(self.episodios), pi["detectados"] / 10)

    def test_ablacao_mostra_cada_peca_valendo_precisao(self):
        linhas = dict(ablacao(self.registros, base.EVENTOS, base.GABARITO))
        completo = linhas["completo"]["precisao"]
        for rotulo, p in linhas.items():
            if rotulo == "completo":
                continue
            self.assertLess(p["precisao"], completo,
                            "desligar '%s' deveria piorar a precisao" % rotulo)
            self.assertEqual(p["cobertura"], 1.0)


if __name__ == "__main__":
    unittest.main()
