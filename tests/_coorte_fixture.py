"""Shared offline fixtures for the simulated robot cohort tests.

Labelled synthetic series in the cycle's own shape (40 closed closes
plus a live execution price, the primary source label the birth rule
reads) and a recorded top-of-book tape written the way
livro_sombra writes it. Nothing here is market evidence, nothing
touches a network, and the cohort under test only ever sees tmp dirs.
"""
import csv
from pathlib import Path

from simulador.data import SIMBOLOS_BINANCE, SeriePrecos

MOEDAS = list(SIMBOLOS_BINANCE)[:20]
A1 = "2026-12-19T00:00:00+00:00"
A2 = "2026-12-19T01:00:00+00:00"
A3 = "2026-12-19T02:00:00+00:00"

_CAMPOS = ["quando", "moeda", "simbolo", "estado", "bid", "ask", "mid",
           "spread_pct", "spread_bps", "bid_qtd", "ask_qtd",
           "profundidade_topo_usd", "preco_execucao_ciclo",
           "desvio_mid_vs_execucao_pct", "fonte", "motivo"]


def series(fator=1.0, fonte="binance"):
    saida = []
    for i, moeda in enumerate(MOEDAS):
        base = 50.0 * (i + 1)
        precos = [round(base * (1 + 0.004 * ((j % 9) - 4))
                        * (1 + 0.001 * j if i % 3 else 1 - 0.0005 * j), 6)
                  for j in range(40)]
        saida.append(SeriePrecos(moeda, precos, fonte=fonte,
                                 preco_atual=round(precos[-1] * fator, 6)))
    return saida


def gravar_livro(state, ss, agora, desvio=0.001, spread=0.0002,
                 moedas=None):
    caminho = Path(state) / "livro_sombra.csv"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = not caminho.exists()
    with caminho.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if novo:
            w.writerow(_CAMPOS)
        for s in ss:
            if moedas is not None and s.moeda not in moedas:
                continue
            mid = s.preco_execucao * (1 + desvio)
            w.writerow([agora, s.moeda, SIMBOLOS_BINANCE[s.moeda], "ok",
                        mid * (1 - spread / 2), mid * (1 + spread / 2),
                        mid, spread, spread * 10000, 1, 1, 10,
                        s.preco_execucao, desvio, "binance", "fixture"])
