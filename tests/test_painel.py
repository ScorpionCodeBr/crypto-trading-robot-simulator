"""Unified panel on synthetic state: exact fees, labels, no mutation."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from simulador.painel import coletar_painel, formatar

AGORA = datetime(2026, 12, 17, 16, 0, tzinfo=timezone.utc)


def _modelo(pasta: Path, estado, evolucao, historico):
    pasta.mkdir(parents=True)
    (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    (pasta / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
        "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n"
        + "\n".join(evolucao) + "\n", encoding="utf-8")
    (pasta / "historico.csv").write_text(
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd,fonte_preco\n"
        + "\n".join(historico) + "\n", encoding="utf-8")


def _estado(tmp_path):
    state = tmp_path / "state"
    _modelo(state,
            {"caixa_usd": 9000.0, "ciclos": 3, "trades": 2,
             "funding_acumulado_usd": 0.5,
             "posicoes": {"bitcoin": {"qtd": 0.02, "preco_medio": 50000},
                          "ethereum": {"qtd": -0.5, "preco_medio": 2000,
                                       "tipo": "short"}}},
            ["2026-12-17T13:00:00+00:00,9000,10000,0,,2,3.0,0.5",
             "2026-12-17T14:00:00+00:00,9000,9500,-5,,2,3.0,0.5",
             "2026-12-17T15:00:00+00:00,9000,9900,-1,,2,3.0,0.5"],
            ["2026-12-17T15:00:00+00:00,bitcoin,parado,50000,50,x,0,0,fonte",
             "2026-12-17T15:00:00+00:00,ethereum,parado,2000,50,x,0,0,fonte",
             # historical settlement price: must NOT be used to close
             "2026-12-17T15:00:00+00:00,ethereum,funding_correcao,9999,0,x,0,0,fonte"])
    # pre-P0.5 residue shape: positions, zero trades, zero fees
    _modelo(state / "sleeves" / "reversao",
            {"caixa_usd": 2000.0, "ciclos": 3, "trades": 0,
             "funding_acumulado_usd": 0.0,
             "posicoes": {"bitcoin": {"qtd": 0.16, "preco_medio": 50000}}},
            ["2026-12-17T15:00:00+00:00,2000,10000,0,,0,0.0,0.0"],
            ["2026-12-17T15:00:00+00:00,bitcoin,parado,50000,50,x,0,0,fonte"])
    return state


def test_total_first_exact_fees_drawdown_and_labels(tmp_path):
    p = coletar_painel(_estado(tmp_path), agora=AGORA)
    assert p["valor_total_usd"] == 19900.0
    assert p["capital_inicial_total_usd"] == 20000.0
    c = p["modelos"][0]
    # long 0.02x50000=1000 x0.15% = 1.50 ; short 0.5x2000=1000 x0.10% = 1.00
    assert c["taxa_fechamento_usd"] == 2.50
    assert c["taxas_pagas_usd"] == 3.0 and c["drawdown_max_pct"] == 5.0
    assert c["shorts_abertos"] == 1 and p["marca_pnl_short"]
    assert "pré-P0.5" in p["modelos"][1]["avisos"][0]
    assert p["saude"]["idade_ultimo_ciclo_horas"] == 1.0
    assert not p["saude"]["ciclo_atrasado"]
    texto = formatar(p)
    assert texto.startswith("VALOR TOTAL (fictício): US$ 19,900.00")
    assert "NÃO são comparáveis" in texto
    assert "promessa de lucro" in texto


def test_missing_price_is_unknown_never_zero(tmp_path):
    state = _estado(tmp_path)
    h = state / "historico.csv"
    h.write_text("\n".join(l for l in h.read_text().splitlines()
                           if "ethereum,parado" not in l) + "\n")
    p = coletar_painel(state, agora=AGORA)
    assert p["modelos"][0]["taxa_fechamento_usd"] is None
    assert p["taxa_fechamento_total_usd"] is None
    assert "n/d" in formatar(p)


def test_stale_cycle_and_no_mutation(tmp_path):
    state = _estado(tmp_path)
    antes = {str(f): hashlib.sha256(f.read_bytes()).hexdigest()
             for f in sorted(state.rglob("*")) if f.is_file()}
    p = coletar_painel(state, agora=datetime(2026, 12, 18, 16, 0,
                                             tzinfo=timezone.utc))
    assert p["saude"]["ciclo_atrasado"] and "ATRASADO" in formatar(p)
    depois = {str(f): hashlib.sha256(f.read_bytes()).hexdigest()
              for f in sorted(state.rglob("*")) if f.is_file()}
    assert antes == depois
