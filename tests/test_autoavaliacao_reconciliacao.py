"""Self-assessment reconciliation (hidden-client audit, 2026-12-18).

The live report said "Decisions: 5057 (buys: 3, sells: 3, shorts: 5,
idle: 3754)" -- parts summing to 3,765, the rest being funding and
correction ledger rows -- "Cycles recorded: 328" against a state
counter of 329, and "USDC reserve preserved: US$ 10,849.90" in a
US$ 10,000 wallet whose cash included short sale proceeds owed back.
Every fixture below is synthetic and labelled as such by construction;
no live state is read or written.
"""
import json
from pathlib import Path

from simulador.autoavaliacao import gerar_autoavaliacao

CAB_H = "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd,fonte_preco\n"
CAB_E = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
         "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n")


def _gerar(tmp_path: Path, historico: str, evolucao: str,
           estado: dict | None = None) -> str:
    (tmp_path / "historico.csv").write_text(CAB_H + historico, encoding="utf-8")
    (tmp_path / "evolucao.csv").write_text(CAB_E + evolucao, encoding="utf-8")
    if estado is not None:
        (tmp_path / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    return gerar_autoavaliacao(
        tmp_path / "historico.csv", tmp_path / "evolucao.csv",
        tmp_path / "autoavaliacao.md").read_text(encoding="utf-8")


def test_funding_e_correcao_sao_livro_nao_decisao(tmp_path):
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,bitcoin,short,100.0,30.0,synthetic,0.8,800.0,x\n"
        "2026-01-01T01:00:00+00:00,bitcoin,parado,90.0,30.0,synthetic,0.0,0.0,x\n"
        "2026-01-01T01:00:00+00:00,bitcoin,funding,0.0,0.0,synthetic,0.0,0.01,x\n"
        "2026-01-01T01:00:00+00:00,bitcoin,funding_correcao,50.0,0.0,synthetic,0.0,-0.02,x\n"
        "2026-01-01T01:00:00+00:00,bitcoin,acao_futura,0.0,0.0,synthetic,0.0,0.0,x\n",
        "2026-01-01T00:00:00+00:00,10799.2,9999.2,-0.01,bitcoin,1,0.8,0.0\n"
        "2026-01-01T01:00:00+00:00,10799.2,10079.2,0.79,bitcoin,1,0.8,0.0\n",
        estado={"caixa_usd": 10799.2, "ciclos": 2, "posicoes": {
            "bitcoin": {"qtd": -8.0, "preco_medio": 100.0, "tipo": "short"}}})
    # The parenthesis sums to the headline, and headline + ledger is
    # every history row -- including an action this code never heard of.
    assert "Decisions: 2 (buys: 0, sells: 0, shorts: 1, idle: 1)" in texto
    assert "Ledger rows, not decisions: 3" in texto
    assert "acao_futura: 1" in texto and "funding_correcao: 1" in texto
    assert "decisions + ledger = 5 history rows" in texto
    assert "Cycles recorded: 2 (history and evolution agree)" in texto


def test_caixa_de_short_nao_e_reserva_livre(tmp_path):
    # Same synthetic wallet: US$ 10,799.20 gross cash, 8 units short,
    # last cycle price 90 (the correction row's settlement price of 50,
    # under the same timestamp, must not rewind it).  Owed: 720.00;
    # free: 10,079.20 -- the reserve line quotes the free number only.
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,bitcoin,short,100.0,30.0,synthetic,0.8,800.0,x\n"
        "2026-01-01T01:00:00+00:00,bitcoin,parado,90.0,30.0,synthetic,0.0,0.0,x\n"
        "2026-01-01T01:00:00+00:00,bitcoin,funding_correcao,50.0,0.0,synthetic,0.0,-0.02,x\n",
        "2026-01-01T01:00:00+00:00,10799.2,10079.2,0.79,bitcoin,1,0.8,0.0\n",
        estado={"caixa_usd": 10799.2, "ciclos": 2, "posicoes": {
            "bitcoin": {"qtd": -8.0, "preco_medio": 100.0, "tipo": "short"}}})
    assert "US$ 10,799.20 gross, of which US$ 720.00 is owed" in texto
    assert "sale proceeds at entry: US$ 800.00" in texto
    assert "free cash US$ 10,079.20, before buyback fees" in texto
    assert "reserve preserved: US$ 10,079.20 of free cash" in texto
    assert "reserve preserved: US$ 10,799.20" not in texto
    assert "provisional" in texto  # short P&L mark stays


def test_reserva_julgada_pelo_caixa_livre_nao_pelo_bruto(tmp_path):
    # Gross cash passes 20% easily; free cash does not.  The old line
    # celebrated this wallet.
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,bitcoin,short,100.0,30.0,synthetic,0.0,8000.0,x\n",
        "2026-01-01T00:00:00+00:00,9000.0,1000.0,-90.0,bitcoin,1,0.0,0.0\n",
        estado={"caixa_usd": 9000.0, "posicoes": {
            "bitcoin": {"qtd": -80.0, "preco_medio": 100.0, "tipo": "short"}}})
    assert "CRITICAL ERROR: free USDC cash of US$ 1,000.00" in texto
    assert "reserve preserved" not in texto


