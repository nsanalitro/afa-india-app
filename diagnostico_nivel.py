"""M4: ficha de observación del Diagnóstico → promedios por bloque y nivel sugerido por categoría.

La ficha (conductas, escala, umbrales) está en catalogo/ficha_diagnostico_s1.json, aprobada por Nico el 01/12/2026.
Las respuestas vienen del Google Form "AFA India - Diagnosis observation (week 1)" (pestaña Diagnostico): una columna
por conducta con el formato "<bloque> [<n>. <conducta>]". La regla solo sugiere; el nivel lo decide Nico.
"""
import json
import os

import pandas as pd

from esquema import FORM_MARCA_TITULOS, valor_en

RUTA_FICHA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalogo", "ficha_diagnostico_s1.json")
NOMBRES_NIVEL = {"inicial": "Inicial", "intermedio": "Intermedio", "buen_dominio": "Buen dominio"}
# Columnas de contexto del formulario (títulos en inglés, como los ve el entrenador)
CONTEXTO = {"academia": "Academy", "categoria": "Category", "nombre": "Your name", "correo": "Your email",
            "sesiones": "Which sessions of week 1 did your group complete?",
            "jugadores": "How many players came on average?"}


def cargar_ficha(ruta: str = RUTA_FICHA) -> dict:
    with open(ruta, encoding="utf-8") as fh:
        return json.load(fh)


def columnas_items(ficha: dict) -> list[tuple[str, str, str, str]]:
    """[(id del bloque, id de la conducta, texto en inglés, título de la columna en el Sheet)]."""
    res = []
    for b in ficha["bloques"]:
        for n, it in enumerate(b["items"], start=1):
            res.append((b["id"], it["id"], it["en"], f"{b['en']} [{n}. {it['en']}]"))
    return res


def puntos(valor, ficha: dict):
    """'Often' → 2 · 'Sometimes' → 1 · 'Rarely' → 0 · vacío o desconocido → None.
    Acepta las opciones bilingües ('Often / প্রায়ই')."""
    v = valor_en(valor).lower()
    for e in ficha["escala"]["valores"]:
        if v == e["en"].lower():
            return e["puntos"]
    return None


def nivel(b1, b2, b3, ficha: dict) -> str | None:
    """Regla aprobada: inicial si B1 < 1; buen dominio si B1 ≥ 1,5 y B2, B3 ≥ 1; intermedio en el resto."""
    if b1 is None or pd.isna(b1):
        return None
    u = ficha["regla_nivel"]["umbrales"]
    if b1 < u["inicial_si_B1_menor_que"]:
        return "inicial"
    m = u["buen_dominio_minimos"]
    if b2 is None or b3 is None or pd.isna(b2) or pd.isna(b3):
        return "intermedio"
    if b1 >= m["B1"] and b2 >= m["B2"] and b3 >= m["B3"]:
        return "buen_dominio"
    return "intermedio"


def _col(df: pd.DataFrame, titulo: str):
    return next((c for c in df.columns if str(c).strip() == titulo), None)


