"""Autoavaliação do agente — um relatório para si mesmo.

A cada ciclo, o agente escreve `state/autoavaliacao.md` com os números
atuais e uma leitura honesta da tese: o que acertou, o que errou e qual
hipótese falhou. É o relatório que o agente lê para entender a si mesmo,
não um relatório para o usuário investir.

Tudo com dinheiro fictício. Não é recomendação de investimento.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path

TESE = (
    "Moedas em tendência de alta, com momentum positivo, volume relevante "
    "e volatilidade controlada tendem a continuar subindo no curto prazo, "
    "o suficiente para pagar as taxas (0,8% + US$ 2 por trade)."
)


def _ler_csv(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    with caminho.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _num(linha: dict, campo: str) -> float:
    try:
        return float(linha.get(campo) or 0)
    except ValueError:
        return 0.0


def gerar_autoavaliacao(
    historico_path: str | Path = "state/historico.csv",
    evolucao_path: str | Path = "state/evolucao.csv",
    caminho: str | Path = "state/autoavaliacao.md",
    capital_inicial: float = 10_000.0,
) -> Path:
    historico = _ler_csv(Path(historico_path))
    evolucao = _ler_csv(Path(evolucao_path))
    compras = [d for d in historico if d.get("acao") == "compra"]
    vendas = [d for d in historico if d.get("acao") == "venda"]
    parado = [d for d in historico if d.get("acao") == "parado"]
    taxas = sum(_num(d, "taxas_usd") for d in historico)
    valor_final = _num(evolucao[-1], "valor_total_usd") if evolucao else capital_inicial
    retorno = round((valor_final - capital_inicial) / capital_inicial * 100, 2)
    caixa = _num(evolucao[-1], "caixa_usd") if evolucao else capital_inicial

    acertos: list[str] = []
    erros: list[str] = []
    if not compras and not vendas:
        acertos.append("O agente ficou parado sem sinal forte — não comprou por comprar.")
    if compras:
        acertos.append(f"{len(compras)} compra(s) só com score >= 75 e ganho esperado cobrindo as taxas.")
    if vendas:
        erros.append(f"{len(vendas)} venda(s) — cada venda é uma tese que quebrou (score < 50 ou stop). Ver os motivos no histórico.")
    if retorno < 0:
        erros.append(f"Retorno negativo até agora: {retorno}%. A tese ainda não está se pagando; o backtest real de 90 dias também perdeu 48,35%.")
    else:
        acertos.append(f"Retorno até agora: {retorno}%.")
    if taxas > 0 and not compras and not vendas:
        erros.append("Taxas foram pagas sem nenhum trade fechado — verificar.")
    if caixa < capital_inicial * 0.20:
        erros.append("ERRO GRAVE: caixa em USDC abaixo da reserva mínima de 20%.")
    else:
        acertos.append(f"Reserva em USDC preservada: US$ {caixa:,.2f} em caixa (mínimo 20% do capital).")
    if not acertos:
        acertos.append("Nada a comemorar neste ciclo.")
    if not erros:
        erros.append("Nenhum erro visível nos números deste ciclo — o que não prova que a tese está certa.")

    texto = f"""# Autoavaliação do agente — relatório para si mesmo

Atualizado em: {datetime.now(timezone.utc).isoformat()}
Dinheiro fictício. Não é recomendação de investimento.

## A tese que estou testando

{TESE}

## Números até agora

- Ciclos registrados: {len(evolucao)}
- Decisões: {len(historico)} (compras: {len(compras)}, vendas: {len(vendas)}, parado: {len(parado)})
- Capital inicial: US$ {capital_inicial:,.2f} | Valor total: US$ {valor_final:,.2f}
- Retorno: {retorno}% | Ganho/perda: US$ {valor_final - capital_inicial:,.2f}
- Taxas acumuladas (fictícias): US$ {taxas:,.2f}
- Caixa em USDC: US$ {caixa:,.2f}

## Acertos

{chr(10).join(f"- {a}" for a in acertos)}

## Erros

{chr(10).join(f"- {e}" for e in erros)}

## Lição deste ciclo

- Se o retorno está negativo e as vendas são por stop, a hipótese H2 (momentum prevê ganho) pode estar falhando neste mercado.
- Se estou parado há muitos ciclos, o corte de score 75 pode estar alto demais — ou o mercado está fraco e ficar em USDC é o acerto.
- A tese completa, com hipóteses e erros históricos, está em RELATORIO_TESE.md. Este arquivo é só o retrato do momento.
"""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding="utf-8")
    return caminho
