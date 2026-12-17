"""Synthetic demo of faithful shadow execution, data breakers and state
recovery. No network, no key, fictitious money, live state untouched
(everything happens in a temp directory).

    PYTHONPATH=src python examples/demo_execucao_fiel.py
"""
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from simulador.data import SeriePrecos
from simulador.estado_atomico import (
    carregar_com_recuperacao, escrever_json_atomico, registrar_checkpoint,
    replay_journal,
)
from simulador.execucao_simulada import (
    CondicoesMercado, ExecutorSombra, IntencaoOrdem, agregar_sombra,
    comparar_sombra,
)
from simulador.qualidade_dados import avaliar_ciclo
from simulador.rede import decidir

LIQUIDO = CondicoesMercado(preco_medio=100.0, spread_pct=0.0004,
                           volatilidade_diaria_pct=0.03,
                           volume_24h_usd=1e9, latencia_s=2.0)
ILIQUIDO = CondicoesMercado(preco_medio=100.0, spread_pct=0.012,
                            volatilidade_diaria_pct=0.12,
                            volume_24h_usd=200_000.0, latencia_s=30.0)


def intencao(id_, **kw):
    base = dict(id_cliente=id_, moeda="exemplo", lado="comprar",
                valor_usd=400.0, preco_referencia=100.0)
    return IntencaoOrdem(**{**base, **kw})


def main():
    print("== Ideal (live) vs faithful (shadow), synthetic ==")
    cenarios = [
        ("US$400 deep coin", intencao("a"), LIQUIDO),
        ("US$800 illiquid", intencao("b", valor_usd=800.0), ILIQUIDO),
        ("US$8,000 illiquid", intencao("c", valor_usd=8_000.0), ILIQUIDO),
        ("US$3 residual (live fills it)", intencao("d", valor_usd=3.0), LIQUIDO),
        ("partial depth", intencao("e"),
         CondicoesMercado(preco_medio=100.0, profundidade_usd=150.0)),
        ("stale signal", intencao("f", idade_sinal_s=3600.0), LIQUIDO),
        ("venue down", intencao("g"),
         CondicoesMercado(preco_medio=100.0, mercado_aberto=False)),
    ]
    linhas = []
    for nome, i, m in cenarios:
        linha = comparar_sombra(i, m)
        linhas.append(linha)
        print(f"{nome:32} {linha['status_fiel']:13} "
              f"faithful={(round(linha['preco_fiel'], 4) if linha['preco_fiel'] else '-'):>9} "
              f"delta=US$ {linha['delta_vs_ideal_usd']:+.2f} "
              f"({linha['delta_vs_ideal_pct']:+.3f}%)  {linha['motivo']}")
    print("summary:", agregar_sombra(linhas)["por_status"],
          "| shadow is OFF in the live cycle")

    print("\n== Timeout = unknown, never a failure ==")
    venue = ExecutorSombra()
    i = intencao("timeout-1")
    print("submit ->", venue.enviar(i, LIQUIDO, simular_timeout=True).status)
    print("query by id ->", venue.consultar("timeout-1").status)
    venue.enviar(i, LIQUIDO)
    print("blind resend -> real executions:", venue.execucoes_reais, "(not 2)")

    print("\n== Data breakers (shadow: records, blocks nothing) ==")
    agora = datetime(2026, 12, 17, 15, 0, tzinfo=timezone.utc)
    base = [100.0 + n * 0.5 for n in range(20)]
    series = [
        SeriePrecos("saudavel", base, "sintetico", base[-1]),
        SeriePrecos("crash-sem-confirmar", base, "sintetico", base[-1] * 0.5),
        SeriePrecos("crash-confirmado", base, "sintetico", base[-1] * 0.5),
        SeriePrecos("nan", base[:-1] + [float("nan")], "sintetico", 110.0),
        SeriePrecos("velha", base, "sintetico", base[-1]),
    ]
    ciclo = avaliar_ciclo(
        series, agora=agora,
        precos_outra_fonte={"crash-confirmado": base[-1] * 0.505},
        timestamps={"velha": (agora - timedelta(hours=9),
                              agora - timedelta(hours=12))},
        preco_stablecoin=0.94)
    for linha in ciclo.linhas_log():
        print(f"{linha['moeda']:20} {linha['estado']:12} "
              f"{linha['motivos'] or linha['alertas']}")

    print("\n== Rate limit / ban ==")
    for status, headers in [(429, {"Retry-After": "90"}),
                            (429, {"Retry-After": "3600"}),
                            (418, {"Retry-After": "600"})]:
        d = decidir(status, headers)
        print(status, "->", d.acao, f"{d.espera_s:.0f}s", "|", d.motivo)

    print("\n== Atomic state: crash mid-write, then recovery (temp dir) ==")
    with tempfile.TemporaryDirectory() as tmp:
        alvo = Path(tmp) / "estado.json"
        escrever_json_atomico(alvo, {"ciclos": 1, "caixa_usd": 10_000.0})
        escrever_json_atomico(alvo, {"ciclos": 2, "caixa_usd": 9_900.0})
        alvo.write_text('{"ciclos": 2, "caixa_us', encoding="utf-8")
        print("truncated state ->", carregar_com_recuperacao(alvo))
        journal = Path(tmp) / "journal.jsonl"
        for n in (1, 2, 3):
            registrar_checkpoint(journal, {"ciclos": n},
                                 quando=f"2026-12-17T1{n}:00:00+00:00")
        with open(journal, "a", encoding="utf-8") as f:
            f.write('{"seq": 4, "quan')
        print("journal replay ->", replay_journal(journal))


if __name__ == "__main__":
    main()
