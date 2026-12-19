"""Unified read-only panel/report for every model (slice S13/R15).

One command, no mutation, no network:

    PYTHONPATH=src python -m simulador.painel [--state state] [--json]

Output is in Portuguese (the owner's language; code and docs stay in
English) and leads with the total value, then one row per model --
value, return, cash, positions, trades, fees paid, fees it would cost
to close everything now, maximum drawdown, funding -- then the gate
clocks (P1, P2, funding, regime-exit candidate) collected by the
existing mechanical collectors, then health (last cycle, age, largest
gap) and named warnings.

Honesty rules, all test-checked:

- Values come from the committed record only (estado.json,
  evolucao.csv, historico.csv). Closing fees use the newest recorded
  price per coin from the model's own history OR the common price
  tape (``julgamento_torneio.fita_de_precos``, the ruler histories,
  which record every coin every cycle) at or before the model's last
  cycle, excluding funding rows (whose prices are historical
  settlement prices). This matters (2026-12-18 hidden-client
  finding): tournament sleeves write an empty-coin "parado" row, so
  their own last price is usually the entry price, and the closing
  fee silently aged with it. Each closing price is reported with its
  instant and source; a price older than the last cycle is labelled
  with its age, a same-instant disagreement with the tape is named,
  and a position with no recorded price makes the closing fee
  ``None`` ("n/d"), never zero. A tape that cannot be read (for
  example the two ruler histories disagreeing) is named, and the
  panel falls back to each model's own prices, ages labelled --
  never a guessed price.
- Absurd numbers are refused by name, never printed: a non-finite
  cash/value/fee/funding/quantity/price, or a quantity-times-price
  that overflows (``qtd=1e308`` at an ``inf`` price printed ``inf``
  before 2026-12-18), raises ``ValueError`` naming the model and
  field. Corrupt evidence must fail loudly, not format nicely.
- Models started on different dates, so the table's returns are NOT
  comparable with each other and there is no general ranking here;
  the panel says so. The valid comparisons are printed in plain
  language near the top, same window only: the P1 sample (control
  vs both rulers, claimed exact only when the collectors' first and
  last instants actually coincide) and the regime-exit candidate's
  own window. Tournament theses keep the pre-registered rule -- no
  winner, loser or ranking before their floors; that judgement is
  thesis by thesis from each birth (julgamento_torneio), not a
  panel league table. Visible text is human Portuguese: no
  ``aprovado=False``, no ``-0.00%``.
- Legacy residue is labelled, never rewritten: a model holding
  positions with zero recorded trades and zero recorded fees (the
  pre-P0.5 ``reversao`` case, see OPERACAO.md) is flagged as such.
- Short P&L carries the canonical partly-measured mark whenever any
  short is open or funding was recorded.
- A collector that cannot read its inputs reports "indisponível" with
  the reason instead of inventing a clock.
- The simulated robot cohort (ROBOT_COHORT.md) gets its own read-only
  section, computed by ``relatorio_coorte.relatorio`` itself -- the
  panel never keeps a second money calculation that could drift from
  the full report. Before the cohort is born the section says so and
  invents no number. After birth: cohort total first, every wallet
  together in pre-registration order (never sorted by return, so the
  section cannot read as a ranking or a promotion), each verdict in
  the report's own words ("cedo demais" below the pre-registered
  floors, never "proved"), the 46% multiple-comparison account, and
  health (wallets without cycles, lagging wallets, divergent replay,
  late cycle, refusals). The warned non-counterfactual comparison
  with the live wallets stays in the full report only -- compacting
  it here would drop the warning that makes it honest. A corrupt or
  partial cohort never takes the live panel down: the section names
  the problem (model and field when the evidence allows, inf/nan
  refused by name like every other panel number) and the live sample
  prints whole. Speed, honestly: a verdict and a replay need each
  wallet's whole hourly tape, so this on-demand section reads those
  tapes through the report (the cycle itself still reads bounded
  tails only); measured times are recorded in the goal progress, and
  a tape is one small line per wallet per hour.

Paper trading only. Nothing here is a forecast or a promise of profit.
"""
import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from simulador import __version__
from simulador.config import DEFAULT_CONFIG
from simulador.portao import MARCA_PNL_SHORT_PROVISORIO

_ACOES_SEM_PRECO_ATUAL = ("funding", "funding_correcao")


def _ler_csv(caminho: Path, modelo: str, rotulo: str) -> list[dict]:
    """Rows of one record file, or a refusal naming model and file.

    An unreadable file used to escape as a raw UnicodeDecodeError or
    csv.Error traceback, and a data row with no timestamp was dropped
    in silence -- a cycle vanishing from the panel with no word."""
    if not caminho.exists():
        return []
    try:
        with caminho.open(newline="", encoding="utf-8") as f:
            linhas = list(csv.DictReader(f))
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise ValueError(
            f"evidência ilegível em {modelo}: {rotulo} ({caminho}) não "
            f"pôde ser lido como CSV UTF-8 ({type(e).__name__}); o "
            "painel recusa inventar números a partir dele") from None
    sem_instante = [r for r in linhas if not r.get("quando")
                    and any(str(v).strip() for v in r.values() if v)]
    if sem_instante:
        raise ValueError(
            f"evidência absurda/divergente em {modelo}: {rotulo} tem "
            f"{len(sem_instante)} linha(s) com dados e sem instante; "
            "descartá-las em silêncio apagaria ciclos do painel")
    return [r for r in linhas if r.get("quando")]


def _quando(texto: str) -> datetime:
    texto = texto.strip()
    quando = datetime.fromisoformat(
        texto[:-1] + "+00:00" if texto.endswith("Z") else texto)
    # The committed record is UTC; a naive stamp is read as UTC so
    # price instants can always be compared with cycle instants.
    return quando if quando.tzinfo else quando.replace(tzinfo=timezone.utc)


