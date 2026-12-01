# ============================================================
# BLOQUE 1: IMPORTACIONES
# ============================================================
import zipfile
import html
import traceback
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, Label, Button, Entry, Frame, Toplevel, Listbox
from io import BytesIO
from PIL import Image, ImageTk, ImageOps
import string
import unicodedata
import os
import textwrap
import re
import PyPDF2
import shutil
import sys
from pathlib import Path
import subprocess
from datetime import datetime

# ============================================================
# BLOQUE 2: CARGA DE IMÁGENES SIN BASE64
# ============================================================
RUTA_BANNER_ARCHIVO = "banner_sanca.jpg"
RUTA_AUTORES_ARCHIVO = "sanca_autores.jpg"


def _cargar_bytes_imagen_desde_disco(candidatos):
    for ruta in candidatos:
        if not ruta:
            continue
        p = Path(ruta)
        if not p.is_absolute():
            p = Path(__file__).resolve().parent / p
        if p.exists() and p.is_file():
            try:
                data = p.read_bytes()
                with Image.open(BytesIO(data)) as im:
                    im.verify()
                return data
            except Exception:
                continue
    return None


def obtener_bytes_banner():
    return _cargar_bytes_imagen_desde_disco([
        RUTA_BANNER_ARCHIVO,
        "banner.png",
        "banner.jpg",
    ])


def cargar_imagen():
    """Asegura que el recurso 'sanca' exista en la tabla recursos si hay archivo local."""
    data = _cargar_bytes_imagen_desde_disco([
        RUTA_AUTORES_ARCHIVO,
        "sanca.png",
        "sanca.jpg",
        RUTA_BANNER_ARCHIVO,
    ])
    if not data:
        return False
    try:
        cursor.execute("SELECT 1 FROM recursos WHERE nombre = ?", ("sanca",))
        if not cursor.fetchone():
            cursor.execute(
                "INSERT INTO recursos (nombre, contenido) VALUES (?, ?)",
                ("sanca", sqlite3.Binary(data)),
            )
            conexion.commit()
        return True
    except Exception:
        return False


def obtener_bytes_sanca():
    try:
        cursor.execute("SELECT contenido FROM recursos WHERE nombre = ?", ("sanca",))
        fila = cursor.fetchone()
        if fila and fila[0]:
            return bytes(fila[0])
    except Exception:
        pass
    return _cargar_bytes_imagen_desde_disco([
        RUTA_AUTORES_ARCHIVO,
        "sanca.png",
        "sanca.jpg",
        RUTA_BANNER_ARCHIVO,
    ])


# ============================================================
# BLOQUE 3: UBICACIÓN DE LA BASE DE DATOS
# ============================================================
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

CARPETA_DB = BASE_DIR / "datos_sanca"
CARPETA_DB.mkdir(parents=True, exist_ok=True)
NOMBRE_BASE_DATOS = str(CARPETA_DB / "Centro de Formación Profesional 401  Escuela de oficios SANCA.db")

# ============================================================
# BLOQUE 4: ÚNICA CONEXIÓN SQLITE
# ============================================================
conexion = sqlite3.connect(NOMBRE_BASE_DATOS, check_same_thread=False)
cursor = conexion.cursor()
cursor.execute("PRAGMA foreign_keys = ON;")


def agregar_columna_si_falta(tabla, columna, tipo):
    cursor.execute(f"PRAGMA table_info({tabla})")
    columnas = [info[1] for info in cursor.fetchall()]
    if columna not in columnas:
        cursor.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}")
        conexion.commit()


