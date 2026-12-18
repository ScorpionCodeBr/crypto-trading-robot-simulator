# Runbook da testnet — parada de emergência, chaves e o dia em que o P2 pode começar

> [English](RUNBOOK_TESTNET.md)
>
> **Estado (2026-12-17): a testnet NÃO começou.** O portão P1 (evidência
> da tese, [PORTAO.md](PORTAO.md)) não passou, não há conta, não há chave
> e **não há transporte de rede neste repositório** — só um mock em
> memória. Este runbook é preparação, não progresso de P2: o P2 são pelo
> menos 14 dias de comportamento real de testnet em tempo de mercado, e
> nenhum código encurta isso. Só dinheiro fictício; dinheiro real
> exigiria P1 + P2 + uma nova decisão expressa.

## O que existe, e onde

| Peça | Arquivo | O que garante |
|---|---|---|
| Guarda offline | `src/simulador/testnet.py` | Allowlist de endpoints de testnet, limites/reserva/perda diária, IDs de idempotência, filtros de símbolo, relógio/recvWindow, reconciliação da resposta de execução |
| Adapter com portão | `src/simulador/exchange_adapter.py` | Recusa existir sem P1 cumprido **e** decisão expressa datada; transporte só injetado; backoff em 429, parada dura em 418, ambiguidade nomeada |
| Máquina de ordens | `src/simulador/order_machine.py` | Intenção → risco pré-trade obrigatório → envio idempotente → consulta no timeout → estados legais → reconciliação |
| Kill-switch | `src/simulador/kill_switch.py` | Acionar/soltar registrados, arquivo-flag sobrevive a reinício, flag corrompida = parado |
| Guarda de credenciais | `src/simulador/credential_guard.py` | Nenhum segredo no repo/log, menor privilégio verificado, cofre/env ou arquivo 0600 |
| Mock + demo | `src/simulador/mock_exchange.py`, `examples/testnet_offline_demo.py` | Ensaio de comportamento apenas — nunca evidência |

## Parada de emergência (nesta ordem)

1. **Acione o kill-switch** com um motivo escrito (ou toque o
   arquivo-flag de qualquer terminal). Ordens de abertura param na
   hora; consultas, cancelamentos e fechamentos reduce-only continuam.
2. **Cancele as ordens abertas** se o incidente pedir. Lembre:
   **cancelar uma ordem não é fechar uma posição.** O que já executou
   continua executado e em risco.
3. **Decida sobre as posições separadamente.** Fechar é uma ordem
   reduce-only por posição, dimensionada pela quantidade exata
   executada (o contexto precisa reportar a quantidade da posição;
   poeira abaixo do passo é nomeada, nunca escondida), decisão
   humana — o switch nunca liquida sozinho.
4. **Reconcilie** os registros locais contra a corretora (ordens
   abertas + posições). Divergências são investigadas, nunca corrigidas
   automaticamente. Uma ordem aberta desconhecida localmente é tratada
   como possível intrusão até ser entendida.
5. **Solte só deliberadamente**, com motivo escrito dizendo o que foi
   entendido e corrigido. Não há temporizador nem religamento automático.

## As falhas que vão acontecer

- **Timeout / 5xx numa escrita = desconhecido, nunca falhou.** A máquina
  consulta o client order id e adota o que a corretora tem. Se a ordem
  não existe, nada reenvia automaticamente — só um operador que
  confirmou a ausência pode reenviar, com o mesmo ID.
- **HTTP 429 (rate limit):** backoff respeitando o `Retry-After`,
  retentativas limitadas, mesmo ID de idempotência. Limite
  registrado (2026-12-18): espera pedida de até 300 s é dormida;
  além disso, ou cabeçalho impossível, o adapter para e alerta em
  vez de dormir ou retentar cedo (PORTAO.md). 429 repetido significa
  pausar o não-crítico e alertar um humano.
- **HTTP 418 (ban): parada dura.** O kill-switch aciona e o adapter
  trava. Espere o ban acabar, corrija a causa, limpe a trava com nota
  escrita, reconcilie, e só então decida sobre soltar. **Nunca contorne
  um ban** (segundo IP, nova identidade): viola os termos da corretora e
  aprofunda a punição.
- **Relógio derivando:** corrija o NTP. Nunca alargue o `recvWindow`
  para mascarar — a guarda recusa janelas acima de 5000 ms de propósito.
- **Rejeição por filtro:** filtros de símbolo mudam; o adapter relê o
  exchangeInfo por TTL. Recusa antes do envio é o sistema funcionando.

## Chaves (desenhado sem nenhuma; regras para o dia em que uma existir)

- Chave só de testnet, em subconta, nunca compartilhada com qualquer
  ambiente de dinheiro real. **Saque desligado, IP whitelist ligada,
  só negociação** — e o código verifica as permissões reportadas a cada
  partida, fail-closed (`validate_key_permissions`).
- **Ed25519 onde a corretora suportar** (a corretora nunca guarda um
  segredo capaz de assinar); HMAC-SHA256 só como reserva. O Ed25519 é
  ligado no P2 com dependência revisada e a documentação de assinatura
  vigente da corretora — não improvisado antes.
- Segredos vivem num **cofre / gerenciador de segredos** injetado como
  ambiente, ou arquivo 0600 **fora do repositório** (o carregador recusa
  caminhos do repo, symlinks incluídos). Nunca em código, chat, captura
  de tela, log ou mensagem de erro; a redação de log é defesa em
  profundidade, não permissão.
- **Rotação:** por agenda (política: 90 dias) e imediatamente a qualquer
  suspeita. **Revogação primeiro, investigação depois** — apagar um
  segredo vazado não é revogá-lo; histórico e logs lembram.
- O dono cria a conta e a chave pessoalmente. Ninguém e nada mais gera,
  pede ou guarda a credencial.

## Checklist do dia em que o P2 pode começar (tudo, em ordem)

1. P1 cumprido limpo e registrado; decisão expressa, datada e com escopo
   de testnet escrita no PORTAO.md. Pré-registrar os números que o código
   deliberadamente não inventa: limites pré-trade (tamanho de ordem,
   exposição total, desvio vs. mid) e tolerância de slippage adverso.
2. Confirmar a documentação **vigente** da corretora: caminhos, nomes de
   campo, filtros, rate limits, timing, permissões de chave, assinatura.
   Os padrões genéricos do adapter são marcadores até lá.
3. Escrever o transporte de rede (o primeiro deste projeto) atrás da
   mesma interface, com os testes de mock ainda verdes; ligar a
   assinatura; verificar permissões da chave na partida.
4. Exercício de kill-switch contra a testnet antes da primeira ordem da
   estratégia: acionar, cancelar, reconciliar, soltar — registrado.
5. Rodar pelo menos 14 dias; toda execução reconciliada; nenhuma falha
   inexplicada arquivada como sucesso. A evidência conta só dentro da
   última corrida ininterrupta e cada período de 24h precisa da sua
   linha de perda diária (PORTAO.md, 2026-12-18) — registre um ciclo
   depois do exercício de kill-switch, ou o exercício fica fora da
   corrida. A liquidez de testnet é artificial:
   ela valida engenharia, **nunca retorno**.

## Limites honestos desta preparação

Sem transporte, sem assinatura ligada, sem conta, sem WebSocket/stream do
usuário (consulta REST + reconciliação periódica é o caminho desenhado
nesta cadência), sem conhecimento de latência/liquidez reais, fills do
mock são roteirizados. Tudo que se mede aqui é comportamento do nosso
código, nada sobre um mercado.
