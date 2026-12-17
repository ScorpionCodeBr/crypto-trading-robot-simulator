"""Data breakers, rate-limit/ban policy, atomic state and recovery.

Adversarial on purpose: bad data that looks like a crash, a crash that
looks like bad data, a ban retried early, a state truncated mid-write,
a journal tampered with."""
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from simulador.data import SeriePrecos
from simulador.estado_atomico import (
    EstadoIlegivel, carregar_com_recuperacao, escrever_json_atomico,
    registrar_checkpoint, replay_journal,
)
from simulador.qualidade_dados import (
    OK, QUARENTENA, RECUSADA, avaliar_ciclo, avaliar_moeda,
)
from simulador.rede import decidir, ler_retry_after

AGORA = datetime(2026, 12, 17, 15, 0, tzinfo=timezone.utc)
SAUDAVEL = [100.0 + i * 0.5 for i in range(20)]


def serie(moeda="bitcoin", precos=None, atual=None):
    precos = list(SAUDAVEL) if precos is None else precos
    return SeriePrecos(moeda=moeda, precos=precos, fonte="teste",
                       preco_atual=precos[-1] if atual is None and precos else atual)


# --- breakers ------------------------------------------------------------

def test_serie_saudavel_passa_mas_idade_desconhecida_e_dita():
    q = avaliar_moeda(serie(), agora=AGORA)
    assert q.estado == OK
    assert any("desconhecida" in a for a in q.alertas)   # never a silent pass


@pytest.mark.parametrize("precos,atual", [
    (SAUDAVEL[:-1] + [float("nan")], 110.0),
    (SAUDAVEL, 0.0), (SAUDAVEL, -5.0), (SAUDAVEL, float("inf")),
    ([100.0] * 3, 100.0), ([], None),
])
def test_nan_zero_curto_recusados(precos, atual):
    assert avaliar_moeda(serie(precos=precos, atual=atual),
                         agora=AGORA).estado == RECUSADA


def test_salto_sem_confirmacao_quarentena_confirmado_libera():
    crash = serie(atual=SAUDAVEL[-1] * 0.5)              # -50%
    sozinho = avaliar_moeda(crash, agora=AGORA)
    assert sozinho.estado == QUARENTENA
    confirmado = avaliar_moeda(crash, agora=AGORA,
                               preco_outra_fonte=SAUDAVEL[-1] * 0.505)
    assert confirmado.estado == OK        # blocking here would block the stop
    assert any("confirmado" in a for a in confirmado.alertas)
    divergente = avaliar_moeda(crash, agora=AGORA,
                               preco_outra_fonte=SAUDAVEL[-1])
    assert divergente.estado == QUARENTENA


def test_divergencia_entre_fontes_e_historico_envenenado():
    assert avaliar_moeda(serie(), agora=AGORA,
                         preco_outra_fonte=SAUDAVEL[-1] * 1.10).estado == QUARENTENA
    envenenado = serie(precos=SAUDAVEL[:10] + [1000.0] + SAUDAVEL[11:])
    assert avaliar_moeda(envenenado, agora=AGORA).estado == QUARENTENA


def test_stale_futuro_e_congelado():
    velho = avaliar_moeda(serie(), agora=AGORA,
                          preco_atual_em=AGORA - timedelta(hours=9),
                          ultimo_fechamento_em=AGORA - timedelta(hours=12))
    assert velho.estado == QUARENTENA and "velho" in " ".join(velho.motivos)
    futuro = avaliar_moeda(serie(), agora=AGORA,
                           preco_atual_em=AGORA + timedelta(hours=2))
    assert futuro.estado == RECUSADA
    congelado = avaliar_moeda(serie(precos=SAUDAVEL[:16] + [108.0] * 4),
                              agora=AGORA)
    assert any("congelado" in a for a in congelado.alertas)


