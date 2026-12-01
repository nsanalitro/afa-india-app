"""Acceso al Sheet de India con una cuenta de servicio (gspread).

Reglas: se lee por pestaña en una sola llamada (cuotas de la API de Sheets), se escribe sin interpretar
fórmulas (RAW), se respalda lo anterior antes de cada guardado y se verifica releyendo.
"""
from __future__ import annotations

import json
import math
import numbers
import os
from datetime import datetime, timezone
from pathlib import Path

import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

from config import SHEET_ID_DEFECTO
from esquema import COLUMNAS_NUEVAS, COLUMNAS_NUMERICAS, COLUMNAS_RESPALDO, TAB_RESPALDO, TABS

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


class ConflictoError(Exception):
    """El Sheet cambió desde que se cargó la pantalla."""


# ------------------------------------------------------------------ credenciales y libro
def _secreto(seccion: str, clave: str, defecto=None):
    try:
        return st.secrets[seccion][clave]
    except (KeyError, FileNotFoundError):
        return defecto


def _credenciales() -> Credentials:
    try:
        info = dict(st.secrets["gcp_service_account"])
        return Credentials.from_service_account_info(info, scopes=SCOPES)
    except (KeyError, FileNotFoundError):
        pass
    ruta = (_secreto("local", "credenciales_path") or os.environ.get("AFA_INDIA_CREDENCIALES")
            or str(Path(__file__).parent / "credenciales.json"))
    if not Path(ruta).exists():
        raise RuntimeError(
            "No encuentro las credenciales de la cuenta de servicio. Configurá el secreto "
            "gcp_service_account (Streamlit Cloud) o local.credenciales_path (en esta PC)."
        )
    return Credentials.from_service_account_file(ruta, scopes=SCOPES)


def sheet_id() -> str:
    return _secreto("sheet", "id") or SHEET_ID_DEFECTO


@st.cache_resource(show_spinner=False)
def _libro():
    return gspread.authorize(_credenciales()).open_by_key(sheet_id())


# ------------------------------------------------------------------ normalización
def _texto(v) -> str:
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return ""
    if isinstance(v, numbers.Real) and not isinstance(v, bool):
        f = float(v)
        return str(int(f)) if f.is_integer() else str(f)
    return str(v).strip()


def normalizar(df: pd.DataFrame, columnas: list[str]) -> pd.DataFrame:
    """Todo como texto sin espacios sobrantes, sin filas vacías y con las columnas en orden."""
    out = df.reindex(columns=columnas).copy()
    for c in columnas:
        out[c] = out[c].map(_texto)
    return out[~(out == "").all(axis=1)].reset_index(drop=True)


def _iguales(a: pd.DataFrame, b: pd.DataFrame, columnas: list[str]) -> bool:
    return normalizar(a, columnas).equals(normalizar(b, columnas))


# ------------------------------------------------------------------ lectura
def _encabezado_aceptado(nombre: str, fila1: list[str]) -> bool:
    """El encabezado coincide con el esquema, o con el esquema sin las columnas nuevas todavía no agregadas."""
    columnas = TABS[nombre]
    if fila1[:len(columnas)] == columnas:
        return True
    viejas = [c for c in columnas if c not in COLUMNAS_NUEVAS.get(nombre, [])]
    return len(viejas) < len(columnas) and fila1[:len(viejas)] == viejas


def _leer_directo(nombre: str) -> pd.DataFrame:
    columnas = TABS[nombre]
    valores = _libro().worksheet(nombre).get_all_values()
    if not valores:
        return pd.DataFrame(columns=columnas)
    if not _encabezado_aceptado(nombre, valores[0]):
        raise ValueError(f"La pestaña {nombre} no tiene los encabezados esperados: {columnas}")
    filas = [(f + [""] * len(columnas))[:len(columnas)] for f in valores[1:]]
    return normalizar(pd.DataFrame(filas, columns=columnas), columnas)


@st.cache_data(ttl=60, show_spinner=False)
def leer_tab(nombre: str) -> pd.DataFrame:
    return _leer_directo(nombre)


