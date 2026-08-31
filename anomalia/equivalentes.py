# -*- coding: utf-8 -*-
"""Seleção dos "hoje equivalentes": o histórico que tem o direito de prever hoje.

Comparar hoje com a média geral é o erro que faz todo detector ingênuo
disparar domingo à noite. Aqui o esperado de uma segunda-feira vem das
segundas anteriores — e, como o dia 5 tem pico de pagamento, cada equivalente
ainda é ajustado pelo fator do seu dia do mês: uma segunda que caiu no dia 5
não pode prever uma segunda dia 23 sem desconto (sazonalidade dupla).

Feriado é regime próprio: não se parece com o dia da semana em que caiu, então
se compara com os feriados anteriores — trazidos ao dia da semana de hoje,
porque feriado no domingo rende menos que feriado na segunda. Dia dentro de
evento declarado (Black Friday, mudança de preço) nunca entra como
equivalente de dia normal.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .robusta import mediana

JANELA = 16            # equivalentes mais recentes que entram na faixa
MINIMO = 8             # abaixo disso o robô diz "sem base para julgar"
JANELA_FERIADO = 12
MINIMO_FERIADO = 6


@dataclass
class Equivalentes:
    """Os valores que têm o direito de prever o dia avaliado."""

    regime: str                      # "normal" ou "feriado"
    valores: List[float]             # já ajustados pelo dia do mês
    datas: List[dt.date] = field(default_factory=list)
    minimo: int = MINIMO

    @property
    def suficiente(self) -> bool:
        return len(self.valores) >= self.minimo


def em_evento(dia: dt.date, eventos) -> Optional[str]:
    """Nome do evento declarado que cobre o dia, ou None."""
    for ev in eventos:
        if ev["inicio"] <= dia <= ev["fim"]:
            return ev["nome"]
    return None


def fatores_dia_mes(registros, cal, eventos, metrica: str = "vendas") -> Dict[int, float]:
    """Fator multiplicativo de cada dia do mês, já sem o efeito do dia da semana.

    Primeiro a mediana da métrica por dia da semana (só dias normais, fora de
    feriado e de evento declarado); depois, para cada dia do mês, a mediana da
    razão valor / mediana-do-seu-dia-da-semana. O dia 5 com pico de pagamento
    sai daqui com fator > 1 sem ninguém precisar declará-lo.
    """
    normais = [r for r in registros
               if not cal.eh_feriado(r.data) and em_evento(r.data, eventos) is None]
    por_semana: Dict[int, list] = {}
    for r in normais:
        por_semana.setdefault(r.data.weekday(), []).append(getattr(r, metrica))
    med_semana = {ds: mediana(vs) for ds, vs in por_semana.items()}
    razoes: Dict[int, list] = {}
    for r in normais:
        base = med_semana[r.data.weekday()]
        if base:
            razoes.setdefault(r.data.day, []).append(getattr(r, metrica) / base)
    return {dia: mediana(rz) for dia, rz in razoes.items()}


def _medianas_semana(registros, dia, cal, eventos, metrica):
    """Mediana da métrica por dia da semana, só dias normais anteriores a `dia`."""
    por_semana: Dict[int, list] = {}
    for r in registros:
        if (r.data < dia and not cal.eh_feriado(r.data)
                and em_evento(r.data, eventos) is None):
            por_semana.setdefault(r.data.weekday(), []).append(getattr(r, metrica))
    return {ds: mediana(vs) for ds, vs in por_semana.items()}


def selecionar(registros, dia: dt.date, cal, eventos, fatores,
               metrica: str = "vendas", usar_dia_mes: bool = True) -> Equivalentes:
    """Equivalentes de `dia` no histórico ANTERIOR a ele — nunca olha o futuro.

    Feriado devolve os últimos feriados, trazidos ao dia da semana de hoje;
    dia normal devolve os últimos dias do mesmo dia da semana, cada um
    multiplicado por fator(dia de hoje) / fator(dia dele) para trazer todos
    ao regime de hoje. Com `usar_dia_mes=False` o ajuste do dia do mês é
    desligado (só a sazonalidade semanal sobra) — usado para medir quanto a
    segunda sazonalidade vale.
    """
    if not usar_dia_mes:
        fatores = {}
    if cal.eh_feriado(dia):
        cands = [r for r in registros
                 if r.data < dia and cal.eh_feriado(r.data)
                 and em_evento(r.data, eventos) is None]
        cands = cands[-JANELA_FERIADO:]
        med_semana = _medianas_semana(registros, dia, cal, eventos, metrica)
        alvo = med_semana.get(dia.weekday())
        valores = []
        for r in cands:
            valor = float(getattr(r, metrica))
            base = med_semana.get(r.data.weekday())
            if alvo and base:
                valor *= alvo / base
            valores.append(valor)
        return Equivalentes("feriado", valores,
                            [r.data for r in cands], MINIMO_FERIADO)

    fator_hoje = fatores.get(dia.day, 1.0)
    cands = [r for r in registros
             if r.data < dia and r.data.weekday() == dia.weekday()
             and not cal.eh_feriado(r.data) and em_evento(r.data, eventos) is None]
    cands = cands[-JANELA:]
    valores = [getattr(r, metrica) * fator_hoje / fatores.get(r.data.day, 1.0)
               for r in cands]
    return Equivalentes("normal", valores, [r.data for r in cands], MINIMO)
