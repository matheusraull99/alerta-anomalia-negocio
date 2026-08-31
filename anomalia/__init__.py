# -*- coding: utf-8 -*-
"""alerta-anomalia-negocio — anomalia em métrica de negócio sem alarme de domingo.

O detector constrói o esperado de hoje a partir dos "hoje equivalentes"
(mesmo dia da semana, ajustados pelo dia do mês; feriado se compara com
feriado), traça a faixa aceitável com mediana + MAD, separa pico de anomalia
sustentada, suprime evento declarado e mede a própria precisão contra as
anomalias plantadas na base.
"""

from .registro import Registro, carregar_csv
from .calendario import Calendario, NOMES_DIA, domingo_de_pascoa, feriados_moveis
from .robusta import escore, faixa, mad, mediana
from .equivalentes import Equivalentes, em_evento, fatores_dia_mes, selecionar
from .detector import Episodio, Veredito, agrupar, avaliar, ingenuo, varrer
from .medicao import ablacao, placar, placar_ingenuo
from .notificacao import formatar

__all__ = [
    "Registro", "carregar_csv",
    "Calendario", "NOMES_DIA", "domingo_de_pascoa", "feriados_moveis",
    "escore", "faixa", "mad", "mediana",
    "Equivalentes", "em_evento", "fatores_dia_mes", "selecionar",
    "Episodio", "Veredito", "agrupar", "avaliar", "ingenuo", "varrer",
    "ablacao", "placar", "placar_ingenuo", "formatar",
]
