"""Hidden clients of 0.7.11/0.7.12: what fell, pinned (2026-12-18).

Attacked and standing (reproduced before this file, not re-pinned
where a suite already owns it): the reconciliation cap counts
(49/50/51, 60 corrupt rows + one whole-record divergence = 51
listed, 61 total, 10 omitted, verdict and summary never pushed
out), entry truncation at exactly 500/501 and over combining
marks, cache mutation leaking between theses (deep copy holds),
a refused replay not cached, field changes missing the cache,
the wallet-alert bisect against the scan oracle on duplicates,
edges, empty and equivalent timezones, atomic .bak1 bytes
(CRLF kept, rotation, corrupt current never rotated over a good
backup, a symlinked .bak1 replaced rather than followed, no temp
left, over-cap refused) and cohort thesis identity (another,
missing, non-text and control-bearing names, the last repr-escaped).

Fell, and fixed reading/presentation only: finite rows overflowing
a reconciliation sum printed Infinity under --json; a 400-digit
JSON integer crashed the whole checker with OverflowError; bool
cash was US$ 1.00; control/bidi characters in a record name were
printed raw, able to erase DIVERGE and forge ok; and the tournament
ruler cache key missed the config class and instance dict, so a
fee-free subclass or instance was served the plain config's ruler.
Paper trading only; no model has proved anything.
"""
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from simulador.config import Config  # noqa: E402
from simulador.julgamento_torneio import (  # noqa: E402
    _regua_da_janela, recomputar_regua)
from simulador.reconciliacao_estado import (  # noqa: E402
    main, reconciliar_modelo)

HEADER = "quando,moeda,acao,preco,valor_usd,taxas_usd,motivo\n"


def _modelo(tmp_path, historico="", estado=None):
    (tmp_path / "historico.csv").write_text(HEADER + historico)
    (tmp_path / "estado.json").write_text(
        estado if isinstance(estado, str)
        else json.dumps(estado or {"caixa_usd": 10000, "posicoes": {},
                                   "trades": 0}))
    return tmp_path


def test_finite_rows_overflowing_a_sum_never_print_infinity(tmp_path, capsys):
    rows = "".join(
        f"2026-01-01T0{i}:00:00+00:00,btc,funding,1,1e308,0,x\n"
        for i in range(2))
    pasta = _modelo(tmp_path, rows)
    r = reconciliar_modelo("m", pasta)
    assert r["ok"] is False
    assert r["caixa_reproduzida_usd"] is None
    assert r["caixa_residuo_usd"] is None
    assert any("estourou" in d for d in r["divergencias"])
    with pytest.raises(SystemExit) as saida:
        main(["--state", str(pasta), "--json"])
    assert saida.value.code == 1
    texto = capsys.readouterr().out
    json.loads(texto, parse_constant=lambda c: (_ for _ in ()).throw(
        ValueError(c)))  # strict JSON: no Infinity/NaN literals
    with pytest.raises(SystemExit):  # text path survives the None too
        main(["--state", str(pasta)])
    assert "n/d (soma estourou" in capsys.readouterr().out


@pytest.mark.parametrize("estado", [
    '{"caixa_usd":10000,"posicoes":{},"trades":1' + "0" * 400 + "}",
    '{"caixa_usd":1' + "0" * 400 + ',"posicoes":{},"trades":0}',
    '{"caixa_usd":1,"posicoes":{"btc":{"qtd":1' + "0" * 400
    + '}},"trades":0}',
])
def test_a_400_digit_integer_diverges_by_name_never_crashes(tmp_path, estado):
    r = reconciliar_modelo("m", _modelo(tmp_path, estado=estado))
    assert r["ok"] is False and r["divergencias"]


def test_bool_cash_is_not_one_dollar(tmp_path):
    # Funding brings reproduced cash to exactly 1.0, so True == 1.0
    # reconciled "ok" on the base.
    pasta = _modelo(
        tmp_path,
        "2026-01-01T00:00:00+00:00,btc,funding,1,-9999,0,x\n",
        {"caixa_usd": True, "posicoes": {}, "trades": 0})
    r = reconciliar_modelo("m", pasta)
    assert r["ok"] is False
    assert any("caixa_usd ilegivel" in d for d in r["divergencias"])


def test_record_controls_are_shown_never_obeyed(tmp_path):
    mau = "btc\x1b[2K\r- controle: ok\n- fake: ok\u202egnp"
    pasta = _modelo(
        tmp_path, "2026-01-01T00:00:00+00:00,x,compra,1,10,0,x\n",
        {"caixa_usd": 9990, "posicoes": {mau: {"qtd": 1}}, "trades": 1})
    entradas = reconciliar_modelo("m", pasta)["divergencias"]
    assert entradas and all(
        "\x1b" not in d and "\r" not in d and "\n" not in d
        and "\u202e" not in d for d in entradas)
    assert any("\\x1b[2K" in d and "\\u202e" in d for d in entradas)


def test_cap_counts_whole_record_on_top(tmp_path):
    rows = "".join(
        f"2026-01-01T{i % 24:02d}:{i // 24:02d}:00+00:00,c{i},"
        "compra,nan,1,0,x\n" for i in range(60))
    r = reconciliar_modelo("m", _modelo(
        tmp_path, rows, {"caixa_usd": 10000, "posicoes": {}, "trades": 99}))
    assert (len(r["divergencias"]), r["divergencias_total"],
            r["divergencias_omitidas"]) == (51, 61, 10)
    assert "trades divergem" in r["divergencias"][-1]
    assert r["ok"] is False


@dataclass
class _SemTaxa(Config):
    def custo_trade(self, valor, tipo="long"):
        return 0.0


def test_cache_key_knows_the_config_class_and_instance():
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    t1 = t0 + timedelta(hours=1)
    fita = [(t0, {"btc": 100.0}), (t1, {"btc": 110.0})]
    cache = {}
    comum = _regua_da_janela("buy_and_hold", fita, t0, t1, Config(), cache)
    assert comum["taxas_pagas_usd"] > 0
    subclasse = _regua_da_janela(
        "buy_and_hold", fita, t0, t1, _SemTaxa(), cache)
    assert subclasse == recomputar_regua(
        "buy_and_hold", fita, t0, t1, _SemTaxa())
    assert subclasse["taxas_pagas_usd"] == 0.0
    remendado = Config()
    remendado.custo_trade = lambda valor, tipo="long": 0.0
    assert _regua_da_janela(
        "buy_and_hold", fita, t0, t1, remendado, cache
    )["taxas_pagas_usd"] == 0.0
    # And the plain ruler still shares, mutation-proof.
    comum["sem_preco"].append("evil")
    assert _regua_da_janela(
        "buy_and_hold", fita, t0, t1, Config(), cache)["sem_preco"] == []


def test_giant_state_refused_unread_this_model_only(tmp_path, monkeypatch):
    from simulador import reconciliacao_estado as rec
    monkeypatch.setattr(rec, "MAX_ESTADO_BYTES", 64)
    pasta = _modelo(tmp_path, estado='{"x": "' + "a" * 200 + '"}')
    r = reconciliar_modelo("m", pasta)
    assert r["ok"] is False
    assert "ceiling" in r["divergencias"][0]
