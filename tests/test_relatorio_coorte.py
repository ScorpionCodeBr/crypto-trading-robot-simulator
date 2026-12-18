"""Cohort report: not born, too early, same window, honest warnings."""
import json

from _coorte_fixture import A1, A2, gravar_livro, series

from simulador import relatorio_coorte
from simulador.config import Config
from simulador.coorte_robo import rodar_coorte


def test_before_the_first_cycle_it_says_not_born(tmp_path):
    r = relatorio_coorte.relatorio(tmp_path)
    assert r["nascida"] is False
    assert "Ainda não nasceu" in relatorio_coorte.texto(r)
    assert "US$" not in relatorio_coorte.texto(r)   # no invented number


def _coorte(tmp_path):
    ss = series()
    gravar_livro(tmp_path, ss, A1)
    rodar_coorte(ss, Config(), A1, None, None, tmp_path)
    ss = series(fator=0.8)
    gravar_livro(tmp_path, ss, A2)
    rodar_coorte(ss, Config(), A2, None, None, tmp_path)
    # A live tape for the secondary, warned comparison.
    (tmp_path / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd\n"
        f"{A1},5000,10100\n{A2},5000,9900\n", encoding="utf-8")
    return relatorio_coorte.relatorio(tmp_path)


def test_total_first_all_together_too_early_and_the_46_percent(tmp_path):
    r = _coorte(tmp_path)
    saida = relatorio_coorte.texto(r)
    assert saida.startswith("VALOR TOTAL DA COORTE (fictício)")
    assert r["capital_total_usd"] == 140_000.0
    assert len(r["teses"]) == 14
    assert "46,0%" in saida and "REFUSED" in saida      # PBO thin sample
    assert all("cedo demais" in t["veredito"] or "régua" in t["veredito"]
               for t in r["teses"].values())
    assert "provada" not in " ".join(
        t["veredito"] for t in r["teses"].values())
    assert r["saude"]["replay_divergente"] == []
    # Fees paid plus closing, beside the total.
    assert r["taxas_pagas_usd"] > 0 and r["taxa_fechamento_usd"] > 0
    assert r["valor_total_liquido_usd"] < r["valor_total_usd"]


def test_same_window_rulers_and_live_comparison_warned(tmp_path):
    r = _coorte(tmp_path)
    bh = r["teses"]["buy_and_hold"]
    assert bh["vs_buy_and_hold_pp"] == 0.0
    medias = r["teses"]["cruzamento_medias"]
    assert medias["vs_buy_and_hold_pp"] == round(
        medias["retorno_liquido_pct"] - bh["retorno_liquido_pct"], 2)
    assert medias["fechados"] > 0 and medias["drawdown_maximo_pct"] > 0
    viva = r["teses"]["controle"]["mesma_tese_viva"]
    assert viva["retorno_pct"] == round((9900 - 10100) / 10100 * 100, 2)
    assert "não é contrafactual limpo" in viva["aviso"]
    assert "não é contrafactual" in relatorio_coorte.texto(r)
    json.dumps(r)                       # --json must never explode


def test_verdict_floors_strong_defensive_discarded_inconclusive():
    reguas = {"buy_and_hold": {"valor_liquido_usd": 9000.0},
              "dca": {"valor_liquido_usd": 9500.0}}
    base = {"idade_dias": 40.0, "fechados": 30, "eventos": 0,
            "valor_liquido_usd": 10_500.0, "retorno_liquido_pct": 5.0,
            "drawdown_maximo_pct": 10.0}
    forte = relatorio_coorte._veredito("controle", base, reguas, {})
    assert "elegível" in forte and "forte" in forte
    assert "nunca provada" in forte
    defensiva = relatorio_coorte._veredito(
        "controle", {**base, "valor_liquido_usd": 9800.0,
                     "retorno_liquido_pct": -2.0}, reguas, {})
    assert "defensiva" in defensiva
    descartada = relatorio_coorte._veredito(
        "controle", {**base, "drawdown_maximo_pct": 25.0}, reguas, {})
    assert "descartada" in descartada and "drawdown" in descartada
    inconclusiva = relatorio_coorte._veredito(
        "reversao", {**base, "idade_dias": 181.0, "fechados": 3},
        reguas, {})
    assert "inconclusiva por raridade" in inconclusiva
    # Sitting in cash through a crash below the floor is not evidence.
    cedo = relatorio_coorte._veredito(
        "controle", {**base, "fechados": 0}, reguas, {})
    assert cedo.startswith("cedo demais")
