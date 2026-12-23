# alerta-anomalia-negocio

Detector de anomalia em métrica de negócio que entende calendário: o esperado de hoje sai
dos **"hoje equivalentes"** (mesmo dia da semana, ajustado pelo dia do mês, feriado
comparado com feriado), e não da média geral dos últimos 28 dias.

Python 3.11+, biblioteca padrão apenas. Não abre socket, não abre janela, não escreve nada
fora de `dados/`.

---

## O problema

Toda empresa que acompanha uma métrica diária acaba escrevendo o mesmo detector: média
móvel dos últimos 28 dias, alarme se hoje variar mais de 15%. Ele funciona por umas duas
semanas e depois vira ruído de fundo, porque a média não sabe que dia é hoje.

Domingo vende menos. Dia 5 é dia de pagamento e vende mais. Feriado é outro planeta —
7 de setembro não se parece com nenhuma segunda-feira do ano, se parece com 1º de maio.
Um detector que compara tudo com a média geral acusa domingo **todo domingo**, acusa o dia
5 **todo mês** e acusa cada feriado do calendário. Na base fictícia deste repo, o detector
de média móvel manda **180 alarmes em 18 meses, 68 deles em domingo** — e depois de dois
meses ninguém abre mais o canal. Quando a campanha de tráfego cai de verdade, o alerta
chega no meio de outros doze e passa batido.

O outro lado do mesmo problema é o silêncio errado: o robô que só tem três semanas de
histórico chuta uma faixa qualquer, ou o alarme dispara na Black Friday que o time inteiro
já sabia que ia acontecer. Alerta previsível é ruído; alerta sem base é chute com cara de
número.

## Como funciona

O robô nunca compara hoje com "os últimos N dias". Ele monta o conjunto de dias que têm o
direito de prever hoje:

1. **Sazonalidade dupla.** Os equivalentes de uma segunda são as segundas anteriores. Cada
   uma é reescalada pelo fator do seu dia do mês — uma segunda que caiu no dia 5 não prevê
   uma segunda dia 23 sem desconto. Os fatores por dia do mês são **aprendidos da série**
   (mediana da razão entre o valor do dia e a mediana do seu dia da semana), ninguém
   declara que o dia 5 é especial.
2. **Feriado é regime próprio.** Feriado se compara com os feriados anteriores, trazidos ao
   dia da semana de hoje (feriado no domingo rende menos que feriado na segunda). O
   calendário de feriados fixos e móveis — Páscoa por Meeus/Butcher, Carnaval, Sexta-feira
   Santa, Corpus Christi — é o mesmo do **projeto 18 desta série (`rpa-scheduler-resiliente`)**,
   reaproveitado aqui porque detectar anomalia começa por saber que dia é hoje.
3. **Faixa robusta.** Mediana + MAD (desvio absoluto mediano) dos equivalentes, com limiar
   `z = 3,5`. Média e desvio padrão não servem: uma Black Friday no histórico infla o
   desvio até o desastre seguinte caber dentro do "normal".
4. **Mínimo de amostras declarado.** Menos de 8 equivalentes (6, se for feriado) e o
   veredito é `sem base para julgar`, com o número de amostras no texto. O robô cala em vez
   de chutar.
5. **Pico vs sustentada.** Um dia fora da faixa é `AVISO` para o analista. Três dias
   consecutivos fora, para o mesmo lado, é `ALARME` sustentado para gestão e operação —
   níveis e destinatários diferentes.
6. **Supressão por evento declarado.** Black Friday e mudança de tabela de preços entram
   num arquivo de eventos. Dia dentro de evento não vira alerta, e também não entra como
   equivalente de dia normal (senão a Black Friday contamina o esperado de dezembro).
7. **Contexto na notificação.** O alerta traz esperado, realizado, faixa, quantos
   equivalentes sustentam a conta, quais foram os últimos, e o que mais variou junto: se as
   visitas caíram junto com as vendas o problema é de **tráfego**; se as visitas estão
   normais o problema é de **conversão** (checkout, preço, site).
8. **Medição do próprio detector.** A base fictícia guarda o gabarito das anomalias
   plantadas, e o demo imprime precisão e cobertura — inclusive de versões mutiladas do
   detector, uma peça desligada por vez. Detector sem taxa de acerto conhecida é decoração.

## Como rodar

```bash
python demo.py                              # ponta a ponta, ~1 s, saída no terminal
python -m unittest discover -s tests -v     # 85 testes
python -m anomalia.robustez                 # repete a medição em 100 seeds
python -m anomalia.dados                    # regrava dados/ a partir da seed
```

