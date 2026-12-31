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
   US$ 10.000 por modelo, 20 moedas monitoradas, com stop e
   rebalanceamento. **Não existe um teto global único por moeda**: o
   tamanho é congelado por tese, no código (`agente.VARIANTES`,
   `teses_torneio.VARIANTES_TORNEIO`, derivado e conferido em
   `limites_pre_trade.py`). As teses de score compram 4% do capital
   inicial por moeda por padrão (`config.max_por_moeda_pct`); o
   candidato de saída por regime registra 8%; as teses do torneio
   registram as próprias formas (fatias de 3,75% a 12%, teto de 10%
   do valor atual na paridade de risco, até 4 × 4% em tranches na
   queda, e a tese de volatilidade-alvo, só de bitcoin, pode chegar
   a 80% do valor atual nessa única moeda); a régua DCA não registra
   teto por moeda nenhum. O que é comum é o piso de reserva nas
   compras novas: pelo menos 20% ficam em USDC
   (`config.reserva_minima_stablecoin_pct`, do valor atual nas teses,
   do capital inicial nas réguas) — piso conferido na hora de
   comprar, não garantia contra movimentos de preço depois. O tamanho
   fictício replica cada tese para ela poder ser medida; isso não é
   afirmação de que todo envelope acima seria prudente com dinheiro
   real (ver `PRE_TRADE_LIMITS.md`).
6. **Shorts sem alavancagem — novos shorts SUSPENSOS (portão P0.3)** —
   só BTC, ETH, BNB e SOL, e só nas sleeves que shortam, sob regra
   restrita (score ≤ 35 e momentum de 7 dias abaixo de −10%, stop de
   +10%) quando reabrirem. Estão suspensos porque o endpoint de
   funding de futuros da Binance é bloqueado por região a partir do
   runner na nuvem; o funding antes de 2026-12-16 foi cobrado como
   zero ao vivo e é remedido a partir de taxas liquidadas da proxy
   OKX onde dá para reconstruir, em linhas de correção auditáveis;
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

### Experimento separado de momentum duplo

Em 31/12/2026 foi pré-registrada uma nova hipótese v1, descrita em `DUAL_MOMENTUM_EXPERIMENT.md`: filtro de regime do Bitcoin por SMA30, tendência própria por ativo e seleção das cinco maiores relações entre retorno de 30 dias e volatilidade diária de 20 dias. Ela tem uma coorte lateral de três carteiras — tese, buy-and-hold e DCA — em `state/coorte_dual_momentum/`. Não foi adicionada às mangas comuns nem às 12 teses da coorte original; não altera a P1. A amostra só nasce no primeiro ciclo elegível com preços Binance e livro registrado. O registro da hipótese, por si só, não é evidência de rentabilidade.

A bateria histórica dos cinco snapshots de 121 dias pode ser repetida em leitura (execução atrasada, custos 1×/2×/5×) com `python scripts/run_dual_momentum_research.py` ou pelo workflow manual [Dual momentum historical research](.github/workflows/dual-momentum-research.yml). O relatório é rotulado como exploratório: essas janelas já foram consultadas durante o desenvolvimento e não são amostras intocadas de validação.

**Números honestos:** **em 2026-12-18, nenhum modelo provou nada
ainda** — a amostra viva P1 continua em curso, nenhuma tese atingiu
o piso pré-registrado, e nada abaixo é promessa de ganho. Desde
2026-12-18 uma **coorte do robô simulado** (`ROBOT_COHORT.md`, em
inglês) roda ao lado: amostra nova, separada e datada, pré-registrada
antes do primeiro ciclo, com 12 teses úteis mais as réguas
buy-and-hold/DCA dentro dela (14 carteiras fictícias de US$ 10.000)
pelo caminho do robô — intenção primeiro, limites pré-trade da própria
tese e execução fiel simulada com spread real. Ela **não** é a P1 nem
a P2, não fecha portão nenhum, e o relatório dela
(`python3 -m simulador.relatorio_coorte`, só leitura, em português)
diz "ainda não nasceu" antes do primeiro ciclo elegível e "cedo
demais" até um piso pré-registrado ser atingido. No re-run
de 2026-12-15 com o motor unificado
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

Para ver: abra o repositório no GitHub, clique na aba **Actions** e abra a
execução mais recente de **Scheduled simulator**. Se uma execução ficar
vermelha, o log mostra o erro — é assim que os erros são observados e
corrigidos. O relatório HTML também fica como artefato por 30 dias.

## Como rodar — em menos de 5 minutos

