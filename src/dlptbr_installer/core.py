"""Transactional installer core: apply / restore / recover / status.

Design (see docs/INSTALLER.md):
* Every game file is only ever in one of four states: ``original``, ``patched``, ``unknown`` or ``missing``,
  decided by SHA-256 against the manifest. Nothing is replaced unless its state is known.
* Originals are copied to a backup folder and re-hashed before the first replacement. Restore only uses
  backups whose hash matches the manifest.
* New files are built next to the target (``*.ptbr-new``), verified, and moved in with ``os.replace``
  (atomic per file). A journal (``.ptbr-journal.json``) records the transaction; a lock file
  (``.ptbr.lock``) keeps two installers apart.
* Any failure, interruption (Ctrl+C, cancel) or checksum mismatch rolls the files already replaced back
  from the verified backup. A crash leaves the journal; ``recover`` finishes the rollback.
Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import vcdiff

JOURNAL = ".ptbr-journal.json"
LOCK = ".ptbr.lock"
STAGE = ".ptbr-new"
SAFETY_MARGIN = 64 * 1024 * 1024
HASH_CHUNK = 1 << 22

ORIGINAL, PATCHED, UNKNOWN, MISSING = "original", "patched", "unknown", "missing"
STATE_PT = {ORIGINAL: "original", PATCHED: "traduzido", UNKNOWN: "desconhecido", MISSING: "ausente"}

Progress = Callable[[str, int, int], None]


class InstallerError(RuntimeError):
    """Expected failure with a message for the user. ``code`` is the CLI exit status."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


class Cancelled(InstallerError):
    def __init__(self, message: str = "Operação cancelada."):
        super().__init__(message, 130)


# --------------------------------------------------------------------------------------- test hooks
def _fault(point: str) -> None:
    """Fault injection for the tests: PTBR_FAULT=point[:action] (raise | exit | enospc | interrupt)."""
    spec = os.environ.get("PTBR_FAULT", "")
    if not spec:
        return
    name, _, action = spec.partition(":")
    if name != point:
        return
    if action == "exit":
        os._exit(77)
    os.environ.pop("PTBR_FAULT", None)  # one shot, so the rollback that follows is not sabotaged too
    if action == "enospc":
        raise OSError(28, "No space left on device (injected)")
    if action == "interrupt":
        raise KeyboardInterrupt()
    raise RuntimeError(f"injected fault at {point}")


def disk_free(path: Path) -> int:  # separate function so tests can replace it
    return shutil.disk_usage(path).free


# ------------------------------------------------------------------------------------------ helpers
def sha256_file(path: Path, progress: Progress | None = None, label: str = "", check: Callable[[], None] | None = None) -> str:
    h = hashlib.sha256()
    size = path.stat().st_size
    done = 0
    with open(path, "rb") as f:
        while chunk := f.read(HASH_CHUNK):
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress(label, done, size)
            if check:
                check()
    return h.hexdigest()


