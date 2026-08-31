# -*- coding: utf-8 -*-
"""Mediana, MAD, faixa e escore robusto — a estatística que ignora o ponto extremo."""
from __future__ import annotations

import unittest

import apoio  # noqa: F401

from anomalia.robusta import escore, faixa, mad, mediana


class TestMediana(unittest.TestCase):

    def test_impar_e_par(self):
        self.assertEqual(mediana([3, 1, 2]), 2.0)
        self.assertEqual(mediana([4, 1, 3, 2]), 2.5)

    def test_lista_vazia_explode(self):
        """Silêncio aqui esconde bug: sem dado não existe mediana."""
        with self.assertRaises(ValueError):
            mediana([])


class TestMad(unittest.TestCase):

    def test_valor_conhecido(self):
        # mediana 6; desvios |x-6| = 4,2,0,2,14 -> mediana 2
        self.assertEqual(mad([2, 4, 6, 8, 20]), 2.0)

    def test_serie_constante_tem_mad_zero(self):
        self.assertEqual(mad([7, 7, 7, 7]), 0.0)

    def test_mad_ignora_o_ponto_extremo_e_o_desvio_padrao_nao(self):
        """O motivo de o detector usar MAD: uma Black Friday no histórico."""
        limpo = [100, 101, 99, 100, 102, 98]
        sujo = limpo + [900]
        self.assertLessEqual(abs(mad(sujo) - mad(limpo)), 1.0)
        media_limpa = sum(limpo) / len(limpo)
        media_suja = sum(sujo) / len(sujo)
        self.assertGreater(media_suja - media_limpa, 100)


class TestFaixa(unittest.TestCase):

    def test_faixa_e_simetrica_em_torno_da_mediana(self):
        baixo, med, alto = faixa([100, 102, 98, 101, 99])
        self.assertEqual(med, 100.0)
        self.assertAlmostEqual(med - baixo, alto - med)

    def test_dia_normal_cai_dentro_e_anomalia_cai_fora(self):
        historico = [1000, 1020, 980, 1010, 990, 1005, 995]
        baixo, _, alto = faixa(historico)
        self.assertTrue(baixo <= 1015 <= alto)
        self.assertFalse(baixo <= 500 <= alto)

    def test_mad_zero_usa_margem_relativa_em_vez_de_zero(self):
        """Sem isso, série constante acusaria 1 unidade de variação como anomalia."""
        baixo, med, alto = faixa([500, 500, 500, 500])
        self.assertLess(baixo, med)
        self.assertGreater(alto, med)
        self.assertTrue(baixo <= 501 <= alto)


class TestEscore(unittest.TestCase):

    def test_valor_na_mediana_tem_escore_zero(self):
        self.assertEqual(escore(100, [98, 100, 102]), 0.0)

    def test_sinal_acompanha_a_direcao(self):
        base = [100, 102, 98, 101, 99]
        self.assertGreater(escore(140, base), 0)
        self.assertLess(escore(60, base), 0)

    def test_escore_cresce_com_a_distancia(self):
        base = [100, 102, 98, 101, 99]
        self.assertGreater(escore(200, base), escore(120, base))


if __name__ == "__main__":
    unittest.main()
