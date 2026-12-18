"""Dated queue item 13, the safe offline parts (2026-12-18).

Three slices, each proved equivalent before it was allowed to be
faster or stricter:

- The hash-chained checkpoint journal (no live caller: demo and
  tests only) replayed its whole chain on every append. This
  process now remembers the digest of the exact bytes it verified;
  one changed byte replays in full. The oracle here is the base
  itself -- the same scenario with the memory cleared before every
  append -- compared byte for byte, refusals included, over torn,
  tampered, truncated and externally written journals.
- A cohort manifest name that would escape the cohort directory
  (``../``, absolute, a separator, a Windows drive) is refused by
  name by the two readers that still followed it; the wallet alert
  already refused it and the cohort runner only runs names the
  code declares. A copy of the real state read byte-identical
  before and after, report and tape references alike.
- Same-instant line diffing was quadratic; the indexed version is
  compared against the base algorithm, copied here as the oracle,
  over duplicates, mixed schemas and random files.

Fictitious money only; synthetic states throughout.
"""
import json
import random
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pytest

from simulador import estado_atomico, relatorio_coorte
from simulador.ciclo_idempotente import _chave_linha, _linhas_que_faltam
from simulador.estado_atomico import nome_de_pasta_seguro, replay_journal
from simulador.fitas_idempotentes import _referencias

A1 = "2026-12-19T00:00:00+00:00"


# --- checkpoint journal: remembered verification, same bytes -----------

def _registrar(caminho, estado, quando, frio):
    if frio:                       # the base: no memory, full replay
        estado_atomico._JOURNAL_VERIFICADO.clear()
    try:
        return ("ok", estado_atomico.registrar_checkpoint(
            caminho, estado, quando))
    except Exception as erro:      # noqa: BLE001 -- the refusal IS the data
        return (type(erro).__name__,
                str(erro).replace(str(caminho), "<journal>"))


def _cenario(caminho, mutacao, frio, inicial=None):
    if inicial is not None:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(inicial)
    saidas = [_registrar(caminho, {"caixa_usd": 10_000 - i, "nota": "ação"},
                         f"2026-12-18T{i:02d}:00:00+00:00", frio)
              for i in range(5)]
    if mutacao is not None and caminho.exists():
        caminho.write_bytes(mutacao(caminho.read_bytes()))
    saidas.append(_registrar(caminho, {"caixa_usd": 1.0}, "depois", frio))
    saidas.append(_registrar(caminho, {"caixa_usd": 2.0}, "depois2", frio))
    return saidas, caminho.read_bytes() if caminho.exists() else None


def _linhas(brutos):
    return [l for l in brutos.split(b"\n") if l.strip()]


def _adulterar_meio(brutos):
    linhas = _linhas(brutos)
    linhas[1] = linhas[1].replace(b"9999", b"9998", 1)   # same size
    return b"\n".join(linhas) + b"\n"


def _externo_valido(brutos):
    """A checkpoint another writer appended correctly."""
    ultima = json.loads(_linhas(brutos)[-1])
    corpo = {"seq": ultima["seq"] + 1, "quando": "externo",
             "estado": {"caixa_usd": 7.0}}
    linha = {**corpo, "anterior": ultima["hash"],
             "hash": estado_atomico._hash_linha(ultima["hash"], corpo)}
    return brutos + (json.dumps(linha, ensure_ascii=False) + "\n").encode()