def _fsync_dir(path: Path) -> None:
    if os.name == "nt":
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_json_atomic(path: Path, obj: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    _fsync_dir(path.parent)


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":  # never os.kill() on Windows: it would terminate the process
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
        k32.CloseHandle(h)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def default_backup_root() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return base / "dlptbr-installer" / "backups"


# --------------------------------------------------------------------------------------- manifest
@dataclass
class Entry:
    path: str
    group: str
    required: bool
    base_sha256: str
    base_size: int
    output_sha256: str
    output_size: int
    delta: str
    delta_sha256: str
    delta_size: int


@dataclass
class Package:
    root: Path
    raw: dict
    entries: list[Entry]

    @property
    def title_id(self) -> str:
        return self.raw["title_id"]

    @property
    def version(self) -> str:
        return self.raw.get("version", "?")


def load_package(root: Path, verify_deltas: bool = True, progress: Progress | None = None) -> Package:
    root = Path(root)
    mf = root / "manifest.json"
    if not mf.is_file():
        raise InstallerError(f"manifest.json não encontrado em {root}", 2)
    try:
        raw = json.loads(mf.read_text(encoding="utf-8"))
        if raw.get("schema") != 2:
            raise InstallerError("Manifesto com formato não suportado (esperado schema 2).", 2)
        entries = [Entry(path=f["path"], group=f.get("group", "core"), required=f.get("required", True),
                         base_sha256=f["base_sha256"], base_size=int(f["base_size"]),
                         output_sha256=f["output_sha256"], output_size=int(f["output_size"]),
                         delta=f["delta"], delta_sha256=f["delta_sha256"], delta_size=int(f["delta_size"]))
                   for f in raw["files"]]
    except (KeyError, ValueError, TypeError) as e:
        raise InstallerError(f"Manifesto inválido: {e}", 2) from e
    if not entries:
        raise InstallerError("Manifesto sem arquivos.", 2)
    for e in entries:
        p = Path(e.path)
        if p.is_absolute() or ".." in p.parts:
            raise InstallerError(f"Caminho inseguro no manifesto: {e.path}", 2)
        d = Path(e.delta)
        if d.is_absolute() or len(d.parts) != 1:
            raise InstallerError(f"Nome de delta inseguro no manifesto: {e.delta}", 2)
    pkg = Package(root, raw, entries)
    if verify_deltas:
        for e in entries:
            dp = root / e.delta
            if not dp.is_file():
                raise InstallerError(f"Delta ausente no pacote: {e.delta}", 2)
            if dp.stat().st_size != e.delta_size or sha256_file(dp) != e.delta_sha256:
                raise InstallerError(f"Delta corrompido (SHA-256 não confere): {e.delta}. Baixe o pacote de novo.", 2)
    return pkg


# ---------------------------------------------------------------------------------------- game dir
def validate_game_dir(pkg: Package, game_dir: Path) -> None:
    if not game_dir.is_dir():
        raise InstallerError(f"A pasta não existe: {game_dir}", 2)
    ident = pkg.raw.get("identity")
    if ident:
        f = game_dir / ident["file"]
        if not f.is_file() or ident["contains"].encode() not in f.read_bytes()[:1 << 20]:
            raise InstallerError(f"Esta pasta não parece ser a do jogo {pkg.title_id} (arquivo de identificação ausente ou diferente).", 2)
    if not any((game_dir / e.path).is_file() for e in pkg.entries if e.required):
        raise InstallerError(f"Não encontrei os arquivos do jogo em {game_dir}. Escolha a pasta {pkg.title_id} (a que contém data/).", 2)


@dataclass
class FileStatus:
    entry: Entry
    state: str
    backup_ok: bool | None = None  # None = no backup file


@dataclass
class Report:
    files: list[FileStatus] = field(default_factory=list)
    journal: bool = False
    lock: str | None = None
    notes: list[str] = field(default_factory=list)

    def by_path(self, p: str) -> FileStatus:
        return next(f for f in self.files if f.entry.path == p)

    @property
    def translation_without_backup(self) -> list[str]:
        return [f.entry.path for f in self.files if f.state == PATCHED and not f.backup_ok]

    @property
    def partial(self) -> bool:
        core = {f.state for f in self.files if f.entry.group == "core"}
        return len(core) > 1 and PATCHED in core


def file_state(path: Path, e: Entry, progress: Progress | None = None, check=None) -> str:
    if not path.is_file():
        return MISSING
    if path.stat().st_size not in (e.base_size, e.output_size):
        return UNKNOWN
    d = sha256_file(path, progress, e.path, check)
    return ORIGINAL if d == e.base_sha256 else PATCHED if d == e.output_sha256 else UNKNOWN


def backup_path(backup_dir: Path, e: Entry) -> Path:
    return backup_dir / e.path.replace("/", "__")


def backup_state(backup_dir: Path, e: Entry, progress: Progress | None = None, check=None) -> bool | None:
    b = backup_path(backup_dir, e)
    if not b.is_file():
        return None
    return b.stat().st_size == e.base_size and sha256_file(b, progress, "backup " + e.path, check) == e.base_sha256


def status(pkg: Package, game_dir: Path, backup_dir: Path, progress: Progress | None = None, check=None) -> Report:
    r = Report()
    for e in pkg.entries:
        st = file_state(game_dir / e.path, e, progress, check)
        r.files.append(FileStatus(e, st, backup_state(backup_dir, e, progress, check)))
    r.journal = (game_dir / JOURNAL).exists()
    lk = game_dir / LOCK
    if lk.exists():
        try:
            info = json.loads(lk.read_text())
            r.lock = f"pid {info.get('pid')} em {info.get('host')} ({info.get('op')})"
        except (OSError, ValueError):
            r.lock = "arquivo de trava ilegível"
    if r.journal:
        r.notes.append("Há uma operação interrompida. Use 'recuperar' antes de instalar ou restaurar.")
    if r.translation_without_backup:
        r.notes.append("A tradução está instalada, mas não há backup verificado do original: não dá para restaurar com este instalador. "
                       "Para voltar ao original, reinstale o jogo a partir do seu dump ou aponte --backup-dir para um backup válido.")
    if r.partial:
        r.notes.append("Instalação parcial detectada (arquivos em estados diferentes). Rode 'instalar' para completar ou 'restaurar' para voltar.")
    if any(f.state == UNKNOWN for f in r.files):
        r.notes.append("Há arquivos com conteúdo desconhecido (outra versão do jogo, outro patch ou arquivo corrompido). Nada será sobrescrito sem autorização.")
    return r


# --------------------------------------------------------------------------------------- lock
class Lock:
    def __init__(self, game_dir: Path, op: str, break_lock: bool = False):
        self.path = game_dir / LOCK
        self.op = op
        self.break_lock = break_lock
        self.held = False

    def __enter__(self) -> "Lock":
        info = {"pid": os.getpid(), "host": socket.gethostname(), "op": self.op, "time": time.time()}
        for _ in range(3):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            except FileExistsError:
                other = {}
                try:
                    other = json.loads(self.path.read_text())
                except (OSError, ValueError):
                    pass
                same_host = other.get("host") == info["host"]
                alive = same_host and pid_alive(int(other.get("pid", 0)))
                if (same_host and not alive) or self.break_lock:
                    try:
                        self.path.unlink()
                    except FileNotFoundError:
                        pass
                    continue
                raise InstallerError("Outra instalação parece estar em andamento nesta pasta "
                                     f"({other.get('op', '?')}, pid {other.get('pid', '?')} em {other.get('host', '?')}). "
                                     "Feche-a e tente de novo; se tem certeza de que não há outra, use --forcar-trava.", 5)
            with os.fdopen(fd, "w") as f:
                json.dump(info, f)
            self.held = True
            return self
        raise InstallerError("Não consegui obter a trava da pasta.", 5)

    def __exit__(self, *a) -> None:
        if self.held:
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass


# ------------------------------------------------------------------------------------- preflight
def running_emulators() -> list[str]:
    """Best-effort names of Vita3K processes (a running emulator may hold the game files open)."""
    found: list[str] = []
    try:
        if sys.platform.startswith("linux"):
            for p in Path("/proc").iterdir():
                if p.name.isdigit():
                    try:
                        comm = (p / "comm").read_text().strip()
                        cmd = (p / "cmdline").read_bytes().split(b"\0")[0].decode(errors="ignore")
                    except OSError:
                        continue
                    if "vita3k" in comm.lower() or "vita3k" in os.path.basename(cmd).lower():
                        found.append(f"{comm} (pid {p.name})")
        elif os.name == "nt":
            out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=15).stdout
            found += [l.split(",")[0].strip('"') for l in out.splitlines() if "vita3k" in l.lower()]
    except (OSError, subprocess.SubprocessError):
        pass
    return found


