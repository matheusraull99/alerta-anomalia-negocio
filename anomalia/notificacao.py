# -*- coding: utf-8 -*-
"""O texto do alerta: esperado, realizado, equivalentes usados e diagnóstico.

Alerta que só diz "vendas anômalas" gera uma reunião; alerta que diz o
esperado, o realizado, de onde veio a conta e o que mais variou junto gera
uma ação. Tudo aqui é texto puro, sem acento (vai para log de terminal) —
o envio real (e-mail, chat) é responsabilidade de quem chamar, e esta
função nunca toca rede.
"""
from __future__ import annotations

from .calendario import NOMES_DIA
from .detector import ALARME

_TAG = {ALARME: "[ERRO]", "AVISO": "[WARN]"}


def _dia(v) -> str:
    return "%s (%s)" % (v.data.strftime("%d/%m/%Y"), NOMES_DIA[v.data.weekday()])


def _linha_contexto(pior) -> str:
    ctx = pior.contexto
    if not ctx or ctx["diagnostico"] == "indefinido":
        return "        contexto: sem base para julgar as visitas do periodo"
    if ctx["diagnostico"] == "trafego":
        verbo = "cairam" if pior.direcao == "queda" else "subiram"
        return ("        contexto: visitas %s junto (%d vs %.0f esperadas) -> "
                "a variacao e de trafego" % (verbo, ctx["visitas"],
                                             ctx["visitas_esperado"]))
    return ("        contexto: visitas normais (%d vs %.0f esperadas) -> "
            "a variacao e de conversao" % (ctx["visitas"],
                                           ctx["visitas_esperado"]))


def formatar(episodio) -> list:
    """Linhas prontas para o canal do destinatário."""
    pior = max(episodio.dias, key=lambda v: abs(v.desvio))
    if episodio.tipo == "sustentada":
        cabeca = "%s ALARME sustentado: %d dias seguidos de %s, %s a %s" % (
            _TAG[episodio.nivel], len(episodio.dias), episodio.direcao,
            episodio.inicio.strftime("%d/%m"), episodio.fim.strftime("%d/%m/%Y"))
    else:
        cabeca = "%s AVISO: pico de %s em %s" % (
            _TAG[episodio.nivel], episodio.direcao, _dia(pior))
    linhas = [cabeca]
    linhas.append("        pior dia %s: vendas %d | esperado %.0f "
                  "(faixa %.0f a %.0f) | desvio %+.0f%%"
                  % (pior.data.strftime("%d/%m"), pior.vendas, pior.esperado,
                     pior.baixo, pior.alto, pior.desvio * 100))
    if pior.regime == "feriado":
        base = "%d feriados anteriores, trazidos a %s" % (
            len(pior.equivalentes), NOMES_DIA[pior.data.weekday()])
    else:
        base = "%d %ss ajustadas pelo dia do mes" % (
            len(pior.equivalentes), NOMES_DIA[pior.data.weekday()])
    ultimos = ", ".join(d.strftime("%d/%m") for d in pior.equivalentes[-3:])
    linhas.append("        base da conta: %s (ultimos: %s)" % (base, ultimos))
    linhas.append(_linha_contexto(pior))
    linhas.append("        destinatario: " + episodio.destinatario)
    return linhas
