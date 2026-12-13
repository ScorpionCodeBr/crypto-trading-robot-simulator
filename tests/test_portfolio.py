from simulador.config import Config
from simulador.portfolio import Carteira


def test_compra_respeita_score_minimo():
    carteira = Carteira(config=Config())
    assert carteira.comprar("bitcoin", 100.0, score=10.0) is False
    assert carteira.comprar("bitcoin", 100.0, score=80.0) is True
    assert carteira.caixa_usd < 10_000


def test_stop_vende_quando_cai_muito():
    carteira = Carteira(config=Config())
    carteira.comprar("bitcoin", 100.0, score=80.0)
    carteira.verificar_stop({"bitcoin": 80.0})  # -20%, below the 15% stop
    assert "bitcoin" not in carteira.posicoes


def test_recompra_nao_fura_teto_por_moeda():
    # Regression (adversarial review 2026-12-09, C2): the weekly
    # backtest re-bought open positions at full size, stacking slices
    # past the per-coin cap with a stale average price.
    carteira = Carteira(config=Config())  # cap: 4% of US$ 10,000 = US$ 400
    assert carteira.comprar("bitcoin", 100.0, score=80.0) is True
    caixa_apos_primeira = carteira.caixa_usd
    assert carteira.comprar("bitcoin", 200.0, score=80.0) is False
    assert carteira.caixa_usd == caixa_apos_primeira
    assert carteira.posicoes["bitcoin"]["preco_medio"] == 100.0
    assert len(carteira.trades) == 1


def test_topup_parcial_atualiza_preco_medio():
    carteira = Carteira(config=Config())
    carteira.caixa_usd = 2_300.0  # reserve floor US$ 2,000: only US$ 300 free
    assert carteira.comprar("bitcoin", 100.0, score=80.0) is True
    carteira.caixa_usd = 10_000.0
    # Headroom to the US$ 400 cap is US$ 100, bought at 200.
    assert carteira.comprar("bitcoin", 200.0, score=80.0) is True
    pos = carteira.posicoes["bitcoin"]
    taxa_pct = 0.0015
    esperado = ((300 * (1 - taxa_pct)) + (100 * (1 - taxa_pct))) / (
        300 * (1 - taxa_pct) / 100 + 100 * (1 - taxa_pct) / 200)
    assert abs(pos["preco_medio"] - esperado) < 1e-6
    assert 100.0 < pos["preco_medio"] < 200.0
    # Now at the cap: a third buy is refused.
    assert carteira.comprar("bitcoin", 200.0, score=80.0) is False


def test_compra_respeita_piso_da_reserva():
    carteira = Carteira(config=Config(max_moedas=25))
    for i in range(20):  # 20 x US$ 400 = US$ 8,000; reserve is US$ 2,000
        assert carteira.comprar(f"moeda{i}", 100.0, score=80.0) is True
    assert carteira.caixa_usd == 2_000.0
    assert carteira.comprar("moeda20", 100.0, score=80.0) is False
    assert carteira.caixa_usd == 2_000.0


def test_compra_recusada_com_short_aberto():
    carteira = Carteira(config=Config())
    assert carteira.abrir_short("bitcoin", 100.0, score=40.0) is True
    assert carteira.comprar("bitcoin", 90.0, score=80.0) is False
    assert carteira.posicoes["bitcoin"]["qtd"] < 0
