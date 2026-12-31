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

The judge is honest about its own evidence (2026-12-18, every case
proved on a hostile synthetic tape before the fix). A verdict exists
only on the same window -- the wallet AND both rulers (and a
registered extra leg) at the cohort's last cycle; a wallet stopped
50 days early used to be "eligible" against rulers from another
window. A divergent replay, a duplicated cycle key (15 real closes
counted twice crossed the floor with the replay still "ok"), an
out-of-order tape or a thesis with no registered criterion are named
"sem veredito", never eligible and never discarded either -- bad
evidence is not a result. The criteria are the ones FROZEN IN THE
MANIFEST at birth, not whatever the code says today; a manifest too
old to carry them falls back to the code with that declared, and any
manifest-versus-code difference is named in the health. Non-finite
numbers (``NaN``, ``Infinity``, ``1e999``) are refused at the parse,
one unreadable wallet is a named problem beside a standing report
(its place in the total is the initial capital as a labelled
placeholder, not a measurement), a truncated final line is named
and ignored read-only (the cycle path owns cutting it), and the CLI
answers a corrupt manifest with a named error, never a raw
traceback. Thesis identity is checked on every tape line through
the cycle's own question (``coorte_livro.problema_identidade_tese``,
named queue 2026-12-18): a swapped tape is that one wallet
unreadable by name here too, not displayed until the next cycle
refuses it. Reading only, throughout: roster, parameters, execution
and the live P1 path are untouched.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from simulador import __version__
from simulador import coorte_livro
from simulador.config import DEFAULT_CONFIG
from simulador.coorte_robo import CRITERIOS_COORTE, REGUAS_COORTE
from simulador.estado_atomico import nome_de_pasta_seguro
from simulador.metricas import drawdown_maximo_pct
from simulador.texto_recusa import (
    TETO_MOTIVO_RECUSA,
    recusa_do_valor,
    texto_no_teto,
)

_SPREAD_SUPOSTO = 0.0004   # CondicoesMercado default, labelled when used


def _instante(texto: str) -> datetime:
    momento = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    return momento if momento.tzinfo else momento.replace(
        tzinfo=timezone.utc)


class _NaoFinito(ValueError):
    """NaN/Infinity (or a float literal that overflows to one)."""


def _constante_recusada(nome: str):
    raise _NaoFinito(nome)


def _float_finito(texto: str) -> float:
    valor = float(texto)
    if not math.isfinite(valor):        # 1e999 parses to inf in silence
        # The literal itself can be the hostile text (a million
        # digits before the point); named within the refusal
        # ceiling, its size said, as the cycle's tape reader already
        # did -- this reader kept the million whole (2026-12-18).
        raise _NaoFinito(texto_no_teto(texto, TETO_MOTIVO_RECUSA))
    return valor


def _numero_finito(valor) -> bool:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return False
    try:
        return math.isfinite(valor)
    except OverflowError:               # an integer with 400 digits
        return False


# The fields a committed cycle line must carry for any number in this
# report to mean anything. Deeper shape (fill fields, valuation) is
# judged where it is read; a failure there is the same named wallet
# problem, never a traceback over the whole cohort.
_CAMPOS_LINHA = ("chave", "versao", "valor_total_usd", "caixa_usd",
                 "exposicao_long_usd", "taxas_acumuladas_usd",
                 "carteira_depois")
_GAP_NOMEADO_DIAS = 2.0     # hourly cycles; days of silence are a fact