def _open_by_other(path: Path) -> bool:
    if not sys.platform.startswith("linux"):
        return False
    me = str(os.getpid())
    target = os.path.realpath(path)
    for p in Path("/proc").iterdir():
        if not p.name.isdigit() or p.name == me:
            continue
        try:
            for fd in (p / "fd").iterdir():
                if os.path.realpath(fd) == target:
                    return True
        except OSError:
            continue
    return False


def check_writable(game_dir: Path, paths: list[str]) -> None:
    for rel in paths:
        p = game_dir / rel
        try:
            with open(p, "r+b"):
                pass
            probe = p.with_name(p.name + ".ptbr-probe")
            with open(probe, "wb"):
                pass
            probe.unlink()
        except PermissionError as e:
            raise InstallerError(f"Sem permissão ou arquivo bloqueado por outro programa: {rel}. Feche o emulador e tente de novo. ({e})", 6) from e
        except OSError as e:
            raise InstallerError(f"Não consigo escrever em {rel}: {e}", 6) from e
        if _open_by_other(p):
            raise InstallerError(f"O arquivo {rel} está aberto por outro programa (provavelmente o Vita3K). Feche-o e tente de novo.", 6)


def check_space(game_dir: Path, backup_dir: Path, need_game: int, need_backup: int) -> None:
    backup_dir.mkdir(parents=True, exist_ok=True)
    same = os.stat(game_dir).st_dev == os.stat(backup_dir).st_dev
    if same:
        need = need_game + need_backup + SAFETY_MARGIN
        if disk_free(game_dir) < need:
            raise InstallerError(f"Espaço livre insuficiente: preciso de {need / 1e9:.2f} GB e há {disk_free(game_dir) / 1e9:.2f} GB.", 7)
    else:
        if disk_free(game_dir) < need_game + SAFETY_MARGIN:
            raise InstallerError(f"Espaço livre insuficiente na pasta do jogo: preciso de {(need_game + SAFETY_MARGIN) / 1e9:.2f} GB.", 7)
        if disk_free(backup_dir) < need_backup + SAFETY_MARGIN:
            raise InstallerError(f"Espaço livre insuficiente na pasta de backup: preciso de {(need_backup + SAFETY_MARGIN) / 1e9:.2f} GB.", 7)


