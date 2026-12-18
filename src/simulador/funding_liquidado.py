"""Settled-funding ledger and honest backfill (gate P0.3, PORTAO.md).

Why this exists (diagnosis, 2026-12-17): the funding-evidence
collector showed "0 of the 7 complete days required" not because
the OKX proxy had failed — it had applied a rate in 18 consecutive
hourly cycles since 2026-12-16T21:00Z, i.e. under 24h, so 0 whole
days was arithmetically correct — but the measurement had three
structural defects that could keep it at 0 forever or overstate it:

1. Deadlock: a cycle only counted if an applied funding row
   existed, and funding rows are only written for OPEN shorts,
   while new shorts are suspended until verification. If the last
   open short closed before day 7, no cycle could ever count
   again. Fix: `registrar_observacoes` records the rate fetched
   for every shortable coin every cycle, short or no short.
2. Leak: a cycle counted as covered with at least one applied
   row, and "not calculated" was only recorded when NO coin had a
   rate — a cycle missing one short's rate still counted. Fix:
   per-coin "not calculated" rows (main.py) and, once observations
   exist, coverage requires all four shortable coins.
3. No settled record: the hourly accrual uses the current-period
   indicative rate and nothing kept the rates that actually
   SETTLED, so the unmeasured period before 2026-12-16 could
   never be re-measured. Fix: this ledger.

Sources, probed live 2026-12-17 (numbers in PORTAO.md):
- Binance official archive (data.binance.vision, monthly
  fundingRate zips): the real Binance settled rates, but monthly
  only — November appeared on 2026-12-01, December was 404 on
  2026-12-17. It can audit the proxy after the fact; it cannot
  fund a live cycle or cover the current month.
- OKX public funding-rate-history: settled (realized) rates,
  8h, all four shortable coins, reachable from the cloud runner
  (the same host the hourly proxy already uses). A PROXY for the
  Binance rate, labelled as such in every row, never the Binance
  rate itself. Bybit answered 403 (country block); Hyperliquid
  settles hourly under a different mechanism.

Backfill is real settled data imported later — every row carries
its settlement timestamp, source, and when it was collected. It
proves data coverage and lets the unmeasured period be
re-measured; it does NOT prove the source was applied live for
7 days, and nothing here flips `funding_verificado`, reopens
shorts, or shortens the pre-registered gate. Paper only.
"""
from __future__ import annotations

import csv
import io
import math
import re
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from simulador.config import Config
from simulador.data import SIMBOLOS_BINANCE, SIMBOLOS_OKX

MOEDAS = tuple(Config().short_moedas)
CAMPOS_LIQUIDADO = ["liquidacao_em", "moeda", "simbolo", "taxa_8h",
                    "intervalo_horas", "fonte", "tipo", "coletado_em",
                    "coleta"]
CAMPOS_OBSERVACAO = ["quando", "moeda", "taxa_8h", "fonte", "status"]
# Plausible-range guard: venue caps for these coins are well under
# 1% per 8h; 2.5% refuses garbage without refusing a real extreme.
TAXA_MAX_ABS = 0.025
# Third-party size ceilings (2026-12-18, SPEED.md). The real monthly
# archive is ~93 settlement rows, a few KB zipped; the real history
# answer is the 100 rows requested. Measured before this: a 292 KB
# zip expanding to ~300 MB was decompressed and decoded whole
# (1.7 GB RSS on a shared VM) before the CSV field limit happened
# to stop it. Ceilings refuse explicitly, never truncate: a source
# answering orders of magnitude beyond its own shape is not data.
MAX_ZIP_BYTES = 8 * 1024 * 1024
MAX_ZIP_DESCOMPRIMIDO_BYTES = 32 * 1024 * 1024
MAX_LINHAS_HISTORICO_API = 10_000
HORAS_LIQUIDACAO = (0, 8, 16)


