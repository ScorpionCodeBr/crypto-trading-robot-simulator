"""Record rotation, dry-run only (2026-12-18, RECORD_ROTATION.md).

The mechanism is proved on synthetic copies and on copies of real
shapes; the live record is only ever read (the inventory test pins
mtimes and hashes around the call).  Equivalence is byte, row,
window and -- where a consumer takes rows -- consumer output.
"""
import csv
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from simulador import rotacao_registro as rr

UTC = timezone.utc
AGORA = datetime(2027, 4, 15, 12, 0, tzinfo=UTC)
CAMPOS_H = ["quando", "moeda", "acao", "preco", "score", "motivo",
            "taxas_usd", "valor_usd", "fonte_preco"]


def _historico(pasta: Path, meses=("2026-12", "2027-01", "2027-02",
                                   "2027-03", "2027-04"),
               por_mes=40, nome="historico.csv") -> Path:
    caminho = pasta / nome
    with caminho.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_H)
        w.writeheader()
        n = 0
        for mes in meses:
            ano, numero = int(mes[:4]), int(mes[5:])
            for i in range(por_mes):
                n += 1
                quando = datetime(ano, numero, 1, tzinfo=UTC) \
                    + timedelta(hours=i * 6)
                acao = ("compra", "venda", "parado", "funding")[n % 4]
                w.writerow({
                    "quando": quando.isoformat(), "moeda": "bitcoin",
                    "acao": acao, "preco": 45000.0 + n, "score": 70.0,
                    # A comma, quotes and a newline inside a field:
                    # slicing by physical line would corrupt this.
                    "motivo": f'ciclo {n}, "citado"\nsegunda linha'
                    if n % 37 == 0 else f"ciclo {n}, com virgula",
                    "taxas_usd": 1.25 if acao in ("compra", "venda") else 0.0,
                    "valor_usd": 100.0, "fonte_preco": "binance"})
    return caminho


def _evolucao(pasta: Path) -> Path:
    caminho = pasta / "evolucao.csv"
    campos = ["quando", "caixa_usd", "valor_total_usd", "retorno_pct",
              "posicoes", "trades_total", "taxas_acumuladas_usd",
              "funding_acumulado_usd"]
    with caminho.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        inicio = datetime(2026, 12, 1, tzinfo=UTC)
        for i in range(200):
            quando = inicio + timedelta(days=i * 0.7)
            if quando > AGORA:
                break
            w.writerow({"quando": quando.isoformat(), "caixa_usd": 9000,
                        "valor_total_usd": 10000 + i * 3 - (i % 50),
                        "retorno_pct": 1.0, "posicoes": "bitcoin",
                        "trades_total": i, "taxas_acumuladas_usd": i * 1.25,
                        "funding_acumulado_usd": 0.0})
    return caminho


def test_plano_mantem_mes_atual_anterior_e_cauda(tmp_path):
    caminho = _historico(tmp_path)
    plano = rr.planejar(caminho, AGORA)
    assert [s["mes"] for s in plano["segmentos"]] == \
        ["2026-12", "2027-01", "2027-02"]
    assert [s["mes"] for s in plano["fica_quente"]] == ["2027-03", "2027-04"]
    assert plano["rotacionaria_linhas"] == 120
    # A tape that stopped long ago still keeps its newest month hot:
    # bounded-tail consumers must never find an empty hot file.
    velha = rr.planejar(caminho, datetime(2028, 1, 1, tzinfo=UTC))
    assert [s["mes"] for s in velha["fica_quente"]] == ["2027-04"]
    # Nothing old enough: no segments, and that is an answer.
    novo = rr.planejar(caminho, datetime(2027, 1, 10, tzinfo=UTC))
    assert novo["segmentos"] == []


def test_ensaio_equivalencia_bytes_linhas_janelas_e_fonte_intacta(tmp_path):
    caminho = _historico(tmp_path)
    antes = (caminho.read_bytes(), caminho.stat().st_mtime_ns)
    resultado = rr.ensaiar(caminho, tmp_path / "ensaio", AGORA)
    assert (caminho.read_bytes(), caminho.stat().st_mtime_ns) == antes
    prova = resultado["equivalencia"]
    assert prova["bytes_identicos"] and prova["linhas_identicas"]
    assert all(j["iguais"] for j in prova["janelas"])
    quente = Path(resultado["quente"])
    assert resultado["quente_bytes"] < caminho.stat().st_size // 2
    assert rr.verificar(quente)["integro"]
    # The plain DictReader oracle, row for row.
    with caminho.open(newline="", encoding="utf-8") as f:
        assert rr.ler_segmentado(quente) == list(csv.DictReader(f))
    # A window inside the hot months opens no segment at all.
    linhas, stats = rr.ler_segmentado(
        quente, desde=datetime(2027, 3, 1, tzinfo=UTC), com_stats=True)
    assert stats == {"arquivos_lidos": 1, "segmentos_pulados": 3}
    assert len(linhas) == 80
    # Inclusive bounds, on an exact row instant.
    instante = datetime(2027, 1, 1, tzinfo=UTC)
    assert len(rr.ler_segmentado(quente, desde=instante, ate=instante)) == 1


