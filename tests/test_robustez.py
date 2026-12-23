# -*- coding: utf-8 -*-
"""Robustez: a mesma medição em várias seeds, sem depender de uma favorável."""
from __future__ import annotations

import unittest

import apoio  # noqa: F401

from anomalia import dados as base
from anomalia.robustez import INGENUO, medir, resumir


class TestRobustez(unittest.TestCase):
    def test_seed_diferente_gera_ruido_diferente(self):
        a, b = base.gerar(1), base.gerar(2)
        self.assertEqual([r.data for r in a], [r.data for r in b])
        self.assertNotEqual([r.vendas for r in a], [r.vendas for r in b])

    def test_sem_argumento_continua_na_seed_do_demo(self):
        self.assertEqual([r.vendas for r in base.gerar()],
                         [r.vendas for r in base.gerar(base.SEED)])

    def test_seed_do_demo_reproduz_o_placar_publicado(self):
        alertas, precisao, cobertura = medir(base.SEED)["completo"]
        self.assertEqual((alertas, precisao, cobertura), (8, 0.625, 1.0))

    def test_completo_ganha_do_ingenuo_e_de_cada_mutilacao_na_mediana(self):
        r = resumir([medir(s) for s in range(1, 6)])
        completo = r["completo"]["precisao"]
        for rotulo in r:
            if rotulo != "completo":
                self.assertGreater(completo, r[rotulo]["precisao"], rotulo)
        self.assertLess(r[INGENUO]["precisao"], 0.10)

    def test_resumo_traz_mediana_extremos_e_cobertura(self):
        medidas = [{"x": (4, 0.2, 1.0)}, {"x": (6, 0.9, 0.8)}, {"x": (5, 0.5, 1.0)}]
        self.assertEqual(resumir(medidas)["x"], {
            "alertas": 5, "precisao": 0.5, "precisao_min": 0.2, "precisao_max": 0.9,
            "cobertura_total": 2, "seeds": 3})

    def test_resumo_vazio_e_erro(self):
        with self.assertRaises(ValueError):
            resumir([])


if __name__ == "__main__":
    unittest.main()
