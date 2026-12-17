"""The full cost ruler: gross vs fee + spread + slippage + funding + closing.

One diagnostic identity per model, so "profit" can never again be a fee
nobody counted:

    price gross P&L
      - taker fees actually recorded
      - slippage provision actually recorded
      + funding net (received positive, paid negative)
      = net P&L marked to market
      - estimated cost of closing everything still open
      = realisable net

Honesty rules baked in:

- The live engine records taker+slippage as ONE number per trade
  (``taxas_usd``). The split here is the exact rate proportion from
  ``config.py`` (the single source), applied per trade type — not a
  new measurement.
- **Spread is not in the base model.** We record no order book. The
  spread line is a declared shadow provision (same 0.20% full spread
  as ``validacao.ParametrosValidacao``), shown as a memo and in a
  separate "if spread were also paid" total — never silently added to
  the base, because the slippage provision may already cover part of
  it (double counting would be its own lie).
- **Closing cost is None, not zero, when open positions are not
  supplied.** A wallet that looks profitable only because it never
  paid to exit must say "not measured".
- Funding comes from recorded ``funding`` decisions (or an explicit
  accumulated value from state); shorts with unmeasured funding keep
  the gate's provisional mark — this module does not launder it.

Pure functions over decision dicts; fictitious money; live state is
only ever read by the caller, never written here.
"""
from __future__ import annotations

from .config import Config
from .validacao import PARAMETROS, ROTULO_AUXILIAR

_ACOES_TRADE = ("compra", "venda", "short")


def _tipo_trade(decisao: dict) -> str:
    """Futures rate for shorts and short closes, spot otherwise."""
    if decisao.get("acao") == "short":
        return "short"
    motivo = str(decisao.get("motivo", "")).lower()
    if "short" in motivo and decisao.get("acao") == "venda":
        return "short"
    return "long"


def custo_fechamento_estimado(posicoes: dict, precos: dict,
                              config: Config) -> dict:
    """What closing every open position now would cost, per coin.

    ``posicoes`` is the wallet shape ``{moeda: {"qtd": ...}}`` (negative
    qtd = short, futures rate). A coin without a price is listed as
    unpriced and the total is flagged incomplete — never priced at 0.
    """
    por_moeda, sem_preco = {}, []
    for moeda, pos in posicoes.items():
        preco = precos.get(moeda)
        if not preco:
            sem_preco.append(moeda)
            continue
        tipo = "short" if pos.get("qtd", 0) < 0 else "long"
        por_moeda[moeda] = config.custo_trade(abs(pos["qtd"]) * preco, tipo)
    return {"total_usd": round(sum(por_moeda.values()), 2),
            "por_moeda": por_moeda, "sem_preco": sem_preco,
            "completo": not sem_preco}


