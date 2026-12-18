"""Shadow tapes idempotent on a retried cycle (S17 limit, 2026-12-18).

Synthetic, labelled, no network. Reproduced first on this setup: a
retry ten minutes after a completed cycle was refused by every
wallet and still appended a second observation to the three tapes
written before the theses (funding 4 -> 8 rows, quality 1 -> 2, book
1 -> 2), because a retry mints a fresh instant and exact-timestamp
dedup never sees it. Identity is the wallets' own guard: any wallet
behind records its own instant, which funding evidence and the
cohort key on exactly.
"""
import csv
import json
import time

from simulador.coorte_robo import livro_do_ciclo
from simulador.data import SeriePrecos
from simulador.fitas_idempotentes import ciclo_ja_observado
from simulador.funding_liquidado import registrar_observacoes
from simulador.livro_sombra import registrar_livro_sombra
from simulador.sombra_ciclo import (registrar_qualidade_sombra,
                                    registrar_risco_sombra)

T_ANTES = "2026-12-18T14:53:00+00:00"
T0 = "2026-12-18T15:54:00+00:00"
T_RETRY = "2026-12-18T16:04:00+00:00"      # +10 min, fresh instant
T_SEGUINTE = "2026-12-18T16:55:00+00:00"   # +61 min, the live cadence
SERIES = [SeriePrecos("bitcoin", [100.0] * 40, fonte="binance",
                      preco_atual=100.0)]
FITAS = ("funding_observacoes.csv", "qualidade_sombra.csv",
         "livro_sombra.csv")


class _Resp:
    status_code = 200
    headers = {}

    def json(self):
        return [{"symbol": "BTCUSDT", "bidPrice": "99.99", "bidQty": "2",
                 "askPrice": "100.01", "askQty": "3"}]

    def raise_for_status(self):
        pass


def _carteira(pasta, ultimo, *, marcador=True):
    pasta.mkdir(parents=True, exist_ok=True)
    estado = {"caixa_usd": 10_000.0, "ciclos": 5, "posicoes": {}}
    if marcador:
        estado["ultimo_ciclo_em"] = ultimo
    (pasta / "estado.json").write_text(json.dumps(estado))
    (pasta / "evolucao.csv").write_text(
        f"quando,valor_total_usd\n{ultimo},10000.0\n")


def _estado(base, ultimo=T_ANTES):
    _carteira(base, ultimo)
    _carteira(base / "sleeves" / "dca", ultimo)
    return base


def _fitas(base, quando, chamadas=None):
    def http_get(*a, **k):
        if chamadas is not None:
            chamadas.append(1)
        return _Resp()
    registrar_observacoes(base / FITAS[0], quando,
                          {"bitcoin": 0.0001}, {"bitcoin": "okx"})
    qualidade = registrar_qualidade_sombra(SERIES, base / FITAS[1], quando)
    livro = registrar_livro_sombra(SERIES, base / FITAS[2], quando,
                                   http_get=http_get)
    return qualidade, livro


def _linhas(base, nome):
    caminho = base / nome
    return (list(csv.DictReader(caminho.open()))
            if caminho.exists() else [])


def _completar_ciclo(base, quando):
    _carteira(base, quando)
    _carteira(base / "sleeves" / "dca", quando)


def test_retry_recusado_nao_observa_nada_duas_vezes(tmp_path):
    base = _estado(tmp_path)
    _fitas(base, T0)
    _completar_ciclo(base, T0)
    registrar_risco_sombra(base, T0)
    antes = {n: (base / n).read_bytes() for n in (*FITAS,
                                                  "risco_sombra.json")}
    chamadas = []
    qualidade, livro = _fitas(base, T_RETRY, chamadas)
    registrar_risco_sombra(base, T_RETRY)
    assert qualidade["duplicado_ignorado"] is True
    assert livro["gravadas"] == 0 and chamadas == []   # not even a request
    assert {n: (base / n).read_bytes() for n in antes} == antes
    # The next real cycle observes normally, under its own instant.
    _fitas(base, T_SEGUINTE)
    for nome in FITAS:
        assert sorted({l["quando"] for l in _linhas(base, nome)}) == \
            [T0, T_SEGUINTE]


def test_carteira_atrasada_registra_o_proprio_instante(tmp_path):
    # Crash mid-sleeves: controle persisted T0, dca did not. The
    # retry is dca's legitimate cycle and needs its own rows --
    # funding evidence and the cohort key on the exact instant.
    base = _estado(tmp_path)
    _fitas(base, T0)
    _carteira(base, T0)                       # dca stays at T_ANTES
    _fitas(base, T_RETRY)
    for nome in FITAS:
        assert T_RETRY in {l["quando"] for l in _linhas(base, nome)}
    assert livro_do_ciclo(base / FITAS[2], T_RETRY)["bitcoin"]["mid"] == 100.0