def test_ciclo_sem_linha_de_evolucao_e_nomeado_nao_maquiado(tmp_path):
    # The live shape: a first cycle of idle rows before any evolution
    # row existed.  Both counts are printed and the timestamp named.
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,bitcoin,parado,100.0,50.0,synthetic,0.0,0.0,x\n"
        "2026-01-01T05:00:00+00:00,bitcoin,parado,100.0,50.0,synthetic,0.0,0.0,x\n",
        "2026-01-01T05:00:00+00:00,10000.0,10000.0,0.0,,0,0.0,0.0\n")
    assert "2 cycle(s) with decisions in the history" in texto
    assert "1 evolution row(s)" in texto
    assert ("1 cycle(s) ran with no evolution row recorded "
            "(2026-01-01T00:00:00+00:00)") in texto


def test_evolucao_orfa_e_duplicada_tambem_aparecem(tmp_path):
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,bitcoin,parado,100.0,50.0,synthetic,0.0,0.0,x\n",
        "2026-01-01T00:00:00+00:00,10000.0,10000.0,0.0,,0,0.0,0.0\n"
        "2026-01-01T00:00:00+00:00,10000.0,10000.0,0.0,,0,0.0,0.0\n"
        "2026-01-01T09:00:00+00:00,10000.0,10000.0,0.0,,0,0.0,0.0\n")
    assert "1 evolution row(s) have no decision rows" in texto
    assert "1 duplicated evolution timestamp(s)" in texto


def test_sem_estado_com_short_reserva_nao_verificada(tmp_path):
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,bitcoin,short,100.0,30.0,synthetic,0.8,800.0,x\n",
        "2026-01-01T00:00:00+00:00,10799.2,9999.2,-0.01,bitcoin,1,0.8,0.0\n")
    assert "cannot be separated from free cash" in texto
    assert "reserve NOT verified" in texto
    assert "reserve preserved" not in texto


def test_estado_corrompido_ou_de_outro_momento_nao_quebra_nem_mistura(tmp_path):
    # This report runs inside the live cycle: corrupt state degrades
    # the line, it never ends the cycle.
    (tmp_path / "estado.json").write_text("{not json", encoding="utf-8")
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,bitcoin,short,100.0,30.0,synthetic,0.8,800.0,x\n",
        "2026-01-01T00:00:00+00:00,10799.2,9999.2,-0.01,bitcoin,1,0.8,0.0\n")
    assert "reserve NOT verified" in texto
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,bitcoin,short,100.0,30.0,synthetic,0.8,800.0,x\n",
        "2026-01-01T00:00:00+00:00,10799.2,9999.2,-0.01,bitcoin,1,0.8,0.0\n",
        estado={"caixa_usd": 5000.0, "posicoes": {
            "bitcoin": {"qtd": -8.0, "preco_medio": 100.0}}})
    assert "not from the same moment" in texto
    assert "reserve preserved" not in texto


def test_short_legado_sem_linha_de_abertura_marca_e_separa(tmp_path):
    # Legacy wallets hold shorts the history never opened: the state
    # alone must trigger the provisional mark and the cash split, and
    # a coin with no recorded price is valued at entry, said so.
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,ethereum,parado,10.0,50.0,synthetic,0.0,0.0,x\n",
        "2026-01-01T00:00:00+00:00,10800.0,10000.0,0.0,bitcoin,0,0.0,0.0\n",
        estado={"caixa_usd": 10800.0, "posicoes": {
            "bitcoin": {"qtd": -8.0, "preco_medio": 100.0, "tipo": "short"}}})
    assert "provisional" in texto
    assert "US$ 800.00 is owed" in texto
    assert "no recorded price for bitcoin, valued at entry" in texto


def test_carteira_sem_short_continua_simples(tmp_path):
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,bitcoin,compra,100.0,80.0,synthetic,0.6,400.0,x\n",
        "2026-01-01T00:00:00+00:00,9600.0,9999.4,-0.01,bitcoin,1,0.6,0.0\n",
        estado={"caixa_usd": 9600.0, "posicoes": {
            "bitcoin": {"qtd": 3.994, "preco_medio": 100.0}}})
    assert "no open short" in texto
    assert "Ledger rows" not in texto
    assert "reserve preserved: US$ 9,600.00 of free cash" in texto
    assert "provisional" not in texto


def test_contador_legado_acima_dos_arquivos_e_nomeado(tmp_path):
    texto = _gerar(
        tmp_path,
        "2026-01-01T00:00:00+00:00,bitcoin,parado,100.0,50.0,synthetic,0.0,0.0,x\n",
        "2026-01-01T00:00:00+00:00,10000.0,10000.0,0.0,,0,0.0,0.0\n",
        estado={"caixa_usd": 10000.0, "ciclos": 6, "posicoes": {}})
    assert "the wallet state counter says 6, 5 cycle(s) with no rows" in texto
