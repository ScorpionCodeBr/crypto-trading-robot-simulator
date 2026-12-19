"""Manual alerta_ciclo CLI: a manual OK must not hide a dead wallet.

The named DATED_QUEUE slice (2026-12-18): the live checker chain
already judges every wallet (``alerta_carteiras``), but the manual
``python -m simulador.alerta_ciclo`` judged only the control, so a
person checking by hand could read OK, exit 0, over a wallet stopped
for six control cycles. The CLI now reuses that same judge -- same
missed-cycle lines, same last-row-only claim, the control's 2.5h/6h
untouched -- and its exit is the worse of the two, exactly as the
chain's already was. ``verificar`` itself stays control-only: the
chain and the rehearsal call it and then judge wallets themselves,
so widening it would judge every wallet twice and change their
decisions behind their backs.

Every fixture is synthetic (``SYNTHETIC-FIXTURE`` in its rows), in
``tmp_path``, against a fixed clock. Oracles counted by hand, the
same clock as test_alerta_carteiras: the control runs hourly at :25
from 00:25 to 11:25 on 2026-12-20, "now" is 12:00, so a wallet last
seen at 10:25 missed one control cycle (the duplicate guard's
legitimate asymmetry), 09:25 missed two (alert, code 1), 05:25
missed six (stopped, code 2). No network, no cycle, no live write.
"""
import json
from pathlib import Path

from simulador.alerta_carteiras import PROBLEMAS_LISTADOS
from simulador.alerta_ciclo import main, verificar

AGORA = "2026-12-20T12:00:00+00:00"
CABECALHO = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
             "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n")
ROTULO = "SYNTHETIC-FIXTURE"


def _quando(hora):
    return f"2026-12-20T{hora:02d}:25:00+00:00"


def _csv(caminho, horas, ultima=None):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    linhas = "".join(
        f"{_quando(h)},10000,10000,0.0,{ROTULO},0,0.0,0.0\n"
        for h in horas)
    caminho.write_text(CABECALHO + linhas + (ultima or ""),
                       encoding="utf-8")
    return caminho


def _estado(tmp_path, controle=range(0, 12)):
    estado = tmp_path / "state"
    _csv(estado / "evolucao.csv", controle)
    # The committed registry (item 17, 2026-12-18), empty: these
    # fixtures judge recorded wallets; the registry's own tests are
    # test_registro_carteiras.
    (estado / "registro_carteiras.json").write_text(
        '{"sleeves": [], "aposentadas": []}', encoding="utf-8")
    return estado


def _sleeve(estado, nome, horas, **kw):
    return _csv(estado / "sleeves" / nome / "evolucao.csv", horas, **kw)


def _coorte(estado, carteiras):
    pasta = estado / "coorte_robo"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "manifesto.json").write_text(json.dumps({
        "nascimento": _quando(0), "rotulo": ROTULO,
        "teses": list(carteiras), "reguas": []}), encoding="utf-8")
    for nome, hora in carteiras.items():
        alvo = pasta / nome / "ciclos.jsonl"
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(json.dumps({
            "chave": _quando(hora), "tese": nome, "ciclo": 1,
            "simulado": True, "rotulo": ROTULO}) + "\n",
            encoding="utf-8")
    return pasta


def _cli(estado, capsys, agora=AGORA):
    codigo = main(["--evolucao", str(estado / "evolucao.csv"),
                   "--agora", agora])
    return codigo, capsys.readouterr().out


# --- the defect this slice exists for ---------------------------------------

def test_carteira_morta_atras_de_controle_fresco_nao_le_ok(
        tmp_path, capsys):
    # Control fresh at 11:25, sleeve last at 05:25: six missed
    # control cycles. On the base this printed OK and exited 0.
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 6))
    _sleeve(estado, "reversao", range(0, 12))
    codigo, saida = _cli(estado, capsys)
    assert codigo == 2
    # The first word a hurried reader sees is the whole tree's, not
    # the control's alone; [ok] still names the control's own state.
    assert saida.startswith("ALERT [ok] ")
    assert "ALERT [morto] sleeve/dca:" in saida
    assert "last 6 control cycle(s)" in saida
    assert "wallets: 2 checked, 1 problem(s)" in saida
    assert "sleeve/reversao" not in saida  # healthy wallets unlisted


