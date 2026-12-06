# Estratégia

## Ideia em uma frase

Comprar (com dinheiro fictício) poucas moedas com tendência de alta,
momentum moderado, volume relevante e volatilidade controlada — e vender
no stop se cair 15%.

## Score v2 (0 a 100)

| Componente | Peso | Regra |
|---|---|---|
| Tendência | 25 | Preço vs. média de 30 dias |
| Momentum | 25 | Variação em 7 dias, limitada a ±20% |
| Volume | 15 | Volume em 24h; sem dado, vale 7,5 (neutro) |
| Volatilidade | 20 | Menos volatilidade = mais pontos |
| Estabilidade | 15 | Menos quedas bruscas em 30 dias |
| Liquidez | -10 a +5 | Ajuste: abaixo de US$ 10 mil tira 10 pts |

Só entra na carteira quem tem score >= 60, no máximo 10% do capital
por moeda e no máximo 5 moedas. Reavaliação a cada 7 dias no backtest.

## Short — aposta na queda (bitcoin, ethereum, BNB e solana)

Quando o score de bitcoin, ethereum, BNB (binancecoin) ou solana cai para 50 ou menos E o
momentum de 7 dias é menor que −5%, o agente abre um short sem
alavancagem, com 8% do capital. Ele ganha se o preço cair e perde
se subir. Fecha o short se o score voltar para 50 ou mais, ou no
stop de +10% (se o preço subir 10% desde a entrada). Sem
alavancagem, a perda máxima de um short é limitada ao valor
investido — mas ainda pode perder tudo o que foi posto naquela
posição, por isso o valor é menor que o do long (8% vs 16%).

## A 6ª moeda: stablecoin (USDC)

A carteira tem 6 ativos: as 5 moedas voláteis + USDC, a stablecoin
em dólar, que é o caixa. O USDC não é pontuado nem comprado como as
outras — ele é a reserva. A regra do agente 24/7 é: nunca deixar o
caixa em USDC abaixo de 20% do valor total da carteira (US$ 2.000 de
US$ 10.000), e no máximo 16% por moeda — ou seja, até 80% investido.
Vendas voltam para USDC. Compras são pausadas se ameaçarem essa
reserva. O caixa gira: dinheiro de venda volta para USDC e pode ser
usado na próxima compra, então não fica parado para sempre — fica
esperando o próximo sinal forte ou uma queda para comprar barato.

## Limites — leia antes de acreditar no backtest

- **O score não prevê o futuro.** Ele ordena o passado.
- **Overfitting é real.** Uma regra que funciona num período pode
  quebrar no outro. Por isso existe o walk-forward (70% treino / 30%
  teste): se o teste for muito pior que o treino, desconfie.
- **Dados sintéticos não provam nada.** O modo `--demo` só prova que
  o código roda.
- **Taxas são as da Binance, as mesmas do robô real.** Long (spot):
  taker 0,1% + slippage 0,05%; short (futuros): taker 0,05% + slippage
  0,05%; gás zero. A taxa de funding do short em futuros ainda não é
  modelada (veja RELATORIO_TESE.md). No mercado real, token ilíquido
  custa muito mais para sair.
- **CAGR só vale para períodos de 1 ano ou mais.** Anualizar 90 dias
  de alta daria um número absurdo (ex.: 661%); por isso o simulador
  mostra “—” nesses casos. Win rate também só aparece quando há
  trades fechados.
- **Anti-golpe não garante segurança.** Passar nos filtros só quer
  dizer que passou nos filtros. Rug pull, honeypot e contrato
  malicioso não são detectados por liquidez e volume.
