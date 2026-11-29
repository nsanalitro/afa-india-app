"""PDF de la semana para UNA categoría (lo que se adjunta al correo, uno por categoría). Todo en inglés.

    generar_pdf(plan) -> bytes

plan = {
  "academia": "…", "categoria": "…", "fase_en": "Diagnosis", "semana": 1,
  "link_formulario": "https://…" | None,
  "sesiones": [{"dia": 1, "foco_en": "First touch and passing",
                "tareas": [{"tarea": "T1", "fila": <fila de Planificacion>}, …]}, …],
}
La fila es la de catalogo_tareas.fila_planificacion (o la que se lea del Sheet): el PDF usa solo esos datos
congelados. Si hay motivos que bloquean el envío (bloqueos), cada página lleva la marca "DRAFT – NOT FOR SENDING".
Fuente Helvetica (está en ReportLab y funciona igual en Streamlit Cloud).
"""
import io
import json
import re
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (Flowable, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

import diagramas
from catalogo_tareas import DIR_IMG

OSCURO, TINTA, GRIS, LINEA, ROJO = (HexColor("#17324D"), HexColor("#222222"), HexColor("#666666"),
                                    HexColor("#c9d3dd"), HexColor("#c0392b"))
F, FB, FI = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
E = {
    "h1": ParagraphStyle("h1", fontName=FB, fontSize=20, leading=24, textColor=OSCURO, spaceAfter=4),
    "h2": ParagraphStyle("h2", fontName=FB, fontSize=14, leading=18, textColor=OSCURO, spaceAfter=2),
    "h3": ParagraphStyle("h3", fontName=FB, fontSize=10.5, leading=13, textColor=OSCURO, spaceBefore=8, spaceAfter=3),
    "txt": ParagraphStyle("txt", fontName=F, fontSize=9.5, leading=12.5, textColor=TINTA),
    "meta": ParagraphStyle("meta", fontName=F, fontSize=8.8, leading=11.5, textColor=GRIS),
    "chico": ParagraphStyle("chico", fontName=F, fontSize=8.5, leading=11, textColor=TINTA),
    "cab": ParagraphStyle("cab", fontName=FB, fontSize=8.5, leading=11, textColor=white),
}
TEXTOS = {
    "intro": ("This is your plan for the week. After each session, please fill in the feedback form (about "
              "3 minutes): one quick check per task (T1, T2, T3). Your answers help us improve the tasks and the "
              "diagrams together. They are not an evaluation of you."),
    "form": "Feedback form", "link_falta": "Link pending", "como": "How it works", "puntos": "Coaching points",
    "clave": "Key", "sesion": "Session", "foco": "Focus", "semana": "Week", "borrador": "DRAFT – NOT FOR SENDING",
    "despues": "After the session: fill in the feedback form",
}
ANCHO = A4[0] - 2 * 42


def P(t, e="txt"):
    return Paragraph(escape(t or "").replace("\n", "<br/>"), E[e])


class _Diagrama(Flowable):
    def __init__(self, spec, w, h):
        super().__init__()
        self.spec, self.width, self.height = spec, w, h

    def draw(self):
        diagramas.dibujar(self.canv, self.spec, 0, 0, self.width, self.height, idioma="en")


DATOS_OBLIGATORIOS = ("Players", "Space", "Duration")


def datos_faltantes(texto_en):
    """Datos obligatorios de la línea de datos (primer párrafo de Texto_EN) que faltan o siguen en TBC."""
    meta = (texto_en or "").partition("\n\n")[0]
    faltan = []
    for rot in DATOS_OBLIGATORIOS:
        m = re.search(rf"{rot}:\s*([^·]*)", meta)
        if not m or m.group(1).strip() in ("", "TBC", "—", "-"):
            faltan.append(rot)
    return faltan


def bloqueos(plan):
    """Lo que impide mandar este PDF (además de lo que marque catalogo_tareas.problemas_tarea).
    Incluye el bloqueo pedido por Nico (29/11): Players, Space y Duration no pueden quedar en TBC ni vacíos."""
    b = []
    if not plan.get("link_formulario"):
        b.append("Falta el link del formulario (Config.link_formulario)")
    for s in plan["sesiones"]:
        for t in s["tareas"]:
            if not t["fila"].get("Texto_EN"):
                b.append(f"Día {s['dia']} {t['tarea']}: falta el texto en inglés")
            faltan = datos_faltantes(t["fila"].get("Texto_EN"))
            if faltan:
                b.append(f"Día {s['dia']} {t['tarea']} ({t['fila'].get('Tarea_ID', '')}): falta {', '.join(faltan)} (TBC)")
            if not t["fila"].get("Diagrama") or t["fila"]["Diagrama"] == "null":
                b.append(f"Día {s['dia']} {t['tarea']}: falta el diagrama")
    return b


def _diagrama(fila, w):
    d = json.loads(fila.get("Diagrama") or "null")
    if not d:
        return [P("(no diagram)", "meta")]
    if d["modo"] == "png":
        from PIL import Image as PIm
        ruta = DIR_IMG / f"{d['id']}.png"
        iw, ih = PIm.open(ruta).size
        out = [Image(str(ruta), width=w, height=w * ih / iw)]
        if d.get("leyenda"):
            out += [Spacer(1, 3), P(f"{TEXTOS['clave']}: " + " · ".join(d["leyenda"]), "meta")]
        return out
    return [_Diagrama(d["spec"], w, w * 0.56 + 26)]


def _bloque_tarea(sesion, t, link):
    fila = t["fila"]
    texto = fila.get("Texto_EN") or ""
    meta, _, cuerpo = texto.partition("\n\n")
    hist = [P(f"{TEXTOS['sesion']} {sesion['dia']} · {TEXTOS['foco']}: {sesion.get('foco_en', '')}", "meta"),
            P(f"{t['tarea']} · {fila.get('Titulo', '')}", "h2"), P(meta, "meta"), Spacer(1, 6)]
    hist += _diagrama(fila, ANCHO)
    hist += [P(TEXTOS["como"], "h3"), P(cuerpo)]
    if fila.get("Observar_EN"):
        hist += [P(TEXTOS["puntos"], "h3")]
        for linea in fila["Observar_EN"].split("\n"):
            rot, _, val = linea.partition(": ")
            hist.append(Paragraph(f"<b>{escape(rot)}:</b> {escape(val)}", E["txt"]))
    hist += [Spacer(1, 8), P(f"{TEXTOS['despues']}: {link or TEXTOS['link_falta']}", "meta")]
    return hist


def _portada(plan):
    link = plan.get("link_formulario")
    hist = [P("AFA Internacional · India", "meta"),
            P(f"{TEXTOS['semana']} {plan['semana']} · {plan.get('fase_en', '')}", "h1"),
            P(f"{plan.get('categoria', '')}  ·  {plan.get('academia', '')}", "h2"), Spacer(1, 6),
            P(TEXTOS["intro"]), Spacer(1, 10)]
    filas = [[P(TEXTOS["sesion"], "cab"), P(TEXTOS["foco"], "cab"), P("T1", "cab"), P("T2", "cab"), P("T3", "cab")]]
    for s in plan["sesiones"]:
        tit = {t["tarea"]: t["fila"].get("Titulo", "") for t in s["tareas"]}
        filas.append([P(str(s["dia"]), "chico"), P(s.get("foco_en", ""), "chico")] +
                     [P(tit.get(k, "—"), "chico") for k in ("T1", "T2", "T3")])
    tabla = Table(filas, colWidths=[54, 96, (ANCHO - 150) / 3, (ANCHO - 150) / 3, (ANCHO - 150) / 3])
    tabla.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), OSCURO), ("GRID", (0, 0), (-1, -1), 0.5, LINEA),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    caja = Table([[Paragraph(f"<b>{TEXTOS['form']}:</b> " + (escape(link) if link else
                             f"<font color='#c0392b'>{TEXTOS['link_falta']}</font>"), E["txt"])]],
                 colWidths=[ANCHO])
    caja.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, OSCURO), ("BACKGROUND", (0, 0), (-1, -1), HexColor("#eef2f6")),
                              ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return hist + [tabla, Spacer(1, 12), caja]


