"""Results report for the simulated robot cohort, read-only.

    PYTHONPATH=src python -m simulador.relatorio_coorte [--state state] [--json]

Portuguese output for a non-technical reader, like the panel; the
code and comments stay in American English like the rest of the repo.
Order is the house order: total value first, fees paid plus the
hypothetical closing fee beside it, then every wallet together --
never a winner alone. Twelve theses in one window means at least one
would "pass" by luck alone with probability 46% at a naive 5% each
(ROBOT_COHORT.md), so the report prints that account next to the
numbers, refuses a verdict below each thesis's pre-registered floor
("cedo demais", with the distance), and lets the PBO diagnostic
refuse thin samples in its own words.

Comparisons, in order of honesty:

1. Versus buy-and-hold and DCA **of the cohort itself** -- same
   birth, same robot path, same costs, net of fees and of closing
   everything. This is the clean comparison and the only one a
   verdict reads.
2. Versus the same thesis in the live simulator since the cohort's
   birth, secondary and warned on the same line: the live wallet
   already had positions and age at that instant, so it is NOT a
   clean counterfactual of execution. The clean execution number is
   the accumulated ``delta_vs_ideal`` of the fills plus the refusals
   the live engine never had.

The execution account closes, visibly (2026-12-18, a real reading
defect found at the cohort's live birth): spread, impact and latency
are measured FROM the book mid, so fees plus those three never added
up to what execution cost against the reference price -- at birth
US$ 28.74 + 12.05 against a US$ 44.61 difference, and a rigorous
reader rightly suspected a leak where there was none. The missing
parcel is the signed distance between the collected book mid and the
cycle's reference/valuation price. It is not a fee and not a venue
cost: it is a valuation-price difference, positive when it ran
against the wallet on that fill and negative when it ran in its
favor (a buy under the reference, a sale above it). The report now
prints the whole account -- fees + spread + impact + latency +
mid-versus-reference + a named rounding residual = execution
against the reference prices -- derived only from fields every fill
already records (``mid``, ``preco_referencia``, ``quantidade``,
``valor_executado_usd``, ``taxa_usd`` and the three components), so
nothing the live cycle writes changes mid-sample. That account is
NOT the wallet's change in value: market movement since each
reference price also enters the value, and the two coincide only
when every fill happened at the valuation price still in force, as
at birth.

A verdict above the floor is eligibility for consideration under
PORTAO.md, never "proved", never an automatic switch, never real
money. Below the floor the word is "cedo demais" and sorting the
table is description, not a conclusion. Before the first live cycle
the report says the cohort has not been born yet, and invents no
number. Fictitious money; every fill simulated.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from simulador import coorte_livro
from simulador.config import DEFAULT_CONFIG
from simulador.coorte_robo import CRITERIOS_COORTE, REGUAS_COORTE
from simulador.metricas import drawdown_maximo_pct

_SPREAD_SUPOSTO = 0.0004   # CondicoesMercado default, labelled when used


def _instante(texto: str) -> datetime:
    momento = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    return momento if momento.tzinfo else momento.replace(
        tzinfo=timezone.utc)


def _fechamento(linha: dict, config) -> float:
    """Hypothetical cost of closing everything now: taker fee plus
    half the last known spread per held coin. Impact and latency are
    NOT in it -- declared in the report, never quietly padded."""
    total = 0.0
    valoracao = linha.get("valoracao", {})
    for moeda, pos in linha["carteira_depois"]["posicoes"].items():
        preco, spread, _fonte = (valoracao.get(moeda)
                                 or [None, None, None])
        valor = pos["qtd"] * (preco if preco else pos["preco_medio"])
        total += valor * (config.taxa_spot_pct
                          + (spread if spread is not None
                             else _SPREAD_SUPOSTO) / 2.0)
    return round(total, 2)


# The account below is exact before presentation rounding. At the
# 4 decimals the JSON carries, the rounded parcels may miss the
# rounded total by at most this much. Printed to cents the equation
# closes exactly, because the printed rounding parcel also absorbs
# the parcels' cent rounding (at most US$ 0.03 of presentation).
_TOLERANCIA_CONTA_USD = 0.001


def _conta_execucao(fills: list) -> dict:
    """Execution against the reference prices, every parcel named.

    One place, one truth: per wallet and for the whole cohort alike,
    from recorded fill fields only -- the live cycle writes nothing
    new for this. Sign convention, the same on both sides: positive
    ran against the wallet, negative in its favor. Spread, impact
    and latency start at the book mid (``execucao_simulada``), so the
    signed mid-versus-reference distance is the parcel that carries
    the account from the mid back to the price the thesis decided at
    and the cycle valued at. It is a price difference, never a fee.
    With no book the assumed mid IS the cycle price, so that parcel
    is zero there, by construction. The residual is what rounding
    left behind -- booked cents, the components' 4 decimals, and a
    price grid if one is ever enabled -- named, never absorbed into
    a parcel it does not belong to. The total is fees plus the booked
    executed value against the reference value, so the parcels add
    up to it before presentation rounding (tolerance above).
    """
    taxas = spread = impacto = latencia = mid_ref = executado = 0.0
    for e in fills:
        sinal = 1.0 if e["lado"] == "comprar" else -1.0
        taxas += e["taxa_usd"]
        spread += e["custo_spread_usd"]
        impacto += e["custo_impacto_usd"]
        latencia += e["custo_latencia_usd"]
        mid_ref += sinal * e["quantidade"] * (
            e["mid"] - e["preco_referencia"])
        executado += sinal * (e["valor_executado_usd"]
                              - e["quantidade"] * e["preco_referencia"])
    return {
        "fills": len(fills),
        "taxas_usd": round(taxas, 4),
        "custo_spread_usd": round(spread, 4),
        "custo_impacto_usd": round(impacto, 4),
        "custo_latencia_usd": round(latencia, 4),
        "diferenca_mid_referencia_usd": round(mid_ref, 4),
        "residuo_arredondamento_usd": round(
            executado - (spread + impacto + latencia + mid_ref), 4),
        "total_usd": round(taxas + executado, 4),
        "tolerancia_arredondamento_usd": _TOLERANCIA_CONTA_USD,
    }


def _realizado(linhas: list) -> tuple[float, list]:
    """Realised P&L by average-cost replay, fees inside both legs,
    plus one P&L per closed position episode."""
    livros: dict[str, dict] = {}
    realizado, episodios = 0.0, []
    for linha in linhas:
        for e in linha.get("eventos", []):
            if e.get("tipo") != "fill":
                continue
            livro = livros.setdefault(
                e["moeda"], {"qtd": 0.0, "custo": 0.0, "episodio": 0.0})
            if e["lado"] == "comprar":
                livro["qtd"] = round(livro["qtd"] + e["quantidade"], 6)
                livro["custo"] += -e["fluxo_caixa_usd"]
            elif livro["qtd"] > 0:
                custo = livro["custo"] * e["quantidade"] / livro["qtd"]
                ganho = e["fluxo_caixa_usd"] - custo
                realizado += ganho
                livro["episodio"] += ganho
                livro["custo"] -= custo
                livro["qtd"] = round(livro["qtd"] - e["quantidade"], 6)
                if e.get("zerou_posicao"):
                    episodios.append(round(livro["episodio"], 2))
                    livro.update(qtd=0.0, custo=0.0, episodio=0.0)
    return round(realizado, 2), episodios


def _eventos_contados(nome: str, linhas: list) -> int:
    """Cycles that traded; for the regime switch, direction runs --
    the same counting as julgamento_torneio, on exact fills."""
    direcoes = []
    for linha in linhas:
        lados = {e["lado"] for e in linha.get("eventos", [])
                 if e.get("tipo") == "fill"}
        if lados:
            direcoes.append("misto" if len(lados) > 1 else next(iter(lados)))
    if nome == "caixa_inteligente":
        return sum(1 for i, d in enumerate(direcoes)
                   if i == 0 or d != direcoes[i - 1])
    return len(direcoes)


def _pior_dia(linhas: list) -> float | None:
    por_dia: dict = {}
    for linha in linhas:
        por_dia[_instante(linha["chave"]).date()] = linha["valor_total_usd"]
    valores = [por_dia[d] for d in sorted(por_dia)]
    mudancas = [(b - a) / a * 100 for a, b in zip(valores, valores[1:]) if a]
    return round(min(mudancas), 2) if mudancas else None


def _vivo_desde(state: Path, nome: str, nascimento: str) -> dict | None:
    """The same thesis live, from the cohort's birth row to now."""
    caminho = (state / "evolucao.csv" if nome == "controle"
               else state / "sleeves" / nome / "evolucao.csv")
    if not caminho.exists():
        return None
    with caminho.open(newline="", encoding="utf-8") as f:
        linhas = [r for r in csv.DictReader(f) if r.get("quando")]
    depois = [r for r in linhas
              if _instante(r["quando"]) >= _instante(nascimento)]
    if not depois:
        return None
    inicio, fim = float(depois[0]["valor_total_usd"]), float(
        depois[-1]["valor_total_usd"])
    return {"valor_no_nascimento_usd": inicio, "valor_agora_usd": fim,
            "retorno_pct": round((fim - inicio) / inicio * 100, 2)
            if inicio else None,
            "aviso": ("carteiras diferentes no ponto de partida (a viva "
                      "já tinha posições e idade): não é contrafactual "
                      "limpo da execução")}


