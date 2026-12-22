"""Failure injection: exceptions, ENOSPC, Ctrl+C and hard crashes (os._exit) at every step of install and restore."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from dlptbr_installer import core
from installer_helpers import make_world, read

GAME, SYSTEM, TROPHY = "data/GAME.cpk", "data/SYSTEM.cpk", "sce_sys/trophy/NPWR00000_00/TROPHY.TRP"
SRC = str(Path(core.__file__).resolve().parents[1])  # works in the monorepo and in the standalone candidate


@pytest.fixture(autouse=True)
def no_real_emulator(monkeypatch):
    monkeypatch.setattr(core, "running_emulators", lambda: [])


@pytest.fixture
def world(tmp_path):
    game, pkgd, backup, info = make_world(tmp_path)
    return game, core.load_package(pkgd), backup, info


def clean(game):
    return not list(game.rglob("*.ptbr-*")) and not (game / core.JOURNAL).exists() and not (game / core.LOCK).exists()


def original(game, info):
    return all(read(game, p) == info[p][0] for p in info)


@pytest.mark.parametrize("point", ["after_backup", "decode", "before_commit", "after_first_replace", "before_verify"])
def test_exception_at_each_install_step_rolls_back(world, monkeypatch, point):
    game, pkg, backup, info = world
    monkeypatch.setenv("PTBR_FAULT", point)
    with pytest.raises(RuntimeError, match="injected"):
        core.apply(pkg, game, backup, include_optional={"trophy"})
    assert original(game, info) and clean(game)
    monkeypatch.delenv("PTBR_FAULT", raising=False)
    assert core.apply(pkg, game, backup, include_optional={"trophy"})[0] == "installed"  # and it works afterwards
    assert all(read(game, p) == info[p][1] for p in info)


@pytest.mark.parametrize("point", ["decode", "after_first_replace", "copy_verify"])
def test_disk_full_mid_install_rolls_back(world, monkeypatch, point):
    game, pkg, backup, info = world
    monkeypatch.setenv("PTBR_FAULT", point + ":enospc")
    with pytest.raises(core.InstallerError, match="E/S|No space") as e:
        core.apply(pkg, game, backup)
    assert e.value.code == 10 and original(game, info) and clean(game)


def test_ctrl_c_mid_install_keeps_originals(world, monkeypatch):
    game, pkg, backup, info = world
    monkeypatch.setenv("PTBR_FAULT", "after_first_replace:interrupt")
    with pytest.raises(core.Cancelled):
        core.apply(pkg, game, backup)
    assert original(game, info) and clean(game)


def test_backup_survives_and_is_reused_after_failure(world, monkeypatch):
    game, pkg, backup, info = world
    monkeypatch.setenv("PTBR_FAULT", "before_commit")
    with pytest.raises(RuntimeError):
        core.apply(pkg, game, backup)
    assert core.status(pkg, game, backup).by_path(GAME).backup_ok is True


def run_cli(args, fault=None):
    env = dict(os.environ, PYTHONPATH=SRC)
    env.pop("PTBR_FAULT", None)
    if fault:
        env["PTBR_FAULT"] = fault
    return subprocess.run([sys.executable, "-m", "dlptbr_installer", *args, "--ignorar-emulador"], env=env, capture_output=True, text=True)


def cli_args(game, pkg, backup):
    return ["--jogo", str(game), "--pacote", str(pkg.root), "--backup-dir", str(backup)]


@pytest.mark.parametrize("point", ["before_commit", "after_first_replace", "before_verify"])
def test_hard_crash_during_install_then_recover(world, point):
    game, pkg, backup, info = world
    r = run_cli(["instalar", *cli_args(game, pkg, backup)], fault=point + ":exit")
    assert r.returncode == 77
    assert (game / core.JOURNAL).exists()
    rep = core.status(pkg, game, backup)
    assert rep.journal and any("interrompida" in n for n in rep.notes)
    # install and restore both refuse until the interrupted operation is recovered
    assert run_cli(["instalar", *cli_args(game, pkg, backup)]).returncode == 3
    assert run_cli(["restaurar", *cli_args(game, pkg, backup)]).returncode == 3
    r = run_cli(["recuperar", *cli_args(game, pkg, backup)])
    assert r.returncode == 0, r.stderr
    assert original(game, info) and clean(game)
    assert run_cli(["instalar", *cli_args(game, pkg, backup)]).returncode == 0
    assert read(game, GAME) == info[GAME][1]


def test_hard_crash_leaves_a_mixed_state_that_status_reports(world):
    game, pkg, backup, info = world
    run_cli(["instalar", *cli_args(game, pkg, backup)], fault="after_first_replace:exit")
    rep = core.status(pkg, game, backup)
    core_states = {f.entry.path: f.state for f in rep.files}
    assert core_states[GAME] == core.PATCHED and core_states[SYSTEM] == core.ORIGINAL and rep.partial


def test_hard_crash_during_restore_is_completed_by_recover(world):
    game, pkg, backup, info = world
    assert run_cli(["instalar", "--trofeus", *cli_args(game, pkg, backup)]).returncode == 0
    r = run_cli(["restaurar", *cli_args(game, pkg, backup)], fault="after_first_replace:exit")
    assert r.returncode == 77
    mixed = {f.entry.path: f.state for f in core.status(pkg, game, backup).files}
    assert core.ORIGINAL in mixed.values() and core.PATCHED in mixed.values()
    assert run_cli(["recuperar", *cli_args(game, pkg, backup)]).returncode == 0
    assert original(game, info) and clean(game)


def test_exception_during_restore_keeps_files_intact_and_recoverable(world, monkeypatch):
    game, pkg, backup, info = world
    core.apply(pkg, game, backup, include_optional={"trophy"})
    monkeypatch.setenv("PTBR_FAULT", "after_first_replace")
    with pytest.raises(RuntimeError):
        core.restore(pkg, game, backup)
    assert not list(game.rglob("*.ptbr-new"))
    for e in pkg.entries:
        assert core.file_state(game / e.path, e) in (core.ORIGINAL, core.PATCHED)  # never half-written
    monkeypatch.delenv("PTBR_FAULT", raising=False)
    assert core.recover(pkg, game, backup)[0] == "restore completed"
    assert original(game, info) and clean(game)


def test_enospc_during_restore_gives_clear_message(world, monkeypatch):
    game, pkg, backup, info = world
    core.apply(pkg, game, backup)
    monkeypatch.setenv("PTBR_FAULT", "copy_verify:enospc")
    with pytest.raises(core.InstallerError, match="incompleta") as e:
        core.restore(pkg, game, backup)
    assert e.value.code == 10 and not list(game.rglob("*.ptbr-new"))
    monkeypatch.delenv("PTBR_FAULT", raising=False)
    core.recover(pkg, game, backup)
    assert original(game, info)


def test_rollback_with_missing_backup_keeps_journal_and_says_so(world, monkeypatch):
    game, pkg, backup, info = world
    orig_replace = os.replace
    state = {"n": 0}

    def boom(src, dst):
        if Path(dst) == game / SYSTEM:
            # backup of GAME is lost right before the second replacement fails
            core.backup_path(backup, pkg.entries[0]).unlink()
            raise PermissionError("locked by another program (injected)")
        return orig_replace(src, dst)
    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(core.InstallerError, match="reversão falhou") as e:
        core.apply(pkg, game, backup)
    assert e.value.code == 9 and (game / core.JOURNAL).exists()
