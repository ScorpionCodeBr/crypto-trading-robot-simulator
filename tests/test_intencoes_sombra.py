"""R02 shadow intents: one contract, a live tape, no touched sample.

The oracle in every equivalence test is the record the cycle itself
left -- the decision rows and the position book before/after, or a
hard-coded book -- never the engine's fee/sizing formula re-run to
confirm itself. Synthetic series only, fictitious money, no network.
"""
import csv
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

from simulador import execucao_simulada
from simulador.agente import SLEEVES, rodar_ciclo
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.intencao import (IntencaoOrdem, motivo_recusa_vigencia)
from simulador.intencoes_sombra import (intencoes_do_ciclo, para_testnet,
                                        registrar_intencoes_sombra,
                                        veredito_guarda)
from simulador.portfolio import Carteira

AGORA = "2026-12-17T18:00:00+00:00"
ALTA = [100.0 + i * 2.0 for i in range(40)]


def _ciclo(carteira, series, variante="controle", ciclo=7, config=None,
           **kw):
    """Run the real cycle, then the shadow over its own record."""
    antes = deepcopy(carteira.posicoes)
    caixa = carteira.caixa_usd
    decisoes = rodar_ciclo(series, carteira, config or Config(),
                           agora=AGORA, variante=variante, ciclo=ciclo,
                           **kw)
    sombra = intencoes_do_ciclo(
        modelo=variante, ciclo=ciclo, agora=AGORA, decisoes=decisoes,
        posicoes_antes=antes, posicoes_depois=deepcopy(carteira.posicoes))
    return decisoes, sombra, caixa


def _guarda(intencao, evidencia, caixa=10_000.0, **kw):
    return veredito_guarda(
        intencao, agora=AGORA, caixa_inicio_usd=caixa,
        posicao_antes_usd=evidencia["quantidade_antes"]
        * intencao.preco_referencia, **kw)


def test_um_contrato_so_e_o_ciclo_vivo_nao_importa_execucao_fiel():
    # Paper and shadow read the same class; the faithful-execution
    # model stays unimported by the live P1 path (ATIVO_NO_VIVO=False).
    # Dated 2026-12-18: main.py does lazily import the simulated robot
    # cohort after persistence, and the cohort -- a new, separate
    # sample, ROBOT_COHORT.md -- imports faithful execution. That is
    # stated here, not hidden behind this top-level check; the dated
    # pin and the with/without equivalence proof live in
    # test_intencao_primeiro.py and test_coorte_equivalencia.py.
    assert execucao_simulada.IntencaoOrdem is IntencaoOrdem
    raiz = Path(__file__).resolve().parent.parent / "src" / "simulador"
    for nome in ("main.py", "agente.py", "intencoes_sombra.py",
                 "intencao.py"):
        imports = [l for l in (raiz / nome).read_text(
            encoding="utf-8").splitlines()
            if l.startswith(("import ", "from "))]
        assert not [l for l in imports if "execucao_simulada" in l], nome


def test_compra_real_vira_intencao_com_motivo_preco_e_validade():
    carteira = Carteira(Config())
    decisoes, sombra, caixa = _ciclo(
        carteira, [SeriePrecos("bitcoin", ALTA)])
    assert sombra["divergencias"] == []
    (intencao, evidencia), = sombra["intencoes"]
    trade = [d for d in decisoes if d["acao"] == "compra"][0]
    assert intencao.id_cliente == "c7-controle-bitcoin"
    assert (intencao.lado, intencao.tipo, intencao.reduzir_apenas) == \
        ("comprar", "long", False)
    assert intencao.valor_usd == trade["valor_usd"] == 400.0
    assert intencao.preco_referencia == trade["preco"] == 178.0
    assert intencao.motivo == trade["motivo"] and "score" in intencao.motivo
    assert intencao.valida_ate == "2026-12-17T18:10:00+00:00"
    assert intencao.quantidade_alvo is None  # opening: dollars, not coins
    # Oracle: the book. What arrived is what the evidence says moved.
    assert evidencia["quantidade_observada"] == \
        carteira.posicoes["bitcoin"]["qtd"] == 2.24382
    assert evidencia["equivalencia"] == "ok"
    assert _guarda(intencao, evidencia, caixa) == "ok"


