"""Safe cycle push against throwaway repos: race, conflict, never force."""
import os
import shutil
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


def _rodar(pasta, extra=None):
    env = {**os.environ, "PUSH_ESTADO_ESPERA": "0", **(extra or {})}
    return subprocess.run(["bash", str(SCRIPT), "main"], cwd=pasta,
                          capture_output=True, text=True, env=env)


def _shim_git(pasta, corpo):
    """PATH shim: run `corpo` (sh, $1 = git subcommand) before real git."""
    b = pasta / "bin"; b.mkdir()
    (b / "git").write_text(
        "#!/bin/sh\n" + corpo + f'\nexec {shutil.which("git")} "$@"\n')
    (b / "git").chmod(0o755)
    return {"PATH": f"{b}:{os.environ['PATH']}"}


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


# --- adversarial round 2026-12-18 (SAFE_PUSH.md) ---------------------

def test_last_merge_always_gets_its_push(repos):
    # Defect 1: the old loop merged after its last failed push and
    # exited 1 without pushing the merge (red with TENTATIVAS=1).
    remoto, a, b = repos
    (b / "codigo.py").write_text("v = 2\n")
    _git(b, "commit", "-qam", "code"); _git(b, "push", "-q", "origin", "main")
    (a / "state" / "estado.json").write_text('{"ciclo": 2}\n')
    r = _rodar(a, {"PUSH_ESTADO_TENTATIVAS": "1"})
    assert r.returncode == 0 and "pushed on retry 1" in r.stdout, r.stdout + r.stderr


def test_merge_does_not_depend_on_fetch_refspec(repos):
    # Defect 2: merging origin/main merges a stale ref when the clone
    # has no refspec mapping it; FETCH_HEAD is what the fetch wrote.
    remoto, a, b = repos
    _git(a, "config", "--unset", "remote.origin.fetch")
    (b / "codigo.py").write_text("v = 2\n")
    _git(b, "commit", "-qam", "code"); _git(b, "push", "-q", "origin", "main")
    (a / "state" / "estado.json").write_text('{"ciclo": 2}\n')
    assert _rodar(a).returncode == 0


def test_transient_fetch_failure_is_retried_not_fatal(repos, tmp_path):
    # Defect 3: under set -e one failed fetch ended the script (128),
    # so the bounded retries never covered a network blip.
    remoto, a, b = repos
    (b / "codigo.py").write_text("v = 2\n")
    _git(b, "commit", "-qam", "code"); _git(b, "push", "-q", "origin", "main")
    (a / "state" / "estado.json").write_text('{"ciclo": 2}\n')
    marca = tmp_path / "fetch-falhou"
    env = _shim_git(tmp_path,
                    f'if [ "$1" = fetch ] && [ ! -f {marca} ]; '
                    f'then touch {marca}; exit 128; fi')
    r = _rodar(a, env)
    assert r.returncode == 0 and "fetch failed" in r.stderr, r.stdout + r.stderr


def test_race_between_commit_and_push_faithful_to_runner(repos, tmp_path):
    # The runner shape: full clone (fetch-depth 0), cycle writes state,
    # and the concurrent code push lands AFTER the state commit and
    # BEFORE the first push reaches the remote (shim on `git push`).
    remoto, a, b = repos
    (b / "codigo.py").write_text("v = 2\n")
    _git(b, "commit", "-qam", "code")              # prepared, NOT pushed
    (a / "state" / "estado.json").write_text('{"ciclo": 2}\n')
    (a / "state" / "evolucao.csv").write_text("h\n1\n2\n")
    marca, git_real = tmp_path / "concorreu", shutil.which("git")
    env = _shim_git(tmp_path,
                    f'if [ "$1" = push ] && [ ! -f {marca} ]; then touch {marca}; '
                    f'(cd {b} && {git_real} push -q origin main); fi')
    r = _rodar(a, env)
    assert r.returncode == 0 and "pushed on retry 1" in r.stdout, r.stdout + r.stderr
    c = _clone(remoto, a.parent / "c")
    assert (c / "codigo.py").read_text() == "v = 2\n"          # nothing lost
    assert '"ciclo": 2' in (c / "state" / "estado.json").read_text()
    pais = _git(c, "rev-list", "--parents", "-n", "1", "HEAD").stdout.split()
    assert len(pais) == 3                                       # a merge, no rewrite


def test_concurrent_different_state_files_merge_clean(repos):
    remoto, a, b = repos
    (b / "state" / "outro.json").write_text('{"manual": true}\n')
    _git(b, "add", "-A"); _git(b, "commit", "-qm", "other state file")
    _git(b, "push", "-q", "origin", "main")
    (a / "state" / "estado.json").write_text('{"ciclo": 2}\n')
    assert _rodar(a).returncode == 0
    c = _clone(remoto, a.parent / "c")
    assert (c / "state" / "outro.json").exists()
    assert '"ciclo": 2' in (c / "state" / "estado.json").read_text()


def test_same_csv_appended_by_both_is_red_never_guessed(repos):
    # Append-only CSVs do NOT auto-merge at EOF: both sides appending
    # is a real conflict. Strategy (SAFE_PUSH.md): red, remote intact,
    # failed state kept as a run artifact -- never -X ours/theirs.
    remoto, a, b = repos
    (a / "state" / "evolucao.csv").write_text("h\n1\n")
    _git(a, "add", "-A"); _git(a, "commit", "-qm", "csv")
    _git(a, "push", "-q", "origin", "main")
    _git(b, "pull", "-q")
    (b / "state" / "evolucao.csv").write_text("h\n1\n99\n")
    _git(b, "commit", "-qam", "manual state"); _git(b, "push", "-q", "origin", "main")
    (a / "state" / "evolucao.csv").write_text("h\n1\n2\n")
    r = _rodar(a)
    assert r.returncode == 1 and "MERGE CONFLICT" in r.stderr
    c = _clone(remoto, a.parent / "c")
    assert (c / "state" / "evolucao.csv").read_text() == "h\n1\n99\n"
    assert (a / "state" / "evolucao.csv").read_text() == "h\n1\n2\n"  # artifact source intact


def test_dirty_files_outside_state_never_ride_along(repos):
    remoto, a, b = repos
    (a / "codigo.py").write_text("v = 666\n")       # dirty tracked
    (a / "PROPOSTA-local.md").write_text("local only\n")  # untracked
    (a / "state" / "estado.json").write_text('{"ciclo": 2}\n')
    assert _rodar(a).returncode == 0
    c = _clone(remoto, a.parent / "c")
    assert (c / "codigo.py").read_text() == "v = 1\n"
    assert not (c / "PROPOSTA-local.md").exists()