def _quando_nomeado(texto, modelo: str, onde: str) -> datetime:
    try:
        return _quando(texto)
    except (TypeError, ValueError, AttributeError):
        raise ValueError(
            f"evidência absurda/divergente em {modelo}: instante "
            f"ilegível em {onde} ({texto!r}); sem instante legível não "
            "há ordem, idade nem último ciclo verificáveis") from None


def _finito(valor, campo: str, modelo: str) -> float:
    """A printed/derived number, or a named refusal.

    Booleans and strings are not numbers here, and neither are
    inf/nan: the panel must never print them as if they were money.
    """
    if (isinstance(valor, bool) or not isinstance(valor, (int, float))
            or not math.isfinite(valor)):
        raise ValueError(
            f"estado absurdo/divergente em {modelo}: {campo} não é um "
            "número finito; o painel recusa imprimir isso como "
            "dinheiro (corrija a evidência, não o painel)")
    return float(valor)


def _finito_csv(texto, campo: str, modelo: str) -> float:
    try:
        valor = float(texto)
    except (TypeError, ValueError):
        raise ValueError(
            f"estado absurdo/divergente em {modelo}: {campo} não é um "
            "número; o painel recusa inventar um valor") from None
    return _finito(valor, campo, modelo)


def _inteiro(valor, campo: str, modelo: str) -> int:
    numero = _finito(valor, campo, modelo)
    if numero != int(numero) or numero < 0:
        raise ValueError(
            f"estado absurdo/divergente em {modelo}: {campo} não é uma "
            "contagem inteira não negativa")
    return int(numero)


def _redondo(valor: float, casas: int = 2) -> float:
    """Round without negative zero: -0.0048% is 0.00%, not -0.00%."""
    arredondado = round(valor, casas)
    return 0.0 if arredondado == 0 else arredondado


def _ultimos_precos(historico: list[dict]) -> dict:
    """{coin: (price, recorded instant text)} from one history.

    A blank/zero price is the tournament's empty "parado" shape and
    carries no price. Anything else IS kept -- text, negative,
    non-finite -- so validation can refuse it by name when a position
    would use it: a text price in the newest row used to be skipped
    in silence, and the closing fee quietly aged back to the entry
    price. The newest INSTANT wins, not the last row in the file, so
    an out-of-order history cannot rewind the price either.
    """
    precos = {}
    for r in historico:
        if r.get("acao") in _ACOES_SEM_PRECO_ATUAL or not r.get("moeda"):
            continue
        bruto = r.get("preco")
        if bruto is None or (isinstance(bruto, str) and not bruto.strip()):
            continue
        try:
            preco = float(bruto)
        except (TypeError, ValueError):
            preco = math.nan      # kept, refused by name if used
        if preco == 0:
            continue
        instante = r["_instante"]
        if r["moeda"] not in precos or instante >= precos[r["moeda"]][2]:
            precos[r["moeda"]] = (preco, r["quando"], instante)
    return precos


def _precos_da_fita(fita, fim, moedas) -> dict:
    """{coin: (price, instant)}: last tape price at or before `fim`.

    At or before the model's own last cycle, so the closing fee is
    priced at the same instant the recorded value was marked --
    never with a price from a cycle the model has not reached.
    Scanned backwards only until the held coins are found, so years
    of tape do not cost years of panel time per model.
    """
    precos, faltam = {}, set(moedas)
    for instante, do_ciclo in reversed(fita or ()):
        if not faltam:
            break
        if fim is not None and instante > fim:
            continue
        for moeda in faltam & do_ciclo.keys():
            precos[moeda] = (do_ciclo[moeda], instante)
        faltam -= precos.keys()
    return precos


