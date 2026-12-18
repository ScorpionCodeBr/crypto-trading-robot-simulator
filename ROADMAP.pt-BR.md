# Roteiro — simulador em papel primeiro, robô só pelo portão

> Atualizado em **2026-12-17**. Substitui o roteiro de 2026-12-06, cujas
> caixas com data vencida e porcentagens sem denominador (~75%/~30%,
> depois citadas como ~80%/~30%) foram ultrapassadas pelos fatos. A
> prontidão agora é a contagem de fatias nomeadas em **`REGUAS.md`**
> (gerado de `src/simulador/reguas.py`): em 2026-12-17, antes das frentes
> paralelas daquele dia, **simulador v1.0 12/22 = 54,5%** e **engenharia
> do robô real 4/20 = 20,0%** — régua mais alta e escrita, não trabalho
> perdido; o `REGUAS.md` explica a diferença e traz sempre a contagem
> atual. Nada aqui é promessa de lucro. Só dinheiro fictício.

> **Atualização 2026-12-18 (0.6.0).** O `REGUAS.md` lê agora simulador
> 21/22 e engenharia do robô 17/20; as fatias abertas estão nomeadas lá,
> e a lista de 2026-12-17 abaixo do que restava aberto (token de workflow,
> ponte de intenção, alerta de silêncio, runbook, ensaio em mock) é
> história, não estado atual. Uma coorte separada e datada do robô simulado
> (12 teses mais as réguas, `ROBOT_COHORT.md`) roda ao lado da P1 pelo
> caminho intenção-primeiro; o caminho vivo da P1 não troca no meio da
> amostra (decisão datada do autor). O checador de silêncio agora é uma
> cadeia que se redispara, com alerta por issue — construída, ainda não
> observada viva, então R12/S20 continuam abertos. Nenhum modelo provou
> nada. A 0.6.0 adiciona o design offline de reabertura de short
> (sombra; shorts seguem suspensos), a rotação de registro em ensaio
> com prova de equivalência (sem modo no lugar) e correções dos
> clientes ocultos (NaN não passa mais no filtro anti-golpe). Réguas
> inalteradas; evidência de calendário nunca é fingida.

> **Atualização 2026-12-18, depois (0.7.0).** A coorte do robô simulado
> nasceu viva às 17:57:23 UTC (manifesto no estado aa18273: 12 teses mais
> buy_and_hold/dca, US$ 10.000 fictícios cada, sem shorts, funding não
> verificado), 78 fills de compra contra o livro real, reconciliação
> exata, todo veredito cedo demais; o relatório dela agora nomeia a
> parcela mid-versus-referência e a conta de execução fecha ao centavo.
> Um ensaio manual do alerta por issue existe separado da cadeia do
> checador (`ensaio-alerta.yml`, só disparo manual, com guardas) e NÃO foi
> disparado; o checador ainda era um único run na leitura das 18:10 UTC,
> então R12/S20 continuam abertos. Os clientes ocultos da 0.6.0 fecharam
> um furo grave offline: o funding do ensaio tem de ladrilhar exatamente
> [abertura, fechamento] da fonte verificada, ou não há P&L. Réguas
> inalteradas: simulador 21/22, engenharia do robô 17/20. Nenhum modelo
> provou nada.

> **Atualização 2026-12-18, depois da leitura das 18:10 UTC acima.**
> Essa leitura foi superada: o checador foi então observado vivo
> mantendo a cadência — três checagens a cerca de 60 minutos uma da
> outra (17:20, 18:21 e 19:21 UTC) — e colapsando uma duplicata (o run
> agendado 50360588558 ficou na fila atrás do sono do redisparo, virou
> o único sucessor, checou verde e assumiu a cadeia sozinho; sem
> duplicata, sem issue falsa). O token de workflow foi concedido em
> 2026-12-17 e o push seguro do ciclo foi provado vivo em 2026-12-18
> (run 50331646124, merge e7a5e8a). O que continua não observado é a
> entrega da issue a um humano: o ensaio (`ensaio-alerta.yml`) está
> construído, NÃO foi disparado e precisa do aval datado do dono. S20
> e R12 continuam abertos só pela entrega a um humano; simulador
> 21/22, engenharia do robô 17/20, a v1.0 NÃO está declarada e nenhum
> modelo provou nada.

## Onde as coisas estão de fato