# ============================================================
# BLOQUE 5: CREACIÓN DE TABLAS
# ============================================================
cursor.execute("""
CREATE TABLE IF NOT EXISTS personas (
    dni INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    apellido TEXT NOT NULL,
    fecha_nacimiento TEXT,
    telefono TEXT,
    correo TEXT,
    domicilio TEXT,
    localidad TEXT,
    curso TEXT,
    observaciones TEXT,
    foto BLOB
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS cursos (
    id_curso TEXT PRIMARY KEY,
    especialidad TEXT NOT NULL,
    horario TEXT,
    dias TEXT,
    aula TEXT,
    cupo INTEGER DEFAULT 30,
    profesor TEXT,
    estado TEXT DEFAULT 'Activo',
    descripcion TEXT,
    contenidos TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS inscripciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dni INTEGER NOT NULL,
    id_curso TEXT NOT NULL,
    estado TEXT DEFAULT 'activo',
    fecha_inscripcion TEXT,
    fecha_cierre TEXT,
    UNIQUE(dni, id_curso),
    FOREIGN KEY (dni) REFERENCES personas(dni) ON DELETE CASCADE,
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso) ON DELETE CASCADE
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS documentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dni INTEGER NOT NULL,
    tipo TEXT,
    nombre_archivo TEXT,
    ruta_archivo TEXT,
    contenido BLOB,
    fecha_carga TEXT,
    FOREIGN KEY (dni) REFERENCES personas(dni) ON DELETE CASCADE
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS recursos (
    nombre TEXT PRIMARY KEY,
    contenido BLOB
)
""")
conexion.commit()

# ============================================================
# BLOQUE 6: MIGRACIONES
# ============================================================
agregar_columna_si_falta("personas", "fecha_nacimiento", "TEXT")
agregar_columna_si_falta("personas", "telefono", "TEXT")
agregar_columna_si_falta("personas", "correo", "TEXT")
agregar_columna_si_falta("personas", "domicilio", "TEXT")
agregar_columna_si_falta("personas", "localidad", "TEXT")
agregar_columna_si_falta("personas", "curso", "TEXT")
agregar_columna_si_falta("personas", "observaciones", "TEXT")
agregar_columna_si_falta("personas", "foto", "BLOB")

agregar_columna_si_falta("cursos", "horario", "TEXT")
agregar_columna_si_falta("cursos", "dias", "TEXT")
agregar_columna_si_falta("cursos", "aula", "TEXT")
agregar_columna_si_falta("cursos", "cupo", "INTEGER DEFAULT 30")
agregar_columna_si_falta("cursos", "profesor", "TEXT")
agregar_columna_si_falta("cursos", "estado", "TEXT DEFAULT 'Activo'")
agregar_columna_si_falta("cursos", "descripcion", "TEXT")
agregar_columna_si_falta("cursos", "contenidos", "TEXT")

# ============================================================
# BLOQUE 7: CARPETAS Y UTILIDADES DE LEGAJOS
# ============================================================
CARPETA_LEGAJOS = CARPETA_DB / "legajos"
CARPETA_LEGAJOS.mkdir(parents=True, exist_ok=True)


def ruta_carpeta_legajo(dni):
    carpeta = CARPETA_LEGAJOS / str(dni)
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def ruta_unica_en_carpeta(carpeta, nombre):
    base = Path(nombre).stem or "archivo"
    ext = Path(nombre).suffix
    destino = carpeta / f"{base}{ext}"
    contador = 1
    while destino.exists():
        destino = carpeta / f"{base}_{contador}{ext}"
        contador += 1
    return destino


def guardar_archivo_legajo(dni, ruta_origen, categoria="general"):
    origen = Path(ruta_origen)
    if not origen.exists():
        raise FileNotFoundError(f"No existe el archivo: {ruta_origen}")
    carpeta = ruta_carpeta_legajo(dni) / categoria
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = ruta_unica_en_carpeta(carpeta, origen.name)
    shutil.copy2(origen, destino)
    return str(destino)


def guardar_foto_perfil_en_carpeta(dni, contenido, nombre="foto_perfil.png"):
    if not contenido:
        return None
    carpeta = ruta_carpeta_legajo(dni)
    destino = carpeta / nombre
    destino.write_bytes(contenido)
    return str(destino)


