"""M4: nivel por grupo al cierre del Diagnóstico (ficha de observación de los entrenadores)."""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import cumplimiento as cu
import diagnostico_nivel as dn
import sheets_manager as sm
from config import FECHA_INICIO_DEFECTO, ZONA_HORARIA_DEFECTO
from esquema import TABS

st.title("Diagnóstico · nivel por grupo")
st.caption("Cada entrenador completa la ficha de observación una vez por categoría, al cerrar la semana 1. "
           "La app promedia los bloques y sugiere un nivel; la decisión es de Nico.")

ficha = dn.cargar_ficha()
bloques = {b["id"]: b["es"] for b in ficha["bloques"]}
cortos = {"B1": "B1 · Control y pase", "B2": "B2 · 1v1", "B3": "B3 · Espacio"}
link = ficha.get("formulario", {}).get("link", "")
umbrales = ficha["regla_nivel"]["umbrales"]


def _regla():
    with st.expander("Cómo se calcula el nivel"):
        st.markdown(
            f"Cada marca vale **Rarely 0 · Sometimes 1 · Often 2**. Por cada ficha se saca el promedio de cada bloque "
            f"y, si la categoría tiene varias fichas, se promedian.\n\n"
            f"- **B1** {bloques['B1']} · **B2** {bloques['B2']} · **B3** {bloques['B3']}\n"
            f"- **Inicial**: B1 < {umbrales['inicial_si_B1_menor_que']:g}\n"
            f"- **Buen dominio**: B1 ≥ {umbrales['buen_dominio_minimos']['B1']:g}, "
            f"B2 ≥ {umbrales['buen_dominio_minimos']['B2']:g} y B3 ≥ {umbrales['buen_dominio_minimos']['B3']:g}\n"
            f"- **Intermedio**: el resto\n\n"
            "**Segunda señal**: en el formulario diario de la semana, si más de la mitad de las respuestas de T1 "
            "dicen «Not achieved», conviene bajar un nivel o revisarlo con el entrenador.")
        for n in ficha["regla_nivel"]["niveles"]:
            st.markdown(f"- **{dn.NOMBRES_NIVEL[n['nivel']]}**: {n['plan']}")


try:
    crudas = sm.leer_diagnostico()
except Exception as e:  # noqa: BLE001
    st.error(f"No pude leer la pestaña Diagnostico: {e}")
    st.stop()

if crudas is None:
    st.info("Todavía no existe la pestaña Diagnostico: se crea al vincular el formulario de observación con el Sheet.")
    _regla()
    st.stop()
if crudas.empty:
    st.info("Todavía no hay fichas de observación. Se completan al cerrar la semana 1 del Diagnóstico"
            + (f" con el formulario {link}" if link else "") + ".")
    _regla()
    st.stop()

resumen, detalle, avisos = dn.resumir(crudas, ficha)
for a in avisos:
    st.warning(a)

# Segunda señal: formulario diario de la semana 1 (desde la fecha de inicio)
try:
    config = sm.leer_tab("Config")
    valores = dict(zip(config["Clave"], config["Valor"]))
    inicio = date.fromisoformat(valores.get("fecha_inicio", ""))
except Exception:  # noqa: BLE001
    inicio = FECHA_INICIO_DEFECTO
senal = pd.DataFrame(columns=["Academia", "Categoria", "Respuestas_T1", "T1_not_achieved_pct", "Revisar"])
try:
    diarias = sm.leer_devoluciones()
    if diarias is not None and not diarias.empty:
        try:
            academias = sm.leer_tab("Academias")
        except Exception:  # noqa: BLE001
            academias = pd.DataFrame(columns=TABS["Academias"])
        zonas = {a: (z or ZONA_HORARIA_DEFECTO) for a, z in zip(academias["Academia"], academias["Zona_Horaria"])}
        devs, _ = cu.normalizar_devoluciones(diarias, sm.zona_horaria_del_sheet(), zonas)
        senal = dn.segunda_senal(devs, inicio, inicio + timedelta(days=6))
except Exception as e:  # noqa: BLE001
    st.caption(f"No pude calcular la segunda señal (formulario diario): {e}")

tabla = resumen.merge(senal, on=["Academia", "Categoria"], how="left")
tabla["Nivel_sugerido"] = tabla["Nivel_sugerido"].map(lambda n: dn.NOMBRES_NIVEL.get(n, "Sin datos"))
tabla["Segunda señal"] = tabla.apply(
    lambda r: "" if pd.isna(r.get("T1_not_achieved_pct"))
    else f"T1 Not achieved {int(r['T1_not_achieved_pct'])} % de {int(r['Respuestas_T1'])}"
         + (" · revisar" if r["Revisar"] else ""), axis=1)

c1, c2, c3 = st.columns(3)
c1.metric("Categorías con ficha", len(tabla))
c2.metric("Fichas", int(tabla["Fichas"].sum()))
c3.metric("Para revisar (segunda señal)", int(tabla["Revisar"].fillna(False).astype(bool).sum()))

st.dataframe(
    tabla[["Academia", "Categoria", "Fichas", "Entrenadores", "B1", "B2", "B3", "Nivel_sugerido", "Segunda señal"]],
    hide_index=True, width="stretch",
    column_config={
        "Categoria": "Categoría",
        "B1": st.column_config.NumberColumn("B1 · Control y pase", format="%.2f"),
        "B2": st.column_config.NumberColumn("B2 · 1v1", format="%.2f"),
        "B3": st.column_config.NumberColumn("B3 · Espacio", format="%.2f"),
        "Nivel_sugerido": "Nivel sugerido",
    })

st.subheader("Detalle por categoría")
for (aca, cat), d in detalle.items():
    with st.expander(f"{aca} · {cat}"):
        items = d["items"].copy()
        items["Bloque"] = items["Bloque"].map(cortos)
        st.dataframe(items, hide_index=True, width="stretch",
                     column_config={"Bloque": st.column_config.TextColumn(width="small"),
                                    "Promedio": st.column_config.ProgressColumn(
                                        "Promedio (0-2)", min_value=0, max_value=2, format="%.2f", width="small")})
        ab = d["abiertas"].rename(columns={"nombre": "Entrenador", "sesiones": "Sesiones", "jugadores": "Jugadores",
                                           "cuesta_mas": "Lo que más le cuesta", "otro": "Otros comentarios"})
        st.dataframe(ab, hide_index=True, width="stretch")

_regla()