def _resumir(nome: str, linhas: list, capital: float, config,
             nascimento: str, state: Path) -> dict | None:
    if not linhas:
        return None
    ultima = linhas[-1]
    fills = [e for l in linhas for e in l.get("eventos", [])
             if e.get("tipo") == "fill"]
    recusas = [e for l in linhas for e in l.get("eventos", [])
               if e.get("tipo") == "recusa"]
    fechamento = _fechamento(ultima, config)
    liquido = round(ultima["valor_total_usd"] - fechamento, 2)
    realizado, episodios = _realizado(linhas)
    motivos = Counter((e["motivos"][0].split(":")[0] if e.get("motivos")
                       else "?") for e in recusas)
    idade = (_instante(ultima["chave"]) - _instante(nascimento)
             ).total_seconds() / 86400
    return {
        "tese": nome, "versao": ultima["versao"],
        "ciclos": len(linhas), "ultimo_ciclo": ultima["chave"],
        "idade_dias": round(idade, 2),
        "valor_marcado_usd": ultima["valor_total_usd"],
        "taxa_fechamento_usd": fechamento,
        "valor_liquido_usd": liquido,
        "retorno_liquido_pct": round((liquido - capital) / capital * 100, 2),
        "caixa_usd": ultima["caixa_usd"],
        "exposicao_long_pct": round(
            ultima["exposicao_long_usd"] / ultima["valor_total_usd"] * 100, 1)
        if ultima["valor_total_usd"] else 0.0,
        "taxas_pagas_usd": ultima["taxas_acumuladas_usd"],
        "custo_spread_usd": round(sum(e["custo_spread_usd"] for e in fills), 2),
        "custo_impacto_usd": round(sum(e["custo_impacto_usd"] for e in fills), 2),
        "custo_latencia_usd": round(sum(e["custo_latencia_usd"] for e in fills), 2),
        "delta_vs_ideal_usd": round(sum(e["delta_vs_ideal_usd"] for e in fills), 2),
        # The closing account (4 decimals); the three 2-decimal
        # components above stay for the readers that already use them.
        "conta_execucao": _conta_execucao(fills),
        "trades": len(fills),
        "fechados": sum(1 for e in fills if e.get("zerou_posicao")),
        "eventos": _eventos_contados(nome, linhas),
        "pnl_realizado_usd": realizado,
        "win_rate_pct": (round(100 * sum(p > 0 for p in episodios)
                               / len(episodios), 1)
                         if len(episodios) >= 10 else None),
        "drawdown_maximo_pct": drawdown_maximo_pct(
            [capital] + [l["valor_total_usd"] for l in linhas]),
        "pior_dia_pct": _pior_dia(linhas),
        "recusas": len(recusas),
        "recusas_por_etapa": dict(Counter(e["etapa"] for e in recusas)),
        "recusa_mais_comum": (motivos.most_common(1)[0][0]
                              if motivos else None),
        "posicoes_abertas": sorted(ultima["carteira_depois"]["posicoes"]),
        "ciclos_livro_real": sum(l.get("livro") == "ok" for l in linhas),
        "ciclos_spread_suposto": sum(
            1 for l in linhas if any(
                e.get("fonte_spread") == "suposto_sem_livro"
                for e in l.get("eventos", []) if e.get("tipo") == "fill")),
        "replay": coorte_livro.replay(linhas, capital),
        "mesma_tese_viva": _vivo_desde(state, nome, nascimento),
    }


