# -*- coding: utf-8 -*-
"""Demo determinístico: o detector de anomalia que entende calendário.

Roda a série fictícia inteira (18 meses, seed fixa), mostra a sazonalidade
que o robô aprende sozinho, compara com o detector ingênuo de média móvel,
emite os alertas com contexto e fecha medindo a própria precisão contra as
anomalias plantadas. Nada aqui toca rede nem abre janela.

    python demo.py
"""
from __future__ import annotations

import datetime as dt
import pathlib
import sys

from anomalia import dados as base
from anomalia.calendario import NOMES_DIA, Calendario
from anomalia.detector import ALARME, agrupar, ingenuo, varrer
from anomalia.equivalentes import MINIMO, em_evento, fatores_dia_mes, selecionar
from anomalia.medicao import ablacao, placar, placar_ingenuo
from anomalia.notificacao import formatar
from anomalia.registro import carregar_csv
from anomalia.robusta import faixa, mediana

CSV = pathlib.Path(__file__).parent / "dados" / "vendas.csv"
DOMINGO = 6
# Um domingo qualquer, sem nada de errado: serve de exemplo concreto da
# diferença entre comparar com a média e comparar com os domingos.
DOMINGO_EXEMPLO = dt.date(2026, 10, 25)


def cab(titulo: str) -> None:
    print("\n--- %s ---" % titulo)


