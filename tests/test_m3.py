"""Pruebas de M3 (capacitación) con datos inventados, sin Sheet.  Correr:  cd app  &&  python -m pytest -q tests"""
from datetime import date

import pandas as pd

import capacitacion as ca
from esquema import TABS


def _df(filas):
    return pd.DataFrame([{**{c: "" for c in TABS["Capacitaciones"]}, **f} for f in filas], columns=TABS["Capacitaciones"])


def test_plantilla_lanzamiento_es_valida():
    p = ca.plantilla_lanzamiento()
    assert list(p.columns) == TABS["Capacitaciones"] and len(p) == 4
    assert (p["Estado"] == "Pendiente").all() and (p["Fecha"] == "").all()
    assert ca.validar(p) == ([], [])


def test_ida_y_vuelta_del_editor():
    df = _df([{"Fecha": "2026-12-07", "Tema": "A", "Estado": "Programada"}, {"Tema": "B"}])
    vuelta = ca.desde_vista(ca.a_vista(df))
    assert list(vuelta["Fecha"]) == ["2026-12-07", ""]
    assert list(vuelta["Estado"]) == ["Programada", "Pendiente"]


def test_validaciones():
    df = _df([{"Tema": "", "Estado": "Pendiente"},
              {"Tema": "Zoom 2", "Fecha": "31/12/2026", "Estado": "Pendiente"},
              {"Tema": "Zoom 3", "Material": "drive/carpeta", "Estado": "Otra"},
              {"Tema": "zoom 2", "Estado": "Pendiente"}])
    errores, _ = ca.validar(df)
    assert any("falta el tema" in e for e in errores)
    assert any("no es válida" in e for e in errores)
    assert any("http" in e for e in errores)
    assert any("no existe" in e for e in errores)
    assert any("repetido" in e for e in errores)


def test_avisos_y_resumen():
    df = _df([{"Tema": "Hecho sin grabación", "Fecha": "2026-12-07", "Estado": "Hecha"},
              {"Tema": "Programado sin fecha", "Estado": "Programada"},
              {"Tema": "Próximo", "Fecha": "2026-12-20", "Estado": "Programada", "Tarea_Entre_Zooms": "Leer el PDF"},
              {"Tema": "Después", "Fecha": "2027-01-10", "Estado": "Pendiente"},
              {"Tema": "Atrasado", "Fecha": "2026-12-08", "Estado": "Pendiente"}])
    errores, avisos = ca.validar(df)
    assert errores == [] and len(avisos) == 2
    r = ca.resumen(df, date(2026, 12, 15))
    assert r["total"] == 5 and r["hechas"] == 1 and r["sin_fecha"] == 1 and r["atrasadas"] == 1
    assert r["proxima"]["Tema"] == "Próximo"
