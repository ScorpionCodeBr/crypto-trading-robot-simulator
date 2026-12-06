# Como contribuir

Obrigado por querer ajudar. Este projeto é um **simulador educacional**.

## Princípios

1. **Nada de dinheiro real.** Nenhum PR deve executar compra/venda real,
   conectar carteira ou pedir chave privada.
2. **Transparência antes de performance.** Toda regra de score precisa ser
   explicável em uma frase e ter teste.
3. **Sem promessa de lucro.** Não afirme que uma estratégia “vai lucrar”.
   Mostre o backtest, com drawdown e período testado.

## Fluxo

1. Abra uma Issue explicando a ideia.
2. Faça um fork, crie uma branch `feat/minha-ideia`.
3. Rode os testes: `python3 -m pytest tests/ -q`
4. Abra o PR descrevendo o que mudou e o resultado do backtest antes/depois.

## O que ajuda muito

- Filtro anti-golpe para tokens novos em DEX (liquidez, holders, contrato)
- Testes de overfitting: testar a mesma regra em outro período/moeda
- Documentação em português simples
