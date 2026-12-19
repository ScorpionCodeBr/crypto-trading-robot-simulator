"""The last unbounded refusal text, bounded (2026-12-18).

Named queue, one wording slice with equivalence. (1)
``problema_linha_coorte`` still repr'd an invalid ``chave`` or
``ciclo`` whole: control-safe, but measured on the base a
million-character value made a 1,000,038-character cycle refusal,
the same family as the identity reason capped in 0.7.14. The same
200 and the same mechanism now hold every reason that question
returns -- the nested wallet reason and a non-finite tape literal
joined it after the adversarial pass found them on the same surface
(a million-character coin, a million digits before the point). (2)
``alerta_ciclo.verificar``'s unreadable reading carried the
evolution path and the OS error raw and whole into the chain log and
the issue body: a 10,062-character path made a 20,223-character
reading, escapes and mentions included. That path is operator- or
workflow-fixed, not tree text, so this half is diagnostics hygiene,
not an injection door.

The gate, in every test below: a reason or reading that already fit
is byte-identical, boundary included; only the wording past the
ceiling changes, the cut named with its size; what is accepted or
refused does not move -- a giant value that is valid stays valid, no
cap was invented on the record itself. Paper trading only; every
hostile value here is synthetic and labelled by its size.
"""
import json
from pathlib import Path

import pytest

from simulador import alerta_ciclo, coorte_livro
from simulador.alerta_ciclo import verificar


def _linha(**muda):
    linha = {"chave": "2026-12-19T00:00:00+00:00", "ciclo": 1,
             "tese": "controle", "eventos": [],
             "carteira_depois": {"caixa_usd": 10_000.0, "posicoes": {},
                                 "cooldowns": {}},
             "valor_total_usd": 10_000.0, "taxas_acumuladas_usd": 0.0,
             "trades_total": 0}
    linha.update(muda)
    return linha


def _pergunta(linha):
    return coorte_livro.problema_linha_coorte(linha, tese="controle")


def test_normal_refusal_words_are_byte_identical():
    assert _pergunta(_linha(chave=None)) == (
        "chave is not a cycle timestamp (None)")
    assert _pergunta(_linha(chave="")) == (
        "chave is not a cycle timestamp ('')")
    assert _pergunta(_linha(chave=123)) == (
        "chave is not a cycle timestamp (123)")
    assert _pergunta(_linha(chave="ontem")) == (
        "chave is not a readable timestamp ('ontem')")
    assert _pergunta(_linha(ciclo=0)) == (
        "ciclo is not a positive integer (0)")
    assert _pergunta(_linha(ciclo=True)) == (
        "ciclo is not a positive integer (True)")
    assert _pergunta(_linha(ciclo="3")) == (
        "ciclo is not a positive integer ('3')")
    assert _pergunta(_linha(carteira_depois={
        "caixa_usd": True, "posicoes": {}})) == (
        "carteira_depois: caixa_usd is not a finite number (True)")
    assert _pergunta(_linha(carteira_depois={
        "caixa_usd": 1.0,
        "posicoes": {"BTC": {"qtd": "a", "preco_medio": 1.0}}})) == (
        "carteira_depois: quantity of BTC is not a finite number")


@pytest.mark.parametrize("linha, esperado", [
    # 32 fixed + the repr of a 163-character string in a list (167)
    # + ")" is exactly 200; one character more is the first cut.
    (_linha(chave=["x" * 163]),
     f"chave is not a cycle timestamp ({['x' * 163]!r})"),
    (_linha(chave="x" * 162),          # 35 + 164 + 1
     f"chave is not a readable timestamp ({'x' * 162!r})"),
    (_linha(ciclo="x" * 164),          # 33 + 166 + 1
     f"ciclo is not a positive integer ({'x' * 164!r})"),
    (_linha(carteira_depois={"caixa_usd": "x" * 146, "posicoes": {}}),
     # 17 + 34 + 148 + 1
     f"carteira_depois: caixa_usd is not a finite number "
     f"({'x' * 146!r})"),
])
def test_a_reason_exactly_at_the_ceiling_is_untouched(linha, esperado):
    motivo = _pergunta(linha)
    assert motivo == esperado and len(motivo) == 200


