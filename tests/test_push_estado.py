"""Safe cycle push against throwaway repos: race, conflict, never force."""
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "push_estado.sh"


def _git(pasta, *args, check=True):
    return subprocess.run(["git", *args], cwd=pasta, check=check,
                          capture_output=True, text=True)


def _clone(origem, destino):
    _git(destino.parent, "clone", "-q", str(origem), str(destino))
    _git(destino, "config", "user.name", "test")
    _git(destino, "config", "user.email", "test@users.noreply.github.com")
    return destino


@pytest.fixture()
def repos(tmp_path):
    remoto = tmp_path / "remoto.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remoto)],
                   check=True)
    a = _clone(remoto, tmp_path / "a")
    (a / "state").mkdir()
    (a / "state" / "estado.json").write_text('{"ciclo": 1}\n')
    (a / "codigo.py").write_text("v = 1\n")
    _git(a, "add", "-A"); _git(a, "commit", "-qm", "base")
    _git(a, "push", "-q", "origin", "main")
    return remoto, a, _clone(remoto, tmp_path / "b")


def _rodar(pasta):
    return subprocess.run(["bash", str(SCRIPT), "main"], cwd=pasta,
                          capture_output=True, text=True)


def test_concurrent_code_push_is_merged_not_lost(repos):
    remoto, a, b = repos
    (b / "codigo.py").write_text("v = 2\n")          # code front pushes first
    _git(b, "commit", "-qam", "code"); _git(b, "push", "-q", "origin", "main")
    (a / "state" / "estado.json").write_text('{"ciclo": 2}\n')  # cycle, unaware
    r = _rodar(a)
    assert r.returncode == 0, r.stdout + r.stderr
    c = _clone(remoto, a.parent / "c")
    assert (c / "codigo.py").read_text() == "v = 2\n"
    assert '"ciclo": 2' in (c / "state" / "estado.json").read_text()
    assert "force" not in SCRIPT.read_text().split("git push")[1].splitlines()[0]


def test_real_conflict_aborts_red_and_forces_nothing(repos):
    remoto, a, b = repos
    (b / "state" / "estado.json").write_text('{"ciclo": 99}\n')
    _git(b, "commit", "-qam", "other state"); _git(b, "push", "-q", "origin", "main")
    (a / "state" / "estado.json").write_text('{"ciclo": 2}\n')
    r = _rodar(a)
    assert r.returncode == 1 and "MERGE CONFLICT" in r.stderr
    c = _clone(remoto, a.parent / "c")
    assert '"ciclo": 99' in (c / "state" / "estado.json").read_text()
    assert not (a / ".git" / "MERGE_HEAD").exists()  # merge was aborted
