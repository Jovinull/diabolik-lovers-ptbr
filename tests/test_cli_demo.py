"""Command line: English aliases, the synthetic demo and entry points."""
import subprocess
import sys
from pathlib import Path

import pytest

from dlptbr_installer import __version__, cli, core
from installer_helpers import make_world, read

SRC = str(Path(core.__file__).resolve().parents[1])


@pytest.fixture(autouse=True)
def no_real_emulator(monkeypatch):
    monkeypatch.setattr(core, "running_emulators", lambda: [])


def test_demo_runs_end_to_end(capsys):
    assert cli.main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "RESULTADO: OK" in out and "bit a bit: True" in out


def test_demo_keeps_the_folder_on_request(tmp_path, capsys):
    assert cli.main(["demo", "--demo-dir", str(tmp_path / "d")]) == 0
    assert (tmp_path / "d" / "pkg" / "manifest.json").is_file()
    assert "status --jogo" in capsys.readouterr().out


def test_english_aliases_for_actions_and_options(tmp_path, capsys):
    game, pkgd, backup, info = make_world(tmp_path)
    base = ["--game", str(game), "--package", str(pkgd), "--backup-dir", str(backup)]
    assert cli.main(["install", "--trophies"] + base) == 0
    assert read(game, "sce_sys/trophy/NPWR00000_00/TROPHY.TRP") == info["sce_sys/trophy/NPWR00000_00/TROPHY.TRP"][1]
    assert cli.main(["status"] + base) == 0
    assert cli.main(["restore"] + base) == 0
    assert all(read(game, p) == info[p][0] for p in info)
    assert cli.main(["recover"] + base) == 0
    capsys.readouterr()


def test_unknown_action_is_a_usage_error():
    with pytest.raises(SystemExit) as e:
        cli.main(["explode"])
    assert e.value.code == 2


def test_module_entry_point_and_version():
    r = subprocess.run([sys.executable, "-m", "dlptbr_installer", "demo"], env=dict(__import__("os").environ, PYTHONPATH=SRC),
                       capture_output=True, text=True, cwd=str(Path(SRC).parent))
    assert r.returncode == 0, r.stderr
    assert __version__ in cli.build_description()


def test_package_not_found_is_reported_not_crashed(tmp_path, capsys):
    assert cli.main(["status", "--game", str(tmp_path), "--package", str(tmp_path / "nada")]) == 2
    assert "Erro" in capsys.readouterr().err
