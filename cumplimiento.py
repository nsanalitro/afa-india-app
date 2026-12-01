"""M2: devoluciones del formulario → cumplimiento diario y alertas (sin Streamlit; testeable sin el Sheet).

Regla (hoja de ruta): CUMPLE quien responde hasta las 23:59 del día del entrenamiento, hora de la academia.
La marca de tiempo de Forms se escribe en la zona horaria del Sheet: se interpreta en esa zona y se pasa a la de
la academia. Hay que confirmarlo con una respuesta de prueba cuando exista el formulario (riesgo abierto).
"""
import re
import unicodedata
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from esquema import (ALERTA_CORREO_NUEVO, ALERTA_NO_REGISTRADO, ALERTA_SIN_RESPUESTAS, ALERTA_SIN_SESION, CUMPLIO,
                     FORM_COLUMNAS, FORM_MARCA_TITULOS, FORM_TAREAS, NO_RESPONDIO, TABS, TARDE, valor_en)

PENDIENTE = "Pendiente (el día no terminó)"
FORMATOS = ["%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y", "%Y-%m-%d"]
FORMATOS_MES_PRIMERO = ["%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"]


def _sin_acentos(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).lower().split())


def _fecha_hora(texto, dia_primero=True):
    for f in (FORMATOS if dia_primero else FORMATOS_MES_PRIMERO):
        try:
            return datetime.strptime(str(texto).strip(), f)
        except ValueError:
            continue
    return None


def normalizar_devoluciones(df: pd.DataFrame, zona_sheet: str, zona_por_academia: dict[str, str],
                            zona_defecto: str = "Asia/Kolkata", dia_primero: bool = True) -> tuple[pd.DataFrame, list[str]]:
    """Respuestas crudas del Form → columnas estándar. Devuelve (df, avisos).
    Columnas: marca_local, fecha_sesion, academia, categoria, nombre, correo, objetivo_T1…, comprension_T1…,
    diagrama_T1…, obstaculo, funciono, cambiaria."""
    avisos = []
    if df is None or df.empty:
        return pd.DataFrame(), avisos
    cols = {}
    for clave, titulo in FORM_COLUMNAS.items():
        if clave in ("objetivo", "comprension", "diagrama"):
            for t in FORM_TAREAS:
                c = next((x for x in df.columns if x.strip().startswith(titulo) and f"[{t}]" in x), None)
                cols[f"{clave}_{t}"] = c
        elif clave == "marca":
            cols[clave] = next((x for x in df.columns if x.strip() in FORM_MARCA_TITULOS), None)
        else:
            cols[clave] = next((x for x in df.columns if x.strip() == titulo), None)
    faltan = [k for k, v in cols.items() if v is None and not k.startswith(("obstaculo", "funciono", "cambiaria"))]
    if faltan:
        avisos.append(f"El formulario no tiene estas preguntas (revisar FORM_COLUMNAS en esquema.py): {faltan}")
    filas = []
    for i, r in df.iterrows():
        marca = _fecha_hora(r[cols["marca"]], dia_primero) if cols.get("marca") else None
        fecha = _fecha_hora(r[cols["fecha_sesion"]], dia_primero) if cols.get("fecha_sesion") else None
        academia = r[cols["academia"]].strip() if cols.get("academia") else ""
        if marca is None or fecha is None:
            avisos.append(f"Fila {i + 2}: no entiendo la marca de tiempo o la fecha de la sesión")
            continue
        zona = zona_por_academia.get(academia) or zona_defecto
        local = marca.replace(tzinfo=ZoneInfo(zona_sheet)).astimezone(ZoneInfo(zona))
        fila = {"marca_local": local, "fecha_sesion": fecha.date(), "academia": academia}
        for k, c in cols.items():
            if k not in ("marca", "fecha_sesion", "academia"):
                fila[k] = str(r[c]).strip() if c else ""
                if k.startswith(("objetivo_", "comprension_", "diagrama_")):
                    fila[k] = valor_en(fila[k])  # opciones bilingües: se guarda la parte en inglés
        fila["correo"] = fila.get("correo", "").lower()
        filas.append(fila)
    return pd.DataFrame(filas), avisos


def estado_respuesta(marca_local: datetime, fecha_sesion: date) -> str:
    return CUMPLIO if marca_local.date() <= fecha_sesion else TARDE


def _esperados(entrenadores: pd.DataFrame, academia: str, categoria: str) -> pd.DataFrame:
    if entrenadores.empty:
        return entrenadores
    cat = _sin_acentos(categoria)
    m = (entrenadores["Academia"] == academia) & (entrenadores["Estado"] != "Baja") & entrenadores["Categorias"].map(
        lambda s: cat in [_sin_acentos(x) for x in re.split(r"[,;/]", s or "")])
    return entrenadores[m]


def _es_de(dev: pd.Series, ent: pd.Series) -> bool:
    correos = {ent["Correo_Actual"].lower()} | {c.strip().lower() for c in (ent["Correos_Anteriores"] or "").split(",") if c.strip()}
    return dev["correo"] in correos or _sin_acentos(dev.get("nombre")) == _sin_acentos(ent["Nombre"])


def _objetivos(dev: pd.Series) -> str:
    return " · ".join(f"{t}: {dev.get(f'objetivo_{t}', '')}" for t in FORM_TAREAS if dev.get(f"objetivo_{t}"))