Você precisa, antes do primeiro comando: **git**, **Python 3.10 ou
mais novo** e um terminal. Este é um projeto de linha de comando —
não há instalador nem janela para abrir; tudo abaixo é digitado. Se
você nunca usou um terminal, a expectativa honesta é que este passo a
passo ainda não é para você, e a parte legível é o registro vivo no
GitHub (veja "Como acompanhar").

```bash
git clone https://github.com/ScorpionCodeBr/crypto-trading-robot-simulator.git
cd crypto-trading-robot-simulator
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Demonstração com dados sintéticos (sem internet) — medida em
# ~1 segundo numa máquina já aquecida (2026-12-18); a primeira
# execução fria pode demorar mais
python3 -m simulador.main --demo

# Pontuar moedas, backtest e relatório (tudo em modo demo)
python3 -m simulador.main score --demo
python3 -m simulador.main backtest --demo --walk-forward
# Resultados observados depois dos sinais (diagnóstico, não previsão)
python3 -m simulador.main sinais-futuros --demo --days 365
python3 -m simulador.main relatorio --demo --walk-forward

# Ler o registro vivo (só leitura, sem rede): painel único com todos
# os modelos, taxas, relógios do portão e a seção da coorte;
# julgamento do torneio com
# réguas da mesma janela; reconciliação histórico x estado
python3 -m simulador.painel
python3 -m simulador.julgamento_torneio
python3 -m simulador.reconciliacao_estado
# A coorte do robô simulado (amostra separada e datada, 12 teses mais
# as réguas buy-and-hold/DCA; diz "ainda não nasceu" antes do primeiro
# ciclo e "cedo demais" até um piso pré-registrado — nenhum modelo
# provou nada)
python3 -m simulador.relatorio_coorte
```

`python3 -m simulador.main --help` lista os 12 subcomandos;
`score --json` entrega scores legíveis por máquina (o padrão é
tabela). Toda saída de demo, HTML incluído, carrega faixa de dados
sintéticos, e `ciclo --demo` é recusado antes de qualquer escrita:
preço sintético nunca toca o estado vivo (corrigido em 2026-12-18,
testado byte a byte).

Com preços reais (Binance; CoinGecko só se ela não devolver nada —
sem chave, sem login). Estes comandos **exigem internet**, e o
segundo bloco de DEX usa um endereço de exemplo que você precisa
trocar pelo seu:

```bash
python3 -m simulador.main backtest --coins bitcoin,ethereum,solana --days 90
# Resultados posteriores aos sinais, líquidos de custos de ida e volta
python3 -m simulador.main sinais-futuros --coins bitcoin,ethereum,solana --days 365
python3 -m simulador.main dex --busca SOL
# troque o placeholder por um endereço real de token:
python3 -m simulador.main dex --token <endereco-do-token>
```

`--days` conta os fechamentos diários buscados, e os primeiros 31
são o aquecimento do score, então `--days 90` roda um período de 59
dias (a saída diz `period: 59 days`); peça `--days 121` para 90 dias
de operação (121 fechamentos = 31 de aquecimento + 90).

Rode os comandos a partir da raiz do repositório, porque `state/` e
`results/` são relativos a ela. Depois da instalação editável acima,
você **não** precisa do prefixo `PYTHONPATH=src`: ela coloca o pacote
no caminho do Python (conferido num ambiente virtual limpo em
2026-12-18; versões anteriores deste manual carregavam o prefixo em
tudo, e ele era redundante). O prefixo continua funcionando, e é o
jeito de rodar de um clone limpo sem instalar nada. A suíte completa
de testes (offline, dados mockados):

```bash
python3 -m pytest tests/ -q
```

### Windows (PowerShell)

O bloco bash acima não roda como está escrito no Windows: não existe
`source` e `python3` podem não existir. O mesmo passo a passo,
traduzido (acrescentado
em 2026-12-18 depois que uma revisão de cliente oculto encontrou o
Windows fora do manual; **ainda não retestado num Windows real** — se
algum comando for diferente no seu, esse relato é justamente a prova
que esta seção ainda deve):

```powershell
git clone https://github.com/ScorpionCodeBr/crypto-trading-robot-simulator.git
cd crypto-trading-robot-simulator
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m simulador.main --demo
python -m simulador.painel
python -m simulador.reconciliacao_estado
```

Se o PowerShell recusar o script de ativação, rode antes
`Set-ExecutionPolicy -Scope Process RemoteSigned`, ou pule a ativação
e chame `.\.venv\Scripts\python` direto. Tudo acima é só leitura ou
sintético; nada opera, e a demonstração não precisa de internet.

Saída esperada: carteira final fictícia, score de cada moeda, trades
executados e o relatório do backtest.


