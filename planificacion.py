"""Lógica de M1 (sin Streamlit): plantillas → filas de Planificacion → plan por categoría → PDF y correo.

Todo es testeable sin el Sheet (tests/test_m1_m2.py). La pantalla está en paginas/planificacion.py.
"""
import json
import re
from pathlib import Path

import pandas as pd

from catalogo_tareas import fila_planificacion, problemas_tarea
from esquema import ESTADO_NO_SE_REALIZA, ESTADO_PLANIFICADA, TABS
from pdf_categoria import bloqueos as bloqueos_pdf
from pdf_categoria import generar_pdf

DIR_PLANES = Path(__file__).resolve().parent / "catalogo" / "planes"
FASES_EN = {"Diagnóstico": "Diagnosis", "Diagnostico": "Diagnosis"}
COLS = TABS["Planificacion"]


# ------------------------------------------------------------------ plantillas
def listar_plantillas() -> dict[str, dict]:
    out = {}
    for p in sorted(DIR_PLANES.glob("*.json")):
        with open(p, encoding="utf-8") as fh:
            out[p.stem] = json.load(fh)
    return out


def filas_desde_plantilla(plantilla: dict, academia: str, categoria: str, ajustes: dict | None = None) -> pd.DataFrame:
    """Filas de Planificacion para una categoría. ajustes: {(dia, "T1"): {"jugadores": "4v2", "espacio_m": [20, 15],
    "duracion_min": 12}}. El foco de la sesión se guarda dentro de Ajustes (foco_en / foco_es)."""
    ajustes = ajustes or {}
    filas = []
    for s in plantilla["sesiones"]:
        for t in s["tareas"]:
            aj = {k: v for k, v in (ajustes.get((s["dia"], t["tarea"])) or {}).items() if v not in (None, "", [])}
            aj.update({"foco_en": s.get("foco_en", ""), "foco_es": s.get("foco_es", "")})
            f = fila_planificacion(t["id"], aj)
            filas.append({"Academia": academia, "Fase": plantilla["fase"], "Semana": str(plantilla["semana"]),
                          "Dia": str(s["dia"]), "Categoria": categoria, "Tarea": t["tarea"],
                          "Estado": ESTADO_PLANIFICADA, **f})
    return pd.DataFrame(filas, columns=COLS)


def reemplazar_semana(actual: pd.DataFrame, nuevas: pd.DataFrame) -> pd.DataFrame:
    """Planificacion completa: quita las filas de la misma academia/fase/semana/categoría y agrega las nuevas."""
    if actual.empty:
        return nuevas.reset_index(drop=True)
    claves = set(map(tuple, nuevas[["Academia", "Fase", "Semana", "Categoria"]].astype(str).values))
    mant = actual[~actual[["Academia", "Fase", "Semana", "Categoria"]].astype(str).apply(tuple, axis=1).isin(claves)]
    return pd.concat([mant, nuevas], ignore_index=True)[COLS]


# ------------------------------------------------------------------ de filas a plan / PDF
def semanas_disponibles(plan_df: pd.DataFrame) -> list[tuple[str, str, str]]:
    if plan_df.empty:
        return []
    return sorted(set(map(tuple, plan_df[["Academia", "Fase", "Semana"]].astype(str).values)))


def plan_categoria(plan_df: pd.DataFrame, academia, fase, semana, categoria, link) -> dict:
    """Plan para pdf_categoria a partir de las filas del Sheet (copias congeladas)."""
    df = plan_df[(plan_df["Academia"] == academia) & (plan_df["Fase"] == fase) & (plan_df["Semana"] == str(semana))
                 & (plan_df["Categoria"] == categoria) & (plan_df["Estado"] != ESTADO_NO_SE_REALIZA)]
    sesiones = []
    for dia, g in sorted(df.groupby("Dia"), key=lambda x: int(x[0]) if str(x[0]).isdigit() else 99):
        foco = ""
        for aj in g["Ajustes"]:
            try:
                foco = foco or json.loads(aj or "{}").get("foco_en", "")
            except json.JSONDecodeError:
                pass
        tareas = [{"tarea": r["Tarea"], "fila": r.to_dict()} for _, r in g.sort_values("Tarea").iterrows()]
        sesiones.append({"dia": dia, "foco_en": foco, "tareas": tareas})
    return {"academia": academia, "categoria": categoria, "fase_en": FASES_EN.get(fase, fase),
            "semana": semana, "link_formulario": link or None, "sesiones": sesiones}


