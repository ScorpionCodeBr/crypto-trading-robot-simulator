"""The shared wallet question, bounded and inert (2026-12-18).

Named queue, its own slice because one shared question moves wording
at several callers at once.  Measured on the base: ``problema_carteira``
built a 1,000,037-character reason for a million-character
``caixa_usd`` (about 1.7 ms of intermediate the cohort then cut to
200, and the whole million on the state and journal borders, which
had no ceiling at all); a coin name carried an ESC raw into the
cohort reason; the cohort report reader's key repr made a
1,000,037-character exception; and the same family hid one more
member the queue had not named -- a non-finite literal of a million
digits kept whole by the report reader and by ``loads_finito``.

The gate in every test below: what is accepted or refused does not
move, a reason that already fit and was already inert is
byte-identical at each caller (cohort, state, journal, report),
boundary included, a reason carrying a control character changes
only into inert text, and past the ceiling the cut is named, never
silent, and never built whole first when the type allows cutting
before the repr.  Paper trading only; every hostile value is
synthetic and labelled by its size.
"""
import json

import pytest

from simulador import coorte_livro, relatorio_coorte
from simulador.agente import _problema_estado, carregar_estado
from simulador.agente import problema_carteira
from simulador.ciclo_idempotente import recuperar_ciclo_pendente
from simulador.config import Config
from simulador.estado_atomico import EstadoIlegivel, loads_finito

CONTROLES = "\x1b\x00\x07\x7f\n\r\t\u2028\u2029\ud800"


def _linha(carteira=None, **muda):
    linha = {"chave": "2026-12-19T00:00:00+00:00", "ciclo": 1,
             "tese": "controle", "eventos": [], "versao": "x",
             "carteira_depois": carteira if carteira is not None else
             {"caixa_usd": 10_000.0, "posicoes": {}, "cooldowns": {}},
             "valor_total_usd": 10_000.0, "caixa_usd": 10_000.0,
             "exposicao_long_usd": 0.0, "taxas_acumuladas_usd": 0.0,
             "trades_total": 0}
    linha.update(muda)
    return linha


def _coorte(carteira):
    return coorte_livro.problema_linha_coorte(_linha(carteira),
                                              tese="controle")


def _relatorio(carteira=None, **muda):
    with pytest.raises(ValueError) as erro:
        relatorio_coorte._validar_linha(_linha(carteira, **muda), 7,
                                        "controle")
    return str(erro.value)


# --- the renderer is repr, held against the interpreter ----------------

@pytest.mark.parametrize("valor", [
    None, True, False, 0, -1, 10 ** 30, 1.5, -0.0, float("nan"),
    float("inf"), float("-inf"), "", "BTC", "a'b", 'a"b', "a'\"b",
    "a\x1b\x7f\n\ud800b", "evolução", b"abc\x00", [], {}, (), (1,),
    (1, "a"), [1, "a", None, True, [2.5]], {"k": [1, {"n": "v"}]},
    {"": {}}, {1: 2, (1, 2): [3]}, set(), frozenset(), {"a"},
    [[[[["fundo"]]]]], [0.1] * 5, {"caixa": "x" * 50},
])
def test_a_fitting_rendering_is_the_interpreters_repr(valor):
    from simulador.texto_recusa import repr_no_teto
    assert repr_no_teto(valor, 200) == repr(valor)


def test_the_inert_map_is_nome_seguros_map():
    from simulador.alerta_carteiras import nome_seguro
    from simulador.texto_recusa import texto_inerte
    for texto in ("BTC", "ETH-USD 2", "a" + CONTROLES + "b",
                  "`@<>", "evolução çã", "x" * 80):
        assert texto_inerte(texto) == nome_seguro(texto)


# --- fitting words, byte-identical at each caller ----------------------

