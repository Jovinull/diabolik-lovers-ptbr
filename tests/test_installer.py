"""Installer behaviour on synthetic fixtures: happy path, states, refusals, concurrency, space, locks."""
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from dlptbr_installer import cli, core, vita3k
from installer_helpers import TITLE, make_world, read, sha

GAME, SYSTEM, TROPHY = "data/GAME.cpk", "data/SYSTEM.cpk", "sce_sys/trophy/NPWR00000_00/TROPHY.TRP"
SRC = str(Path(core.__file__).resolve().parents[1])  # works in the monorepo and in the standalone candidate


@pytest.fixture(autouse=True)
def no_real_emulator(monkeypatch):
    monkeypatch.setattr(core, "running_emulators", lambda: [])


@pytest.fixture
def world(tmp_path):
    game, pkgd, backup, info = make_world(tmp_path)
    return game, core.load_package(pkgd), backup, info, tmp_path


def states(game, pkg):
    return {e.path: core.file_state(game / e.path, e) for e in pkg.entries}


def test_apply_restore_roundtrip(world):
    game, pkg, backup, info, _ = world
    assert core.apply(pkg, game, backup)[0] == "installed"
    assert read(game, GAME) == info[GAME][1] and read(game, SYSTEM) == info[SYSTEM][1]
    assert read(game, TROPHY) == info[TROPHY][0], "trophies are optional and stay original"
    assert core.apply(pkg, game, backup)[0] == "already installed"
    r = core.status(pkg, game, backup)
    assert r.by_path(GAME).state == core.PATCHED and r.by_path(GAME).backup_ok is True and not r.notes
    assert core.restore(pkg, game, backup)[0] == "restored"
    assert all(read(game, p) == info[p][0] for p in info)
    assert core.restore(pkg, game, backup)[0] == "already original"
    assert not list(game.rglob("*.ptbr-*")) and not (game / core.JOURNAL).exists() and not (game / core.LOCK).exists()


def test_trophy_optional_and_restored_together(world):
    game, pkg, backup, info, _ = world
    core.apply(pkg, game, backup, include_optional={"trophy"})
    assert read(game, TROPHY) == info[TROPHY][1]
    core.restore(pkg, game, backup)
    assert read(game, TROPHY) == info[TROPHY][0]
    core.apply(pkg, game, backup, include_optional={"trophy"})
    assert core.apply(pkg, game, backup)[0] == "already installed"  # core only: trophy stays as it is
    assert read(game, TROPHY) == info[TROPHY][1]


def test_missing_optional_trophy_is_skipped(world):
    game, pkg, backup, info, _ = world
    (game / TROPHY).unlink()
    out, notes = core.apply(pkg, game, backup, include_optional={"trophy"})
    assert out == "installed" and any("opcional" in n for n in notes)


def test_translation_installed_without_backup(world):
    game, pkg, backup, info, _ = world
    for p in (GAME, SYSTEM):
        (game / p).write_bytes(info[p][1])
    r = core.status(pkg, game, backup)
    assert sorted(r.translation_without_backup) == [GAME, SYSTEM] and any("sem backup" in n or "não há backup" in n for n in r.notes)
    with pytest.raises(core.InstallerError, match="backup") as e:
        core.restore(pkg, game, backup)
    assert e.value.code == 4 and read(game, GAME) == info[GAME][1]
    out, notes = core.apply(pkg, game, backup)
    assert out == "already installed"


def test_partial_install_is_detected_and_completed(world):
    game, pkg, backup, info, _ = world
    core.apply(pkg, game, backup)
    (game / SYSTEM).write_bytes(info[SYSTEM][0])  # one file back to original: partial state
    assert core.status(pkg, game, backup).partial
    assert core.apply(pkg, game, backup)[0] == "installed"
    assert states(game, pkg)[SYSTEM] == core.PATCHED
    core.restore(pkg, game, backup)
    assert read(game, GAME) == info[GAME][0]


def test_unknown_file_blocks_install_and_changes_nothing(world):
    game, pkg, backup, info, _ = world
    data = bytearray(info[SYSTEM][0])
    data[10] ^= 1
    (game / SYSTEM).write_bytes(bytes(data))
    with pytest.raises(core.InstallerError) as e:
        core.apply(pkg, game, backup)
    assert e.value.code == 4 and read(game, GAME) == info[GAME][0]
    assert not list(game.rglob("*.ptbr-*")) and not backup.exists() or not any(backup.iterdir())


def test_restore_never_overwrites_unknown_without_authorization(world):
    game, pkg, backup, info, tmp = world
    core.apply(pkg, game, backup)
    (game / SYSTEM).write_bytes(b"user edited this file")
    with pytest.raises(core.InstallerError) as e:
        core.restore(pkg, game, backup)
    assert e.value.code == 4 and read(game, SYSTEM) == b"user edited this file" and read(game, GAME) == info[GAME][1]
    out, notes = core.restore(pkg, game, backup, force_unknown=True)
    assert out == "restored" and read(game, SYSTEM) == info[SYSTEM][0]
    saved = list((backup / "quarentena").rglob("*SYSTEM*"))
    assert saved and saved[0].read_bytes() == b"user edited this file" and any("quarentena" in n or "copiado" in n for n in notes)


