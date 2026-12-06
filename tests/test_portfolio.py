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
    carteira.verificar_stop({"bitcoin": 80.0})  # -20%, abaixo do stop de 15%
    assert "bitcoin" not in carteira.posicoes
