"""The simulated robot cohort: birth, roster, refusals, fail-safe.

Offline fixtures in the cycle's shape; the cohort only ever sees tmp
dirs. Fictitious money, simulated fills, shorts never opened.
"""
import copy
import json
from unittest.mock import patch

import pytest
from _coorte_fixture import A1, A2, A3, gravar_livro, series

from simulador import coorte_robo
from simulador.config import Config
from simulador.coorte_robo import (
    CRITERIOS_DUAL_MOMENTUM, REGUAS_COORTE, TESE_CONDICIONAL_SHORT,
    TESES_COORTE, TESES_DUAL_MOMENTUM, rodar_coorte, validar_elenco,
)

CONFIG = Config()


def _nascer(state):
    ss = series()
    gravar_livro(state, ss, A1)
    resultado = rodar_coorte(ss, CONFIG, A1, None, None, state)
    assert resultado["gravadas"] == 14 and not resultado["problemas"]
    return resultado


def _linhas(state, nome):
    caminho = state / "coorte_robo" / nome / "ciclos.jsonl"
    return [json.loads(l) for l in caminho.read_text().splitlines()]


def test_roster_is_12_plus_2_and_a_typo_fails_loud():
    assert len(TESES_COORTE) == 12 and len(REGUAS_COORTE) == 2
    assert TESE_CONDICIONAL_SHORT not in TESES_COORTE
    validar_elenco(TESES_COORTE + REGUAS_COORTE)
    with pytest.raises(ValueError, match="controle fallback"):
        validar_elenco(["controlee"])
    with pytest.raises(ValueError, match="long-only"):
        validar_elenco([TESE_CONDICIONAL_SHORT])


def test_birth_is_common_labelled_and_the_rulers_are_inside(tmp_path):
    _nascer(tmp_path)
    manifesto = json.loads(
        (tmp_path / "coorte_robo" / "manifesto.json").read_text())
    assert manifesto["nascimento"] == A1
    assert manifesto["teses"] == TESES_COORTE
    assert manifesto["execucao"]["profundidade_usd"] is None
    assert "ficticio" in manifesto["rotulo"]
    for nome in TESES_COORTE + REGUAS_COORTE:
        (linha,) = _linhas(tmp_path, nome)
        assert linha["chave"] == A1 and linha["ciclo"] == 1
        assert linha["simulado"] is True
        assert all(e["simulado"] for e in linha["eventos"])
    # Same window, same path: the rulers actually bought, faithfully.
    bh = _linhas(tmp_path, "buy_and_hold")[0]
    fills = [e for e in bh["eventos"] if e["tipo"] == "fill"]
    assert len(fills) == 20
    assert all(e["fonte_spread"] == "livro_real" for e in fills)
    assert all(-e["fluxo_caixa_usd"] <= 400.0 for e in fills)
    assert bh["caixa_usd"] >= 2000.0        # reserve floor survived


def test_demo_never_runs_and_birth_needs_primary_source_and_book(tmp_path):
    assert rodar_coorte(series(fonte="sintetico"), CONFIG, A1, None,
                        None, tmp_path)["estado"] == "recusado"
    assert rodar_coorte(series(fonte="coingecko"), CONFIG, A1, None,
                        None, tmp_path)["estado"] == "ainda_nao_nascida"
    assert rodar_coorte(series(), CONFIG, A1, None, None,
                        tmp_path)["estado"] == "ainda_nao_nascida"
    assert not (tmp_path / "coorte_robo").exists()


def test_fallback_cycle_operates_with_labelled_assumed_spread(tmp_path):
    _nascer(tmp_path)
    ss = series(fator=0.8, fonte="coingecko")   # stops fire, no book
    resultado = rodar_coorte(ss, CONFIG, A2, None, None, tmp_path)
    assert resultado["gravadas"] == 14
    fills = [e for nome in TESES_COORTE + REGUAS_COORTE
             for e in _linhas(tmp_path, nome)[-1]["eventos"]
             if e["tipo"] == "fill"]
    assert fills and all(e["fonte_spread"] == "suposto_sem_livro"
                         for e in fills)
    assert _linhas(tmp_path, "controle")[-1]["livro"] == "ausente"


def test_same_cycle_twice_is_a_named_no_op(tmp_path):
    _nascer(tmp_path)
    antes = {n: (tmp_path / "coorte_robo" / n / "ciclos.jsonl").read_bytes()
             for n in TESES_COORTE + REGUAS_COORTE}
    resultado = rodar_coorte(series(), CONFIG, A1, None, None, tmp_path)
    assert resultado["gravadas"] == 0
    assert all((tmp_path / "coorte_robo" / n / "ciclos.jsonl").read_bytes()
               == antes[n] for n in antes)


def test_duplicate_five_minutes_later_advances_nothing(tmp_path):
    # The live guard refuses it (ciclo_idempotente); the cohort must
    # not advance its DCA clock on a cycle the live wallets refused.
    _nascer(tmp_path)
    resultado = rodar_coorte(series(), CONFIG,
                             "2026-12-19T00:05:00+00:00", None, None,
                             tmp_path)
    assert resultado["gravadas"] == 0
    assert len(_linhas(tmp_path, "dca")) == 1