def test_fechamento_de_long_e_por_quantidade_exata():
    carteira = Carteira(Config())
    carteira.posicoes["bitcoin"] = {"qtd": 4.0, "preco_medio": 100.0}
    carteira.caixa_usd = 9_600.0
    _, sombra, _ = _ciclo(
        carteira, [SeriePrecos("bitcoin",
                                [200.0 - i * 2.0 for i in range(40)])])
    (intencao, evidencia), = sombra["intencoes"]
    assert (intencao.lado, intencao.reduzir_apenas) == ("vender", True)
    assert intencao.quantidade_alvo == 4.0
    assert intencao.valor_usd == 488.0            # 4.0 x US$ 122, gross
    assert evidencia["valor_historico_usd"] == 487.27  # history: net
    assert evidencia["equivalencia"] == "ok"
    assert carteira.posicoes == {}


def test_fechamento_de_short_nao_usa_o_pl_do_historico_como_nocional():
    # The lossy record that rules out offline replay: historico.csv
    # says US$ 92.80 (the |P&L|); the buy-back was 7.992 coins.
    carteira = Carteira(Config())
    assert carteira.abrir_short("bitcoin", 100.0, 30.0)
    _, sombra, _ = _ciclo(
        carteira, [SeriePrecos("bitcoin",
                                [100.0 - i * 0.3 for i in range(40)])])
    (intencao, evidencia), = sombra["intencoes"]
    assert (intencao.lado, intencao.tipo, intencao.reduzir_apenas) == \
        ("comprar", "short", True)
    assert intencao.quantidade_alvo == 7.992
    assert intencao.valor_usd == 705.69
    assert evidencia["valor_historico_usd"] == 92.8
    assert "nao e o nocional" in evidencia["nota"]


def test_todos_os_modelos_vivos_mapeiam_um_para_um():
    # Every live model, same rising market: one intent per trade the
    # cycle recorded, no divergence, dollars reconciling with the book.
    series = [SeriePrecos(m, ALTA)
              for m in ("bitcoin", "ethereum", "solana")]
    for variante in ["controle", *SLEEVES]:
        carteira = Carteira(Config())
        decisoes, sombra, _ = _ciclo(carteira, series, variante, ciclo=1)
        trades = [d for d in decisoes
                  if d["acao"] in ("compra", "venda", "short")]
        assert len(sombra["intencoes"]) == len(trades), variante
        assert sombra["divergencias"] == [], variante
        assert {i.moeda for i, _ in sombra["intencoes"]} == \
            {d["moeda"] for d in trades}, variante
        assert all(e["equivalencia"] == "ok"
                   for _, e in sombra["intencoes"]), variante


def test_guarda_aceita_a_fatia_registrada_de_8_por_cento():
    # Until 2026-12-18 the guard's global 4% cap refused this legal
    # US$ 800 slice (3 of the tape's first 7 buys). R03 derived each
    # model's cap from its frozen numbers (PRE_TRADE_LIMITS.md) and
    # the tape now judges per model; the control at US$ 800 is still
    # refused (tests/test_integracao_2026_12_18.py).
    carteira = Carteira(Config())
    _, sombra, caixa = _ciclo(carteira, [SeriePrecos("bitcoin", ALTA)],
                              "controle_saida_regime_candidato")
    (intencao, evidencia), = sombra["intencoes"]
    assert intencao.valor_usd == 800.0
    assert _guarda(intencao, evidencia, caixa) == "ok"
    assert Config().max_por_moeda_pct == 0.04  # unchanged here


def test_consumidores_paper_e_guarda_leem_a_mesma_intencao():
    carteira = Carteira(Config())
    _, sombra, caixa = _ciclo(carteira, [SeriePrecos("bitcoin", ALTA)])
    (intencao, evidencia), = sombra["intencoes"]
    # Paper: the faithful-execution shadow, offline, declared market.
    fill = execucao_simulada.executar(intencao, execucao_simulada.CondicoesMercado(
        preco_medio=178.0, latencia_s=0.0))
    assert fill.status == execucao_simulada.PREENCHIDA
    assert fill.id_cliente == intencao.id_cliente
    # Guard/adapter shape: only by projection, 1x, same reference.
    projetada = para_testnet(intencao, agora=AGORA)
    assert (projetada.side, projetada.symbol, projetada.notional_usd,
            projetada.reference, projetada.reduce_only,
            projetada.short, projetada.leverage) == \
        ("buy", "BTCUSDT", 400.0, "c7-controle-bitcoin", False, False, 1.0)
    assert _guarda(intencao, evidencia, caixa) == "ok"


