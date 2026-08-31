# -*- coding: utf-8 -*-
"""Fábricas de séries sintéticas para os testes — nada de arquivo nem de rede."""
from __future__ import annotations

import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from anomalia.registro import Registro  # noqa: E402


def serie(inicio: dt.date, dias: int, por_dia_semana=None, por_dia_mes=None,
          base: int = 1000, visitas: int = 20000, ajustes=None):
    """Série diária determinística e sem ruído.

    `por_dia_semana` e `por_dia_mes` são multiplicadores; `ajustes` é um dict
    data -> multiplicador aplicado por último (para plantar anomalia).
    """
    por_dia_semana = por_dia_semana or {}
    por_dia_mes = por_dia_mes or {}
    ajustes = ajustes or {}
    saida = []
    for i in range(dias):
        d = inicio + dt.timedelta(days=i)
        v = (base * por_dia_semana.get(d.weekday(), 1.0)
             * por_dia_mes.get(d.day, 1.0) * ajustes.get(d, 1.0))
        saida.append(Registro(d, round(v), visitas))
    return saida


def evento(nome, inicio: dt.date, fim: dt.date) -> dict:
    return {"nome": nome, "inicio": inicio, "fim": fim}