_MUTACOES = {
    "nenhuma": None,
    "rasgada": lambda b: b + b'{"seq": 6, "quan',
    "rasgada_unicode": lambda b: b + '{"nota": "aç'.encode()[:-1],
    "adulterada_meio_mesmo_tamanho": _adulterar_meio,
    "hash_trocado": lambda b: b.replace(
        json.loads(_linhas(b)[2])["hash"].encode(), b"f" * 64, 1),
    "seq_quebrada": lambda b: b"\n".join(_linhas(b)[:2] + _linhas(b)[3:])
    + b"\n",
    "truncada_metade": lambda b: b[:len(b) // 2],
    "lixo_final": lambda b: b + b"nao-json\n",
    "ultima_duplicada": lambda b: b + _linhas(b)[-1] + b"\n",
    "linhas_em_branco": lambda b: b"\n\n" + b + b"\n\n",
    "esvaziada": lambda b: b"",
    "externo_valido": _externo_valido,
    "restaurada_antiga": lambda b: b"\n".join(_linhas(b)[:3]) + b"\n",
}


@pytest.mark.parametrize("nome", sorted(_MUTACOES))
def test_journal_warm_memory_is_byte_identical_to_full_replay(tmp_path, nome):
    frio = _cenario(tmp_path / "frio" / "j.jsonl", _MUTACOES[nome], True)
    quente = _cenario(tmp_path / "quente" / "j.jsonl", _MUTACOES[nome],
                      False)
    assert quente == frio


@pytest.mark.parametrize("inicial", [b"", b"\n\n", b"lixo{", b'{"x": 1}\n',
                                     b'{"seq": 1}\n', b"lixo\nlixo2\n"])
def test_journal_odd_starting_files_keep_the_base_answer(tmp_path, inicial):
    frio = _cenario(tmp_path / "frio" / "j.jsonl", None, True, inicial)
    quente = _cenario(tmp_path / "quente" / "j.jsonl", None, False, inicial)
    assert quente == frio


def test_journal_skips_replay_only_for_the_exact_verified_bytes(
        tmp_path, monkeypatch):
    caminho = tmp_path / "j.jsonl"
    chamadas = []
    original = estado_atomico.replay_journal
    monkeypatch.setattr(estado_atomico, "replay_journal",
                        lambda j: (chamadas.append(j), original(j))[1])
    for i in range(30):
        estado_atomico.registrar_checkpoint(caminho, {"ciclos": i}, f"t{i}")
    assert chamadas == []          # born here, verified as it grew
    estado_atomico._JOURNAL_VERIFICADO.clear()   # a fresh process
    estado_atomico.registrar_checkpoint(caminho, {"ciclos": 30}, "t30")
    assert len(chamadas) == 1      # verifies the whole chain once
    estado_atomico.registrar_checkpoint(caminho, {"ciclos": 31}, "t31")
    assert len(chamadas) == 1
    # One tampered byte, same size: full replay, loud refusal, and
    # nothing appended over a broken chain.
    antes = caminho.read_bytes()
    caminho.write_bytes(antes.replace(b'"ciclos": 1}', b'"ciclos": 9}', 1))
    with pytest.raises(estado_atomico.EstadoIlegivel):
        estado_atomico.registrar_checkpoint(caminho, {"ciclos": 32}, "t32")
    assert len(chamadas) == 2
    assert caminho.read_bytes() != antes
    assert replay_journal(caminho)[1]["integro"] is False


# --- manifest names never leave the cohort directory ---------------------

@pytest.mark.parametrize("nome", ["controle", "buy_and_hold", "a-b.c",
                                  "tese_2"])
def test_plain_wallet_names_pass(nome):
    assert nome_de_pasta_seguro(nome)


@pytest.mark.parametrize("nome", ["../fora", "..", ".", "", "/etc/x",
                                  "a/b", "a\\b", "..\\fora", "C:x",
                                  "C:\\x", "a\x00b", None, 3])
def test_escaping_manifest_names_are_refused(nome):
    assert not nome_de_pasta_seguro(nome)


def _fita(pasta, valor=10_000.0):
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "ciclos.jsonl").write_text(json.dumps({
        "chave": A1, "tese": pasta.name, "versao": "sintetico",
        "livro": "ok", "eventos": [],
        "valor_total_usd": valor, "caixa_usd": valor,
        "exposicao_long_usd": 0.0, "taxas_acumuladas_usd": 0.0,
        "valoracao": {},
        "carteira_depois": {"caixa_usd": valor, "posicoes": {},
                            "cooldowns": {}}}) + "\n", encoding="utf-8")