def test_crash_antes_das_carteiras_o_retry_e_o_ciclo(tmp_path):
    # Tapes written, crash before any wallet: the retry IS the hour's
    # cycle. Its row is recorded (a tape-clock floor would break the
    # funding clock and starve the cohort); the orphan stays visible,
    # named as the limit, never silently rewritten away.
    base = _estado(tmp_path)
    _fitas(base, T0)
    _fitas(base, T_RETRY)
    for nome in FITAS:
        assert sorted({l["quando"] for l in _linhas(base, nome)}) == \
            [T0, T_RETRY]
    assert livro_do_ciclo(base / FITAS[2], T_RETRY)


def test_journal_pendente_conta_como_o_ciclo_que_vai_fechar(tmp_path):
    # Crash mid-persistence: the state still shows the cycle before,
    # but recovery finishes T0 from the journal and the guard then
    # refuses the retry. The tapes must see the same identity.
    base = _estado(tmp_path)
    _fitas(base, T0)
    for pasta in (base, base / "sleeves" / "dca"):
        (pasta / "ciclo_pendente.json").write_text(
            json.dumps({"quando": T0, "ciclo": 6}))
    qualidade, livro = _fitas(base, T_RETRY)
    assert qualidade["duplicado_ignorado"] is True and livro["gravadas"] == 0
    assert {l["quando"] for l in _linhas(base, FITAS[0])} == {T0}


def _coorte(base, ultimo):
    pasta = base / "coorte_robo"
    (pasta / "dca").mkdir(parents=True, exist_ok=True)
    (pasta / "manifesto.json").write_text(
        json.dumps({"teses": [], "reguas": ["dca"]}))
    (pasta / "dca" / "ciclos.jsonl").write_text(
        json.dumps({"chave": ultimo, "ciclo": 3, "tese": "dca"}) + "\n")


def test_coorte_atrasada_registra_e_coorte_em_dia_recusa(tmp_path):
    base = _estado(tmp_path)
    _fitas(base, T0)
    _completar_ciclo(base, T0)
    _coorte(base, T_ANTES)        # thesis crashed: its cycle needs a book
    assert ciclo_ja_observado(base / FITAS[2], T_RETRY) is None
    _coorte(base, T0)
    assert ciclo_ja_observado(base / FITAS[2], T_RETRY)
    # A torn final line is not a cycle, and this check never cuts it.
    caminho = base / "coorte_robo" / "dca" / "ciclos.jsonl"
    caminho.write_text(json.dumps({"chave": T_ANTES, "ciclo": 3, "tese": "dca"}) + "\n"
                       + '{"chave": "2026-12-18T15:5')
    assert ciclo_ja_observado(base / FITAS[2], T_RETRY) is None
    assert caminho.read_text().endswith('"2026-12-18T15:5')


def test_legado_sem_marcador_e_duvida_nunca_suprime(tmp_path):
    base = tmp_path
    _carteira(base, T0, marcador=False)       # evolution is the clock
    assert ciclo_ja_observado(base / FITAS[1], T_RETRY)
    (base / "estado.json").write_text("{quebrado")
    assert ciclo_ja_observado(base / FITAS[1], T_RETRY) is None
    # No state at all (a fresh tree, a unit call): exact instant only.
    vazio = tmp_path / "vazio"
    vazio.mkdir()
    _fitas(vazio, T0)
    _fitas(vazio, T0)
    assert len(_linhas(vazio, FITAS[2])) == 1
    _fitas(vazio, T_RETRY)
    assert len(_linhas(vazio, FITAS[2])) == 2


def test_funding_parcial_do_mesmo_instante_e_completado(tmp_path):
    base = _estado(tmp_path)
    registrar_observacoes(base / FITAS[0], T0, {"bitcoin": 0.0001},
                          {"bitcoin": "okx"})
    linhas = (base / FITAS[0]).read_text().splitlines()
    (base / FITAS[0]).write_text("\n".join(linhas[:3]) + "\n")  # crash
    registrar_observacoes(base / FITAS[0], T0, {"bitcoin": 0.0001},
                          {"bitcoin": "okx"})
    assert len(_linhas(base, FITAS[0])) == 4


def test_fita_grande_dedup_por_cauda_limitada(tmp_path):
    base = _estado(tmp_path)
    caminho = base / FITAS[2]
    with caminho.open("w", encoding="utf-8") as f:
        f.write("quando,moeda,estado\n")
        for i in range(120_000):              # ~6 MB, years of cycles
            f.write(f"2020-01-{(i % 28) + 1:02d}T{i % 24:02d}:00:00+00:00,"
                    f"bitcoin,ok\n")
        f.write(f"{T0},bitcoin,ok\n")
    _completar_ciclo(base, T0)
    inicio = time.perf_counter()
    for _ in range(20):
        assert ciclo_ja_observado(caminho, T_RETRY)
        assert ciclo_ja_observado(caminho, T0)
    # 40 checks on a 6 MB tape: a whole-file scan each would be the
    # growing cost SPEED.md forbids; the tail keeps this flat.
    assert time.perf_counter() - inicio < 2.0
