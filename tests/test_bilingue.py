"""Formularios bilingües EN + BN (01/12/2026): la app toma la parte en inglés de cada opción."""
import json
import os
from datetime import date

import pandas as pd

import cumplimiento as cu
import diagnostico_nivel as dn
from esquema import FORM_COLUMNAS, valor_en

RUTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "catalogo", "formularios_bilingue.json")
TEXTOS = json.load(open(RUTA, encoding="utf-8"))


def test_valor_en():
    assert valor_en("Not achieved / অর্জিত হয়নি") == "Not achieved"
    assert valor_en("Partly / আংশিক") == "Partly"
    assert valor_en("Often") == "Often"  # respuestas viejas, solo en inglés
    assert valor_en("") == "" and valor_en(None) == ""
    assert valor_en("Session 1 / সেশন ১, Session 3 / সেশন ৩") == "Session 1, Session 3"


def test_opciones_del_json_dan_valores_conocidos():
    diario = TEXTOS["diario"]["opciones"]
    assert [valor_en(o) for o in diario["Was the objective achieved?"]] == ["Achieved", "Partly", "Not achieved"]
    assert [valor_en(o) for o in diario["Did you understand the task well?"]] == ["Yes", "Mostly", "No"]
    assert [valor_en(o) for o in diario["Was the diagram clear?"]] == ["Yes", "Partly", "No"]
    ficha = dn.cargar_ficha()
    assert [dn.puntos(o, ficha) for o in TEXTOS["observacion"]["opciones"]["escala"]] == [0, 1, 2]
    # los títulos de las preguntas siguen en inglés (encabezados del Sheet)
    for titulo in TEXTOS["diario"]["preguntas"]:
        assert titulo in FORM_COLUMNAS.values()


def test_m2_lee_opciones_bilingues():
    cols = [FORM_COLUMNAS[k] for k in ("marca", "fecha_sesion", "academia", "categoria", "nombre", "correo")]
    cols += [f"{FORM_COLUMNAS[g]} [{t}]" for g in ("objetivo", "comprension", "diagrama") for t in ("T1", "T2", "T3")]
    cols += [FORM_COLUMNAS[k] for k in ("obstaculo", "funciono", "cambiaria")]
    fila = ["15/12/2026 10:00:00", "15/12/2026", "K", "U12", "Ravi", "ravi@x.in",
            "Achieved / অর্জিত", "Partly / আংশিক", "Not achieved / অর্জিত হয়নি",
            "Yes / হ্যাঁ", "Mostly / বেশিরভাগ", "No / না", "Yes / হ্যাঁ", "Partly / আংশিক", "No / না",
            "Rain, small pitch", "", ""]
    devs, avisos = cu.normalizar_devoluciones(pd.DataFrame([fila], columns=cols), "Asia/Kolkata", {})
    r = devs.iloc[0]
    assert avisos == []
    assert (r["objetivo_T1"], r["objetivo_T2"], r["objetivo_T3"]) == ("Achieved", "Partly", "Not achieved")
    assert (r["comprension_T2"], r["diagrama_T2"]) == ("Mostly", "Partly")
    assert r["obstaculo"] == "Rain, small pitch"  # el texto libre no se toca (aunque tenga comas)
    s = dn.segunda_senal(devs, date(2026, 12, 15), date(2026, 12, 21))
    assert s.iloc[0]["T1_not_achieved_pct"] == 0


def test_m4_lee_escala_y_sesiones_bilingues():
    ficha = dn.cargar_ficha()
    d = {"Marca temporal": "21/12/2026 18:00:00", "Academy": "K", "Category": "U12", "Your name": "Ravi",
         "Your email": "ravi@x.in", dn.CONTEXTO["sesiones"]: "Session 1 / সেশন ১, Session 2 / সেশন ২",
         dn.CONTEXTO["jugadores"]: "14"}
    d.update({col: "Often / প্রায়ই" for _b, _i, _t, col in dn.columnas_items(ficha)})
    res, det, avisos = dn.resumir(pd.DataFrame([d]), ficha)
    assert avisos == []
    assert res.iloc[0]["Nivel_sugerido"] == "buen_dominio"
    assert det[("K", "U12")]["abiertas"].iloc[0]["sesiones"] == "Session 1, Session 2"


def test_segunda_senal_bilingue():
    devs = pd.DataFrame([
        {"academia": "K", "categoria": "U8", "fecha_sesion": date(2026, 12, 15), "objetivo_T1": "Not achieved / অর্জিত হয়নি"},
        {"academia": "K", "categoria": "U8", "fecha_sesion": date(2026, 12, 16), "objetivo_T1": "Not achieved"},
        {"academia": "K", "categoria": "U8", "fecha_sesion": date(2026, 12, 17), "objetivo_T1": "Achieved / অর্জিত"},
    ])
    s = dn.segunda_senal(devs, date(2026, 12, 15), date(2026, 12, 21))
    assert s.iloc[0]["T1_not_achieved_pct"] == 67 and bool(s.iloc[0]["Revisar"])
