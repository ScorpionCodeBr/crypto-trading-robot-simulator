"""The cohort execution account closes, with the mid parcel named.

Synthetic, labeled fills only -- nothing here is market evidence.
The real defect (2026-12-18, the cohort's live birth): fees plus
spread/impact/latency missed the value difference by the signed
distance between the book mid and the reference price, which no
line named. These tests pin the sign on both sides of both
directions, the closing account to the cent on the page and to the
declared tolerance at 4 decimals, and the unchanged reading when
there is nothing to account for.
"""
import json
import re

from _coorte_fixture import A1, A2, gravar_livro, series

from simulador import relatorio_coorte
from simulador.config import Config
from simulador.coorte_robo import rodar_coorte

_PARCELAS = ("taxas_usd", "custo_spread_usd", "custo_impacto_usd",
             "custo_latencia_usd", "diferenca_mid_referencia_usd",
             "residuo_arredondamento_usd")


def _fill(lado, mid, *, referencia=100.0, quantidade=10.0, taxa=1.0,
          spread=0.5, impacto=0.2, latencia=0.3, residuo=0.0):
    """One coherent synthetic fill: the booked cents are the reference
    value moved by every parcel, so the account has a known answer."""
    sinal = 1.0 if lado == "comprar" else -1.0
    curto = (sinal * quantidade * (mid - referencia)
             + spread + impacto + latencia + residuo)
    return {"tipo": "fill", "lado": lado, "mid": mid,
            "preco_referencia": referencia, "quantidade": quantidade,
            "valor_executado_usd": round(
                quantidade * referencia + sinal * curto, 2),
            "taxa_usd": taxa, "custo_spread_usd": spread,
            "custo_impacto_usd": impacto, "custo_latencia_usd": latencia}


def _fecha(conta):
    assert abs(sum(conta[c] for c in _PARCELAS) - conta["total_usd"]) \
        <= conta["tolerancia_arredondamento_usd"]


def test_mid_parcel_sign_buy_and_sell_above_and_below_the_reference():
    casos = [
        # (fill, mid parcel, total) -- positive ran against the wallet
        (_fill("comprar", 101.0), 10.0, 12.0),    # bought above ref
        (_fill("comprar", 99.0), -10.0, -8.0),    # bought below: favor
        (_fill("vender", 102.0), -20.0, -18.0),   # sold above: favor
        (_fill("vender", 98.0), 20.0, 22.0),      # sold below ref
    ]
    for fill, parcela, total in casos:
        conta = relatorio_coorte._conta_execucao([fill])
        assert conta["diferenca_mid_referencia_usd"] == parcela
        assert conta["total_usd"] == total
        _fecha(conta)
    # A favorable mid can outweigh every cost: a negative total is an
    # honest answer (executed better than the reference, fees inside),
    # never clamped to zero.
    assert relatorio_coorte._conta_execucao(
        [_fill("comprar", 99.0)])["total_usd"] < 0
    # No book: the assumed mid is the cycle price, the parcel is zero.
    assert relatorio_coorte._conta_execucao(
        [_fill("comprar", 100.0)])["diferenca_mid_referencia_usd"] == 0.0


def test_rounding_residual_is_named_and_the_account_still_closes():
    # Booked cents and 4-decimal components leave a real residual;
    # it lands in its own parcel, not inside the mid difference.
    fills = [_fill("comprar", 10.222, referencia=10.111, quantidade=3.0,
                   taxa=0.03, spread=0.0123, impacto=0.0045,
                   latencia=0.0067, residuo=0.0044),
             _fill("vender", 9.987, referencia=10.111, quantidade=3.0,
                   taxa=0.03, spread=0.0111, impacto=0.0033,
                   latencia=0.0055, residuo=-0.0021)]
    conta = relatorio_coorte._conta_execucao(fills)
    assert conta["residuo_arredondamento_usd"] != 0.0
    _fecha(conta)
    # And the printed equation closes to the cent, exactly.
    equacao = relatorio_coorte._equacao_execucao(conta)
    valores = [float(v.replace(",", ""))
               for v in re.findall(r"US\$ (-?[\d,]+\.\d\d)", equacao)]
    assert len(valores) == 7
    assert round(sum(valores[1:]), 2) == valores[0]
    assert "-0.00" not in equacao