def test_one_thesis_exploding_never_takes_the_others(tmp_path):
    _nascer(tmp_path)
    real = coorte_robo.emitir_plano

    def explode(ss, carteira, config, **kw):
        if kw.get("variante") == "rsi_reversao":
            raise RuntimeError("fixture explosion")
        return real(ss, carteira, config, **kw)

    with patch.object(coorte_robo, "emitir_plano", explode):
        resultado = rodar_coorte(series(), CONFIG, A2, None, None, tmp_path)
    assert resultado["gravadas"] == 13
    assert resultado["problemas"][0]["tese"] == "rsi_reversao"
    # And it resumes its own cadence next cycle, gap visible.
    assert rodar_coorte(series(), CONFIG, A3, None, None,
                        tmp_path)["gravadas"] == 14
    assert [l["ciclo"] for l in _linhas(tmp_path, "rsi_reversao")] == [1, 2]


def test_kill_switch_stops_openings_and_never_traps_a_close(tmp_path):
    # Openings: KILL present at birth (unreadable flag = stopped,
    # fail closed) refuses every buy at the limits, by name.
    parado = tmp_path / "parado"
    (parado / "coorte_robo").mkdir(parents=True)
    (parado / "coorte_robo" / "KILL").write_text("pare", encoding="utf-8")
    ss = series()
    gravar_livro(parado, ss, A1)
    rodar_coorte(ss, CONFIG, A1, None, None, parado)
    eventos = [e for nome in TESES_COORTE + REGUAS_COORTE
               for e in _linhas(parado, nome)[-1]["eventos"]]
    assert eventos and not any(e["tipo"] == "fill" for e in eventos)
    assert any("kill_switch" in m for e in eventos for m in e["motivos"])
    # Closes: a stopped cohort still lets every stop out.
    vivo = tmp_path / "vivo"
    _nascer(vivo)
    (vivo / "coorte_robo" / "KILL").write_text("pare", encoding="utf-8")
    ss = series(fator=0.8)
    gravar_livro(vivo, ss, A2)
    rodar_coorte(ss, CONFIG, A2, None, None, vivo)
    medias = _linhas(vivo, "cruzamento_medias")[-1]
    assert any(e["tipo"] == "fill" and e["reduzir_apenas"]
               for e in medias["eventos"])


def test_version_drift_stops_that_thesis_named(tmp_path):
    _nascer(tmp_path)
    caminho = tmp_path / "coorte_robo" / "manifesto.json"
    manifesto = json.loads(caminho.read_text())
    manifesto["versoes"]["controle"] = "controle-v999"
    caminho.write_text(json.dumps(manifesto), encoding="utf-8")
    resultado = rodar_coorte(series(), CONFIG, A2, None, None, tmp_path)
    assert resultado["gravadas"] == 13
    (problema,) = resultado["problemas"]
    assert problema["estado"] == "parada"
    assert "versao derivada" in problema["motivo"]


def test_short_opening_refused_even_with_funding_verified(tmp_path):
    # A short-permitting shape cannot enter the roster, so force the
    # intent at the emission seam: the cohort's own dated rule, not
    # the live flag, must refuse it.
    from simulador.intencao import IntencaoOrdem
    _nascer(tmp_path)
    real = coorte_robo.emitir_plano

    def com_short(ss, carteira, config, **kw):
        plano = real(ss, carteira, config, **kw)
        if kw.get("variante") == "controle":
            plano.eventos = [("intencao", IntencaoOrdem(
                id_cliente="c2-controle-bitcoin", moeda="bitcoin",
                lado="vender", tipo="short", valor_usd=800.0,
                preco_referencia=ss[0].preco_execucao, motivo="fixture",
                modelo="controle", reduzir_apenas=False,
                emitida_em=A2, valida_ate="2026-12-19T01:10:00+00:00"),
                {"equivalencia": "ok"})]
        return plano

    config = Config(funding_verificado=True)
    with patch.object(coorte_robo, "emitir_plano", com_short):
        rodar_coorte(series(), config, A2, None, None, tmp_path)
    (evento,) = _linhas(tmp_path, "controle")[-1]["eventos"]
    assert evento["tipo"] == "recusa" and evento["etapa"] == "coorte"
    assert "shorts_suspensos_coorte_v1" in evento["motivos"][0]


def test_non_reconciling_intent_refuses_itself_not_the_cycle(tmp_path):
    # The tournament dust trim: one intent marked divergente beside a
    # real stop. The stop fills; the dust is neither paid nor invented.
    _nascer(tmp_path)
    real = coorte_robo.emitir_plano

    def com_poeira(ss, carteira, config, **kw):
        plano = real(ss, carteira, config, **kw)
        if kw.get("variante") == "cruzamento_medias" and plano.eventos:
            tipo, intencao, _ = plano.eventos[0]
            plano.eventos[0] = (tipo, intencao, {
                "equivalencia": "divergente",
                "nota": "dolares nao reconciliam: poeira de fixture"})
        return plano

    ss = series(fator=0.8)
    gravar_livro(tmp_path, ss, A2)
    with patch.object(coorte_robo, "emitir_plano", com_poeira):
        rodar_coorte(ss, CONFIG, A2, None, None, tmp_path)
    eventos = _linhas(tmp_path, "cruzamento_medias")[-1]["eventos"]
    recusas = [e for e in eventos if e["tipo"] == "recusa"]
    assert len(recusas) == 1 and recusas[0]["etapa"] == "plano"
    assert any(e["tipo"] == "fill" for e in eventos)


