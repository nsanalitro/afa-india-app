"""AFA India: seguimiento de las academias y los entrenadores. Se corre con `streamlit run app.py`."""
import streamlit as st

st.set_page_config(page_title="AFA India", layout="wide")

import sheets_manager as sm  # noqa: E402
from auth import requerir_login  # noqa: E402

requerir_login()

with st.sidebar:
    st.markdown("### AFA India")
    if st.button("Actualizar datos", width="stretch"):
        sm.limpiar_cache()
        st.rerun()
    if st.button("Cerrar sesión", width="stretch"):
        st.session_state.clear()
        st.rerun()

pagina = st.navigation([
    st.Page("paginas/inicio.py", title="Inicio", default=True),
    st.Page("paginas/relevamiento.py", title="Relevamiento"),
    st.Page("paginas/planificacion_envio.py", title="Planificación y envío"),
    st.Page("paginas/devoluciones.py", title="Devoluciones y cumplimiento"),
    st.Page("paginas/nivel_diagnostico.py", title="Diagnóstico · nivel"),
    st.Page("paginas/zooms_capacitacion.py", title="Capacitación"),
])
pagina.run()
