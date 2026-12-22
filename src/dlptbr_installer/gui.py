"""Simple graphical installer (tkinter, Brazilian Portuguese). Same engine as the command line."""
from __future__ import annotations

import queue
import threading
from pathlib import Path

from . import __version__, core, vita3k
from .cli import _package_dir, backup_dir_for

TROPHY_WARNING = ("Troféus (opcional). No Vita3K funciona e foi testado. Em um PlayStation Vita de verdade, o arquivo de troféus "
                  "traduzido NÃO tem a assinatura da Sony e isso não foi testado: pode dar erro ou perder troféus. "
                  "Não marque se for usar em um console físico.")
STATE_PT = core.STATE_PT


def run(package: str | None = None, home: Path | None = None) -> int:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    pdir = _package_dir(package)
    if package is None and not (pdir / "manifest.json").is_file():
        boot = tk.Tk()
        boot.withdraw()
        messagebox.showinfo("Pacote de tradução", "Este instalador não inclui a tradução. Escolha a pasta do pacote de tradução "
                            "(a que contém manifest.json e os arquivos .vcdiff), obtido separadamente de uma fonte autorizada.")
        chosen = filedialog.askdirectory(title="Pasta do pacote de tradução (contém manifest.json)")
        boot.destroy()
        if not chosen:
            return 2
        pdir = Path(chosen)
    try:
        pkg = core.load_package(pdir)
    except core.InstallerError as e:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Pacote inválido", str(e))
        return e.code

    root = tk.Tk()
    root.title(f"Diabolik Lovers Limited V Edition: Tradução PT-BR {pkg.version}")
    root.geometry("860x640")
    q: queue.Queue = queue.Queue()
    cancel = threading.Event()
    busy = {"on": False}

    game_var = tk.StringVar()
    trophy_var = tk.IntVar(value=0)
    frm = ttk.Frame(root, padding=10)
    frm.pack(fill="both", expand=True)

    ttk.Label(frm, text="1. Pasta do jogo (a que contém a pasta data/)", font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
    row = ttk.Frame(frm)
    row.pack(fill="x", pady=2)
    combo = ttk.Combobox(row, textvariable=game_var)
    combo.pack(side="left", fill="x", expand=True)
    found = vita3k.find_game_dirs(pkg.title_id, home)
    combo["values"] = [str(p) for p, _ in found]
    if found:
        game_var.set(str(found[0][0]))
    hint = ttk.Label(frm, text=(f"Vita3K detectado: {found[0][1]}" if found else "Vita3K não detectado automaticamente: escolha a pasta manualmente."))
    hint.pack(anchor="w")

    def choose():
        d = filedialog.askdirectory(title=f"Pasta {pkg.title_id} (contém data/)")
        if d:
            game_var.set(d)
            refresh()
    ttk.Button(row, text="Escolher pasta…", command=choose).pack(side="left", padx=4)

    ttk.Label(frm, text="2. Situação dos arquivos", font=("TkDefaultFont", 10, "bold")).pack(anchor="w", pady=(8, 0))
    tree = ttk.Treeview(frm, columns=("arq", "estado", "backup"), show="headings", height=4)
    for c, t, w in (("arq", "Arquivo", 420), ("estado", "Estado", 120), ("backup", "Backup", 220)):
        tree.heading(c, text=t)
        tree.column(c, width=w)
    tree.pack(fill="x")
    note = tk.Message(frm, text="", width=820, fg="#8a3b00")
    note.pack(anchor="w", fill="x")

    ttk.Checkbutton(frm, text="Instalar também os troféus (opcional)", variable=trophy_var).pack(anchor="w", pady=(6, 0))
    tk.Message(frm, text=TROPHY_WARNING, width=820, fg="#555").pack(anchor="w")

    btns = ttk.Frame(frm)
    btns.pack(fill="x", pady=8)
    b_check = ttk.Button(btns, text="Verificar")
    b_inst = ttk.Button(btns, text="Instalar tradução")
    b_rest = ttk.Button(btns, text="Restaurar original")
    b_rec = ttk.Button(btns, text="Recuperar operação interrompida")
    b_cancel = ttk.Button(btns, text="Cancelar", state="disabled")
    for b in (b_check, b_inst, b_rest, b_rec, b_cancel):
        b.pack(side="left", padx=3)

    prog = ttk.Progressbar(frm, maximum=100)
    prog.pack(fill="x")
    plabel = ttk.Label(frm, text="Pronto.")
    plabel.pack(anchor="w")
    log = tk.Text(frm, height=10, state="disabled")
    log.pack(fill="both", expand=True, pady=4)

    def say(msg: str) -> None:
        log.configure(state="normal")
        log.insert("end", msg + "\n")
        log.see("end")
        log.configure(state="disabled")

    def set_busy(on: bool) -> None:
        busy["on"] = on
        for b in (b_check, b_inst, b_rest, b_rec):
            b.configure(state="disabled" if on else "normal")
        b_cancel.configure(state="normal" if on else "disabled")

    def check_cb() -> None:
        if cancel.is_set():
            raise core.Cancelled()

    def progress_cb(label: str, done: int, total: int) -> None:
        q.put(("p", label, done, total))

    def worker(fn, done_msg):
        def go():
            try:
                res = fn()
                q.put(("done", res, done_msg))
            except core.InstallerError as e:
                q.put(("err", str(e)))
            except Exception as e:  # unexpected: show it, do not hide it
                q.put(("err", f"Erro inesperado: {type(e).__name__}: {e}"))
        cancel.clear()
        set_busy(True)
        threading.Thread(target=go, daemon=True).start()

    def game_path() -> Path | None:
        p = game_var.get().strip()
        if not p:
            messagebox.showwarning("Pasta do jogo", "Escolha a pasta do jogo primeiro.")
            return None
        return Path(p)

    def refresh():
        g = game_path() if game_var.get().strip() else None
        if not g:
            return
        def job():
            core.validate_game_dir(pkg, g)
            return core.status(pkg, g, backup_dir_for(pkg, g, None), progress_cb, check_cb)
        worker(job, "status")

    def show_report(r: core.Report):
        tree.delete(*tree.get_children())
        for f in r.files:
            b = {None: "sem backup", True: "backup verificado", False: "BACKUP CORROMPIDO"}[f.backup_ok]
            tree.insert("", "end", values=(f.entry.path + ("" if f.entry.required else "  (opcional)"), STATE_PT[f.state], b))
        note.configure(text="\n".join(r.notes))
        b_rec.configure(state="normal" if r.journal else "disabled")

    def do_install():
        g = game_path()
        if not g:
            return
        opt = {"trophy"} if trophy_var.get() else set()
        if opt and not messagebox.askyesno("Troféus", TROPHY_WARNING + "\n\nInstalar os troféus mesmo assim?"):
            return
        def job():
            return core.apply(pkg, g, backup_dir_for(pkg, g, None), include_optional=opt, progress=progress_cb, check=check_cb)
        worker(job, "install")

    def do_restore():
        g = game_path()
        if not g or not messagebox.askyesno("Restaurar", "Voltar os arquivos do jogo ao original (usando o backup verificado)?"):
            return
        def job():
            try:
                return core.restore(pkg, g, backup_dir_for(pkg, g, None), progress=progress_cb, check=check_cb)
            except core.InstallerError as e:
                if e.code == 4 and "conteúdo desconhecido" in str(e):
                    ok = ask_sync("Arquivo desconhecido", str(e) + "\n\nSobrescrever mesmo assim? Uma cópia do arquivo atual será guardada.")
                    if ok:
                        return core.restore(pkg, g, backup_dir_for(pkg, g, None), force_unknown=True, progress=progress_cb, check=check_cb)
                raise
        worker(job, "restore")

    def ask_sync(title: str, text: str) -> bool:
        ev, res = threading.Event(), {}
        q.put(("ask", title, text, ev, res))
        ev.wait()
        return bool(res.get("v"))

    def do_recover():
        g = game_path()
        if not g:
            return
        worker(lambda: core.recover(pkg, g, backup_dir_for(pkg, g, None), progress=progress_cb, check=check_cb), "recover")

    b_check.configure(command=refresh)
    b_inst.configure(command=do_install)
    b_rest.configure(command=do_restore)
    b_rec.configure(command=do_recover)
    b_cancel.configure(command=lambda: (cancel.set(), say("Cancelando… os arquivos serão revertidos com segurança.")))

    def pump():
        try:
            while True:
                m = q.get_nowait()
                if m[0] == "p":
                    _, label, done, total = m
                    prog["value"] = (done * 100 // total) if total else 0
                    plabel.configure(text=f"{label}  {prog['value']:.0f}%")
                elif m[0] == "ask":
                    _, title, text, ev, res = m
                    res["v"] = messagebox.askyesno(title, text)
                    ev.set()
                elif m[0] == "err":
                    set_busy(False)
                    plabel.configure(text="Falhou.")
                    say("ERRO: " + m[1])
                    messagebox.showerror("Não foi possível concluir", m[1])
                elif m[0] == "done":
                    set_busy(False)
                    _, res, kind = m
                    prog["value"] = 0
                    plabel.configure(text="Pronto.")
                    if kind == "status":
                        show_report(res)
                        say("Verificação concluída.")
                    else:
                        out, notes = res
                        for n in notes:
                            say("! " + n)
                        say({"installed": "Tradução instalada.", "already installed": "A tradução já estava instalada.", "restored": "Arquivos originais restaurados.",
                             "already original": "Os arquivos já eram os originais.", "rolled back": "Operação interrompida desfeita.",
                             "restore completed": "Restauração concluída.", "nothing to recover": "Nada a recuperar."}.get(out, out))
                        refresh()
        except queue.Empty:
            pass
        root.after(80, pump)

    say(f"Instalador {__version__}. Pacote {pkg.version}. Nada é alterado antes de você clicar em Instalar; os originais são copiados e conferidos antes.")
    root.after(80, pump)
    if game_var.get():
        root.after(300, refresh)
    root.mainloop()
    return 0


def main() -> int:
    """Entry point of the ``dlptbr-installer-gui`` command."""
    return run(None)