def mover_carpeta_legajo(dni_anterior, dni_nuevo):
    origen = CARPETA_LEGAJOS / str(dni_anterior)
    destino = CARPETA_LEGAJOS / str(dni_nuevo)
    if origen.exists() and str(dni_anterior) != str(dni_nuevo):
        if destino.exists():
            shutil.rmtree(destino, ignore_errors=True)
        shutil.move(str(origen), str(destino))


def eliminar_carpeta_legajo(dni):
    carpeta = CARPETA_LEGAJOS / str(dni)
    if carpeta.exists():
        shutil.rmtree(carpeta, ignore_errors=True)


def abrir_archivo_externo(ruta):
    p = Path(ruta)
    if not p.exists():
        messagebox.showwarning("Archivo no encontrado", f"No se encontró el archivo:\n{ruta}")
        return
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(p))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
    except Exception as e:
        messagebox.showerror("Error al abrir", f"No se pudo abrir el archivo:\n{e}")


# ============================================================
# BLOQUE 8: PALETA DE COLORES
# ============================================================
COLOR_FONDO = "#F4F6F9"
COLOR_PANEL = "#FFFFFF"
COLOR_PRIMARIO = "#1B365D"
COLOR_SECUNDARIO = "#2C5E8A"
COLOR_ACENTO = "#008080"
COLOR_EXITO = "#2E7D32"
COLOR_ERROR = "#C62828"
COLOR_ADVERTENCIA = "#EF6C00"
COLOR_TEXTO = "#1E293B"
COLOR_TEXTO_SUAVE = "#64748B"
COLOR_BORDE = "#CBD5E1"
BLANCO = "#FFFFFF"

MODO_OSCURO = False

# ============================================================
# BLOQUE 9: MODO OSCURO
# ============================================================
def _guardar_colores_originales(widget):
    if hasattr(widget, "_sanca_colores_originales"):
        return
    colores = {}
    for prop in ("bg", "fg"):
        try:
            colores[prop] = widget.cget(prop)
        except Exception:
            pass
    widget._sanca_colores_originales = colores


def aplicar_tema(widget=None):
    if widget is None:
        widget = ventana
    _guardar_colores_originales(widget)
    clase = widget.winfo_class()

    if MODO_OSCURO:
        bg_oscuro = "#1E242B"
        panel_oscuro = "#27303A"
        fg_oscuro = "#E2E8F0"
        if clase in ("Frame", "Labelframe", "Toplevel"):
            try:
                widget.configure(bg=panel_oscuro if clase != "Toplevel" else bg_oscuro)
            except Exception:
                pass
        elif clase == "Label":
            try:
                widget.configure(bg=panel_oscuro, fg=fg_oscuro)
            except Exception:
                pass
        elif clase == "Entry":
            try:
                widget.configure(bg="#334155", fg=BLANCO, insertbackground=BLANCO)
            except Exception:
                pass
        elif clase == "Listbox":
            try:
                widget.configure(bg="#334155", fg=fg_oscuro, selectbackground=COLOR_SECUNDARIO)
            except Exception:
                pass
    else:
        orig = getattr(widget, "_sanca_colores_originales", {})
        for prop, val in orig.items():
            try:
                widget.configure(**{prop: val})
            except Exception:
                pass

    for hijo in widget.winfo_children():
        aplicar_tema(hijo)


def alternar_modo_oscuro():
    global MODO_OSCURO
    MODO_OSCURO = not MODO_OSCURO
    aplicar_tema(ventana)


def aplicar_tema_ventana_nueva(ventana_nueva):
    aplicar_tema(ventana_nueva)


# ============================================================
# BLOQUE 10: VENTANA PRINCIPAL
# ============================================================
ventana = tk.Tk()
ventana.title("Centro de Formación Profesional 401  Escuela de oficios SANCA")
ventana.geometry("1180x760")
ventana.minsize(1000, 680)
ventana.configure(bg=COLOR_FONDO)