@pytest.mark.parametrize("linha, campo, tamanho", [
    (_linha(chave=["x" * 164]), "chave", None),
    (_linha(chave="x" * 163), "chave", "chars]"),
    (_linha(ciclo="x" * 165), "ciclo", "chars]"),
    (_linha(chave="x" * 1_000_000), "chave", "[1000000 chars]"),
    (_linha(chave={"k": "x" * 1_000_000}), "chave", "chars]"),
    (_linha(ciclo=["x" * 1_000_000]), "ciclo", "chars]"),
    (_linha(ciclo=-(10 ** 4299)), "ciclo", "chars]"),
    (_linha(ciclo="\n" * 50_000), "ciclo", "[50000 chars]"),
    (_linha(carteira_depois={"caixa_usd": "x" * 1_000_000,
                             "posicoes": {}}),
     "caixa_usd", "chars]"),
    (_linha(carteira_depois={
        "caixa_usd": 1.0,
        "posicoes": {"m" * 1_000_000: {"qtd": "a",
                                       "preco_medio": 1.0}}}),
     "quantity of", "chars]"),
])
def test_a_giant_value_makes_a_bounded_named_refusal(linha, campo,
                                                    tamanho):
    motivo = _pergunta(linha)
    assert motivo is not None and len(motivo) <= 200
    assert campo in motivo
    if tamanho:
        assert tamanho in motivo          # the cut says its size
    assert "\n" not in motivo and "\x1b" not in motivo


def test_an_integer_with_no_repr_refuses_instead_of_crashing():
    # Past the interpreter's string-conversion limit the base raised
    # ValueError out of the refusal itself. The tape parser refuses
    # such an integer earlier; the question still owes an answer.
    motivo = _pergunta(_linha(ciclo=-(10 ** 5000)))
    assert motivo == ("ciclo is not a positive integer "
                      "(<int too large to render>)")


def test_giant_but_valid_stays_valid_no_cap_on_the_record():
    # The ceiling is on refusal wording only: a readable timestamp
    # with a hundred thousand fractional zeros, a huge positive
    # counter and a million-character coin holding a real position
    # were accepted on the base and are accepted now.
    assert _pergunta(_linha(
        chave="2026-12-19T00:00:00." + "0" * 100_000 + "+00:00")) is None
    assert _pergunta(_linha(ciclo=10 ** 400)) is None
    assert _pergunta(_linha(carteira_depois={
        "caixa_usd": 1.0,
        "posicoes": {"m" * 1_000_000: {"qtd": 1.0,
                                       "preco_medio": 1.0}}})) is None
    assert _pergunta(_linha()) is None


def test_non_finite_literal_is_named_within_the_ceiling(tmp_path):
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text('{"chave": 1e999}\n', encoding="utf-8")
    with pytest.raises(coorte_livro.ErroReconciliacao) as erro:
        coorte_livro.ler_todos_ciclos(caminho)
    # The ordinary literal, the base's exact words.
    assert str(erro.value) == (
        f"{caminho}: line 1 is not readable finite JSON (1e999)")
    caminho.write_text('{"chave": ' + "9" * 100_000 + ".0}\n",
                       encoding="utf-8")
    for ler in (coorte_livro.ler_todos_ciclos,
                coorte_livro.ler_cauda_ciclos):
        with pytest.raises(coorte_livro.ErroReconciliacao) as erro:
            ler(caminho)
        texto = str(erro.value)
        assert "[100002 chars]" in texto
        assert len(texto) <= len(str(caminho)) + 300
    # NaN keeps its name, never a cut.
    caminho.write_text('{"chave": NaN}\n', encoding="utf-8")
    with pytest.raises(coorte_livro.ErroReconciliacao, match=r"\(NaN\)"):
        coorte_livro.ler_cauda_ciclos(caminho)


def test_cycle_path_refusal_of_a_hostile_key_is_bounded(tmp_path):
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text(json.dumps(_linha(chave="x" * 100_000)) + "\n",
                       encoding="utf-8")
    with pytest.raises(coorte_livro.ErroReconciliacao) as erro:
        coorte_livro.ler_cauda_ciclos(caminho, tese="controle")
    texto = str(erro.value)
    assert "100000 chars" in texto and "stops instead of guessing" \
        in texto
    assert len(texto) <= len(str(caminho)) + 300