def test_falha_sistemica_relogio_depeg_e_sombra_nao_bloqueia():
    series = [serie(f"m{i}") for i in range(6)] + \
             [serie(f"ruim{i}", atual=0.0) for i in range(4)]
    sombra = avaliar_ciclo(series, agora=AGORA)
    assert sombra.pausar_ciclo and sombra.bloqueia is False
    assert sombra.negociavel("ruim0") is True     # records, does not block P1
    ativo = avaliar_ciclo(series, modo="ativo", agora=AGORA)
    assert ativo.negociavel("m0") is False        # fail-closed, whole cycle
    assert any(l["moeda"] == "_ciclo" for l in ativo.linhas_log())

    relogio = avaliar_ciclo([serie()], agora=AGORA,
                            relogio_fonte=AGORA - timedelta(minutes=30))
    assert relogio.pausar_ciclo
    depeg = avaliar_ciclo([serie()], agora=AGORA, preco_stablecoin=0.94)
    assert depeg.pausar_entradas and not depeg.pausar_ciclo
    assert avaliar_ciclo([], agora=AGORA).pausar_ciclo
    with pytest.raises(ValueError):
        avaliar_ciclo([serie()], modo="talvez")


# --- rate limit / ban ------------------------------------------------------

def test_retry_after_e_piso_nunca_teto():
    d = decidir(429, {"Retry-After": "90"}, tentativa=0)
    assert d.acao == "tentar_de_novo" and d.espera_s == 90.0   # old code: 60
    longa = decidir(429, {"Retry-After": "3600"}, tentativa=0)
    assert longa.acao == "parar_fonte"       # stop, never retry early
    assert decidir(429, {}, 0).espera_s == 10.0
    assert decidir(429, {}, 1).espera_s == 20.0
    assert decidir(429, {}, 2).acao == "parar_fonte"
    assert decidir(200).acao == "seguir" and decidir(500).acao == "seguir"


def test_418_para_a_fonte_sem_retry_nem_contorno():
    d = decidir(418, {"Retry-After": "600"}, tentativa=0)
    assert d.acao == "parar_fonte" and "no workaround" in d.motivo


def test_retry_after_formatos():
    assert ler_retry_after({"retry-after": "30"}) == 30.0
    assert ler_retry_after({"Retry-After": "lixo"}) is None
    assert ler_retry_after(None) is None
    data = "Thu, 17 Dec 2026 15:02:00 GMT"
    assert ler_retry_after({"Retry-After": data}, agora=AGORA) == 120.0


class _Resp:
    def __init__(self, status, headers=None):
        self.status_code, self.headers = status, headers or {}

    def json(self):
        return {"prices": [[0, 100.0], [86_400_000, 101.0]]}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception(f"HTTP {self.status_code}")


def test_ban_nao_e_retentado_e_nao_martela_a_proxima_moeda():
    from simulador.data import buscar_precos_binance, buscar_precos_coingecko
    chamadas = []
    with patch("requests.get",
               side_effect=lambda *a, **k: chamadas.append(1) or
               _Resp(418, {"Retry-After": "600"})), \
         patch("time.sleep") as dormiu:
        assert buscar_precos_binance(["bitcoin", "ethereum", "solana"]) == []
    assert len(chamadas) == 1 and not dormiu.called

    chamadas.clear()
    with patch("requests.get",
               side_effect=lambda *a, **k: chamadas.append(1) or
               _Resp(429, {"Retry-After": "3600"})), patch("time.sleep"):
        assert buscar_precos_coingecko(["bitcoin", "ethereum"]) == []
    assert len(chamadas) == 1        # per-IP limit: whole source stops


# --- atomic state ----------------------------------------------------------

def test_escrita_atomica_backup_e_recuperacao(tmp_path):
    alvo = tmp_path / "estado.json"
    escrever_json_atomico(alvo, {"ciclos": 1, "caixa_usd": 10_000.0})
    escrever_json_atomico(alvo, {"ciclos": 2, "caixa_usd": 9_900.0})
    assert carregar_com_recuperacao(alvo) == (
        {"ciclos": 2, "caixa_usd": 9_900.0}, "principal")
    alvo.write_text('{"ciclos": 2, "caixa_us', encoding="utf-8")   # crash mid-write
    dados, origem = carregar_com_recuperacao(alvo)
    assert (dados["ciclos"], origem) == (1, "bak1")
    assert not list(tmp_path.glob("*.tmp"))