def _validar_liquidacao(quando: datetime, taxa: float,
                        agora: datetime) -> None:
    if quando.tzinfo is None:
        raise ValueError(f"settlement without timezone: {quando!r}")
    q = quando.astimezone(timezone.utc)
    if (q.hour, q.minute, q.second) not in [(h, 0, 0)
                                            for h in HORAS_LIQUIDACAO]:
        raise ValueError(f"settlement off the 8h grid: {q.isoformat()}")
    if q > agora + timedelta(minutes=5):
        raise ValueError(f"settlement in the future: {q.isoformat()}")
    if not (-TAXA_MAX_ABS <= taxa <= TAXA_MAX_ABS):
        raise ValueError(f"implausible funding rate: {taxa!r}")


def ler_liquidado(caminho: str | Path) -> list[dict]:
    caminho = Path(caminho)
    if not caminho.exists():
        return []
    with caminho.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _gravar_liquidado(caminho: Path, linhas: list[dict]) -> None:
    linhas = sorted(linhas, key=lambda r: (r["liquidacao_em"],
                                           r["fonte"], r["moeda"]))
    caminho.parent.mkdir(parents=True, exist_ok=True)
    # Atomic (2026-12-18): this rewrites the WHOLE ledger every
    # merge; a plain "w" truncated it first, so a crash mid-write
    # destroyed every settled rate already collected.
    from simulador.estado_atomico import escrever_texto_atomico
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CAMPOS_LIQUIDADO)
    w.writeheader()
    w.writerows({c: r.get(c, "") for c in CAMPOS_LIQUIDADO}
                for r in linhas)
    escrever_texto_atomico(caminho, buf.getvalue())


def mesclar_liquidado(caminho: str | Path, novas: list[dict]) -> dict:
    """Idempotent merge keyed by (source, coin, settlement).

    An existing row is never overwritten: if a source later reports
    a different rate for the same settlement that is a conflict to
    surface, not history to rewrite silently."""
    caminho = Path(caminho)
    linhas = ler_liquidado(caminho)
    indice = {(r["fonte"], r["moeda"], r["liquidacao_em"]): r
              for r in linhas}
    inseridas = conflitos = 0
    for r in novas:
        chave = (r["fonte"], r["moeda"], r["liquidacao_em"])
        if chave in indice:
            if abs(float(indice[chave]["taxa_8h"])
                   - float(r["taxa_8h"])) > 1e-12:
                conflitos += 1
            continue
        indice[chave] = r
        linhas.append(r)
        inseridas += 1
    if inseridas:
        _gravar_liquidado(caminho, linhas)
    return {"inseridas": inseridas, "conflitos": conflitos,
            "total": len(linhas)}


def _linha(quando, moeda, simbolo, taxa, fonte, tipo, agora, coleta):
    _validar_liquidacao(quando, taxa, agora)
    return {"liquidacao_em": quando.astimezone(timezone.utc).isoformat(),
            "moeda": moeda, "simbolo": simbolo,
            "taxa_8h": repr(float(taxa)), "intervalo_horas": "8",
            "fonte": fonte, "tipo": tipo,
            "coletado_em": agora.astimezone(timezone.utc).isoformat(),
            "coleta": coleta}


def buscar_okx_liquidado(agora: datetime, coleta: str = "ciclo",
                         limite: int = 100, get=None) -> list[dict]:
    """Settled OKX rates (realizedRate) for the four shortable coins."""
    if get is None:
        import requests
        get = requests.get
    linhas = []
    for moeda in MOEDAS:
        simbolo = SIMBOLOS_OKX[moeda]
        resp = get("https://www.okx.com/api/v5/public/"
                   "funding-rate-history",
                   params={"instId": simbolo, "limit": limite},
                   timeout=15)
        if resp.status_code != 200:
            raise RuntimeError(f"OKX history {simbolo}: "
                               f"HTTP {resp.status_code}")
        brutas = resp.json().get("data") or []
        if len(brutas) > MAX_LINHAS_HISTORICO_API:
            raise ValueError(
                f"OKX history {simbolo}: {len(brutas)} rows for a "
                f"limit={limite} request, above the declared ceiling "
                f"({MAX_LINHAS_HISTORICO_API}); refusing whole")
        for d in brutas:
            if d.get("instId") != simbolo:
                raise ValueError(f"OKX row for wrong instrument: {d!r}")
            quando = datetime.fromtimestamp(
                int(d["fundingTime"]) / 1000, timezone.utc)
            linhas.append(_linha(quando, moeda, simbolo,
                                 float(d["realizedRate"]), "okx",
                                 "proxy", agora, coleta))
    return linhas


