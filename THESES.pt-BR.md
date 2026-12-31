# O torneio: todas as teses vivas, réguas e critérios

*Versão em inglês: [THESES.md](THESES.md). Código:
`src/simulador/agente.py` (os onze primeiros modelos) e
`src/simulador/teses_torneio.py` (as nove adicionadas em 2026-12-17).
O portão que governa todos é o `PORTAO.md`.*

Só dinheiro fictício. Cada modelo tem sua própria carteira fictícia de
US$ 10.000 em stablecoin de dólar, paga as mesmas taxas (taker de spot
mais provisão de slippage, fonte única em `config.py`), mantém piso de
20% de reserva em stablecoin, não usa alavancagem e não abre shorts
novos enquanto o funding não estiver verificado (portão P0.3). Nada
aqui é recomendação de investimento e nada promete lucro. A maioria
das teses provavelmente vai perder para as réguas; medir isso com
honestidade é o objetivo.

## Por que nove teses foram adicionadas em 2026-12-17

Os onze primeiros modelos são quase todos uma ideia só — um score
artesanal de 0 a 100 — com limiares diferentes, mais duas réguas. Isso
mede limiar, não hipótese, e várias mangas mal operam (o candidato de
saída por regime tinha 0 trades nos primeiros 35 ciclos), então a
amostra cresce devagar demais para julgar. As nove mangas novas são
hipóteses clássicas estruturalmente diferentes: rompimento, cruzamento
de médias, reversão, momentum relativo, tamanho por volatilidade,
alocação, troca de regime, tranches na queda e saída por trailing. Os
onze modelos vivos **não** foram mudados, reordenados nem reiniciados:
mexer neles quebraria a amostra em curso.

## Experimento lateral separado (pré-registrado em 2026-12-31)

`dual_momentum_risco-v1` foi registrado no código para uma amostra de pesquisa isolada, mas fica deliberadamente fora da lista comum `SLEEVES_TORNEIO` e das nove carteiras de torneio descritas aqui. Ele roda somente em `state/coorte_dual_momentum/`, com uma carteira própria para a tese e réguas buy-and-hold/DCA nas mesmas datas. Regras e critérios congelados estão em [DUAL_MOMENTUM_EXPERIMENT.md](DUAL_MOMENTUM_EXPERIMENT.md). Não faz parte da coorte original de 12 teses (`ROBOT_COHORT.md`), não conta como evidência P1/P2 e não pode trocar a tese controle.

## Os onze modelos originais

| Modelo | Regra em uma linha |
|---|---|
| `controle-v2` (principal) | Score ≥ 60 compra (momentum 7d ≥ +2%), < 55 vende, take-profit +10%, só long |
| `take_profit-v2` | Mesmo lado long, vende < 50, short restrito (suspenso em código) |
| `reversao-v1` | Compra score ≤ 35, vende ≥ 65 |
| `entrada_antecipada-v2` | Compra ≥ 75, vende < 50, short restrito (suspenso) |
| `so_long-v1` | Compra ≥ 75, vende < 50, nunca short |
| `tese_antiga-v1` | O controle anterior à troca, congelado como contrafactual |
| `score_baixo-v1` | Entrada frouxa ≥ 50, vende < 45, take-profit +10% |
| `momentum_forte-v1` | Controle mais momentum 7d ≥ +5% para comprar |
| `buy_and_hold-v1` (régua) | 4% × 20 moedas uma vez, nunca vende, sem stop |
| `dca-v1` (régua) | 0,4% por moeda por semana, nunca vende |
| `controle_saida_regime_candidato-v1` | Fatias de 8%, compra só com momentum 7d mediano ≥ 0, vende todos os longs quando ele fica negativo |

Os parâmetros congelados e critérios deles vivem em `agente.VARIANTES`
e no `PORTAO.md`; três candidatos descartados só de backtest também
ficam no código como registro e nunca rodam ao vivo.

## Regras comuns às nove teses novas

- **Só candle fechado.** O sinal lê fechamentos diários fechados; o
  preço do dia ainda aberto só executa, verifica stop e valora a
  carteira. Um sinal só muda quando um candle fecha — sem lookahead,
  sem churn intradiário.
- **A janela de dados é de 40 fechamentos diários**, porque é o que o
  ciclo vivo busca, e alargar mudaria em silêncio a volatilidade do
  score antigo e quebraria as onze amostras em curso. Todo indicador
  precisa de no máximo 30 fechamentos. Os clássicos de janela longa
  (médias 50/200, canal de 55 dias, momentum de 12 meses) estão
  honestamente fora de alcance; aqui estão as formas clássicas no
  maior tamanho que o dado permite.
- **Anti-churn:** moeda vendida neste ciclo nunca é recomprada no mesmo
  ciclo; stop inicia cooldown; nenhuma compra com o preço vivo mais de
  7% abaixo do último fechamento (crash em curso não é entrada); teses
  semanais só operam no ciclo semanal e fora da banda de tolerância.
  Repetir um ciclo com os mesmos preços não gera trade nenhum —
  testado nas nove.
