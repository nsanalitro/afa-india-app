"""Acceso con contraseña (una sola, en los secretos). Por ahora usa solo Nico."""
import hmac
import os
import time

import streamlit as st


def _clave_configurada():
    try:
        return st.secrets["auth"]["password"]
    except (KeyError, FileNotFoundError):
        return os.environ.get("AFA_INDIA_PASSWORD")


def requerir_login() -> None:
    """Corta la ejecución (st.stop) si la persona todavía no entró."""
    if st.session_state.get("autenticado"):
        return
    st.title("AFA India")
    clave = _clave_configurada()
    if not clave:
        st.error("Falta configurar la contraseña de la app (secreto auth.password).")
        st.stop()
    with st.form("login"):
        ingresada = st.text_input("Contraseña", type="password")
        entrar = st.form_submit_button("Entrar", type="primary")
    if entrar:
        if hmac.compare_digest(ingresada.encode(), str(clave).encode()):
            st.session_state["autenticado"] = True
            st.rerun()
        time.sleep(1)
        st.error("Contraseña incorrecta.")
    st.stop()