def cumplimiento_del_dia(fecha: date, calendario: pd.DataFrame, entrenadores: pd.DataFrame, devs: pd.DataFrame,
                         categorias: pd.DataFrame, ahora_por_academia: dict[str, datetime]) -> tuple[pd.DataFrame, list[str]]:
    """Filas de Cumplimiento_Diario para un día. Si una categoría no tiene entrenadores registrados, se informa
    cuántas respuestas hubo contra los esperados del relevamiento (no se puede decir quién falta)."""
    filas, notas = [], []
    sesiones = calendario[(calendario["Fecha"] == fecha.isoformat()) & (calendario["Estado"] != "Suspendida")]
    for _, s in sesiones.iterrows():
        resp = devs[(devs["fecha_sesion"] == fecha) & (devs["academia"] == s["Academia"])
                    & (devs["categoria"].map(_sin_acentos) == _sin_acentos(s["Categoria"]))] if not devs.empty else devs
        ahora = ahora_por_academia.get(s["Academia"])
        terminado = ahora is None or ahora.date() > fecha
        esperados = _esperados(entrenadores, s["Academia"], s["Categoria"])
        if esperados.empty:
            fila_cat = categorias[(categorias["Academia"] == s["Academia"]) & (categorias["Categoria"] == s["Categoria"])]
            n_esp = fila_cat["Entrenadores_Esperados"].iloc[0] if not fila_cat.empty else ""
            notas.append(f"{s['Academia']} · {s['Categoria']}: sin entrenadores registrados; {len(resp)} respuesta(s) "
                         f"de {n_esp or '?'} esperados")
            continue
        for _, e in esperados.iterrows():
            propias = resp[resp.apply(lambda d: _es_de(d, e), axis=1)] if not resp.empty else resp
            if propias.empty:
                estado, hora, obj = (NO_RESPONDIO if terminado else PENDIENTE), "", ""
            else:
                d = propias.sort_values("marca_local").iloc[0]
                estado, hora, obj = estado_respuesta(d["marca_local"], fecha), d["marca_local"].strftime("%Y-%m-%d %H:%M"), _objetivos(d)
            filas.append({"Fecha": fecha.isoformat(), "Academia": s["Academia"], "Categoria": s["Categoria"],
                          "Entrenador": e["Nombre"], "Estado": estado, "Hora_Respuesta": hora, "Objetivos": obj})
    return pd.DataFrame(filas, columns=TABS["Cumplimiento_Diario"]), notas


def alertas(devs: pd.DataFrame, entrenadores: pd.DataFrame, calendario: pd.DataFrame, hoy: date) -> pd.DataFrame:
    """Alertas de la hoja de ruta (estado Abierta). Las que ya están en la pestaña Alertas se filtran en la pantalla."""
    out = []

    def add(tipo, quien, detalle):
        out.append({"Fecha": hoy.isoformat(), "Tipo": tipo, "Entrenador": quien, "Detalle": detalle, "Estado": "Abierta"})

    sesiones = set(map(tuple, calendario[["Fecha", "Academia", "Categoria"]].values)) if not calendario.empty else set()
    sesiones_norm = {(f, a, _sin_acentos(c)) for f, a, c in sesiones}
    for _, d in (devs.iterrows() if not devs.empty else []):
        if (d["fecha_sesion"].isoformat(), d["academia"], _sin_acentos(d["categoria"])) not in sesiones_norm:
            add(ALERTA_SIN_SESION, d.get("nombre", ""), f"{d['fecha_sesion']} · {d['academia']} · {d['categoria']} · {d['correo']}")
        por_correo = entrenadores[entrenadores["Correo_Actual"].str.lower() == d["correo"]] if not entrenadores.empty else entrenadores
        if not por_correo.empty:
            continue
        por_nombre = entrenadores[entrenadores["Nombre"].map(_sin_acentos) == _sin_acentos(d.get("nombre"))] if not entrenadores.empty else entrenadores
        if not por_nombre.empty:
            e = por_nombre.iloc[0]
            anteriores = {c.strip().lower() for c in (e["Correos_Anteriores"] or "").split(",")}
            if d["correo"] not in anteriores:
                add(ALERTA_CORREO_NUEVO, e["Nombre"], f"antes {e['Correo_Actual']}, ahora {d['correo']}")
        else:
            add(ALERTA_NO_REGISTRADO, d.get("nombre", ""), f"{d['correo']} · {d['academia']} · {d['categoria']}")
    if not entrenadores.empty and not calendario.empty:
        pasadas = calendario[calendario["Fecha"] < hoy.isoformat()]
        for _, e in entrenadores[entrenadores["Estado"].isin(["Esperado", "Activo"])].iterrows():
            cats = [_sin_acentos(x) for x in re.split(r"[,;/]", e["Categorias"] or "") if x.strip()]
            tuvo = pasadas[(pasadas["Academia"] == e["Academia"]) & pasadas["Categoria"].map(_sin_acentos).isin(cats)]
            respondio = (not devs.empty) and devs.apply(lambda d: _es_de(d, e), axis=1).any()
            if len(tuvo) and not respondio:
                add(ALERTA_SIN_RESPUESTAS, e["Nombre"], f"{len(tuvo)} sesión(es) sin ninguna respuesta")
    df = pd.DataFrame(out, columns=TABS["Alertas"])
    return df.drop_duplicates(subset=["Tipo", "Entrenador", "Detalle"]).reset_index(drop=True)


def dia_anterior(ahora: datetime) -> date:
    return (ahora - timedelta(days=1)).date()