def test_cohort_report_refuses_an_escaping_name_and_keeps_the_rest(tmp_path):
    pasta = tmp_path / "coorte_robo"
    _fita(tmp_path / "fora", valor=99_999.0)   # readable, if followed
    for nome in ("buy_and_hold", "dca"):
        _fita(pasta / nome)
    (pasta / "manifesto.json").write_text(json.dumps({
        "nascimento": A1, "rotulo": "sintetico", "teses": ["../fora"],
        "reguas": ["buy_and_hold", "dca"],
        "capital_por_carteira_usd": 10_000.0}), encoding="utf-8")
    r = relatorio_coorte.relatorio(tmp_path)
    assert "../fora" not in r["teses"]
    assert r["saude"]["ilegiveis"] == ["../fora"]
    assert any("sairia da pasta da coorte" in p
               for p in r["saude"]["problemas"])
    assert set(r["teses"]) == {"buy_and_hold", "dca"}
    assert "99999" not in json.dumps(r)        # the outside tape, unread


def test_tape_guard_never_reads_an_escaping_manifest_name(tmp_path):
    pasta = tmp_path / "coorte_robo"
    _fita(tmp_path / "fora")
    _fita(pasta / "dca")
    (pasta / "manifesto.json").write_text(json.dumps(
        {"teses": ["../fora", "/absoluto", "a/b"], "reguas": ["dca"]}))
    referencias = _referencias(tmp_path)
    # Live wallet (absent), the three escaping names as doubt, and
    # the real ruler read exactly as before.
    assert referencias[1:4] == [None, None, None]
    assert referencias[4] == datetime(2026, 12, 19, tzinfo=timezone.utc)


# --- same-instant diffing: indexed, same multiset ------------------------

def _faltam_base(decisoes, existentes):
    """The base algorithm, verbatim in behavior: the oracle."""
    existentes = list(existentes)
    if not existentes:
        return list(decisoes)
    faltam = []
    for decisao in decisoes:
        chaves = tuple(decisao.keys())
        presentes = Counter(_chave_linha(r, chaves) for r in existentes)
        chave = _chave_linha(decisao, chaves)
        if presentes[chave] > 0:
            existentes.pop(next(
                i for i, r in enumerate(existentes)
                if _chave_linha(r, chaves) == chave))
        else:
            faltam.append(decisao)
    return faltam


def _comparar(decisoes, existentes):
    conhecidas = [dict(r) for r in existentes]
    esperado = _faltam_base(
        decisoes, [r for r in existentes
                   if r.get("quando") == decisoes[0].get("quando")])
    assert _linhas_que_faltam(Path("nao-existe.csv"), decisoes,
                              conhecidas=conhecidas) == esperado


def test_diffing_matches_the_base_on_duplicates_and_mixed_schemas():
    t = "2026-12-18T00:00:00+00:00"
    existentes = [
        {"quando": t, "moeda": "BTC", "valor": "1", "extra": "x"},
        {"quando": t, "moeda": "BTC", "valor": "1", "extra": "y"},
        {"quando": t, "moeda": "ETH", "valor": None, "extra": ""},
        {"quando": "outro", "moeda": "BTC", "valor": "1", "extra": "x"},
    ]
    # A row taken under the narrow schema is gone under the wide one,
    # and the first match in file order is the one taken.
    _comparar([{"quando": t, "moeda": "BTC"},
               {"quando": t, "moeda": "BTC", "valor": "1", "extra": "x"},
               {"quando": t, "moeda": "BTC", "valor": "1", "extra": "y"},
               {"quando": t, "moeda": "ETH", "valor": ""},
               {"quando": t, "moeda": "SOL", "valor": "2"}], existentes)
    _comparar([{"quando": t, "moeda": "BTC"}] * 4, existentes)
    rng = random.Random(13)
    for _ in range(300):
        def linha():
            dados = {"quando": t, "moeda": rng.choice("ABC"),
                     "valor": rng.choice([None, "1", "2", 1])}
            if rng.random() < 0.5:
                dados["extra"] = rng.choice(["", "x"])
            if rng.random() < 0.3:
                dados.pop("valor")
            return dados
        _comparar([linha() for _ in range(rng.randrange(1, 12))],
                  [linha() for _ in range(rng.randrange(0, 12))])