def test_consumidores_reais_veem_o_mesmo(tmp_path):
    """Consumers that take rows: identical output before/after."""
    from simulador.governador import avaliar_governador, pontos_da_evolucao
    from simulador.config import DEFAULT_CONFIG
    from simulador.monitoramento import instantes_de_linhas, saude_do_ciclo
    from simulador.relatorio_financeiro import resumir_financeiro

    historico, evolucao = _historico(tmp_path), _evolucao(tmp_path)
    def cru(p):
        with p.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    h_antes, e_antes = cru(historico), cru(evolucao)
    h = rr.ensaiar(historico, tmp_path / "h", AGORA)
    e = rr.ensaiar(evolucao, tmp_path / "e", AGORA)
    h_depois = rr.ler_segmentado(Path(h["quente"]))
    e_depois = rr.ler_segmentado(Path(e["quente"]))
    assert resumir_financeiro(h_depois, e_depois) == \
        resumir_financeiro(h_antes, e_antes)
    assert avaliar_governador(pontos_da_evolucao(e_depois), 9500.0,
                              AGORA, DEFAULT_CONFIG) == \
        avaliar_governador(pontos_da_evolucao(e_antes), 9500.0,
                           AGORA, DEFAULT_CONFIG)
    assert saude_do_ciclo(instantes_de_linhas(e_depois), AGORA) == \
        saude_do_ciclo(instantes_de_linhas(e_antes), AGORA)
    # The live cycle's all-time arithmetic, recomputed the way main.py
    # does it (float sum in tape order): same rows, same order, same ulp.
    def somas(linhas):
        taxas, trades, short = 0.0, 0, False
        for linha in linhas:
            trades += linha["acao"] in ("compra", "venda", "short")
            short = short or linha["acao"] in ("short", "funding")
            taxas += float(linha["taxas_usd"] or 0)
        return taxas, trades, short
    assert somas(h_depois) == somas(h_antes)


def test_jsonl_da_coorte_e_cauda_quente(tmp_path):
    caminho = tmp_path / "ciclos.jsonl"
    linhas = []
    for i in range(150):
        quando = datetime(2026, 12, 1, tzinfo=UTC) + timedelta(days=i)
        linhas.append({"chave": quando.isoformat(), "ciclo": i + 1,
                       "tese": "dca", "caixa_usd": 10000 - i,
                       "eventos": [], "valor_total_usd": 10000 - i,
                       "taxas_acumuladas_usd": 0.0, "trades_total": 0,
                       "carteira_depois": {"caixa_usd": 10000 - i,
                                           "posicoes": {},
                                           "cooldowns": {}}})
    caminho.write_text("".join(json.dumps(l, sort_keys=True) + "\n"
                               for l in linhas), encoding="utf-8")
    resultado = rr.ensaiar(caminho, tmp_path / "ensaio", AGORA)
    assert resultado["equivalencia"]["bytes_identicos"]
    quente = Path(resultado["quente"])
    assert rr.ler_segmentado(quente) == linhas
    # The cohort's own bounded-tail reader still finds the last cycle
    # in the hot file alone -- the retention rule's whole reason.
    from simulador.coorte_livro import ler_cauda_ciclos
    cauda, notas = ler_cauda_ciclos(quente)
    assert cauda[-1]["chave"] == linhas[-1]["chave"] and not notas


def test_coluna_nova_le_branco_nas_linhas_velhas(tmp_path):
    """A segment keeps the header of its day; the union reads blank,
    exactly what the live schema migration would have written."""
    caminho = _historico(tmp_path)
    resultado = rr.ensaiar(caminho, tmp_path / "ensaio", AGORA)
    quente = Path(resultado["quente"])
    cabecalho, resto = quente.read_bytes().split(b"\r\n", 1)
    quente.write_bytes(cabecalho + b",coluna_nova\r\n"
                       + resto.replace(b"\r\n", b",x\r\n"))
    linhas = rr.ler_segmentado(quente)
    assert all(l["coluna_nova"] == "" for l in linhas[:120])
    assert all(l["coluna_nova"] == "x" for l in linhas[120:])


@pytest.mark.parametrize("estragar,trecho", [
    (lambda b: b[:-10], "torn"),                       # truncated tail
    (lambda b: b.replace(b"2027-02-01", b"nao-e-data", 1), "no timezone"),
    (lambda b: b.replace(b"2027-04-01", b"2026-01-01", 1), "out-of-order"),
    (lambda b: b + b"\r\n", "blank"),
    (lambda b: b.replace(b",binance\r\n", b"\r\n", 1), "fields"),
])
def test_fitas_hostis_recusadas_pelo_nome(tmp_path, estragar, trecho):
    caminho = _historico(tmp_path)
    caminho.write_bytes(estragar(caminho.read_bytes()))
    with pytest.raises(rr.RecusaRotacao, match=trecho):
        rr.ensaiar(caminho, tmp_path / "ensaio", AGORA)
    assert not (tmp_path / "ensaio").exists() or \
        not list((tmp_path / "ensaio").rglob("manifesto.json"))