### Estudo de resultados posteriores aos sinais

O comando somente leitura `sinais-futuros` mede o que aconteceu depois
dos sinais históricos para horizontes de 1, 3, 7 e 14 dias. O sinal usa
somente fechamentos até o dia *t*; a entrada-proxy é o fechamento do dia
seguinte, deliberadamente atrasada, e o cálculo desconta taxa spot +
slippage tanto na entrada quanto na saída:

```bash
python3 -m simulador.main sinais-futuros --days 365
python3 -m simulador.main sinais-futuros --snapshot data/recorded/seu-snapshot.json --json
```

É um diagnóstico descritivo, não um backtest de carteira, previsão ou
evidência P1. Os snapshots diários não guardam o preço de abertura seguinte
nem candles horários OHLC; portanto, o comando não afirma simular stops
intradiários, profundidade do livro, impacto de mercado ou fills reais.
As observações entre moedas continuam correlacionadas, e comparar várias
faixas/horizontes aumenta a chance de encontrar um resultado casualmente
bom. Não ajuste uma tese apenas com esse resultado: use-o para decidir o
que merece um novo teste pré-registrado e separado.


Para uma premissa de execução diária mais rigorosa, acrescente `--execucao-atrasada`:

```bash
python3 -m simulador.main backtest --coins bitcoin,ethereum,solana --days 365 --execucao-atrasada --walk-forward
```

O sinal é calculado apenas com fechamentos disponíveis até o dia anterior,
e o fechamento diário seguinte é usado como preço-proxy de execução. A
tese, o buy-and-hold e o DCA usam a mesma premissa de atraso. É um teste de
sensibilidade, não uma simulação intradiária de livro de ofertas; o modo
legado de sinal e execução no mesmo fechamento continua como padrão para
preservar a reprodutibilidade histórica.


## Estrutura

59 módulos em `src/simulador/`, agrupados pelo papel de cada um. Um
teste (`tests/test_readme_estrutura.py`) falha quando um módulo entra
ou sai sem esta lista acompanhar, então ela não fica velha em silêncio
de novo — em 2026-12-18 ela listava 10 módulos e o pacote tinha 51.

- **O ciclo vivo fictício** — `agente.py` (o ciclo horário e as
  variantes congeladas das teses), `config.py` (regras da carteira e
  taxas, fonte única), `data.py` (preços reais, uma fonte por ciclo,
  fonte registrada), `rede.py` (política de limite de requisições dos
  dados públicos), `scoring.py` (score v2, 0-100, pesos documentados),
  `portfolio.py` (carteira fictícia: comprar, vender, stop, short),
  `teses_torneio.py` (as nove teses do torneio), `governador.py`
  (governador de risco), `ciclo_idempotente.py` (ciclo duplicado é
  recusado; uma queda no meio de salvar termina exatamente uma vez),
  `estado_atomico.py` (estado atômico, backups, diário verificável),
  `funding_liquidado.py` (livro de funding liquidado e correções
  auditáveis), `sombra_ciclo.py`, `qualidade_dados.py`,
  `risco_sombra.py`, `livro_sombra.py` e `intencoes_sombra.py`
  (breakers, risco, livro de ofertas real e intenções em sombra,
  registrados todo ciclo; não bloqueiam nada ao vivo),
  `texto_recusa.py` (texto de recusa com teto e inerte, compartilhado por toda fronteira), `alerta_ciclo.py` (o silêncio em si alerta), `alerta_cadeia.py`
  (a cadeia de checagem que se redispara, observada viva mantendo a
  cadência e colapsando uma duplicata em 2026-12-18, mais um alerta
  por issue cuja entrega a um humano continua não observada; a
  cadência não é garantida pelo runner),
  `alerta_carteiras.py` (silêncio de carteira atrás de um controle
  fresco, julgado em ciclos de controle perdidos, uma issue agregada),
  `ensaio_alerta.py` (o ensaio manual e separado desse canal de
  issue: registro vivo saudável ou recusa, silêncio sintético
  rotulado, uma issue com faixa explícita criada e fechada na mesma
  rodada; disparado em 2026-12-18 com a autorização datada do
  dono (run 50398823181, issue nº 1 aberta e fechada; o
  recebimento humano da notificação continua sem confirmação,
  e R12/S20 seguem abertos até ela chegar) —
  `OPERACAO.md`),
  `fitas_idempotentes.py` (as fitas em sombra anteriores às teses leem
  a identidade de ciclo das carteiras, então um ciclo repetido não
  observa nada duas vezes), `monitoramento.py`
  (eventos estruturados e saúde do ciclo), `rotacao_registro.py`
  (rotação de registro em ensaio: inventário só-leitura, plano e
  cópia com prova de equivalência; sem modo no lugar —
  `RECORD_ROTATION.md`).