def test_synthetic_cohort_with_sales_closes_and_says_what_it_is_not(tmp_path):
    ss = series()
    gravar_livro(tmp_path, ss, A1, desvio=0.001)       # mid above ref
    rodar_coorte(ss, Config(), A1, None, None, tmp_path)
    ss = series(fator=0.8)                              # crash: sales
    gravar_livro(tmp_path, ss, A2, desvio=-0.002)      # mid below ref
    rodar_coorte(ss, Config(), A2, None, None, tmp_path)
    r = relatorio_coorte.relatorio(tmp_path)
    conta = r["conta_execucao"]
    assert conta["fills"] > 0 and conta["diferenca_mid_referencia_usd"] != 0
    _fecha(conta)
    assert conta["taxas_usd"] == r["taxas_pagas_usd"]
    lados = {e["lado"] for p in (tmp_path / "coorte_robo").glob("*/ciclos.jsonl")
             for l in map(json.loads, p.read_text().splitlines())
             for e in l["eventos"] if e.get("tipo") == "fill"}
    assert lados == {"comprar", "vender"}              # both sides real here
    for t in r["teses"].values():
        _fecha(t["conta_execucao"])
    # One helper, one truth: the wallets add up to the cohort account
    # (4-decimal rounding per wallet is the only slack).
    for chave in _PARCELAS + ("total_usd",):
        assert abs(sum(t["conta_execucao"][chave] for t in r["teses"].values())
                   - conta[chave]) <= 0.01
    saida = relatorio_coorte.texto(r)
    assert "diferença mid-referência" in saida
    assert "não é taxa nem custo do venue" in saida
    assert "não é a variação do valor" in saida
    linha = next(l for l in saida.splitlines()
                 if l.startswith("Execução da coorte"))
    valores = [float(v.replace(",", "")) for v in re.findall(
        r"US\$ (-?[\d,]+\.\d\d)", linha.split(" (a equação")[0])]
    assert len(valores) == 7 and round(sum(valores[1:]), 2) == valores[0]
    json.dumps(r)


def test_cycle_without_a_book_has_a_zero_mid_parcel_by_construction(tmp_path):
    ss = series()
    gravar_livro(tmp_path, ss, A1)
    rodar_coorte(ss, Config(), A1, None, None, tmp_path)
    rodar_coorte(series(fator=0.8), Config(), A2, None, None, tmp_path)
    supostos = [e for p in (tmp_path / "coorte_robo").glob("*/ciclos.jsonl")
                for l in map(json.loads, p.read_text().splitlines())
                for e in l["eventos"] if e.get("tipo") == "fill"
                and e.get("fonte_spread") == "suposto_sem_livro"]
    assert supostos                                    # the fallback ran
    assert all(e["mid"] == e["preco_referencia"] for e in supostos)
    _fecha(relatorio_coorte.relatorio(tmp_path)["conta_execucao"])


def test_not_born_and_born_without_fills_stay_as_they_were(tmp_path):
    r = relatorio_coorte.relatorio(tmp_path)
    assert r["nascida"] is False and "conta_execucao" not in r
    assert "US$" not in relatorio_coorte.texto(r)
    assert relatorio_coorte._conta_execucao([])["total_usd"] == 0.0

    pasta = tmp_path / "coorte_robo"
    pasta.mkdir()
    (pasta / "manifesto.json").write_text(json.dumps({
        "nascimento": A1, "rotulo": "sintetico", "teses": [],
        "reguas": ["buy_and_hold", "dca"],
        "capital_por_carteira_usd": 10_000.0}), encoding="utf-8")
    for nome in ("buy_and_hold", "dca"):
        (pasta / nome).mkdir()
        (pasta / nome / "ciclos.jsonl").write_text(json.dumps({
            "chave": A1, "tese": nome, "versao": "sintetico", "livro": "ok",
            "eventos": [], "valor_total_usd": 10_000.0,
            "caixa_usd": 10_000.0, "exposicao_long_usd": 0.0,
            "taxas_acumuladas_usd": 0.0, "valoracao": {},
            "carteira_depois": {"caixa_usd": 10_000.0, "posicoes": {},
                                "cooldowns": {}}}) + "\n", encoding="utf-8")
    r = relatorio_coorte.relatorio(tmp_path)
    assert r["conta_execucao"]["fills"] == 0
    assert r["valor_total_usd"] == 20_000.0
    saida = relatorio_coorte.texto(r)
    assert "Execução da coorte" not in saida
    assert "execução contra a referência:" not in saida
