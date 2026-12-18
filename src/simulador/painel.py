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

Paper trading only. Nothing here is a forecast or a promise of profit.
"""
import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from simulador.config import DEFAULT_CONFIG
from simulador.portao import MARCA_PNL_SHORT_PROVISORIO

_ACOES_SEM_PRECO_ATUAL = ("funding", "funding_correcao")


def _ler_csv(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    with caminho.open(newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("quando")]


def _quando(texto: str) -> datetime:
    quando = datetime.fromisoformat(texto)
    # The committed record is UTC; a naive stamp is read as UTC so
    # price instants can always be compared with cycle instants.
    return quando if quando.tzinfo else quando.replace(tzinfo=timezone.utc)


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

    Zero/negative rows are the tournament's empty "parado" shape and
    carry no price. A non-finite price IS kept, so validation can
    refuse it by name when a position would use it, instead of
    silently falling back to an older price.
    """
    precos = {}
    for r in historico:
        if r.get("acao") in _ACOES_SEM_PRECO_ATUAL or not r.get("moeda"):
            continue
        try:
            preco = float(r.get("preco") or 0)
        except ValueError:
            continue
        if preco > 0 or not math.isfinite(preco):
            precos[r["moeda"]] = (preco, r["quando"])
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


def _drawdown_max_pct(valores: list[float]) -> float:
    pico, pior = None, 0.0
    for v in valores:
        pico = v if pico is None else max(pico, v)
        if pico:
            pior = max(pior, 100.0 * (pico - v) / pico)
    return round(pior, 2)


def resumir_modelo(nome: str, pasta: Path, config=DEFAULT_CONFIG,
                   fita=None) -> dict:
    estado = json.loads((pasta / "estado.json").read_text(encoding="utf-8"))
    evolucao = _ler_csv(pasta / "evolucao.csv")
    historico = _ler_csv(pasta / "historico.csv")
    posicoes = estado.get("posicoes", {})
    if not isinstance(posicoes, dict):
        raise ValueError(f"estado absurdo/divergente em {nome}: "
                         "posições não são um mapa de moedas")
    ultima = evolucao[-1] if evolucao else {}
    fim = _quando(ultima["quando"]) if ultima else None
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

    taxa_fechamento, sem_preco = 0.0, []
    precos_usados, velhos, posteriores, divergencias = {}, [], [], []
    for moeda in posicoes:
        # Newest recorded price wins; on a tie the common tape wins
        # (one price for every model at that cycle) and a same-instant
        # disagreement with the model's own row is named, not hidden.
        candidatos = []
        if moeda in da_fita:
            preco, instante = da_fita[moeda]
            candidatos.append((instante, 1, preco, "fita_comum"))
        if moeda in proprios:
            preco, texto = proprios[moeda]
            candidatos.append((_quando(texto), 0, preco,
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
    taxas_pagas = _finito_csv(ultima.get("taxas_acumuladas_usd") or 0.0,
                              "taxas acumuladas registradas", nome)
    tempos = [_quando(r["quando"]) for r in evolucao]
    lacunas = [(b - a).total_seconds() / 3600
               for a, b in zip(tempos, tempos[1:])]
    avisos = []
    if posicoes and not estado.get("trades") and not taxas_pagas:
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
        moeda for moeda in posicoes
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
    retorno = _finito(100.0 * (valor / config.capital_inicial - 1),
                      "retorno derivado do valor registrado", nome)
    return {
        "modelo": nome,
        "valor_total_usd": _redondo(valor),
        "retorno_pct": _redondo(retorno),
        "caixa_usd": _redondo(caixa),
        "posicoes": len(posicoes),
        "shorts_abertos": sum(1 for moeda in posicoes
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
    ultimo = max(ultimos) if ultimos else None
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
        "relogios": relogios,
        "saude": {
            "ultimo_ciclo": ultimo,
            "idade_ultimo_ciclo_horas": idade_h,
            "ciclo_atrasado": bool(idade_h is not None and idade_h > 2.5),
            "maior_lacuna_horas": max(
                (m["maior_lacuna_horas"] or 0 for m in modelos), default=None),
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
                 f"{m['drawdown_max_pct']:>7.2f}"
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

    s = p["saude"]
    idade = ("idade desconhecida" if s["idade_ultimo_ciclo_horas"] is None
             else f"há {s['idade_ultimo_ciclo_horas']}h")
    lacuna = ("sem lacuna medida" if s["maior_lacuna_horas"] is None
              else f"maior lacuna histórica {s['maior_lacuna_horas']}h")
    l += ["", f"Saúde: último ciclo {_instante_humano(s['ultimo_ciclo'])} "
              f"({idade}), {lacuna}"
              + ("  ⚠️ CICLO ATRASADO (>2,5h)" if s["ciclo_atrasado"] else "")]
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
