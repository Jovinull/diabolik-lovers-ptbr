"""Find the game folder inside a Vita3K data directory (best effort; manual selection always works).

Tested: Linux with a Vita3K ``pref-path`` set in ``~/.config/Vita3K/config.yml`` (the layout used by the project).
Not tested: Flatpak, Windows and portable installs; their paths below follow Vita3K's documented defaults.
"""
from __future__ import annotations

import os
import re
from pathlib import Path


def _pref_path(config: Path) -> Path | None:
    try:
        text = config.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    m = re.search(r'^pref-path:\s*["\']?(.+?)["\']?\s*$', text, re.M)
    return Path(m.group(1)) if m and m.group(1).strip() else None


def candidate_roots(home: Path | None = None, env: dict | None = None) -> list[tuple[Path, str]]:
    home = home or Path.home()
    env = os.environ if env is None else env
    out: list[tuple[Path, str]] = []
    if os.name == "nt" or env.get("DLPTBR_FAKE_OS") == "nt":
        appdata = Path(env.get("APPDATA", home / "AppData/Roaming"))
        cfg = appdata / "Vita3K" / "config.yml"
        pp = _pref_path(cfg)
        if pp:
            out.append((pp, "config.yml (pref-path)"))
        out += [(appdata / "Vita3K" / "Vita3K", "padrão do Windows (não testado)"), (appdata / "Vita3K", "padrão do Windows (não testado)")]
    else:
        xdg_conf = Path(env.get("XDG_CONFIG_HOME", home / ".config"))
        xdg_data = Path(env.get("XDG_DATA_HOME", home / ".local/share"))
        pp = _pref_path(xdg_conf / "Vita3K" / "config.yml")
        if pp:
            out.append((pp, "config.yml (pref-path)"))
        out += [(xdg_data / "Vita3K" / "Vita3K", "padrão do Linux"),
                (home / ".var/app/org.vita3k.Vita3K/data/Vita3K/Vita3K", "Flatpak (não testado)")]
    return out


def find_game_dirs(title_id: str, home: Path | None = None, env: dict | None = None) -> list[tuple[Path, str]]:
    found: list[tuple[Path, str]] = []
    seen: set[Path] = set()
    for root, how in candidate_roots(home, env):
        app = root / "ux0" / "app" / title_id
        if app.is_dir() and app not in seen and (app / "data").is_dir():
            seen.add(app)
            found.append((app, how))
    return found
