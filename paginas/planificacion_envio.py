"""M1: armar la semana desde una plantilla del catálogo, ver el PDF por categoría y enviar el correo único."""
import json
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

import correo
import planificacion as pl
import sheets_manager as sm
from catalogo_tareas import cargar_tarea
from esquema import TABS

st.title("Planificación y envío")
st.caption("Se arma la semana desde el catálogo de tareas, se revisa el PDF de cada categoría y se manda un único "
           "correo en inglés al director, con un PDF por categoría. El correo sale solo cuando apretás «Enviar».")

mensaje = st.session_state.pop("_msg_plan", None)
if mensaje:
    st.success(mensaje)


def _leer(nombre: str) -> pd.DataFrame:
    try:
        return sm.leer_tab(nombre)
    except Exception as e:  # noqa: BLE001
        st.error(f"No pude leer {nombre}: {e}")
        return pd.DataFrame(columns=TABS[nombre])


# ------------------------------------------------------------------ columnas nuevas del Sheet
try:
    pendientes = sm.columnas_pendientes()
except Exception as e:  # noqa: BLE001
    st.error(f"No pude abrir el Sheet: {e}")
    st.stop()

if pendientes:
    st.warning("El Sheet todavía no tiene las columnas nuevas de Planificación: "
               + "; ".join(f"{t}: {', '.join(c)}" for t, c in pendientes.items())
               + ". Se puede ver todo, pero no se guarda la planificación hasta agregarlas.")
    with st.expander("Agregar las columnas al Sheet"):
        st.write("Solo escribe la fila de encabezados de la pestaña (agrega las columnas al final). No toca datos.")
        ok = st.checkbox("Autorizo agregar las columnas ahora")
        if st.button("Agregar columnas", disabled=not ok):
            try:
                for nombre in pendientes:
                    sm.agregar_columnas_nuevas(nombre)
                st.session_state["_msg_plan"] = "Columnas agregadas."
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudieron agregar: {e}")

config = _leer("Config")
valores = dict(zip(config["Clave"], config["Valor"]))
link = valores.get("link_formulario", "")
academias, categorias = _leer("Academias"), _leer("Categorias")
plan_df, envios = _leer("Planificacion"), _leer("Envios")

if not link:
    st.info("Falta el link del formulario en Config (link_formulario): los PDF salen como borrador y el envío "
            "queda bloqueado.")

t_armar, t_previa, t_envio = st.tabs(["1 · Armar la semana", "2 · PDF por categoría", "3 · Correo y envío"])