def limpiar_cache() -> None:
    leer_tab.clear()
    columnas_pendientes.clear()
    leer_devoluciones.clear()
    leer_diagnostico.clear()
    for k in [k for k in st.session_state if k.startswith("snap_")]:
        del st.session_state[k]


# ------------------------------------------------------------------ escritura
def _respaldar(nombre: str, actual: pd.DataFrame) -> None:
    if actual.empty:
        return
    libro = _libro()
    try:
        ws = libro.worksheet(TAB_RESPALDO)
    except gspread.WorksheetNotFound:
        ws = libro.add_worksheet(TAB_RESPALDO, rows=200, cols=len(COLUMNAS_RESPALDO))
        ws.update(values=[COLUMNAS_RESPALDO], range_name="A1")
    contenido = json.dumps(actual.to_dict("records"), ensure_ascii=False)
    if len(contenido) > 45000:
        contenido = contenido[:45000] + "...(cortado)"
    ws.append_row([datetime.now(timezone.utc).isoformat(timespec="seconds"), nombre, len(actual), contenido],
                  value_input_option="RAW")


def _a_valores(nombre: str, df: pd.DataFrame) -> list[list]:
    columnas = TABS[nombre]
    numericas = set(COLUMNAS_NUMERICAS.get(nombre, []))
    filas = []
    for fila in normalizar(df, columnas).itertuples(index=False):
        celdas = []
        for col, v in zip(columnas, fila):
            if col in numericas and v != "":
                try:
                    n = float(v.replace(",", "."))
                    v = int(n) if math.isfinite(n) and n.is_integer() else n
                except ValueError:
                    pass
            celdas.append(v)
        filas.append(celdas)
    return filas


def escribir_tab(nombre: str, df: pd.DataFrame, snapshot: pd.DataFrame | None = None) -> int:
    """Reemplaza el contenido de la pestaña (los encabezados quedan). Devuelve la cantidad de filas.

    Si se pasa `snapshot` y el Sheet ya no coincide con él, no escribe (alguien lo cambió).
    """
    columnas = TABS[nombre]
    if nombre in columnas_pendientes():
        raise RuntimeError(f"La pestaña {nombre} todavía no tiene las columnas {columnas_pendientes()[nombre]}. "
                           "Agregalas primero (pantalla de Planificación).")
    actual = _leer_directo(nombre)
    if snapshot is not None and not _iguales(actual, snapshot, columnas):
        raise ConflictoError(
            f"La pestaña {nombre} cambió en el Sheet después de que abriste esta pantalla. "
            "Apretá «Actualizar datos» y volvé a cargar tus cambios."
        )
    _respaldar(nombre, actual)
    valores = [columnas] + _a_valores(nombre, df)
    ws = _libro().worksheet(nombre)
    ws.clear()
    ws.update(values=valores, range_name="A1", raw=True)
    leer_tab.clear()
    if not _iguales(_leer_directo(nombre), df, columnas):
        raise RuntimeError(f"Se escribió {nombre}, pero al releerla no coincide. Revisá el Sheet.")
    return len(valores) - 1


def agregar_filas(nombre: str, filas: list[dict]) -> int:
    """Agrega filas al final de la pestaña (para registros como Envios). No toca lo que ya había."""
    if not filas:
        return 0
    columnas = TABS[nombre]
    if nombre in columnas_pendientes():
        raise RuntimeError(f"La pestaña {nombre} todavía no tiene las columnas {columnas_pendientes()[nombre]}.")
    valores = _a_valores(nombre, pd.DataFrame(filas, columns=columnas))
    _libro().worksheet(nombre).append_rows(valores, value_input_option="RAW")
    leer_tab.clear()
    return len(valores)