A base é fictícia e determinística: 548 dias (01/06/2025 a 30/11/2026), seed `20261218`,
com sazonalidade semanal, pico do dia 5, 20 feriados nacionais, 3 eventos declarados e
5 anomalias plantadas — 2 sustentadas, 3 picos, uma delas em pleno feriado.

## Números

Com 5 anomalias plantadas, um alerta a mais ou a menos muda a precisão em vários pontos.
Por isso a medição que vale é a repetida: a mesma base com o ruído diário de 100 seeds
diferentes (`python -m anomalia.robustez`).

| detector | alertas (mediana) | precisão (mediana) | menor a maior | cobertura de 100% |
|---|---|---|---|---|
| média móvel 28 dias ±15% | 175 | 5,7% | 5,2% a 6,2% | 100 de 100 |
| **por equivalentes, completo** | **10** | **50,0%** | 27,8% a 83,3% | 99 de 100 |
| sem fator do dia do mês | 20 | 25,0% | 20,8% a 41,7% | 99 de 100 |
| sem regime de feriado | 27 | 18,5% | 14,7% a 24,0% | 100 de 100 |
| sem supressão de evento | 13 | 38,5% | 27,8% a 55,6% | 100 de 100 |

A tabela de ablação é o argumento inteiro do projeto: cada regra é responsável por uma
fatia da precisão, e dá para dizer qual, em número.

**Correção (dezembro de 2026):** a primeira versão deste README citava 62,5% de precisão. O
número está certo para a seed do demo (8 alertas, 5 reais), mas essa seed é favorável: em
100, só 9 passam disso. A observação veio de um leitor, em um comentário no LinkedIn.

## Decisões de projeto

- **Mediana e MAD, não média e desvio padrão.** O histórico de um negócio tem Black Friday
  dentro. A média é sequestrada por um dia; a mediana não.
- **Efeito mínimo de 15% além do escore.** Uma série muito estável tem MAD minúsculo, e aí
  qualquer variação de 3% vira `z > 3,5`. Estatisticamente correto e operacionalmente
  inútil: alerta que ninguém age não deveria existir.
- **Cada dia é julgado só com o passado dele.** A varredura não olha o futuro nem sequer um
  dia — é o mesmo resultado que o robô daria rodando de madrugada, todo dia, na vida real.
  Custa O(n²) e é irrelevante nessa escala.
- **O detector ingênuo ficou no código de propósito** (`anomalia.detector.ingenuo`). Sem
  uma régua ruim ao lado, "o detector é bom" é opinião.
- **Precisão de 50%, não 100%.** No demo, os 3 falsos positivos são picos reais e inofensivos
  (+16%, +19%, +24%). Dava para matá-los subindo o efeito mínimo até raspar o gabarito,
  mas isso seria ajustar o robô ao próprio teste.

## Limitações honestas

- Uma métrica por vez, com uma métrica de apoio para diagnóstico (vendas explicadas por
  visitas). Não é detecção multivariada.
- Não conhece feriado estadual/municipal por padrão — aceita um dicionário de feriados
  locais, mas quem preenche é quem conhece a operação.
- A supressão é por período declarado à mão. Não descobre sozinho que houve uma campanha.
- Não modela tendência de longo prazo: como os equivalentes são recentes (janela de 16), o
  crescimento entra sozinho, mas uma quebra de patamar leva ~4 meses para virar normal.
- As 100 seeds variam só o ruído diário. As 5 anomalias, os feriados e os eventos são sempre
  os mesmos, então a tabela não diz como o detector vai em outros tipos de anomalia.
- O gabarito só existe porque a base é fictícia. Em produção, precisão se estima marcando
  alertas como úteis ou não — o placar continua valendo, os rótulos é que ficam caros.

## Por que isso importa numa vaga de RPA

Monitoramento é metade do trabalho de automação, e quase todo alerta que existe por aí é
threshold fixo sobre média móvel. A diferença entre um robô que o time desliga em duas
semanas e um que fica ligado dois anos está toda aqui: entender o calendário do negócio,
declarar o que se sabe de antemão, calar quando não há base, escalonar por gravidade em vez
de gritar sempre no mesmo tom, e medir a própria taxa de acerto em vez de afirmar que
funciona.

---

Licença MIT. Base, eventos e gabarito são fictícios, gerados por script com seed fixa.