# ------------------------------------------------------------------------------------ primitives
def _copy_verified(src: Path, dst: Path, expect_sha: str, progress: Progress | None, label: str, check) -> None:
    """Copy src to dst through a temporary file, hash it, then rename: dst is either complete or absent."""
    tmp = dst.with_name(dst.name + STAGE)
    try:
        with open(src, "rb") as fi, open(tmp, "wb") as fo:
            size = os.fstat(fi.fileno()).st_size
            done = 0
            while chunk := fi.read(HASH_CHUNK):
                fo.write(chunk)
                done += len(chunk)
                if progress:
                    progress(label, done, size)
                if check:
                    check()
            fo.flush()
            os.fsync(fo.fileno())
        _fault("copy_verify")
        if sha256_file(tmp, check=check) != expect_sha:
            raise InstallerError(f"A cópia de {dst.name} não confere com o hash esperado; nada foi alterado.", 8)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def _build_patched(pkg: Package, e: Entry, game_dir: Path, progress: Progress | None, check) -> Path:
    target = game_dir / e.path
    out = target.with_name(target.name + STAGE)
    delta = (pkg.root / e.delta).read_bytes()
    try:
        with open(target, "rb") as src, open(out, "wb") as fo:
            def prog(done: int) -> None:
                if progress:
                    progress("gerando " + e.path, done, e.output_size)
            _fault("decode")
            sha, size = vcdiff.decode(delta, src, fo, expect_size=e.output_size, progress=prog, check=check)
            fo.flush()
            os.fsync(fo.fileno())
        if sha != e.output_sha256:
            raise InstallerError(f"O arquivo gerado para {e.path} não confere com o hash esperado. Nada foi alterado.", 8)
    except BaseException:
        out.unlink(missing_ok=True)
        raise
    return out


