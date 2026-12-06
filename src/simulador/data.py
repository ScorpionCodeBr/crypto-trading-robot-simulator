"""Coleta de preços.

Fonte 1: API pública do CoinGecko (sem chave).
Fonte 2: dados sintéticos, só para demonstração offline.

Nunca pede chave, senha ou carteira.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass
class SeriePrecos:
    moeda: str
    precos: list[float]  # preço de fechamento por dia, em USD


def gerar_dados_sinteticos(moedas: list[str], dias: int = 90, seed: int = 42) -> list[SeriePrecos]:
    """Gera séries fictícias com tendência + ruído, só para testar o simulador."""
    rng = random.Random(seed)
    series = []
    for moeda in moedas:
        preco = 100.0
        tendencia = rng.uniform(-0.002, 0.004)
        precos = []
        for _ in range(dias):
            preco *= math.exp(tendencia + rng.gauss(0, 0.03))
            precos.append(round(max(preco, 0.01), 2))
        series.append(SeriePrecos(moeda=moeda, precos=precos))
    return series


SIMBOLOS_BINANCE = {
    "bitcoin": "BTCUSDT",
    "ethereum": "ETHUSDT",
    "solana": "SOLUSDT",
    "cardano": "ADAUSDT",
    "chainlink": "LINKUSDT",
    "binancecoin": "BNBUSDT",
}


def buscar_precos_binance(moedas: list[str], dias: int = 90) -> list[SeriePrecos]:
    """Busca preços reais via API pública da Binance (sem login, sem chave).

    O preço da Binance É preço real de mercado: é o preço negociado
    na maior corretora do mundo. A CoinGecko, na verdade, calcula
    uma média entre várias corretoras — incluindo a Binance. Para
    tendência e momentum, a diferença entre as duas é mínima.
    Usa o endpoint público de dados (data-api.binance.vision),
    que aguenta muito mais chamadas que a CoinGecko gratuita.
    """
    import time

    import requests

    series = []
    for moeda in moedas:
        simbolo = SIMBOLOS_BINANCE.get(moeda)
        if not simbolo:
            continue
        url = "https://data-api.binance.vision/api/v3/klines"
        dados = None
        for tentativa in range(3):
            resp = requests.get(
                url, params={"symbol": simbolo, "interval": "1d", "limit": dias}, timeout=20
            )
            if resp.status_code in (429, 418):
                espera = int(resp.headers.get("Retry-After", 10 * (tentativa + 1)))
                print(f"Binance limitou {moeda}, esperando {espera}s (tentativa {tentativa + 1}/3)...")
                time.sleep(min(espera, 60))
                continue
            resp.raise_for_status()
            dados = resp.json()
            break
        if dados is None:
            print(f"Aviso: sem preços de {moeda} na Binance neste ciclo, pulando a moeda.")
            continue
        precos = [round(float(v[4]), 4) for v in dados]  # v[4] = preço de fechamento
        series.append(SeriePrecos(moeda=moeda, precos=precos))
        time.sleep(0.5)
    return series


def buscar_funding_rates(moedas: list[str]) -> dict[str, float]:
    """Busca a funding rate atual (por período de 8h) dos futuros da Binance.

    Fonte: endpoint público /fapi/v1/premiumIndex (sem login, sem chave),
    que devolve `lastFundingRate` — a taxa do último período de 8h.
    Taxa positiva: quem está comprado (long) paga a quem está vendido
    (short) — ou seja, short RECEBE. Taxa negativa: short PAGA.

    Limitação real: a Binance bloqueia esse endpoint por região. Se o
    servidor onde o agente roda não conseguir alcançar a Binance
    (como acontece nesta máquina), devolve {} e o ciclo registra
    "funding não apurado" no histórico — nunca inventa uma taxa e
    nunca falha o ciclo por causa disso.
    """
    import requests

    hosts = ["fapi.binance.com", "api1.binance.com", "api2.binance.com",
             "api3.binance.com"]
    rates: dict[str, float] = {}
    for moeda in moedas:
        simbolo = SIMBOLOS_BINANCE.get(moeda)
        if not simbolo:
            continue
        for host in hosts:
            try:
                resp = requests.get(
                    f"https://{host}/fapi/v1/premiumIndex",
                    params={"symbol": simbolo}, timeout=10)
                if resp.status_code != 200:
                    continue
                dados = resp.json()
                if "lastFundingRate" in dados:
                    rates[moeda] = float(dados["lastFundingRate"])
                    break
            except Exception:
                continue
        if moeda not in rates:
            print(f"Aviso: funding rate de {moeda} indisponível neste ciclo.")
    return rates


def buscar_precos_coingecko(moedas: list[str], dias: int = 90) -> list[SeriePrecos]:
    """Busca preços reais via CoinGecko. Requer internet e o pacote `requests`.

    A API gratuita limita chamadas (429). Por isso cada moeda tem
    3 tentativas com espera crescente, e uma moeda que continua
    bloqueada é pulada em vez de derrubar o ciclo inteiro.
    """
    import time

    import requests

    series = []
    for moeda in moedas:
        url = f"https://api.coingecko.com/api/v3/coins/{moeda}/market_chart"
        dados = None
        for tentativa in range(3):
            resp = requests.get(url, params={"vs_currency": "usd", "days": dias}, timeout=20)
            if resp.status_code == 429:
                espera = int(resp.headers.get("Retry-After", 10 * (tentativa + 1)))
                print(f"CoinGecko limitou {moeda} (429), esperando {espera}s (tentativa {tentativa + 1}/3)...")
                time.sleep(min(espera, 60))
                continue
            resp.raise_for_status()
            dados = resp.json()["prices"]
            break
        if dados is None:
            print(f"Aviso: sem preços de {moeda} neste ciclo (limite da CoinGecko), pulando a moeda.")
            continue
        precos = [round(p[1], 4) for p in dados]
        series.append(SeriePrecos(moeda=moeda, precos=precos))
        time.sleep(2)  # espaça as chamadas para não bater no limite
    return series
