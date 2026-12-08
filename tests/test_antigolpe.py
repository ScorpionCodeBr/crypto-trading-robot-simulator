from simulador.antigolpe import RegrasAntiGolpe, avaliar_risco

PAR_BOM = {
    "liquidez_usd": 500_000,
    "volume_24h": 100_000,
    "idade_par_dias": 30,
    "variacao_24h_pct": 5.0,
    "market_cap": 10_000_000,
    "fdv": 10_000_000,
    "tx_24h": 500,
}


def test_par_bom_aprovado():
    resultado = avaliar_risco(PAR_BOM)
    assert resultado["aprovado"] is True
    assert resultado["motivos_reprovacao"] == []


def test_liquidez_baixa_reprova():
    par = {**PAR_BOM, "liquidez_usd": 500}
    resultado = avaliar_risco(par)
    assert resultado["aprovado"] is False
    assert any("liquidity" in m for m in resultado["motivos_reprovacao"])


def test_par_novo_reprova():
    par = {**PAR_BOM, "idade_par_dias": 0.1}
    assert avaliar_risco(par)["aprovado"] is False


def test_variacao_absurda_reprova():
    par = {**PAR_BOM, "variacao_24h_pct": 900}
    assert avaliar_risco(par)["aprovado"] is False


def test_dados_desconhecidos_geram_alerta_sem_reprovar_sozinhos():
    par = {"liquidez_usd": None, "volume_24h": None, "idade_par_dias": None,
           "variacao_24h_pct": 0, "market_cap": 0, "fdv": 0, "tx_24h": 100}
    resultado = avaliar_risco(par)
    assert resultado["alertas"]  # there are warnings
    assert "safe" not in resultado["aviso"].lower() or "NOT" in resultado["aviso"]


def test_regras_personalizadas():
    regras = RegrasAntiGolpe(liquidez_minima_usd=1_000_000)
    assert avaliar_risco(PAR_BOM, regras)["aprovado"] is False