# ------------------------------------------------------------------ 1 · armar desde plantilla
with t_armar:
    plantillas = pl.listar_plantillas()
    if not plantillas:
        st.info("No hay plantillas en app/catalogo/planes.")
        st.stop()
    clave = st.selectbox("Plantilla", list(plantillas), format_func=lambda k: plantillas[k]["nombre"])
    plant = plantillas[clave]

    resumen = []
    for s in plant["sesiones"]:
        fila = {"Día": s["dia"], "Foco": s.get("foco_es", "")}
        for t in s["tareas"]:
            fila[t["tarea"]] = f"{t['id']} · {cargar_tarea(t['id']).get('titulo_es', '')}"
        resumen.append(fila)
    st.dataframe(pd.DataFrame(resumen), hide_index=True, width="stretch")

    hay_categorias = not categorias.empty
    if hay_categorias:
        c1, c2 = st.columns(2)
        academia = c1.selectbox("Academia", sorted(categorias["Academia"].unique()))
        categoria = c2.selectbox("Categoría", sorted(categorias.loc[categorias["Academia"] == academia, "Categoria"]))
    else:
        st.info("Todavía no hay categorías (falta el relevamiento). Podés ver la vista previa con una categoría de "
                "ejemplo; guardar queda para cuando estén las categorías.")
        academia, categoria = "Academy (pending survey)", "Sample category"

    st.markdown("**Ajustes por tarea** (lo que bloquea el envío si queda vacío: jugadores, espacio y duración)")
    base = []
    for s in plant["sesiones"]:
        for t in s["tareas"]:
            tar = cargar_tarea(t["id"])
            base.append({"Dia": s["dia"], "Tarea": t["tarea"], "Tarea_ID": t["id"],
                         "Jugadores": (tar.get("jugadores") or {}).get("estructura") or "",
                         "Ancho_m": None, "Largo_m": None, "Duracion_min": None})
    editado = st.data_editor(
        pd.DataFrame(base), hide_index=True, width="stretch", key=f"aj_{clave}_{academia}_{categoria}",
        disabled=["Dia", "Tarea", "Tarea_ID"],
        column_config={"Ancho_m": st.column_config.NumberColumn("Ancho (m)", min_value=1, max_value=120),
                       "Largo_m": st.column_config.NumberColumn("Largo (m)", min_value=1, max_value=120),
                       "Duracion_min": st.column_config.NumberColumn("Duración (min)", min_value=1, max_value=120)})

    ajustes = {}
    for _, r in editado.iterrows():
        aj = {"jugadores": (r["Jugadores"] or "").strip() or None,
              "duracion_min": float(r["Duracion_min"]) if pd.notna(r["Duracion_min"]) else None}
        if pd.notna(r["Ancho_m"]) and pd.notna(r["Largo_m"]):
            aj["espacio_m"] = [float(r["Ancho_m"]), float(r["Largo_m"])]
        ajustes[(int(r["Dia"]), r["Tarea"])] = aj

    nuevas = pl.filas_desde_plantilla(plant, academia, categoria, ajustes)
    plan = pl.plan_categoria(nuevas, academia, plant["fase"], str(plant["semana"]), categoria, link)
    bloq = pl.bloqueos_categoria(plan, None)

    c1, c2 = st.columns(2)
    c1.download_button("Descargar vista previa del PDF", pl.pdf_categoria(plan), file_name=pl.nombre_pdf(plan),
                       mime="application/pdf", width="stretch")
    guardar_ok = hay_categorias and not pendientes
    if c2.button("Guardar en Planificación", disabled=not guardar_ok, width="stretch",
                 help=None if guardar_ok else "Necesita las categorías del relevamiento y las columnas nuevas."):
        try:
            final = pl.reemplazar_semana(plan_df, nuevas)
            n = sm.escribir_tab("Planificacion", final, snapshot=st.session_state.get("snap_Planificacion"))
            st.session_state["snap_Planificacion"] = sm.leer_tab("Planificacion").copy()
            st.session_state["_msg_plan"] = (f"Planificación guardada: {len(nuevas)} filas de {categoria} "
                                             f"(la pestaña tiene {n}). Se verificó releyendo el Sheet.")
            st.rerun()
        except sm.ConflictoError as e:
            st.error(str(e))
        except Exception as e:  # noqa: BLE001
            st.error(f"No se pudo guardar: {e}")
    st.session_state.setdefault("snap_Planificacion", plan_df.copy())
    if bloq:
        with st.expander(f"Esto bloquearía el envío ({len(bloq)})", expanded=False):
            for b in bloq:
                st.write("• " + b)

# ------------------------------------------------------------------ 2 · PDF por categoría (desde el Sheet)
with t_previa:
    semanas = pl.semanas_disponibles(plan_df)
    if not semanas:
        st.info("Todavía no hay semanas guardadas en Planificación.")
    else:
        sel = st.selectbox("Semana", semanas, format_func=lambda x: pl.paquete(*x), key="sem_previa")
        cats = sorted(plan_df[(plan_df["Academia"] == sel[0]) & (plan_df["Fase"] == sel[1])
                              & (plan_df["Semana"] == sel[2])]["Categoria"].unique())
        for cat in cats:
            p = pl.plan_categoria(plan_df, sel[0], sel[1], sel[2], cat, link)
            fila_cat = categorias[(categorias["Academia"] == sel[0]) & (categorias["Categoria"] == cat)]
            dias = len(pl.dias_semana(fila_cat["Dias_Entrenamiento"].iloc[0])) if not fila_cat.empty else None
            b = pl.bloqueos_categoria(p, dias)
            st.markdown(f"**{cat}** · {len(p['sesiones'])} sesión(es) · " + ("✅ lista" if not b else f"⛔ {len(b)} bloqueo(s)"))
            for x in b:
                st.caption("• " + x)
            st.download_button(f"PDF de {cat}", pl.pdf_categoria(p), file_name=pl.nombre_pdf(p),
                               mime="application/pdf", key=f"pdf_{cat}")