def _veredito(nome: str, r: dict, reguas: dict, todas: dict) -> str:
    if nome in REGUAS_COORTE:
        return "régua de comparação, sem veredito"
    c = CRITERIOS_COORTE[nome]
    piso_contagem = c.get("fechados_minimos", c.get("eventos_minimos"))
    contagem = r["fechados"] if "fechados_minimos" in c else r["eventos"]
    rotulo = "fechados" if "fechados_minimos" in c else "eventos"
    if c.get("inconclusiva_apos_dias") \
            and r["idade_dias"] >= c["inconclusiva_apos_dias"] \
            and contagem < piso_contagem:
        return (f"inconclusiva por raridade ({contagem}/{piso_contagem} "
                f"{rotulo} em {r['idade_dias']:.0f} dias): nem sucesso, "
                "nem fracasso")
    if r["idade_dias"] < c["dias_minimos"] or contagem < piso_contagem:
        return (f"cedo demais ({r['idade_dias']:.1f}/{c['dias_minimos']} "
                f"dias, {contagem}/{piso_contagem} {rotulo})")
    falhas = []
    for regua in REGUAS_COORTE:
        if regua not in reguas or \
                r["valor_liquido_usd"] <= reguas[regua]["valor_liquido_usd"]:
            falhas.append(f"não bateu {regua} na mesma janela")
    if c.get("tambem_bater") and (c["tambem_bater"] not in todas or
            r["valor_liquido_usd"]
            <= todas[c["tambem_bater"]]["valor_liquido_usd"]):
        falhas.append(f"não bateu {c['tambem_bater']} (perna registrada)")
    if r["drawdown_maximo_pct"] > c["drawdown_maximo_pct"]:
        falhas.append(f"drawdown {r['drawdown_maximo_pct']}% acima do "
                      f"teto de {c['drawdown_maximo_pct']}%")
    if falhas:
        return ("descartada como candidata pelo critério pré-registrado: "
                + "; ".join(falhas)
                + ". Sem reajuste sob a mesma versão; o relatório não "
                  "para nem troca tese nenhuma")
    grau = ("forte" if r["retorno_liquido_pct"] > 0 else
            "defensiva (bateu as réguas perdendo dinheiro: freio, não "
            "tese de lucro)")
    return (f"elegível para consideração, leitura {grau} -- nunca "
            "provada: uma janela é um ou dois regimes, e promoção é "
            "decisão datada sob PORTAO.md, fora deste relatório")