def test_short_novo_recusado_sem_funding_verificado_e_kill_switch():
    # Derive a real short open under a test-only verified config, then
    # judge it under the live one: funding is not verified, so the
    # consumer refuses it. Nothing here flips that flag.
    carteira = Carteira(Config())
    queda = {"score": 30.0, "momentum_7d_pct": -12.0, "tendencia": 0.0,
             "volume": 0.0, "volatilidade": 0.0, "estabilidade": 0.0,
             "liquidez": 0.0}
    with patch("simulador.agente.pontuar", return_value=queda):
        _, sombra, caixa = _ciclo(
            carteira,
            [SeriePrecos("bitcoin", [200.0 - i * 2.0 for i in range(40)])],
            "take_profit", config=Config(funding_verificado=True),
            funding_rates={"bitcoin": 0.0001})
    (intencao, evidencia), = sombra["intencoes"]
    assert (intencao.lado, intencao.tipo, intencao.reduzir_apenas) == \
        ("vender", "short", False)
    assert Config().funding_verificado is False
    assert "shorts_suspended_funding_unverified" in \
        _guarda(intencao, evidencia, caixa)
    # Kill switch: openings stop, a close is never trapped.
    carteira2 = Carteira(Config())
    _, abertura, _ = _ciclo(carteira2, [SeriePrecos("bitcoin", ALTA)])
    (i_abre, e_abre), = abertura["intencoes"]
    assert "kill_switch_active" in _guarda(
        i_abre, e_abre, kill_switch_active=True)
    carteira3 = Carteira(Config())
    carteira3.posicoes["bitcoin"] = {"qtd": 4.0, "preco_medio": 100.0}
    carteira3.caixa_usd = 9_600.0
    _, fechamento, _ = _ciclo(
        carteira3, [SeriePrecos("bitcoin",
                                 [200.0 - i * 2.0 for i in range(40)])])
    (i_fecha, e_fecha), = fechamento["intencoes"]
    assert _guarda(i_fecha, e_fecha, kill_switch_active=True) == "ok"


def test_validade_vencida_ou_ausente_e_recusada_fechada():
    carteira = Carteira(Config())
    _, sombra, _ = _ciclo(carteira, [SeriePrecos("bitcoin", ALTA)])
    (intencao, _), = sombra["intencoes"]
    assert motivo_recusa_vigencia(intencao, AGORA) is None
    assert "vencido" in motivo_recusa_vigencia(
        intencao, "2026-12-17T19:00:00+00:00")
    with pytest.raises(ValueError, match="vencido"):
        para_testnet(intencao, agora="2026-12-17T19:00:00+00:00")
    sem_validade = IntencaoOrdem(
        id_cliente="x", moeda="bitcoin", lado="comprar", valor_usd=400.0,
        preco_referencia=100.0, reduzir_apenas=False)
    assert "sem validade" in motivo_recusa_vigencia(sem_validade, AGORA)


def test_projecao_recusa_o_que_teria_de_adivinhar():
    base = dict(id_cliente="x", moeda="bitcoin", lado="comprar",
                valor_usd=400.0, preco_referencia=100.0)
    with pytest.raises(ValueError, match="reduzir_apenas"):
        para_testnet(IntencaoOrdem(**base))  # undeclared: never guessed
    with pytest.raises(ValueError, match="sem simbolo"):
        para_testnet(IntencaoOrdem(**{**base, "moeda": "moeda-inventada"},
                                   reduzir_apenas=False))
    with pytest.raises(ValueError):
        IntencaoOrdem(**base, quantidade_alvo=-1.0)
    with pytest.raises(ValueError):
        IntencaoOrdem(**base, emitida_em=AGORA,
                      valida_ate="2026-12-17T17:00:00+00:00")


