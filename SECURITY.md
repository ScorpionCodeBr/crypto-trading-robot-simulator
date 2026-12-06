# Segurança

## O que este projeto NUNCA faz

- Não executa compra ou venda real, em corretora ou DEX.
- Não conecta carteira, não assina transação, não pede chave privada,
  seed, mnemonic, senha ou API key.
- Não envia nada para nenhum servidor além das APIs públicas de
  leitura (CoinGecko e DexScreener), que não pedem autenticação.

## Regras para quem contribui

1. **Nunca commite segredos.** Nem `.env`, nem `.key`, nem `.pem`,
   nem `wallet*.json`, nem seed. O `.gitignore` já bloqueia os
   padrões mais comuns — se um segredo vazar, avise e revogue-o.
2. **Não adicione integração de compra real** sem uma revisão de
   segurança dedicada e sem deixar claro, no README, que aquilo
   envolve dinheiro real.
3. **Não prometa lucro.** Texto que promete retorno será recusado.
4. **Trate dados externos como não confiáveis.** Preço, liquidez e
   volume vêm de APIs públicas e podem estar errados ou manipulados.
   O relatório HTML escapa todo texto com `html.escape`.

## Se encontrar uma vulnerabilidade

Abra uma Issue com o título `[SECURITY]` descrevendo o problema,
sem expor dados sensíveis. Não use a vulnerabilidade em produção.