def _instante_humano(quando) -> str:
    """'18/12/2026 15:54 UTC' for people; JSON keeps the ISO stamp."""
    if not quando:
        return "sem registro"
    try:
        instante = quando if isinstance(quando, datetime) else _quando(quando)
    except (TypeError, ValueError):
        return str(quando)
    return instante.astimezone(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")


def _drawdown_max_pct(valores: list[float]) -> float | None:
    """None when the value never stood above zero: a percentage
    fall from a negative peak is not a number, and 0.0% over a
    wallet that fell from -100 to -200 was a quiet lie."""
    pico, pior = None, 0.0
    for v in valores:
        pico = v if pico is None else max(pico, v)
        if pico > 0:
            pior = max(pior, 100.0 * (pico - v) / pico)
    return round(pior, 2) if pico is not None and pico > 0 else None


def resumir_modelo(nome: str, pasta: Path, config=DEFAULT_CONFIG,
                   fita=None) -> dict:
    caminho_estado = pasta / "estado.json"
    try:
        estado = json.loads(caminho_estado.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(
            f"sem evidência em {nome}: {caminho_estado} não existe "
            "(pasta de estado errada?); nenhum número é inventado "
            "para um modelo sem carteira") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(
            f"evidência ilegível em {nome}: {caminho_estado} não pôde "
            f"ser lido como JSON ({type(e).__name__}: {e}); corrija a "
            "evidência, não o painel") from None
    if not isinstance(estado, dict):
        raise ValueError(f"estado absurdo/divergente em {nome}: "
                         "estado.json não é um registro de carteira")
    evolucao = _ler_csv(pasta / "evolucao.csv", nome, "a evolução")
    historico = _ler_csv(pasta / "historico.csv", nome, "o histórico")
    # One parse per distinct instant: a cycle writes one row per
    # coin under the same stamp, so validating every row costs the
    # cycles, not the rows (measured on a synthetic 5-year hourly
    # model, 876k history rows, in the round that wrote this).
    _instantes: dict = {}

    def _instante(texto, onde):
        if texto not in _instantes:
            _instantes[texto] = _quando_nomeado(texto, nome, onde)
        return _instantes[texto]

    for r in historico:
        r["_instante"] = _instante(r["quando"], "o histórico")
    tempos = [_instante(r["quando"], "a evolução") for r in evolucao]
    if any(b <= a for a, b in zip(tempos, tempos[1:], strict=False)):
        # Appended per cycle, the evolution only means "last row =
        # final state" while it strictly increases. Out of order, the
        # panel printed an older US$ 12,000 over a newer US$ 8,000,
        # a -1.0h "largest gap" and a drawdown of a reordered past;
        # duplicated, two final states at one instant. Corrupt
        # evidence fails loudly, like every absurd number here.
        raise ValueError(
            f"evidência absurda/divergente em {nome}: a evolução não "
            "cresce estritamente no tempo (ciclo fora de ordem ou "
            "instante duplicado); valor final, drawdown e lacuna "
            "seriam lidos de um passado reordenado")
    posicoes = estado.get("posicoes", {})
    if not isinstance(posicoes, dict):
        raise ValueError(f"estado absurdo/divergente em {nome}: "
                         "posições não são um mapa de moedas")
    ultima = evolucao[-1] if evolucao else {}
    fim = tempos[-1] if tempos else None
    proprios = _ultimos_precos(historico)
    da_fita = _precos_da_fita(fita, fim, posicoes)
    caixa = _finito(estado.get("caixa_usd"), "caixa", nome)
    quantidades = {}
    for moeda, p in posicoes.items():
        if not isinstance(p, dict):
            raise ValueError(f"estado absurdo/divergente em {nome}: "
                             f"posição de {moeda} não é um registro")
        quantidades[moeda] = _finito(p.get("qtd"),
                                     f"quantidade de {moeda}", nome)

    def _tipo(moeda):
        return ("short" if posicoes[moeda].get("tipo") == "short"
                or quantidades[moeda] < 0 else "long")

    # A zero-quantity entry is not a position: it used to count as
    # one (a "short", if so labelled), demand a closing price and
    # turn the whole panel's closing fee into "n/d". Named below,
    # excluded from every count and fee.
    fantasmas = sorted(m for m, q in quantidades.items() if q == 0)
    abertas = [m for m in posicoes if quantidades[m] != 0]
    taxa_fechamento, sem_preco = 0.0, []
    precos_usados, velhos, posteriores, divergencias = {}, [], [], []
    for moeda in abertas:
        # Newest recorded price wins; on a tie the common tape wins
        # (one price for every model at that cycle) and a same-instant
        # disagreement with the model's own row is named, not hidden.
        candidatos = []
        if moeda in da_fita:
            preco, instante = da_fita[moeda]
            candidatos.append((instante, 1, preco, "fita_comum"))
        if moeda in proprios:
            preco, _texto, instante_proprio = proprios[moeda]
            candidatos.append((instante_proprio, 0, preco,
                               "historico_do_modelo"))
        if not candidatos:
            sem_preco.append(moeda)
            continue
        if (len(candidatos) == 2
                and candidatos[0][0] == candidatos[1][0]
                and all(math.isfinite(c[2]) for c in candidatos)
                and abs(candidatos[0][2] - candidatos[1][2]) > 1e-9):
            divergencias.append(
                f"{moeda} (histórico do modelo e fita comum registram "
                f"preços diferentes em {_instante_humano(candidatos[0][0])}; "
                "a taxa usa a fita comum)")
        instante, _prioridade, preco, fonte = max(candidatos)
        preco = _finito(preco, f"preço de fechamento de {moeda}", nome)
        if preco <= 0:
            raise ValueError(
                f"estado absurdo/divergente em {nome}: preço de "
                f"fechamento de {moeda} não é positivo")
        bruto = _finito(abs(quantidades[moeda]) * preco,
                        f"valor de fechamento de {moeda} "
                        "(quantidade x preço)", nome)
        taxa_fechamento += _finito(config.custo_trade(bruto, _tipo(moeda)),
                                   f"taxa de fechamento de {moeda}", nome)
        precos_usados[moeda] = {"preco": preco,
                                "quando": instante.isoformat(),
                                "fonte": fonte}
        if fim is not None and instante < fim:
            velhos.append(
                f"{moeda} de {_instante_humano(instante)} "
                f"({(fim - instante).total_seconds() / 3600:.1f}h antes "
                "do último ciclo)")
        elif fim is not None and instante > fim:
            posteriores.append(
                f"{moeda} de {_instante_humano(instante)}, depois do "
                "último ciclo registrado")
    taxa_fechamento = _finito(taxa_fechamento,
                              "taxa de fechamento total do modelo", nome)

    valores = [_finito_csv(r.get("valor_total_usd"),
                           "valor total registrado na evolução", nome)
               for r in evolucao]
    valor = valores[-1] if valores else caixa
    # A blank accumulated-fees cell is not zero fees, and a negative
    # total is not a fee this simulator can pay (both printed as
    # money before); only a model with no evolution row at all has
    # no recorded figure, and the history check below still applies.
    taxas_pagas = (_finito_csv(ultima.get("taxas_acumuladas_usd"),
                               "taxas acumuladas registradas", nome)
                   if evolucao else 0.0)
    if taxas_pagas < 0:
        raise ValueError(
            f"estado absurdo/divergente em {nome}: taxas acumuladas "
            "negativas na evolução; corrija a evidência, não o painel")
    taxas_historico = 0.0
    for r in historico:
        bruto = r.get("taxas_usd")
        if bruto in (None, "", "0", "0.0"):   # most rows pay no fee
            continue
        if isinstance(bruto, str) and not bruto.strip():
            continue
        taxa = _finito_csv(bruto, "taxa de uma linha do histórico", nome)
        if taxa < 0:
            raise ValueError(
                f"estado absurdo/divergente em {nome}: taxa negativa "
                f"no histórico em {r['quando']}")
        taxas_historico += taxa
    taxas_historico = _finito(taxas_historico,
                              "soma das taxas do histórico", nome)
    # Optional column: legacy evolution files have no caixa_usd, so
    # absent/blank means "not recorded", never a refusal or a zero.
    caixa_evolucao = (_finito_csv(ultima.get("caixa_usd"),
                                  "caixa registrada na evolução", nome)
                      if evolucao and ultima.get("caixa_usd") not in (None, "")
                      else None)
    lacunas = [(b - a).total_seconds() / 3600
               for a, b in zip(tempos, tempos[1:], strict=False)]
    avisos = []
    if abertas and not estado.get("trades") and not taxas_pagas:
        avisos.append(
            "resíduo contábil pré-P0.5 rotulado: posições abertas sem "
            "trade/taxa registrados (a taxa foi descontada da "
            "quantidade, o valor não está inflado; contadores "
            "subestimam — OPERACAO.md). História não reescrita")
    # Per-position legacy label (2026-12-18 hidden-client finding):
    # the zero-counters detector above misses a model that later
    # traded (take_profit held 3 shorts its history never opened).
    # An open position whose coin has no opening row in its direction
    # ("compra" long, "short" short) is named, never rewritten.
    aberturas = {(r.get("moeda"), r.get("acao")) for r in historico}
    sem_abertura = sorted(
        moeda for moeda in abertas
        if (moeda, "short" if _tipo(moeda) == "short"
            else "compra") not in aberturas)
    if sem_abertura and not avisos:
        avisos.append(
            "resíduo legado rotulado: posição aberta sem linha de "
            "abertura no histórico (" + ", ".join(sem_abertura)
            + "); contadores podem subestimar aberturas, história "
            "não reescrita")
    if sem_preco:
        avisos.append("sem preço registrado para fechar: "
                      + ", ".join(sorted(sem_preco)))
    if velhos:
        avisos.append(
            "preço de fechamento mais velho que o último ciclo ("
            + "; ".join(velhos) + "); a taxa de fechamento usa esse "
            "último preço registrado, não um preço de agora")
    if posteriores:
        avisos.append("preço de fechamento posterior ao valor "
                      "registrado (" + "; ".join(posteriores) + ")")
    if divergencias:
        avisos.append("divergência de preço nomeada: "
                      + "; ".join(divergencias))
    if fantasmas:
        avisos.append("posição de quantidade zero registrada ("
                      + ", ".join(fantasmas)
                      + "): não conta como posição nem exige preço de "
                      "fechamento; a carteira deveria tê-la removido")
    # Value and fees come from the evolution, cash and positions from
    # the wallet: if the two cash figures disagree the files are not
    # from the same moment (a panel run mid-persistence, or a torn
    # record), and the row mixes two moments. Named, never adjusted
    # -- the self-assessment already refuses to mix them silently.
    if caixa_evolucao is not None and abs(caixa_evolucao - caixa) > 0.01:
        avisos.append(
            f"caixa da carteira (US$ {caixa:,.2f}) difere da caixa do "
            f"último ciclo da evolução (US$ {caixa_evolucao:,.2f}): os "
            "arquivos não são do mesmo instante (ciclo gravando agora "
            "ou registro rasgado), então valor e caixa desta linha "
            "misturam dois momentos")
    if abs(taxas_historico - taxas_pagas) > 0.01:
        avisos.append(
            f"taxas não reconciliam: as linhas do histórico somam "
            f"US$ {taxas_historico:,.2f} e a evolução registra "
            f"US$ {taxas_pagas:,.2f} acumuladas; os dois números são "
            "mostrados, nenhum foi ajustado para casar com o outro")
    retorno = _finito(100.0 * (valor / config.capital_inicial - 1),
                      "retorno derivado do valor registrado", nome)
    return {
        "modelo": nome,
        "valor_total_usd": _redondo(valor),
        "retorno_pct": _redondo(retorno),
        "caixa_usd": _redondo(caixa),
        "posicoes": len(abertas),
        "shorts_abertos": sum(1 for moeda in abertas
                              if _tipo(moeda) == "short"),
        "trades": _inteiro(estado.get("trades", 0), "trades", nome),
        "ciclos": _inteiro(estado.get("ciclos", 0), "ciclos", nome),
        "taxas_pagas_usd": _redondo(taxas_pagas),
        "taxa_fechamento_usd": (None if sem_preco
                                else _redondo(taxa_fechamento)),
        "precos_fechamento": precos_usados,
        "drawdown_max_pct": _drawdown_max_pct(valores),
        "funding_acumulado_usd": _redondo(_finito(
            estado.get("funding_acumulado_usd", 0.0),
            "funding acumulado", nome), 4),
        "primeiro_ciclo": evolucao[0]["quando"] if evolucao else None,
        "ultimo_ciclo": ultima.get("quando"),
        "maior_lacuna_horas": round(max(lacunas), 2) if lacunas else None,
        "avisos": avisos,
    }


def _coletar(rotulo, funcao):
    try:
        return funcao()
    except Exception as e:  # a missing input is a fact, not a crash
        return {"indisponivel": f"{rotulo}: {type(e).__name__}: {e}"}


def _mesma_janela(p1: dict):
    """The only comparisons the panel may state, same window only.

    P1 is claimed exact only when control and both rulers share the
    collectors' first and last instants; if they drift apart the
    panel says so instead of comparing different windows. The
    candidate window is the P1 collector's own identical-window
    comparison. No general ranking is built: tournament theses have
    no winner before their pre-registered floors, and a league table
    across different birth dates would judge the calendar.
    """
    if "indisponivel" in p1:
        return None
    controle = p1.get("teses", {}).get("controle", {})
    reguas = p1.get("reguas", {})
    tres = {"controle": controle,
            "buy_and_hold": reguas.get("buy_and_hold", {}),
            "dca": reguas.get("dca", {})}
    exata = (all(t.get("primeiro_ciclo") and t.get("ultimo_ciclo")
                 and t.get("retorno_pct") is not None
                 and math.isfinite(t["retorno_pct"]) for t in tres.values())
             and len({t["primeiro_ciclo"] for t in tres.values()}) == 1
             and len({t["ultimo_ciclo"] for t in tres.values()}) == 1)
    amostra = ({"inicio": controle["primeiro_ciclo"],
                "fim": controle["ultimo_ciclo"],
                "retornos_pct": {n: t["retorno_pct"]
                                 for n, t in tres.items()},
                "dias_ao_vivo": controle.get("dias_ao_vivo"),
                "trades_fechados": controle.get("trades_fechados"),
                "aprovado": bool(p1.get("avaliacao_controle", {})
                                 .get("aprovado"))}
               if exata else None)
    cand = p1.get("comparacao_candidato") or {}
    candidato = None
    if cand.get("retorno_candidato_pct") is not None:
        candidato = {
            "inicio": cand.get("primeiro_ciclo"),
            "dias_ao_vivo": cand.get("dias_ao_vivo"),
            "trades_fechados": cand.get("trades_fechados"),
            "piso_atingido": bool(cand.get("piso_atingido")),
            "retornos_pct": {
                "candidato": cand["retorno_candidato_pct"],
                **{n: v for n, v in
                   (cand.get("retornos_mesma_janela_pct") or {}).items()
                   if v is not None and math.isfinite(v)}}}
    return {"p1": amostra,
            "p1_janela_nao_exata": not exata,
            "candidato": candidato,
            "sem_ranking_geral": (
                "sem ranking geral aqui: os modelos nasceram em datas "
                "diferentes e, pelo critério pré-registrado, tese do "
                "torneio não tem vencedora nem perdedora antes do piso; "
                "o julgamento do torneio é tese a tese, desde o "
                "nascimento de cada uma")}



def _coletar_coorte(state_dir: Path, agora) -> dict:
    """The cohort section, fail-safe: never a crash, never a guess.

    Money, verdicts and health come from ``relatorio_coorte.relatorio``
    unchanged; this layer only compacts and refuses non-finite numbers
    by model and field as a second fence (the report already refuses
    ``Infinity`` at the parse and names that wallet beside a standing
    cohort, and ``--json`` with ``allow_nan=False`` must not explode).
    Only evidence the report itself cannot read at all -- a corrupt
    manifest -- becomes a named section problem, while the live panel
    stays whole either way.
    """
    try:
        from simulador.relatorio_coorte import relatorio
        r = relatorio(state_dir)
        if not r["nascida"]:
            return {"nascida": False, "nota": r["nota"]}
        teses = []
        for nome, t in r["teses"].items():   # pre-registration order
            linha = {
                "tese": nome,
                "regua": t["veredito"].startswith("régua"),
                "valor_liquido_usd": _finito(
                    t["valor_liquido_usd"], "valor líquido", nome),
                "retorno_liquido_pct": _finito(
                    t["retorno_liquido_pct"], "retorno líquido", nome),
                "taxas_pagas_usd": _finito(
                    t["taxas_pagas_usd"], "taxas pagas", nome),
                "taxa_fechamento_usd": _finito(
                    t["taxa_fechamento_usd"], "taxa de fechamento", nome),
                "ciclos": _inteiro(t["ciclos"], "ciclos", nome),
                "trades": _inteiro(t["trades"], "trades", nome),
                "fechados": _inteiro(t["fechados"], "fechados", nome),
                "recusas": _inteiro(t["recusas"], "recusas", nome),
                "veredito": str(t["veredito"]),
            }
            for regua in ("buy_and_hold", "dca"):
                valor = t.get(f"vs_{regua}_pp")
                linha[f"vs_{regua}_pp"] = (None if valor is None else
                                           _finito(valor, f"vs {regua}",
                                                   nome))
            teses.append(linha)
        ultimo = r["ultimo_ciclo"]
        idade_h = (round((agora - _quando(ultimo)).total_seconds() / 3600, 2)
                   if ultimo else None)
        return {
            "nascida": True,
            "nascimento": r["nascimento"],
            "idade_dias": _finito(r["idade_dias"], "idade da coorte",
                                  "coorte"),
            "ultimo_ciclo": ultimo,
            "idade_ultimo_ciclo_horas": idade_h,
            "ciclo_atrasado": bool(idade_h is not None and idade_h > 2.5),
            "ciclo_no_futuro": bool(idade_h is not None and idade_h < 0),
            "carteiras": r["carteiras"], "com_ciclos": r["com_ciclos"],
            "capital_total_usd": _finito(r["capital_total_usd"],
                                         "capital total", "coorte"),
            "valor_total_usd": _finito(r["valor_total_usd"],
                                       "valor total", "coorte"),
            "valor_total_liquido_usd": _finito(
                r["valor_total_liquido_usd"], "valor total líquido",
                "coorte"),
            "taxas_pagas_usd": _finito(r["taxas_pagas_usd"],
                                       "taxas pagas", "coorte"),
            "taxa_fechamento_usd": _finito(r["taxa_fechamento_usd"],
                                           "taxa de fechamento", "coorte"),
            "recusas_total": sum(t["recusas"] for t in teses),
            "conta_comparacao_multipla":
                r["comparacao_multipla"]["conta"],
            "saude": {k: list(v) for k, v in r["saude"].items()},
            "teses": teses,
        }
    except Exception as e:  # corrupt cohort: named, live panel intact
        return {"nascida": None,
                "problema": (f"a evidência da coorte não pôde ser lida "
                             f"com segurança ({type(e).__name__}: {e}); "
                             "nenhum número da coorte é mostrado até a "
                             "evidência ser corrigida — o painel do vivo "
                             "acima não depende dela")}

def coletar_painel(state_dir: Path = Path("state"), agora=None) -> dict:
    agora = agora or datetime.now(timezone.utc)
    pastas = [("controle", state_dir)]
    sleeves = state_dir / "sleeves"
    if sleeves.is_dir():
        pastas += [(p.name, p) for p in sorted(sleeves.iterdir())
                   if (p / "estado.json").exists()]
    # The common price tape, read once. A tape that cannot be read
    # (ruler histories disagreeing, malformed rows) is a named fact:
    # models fall back to their own prices with ages labelled.
    fita, fita_erro = [], None
    try:
        from simulador.julgamento_torneio import fita_de_precos
        fita = fita_de_precos(state_dir)
    except Exception as e:
        fita_erro = f"{type(e).__name__}: {e}"
    modelos = [resumir_modelo(n, p, fita=fita) for n, p in pastas]

    from simulador.evidencia_funding import coletar_evidencia_funding
    from simulador.evidencia_p1 import coletar_evidencia_p1
    from simulador.evidencia_p2 import coletar_evidencia_p2
    p1 = _coletar("P1", lambda: coletar_evidencia_p1(state_dir))
    p1_ok = bool(p1.get("avaliacao_controle", {}).get("aprovado"))
    relogios = {
        "p1": p1,
        "p2": _coletar("P2", lambda: coletar_evidencia_p2(
            state_dir / "testnet" / "registro.jsonl", p1_aprovado=p1_ok)),
        "funding": _coletar("funding",
                            lambda: coletar_evidencia_funding(state_dir)),
    }
    ultimos = [m["ultimo_ciclo"] for m in modelos if m["ultimo_ciclo"]]
    # By instant, not by text: "15:00+03:00" sorts after "13:00+00:00"
    # as a string and is an hour earlier in fact.
    ultimo = max(ultimos, key=_quando) if ultimos else None
    lacunas = [m["maior_lacuna_horas"] for m in modelos
               if m["maior_lacuna_horas"] is not None]
    idade_h = (round((agora - _quando(ultimo)).total_seconds() / 3600, 2)
               if ultimo else None)
    fechamento = [m["taxa_fechamento_usd"] for m in modelos]
    return {
        "gerado_em": agora.isoformat(),
        "valor_total_usd": _redondo(_finito(
            sum(m["valor_total_usd"] for m in modelos),
            "valor total de todos os modelos", "painel")),
        "capital_inicial_total_usd": round(
            DEFAULT_CONFIG.capital_inicial * len(modelos), 2),
        "modelos": modelos,
        "taxas_pagas_total_usd": _redondo(_finito(
            sum(m["taxas_pagas_usd"] for m in modelos),
            "taxas pagas de todos os modelos", "painel")),
        "taxa_fechamento_total_usd": (
            None if None in fechamento else _redondo(_finito(
                sum(fechamento),
                "taxa de fechamento de todos os modelos", "painel"))),
        "fita_de_precos": {
            "ciclos": len(fita),
            "ultimo": fita[-1][0].isoformat() if fita else None,
            "erro": fita_erro},
        "mesma_janela": _mesma_janela(p1),
        "coorte_robo": _coletar_coorte(state_dir, agora),
        "relogios": relogios,
        "saude": {
            "ultimo_ciclo": ultimo,
            "idade_ultimo_ciclo_horas": idade_h,
            "ciclo_atrasado": bool(idade_h is not None and idade_h > 2.5),
            # A future last cycle is a broken clock or record, not a
            # fresh one: it used to read "há -26640.0h" and healthy.
            "ciclo_no_futuro": bool(idade_h is not None and idade_h < 0),
            # No model with two cycles = no gap measured, never "0h".
            "maior_lacuna_horas": max(lacunas) if lacunas else None,
        },
        "marca_pnl_short": (MARCA_PNL_SHORT_PROVISORIO if any(
            m["shorts_abertos"] or m["funding_acumulado_usd"]
            for m in modelos) else None),
    }


def _pct(v) -> str:
    if v is None or not math.isfinite(v):
        return "n/d"
    v = _redondo(v)
    return "0.00%" if v == 0 else f"{v:+.2f}%"


def _usd(v) -> str:
    return ("n/d" if v is None or not math.isfinite(v)
            else f"US$ {_redondo(v):,.2f}")


def _aprovado(sim) -> str:
    return "aprovado" if sim else "ainda não aprovado"


def _linhas_mesma_janela(p: dict) -> list:
    janela = p.get("mesma_janela")
    if not janela:
        return []
    linhas = ["", "Quem está na frente, na mesma janela (diagnóstico, "
                  "sem veredito antes dos pisos):"]
    amostra = janela.get("p1")
    if amostra:
        r = amostra["retornos_pct"]
        linhas.append(
            f"- Amostra P1, de {_instante_humano(amostra['inicio'])} a "
            f"{_instante_humano(amostra['fim'])}: controle "
            f"{_pct(r['controle'])}, buy-and-hold "
            f"{_pct(r['buy_and_hold'])}, DCA {_pct(r['dca'])} "
            f"({amostra['dias_ao_vivo']}/30 dias, "
            f"{amostra['trades_fechados']}/30 trades fechados; "
            f"{_aprovado(amostra['aprovado'])})")
    elif janela.get("p1_janela_nao_exata"):
        linhas.append(
            "- Amostra P1: controle e réguas não compartilham exatamente "
            "o primeiro e o último ciclo registrados, então nenhuma "
            "comparação de mesma janela é afirmada aqui")
    cand = janela.get("candidato")
    if cand:
        r = cand["retornos_pct"]
        nomes = {"buy_and_hold": "buy-and-hold", "dca": "DCA"}
        outros = ", ".join(
            f"{nomes.get(nome, nome)} {_pct(v)}"
            for nome, v in r.items() if nome != "candidato")
        linhas.append(
            f"- Janela do candidato regime-exit, desde "
            f"{_instante_humano(cand['inicio'])}: candidato "
            f"{_pct(r['candidato'])}"
            + (f"; {outros}" if outros else "")
            + f" ({cand['dias_ao_vivo']} dias, "
              f"{cand['trades_fechados']} trades fechados; "
            + ("piso atingido" if cand["piso_atingido"] else
               "piso ainda não atingido, sem veredito antes de "
               "≥30 dias e ≥30 fechados") + ")")
    linhas.append(f"- {janela['sem_ranking_geral']}.")
    return linhas



def _linhas_coorte(p: dict) -> list:
    c = p.get("coorte_robo")
    if c is None:            # a panel dict built before this section
        return []
    ponteiro = ("Relatório completo da coorte (fidelidade da execução, "
                "drawdown, recusas por etapa e a comparação com a viva "
                "com o aviso de que ela não é contrafactual limpo): "
                "PYTHONPATH=src python -m simulador.relatorio_coorte")
    l = ["", "Coorte do robô simulado (amostra nova e separada ao lado "
             "da P1 — não é P1 nem P2, só leitura):"]
    if c["nascida"] is None:
        return l + [f"⚠️ {c['problema']}.", ponteiro]
    if not c["nascida"]:
        return l + [f"Ainda não nasceu: {c['nota']}", ponteiro]
    l.append(
        f"VALOR TOTAL DA COORTE (fictício): {_usd(c['valor_total_usd'])} "
        f"de {_usd(c['capital_total_usd'])} em {c['carteiras']} carteiras "
        f"({c['com_ciclos']} com ciclos) | líquido se fechasse tudo "
        f"agora {_usd(c['valor_total_liquido_usd'])} | taxas pagas "
        f"{_usd(c['taxas_pagas_usd'])} + fechamento estimado "
        f"{_usd(c['taxa_fechamento_usd'])}")
    l.append(
        f"Nascimento {_instante_humano(c['nascimento'])} | idade "
        f"{c['idade_dias']} dias | último ciclo "
        f"{_instante_humano(c['ultimo_ciclo'])}"
        + ("  ⚠️ CICLO DA COORTE ATRASADO (>2,5h)"
           if c["ciclo_atrasado"] else "")
        + ("  ⚠️ CICLO DA COORTE NO FUTURO (relógio ou registro quebrado)"
           if c.get("ciclo_no_futuro") else "")
        + f" | recusas registradas {c['recusas_total']}")
    l.append("Todas juntas, na ordem do pré-registro (não é ranking, "
             "não sugere promoção). " + c["conta_comparacao_multipla"])
    for t in c["teses"]:
        vs = ""
        if not t["regua"] and t["vs_buy_and_hold_pp"] is not None:
            vs = f" | vs buy-and-hold {t['vs_buy_and_hold_pp']:+.2f} pp"
            if t["vs_dca_pp"] is not None:
                vs += f" | vs DCA {t['vs_dca_pp']:+.2f} pp"
        l.append(
            f"- {t['tese']}{' (régua)' if t['regua'] else ''}: líquido "
            f"{_usd(t['valor_liquido_usd'])} "
            f"({_pct(t['retorno_liquido_pct'])}){vs} | taxas "
            f"{_usd(t['taxas_pagas_usd'])} + fechar "
            f"{_usd(t['taxa_fechamento_usd'])} | trades {t['trades']}, "
            f"fechados {t['fechados']}, recusas {t['recusas']} — "
            f"{t['veredito']}")
    saude = c["saude"]
    problemas = []
    if saude.get("sem_ciclos"):
        problemas.append("sem nenhum ciclo: "
                         + ", ".join(saude["sem_ciclos"]))
    if saude.get("atrasadas"):
        problemas.append("atrás do último ciclo: "
                         + ", ".join(saude["atrasadas"]))
    if saude.get("replay_divergente"):
        problemas.append("⚠️ replay divergente do registro: "
                         + ", ".join(saude["replay_divergente"]))
    if saude.get("criterios_diferentes_do_codigo"):
        # Same warning the cohort report and the self-assessment name;
        # dropping it here let the panel call the health clean while
        # the frozen manifest criteria and today's code disagreed.
        problemas.append(
            "⚠️ critérios diferentes do código: "
            + ", ".join(saude["criterios_diferentes_do_codigo"])
            + " (valem os critérios congelados do manifesto)")
    # Named per wallet by the report (unreadable tape, duplicated or
    # out-of-order line, truncated final line, internal gap): one bad
    # wallet is a health fact beside a standing cohort, never the
    # whole section down and never silence.
    problemas += [f"⚠️ {p}" for p in saude.get("problemas", [])]
    l.append("Saúde da coorte: " + ("; ".join(problemas) if problemas else
             "todas as carteiras no mesmo ciclo e replay conferindo") + ".")
    l.append(ponteiro)
    return l

def formatar(p: dict) -> str:
    l = [f"VALOR TOTAL (fictício): {_usd(p['valor_total_usd'])} "
         f"de {_usd(p['capital_inicial_total_usd'])} iniciais "
         f"({len(p['modelos'])} modelos) | taxas pagas "
         f"{_usd(p['taxas_pagas_total_usd'])} + fechamento estimado "
         f"{_usd(p['taxa_fechamento_total_usd'])}"]
    l += _linhas_mesma_janela(p)
    if (p.get("fita_de_precos") or {}).get("erro"):
        l.append(f"⚠️ fita comum de preços indisponível "
                 f"({p['fita_de_precos']['erro']}); taxas de fechamento "
                 "usam o histórico de cada modelo, idades rotuladas")
    l += ["",
         "Modelos (começaram em datas diferentes — retornos desta "
         "tabela NÃO são comparáveis entre si; as comparações válidas "
         "são as de mesma janela, acima):",
         f"{'modelo':<34}{'valor':>11}{'ret.%':>8}{'caixa':>11}"
         f"{'pos':>5}{'trades':>7}{'taxas':>9}{'fechar':>9}"
         f"{'DD%':>7}{'funding':>10}"]
    for m in p["modelos"]:
        fechar = ("n/d" if m["taxa_fechamento_usd"] is None
                  else f"{m['taxa_fechamento_usd']:.2f}")
        l.append(f"{m['modelo']:<34}{m['valor_total_usd']:>11,.2f}"
                 f"{m['retorno_pct']:>8.2f}{m['caixa_usd']:>11,.2f}"
                 f"{m['posicoes']:>5}{m['trades']:>7}"
                 f"{m['taxas_pagas_usd']:>9.2f}{fechar:>9}"
                 f"{('n/d' if m['drawdown_max_pct'] is None else format(m['drawdown_max_pct'], '.2f')):>7}"
                 f"{m['funding_acumulado_usd']:>10.4f}"
                 + (f"  ({m['shorts_abertos']} short)"
                    if m["shorts_abertos"] else ""))
    if any(m["shorts_abertos"] for m in p["modelos"]):
        l.append("Caixa acima do capital inicial num modelo com short "
                 "não é lucro: inclui o dinheiro da venda a descoberto, "
                 "que ainda deve a recompra.")
    for m in p["modelos"]:
        for a in m["avisos"]:
            l.append(f"⚠️ {m['modelo']}: {a}")

    r = p["relogios"]
    l += ["", "Relógios do portão (tempo de mercado — código não acelera):"]
    p1 = r["p1"]
    if "indisponivel" in p1:
        l.append(f"- P1 indisponível ({p1['indisponivel']})")
    else:
        c = p1["teses"]["controle"]
        reg = p1.get("reguas", {})
        l.append(
            f"- P1 controle: {c['dias_ao_vivo']}/30 dias vivos, "
            f"{c['trades_fechados']}/30 trades fechados; amostra "
            f"{_pct(c.get('retorno_pct'))} vs buy-and-hold "
            f"{_pct(reg.get('buy_and_hold', {}).get('retorno_pct'))}"
            f" / DCA {_pct(reg.get('dca', {}).get('retorno_pct'))}; "
            f"{_aprovado(p1['avaliacao_controle']['aprovado'])}")
        for b in p1["avaliacao_controle"].get("bloqueios", []):
            l.append(f"    bloqueio: {b}")
        cand = p1.get("comparacao_candidato") or {}
        if cand:
            l.append(f"- Candidato regime-exit: {cand.get('dias_ao_vivo')} "
                     f"dias, {cand.get('trades_fechados')} trades fechados; "
                     + ("piso atingido" if cand.get("piso_atingido") else
                        "piso ainda não atingido")
                     + " (sem veredito antes de ≥30 dias e ≥30 fechados)")
    f = r["funding"]
    if "indisponivel" in f:
        l.append(f"- Funding indisponível ({f['indisponivel']})")
    else:
        elegivel = (f"elegível em {_instante_humano(f['elegivel_em'])} "
                    "se todo ciclo ficar coberto"
                    if f.get("elegivel_em") else
                    "sem data de elegibilidade ainda")
        l.append(f"- Funding (relógio vivo): {f['dias_consecutivos']}/7 "
                 f"dias cobertos ({f['sequencia_horas']}h, "
                 f"{f['ciclos_na_sequencia']} ciclos); {elegivel}; "
                 "completar não liga shorts sozinho")
    p2 = r["p2"]
    l.append(f"- P2 indisponível ({p2['indisponivel']})"
             if "indisponivel" in p2 else
             f"- P2 testnet: {p2['evidencias']['dias_testnet']}/14 dias; "
             f"{p2.get('nota', '')}; {_aprovado(p2['avaliacao']['aprovado'])}")

    l += _linhas_coorte(p)

    s = p["saude"]
    idade = ("idade desconhecida" if s["idade_ultimo_ciclo_horas"] is None
             else f"há {s['idade_ultimo_ciclo_horas']}h")
    lacuna = ("sem lacuna medida" if s["maior_lacuna_horas"] is None
              else f"maior lacuna histórica {s['maior_lacuna_horas']}h")
    l += ["", f"Saúde: último ciclo {_instante_humano(s['ultimo_ciclo'])} "
              f"({idade}), {lacuna}"
              + ("  ⚠️ CICLO ATRASADO (>2,5h)" if s["ciclo_atrasado"] else "")
              + ("  ⚠️ ÚLTIMO CICLO NO FUTURO (relógio ou registro "
                 "quebrado; não é ciclo fresco)"
                 if s.get("ciclo_no_futuro") else "")]
    if p["marca_pnl_short"]:
        l.append(f"⚠️ P&L de short parcialmente medido: "
                 f"{p['marca_pnl_short']}")
    l.append("Dinheiro fictício apenas. Não é previsão nem promessa de lucro.")
    return "\n".join(l)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description="Painel único do simulador (só leitura)")
    ap.add_argument("--state", default="state")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--version", action="version",
                    version=f"crypto-trading-robot-simulator {__version__}")
    args = ap.parse_args(argv)
    try:
        p = coletar_painel(Path(args.state))
        saida = (json.dumps(p, indent=2, ensure_ascii=False, default=str,
                            allow_nan=False)
                 if args.json else formatar(p))
    except ValueError as e:  # absurd evidence: named refusal, no traceback
        raise SystemExit(f"Painel recusado: {e}") from None
    print(saida)


if __name__ == "__main__":
    main()
