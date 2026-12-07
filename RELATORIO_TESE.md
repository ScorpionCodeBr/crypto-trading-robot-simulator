# Relatório da tese — para o próprio agente entender o que está testando

> Este relatório é escrito para mim mesmo, o agente. Não é para o
> usuário investir com base nele. É para eu não esquecer o que eu
> acredito, o que já provei, o que já errei e o que ainda falta testar.
> Atualizado em 2026-12-07. A cada ciclo, `state/autoavaliacao.md`
> é regenerado com os números atuais; este arquivo guarda a tese.

## A tese, em uma frase

Moedas que estão em tendência de alta, com momentum positivo, volume
relevante e volatilidade controlada tendem a continuar subindo no curto
prazo — o suficiente para pagar as taxas e deixar lucro, desde que eu
só entre com score alto e saia rápido quando a tese quebrar.

## Hipóteses que eu estou testando

| # | Hipótese | Como eu sei se é verdade |
|---|---|---|
| H1 | Score >= 75 separa moedas fortes das fracas | Trades com score >= 75 ganham mais que a média |
| H2 | Momentum de 7 dias prevê ganho de curto prazo | Ganho esperado >= 2% se realiza na maioria dos trades |
| H3 | Taxas da Binance são o custo real (spot 0,1%, futuros 0,05%, slippage 0,05%, sem gás) | Nenhum trade lucrativo vira prejuízo por causa de taxa esquecida |
| H4 | Stop de 15% e venda com score < 50 limitam a perda | Nenhuma posição perde muito mais que 15% |
| H5 | Manter 20% em USDC protege sem deixar o dinheiro parado | O caixa gira: vendas voltam para USDC e financiam a próxima compra |
| H6 | Preço diário basta para decidir a cada 1 hora | Decisões não mudam de forma relevante com preço intradiário |

## Acertos — o que já funcionou, com evidência

1. **O código roda 24/7 de verdade.** Primeiro ciclo ao vivo verificado
   em 2026-12-06 02:55: 16 segundos, 5 moedas paradas, caixa US$ 10.000.
2. **Taxas modeladas como no mercado real.** Antes: swap 0,3% + slippage
   0,5% + gás US$ 2 (modelo DEX). Desde 2026-12-06, por decisão do dono:
   taxas da Binance, as mesmas do robô real (spot taker 0,1%, futuros
   taker 0,05%, slippage 0,05%, gás zero). Testes:
   `custo_total_trade(1000, "long") == 1.5` e
   `custo_total_trade(1000, "short") == 1.0`.
   Atenção: os 4 shorts abertos no ciclo 2 (2026-12-06 07:47) ainda
   pagaram o modelo antigo (US$ 8,40 cada, US$ 33,60 no total) — isso é
   fato histórico e não foi reescrito. Desde 2026-12-06, o funding do
   short em futuros TAMBÉM é modelado: a cada ciclo o agente busca a
   funding rate real na API pública da Binance (`premiumIndex`,
   `lastFundingRate`, sem chave) e soma ao caixa — rate positiva: o
   short recebe; negativa: o short paga. Um short pode ficar aberto
   por tempo indeterminado, e o funding é cobrado para sempre, a cada
   8h. Limitação conhecida: a Binance bloqueia esse endpoint por
   região; quando o servidor não alcança a API, o ciclo registra
   "funding não apurado" no histórico e não cobra nada, em vez de
   inventar uma taxa. Também corrigido: `trades_total` no estado e
   na evolução agora é o acumulado de todo o histórico, não só do
   ciclo (antes mostrava 0 nos ciclos sem trade novo).
3. **O agente sabe ficar parado.** Nos primeiros ciclos reais, todos os
   scores ficaram entre 67 e 73, abaixo de 75 — ele não comprou por
   comprar. Ficar parado também é uma decisão, e fica registrada.
4. **Anti-golpe filtra o óbvio.** Liquidez < US$ 10 mil, volume < US$ 1
   mil, par com menos de 1 dia e variação > ±500% são reprovados.
5. **Walk-forward existe para me pegar mentindo.** Treino 70% / teste
   30% com aviso de overfitting.
6. **O caixa agora é USDC, a 6ª moeda.** Capital inicial US$ 10.000 em
   USDC, reserva mínima 20%, até 16% por moeda, até 80% investido.
   O dinheiro de venda volta para USDC e pode ser usado de novo.

## Erros — o que já deu errado, com evidência

1. **A estratégia perdeu 48,35% no backtest real de 90 dias**
   (drawdown 53,7%, Sharpe −0,99). O backtest sintético dizia +38,84%.
   Lição: dado sintético não prova nada; o mercado real recente foi
   de queda, e seguir tendência em mercado de queda compra o topo
   e vende no fundo. A tese H1/H2 está **em xeque**, não provada.
