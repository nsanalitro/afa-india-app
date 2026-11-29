"""Dibujante de diagramas de tareas con ReportLab, con el estilo de muestras/Muestra_diagrama_tarea.pdf.

    dibujar(canvas, spec, x, y, w, h, idioma="en", leyenda=True)
    validar(spec) -> lista de errores (vacía si está bien)

El JSON (spec) es semántico: dice qué hay y dónde, no cómo se ve. Colores, grosores y leyenda salen de acá,
así todos los diagramas quedan iguales. Coordenadas con origen abajo a la izquierda del campo, x a lo ancho,
y hacia arriba. Si campo.medidas == "m" son metros; si es null, son unidades proporcionales al original
(la ficha no trae medidas) y el diagrama no muestra dimensiones.

spec = {
  "v": 1,
  "campo": {"w": 30, "h": 20, "medidas": "m" | null, "borde": true},
  "zonas":  [{"x": 0, "y": 0, "w": 10, "h": 20, "t": "linea" | "punteada" | "sombra"}],
  "lineas": [{"x1": 15, "y1": 0, "x2": 15, "y2": 20, "t": "llena" | "punteada"}],
  "el": [
    {"id": "A1", "t": "jug", "eq": "A" | "B" | "C" | "GK", "x": 5, "y": 5, "n": "1"},   # C = comodín
    {"t": "balon" | "cono" | "plato" | "pica" | "maniqui", "x": 6, "y": 5},
    {"t": "miniarco" | "arco", "x": 30, "y": 10, "ancho": 3, "mira": "izq" | "der" | "arr" | "abj"}
  ],
  "acc": [{"t": "pase" | "mov" | "cond" | "tiro", "de": "A1" | [x, y], "a": "A2" | [x, y], "curva": [x, y]}],
  "notas": "texto libre para la revisión (no se dibuja)"
}
"""
import math

from reportlab.lib.colors import HexColor, white

C = {
    "cesped1": HexColor("#3e9a4a"), "cesped2": HexColor("#43a350"), "A": HexColor("#1f5fbf"),
    "B": HexColor("#d62f2f"), "C": HexColor("#f2c230"), "GK": HexColor("#e6e6e6"), "mov_A": HexColor("#ffd23f"),
    "mov_B": HexColor("#f7a8b8"), "cono": HexColor("#ff8c1a"), "plato": HexColor("#ffffff"),  # blancos (Nico, 29/11): no se confunden con el equipo rojo
    "maniqui": HexColor("#ffcc33"), "oscuro": HexColor("#17324D"), "tinta": HexColor("#333333"),
}
TXT = {
    "en": {"A": "Team A", "B": "Team B", "C": "Joker", "GK": "Goalkeeper", "pase": "Pass", "mov": "Player movement",
           "cond": "Running with the ball", "tiro": "Shot", "cono": "Cone", "plato": "Flat marker", "pica": "Pole",
           "maniqui": "Mannequin", "miniarco": "Mini goal", "arco": "Goal", "balon": "Ball"},
    "es": {"A": "Equipo A", "B": "Equipo B", "C": "Comodín", "GK": "Arquero", "pase": "Pase", "mov": "Movimiento",
           "cond": "Conducción", "tiro": "Remate", "cono": "Cono", "plato": "Plato", "pica": "Pica",
           "maniqui": "Maniquí", "miniarco": "Mini arco", "arco": "Arco", "balon": "Balón"},
}
TIPOS_EL = {"jug", "balon", "cono", "plato", "pica", "maniqui", "miniarco", "arco"}
TIPOS_ACC = {"pase", "mov", "cond", "tiro"}
FUENTE, FUENTE_B = "Helvetica", "Helvetica-Bold"


def validar(spec):
    err = []
    campo = spec.get("campo") or {}
    W, H = campo.get("w"), campo.get("h")
    if not (isinstance(W, (int, float)) and isinstance(H, (int, float)) and W > 0 and H > 0):
        return ["campo.w y campo.h tienen que ser números positivos"]
    m = 0.15 * max(W, H)
    ids = {}
    for i, e in enumerate(spec.get("el", [])):
        if e.get("t") not in TIPOS_EL:
            err.append(f"el[{i}]: tipo desconocido {e.get('t')}")
        if not (-m <= e.get("x", -1e9) <= W + m and -m <= e.get("y", -1e9) <= H + m):
            err.append(f"el[{i}] ({e.get('id') or e.get('t')}): fuera del campo")
        if e.get("t") == "jug" and e.get("eq") not in ("A", "B", "C", "GK"):
            err.append(f"el[{i}]: equipo inválido {e.get('eq')}")
        if e.get("id"):
            if e["id"] in ids:
                err.append(f"id repetido: {e['id']}")
            ids[e["id"]] = e
    for i, a in enumerate(spec.get("acc", [])):
        if a.get("t") not in TIPOS_ACC:
            err.append(f"acc[{i}]: tipo desconocido {a.get('t')}")
        for k in ("de", "a"):
            v = a.get(k)
            if isinstance(v, str) and v not in ids:
                err.append(f"acc[{i}].{k}: no existe el id {v}")
            elif not isinstance(v, (str, list)):
                err.append(f"acc[{i}].{k}: falta")
    return err