# ------------------------------------------------------------------ 3 · correo y envío
with t_envio:
    semanas = pl.semanas_disponibles(plan_df)
    if not semanas:
        st.info("Todavía no hay semanas guardadas en Planificación.")
        st.stop()
    sel = st.selectbox("Semana a enviar", semanas, format_func=lambda x: pl.paquete(*x), key="sem_envio")
    academia, fase, semana = sel
    paq = pl.paquete(*sel)
    cats = sorted(plan_df[(plan_df["Academia"] == academia) & (plan_df["Fase"] == fase)
                          & (plan_df["Semana"] == semana)]["Categoria"].unique())
    planes, bloq = [], []
    for cat in cats:
        p = pl.plan_categoria(plan_df, academia, fase, semana, cat, link)
        fila_cat = categorias[(categorias["Academia"] == academia) & (categorias["Categoria"] == cat)]
        dias = len(pl.dias_semana(fila_cat["Dias_Entrenamiento"].iloc[0])) if not fila_cat.empty else None
        bloq += [f"{cat}: {x}" for x in pl.bloqueos_categoria(p, dias)]
        planes.append(p)
    destinatarios = [e for e in academias.loc[academias["Academia"] == academia, "Director_Email"] if e]
    if not destinatarios:
        bloq.append("Falta el correo del director de la academia (pestaña Academias)")
    if pl.ya_enviado(envios, paq):
        bloq.append(f"Este paquete ya se envió ({paq})")

    asunto, cuerpo = pl.armar_correo(academia, fase, semana, planes, link)
    adjuntos = [(pl.nombre_pdf(p), pl.pdf_categoria(p)) for p in planes]
    st.markdown(f"**Para:** {', '.join(destinatarios) or '—'}")
    st.text_input("Asunto", asunto, disabled=True)
    st.text_area("Cuerpo", cuerpo, height=260, disabled=True)
    st.caption("Adjuntos: " + " · ".join(f"{n} ({len(d) // 1024} KB)" for n, d in adjuntos)
               + f" · total {sum(len(d) for _, d in adjuntos) // 1024} KB")

    for x in bloq:
        st.error(x)

    def _registrar(resultado: str, para: list[str]) -> None:
        try:
            sm.agregar_filas("Envios", [{"Paquete": paq, "Academia": academia, "Fase": fase, "Semana": semana,
                                         "Fecha_Hora": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                         "Destinatarios": ", ".join(para),
                                         "Adjuntos": ", ".join(n for n, _ in adjuntos), "Resultado": resultado}])
        except Exception as e:  # noqa: BLE001
            st.warning(f"El correo salió, pero no se pudo registrar en Envios: {e}")

    try:
        prueba = st.secrets["correo"]["prueba"]
    except (KeyError, FileNotFoundError):
        prueba = ""
    pruebas_ok = st.session_state.setdefault("pruebas_ok", set())

    st.divider()
    st.warning("No subas cambios a la app mientras se está enviando: un push la reinicia.")
    c1, c2 = st.columns(2)
    if c1.button(f"Enviar prueba a {prueba or '(falta [correo] prueba en los secretos)'}",
                 disabled=not prueba or not planes, width="stretch"):
        try:
            correo.enviar(st.secrets, [prueba], "[TEST] " + asunto, cuerpo, adjuntos)
            pruebas_ok.add(paq)
            _registrar("Prueba", [prueba])
            st.success(f"Prueba enviada a {prueba}. Revisala antes del envío real.")
        except Exception as e:  # noqa: BLE001
            st.error(f"No se pudo enviar la prueba: {e}")

    confirmo = c2.checkbox("Revisé la prueba y quiero enviar el correo real")
    listo = not bloq and paq in pruebas_ok and confirmo
    if c2.button("Enviar", type="primary", disabled=not listo, width="stretch",
                 help=None if listo else "Necesita: sin bloqueos, una prueba enviada en esta sesión y la confirmación."):
        try:
            correo.enviar(st.secrets, destinatarios, asunto, cuerpo, adjuntos)
            _registrar("Enviado", destinatarios)
            st.session_state["_msg_plan"] = f"Enviado a {', '.join(destinatarios)} y registrado en Envios."
            st.rerun()
        except Exception as e:  # noqa: BLE001
            _registrar(f"Error: {e}", destinatarios)
            st.error(f"No se pudo enviar: {e}")
