"""Gate P0.2: price source recorded per coin per cycle, no mixing.

- Every fetched/synthetic series carries its source; a hand-built
  series is honestly "desconhecida", never attributed to a source.
- A cycle never mixes sources: CoinGecko fills only a cycle where
  Binance returned nothing at all; a coin Binance missed is skipped
  that cycle, not filled from another source.
- Every decision is stamped `fonte_preco`, and appending that new
  column to an old historico.csv migrates the schema (old rows keep
  their values, blank in the new column) instead of misaligning.
- The backtest preserves and reports the sources.
"""
import csv
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from simulador import main as main_mod
from simulador.agente import registrar_historico, rodar_ciclo
from simulador.backtest import rodar_backtest
from simulador.config import Config
from simulador.data import SeriePrecos, gerar_dados_sinteticos
from simulador.portfolio import Carteira


def _serie(moeda="bitcoin", fonte="binance", dias=40):
    return SeriePrecos(moeda=moeda,
                       precos=[100.0 + i * 0.5 for i in range(dias)],
                       fonte=fonte)


def test_synthetic_series_is_labelled_synthetic():
    series = gerar_dados_sinteticos(["bitcoin"], dias=5)
    assert series[0].fonte == "sintetico"


def test_hand_built_series_is_unknown_not_attributed():
    assert SeriePrecos("bitcoin", [1.0]).fonte == "desconhecida"


def test_cycle_never_mixes_sources():
    # Binance answers for one coin and misses the other: the missing
    # coin is skipped, CoinGecko is not even consulted.
    with patch.object(main_mod, "buscar_precos_binance",
                      return_value=[_serie("bitcoin")]) as binance, \
         patch.object(main_mod, "buscar_precos_coingecko") as gecko:
        series, _ = main_mod._carregar_series("bitcoin,ethereum", 40, False)
    assert [s.moeda for s in series] == ["bitcoin"]
    assert binance.called and not gecko.called


def test_coingecko_only_when_binance_returns_nothing():
    with patch.object(main_mod, "buscar_precos_binance", return_value=[]), \
         patch.object(main_mod, "buscar_precos_coingecko",
                      return_value=[_serie("bitcoin", fonte="coingecko")]) as gecko:
        series, _ = main_mod._carregar_series("bitcoin", 40, False)
    assert gecko.called
    assert series[0].fonte == "coingecko"


def test_every_decision_carries_its_price_source():
    carteira = Carteira(Config())
    decisoes = rodar_ciclo([_serie(fonte="binance")], carteira, Config(),
                           variante="controle", ciclo=1)
    assert decisoes
    assert all(d["fonte_preco"] == "binance" for d in decisoes)


def test_ruler_decisions_carry_their_price_source():
    carteira = Carteira(Config())
    decisoes = rodar_ciclo([_serie(fonte="coingecko")], carteira, Config(),
                           variante="buy_and_hold", ciclo=1)
    assert decisoes
    assert all(d["fonte_preco"] == "coingecko" for d in decisoes)


def test_historico_schema_migration_keeps_old_rows(tmp_path):
    caminho = tmp_path / "historico.csv"
    antiga = {"quando": "t0", "moeda": "bitcoin", "acao": "parado",
              "preco": 1.0, "score": 2.0, "motivo": "x, with comma",
              "taxas_usd": 0.0, "valor_usd": 0.0}
    registrar_historico(caminho, antiga)
    nova = dict(antiga, quando="t1", fonte_preco="binance")
    registrar_historico(caminho, nova)
    with caminho.open(encoding="utf-8", newline="") as f:
        linhas = list(csv.DictReader(f))
    assert len(linhas) == 2
    assert linhas[0]["motivo"] == "x, with comma"
    assert linhas[0]["fonte_preco"] == ""        # unknown, not invented
    assert linhas[1]["fonte_preco"] == "binance"
    # A later row without the new column still aligns (blank cell).
    registrar_historico(caminho, dict(antiga, quando="t2"))
    with caminho.open(encoding="utf-8", newline="") as f:
        linhas = list(csv.DictReader(f))
    assert len(linhas) == 3 and linhas[2]["fonte_preco"] == ""


def test_backtest_preserves_and_reports_sources():
    resultado = rodar_backtest([_serie(fonte="binance", dias=60)], Config())
    assert resultado["fontes_preco"] == {"bitcoin": "binance"}
    assert resultado["decisoes"]
    assert all(d["fonte_preco"] == "binance" for d in resultado["decisoes"])