def buscar_binance_oficial_mes(ano: int, mes: int, agora: datetime,
                               coleta: str = "ciclo",
                               get=None) -> list[dict]:
    """One month of the official Binance archive; [] if unpublished.

    Monthly only: the current month 404s until the next month
    starts, which is exactly why this source audits the proxy
    instead of replacing it live. calc_time carries a few ms of
    jitter in the archive; it is snapped to the 8h grid only when
    within a minute of it, otherwise validation refuses it."""
    if get is None:
        import requests
        get = requests.get
    linhas = []
    for moeda in MOEDAS:
        simbolo = SIMBOLOS_BINANCE[moeda]
        nome = f"{simbolo}-fundingRate-{ano:04d}-{mes:02d}"
        resp = get("https://data.binance.vision/data/futures/um/"
                   f"monthly/fundingRate/{simbolo}/{nome}.zip",
                   timeout=20)
        if resp.status_code == 404:
            continue
        if resp.status_code != 200:
            raise RuntimeError(f"Binance archive {nome}: "
                               f"HTTP {resp.status_code}")
        if len(resp.content) > MAX_ZIP_BYTES:
            raise ValueError(
                f"Binance archive {nome}: {len(resp.content)} bytes "
                f"zipped, above the declared ceiling ({MAX_ZIP_BYTES}); "
                f"a month of settlements is a few KB -- refusing whole")
        z = zipfile.ZipFile(io.BytesIO(resp.content))
        info = z.infolist()[0]
        if info.file_size > MAX_ZIP_DESCOMPRIMIDO_BYTES:
            raise ValueError(
                f"Binance archive {nome}: declares {info.file_size} "
                f"bytes decompressed, above the ceiling "
                f"({MAX_ZIP_DESCOMPRIMIDO_BYTES}); refusing before "
                f"decompressing")
        # The declared size can lie, so the read itself is bounded
        # too: one byte past the ceiling is a refusal, not a cut.
        with z.open(info) as _f:
            bruto = _f.read(MAX_ZIP_DESCOMPRIMIDO_BYTES + 1)
        if len(bruto) > MAX_ZIP_DESCOMPRIMIDO_BYTES:
            raise ValueError(
                f"Binance archive {nome}: decompressed past the "
                f"ceiling ({MAX_ZIP_DESCOMPRIMIDO_BYTES} bytes) "
                f"despite its declared size; refusing whole")
        texto = bruto.decode("utf-8")
        for d in csv.DictReader(io.StringIO(texto)):
            if int(d["funding_interval_hours"]) != 8:
                raise ValueError(f"unexpected funding interval: {d!r}")
            ms = int(d["calc_time"])
            grade = round(ms / 28_800_000) * 28_800_000
            if abs(ms - grade) > 60_000:
                raise ValueError(f"calc_time off grid: {d!r}")
            quando = datetime.fromtimestamp(grade / 1000, timezone.utc)
            linhas.append(_linha(quando, moeda, simbolo,
                                 float(d["last_funding_rate"]),
                                 "binance_vision", "oficial", agora,
                                 coleta))
    return linhas


