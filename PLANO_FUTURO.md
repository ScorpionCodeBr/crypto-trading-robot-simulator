# Plano futuro — para quando (e se) o simulador provar que vale a pena

> Nada aqui é promessa. É o plano que o agente deve seguir SE o
> simulador demonstrar viabilidade econômica — ou seja, SE ele ganhar
> do buy-and-hold e do DCA no mesmo período, com risco controlado.
> Enquanto isso não acontecer, tudo continua sendo simulação.

## 1. Acrescentar mais 20 criptomoedas — vale a pena?

Hoje são 5 moedas + USDC. Ir para 25 moedas só vale a pena se:

- **Diversificação de verdade:** as 20 novas não podem ser cópias
  das 5 que já temos (mesmo setor, mesma correlação). Se todas caem
  juntas, 25 moedas não protegem nada.
- **Liquidez mínima:** só entra moeda com liquidez e volume diário
  altos o suficiente para entrar e sair sem slippage absurdo.
  O filtro anti-golpe atual (liquidez >= US$ 10 mil, volume >=
  US$ 1 mil, par com >= 1 dia) é fraco demais para 25 moedas —
  teria que subir para, por exemplo, liquidez >= US$ 1 milhão e
  volume 24h >= US$ 100 mil.
- **Custo de dados:** a CoinGecko gratuita limita requisições.
  25 moedas a cada 15 minutos pode estourar o limite. Antes de
  expandir, medir quantas chamadas por ciclo e, se preciso,
  espaçar os ciclos ou usar outra fonte.

### Como expandir, em fases (não tudo de uma vez)

1. **Fase 1 — 5 para 10:** acrescentar 5 moedas grandes e líquidas
   (ex.: as próximas do top 20 por market cap). Rodar 30 dias em
   simulação e comparar com as 5 originais.
2. **Fase 2 — 10 para 25:** só se a Fase 1 não piorar o retorno
   ajustado ao risco (Sharpe). Acrescentar por funil: top 100 por
   market cap → filtro de liquidez/volume/idade/anti-golpe →
   score → top 20.
3. **Regra de alocação:** com 25 moedas, 16% por moeda é demais.
   Teria que cair para algo como 4% por moeda (25 x 4% = 100%),
   com reserva em USDC de 20% — ou seja, no máximo 20 moedas
   com posição ao mesmo tempo. Concentração menor, mais trades,
   mais taxas: só vale se o ganho por trade continuar cobrindo
   0,8% + US$ 2.

### Quando NÃO expandir

- Se o backtest com 5 moedas continua perdendo (como os −48,35%
  em 90 dias), expandir só multiplica o prejuízo.
- Se a correlação entre as moedas for maior que 0,8 na maioria
  dos pares, a diversificação é ilusória.

## 2. Segurança — para quando virar software real de compra e venda

Hoje não há dinheiro real, chave privada, seed ou API key em
lugar nenhum. Para virar real, estas regras são obrigatórias,
antes do primeiro trade com dinheiro de verdade:

1. **Nunca guardar chave privada, seed ou API key no código,
   no repositório ou no chat.** Só em cofre de segredos, com
   acesso auditado.
2. **API key só com permissão de trade, NUNCA de saque.**
   Saque só manual, com 2FA, para endereço na whitelist.
3. **Whitelist de endereços e IP:** a corretora/DEX só aceita
   operações do IP e dos endereços conhecidos.
4. **Limites duros:** máximo por trade, máximo por dia, máximo
   de perda por dia — e um botão de emergência (kill switch)
   que para tudo e volta tudo para USDC.
5. **Testnet primeiro:** semanas operando em testnet, com
   dinheiro falso, antes de qualquer valor real. Depois,
   começar com valor pequeno que o dono pode perder.
6. **Auditoria:** cada decisão registrada (o que já fazemos em
   `state/historico.csv`), mais log de quem aprovou o quê.
7. **Separar dinheiro do código:** o robô nunca tem acesso
   direto à carteira principal; usa uma subcarteira só para
   trading, com o valor que o dono decidiu arriscar.
8. **Atualizações e dependências:** travar versões, revisar
   dependências, nunca instalar pacote sem verificar.

## 3. Perda irreversível — de quanto em quanto tempo analisar

Perda irreversível aqui significa: uma perda da qual a estratégia,
do jeito que está, não consegue se recuperar sem mudar a tese.

