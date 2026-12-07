"""Agente 24/7 do simulador — paper trading, sem dinheiro real.

O agente roda em ciclo, de tempos em tempos (na nuvem, a cada 1 hora
via GitHub Actions, grátis). Em cada ciclo ele:

1. Busca preços reais (Binance, sem chave; CoinGecko de reserva).
2. Pontua cada moeda (score 0-100).
3. Só compra se o score for alto E o ganho esperado superar as taxas.
4. Vende se o score despencar ou se bater o stop.
5. Guarda tudo em `state/estado.json` e `state/historico.csv`, para
   acompanhar o que ele fez e por quê.

Taxas da Binance (as mesmas que o robô real vai pagar — PLANO_FUTURO.md
seção 4). O simulador usa exatamente estas taxas, para o desempenho
dele prever o do robô:
- Long (spot): taker 0,1% (taxa padrão Binance spot, sem desconto BNB).
- Short (futuros USDT): taker 0,05% (taxa padrão Binance futures).
- Slippage: 0,05% de provisão conservadora por trade.
- Gás: US$ 0 — na Binance não existe gás por trade (só existia na DEX).
Ou seja, cada compra custa ~0,15% e cada short ~0,10%. Se o ganho
esperado não cobrir isso (e o mínimo de 2%), o agente NÃO opera — fica
parado, e isso também fica registrado no histórico.

O que ainda NÃO está modelado (limitação conhecida, registrada em
RELATORIO_TESE.md): a taxa de funding do short em futuros, que é paga
a cada 8h e varia com o mercado. Ela será buscada na API pública da
Binance e somada ao custo do short.

Isto NÃO é consultoria financeira e NÃO promete lucro. É um laboratório.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .data import SeriePrecos
from .portfolio import Carteira
from .scoring import pontuar

# Regras do agente (visíveis e mudáveis aqui, não escondidas).
SCORE_COMPRA = 75.0       # só compra com score >= 75
SCORE_VENDA = 50.0        # vende se o score cair abaixo de 50
# Teses paralelas (sleeves): o mesmo ciclo roda várias teses ao mesmo
# tempo, cada uma com sua carteira virtual própria (US$ 10.000), para
# comparar na prática qual é melhor — em vez de apostar numa só.
# "controle" é a tese atual, que já roda. As outras nasceram da
# comparação de backtest de 2026-12-06 (90 dias reais): o filtro de
# regime e a guarda de movimento esticado foram inertes no backtest
# (resultado idêntico ao controle), por isso NÃO viraram sleeves.
# "take_profit" foi o único trade-off real (menos retorno, menos
# drawdown, mais acerto); "reversao" foi refutada no backtest (-9,58%),
# mas roda ao vivo para confirmar ou refutar de vez.
VARIANTES = {
    "controle": {"score_compra": 75.0, "score_venda": 50.0, "inverter": False,
                 "take_profit_pct": 0.10, "permitir_short": True},
    "take_profit": {"score_compra": 75.0, "score_venda": 50.0, "inverter": False,
                    "take_profit_pct": 0.10, "permitir_short": True},
    "reversao": {"score_compra": 35.0, "score_venda": 65.0, "inverter": True,
                 "take_profit_pct": 0.0, "permitir_short": False},
    # Novas teses (06/12/2026, pedido do dono: mais 2 sleeves com o que
    # já aprendemos). "entrada_antecipada" testa a crítica principal à
    # tese atual — entrar tarde: compra com score >= 65 em vez de 75.
    # "so_long" isola a pergunta "os shorts ajudam ou atrapalham?":
    # mesmas regras do controle, mas sem nunca abrir short.
    "entrada_antecipada": {"score_compra": 65.0, "score_venda": 45.0, "inverter": False,
                           "take_profit_pct": 0.0, "permitir_short": True},
    "so_long": {"score_compra": 75.0, "score_venda": 50.0, "inverter": False,
                "take_profit_pct": 0.0, "permitir_short": False},
}
SLEEVES = ["take_profit", "reversao", "entrada_antecipada", "so_long"]
# Taxas da Binance (iguais às do robô real — ver config.py):
TAXA_SPOT_PCT = 0.001     # 0,1% — long (spot, taker padrão)
TAXA_FUTURES_PCT = 0.0005  # 0,05% — short (futuros USDT, taker padrão)
SLIPPAGE_PCT = 0.0005     # 0,05% — provisão conservadora por trade
GAS_USD = 0.0             # sem gás na Binance
GANHO_MINIMO_PCT = 0.02   # ganho esperado mínimo: 2% (tem que cobrir as taxas)


def aplicar_funding(carteira: Carteira, precos: dict, rates: dict,
                    horas: float = 1.0) -> list[dict]:
    """Aplica o funding dos shorts abertos neste ciclo.

    Funding é a taxa periódica dos futuros da Binance, cobrada a cada
    8h sobre o valor da posição: funding = valor × rate × (horas / 8).
    Rate positiva: o short RECEBE (long paga short) — o caixa aumenta.
    Rate negativa: o short PAGA — o caixa diminui.
    Um short pode ficar aberto por tempo indeterminado, e o funding
    também: ele é cobrado/recebido para sempre, a cada 8h, enquanto
    a posição existir. Por isso ele entra no caixa a cada ciclo, em
    vez de só no fechamento. `horas` é o tempo desde o ciclo anterior
    (1h, o intervalo do agente).
    Devolve uma decisão por short (acao="funding") para o histórico.
    """
    decisoes: list[dict] = []
    for moeda, pos in carteira.posicoes.items():
        if pos.get("qtd", 0) >= 0:
            continue
        rate = rates.get(moeda)
        preco = precos.get(moeda)
        if rate is None or preco is None:
            continue
        valor_posicao = abs(pos["qtd"]) * preco
        funding = round(valor_posicao * rate * (horas / 8.0), 4)
        carteira.caixa_usd += funding
        carteira.funding_acumulado_usd = round(
            carteira.funding_acumulado_usd + funding, 4)
        sentido = "recebido" if funding >= 0 else "pago"
        decisoes.append({
            "quando": "", "moeda": moeda, "acao": "funding",
            "preco": preco, "score": 0.0,
            "motivo": (f"funding de short {sentido}: rate {rate:.4%} por 8h, "
                       f"US$ {funding:+.4f} em {horas}h"),
            "taxas_usd": 0.0, "valor_usd": funding})
    return decisoes


def custo_total_trade(valor_usd: float, tipo: str = "long") -> float:
    """Custo total de um trade, com as taxas da Binance: taxa + slippage.

    tipo "long" (spot): 0,1% + 0,05% = 0,15%. tipo "short" (futuros):
    0,05% + 0,05% = 0,10%. Sem gás.
    """
    taxa = TAXA_SPOT_PCT if tipo == "long" else TAXA_FUTURES_PCT
    return round(valor_usd * (taxa + SLIPPAGE_PCT) + GAS_USD, 2)


def ganho_esperado_pct(score: dict) -> float:
    """Ganho esperado (estimativa simples, não é previsão): momentum de 7 dias."""
    return score.get("momentum_7d_pct", 0.0) / 100.0


def carregar_estado(caminho: Path) -> dict:
    if not caminho.exists():
        return {"caixa_usd": None, "posicoes": {}, "ciclos": 0, "trades": 0}
    return json.loads(caminho.read_text(encoding="utf-8"))


def salvar_estado(caminho: Path, carteira: Carteira, ciclos: int,
                   trades_total: int | None = None) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    estado = {
        "caixa_usd": round(carteira.caixa_usd, 2),
        "posicoes": carteira.posicoes,
        "ciclos": ciclos,
        "trades": trades_total if trades_total is not None else len(carteira.trades),
        "funding_acumulado_usd": round(carteira.funding_acumulado_usd, 4),
        "atualizado_em": datetime.now(timezone.utc).isoformat(),
    }
    caminho.write_text(json.dumps(estado, indent=2, ensure_ascii=False), encoding="utf-8")


def registrar_evolucao(caminho: Path, quando: str, carteira: Carteira,
                       precos: dict, capital_inicial: float,
                       taxas_acumuladas: float,
                       trades_total: int | None = None) -> dict:
    """Snapshot econômico de cada ciclo: caixa, valor total, retorno e taxas.

    É este arquivo (`state/evolucao.csv`) que permite analisar perdas e
    ganhos ao longo do tempo e emitir relatórios financeiros depois.
    """
    valor_total = carteira.valor_total(precos)
    retorno_pct = round((valor_total - capital_inicial) / capital_inicial * 100, 2)
    linha = {
        "quando": quando,
        "caixa_usd": round(carteira.caixa_usd, 2),
        "valor_total_usd": valor_total,
        "retorno_pct": retorno_pct,
        "posicoes": ";".join(sorted(carteira.posicoes)),
        "trades_total": trades_total if trades_total is not None else len(carteira.trades),
        "taxas_acumuladas_usd": round(taxas_acumuladas, 2),
        "funding_acumulado_usd": round(carteira.funding_acumulado_usd, 4),
    }
    # Migração de esquema: o evolucao.csv antigo não tem a coluna
    # funding_acumulado_usd. Se ela falta no cabeçalho, reescreve o
    # arquivo com a coluna nova (0.0 nas linhas antigas) antes de
    # acrescentar a linha atual — sem apagar o histórico.
    if caminho.exists():
        linhas_antigas = caminho.read_text(encoding="utf-8").splitlines()
        if linhas_antigas and "funding_acumulado_usd" not in linhas_antigas[0]:
            import csv as _csv
            with caminho.open(encoding="utf-8", newline="") as _f:
                leitor = _csv.DictReader(_f)
                registros = list(leitor)
                campos_antigos = leitor.fieldnames or []
            campos_novos = campos_antigos + ["funding_acumulado_usd"]
            with caminho.open("w", encoding="utf-8", newline="") as _f:
                escritor = _csv.DictWriter(_f, fieldnames=campos_novos)
                escritor.writeheader()
                for _r in registros:
                    _r["funding_acumulado_usd"] = 0.0
                    escritor.writerow(_r)
    registrar_historico(caminho, linha)
    return linha


def registrar_historico(caminho: Path, linha: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = not caminho.exists()
    with caminho.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linha.keys()))
        if novo:
            w.writeheader()
        w.writerow(linha)


def rodar_ciclo(series: list[SeriePrecos], carteira: Carteira, config: Config,
                agora: str | None = None,
                funding_rates: dict | None = None,
                variante: str = "controle") -> list[dict]:
    """Um ciclo do agente: decide compras/vendas e devolve as decisões.

    `funding_rates`: {moeda: rate por 8h} da Binance (ou None para
    pular o funding neste ciclo). O funding é aplicado aos shorts
    abertos antes das decisões de compra/venda.

    `variante` escolhe a tese em VARIANTES; "controle" é a tese atual.
    Cada variante tem sua própria carteira virtual (o chamador carrega
    e salva o estado certo); o código é o mesmo, só mudam as regras.
    """
    params = VARIANTES.get(variante, VARIANTES["controle"])
    sc_compra = params["score_compra"]
    sc_venda = params["score_venda"]
    inverter = params["inverter"]
    take_profit_pct = params["take_profit_pct"]
    permitir_short = params["permitir_short"]
    agora = agora or datetime.now(timezone.utc).isoformat()
    precos = {s.moeda: s.precos[-1] for s in series if s.precos}
    carteira.verificar_stop(precos)
    decisoes: list[dict] = []
    if funding_rates:
        for _d in aplicar_funding(carteira, precos, funding_rates):
            _d["quando"] = agora
            decisoes.append(_d)

    for serie in series:
        score = pontuar(serie)
        moeda = serie.moeda
        preco = precos.get(moeda)
        if preco is None or score["score"] == 0.0:
            decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                             "preco": preco or 0.0, "score": score["score"],
                             "motivo": "poucos dados para pontuar (<31 dias)",
                             "taxas_usd": 0.0, "valor_usd": 0.0})
            continue
        valor_trade = config.capital_inicial * config.max_por_moeda_pct
        custo = custo_total_trade(valor_trade)
        ganho_esp = ganho_esperado_pct(score)

        if take_profit_pct > 0 and moeda in carteira.posicoes:
            # Take-profit: realiza o ganho em vez de esperar o score
            # virar ou o stop bater (long +10%, short -10% no preço).
            pos_tp = carteira.posicoes[moeda]
            if pos_tp["qtd"] > 0 and (preco - pos_tp["preco_medio"]) / pos_tp["preco_medio"] >= take_profit_pct:
                valor = round(pos_tp["qtd"] * preco * (1 - TAXA_SPOT_PCT - SLIPPAGE_PCT) - GAS_USD, 2)
                carteira.caixa_usd += max(valor, 0.0)
                del carteira.posicoes[moeda]
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "venda",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"take-profit: ganho de {take_profit_pct:.0%} no long",
                                 "taxas_usd": custo, "valor_usd": valor})
                continue
            if pos_tp["qtd"] < 0 and (pos_tp["preco_medio"] - preco) / pos_tp["preco_medio"] >= take_profit_pct:
                custo_fechamento = custo_total_trade(abs(pos_tp["qtd"]) * preco, "short")
                lucro = carteira.fechar_short(moeda, preco)
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "venda",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"take-profit: ganho de {take_profit_pct:.0%} no short, lucro/prejuízo US$ {lucro}",
                                 "taxas_usd": custo_fechamento, "valor_usd": round(abs(lucro), 2)})
                continue

        if moeda in carteira.posicoes and carteira.posicoes[moeda]["qtd"] < 0:
            # Posição short aberta: fecha (recompra) se o score voltar a subir.
            if score["score"] >= sc_venda:
                custo_fechamento = custo_total_trade(
                    abs(carteira.posicoes[moeda]["qtd"]) * preco, "short")
                lucro = carteira.fechar_short(moeda, preco)
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "venda",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"fechamento de short: score subiu para {score['score']}, lucro/prejuízo US$ {lucro}",
                                 "taxas_usd": custo_fechamento, "valor_usd": round(abs(lucro), 2)})
            else:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": "short aberto, aguardando queda",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
            continue

        vende_long = score["score"] < sc_venda if not inverter else score["score"] >= sc_venda
        if moeda in carteira.posicoes and vende_long:
            pos = carteira.posicoes[moeda]
            valor = round(pos["qtd"] * preco * (1 - TAXA_SPOT_PCT - SLIPPAGE_PCT) - GAS_USD, 2)
            carteira.caixa_usd += max(valor, 0.0)
            del carteira.posicoes[moeda]
            motivo_venda = (f"score caiu para {score['score']} (< {sc_venda})" if not inverter
                            else f"score subiu para {score['score']} (>= {sc_venda}, reversão)")
            decisoes.append({"quando": agora, "moeda": moeda, "acao": "venda",
                             "preco": preco, "score": score["score"],
                             "motivo": motivo_venda,
                             "taxas_usd": custo, "valor_usd": valor})
            continue

        if (permitir_short and moeda not in carteira.posicoes and moeda in config.short_moedas
                and score["score"] <= config.score_maximo_short
                and score.get("momentum_7d_pct", 0) < -5.0):
            # Short: aposta na queda, sem alavancagem, 8% do capital.
            valor_short = config.capital_inicial * config.short_pct
            custo_short = custo_total_trade(valor_short, "short")
            if carteira.abrir_short(moeda, preco, score["score"]):
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "short",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"short aberto: score {score['score']} <= {config.score_maximo_short}, aposta na queda sem alavancagem",
                                 "taxas_usd": custo_short, "valor_usd": round(valor_short, 2)})
                continue

        compra = score["score"] >= sc_compra if not inverter else score["score"] <= sc_compra
        if moeda not in carteira.posicoes and compra:
            # Reserva em stablecoin: nunca deixar o caixa (USDC) abaixo
            # da reserva mínima do valor total da carteira.
            valor_total_atual = carteira.valor_total(precos)
            caixa_minimo = valor_total_atual * config.reserva_minima_stablecoin_pct
            if carteira.caixa_usd - valor_trade < caixa_minimo:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"compra pausada para preservar a reserva em stablecoin ({config.stablecoin.upper()}): caixa ficaria abaixo de {config.reserva_minima_stablecoin_pct:.0%} do total",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            if not inverter and ganho_esp < GANHO_MINIMO_PCT:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"score alto, mas ganho esperado {ganho_esp:.1%} < mínimo {GANHO_MINIMO_PCT:.0%}",
                                 "taxas_usd": custo, "valor_usd": 0.0})
                continue
            if len(carteira.posicoes) >= config.max_moedas:
                continue
            valor = min(valor_trade, carteira.caixa_usd)
            if valor <= custo:
                continue
            qtd = (valor - custo) / preco
            carteira.caixa_usd -= valor
            carteira.posicoes[moeda] = {"qtd": round(qtd, 6), "preco_medio": preco}
            motivo_compra = (f"score {score['score']} >= {sc_compra}, ganho esperado {ganho_esp:.1%} cobre taxas de US$ {custo}"
                             if not inverter else f"reversão: score {score['score']} <= {sc_compra} (sobrevendido)")
            decisoes.append({"quando": agora, "moeda": moeda, "acao": "compra",
                             "preco": preco, "score": score["score"],
                             "motivo": motivo_compra,
                             "taxas_usd": custo, "valor_usd": round(valor, 2)})
            continue

        decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                         "preco": preco, "score": score["score"],
                         "motivo": "sem sinal forte para operar",
                         "taxas_usd": 0.0, "valor_usd": 0.0})

    return decisoes
