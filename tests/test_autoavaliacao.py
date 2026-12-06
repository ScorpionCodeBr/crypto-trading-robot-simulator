"""Testes da autoavaliação do agente (relatório para si mesmo)."""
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
    assert "tese" in texto.lower()
    assert "Acertos" in texto
    assert "Erros" in texto
    assert "USDC" in texto or "caixa" in texto.lower()


def test_sem_historico_nao_quebra(tmp_path: Path):
    saida = gerar_autoavaliacao(tmp_path / "nao_existe.csv", tmp_path / "nao_existe2.csv",
                                tmp_path / "autoavaliacao.md")
    assert saida.exists()
    assert "ficou parado" in saida.read_text(encoding="utf-8").lower()


def test_retorno_negativo_vira_erro_registrado(tmp_path: Path):
    evol = tmp_path / "evolucao.csv"
    evol.write_text("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,trades_total,taxas_acumuladas_usd\n"
                    "2026-12-06T00:00:00Z,2000.0,5000.0,-50.0,,0,0.0\n",
                    encoding="utf-8")
    saida = gerar_autoavaliacao(tmp_path / "h.csv", evol, tmp_path / "autoavaliacao.md")
    assert "Retorno negativo" in saida.read_text(encoding="utf-8")
