# -*- coding: utf-8 -*-
"""O ponto diário da série de negócio: data, vendas e visitas."""
from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass


@dataclass(frozen=True)
class Registro:
    """Um dia da série. `vendas` em pedidos fechados, `visitas` em sessões."""

    data: dt.date
    vendas: int
    visitas: int

    @property
    def conversao(self) -> float:
        return self.vendas / self.visitas if self.visitas else 0.0


def carregar_csv(caminho) -> list:
    """Lê a série de um CSV com cabeçalho data,vendas,visitas."""
    registros = []
    with open(caminho, encoding="utf-8", newline="") as f:
        for linha in csv.DictReader(f):
            registros.append(Registro(
                data=dt.date.fromisoformat(linha["data"]),
                vendas=int(linha["vendas"]),
                visitas=int(linha["visitas"]),
            ))
    return sorted(registros, key=lambda r: r.data)
