"""Reconciliation output has a named ceiling (2026-12-18 queue).

Measured before the fix (SPEED.md, and reproduced the same day): one
wallet with 200,000 non-finite history rows (11.4 MB) serialized to
51.2 MB of JSON and 50.6 MB of CLI text, because every bad row
appended a full divergence string and a second unreproducible-reason
string with no ceiling on either list.  The listing is now capped
per model with the omitted count named in both formats; the verdict,
the totals and every whole-record field stay over the whole record,
and below the ceiling the output carries no new field at all (the
live record, at most 4 entries in any list, is byte-identical --
checked outside the suite against the base code, same state).

Synthetic records only; paper trading only.
"""
import json

import pytest

from simulador import reconciliacao_estado as R
from simulador.reconciliacao_estado import reconciliar_modelo

# getattr so the behavioral tests fail on behavior, not on import,
# when run against the uncapped base.
TETO = getattr(R, "ENTRADAS_LISTADAS_POR_MODELO", 50)
CARACTERES = getattr(R, "CARACTERES_POR_ENTRADA_LISTADA", 500)
CABECALHO = "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"


def _ruim(i, moeda="bitcoin"):
    return (f"2027-01-{(i % 28) + 1:02d}T{i % 24:02d}:00:00+00:00,"
            f"{moeda},compra,nan,0,x,nan,nan")


def _modelo(pasta, linhas, estado, evolucao=None):
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "historico.csv").write_text(
        CABECALHO + "".join(l + "\n" for l in linhas), encoding="utf-8")
    (pasta / "estado.json").write_text(json.dumps(estado),
                                       encoding="utf-8")
    if evolucao is not None:
        (pasta / "evolucao.csv").write_text(evolucao, encoding="utf-8")
    return pasta


def _limpo(trades=0):
    return {"caixa_usd": 10000.0, "ciclos": 1, "trades": trades,
            "posicoes": {}}


def test_teto_e_constante_nomeada():
    assert R.ENTRADAS_LISTADAS_POR_MODELO == 50
    assert R.CARACTERES_POR_ENTRADA_LISTADA == 500


def test_acima_do_teto_omitidas_nomeadas_e_julgamento_inteiro(tmp_path):
    # 200 corrupt rows, then the whole-record checks also diverge
    # (state claims 7 trades, evolution claims US$ 99 of fees): the
    # per-row listing stops at the ceiling, the handful of
    # whole-record divergences is always listed, and no count is
    # the count of what happened to fit.
    pasta = _modelo(
        tmp_path, [_ruim(i) for i in range(200)], _limpo(trades=7),
        evolucao="quando,taxas_acumuladas_usd\n"
                 "2027-01-01T00:00:00+00:00,99.0\n")
    m = reconciliar_modelo("x", pasta)
    assert m["ok"] is False and m["caixa_reproduzivel"] is False
    assert m["divergencias_total"] == 202
    assert len(m["divergencias"]) == TETO + 2
    assert m["divergencias_omitidas"] == 202 - (TETO + 2)
    texto = " ".join(m["divergencias"])
    assert "trades divergem: histórico tem 0, estado registra 7" in texto
    assert "taxas divergem" in texto
    assert m["nao_reproduzivel_porque_total"] == 200
    assert len(m["nao_reproduzivel_porque"]) == TETO
    assert m["nao_reproduzivel_porque_omitidas"] == 200 - TETO
    assert m["trades_no_historico"] == 0
    assert m["taxas_no_historico_usd"] == 0.0