def main() -> int:
    print("alerta-anomalia-negocio — o esperado de hoje vem dos hoje equivalentes")

    cab("1. base de vendas (ficticia, seed fixa)")
    if not CSV.exists():
        base.salvar(CSV.parent)
    registros = carregar_csv(CSV)
    cal = Calendario()
    eventos = base.EVENTOS
    gabarito = base.GABARITO
    feriados = [r for r in registros if cal.eh_feriado(r.data)]
    print("[OK] %d dias de %s a %s (seed %d)"
          % (len(registros), registros[0].data.strftime("%d/%m/%Y"),
             registros[-1].data.strftime("%d/%m/%Y"), base.SEED))
    print("[OK] %d feriados nacionais e %d eventos declarados no periodo"
          % (len(feriados), len(eventos)))
    print("[OK] gabarito com %d anomalias plantadas: %d sustentadas e %d picos"
          % (len(gabarito),
             sum(1 for g in gabarito if g["tipo"] == "sustentada"),
             sum(1 for g in gabarito if g["tipo"] == "pico")))

    cab("2. a sazonalidade dupla que o robo aprende sozinho")
    normais = [r for r in registros
               if not cal.eh_feriado(r.data) and em_evento(r.data, eventos) is None]
    por_semana = {}
    for r in normais:
        por_semana.setdefault(r.data.weekday(), []).append(r.vendas)
    geral = mediana([r.vendas for r in normais])
    for ds in range(7):
        med = mediana(por_semana[ds])
        print("     %-8s mediana %5.0f vendas   %+5.1f%% vs a mediana geral (%.0f)"
              % (NOMES_DIA[ds], med, (med / geral - 1) * 100, geral))
    fatores = fatores_dia_mes(registros, cal, eventos, "vendas")
    print("[OK] fator do dia do mes: dia 5 = %.2f | dia 6 = %.2f | dia 30 = %.2f"
          % (fatores[5], fatores[6], fatores[30]))
    print("[OK] mediana de feriado %.0f vendas — outro regime, nao um dia ruim"
          % mediana([r.vendas for r in feriados]))
    queda_domingo = abs(mediana(por_semana[DOMINGO]) / mediana(por_semana[0]) - 1) * 100
    print("[WARN] domingo vende %.0f%% menos que segunda: nenhuma media geral descreve"
          " os dois" % queda_domingo)

    cab("3. o detector ingenuo (media movel de 28 dias, +-15%)")
    alarmes = ingenuo(registros)
    domingos = sum(1 for a in alarmes if a.data.weekday() == DOMINGO)
    elegiveis = sum(1 for r in registros[28:] if r.data.weekday() == DOMINGO)
    pi = placar_ingenuo(alarmes, gabarito)
    print("[ERRO] %d alarmes em 18 meses — %d deles em domingo, de %d domingos"
          % (len(alarmes), domingos, elegiveis))
    print("[ERRO] precisao %.1f%% | cobertura %.1f%% — acha tudo porque grita sempre"
          % (pi["precisao"] * 100, pi["cobertura"] * 100))
    ref = [r for r in registros if r.data == DOMINGO_EXEMPLO][0]
    anteriores = [r for r in registros if r.data < DOMINGO_EXEMPLO]
    media28 = sum(r.vendas for r in anteriores[-28:]) / 28.0
    eq = selecionar(registros, DOMINGO_EXEMPLO, cal, eventos, fatores, "vendas")
    baixo, esperado, alto = faixa(eq.valores)
    print("     %s (domingo comum): vendas %d" % (DOMINGO_EXEMPLO.strftime("%d/%m/%Y"),
                                                  ref.vendas))
    print("       media movel de 28 dias %.0f -> desvio %+.0f%%, ALARME"
          % (media28, (ref.vendas / media28 - 1) * 100))
    print("       %d domingos equivalentes  %.0f -> faixa %.0f a %.0f, dentro, silencio"
          % (len(eq.valores), esperado, baixo, alto))

    cab("4. varredura por equivalentes (cada dia julgado so com o passado dele)")
    vereditos = varrer(registros, cal, eventos)
    contagem = {}
    for v in vereditos:
        contagem[v.status] = contagem.get(v.status, 0) + 1
    sem_base = [v for v in vereditos if v.status == "sem_base"]
    print("[OK] %d dias ok | %d fora da faixa | %d suprimidos | %d sem base"
          % (contagem.get("ok", 0), contagem.get("fora", 0),
             contagem.get("suprimido", 0), len(sem_base)))
    print("[WARN] %d dias sem base para julgar: aquecimento e feriado sem %d feriados"
          " atras" % (len(sem_base), 6))
    print("       primeiro veredito real em %s, ultimo silencio em %s — chutar antes"
          % ([v for v in vereditos if v.status != "sem_base"][0].data.strftime("%d/%m/%y"),
             sem_base[-1].data.strftime("%d/%m/%y")))
    print("       disso e pior que calar (minimo de %d equivalentes, declarado)" % MINIMO)
    suprimidos = [v for v in vereditos if v.status == "suprimido"]
    print("[OK] %d dias suprimidos por %d eventos declarados no calendario do time"
          % (len(suprimidos), len(eventos)))
    pico_bf = max(suprimidos, key=lambda v: v.vendas)
    print("       %s (Black Friday) vendeu %d, ~3x o normal, e nao virou alerta"
          % (pico_bf.data.strftime("%d/%m/%Y"), pico_bf.vendas))

    cab("5. episodios: pico e aviso, tres dias seguidos e alarme")
    episodios = agrupar(vereditos)
    for ep in episodios:
        tag = "[ERRO]" if ep.nivel == ALARME else "[WARN]"
        pior = max(ep.dias, key=lambda v: abs(v.desvio))
        print("     %s %-10s %s a %s  %-6s %+5.0f%%  %s"
              % (tag, ep.tipo, ep.inicio.strftime("%d/%m/%y"),
                 ep.fim.strftime("%d/%m/%y"), ep.direcao, pior.desvio * 100,
                 ep.nivel))

    cab("6. as duas notificacoes que acordam gente")
    for ep in [e for e in episodios if e.nivel == ALARME]:
        for linha in formatar(ep):
            print(linha)

    cab("7. o pico que so um detector com feriado enxerga")
    for ep in episodios:
        if any(cal.eh_feriado(v.data) for v in ep.dias) and ep.direcao == "queda":
            for linha in formatar(ep):
                print(linha)

    cab("8. medicao do proprio detector (ablacao contra o gabarito)")
    print("     variante                    alertas  precisao  cobertura")
    for rotulo, p in ablacao(registros, eventos, gabarito):
        print("     %-26s %5d    %6.1f%%    %6.1f%%"
              % (rotulo, p["detectados"], p["precisao"] * 100, p["cobertura"] * 100))
    p = placar(episodios, gabarito)
    print("[OK] completo: %d/%d anomalias plantadas encontradas, %d falso(s) positivo(s)"
          % (p["encontradas"], p["plantadas"], p["falsos_positivos"]))
    print("[WARN] a precisao nao e cheia: %d avisos de pico sao variacao real e inofensiva"
          % p["falsos_positivos"])

    cab("resumo")
    print("[OK] %d dias varridos, %d alertas (%d alarmes, %d avisos)"
          % (len(registros), len(episodios),
             sum(1 for e in episodios if e.nivel == ALARME),
             sum(1 for e in episodios if e.nivel != ALARME)))
    print("[OK] precisao %.1f%% contra %.1f%% do ingenuo, mesma cobertura de 100%%"
          % (p["precisao"] * 100, pi["precisao"] * 100))
    print("[ERRO] o ingenuo mandaria %d alarmes; %d deles so porque era domingo"
          % (len(alarmes), domingos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