def test_corrompido_nunca_sobrescreve_backup_bom_nem_inventa_carteira(tmp_path):
    alvo = tmp_path / "estado.json"
    escrever_json_atomico(alvo, {"ciclos": 1})
    escrever_json_atomico(alvo, {"ciclos": 2})
    alvo.write_text("lixo", encoding="utf-8")
    escrever_json_atomico(alvo, {"ciclos": 3})     # backup must stay ciclos=1
    alvo.write_text("lixo de novo", encoding="utf-8")
    assert carregar_com_recuperacao(alvo)[0]["ciclos"] == 1
    for f in tmp_path.glob("estado.json.bak*"):
        f.write_text("lixo", encoding="utf-8")
    with pytest.raises(EstadoIlegivel):
        carregar_com_recuperacao(alvo)
    assert carregar_com_recuperacao(tmp_path / "novo.json") == ({}, "ausente")


def test_nan_nao_toca_o_estado_existente(tmp_path):
    alvo = tmp_path / "estado.json"
    escrever_json_atomico(alvo, {"ciclos": 7})
    with pytest.raises(ValueError):
        escrever_json_atomico(alvo, {"caixa_usd": float("nan")})
    assert json.loads(alvo.read_text())["ciclos"] == 7


def test_estado_do_agente_usa_o_caminho_atomico(tmp_path):
    from simulador.agente import carregar_estado, salvar_estado
    from simulador.portfolio import Carteira
    alvo = tmp_path / "estado.json"
    assert carregar_estado(alvo)["ciclos"] == 0
    from simulador.config import DEFAULT_CONFIG
    carteira = Carteira(DEFAULT_CONFIG)
    salvar_estado(alvo, carteira, ciclos=5, trades_total=2)
    salvar_estado(alvo, carteira, ciclos=6, trades_total=2)
    alvo.write_text("{truncado", encoding="utf-8")
    assert carregar_estado(alvo)["ciclos"] == 5     # recovered, not invented


def test_journal_replay_truncado_e_adulterado(tmp_path):
    journal = tmp_path / "journal.jsonl"
    for i in range(1, 4):
        registrar_checkpoint(journal, {"ciclos": i, "caixa_usd": 10_000 - i},
                             quando=f"2026-12-17T1{i}:00:00+00:00")
    estado, relatorio = replay_journal(journal)
    assert estado["ciclos"] == 3 and relatorio["integro"]

    with open(journal, "a", encoding="utf-8") as f:
        f.write('{"seq": 4, "quando": "2026')        # crash mid-append
    estado, relatorio = replay_journal(journal)
    assert estado["ciclos"] == 3 and relatorio["checkpoints_verificados"] == 3
    assert "truncada" in relatorio["problema"]

    linhas = journal.read_text().splitlines()[:3]
    adulterada = json.loads(linhas[1])
    adulterada["estado"]["caixa_usd"] = 999_999.0    # free money, anyone?
    linhas[1] = json.dumps(adulterada)
    journal.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    estado, relatorio = replay_journal(journal)
    assert estado["ciclos"] == 1                     # stops at the break
    assert "hash" in relatorio["problema"]


def test_crash_historico_sustentado_nao_bane_a_moeda_por_um_mes():
    # -70% three weeks ago, confirmed by every close since: real
    # history. A naive jump breaker would quarantine it all month.
    precos = [100.0] * 5 + [30.0 + i * 0.2 for i in range(15)]
    q = avaliar_moeda(serie(precos=precos, atual=precos[-1]), agora=AGORA)
    assert q.estado == OK and any("sustentado" in a for a in q.alertas)
    # But the same jump as the LAST close, unconfirmed, is quarantined.
    precos2 = [100.0 + i * 0.5 for i in range(19)] + [30.0]
    assert avaliar_moeda(serie(precos=precos2, atual=30.0),
                         agora=AGORA).estado == QUARENTENA
