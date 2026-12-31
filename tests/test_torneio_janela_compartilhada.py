"""Tournament rulers replayed once per distinct window (2026-12-18).

SPEED.md priced the product term -- theses x modes x cycles x coins,
about 6.6 s of CPU by construction for nine theses over an hourly
year -- and named the fix: replay each distinct window once and
share it. The nine live sleeves were in fact born in the same cycle,
so the repetition is real, not hypothetical.

What must hold, and is tested here on a labelled synthetic record:
the shared judgement is identical to the uncached oracle thesis by
thesis (repeated windows, distinct starts, distinct ends, a window
off the tape, an unborn sleeve), in either order; the key is
everything that determines the replay, snapshotted because all of
it is mutable; no thesis can mutate another's rulers; and nothing
survives the judgement. The replay, the criteria and every judged
number are untouched -- a thesis judged without the cache is the
oracle, which is exactly the old path.
"""
import json
from dataclasses import replace
from datetime import timedelta

import pytest

from simulador import agente, julgamento_torneio as jt
from simulador.config import DEFAULT_CONFIG
from simulador.teses_torneio import VARIANTES_TORNEIO
from test_julgamento_torneio import T0, _fita, _manga

NOMES = [
    nome for nome, params in VARIANTES_TORNEIO.items()
    if not params.get("experimento_externo")
]
FIM = T0 + timedelta(hours=399)
# Four distinct windows over eight born theses, one sleeve unborn:
# three on the full window, two born later, one ending earlier, two
# born off the tape (judged, refused, still one replay per mode).
JANELAS = [
    (T0, FIM), (T0, FIM), (T0, FIM),
    (T0 + timedelta(hours=10), FIM), (T0 + timedelta(hours=10), FIM),
    (T0, T0 + timedelta(hours=200)),
    (T0 + timedelta(minutes=30), FIM), (T0 + timedelta(minutes=30), FIM),
]


def _estado(tmp_path):
    ciclos = []
    for i in range(400):
        precos = {"bitcoin": 100.0 + i * 0.05,
                  "ethereum": 50.0 - i * 0.02,
                  "solana": 10.0 + (i % 37) * 0.1}
        if i % 53 == 52:  # a coin missing from a cycle, as live
            del precos["solana"]
        ciclos.append((T0 + timedelta(hours=i), precos))
    _fita(tmp_path, ciclos)
    for k, (nome, (inicio, fim)) in enumerate(zip(NOMES, JANELAS)):
        _manga(tmp_path, nome, nascimento=inicio,
               evolucao=[(inicio, 10_000.0),
                         (fim, 10_000.0 + 37.0 * k - 100.0)],
               posicoes=({"bitcoin": {"qtd": 2.0, "preco_medio": 100.0}}
                         if k == 0 else None),
               caixa=9_800.0 if k == 0 else 10_000.0)
    return tmp_path


@pytest.fixture
def replays(monkeypatch):
    """Count real engine replays; the cache must be the only saving."""
    contagem = []
    original = jt.recomputar_regua

    def contando(modo, fita, inicio, fim, config=DEFAULT_CONFIG):
        contagem.append((modo, inicio, fim))
        return original(modo, fita, inicio, fim, config)

    monkeypatch.setattr(jt, "recomputar_regua", contando)
    return contagem


def _oraculo(state, fita, config=DEFAULT_CONFIG):
    return {nome: jt.julgar_tese(nome, state / "sleeves" / nome, fita, config)
            for nome in NOMES}


def test_compartilhado_identico_ao_oraculo_e_um_replay_por_janela(
        tmp_path, replays):
    state = _estado(tmp_path)
    resultado = jt.coletar_julgamento(state)
    # 4 distinct windows x 2 modes, not 8 born theses x 2.
    assert len(replays) == 8
    assert len(set(replays)) == 8
    oraculo = _oraculo(state, jt.fita_de_precos(state))
    assert len(replays) == 8 + 16  # the oracle really replayed all
    assert resultado["teses"] == oraculo
    despejar = lambda r: json.dumps(  # noqa: E731 - byte identity
        r, indent=2, ensure_ascii=False, default=str, allow_nan=False)
    assert despejar(resultado["teses"]) == despejar(oraculo)
    # The distinct windows really judged different rulers, and the
    # off-tape window kept its refusal: sharing never merged windows.
    reguas = [resultado["teses"][NOMES[i]]["reguas_mesma_janela"]
              for i in (0, 3, 5)]
    assert len({r["buy_and_hold"]["ciclos_na_janela"] for r in reguas}) == 3
    assert resultado["teses"][NOMES[6]]["veredito"] == "indisponivel"
    assert resultado["teses"][NOMES[8]]["veredito"] == "nao_nascida"


def test_ordem_invertida_mesmos_numeros_e_nada_entre_julgamentos(
        tmp_path, replays):
    state = _estado(tmp_path)
    fita = jt.fita_de_precos(state)
    oraculo = _oraculo(state, fita)
    compartilhadas = {}
    invertidas = {nome: jt.julgar_tese(nome, state / "sleeves" / nome, fita,
                                       DEFAULT_CONFIG, compartilhadas)
                  for nome in reversed(NOMES)}
    assert invertidas == oraculo
    antes = len(replays)
    jt.coletar_julgamento(state)
    jt.coletar_julgamento(state)
    # Each judgement re-reads the tape and replays its own windows:
    # no cache is persisted or carried between judgements.
    assert len(replays) - antes == 16