NORMAIS = [
    ({"caixa_usd": True, "posicoes": {}},
     "caixa_usd is not a finite number (True)"),
    ({"posicoes": {}}, "caixa_usd is not a finite number (None)"),
    ({"caixa_usd": float("nan"), "posicoes": {}},
     "caixa_usd is not a finite number (nan)"),
    ({"caixa_usd": "muito", "posicoes": {}},
     "caixa_usd is not a finite number ('muito')"),
    ({"caixa_usd": [1, "a", None, True], "posicoes": {}},
     "caixa_usd is not a finite number ([1, 'a', None, True])"),
    ({"caixa_usd": {"k": [1.5, {"n": "v"}]}, "posicoes": {}},
     "caixa_usd is not a finite number ({'k': [1.5, {'n': 'v'}]})"),
    ({"caixa_usd": 1.0, "posicoes": []},
     "posicoes is not an object of coins"),
    ({"caixa_usd": 1.0, "posicoes": {"BTC": 5}},
     "position of BTC is not a record"),
    ({"caixa_usd": 1.0,
      "posicoes": {"BTC": {"qtd": "a", "preco_medio": 1.0}}},
     "quantity of BTC is not a finite number"),
    ({"caixa_usd": 1.0,
      "posicoes": {"ETH-USD 2": {"qtd": 1, "preco_medio": 0}}},
     "average price of ETH-USD 2 is not a positive finite number"),
    ({"caixa_usd": 1.0, "posicoes": {"": {"qtd": "a",
                                          "preco_medio": 1.0}}},
     "quantity of  is not a finite number"),
    ({"caixa_usd": 1.0, "posicoes": {}, "funding_acumulado_usd": "x"},
     "funding_acumulado_usd is not a finite number"),
    ({"caixa_usd": 1.0, "posicoes": {}, "cooldowns": []},
     "cooldowns is not an object of coins"),
]


@pytest.mark.parametrize("carteira, motivo", NORMAIS)
def test_normal_words_are_byte_identical_at_each_caller(carteira, motivo):
    assert problema_carteira(carteira) == motivo
    assert _coorte(carteira) == "carteira_depois: " + motivo
    assert _problema_estado({**carteira, "ciclos": 3}) == motivo
    assert _relatorio(carteira) == \
        "linha 7: carteira_depois: " + motivo


def test_normal_counter_and_key_words_are_byte_identical():
    assert _problema_estado({"caixa_usd": 1.0, "ciclos": True}) == \
        "ciclos is not a non-negative integer (True)"
    assert _problema_estado({"caixa_usd": 1.0, "ciclos": "11"}) == \
        "ciclos is not a non-negative integer ('11')"
    assert _relatorio(chave="ontem") == \
        "linha 7: chave de ciclo ilegível ('ontem')"
    assert _relatorio(chave=123) == \
        "linha 7: chave de ciclo ilegível (123)"


def test_a_reason_exactly_at_the_ceiling_is_untouched():
    # 34 fixed + the repr of 163 characters (165) + ")" is exactly
    # 200; the coin at 165 makes its reason exactly 200 too; each
    # caller that prefixes the reason gets the budget its prefix
    # leaves, so its own boundary is untouched as well.
    caixa = {"caixa_usd": "x" * 163, "posicoes": {}}
    assert problema_carteira(caixa) == \
        f"caixa_usd is not a finite number ({'x' * 163!r})"
    moeda = {"caixa_usd": 1.0,
             "posicoes": {"m" * 165: {"qtd": "a", "preco_medio": 1.0}}}
    assert problema_carteira(moeda) == \
        "quantity of " + "m" * 165 + " is not a finite number"
    coorte = _coorte({"caixa_usd": "x" * 146, "posicoes": {}})
    assert coorte == ("carteira_depois: caixa_usd is not a finite "
                      f"number ({'x' * 146!r})") and len(coorte) == 200
    relatorio = _relatorio({"caixa_usd": "x" * 137, "posicoes": {}})
    assert len(relatorio) == 200 and "chars]" not in relatorio
    chave = _relatorio(chave="x" * 163)
    assert len(chave) == 200 and "chars]" not in chave


# --- past the ceiling: bounded, named, never built whole ---------------