def test_corrupted_backup_stops_restore_before_touching_anything(world):
    game, pkg, backup, info, _ = world
    core.apply(pkg, game, backup)
    b = core.backup_path(backup, pkg.entries[1])
    b.write_bytes(b.read_bytes()[:-10] + b"corrupted!")
    with pytest.raises(core.InstallerError, match="backup válido") as e:
        core.restore(pkg, game, backup)
    assert read(game, GAME) == info[GAME][1] and read(game, SYSTEM) == info[SYSTEM][1]
    assert core.status(pkg, game, backup).by_path(SYSTEM).backup_ok is False


def test_corrupted_delta_is_rejected_by_package_check(world, tmp_path):
    game, pkg, backup, info, _ = world
    d = pkg.root / pkg.entries[0].delta
    d.write_bytes(d.read_bytes()[:-3] + b"xyz")
    with pytest.raises(core.InstallerError, match="corrompido") as e:
        core.load_package(pkg.root)
    assert e.value.code == 2
    assert read(game, GAME) == info[GAME][0]


def test_wrong_manifest_hash_rolls_back(world):
    game, pkg, backup, info, _ = world
    pkg.entries[1].output_sha256 = "0" * 64
    with pytest.raises(core.InstallerError, match="hash") as e:
        core.apply(pkg, game, backup)
    assert e.value.code == 8
    assert all(read(game, p) == info[p][0] for p in (GAME, SYSTEM))
    assert not list(game.rglob("*.ptbr-*")) and not (game / core.JOURNAL).exists()


def test_not_the_game_folder(world, tmp_path):
    game, pkg, backup, *_ = world
    other = tmp_path / "vazia"
    other.mkdir()
    with pytest.raises(core.InstallerError) as e:
        core.apply(pkg, other, backup)
    assert e.value.code == 2
    (game / "sce_sys/param.sfo").write_bytes(b"PSF PCSG00000 other game")
    with pytest.raises(core.InstallerError, match="não parece") as e:
        core.apply(pkg, game, backup)
    assert e.value.code == 2


def test_manifest_path_traversal_rejected(tmp_path):
    game, pkgd, backup, info = make_world(tmp_path)
    m = json.loads((pkgd / "manifest.json").read_text())
    m["files"][0]["path"] = "../../etc/passwd"
    (pkgd / "manifest.json").write_text(json.dumps(m))
    with pytest.raises(core.InstallerError, match="inseguro"):
        core.load_package(pkgd)


def test_lock_held_by_live_process_blocks_second_installer(world):
    game, pkg, backup, info, _ = world
    with core.Lock(game, "install"):
        with pytest.raises(core.InstallerError) as e:
            core.apply(pkg, game, backup)
        assert e.value.code == 5
    assert core.apply(pkg, game, backup)[0] == "installed"


def test_two_installers_at_once_only_one_wins(world):
    game, pkg, backup, info, _ = world
    results = []
    gate = threading.Barrier(2)

    def go():
        gate.wait()
        try:
            results.append(core.apply(pkg, game, backup)[0])
        except core.InstallerError as e:
            results.append(e.code)
    ts = [threading.Thread(target=go) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert results.count("installed") >= 1
    assert set(results) <= {"installed", "already installed", 5, 3}
    assert read(game, GAME) == info[GAME][1]


def test_stale_lock_from_dead_process_is_taken_over(world):
    game, pkg, backup, info, _ = world
    p = subprocess.run([sys.executable, "-c", "import os;print(os.getpid())"], capture_output=True, text=True)
    import socket
    (game / core.LOCK).write_text(json.dumps({"pid": int(p.stdout), "host": socket.gethostname(), "op": "install", "time": 0}))
    assert core.apply(pkg, game, backup)[0] == "installed"
    (game / core.LOCK).write_text(json.dumps({"pid": os.getpid(), "host": "other-machine", "op": "install", "time": 0}))
    with pytest.raises(core.InstallerError):
        core.apply(pkg, game, backup)
    core.restore(pkg, game, backup, break_lock=True)


def test_not_enough_space_refuses_before_changing_anything(world, monkeypatch):
    game, pkg, backup, info, _ = world
    monkeypatch.setattr(core, "disk_free", lambda p: 1000)
    with pytest.raises(core.InstallerError, match="Espaço") as e:
        core.apply(pkg, game, backup)
    assert e.value.code == 7 and all(read(game, p) == info[p][0] for p in info)
    assert not list(game.rglob("*.ptbr-*")) and not (game / core.JOURNAL).exists()


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs a normal POSIX user")
def test_locked_or_read_only_file_refuses_cleanly(world):
    game, pkg, backup, info, _ = world
    os.chmod(game / SYSTEM, 0o444)
    try:
        with pytest.raises(core.InstallerError) as e:
            core.apply(pkg, game, backup)
        assert e.value.code == 6 and read(game, GAME) == info[GAME][0]
    finally:
        os.chmod(game / SYSTEM, 0o644)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="/proc scan")