- **Falha fechado:** NaN, infinito, preço não positivo ou faltando pula
  a moeda naquele ciclo; posição aberta nunca é vendida a preço
  chutado. O governador de risco pausa compras novas após queda >10%
  do pico de 24h; vendas e stops nunca pausam.
- **Nasce por código:** o primeiro ciclo da manga a inicia com os
  US$ 10.000 fictícios e grava uma linha de nascimento (data, versão,
  capital) no histórico dela. Nenhum arquivo de estado é criado à mão.
- **Parâmetros são valores clássicos fixados antes do primeiro ciclo
  vivo.** Nenhuma grade de parâmetros foi rodada. Um diagnóstico de
  contagem de trades nos cinco snapshots gravados (abaixo) foi rodado
  depois, só para provar frequência mensurável, e nenhum parâmetro foi
  mudado em resposta.

## As nove teses novas (todas `-v1`, só long)

| Tese | Hipótese e parâmetros congelados | O que a distingue | Piso de julgamento |
|---|---|---|---|
| `rompimento_donchian` | Compra máxima de fechamento de 20 dias, vende mínima de 10; 8% por moeda; stop −12% | Rompimento puro de preço; sem score, média ou alvo | ≥30 dias, ≥15 fechadas, DD ≤20% |
| `cruzamento_medias` | SMA7 vs SMA21 com banda morta de 0,5% para cada lado, fechamento acima da média longa para entrar; 6%; stop −12% | Estado de tendência, não score ponderado; histerese contra whipsaw | ≥30 dias, ≥20 fechadas, DD ≤20% |
| `rsi_reversao` | RSI14 simples ≤ 30 e fechamento não >25% abaixo da SMA21; sai com RSI ≥ 55, stop de tempo de 14 dias, stop −8%; 5% | Sobrevendido com filtro de faca caindo e prazo; a reversão antiga não tem nenhum dos dois | ≥30 dias, ≥30 fechadas, DD ≤15% |
| `momentum_top5` | Semanal: segura só os 5 maiores retornos positivos de 14 dias, 12% cada, banda de US$ 300; stop −12% | Força relativa — as moedas competem; um score deixa as 20 passarem juntas | ≥60 dias, ≥20 fechadas, DD ≤20% |
| `volatilidade_alvo` | Só bitcoin; exposição = alvo de 1,2% de vol diária ÷ vol realizada de 20 dias, teto de 80%; semanal, banda de US$ 250 | Nenhum sinal de direção; testa só o tamanho | ≥60 dias, ≥6 ajustes, DD ≤15% |
| `paridade_risco` | Sempre 75% investido, pesos pelo inverso da volatilidade, teto de 10% por moeda, freio de crash −30%/7 dias; semanal, banda de US$ 150 | Alocação, não timing; a única tese sempre investida além das réguas | ≥60 dias, ≥8 rebalanceios, DD ≤25% |
| `caixa_inteligente` | Um interruptor (bitcoin vs sua média de 21 dias, histerese de 1%, retorno de 14 dias) move uma cesta igual (3,75% × 20) entre investido e 100% caixa; emergência intradiária de −10% | Regime da carteira inteira; o candidato de regime ainda escolhe moeda por score | ≥60 dias, ≥3 viradas de regime, DD ≤15% |
| `dca_queda` | Quatro moedas grandes; tranches iguais de 4%, no máximo 4, a primeira ≥10% abaixo da máxima de 30 dias, cada seguinte 10% mais barata; saída +15%, stop de tese −20% | Escada na queda de tamanho fixo, com teto duro e stop — nunca dobra, não é martingale | ≥90 dias, ≥6 fechadas, DD ≤20% |
| `tendencia_trailing` | Entra >2% acima da SMA21 com retorno de 7 dias positivo; sai 12% abaixo do maior fechamento desde a entrada ou com a média rompida; 6% | A saída oposta ao take-profit fixo de +10%: deixa o vencedor correr | ≥30 dias, ≥20 fechadas, DD ≤20% |

As frequências esperadas estão declaradas por tese no código.
Contagens medidas nos cinco snapshots gravados de 121 dias (90 dias de
backtest cada, ciclos diários; o agente vivo verifica stop de hora em
hora, então as contagens vivas vão diferir) — compras/vendas por
snapshot, e taxas:

| Tese | Compras | Vendas | Taxas (US$) |
|---|---|---|---|
| `rompimento_donchian` | 17–29 | 17–22 | 41–58 |
| `cruzamento_medias` | 20–44 | 20–37 | 37–68 |
| `rsi_reversao` | 40–84 | 40–79 | 61–115 |
| `momentum_top5` | 18–33 | 21–29 | 66–111 |
| `volatilidade_alvo` | 4–5 | 3–6 | 20–25 |
| `paridade_risco` | 31–36 | 10–14 | 18–22 |
| `caixa_inteligente` | 20–93 | 20–75 | 22–92 |
| `dca_queda` | 9–18 | 2–5 | 8–17 |
| `tendencia_trailing` | 32–50 | 31–47 | 58–81 |

