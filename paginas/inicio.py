"""Inicio: cuenta regresiva, hitos y estado del relevamiento."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import sheets_manager as sm
from config import FECHA_INICIO_DEFECTO, HITOS, ZONA_NICO
from esquema import TABS

hoy = datetime.now(ZoneInfo(ZONA_NICO)).date()

st.title("AFA India")
st.caption("Seguimiento de las academias y los entrenadores de AFA Internacional en India.")

try:
    config = sm.leer_tab("Config")
except Exception as e:  # noqa: BLE001
    st.error(f"No pude abrir el Sheet: {e}")
    st.stop()

valores = dict(zip(config["Clave"], config["Valor"]))
try:
    fecha_inicio = date.fromisoformat(valores.get("fecha_inicio", ""))
except ValueError:
    fecha_inicio = FECHA_INICIO_DEFECTO

dias = (fecha_inicio - hoy).days
acad = sm.leer_tab("Academias")
cats = sm.leer_tab("Categorias")
ents = sm.leer_tab("Entrenadores")

c1, c2, c3, c4 = st.columns(4)
if dias > 0:
    c1.metric("Hasta el inicio", f"{dias} días")
elif dias == 0:
    c1.metric("Inicio", "Hoy")
else:
    c1.metric("Desde el inicio", f"{-dias} días")
c2.metric("Academias", len(acad))
c3.metric("Categorías", len(cats))
c4.metric("Entrenadores", len(ents))
st.caption(f"La academia empieza el {fecha_inicio.strftime('%d/%m/%Y')}.")

if acad.empty and cats.empty and ents.empty:
    st.info("Todavía no se cargó el relevamiento. Cuando el director mande los datos, se cargan en la pantalla "
            "**Relevamiento**.")

st.subheader("Hitos")
for fecha, hito, detalle in HITOS:
    if fecha < hoy:
        cuando = "fecha pasada"
    elif fecha == hoy:
        cuando = "hoy"
    else:
        cuando = f"en {(fecha - hoy).days} días"
    st.markdown(f"- **{fecha.strftime('%d/%m')}** · {hito} ({cuando}). {detalle}")

st.link_button("Abrir el Sheet", f"https://docs.google.com/spreadsheets/d/{sm.sheet_id()}/edit")

if st.checkbox("Ver el contenido del Sheet por pestaña"):
    resumen = [{"Pestaña": nombre, "Filas": len(sm.leer_tab(nombre))} for nombre in TABS]
    st.dataframe(pd.DataFrame(resumen), hide_index=True, width="stretch")
    st.caption("La pestaña de devoluciones se suma cuando se vincule el formulario.")
