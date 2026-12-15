"""Tests of the pre-registered P1.2 diagnostic regime sweep.

The rule (PORTAO.md, registered 2026-12-15 before any new data was
fetched) exists so the third window cannot be cherry-picked: disjoint
121-close blocks walking backwards from the second recorded period,
classified only by the buy-and-hold ruler, first non-falling block
selected, at most 6 blocks swept, incomplete blocks swept but never
selectable. The sweep is diagnostic — it cannot rescue P1.2, whose
second period already failed.
"""
from datetime import date, timedelta

import pytest

from simulador.regime_p1 import (
    FECHAMENTOS_POR_BLOCO, FIM_PRIMEIRO_BLOCO, MAX_BLOCOS_VARREDOS,
    blocos_candidatos, classificar_regime, selecionar_bloco,
)

# The six blocks as written in PORTAO.md before the sweep.
BLOCOS_REGISTRADOS = [
    "2025-12-17..2026-04-16",
    "2025-08-18..2025-12-16",
    "2025-04-19..2025-08-17",
    "2024-12-19..2025-04-18",
    "2024-08-20..2024-12-18",
    "2024-04-21..2024-08-19",
]


def test_blocos_sao_os_pre_registrados_em_ordem_para_tras():
    blocos = blocos_candidatos()
    assert [b.janela for b in blocos] == BLOCOS_REGISTRADOS
    assert len(blocos) == MAX_BLOCOS_VARREDOS == 6
    assert blocos[0].fim == FIM_PRIMEIRO_BLOCO == date(2026, 4, 16)


def test_blocos_disjuntos_e_com_121_fechamentos():
    blocos = blocos_candidatos()
    for bloco in blocos:
        assert bloco.fechamentos == FECHAMENTOS_POR_BLOCO == 121
    for anterior, seguinte in zip(blocos, blocos[1:]):
        # Walking backwards: each block ends the day before the
        # previous one starts — no shared close, no gap.
        assert seguinte.fim == anterior.inicio - timedelta(days=1)
    # Disjoint from the second recorded period (starts 2026-04-17).
    assert blocos[0].fim < date(2026, 4, 17)


def test_classificacao_so_pela_regua():
    assert classificar_regime(12.5) == "nao_queda"
    assert classificar_regime(0.0) == "nao_queda"  # sideways counts
    assert classificar_regime(-0.01) == "queda"
    assert classificar_regime(None) == "incompleto"


def test_seleciona_primeiro_nao_queda():
    blocos = blocos_candidatos()
    varridos = [(blocos[0], -16.57), (blocos[1], -1.0),
                (blocos[2], 3.25), (blocos[3], 40.0)]
    # The first non-falling block wins, even if a later one is better.
    assert selecionar_bloco(varridos) == blocos[2]


def test_incompleto_conta_como_varrido_mas_nao_selecionavel():
    blocos = blocos_candidatos()
    varridos = [(blocos[0], None), (blocos[1], -5.0),
                (blocos[2], 0.0)]
    assert selecionar_bloco(varridos) == blocos[2]


def test_nenhum_selecionado_quando_todos_caem_ou_incompletos():
    blocos = blocos_candidatos()
    varridos = [(b, -1.0) for b in blocos]
    assert selecionar_bloco(varridos) is None
    varridos = [(b, None) for b in blocos]
    assert selecionar_bloco(varridos) is None
    assert selecionar_bloco([]) is None


def test_teto_de_varredura_e_respeitado():
    blocos = blocos_candidatos()
    # A non-falling block past the 6-block cap is never selected:
    # extending the sweep until one passes would be cherry-picking.
    varridos = [(b, -1.0) for b in blocos] + [(blocos[0], 99.0)]
    assert selecionar_bloco(varridos) is None


def test_parametros_invalidos_falham_alto():
    with pytest.raises(ValueError):
        blocos_candidatos(fechamentos=0)
    with pytest.raises(ValueError):
        blocos_candidatos(max_blocos=0)
