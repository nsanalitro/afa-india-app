"""M3: seguimiento de la capacitación de los entrenadores (zooms, material, grabación y tarea entre zooms)."""
from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

import capacitacion as ca
import sheets_manager as sm
from config import ZONA_NICO
from esquema import ESTADOS_CAPACITACION

NOMBRE = "Capacitaciones"
hoy = datetime.now(ZoneInfo(ZONA_NICO)).date()

st.title("Capacitación")
st.caption("Temas de los zooms con y sin fecha, su estado, el material, la grabación y la tarea entre zooms. "
           "La capacitación de lanzamiento va del 7 al 12/12 (días exactos a confirmar).")

mensaje = st.session_state.pop("_msg_capa", None)
if mensaje:
    st.success(mensaje)

try:
    original = sm.leer_tab(NOMBRE)
except Exception as e:  # noqa: BLE001
    st.error(f"No pude leer {NOMBRE}: {e}")
    st.stop()
st.session_state.setdefault("snap_" + NOMBRE, original.copy())

# ------------------------------------------------------------------ resumen
r = ca.resumen(original, hoy)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Temas", r["total"])
c2.metric("Hechos", r["hechas"])
c3.metric("Sin fecha", r["sin_fecha"])
c4.metric("Con fecha pasada y sin hacer", r["atrasadas"])
if r["proxima"]:
    p = r["proxima"]
    st.info(f"Próximo zoom: **{p['Tema']}** · {datetime.fromisoformat(p['Fecha']).strftime('%d/%m/%Y')}"
            + (f" · tarea entre zooms: {p['Tarea_Entre_Zooms']}" if p["Tarea_Entre_Zooms"] else ""))

# ------------------------------------------------------------------ editor
base = st.session_state.get("_capa_base")
if base is None:
    base = original
if original.empty and st.session_state.get("_capa_base") is None:
    st.write("Todavía no hay temas cargados.")
    if st.button("Traer el borrador de la capacitación de lanzamiento",
                 help="Carga 4 temas en el editor (qué haremos, cómo lo haremos, qué tendrán que hacer y cómo "
                      "cargar el formulario). No se guarda hasta que aprietes «Guardar capacitación»."):
        st.session_state["_capa_base"] = ca.plantilla_lanzamiento()
        st.session_state["ver_capa"] = st.session_state.get("ver_capa", 0) + 1
        st.rerun()

editado = st.data_editor(
    ca.a_vista(base), num_rows="dynamic", hide_index=True, width="stretch",
    key=f"ed_capa_{st.session_state.get('ver_capa', 0)}",
    column_config={
        "Fecha": st.column_config.DateColumn("Fecha", format="DD/MM/YYYY", help="Opcional: puede quedar sin fecha."),
        "Tema": st.column_config.TextColumn("Tema", required=True),
        "Objetivo": st.column_config.TextColumn("Objetivo", width="large"),
        "Material": st.column_config.LinkColumn("Material (link)", help="Link al material, por ejemplo del Drive."),
        "Grabacion": st.column_config.LinkColumn("Grabación (link)"),
        "Tarea_Entre_Zooms": st.column_config.TextColumn("Tarea entre zooms"),
        "Estado": st.column_config.SelectboxColumn("Estado", options=ESTADOS_CAPACITACION, default="Pendiente"),
    },
)
if st.session_state.get("_capa_base") is not None:
    st.caption("Es un borrador: todavía no está guardado en el Sheet.")

if st.button("Guardar capacitación", type="primary"):
    final = ca.desde_vista(editado)
    errores, avisos = ca.validar(final)
    for e in errores:
        st.error(e)
    if not errores:
        try:
            n = sm.escribir_tab(NOMBRE, final, snapshot=st.session_state.get("snap_" + NOMBRE))
        except sm.ConflictoError as e:
            st.error(str(e))
        except Exception as e:  # noqa: BLE001
            st.error(f"No se pudo guardar: {e}")
        else:
            st.session_state["snap_" + NOMBRE] = sm.leer_tab(NOMBRE).copy()
            st.session_state.pop("_capa_base", None)
            st.session_state["ver_capa"] = st.session_state.get("ver_capa", 0) + 1
            st.session_state["_msg_capa"] = (f"Capacitación guardada ({n} temas). Se verificó releyendo el Sheet."
                                             + (" Avisos: " + " ".join(avisos) if avisos else ""))
            st.rerun()
