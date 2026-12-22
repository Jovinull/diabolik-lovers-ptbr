"""Command line: python -m dlptbr_installer {status,install,restore,recover,find,gui,demo} (Portuguese names also work)."""
from __future__ import annotations

import argparse
import signal
import sys
from pathlib import Path

from . import __version__, core, vita3k


def _package_dir(arg: str | None) -> Path:
    if arg:
        return Path(arg)
    here = Path(__file__).resolve().parent
    for c in (Path.cwd() / "pacote", Path.cwd(), here.parent.parent / "pacote", here.parent):
        if (c / "manifest.json").is_file():
            return c
    return Path.cwd()


def backup_dir_for(pkg: core.Package, game_dir: Path, explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    import hashlib
    tag = hashlib.sha256(str(game_dir.resolve()).encode()).hexdigest()[:10]
    return core.default_backup_root() / f"{pkg.title_id}-{tag}"


def _bar(label: str, done: int, total: int) -> None:
    if sys.stderr.isatty() and total:
        sys.stderr.write(f"\r{label[:40]:<40} {done * 100 // total:3d}%")
        sys.stderr.flush()
        if done >= total:
            sys.stderr.write("\n")


ACTIONS = {"status": "status", "install": "instalar", "instalar": "instalar", "restore": "restaurar", "restaurar": "restaurar",
           "recover": "recuperar", "recuperar": "recuperar", "find": "achar", "achar": "achar", "gui": "gui", "demo": "demo"}


def _demo(keep: str | None) -> int:
    """Self-test on a synthetic game folder (random bytes, made-up Title ID): install, status, restore, bit-for-bit check."""
    import tempfile

    from . import synthetic

    def run_in(base: Path, leave: bool) -> int:
        game, pkgd, backup, info = synthetic.make_world(base)
        pkg = core.load_package(pkgd)
        print(f"Demonstração sintética em {base} (nenhum dado de jogo real)")
        print("1. instalar:", core.apply(pkg, game, backup, ignore_running=True)[0])
        patched = all(synthetic.read(game, rel) == info[rel][1] for rel in info if rel.startswith("data/"))
        print("   arquivos traduzidos conferem:", patched)
        print("2. restaurar:", core.restore(pkg, game, backup, ignore_running=True)[0])
        original = all(synthetic.read(game, rel) == info[rel][0] for rel in info)
        print("   arquivos originais voltaram bit a bit:", original)
        ok = patched and original
        if leave:
            print(f"Pasta de teste mantida. Experimente:\n  python -m dlptbr_installer status --jogo {game} --pacote {pkgd} --backup-dir {backup}")
        print("RESULTADO:", "OK" if ok else "FALHOU")
        return 0 if ok else 1
    if keep:
        base = Path(keep)
        base.mkdir(parents=True, exist_ok=True)
        return run_in(base, True)
    with tempfile.TemporaryDirectory(prefix="dlptbr-demo-") as tmp:
        return run_in(Path(tmp), False)


def build_description() -> str:
    return "Instalador da tradução PT-BR / PT-BR translation patch installer (versão %s)" % __version__


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="dlptbr_installer", description=build_description())
    ap.add_argument("acao", metavar="{status,install,restore,recover,find,gui,demo}", type=lambda v: ACTIONS.get(v) or ap.error(f"ação inválida: {v!r} (use: status, install, restore, recover, find, gui, demo)"),
                    help="status | install (instalar) | restore (restaurar) | recover (recuperar) | find (achar) | gui | demo")
    ap.add_argument("--jogo", "--game", help="pasta do jogo (a que contém data/), p. ex. .../ux0/app/PCSG00272 / game folder")
    ap.add_argument("--pacote", "--package", help="pasta com manifest.json e os deltas (padrão: pasta 'pacote' ao lado) / translation package folder")
    ap.add_argument("--backup-dir", help="onde guardar/ler o backup dos originais / backup location")
    ap.add_argument("--trofeus", "--trophies", action="store_true", help="instalar também os troféus (opcional; veja o aviso sobre Vita físico) / also install trophies")
    ap.add_argument("--restaurar-desconhecido", "--restore-unknown", action="store_true", help="restaurar mesmo que um arquivo tenha conteúdo desconhecido (guarda uma cópia antes)")
    ap.add_argument("--apagar-backup", "--delete-backup", action="store_true", help="apagar o backup depois de restaurar")
    ap.add_argument("--forcar-trava", "--force-lock", action="store_true", help="ignorar uma trava que não é de um processo vivo desta máquina")
    ap.add_argument("--ignorar-emulador", "--ignore-emulator", action="store_true", help="não recusar quando o Vita3K parecer aberto")
    ap.add_argument("--demo-dir", help="com 'demo': criar a pasta de teste sintética aqui e mantê-la")
    a = ap.parse_args(argv)
    try:
        if a.acao == "demo":
            return _demo(a.demo_dir)
        if a.acao == "gui":
            from .gui import run
            return run(a.pacote)
        pkg = core.load_package(_package_dir(a.pacote), progress=None)
        if a.acao == "achar":
            for p, how in vita3k.find_game_dirs(pkg.title_id):
                print(f"{p}\t[{how}]")
            return 0
        if not a.jogo:
            found = vita3k.find_game_dirs(pkg.title_id)
            if len(found) != 1:
                print("Informe a pasta do jogo com --jogo (use 'achar' para procurar).", file=sys.stderr)
                return 2
            a.jogo = str(found[0][0])
            print(f"Usando {a.jogo} [{found[0][1]}]")
        game = Path(a.jogo)
        backup = backup_dir_for(pkg, game, a.backup_dir)
        opt = {"trophy"} if a.trofeus else set()
        signal.signal(signal.SIGINT, signal.default_int_handler)
        if a.acao == "status":
            core.validate_game_dir(pkg, game)
            r = core.status(pkg, game, backup, _bar)
            print(f"Pacote {pkg.raw.get('name', '')} {pkg.version} · jogo {game} · backup {backup}")
            for f in r.files:
                b = {None: "sem backup", True: "backup ok", False: "BACKUP CORROMPIDO"}[f.backup_ok]
                print(f"  {f.entry.path:<48} {core.STATE_PT[f.state]:<11} {b}{'  (opcional)' if not f.entry.required else ''}")
            if r.journal:
                print("  operação interrompida pendente")
            if r.lock:
                print("  trava ativa:", r.lock)
            for n in r.notes:
                print("!", n)
            return 0
        if a.acao == "instalar":
            out, notes = core.apply(pkg, game, backup, include_optional=opt, progress=_bar, break_lock=a.forcar_trava, ignore_running=a.ignorar_emulador)
        elif a.acao == "restaurar":
            out, notes = core.restore(pkg, game, backup, force_unknown=a.restaurar_desconhecido, delete_backup=a.apagar_backup,
                                      progress=_bar, break_lock=a.forcar_trava, ignore_running=a.ignorar_emulador)
        else:
            out, notes = core.recover(pkg, game, backup, progress=_bar, break_lock=a.forcar_trava)
        for n in notes:
            print("!", n)
        print({"installed": "Instalado.", "already installed": "Já estava instalado.", "restored": "Restaurado ao original.",
               "already original": "Já estava no original.", "rolled back": "Operação interrompida desfeita; arquivos originais.",
               "restore completed": "Restauração interrompida concluída.", "nothing to recover": "Nada a recuperar."}.get(out, out))
        return 0
    except core.InstallerError as e:
        print(f"Erro: {e}", file=sys.stderr)
        return e.code
    except KeyboardInterrupt:
        print("Interrompido.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