def coletar_liquidado(caminho: str | Path, agora: datetime,
                      coleta: str = "ciclo", get=None) -> dict:
    """One collection pass; a failing source never fails the cycle.

    OKX settled history every pass (100 settlements ≈ 33 days, so
    a missed cycle self-heals); the official Binance month before
    `agora` only when the ledger does not already hold it."""
    resumo = {"erros": []}
    try:
        resumo["okx"] = mesclar_liquidado(
            caminho, buscar_okx_liquidado(agora, coleta, get=get))
    except Exception as e:  # network/source failure: recorded, not fatal
        resumo["erros"].append(f"okx: {e}")
    ano, mes = ((agora.year - 1, 12) if agora.month == 1
                else (agora.year, agora.month - 1))
    prefixo = f"{ano:04d}-{mes:02d}-"
    try:
        # This read sat outside both guards (2026-12-18 seams): a
        # ledger with a wrong header or torn bytes killed the whole
        # cycle before any wallet, under a docstring promising a
        # failing source never does. Corrupt ledger, named error,
        # no collection this cycle -- the wallets still run.
        ja_tem = {r.get("moeda") for r in ler_liquidado(caminho)
                  if r.get("fonte") == "binance_vision"
                  and (r.get("liquidacao_em") or "").startswith(prefixo)}
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        resumo["erros"].append(f"ledger unreadable ({type(e).__name__}: "
                               f"{e}); nothing collected over it")
        return resumo
    if ja_tem != set(MOEDAS):
        try:
            resumo["binance_vision"] = mesclar_liquidado(
                caminho, buscar_binance_oficial_mes(
                    ano, mes, agora, coleta, get=get))
        except Exception as e:
            resumo["erros"].append(f"binance_vision: {e}")
    return resumo


def dias_completos(linhas: list[dict], fonte: str) -> dict:
    """Complete UTC days of settled data: all 4 coins x 3 settlements.

    A day missing one settlement of one coin is not complete; the
    streak is consecutive complete days ending at the latest one.
    This measures DATA coverage — never live verification."""
    por_dia: dict[str, set] = {}
    for r in linhas:
        if r.get("fonte") != fonte:
            continue
        try:
            q = datetime.fromisoformat(r["liquidacao_em"])
        except (KeyError, TypeError, ValueError):
            continue    # a corrupt row covers nothing, crashes no judge
        por_dia.setdefault(q.date().isoformat(), set()).add(
            (r.get("moeda"), q.hour))
    esperado = {(m, h) for m in MOEDAS for h in HORAS_LIQUIDACAO}
    completos = sorted(d for d, v in por_dia.items() if v >= esperado)
    sequencia = 0
    if completos:
        dia = datetime.fromisoformat(completos[-1]).date()
        conjunto = set(completos)
        while dia.isoformat() in conjunto:
            sequencia += 1
            dia -= timedelta(days=1)
    return {"dias_completos_total": len(completos),
            "dias_completos_consecutivos": sequencia,
            "ultimo_dia_completo": completos[-1] if completos else None}


def registrar_observacoes(caminho: str | Path, quando: str,
                          rates: dict, fontes: dict | None) -> None:
    """Every cycle, every shortable coin, short or no short.

    This is what breaks the deadlock: the source is exercised and
    recorded even when no short is open, so verification can
    complete after the last short closes. A missing rate is
    recorded as unavailable, never skipped."""
    caminho = Path(caminho)
    # A cycle every wallet refuses observes nothing twice
    # (fitas_idempotentes.py): a retry mints a fresh instant, so the
    # exact-row check below never saw it. Any wallet behind records
    # its own instant -- evidence covers a cycle by that exact
    # instant, so suppressing it would break the funding clock.
    from simulador.fitas_idempotentes import (ciclo_ja_observado,
                                              linhas_cauda_csv)
    duplicado = ciclo_ja_observado(caminho, quando, instante_exato=False)
    if duplicado:
        print(f"Funding observations skipped: {duplicado}")
        return
    existentes = {(r["quando"], r["moeda"])
                  for r in linhas_cauda_csv(caminho)
                  if r.get("quando") and r.get("moeda")}
    caminho.parent.mkdir(parents=True, exist_ok=True)
    # A 0-byte file (created, then killed) is as new as no file:
    # without this the first data row became the header and every
    # later read silently lost the observations (2026-12-18).
    novo = not caminho.exists() or caminho.stat().st_size == 0
    with caminho.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_OBSERVACAO)
        if novo:
            w.writeheader()
        for moeda in MOEDAS:
            if (quando, moeda) in existentes:
                continue
            taxa = (rates or {}).get(moeda)
            w.writerow({
                "quando": quando, "moeda": moeda,
                "taxa_8h": "" if taxa is None else repr(float(taxa)),
                "fonte": (fontes or {}).get(moeda, ""),
                "status": "ok" if taxa is not None else "indisponivel"})