def problemas_catalogo(plan: dict) -> list[str]:
    ids = {t["fila"].get("Tarea_ID") for s in plan["sesiones"] for t in s["tareas"]}
    return [p for i in sorted(x for x in ids if x) for p in problemas_tarea(i)]


def bloqueos_categoria(plan: dict, dias_esperados: int | None) -> list[str]:
    b = problemas_catalogo(plan) + bloqueos_pdf(plan)
    if not plan["sesiones"]:
        b.append("No hay sesiones planificadas para esta categoría")
    if dias_esperados and len(plan["sesiones"]) < dias_esperados:
        b.append(f"Hay {len(plan['sesiones'])} día(s) planificados y la categoría entrena {dias_esperados}")
    return b


def pdf_categoria(plan: dict) -> bytes:
    return generar_pdf(plan, problemas_catalogo(plan))


def nombre_pdf(plan: dict) -> str:
    base = f"AFA_India_Week{plan['semana']}_{plan['categoria']}"
    return re.sub(r"[^A-Za-z0-9_-]+", "_", base).strip("_") + ".pdf"


# ------------------------------------------------------------------ días esperados (relevamiento)
DIAS = {"mon": 0, "lun": 0, "tue": 1, "mar": 1, "wed": 2, "mie": 2, "mié": 2, "thu": 3, "jue": 3, "fri": 4,
        "vie": 4, "sat": 5, "sab": 5, "sáb": 5, "sun": 6, "dom": 6}


def dias_semana(texto: str) -> list[int]:
    """'Mon, Wed, Fri' / 'Lunes y Jueves' / 'Tue/Thu' → [0, 2, 4]. Lista vacía si no se entiende."""
    encontrados = []
    for palabra in re.findall(r"[A-Za-zÁÉÍÓÚáéíóú]+", (texto or "").lower()):
        d = DIAS.get(palabra[:3])
        if d is not None and d not in encontrados:
            encontrados.append(d)
    return sorted(encontrados)


# ------------------------------------------------------------------ paquete y correo
def paquete(academia, fase, semana) -> str:
    return f"{academia} | {fase} | Semana {semana}"


def ya_enviado(envios: pd.DataFrame, paq: str) -> bool:
    return (not envios.empty) and bool(((envios["Paquete"] == paq) & (envios["Resultado"] == "Enviado")).any())


def armar_correo(academia, fase, semana, planes: list[dict], link) -> tuple[str, str]:
    """Asunto y cuerpo (en inglés, corto: índice por categoría y link al formulario), para que el director lo reenvíe."""
    fase_en = FASES_EN.get(fase, fase)
    asunto = f"AFA Internacional · {academia} · Week {semana} · {fase_en} – training plans"
    lineas = ["Hello,", "",
              f"Attached are the training plans for week {semana} ({fase_en}), one PDF per category. "
              "Please forward each coach the PDF of their category.", ""]
    for p in planes:
        lineas.append(f"• {p['categoria']}: {len(p['sesiones'])} session(s) – {nombre_pdf(p)}")
    lineas += ["", f"After each session, coaches fill in the feedback form (about 3 minutes): {link or '[LINK PENDING]'}",
               "", "Thank you – we build this together.", "", "AFA Internacional"]
    return asunto, "\n".join(lineas)
