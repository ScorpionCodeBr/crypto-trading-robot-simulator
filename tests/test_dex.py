"""Tests of the DEX module with mocked responses — no internet."""
from unittest.mock import Mock, patch

from simulador.dex import buscar_pares_por_busca, buscar_pares_por_token

RESPOSTA = {
    "pairs": [
        {
            "chainId": "solana",
            "dexId": "raydium",
            "pairAddress": "abc123",
            "baseToken": {"address": "tok123", "symbol": "PEPE"},
            "quoteToken": {"symbol": "SOL"},
            "priceUsd": "0.001",
            "liquidity": {"usd": 250000},
            "volume": {"h24": 50000},
            "marketCap": 1000000,
            "fdv": 1000000,
            "pairCreatedAt": 1700000000000,
            "txns": {"h24": {"buys": 100, "sells": 80}},
            "priceChange": {"h24": 12.5},
        }
    ]
}


def _mock_get(*args, **kwargs):
    resp = Mock()
    resp.json.return_value = RESPOSTA
    resp.raise_for_status.return_value = None
    return resp


@patch("requests.get", side_effect=_mock_get)
def test_busca_retorna_par_parseado(mock_get):
    pares = buscar_pares_por_busca("PEPE")
    assert len(pares) == 1
    par = pares[0]
    assert par.par == "PEPE/SOL"
    assert par.liquidez_usd == 250000
    assert par.volume_24h == 50000
    assert par.tx_24h == 180
    assert par.variacao_24h_pct == 12.5


@patch("requests.get", side_effect=_mock_get)
def test_busca_por_token(mock_get):
    pares = buscar_pares_por_token("tok123")
    assert pares[0].endereco_token == "tok123"


@patch("requests.get", side_effect=Exception("no network"))
def test_erro_de_rede_retorna_lista_vazia(mock_get):
    assert buscar_pares_por_busca("PEPE") == []


def test_busca_vazia_retorna_lista_vazia():
    assert buscar_pares_por_busca("   ") == []
    assert buscar_pares_por_token("") == []