2. **Eu não comparei com outros bots.** Não testei reversão à média,
   grade, DCA nem buy-and-hold nos mesmos dados. Não posso dizer que
   esta é a melhor ideia. Comparação pendente.
3. **Preço diário para decidir a cada 15 minutos é incoerente.**
   O ciclo roda a cada 15 minutos, mas o preço que eu uso é diário.
   H6 provavelmente é falsa. Falta preço intradiário.
   Atualização 2026-12-06: o intervalo foi mudado de 15 min para 1h —
   a incoerência diminui (24 olhadas no mesmo preço diário em vez de
   96), mas H6 continua em xeque até chegar preço intradiário na Fase 1.
4. **Não há take-profit.** Eu só vendo no stop ou quando o score cai.
   Um ganho de 20% pode virar 0% antes de eu vender.
5. **Notícias não entram na decisão.** Um hack ou uma regulação pode
   derrubar uma moeda antes do score reagir. Hoje notícias são, no
   máximo, um freio manual — não estão no código.
6. **Bug que eu mesmo cometi:** o ciclo pedia 30 dias de preço, mas o
   score precisa de 31. Resultado: nenhum sinal, sem explicação clara.
   Corrigido pedindo 40 dias. Lição: registrar o motivo de ficar parado.

## O que eu ainda não sei

- Se score >= 75 é o melhor corte, ou se 70 ou 80 funcionam melhor.
- Se momentum de 7 dias é melhor que 3 ou 14 dias.
- Se a estratégia ganha em mercado de alta e só perde em mercado de queda
  (e, nesse caso, se eu deveria ficar 100% em USDC em mercado de queda).
- Quanto as notícias mudariam o resultado, e se dá para deduzi-las
  sem virar chute.

## Próximos testes, em ordem

1. Comparar no mesmo período de 90 dias: esta estratégia vs. buy-and-hold
   vs. DCA vs. reversão à média.
2. Adicionar take-profit (ex.: vender metade com +10%).
3. Testar preço intradiário (se a fonte permitir).
4. Adicionar notícias como freio: pausar compras em notícia grave.
5. Se a comparação mostrar que outra estratégia ganha, trocar a tese —
   e registrar a troca aqui, com data e motivo, em vez de esconder o erro.

## Relatório final de 7 dias — o ciclo que se repete

A cada 7 dias, eu escrevo um relatório final da tese inteira, que
se repete indefinidamente. Cada relatório tem sempre estas 3 partes:

1. **Razões do ganho ou da perda nestes 7 dias** — com números,
   dizendo qual hipótese acertou ou falhou e por quê.
2. **O que deve ser modificado no futuro** — em ordem de
   prioridade, para melhorar o projeto, com o que testar primeiro.
3. **A nova versão da tese** — se alguma hipótese foi refutada,
   qual é a tese nova e o que ela espera melhorar.

Assim, cada ciclo melhora o projeto com base no ciclo anterior,
repetidamente. O relatório final é entregue ao usuário a cada 7 dias.

## Regra para mim mesmo

Toda vez que um trade fechar no prejuízo, eu anoto em
`state/autoavaliacao.md` qual hipótese falhou. Toda vez que eu mudar
uma regra, eu anoto aqui o que mudou, por quê e o que eu espero que
melhore. Nunca apago um erro da lista — eu corrijo a tese.

## Comparação de teses — backtest de 90 dias reais (06/12/2026)

Preços reais da Binance, últimos 90 dias (~07/set–06/dez/2026), decisão
diária, taxas Binance (long 0,15%, short 0,10%), US$ 10.000 iniciais.
O mercado despencou ~40% na janela — período de crash, não neutro.

| Variante | Retorno | Drawdown máx. | Sharpe | Win rate | Trades |
|---|---|---|---|---|---|
| Tese atual (controle) | +3,92% | 8,45% | 0,79 | 50,0% (7/14) | 14 |
| + filtro de regime (SMA50) | +3,92% | 8,45% | 0,79 | 50,0% | 14 |
| + guarda de movimento esticado | +3,92% | 8,45% | 0,79 | 50,0% | 14 |
| + take-profit 10% (metade) | +2,68% | 6,96% | 0,65 | 66,7% (16/24) | 24 |
| Reversão à média | −9,58% | 16,77% | −1,51 | 0,0% (0/4) | 4 |
| Buy-and-hold (6 moedas) | −40,63% | 50,65% | −3,35 | — | 0 |

Walk-forward 70/30: controle −3,53% no treino, +7,08% no teste
(sem overfitting aparente, mas o resultado depende do trecho final
da queda). Take-profit: −3,04% / +6,63%. Reversão: 0 trades no
treino, −9,58% no teste.