class Journal:
    def __init__(self, game_dir: Path):
        self.path = game_dir / JOURNAL
        self.data: dict = {}

    def start(self, op: str, files: list[str], backup_dir: Path, version: str) -> None:
        self.data = {"txid": uuid.uuid4().hex, "op": op, "version": version, "backup_dir": str(backup_dir),
                     "files": files, "replaced": [], "started": time.time()}
        _write_json_atomic(self.path, self.data)

    def mark(self, rel: str) -> None:
        self.data["replaced"].append(rel)
        _write_json_atomic(self.path, self.data)

    def clear(self) -> None:
        self.path.unlink(missing_ok=True)
        _fsync_dir(self.path.parent)

    @staticmethod
    def load(game_dir: Path) -> dict | None:
        p = game_dir / JOURNAL
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text())
        except (OSError, ValueError):
            return {"op": "unknown", "files": [], "replaced": []}


def _cleanup_stage(game_dir: Path, pkg: Package) -> None:
    for e in pkg.entries:
        t = game_dir / e.path
        t.with_name(t.name + STAGE).unlink(missing_ok=True)
        t.with_name(t.name + ".ptbr-probe").unlink(missing_ok=True)


def _rollback(pkg: Package, game_dir: Path, backup_dir: Path, rels: list[str], progress, log: list[str]) -> None:
    """Put files back from the verified backup. ``rels`` are the files that may have been replaced."""
    by = {e.path: e for e in pkg.entries}
    for rel in rels:
        e = by[rel]
        st = file_state(game_dir / rel, e)
        if st == ORIGINAL:
            continue
        if st == UNKNOWN:
            log.append(f"{rel}: conteúdo desconhecido, deixado como está")
            continue
        b = backup_path(backup_dir, e)
        if backup_state(backup_dir, e) is not True:
            raise InstallerError(f"Não consegui reverter {rel}: o backup está ausente ou inválido em {b}.", 9)
        _copy_verified(b, game_dir / rel, e.base_sha256, progress, "revertendo " + rel, None)
        log.append(f"{rel}: revertido")


# ------------------------------------------------------------------------------------- operations
def _selected(pkg: Package, include_optional: set[str]) -> list[Entry]:
    return [e for e in pkg.entries if e.required or e.group in include_optional]