@pytest.mark.parametrize("carteira, marca", [
    ({"caixa_usd": "x" * 1_000_000, "posicoes": {}},
     "[1000000 chars]"),
    ({"caixa_usd": ["x" * 1_000_000], "posicoes": {}},
     "[list of 1 item(s), over 165 chars]"),
    ({"caixa_usd": {"k": "x" * 1_000_000}, "posicoes": {}},
     "[dict of 1 item(s), over 165 chars]"),
    ({"caixa_usd": list(range(100_000)), "posicoes": {}},
     "[list of 100000 item(s), over 165 chars]"),
    ({"caixa_usd": 10 ** 400, "posicoes": {}}, "[401 chars]"),
    ({"caixa_usd": "\n" * 50_000, "posicoes": {}}, "[50000 chars]"),
    ({"caixa_usd": 1.0,
      "posicoes": {"m" * 1_000_000: {"qtd": "a", "preco_medio": 1.0}}},
     "[1000000 chars]"),
])
def test_a_giant_wallet_makes_a_bounded_named_refusal(carteira, marca):
    motivo = problema_carteira(carteira)
    assert len(motivo) == 200 and marca in motivo
    assert len(_coorte(carteira)) <= 200
    assert len(_problema_estado({**carteira, "ciclos": 3})) <= 200
    assert len(_relatorio(carteira)) <= 200
    for controle in CONTROLES:
        assert controle not in motivo


def test_the_coin_cut_keeps_the_field_and_the_verdict_words():
    motivo = problema_carteira(
        {"caixa_usd": 1.0,
         "posicoes": {"m" * 1_000_000: {"qtd": "a",
                                        "preco_medio": 1.0}}})
    assert motivo.startswith("quantity of mmm")
    assert motivo.endswith("[1000000 chars] is not a finite number")


def test_a_control_coin_changes_only_into_inert_text():
    carteira = {"caixa_usd": 1.0,
                "posicoes": {"BT\x1b[31mC": {"qtd": "a",
                                             "preco_medio": 1.0}}}
    assert problema_carteira(carteira) == \
        "quantity of BT?[31mC is not a finite number"
    assert "\x1b" not in _coorte(carteira)
    hostil = "a" + CONTROLES + "`@<>b"
    motivo = problema_carteira(
        {"caixa_usd": 1.0,
         "posicoes": {hostil: {"qtd": 1, "preco_medio": 0}}})
    assert motivo == ("average price of a" + "?" * len(CONTROLES)
                      + "????b is not a positive finite number")


def test_adversarial_shapes_refuse_instead_of_crashing():
    from simulador.texto_recusa import repr_no_teto
    # An integer with no repr at all, alone and inside a container
    # (the base raised ValueError out of the refusal itself).
    assert problema_carteira({"caixa_usd": 10 ** 5000,
                              "posicoes": {}}) == \
        "caixa_usd is not a finite number (<int too large to render>)"
    assert repr_no_teto([10 ** 5000], 200) == \
        "[<int too large to render>]"
    # Nesting and a self-reference no JSON parser here accepts, met
    # with a named cut, not a RecursionError.
    fundo = atual = []
    for _ in range(10_000):
        novo = []
        atual.append(novo)
        atual = novo
    ciclica = []
    ciclica.append(ciclica)
    for valor in (fundo, ciclica, b"x" * 1_000_000,
                  ("x" * 1_000_000,), {"x" * 1000: 1, "y" * 1000: 2}):
        texto = repr_no_teto(valor, 200)
        assert len(texto) <= 200 and "chars]" in texto
    # A key that is not text (a direct caller only) still names
    # itself, inert, as str of it did.
    assert problema_carteira(
        {"caixa_usd": 1.0,
         "posicoes": {5: {"qtd": "a", "preco_medio": 1.0}}}) == \
        "quantity of 5 is not a finite number"


def test_giant_but_valid_stays_valid_no_cap_on_the_record():
    valida = {"caixa_usd": 1.0,
              "posicoes": {"m" * 1_000_000: {"qtd": 1.0,
                                             "preco_medio": 1.0},
                           "BT\x1bC": {"qtd": 0.0, "preco_medio": 2.0,
                                       "meta": ["x" * 100_000]}},
              "cooldowns": {"BTC": "ontem"}}
    assert problema_carteira(valida) is None
    assert _coorte(valida) is None
    assert _problema_estado({**valida, "ciclos": 10 ** 400}) is None


