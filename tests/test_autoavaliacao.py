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
    assert "stayed idle" in saida.read_text(encoding="utf-8").lower()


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