class _Lienzo:
    """Convierte unidades del campo a puntos dentro del rectángulo pedido."""

    def __init__(self, spec, x, y, w, h):
        self.W, self.H = spec["campo"]["w"], spec["campo"]["h"]
        self.mu = 0.06 * max(self.W, self.H)
        tw, th = self.W + 2 * self.mu, self.H + 2 * self.mu
        self.s = min(w / tw, h / th)
        self.x0 = x + (w - tw * self.s) / 2
        self.y0 = y + (h - th * self.s) / 2
        self.ox, self.oy = self.x0 + self.mu * self.s, self.y0 + self.mu * self.s
        self.tw, self.th = tw * self.s, th * self.s
        self.R = max(6.0, min(13.0, 0.042 * min(self.W, self.H) * self.s))

    def p(self, xu, yu):
        return self.ox + xu * self.s, self.oy + yu * self.s


def _flecha(c, x1, y1, x2, y2, color, tam):
    ang = math.atan2(y2 - y1, x2 - x1)
    pts = [(x2, y2), (x2 - tam * math.cos(ang - 0.42), y2 - tam * math.sin(ang - 0.42)),
           (x2 - tam * math.cos(ang + 0.42), y2 - tam * math.sin(ang + 0.42))]
    c.setFillColor(color)
    path = c.beginPath()
    path.moveTo(*pts[0])
    for q in pts[1:]:
        path.lineTo(*q)
    path.close()
    c.drawPath(path, stroke=0, fill=1)


def _punto(L, v, ids):
    if isinstance(v, str):
        e = ids[v]
        return L.p(e["x"], e["y"]), e
    return L.p(*v), None


def _accion(c, L, a, ids):
    (x1, y1), e1 = _punto(L, a["de"], ids)
    (x2, y2), e2 = _punto(L, a["a"], ids)
    q = L.p(*a["curva"]) if a.get("curva") else None
    R = L.R
    # Recortar los extremos para no tapar al jugador
    hacia1 = q or (x2, y2)
    d1 = math.hypot(hacia1[0] - x1, hacia1[1] - y1) or 1
    if e1 and e1["t"] == "jug":
        x1, y1 = x1 + (hacia1[0] - x1) / d1 * R * 1.15, y1 + (hacia1[1] - y1) / d1 * R * 1.15
    desde2 = q or (x1, y1)
    d2 = math.hypot(x2 - desde2[0], y2 - desde2[1]) or 1
    if e2 and e2["t"] in ("jug", "miniarco", "arco"):
        x2, y2 = x2 - (x2 - desde2[0]) / d2 * R * 1.25, y2 - (y2 - desde2[1]) / d2 * R * 1.25
    t = a["t"]
    eq = (e1 or {}).get("eq", "A")
    color = white if t in ("pase", "cond", "tiro") else (C["mov_B"] if eq == "B" else C["mov_A"])
    tam = R * 0.75
    # Terminar la línea un poco antes de la punta
    desde2 = q or (x1, y1)
    d2 = math.hypot(x2 - desde2[0], y2 - desde2[1]) or 1
    xf, yf = x2 - (x2 - desde2[0]) / d2 * tam * 0.6, y2 - (y2 - desde2[1]) / d2 * tam * 0.6
    c.saveState()
    c.setStrokeColor(color)
    c.setLineWidth(2.2 if t == "tiro" else 1.6)
    c.setLineCap(1)
    if t == "pase":
        c.setDash([4, 3])
    path = c.beginPath()
    path.moveTo(x1, y1)
    if t == "cond" and not q:
        largo = math.hypot(xf - x1, yf - y1)
        ux, uy = (xf - x1) / largo, (yf - y1) / largo
        n = max(8, int(largo / 2))
        onda = R * 1.3
        for i in range(1, n + 1):
            s = largo * i / n
            amp = R * 0.28 * math.sin(2 * math.pi * s / onda) if s < largo - onda * 0.5 else 0
            path.lineTo(x1 + ux * s - uy * amp, y1 + uy * s + ux * amp)
    elif q:
        c1 = (x1 + 2 / 3 * (q[0] - x1), y1 + 2 / 3 * (q[1] - y1))
        c2 = (xf + 2 / 3 * (q[0] - xf), yf + 2 / 3 * (q[1] - yf))
        path.curveTo(c1[0], c1[1], c2[0], c2[1], xf, yf)
    else:
        path.lineTo(xf, yf)
    c.drawPath(path, stroke=1, fill=0)
    c.setDash()
    _flecha(c, desde2[0], desde2[1], x2, y2, color, tam)
    c.restoreState()