def test_jsonl_corrompido_e_destinos_perigosos(tmp_path):
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text('{"chave": "2026-12-01T00:00:00+00:00"}\n'
                       '{"chave": quebrado}\n', encoding="utf-8")
    with pytest.raises(rr.RecusaRotacao, match="not whole JSON"):
        rr.planejar(caminho, AGORA)
    bom = _historico(tmp_path)
    with pytest.raises(rr.RecusaRotacao, match="overlaps"):
        rr.ensaiar(bom, tmp_path, AGORA)          # the source's own folder
    ocupado = tmp_path / "ocupado"
    ocupado.mkdir()
    (ocupado / "outra-coisa.txt").write_text("x")
    with pytest.raises(rr.RecusaRotacao, match="not empty"):
        rr.ensaiar(bom, ocupado, AGORA)


def test_rotacao_parcial_e_adulteracao_sao_vistas(tmp_path):
    caminho = _historico(tmp_path)
    resultado = rr.ensaiar(caminho, tmp_path / "ensaio", AGORA)
    quente = Path(resultado["quente"])
    arquivo = rr.pasta_arquivo(quente)
    # Partial rotation: rows left in both places.
    quente_certo = quente.read_bytes()
    quente.write_bytes(caminho.read_bytes())
    problemas = rr.verificar(quente)["problemas"]
    assert any("partial" in p for p in problemas)
    # Orphan segment (crash between segment and manifest).
    quente.write_bytes(quente_certo)
    (arquivo / "2026-11.csv").write_bytes(b"quando\r\n")
    assert any("orphan" in p for p in rr.verificar(quente)["problemas"])
    (arquivo / "2026-11.csv").unlink()
    # Tampered immutable segment.
    segmento = arquivo / "2026-12.csv"
    segmento.write_bytes(segmento.read_bytes().replace(b"45001", b"99999"))
    assert any("SHA-256" in p for p in rr.verificar(quente)["problemas"])
    # Missing segment: the reader refuses, never reads around the hole.
    segmento.unlink()
    with pytest.raises(rr.RecusaRotacao, match="missing"):
        rr.ler_segmentado(quente)


def test_inventario_sintetico_e_politica(tmp_path):
    (tmp_path / "sleeves" / "dca").mkdir(parents=True)
    _historico(tmp_path)
    _historico(tmp_path / "sleeves" / "dca")
    (tmp_path / "funding_liquidado.csv").write_text(
        "liquidacao_em,moeda\n2026-11-01T00:00:00+00:00,bitcoin\n"
        "2027-04-01T00:00:00+00:00,bitcoin\n", encoding="utf-8")
    (tmp_path / "estado.json").write_text("{}")
    inv = rr.inventario(tmp_path, AGORA)
    assert inv["por_nome"]["historico.csv"]["arquivos"] == 2
    liquidado = next(f for f in inv["fitas"]
                     if f["arquivo"].endswith("funding_liquidado.csv"))
    assert liquidado["politica"] == "nunca_v1"
    assert liquidado["linhas_rotacionaveis_agora"] == 0
    controle = next(f for f in inv["fitas"]
                    if f["arquivo"].endswith("historico.csv")
                    and "sleeves" not in f["arquivo"])
    assert controle["linhas_rotacionaveis_agora"] == 120
    assert controle["projecao_5_anos_bytes"] > controle["bytes"]
    assert inv["outros"] and inv["bytes_total"] > 0


def test_estado_real_so_leitura_e_nada_rotacionavel_ainda():
    estado = Path(__file__).resolve().parent.parent / "state"
    if not estado.exists():
        pytest.skip("no committed state in this clone")
    def retrato():
        return {str(c): (c.stat().st_mtime_ns,
                         hashlib.sha256(c.read_bytes()).hexdigest())
                for c in sorted(estado.rglob("*")) if c.is_file()}
    antes = retrato()
    inv = rr.inventario(estado, datetime(2026, 12, 18, 18, 0, tzinfo=UTC))
    assert retrato() == antes
    assert inv["fitas"] and not [f for f in inv["fitas"] if f["erro"]]
    assert not [f for f in inv["fitas"] if f["inversoes"]]
    # Every tape was born in the current or previous month at design
    # time; the honest dry-run answer today is "nothing to rotate".
    assert sum(f.get("linhas_rotacionaveis_agora", 0)
               for f in inv["fitas"]) == 0


def test_cli_recusa_com_codigo_e_sem_modo_no_lugar(tmp_path, capsys):
    caminho = _historico(tmp_path)
    assert rr.main(["plano", "--arquivo", str(caminho)]) == 0
    caminho.write_bytes(caminho.read_bytes()[:-5])
    assert rr.main(["plano", "--arquivo", str(caminho)]) == 2
    assert "REFUSED" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        rr.main(["rotacionar", "--arquivo", str(caminho)])
