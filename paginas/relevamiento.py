"""Relevamiento de datos: academias, categorías y entrenadores esperados."""
import re

import pandas as pd
import streamlit as st

import sheets_manager as sm
from config import ZONA_HORARIA_DEFECTO
from esquema import ESTADOS_ENTRENADOR, TABS

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ENTRENADORES_VISIBLES = ["ID", "Nombre", "Academia", "Categorias", "Correo_Actual", "Estado"]

st.title("Relevamiento de datos")
st.caption("Lo que manda el director deportivo (fecha límite: 27/11). Se guarda directo en el Sheet. "
           "No se cargan datos de jugadores: solo cantidades.")

mensaje = st.session_state.pop("_mensaje", None)
if mensaje:
    st.success(mensaje)


# ------------------------------------------------------------------ utilidades de la pantalla
def _clave_editor(nombre: str) -> str:
    return f"ed_{nombre}_{st.session_state.get('ver_' + nombre, 0)}"


def _snapshot(nombre: str, df: pd.DataFrame) -> None:
    st.session_state.setdefault("snap_" + nombre, df.copy())


def _guardar(nombre: str, final: pd.DataFrame) -> None:
    try:
        filas = sm.escribir_tab(nombre, final, snapshot=st.session_state.get("snap_" + nombre))
    except sm.ConflictoError as e:
        st.error(str(e))
        return
    except Exception as e:  # noqa: BLE001
        st.error(f"No se pudo guardar: {e}")
        return
    st.session_state["ver_" + nombre] = st.session_state.get("ver_" + nombre, 0) + 1
    st.session_state["snap_" + nombre] = sm.leer_tab(nombre).copy()
    st.session_state["_mensaje"] = f"{nombre}: guardado ({filas} filas). Se verificó volviendo a leer el Sheet."
    st.rerun()


def _mostrar_errores(errores: list[str]) -> bool:
    for e in errores:
        st.error(e)
    return bool(errores)


def _duplicados(df: pd.DataFrame, columnas: list[str]) -> list[tuple]:
    claves = df[columnas].apply(lambda fila: tuple(v.lower() for v in fila), axis=1)
    return sorted({k for k in claves if (claves == k).sum() > 1})


def _entero(v: str) -> bool:
    return v == "" or re.fullmatch(r"\d+", v) is not None


# ------------------------------------------------------------------ validaciones
def _validar_academias(df: pd.DataFrame) -> list[str]:
    errores = []
    if (df["Academia"] == "").any():
        errores.append("Hay filas de academias sin nombre.")
    for (nombre,) in _duplicados(df[df["Academia"] != ""], ["Academia"]):
        errores.append(f"La academia «{nombre}» está repetida.")
    for _, f in df.iterrows():
        if f["Director_Email"] and not EMAIL.match(f["Director_Email"]):
            errores.append(f"El correo del director de «{f['Academia']}» no parece válido: {f['Director_Email']}")
    return errores


def _validar_categorias(df: pd.DataFrame, academias: list[str]) -> list[str]:
    errores = []
    for i, f in df.iterrows():
        fila = f"Fila {i + 1}"
        if f["Academia"] not in academias:
            errores.append(f"{fila}: la academia «{f['Academia']}» no está cargada.")
        if f["Categoria"] == "":
            errores.append(f"{fila}: falta el nombre de la categoría.")
        for col in ("Jugadores", "Duracion_Sesion_Min"):
            if not _entero(f[col]):
                errores.append(f"{fila}: {col} tiene que ser un número entero (hay «{f[col]}»).")
    for acad, cat in _duplicados(df[df["Categoria"] != ""], ["Academia", "Categoria"]):
        errores.append(f"La categoría «{cat}» está repetida en «{acad}».")
    return errores


def _validar_entrenadores(df: pd.DataFrame, academias: list[str]) -> list[str]:
    errores = []
    for i, f in df.iterrows():
        fila = f"Fila {i + 1}"
        if f["Nombre"] == "":
            errores.append(f"{fila}: falta el nombre del entrenador.")
        if f["Academia"] not in academias:
            errores.append(f"{fila}: la academia «{f['Academia']}» no está cargada.")
        if f["Correo_Actual"] and not EMAIL.match(f["Correo_Actual"]):
            errores.append(f"{fila}: el correo no parece válido ({f['Correo_Actual']}).")
        if f["Estado"] not in ESTADOS_ENTRENADOR:
            errores.append(f"{fila}: el estado «{f['Estado']}» no existe.")
    for nombre, acad in _duplicados(df[df["Nombre"] != ""], ["Nombre", "Academia"]):
        errores.append(f"«{nombre}» está repetido en «{acad}».")
    return errores


def _categorias_desconocidas(df: pd.DataFrame, categorias: pd.DataFrame) -> list[str]:
    validas = {(a.lower(), c.lower()) for a, c in zip(categorias["Academia"], categorias["Categoria"])}
    avisos = []
    for _, f in df.iterrows():
        for cat in re.split(r"[;,]", f["Categorias"]):
            cat = cat.strip()
            if cat and (f["Academia"].lower(), cat.lower()) not in validas:
                avisos.append(f"{f['Nombre']}: la categoría «{cat}» no figura en «{f['Academia']}».")
    return avisos


