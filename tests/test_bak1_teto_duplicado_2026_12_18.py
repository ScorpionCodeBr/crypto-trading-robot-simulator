"""A state growing between stat and read, and a future record that
is no longer called a duplicate in a field (named queue, 2026-12-18).

Two slices, synthetic and labelled, fictitious money only, no network:

- ``estado_atomico`` statted before reading, in the ``.bak1``
  rotation and in recovery alike: a file that grew past the declared
  16 MiB ceiling between the stat and the read was read whole -- and,
  if the giant bytes happened to be a valid object, backed up or
  loaded as the state.  The read itself is now capped at the ceiling
  plus one byte (one byte past is a refusal, never a cut), so the
  ceiling bounds the bytes in memory whatever the file does between
  the two calls.  Every normal case keeps the base's verdict, error
  type and wording, and the validated bytes still back up exact.

- ``duplicado_ignorado: True`` was returned for a record in the
  FUTURE -- in the shadow quality tape, whose ``motivo`` already said
  "not simply a duplicate", and in the live wallet's own refusal.
  Every consumer was read before touching the field: nothing in
  production decides anything from it.  The skip itself happens
  inside the guards, before any return; ``_uma_carteira`` discards
  ``_rodar_uma_tese``'s return whole, the shadow quality and book
  returns are only printed, the funding tape returns nothing and
  prints the honest ``motivo``, and the cohort already separates
  ``parada`` from ``ja_gravado``.  So no skip can break: a real
  duplicate keeps ``duplicado_ignorado: True`` exactly, a future
  record says ``False``, and both carry the explicit fields a reader
  actually wants -- ``ciclo_recusado`` / ``observacao_recusada`` for
  "it was skipped" and ``recusa`` (``duplicado`` /
  ``registro_futuro``) for why, from the guard's own predicate, never
  parsed back out of the message.  Refused/accepted sets, messages
  and every file byte are the base's, over every offset that matters.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from simulador import estado_atomico
from simulador.ciclo_idempotente import (INTERVALO_MINIMO_MINUTOS,
                                         ciclo_duplicado)
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.estado_atomico import (EstadoIlegivel,
                                      carregar_com_recuperacao,
                                      escrever_json_atomico)
from simulador.main import _rodar_uma_tese

T0 = datetime(2026, 12, 18, 15, 54, tzinfo=timezone.utc)
OFFSETS = (-525600, -1440, -61, -55, -1, -0.001, 0, 0.001, 1, 10, 54,
           54.999, 55, 55.001, 60, 61, 1440, 525600)
SERIES = [SeriePrecos("bitcoin", [100.0] * 40)]
TETO = 1024


def _iso(momento):
    return momento.isoformat()


# --- 1. the ceiling bounds the read, not the stat before it -------------

def _json_de(tamanho, ciclos=8):
    """A valid state object of exactly ``tamanho`` bytes."""
    corpo = json.dumps({"caixa_usd": 10_000.0, "ciclos": ciclos,
                        "enchimento": ""}).encode()
    assert tamanho >= len(corpo)
    return json.dumps({"caixa_usd": 10_000.0, "ciclos": ciclos,
                       "enchimento": "x" * (tamanho - len(corpo))}).encode()


def _cresce_entre_stat_e_leitura(monkeypatch, alvo, novos_bytes):
    """The race, deterministic: every stat of ``alvo`` answers for the
    small file that was there when it was checked, and the bytes on
    disk by the read are the giant ones."""
    pequeno = alvo.stat()
    alvo.write_bytes(novos_bytes)
    stat_real = Path.stat

    def stat(self, *a, **k):
        return pequeno if self == alvo else stat_real(self, *a, **k)

    monkeypatch.setattr(Path, "stat", stat)


def _leituras_registradas(monkeypatch, alvo):
    """Every size asked of a read of ``alvo``, so "capped" is measured
    at the door and not inferred from a length check after the fact."""
    open_real = Path.open
    pedidos = []

    def abrir(self, *a, **k):
        arquivo = open_real(self, *a, **k)
        if self != alvo or "r" not in (a[0] if a else k.get("mode", "r")):
            return arquivo
        ler = arquivo.read

        def read(n=-1, *resto):
            pedidos.append(n)
            return ler(n, *resto)

        arquivo.read = read
        return arquivo

    monkeypatch.setattr(Path, "open", abrir)
    return pedidos


def test_state_growing_between_stat_and_read_is_never_backed_up(
        tmp_path, monkeypatch):
    monkeypatch.setattr(estado_atomico, "MAX_ESTADO_BYTES", TETO)
    alvo = tmp_path / "estado.json"
    alvo.write_bytes(_json_de(200, ciclos=8))
    bom = _json_de(200, ciclos=7)
    (tmp_path / "estado.json.bak1").write_bytes(bom)
    # Giant, and a VALID object: the base read it whole past its own
    # ceiling and rotated it over the good backup.
    _cresce_entre_stat_e_leitura(monkeypatch, alvo, _json_de(200_000, ciclos=9))
    pedidos = _leituras_registradas(monkeypatch, alvo)
    escrever_json_atomico(alvo, {"caixa_usd": 9990.0, "ciclos": 10})
    pedidos = list(pedidos)          # before this test reads anything
    assert (tmp_path / "estado.json.bak1").read_bytes() == bom
    assert json.loads(alvo.read_text())["ciclos"] == 10   # the write ran
    assert pedidos and all(0 < n <= TETO + 1 for n in pedidos), pedidos


def test_state_growing_between_stat_and_read_falls_to_the_backup(
        tmp_path, monkeypatch):
    monkeypatch.setattr(estado_atomico, "MAX_ESTADO_BYTES", TETO)
    alvo = tmp_path / "estado.json"
    alvo.write_bytes(_json_de(200, ciclos=8))
    (tmp_path / "estado.json.bak1").write_bytes(_json_de(200, ciclos=7))
    _cresce_entre_stat_e_leitura(monkeypatch, alvo, _json_de(200_000, ciclos=9))
    pedidos = _leituras_registradas(monkeypatch, alvo)
    dados, origem = carregar_com_recuperacao(
        alvo, chaves_obrigatorias=("caixa_usd", "ciclos"))
    assert (dados["ciclos"], origem) == (7, "bak1")
    assert pedidos and all(0 < n <= TETO + 1 for n in pedidos), pedidos


def test_grown_state_with_no_backup_refuses_loudly(tmp_path, monkeypatch):
    monkeypatch.setattr(estado_atomico, "MAX_ESTADO_BYTES", TETO)
    alvo = tmp_path / "estado.json"
    alvo.write_bytes(_json_de(200))
    _cresce_entre_stat_e_leitura(monkeypatch, alvo, _json_de(200_000, ciclos=9))
    with pytest.raises(EstadoIlegivel) as erro:
        carregar_com_recuperacao(alvo)
    assert str(TETO) in str(erro.value)
    assert "recusando inventar" in str(erro.value)


def test_normal_cases_keep_the_base_verdict_words_and_bytes(
        tmp_path, monkeypatch):
    monkeypatch.setattr(estado_atomico, "MAX_ESTADO_BYTES", TETO)
    # Exactly at the ceiling: loaded, and backed up byte for byte.
    alvo = tmp_path / "estado.json"
    exato = _json_de(TETO, ciclos=8)
    alvo.write_bytes(exato)
    dados, origem = carregar_com_recuperacao(alvo)
    assert (dados["ciclos"], origem) == (8, "principal")
    escrever_json_atomico(alvo, {"caixa_usd": 9990.0, "ciclos": 9})
    assert (tmp_path / "estado.json.bak1").read_bytes() == exato
    # One byte past, already so at the stat: the base's message whole.
    alvo.write_bytes(_json_de(TETO + 1, ciclos=8))
    (tmp_path / "estado.json.bak1").unlink()
    with pytest.raises(EstadoIlegivel) as erro:
        carregar_com_recuperacao(alvo)
    assert (f"principal: {TETO + 1} bytes, acima do teto declarado "
            f"({TETO})") in str(erro.value)
    escrever_json_atomico(alvo, {"caixa_usd": 9990.0, "ciclos": 9})
    assert not (tmp_path / "estado.json.bak1").exists()
    # Corrupt, not an object, missing keys, non-finite, bad UTF-8,
    # CRLF and a BOM-less accent: same buckets as the base.
    casos = [(b'{"caixa_usd": ', "JSONDecodeError"),
             (b"[1, 2]", "nao e um objeto JSON"),
             (b'{"lixo": 1}', "sem as chaves"),
             (b'{"caixa_usd": NaN, "ciclos": 1}', "ValueError"),
             (b'{"caixa_usd": 1e999, "ciclos": 1}', "ValueError"),
             (b'{"caixa_usd": "\xff", "ciclos": 1}', "UnicodeDecodeError")]
    for i, (brutos, esperado) in enumerate(casos):
        pasta = tmp_path / str(i)
        pasta.mkdir()
        (pasta / "estado.json").write_bytes(brutos)
        with pytest.raises(EstadoIlegivel) as erro:
            carregar_com_recuperacao(
                pasta / "estado.json",
                chaves_obrigatorias=("caixa_usd", "ciclos"))
        assert esperado in str(erro.value), brutos
    pasta = tmp_path / "crlf"
    pasta.mkdir()
    (pasta / "estado.json").write_bytes(
        b'{\r\n  "caixa_usd": 10000.0,\r\n  "ciclos": 3,\r\n'
        b'  "nota": "cota\xc3\xa7\xc3\xa3o"\r\n}\r\n')
    dados, origem = carregar_com_recuperacao(pasta / "estado.json")
    assert (dados["ciclos"], dados["nota"], origem) == (3, "cotação",
                                                        "principal")
    assert carregar_com_recuperacao(tmp_path / "nada.json") == ({}, "ausente")


# --- 2. a future record, named by field ----------------------------------

def _seed(base, marcador):
    base.mkdir(parents=True, exist_ok=True)
    (base / "estado.json").write_text(json.dumps(
        {"caixa_usd": 10_000.0, "ciclos": 10, "trades": 0, "posicoes": {},
         "funding_acumulado_usd": 0.0, "cooldowns": {},
         "ultimo_ciclo_em": marcador}))


def _run(base, agora):
    return _rodar_uma_tese(SERIES, Config(), base / "estado.json",
                           base / "historico.csv", base / "evolucao.csv",
                           "dca", {}, agora)


def test_live_refusal_field_over_every_offset(tmp_path, capsys):
    for i, minutos in enumerate(OFFSETS):
        base = tmp_path / str(i)
        _seed(base, _iso(T0))
        antes = {p.name: p.read_bytes() for p in base.iterdir()}
        agora = _iso(T0 + timedelta(minutes=minutos))
        r = _run(base, agora)
        saida = capsys.readouterr().out
        recusado = minutos < INTERVALO_MINIMO_MINUTOS
        assert ciclo_duplicado(agora, T0) is recusado, minutos
        if not recusado:
            assert "recusa" not in r and "ciclo_recusado" not in r, minutos
            assert json.loads((base / "estado.json").read_text()
                              )["ciclos"] == 11, minutos
            continue
        # Nothing decided, charged or written, whichever refusal it is.
        assert {p.name: p.read_bytes() for p in base.iterdir()} == antes
        futuro = minutos < 0
        assert r == {"quando": agora,
                     "duplicado_ignorado": not futuro,
                     "ciclo_recusado": True,
                     "recusa": "registro_futuro" if futuro else "duplicado",
                     "ultimo_ciclo_em": _iso(T0), "variante": "dca"}, minutos
        assert ("in the future" in saida) is futuro, minutos
        assert ("duplicate cycle refused" in saida) is not futuro, minutos


def _carteiras(base, ultimo=T0):
    base.mkdir(parents=True, exist_ok=True)
    (base / "estado.json").write_text(json.dumps(
        {"caixa_usd": 10_000.0, "ciclos": 5, "posicoes": {},
         "ultimo_ciclo_em": _iso(ultimo)}))
    (base / "evolucao.csv").write_text(
        f"quando,valor_total_usd\n{_iso(ultimo)},10000.0\n")
    return base


def test_tape_refusal_code_over_every_offset_messages_unchanged(tmp_path):
    from simulador.fitas_idempotentes import (ciclo_ja_observado,
                                              recusa_observacao)
    base = _carteiras(tmp_path)
    fita = base / "livro_sombra.csv"          # absent: no exact instant
    for minutos in OFFSETS:
        agora = _iso(T0 + timedelta(minutes=minutos))
        recusa = recusa_observacao(fita, agora)
        # The string door every old caller uses is the same answer.
        assert ciclo_ja_observado(fita, agora) == (
            recusa["motivo"] if recusa else None), minutos
        if minutos >= INTERVALO_MINIMO_MINUTOS:
            assert recusa is None, minutos
            continue
        futuro = minutos < 0
        assert recusa["recusa"] == ("registro_futuro" if futuro
                                    else "duplicado"), minutos
        assert ("in the future" in recusa["motivo"]) is futuro, minutos
    # The exact instant already on the tape IS a duplicate, whatever
    # the wallets say, and keeps its words.
    agora = _iso(T0 + timedelta(minutes=10))
    fita.write_text(f"quando,moeda\n{agora},bitcoin\n")
    assert recusa_observacao(fita, agora) == {
        "recusa": "duplicado",
        "motivo": "ciclo ja registrado nesta fita; nada duplicado"}
    assert recusa_observacao(fita, "not an instant") is None


def test_shadow_quality_and_book_say_future_by_field(tmp_path):
    from simulador.livro_sombra import registrar_livro_sombra
    from simulador.sombra_ciclo import registrar_qualidade_sombra
    series = [SeriePrecos("bitcoin", [100.0] * 40, fonte="binance",
                          preco_atual=100.0)]
    chamadas = []

    def http_get(*a, **k):                    # a refusal makes no request
        chamadas.append(1)
        raise AssertionError("network on a refused cycle")

    futuro = _carteiras(tmp_path / "futuro", T0 + timedelta(days=10))
    r = registrar_qualidade_sombra(series, futuro / "qualidade_sombra.csv",
                                   _iso(T0))
    assert r["recusa"] == "registro_futuro"
    assert r["observacao_recusada"] is True
    assert r["duplicado_ignorado"] is False   # it was never a duplicate
    assert "in the future" in r["motivo"] and r["modo"] == "sombra"
    assert not (futuro / "qualidade_sombra.csv").exists()
    livro = registrar_livro_sombra(series, futuro / "livro_sombra.csv",
                                   _iso(T0), http_get=http_get)
    assert livro["gravadas"] == 0 and livro["recusa"] == "registro_futuro"
    assert livro["observacao_recusada"] is True and chamadas == []

    # A real duplicate keeps its contract field, plus the explicit ones.
    dup = _carteiras(tmp_path / "dup")
    agora = _iso(T0 + timedelta(minutes=10))
    r = registrar_qualidade_sombra(series, dup / "qualidade_sombra.csv",
                                   agora)
    assert r["duplicado_ignorado"] is True and r["recusa"] == "duplicado"
    assert r["observacao_recusada"] is True
    assert "duas vezes" in r["motivo"]
    assert not (dup / "qualidade_sombra.csv").exists()
    livro = registrar_livro_sombra(series, dup / "livro_sombra.csv", agora,
                                   http_get=http_get)
    assert livro["gravadas"] == 0 and livro["recusa"] == "duplicado"

    # And an accepted cycle still records, with no refusal field at all.
    r = registrar_qualidade_sombra(series, dup / "qualidade_sombra.csv",
                                   _iso(T0 + timedelta(minutes=61)))
    assert "recusa" not in r and "duplicado_ignorado" not in r
    assert (dup / "qualidade_sombra.csv").exists()