def test_carteira_atrasada_sai_1_e_coorte_conta(tmp_path, capsys):
    # Cohort wallet at 09:25 missed two: proof it did not run a
    # cycle it was offered, short of stopped.
    estado = _estado(tmp_path)
    _coorte(estado, {"tendencia": 9, "controle": 11})
    codigo, saida = _cli(estado, capsys)
    assert codigo == 1
    assert "ALERT [atrasado] cohort/tendencia:" in saida
    assert "wallets: 2 checked, 1 problem(s)" in saida


def test_carteira_no_futuro_e_relogio(tmp_path, capsys):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 12),
            ultima=f"{_quando(13)},10000,10000,0.0,{ROTULO},0,0.0,0.0\n")
    codigo, saida = _cli(estado, capsys)
    assert codigo == 1
    assert "ALERT [relogio] sleeve/dca:" in saida


# --- healthy stays healthy, on the judge's own lines -----------------------

def test_tudo_fresco_sai_0_e_diz_quantas_conferiu(tmp_path, capsys):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 12))
    _sleeve(estado, "reversao", range(0, 12))
    _coorte(estado, {"tendencia": 11, "controle": 11})
    codigo, saida = _cli(estado, capsys)
    assert codigo == 0
    assert saida.startswith("OK [ok] ")
    assert "wallets: 4 checked, none silent or unreadable" in saida
    assert "ALERT" not in saida


def test_um_ciclo_perdido_continua_legitimo(tmp_path, capsys):
    # 10:25 against a control at 11:25 is the duplicate guard's one
    # legitimate asymmetry; this slice moved no threshold.
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 11))
    codigo, saida = _cli(estado, capsys)
    assert codigo == 0
    assert "none silent or unreadable" in saida


def test_sem_carteira_ao_lado_diz_que_e_so_o_controle(tmp_path, capsys):
    # A control CSV copied out of its tree checks no wallet; that is
    # named, never dressed as wallets verified.
    estado = _estado(tmp_path)
    codigo, saida = _cli(estado, capsys)
    assert codigo == 0
    assert "wallets: 0 recorded wallets beside the control" in saida
    assert "the control alone" in saida


# --- the control keeps its own meaning --------------------------------------

def test_controle_morto_falha_igual_sem_inventar_carteira(
        tmp_path, capsys):
    # Now 20:00, control last 11:25 (8.6h: dead, 2). The wallet
    # recorded the control's last cycle, so relative silence is
    # zero: the whole tree stopped is the control alert's job alone.
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 12))
    codigo, saida = _cli(estado, capsys,
                         agora="2026-12-20T20:00:00+00:00")
    assert codigo == 2
    assert saida.startswith("ALERT [morto] ")
    assert "What to check, in order:" in saida
    assert "No prices this cycle" in saida
    assert "wallets: 1 checked, none silent or unreadable" in saida
    assert "ALERT [" not in saida.split("\n", 1)[1]


def test_saida_e_a_pior_das_duas(tmp_path, capsys):
    # Now 15:00: control 3.6h silent (late, 1), sleeve six control
    # cycles behind (stopped, 2). Neither softens the other.
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 6))
    codigo, saida = _cli(estado, capsys,
                         agora="2026-12-20T15:00:00+00:00")
    assert codigo == 2
    assert saida.startswith("ALERT [atrasado] ")
    assert "ALERT [morto] sleeve/dca:" in saida


