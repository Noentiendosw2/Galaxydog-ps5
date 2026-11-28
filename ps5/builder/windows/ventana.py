"""Galaxydog PS5 Builder: la ventana. Eliges tu copia (.nup) y dónde dejar la carpeta, aprietas «Armar», y queda la
carpeta SFRC00002 lista para copiar a la PS5.

Corre app\\galaxydog.py como otro proceso y lee su salida: «==> n/7 …» marca los pasos, «@avance x» mueve la barra,
«@listo <carpeta>» es el final, «*** …» un error. Lo que la ventana recuerda (la última copia y carpeta) queda en
trabajo\\ventana.json, junto al .exe.
"""
import json
import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
RECUERDO = os.path.join(RAIZ, "trabajo", "ventana.json")
PASOS = ["Revisando este PC", "Verificando tu copia del juego", "Traduciendo el código del juego",
         "Traduciendo los shaders", "Compilando para la PS5", "Armando el eboot", "Armando la carpeta del título"]
TID = "SFRC00002"

FONDO, PANEL, BORDE, TEXTO, TENUE = "#16181d", "#1f232b", "#2c313c", "#e8eaed", "#9aa0a6"
AZUL, VERDE, ROJO = "#2f7de1", "#3fb950", "#f85149"


def version():
    try:
        return open(os.path.join(RAIZ, "VERSION"), encoding="utf-8").read().strip()
    except OSError:
        return "dev"


