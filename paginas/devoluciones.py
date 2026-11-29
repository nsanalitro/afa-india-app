"""M2: calendario de sesiones, devoluciones del formulario, cumplimiento diario y alertas."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import calendario as cal
import cumplimiento as cu
import sheets_manager as sm
from config import FECHA_INICIO_DEFECTO, ZONA_HORARIA_DEFECTO
from esquema import FORM_COLUMNAS, FORM_TAREAS, TABS

st.title("Devoluciones y cumplimiento")
st.caption("Cumple quien responde el formulario hasta las 23:59 del día del entrenamiento, hora de la academia. "
           "Solo se controla a los entrenadores.")

mensaje = st.session_state.pop("_msg_cump", None)
if mensaje:
    st.success(mensaje)


def _leer(nombre: str) -> pd.DataFrame:
    try:
        return sm.leer_tab(nombre)
    except Exception as e:  # noqa: BLE001
        st.error(f"No pude leer {nombre}: {e}")
        return pd.DataFrame(columns=TABS[nombre])


config = _leer("Config")
valores = dict(zip(config["Clave"], config["Valor"]))
try:
    fecha_inicio = date.fromisoformat(valores.get("fecha_inicio", ""))
except ValueError:
    fecha_inicio = FECHA_INICIO_DEFECTO
academias, categorias, entrenadores = _leer("Academias"), _leer("Categorias"), _leer("Entrenadores")
calendario_df, registro, alertas_df = _leer("Calendario"), _leer("Cumplimiento_Diario"), _leer("Alertas")
zonas = {a: (z or ZONA_HORARIA_DEFECTO) for a, z in zip(academias["Academia"], academias["Zona_Horaria"])}

t_cal, t_dia, t_alertas = st.tabs(["1 · Calendario", "2 · Cumplimiento del día", "3 · Alertas"])

# ------------------------------------------------------------------ 1 · calendario
with t_cal:
    if calendario_df.empty:
        st.info("El calendario está vacío. Se genera con los días de entrenamiento de cada categoría (relevamiento) "
                f"a partir del inicio ({fecha_inicio.strftime('%d/%m/%Y')}).")
    else:
        st.dataframe(calendario_df, hide_index=True, width="stretch")
    c1, c2, c3 = st.columns(3)
    fase = c1.text_input("Fase", "Diagnóstico")
    semanas = c2.number_input("Semanas", 1, 12, 1)
    desde = c3.number_input("Desde la semana", 1, 52, 1)
    nuevas, avisos = cal.generar(categorias, fecha_inicio, int(semanas), fase, int(desde)) if not categorias.empty else (pd.DataFrame(), [])
    for a in avisos:
        st.warning(a)
    if categorias.empty:
        st.caption("Sin categorías todavía: falta el relevamiento.")
    elif not nuevas.empty:
        st.markdown(f"**Vista previa:** {len(nuevas)} sesiones")
        st.dataframe(nuevas, hide_index=True, width="stretch")
        if st.button("Agregar al calendario"):
            try:
                existentes = set(map(tuple, calendario_df[["Fecha", "Academia", "Categoria"]].values))
                faltan = nuevas[~nuevas[["Fecha", "Academia", "Categoria"]].apply(tuple, axis=1).isin(existentes)]
                n = sm.agregar_filas("Calendario", faltan.to_dict("records"))
                st.session_state["_msg_cump"] = f"Calendario: {n} sesiones agregadas (las repetidas no se duplican)."
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo guardar: {e}")

# ------------------------------------------------------------------ devoluciones
try:
    crudas = sm.leer_devoluciones()
except Exception as e:  # noqa: BLE001
    crudas = None
    st.error(f"No pude leer las devoluciones: {e}")

if crudas is None:
    with t_dia:
        st.info("El formulario todavía no está vinculado al Sheet (no existe la pestaña «Devoluciones»). Cuando se "
                "cree, sus preguntas tienen que llamarse así (o se corrige FORM_COLUMNAS en esquema.py):")
        filas = []
        for clave, titulo in FORM_COLUMNAS.items():
            if clave in ("objetivo", "comprension", "diagrama"):
                filas += [{"Pregunta": f"{titulo} [{t}]", "Tipo": "Grilla (una fila por tarea)"} for t in FORM_TAREAS]
            else:
                filas.append({"Pregunta": titulo, "Tipo": "Marca de Forms" if clave == "marca" else ""})
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
    with t_alertas:
        st.info("Las alertas aparecen cuando haya respuestas del formulario.")
    st.stop()

try:
    zona_sheet = sm.zona_horaria_del_sheet()
except Exception:  # noqa: BLE001
    zona_sheet = ZONA_HORARIA_DEFECTO
devs, avisos = cu.normalizar_devoluciones(crudas, zona_sheet, zonas)
for a in avisos:
    st.warning(a)
st.caption(f"Marca de tiempo del formulario interpretada en la zona del Sheet ({zona_sheet}); verificar con una "
           "respuesta de prueba.")
ahora = {a: datetime.now(ZoneInfo(z)) for a, z in zonas.items()}

with t_dia:
    defecto = cu.dia_anterior(datetime.now(ZoneInfo(ZONA_HORARIA_DEFECTO)))
    fecha = st.date_input("Día", defecto, format="DD/MM/YYYY")
    tabla, notas = cu.cumplimiento_del_dia(fecha, calendario_df, entrenadores, devs, categorias, ahora)
    for n in notas:
        st.info(n)
    if tabla.empty:
        st.write("No hay sesiones esperadas ese día (o no hay entrenadores registrados).")
    else:
        st.dataframe(tabla, hide_index=True, width="stretch")
        ya = registro[registro["Fecha"] == fecha.isoformat()]
        if not ya.empty:
            st.caption(f"El registro de este día ya está guardado ({len(ya)} filas): no se reescribe.")
        elif st.button("Guardar el registro del día"):
            try:
                n = sm.agregar_filas("Cumplimiento_Diario", tabla.to_dict("records"))
                st.session_state["_msg_cump"] = f"Registro del {fecha.strftime('%d/%m')} guardado ({n} filas)."
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo guardar: {e}")

with t_alertas:
    hoy = datetime.now(ZoneInfo(ZONA_HORARIA_DEFECTO)).date()
    nuevas = cu.alertas(devs, entrenadores, calendario_df, hoy)
    if not alertas_df.empty:
        previas = set(map(tuple, alertas_df[["Tipo", "Entrenador", "Detalle"]].values))
        nuevas = nuevas[~nuevas[["Tipo", "Entrenador", "Detalle"]].apply(tuple, axis=1).isin(previas)]
    if nuevas.empty:
        st.write("No hay alertas nuevas.")
    else:
        st.dataframe(nuevas, hide_index=True, width="stretch")
        if st.button("Guardar alertas nuevas"):
            try:
                n = sm.agregar_filas("Alertas", nuevas.to_dict("records"))
                st.session_state["_msg_cump"] = f"{n} alertas guardadas."
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo guardar: {e}")
    if not alertas_df.empty:
        st.markdown("**Alertas guardadas**")
        st.dataframe(alertas_df, hide_index=True, width="stretch")
