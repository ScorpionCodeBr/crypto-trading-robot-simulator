# Plano de segurança do robô

> Vale para o simulador de hoje e, principalmente, para o robô real
> de amanhã (Binance). A regra é simples: **nenhum segredo no código,
> nenhum saque automático, nenhum trade sem limite.**

## 1. O que estamos protegendo

| O quê | Por que importa |
|---|---|
| Chave de API da corretora | Quem tem ela opera com o seu dinheiro |
| Chave privada / seed da carteira | Quem tem ela rouba tudo |
| O servidor onde o robô roda | Se invadido, o invasor opera por você |
| O código do robô | Um bug ou uma dependência maliciosa pode vender tudo |
| Os dados de preço | Preço errado = decisão errada = prejuízo |

## 2. Segredos — regra número 1

1. **Nunca** guardar chave privada, seed, mnemonic, senha ou API key
   no código, no repositório, no chat, em print ou em arquivo `.env`
   commitado. O `.gitignore` já bloqueia os padrões mais comuns.
2. Segredos vivem só em cofre de segredos (ex.: GitHub Secrets,
   gerenciador do servidor), com acesso auditado — quem leu, quando.
3. Se um segredo vazar, **revogar na hora** e gerar outro. Não basta
   apagar do repositório: o histórico do Git guarda tudo.
4. API key da Binance: **só trade, NUNCA saque**. Saque só manual,
   com 2FA, para endereço na whitelist.
5. Nenhuma chave fica no PC do dono nem em pendrive. Só no servidor
   e no cofre.

## 3. A conta da corretora (Binance)

- 2FA ativado, senha forte e única, e-mail com 2FA também.
- Whitelist de IP: a API só aceita chamadas do IP do servidor.
- Whitelist de endereços de saque: só endereços conhecidos.
- Limite de saque diário baixo, mesmo manual.
- Subconta / subcarteira só para trading, com o valor que o dono
  decidiu arriscar. A carteira principal nunca é tocada pelo robô.
- Revisar permissões da API key todo mês.

## 4. Limites duros — o robô não pode passar

Estes limites ficam no código e no servidor, não na boa vontade:

- **Máximo por trade:** 16% do capital (long), 8% (short).
- **Máximo por dia:** soma dos trades do dia não passa de um teto
  definido pelo dono.
- **Perda máxima por dia:** se bater, o robô para de operar até o
  dia seguinte.
- **Reserva mínima:** 20% sempre em USDC — o robô nunca investe tudo.
- **Stop:** long fecha com −15%, short fecha com +10%.
- **Kill switch:** um comando que para tudo imediatamente e volta
  tudo para USDC. Qualquer anomalia aciona ele.

## 5. O servidor

- Servidor na nuvem, não PC pessoal. Só SSH com chave, sem senha.
- Firewall: só as portas necessárias, só os IPs necessários.
- Atualizações de sistema e de dependências em dia.
- Backup cifrado do estado (`state/`) e dos logs, em lugar separado.
- Nenhum outro serviço rodando no mesmo servidor.

## 6. O código

- Dependências travadas por versão (`requirements` / lock). Nunca
  instalar pacote sem verificar autor e reputação.
- Revisão antes de qualquer mudança que mexa em ordem, stop ou limite.
- Testes automáticos (pytest) rodando a cada mudança — um teste
  quebrado trava o deploy.
- Dados externos (preço, liquidez, volume) são tratados como
  não confiáveis: validar, limitar e nunca confiar num único valor.
- Log de cada decisão: o que foi comprado/vendido, por quê, a que
  preço, com que taxa (`state/historico.csv`). Sem log, não há
  como investigar um prejuízo.

## 7. Monitoramento e alertas

- Checagem a cada 6 horas (já existe): o robô rodou? O estado
  atualizou? Algum erro no log?
- Alerta imediato se: drawdown > 10% em 1 dia, caixa zerar,
  trade acima do limite, erro repetido, ou o robô parar de rodar.
- Em emergência (caixa zerado): relatório final da tese na hora,
  compras paradas, dono avisado.

## 8. Se algo der errado — resposta a incidente

1. **Parar tudo:** kill switch, tudo para USDC.
2. **Revogar:** chaves de API e sessões, gerar novas.
3. **Preservar:** copiar logs e estado antes de mexer em qualquer coisa.
4. **Diagnosticar:** o que aconteceu, quanto foi perdido, qual
   hipótese ou regra falhou — registrar em `RELATORIO_TESE.md`.
5. **Corrigir e testar:** só voltar a operar depois de backtest +
   walk-forward da correção, e com valor pequeno.
6. **Nunca apagar o erro:** o incidente fica registrado, com data
   e motivo.

## 9. O que o simulador já cumpre hoje

- Nenhum dinheiro real, nenhuma chave, nenhuma carteira.
- Só lê APIs públicas (CoinGecko, DexScreener), sem autenticação.
- Reserva de 20% em USDC, limites por trade, stops, kill switch
  em plano, logs de todas as decisões.
- Este plano é o checklist para a versão real — nada aqui autoriza
  operar com dinheiro de verdade antes da hora.