# --- the other borders ---------------------------------------------------

def test_state_border_is_bounded(tmp_path):
    caminho = tmp_path / "estado.json"
    caminho.write_text(json.dumps(
        {"caixa_usd": "x" * 1_000_000, "ciclos": 3}), encoding="utf-8")
    with pytest.raises(EstadoIlegivel) as erro:
        carregar_estado(caminho)
    assert "[1000000 chars]" in str(erro.value)
    assert len(str(erro.value)) <= len(str(caminho)) + 350
    assert len(_problema_estado(
        {"caixa_usd": 1.0, "ciclos": "x" * 100_000})) == 200


def _journal(**muda):
    journal = {"versao": 1, "quando": "2026-12-18T15:55:00+00:00",
               "ciclo": 11, "decisoes": [],
               "carteira": {"caixa_usd": 9000.0, "posicoes": {},
                            "funding_acumulado_usd": 0.0,
                            "cooldowns": {}},
               "trades_total": 1, "taxas_acumuladas": 1.0,
               "precos": {"bitcoin": 100.0}, "capital_inicial": 10000.0}
    journal.update(muda)
    return journal


def _recusa_journal(tmp_path, journal):
    (tmp_path / "ciclo_pendente.json").write_text(
        journal if isinstance(journal, str) else json.dumps(journal),
        encoding="utf-8")
    with pytest.raises(RuntimeError) as erro:
        recuperar_ciclo_pendente(tmp_path / "estado.json",
                                 tmp_path / "historico.csv",
                                 tmp_path / "evolucao.csv", Config())
    assert not (tmp_path / "estado.json").exists()   # no file touched
    return str(erro.value)


def test_journal_border_is_bounded_and_normal_words_kept(tmp_path):
    normal = _recusa_journal(tmp_path, _journal(quando="ontem"))
    assert "quando is not an instant ('ontem')" in normal
    gigante = _recusa_journal(tmp_path, _journal(quando="x" * 100_000))
    assert "[100000 chars]" in gigante
    assert len(gigante) <= len(str(tmp_path)) + 400
    caixa = _journal()
    caixa["carteira"]["caixa_usd"] = ["x" * 100_000]
    texto = _recusa_journal(tmp_path, caixa)
    assert "list of 1 item(s)" in texto
    assert len(texto) <= len(str(tmp_path)) + 400
    # The non-finite literal the journal's parser kept whole.
    literal = _recusa_journal(
        tmp_path, '{"quando": ' + "9" * 100_000 + ".0}")
    assert "[100002 chars]" in literal
    assert len(literal) <= len(str(tmp_path)) + 450


def test_report_key_and_literal_are_bounded(tmp_path):
    chave = _relatorio(chave="x" * 1_000_000)
    assert len(chave) == 200 and "[1000000 chars]" in chave
    assert len(_relatorio(chave=["x" * 100_000])) <= 200
    fita = tmp_path / "ciclos.jsonl"
    fita.write_text('{"chave": ' + "9" * 100_000 + ".0}\n",
                    encoding="utf-8")
    with pytest.raises(ValueError) as erro:
        relatorio_coorte._ler_fita(fita, "controle")
    assert "[100002 chars]" in str(erro.value)
    assert len(str(erro.value)) <= 300
    # The ordinary literal keeps its exact words on both readers.
    fita.write_text('{"chave": 1e999}\n', encoding="utf-8")
    with pytest.raises(ValueError) as erro:
        relatorio_coorte._ler_fita(fita, "controle")
    assert str(erro.value) == ("linha 1: número não finito (1e999) "
                               "recusado na leitura")
    with pytest.raises(ValueError) as erro:
        loads_finito('{"a": 1e999}')
    assert str(erro.value) == "non-finite number in JSON: 1e999"
