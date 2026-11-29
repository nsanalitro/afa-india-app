"""Calendario (pestaña Calendario): qué día entrena cada categoría y qué semana/día del plan le corresponde.

Supuesto (a confirmar con el relevamiento): la semana 1 empieza el día de inicio (Config.fecha_inicio, martes
15/12/2026) y cada semana dura 7 días desde ahí; "Dia" es el número de sesión dentro de esa semana (1, 2, 3…).
Los días de entrenamiento salen de Categorias.Dias_Entrenamiento ("Mon, Wed, Fri", "Lunes y Jueves", "Tue/Thu").
"""
from datetime import date, timedelta

import pandas as pd

from esquema import TABS
from planificacion import dias_semana

ESTADO_PROGRAMADA = "Programada"


def generar(categorias: pd.DataFrame, fecha_inicio: date, semanas: int, fase: str,
            semana_desde: int = 1) -> tuple[pd.DataFrame, list[str]]:
    """Devuelve (filas de Calendario, avisos). Las categorías sin días entendibles van a los avisos."""
    filas, avisos = [], []
    for _, c in categorias.iterrows():
        dias = dias_semana(c["Dias_Entrenamiento"])
        if not dias:
            avisos.append(f"{c['Academia']} · {c['Categoria']}: no entiendo los días «{c['Dias_Entrenamiento']}»")
            continue
        for n in range(semanas):
            inicio = fecha_inicio + timedelta(days=7 * n)
            fechas = sorted(inicio + timedelta(days=k) for k in range(7) if (inicio + timedelta(days=k)).weekday() in dias)
            for i, f in enumerate(fechas, start=1):
                filas.append({"Fecha": f.isoformat(), "Academia": c["Academia"], "Categoria": c["Categoria"],
                              "Fase": fase, "Semana": str(semana_desde + n), "Dia": str(i),
                              "Estado": ESTADO_PROGRAMADA})
    return pd.DataFrame(filas, columns=TABS["Calendario"]), avisos
