"""Dead-man's switch (S20/R12 alerts half): silence exits non-zero.

Oracle: timestamps placed by hand against a fixed 'now' -- the
expected status and exit code are read off the clock arithmetic in
each test's comment, not recomputed with the module's own formulas.
"""
from datetime import datetime, timezone
from pathlib import Path

from simulador.alerta_ciclo import main, verificar

AGORA = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
CABECALHO = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
             "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n")


def _evolucao(tmp_path: Path, instantes: list[str]) -> Path:
    caminho = tmp_path / "evolucao.csv"
    linhas = "".join(f"{i},10000,10000,0.0,,0,0.0,0.0\n"
                     for i in instantes)
    caminho.write_text(CABECALHO + linhas, encoding="utf-8")
    return caminho


def test_ciclo_recente_passa(tmp_path):
    # Last cycle 11:25, now 12:00 -> 35 minutes of silence: healthy.
    saude = verificar(_evolucao(tmp_path, [
        "2026-12-20T09:25:00+00:00", "2026-12-20T10:25:00+00:00",
        "2026-12-20T11:25:00+00:00"]), AGORA)
    assert saude["status"] == "ok" and saude["codigo"] == 0
    assert "conferir" not in saude


def test_atrasado_alerta_1(tmp_path):
    # Last cycle 08:30, now 12:00 -> 3.5h: past the 2.5h late line,
    # short of the 6h dead line.
    saude = verificar(_evolucao(
        tmp_path, ["2026-12-20T08:30:00+00:00"]), AGORA)
    assert saude["status"] == "atrasado" and saude["codigo"] == 1
    assert "What to check" in saude["conferir"]


def test_morto_alerta_2(tmp_path):
    # Last cycle the previous evening -> 16h of silence: dead.
    saude = verificar(_evolucao(
        tmp_path, ["2026-12-19T20:00:00+00:00"]), AGORA)
    assert saude["status"] == "morto" and saude["codigo"] == 2
    # The alert must not send the reader only to the scheduler: a
    # total price-source outage also reads as silence.
    assert "No prices this cycle" in saude["conferir"]


def test_sem_dados_e_ilegivel_nunca_passam(tmp_path):
    vazio = verificar(_evolucao(tmp_path, []), AGORA)
    assert vazio["status"] == "sem_dados" and vazio["codigo"] == 2
    ausente = verificar(tmp_path / "nao-existe.csv", AGORA)
    assert ausente["status"] == "ilegivel" and ausente["codigo"] == 2


def test_futuro_e_problema_de_relogio(tmp_path):
    saude = verificar(_evolucao(
        tmp_path, ["2026-12-20T15:00:00+00:00"]), AGORA)
    assert saude["status"] == "relogio" and saude["codigo"] == 1


def test_linha_podre_e_nomeada_nao_escondida(tmp_path):
    saude = verificar(_evolucao(tmp_path, [
        "isto-nao-e-data", "2026-12-20T11:25:00+00:00"]), AGORA)
    assert saude["codigo"] == 0
    assert saude["linhas_sem_instante_valido"] == 1


def test_cli_devolve_o_codigo_e_diz_o_limite(tmp_path, capsys):
    caminho = _evolucao(tmp_path, ["2026-12-19T20:00:00+00:00"])
    codigo = main(["--evolucao", str(caminho),
                   "--agora", "2026-12-20T12:00:00+00:00"])
    saida = capsys.readouterr().out
    assert codigo == 2
    assert "ALERT" in saida and "thresholds" in saida
    assert "Paper trading only" in saida


def test_registro_vivo_e_legivel_e_nao_e_tocado():
    # The real committed record, judged at its own last cycle + 1h
    # would need the module's reading; instead: it parses, every row
    # has a valid instant, and checking mutates nothing.
    caminho = Path("state/evolucao.csv")
    if not caminho.exists():
        return  # clean checkout without state: nothing to rehearse
    antes = caminho.read_bytes()
    saude = verificar(caminho, AGORA)
    assert saude["status"] in {"ok", "atrasado", "morto", "relogio"}
    assert saude["linhas_sem_instante_valido"] == 0
    assert caminho.read_bytes() == antes
