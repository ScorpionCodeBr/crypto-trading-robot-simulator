# Simulador que vira Robô Trader de Cripto

> Treine de graça, sem gastar nada. Quando estiver pronto, ele vira um robô
> que compra e vende cripto sozinho.

Hoje este projeto é um **simulador open source, sem dinheiro real**, para
testar estratégias de montagem de carteira de criptomoedas. O objetivo
final é evoluir para um agente trader automático — mas só depois que o
simulador provar, com testes e backtest, que a estratégia vale alguma coisa.

> ⚠️ **Isto NÃO é um robô de compra real, NÃO é consultoria financeira e NÃO
> promete lucro.** É um laboratório: você testa uma ideia com dinheiro
> fictício, mede o resultado e só depois decide se a ideia vale alguma coisa.
> Nenhuma chave privada, seed, senha ou API key deve ser colocada neste
> repositório. Nunca.

## O que ele faz

1. **Coleta preços** — da API pública da Binance (sem chave nem login),
   com a CoinGecko como reserva se a Binance falhar. O agente 24/7
   usa SÓ preços reais: se as duas fontes falharem, o ciclo não opera
   nada — ele nunca usa dados sintéticos. Dados sintéticos existem só
   para o modo `--demo` e para os testes, e não refletem o mercado real.
2. **Pares de DEX** — busca pares via DexScreener (API pública, sem chave):
   preço, liquidez, volume 24h, market cap, idade do par.
3. **Anti-golpe** — reprova pares com liquidez ou volume muito baixos,
   par muito novo ou variação absurda. Passar nos filtros **não**
   significa que o token é seguro.
4. **Pontua cada moeda** — score v2 de 0 a 100, com pesos documentados
   em `STRATEGY.md` (tendência, momentum, volume, volatilidade,
   estabilidade e ajuste de liquidez). Não é previsão mágica.
5. **Monta uma carteira fictícia** — capital inicial fictício de
   US$ 10.000, no máximo 10% por moeda, com stop e rebalanceamento.
6. **Shorts sem alavancagem — novos shorts SUSPENSOS (portão P0.3)** —
   só BTC, ETH, BNB e SOL, e só nas sleeves que shortam, sob regra
   restrita (score ≤ 35 e momentum de 7 dias abaixo de −10%, stop de
   +10%) quando reabrirem. Estão suspensos porque o endpoint de
   funding de futuros da Binance é bloqueado por região a partir do
   runner na nuvem; o funding não foi medido antes de 2026-12-16 e
   desde então é medido/aplicado via proxy da OKX ainda não
   verificada, então nenhum short novo pode abrir até a verificação
   (shorts legados já abertos continuam sendo gerenciados e
   fechados). O P&L histórico de shorts é provisório — termo de
   funding só parcialmente medido (provisional — funding term only
   partly measured).
7. **Backtest + walk-forward** — roda a estratégia no passado e divide
   em treino (70%) e teste (30%) para evidenciar overfitting. Mostra
   retorno, drawdown, Sharpe, Sortino, win rate e CAGR.
8. **Relatório HTML** — gera `results/relatorio.html`, sem dependências
   externas.
9. **Vinte modelos em paralelo** — as teses de score, as réguas
   buy-and-hold/DCA e, desde 2026-12-17, nove teses de torneio
   estruturalmente diferentes (rompimento, cruzamento de médias,
   reversão RSI, momentum relativo, volatilidade-alvo, paridade de
   risco, caixa inteligente, tranches na queda, saída trailing), cada
   uma com carteira fictícia própria de US$ 10.000 e piso de julgamento
   pré-registrado (`THESES.pt-BR.md`). Um coletor roda as duas réguas de
   novo desde o nascimento de cada manga antes de qualquer veredito, e
   não há veredito antes do piso. Breakers de dados e limites de risco
   rodam em sombra todo ciclo: registram o que teriam feito, bloqueiam
   nada.

**Números honestos:** no re-run de 2026-12-15 com o motor unificado
sobre dados gravados (portão P0.1 em `PORTAO.md`), a controle-v2 fez
**+5,82% em 90 dias** — e ela nunca shorta (`permitir_short=False`),
então esse número **não contém P&L de short**. Uma segunda janela
disjunta (2026-04-17..2026-08-15, também de queda) perdeu **−3,66%**
contra buy-and-hold −16,57% / DCA −7,81%, e uma varredura
diagnóstica pré-registrada pelo primeiro regime de não-queda
(2025-04-19..2025-08-17, escolhido só pela régua buy-and-hold antes
de rodar a tese) fez **+5,34%** contra buy-and-hold **+19,59%** /
DCA **+22,80%** — positivo na alta, mas muito atrás de simplesmente
segurar. O portão P1.2 (dois regimes disjuntos vencendo as duas
réguas) **não está cumprido**; ver `PORTAO.md`. Já os retornos ao vivo
de carteiras com shorts legados são provisórios — termo de funding
só parcialmente medido (provisional — funding term only partly
measured, portão P0.3).

## Como acompanhar (nuvem, 24/7, grátis)