### Sinais de alerta — ritmo acelerado (decisão do dono, 2026-12-06)

O dono é aceleracionista: 30 dias e 3 meses são tempo demais.
A análise é em dias, não em meses.

- Drawdown (queda desde o pico) maior que 15% em 3 dias.
- Capital total abaixo de 85% do inicial (US$ 8.500 de US$ 10.000)
  por mais de 5 dias.
- 3 dias seguidos com retorno negativo e trades fechando no stop.
- Win rate abaixo de 40% em mais de 10 trades fechados.

### Cadência de análise — ritmo acelerado

| Quando | O que analisar |
|---|---|
| **Todo dia (automático)** | Drawdown e retorno do dia. Se drawdown > 10% em 1 dia, pausar novas compras e avisar. |
| **A cada 3 dias** | Win rate, taxas pagas vs. ganho, quantos trades fecharam no stop. A tese ainda está se pagando? |
| **A cada 5 dias (análise profunda)** | Comparar com buy-and-hold e DCA no mesmo período. A tese ainda ganha deles? Se não, por quê? |
| **A cada 7 dias** | Revisão da tese inteira em `RELATORIO_TESE.md`: hipóteses confirmadas ou refutadas, com números. |

### Emergência — caixa zerado antes dos dias agendados

Se o caixa em USDC zerar antes dos 3, 5 ou 7 dias agendados, NÃO
esperar a data marcada. O monitoramento (a cada 6 horas) aplica
de imediato o relatório final da tese: razões da perda com
números, qual hipótese falhou e por quê, e propostas automáticas
de melhoria em ordem de prioridade. O usuário é avisado na hora.

### Se houver perda irreversível — o que fazer

1. **Parar de comprar imediatamente.** Tudo o que ainda está
   em moeda volátil volta para USDC (na simulação) — preservar
   o que sobrou.
2. **Escrever o diagnóstico** em `RELATORIO_TESE.md` e em
   `state/autoavaliacao.md`: o que falhou, qual hipótese quebrou,
   com os números.
3. **Refazer a tese de operação:** propor uma nova tese (ex.:
   reversão à média em vez de momentum, ou ficar 100% em USDC
   em mercado de queda), com novas hipóteses testáveis.
4. **Testar a nova tese no passado** (backtest + walk-forward)
   antes de voltar a operar — e só voltar com a nova tese se
   ela ganhar do buy-and-hold no teste.
5. **Nunca apagar o erro:** a tese antiga fica registrada como
   refutada, com data e motivo.

## 4. Versão Binance — só quando o simulador der certo

Decisão do dono (2026-12-06): o robô real vai operar na Binance,
não em DEX, pelo menos no começo. Motivo: taxa baixa, sem gas por
trade, liquidez profunda, short nativo nos futuros, API estável.
DEX fica como segunda frente futura (ex.: perpétuos na Hyperliquid),
não como substituta.

Condição para começar: o simulador provar que ganha no papel, de
forma consistente, por semanas, ganhando de buy-and-hold e DCA.
Enquanto isso não acontecer, nada aqui sai do papel.

Roteiro, na ordem:

1. **Conta e chave:** conta na Binance + KYC; gerar chave de API
   só para operar (Spot & Margin / Futuros), com saque DESLIGADO
   e whitelist de IP do servidor.
2. **Testnet primeiro:** semanas operando na testnet da Binance,
   com dinheiro falso, provando que ordens, stops e shorts funcionam.
3. **Adaptar o código:** trocar a fonte de preços (CoinGecko →
   Binance) e a execução (fingir → mandar ordem de verdade, com
   `ccxt` ou `python-binance`). As regras de compra, venda, short
   e stop continuam as mesmas.
4. **Rodar 24/7 na nuvem:** servidor, não PC; limites duros de
   perda por dia e por trade; kill switch que vende tudo e volta
   para USDC.
5. **Começar pequeno:** só depois da testnet, com valor pequeno
   que o dono aceita perder; aumentar só se continuar ganhando
   por meses.

## Resumo em uma frase

Expandir só depois de provar que 5 moedas funcionam; virar real
só com chave fora do código, sem permissão de saque e com kill
switch; e revisar todo mês — se a perda for irreversível, parar,
diagnosticar e refazer a tese antes de operar de novo.
