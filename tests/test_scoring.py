from simulador.data import SeriePrecos
from simulador.scoring import pontuar


def test_poucos_dados_tem_score_zero():
    assert pontuar(SeriePrecos("teste", [100.0] * 10))["score"] == 0.0


def test_score_entre_0_e_100():
    precos = [100 + i * 0.5 for i in range(60)]  # tendência de alta suave
    resultado = pontuar(SeriePrecos("teste", precos))
    assert 0 <= resultado["score"] <= 100
    assert resultado["score"] > 50  # alta suave deve pontuar bem


def test_volume_alto_aumenta_score():
    precos = [100 + i * 0.5 for i in range(60)]
    sem_volume = pontuar(SeriePrecos("teste", precos))
    com_volume = pontuar(SeriePrecos("teste", precos), volume_24h=5_000_000)
    assert com_volume["score"] >= sem_volume["score"]


def test_liquidez_baixa_penaliza_score():
    precos = [100 + i * 0.5 for i in range(60)]
    normal = pontuar(SeriePrecos("teste", precos))
    iliquido = pontuar(SeriePrecos("teste", precos), liquidez_usd=100)
    assert iliquido["score"] < normal["score"]
    assert iliquido["componentes"]["ajuste_liquidez"] == -10.0
