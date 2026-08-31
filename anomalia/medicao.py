# -*- coding: utf-8 -*-
"""Medição do próprio detector contra as anomalias plantadas.

Detector sem taxa de acerto conhecida é decoração: a base fictícia guarda o
gabarito do que foi plantado, e o placar diz quantas anomalias reais o robô
achou (cobertura) e quantos dos alertas dele eram reais (precisão).

A ablação vai além do placar: desliga uma peça por vez (dia do mês, regime de
feriado, supressão de evento) e remede. É assim que se descobre se uma regra
paga o próprio custo ou só está ali porque pareceu inteligente.
"""
from __future__ import annotations

from .calendario import Calendario
from .detector import agrupar, varrer


def _intersecta(inicio_a, fim_a, inicio_b, fim_b) -> bool:
    return inicio_a <= fim_b and inicio_b <= fim_a


def placar(episodios, gabarito) -> dict:
    """Casa episódios detectados com as anomalias plantadas (por interseção)."""
    encontradas = set()
    verdadeiros = 0
    for ep in episodios:
        casada = None
        for i, g in enumerate(gabarito):
            if _intersecta(ep.inicio, ep.fim, g["inicio"], g["fim"]):
                casada = i
                break
        if casada is None:
            continue
        verdadeiros += 1
        encontradas.add(casada)
    detectados = len(episodios)
    return {
        "detectados": detectados,
        "verdadeiros": verdadeiros,
        "falsos_positivos": detectados - verdadeiros,
        "plantadas": len(gabarito),
        "encontradas": len(encontradas),
        "precisao": verdadeiros / detectados if detectados else 1.0,
        "cobertura": len(encontradas) / len(gabarito) if gabarito else 1.0,
    }


def placar_ingenuo(alarmes, gabarito) -> dict:
    """O mesmo placar para o detector ingênuo (cada alarme é um dia solto)."""
    encontradas = set()
    verdadeiros = 0
    for a in alarmes:
        casada = None
        for i, g in enumerate(gabarito):
            if g["inicio"] <= a.data <= g["fim"]:
                casada = i
                break
        if casada is None:
            continue
        verdadeiros += 1
        encontradas.add(casada)
    detectados = len(alarmes)
    return {
        "detectados": detectados,
        "verdadeiros": verdadeiros,
        "falsos_positivos": detectados - verdadeiros,
        "plantadas": len(gabarito),
        "encontradas": len(encontradas),
        "precisao": verdadeiros / detectados if detectados else 1.0,
        "cobertura": len(encontradas) / len(gabarito) if gabarito else 1.0,
    }


def ablacao(registros, eventos, gabarito) -> list:
    """Placar do detector completo e das versões com uma peça desligada.

    Devolve uma lista de (rótulo, placar), na ordem em que faz sentido ler:
    o detector inteiro primeiro, depois cada mutilação. Cada linha responde
    "quanto essa regra vale?" em precisão, não em opinião.
    """
    cal = Calendario()
    cego = Calendario(nacionais=False)
    variantes = [
        ("completo", cal, eventos, True),
        ("sem fator do dia do mes", cal, eventos, False),
        ("sem regime de feriado", cego, eventos, True),
        ("sem supressao de evento", cal, (), True),
    ]
    saida = []
    for rotulo, calendario, evs, usar_dia_mes in variantes:
        episodios = agrupar(varrer(registros, calendario, evs, usar_dia_mes))
        saida.append((rotulo, placar(episodios, gabarito)))
    return saida
