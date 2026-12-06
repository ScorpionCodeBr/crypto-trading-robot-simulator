# Roadmap — do simulador alfa ao robô real (acelerado)

> Estado em 06/12/2026: **alfa, ~75% como simulador, ~30% como
> estratégia que ganha dinheiro.** O backtest real de 90 dias perdeu
> 48%, e o agente fez só 1 ciclo real até agora. Nada aqui é promessa
> de lucro.
>
> **Prazo decidido pelo dono em 06/12/2026: tudo pronto em no máximo
> 10 dias, versão real (Fase 3) no dia 11, Fase 4 logo depois.**
>
> ⚠️ **Aviso honesto, que fica registrado:** prazo não muda número.
> Se no dia 10 a estratégia ainda estiver perdendo no papel, lançar
> com dinheiro real no dia 11 é esperado que perca dinheiro de
> verdade. Por isso o dia 10 tem um checkpoint go/no-go (abaixo):
> se os números estiverem ruins, a Fase 3 começa na testnet e com
> valor mínimo, e só aumenta quando provar que ganha. O dono decide
> no dia 10, com os números na mão.

## Fase 0 — Alfa (agora, dia 0) — 75% do simulador pronto

**O que já existe:**
- Score das moedas (tendência, momentum, volume, volatilidade, estabilidade)
- Backtest + walk-forward, métricas (Sharpe, Sortino, drawdown)
- Agente a cada 15 min, preços reais (Binance, CoinGecko como reserva)
- Compra (long) e short sem alavancagem (BTC, ETH, BNB, SOL)
- Reserva de 20% em USDC, stops, limites por trade
- Autoavaliação da tese, relatório financeiro, plano de segurança

**O que falta para sair do alfa:**
- [ ] Ciclo agendado rodando sozinho por 7 dias seguidos, sem falha
- [ ] Pelo menos 20 ciclos reais registrados em `state/evolucao.csv`
- [ ] Short testado em ciclo real (abrir e fechar com lucro ou stop)
- [ ] Taxa de falha do ciclo por limite de API abaixo de 5%

## Fase 1 — Beta do simulador (24 horas — até 07/12/2026, 06:22)

**Objetivo:** provar que a tese se paga no papel.

- [ ] Preço intraday (velas de 1h) em vez de só diário
- [ ] Take-profit: vender parte da posição quando bater a meta
- [ ] Rebalanceamento: voltar cada moeda ao seu teto (16% long, 8% short)
- [ ] Alertas de compra, venda, short e stop
- [ ] Painel simples com evolução do capital e trades
- [ ] Comparação automática com buy-and-hold e DCA

**Critério para avançar:** 24 horas operando sozinho, ganhando de
buy-and-hold e DCA no mesmo período, com drawdown máximo abaixo
de 20%. Se perder, a tese é refeita antes de avançar.

## Fase 2 — Simulador v1.0 (a partir de 48 horas — 08/12/2026, 06:22 — até o dia 10)

**Objetivo:** simulador confiável para qualquer pessoa testar.

- [ ] Expandir de 6 para 10 moedas, só se a Fase 1 provar que vale
- [ ] Testar outras teses no backtest (reversão à média, grid)
      e ficar com a melhor, com números
- [ ] Documentação completa para contribuir (README, guia, exemplos)
- [ ] Notícias como freio secundário (pausar compras em notícia grave)
- [ ] Relatório final de 7 dias virando rotina, com tese atualizada

**Checkpoint go/no-go — dia 10:** com 10 dias de operação simulada,
o dono decide com os números na mão: se o retorno for positivo e
melhor que buy-and-hold e DCA, lança a Fase 3. Se for negativo,
a Fase 3 começa só na testnet e com valor mínimo.

## Fase 3 — Robô real na Binance (logo depois, SE o simulador for bem-sucedido)

**Objetivo:** operar com dinheiro de verdade, começando pequeno.
Detalhes em `PLANO_FUTURO.md` (seção 4) e `PLANO_SEGURANCA.md`.

Se o simulador for bem-sucedido no checkpoint do dia 10 (retorno
positivo, melhor que buy-and-hold e DCA, com boa probabilidade de
acerto), a Fase 3 começa na sequência, sem esperar: conta Binance +
KYC, chave só para operar, saque desligado, testnet validada,
troca da execução fictícia por ordens reais (ccxt/python-binance)
mantendo as mesmas regras, servidor na nuvem, limites duros de
perda por dia, kill switch, começando com valor pequeno que o
dono aceita perder.

**Critério para aumentar o valor:** continuar ganhando no real,
com o mesmo comportamento do simulado. Se perder 3 dias seguidos,
volta para a testnet e a tese é refeita.

## Se o simulador for malsucedido — continuar testando

Se no checkpoint o simulador estiver perdendo, NÃO há lançamento
real. O trabalho volta para o simulador e continua em testes até
ele estar pronto: refazer a tese, testar outras estratégias no
backtest (reversão à média, grid), ajustar parâmetros, e só sair
desse ciclo quando gerar ganhos no papel com muito boa
probabilidade de acerto — retorno positivo e consistente, melhor
que buy-and-hold e DCA, em mais de um período de teste. Aí sim,
na sequência, começa a Fase 3.

## Fase 4 — Expansão (logo depois da Fase 3, se ela for bem-sucedida)

- [ ] 25 moedas, com filtros de liquidez mais duros e 4% por moeda
- [ ] Versão para DEX de perpétuos (ex.: Hyperliquid) como segunda frente
- [ ] Ajuste automático de parâmetros (sem mudar a tese sem teste)

## Regras que valem em todas as fases

1. Nunca operar com dinheiro real antes da hora, nunca pedir
   chave privada, seed ou API key no chat ou no código.
2. Nunca apagar um erro: tese refutada fica registrada com data e motivo.
3. Nenhuma fase avança sem números: backtest + walk-forward + operação
   real simulada, sempre comparando com buy-and-hold e DCA.
4. O dono decide as moedas e os valores; o agente decide o resto
   sozinho e avisa quando precisa de uma decisão dele.