def _pbo(teses: list, fitas: dict, nascimento: str, capital: float) -> dict:
    """30-day non-overlapping segments; the diagnostic refuses thin
    samples itself, and its refusal is printed, not replaced."""
    from simulador.validacao import pbo_simplificado
    inicio = _instante(nascimento)
    fim = max((_instante(l["chave"]) for nome in teses
               for l in fitas.get(nome, [])), default=inicio)
    segmentos = int((fim - inicio).days // 30)
    retornos = {}
    for nome in teses:
        linhas = fitas.get(nome, [])
        if not linhas:
            continue
        valores = [capital]
        for i in range(1, segmentos + 1):
            limite = inicio + timedelta(days=30 * i)
            antes = [l for l in linhas if _instante(l["chave"]) <= limite]
            valores.append(antes[-1]["valor_total_usd"] if antes else capital)
        retornos[nome] = [(b - a) / a for a, b in zip(valores, valores[1:])
                          if a]
    if not retornos or len({len(v) for v in retornos.values()}) > 1:
        return {"pbo_pct": None,
                "leitura": "PBO recusado: fitas sem segmentos comuns"}
    return pbo_simplificado(retornos)


def relatorio(state: Path = Path("state"), config=DEFAULT_CONFIG) -> dict:
    state = Path(state)
    pasta = state / "coorte_robo"
    manifesto_path = pasta / "manifesto.json"
    if not manifesto_path.exists():
        return {"nascida": False,
                "nota": ("ela nasce por código "
                         "no primeiro ciclo horário da fonte primária com "
                         "livro gravado depois da publicação, nunca à mão. "
                         "Nenhum número é inventado antes disso. "
                         "Pré-registro: ROBOT_COHORT.md.")}
    manifesto = json.loads(manifesto_path.read_text(encoding="utf-8"))
    capital = float(manifesto["capital_por_carteira_usd"])
    nascimento = manifesto["nascimento"]
    nomes = manifesto["teses"] + manifesto["reguas"]
    fitas = {n: coorte_livro.ler_todos_ciclos(pasta / n / "ciclos.jsonl")
             for n in nomes}
    resumos = {n: r for n in nomes
               if (r := _resumir(n, fitas[n], capital, config,
                                 nascimento, state)) is not None}
    reguas = {n: resumos[n] for n in REGUAS_COORTE if n in resumos}
    for nome, r in resumos.items():
        for regua in REGUAS_COORTE:
            r[f"vs_{regua}_pp"] = (
                round(r["retorno_liquido_pct"]
                      - reguas[regua]["retorno_liquido_pct"], 2)
                if regua in reguas else None)
        r["veredito"] = _veredito(nome, r, reguas, resumos)
    # The cohort account from the fills themselves, through the same
    # helper as each wallet -- never a second sum that could drift.
    conta = _conta_execucao(
        [e for linhas in fitas.values() for l in linhas
         for e in l.get("eventos", []) if e.get("tipo") == "fill"])
    ultimo = max((r["ultimo_ciclo"] for r in resumos.values()), default=None)
    bh = reguas.get("buy_and_hold")
    return {
        "nascida": True, "nascimento": nascimento,
        "rotulo": manifesto["rotulo"],
        "carteiras": len(nomes), "com_ciclos": len(resumos),
        "capital_total_usd": capital * len(nomes),
        # A wallet with no cycle yet still holds its fictitious
        # capital; dropping it would make the total fall by US$ 10,000
        # for a crash, which is a health fact, not a loss.
        "valor_total_usd": round(
            sum(r["valor_marcado_usd"] for r in resumos.values())
            + capital * (len(nomes) - len(resumos)), 2),
        "valor_total_liquido_usd": round(
            sum(r["valor_liquido_usd"] for r in resumos.values())
            + capital * (len(nomes) - len(resumos)), 2),
        "ciclos_carteira_livro_real": sum(
            r["ciclos_livro_real"] for r in resumos.values()),
        "ciclos_carteira_spread_suposto": sum(
            r["ciclos_spread_suposto"] for r in resumos.values()),
        "taxas_pagas_usd": round(sum(r["taxas_pagas_usd"]
                                     for r in resumos.values()), 2),
        "taxa_fechamento_usd": round(sum(r["taxa_fechamento_usd"]
                                         for r in resumos.values()), 2),
        "conta_execucao": conta,
        "conta_execucao_leitura": (
            "taxas + spread + impacto + latência + diferença "
            "mid-referência + arredondamentos = execução contra os "
            "preços de referência dos fills. A diferença "
            "mid-referência não é taxa nem custo do venue: é a "
            "distância, com sinal, entre o meio do livro coletado e "
            "o preço de referência/valoração do ciclo (positiva = "
            "contra a carteira naquele fill, negativa = a favor; sem "
            "livro, zero, pois o mid suposto é o próprio preço do "
            "ciclo). Spread, impacto e latência são medidos a partir "
            "do mid -- sem essa parcela a conta não fechava. Esta "
            "conta não é a variação do valor: o movimento de mercado "
            "desde cada preço de referência também entra no valor, e "
            "as duas só coincidem quando todos os fills aconteceram "
            "ao preço de valoração ainda vigente, como no nascimento. "
            "Total negativo = executou melhor que a referência, já "
            "com as taxas."),
        "idade_dias": round((_instante(ultimo) - _instante(nascimento)
                             ).total_seconds() / 86400, 2) if ultimo else 0.0,
        "ultimo_ciclo": ultimo,
        "regime_pela_regua": (
            None if bh is None else
            "nao-caiu" if bh["retorno_liquido_pct"] >= 0 else "caiu"),
        "comparacao_multipla": {
            "teses": len(manifesto["teses"]),
            "conta": ("12 teses na mesma janela: se cada uma tivesse 5% "
                      "de chance de passar por acaso, a chance de pelo "
                      "menos uma passar por acaso é 1 - 0,95^12 = 46,0% "
                      "(Bonferroni honesto por tese: 0,05/12 = 0,004). "
                      "Elas não são independentes -- famílias de tendência "
                      "e de reversão andam juntas -- então vencedoras em "
                      "bloco são um fato de regime, não confirmações. O "
                      "1º lugar nunca aparece sozinho."),
            "pbo": _pbo(manifesto["teses"], fitas, nascimento, capital),
        },
        "saude": {
            "sem_ciclos": [n for n in nomes if n not in resumos],
            "atrasadas": [n for n, r in resumos.items()
                          if r["ultimo_ciclo"] != ultimo],
            "replay_divergente": [n for n, r in resumos.items()
                                  if not r["replay"]["ok"]],
        },
        "teses": resumos,
        "limites": [
            "spread e mid reais quando o livro foi coletado; impacto "
            "modelado com volume suposto; profundidade None (praticamente "
            "sem fill parcial); sem grid, timeout nem fila",
            "taxa de fechamento = taker + meio spread conhecido; impacto "
            "e latência do fechamento não entram",
            "a coorte não é P1 nem P2, não prova tese e não acelera o "
            "calendário; nenhum modelo provou nada ainda",
        ],
    }


def _usd(valor) -> str:
    if not (isinstance(valor, (int, float)) and math.isfinite(valor)):
        return "—"
    return f"US$ {valor + 0.0:,.2f}" if round(valor, 2) else "US$ 0.00"


def _pp(valor) -> str:
    return f"{valor:+.2f} pp" if isinstance(valor, (int, float)) else "—"


def _equacao_execucao(c: dict) -> str:
    """The closing account as one visible equation, cents.

    Parcels keep their sign (``+ US$ -1.23`` is a parcel that ran in
    the wallet's favor, not a typo). The printed rounding parcel is
    the recorded residual plus the cent rounding of the parcels
    beside it -- at most US$ 0.03 of presentation on top of the real
    residual -- so the equation on the page closes to the cent
    instead of asking the reader to trust a footnote. The JSON
    carries the exact residual at 4 decimals, unabsorbed.
    """
    total = round(c["total_usd"], 2)
    parcelas = [round(c[chave], 2) for chave in (
        "taxas_usd", "custo_spread_usd", "custo_impacto_usd",
        "custo_latencia_usd", "diferenca_mid_referencia_usd")]
    return (f"{_usd(total)} = taxas {_usd(parcelas[0])} "
            f"+ spread {_usd(parcelas[1])} "
            f"+ impacto {_usd(parcelas[2])} "
            f"+ latência {_usd(parcelas[3])} "
            f"+ diferença mid-referência {_usd(parcelas[4])} "
            f"+ arredondamentos "
            f"{_usd(round(total - sum(parcelas), 2))}")


def texto(r: dict) -> str:
    if not r["nascida"]:
        return ("COORTE DO ROBÔ SIMULADO\n"
                "Ainda não nasceu: " + r["nota"] + "\n"
                "Dinheiro fictício apenas. Não é previsão nem promessa "
                "de lucro.")
    l = [f"VALOR TOTAL DA COORTE (fictício): {_usd(r['valor_total_usd'])} "
         f"de {_usd(r['capital_total_usd'])} em {r['carteiras']} carteiras "
         f"({r['com_ciclos']} com ciclos)",
         f"Líquido se fechasse tudo agora: {_usd(r['valor_total_liquido_usd'])}"
         f" | taxas pagas {_usd(r['taxas_pagas_usd'])} + fechamento "
         f"~{_usd(r['taxa_fechamento_usd'])}",
         f"Nascimento {r['nascimento']} | idade {r['idade_dias']} dias | "
         f"último ciclo {r['ultimo_ciclo']} | regime pela régua: "
         f"{r['regime_pela_regua']} | ciclos-carteira com livro real "
         f"{r['ciclos_carteira_livro_real']}, com fill de spread suposto "
         f"{r['ciclos_carteira_spread_suposto']}",
         "Todas as teses juntas, sempre (ordenar é descrição, não "
         "conclusão). " + r["comparacao_multipla"]["conta"],
         "Diagnóstico de seleção (PBO, exige 4 segmentos de 30 dias): "
         f"{r['comparacao_multipla']['pbo'].get('leitura', r['comparacao_multipla']['pbo'])}",
         "Delta vs ideal = quanto a execução fiel custou a mais (ou a "
         "menos, se negativo) que a provisão fixa do simulador, nos "
         "mesmos trades.",
         ""]
    if r["conta_execucao"]["fills"]:
        # Beside the total it explains, not buried per wallet: this
        # is the account a reader checks against the value above.
        l[2:2] = [
            f"Execução da coorte contra os preços de referência "
            f"({r['conta_execucao']['fills']} fills): "
            f"{_equacao_execucao(r['conta_execucao'])} "
            f"(a equação impressa fecha ao centavo: arredondamentos "
            f"inclui o resíduo dos fills e o arredondamento das "
            f"parcelas ao centavo, no máximo US$ 0.03 de apresentação; "
            f"o --json traz 4 casas, sem absorver nada)",
            r["conta_execucao_leitura"]]
    for nome, t in sorted(r["teses"].items(),
                          key=lambda kv: -kv[1]["retorno_liquido_pct"]):
        l.append(
            f"{nome} ({t['versao']}): líquido {_usd(t['valor_liquido_usd'])} "
            f"({t['retorno_liquido_pct']:+.2f}%) | vs buy-and-hold "
            f"{_pp(t['vs_buy_and_hold_pp'])} | vs DCA {_pp(t['vs_dca_pp'])} | "
            f"taxas {_usd(t['taxas_pagas_usd'])} + fechamento "
            f"~{_usd(t['taxa_fechamento_usd'])} | delta vs ideal "
            f"{_usd(t['delta_vs_ideal_usd'])}")
        if t["conta_execucao"]["fills"]:
            l.append(f"  execução contra a referência: "
                     f"{_equacao_execucao(t['conta_execucao'])}")
        l.append(
            f"  trades {t['trades']} | fechados {t['fechados']} | eventos "
            f"{t['eventos']} | drawdown máximo {t['drawdown_maximo_pct']}% | "
            f"pior dia {t['pior_dia_pct'] if t['pior_dia_pct'] is not None else '—'}% | exposição "
            f"{t['exposicao_long_pct']}% | caixa {_usd(t['caixa_usd'])} | "
            f"realizado {_usd(t['pnl_realizado_usd'])}"
            + (f" | acerto {t['win_rate_pct']}% dos fechados"
               if t["win_rate_pct"] is not None else "")
            + f" | recusas "
            f"{t['recusas']} {t['recusas_por_etapa'] or ''}"
            + (f" (mais comum: {t['recusa_mais_comum']})"
               if t["recusa_mais_comum"] else "")
            + f" | posições abertas {len(t['posicoes_abertas'])}"
            + (f" ({', '.join(t['posicoes_abertas'])})"
               if 0 < len(t["posicoes_abertas"]) <= 6 else ""))
        viva = t["mesma_tese_viva"]
        if viva:
            l.append(f"  mesma tese viva desde o nascimento: "
                     f"{viva['retorno_pct']:+.2f}% -- {viva['aviso']}; o "
                     "número limpo de execução é o delta vs ideal acima")
        l.append(f"  veredito: {t['veredito']}")
    l += ["", f"Saúde: {r['saude']}",
          "Limites: " + "; ".join(r["limites"]) + ".",
          "Dinheiro fictício apenas, fills simulados. Não é previsão nem "
          "promessa de lucro."]
    return "\n".join(l)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description="Relatório da coorte do robô simulado (só leitura)")
    ap.add_argument("--state", default="state")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    r = relatorio(Path(args.state))
    print(json.dumps(r, indent=2, ensure_ascii=False) if args.json
          else texto(r))


if __name__ == "__main__":
    main()
