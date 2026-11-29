"""Pruebas de M1 (planificación, PDF, correo) y M2 (calendario, cumplimiento, alertas) con datos inventados.
No tocan el Sheet ni mandan correos.  Correr:  cd app  &&  python -m pytest -q tests
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd

import calendario as cal
import correo
import cumplimiento as cu
import planificacion as pl
from esquema import (ALERTA_CORREO_NUEVO, ALERTA_NO_REGISTRADO, ALERTA_SIN_RESPUESTAS, ALERTA_SIN_SESION, CUMPLIO,
                     FORM_COLUMNAS, NO_RESPONDIO, TABS, TARDE)

PLANT = pl.listar_plantillas()["diagnostico_semana1"]
LINK = "https://forms.gle/ejemplo"


def _ajustes_completos():
    return {(s["dia"], t["tarea"]): {"jugadores": "4v2", "espacio_m": [20, 15], "duracion_min": 12}
            for s in PLANT["sesiones"] for t in s["tareas"]}


# ------------------------------------------------------------------ M1
def test_plantilla_a_filas_y_plan():
    filas = pl.filas_desde_plantilla(PLANT, "Kolkata", "U12", None)
    assert list(filas.columns) == TABS["Planificacion"]
    assert len(filas) == 9 and set(filas["Tarea"]) == {"T1", "T2", "T3"}
    plan = pl.plan_categoria(filas, "Kolkata", "Diagnóstico", "1", "U12", LINK)
    assert [s["dia"] for s in plan["sesiones"]] == ["1", "2", "3"]
    assert plan["sesiones"][1]["foco_en"] == "Decision-making in 1v1"
    assert plan["fase_en"] == "Diagnosis"


def test_tbc_bloquea_y_ajustes_lo_resuelven():
    sin = pl.plan_categoria(pl.filas_desde_plantilla(PLANT, "K", "U12"), "K", "Diagnóstico", "1", "U12", None)
    b = pl.bloqueos_categoria(sin, None)
    assert any("link del formulario" in x for x in b)
    assert sum("(TBC)" in x for x in b) == 9          # las 9 tareas sin espacio/duración
    con = pl.plan_categoria(pl.filas_desde_plantilla(PLANT, "K", "U12", _ajustes_completos()),
                            "K", "Diagnóstico", "1", "U12", LINK)
    assert pl.bloqueos_categoria(con, 3) == []
    assert pl.bloqueos_categoria(con, 4) == ["Hay 3 día(s) planificados y la categoría entrena 4"]


def test_datos_faltantes_detecta_tbc_y_vacios():
    from pdf_categoria import datos_faltantes
    assert datos_faltantes("Task type: X · Players: 4v2 · Space: 20 × 15 m · Duration: 12 min\n\nTexto") == []
    assert datos_faltantes("Players: TBC · Space: 20 × 15 m · Duration: \n\nTexto") == ["Players", "Duration"]
    assert datos_faltantes("") == ["Players", "Space", "Duration"]


def test_pdf_y_nombre():
    plan = pl.plan_categoria(pl.filas_desde_plantilla(PLANT, "K", "U12 Boys", _ajustes_completos()),
                             "K", "Diagnóstico", "1", "U12 Boys", LINK)
    pdf = pl.pdf_categoria(plan)
    assert pdf[:4] == b"%PDF" and len(pdf) > 50_000
    assert pl.nombre_pdf(plan) == "AFA_India_Week1_U12_Boys.pdf"


def test_reemplazar_semana_no_toca_otras_categorias():
    a = pl.filas_desde_plantilla(PLANT, "K", "U10")
    b = pl.filas_desde_plantilla(PLANT, "K", "U12")
    total = pl.reemplazar_semana(pd.concat([a, b]), pl.filas_desde_plantilla(PLANT, "K", "U12", _ajustes_completos()))
    assert len(total) == 18 and (total["Categoria"] == "U10").sum() == 9
    assert all("12 min" in t for t in total.loc[total["Categoria"] == "U12", "Texto_EN"])


def test_dias_semana():
    assert pl.dias_semana("Mon, Wed, Fri") == [0, 2, 4]
    assert pl.dias_semana("Lunes y Jueves") == [0, 3]
    assert pl.dias_semana("Tue/Thu/Sat") == [1, 3, 5]
    assert pl.dias_semana("3 días") == []


def test_correo_se_arma_sin_enviar():
    plan = pl.plan_categoria(pl.filas_desde_plantilla(PLANT, "K", "U12", _ajustes_completos()),
                             "K", "Diagnóstico", "1", "U12", LINK)
    asunto, cuerpo = pl.armar_correo("K", "Diagnóstico", "1", [plan], LINK)
    assert "Week 1" in asunto and LINK in cuerpo and "U12" in cuerpo
    msg = correo.construir("app@ejemplo.com", ["director@ejemplo.com"], asunto, cuerpo,
                           [(pl.nombre_pdf(plan), b"%PDF-falso")])
    adj = [p for p in msg.iter_attachments()]
    assert len(adj) == 1 and adj[0].get_filename() == "AFA_India_Week1_U12.pdf"


def test_ya_enviado():
    envios = pd.DataFrame([{"Paquete": "K | Diagnóstico | Semana 1", "Resultado": "Prueba"}])
    assert not pl.ya_enviado(envios, "K | Diagnóstico | Semana 1")
    envios.loc[1] = {"Paquete": "K | Diagnóstico | Semana 1", "Resultado": "Enviado"}
    assert pl.ya_enviado(envios, "K | Diagnóstico | Semana 1")


# ------------------------------------------------------------------ M2
CATS = pd.DataFrame([{"Academia": "K", "Categoria": "U12", "Jugadores": "16", "Entrenadores_Esperados": "2",
                      "Dias_Entrenamiento": "Tue, Thu", "Duracion_Sesion_Min": "90", "Materiales": "", "Espacios": ""},
                     {"Academia": "K", "Categoria": "U10", "Jugadores": "12", "Entrenadores_Esperados": "1",
                      "Dias_Entrenamiento": "a definir", "Duracion_Sesion_Min": "", "Materiales": "", "Espacios": ""}])


def test_calendario():
    df, avisos = cal.generar(CATS, date(2026, 12, 15), 2, "Diagnóstico")
    assert list(df["Fecha"]) == ["2026-12-15", "2026-12-17", "2026-12-22", "2026-12-24"]
    assert list(df["Semana"]) == ["1", "1", "2", "2"] and list(df["Dia"]) == ["1", "2", "1", "2"]
    assert len(avisos) == 1 and "U10" in avisos[0]


ENTS = pd.DataFrame([
    {"ID": "1", "Nombre": "Ravi Kumar", "Correo_Actual": "ravi@x.in", "Correos_Anteriores": "", "Academia": "K",
     "Categorias": "U12", "Estado": "Activo", "Primera_Respuesta": "", "Ultima_Respuesta": ""},
    {"ID": "2", "Nombre": "Anil Das", "Correo_Actual": "anil@x.in", "Correos_Anteriores": "", "Academia": "K",
     "Categorias": "U12", "Estado": "Activo", "Primera_Respuesta": "", "Ultima_Respuesta": ""},
    {"ID": "3", "Nombre": "Priya Sen", "Correo_Actual": "priya@x.in", "Correos_Anteriores": "", "Academia": "K",
     "Categorias": "U12", "Estado": "Esperado", "Primera_Respuesta": "", "Ultima_Respuesta": ""},
])


def _form(filas):
    cols = [FORM_COLUMNAS[k] for k in ("marca", "fecha_sesion", "academia", "categoria", "nombre", "correo")]
    cols += [f"{FORM_COLUMNAS['objetivo']} [{t}]" for t in ("T1", "T2", "T3")]
    cols += [f"{FORM_COLUMNAS['comprension']} [{t}]" for t in ("T1", "T2", "T3")]
    cols += [f"{FORM_COLUMNAS['diagrama']} [{t}]" for t in ("T1", "T2", "T3")]
    cols += [FORM_COLUMNAS[k] for k in ("obstaculo", "funciono", "cambiaria")]
    datos = [f + ["achieved", "partly", "achieved"] + ["yes"] * 3 + ["yes"] * 3 + ["", "", ""] for f in filas]
    return pd.DataFrame(datos, columns=cols)


def test_cumplimiento_con_zonas_horarias():
    calendario, _ = cal.generar(CATS.iloc[:1], date(2026, 12, 15), 1, "Diagnóstico")
    # Sheet en hora de Madrid: 19:00 Madrid = 23:30 Kolkata (cumple); 20:00 Madrid = 00:30 del 16 (tarde)
    crudo = _form([["15/12/2026 19:00:00", "15/12/2026", "K", "U12", "Ravi Kumar", "ravi@x.in"],
                   ["15/12/2026 20:00:00", "15/12/2026", "K", "U12", "Anil Das", "ANIL@x.in"]])
    devs, avisos = cu.normalizar_devoluciones(crudo, "Europe/Madrid", {"K": "Asia/Kolkata"})
    assert avisos == []
    despues = {"K": datetime(2026, 12, 16, 9, 0, tzinfo=ZoneInfo("Asia/Kolkata"))}
    tabla, _ = cu.cumplimiento_del_dia(date(2026, 12, 15), calendario, ENTS, devs, CATS, despues)
    estados = dict(zip(tabla["Entrenador"], tabla["Estado"]))
    assert estados == {"Ravi Kumar": CUMPLIO, "Anil Das": TARDE, "Priya Sen": NO_RESPONDIO}
    assert "T2: partly" in tabla.loc[tabla["Entrenador"] == "Ravi Kumar", "Objetivos"].iloc[0]
    mismo_dia = {"K": datetime(2026, 12, 15, 21, 0, tzinfo=ZoneInfo("Asia/Kolkata"))}
    tabla2, _ = cu.cumplimiento_del_dia(date(2026, 12, 15), calendario, ENTS, devs, CATS, mismo_dia)
    assert tabla2.loc[tabla2["Entrenador"] == "Priya Sen", "Estado"].iloc[0] == cu.PENDIENTE


def test_formulario_real_marca_temporal_y_sheet_en_los_angeles():
    # Encabezado y zona tal como quedaron al vincular el formulario real (29/11/2026): Sheet es_ES en America/Los_Angeles.
    crudo = _form([["15/12/2026 10:00:00", "15/12/2026", "K", "U12", "Ravi Kumar", "ravi@x.in"]])
    crudo = crudo.rename(columns={FORM_COLUMNAS["marca"]: "Marca temporal"})
    devs, avisos = cu.normalizar_devoluciones(crudo, "America/Los_Angeles", {"K": "Asia/Kolkata"})
    assert avisos == []
    # 10:00 en Los Ángeles (UTC-8) = 23:30 en Kolkata (UTC+5:30): sigue siendo el mismo día de la sesión
    assert devs.iloc[0]["marca_local"].strftime("%d/%m %H:%M") == "15/12 23:30"


def test_cumplimiento_sin_entrenadores_registrados():
    calendario, _ = cal.generar(CATS.iloc[:1], date(2026, 12, 15), 1, "Diagnóstico")
    devs, _ = cu.normalizar_devoluciones(_form([["15/12/2026 18:00:00", "15/12/2026", "K", "U12", "X", "x@x.in"]]),
                                         "Asia/Kolkata", {})
    tabla, notas = cu.cumplimiento_del_dia(date(2026, 12, 15), calendario, ENTS.iloc[0:0], devs, CATS, {})
    assert tabla.empty and "1 respuesta(s) de 2 esperados" in notas[0]


def test_alertas():
    calendario, _ = cal.generar(CATS.iloc[:1], date(2026, 12, 15), 1, "Diagnóstico")
    crudo = _form([["15/12/2026 18:00:00", "15/12/2026", "K", "U12", "Ravi Kumar", "ravi.nuevo@x.in"],
                   ["15/12/2026 18:05:00", "15/12/2026", "K", "U12", "Desconocido", "otro@x.in"],
                   ["16/12/2026 18:00:00", "16/12/2026", "K", "U12", "Anil Das", "anil@x.in"]])
    devs, _ = cu.normalizar_devoluciones(crudo, "Asia/Kolkata", {})
    al = cu.alertas(devs, ENTS, calendario, date(2026, 12, 20))
    tipos = list(al["Tipo"])
    assert ALERTA_CORREO_NUEVO in tipos and ALERTA_NO_REGISTRADO in tipos and ALERTA_SIN_SESION in tipos
    sin_resp = al[al["Tipo"] == ALERTA_SIN_RESPUESTAS]
    assert list(sin_resp["Entrenador"]) == ["Priya Sen"]


def test_encabezado_viejo_de_planificacion_se_acepta():
    import sheets_manager as sm
    viejo = TABS["Planificacion"][:-2]
    assert sm._encabezado_aceptado("Planificacion", viejo)
    assert sm._encabezado_aceptado("Planificacion", TABS["Planificacion"])
    assert not sm._encabezado_aceptado("Planificacion", ["Otra", "Cosa"])
    assert not sm._encabezado_aceptado("Calendario", TABS["Calendario"][:-1])