# ------------------------------------------------------------------
# Re-measurement of the period charged as zero (before the first
# hourly accrual). Settled OKX proxy rate x position value, one
# auditable correction row per settlement, idempotent through the
# wallet's own history. What cannot be reconstructed is skipped
# and counted, never guessed.
# ------------------------------------------------------------------

def _quando(texto: str) -> datetime:
    q = datetime.fromisoformat(texto)
    if q.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {texto!r}")
    return q


def _quando_ok(texto) -> datetime | None:
    try:
        return _quando(texto)
    except (TypeError, ValueError):
        return None


def _numero(bruto) -> float | None:
    if isinstance(bruto, bool):
        return None
    try:
        valor = float(bruto)
    except (TypeError, ValueError, OverflowError):
        return None
    return valor if math.isfinite(valor) else None


def calcular_correcoes(historico: list[dict], posicoes: dict,
                       liquidado: list[dict], agora: str) -> tuple[list[dict], dict]:
    """Correction decisions for settlements charged as zero.

    A settlement qualifies only when: it is an OKX settled proxy
    row strictly before the wallet's first applied hourly funding
    (later settlements are already accrued hourly — correcting
    them too would double-count); a funding row in the cycle just
    before it proves the short was open; a recorded price for the
    coin exists within 2h before it (the notional basis, named in
    the row — the venue's exact mark price is not in our record);
    and the quantity is known (current position, or the recorded
    short opening). Positive rate: the short receives."""
    # Corrupt rows are skipped and counted, never raised and never
    # paid (2026-12-18 seams): the collector caps a settled rate at
    # TAXA_MAX_ABS, but this money consumer never re-asked, so a
    # corrupt ledger row at 500%/8h corrected US$ 4,000 into cash on
    # an US$ 800 short, NaN/infinity poisoned it, and one torn
    # history row crashed every wallet's correction forever. Valid
    # rows compute exactly what they computed before.
    resumo = {"correcoes": 0, "total_usd": 0.0, "sem_qtd": 0,
              "sem_preco": 0, "corrompidas": 0}
    aplicadas = []
    for r in historico:
        if (r.get("acao") == "funding"
                and "source:" in (r.get("motivo") or "")):
            if (q := _quando_ok(r.get("quando"))) is None:
                resumo["corrompidas"] += 1
            else:
                aplicadas.append(q)
    if not aplicadas:
        return [], resumo
    corte = min(aplicadas)
    ja = set()
    for r in historico:
        if r.get("acao") == "funding_correcao":
            # motivo carries "settlement <ISO>;" — the idempotency key
            m = re.search(r"settlement ([0-9T:+-]+);",
                          r.get("motivo") or "")
            if m:
                ja.add((r.get("moeda"), m.group(1)))
    funding_por_moeda: dict[str, list[datetime]] = {}
    fechamentos: dict[str, list[datetime]] = {}
    precos: dict[str, list[tuple[datetime, float]]] = {}
    aberturas: dict[str, list[dict]] = {}
    for r in historico:
        moeda = r.get("moeda") or ""
        if moeda not in MOEDAS:
            continue
        q = _quando_ok(r.get("quando"))
        if q is None:
            resumo["corrompidas"] += 1
            continue
        if r.get("acao") == "funding":
            funding_por_moeda.setdefault(moeda, []).append(q)
        if (r.get("acao") == "venda"
                and "short" in (r.get("motivo") or "")):
            fechamentos.setdefault(moeda, []).append(q)
        if r.get("acao") == "short":
            aberturas.setdefault(moeda, []).append(r)
        preco = _numero(r.get("preco")) or 0.0
        if preco > 0:
            precos.setdefault(moeda, []).append((q, preco))
    for lista in list(funding_por_moeda.values()) + list(precos.values()):
        lista.sort()

    decisoes = []
    for s in sorted(liquidado,
                    key=lambda r: str(r.get("liquidacao_em") or "")):
        if s.get("fonte") != "okx":
            continue
        moeda, t = s.get("moeda"), _quando_ok(s.get("liquidacao_em"))
        taxa = _numero(s.get("taxa_8h"))
        if (t is None or moeda not in MOEDAS or taxa is None
                or abs(taxa) > TAXA_MAX_ABS):
            resumo["corrompidas"] += 1
            continue
        if t >= corte or (moeda, s["liquidacao_em"]) in ja:
            continue
        ciclos = [q for q in funding_por_moeda.get(moeda, []) if q <= t]
        if not ciclos or t - ciclos[-1] > timedelta(hours=2):
            continue  # no proof the short was open at settlement
        if any(ciclos[-1] <= f <= t
               for f in fechamentos.get(moeda, [])):
            # Funding is recorded BEFORE the cycle's decisions, so
            # a short closed in that very cycle still leaves a
            # funding row (2026-12-18: a settlement up to 2h after
            # the close was corrected into cash for a position
            # that no longer existed).
            continue
        # Quantity: exact current position when this settlement
        # belongs to it; else the recorded opening; else skip.
        abertas = [r for r in aberturas.get(moeda, [])
                   if _quando(r["quando"]) <= t]
        pos = (posicoes or {}).get(moeda) or {}
        qtd = base_qtd = None
        ultima_abertura = (max((_quando(r["quando"])
                                for r in aberturas.get(moeda, [])),
                               default=None))
        qtd_pos = _numero(pos.get("qtd")) if isinstance(pos, dict) else None
        if qtd_pos is not None and qtd_pos < 0 and (
                ultima_abertura is None or t >= ultima_abertura):
            qtd, base_qtd = abs(qtd_pos), "current position"
        elif abertas:
            r = abertas[-1]
            preco_ab = _numero(r.get("preco")) or 0.0
            valor = _numero(r.get("valor_usd")) or 0.0
            taxa_ab = (0.0 if r.get("taxas_usd") in (None, "")
                       else _numero(r.get("taxas_usd")))
            if preco_ab > 0 and taxa_ab is not None and valor > taxa_ab >= 0:
                qtd = (valor - taxa_ab) / preco_ab
                base_qtd = "recorded short opening"
        if not qtd:
            resumo["sem_qtd"] += 1
            continue
        candidatos = [(q, p) for q, p in precos.get(moeda, []) if q <= t]
        if not candidatos or t - candidatos[-1][0] > timedelta(hours=2):
            resumo["sem_preco"] += 1
            continue
        preco_quando, preco = candidatos[-1]
        valor = round(qtd * preco * taxa, 4)
        decisoes.append({
            "quando": agora, "moeda": moeda,
            "acao": "funding_correcao", "preco": preco, "score": 0.0,
            "motivo": (f"settled-funding correction (gate P0.3 "
                       f"re-measurement, was charged as zero): "
                       f"settlement {s['liquidacao_em']}; OKX settled "
                       f"proxy rate {taxa:.6%} per 8h (proxy for the "
                       f"Binance rate, not the Binance rate itself); "
                       f"qty {qtd} ({base_qtd}) x recorded price "
                       f"US$ {preco} at {preco_quando.isoformat()}; "
                       f"US$ {valor:+.4f} to the short; new shorts "
                       f"still suspended"),
            "taxas_usd": 0.0, "valor_usd": valor})
    resumo["correcoes"] = len(decisoes)
    resumo["total_usd"] = round(sum(d["valor_usd"] for d in decisoes), 4)
    return decisoes, resumo