# ============================================================
# BLOQUE 11: FUNCIONES AUXILIARES
# ============================================================
def normalizar_fecha(texto):
    if not texto:
        return ""
    limpio = texto.strip()
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(limpio, fmt).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return limpio


def separar_fecha_hora(texto):
    if not texto:
        return "", ""
    partes = texto.strip().split(" ", 1)
    return partes[0], (partes[1] if len(partes) > 1 else "")


def comprobar_fecha(entry_fecha):
    valor = entry_fecha.get().strip()
    if not valor:
        return True
    norm = normalizar_fecha(valor)
    try:
        datetime.strptime(norm, "%d/%m/%Y")
        entry_fecha.delete(0, tk.END)
        entry_fecha.insert(0, norm)
        return True
    except ValueError:
        return False


# ============================================================
# BLOQUE 13: BANNER SIN BASE64
# ============================================================
banner_frame = Frame(ventana, bg=COLOR_PRIMARIO, height=140)
banner_frame.pack(fill=tk.X, side=tk.TOP)
banner_frame.pack_propagate(False)

banner_label = Label(
    banner_frame,
    text="CFP N° 401 — ESCUELA DE OFICIOS SANCA",
    bg=COLOR_PRIMARIO,
    fg=BLANCO,
    font=("Segoe UI", 20, "bold"),
)
banner_label.pack(expand=True, fill=tk.BOTH)


def cargar_banner_visual():
    ancho = max(ventana.winfo_width(), 1000)
    bytes_banner = obtener_bytes_banner()
    if bytes_banner:
        try:
            img = Image.open(BytesIO(bytes_banner))
            img = ImageOps.fit(img, (ancho, 140), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
            foto = ImageTk.PhotoImage(img)
            banner_label.configure(image=foto, text="")
            banner_label.image = foto
            return
        except Exception:
            pass
    banner_label.configure(image="", text="CFP N° 401 — ESCUELA DE OFICIOS SANCA")
    banner_label.image = None


ventana.after(100, cargar_banner_visual)


# ============================================================
# BLOQUE 21: AUTORES SIN BASE64
# ============================================================
def abrir_ventana_autores():
    win = Toplevel(ventana)
    win.title("Autores y Créditos — SANCA")
    win.geometry("460x420")
    win.configure(bg=COLOR_PANEL)

    bytes_sanca = obtener_bytes_sanca()
    if bytes_sanca:
        try:
            img = Image.open(BytesIO(bytes_sanca))
            img.thumbnail((220, 140), Image.Resampling.LANCZOS)
            foto = ImageTk.PhotoImage(img)
            lbl_img = Label(win, image=foto, bg=COLOR_PANEL)
            lbl_img.image = foto
            lbl_img.pack(pady=(14, 8))
        except Exception:
            pass

    texto_legal = (
        "© 2026 Equipo de programación Sanca.\n"
        "Todos los derechos reservados.\n\n"
        "Sistema de Gestión — Centro de Formación Profesional 401\n"
        "Escuela de Oficios SANCA"
    )
    Label(win, text=texto_legal, bg=COLOR_PANEL, fg=COLOR_TEXTO, font=("Segoe UI", 10), justify=tk.CENTER).pack(pady=10)
    Button(win, text="CERRAR", bg=COLOR_PRIMARIO, fg=BLANCO, font=("Segoe UI", 10, "bold"), command=win.destroy).pack(pady=12)
    aplicar_tema_ventana_nueva(win)


# ============================================================
# BLOQUE 23: CERRAR APLICACIÓN
# ============================================================
def al_cerrar_app():
    try:
        conexion.close()
    except Exception:
        pass
    ventana.destroy()


ventana.protocol("WM_DELETE_WINDOW", al_cerrar_app)

if __name__ == "__main__":
    ventana.mainloop()