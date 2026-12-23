# -*- coding: utf-8 -*-
"""Base fictícia com seed fixa: 18 meses diários com sazonalidade dupla.

A série imita um e-commerce brasileiro: segunda vende ~40% mais que domingo,
os dias 5-7 têm pico de pagamento, feriado nacional derruba tudo, Black
Friday explode e o fim do mês murcha. Sobre esse chão são plantadas 5
anomalias (2 sustentadas e 3 picos, um deles em pleno feriado), com o
gabarito guardado para medir o detector.

`python -m anomalia.dados` regrava dados/vendas.csv, dados/eventos.json e
dados/gabarito.json. Nada aqui toca rede.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import pathlib
import random

from .calendario import Calendario
from .registro import Registro

SEED = 20261218
INICIO = dt.date(2025, 6, 1)
FIM = dt.date(2026, 11, 30)

VISITAS_BASE = 24000.0
CONVERSAO_BASE = 0.042
TENDENCIA_DIA = 0.00018          # ~10% de crescimento em 18 meses

FATOR_SEMANA = {0: 1.05, 1: 1.02, 2: 1.00, 3: 1.00, 4: 1.05, 5: 0.85, 6: 0.75}
FATOR_DIA_MES = {5: 1.25, 6: 1.12, 7: 1.06, 29: 0.95, 30: 0.94, 31: 0.93}
FERIADO_VISITAS = 0.75
FERIADO_CONVERSAO = 0.73

# Eventos DECLARADOS: o time sabe que vão acontecer, então alarme ali é ruído.
EVENTOS = [
    {"nome": "Black Friday 2025", "inicio": dt.date(2025, 11, 28),
     "fim": dt.date(2025, 12, 1)},
    {"nome": "mudanca de tabela de precos", "inicio": dt.date(2026, 7, 13),
     "fim": dt.date(2026, 7, 15)},
    {"nome": "Black Friday 2026", "inicio": dt.date(2026, 11, 27),
     "fim": dt.date(2026, 11, 30)},
]

# Anomalias plantadas (o gabarito): o que um detector honesto tem que achar.
GABARITO = [
    {"nome": "gateway de pagamento fora do ar", "tipo": "pico",
     "inicio": dt.date(2025, 10, 8), "fim": dt.date(2025, 10, 8),
     "visitas": 1.0, "conversao": 0.45},
    {"nome": "campanha de trafego pausada por engano", "tipo": "sustentada",
     "inicio": dt.date(2026, 3, 9), "fim": dt.date(2026, 3, 11),
     "visitas": 0.66, "conversao": 1.0},
    {"nome": "post viral", "tipo": "pico",
     "inicio": dt.date(2026, 5, 19), "fim": dt.date(2026, 5, 19),
     "visitas": 1.85, "conversao": 0.95},
    {"nome": "bug no checkout", "tipo": "sustentada",
     "inicio": dt.date(2026, 8, 11), "fim": dt.date(2026, 8, 14),
     "visitas": 1.0, "conversao": 0.62},
    {"nome": "queda anormal no feriado da Independencia", "tipo": "pico",
     "inicio": dt.date(2026, 9, 7), "fim": dt.date(2026, 9, 7),
     "visitas": 1.0, "conversao": 0.55},
]

_LIFT_EVENTO = {
    # dia relativo ao início do evento -> (fator visitas, fator conversão)
    "Black Friday 2025": {0: (1.9, 1.5), 1: (1.3, 1.1)},
    "Black Friday 2026": {0: (1.9, 1.5), 1: (1.3, 1.1)},
    "mudanca de tabela de precos": {0: (1.0, 1.35), 1: (1.0, 1.35), 2: (1.0, 1.30)},
}


def gerar(seed: int = SEED) -> list:
    """Gera a série diária completa, sempre igual para a mesma seed."""
    rng = random.Random(seed)
    cal = Calendario()
    registros = []
    dia = INICIO
    indice = 0
    while dia <= FIM:
        visitas = (VISITAS_BASE * FATOR_SEMANA[dia.weekday()]
                   * FATOR_DIA_MES.get(dia.day, 1.0)
                   * (1.0 + TENDENCIA_DIA * indice)
                   * (1.0 + rng.gauss(0.0, 0.04)))
        conversao = CONVERSAO_BASE * (1.0 + rng.gauss(0.0, 0.03))
        if cal.eh_feriado(dia):
            visitas *= FERIADO_VISITAS
            conversao *= FERIADO_CONVERSAO
        for ev in EVENTOS:
            if ev["inicio"] <= dia <= ev["fim"]:
                fv, fc = _LIFT_EVENTO[ev["nome"]].get(
                    (dia - ev["inicio"]).days, (1.0, 1.0))
                visitas *= fv
                conversao *= fc
        for g in GABARITO:
            if g["inicio"] <= dia <= g["fim"]:
                visitas *= g["visitas"]
                conversao *= g["conversao"]
        visitas_int = max(1, round(visitas))
        vendas = max(0, round(visitas_int * conversao))
        registros.append(Registro(dia, vendas, visitas_int))
        dia += dt.timedelta(days=1)
        indice += 1
    return registros


def salvar(pasta="dados") -> None:
    """Regrava as amostras fictícias versionadas no repositório."""
    pasta = pathlib.Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / "vendas.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["data", "vendas", "visitas"])
        for r in gerar():
            w.writerow([r.data.isoformat(), r.vendas, r.visitas])
    with open(pasta / "eventos.json", "w", encoding="utf-8") as f:
        json.dump([{"nome": e["nome"], "inicio": e["inicio"].isoformat(),
                    "fim": e["fim"].isoformat()} for e in EVENTOS],
                  f, ensure_ascii=False, indent=2)
    with open(pasta / "gabarito.json", "w", encoding="utf-8") as f:
        json.dump([{"nome": g["nome"], "tipo": g["tipo"],
                    "inicio": g["inicio"].isoformat(),
                    "fim": g["fim"].isoformat()} for g in GABARITO],
                  f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    salvar()
    print("dados/vendas.csv, eventos.json e gabarito.json regravados (seed %d)" % SEED)