Toda tese opera em ritmo mensurável sem churn de taxas, exceto por
desenho as lentas (`volatilidade_alvo`, `dca_queda`), cujos pisos são
em eventos e janelas mais longas em vez de trades fechados. Essas
contagens provam só frequência; não são evidência de lucro, os
snapshots compartilham um universo sobrevivente de 20 moedas, e nenhum
retorno deles foi usado para escolher parâmetro.

## Como uma tese vence ou é descartada

Uma tese só é julgada depois do piso acima (dias vivos **e** amostra).
Sucesso — elegibilidade a consideração pelo `PORTAO.md`, nunca troca
automática e nunca dinheiro real — exige tudo isto:

1. bater buy-and-hold **e** DCA na **mesma janela desde o nascimento
   da própria manga**, líquido de toda taxa paga e da taxa hipotética
   de fechamento das posições abertas;
2. drawdown máximo igual ou abaixo do teto registrado.

Falhar em qualquer perna depois do piso significa tese descartada, não
reajustada sob a mesma versão. Regra mudada é versão nova, com carteira
e relógio próprios.

Limites honestos do próprio julgamento, registrados agora:

- As carteiras vivas das réguas nasceram antes, então os retornos de
  manchete delas **não** são a comparação. O coletor que faz a
  comparação real existe desde a integração de 2026-12-17
  (`python -m simulador.julgamento_torneio`,
  `src/simulador/julgamento_torneio.py`): os históricos das réguas
  registram o preço de execução de cada moeda em cada ciclo, então as
  duas réguas são rodadas de novo pelo mesmo código do ciclo vivo sobre
  essa fita de preços comprometida, da linha de nascimento de cada
  manga ao último ciclo dela, líquido de toda taxa e da taxa hipotética
  de fechamento nas três carteiras. Ele não dá veredito antes do piso e,
  depois do piso, só elegibilidade a consideração — nunca vencedora,
  nunca troca de tese, nunca P1. Posições fechadas são reconstruídas das
  quantidades (apara de rebalanceio não é trade fechado) e nascimento
  fora da fita recusa a elegibilidade em vez de aproximar a janela.
- Nas teses de rebalanceio, uma linha `venda` pode ser apara parcial e
  na `caixa_inteligente` uma rajada de cesta, então contagem crua de
  vendas e win rate não são estatística de trade fechado para elas —
  daí os pisos em eventos.
- 30–90 dias é um ou dois regimes. Passar num piso torna a tese
  elegível a consideração, não provada; o portão P1/P2 do `PORTAO.md`
  continua governando qualquer coisa além do papel.
- Vinte modelos comparados ao mesmo tempo produzem um vencedor sortudo
  por acaso. Os pisos pré-registrados, as duas réguas e os tetos de
  drawdown reduzem isso; não eliminam a sorte de comparações múltiplas,
  e a margem do vencedor precisa ser lida com isso em mente.

## Candidatas rejeitadas, e por quê

| Candidata | Motivo |
|---|---|
| Market making (modelos de inventário/spread) | Fill maker e posição na fila não se simulam com preço horário; o lucro seria inventado |
| Arbitragem de funding | Funding não verificado e shorts novos suspensos (P0.3); qualquer carry seria número inventado |
| Arbitragem entre corretoras | Exige capital, contas e transferências em várias corretoras; fora de um simulador de uma fonte só |
| Grade (grid) | Fills dependentes do caminho entre checagens horárias não são observados, o espaçamento precisa vencer ~0,30% de taxas de ida e volta, e grade com teto é a escada na queda com saída pior; sem teto, é martingale disfarçado |
| Martingale / DCA que dobra | Tamanho ilimitado dentro da queda; a escada adotada é igual, com teto e stop |
| Pares só-long / "neutra de mercado" | Neutralidade de verdade exige perna short (suspensa); força relativa só-long já é o `momentum_top5` |
| Kelly fracionário | Precisa de edge medido; nenhuma tese tem um ainda, então o Kelly dimensionaria ruído. Revisitar só depois de uma tese passar no piso |
| Execução TWAP/VWAP | US$ 10.000 em moeda líquida não move livro; fatiar adicionaria taxas e complexidade |
| Clássicos de janela longa (SMA 50/200, momentum de 12 meses) | A janela viva é de 40 fechamentos e alargar mudaria os onze modelos em curso; revisitar só com caminho de dados separado que não os toque |
| Sopa de indicadores (MACD + bandas + filtros de volume…) | Mais botões que amostra; cada manga testa uma hipótese, para uma falha dizer alguma coisa |