O agente roda sozinho na nuvem, a cada 1 hora, pelo GitHub Actions
(workflow `Scheduled simulator`, em `.github/workflows/agendado.yml`).
É grátis, dentro do limite gratuito do GitHub Actions.

Em cada ciclo ele busca preços reais na Binance (CoinGecko só como
reserva do ciclo inteiro), pontua as moedas e só opera (fictício)
quando os limites congelados de cada tese mandam (`VARIANTES` em
`src/simulador/agente.py` é a fonte única: a tese controle compra
com score >= 60 e ganho esperado acima das taxas). Taxas do modelo
Binance, fonte única em `config.py`: long 0,1% + slippage 0,05%;
short 0,05% + slippage 0,05%; gás zero. Se não
compensar, ele fica parado, e isso também fica registrado.

O estado fica em `state/estado.json` (caixa e posições fictícias) e cada
decisão fica em `state/historico.csv` (data, moeda, ação, score, preço,
taxas e motivo). O histórico econômico fica em `state/evolucao.csv`:
um snapshot por ciclo com caixa, valor total, retorno, posições e
taxas acumuladas — é com ele que se analisa perdas e ganhos depois.
O relatório financeiro (`results/relatorio_financeiro.html`, comando
`relatorio-financeiro`) resume tudo: capital inicial/final, ganho/perda,
taxas totais, compras, vendas e evolução por ciclo. O workflow commita
os arquivos de `state/` de volta no repositório a cada ciclo.

Para ver: abre o repositório no GitHub, clica na aba **Actions**, abre a
execução mais recente de **Scheduled simulator**. Se uma execução ficar
vermelha, o log mostra o erro — é assim que os erros são observados e
corrigidos. O relatório HTML também fica como artefato por 30 dias.

## Como rodar

```bash
python3 -m venv /tmp/venv-simulador
source /tmp/venv-simulador/bin/activate
pip install -e .[dev]

# Demonstração rápida, com dados sintéticos (sem internet)
python3 -m simulador.main --demo

# Subcomandos
PYTHONPATH=src python3 -m simulador.main score --demo
PYTHONPATH=src python3 -m simulador.main backtest --demo --walk-forward
PYTHONPATH=src python3 -m simulador.main dex --busca SOL
PYTHONPATH=src python3 -m simulador.main dex --token <endereco-do-token>
PYTHONPATH=src python3 -m simulador.main relatorio --demo --walk-forward

# Ler o registro vivo (só leitura, sem rede): painel único com todos
# os modelos, taxas e relógios do portão; julgamento do torneio com
# réguas da mesma janela; reconciliação histórico x estado
PYTHONPATH=src python3 -m simulador.painel
PYTHONPATH=src python3 -m simulador.julgamento_torneio
PYTHONPATH=src python3 -m simulador.reconciliacao_estado

# Com preços reais da CoinGecko (sem chave)
PYTHONPATH=src python3 -m simulador.main backtest --coins bitcoin,ethereum,solana --days 90
```

> Rode os comandos a partir da raiz do repositório, com `PYTHONPATH=src`.
> O modo antigo (`python3 -m simulador.main --demo`) continua funcionando.

Saída esperada: carteira final fictícia, score de cada moeda, trades
executados e o relatório do backtest.

## Estrutura

```
src/simulador/
  config.py      # regras da carteira: capital, limites, stop, filtros
  data.py        # preços reais: Binance (sem chave), CoinGecko de reserva
  dex.py         # pares de DEX via DexScreener (sem chave, só leitura)
  antigolpe.py   # filtros de risco para pares de DEX
  scoring.py     # score v2, 0-100, pesos documentados
  portfolio.py   # carteira fictícia: comprar, vender, stop
  metricas.py    # retorno, drawdown, Sharpe, Sortino, win rate, CAGR
  backtest.py    # backtest + walk-forward (treino/teste)
  relatorio.py   # relatório HTML, sem dependências externas
  main.py        # CLI: score, backtest, dex, relatorio
tests/           # pytest, com dados mockados (sem internet)
```

## Documentação

- `ARCHITECTURE.md` — como o projeto é organizado
- `STRATEGY.md` — estratégia, pesos do score e limites
- `SECURITY.md` — o que o projeto nunca faz e regras de segurança
- `CONTRIBUTING.md` — como contribuir
- `THESES.pt-BR.md` — cada tese viva, régua e critério pré-registrado
- `REGUAS.md` — denominadores fechados por trás de cada porcentagem
- `RUNBOOK_TESTNET.pt-BR.md` — preparação de testnet travada por portão
  (não começou; sem chave, sem transporte de rede)

## Como contribuir

Leia `CONTRIBUTING.md`. Ideias bem-vindas, principalmente:

- novas regras de score — desde que explicáveis e testáveis
- filtros anti-golpe: liquidez mínima, idade do token, contrato verificável
- métricas de risco: drawdown, volatilidade, concentração
- melhorias no backtest para evitar overfitting

Não envie PR com: chaves, carteiras reais, promessa de retorno ou
integração com compra real em DEX sem revisão de segurança.

## Licença

MIT — veja `LICENSE`.