def resumir(df: pd.DataFrame, ficha: dict) -> tuple[pd.DataFrame, dict, list[str]]:
    """Respuestas crudas del formulario → (resumen por categoría, detalle por categoría, avisos).

    Cada ficha da un promedio por bloque; si la categoría tiene varias fichas (varios entrenadores), se promedian.
    Resumen: Academia, Categoria, Fichas, Entrenadores, B1, B2, B3, Nivel_sugerido (clave de NOMBRES_NIVEL).
    Detalle[(academia, categoria)]: {"items": DataFrame (Bloque, Conducta, Promedio), "abiertas": DataFrame}."""
    avisos = []
    columnas_vacias = ["Academia", "Categoria", "Fichas", "Entrenadores", "B1", "B2", "B3", "Nivel_sugerido"]
    if df is None or df.empty:
        return pd.DataFrame(columns=columnas_vacias), {}, avisos
    items = columnas_items(ficha)
    faltan = [c for _b, _i, _t, c in items if _col(df, c) is None]
    faltan += [t for t in (CONTEXTO["academia"], CONTEXTO["categoria"]) if _col(df, t) is None]
    if faltan:
        avisos.append(f"El formulario no tiene estas columnas (revisar la ficha o el Form): {faltan}")
    abiertas = {a["clave"]: _col(df, a["en"]) for a in ficha["abiertas"]}
    filas = []
    desconocidos = set()
    for _, r in df.iterrows():
        fila = {k: str(r[_col(df, t)]).strip() if _col(df, t) else "" for k, t in CONTEXTO.items()}
        fila["sesiones"] = valor_en(fila["sesiones"])  # 'Session 1 / সেশন ১, …' → 'Session 1, …'
        marca = next((c for c in df.columns if str(c).strip() in FORM_MARCA_TITULOS), None)
        fila["marca"] = str(r[marca]).strip() if marca else ""
        for b_id, i_id, _texto, col in items:
            c = _col(df, col)
            crudo = r[c] if c else ""
            p = puntos(crudo, ficha)
            if p is None and str(crudo).strip():
                desconocidos.add(str(crudo).strip())
            fila[i_id] = p
        for clave, c in abiertas.items():
            fila[clave] = str(r[c]).strip() if c else ""
        filas.append(fila)
    if desconocidos:
        avisos.append(f"Respuestas que no son Rarely/Sometimes/Often (no cuentan): {sorted(desconocidos)}")
    fichas = pd.DataFrame(filas)
    bloques = [b["id"] for b in ficha["bloques"]]
    for b in bloques:
        ids = [i for bid, i, _t, _c in items if bid == b]
        fichas[b] = fichas[ids].apply(pd.to_numeric, errors="coerce").mean(axis=1, skipna=True)
    resumen, detalle = [], {}
    for (aca, cat), g in fichas.groupby(["academia", "categoria"], sort=True):
        prom = {b: g[b].mean(skipna=True) for b in bloques}
        prom = {b: (None if pd.isna(v) else round(float(v), 2)) for b, v in prom.items()}
        niv = nivel(prom.get("B1"), prom.get("B2"), prom.get("B3"), ficha)
        resumen.append({"Academia": aca, "Categoria": cat, "Fichas": len(g),
                        "Entrenadores": ", ".join(sorted({n for n in g["nombre"] if n})),
                        **prom, "Nivel_sugerido": niv})
        det_items = [{"Bloque": bid, "Conducta": texto,
                      "Promedio": round(float(pd.to_numeric(g[i], errors="coerce").mean()), 2)
                      if pd.to_numeric(g[i], errors="coerce").notna().any() else None}
                     for bid, i, texto, _c in items]
        cols_ab = ["nombre", "sesiones", "jugadores"] + list(abiertas)
        detalle[(aca, cat)] = {"items": pd.DataFrame(det_items), "abiertas": g[cols_ab].reset_index(drop=True)}
    return pd.DataFrame(resumen, columns=columnas_vacias), detalle, avisos


def segunda_senal(devs: pd.DataFrame, desde, hasta) -> pd.DataFrame:
    """Formulario diario de la semana del Diagnóstico: % de respuestas con T1 'Not achieved' por categoría.
    devs es la salida de cumplimiento.normalizar_devoluciones. Más de la mitad → revisar el nivel con el entrenador."""
    cols = ["Academia", "Categoria", "Respuestas_T1", "T1_not_achieved_pct", "Revisar"]
    if devs is None or devs.empty or "objetivo_T1" not in devs.columns:
        return pd.DataFrame(columns=cols)
    d = devs[(devs["fecha_sesion"] >= desde) & (devs["fecha_sesion"] <= hasta)]
    filas = []
    for (aca, cat), g in d.groupby(["academia", "categoria"], sort=True):
        resp = g["objetivo_T1"].map(valor_en).str.lower()
        resp = resp[resp != ""]
        if resp.empty:
            continue
        pct = round(100 * (resp == "not achieved").mean())
        filas.append({"Academia": aca, "Categoria": cat, "Respuestas_T1": len(resp), "T1_not_achieved_pct": pct,
                      "Revisar": pct > 50})
    return pd.DataFrame(filas, columns=cols)
