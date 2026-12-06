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