def _fusionar_entrenadores(original: pd.DataFrame, editado: pd.DataFrame) -> pd.DataFrame:
    """Combina lo editado (columnas visibles) con las columnas ocultas de cada entrenador, por ID."""
    columnas = TABS["Entrenadores"]
    previos = {r["ID"]: r for _, r in original.iterrows()}
    numeros = [int(m.group(1)) for i in original["ID"] if (m := re.fullmatch(r"E(\d+)", i))]
    siguiente = max(numeros, default=0) + 1
    filas = []
    for _, f in sm.normalizar(editado, ENTRENADORES_VISIBLES).iterrows():
        fila = {c: "" for c in columnas}
        if f["ID"] in previos:
            fila.update(previos[f["ID"]].to_dict())
        else:
            fila["ID"] = f"E{siguiente:03d}"
            siguiente += 1
        for c in ENTRENADORES_VISIBLES[1:]:
            fila[c] = f[c]
        fila["Estado"] = fila["Estado"] or "Esperado"
        filas.append(fila)
    return pd.DataFrame(filas, columns=columnas)


# ------------------------------------------------------------------ pantallas
tab_acad, tab_cat, tab_ent = st.tabs(["Academias", "Categorías", "Entrenadores esperados"])

with tab_acad:
    st.write("Una fila por academia, con su director deportivo.")
    df = sm.leer_tab("Academias")
    _snapshot("Academias", df)
    editado = st.data_editor(
        df, num_rows="dynamic", hide_index=True, width="stretch", key=_clave_editor("Academias"),
        column_config={
            "Academia": st.column_config.TextColumn("Academia", required=True),
            "Director_Nombre": st.column_config.TextColumn("Director deportivo"),
            "Director_Email": st.column_config.TextColumn("Correo del director"),
            "Zona_Horaria": st.column_config.TextColumn("Zona horaria", help=f"Por ejemplo {ZONA_HORARIA_DEFECTO}"),
        },
    )
    if st.button("Guardar academias", type="primary", key="guardar_academias"):
        final = sm.normalizar(editado, TABS["Academias"])
        final["Zona_Horaria"] = final["Zona_Horaria"].replace("", ZONA_HORARIA_DEFECTO)
        if not _mostrar_errores(_validar_academias(final)):
            _guardar("Academias", final)

lista_academias = [a for a in sm.leer_tab("Academias")["Academia"] if a]

with tab_cat:
    st.write("Una fila por categoría de cada academia.")
    if not lista_academias:
        st.info("Primero cargá las academias en la pestaña anterior.")
    else:
        df = sm.leer_tab("Categorias")
        _snapshot("Categorias", df)
        vista = df.copy()
        for col in ("Jugadores", "Duracion_Sesion_Min"):
            vista[col] = pd.to_numeric(vista[col], errors="coerce")
        editado = st.data_editor(
            vista, num_rows="dynamic", hide_index=True, width="stretch", key=_clave_editor("Categorias"),
            column_config={
                "Academia": st.column_config.SelectboxColumn("Academia", options=lista_academias, required=True),
                "Categoria": st.column_config.TextColumn("Categoría", required=True),
                "Jugadores": st.column_config.NumberColumn("Jugadores", min_value=0, step=1, format="%d"),
                "Entrenadores_Esperados": st.column_config.TextColumn(
                    "Entrenadores", help="Nombres separados por coma, o la cantidad si todavía no hay nombres."),
                "Dias_Entrenamiento": st.column_config.TextColumn("Días de entrenamiento"),
                "Duracion_Sesion_Min": st.column_config.NumberColumn("Duración (min)", min_value=0, step=5, format="%d"),
                "Materiales": st.column_config.TextColumn("Materiales"),
                "Espacios": st.column_config.TextColumn("Espacios"),
            },
        )
        if st.button("Guardar categorías", type="primary", key="guardar_categorias"):
            final = sm.normalizar(editado, TABS["Categorias"])
            if not _mostrar_errores(_validar_categorias(final, lista_academias)):
                _guardar("Categorias", final)

with tab_ent:
    st.write("Quién entrena cada categoría. El correo no hace falta: se aprende de las respuestas del formulario.")
    if not lista_academias:
        st.info("Primero cargá las academias.")
    else:
        original = sm.leer_tab("Entrenadores")
        _snapshot("Entrenadores", original)
        editado = st.data_editor(
            original[ENTRENADORES_VISIBLES], num_rows="dynamic", hide_index=True, width="stretch",
            key=_clave_editor("Entrenadores"), disabled=["ID"],
            column_config={
                "ID": st.column_config.TextColumn("ID", help="Se asigna solo al guardar."),
                "Nombre": st.column_config.TextColumn("Nombre", required=True),
                "Academia": st.column_config.SelectboxColumn("Academia", options=lista_academias, required=True),
                "Categorias": st.column_config.TextColumn("Categorías", help="Separadas por coma."),
                "Correo_Actual": st.column_config.TextColumn("Correo (opcional)"),
                "Estado": st.column_config.SelectboxColumn("Estado", options=ESTADOS_ENTRENADOR),
            },
        )
        if st.button("Guardar entrenadores", type="primary", key="guardar_entrenadores"):
            final = _fusionar_entrenadores(original, editado)
            if not _mostrar_errores(_validar_entrenadores(final, lista_academias)):
                for aviso in _categorias_desconocidas(final, sm.leer_tab("Categorias")):
                    st.warning(aviso)
                _guardar("Entrenadores", final)
