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

## Limites — leia antes de acreditar no backtest

- **O score não prevê o futuro.** Ele ordena o passado.
- **Overfitting é real.** Uma regra que funciona num período pode
  quebrar no outro. Por isso existe o walk-forward (70% treino / 30%
  teste): se o teste for muito pior que o treino, desconfie.
- **Dados sintéticos não provam nada.** O modo `--demo` só prova que
  o código roda.
- **Taxa e slippage são aproximados.** O backtest usa 0,1% por trade;
  no mercado real, token ilíquido custa muito mais para sair.
- **CAGR só vale para períodos de 1 ano ou mais.** Anualizar 90 dias
  de alta daria um número absurdo (ex.: 661%); por isso o simulador
  mostra “—” nesses casos. Win rate também só aparece quando há
  trades fechados.
- **Anti-golpe não garante segurança.** Passar nos filtros só quer
  dizer que passou nos filtros. Rug pull, honeypot e contrato
  malicioso não são detectados por liquidez e volume.