def _arco(c, L, e):
    x, y = L.p(e["x"], e["y"])
    a = e.get("ancho", 3) * L.s
    d = a * (0.35 if e["t"] == "miniarco" else 0.22)
    mira = e.get("mira", "izq")
    # Marco en "U": la boca queda del lado hacia donde mira
    if mira in ("izq", "der"):
        sx = 1 if mira == "izq" else -1
        pts = [(x, y - a / 2), (x + sx * d, y - a / 2), (x + sx * d, y + a / 2), (x, y + a / 2)]
        rect = (min(x, x + sx * d), y - a / 2, d, a)
    else:
        sy = 1 if mira == "abj" else -1
        pts = [(x - a / 2, y), (x - a / 2, y + sy * d), (x + a / 2, y + sy * d), (x + a / 2, y)]
        rect = (x - a / 2, min(y, y + sy * d), a, d)
    c.saveState()
    c.setFillColor(white)
    c.setFillAlpha(0.35)
    c.rect(*rect, stroke=0, fill=1)
    c.setFillAlpha(1)
    c.setStrokeColor(white)
    c.setLineWidth(1.6)
    path = c.beginPath()
    path.moveTo(*pts[0])
    for q in pts[1:]:
        path.lineTo(*q)
    c.drawPath(path, stroke=1, fill=0)
    c.restoreState()


def _elemento(c, L, e):
    x, y = L.p(e["x"], e["y"])
    R, t = L.R, e["t"]
    c.saveState()
    if t == "jug":
        eq = e.get("eq", "A")
        c.setFillColor(C[eq])
        c.setStrokeColor(white)
        c.setLineWidth(1.4)
        c.circle(x, y, R, stroke=1, fill=1)
        etiqueta = "GK" if eq == "GK" else e.get("n", "")
        if etiqueta:
            c.setFillColor(C["tinta"] if eq in ("C", "GK") else white)
            tam = R * (0.78 if eq == "GK" else 1.0)
            c.setFont(FUENTE_B, tam)
            c.drawCentredString(x, y - tam * 0.36, etiqueta)
    elif t == "balon":
        c.setFillColor(white)
        c.setStrokeColor(C["tinta"])
        c.setLineWidth(0.9)
        c.circle(x, y, R * 0.45, stroke=1, fill=1)
    elif t == "cono":
        lado = R * 1.3
        c.setFillColor(C["cono"])
        c.setStrokeColor(white)
        c.setLineWidth(0.9)
        path = c.beginPath()
        path.moveTo(x - lado / 2, y - lado * 0.4)
        path.lineTo(x + lado / 2, y - lado * 0.4)
        path.lineTo(x, y + lado * 0.5)
        path.close()
        c.drawPath(path, stroke=1, fill=1)
    elif t == "plato":
        c.setFillColor(C["plato"])
        c.setStrokeColor(HexColor("#4a4a4a"))
        c.setLineWidth(0.6)
        c.ellipse(x - R * 0.55, y - R * 0.3, x + R * 0.55, y + R * 0.3, stroke=1, fill=1)
    elif t == "pica":
        c.setFillColor(C["maniqui"])
        c.setStrokeColor(C["tinta"])
        c.setLineWidth(0.8)
        c.circle(x, y, R * 0.3, stroke=1, fill=1)
    elif t == "maniqui":
        c.setFillColor(C["maniqui"])
        c.setStrokeColor(C["tinta"])
        c.setLineWidth(0.9)
        c.roundRect(x - R * 0.42, y - R * 0.9, R * 0.84, R * 1.8, R * 0.4, stroke=1, fill=1)
        c.circle(x, y + R * 0.95, R * 0.32, stroke=1, fill=1)
    elif t in ("miniarco", "arco"):
        _arco(c, L, e)
    c.restoreState()


def _cesped(c, L, campo):
    n = 10
    ancho = L.tw / n
    for i in range(n):
        c.setFillColor(C["cesped1"] if i % 2 == 0 else C["cesped2"])
        c.rect(L.x0 + i * ancho, L.y0, ancho + 0.3, L.th, stroke=0, fill=1)
    if campo.get("borde", True):
        c.setStrokeColor(white)
        c.setLineWidth(1.4)
        c.rect(L.ox, L.oy, L.W * L.s, L.H * L.s, stroke=1, fill=0)