Conclusões: (1) a tese atual foi a melhor nesta janela, mas com só
14 trades e Sharpe 0,79 — não é validação; (2) filtro de regime e
guarda de esticado foram INERTES (0 bloqueios acionáveis — o score
já embute tendência), descartados como sleeves; (3) take-profit é o
único trade-off real (menos retorno, menos drawdown, mais acerto);
(4) reversão à média foi refutada nesta janela.

CORREÇÃO: o backtest de −48% citado antes usava outro motor (só
long, score ≥60, semanal) e outro período — NÃO é comparável com
estes números e não deve ser citado como resultado da tese atual.

## Teses paralelas ao vivo — sleeves (06/12/2026)

Decisão do dono (06/12): rodar 3 teses ao mesmo tempo, no mesmo ciclo
e nos mesmos preços, cada uma com sua carteira virtual de US$ 10.000
e seus arquivos em `state/sleeves/<nome>/` (estado, histórico,
evolução). O controle segue em `state/` como sempre.

- `controle`: a tese atual (score ≥75 compra, <50 vende, short BTC/ETH/BNB/SOL).
- `take_profit`: igual ao controle + realiza o ganho com +10% (long)
  ou −10% no preço (short), fechando a posição inteira.
- `reversao`: compra quando score ≤35 (sobrevendido), vende quando
  score ≥65, nunca abre short. Refutada no backtest, mas testada ao
  vivo para confirmar ou refutar de vez.

A comparação ao vivo decide: se um sleeve provar ser melhor por um
período relevante, a tese muda para ele — e a troca é registrada aqui.

## Mais 2 sleeves — entrada antecipada e só long (06/12/2026)

Pedido do dono: mais teses em paralelo, usando o que já aprendemos.
- `entrada_antecipada`: igual ao controle, mas compra com score >= 65
  (em vez de 75) e vende abaixo de 45. Testa a crítica principal à
  tese atual: entrar tarde, depois que o movimento já aconteceu.
- `so_long`: igual ao controle, mas nunca abre short. Isola a
  pergunta "os shorts ajudam ou atrapalham?" — no backtest de 90 dias
  o ganho veio quase todo dos shorts, mas ao vivo os shorts estão
  perdendo; este sleeve mostra o outro lado da moeda.

Os 5 sleeves agora: controle, take_profit, reversao,
entrada_antecipada, so_long. Cada um com sua carteira virtual de
US$ 10.000 em `state/sleeves/<nome>/`.

## Troca de tese — controle passa a ser take_profit (07/12/2026)

Verificação condicional ordenada pelo dono em 06/12/2026 às 21:46
(-03): 3 horas depois, checar se a tese controle piorou e, se sim,
trocá-la por uma tese melhor. Condição dupla: (a) controle abaixo do
baseline; (b) algum sleeve acima do controle.

Baseline (06/12/2026 21:36 -03, ciclo 54 do controle / 19 dos sleeves):
controle US$ 9.902,55 (-0,97%); take_profit US$ 10.025,23 (+0,25%);
reversao US$ 9.932,46 (-0,68%).

Estado verificado em 07/12/2026 00:46 (-03), ciclo 58 do controle /
23 dos sleeves (último ciclo 23:54 -03):
- controle: US$ 9.877,04 (-1,23%) — PIOROU US$ 25,51 em relação ao baseline. Condição (a) verdadeira.
- take_profit: US$ 10.000,36 (+0,00%) — acima do controle. Condição (b) verdadeira.
- reversao: US$ 9.992,17 (-0,08%) — também acima do controle.
- entrada_antecipada: US$ 9.949,40 (-0,51%) — acima do controle.
- so_long: US$ 10.000,00 (0,00%) — acima do controle, mas abaixo do take_profit.

Decisão: TROCAR. A tese vencedora é o sleeve de maior valor total:
**take_profit (US$ 10.000,36)**. O controle passa a copiar exatamente
os parâmetros do take_profit em `VARIANTES["controle"]` em
`src/simulador/agente.py`: score_compra 75, score_venda 50,
inverter False, **take_profit_pct 0,10** (era 0,0), permitir_short
True. Só muda o take_profit_pct — todo o resto já era igual. A
carteira do controle (4 shorts abertos em BTC, ETH, SOL e BNB, caixa
US$ 13.166,40) foi preservada; só as regras das próximas decisões
mudam. Os sleeves continuam rodando em paralelo para a próxima
comparação.

O que eu espero que melhore: realizar o ganho com +10% (long) ou
-10% no preço (short) em vez de esperar o score cair — no backtest de
90 dias, o take-profit teve win rate 66,7% (16/24) e drawdown máximo
6,96%, contra 50,0% (7/14) e 8,45% do controle. Testes atualizados
para a nova tese (66 testes passando).