def apply(pkg: Package, game_dir: Path, backup_dir: Path, *, include_optional: set[str] | None = None,
          progress: Progress | None = None, check: Callable[[], None] | None = None,
          break_lock: bool = False, ignore_running: bool = False) -> tuple[str, list[str]]:
    """Install. Returns (outcome, notes); outcome is 'installed' or 'already installed'."""
    include_optional = include_optional or set()
    game_dir, backup_dir = Path(game_dir), Path(backup_dir)
    validate_game_dir(pkg, game_dir)
    sel = _selected(pkg, include_optional)
    notes: list[str] = []
    with Lock(game_dir, "install", break_lock):
        if Journal.load(game_dir) is not None:
            raise InstallerError("Há uma operação interrompida nesta pasta. Rode 'recuperar' antes.", 3)
        states: dict[str, str] = {}
        for e in sel:
            p = game_dir / e.path
            if not p.is_file() and not e.required:
                notes.append(f"{e.path}: ausente na pasta do jogo, ignorado (opcional).")
                continue
            states[e.path] = file_state(p, e, progress, check)
        todo = [e for e in sel if states.get(e.path) == ORIGINAL]
        bad = {p: s for p, s in states.items() if s in (UNKNOWN, MISSING)}
        if bad:
            raise InstallerError("Nada foi alterado. Estes arquivos não são os originais esperados nem a tradução: "
                                 + ", ".join(f"{p} ({s})" for p, s in bad.items())
                                 + ". Pode ser outra versão do jogo, outro patch ou um arquivo corrompido.", 4)
        for e in sel:
            if states.get(e.path) == PATCHED and backup_state(backup_dir, e, progress, check) is not True:
                notes.append(f"{e.path}: tradução já instalada e SEM backup verificado do original (não será possível restaurar por aqui).")
        if not todo:
            return "already installed", notes
        if not ignore_running:
            emu = running_emulators()
            if emu:
                raise InstallerError("O Vita3K parece estar aberto (" + ", ".join(emu[:3]) + "). Feche-o antes de instalar.", 6)
        check_writable(game_dir, [e.path for e in todo])
        need_backup = sum(e.base_size for e in todo if backup_state(backup_dir, e) is not True)
        check_space(game_dir, backup_dir, sum(e.output_size for e in todo), need_backup)
        # 1. backups, verified, before touching anything
        try:
            for e in todo:
                if backup_state(backup_dir, e, progress, check) is not True:
                    _copy_verified(game_dir / e.path, backup_path(backup_dir, e), e.base_sha256, progress, "backup " + e.path, check)
        except KeyboardInterrupt:
            raise Cancelled("Interrompido durante o backup; nada foi alterado no jogo.") from None
        except OSError as exc:
            if isinstance(exc, InstallerError):
                raise
            raise InstallerError(f"Falha ao criar o backup ({exc}). Nada foi alterado no jogo.", 10) from exc
        _write_json_atomic(backup_dir / "backup.json", {
            "schema": 1, "title_id": pkg.title_id, "package_version": pkg.version, "game_dir": str(game_dir), "time": time.time(),
            "files": {e.path: {"sha256": e.base_sha256, "size": e.base_size, "file": backup_path(backup_dir, e).name} for e in pkg.entries
                      if backup_path(backup_dir, e).is_file()}})
        _fault("after_backup")
        # 2. transaction
        j = Journal(game_dir)
        j.start("apply", [e.path for e in todo], backup_dir, pkg.version)
        built: list[tuple[Entry, Path]] = []
        replaced: list[str] = []
        try:
            for e in todo:
                built.append((e, _build_patched(pkg, e, game_dir, progress, check)))
            _fault("before_commit")
            for e, out in built:
                if check:
                    check()
                os.replace(out, game_dir / e.path)
                replaced.append(e.path)
                j.mark(e.path)
                _fault("after_first_replace")
            _fault("before_verify")
            for e in todo:
                if file_state(game_dir / e.path, e, progress, check) != PATCHED:
                    raise InstallerError(f"Verificação final falhou em {e.path}; revertendo.", 8)
        except BaseException as exc:
            log: list[str] = []
            for _, out in built:
                out.unlink(missing_ok=True)
            try:
                _rollback(pkg, game_dir, backup_dir, [e.path for e in todo], progress, log)
            except InstallerError as rb:
                raise InstallerError(f"{exc}\nE a reversão falhou: {rb}\nO diário foi mantido; rode 'recuperar'.", 9) from exc
            j.clear()
            _cleanup_stage(game_dir, pkg)
            if isinstance(exc, KeyboardInterrupt):
                raise Cancelled("Interrompido; os arquivos originais foram mantidos.") from None
            if isinstance(exc, OSError) and not isinstance(exc, InstallerError):
                raise InstallerError(f"Falha de E/S ({exc}). Os arquivos originais foram mantidos.", 10) from exc
            raise
        j.clear()
        _cleanup_stage(game_dir, pkg)
        return "installed", notes