def regua_de_custos(decisoes: list[dict], valor_final: float,
                    capital_inicial: float | None = None,
                    config: Config | None = None,
                    posicoes: dict | None = None,
                    precos: dict | None = None,
                    funding_acumulado_usd: float | None = None,
                    modelo: str = "") -> dict:
    """The identity above for one model, from its recorded decisions."""
    c = config or Config()
    capital = capital_inicial if capital_inicial is not None else c.capital_inicial
    taker = slippage = notional = 0.0
    trades = 0
    for d in decisoes:
        if d.get("acao") not in _ACOES_TRADE:
            continue
        trades += 1
        taxa = float(d.get("taxas_usd", 0.0))
        tipo = _tipo_trade(d)
        total_pct = c.taxa_pct(tipo)
        taker_pct = c.taxa_spot_pct if tipo == "long" else c.taxa_futures_pct
        if total_pct:
            taker += taxa * taker_pct / total_pct
            slippage += taxa * c.slippage_pct / total_pct
        notional += abs(float(d.get("valor_usd", 0.0)))
    if funding_acumulado_usd is None:
        funding = round(sum(float(d.get("valor_usd", 0.0)) for d in decisoes
                            if d.get("acao") == "funding"), 4)
        fonte_funding = "recorded funding decisions"
    else:
        funding = funding_acumulado_usd
        fonte_funding = "accumulated funding supplied by the caller"
    liquido = round(valor_final - capital, 2)
    taxas = round(taker + slippage, 2)
    bruto = round(liquido + taxas - funding, 2)
    spread_sombra = round(notional * PARAMETROS.shadow_spread_pct / 2, 2)
    fechamento = (custo_fechamento_estimado(posicoes, precos or {}, c)
                  if posicoes is not None else None)
    realizavel = (round(liquido - fechamento["total_usd"], 2)
                  if fechamento and fechamento["completo"] else None)
    return {
        "modelo": modelo,
        "trades": trades,
        "capital_inicial": capital,
        "valor_final": round(valor_final, 2),
        "pnl_bruto_preco_usd": bruto,
        "taxas_taker_usd": round(taker, 2),
        "slippage_provisao_usd": round(slippage, 2),
        "taxas_total_registradas_usd": taxas,
        "funding_liquido_usd": funding,
        "fonte_funding": fonte_funding,
        "pnl_liquido_marcado_usd": liquido,
        "identidade_confere": round(bruto - taxas + funding, 2) == liquido,
        "spread_sombra_memo_usd": spread_sombra,
        "pnl_se_spread_tambem_pago_usd": round(liquido - spread_sombra, 2),
        "custo_fechamento": fechamento,
        "pnl_realizavel_usd": realizavel,
        "custos_sobre_capital_pct": (round(taxas / capital * 100, 2)
                                     if capital else None),
        "leitura": ("gross is price movement only; spread is a declared "
                    "shadow memo (no book recorded), not in the base; "
                    "closing is None when positions were not supplied — "
                    "not zero"),
        "rotulo": ROTULO_AUXILIAR,
        "evidencia_p1": False,
    }


def regua_por_modelo(resultados: dict[str, dict],
                     config: Config | None = None) -> list[dict]:
    """One ruler row per model from backtest-shaped results.

    A result may carry ``posicoes`` + ``precos_finais`` to get a closing
    cost; the plain backtest result does not expose position sizes, so
    its closing line stays None (declared, not hidden).
    """
    linhas = []
    for modelo, r in resultados.items():
        linhas.append(regua_de_custos(
            r.get("decisoes", []), r["valor_final"],
            capital_inicial=r.get("capital_inicial"), config=config,
            posicoes=r.get("posicoes"), precos=r.get("precos_finais"),
            modelo=modelo))
    return linhas


def tabela_markdown(linhas: list[dict]) -> str:
    """Compact diagnostic table; ``n/m`` = not measured, never 0."""
    cab = ("| model | trades | gross US$ | taker | slippage | funding | "
           "net marked | spread memo | closing | realisable |\n"
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    corpo = []
    for x in linhas:
        fech = x["custo_fechamento"]
        corpo.append(
            f"| {x['modelo']} | {x['trades']} | {x['pnl_bruto_preco_usd']:.2f} "
            f"| {x['taxas_taker_usd']:.2f} | {x['slippage_provisao_usd']:.2f} "
            f"| {x['funding_liquido_usd']:+.2f} | {x['pnl_liquido_marcado_usd']:.2f} "
            f"| {x['spread_sombra_memo_usd']:.2f} "
            f"| {fech['total_usd']:.2f}" if fech else
            f"| {x['modelo']} | {x['trades']} | {x['pnl_bruto_preco_usd']:.2f} "
            f"| {x['taxas_taker_usd']:.2f} | {x['slippage_provisao_usd']:.2f} "
            f"| {x['funding_liquido_usd']:+.2f} | {x['pnl_liquido_marcado_usd']:.2f} "
            f"| {x['spread_sombra_memo_usd']:.2f} | n/m")
        corpo[-1] += (f" | {x['pnl_realizavel_usd']:.2f} |"
                      if x["pnl_realizavel_usd"] is not None else " | n/m |")
    return cab + "\n" + "\n".join(corpo) + f"\n\n> {ROTULO_AUXILIAR}\n"
