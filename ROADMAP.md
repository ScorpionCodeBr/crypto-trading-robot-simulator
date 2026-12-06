# Roadmap — do simulador alfa ao robô real

> Estado em 06/12/2026: **alfa, ~75% como simulador, ~30% como
> estratégia que ganha dinheiro.** O backtest real de 90 dias perdeu
> 48%, e o agente fez só 1 ciclo real até agora. Nada aqui é promessa
> de lucro. Cada fase só começa quando a anterior provar o que promete.

## Fase 0 — Alfa (agora) — 75% do simulador pronto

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

## Fase 1 — Beta do simulador

**Objetivo:** provar que a tese se paga no papel.

- [ ] Preço intraday (velas de 1h) em vez de só diário
- [ ] Take-profit: vender parte da posição quando bater a meta
- [ ] Rebalanceamento: voltar cada moeda ao seu teto (16% long, 8% short)
- [ ] Alertas de compra, venda, short e stop
- [ ] Painel simples com evolução do capital e trades
- [ ] Comparação automática com buy-and-hold e DCA a cada 5 dias

**Critério para avançar:** 30 dias seguidos operando sozinho,
ganhando de buy-and-hold e DCA no mesmo período, com drawdown
máximo abaixo de 20%.

## Fase 2 — Simulador v1.0

**Objetivo:** simulador confiável para qualquer pessoa testar.

- [ ] Expandir de 6 para 10 moedas, só se a Fase 1 provar que vale
- [ ] Testar outras teses no backtest (reversão à média, grid)
      e ficar com a melhor, com números
- [ ] Documentação completa para contribuir (README, guia, exemplos)
- [ ] Notícias como freio secundário (pausar compras em notícia grave)
- [ ] Relatório final de 7 dias virando rotina, com tese atualizada

**Critério para avançar:** 60 dias de operação simulada com retorno
positivo e ajustado ao risco melhor que buy-and-hold e DCA.

## Fase 3 — Robô real na Binance (só se a Fase 2 provar)

**Objetivo:** operar com dinheiro de verdade, começando pequeno.
Detalhes em `PLANO_FUTURO.md` (seção 4) e `PLANO_SEGURANCA.md`.

- [ ] Conta Binance + KYC, chave só para operar, saque desligado
- [ ] Semanas na testnet da Binance, com dinheiro falso
- [ ] Trocar execução fictícia por ordens reais (ccxt/python-binance),
      mantendo as mesmas regras de compra, venda, short e stop
- [ ] Servidor na nuvem, limites duros de perda por dia, kill switch
- [ ] Começar com valor pequeno que o dono aceita perder

**Critério para aumentar o valor:** 3 meses ganhando no real,
com o mesmo comportamento do simulado.

## Fase 4 — Expansão (só se a Fase 3 provar)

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
