"""M3: lógica de la pestaña Capacitaciones (sin Streamlit; testeable sin el Sheet).

Temas con y sin fecha, estado, material y grabación (links, por ejemplo de la carpeta AFA > INDIA del Drive) y la
tarea entre zooms. La fecha se guarda como texto AAAA-MM-DD (vacía si todavía no hay fecha).
"""
import re
from datetime import date

import pandas as pd

from esquema import ESTADOS_CAPACITACION, TABS

COLS = TABS["Capacitaciones"]
LINK = re.compile(r"^https?://\S+$")


def plantilla_lanzamiento() -> pd.DataFrame:
    """Borrador de la capacitación de lanzamiento (hoja de ruta, M3 y sección 8). Sin fechas: van del 7 al 12/12,
    con días exactos a confirmar. No se guarda hasta que Nico apriete Guardar."""
    filas = [
        ("Lanzamiento · Qué haremos",
         "Presentar el proyecto AFA India, el diagnóstico de las primeras semanas y el rol de cada entrenador.", ""),
        ("Lanzamiento · Cómo lo haremos",
         "Explicar la sesión AFA (T1 analítica, T2 duelos y dinámicas intensivas, T3 dinámicas extensivas o juego "
         "real) y cómo leer el PDF semanal: diagrama, How it works y Coaching points.", ""),
        ("Lanzamiento · Qué tendrán que hacer",
         "Rutina semanal: el director reenvía el PDF de cada categoría, se aplican las tareas y se responde el "
         "formulario el mismo día, hasta las 23:59 hora de la academia.", ""),
        ("Lanzamiento · Cómo cargar el formulario",
         "Completar el formulario una vez con una sesión de ejemplo (práctica, unos 3 minutos en el teléfono).",
         "Responder el formulario de prueba con la sesión de ejemplo."),
    ]
    return pd.DataFrame([{"Fecha": "", "Tema": t, "Objetivo": o, "Material": "", "Grabacion": "",
                          "Tarea_Entre_Zooms": z, "Estado": "Pendiente"} for t, o, z in filas], columns=COLS)


def a_vista(df: pd.DataFrame) -> pd.DataFrame:
    """Para el editor: Fecha como fecha (vacía → NaT)."""
    v = df.copy()
    v["Fecha"] = pd.to_datetime(v["Fecha"].replace("", None), errors="coerce", format="%Y-%m-%d").dt.date
    return v


def desde_vista(df: pd.DataFrame) -> pd.DataFrame:
    """Del editor al Sheet: todo texto, Fecha AAAA-MM-DD o vacía, Estado por defecto Pendiente."""
    out = df.reindex(columns=COLS).copy()
    out["Fecha"] = out["Fecha"].map(lambda d: d.isoformat() if isinstance(d, date) and not pd.isna(d) else
                                    (str(d).strip() if isinstance(d, str) else ""))
    for c in COLS[1:]:
        out[c] = out[c].map(lambda x: "" if x is None or (not isinstance(x, str) and pd.isna(x)) else str(x).strip())
    out["Estado"] = out["Estado"].replace("", "Pendiente")
    return out[~(out == "").all(axis=1)].reset_index(drop=True)


def validar(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    """(errores que impiden guardar, avisos)."""
    errores, avisos = [], []
    for i, f in df.iterrows():
        fila = f"Fila {i + 1}"
        if not f["Tema"]:
            errores.append(f"{fila}: falta el tema.")
        if f["Fecha"]:
            try:
                date.fromisoformat(f["Fecha"])
            except ValueError:
                errores.append(f"{fila}: la fecha «{f['Fecha']}» no es válida.")
        for col, nombre in (("Material", "material"), ("Grabacion", "grabación")):
            if f[col] and not LINK.match(f[col]):
                errores.append(f"{fila}: el link de {nombre} tiene que empezar con http:// o https://.")
        if f["Estado"] not in ESTADOS_CAPACITACION:
            errores.append(f"{fila}: el estado «{f['Estado']}» no existe.")
        if f["Estado"] == "Hecha" and not f["Grabacion"]:
            avisos.append(f"«{f['Tema']}» está hecha y no tiene el link de la grabación.")
        if f["Estado"] == "Programada" and not f["Fecha"]:
            avisos.append(f"«{f['Tema']}» está programada pero no tiene fecha.")
    temas = df.loc[df["Tema"] != "", "Tema"].str.lower()
    for t in sorted(set(temas[temas.duplicated()])):
        errores.append(f"El tema «{t}» está repetido.")
    return errores, avisos


def resumen(df: pd.DataFrame, hoy: date) -> dict:
    activas = df[~df["Estado"].isin(["Hecha", "Suspendida"])]
    con_fecha = activas[activas["Fecha"] != ""]
    proximas = con_fecha[con_fecha["Fecha"] >= hoy.isoformat()].sort_values("Fecha")
    return {"total": len(df), "hechas": int((df["Estado"] == "Hecha").sum()),
            "sin_fecha": int((activas["Fecha"] == "").sum()),
            "atrasadas": int((con_fecha["Fecha"] < hoy.isoformat()).sum()),
            "proxima": proximas.iloc[0].to_dict() if not proximas.empty else None}