# --- The unreadable reading ---------------------------------------------------

def test_unreadable_normal_reading_is_byte_identical(tmp_path,
                                                     monkeypatch):
    monkeypatch.chdir(tmp_path)
    caminho = Path("state/evolucao.csv")     # the workflow's own path
    try:
        caminho.open(encoding="utf-8")
    except OSError as erro:                  # the oracle: the OS words
        esperado = (f"cannot read {caminho}: {erro} -- health is "
                    "unknown, which is an alert, not a pass")
    saude = verificar(caminho)
    assert saude["status"] == "ilegivel" and saude["codigo"] == 2
    assert saude["leitura"] == esperado


def test_unreadable_reading_exactly_at_the_ceiling_is_untouched():
    # 12 + 18 + 2 + 416 + 52 is exactly 500.
    leitura = alerta_ciclo._leitura_ilegivel(
        Path("state/evolucao.csv"), OSError("e" * 416))
    assert leitura == ("cannot read state/evolucao.csv: " + "e" * 416
                       + " -- health is unknown, which is an alert, "
                         "not a pass")
    assert len(leitura) == 500
    leitura = alerta_ciclo._leitura_ilegivel(
        Path("state/evolucao.csv"), OSError("e" * 417))
    assert len(leitura) <= 500 and "[417 chars]" in leitura
    assert "state/evolucao.csv" in leitura   # the file never pays


def test_giant_path_keeps_the_file_and_the_error():
    caminho = Path("/".join(["d" * 200] * 50) + "/evolucao.csv")
    leitura = verificar(caminho)["leitura"]
    assert len(leitura) <= 500
    assert "evolucao.csv" in leitura         # tail first: file named
    assert "[10062 chars]" in leitura        # its size said
    assert "Errno" in leitura                # head first: the error
    assert leitura.endswith(
        "-- health is unknown, which is an alert, not a pass")


def test_hostile_path_renders_inert_without_losing_the_file():
    leitura = verificar(
        Path("x\x1b[31m`@<>\n/evolucao.csv"))["leitura"]
    for proibido in ("\x1b", "`", "@", "<", ">", "\n"):
        assert proibido not in leitura
    assert "evolucao.csv" in leitura and "Errno" in leitura


def test_inert_map_is_nome_seguros_map():
    # The same one-to-one map, held to the same answers so the two
    # cannot drift; only the 80-character name ceiling is not shared,
    # because it would amputate a path and an OS error.
    from simulador.alerta_carteiras import nome_seguro
    for texto in ("state/evolucao.csv", "[Errno 2] No such file",
                  "a\x1b[31m`@<>\n\tb", "evolução çã", "x" * 80,
                  "a\udcffb"):
        assert alerta_ciclo._texto_inerte(texto) == nome_seguro(texto)
    longo = "d/" * 100 + "evolucao.csv"
    assert alerta_ciclo._texto_inerte(longo) == longo


def test_unreadable_bytes_and_csv_name_their_error(tmp_path):
    caminho = tmp_path / "evolucao.csv"
    caminho.write_bytes(b"\xff\xfe quando\n")
    leitura = verificar(caminho)["leitura"]
    assert "codec" in leitura and len(leitura) <= 500
    # A field past the CSV parser's own limit: csv.Error, named.
    caminho.write_text("quando\n" + "x" * 200_000 + "\n",
                       encoding="utf-8")
    saude = verificar(caminho)
    assert saude["status"] == "ilegivel"
    assert "field larger" in saude["leitura"]
    assert len(saude["leitura"]) <= 500


def test_cli_warning_path_is_inert_too(tmp_path, capsys):
    pasta = tmp_path / "a\x1b[31m`@b"
    pasta.mkdir()
    caminho = pasta / "evolucao.csv"
    caminho.write_text(
        "quando,caixa_usd\nisto-nao-e-data,1\n"
        "2026-12-20T11:25:00+00:00,1\n", encoding="utf-8")
    codigo = alerta_ciclo.main(
        ["--evolucao", str(caminho),
         "--agora", "2026-12-20T12:00:00+00:00"])
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "unparseable timestamp in" in saida
    assert "evolucao.csv" in saida
    assert "\x1b" not in saida and "`@" not in saida