def _zonas_y_lineas(c, L, spec):
    for z in spec.get("zonas", []):
        x, y = L.p(z["x"], z["y"])
        w, h = z["w"] * L.s, z["h"] * L.s
        c.saveState()
        if z.get("t") == "sombra":
            c.setFillColor(white)
            c.setFillAlpha(0.16)
            c.rect(x, y, w, h, stroke=0, fill=1)
        else:
            c.setStrokeColor(white)
            c.setLineWidth(1.3)
            if z.get("t") == "punteada":
                c.setDash([5, 4])
            c.rect(x, y, w, h, stroke=1, fill=0)
        c.restoreState()
    for ln in spec.get("lineas", []):
        c.saveState()
        c.setStrokeColor(white)
        c.setLineWidth(1.3)
        if ln.get("t") == "punteada":
            c.setDash([5, 4])
        c.line(*L.p(ln["x1"], ln["y1"]), *L.p(ln["x2"], ln["y2"]))
        c.restoreState()


def _leyenda(c, spec, x, y, w, idioma, R):
    tx = TXT[idioma]
    cuenta = {}
    for e in spec.get("el", []):
        k = e.get("eq") if e["t"] == "jug" else e["t"]
        cuenta[k] = cuenta.get(k, 0) + 1
    items = [(k, f"{tx[k]} ({cuenta[k]})") for k in ("A", "B", "C", "GK") if k in cuenta]
    acc = {a["t"] for a in spec.get("acc", [])}
    items += [(k, tx[k]) for k in ("pase", "mov", "cond", "tiro") if k in acc]
    items += [(k, tx[k]) for k in ("cono", "plato", "pica", "maniqui", "miniarco", "arco") if k in cuenta]
    r = min(R, 5.5)
    cx, cy = x, y + 6
    c.setFont(FUENTE, 7.5)
    for k, etiqueta in items:
        ancho = 3.2 * r + c.stringWidth(etiqueta, FUENTE, 7.5) + 12
        if cx + ancho > x + w:
            cx, cy = x, cy - 13
        c.saveState()
        if k in ("A", "B", "C", "GK"):
            c.setFillColor(C[k])
            c.setStrokeColor(C["tinta"] if k == "GK" else C[k])
            c.circle(cx + r, cy + 2.5, r, stroke=1, fill=1)
        elif k in ("pase", "mov", "cond", "tiro"):
            c.setStrokeColor(C["tinta"] if k != "mov" else HexColor("#d4a600"))
            c.setLineWidth(2.6 if k == "tiro" else 1.5)
            if k == "pase":
                c.setDash([3, 2])
            if k == "cond":
                path = c.beginPath()
                path.moveTo(cx, cy + 2.5)
                for i in range(1, 13):
                    path.lineTo(cx + 3 * r * i / 12, cy + 2.5 + 1.6 * math.sin(i * math.pi / 2))
                c.drawPath(path, stroke=1, fill=0)
            else:
                c.line(cx, cy + 2.5, cx + 3 * r, cy + 2.5)
        else:
            mini = {"cono": C["cono"], "plato": C["plato"], "pica": C["maniqui"], "maniqui": C["maniqui"]}
            c.setFillColor(mini.get(k, HexColor("#bbbbbb")))
            c.setStrokeColor(C["tinta"])
            c.rect(cx + r * 0.4, cy, r * 1.2, r * 1.2, stroke=1, fill=1)
        c.restoreState()
        c.setFillColor(C["tinta"])
        c.drawString(cx + 3.2 * r + 3, cy, etiqueta)
        cx += ancho


def dibujar(c, spec, x, y, w, h, idioma="en", leyenda=True):
    """Dibuja el diagrama dentro de (x, y, w, h), en puntos. Si leyenda, la reserva abajo (26 pt)."""
    errores = validar(spec)
    if errores:
        raise ValueError("; ".join(errores))
    alto_ley = 26 if leyenda else 0
    L = _Lienzo(spec, x, y + alto_ley, w, h - alto_ley)
    c.saveState()
    _cesped(c, L, spec["campo"])
    _zonas_y_lineas(c, L, spec)
    ids = {e["id"]: e for e in spec.get("el", []) if e.get("id")}
    for e in spec.get("el", []):
        if e["t"] in ("miniarco", "arco", "cono", "plato", "pica", "maniqui"):
            _elemento(c, L, e)
    for a in spec.get("acc", []):
        _accion(c, L, a, ids)
    for e in spec.get("el", []):
        if e["t"] in ("jug", "balon"):
            _elemento(c, L, e)
    c.restoreState()
    if leyenda:
        _leyenda(c, spec, L.x0, y + 4, L.tw, idioma, L.R)
