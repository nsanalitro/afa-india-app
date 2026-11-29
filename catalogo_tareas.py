"""Catálogo de tareas (app/catalogo/tareas/*.json) → filas de la pestaña Planificacion.

El catálogo es contenido de referencia versionado en el repo. La fila que sale de acá es una COPIA CONGELADA:
si después se corrige la tarea en el catálogo, lo que ya se planificó o se envió no cambia.

    fila_planificacion("RB-05", ajustes={"espacio_m": [20, 20], "duracion_min": 12})
    problemas_tarea("RB-05")  -> lista de motivos que bloquean el envío (vacía si está lista)
"""
import json
from pathlib import Path

DIR_APP = Path(__file__).resolve().parent
DIR_TAREAS = DIR_APP / "catalogo" / "tareas"
DIR_IMG = DIR_APP / "catalogo" / "img"

# Rótulos (inglés: glosario_es_en.csv; lo que ve el entrenador va en inglés)
MOMENTOS = [("mcb", "In possession", "MCB"), ("msb", "Out of possession", "MSB"),
            ("trans_ofensiva", "Attacking transition", "Transición MSB → MCB"),
            ("trans_defensiva", "Defensive transition", "Transición MCB → MSB")]
ROT = {
    "en": {"tipo": "Task type", "jug": "Players", "esp": "Space", "dur": "Duration", "falta": "TBC",
           "var": "Variations"},
    "es": {"tipo": "Tipo de tarea", "jug": "Jugadores", "esp": "Espacio", "dur": "Duración", "falta": "a definir",
           "var": "Variantes"},
}


def cargar_tarea(tarea_id):
    with open(DIR_TAREAS / f"{tarea_id}.json", encoding="utf-8") as fh:
        return json.load(fh)


def _meta(t, aj, idioma):
    r = ROT[idioma]
    tipo = ((t.get("atributos_en") if idioma == "en" else t.get("atributos")) or {}).get("tipo_tarea")
    jug = aj.get("jugadores") or (t.get("jugadores") or {}).get("estructura")
    esp = aj.get("espacio_m") or t.get("espacio_m")
    dur = aj.get("duracion_min") or (t.get("duracion") or {}).get("total_min")
    partes = []
    if tipo:
        partes.append(f"{r['tipo']}: {tipo}")
    partes.append(f"{r['jug']}: {jug or r['falta']}")
    partes.append(f"{r['esp']}: {f'{esp[0]:g} × {esp[1]:g} m' if esp else r['falta']}")
    partes.append(f"{r['dur']}: {f'{dur:g} min' if dur else r['falta']}")
    return " · ".join(partes)


def _texto(t, aj, idioma):
    desarrollo = t.get(f"desarrollo_{idioma}") or ""
    variantes = t.get(f"variantes_{idioma}") or []
    nota = aj.get(f"nota_{idioma}")
    bloques = [_meta(t, aj, idioma), desarrollo]
    if variantes:
        bloques.append(f"{ROT[idioma]['var']}: " + " / ".join(variantes))
    if nota:
        bloques.append(nota)
    return "\n\n".join(b for b in bloques if b)


def _observar_en(t):
    qv = t.get("que_ver_en") or {}
    return "\n".join(f"{rot}: {qv[k].replace(chr(10), ' – ')}" for k, rot, _ in MOMENTOS if qv.get(k))


def _diagrama(t):
    if t.get("diagrama_modo") == "png":
        return {"modo": "png", "id": t["id"], "leyenda": t.get("leyenda_png_en") or []}
    if t.get("diagrama_modo") == "reportlab" and t.get("diagrama"):
        return {"modo": "reportlab", "spec": t["diagrama"]}
    return None


def problemas_tarea(tarea_id):
    """Motivos que impiden mandar la tarea a India. Vacía = se puede usar."""
    try:
        t = cargar_tarea(tarea_id)
    except FileNotFoundError:
        return [f"{tarea_id}: no está en el catálogo"]
    p = []
    if t.get("estado") != "lista_india":
        p.append(f"{tarea_id}: estado '{t.get('estado')}' (tiene que estar en lista_india)")
    if not (t.get("titulo_en") and t.get("desarrollo_en")):
        p.append(f"{tarea_id}: falta el inglés")
    d = _diagrama(t)
    if d is None:
        p.append(f"{tarea_id}: sin diagrama definido (diagrama_modo)")
    elif d["modo"] == "png" and not (DIR_IMG / f"{tarea_id}.png").exists():
        p.append(f"{tarea_id}: falta la imagen app/catalogo/img/{tarea_id}.png")
    elif d["modo"] == "reportlab":
        from diagramas import validar
        p += [f"{tarea_id}: diagrama — {e}" for e in validar(d["spec"])]
    return p


def fila_planificacion(tarea_id, ajustes=None):
    """Columnas de Planificacion que salen del catálogo (Titulo, Texto_ES, Texto_EN, Observar_EN, Diagrama)
    más Tarea_ID y Ajustes. El Diagrama va como JSON en texto (una celda admite 50.000 caracteres)."""
    t = cargar_tarea(tarea_id)
    aj = ajustes or {}
    return {
        "Tarea_ID": tarea_id,
        "Titulo": t.get("titulo_en") or t.get("titulo_es"),
        "Texto_ES": _texto(t, aj, "es"),
        "Texto_EN": _texto(t, aj, "en"),
        "Observar_EN": _observar_en(t),
        "Diagrama": json.dumps(_diagrama(t), ensure_ascii=False),
        "Ajustes": json.dumps(aj, ensure_ascii=False) if aj else "",
    }