def generar_pdf(plan, bloqueos_extra=None):
    """Devuelve el PDF en bytes. bloqueos_extra: motivos de catalogo_tareas.problemas_tarea, si los hay."""
    hay_bloqueos = bool(bloqueos(plan) or bloqueos_extra)
    buf = io.BytesIO()
    titulo = f"Week {plan['semana']} – {plan.get('categoria', '')}"

    def pie(c, doc):
        c.saveState()
        c.setFont(F, 7.5)
        c.setFillColor(GRIS)
        c.drawString(42, 24, f"AFA Internacional · India · {titulo}")
        c.drawRightString(A4[0] - 42, 24, f"{doc.page}")
        if hay_bloqueos:
            c.setFont(FB, 9)
            c.setFillColor(ROJO)
            c.drawCentredString(A4[0] / 2, A4[1] - 24, TEXTOS["borrador"])
        c.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=42, rightMargin=42, topMargin=40, bottomMargin=42,
                            title=titulo, author="AFA Internacional")
    hist = _portada(plan)
    for s in plan["sesiones"]:
        for t in s["tareas"]:
            hist.append(PageBreak())
            hist.append(KeepTogether(_bloque_tarea(s, t, plan.get("link_formulario"))))
    doc.build(hist, onFirstPage=pie, onLaterPages=pie)
    return buf.getvalue()