def _validar_linha(linha, numero: int, tese: str) -> datetime:
    if not isinstance(linha, dict):
        raise ValueError(f"linha {numero}: não é um objeto de ciclo "
                         f"({type(linha).__name__})")
    # Whose tape this is, first, through the same question the cycle
    # asks (coorte_livro.problema_identidade_tese; named queue
    # 2026-12-18): the shape checks alone displayed another
    # thesis's tape from this wallet's folder -- numbers, verdict
    # path and place in the total -- until the next cycle refused
    # it by name. Another thesis, no thesis, or a thesis that is
    # not text is this one wallet unreadable by name, beside a
    # standing report.
    identidade = coorte_livro.problema_identidade_tese(linha, tese)
    if identidade:
        raise ValueError(f"linha {numero}: fita de outra carteira "
                         f"({identidade})")
    faltando = [c for c in _CAMPOS_LINHA if c not in linha]
    if faltando:
        raise ValueError(f"linha {numero}: campos faltando "
                         + ", ".join(faltando))
    try:
        instante = _instante(linha["chave"])
    except (TypeError, ValueError):
        # Bounded (named queue 2026-12-18): this repr had no ceiling
        # on the exception text -- a million-character key made a
        # million-character refusal here while the cycle refused the
        # same line in 200.  One budget, the cut named with its size;
        # a key that already fit reads byte-identical.
        raise ValueError(recusa_do_valor(
            f"linha {numero}: chave de ciclo ilegível (",
            linha["chave"])) from None
    for campo in ("valor_total_usd", "caixa_usd", "exposicao_long_usd",
                  "taxas_acumuladas_usd"):
        if not _numero_finito(linha[campo]):
            raise ValueError(f"linha {numero}: {campo} não é um número "
                             "finito")
    carteira = linha["carteira_depois"]
    if not isinstance(carteira, dict):
        raise ValueError(f"linha {numero}: carteira_depois ilegível")
    from simulador.agente import problema_carteira
    antes = f"linha {numero}: carteira_depois: "
    # The budget this prefix leaves in the 200 this report displays
    # (2026-12-18), so the exception fits it whole, cut named,
    # instead of being cut mid-name at display -- or running a
    # million characters before that.
    problema = problema_carteira(
        carteira, teto=TETO_MOTIVO_RECUSA - len(antes))
    if problema:
        # The single wallet question (DATED_QUEUE 9/16): a boolean
        # quantity or text average price used to pass this reader and
        # crash or miscount downstream, unnamed.
        raise ValueError(antes + problema)
    eventos = linha.get("eventos", [])
    if not isinstance(eventos, list) \
            or not all(isinstance(e, dict) for e in eventos):
        raise ValueError(f"linha {numero}: eventos não são uma lista "
                         "de objetos")
    if not isinstance(linha.get("valoracao", {}), dict):
        raise ValueError(f"linha {numero}: valoracao não é um objeto")
    return instante