def test_replay_continua_depois_do_teto(tmp_path):
    # The cap is on the listing, never on the replay: a valid buy
    # after 100 corrupt rows still moves trades, fees and cash.
    compra = ("2027-02-01T00:00:00+00:00,bitcoin,compra,100,0,score,"
              "0.6,400.0")
    pasta = _modelo(tmp_path, [_ruim(i) for i in range(100)] + [compra],
                    {"caixa_usd": 9600.0, "ciclos": 2, "trades": 1,
                     "posicoes": {"bitcoin": {"qtd": 3.994,
                                              "preco_medio": 100}}})
    m = reconciliar_modelo("x", pasta)
    assert m["ok"] is False                       # the corrupt rows
    assert m["divergencias_total"] == 100
    assert m["divergencias_omitidas"] == 100 - TETO
    assert m["trades_no_historico"] == 1
    assert m["taxas_no_historico_usd"] == 0.6
    assert m["caixa_reproduzida_usd"] == 9600.0
    assert m["caixa_residuo_usd"] == 0.0


@pytest.mark.parametrize("n", [TETO, 3, 0])
def test_no_teto_e_abaixo_nenhum_campo_novo(tmp_path, n):
    # Exactly at the ceiling nothing was omitted, so nothing claims
    # an omission; below it the result is the old result, field for
    # field -- what keeps the live output byte-identical.
    m = reconciliar_modelo("x", _modelo(
        tmp_path, [_ruim(i) for i in range(n)], _limpo()))
    assert len(m["divergencias"]) == n
    assert len(m["nao_reproduzivel_porque"]) == n
    assert m["ok"] is (n == 0)
    assert not [k for k in m if "omitid" in k or k.endswith("_total")]


def test_shorts_nao_reproduzidos_tambem_tem_teto(tmp_path):
    posicoes = {f"moeda{i:03d}": {"qtd": -1.0, "preco_medio": 10}
                for i in range(80)}
    m = reconciliar_modelo("x", _modelo(
        tmp_path, [], {"caixa_usd": 10000.0, "ciclos": 1, "trades": 0,
                       "posicoes": posicoes}))
    assert m["shorts_nao_reproduzidos_total"] == 80
    assert m["shorts_nao_reproduzidos"] == sorted(posicoes)[:TETO]
    assert m["shorts_nao_reproduzidos_omitidos"] == 80 - TETO
    assert any("legado" in r for r in m["rotulos"])   # label not capped away


def test_entrada_gigante_truncada_nomeada(tmp_path):
    # A ceiling on entries alone is not a ceiling on output: one CSV
    # cell may hold ~128 KB, one JSON key far more.  A listed entry
    # is bounded too, and says so with its true length.
    m = reconciliar_modelo("x", _modelo(
        tmp_path, [_ruim(0, moeda="x" * 5000)], _limpo()))
    (entrada,) = m["divergencias"]
    assert len(entrada) <= CARACTERES
    assert "truncada" in entrada and "caracteres no total" in entrada
    assert m["ok"] is False


def test_cli_texto_e_json_nomeiam_as_omitidas(tmp_path, capsys):
    pasta = _modelo(
        tmp_path / "state", [_ruim(i) for i in range(200)],
        _limpo(trades=7),
        evolucao="quando,taxas_acumuladas_usd\n"
                 "2027-01-01T00:00:00+00:00,99.0\n")
    with pytest.raises(SystemExit) as saida:
        R.main(["--state", str(pasta)])
    assert saida.value.code == 1
    texto = capsys.readouterr().out
    assert (f"202 no total, {TETO + 2} listadas, "
            f"{202 - TETO - 2} omitidas") in texto
    assert (f"200 no total, {TETO} listadas, "
            f"{200 - TETO} omitidas") in texto
    assert "registro inteiro" in texto
    assert texto.count("divergência: ") == TETO + 2
    with pytest.raises(SystemExit) as saida:
        R.main(["--state", str(pasta), "--json"])
    assert saida.value.code == 1
    bruto = capsys.readouterr().out
    m = json.loads(bruto)["modelos"]["controle"]    # pure JSON
    assert m["divergencias_omitidas"] == 202 - TETO - 2
    assert m["nao_reproduzivel_porque_omitidas"] == 200 - TETO
    # Uncapped this was ~51 KB here and 51.2 MB at 200k rows.
    assert len(bruto.encode()) < 30_000