@st.cache_data(ttl=60, show_spinner=False)
def columnas_pendientes() -> dict[str, list[str]]:
    """{pestaña: columnas nuevas del esquema que el Sheet todavía no tiene}. Una sola llamada de lectura."""
    nombres = list(COLUMNAS_NUEVAS)
    if not nombres:
        return {}
    respuesta = _libro().values_batch_get([f"'{n}'!1:1" for n in nombres])
    faltan = {}
    for nombre, rango in zip(nombres, respuesta["valueRanges"]):
        fila1 = (rango.get("values") or [[]])[0]
        f = [c for c in COLUMNAS_NUEVAS[nombre] if c not in fila1]
        if f:
            faltan[nombre] = f
    return faltan


def agregar_columnas_nuevas(nombre: str) -> None:
    """Escribe solo la fila de encabezados completa (agrega las columnas nuevas al final). No toca los datos."""
    columnas = TABS[nombre]
    ws = _libro().worksheet(nombre)
    fila1 = ws.row_values(1)
    if fila1 and not _encabezado_aceptado(nombre, fila1):
        raise RuntimeError(f"El encabezado de {nombre} no es el esperado; no lo toco: {fila1}")
    if ws.col_count < len(columnas):
        ws.add_cols(len(columnas) - ws.col_count)
    ws.update(values=[columnas], range_name="A1", raw=True)
    columnas_pendientes.clear()
    leer_tab.clear()


def _leer_formulario(nombre: str) -> pd.DataFrame | None:
    """Pestaña de respuestas de un Google Form, con sus columnas tal cual. None si todavía no existe."""
    try:
        valores = _libro().worksheet(nombre).get_all_values()
    except gspread.WorksheetNotFound:
        return None
    if not valores:
        return pd.DataFrame()
    cab = valores[0]
    filas = [(f + [""] * len(cab))[:len(cab)] for f in valores[1:]]
    return pd.DataFrame(filas, columns=cab)


@st.cache_data(ttl=60, show_spinner=False)
def leer_devoluciones() -> pd.DataFrame | None:
    """Respuestas del formulario diario (pestaña Devoluciones, la crea Google Forms). None si todavía no existe.
    Las columnas son las del formulario: se interpretan en cumplimiento.normalizar_devoluciones."""
    from esquema import TAB_DEVOLUCIONES
    return _leer_formulario(TAB_DEVOLUCIONES)


@st.cache_data(ttl=60, show_spinner=False)
def leer_diagnostico() -> pd.DataFrame | None:
    """Fichas de observación del Diagnóstico (M4, pestaña Diagnostico, la crea Google Forms). None si no existe.
    Las columnas se interpretan en diagnostico_nivel.resumir."""
    from esquema import TAB_DIAGNOSTICO
    return _leer_formulario(TAB_DIAGNOSTICO)


def zona_horaria_del_sheet() -> str:
    """Zona horaria configurada en el Sheet (la que usa Forms para la marca de tiempo; verificar con una prueba)."""
    return _libro().timezone


# ------------------------------------------------------------------ chequeos
def verificar_esquema() -> list[str]:
    """Compara pestañas y encabezados del Sheet con esquema.py. Devuelve la lista de problemas."""
    libro = _libro()
    titulos = [ws.title for ws in libro.worksheets()]
    problemas = [f"Falta la pestaña {n}" for n in TABS if n not in titulos]
    presentes = [n for n in TABS if n in titulos]
    if presentes:  # una sola llamada para todos los encabezados (cuota de lecturas)
        respuesta = libro.values_batch_get([f"'{n}'!1:1" for n in presentes])
        for nombre, rango in zip(presentes, respuesta["valueRanges"]):
            fila1 = (rango.get("values") or [[]])[0]
            if fila1[:len(TABS[nombre])] == TABS[nombre]:
                continue
            if _encabezado_aceptado(nombre, fila1):
                faltan = [c for c in COLUMNAS_NUEVAS[nombre] if c not in fila1]
                problemas.append(f"{nombre}: faltan las columnas nuevas {faltan} (se agregan desde Planificación "
                                 "cuando Nico lo autorice; mientras tanto la pestaña se lee pero no se escribe)")
            else:
                problemas.append(f"{nombre}: encabezados distintos. Esperados {TABS[nombre]}, hay {fila1}")
    return problemas