def test_inputs_are_never_mutated(tmp_path):
    ss = series()
    gravar_livro(tmp_path, ss, A1)
    copia = copy.deepcopy(ss)
    rodar_coorte(ss, CONFIG, A1, None, None, tmp_path)
    assert ss == copia and CONFIG == Config()


def test_dual_momentum_has_its_own_birth_wallets_rulers_and_manifest(tmp_path):
    # The original 12+2 cohort is already born. The new hypothesis
    # starts a genuinely separate clock and never edits that manifest.
    _nascer(tmp_path)
    manifesto_antigo = json.loads(
        (tmp_path / "coorte_robo" / "manifesto.json").read_text())
    ss = series()
    gravar_livro(tmp_path, ss, A2)
    resultado = rodar_coorte(
        ss, CONFIG, A2, None, None, tmp_path,
        coorte_nome="coorte_dual_momentum",
        teses=TESES_DUAL_MOMENTUM,
        reguas=REGUAS_COORTE,
        criterios=CRITERIOS_DUAL_MOMENTUM,
        pre_registro=("DUAL_MOMENTUM_EXPERIMENT.md (2026-12-31, frozen before first cycle)"),
        universo_comparacoes=13,
    )
    assert resultado["coorte"] == "coorte_dual_momentum"
    assert resultado["gravadas"] == 3
    manifesto_novo = json.loads(
        (tmp_path / "coorte_dual_momentum" / "manifesto.json").read_text())
    assert manifesto_novo["teses"] == ["dual_momentum_risco"]
    assert manifesto_novo["reguas"] == ["buy_and_hold", "dca"]
    assert manifesto_novo["universo_comparacoes"] == 13
    assert manifesto_novo["pre_registro"] == (
        "DUAL_MOMENTUM_EXPERIMENT.md "
        "(2026-12-31, frozen before first cycle)")
    assert manifesto_novo["nascimento"] == A2
    assert json.loads(
        (tmp_path / "coorte_robo" / "manifesto.json").read_text()
    ) == manifesto_antigo
    for nome in ("dual_momentum_risco", "buy_and_hold", "dca"):
        arquivo = (tmp_path / "coorte_dual_momentum" / nome / "ciclos.jsonl")
        (linha,) = [json.loads(x) for x in arquivo.read_text().splitlines()]
        assert linha["simulado"] is True
        assert linha["versao"] == agente_versao(nome)


def agente_versao(nome):
    from simulador.agente import VARIANTES
    return VARIANTES[nome]["versao"]


def test_dual_momentum_cohort_refuses_a_changed_frozen_roster(tmp_path):
    ss = series()
    gravar_livro(tmp_path, ss, A1)
    rodar_coorte(
        ss, CONFIG, A1, None, None, tmp_path,
        coorte_nome="coorte_dual_momentum",
        teses=TESES_DUAL_MOMENTUM,
        reguas=REGUAS_COORTE,
        criterios=CRITERIOS_DUAL_MOMENTUM,
        pre_registro=("DUAL_MOMENTUM_EXPERIMENT.md (2026-12-31, frozen before first cycle)"),
        universo_comparacoes=13,
    )
    refused = rodar_coorte(
        ss, CONFIG, A2, None, None, tmp_path,
        coorte_nome="coorte_dual_momentum",
        teses=["controle"],
    )
    assert refused["estado"] == "recusado"
    assert "frozen cohort manifest" in refused["motivo"]


def test_dual_momentum_report_reads_only_its_isolated_sample(tmp_path):
    from simulador.relatorio_coorte import relatorio
    ss = series()
    gravar_livro(tmp_path, ss, A1)
    rodar_coorte(
        ss, CONFIG, A1, None, None, tmp_path,
        coorte_nome="coorte_dual_momentum",
        teses=TESES_DUAL_MOMENTUM,
        reguas=REGUAS_COORTE,
        criterios=CRITERIOS_DUAL_MOMENTUM,
        pre_registro=("DUAL_MOMENTUM_EXPERIMENT.md (2026-12-31, frozen before first cycle)"),
        universo_comparacoes=13,
    )
    r = relatorio(tmp_path, coorte_nome="coorte_dual_momentum")
    assert r["nascida"] is True
    assert r["coorte"] == "coorte_dual_momentum"
    assert r["comparacao_multipla"]["teses"] == 13
    assert r["comparacao_multipla"]["teses_na_coorte"] == 1
    assert set(r["teses"]) == {"dual_momentum_risco", "buy_and_hold", "dca"}
    with pytest.raises(ValueError, match="nome de coorte invalido"):
        relatorio(tmp_path, coorte_nome="../coorte_robo")