def test_divergencias_nomeadas_nunca_intencao_inventada():
    decisao = {"moeda": "bitcoin", "acao": "compra", "preco": 100.0,
               "motivo": "teste", "valor_usd": 400.0, "taxas_usd": 0.6}

    def sombra(decisoes, antes, depois):
        return intencoes_do_ciclo(
            modelo="controle", ciclo=1, agora=AGORA, decisoes=decisoes,
            posicoes_antes=antes, posicoes_depois=depois)

    # Quantity moved, no trade recorded.
    r = sombra([], {}, {"bitcoin": {"qtd": 1.0, "preco_medio": 100.0}})
    assert r["intencoes"] == [] and "sem trade" in r["divergencias"][0]["nota"]
    # Trade recorded, book unmoved.
    r = sombra([decisao], {}, {})
    assert r["intencoes"] == [] and "sem movimento" in r["divergencias"][0]["nota"]
    # Two trades in one coin: the book cannot separate the sizes.
    r = sombra([decisao, dict(decisao)], {},
               {"bitcoin": {"qtd": 7.988, "preco_medio": 100.0}})
    assert r["intencoes"] == [] and "2 trades" in r["divergencias"][0]["nota"]
    # Dollars that do not reconcile (e.g. sub-minimum dust deleted by
    # a tournament trim): the intent is kept, marked, both numbers shown.
    venda = {**decisao, "acao": "venda", "valor_usd": 90.0,
             "taxas_usd": 0.14}
    r = sombra([venda], {"bitcoin": {"qtd": 1.0, "preco_medio": 100.0}}, {})
    (intencao, evidencia), = r["intencoes"]
    assert intencao.quantidade_alvo == 1.0
    assert evidencia["equivalencia"] == "divergente"
    assert "90.14" in evidencia["nota"] and "100.00" in evidencia["nota"]


def test_fita_idempotente_e_ciclo_sem_trade_nao_escreve(tmp_path):
    caminho = tmp_path / "intencoes_sombra.csv"
    carteira = Carteira(Config())
    antes = deepcopy(carteira.posicoes)
    decisoes = rodar_ciclo([SeriePrecos("bitcoin", ALTA)], carteira,
                           Config(), agora=AGORA, ciclo=7)
    kw = dict(modelo="controle", ciclo=7, agora=AGORA, decisoes=decisoes,
              posicoes_antes=antes,
              posicoes_depois=deepcopy(carteira.posicoes),
              caixa_inicio_usd=10_000.0)
    assert registrar_intencoes_sombra(caminho, **kw)["gravadas"] == 1
    assert registrar_intencoes_sombra(caminho, **kw)["gravadas"] == 0
    with caminho.open(newline="", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    assert len(linhas) == 1
    assert linhas[0]["origem"] == "sombra_pos_ciclo"
    assert linhas[0]["guarda_testnet"] == "ok"
    assert linhas[0]["guarda_contexto"] == "caixa_do_inicio_do_ciclo"
    vazio = tmp_path / "outro.csv"
    assert registrar_intencoes_sombra(
        vazio, modelo="controle", ciclo=8, agora=AGORA, decisoes=[],
        posicoes_antes={}, posicoes_depois={},
        caixa_inicio_usd=10_000.0)["gravadas"] == 0
    assert not vazio.exists()


def test_ciclo_vivo_grava_a_fita_e_falha_da_sombra_nao_muda_nada(tmp_path):
    # End to end through main._rodar_uma_tese, twice on identical
    # input: once normal, once with the shadow exploding. Wallet,
    # history and evolution must be the same either way -- the shadow
    # observes the sample, it cannot endanger it.
    from simulador.main import _rodar_uma_tese

    def rodar(pasta):
        pasta.mkdir()
        _rodar_uma_tese([SeriePrecos("bitcoin", ALTA)], Config(),
                        pasta / "estado.json", pasta / "historico.csv",
                        pasta / "evolucao.csv", "controle", {}, AGORA)
        estado = json.loads((pasta / "estado.json").read_text())
        estado.pop("atualizado_em")
        return estado, (pasta / "historico.csv").read_text(), \
            (pasta / "evolucao.csv").read_text()

    normal = rodar(tmp_path / "normal")
    with (tmp_path / "normal" / "intencoes_sombra.csv").open(
            newline="", encoding="utf-8") as f:
        fita = list(csv.DictReader(f))
    assert len(fita) == 1 and fita[0]["acao_historico"] == "compra"
    assert fita[0]["equivalencia"] == "ok"
    with patch("simulador.intencoes_sombra.registrar_intencoes_sombra",
               side_effect=RuntimeError("sombra quebrada de proposito")):
        quebrado = rodar(tmp_path / "quebrado")
    assert quebrado == normal
    assert not (tmp_path / "quebrado" / "intencoes_sombra.csv").exists()
