# -*- coding: utf-8 -*-
"""Calendário de feriados nacionais brasileiros.

Feriados fixos + os móveis derivados da Páscoa (algoritmo de Meeus/Butcher,
válido no calendário gregoriano) — a mesma lógica do projeto 18 desta série
(rpa-scheduler-resiliente), reaproveitada aqui porque anomalia de negócio
começa por saber que dia é hoje.
"""
from __future__ import annotations

import datetime as _dt
from typing import Dict, Optional

SEGUNDA, TERCA, QUARTA, QUINTA, SEXTA, SABADO, DOMINGO = range(7)

NOMES_DIA = ["segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo"]

FERIADOS_FIXOS: Dict[tuple, str] = {
    (1, 1): "Confraternizacao Universal",
    (4, 21): "Tiradentes",
    (5, 1): "Dia do Trabalho",
    (9, 7): "Independencia do Brasil",
    (10, 12): "Nossa Senhora Aparecida",
    (11, 2): "Finados",
    (11, 15): "Proclamacao da Republica",
    (11, 20): "Consciencia Negra",
    (12, 25): "Natal",
}


def domingo_de_pascoa(ano: int) -> _dt.date:
    """Domingo de Páscoa pelo algoritmo de Meeus/Butcher (gregoriano)."""
    a = ano % 19
    b, c = divmod(ano, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes, dia = divmod(h + l - 7 * m + 114, 31)
    return _dt.date(ano, mes, dia + 1)


def feriados_moveis(ano: int) -> Dict[_dt.date, str]:
    """Feriados que dependem da Páscoa."""
    pascoa = domingo_de_pascoa(ano)
    return {
        pascoa - _dt.timedelta(days=48): "Carnaval (segunda)",
        pascoa - _dt.timedelta(days=47): "Carnaval",
        pascoa - _dt.timedelta(days=2): "Sexta-feira Santa",
        pascoa: "Pascoa",
        pascoa + _dt.timedelta(days=60): "Corpus Christi",
    }


class Calendario:
    """Sabe dizer se um dia é feriado e qual.

    `feriados_locais` acrescenta datas próprias (feriado municipal, recesso da
    empresa). `nacionais=False` desliga os feriados brasileiros — serve para
    negócio que não fecha em feriado e, no demo, para medir quanto o regime de
    feriado vale em precisão (ablação).
    """

    def __init__(self, feriados_locais: Optional[Dict[_dt.date, str]] = None,
                 nacionais: bool = True):
        self.feriados_locais = dict(feriados_locais or {})
        self.nacionais = nacionais
        self._cache_ano: Dict[int, Dict[_dt.date, str]] = {}

    def feriados_do_ano(self, ano: int) -> Dict[_dt.date, str]:
        if ano not in self._cache_ano:
            mapa: Dict[_dt.date, str] = {}
            if self.nacionais:
                for (mes, dia), nome in FERIADOS_FIXOS.items():
                    mapa[_dt.date(ano, mes, dia)] = nome
                mapa.update(feriados_moveis(ano))
            self._cache_ano[ano] = mapa
        mapa = dict(self._cache_ano[ano])
        mapa.update({d: n for d, n in self.feriados_locais.items() if d.year == ano})
        return mapa

    def nome_do_feriado(self, dia: _dt.date) -> Optional[str]:
        return self.feriados_do_ano(dia.year).get(dia)

    def eh_feriado(self, dia: _dt.date) -> bool:
        return self.nome_do_feriado(dia) is not None