class Ventana:
    def __init__(self, r):
        self.r, self.proc, self.cola, self.listo = r, None, queue.Queue(), None
        r.title("Galaxydog PS5 Builder")
        r.configure(bg=FONDO)
        r.minsize(760, 560)
        try:
            self.icono = tk.PhotoImage(file=os.path.join(AQUI, "icono.png"))
            r.iconphoto(True, self.icono)
        except tk.TclError:
            self.icono = None
        s = ttk.Style(r)
        s.theme_use("clam")
        s.configure(".", background=FONDO, foreground=TEXTO, fieldbackground=PANEL, bordercolor=BORDE, font=("Segoe UI", 10))
        s.configure("Panel.TFrame", background=PANEL)
        s.configure("Panel.TLabel", background=PANEL, foreground=TEXTO)
        s.configure("Tenue.TLabel", background=FONDO, foreground=TENUE, font=("Segoe UI", 9))
        s.configure("PanelTenue.TLabel", background=PANEL, foreground=TENUE, font=("Segoe UI", 9))
        s.configure("Titulo.TLabel", background=FONDO, foreground=TEXTO, font=("Segoe UI Semibold", 15))
        s.configure("TEntry", fieldbackground="#262b35", foreground=TEXTO, insertcolor=TEXTO)
        s.configure("TButton", background="#2a2f3a", foreground=TEXTO, borderwidth=0, padding=(14, 7))
        s.map("TButton", background=[("active", "#353b48"), ("disabled", "#23272f")], foreground=[("disabled", "#5f6670")])
        s.configure("Azul.TButton", background=AZUL, foreground="white", font=("Segoe UI Semibold", 10))
        s.map("Azul.TButton", background=[("active", "#4a90ea"), ("disabled", "#2a3b55")])
        s.configure("Barra.Horizontal.TProgressbar", troughcolor="#262b35", background=AZUL, bordercolor=PANEL,
                    lightcolor=AZUL, darkcolor=AZUL, thickness=14)
        s.configure("TCheckbutton", background=FONDO, foreground=TENUE)
        s.map("TCheckbutton", background=[("active", FONDO)])

        cab = ttk.Frame(r, padding=(18, 14, 18, 6))
        cab.pack(fill="x")
        if self.icono:
            self.mini = self.icono.subsample(max(1, self.icono.width() // 48))
            tk.Label(cab, image=self.mini, bg=FONDO).pack(side="left", padx=(0, 12))
        t = ttk.Frame(cab)
        t.pack(side="left", fill="x")
        ttk.Label(t, text=f"Galaxydog PS5 Builder   ·   StarFox Remake PS5   ·   {version()}", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(t, text="Arma la carpeta del juego para tu PS5 a partir de TU copia. Nunca compartas la carpeta que se crea.",
                  style="Tenue.TLabel").pack(anchor="w")

        rec = self.recordar()
        f = ttk.Frame(r, style="Panel.TFrame", padding=14)
        f.pack(fill="x", padx=18, pady=6)
        f.columnconfigure(1, weight=1)
        self.copia = tk.StringVar(value=rec.get("copia", ""))
        self.salida = tk.StringVar(value=rec.get("salida", ""))
        ttk.Label(f, text="Tu copia (.nup)", style="Panel.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Entry(f, textvariable=self.copia).grid(row=0, column=1, sticky="ew", pady=4)
        self.b_copia = ttk.Button(f, text="Elegir…", command=self.elegir_copia)
        self.b_copia.grid(row=0, column=2, padx=(8, 0), pady=4)
        ttk.Label(f, text="Crear la carpeta en", style="Panel.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Entry(f, textvariable=self.salida).grid(row=1, column=1, sticky="ew", pady=4)
        self.b_salida = ttk.Button(f, text="Elegir…", command=self.elegir_salida)
        self.b_salida.grid(row=1, column=2, padx=(8, 0), pady=4)
        ttk.Label(f, text="Star Fox (Nintendo Switch 2) con la actualización 2.0.0. Para PS5 base, Slim y Pro.",
                  style="PanelTenue.TLabel").grid(row=2, column=1, sticky="w")

        p = ttk.Frame(r, style="Panel.TFrame", padding=14)
        p.pack(fill="both", expand=True, padx=18, pady=6)
        self.marcas = []
        for texto in PASOS:
            fila = ttk.Frame(p, style="Panel.TFrame")
            fila.pack(anchor="w", pady=1)
            m = tk.Label(fila, text="○", width=2, bg=PANEL, fg="#5f6670", font=("Segoe UI", 11))
            m.pack(side="left")
            l = tk.Label(fila, text=texto, bg=PANEL, fg=TENUE, font=("Segoe UI", 10))
            l.pack(side="left")
            self.marcas.append((m, l))
        self.barra = ttk.Progressbar(p, style="Barra.Horizontal.TProgressbar", maximum=1000)
        self.barra.pack(fill="x", pady=(12, 6))
        self.estado = tk.Label(p, text="Elige tu copia y aprieta «Armar». La primera vez: ~25 min en un PC de escritorio, 3 h o más en un notebook.",
                               bg=PANEL, fg=TENUE, font=("Segoe UI", 10), anchor="w", justify="left", wraplength=680)
        self.estado.pack(fill="x")
        self.registro = tk.Text(p, height=9, bg="#12141a", fg="#c9d1d9", insertbackground=TEXTO, relief="flat",
                                font=("Consolas", 9), wrap="word")

        bot = ttk.Frame(r, padding=(18, 4, 18, 6))
        bot.pack(fill="x")
        self.ver = tk.BooleanVar(value=False)
        ttk.Checkbutton(bot, text="Mostrar el registro", variable=self.ver, command=self.mostrar_registro).pack(side="left")
        self.b_armar = ttk.Button(bot, text="Armar", style="Azul.TButton", command=self.armar)
        self.b_armar.pack(side="right")
        self.b_abrir = ttk.Button(bot, text="Abrir la carpeta", command=self.abrir)
        self.b_abrir.pack(side="right", padx=8)

        pie = ttk.Frame(r, style="Panel.TFrame", padding=12)
        pie.pack(fill="x", padx=18, pady=(4, 16))
        ttk.Label(pie, style="PanelTenue.TLabel", justify="left", text=(
            f"Después: copia la carpeta {TID} a /data/homebrew/ en la PS5 (queda /data/homebrew/{TID}), y tu copia (.nup) a "
            "/data/starfox/.\nLa primera vez que abras el juego prepara los gráficos (2 a 3 minutos). "
            "Para tu ícono, fondo o música: la carpeta «personalizar».")).pack(anchor="w")
        r.protocol("WM_DELETE_WINDOW", self.cerrar)
        r.after(100, self.leer)

    # ---- recordar lo elegido ----
    def recordar(self):
        try:
            return json.load(open(RECUERDO, encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def guardar(self):
        try:
            os.makedirs(os.path.dirname(RECUERDO), exist_ok=True)
            json.dump({"copia": self.copia.get(), "salida": self.salida.get()}, open(RECUERDO, "w", encoding="utf-8"))
        except OSError:
            pass

    def elegir_copia(self):
        p = filedialog.askopenfilename(parent=self.r, title="Tu copia de Star Fox (.nup, actualización 2.0.0)",
                                       filetypes=[("Copia del juego", "*.nup"), ("Todos los archivos", "*.*")])
        if p:
            self.copia.set(os.path.normpath(p))
            if not self.salida.get():
                self.salida.set(os.path.dirname(os.path.normpath(p)))

    def elegir_salida(self):
        p = filedialog.askdirectory(parent=self.r, title="Dónde crear la carpeta " + TID)
        if p:
            self.salida.set(os.path.normpath(p))

    def mostrar_registro(self):
        if self.ver.get():
            self.registro.pack(fill="both", expand=True, pady=(8, 0))
        else:
            self.registro.pack_forget()

    def abrir(self):
        destino = self.listo or os.path.join(self.salida.get(), TID)
        if not os.path.isdir(destino):
            destino = self.salida.get()
        if destino and os.path.isdir(destino):
            os.startfile(destino)

    def marcar(self, n, estado):
        m, l = self.marcas[n]
        if estado == "hecho":
            m.config(text="✓", fg=VERDE)
            l.config(fg=TEXTO)
        elif estado == "ahora":
            m.config(text="▶", fg=AZUL)
            l.config(fg=TEXTO)
        elif estado == "error":
            m.config(text="✗", fg=ROJO)
        else:
            m.config(text="○", fg="#5f6670")
            l.config(fg=TENUE)

    # ---- armar ----
    def armar(self):
        if self.proc:
            if messagebox.askyesno("Galaxydog PS5 Builder", "¿Detener el armado? Lo ya hecho se guarda y se salta la próxima vez."):
                self.proc.terminate()
            return
        copia, salida = self.copia.get().strip().strip('"'), self.salida.get().strip().strip('"')
        if not os.path.isfile(copia):
            messagebox.showerror("Galaxydog PS5 Builder", "Elige tu copia del juego (.nup).")
            return
        if not salida:
            salida = os.path.dirname(copia)
            self.salida.set(salida)
        os.makedirs(salida, exist_ok=True)
        self.guardar()
        for i in range(len(PASOS)):
            self.marcar(i, "nada")
        self.barra["value"] = 0
        self.listo, self.paso_actual, self.ultimo_error = None, -1, ""
        self.registro.delete("1.0", "end")
        self.estado.config(text="Empezando…", fg=TENUE)
        for b in (self.b_copia, self.b_salida):
            b.state(["disabled"])
        self.b_armar.config(text="Detener")
        py = os.path.join(RAIZ, "python", "python.exe")
        if not os.path.exists(py):
            py = sys.executable
        self.proc = subprocess.Popen([py, "-I", "-u", os.path.join(AQUI, "galaxydog.py"), "--copia", copia, "--salida", salida],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                                     encoding="utf-8", errors="replace", cwd=RAIZ,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self.leer_proceso, args=(self.proc,), daemon=True).start()

    def leer_proceso(self, p):
        for l in p.stdout:
            self.cola.put(l.rstrip("\n"))
        self.cola.put(("fin", p.wait()))

    def leer(self):
        try:
            while True:
                l = self.cola.get_nowait()
                if isinstance(l, tuple):
                    self.fin(l[1])
                else:
                    self.linea(l)
        except queue.Empty:
            pass
        self.r.after(100, self.leer)

    def linea(self, l):
        m = re.match(r"==> (\d)/7 (.*)", l)
        if m:
            n = int(m.group(1)) - 1
            for i in range(n):
                self.marcar(i, "hecho")
            self.marcar(n, "ahora")
            self.paso_actual = n
            self.estado.config(text=m.group(2)[0].upper() + m.group(2)[1:] + "…", fg=TEXTO)
        elif l.startswith("@avance "):
            try:
                self.barra["value"] = 1000 * float(l.split()[1])
            except ValueError:
                pass
            return
        elif l.startswith("@listo "):
            self.listo = l[7:].strip()
            return
        elif l.startswith("***"):
            self.ultimo_error = l[3:].strip()
        elif l.startswith("    ") and self.paso_actual >= 0 and not l.strip().startswith(("En la PS5", "Recuerda")):
            self.estado.config(text=l.strip(), fg=TENUE)
        self.registro.insert("end", l + "\n")
        self.registro.see("end")

    def fin(self, codigo):
        self.proc = None
        for b in (self.b_copia, self.b_salida):
            b.state(["!disabled"])
        self.b_armar.config(text="Armar")
        if codigo == 0 and self.listo:
            for i in range(len(PASOS)):
                self.marcar(i, "hecho")
            self.barra["value"] = 1000
            self.estado.config(text=f"¡Listo! Tu carpeta para la PS5 está en: {self.listo}", fg=VERDE)
            self.abrir()
        else:
            if self.paso_actual >= 0:
                self.marcar(self.paso_actual, "error")
            msg = self.ultimo_error or "Se detuvo."
            self.estado.config(text=msg + "  (Corrige y vuelve a apretar «Armar»: lo ya hecho se salta.)", fg=ROJO)
            if not self.ver.get():
                self.ver.set(True)
                self.mostrar_registro()

    def cerrar(self):
        if self.proc:
            if not messagebox.askyesno("Galaxydog PS5 Builder", "Está armando. ¿Detener y cerrar? Lo ya hecho se guarda."):
                return
            self.proc.terminate()
        self.r.destroy()


def main():
    if "--prueba" in sys.argv:   # abre la ventana y la cierra (comprobación del paquete)
        r = tk.Tk()
        Ventana(r)
        r.after(1500, r.destroy)
        r.mainloop()
        print("ventana ok")
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass
    r = tk.Tk()
    Ventana(r)
    r.mainloop()


if __name__ == "__main__":
    main()