def test_verificar_continua_so_o_controle(tmp_path):
    # The chain and the rehearsal call verificar and then judge
    # wallets themselves; widening verificar would double-judge and
    # change their decisions. Only the CLI's exit widened.
    from datetime import datetime, timezone
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 6))
    saude = verificar(estado / "evolucao.csv",
                      datetime(2026, 12, 20, 12, tzinfo=timezone.utc))
    assert saude["status"] == "ok" and saude["codigo"] == 0


# --- corruption is refused by name, never a traceback ----------------------

def test_carteira_corrompida_alerta_pelo_nome(tmp_path, capsys):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 12),
            ultima=f"isto-nao-e-data,10000,10000,0.0,{ROTULO},0,0,0\n")
    codigo, saida = _cli(estado, capsys)  # returns; raises nothing
    assert codigo == 2
    assert "ALERT [ilegivel] sleeve/dca:" in saida
    assert "no valid timestamp" in saida
    assert "Traceback" not in saida


def test_manifesto_corrompido_alerta_pelo_nome(tmp_path, capsys):
    estado = _estado(tmp_path)
    pasta = estado / "coorte_robo"
    pasta.mkdir(parents=True)
    (pasta / "manifesto.json").write_text("{ nao e json",
                                          encoding="utf-8")
    codigo, saida = _cli(estado, capsys)
    assert codigo == 2
    assert "ALERT [ilegivel] cohort/manifesto:" in saida


def test_controle_ilegivel_nao_alega_carteira_nenhuma(tmp_path, capsys):
    # No control timestamps: relative silence is unverifiable. The
    # control already exits 2; wallets are named unchecked, neither
    # healthy nor invented failures.
    estado = tmp_path / "state"
    _sleeve(estado, "dca", range(0, 6))
    codigo, saida = _cli(estado, capsys)
    assert codigo == 2
    assert "wallets not checked" in saida
    assert "no wallet health is claimed" in saida
    assert "sleeve/dca" not in saida


# --- bounded, inert output --------------------------------------------------

def test_lista_tem_teto_e_a_saida_cobre_o_conjunto(tmp_path, capsys):
    estado = _estado(tmp_path)
    total = PROBLEMAS_LISTADOS + 5
    for i in range(total):
        _sleeve(estado, f"parada-{i:03d}", range(0, 6))
    codigo, saida = _cli(estado, capsys)
    assert codigo == 2
    assert saida.count("ALERT [morto] sleeve/") == PROBLEMAS_LISTADOS
    assert "and 5 more wallet problem(s) not listed" in saida
    assert f"wallets: {total} checked, {total} problem(s)" in saida


def test_nome_hostil_nao_pinta_o_terminal(tmp_path, capsys):
    # A directory name is text read from a tree: an escape sequence,
    # a mention or markup in it must not reach the terminal raw --
    # the same nome_seguro the wallet issue already owes a name.
    estado = _estado(tmp_path)
    _sleeve(estado, "\x1b[31m@dono`x`", range(0, 6))
    codigo, saida = _cli(estado, capsys)
    assert codigo == 2
    assert "\x1b" not in saida and "@dono" not in saida
    assert "ALERT [morto] sleeve/" in saida


def test_agora_invalido_e_erro_de_uso_nao_traceback(tmp_path, capsys):
    import pytest
    estado = _estado(tmp_path)
    with pytest.raises(SystemExit) as saida:
        main(["--evolucao", str(estado / "evolucao.csv"),
              "--agora", "nao-e-data"])
    assert saida.value.code == 2
    erro = capsys.readouterr().err
    assert "--agora is not an ISO timestamp" in erro
    assert "Traceback" not in erro


def test_cli_nunca_escreve_na_arvore(tmp_path, capsys):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 6))
    _coorte(estado, {"tendencia": 11})
    antes = {p: p.read_bytes() for p in sorted(estado.rglob("*"))
             if p.is_file()}
    _cli(estado, capsys)
    depois = {p: p.read_bytes() for p in sorted(estado.rglob("*"))
              if p.is_file()}
    assert antes == depois
    assert Path(estado / "evolucao.csv").exists()
