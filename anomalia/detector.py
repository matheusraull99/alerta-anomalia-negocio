# -*- coding: utf-8 -*-
"""A varredura: faixa por equivalentes, supressão, níveis e contexto.

Um dia fora da faixa é aviso; três dias consecutivos fora, para o mesmo lado,
é anomalia sustentada — alarme, com destinatário diferente. Evento declarado
(Black Friday, mudança de preço) suprime o alarme do período: alarme esperado
é ruído. E quando não há equivalentes suficientes, o robô diz "sem base para
julgar" em vez de chutar.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import List, Optional

from .calendario import NOMES_DIA, Calendario
from .equivalentes import em_evento, fatores_dia_mes, selecionar
from .robusta import escore, faixa

MIN_EFEITO = 0.15      # desvio menor que 15% do esperado não vira alerta,
                       # por maior que seja o escore: MAD minúsculo mente
SUSTENTADA_MIN = 3     # dias consecutivos fora, mesmo lado => sustentada

AVISO = "AVISO"
ALARME = "ALARME"
DESTINATARIOS = {
    AVISO: "analista de dados (canal #dados)",
    ALARME: "gestao + operacao (e-mail e telefone)",
}


@dataclass
class Veredito:
    """O julgamento de um dia: ok, fora, suprimido ou sem base."""

    data: dt.date
    vendas: int
    status: str                       # "ok" | "fora" | "suprimido" | "sem_base"
    regime: str = "normal"            # "normal" | "feriado"
    direcao: str = ""                 # "queda" | "alta" (quando fora)
    esperado: float = 0.0
    baixo: float = 0.0
    alto: float = 0.0
    escore: float = 0.0
    equivalentes: List[dt.date] = field(default_factory=list)
    contexto: Optional[dict] = None   # diagnóstico via visitas
    motivo: str = ""

    @property
    def desvio(self) -> float:
        """Desvio relativo ao esperado (ex.: -0.38 = 38% abaixo)."""
        return (self.vendas - self.esperado) / self.esperado if self.esperado else 0.0


@dataclass
class Episodio:
    """Dias consecutivos fora da faixa, para o mesmo lado."""

    dias: List[Veredito]

    @property
    def inicio(self) -> dt.date:
        return self.dias[0].data

    @property
    def fim(self) -> dt.date:
        return self.dias[-1].data

    @property
    def direcao(self) -> str:
        return self.dias[0].direcao

    @property
    def nivel(self) -> str:
        return ALARME if len(self.dias) >= SUSTENTADA_MIN else AVISO

    @property
    def tipo(self) -> str:
        return "sustentada" if len(self.dias) >= SUSTENTADA_MIN else "pico"

    @property
    def destinatario(self) -> str:
        return DESTINATARIOS[self.nivel]


def _contexto(anteriores, registro, cal, eventos, direcao, usar_dia_mes=True) -> dict:
    """O que mais variou junto: as visitas explicam a anomalia de vendas?

    Vendas caindo com visitas caindo junto é problema de tráfego; vendas
    caindo com visitas normais é problema de conversão (site, preço, checkout).
    """
    fatores = fatores_dia_mes(anteriores, cal, eventos, "visitas")
    eq = selecionar(anteriores, registro.data, cal, eventos, fatores, "visitas",
                    usar_dia_mes)
    if not eq.suficiente:
        return {"diagnostico": "indefinido", "visitas": registro.visitas,
                "visitas_esperado": 0.0, "visitas_fora": False}
    baixo, esperado, alto = faixa(eq.valores)
    fora_junto = (registro.visitas < baixo if direcao == "queda"
                  else registro.visitas > alto)
    return {
        "diagnostico": "trafego" if fora_junto else "conversao",
        "visitas": registro.visitas,
        "visitas_esperado": esperado,
        "visitas_fora": fora_junto,
    }


def avaliar(anteriores, registro, cal, eventos, usar_dia_mes: bool = True) -> Veredito:
    """Julga UM dia usando somente o histórico anterior a ele."""
    dia = registro.data
    nome_dia = NOMES_DIA[dia.weekday()]
    evento = em_evento(dia, eventos)
    if evento is not None:
        return Veredito(dia, registro.vendas, "suprimido",
                        motivo="evento declarado: %s — alarme esperado e ruido" % evento)

    fatores = fatores_dia_mes(anteriores, cal, eventos, "vendas")
    eq = selecionar(anteriores, dia, cal, eventos, fatores, "vendas", usar_dia_mes)
    if not eq.suficiente:
        return Veredito(
            dia, registro.vendas, "sem_base", regime=eq.regime,
            equivalentes=eq.datas,
            motivo="sem base para julgar: %d equivalentes (minimo %d)"
                   % (len(eq.valores), eq.minimo))

    baixo, esperado, alto = faixa(eq.valores)
    z = escore(registro.vendas, eq.valores)
    fora = registro.vendas < baixo or registro.vendas > alto
    efeito = abs(registro.vendas - esperado) / esperado if esperado else 0.0
    v = Veredito(dia, registro.vendas, "ok", regime=eq.regime,
                 esperado=esperado, baixo=baixo, alto=alto, escore=z,
                 equivalentes=eq.datas)
    if fora and efeito >= MIN_EFEITO:
        v.status = "fora"
        v.direcao = "queda" if registro.vendas < esperado else "alta"
        v.contexto = _contexto(anteriores, registro, cal, eventos, v.direcao,
                               usar_dia_mes)
        base = ("%d feriados anteriores" % len(eq.valores) if eq.regime == "feriado"
                else "%d %ss ajustadas pelo dia do mes" % (len(eq.valores), nome_dia))
        v.motivo = "%s de %.0f%% vs %s" % (v.direcao, abs(v.desvio) * 100, base)
    return v


def varrer(registros, cal=None, eventos=(), usar_dia_mes: bool = True) -> List[Veredito]:
    """Percorre a série em ordem e julga cada dia com o passado dele."""
    cal = cal or Calendario()
    registros = sorted(registros, key=lambda r: r.data)
    vereditos = []
    for i, r in enumerate(registros):
        vereditos.append(avaliar(registros[:i], r, cal, eventos, usar_dia_mes))
    return vereditos


def agrupar(vereditos) -> List[Episodio]:
    """Junta dias "fora" consecutivos (mesmo lado) em episódios com nível."""
    episodios: List[Episodio] = []
    atual: List[Veredito] = []
    for v in vereditos:
        if (v.status == "fora" and atual
                and v.data == atual[-1].data + dt.timedelta(days=1)
                and v.direcao == atual[-1].direcao):
            atual.append(v)
        elif v.status == "fora":
            if atual:
                episodios.append(Episodio(atual))
            atual = [v]
    if atual:
        episodios.append(Episodio(atual))
    return episodios


def ingenuo(registros, janela: int = 28, tolerancia: float = 0.15) -> List[Veredito]:
    """O detector que todo mundo escreve primeiro: média móvel +- tolerância.

    Fica aqui de propósito, para medir contra o detector de verdade — é ele
    que dispara todo domingo à noite.
    """
    registros = sorted(registros, key=lambda r: r.data)
    alarmes = []
    for i, r in enumerate(registros):
        base = [x.vendas for x in registros[max(0, i - janela):i]]
        if len(base) < janela:
            continue
        media = sum(base) / len(base)
        desvio = (r.vendas - media) / media if media else 0.0
        if abs(desvio) > tolerancia:
            alarmes.append(Veredito(
                r.data, r.vendas, "fora",
                direcao="queda" if desvio < 0 else "alta", esperado=media,
                motivo="%+.0f%% vs media movel de %d dias" % (desvio * 100, janela)))
    return alarmes
