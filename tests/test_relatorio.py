from simulador.backtest import rodar_backtest
from simulador.data import gerar_dados_sinteticos
from simulador.relatorio import gerar_relatorio
from simulador.scoring import pontuar


def test_relatorio_gera_html(tmp_path):
    series = gerar_dados_sinteticos(["bitcoin"], dias=90)
    scores = [pontuar(s) for s in series]
    resultado = rodar_backtest(series)
    caminho = gerar_relatorio(scores, resultado, caminho=tmp_path / "relatorio.html")
    texto = caminho.read_text(encoding="utf-8")
    assert "Trader Simulator" in texto
    assert "bitcoin" in texto
    assert "Not a forecast" in texto
