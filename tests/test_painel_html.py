"""Testes unitários do painel HTML offline de saúde (simulador.painel_html)."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from simulador.painel_html import (
    gerar_painel_de_estado,
    main,
    renderizar_painel_html,
)


def _saude_ok() -> dict:
    return {
        "status": "ok",
        "leitura": "last cycle 0.2h ago",
        "ciclos": 42,
        "ultimo_ciclo": "2026-12-19T12:00:00+00:00",
        "idade_horas": 0.2,
        "maior_lacuna_horas": 1.0,
        "ciclos_perdidos_estimados": 0,
        "linhas_sem_instante_valido": 0,
    }


def _carteiras_ok() -> dict:
    return {
        "verificadas": 3,
        "problemas": [],
        "aposentadas": [],
        "nao_verificado": None,
    }


def test_renderizacao_deterministica_e_sem_dependencia_externa():
    agora = datetime(2026, 12, 19, 12, 15, tzinfo=timezone.utc)
    html1, sha1 = renderizar_painel_html(_saude_ok(), _carteiras_ok(), gerado_em=agora)
    html2, sha2 = renderizar_painel_html(_saude_ok(), _carteiras_ok(), gerado_em=agora)

    assert sha1 == sha2
    assert len(sha1) == 64
    assert sha1 in html1
    assert "paper trading" in html1
    assert "<script" not in html1.lower()
    assert "http://" not in html1
    assert "https://" not in html1


def test_escapa_html_contra_xss_em_nomes_e_diagnosticos():
    agora = datetime(2026, 12, 19, 12, 15, tzinfo=timezone.utc)
    carteiras = {
        "verificadas": 1,
        "problemas": [
            {
                "carteira": "sleeve/<script>alert(1)</script>",
                "status": "corrompida",
                "leitura": '<img src=x onerror="pwn()">',
            }
        ],
        "aposentadas": [],
        "nao_verificado": None,
    }
    doc, _ = renderizar_painel_html(_saude_ok(), carteiras, gerado_em=agora)
    assert "<script>alert(1)</script>" not in doc
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in doc
    assert '<img src=x onerror="pwn()">' not in doc
    assert "&lt;img src=x onerror=&quot;pwn()&quot;&gt;" in doc


def test_recusa_numero_nao_finito():
    saude = _saude_ok()
    saude["idade_horas"] = float("nan")
    with pytest.raises(ValueError, match="não finito"):
        renderizar_painel_html(saude, _carteiras_ok())


def test_gerar_painel_de_estado_e_cli_escreve_arquivo(tmp_path: Path):
    evolucao = tmp_path / "evolucao.csv"
    evolucao.write_text(
        "quando,valor_total\n2026-12-19T11:30:00+00:00,1000.0\n",
        encoding="utf-8",
    )
    saida = tmp_path / "out" / "painel.html"
    rc = main(
        [
            "--evolucao",
            str(evolucao),
            "--saida",
            str(saida),
            "--agora",
            "2026-12-19T12:00:00+00:00",
        ]
    )
    assert rc == 0
    conteudo = saida.read_text(encoding="utf-8")
    assert "Painel de Saúde Offline" in conteudo
    assert "Saudável" in conteudo

    doc, digest, saude, _ = gerar_painel_de_estado(
        evolucao, agora=datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    )
    assert saude["status"] == "ok"
    assert digest in doc


def test_cli_retorna_codigo_2_com_data_invalida(tmp_path: Path):
    rc = main(["--evolucao", str(tmp_path / "evolucao.csv"), "--agora", "invalido"])
    assert rc == 2
