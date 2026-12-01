"""M4: ficha de observación del Diagnóstico (datos inventados, sin Sheet)."""
from datetime import date

import pandas as pd

import diagnostico_nivel as dn

FICHA = dn.cargar_ficha()
ITEMS = dn.columnas_items(FICHA)


def _fichas(filas):
    """filas: [(academia, categoria, nombre, [15 respuestas en orden B1.1…B3.5])] → DataFrame como el del Form."""
    datos = []
    for aca, cat, nombre, resp in filas:
        d = {"Marca temporal": "21/12/2026 18:00:00", "Academy": aca, "Category": cat, "Your name": nombre,
             "Your email": f"{nombre.lower()}@x.in", dn.CONTEXTO["sesiones"]: "Session 1, Session 2, Session 3",
             dn.CONTEXTO["jugadores"]: "14", "What does the group find hardest?": "Receiving under pressure",
             "Anything else we should know about the group?": ""}
        d.update({col: r for (_b, _i, _t, col), r in zip(ITEMS, resp)})
        datos.append(d)
    return pd.DataFrame(datos)


S, O, R = "Sometimes", "Often", "Rarely"


def test_ficha_aprobada_tiene_15_conductas_y_umbrales():
    assert len(ITEMS) == 15
    assert FICHA["regla_nivel"]["umbrales"]["inicial_si_B1_menor_que"] == 1.0
    assert FICHA["regla_nivel"]["umbrales"]["buen_dominio_minimos"] == {"B1": 1.5, "B2": 1.0, "B3": 1.0}


def test_ejemplos_de_la_ficha():
    df = _fichas([
        ("K", "U10", "Ravi", [S] * 15),                                   # todo Sometimes → intermedio
        ("K", "U12", "Anil", [O, O, O, O, S] + [O, S, S, S, S] + [O, S, S, R, R]),  # B1 1,8 · B3 0,8 → intermedio
        ("K", "U8", "Priya", [S, S, S, R, R] + [O] * 10),                 # B1 0,6 → inicial
        ("K", "U14", "Sam", [O] * 15),                                    # todo Often → buen dominio
    ])
    res, det, avisos = dn.resumir(df, FICHA)
    assert avisos == []
    niveles = dict(zip(res["Categoria"], res["Nivel_sugerido"]))
    assert niveles == {"U10": "intermedio", "U12": "intermedio", "U8": "inicial", "U14": "buen_dominio"}
    u12 = res[res["Categoria"] == "U12"].iloc[0]
    assert (u12["B1"], u12["B2"], u12["B3"]) == (1.8, 1.2, 0.8)
    assert len(det[("K", "U12")]["items"]) == 15
    assert det[("K", "U12")]["abiertas"].iloc[0]["cuesta_mas"] == "Receiving under pressure"


def test_dos_entrenadores_se_promedian():
    df = _fichas([("K", "U12", "Ravi", [O] * 15), ("K", "U12", "Anil", [R] * 15)])
    res, _det, _ = dn.resumir(df, FICHA)
    fila = res.iloc[0]
    assert fila["Fichas"] == 2 and fila["Entrenadores"] == "Anil, Ravi"
    assert (fila["B1"], fila["B2"], fila["B3"]) == (1.0, 1.0, 1.0)
    assert fila["Nivel_sugerido"] == "intermedio"


def test_respuesta_rara_no_cuenta_y_avisa():
    resp = [O] * 15
    resp[0] = "Maybe"
    res, _det, avisos = dn.resumir(_fichas([("K", "U12", "Ravi", resp)]), FICHA)
    assert any("Maybe" in a for a in avisos)
    assert res.iloc[0]["B1"] == 2.0  # promedia las 4 conductas válidas del bloque


def test_columna_faltante_avisa():
    df = _fichas([("K", "U12", "Ravi", [O] * 15)]).drop(columns=[ITEMS[0][3]])
    _res, _det, avisos = dn.resumir(df, FICHA)
    assert avisos and "no tiene estas columnas" in avisos[0]


def test_sin_respuestas():
    res, det, avisos = dn.resumir(pd.DataFrame(), FICHA)
    assert res.empty and det == {} and avisos == []


def test_segunda_senal_t1():
    devs = pd.DataFrame([
        {"academia": "K", "categoria": "U12", "fecha_sesion": date(2026, 12, 15), "objetivo_T1": "Not achieved"},
        {"academia": "K", "categoria": "U12", "fecha_sesion": date(2026, 12, 17), "objetivo_T1": "Not achieved"},
        {"academia": "K", "categoria": "U12", "fecha_sesion": date(2026, 12, 19), "objetivo_T1": "Achieved"},
        {"academia": "K", "categoria": "U10", "fecha_sesion": date(2026, 12, 16), "objetivo_T1": "Partly"},
        {"academia": "K", "categoria": "U10", "fecha_sesion": date(2026, 12, 30), "objetivo_T1": "Not achieved"},
    ])
    s = dn.segunda_senal(devs, date(2026, 12, 15), date(2026, 12, 21))
    fila = s.set_index("Categoria")
    assert fila.loc["U12", "T1_not_achieved_pct"] == 67 and bool(fila.loc["U12", "Revisar"])
    assert fila.loc["U10", "Respuestas_T1"] == 1 and not bool(fila.loc["U10", "Revisar"])
