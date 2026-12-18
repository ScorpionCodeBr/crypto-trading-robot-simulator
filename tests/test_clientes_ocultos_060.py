"""Hidden rigorous clients of 0.6.0 (2026-12-18): only what was NEW
-- the offline short design and the record-rotation dry-run -- each
defect reproduced before the fix, synthetic and labelled.

- Technical: duplicated, pre-opening, partial, empty and
  foreign-source funding intervals all closed the short rehearsal
  with a claimed P&L (missing funding booked as zero, the thing gate
  P0.3 refuses; a close before its opening claimed one too). A
  manifest naming an absolute path read files outside the archive;
  string/typed-wrong entries crashed raw. A repeated CSV column was
  silently dropped; the segment reader truncated extra fields.
  Unhashable theses/coin, a year-9999 claim and a trailing-newline
  sample id broke fail-closed.
- Hurried: a mistyped state/tape path reported an empty or clean
  record, exit 0; a file as destination tracebacked; naive instants
  were guessed as local time; swapped window bounds read as empty.
- Manual-only: RECORD_ROTATION.md's commands did not run as written
  from a clone (no PYTHONPATH); "the inventory streams" materialised
  every timestamp (22.4 MB traced peak, 300,000 rows); header-union
  membership was quadratic (20,001 columns, one row, ~10 s loaded).

Nothing live is touched: both modules are offline/dry-run, shorts
stay suspended and unwired, the P1 sample and cohort are untouched.
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from simulador import rotacao_registro as rr  # noqa: E402
from simulador.short_reabertura import (  # noqa: E402
    avaliar_reabertura, checar_fechamento_short_sombra)
from test_short_reabertura import AGORA, _ensaio, decisao, evidencia  # noqa: E402

BASE = {"inicio": AGORA, "fim": "2026-12-24T01:00:00+00:00",
        "taxa_8h": 0.0008, "fonte": "okx", "preco_posicao": 95.0}


# --- short rehearsal: funding must tile the position's life ------------

@pytest.mark.parametrize("intervalos", [
    [BASE, BASE],                                   # duplicated: 2x charged
    [],                                             # empty: zero claimed
    [BASE | {"fim": "2026-12-23T22:30:00+00:00"}],  # 1h of 3.5h
    [BASE | {"fonte": "unverified-source"}],        # foreign rate
    [BASE | {"preco_posicao": True}],               # bool as price
    [{"inicio": "2026-12-20T00:00:00+00:00",
      "fim": "2026-12-20T04:00:00+00:00", "taxa_8h": 0.0008,
      "fonte": "okx", "preco_posicao": 95.0}],      # before the opening
    [BASE | {"fim": "2026-12-24T02:00:00+00:00"}],  # past the buy-back
    ["not-a-dict"],
])
def test_funding_que_nao_cobre_exato_nao_alega_pnl(intervalos):
    r = _ensaio(intervalos_funding=intervalos)
    assert r["estado"] == "funding_pendente" and r["pnl_usd"] is None
    assert r["posicao"] is not None and r["motivos"]


def test_funding_contiguo_em_dois_intervalos_fecha_igual():
    meio = "2026-12-23T23:00:00+00:00"
    r = _ensaio(intervalos_funding=[
        BASE | {"fim": meio}, BASE | {"inicio": meio}])
    assert r["estado"] == "fechado" and r["pnl_usd"] is not None
    assert [f["horas_reais"] for f in r["funding"]] == [1.5, 2.0]


def test_fechamento_antes_da_abertura_recusa():
    r = _ensaio(intervalos_funding=[],
                agora_fechamento="2026-12-23T21:00:00+00:00")
    assert r["estado"] == "recusado" and r["pnl_usd"] is None


@pytest.mark.parametrize("mudancas", [
    {"teses": (["take_profit"],)},                  # unhashable
    {"amostra_id": "nova-v1\n"},                    # $ vs fullmatch
])
def test_decisao_hostil_falha_fechada_sem_excecao(mudancas):
    assert not avaliar_reabertura(
        evidencia(), decisao(**mudancas), agora=AGORA).ok


def test_evidencia_ano_9999_e_moeda_lista_falham_fechados():
    v = avaliar_reabertura(
        evidencia(sequencia_inicio="9999-12-30T00:00:00+00:00",
                  ultimo_ciclo="9999-12-31T00:00:00+00:00",
                  elegivel_em="9999-12-31T00:00:00+00:00"),
        decisao(), agora="9999-12-31T01:00:00+00:00")
    assert not v.ok
    r = checar_fechamento_short_sombra(
        modelo="take_profit", moeda=["bitcoin"], valor_usd=1.0,
        posicao_existente_usd=1.0, preco_decisao_usd=1.0,
        preco_mid_usd=1.0, caixa_usd=1.0)
    assert not r["ok"] and r["codigos"] == ["moeda_nao_shortavel"]


# --- rotation: paths, manifest, headers --------------------------------

def _fita(pasta, texto="quando,a\n2026-06-01T00:00:00+00:00,1\n"):
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / "historico.csv"
    caminho.write_text(texto)
    return caminho


def test_caminho_errado_nunca_e_registro_limpo(tmp_path):
    with pytest.raises(rr.RecusaRotacao):
        rr.inventario(tmp_path / "nao-existe")
    with pytest.raises(rr.RecusaRotacao):
        rr.verificar(tmp_path / "nao.csv")
    fita = _fita(tmp_path)
    destino = tmp_path / "arquivo"
    destino.write_text("x")
    with pytest.raises(rr.RecusaRotacao):
        rr.ensaiar(fita, destino)
    assert rr.main(["inventario", "--state",
                    str(tmp_path / "nao-existe")]) == 2
    assert rr.main(["verificar", "--arquivo",
                    str(tmp_path / "nao.csv")]) == 2


def _manifesto(fita, segmentos):
    arquivo = rr.pasta_arquivo(fita)
    arquivo.mkdir(exist_ok=True)
    (arquivo / "manifesto.json").write_text(json.dumps({
        "versao": 1, "fita": fita.name, "formato": "csv",
        "campo_tempo": "quando", "segmentos": segmentos}))


def _segmento(**mudancas):
    base = {"arquivo": "2026-01.csv", "mes": "2026-01", "linhas": 1,
            "bytes": 10, "sha256": "0" * 64,
            "primeiro": "2026-01-01T00:00:00+00:00",
            "ultimo": "2026-01-01T00:00:00+00:00",
            "cabecalho": ["quando", "a"]}
    return base | mudancas


@pytest.mark.parametrize("segmento", [
    _segmento(arquivo="/etc/passwd"),
    _segmento(arquivo="../fora.csv"),
    _segmento(arquivo="sub/fora.csv"),
    _segmento(linhas="muitas"),
    _segmento(linhas=True),
    _segmento(mes=None),
    _segmento(primeiro="2026-01-01"),               # naive
    "not-a-dict",
])
def test_manifesto_hostil_recusado_por_nome(tmp_path, segmento):
    fita = _fita(tmp_path)
    _manifesto(fita, [segmento])
    with pytest.raises(rr.RecusaRotacao):
        rr.ler_segmentado(fita)
    with pytest.raises(rr.RecusaRotacao):
        rr.verificar(fita)


def test_cabecalho_repetido_e_registro_desalinhado_recusam(tmp_path):
    dup = _fita(tmp_path / "dup",
                "quando,a,a\n2026-01-01T00:00:00+00:00,1,2\n")
    with pytest.raises(rr.RecusaRotacao):
        rr.planejar(dup)
    with pytest.raises(rr.RecusaRotacao):
        rr.ler_segmentado(dup)
    extra = _fita(tmp_path / "extra",
                  "quando,a\n2026-06-01T00:00:00+00:00,1,EXTRA\n")
    with pytest.raises(rr.RecusaRotacao):
        rr.ler_segmentado(extra)


def test_tempo_naive_e_janela_trocada_recusam(tmp_path):
    fita = _fita(tmp_path)
    with pytest.raises(rr.RecusaRotacao):
        rr.planejar(fita, agora=datetime(2027, 1, 1))
    with pytest.raises(rr.RecusaRotacao):
        rr.ler_segmentado(fita, desde=datetime(2026, 1, 1))
    with pytest.raises(rr.RecusaRotacao):
        rr.ler_segmentado(
            fita, desde=datetime(2026, 7, 1, tzinfo=timezone.utc),
            ate=datetime(2026, 1, 1, tzinfo=timezone.utc))


def test_inventario_streaming_mesmas_contagens_e_erro_limpo(tmp_path):
    _fita(tmp_path, "quando,a\n"
                    "2026-06-02T00:00:00+00:00,1\n"
                    "2026-06-01T00:00:00+00:00,2\n"
                    "sem-data,3\n")
    (tmp_path / "ciclos.jsonl").write_text('{"chave": 1}\n{torcido\n')
    inv = rr.inventario(tmp_path)
    por_nome = {Path(f["arquivo"]).name: f for f in inv["fitas"]}
    csv = por_nome["historico.csv"]
    assert (csv["linhas"], csv["inversoes"],
            csv["sem_instante_valido"]) == (3, 1, 1)
    # Corrupt tape: the error, zero counts -- exactly the old answer.
    assert por_nome["ciclos.jsonl"]["erro"]
    assert por_nome["ciclos.jsonl"]["linhas"] == 0


def test_uniao_de_cabecalhos_mesma_ordem(tmp_path):
    # Equivalence for the quadratic fix: first-seen order, blanks.
    fita = _fita(tmp_path, "quando,b,c\n2026-06-01T00:00:00+00:00,2,3\n")
    conteudo = "quando,a,b\n2026-01-01T00:00:00+00:00,1,9\n"
    # The reader verifies the pinned hash since 2026-12-18 (17:02
    # hunt), so the fixture pins the segment it actually writes.
    _manifesto(fita, [_segmento(
        cabecalho=["quando", "a", "b"],
        sha256=hashlib.sha256(conteudo.encode()).hexdigest())])
    arquivo = rr.pasta_arquivo(fita)
    (arquivo / "2026-01.csv").write_text(conteudo)
    linhas = rr.ler_segmentado(fita)
    assert [list(linha) for linha in linhas] == \
        [["quando", "a", "b", "c"]] * 2
    assert linhas[0]["c"] == "" and linhas[1]["a"] == ""