def test_file_open_by_another_process_is_detected(world):
    game, pkg, backup, info, _ = world
    holder = subprocess.Popen([sys.executable, "-c", f"import time;f=open({str(game / GAME)!r},'rb');print('ok',flush=True);time.sleep(30)"], stdout=subprocess.PIPE)
    try:
        assert holder.stdout.readline().strip() == b"ok"
        with pytest.raises(core.InstallerError, match="aberto") as e:
            core.apply(pkg, game, backup)
        assert e.value.code == 6 and read(game, GAME) == info[GAME][0]
    finally:
        holder.kill()


def test_running_emulator_blocks_unless_ignored(world, monkeypatch):
    game, pkg, backup, info, _ = world
    monkeypatch.setattr(core, "running_emulators", lambda: ["Vita3K (pid 1)"])
    with pytest.raises(core.InstallerError, match="aberto") as e:
        core.apply(pkg, game, backup)
    assert e.value.code == 6
    assert core.apply(pkg, game, backup, ignore_running=True)[0] == "installed"


def test_cancel_callback_rolls_back(world):
    game, pkg, backup, info, _ = world
    n = {"c": 0}

    def check():
        n["c"] += 1
        if n["c"] > 8:
            raise core.Cancelled()
    with pytest.raises(core.Cancelled):
        core.apply(pkg, game, backup, check=check)
    assert all(read(game, p) == info[p][0] for p in info)
    assert not list(game.rglob("*.ptbr-*")) and not (game / core.JOURNAL).exists()


def test_status_reports_journal_and_flags(world):
    game, pkg, backup, info, _ = world
    (game / core.JOURNAL).write_text(json.dumps({"op": "apply", "files": [GAME], "replaced": []}))
    r = core.status(pkg, game, backup)
    assert r.journal and any("interrompida" in n for n in r.notes)
    with pytest.raises(core.InstallerError) as e:
        core.apply(pkg, game, backup)
    assert e.value.code == 3


def test_unreadable_journal_recovers_everything(world):
    game, pkg, backup, info, _ = world
    core.apply(pkg, game, backup)
    (game / core.JOURNAL).write_text("{ not json")
    out, notes = core.recover(pkg, game, backup)
    assert out in ("rolled back", "restore completed") and read(game, GAME) == info[GAME][0]
    assert not (game / core.JOURNAL).exists()


def test_cli_status_install_restore_and_exit_codes(world, capsys, monkeypatch):
    game, pkg, backup, info, tmp = world
    base = ["--jogo", str(game), "--pacote", str(pkg.root), "--backup-dir", str(backup)]
    assert cli.main(["status"] + base) == 0
    assert cli.main(["instalar", "--trofeus"] + base) == 0
    assert read(game, TROPHY) == info[TROPHY][1]
    out = capsys.readouterr().out
    assert "original" in out and "Instalado" in out
    assert cli.main(["status"] + base) == 0
    assert "traduzido" in capsys.readouterr().out
    assert cli.main(["restaurar"] + base) == 0
    (game / SYSTEM).write_bytes(b"x")
    assert cli.main(["instalar"] + base) == 4
    assert cli.main(["instalar", "--jogo", str(tmp / "nada"), "--pacote", str(pkg.root)]) == 2


def test_vita3k_detection(tmp_path):
    home = tmp_path / "home"
    pref = tmp_path / "meu-vita3k"
    (pref / "ux0/app" / TITLE / "data").mkdir(parents=True)
    if os.name == "nt":  # Windows layout (%APPDATA%\\Vita3K), exercised on a synthetic home
        config_dir = home / "AppData/Roaming/Vita3K"
        default_root = home / "AppData/Roaming/Vita3K/Vita3K"
    else:
        config_dir = home / ".config/Vita3K"
        default_root = home / ".local/share/Vita3K/Vita3K"
    config_dir.mkdir(parents=True)
    (config_dir / "config.yml").write_text(f'foo: 1\npref-path: "{pref}/"\nbar: 2\n')
    found = vita3k.find_game_dirs(TITLE, home=home, env={})
    assert len(found) == 1 and found[0][0] == pref / "ux0" / "app" / TITLE and "pref-path" in found[0][1]
    (default_root / "ux0/app" / TITLE / "data").mkdir(parents=True)  # default location
    assert len(vita3k.find_game_dirs(TITLE, home=home, env={})) == 2
    assert vita3k.find_game_dirs("PCSG00000", home=home, env={}) == []