def _ler_fita(caminho: Path, tese: str) -> tuple[list, list, list]:
    """(lines, verdict blockers, warnings), read-only and strict.

    ``tese`` is required, never optional: a tape is always read as
    one named wallet's, and an unscoped call would quietly bring
    back the swapped-tape display this reader refused.

    The report's own reader, on purpose: the cycle path's tail reader
    cuts a truncated final line from the file, and a report must
    never write. Here that line is named and ignored; corruption
    anywhere else, a non-finite number, or nesting deep enough to
    exhaust the parser raises ``ValueError`` for THIS wallet, and the
    caller keeps the rest of the cohort standing. A duplicated cycle
    key or an out-of-order tape still reads -- the numbers are shown
    as recorded -- but blocks any verdict, because both can cross a
    pre-registered floor without a single extra trade.
    """
    caminho = Path(caminho)
    if not caminho.exists():
        return [], [], []
    try:
        brutas = caminho.read_bytes().decode("utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as erro:
        raise ValueError(f"fita ilegível ({type(erro).__name__})") from None
    uteis = [(n, l) for n, l in enumerate(brutas, 1) if l.strip()]
    linhas, instantes, avisos = [], [], []
    for posicao, (numero, bruta) in enumerate(uteis):
        try:
            linha = json.loads(bruta, parse_constant=_constante_recusada,
                               parse_float=_float_finito)
        except _NaoFinito as erro:
            raise ValueError(f"linha {numero}: número não finito "
                             f"({erro}) recusado na leitura") from None
        except RecursionError:
            raise ValueError(f"linha {numero}: JSON aninhada fundo "
                             "demais para ler com segurança") from None
        except json.JSONDecodeError:
            if posicao == len(uteis) - 1:
                avisos.append("linha final truncada nomeada e ignorada "
                              "na leitura (crash no meio do append; só "
                              "o ciclo vivo corta a fita, o relatório "
                              "nunca escreve)")
                break
            raise ValueError(f"linha {numero}: JSON corrompido antes "
                             "do fim da fita") from None
        instantes.append(_validar_linha(linha, numero, tese))
        linhas.append(linha)
    bloqueios = []
    repetidas = [chave for chave, n in Counter(instantes).items() if n > 1]
    if repetidas:
        bloqueios.append(
            "chave de ciclo repetida na fita ("
            + ", ".join(sorted(c.isoformat() for c in repetidas))
            + "): a mesma linha conta trades duas vezes e pode cruzar "
              "o piso sem trade novo")
    if any(b < a for a, b in zip(instantes, instantes[1:], strict=False)):
        bloqueios.append("fita fora de ordem: um ciclo antigo depois "
                         "de um novo, então a última linha não é o "
                         "último ciclo")
    elif len(instantes) > 1:
        gap = max((b - a).total_seconds() / 86400
                  for a, b in zip(instantes, instantes[1:], strict=False))
        if gap > _GAP_NOMEADO_DIAS:
            avisos.append(f"maior lacuna interna de {gap:.1f} dias "
                          "entre ciclos (idade de calendário não é "
                          "cobertura; ciclos são horários)")
    return linhas, bloqueios, avisos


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
    mudancas = [(b - a) / a * 100 for a, b in zip(valores, valores[1:], strict=False) if a]
    return round(min(mudancas), 2) if mudancas else None


def _vivo_desde(state: Path, nome: str, nascimento: str) -> dict | None:
    """The same thesis live, from the cohort's birth row to now."""
    caminho = (state / "evolucao.csv" if nome == "controle"
               else state / "sleeves" / nome / "evolucao.csv")
    if not caminho.exists():
        return None
    try:
        with caminho.open(newline="", encoding="utf-8") as f:
            linhas = [r for r in csv.DictReader(f) if r.get("quando")]
        depois = [r for r in linhas
                  if _instante(r["quando"]) >= _instante(nascimento)]
        if not depois:
            return None
        inicio, fim = float(depois[0]["valor_total_usd"]), float(
            depois[-1]["valor_total_usd"])
    except (OSError, KeyError, TypeError, ValueError):
        return None     # a secondary, warned comparison; never a crash
    if not (math.isfinite(inicio) and math.isfinite(fim)) or inicio <= 0:
        return None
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


def _dias_atraso(r: dict, ultimo: str) -> float:
    return round((_instante(ultimo) - _instante(r["ultimo_ciclo"])
                  ).total_seconds() / 86400, 2)


def _bloqueios(r: dict, ultimo: str | None,
               rotulo: str) -> list:
    """Why this wallet's evidence cannot carry a verdict, named."""
    bloqueios = [f"{rotulo}: {b}"
                 for b in r.get("problemas_que_bloqueiam_veredito", [])]
    if r.get("replay") is not None and not r["replay"]["ok"]:
        bloqueios.append(
            f"{rotulo}: replay divergente do registro ("
            + "; ".join(r["replay"]["divergencias"])
            + "); dinheiro que não se reproduz da fita não julga tese")
    if ultimo and r.get("ultimo_ciclo") and r["ultimo_ciclo"] != ultimo:
        bloqueios.append(
            f"{rotulo} atrasada {_dias_atraso(r, ultimo):g} dias em "
            f"relação ao último ciclo da coorte ({ultimo}); "
            "comparação só na mesma janela")
    return bloqueios


def _criterio_valido(c) -> bool:
    return isinstance(c, dict) \
        and _numero_finito(c.get("dias_minimos")) \
        and _numero_finito(c.get("drawdown_maximo_pct")) \
        and _numero_finito(c.get("fechados_minimos",
                                 c.get("eventos_minimos"))) \
        and ("exigir_retorno_positivo" not in c
             or isinstance(c["exigir_retorno_positivo"], bool))


def _veredito(nome: str, r: dict, reguas: dict, todas: dict,
              criterios: dict | None = None,
              ultimo: str | None = None) -> str:
    """One thesis judged, or named unjudgeable -- never in between.

    ``criterios`` is the manifest's frozen table when the report
    calls this (the code table is only the direct-unit default and
    the declared old-manifest fallback); ``ultimo`` is the cohort's
    last cycle, and with it the same-window rule binds the wallet,
    both rulers and the registered extra leg alike. Bad evidence is
    "sem veredito", not a discard: a discard is a result, and a
    stopped or corrupt tape never produced one.
    """
    if nome in REGUAS_COORTE:
        return "régua de comparação, sem veredito"
    c = (CRITERIOS_COORTE if criterios is None else criterios).get(nome)
    if not _criterio_valido(c):
        return ("sem veredito: tese sem critério pré-registrado "
                "legível na fonte dos critérios; nenhum piso é "
                "inventado para julgá-la")
    bloqueios = _bloqueios(r, ultimo, "carteira")
    comparadas = list(REGUAS_COORTE) + (
        [c["tambem_bater"]] if c.get("tambem_bater") else [])
    for outra in comparadas:
        fonte = reguas if outra in REGUAS_COORTE else todas
        if outra not in fonte:
            if ultimo:      # the report knows the cohort; a unit may not
                bloqueios.append(f"{outra} sem números legíveis na "
                                 "janela; sem a comparação registrada "
                                 "não há veredito")
        else:
            bloqueios += _bloqueios(fonte[outra], ultimo,
                                    f"régua {outra}"
                                    if outra in REGUAS_COORTE
                                    else f"perna {outra}")
    if bloqueios:
        return "sem veredito: " + "; ".join(bloqueios)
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
    if c.get("exigir_retorno_positivo") and r["retorno_liquido_pct"] <= 0:
        falhas.append(
            f"retorno líquido não positivo ({r['retorno_liquido_pct']}%); "
            "o critério pré-registrado exige ganho líquido acima de zero")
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
    samples itself, and its refusal is printed, not replaced.

    Same segments, same result wherever it runs (tested against the
    base algorithm, file order and wiped wallets included), without
    the quadratic cost the base paid first: every ISO key is parsed
    once and one sweep per wallet finds, for each segment limit, the
    last line IN FILE ORDER at or before it -- the base rescanned and
    reparsed the whole tape per segment, 5.3 million parses on a
    synthetic 10-year daily tape, all before the combination ceiling
    refused it anyway. The ceiling itself stays ``validacao``'s, on
    the actual segment count and before any enumeration; only a
    segment count so large that the exact split count is a
    thousands-of-digits integer (which ``--json`` cannot even print)
    is refused here, by name, with no fake count.
    """
    from simulador.validacao import (MAX_TRABALHO_PBO, PARAMETROS,
                                     ROTULO_AUXILIAR, pbo_simplificado)
    inicio = _instante(nascimento)
    pontos = {nome: [(_instante(l["chave"]), l["valor_total_usd"])
                     for l in fitas.get(nome, [])] for nome in teses}
    fim = max((instante for lista in pontos.values()
               for instante, _ in lista), default=inicio)
    segmentos = int((fim - inicio).days // 30)
    retornos = {}
    for nome in teses:
        lista = pontos[nome]
        if not lista:
            continue
        por_instante = sorted(range(len(lista)), key=lambda i: lista[i][0])
        valores, cursor, ultima = [capital], 0, None
        for i in range(1, segmentos + 1):
            limite = inicio + timedelta(days=30 * i)
            while cursor < len(por_instante) \
                    and lista[por_instante[cursor]][0] <= limite:
                indice = por_instante[cursor]
                ultima = indice if ultima is None else max(ultima, indice)
                cursor += 1
            valores.append(lista[ultima][1] if ultima is not None
                           else capital)
        retornos[nome] = [(b - a) / a for a, b in zip(valores, valores[1:], strict=False)
                          if a]
    if not retornos or len({len(v) for v in retornos.values()}) > 1:
        return {"pbo_pct": None,
                "leitura": "PBO recusado: fitas sem segmentos comuns"}
    n = len(next(iter(retornos.values())))
    if n > 60 and len(retornos) >= PARAMETROS.min_variantes_pbo:
        # comb(61, 30) alone is ~10^17 splits, far above the ceiling;
        # computing and printing the exact count for a hostile span
        # is the pathological cost, not information.
        return {"pbo_pct": None, "segmentos": n,
                "variantes": len(retornos), "combinacoes": None,
                "leitura": (f"REFUSED: {n} segments x {len(retornos)} "
                            f"variants far above the declared work "
                            f"ceiling ({MAX_TRABALHO_PBO} half-splits x "
                            "variants); use fewer, longer segments -- "
                            "a sampled split set would be a different "
                            "diagnostic and is not faked here"),
                "rotulo": ROTULO_AUXILIAR, "evidencia_p1": False,
                "pode_trocar_tese": False}
    return pbo_simplificado(retornos)


def _ler_manifesto(caminho: Path) -> dict:
    """The manifest, or a named refusal -- it is the cohort's birth
    record, so guessing past a corrupt one would invent the sample."""
    try:
        manifesto = json.loads(caminho.read_text(encoding="utf-8"),
                               parse_constant=_constante_recusada,
                               parse_float=_float_finito)
    except (OSError, UnicodeDecodeError, ValueError,
            RecursionError) as erro:
        raise ValueError(f"manifesto da coorte ilegível ({erro}); "
                         "nenhum número é inventado sem o registro de "
                         "nascimento") from None
    if not isinstance(manifesto, dict) \
            or not all(isinstance(manifesto.get(c), list)
                       and all(isinstance(n, str) for n in manifesto[c])
                       for c in ("teses", "reguas")) \
            or not _numero_finito(manifesto.get("capital_por_carteira_usd")) \
            or manifesto["capital_por_carteira_usd"] <= 0 \
            or ("criterios" in manifesto
                and not isinstance(manifesto["criterios"], dict)) \
            or ("universo_comparacoes" in manifesto
                and (isinstance(manifesto["universo_comparacoes"], bool)
                     or not isinstance(manifesto["universo_comparacoes"], int)
                     or manifesto["universo_comparacoes"] < len(manifesto["teses"]))):
        raise ValueError("manifesto da coorte ilegível (teses, réguas, "
                         "capital finito positivo ou critérios fora da "
                         "forma registrada); nenhum número é inventado")
    try:
        _instante(manifesto["nascimento"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("manifesto da coorte ilegível (nascimento "
                         "ilegível); nenhum número é inventado") from None
    return manifesto


def _conta_multipla(n: int) -> str:
    """The multiple-comparison account for the roster that exists,
    derived from the manifest -- never a hard-coded 12 and 46%."""
    if n <= 0:
        return ("nenhuma tese no manifesto: sem comparação múltipla "
                "a prestar.")
    chance = f"{(1 - 0.95 ** n) * 100:.1f}".replace(".", ",")
    bonferroni = f"{0.05 / n:.3f}".replace(".", ",")
    return (f"{n} {'tese' if n == 1 else 'teses'} na mesma janela: se "
            f"cada uma tivesse 5% de chance de passar por acaso, a "
            f"chance de pelo menos uma passar por acaso é "
            f"1 - 0,95^{n} = {chance}% (Bonferroni honesto por tese: "
            f"0,05/{n} = {bonferroni}). Elas não são independentes -- "
            "famílias de tendência e de reversão andam juntas -- então "
            "vencedoras em bloco são um fato de regime, não "
            "confirmações. O 1º lugar nunca aparece sozinho.")


def relatorio(
    state: Path = Path("state"),
    config=DEFAULT_CONFIG,
    coorte_nome: str = "coorte_robo",
) -> dict:
    state = Path(state)
    if (not isinstance(coorte_nome, str) or not coorte_nome.startswith("coorte_")
            or Path(coorte_nome).name != coorte_nome
            or "/" in coorte_nome or "\\" in coorte_nome
            or not nome_de_pasta_seguro(coorte_nome)):
        raise ValueError("nome de coorte invalido; esperado coorte_* sem separadores")
    pasta = state / coorte_nome
    manifesto_path = pasta / "manifesto.json"
    if not manifesto_path.exists():
        return {"nascida": False, "coorte": coorte_nome,
                "nota": ("ela nasce por código no primeiro ciclo horário "
                         "da fonte primária com livro gravado, nunca à mão. "
                         "Nenhum número é inventado antes disso.")}
    manifesto = _ler_manifesto(manifesto_path)
    capital = float(manifesto["capital_por_carteira_usd"])
    nascimento = manifesto["nascimento"]
    # A duplicated roster name is one wallet, counted once: the base
    # invented a whole fictitious capital per repetition.
    teses = list(dict.fromkeys(manifesto["teses"]))
    nomes = teses + [n for n in dict.fromkeys(manifesto["reguas"])
                     if n not in teses]
    problemas = [
        f"manifesto: nome repetido no elenco ({nome}, {vezes} vezes); "
        "contado uma vez, sem capital inventado"
        for nome, vezes in Counter(manifesto["teses"]
                                   + manifesto["reguas"]).items()
        if vezes > 1]
    # The criteria frozen at birth rule; the code table is only the
    # declared fallback for a manifest too old to carry them.
    if manifesto.get("criterios"):
        criterios = manifesto["criterios"]
        criterios_fonte = ("manifesto (critérios congelados no "
                           "nascimento, não os do código de hoje)")
        diferentes = sorted(
            n for n in criterios
            if criterios.get(n) != CRITERIOS_COORTE.get(n))
    else:
        criterios, diferentes = CRITERIOS_COORTE, []
        criterios_fonte = ("código (manifesto antigo sem critérios "
                           "congelados; declarado, nunca em silêncio)")
    fitas, resumos, ilegiveis = {}, {}, []
    for nome in nomes:
        if not nome_de_pasta_seguro(nome):
            # ``../``, absolute or a separator in a manifest name
            # would point this reader outside the cohort directory
            # (dated queue item 13): refused by name, never read,
            # and the valid wallets keep their numbers.
            ilegiveis.append(nome)
            problemas.append(
                f"{nome}: ilegível -- o nome no manifesto sairia da "
                "pasta da coorte; recusado, nunca lido, e fora dos "
                "números medidos")
            fitas[nome] = []
            continue
        try:
            linhas, bloqueios, avisos = _ler_fita(
                pasta / nome / "ciclos.jsonl", nome)
            resumo = _resumir(nome, linhas, capital, config,
                              nascimento, state)
        except (AttributeError, IndexError, KeyError, OverflowError,
                TypeError, ValueError, ZeroDivisionError) as erro:
            ilegiveis.append(nome)
            problemas.append(
                f"{nome}: ilegível -- {str(erro)[:200]}; fora dos "
                "números medidos, e o total carrega só o capital "
                "inicial como marcador, não como medida")
            fitas[nome] = []
            continue
        fitas[nome] = linhas if resumo is not None else []
        problemas += [f"{nome}: {p}" for p in bloqueios + avisos]
        if resumo is not None:
            resumo["problemas_que_bloqueiam_veredito"] = bloqueios
            resumo["problemas"] = bloqueios + avisos
            resumos[nome] = resumo
    reguas = {n: resumos[n] for n in REGUAS_COORTE if n in resumos}
    ultimo = max((r["ultimo_ciclo"] for r in resumos.values()), default=None)
    for nome, r in resumos.items():
        for regua in REGUAS_COORTE:
            # A difference against a ruler from another cycle is not
            # a same-window number, so it is not printed as one.
            r[f"vs_{regua}_pp"] = (
                round(r["retorno_liquido_pct"]
                      - reguas[regua]["retorno_liquido_pct"], 2)
                if regua in reguas
                and reguas[regua]["ultimo_ciclo"] == r["ultimo_ciclo"]
                else None)
        r["veredito"] = _veredito(nome, r, reguas, resumos,
                                  criterios=criterios, ultimo=ultimo)
    # The cohort account from the fills themselves, through the same
    # helper as each wallet -- never a second sum that could drift.
    # Unreadable wallets are out of it, named in the health above.
    conta = _conta_execucao(
        [e for linhas in fitas.values() for l in linhas
         for e in l.get("eventos", []) if e.get("tipo") == "fill"])
    bh = reguas.get("buy_and_hold")
    return {
        "nascida": True, "coorte": coorte_nome,
        "nascimento": nascimento,
        "rotulo": manifesto.get("rotulo", ""),
        "criterios_fonte": criterios_fonte,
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
            "teses": manifesto.get("universo_comparacoes", len(teses)),
            "teses_na_coorte": len(teses),
            "conta": _conta_multipla(
                manifesto.get("universo_comparacoes", len(teses))),
            "pbo": _pbo(teses, fitas, nascimento, capital),
        },
        "saude": {
            "sem_ciclos": [n for n in nomes
                           if n not in resumos and n not in ilegiveis],
            "ilegiveis": ilegiveis,
            "atrasadas": [n for n, r in resumos.items()
                          if r["ultimo_ciclo"] != ultimo],
            "replay_divergente": [n for n, r in resumos.items()
                                  if not r["replay"]["ok"]],
            "criterios_diferentes_do_codigo": diferentes,
            "problemas": problemas,
        },
        "teses": resumos,
        "limites": [
            "spread e mid reais quando o livro foi coletado; impacto "
            "modelado com volume suposto; profundidade do livro não modelada (praticamente "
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


def _linha_saude(saude: dict) -> str:
    """The health dict in words.  The text report used to print the
    raw Python dict (``Saúde: {'sem_ciclos': [], ...}``) at a reader
    the panel already served in Portuguese (hidden clients,
    2026-12-18); --json keeps the structured form unchanged."""
    partes = []
    for chave, rotulo in (
            ("sem_ciclos", "sem nenhum ciclo"),
            ("ilegiveis", "⚠️ ilegíveis"),
            ("atrasadas", "atrás do último ciclo"),
            ("replay_divergente", "⚠️ replay divergente do registro"),
            ("criterios_diferentes_do_codigo",
             "⚠️ critérios diferentes dos do código")):
        if saude.get(chave):
            partes.append(f"{rotulo}: " + ", ".join(saude[chave]))
    partes += [f"⚠️ {p}" for p in saude.get("problemas", [])]
    return ("; ".join(partes) if partes else
            "todas as carteiras no mesmo ciclo e replay conferindo")


# The order an order actually walks (coorte_robo, then coorte_livro),
# so the same tape always reads the same way whatever order the
# refusals were recorded in.
_ETAPAS_RECUSA = (("plano", "plano"), ("coorte", "coorte"),
                  ("projecao", "projeção"),
                  ("limites", "limites pré-trade"),
                  ("venue", "local simulado"))


def _recusas_por_etapa(por_etapa: dict) -> str:
    """Refusals by stage in words; empty when there are none.

    The text report used to print the raw Python dict
    (``{'limites': 2}``) the first time a refusal existed -- latent
    while the live cohort had zero (2026-12-18).  --json keeps the
    structured counts unchanged, zero refusals print exactly what
    they always printed, and a stage this code does not know is
    named as recorded, never dropped.
    """
    if not por_etapa:
        return ""
    conhecidas = dict(_ETAPAS_RECUSA)
    partes = [f"{rotulo} {por_etapa[chave]}"
              for chave, rotulo in _ETAPAS_RECUSA if chave in por_etapa]
    partes += [f"{chave} {por_etapa[chave]}"
               for chave in sorted(por_etapa) if chave not in conhecidas]
    return "(por etapa: " + ", ".join(partes) + ")"


def texto(r: dict) -> str:
    if not r["nascida"]:
        return ("COORTE DO ROBÔ SIMULADO — " + r.get("coorte", "coorte_robo") + "\n"
                "Ainda não nasceu: " + r["nota"] + "\n"
                "Dinheiro fictício apenas. Não é previsão nem promessa "
                "de lucro.")
    l = [
         f"VALOR TOTAL DA COORTE (fictício): {_usd(r['valor_total_usd'])} "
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
         "Universo de comparação simultânea (ordenar é descrição, não "
         "conclusão). " + r["comparacao_multipla"]["conta"],
         "Diagnóstico de seleção (PBO, exige 4 segmentos de 30 dias): "
         f"{r['comparacao_multipla']['pbo'].get('leitura', r['comparacao_multipla']['pbo'])}",
         "Delta vs ideal = quanto a execução fiel custou a mais (ou a "
         "menos, se negativo) que a provisão fixa do simulador, nos "
         "mesmos trades.",
         ""]
    l.insert(
        1,
        f"Coorte: {r['coorte']} | hipóteses nesta amostra: "
        f"{r['comparacao_multipla']['teses_na_coorte']} | universo "
        f"comparado: {r['comparacao_multipla']['teses']}")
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
            f"{t['recusas']} {_recusas_por_etapa(t['recusas_por_etapa'])}"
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
        for problema in t.get("problemas", []):
            l.append(f"  ⚠️ {problema}")
        l.append(f"  veredito: {t['veredito']}")
    l += ["", "Saúde: " + _linha_saude(r["saude"]) + ".",
          "Limites: " + "; ".join(r["limites"]) + ".",
          "Dinheiro fictício apenas, fills simulados. Não é previsão nem "
          "promessa de lucro."]
    return "\n".join(l)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description="Relatório da coorte do robô simulado (só leitura)")
    ap.add_argument("--state", default="state")
    ap.add_argument("--coorte", default="coorte_robo",
                    help="coorte_robo (main) or an isolated coorte_* experiment")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--version", action="version",
                    version=f"crypto-trading-robot-simulator {__version__}")
    args = ap.parse_args(argv)
    if not Path(args.state).is_dir():
        # A mistyped path is not an unborn sample: the panel
        # already refuses it by name, and a calm "still not
        # born" / empty verdict at exit 0 sent a hidden client
        # (2026-12-18) looking for a birth that had happened.
        raise SystemExit(
            f"Recusado: a pasta de estado {args.state!r} não "
            "existe (caminho errado, ou rodou fora da raiz do "
            "repositório?); nenhum número foi inventado.")
    try:
        r = relatorio(Path(args.state), coorte_nome=args.coorte)
    except ValueError as erro:
        # A corrupt birth record is a named refusal with its own exit
        # code, never a raw traceback for a non-technical reader.
        print(f"ERRO: {erro}", file=sys.stderr)
        raise SystemExit(2) from None
    print(json.dumps(r, indent=2, ensure_ascii=False, allow_nan=False)
          if args.json else texto(r))


if __name__ == "__main__":
    main()