- **Medição (portão P0): fechado em 2026-12-15.** Motor de decisão único
  para o vivo e o backtest, candles fechados, taxas de fonte única,
  funding medido e marcado como parcialmente medido, novos shorts
  suspensos em código, teses congeladas e versionadas, réguas vivas
  buy-and-hold/DCA, governador de risco, coletores mecânicos do portão.
  Ver `PORTAO.md`.
- **Evidência da tese (portão P1): aberto, e reprovado no que já foi
  medido.** O controle tinha 1 dia vivo e 1 trade fechado na leitura de
  2026-12-17 (mínimos 30/30), atrás do buy-and-hold na amostra, e o P1.2
  não pode ser resgatado para a tese atual escolhendo janelas. Um
  candidato de saída por regime roda como sleeve de comparação
  pré-registrado; sem veredito antes de ≥30 dias e ≥30 trades fechados.
- **Testnet (portão P2): não iniciado, por regra** — só abre depois do
  P1. Preparação offline (guarda de segurança, formato de evidência) é
  engenharia, nunca progresso de P2.
- **20 modelos vivos** (os 11 originais mais nove teses de torneio
  nascidas por código a partir de 2026-12-17, `THESES.pt-BR.md`),
  US$ 10.000 fictícios cada, ciclo horário, estado commitado. Um comando
  só, de leitura, mostra tudo: `PYTHONPATH=src python -m simulador.painel`;
  o julgamento do torneio roda as duas réguas de novo desde o nascimento
  de cada manga (`python -m simulador.julgamento_torneio`) e não dá
  veredito antes dos pisos pré-registrados.

## O que está sendo construído (fatias de código, `REGUAS.md`)

Execução simulada fiel atrás de flag, validação avançada (walk-forward
rolante, bootstrap, sensibilidade a custos, comparações múltiplas),
disjuntores de dados que falham fechados, estado atômico e replay,
diagnóstico de risco e limites em sombra, novas teses candidatas
pré-registradas, intenções de ordem com risco pré-trade, máquina de
estados de ordem idempotente, adapter de testnet travado pelo portão com
transporte mock, tratamento de segredos sem segredo real, kill switch
ensaiado e aceitação final como usuário. A maior parte dessa lista
entrou em 2026-12-17, em cinco frentes paralelas mais a integração
delas, e o runbook de hospedagem e o ensaio mock completo fecharam
depois. Fatias abertas hoje: S20, R02, R03 e R12 — nomeadas fatia a
fatia no `REGUAS.md` (S20 e R12 só pela entrega da issue a um humano,
R02 aberto até a próxima amostra por decisão datada, nunca trocado no
meio da P1, e R03 pelos números pré-trade do próprio robô, um
pré-registro da P2 e decisão de risco do dono).
O que mudaria decisões vivas
entra como sombra/diagnóstico/flag desligada, ou espera decisão datada
do dono — a amostra do P1 nunca é quebrada em silêncio.

## O que código não acelera (portões declarados, `REGUAS.md`)

Tempo de mercado do P1 (≥30 dias vivos e ≥30 trades fechados, batendo
buy-and-hold e DCA líquidos de taxas em mais de um regime); o relógio de
7 dias de verificação de funding mais uma decisão datada; o P2 (≥14 dias
de testnet depois do P1); conta, verificação de identidade e chave só de
negociação do próprio dono; e uma decisão nova e expressa de dinheiro
real. Passar em todos os portões não autoriza nada sozinho. Se um portão
falhar, não há lançamento nem atalho: a tese é refeita pela regra de
troca pré-registrada e o simulador continua testando.

## Regras em todas as fases

1. Nunca dinheiro real, mainnet ou negociação real sem decisão nova e
   expressa do dono; nunca pedir chave privada, seed ou chave de API no
   chat ou no código. Capital fictício fica em US$ 10.000 por modelo.
2. Nunca apagar um erro: tese refutada e resíduo antigo rotulado
   (`OPERACAO.md`) ficam registrados com data e motivo.
3. Nenhuma fase anda sem números, sempre contra buy-and-hold e DCA na
   mesma janela, líquidos de taxas.
4. O portão (`PORTAO.md`) é pré-registrado: limiares só mudam em versão
   nova e datada, nunca retroativamente. Novos shorts ficam suspensos
   com funding não verificado; testnet é obrigatória antes de qualquer
   dinheiro real, seja qual for o resultado em papel.
5. Porcentagem só vem do `REGUAS.md`: feche uma fatia nomeada com
   evidência, regenere, e o número anda de forma verificável.
