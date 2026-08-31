# -*- coding: utf-8 -*-
"""Estatística robusta: mediana + MAD (a mesma dupla do projeto 35, rpa-telemetria).

Média e desvio padrão não servem para série de negócio: uma Black Friday no
histórico infla o desvio até o desastre seguinte caber na faixa "normal", e
uma anomalia de ontem contamina o esperado de amanhã. A mediana ignora o
ponto extremo e o MAD (desvio absoluto mediano) mede a dispersão do miolo —
meia dúzia de dias podres no histórico não movem a faixa.

Escore robusto: z = 0.6745 * (x - mediana) / MAD. O 0.6745 põe o MAD na
escala do desvio padrão de uma normal, então |z| > 3.5 continua significando
"muito longe do normal".
"""

FATOR_MAD = 0.6745
LIMIAR_Z = 3.5


def mediana(valores):
    """Mediana clássica; explode em lista vazia porque silêncio aqui é bug."""
    ordenados = sorted(valores)
    n = len(ordenados)
    if n == 0:
        raise ValueError("mediana de lista vazia")
    meio = n // 2
    if n % 2:
        return float(ordenados[meio])
    return (ordenados[meio - 1] + ordenados[meio]) / 2.0


def mad(valores):
    """Desvio absoluto mediano: mediana(|x - mediana(x)|)."""
    med = mediana(valores)
    return mediana([abs(v - med) for v in valores])


def faixa(valores, limiar=LIMIAR_Z):
    """(baixo, mediana, alto): a faixa aceitável derivada de mediana e MAD.

    Com MAD zero (série constante) a margem vira relativa à mediana, senão
    qualquer variação de 1 unidade seria anomalia.
    """
    med = mediana(valores)
    dispersao = mad(valores)
    if dispersao == 0:
        margem = abs(med) * limiar / 10.0
    else:
        margem = limiar * dispersao / FATOR_MAD
    return med - margem, med, med + margem


def escore(valor, valores):
    """Quantos desvios robustos `valor` está da mediana de `valores`."""
    med = mediana(valores)
    dispersao = mad(valores)
    if dispersao == 0:
        if med == 0:
            return 0.0
        return (valor - med) / abs(med) * 10.0
    return FATOR_MAD * (valor - med) / dispersao
