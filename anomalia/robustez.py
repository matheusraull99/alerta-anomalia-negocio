# -*- coding: utf-8 -*-
"""Repete a medição em muitas seeds: um placar só, com 5 anomalias, é sorte.

O demo usa uma seed fixa, e com 5 anomalias plantadas um alerta a mais ou a
menos muda a precisão em vários pontos. Aqui a mesma base é gerada com ruídos
diferentes e o que se reporta é a distribuição: mediana e extremos.

As anomalias, os feriados e os eventos são sempre os mesmos. O que muda é só o
ruído diário de visitas e conversão.
"""
from __future__ import annotations

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from statistics import median

from .dados import EVENTOS, GABARITO, gerar
from .detector import ingenuo
from .medicao import ablacao, placar_ingenuo

INGENUO = "media movel 28 dias"


def medir(seed: int) -> dict:
    """{variante: (alertas, precisao, cobertura)} para uma seed."""
    registros = gerar(seed)
    p = placar_ingenuo(ingenuo(registros), GABARITO)
    saida = {INGENUO: (p["detectados"], p["precisao"], p["cobertura"])}
    for rotulo, p in ablacao(registros, EVENTOS, GABARITO):
        saida[rotulo] = (p["detectados"], p["precisao"], p["cobertura"])
    return saida


def resumir(medidas) -> dict:
    """Mediana e extremos de cada variante, na ordem em que foram medidas."""
    if not medidas:
        raise ValueError("nenhuma medida para resumir")
    resumo = {}
    for rotulo in medidas[0]:
        alertas, precisoes, coberturas = zip(*(m[rotulo] for m in medidas))
        resumo[rotulo] = {
            "alertas": median(alertas),
            "precisao": median(precisoes),
            "precisao_min": min(precisoes),
            "precisao_max": max(precisoes),
            "cobertura_total": sum(c == 1.0 for c in coberturas),
            "seeds": len(medidas),
        }
    return resumo


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--seeds", type=int, default=100, help="quantas seeds, de 1 a N")
    p.add_argument("--processos", type=int, default=min(4, os.cpu_count() or 1))
    args = p.parse_args(argv)
    if args.seeds < 1 or args.processos < 1:
        p.error("--seeds e --processos precisam ser pelo menos 1")

    seeds = range(1, args.seeds + 1)
    if args.processos == 1:
        medidas = [medir(s) for s in seeds]
    else:
        with ProcessPoolExecutor(args.processos) as pool:
            medidas = list(pool.map(medir, seeds, chunksize=5))

    print("%d seeds | precisao: mediana (menor a maior)" % args.seeds)
    for rotulo, r in resumir(medidas).items():
        print("  %-26s alertas %5.1f | precisao %5.1f%% (%.1f%% a %.1f%%) | cobertura cheia em %d de %d"
              % (rotulo, r["alertas"], r["precisao"] * 100, r["precisao_min"] * 100,
                 r["precisao_max"] * 100, r["cobertura_total"], r["seeds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