- **Busca de mercado** — `dex.py` (pares de DEX, API pública, sem
  chave, só leitura), `antigolpe.py` (filtros de risco desses pares;
  passar neles não significa que o token é seguro).
- **A coorte do robô simulado** (amostra separada e datada,
  `ROBOT_COHORT.md`) — `coorte_robo.py` (12 teses mais as réguas pelo
  caminho do robô), `coorte_livro.py` (o livro e a persistência dela),
  `intencao.py` (o contrato único de intenção de ordem),
  `intencao_primeiro.py` (motor intenção-primeiro; o caminho vivo da
  P1 não troca para ele no meio da amostra), `limites_pre_trade.py`
  (limites pré-trade derivados de cada tese, nunca inventados),
  `execucao_simulada.py` (execução fiel simulada: spread real, taxas,
  slippage).
- **Evidência e portões** — `portao.py` (o portão P0/P1/P2
  pré-registrado), `evidencia_p1.py`, `regime_p1.py`,
  `evidencia_funding.py` e `evidencia_p2.py` (coletores mecânicos;
  evidência de calendário nunca é fingida), `julgamento_torneio.py`
  (réguas da mesma janela desde cada nascimento, sem veredito antes
  do piso), `reconciliacao_estado.py` (histórico reproduzido contra o
  estado, divergências nomeadas), `custos_diagnostico.py` (bruto
  contra cada custo), `validacao.py` (diagnósticos honestos de
  validação, nunca evidência de portão), `short_reabertura.py`
  (design offline de reabertura de short: evidência de funding
  recomputada mais decisão datada, fechado por padrão; shorts seguem
  suspensos — `SHORT_REOPENING.md`), `reguas.py` (os denominadores
  fechados por trás de cada porcentagem; gera `REGUAS.md`).
- **Comandos e relatórios** — `main.py` (CLI: score, backtest, dex,
  relatorio, ciclo, autoavaliacao, relatorio-financeiro, portao-p1,
  portao-p2, funding-evidencia, funding-coletar), `painel.py` (painel
  só leitura com todos os modelos, taxas, relógios do portão e a
  coorte do robô simulado na ordem do pré-registro, nunca ranking),
  `painel_html.py` (painel HTML estático e offline de saúde, só leitura),
  `relatorio_coorte.py` (relatório da coorte, só leitura, em
  português), `relatorio.py` e `relatorio_financeiro.py` (relatórios
  HTML, sem dependências externas), `autoavaliacao.py` (o relatório do
  agente para ele mesmo), `backtest.py` (o mesmo motor do agente vivo,
  mais walk-forward), `metricas.py` (retorno, drawdown, Sharpe,
  Sortino, win rate, CAGR).
- **Robô futuro, preparado e desligado** — nada aqui consegue operar:
  `order_machine.py` (intenção, risco pré-trade, envio idempotente),
  `mock_exchange.py` (o único transporte que acompanha o projeto),
  `ensaio_mock.py` (ensaio completo em mock), `exchange_adapter.py`
  (adaptador desligado atrás do portão), `testnet.py` (guarda offline
  de uma futura camada de testnet), `credential_guard.py` (tratamento
  de credencial desenhado sem credencial nenhuma), `kill_switch.py`
  (parada de emergência, preparação offline).

`tests/` guarda a suíte pytest (dados mockados ou gravados, sem
internet); `state/` é o registro vivo que o ciclo na nuvem commita de
volta a cada hora.
## Documentação

- `ARCHITECTURE.md` — como o projeto é organizado
- `STRATEGY.md` — estratégia, pesos do score e limites
- `SECURITY.md` — o que o projeto nunca faz e regras de segurança
- `CONTRIBUTING.md` — como contribuir
- `THESES.pt-BR.md` — cada tese viva, régua e critério pré-registrado
- `REGUAS.md` — denominadores fechados por trás de cada porcentagem
- `SPEED.md` — rapidez de resposta medida em dados reais e hostis, tetos declarados
- `ROBOT_COHORT.md` — a coorte original do robô simulado: 12 teses
  + réguas, congelada ao lado da P1; relatório com
  `python -m simulador.relatorio_coorte`
- `DUAL_MOMENTUM_EXPERIMENT.md` — pré-registro da hipótese lateral
  de momentum duplo e seus critérios; relatório com
  `python -m simulador.relatorio_coorte --coorte coorte_dual_momentum`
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
