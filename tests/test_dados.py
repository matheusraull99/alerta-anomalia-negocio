# -*- coding: utf-8 -*-
"""A base fictícia: leitura do CSV, sazonalidade plantada e nada de rede."""
from __future__ import annotations

import datetime as dt
import io
import pathlib
import unittest

import apoio  # noqa: F401

from anomalia import dados as base
from anomalia.calendario import Calendario
from anomalia.equivalentes import em_evento
from anomalia.registro import Registro, carregar_csv
from anomalia.robusta import mediana

CSV = pathlib.Path(__file__).parent.parent / "dados" / "vendas.csv"


class TestRegistro(unittest.TestCase):

    def test_conversao_e_vendas_sobre_visitas(self):
        self.assertAlmostEqual(Registro(dt.date(2026, 1, 5), 50, 1000).conversao, 0.05)

    def test_visitas_zero_nao_explode(self):
        self.assertEqual(Registro(dt.date(2026, 1, 5), 0, 0).conversao, 0.0)


class TestCsv(unittest.TestCase):

    def test_le_o_csv_versionado_em_ordem_de_data(self):
        regs = carregar_csv(CSV)
        self.assertEqual(len(regs), 548)
        self.assertEqual(regs[0].data, base.INICIO)
        self.assertEqual(regs[-1].data, base.FIM)
        self.assertEqual([r.data for r in regs], sorted(r.data for r in regs))

    def test_csv_bate_com_o_gerador(self):
        """O arquivo versionado é reprodutível a partir da seed."""
        do_arquivo = [(r.data, r.vendas, r.visitas) for r in carregar_csv(CSV)]
        do_codigo = [(r.data, r.vendas, r.visitas) for r in base.gerar()]
        self.assertEqual(do_arquivo, do_codigo)


class TestSazonalidadePlantada(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.regs = base.gerar()
        cls.cal = Calendario()
        cls.normais = [r for r in cls.regs
                       if not cls.cal.eh_feriado(r.data)
                       and em_evento(r.data, base.EVENTOS) is None]

    def _por_semana(self, dia_semana):
        return mediana([r.vendas for r in self.normais
                        if r.data.weekday() == dia_semana])

    def test_domingo_vende_bem_menos_que_segunda(self):
        self.assertLess(self._por_semana(6), self._por_semana(0) * 0.85)

    def test_dia_5_tem_pico_de_pagamento(self):
        dia5 = mediana([r.vendas for r in self.normais if r.data.day == 5])
        dia20 = mediana([r.vendas for r in self.normais if r.data.day == 20])
        self.assertGreater(dia5, dia20 * 1.1)

    def test_feriado_rende_menos_que_dia_comum(self):
        feriado = mediana([r.vendas for r in self.regs if self.cal.eh_feriado(r.data)])
        comum = mediana([r.vendas for r in self.normais])
        self.assertLess(feriado, comum * 0.7)

    def test_gabarito_tem_duas_sustentadas_e_tres_picos(self):
        tipos = [g["tipo"] for g in base.GABARITO]
        self.assertEqual(tipos.count("sustentada"), 2)
        self.assertEqual(tipos.count("pico"), 3)

    def test_uma_das_anomalias_cai_em_feriado(self):
        em_feriado = [g for g in base.GABARITO if self.cal.eh_feriado(g["inicio"])]
        self.assertEqual(len(em_feriado), 1)


class TestSemRede(unittest.TestCase):
    """Nada no pacote abre socket: o modo simulado é o único modo."""

    def test_nenhum_modulo_importa_rede(self):
        proibidos = ("import socket", "import requests", "urllib.request",
                     "http.client", "smtplib")
        pasta = pathlib.Path(__file__).parent.parent / "anomalia"
        for arquivo in sorted(pasta.glob("*.py")):
            texto = io.open(arquivo, encoding="utf-8").read()
            for termo in proibidos:
                self.assertNotIn(termo, texto, "%s importa %s" % (arquivo.name, termo))

    def test_o_demo_tambem_nao_importa_rede(self):
        demo = pathlib.Path(__file__).parent.parent / "demo.py"
        texto = io.open(demo, encoding="utf-8").read()
        for termo in ("socket", "requests", "urllib", "smtplib"):
            self.assertNotIn(termo, texto)


if __name__ == "__main__":
    unittest.main()
