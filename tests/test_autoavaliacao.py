"""Tests of the agent's self-assessment (a report to itself)."""
from pathlib import Path

from simulador.autoavaliacao import gerar_autoavaliacao


def test_gera_arquivo_com_tese_acertos_e_erros(tmp_path: Path):
    hist = tmp_path / "historico.csv"
    hist.write_text("quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
                    "2026-12-06T00:00:00Z,cardano,compra,1.0,80.0,ok,14.8,1600.0\n",
                    encoding="utf-8")
    evol = tmp_path / "evolucao.csv"
    evol.write_text("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,trades_total,taxas_acumuladas_usd\n"
                    "2026-12-06T00:00:00Z,8400.0,9985.2,-0.15,cardano,1,14.8\n",
                    encoding="utf-8")
    saida = gerar_autoavaliacao(hist, evol, tmp_path / "autoavaliacao.md")
    texto = saida.read_text(encoding="utf-8")
    assert "thesis" in texto.lower()
    assert "Wins" in texto
    assert "Mistakes" in texto
    assert "USDC" in texto or "cash" in texto.lower()


def test_sem_historico_nao_quebra(tmp_path: Path):
    saida = gerar_autoavaliacao(tmp_path / "nao_existe.csv", tmp_path / "nao_existe2.csv",
                                tmp_path / "autoavaliacao.md")
    assert saida.exists()
    texto = saida.read_text(encoding="utf-8")
    # 2026-12-18: missing files used to read as a quiet wallet
    # ("stayed idle, return 0.0%, reserve preserved"). They are a
    # named evidence problem now; no number is invented.
    assert "no history file was found" in texto
    assert "stayed idle with no strong signal" not in texto
    assert "Return NOT verified" in texto


def test_retorno_negativo_vira_erro_registrado(tmp_path: Path):
    evol = tmp_path / "evolucao.csv"
    evol.write_text("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,trades_total,taxas_acumuladas_usd\n"
                    "2026-12-06T00:00:00Z,2000.0,5000.0,-50.0,,0,0.0\n",
                    encoding="utf-8")
    saida = gerar_autoavaliacao(tmp_path / "h.csv", evol, tmp_path / "autoavaliacao.md")
    assert "Negative return" in saida.read_text(encoding="utf-8")


def test_shorts_contam_e_taxas_nao_sao_modelo_antigo(tmp_path: Path):
    hist = tmp_path / "historico.csv"
    hist.write_text("quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
                    "2026-12-06T00:00:00Z,bitcoin,short,100.0,30.0,ok,0.8,800.0\n",
                    encoding="utf-8")
    evol = tmp_path / "evolucao.csv"
    evol.write_text("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,trades_total,taxas_acumuladas_usd\n"
                    "2026-12-06T00:00:00Z,10799.2,9999.2,-0.01,bitcoin,1,0.8\n",
                    encoding="utf-8")
    texto = gerar_autoavaliacao(hist, evol, tmp_path / "autoavaliacao.md").read_text(encoding="utf-8")
    assert "shorts: 1" in texto
    assert "stayed idle" not in texto.lower()
    assert "0.8% + US$ 2" not in texto
    assert "Binance-model fees" in texto


def test_take_profit_e_acerto_e_limiar_nao_e_fixo(tmp_path: Path):
    hist = tmp_path / "historico.csv"
    hist.write_text(
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
        "2026-12-13T00:00:00Z,litecoin,compra,40.07,60.8,score 60.8 >= 60.0,0.6,400.0\n"
        "2026-12-15T00:00:00Z,bitcoin,venda,44568.99,0.0,take-profit: gain of 10% on the short,0.72,81.26\n"
        "2026-12-13T16:47:10Z,stellar,venda,0.1227,54.7,score fell to 54.7 (< 55.0),0.6,385.6\n",
        encoding="utf-8")
    evol = tmp_path / "evolucao.csv"
    evol.write_text("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,trades_total,taxas_acumuladas_usd\n"
                    "2026-12-15T00:00:00Z,11555.15,10092.77,0.93,litecoin,3,1.92\n",
                    encoding="utf-8")
    texto = gerar_autoavaliacao(hist, evol, tmp_path / "autoavaliacao.md").read_text(encoding="utf-8")
    assert "score >= 75" not in texto
    assert "cutoff of 75" not in texto
    assert "1 sell(s) by take-profit" in texto
    assert "1 sell(s) — each is a thesis that broke" in texto