def restore(pkg: Package, game_dir: Path, backup_dir: Path, *, force_unknown: bool = False, delete_backup: bool = False,
            progress: Progress | None = None, check: Callable[[], None] | None = None,
            break_lock: bool = False, ignore_running: bool = False) -> tuple[str, list[str]]:
    game_dir, backup_dir = Path(game_dir), Path(backup_dir)
    validate_game_dir(pkg, game_dir)
    notes: list[str] = []
    with Lock(game_dir, "restore", break_lock):
        if Journal.load(game_dir) is not None:
            raise InstallerError("Há uma operação interrompida nesta pasta. Rode 'recuperar' antes.", 3)
        todo: list[tuple[Entry, str]] = []
        for e in pkg.entries:
            st = file_state(game_dir / e.path, e, progress, check)
            if st == ORIGINAL:
                continue
            if st == PATCHED or st == MISSING:
                todo.append((e, st))
            else:
                if not force_unknown:
                    raise InstallerError(f"Nada foi alterado. {e.path} tem conteúdo desconhecido (nem original nem a tradução). "
                                         "Restaurar sobrescreveria algo que não conheço. Se quer mesmo assim, use --restaurar-desconhecido; "
                                         "uma cópia do arquivo atual será guardada antes.", 4)
                todo.append((e, st))
        if not todo:
            return "already original", notes
        for e, st in todo:  # every backup must be good before the first replacement
            if backup_state(backup_dir, e, progress, check) is not True:
                raise InstallerError(f"Nada foi alterado. Não há backup válido do original de {e.path} em {backup_dir}. "
                                     "Sem ele este instalador não consegue restaurar com segurança; reinstale o jogo original.", 4)
        if not ignore_running:
            emu = running_emulators()
            if emu:
                raise InstallerError("O Vita3K parece estar aberto (" + ", ".join(emu[:3]) + "). Feche-o antes de restaurar.", 6)
        present = [e.path for e, st in todo if st != MISSING]
        check_writable(game_dir, present)
        check_space(game_dir, backup_dir, sum(e.base_size for e, _ in todo), 0)
        quarantine = backup_dir / "quarentena" / time.strftime("%Y%m%d-%H%M%S")
        j = Journal(game_dir)
        j.start("restore", [e.path for e, _ in todo], backup_dir, pkg.version)
        try:
            for e, st in todo:
                if st == UNKNOWN:
                    quarantine.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(game_dir / e.path, quarantine / e.path.replace("/", "__"))
                    notes.append(f"{e.path}: o arquivo desconhecido foi copiado para {quarantine}")
            for e, st in todo:
                if check:
                    check()
                _copy_verified(backup_path(backup_dir, e), game_dir / e.path, e.base_sha256, progress, "restaurando " + e.path, check)
                j.mark(e.path)
                _fault("after_first_replace")
        except KeyboardInterrupt:
            raise Cancelled("Interrompido durante a restauração. Rode 'restaurar' de novo para concluir (os arquivos estão íntegros).") from None
        except BaseException as exc:
            _cleanup_stage(game_dir, pkg)
            if isinstance(exc, OSError) and not isinstance(exc, InstallerError):
                raise InstallerError(f"Falha de E/S ({exc}). A restauração ficou incompleta; rode 'recuperar' ou 'restaurar' de novo "
                                     "(os arquivos já copiados estão íntegros).", 10) from exc
            raise  # journal stays: restoring is idempotent, 'recuperar' finishes it
        for e, _ in todo:
            if file_state(game_dir / e.path, e, progress, check) != ORIGINAL:
                raise InstallerError(f"Verificação final falhou em {e.path}.", 8)
        j.clear()
        _cleanup_stage(game_dir, pkg)
        if delete_backup:
            for e in pkg.entries:
                backup_path(backup_dir, e).unlink(missing_ok=True)
            (backup_dir / "backup.json").unlink(missing_ok=True)
            notes.append("Backup apagado a pedido.")
        return "restored", notes


def recover(pkg: Package, game_dir: Path, backup_dir: Path, *, progress: Progress | None = None,
            check: Callable[[], None] | None = None, break_lock: bool = False) -> tuple[str, list[str]]:
    """Finish or undo an interrupted operation. An interrupted install is rolled back; an interrupted restore is completed."""
    game_dir, backup_dir = Path(game_dir), Path(backup_dir)
    validate_game_dir(pkg, game_dir)
    notes: list[str] = []
    with Lock(game_dir, "recover", break_lock):
        data = Journal.load(game_dir)
        if data is None:
            _cleanup_stage(game_dir, pkg)
            return "nothing to recover", notes
        jbackup = Path(data.get("backup_dir") or backup_dir)
        if jbackup != backup_dir and (jbackup / "backup.json").exists():
            notes.append(f"Usando o backup registrado no diário: {jbackup}")
            backup_dir = jbackup
        known = {e.path for e in pkg.entries}
        rels = [r for r in data.get("files", []) if r in known] or [e.path for e in pkg.entries]  # unreadable journal: check everything
        _cleanup_stage(game_dir, pkg)
        # an interrupted install is undone, an interrupted restore is finished: both end in the original files
        _rollback(pkg, game_dir, backup_dir, rels, progress, notes)
        Journal(game_dir).clear()
        return ("rolled back" if data.get("op") == "apply" else "restore completed"), notes
