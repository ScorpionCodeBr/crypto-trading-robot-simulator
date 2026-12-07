# Arquitetura

Simulador em Python puro, sem banco de dados e sem servidor. Tudo roda
em memória e pode ser testado offline com dados sintéticos.

```
src/simulador/
  config.py      # regras da carteira (capital, limites, stop, filtros)
  data.py        # preços reais: Binance (sem chave), CoinGecko de reserva
  dex.py         # pares de DEX via DexScreener (sem chave, só leitura)
  antigolpe.py   # filtros de risco para pares de DEX
  scoring.py     # score 0-100, pesos documentados (v2)
  portfolio.py   # carteira fictícia: comprar, vender, stop
  metricas.py    # retorno, drawdown, Sharpe, Sortino, win rate, CAGR
  backtest.py    # backtest + walk-forward (treino/teste)
  relatorio.py   # relatório HTML, sem dependências externas
  main.py        # CLI (score, backtest, dex, relatorio + modo legado)
tests/           # pytest, com dados mockados (sem internet)
```

## Fluxo

1. `data.py` ou `dex.py` traz os dados (preço, liquidez, volume).
2. `antigolpe.py` reprova pares com liquidez/volume/idade ruins.
3. `scoring.py` pontua cada moeda de 0 a 100.
4. `portfolio.py` compra (só score alto) e vende no stop.
5. `backtest.py` roda dia a dia e `metricas.py` mede o resultado.
6. `relatorio.py` gera o HTML em `results/relatorio.html`.

## Decisões

- **Nenhuma escrita fora de `results/`**: o simulador não toca em
  carteira, corretora ou DEX.
- **Sem estado escondido**: as regras estão em `config.py` e `scoring.py`,
  não em código espalhado.
- **Testável offline**: `--demo` usa dados sintéticos; os testes usam
  mocks, nunca a internet.