def test_mutacao_de_uma_tese_nao_vaza_para_outra(tmp_path, replays):
    state = _estado(tmp_path)
    fita = jt.fita_de_precos(state)
    oraculo = _oraculo(state, fita)
    compartilhadas = {}
    julgadas = {}
    for nome in NOMES[:3]:  # the three on the full window
        tese = jt.julgar_tese(nome, state / "sleeves" / nome, fita,
                              DEFAULT_CONFIG, compartilhadas)
        julgadas[nome] = tese
        # Wreck this thesis's copy, nested list included, before the
        # next thesis on the same window is judged.
        tese["reguas_mesma_janela"]["buy_and_hold"]["valor_liquido_usd"] = -1.0
        tese["reguas_mesma_janela"]["buy_and_hold"]["sem_preco"].append("x")
        del tese["reguas_mesma_janela"]["dca"]["taxas_pagas_usd"]
    for nome in NOMES[1:3]:
        esperado = oraculo[nome]["reguas_mesma_janela"]
        obtido = julgadas[nome]["reguas_mesma_janela"]
        # Only this thesis's own wreckage differs from the oracle.
        assert obtido["buy_and_hold"]["ciclos_na_janela"] == \
            esperado["buy_and_hold"]["ciclos_na_janela"]
        assert obtido["dca"]["valor_liquido_usd"] == \
            esperado["dca"]["valor_liquido_usd"]
    limpa = jt.julgar_tese(NOMES[2], state / "sleeves" / NOMES[2], fita,
                           DEFAULT_CONFIG, compartilhadas)
    assert limpa == oraculo[NOMES[2]]


def test_chave_e_tudo_que_determina_o_replay(tmp_path, replays, monkeypatch):
    state = _estado(tmp_path)
    fita = jt.fita_de_precos(state)
    cache = {}
    regua = lambda **kw: jt._regua_da_janela(  # noqa: E731
        kw.pop("modo", "dca"), kw.pop("fita", fita),
        kw.pop("inicio", T0), kw.pop("fim", FIM),
        kw.pop("config", DEFAULT_CONFIG), cache)

    base = regua()
    assert regua() == base and len(replays) == 1
    # Mode, exact window (either end) and the tape object itself: a
    # second tape with identical contents is not the judged tape.
    regua(modo="buy_and_hold")
    regua(inicio=T0 + timedelta(hours=1))
    regua(fim=FIM - timedelta(hours=1))
    assert regua(fita=list(fita)) == base
    assert len(replays) == 5
    # Config by value, snapshotted: fees and capital change the
    # numbers, and mutating the same Config in place is seen too
    # (the dataclass is not frozen).
    outra_taxa = replace(DEFAULT_CONFIG, taxa_spot_pct=0.01)
    assert regua(config=outra_taxa) != base
    assert regua(config=outra_taxa) == jt.recomputar_regua(
        "dca", fita, T0, FIM, outra_taxa)
    mutavel = replace(DEFAULT_CONFIG)
    assert regua(config=mutavel) == base and len(replays) == 7
    mutavel.capital_inicial = 20_000.0
    assert regua(config=mutavel)["valor_liquido_usd"] != \
        base["valor_liquido_usd"]
    assert len(replays) == 8
    # The engine's own ruler parameters: the DCA slice changes the
    # numbers, and a changed VARIANTES entry replays even when the
    # change turns out not to matter.
    fatia = agente.DCA_PCT_POR_MOEDA
    monkeypatch.setattr(agente, "DCA_PCT_POR_MOEDA", 0.008)
    assert regua() != base and len(replays) == 9
    monkeypatch.setattr(agente, "DCA_PCT_POR_MOEDA", fatia)
    monkeypatch.setitem(agente.VARIANTES["dca"], "nota", "mudou")
    assert regua() == base and len(replays) == 10


def test_config_nao_congelavel_e_recusa_nunca_sao_compartilhados(
        tmp_path, replays, monkeypatch):
    state = _estado(tmp_path)
    fita = jt.fita_de_precos(state)
    cache = {}
    # An unhashable value in a field the ruler never reads: no key,
    # so no sharing -- the replay runs every time and stays correct.
    estranha = replace(DEFAULT_CONFIG, score_minimo=bytearray(b"60"))
    uma = jt._regua_da_janela("dca", fita, T0, FIM, estranha, cache)
    outra = jt._regua_da_janela("dca", fita, T0, FIM, estranha, cache)
    assert uma == outra == jt.recomputar_regua("dca", fita, T0, FIM)
    assert len(replays) == 3 and not cache
    # A replay that raises is not remembered: the next thesis meets
    # the engine again, not a cached refusal.
    original = jt.recomputar_regua
    tentativas = []

    def falha_uma_vez(*a, **kw):
        tentativas.append(1)
        if len(tentativas) == 1:
            raise ValueError("synthetic refusal")
        return original(*a, **kw)

    monkeypatch.setattr(jt, "recomputar_regua", falha_uma_vez)
    with pytest.raises(ValueError, match="synthetic"):
        jt._regua_da_janela("dca", fita, T0, FIM, DEFAULT_CONFIG, cache)
    assert jt._regua_da_janela("dca", fita, T0, FIM,
                               DEFAULT_CONFIG, cache) == uma
    assert len(tentativas) == 2
