"""Esquema del Sheet "AFA India - Base de datos": única fuente de verdad de pestañas y columnas.

La pestaña de devoluciones (respuestas del formulario) no está en TABS: la crea Google Forms al vincular el
formulario y se renombra "Devoluciones". Sus columnas dependen de las preguntas: ver FORM_COLUMNAS.
"""

TABS = {
    "Config": ["Clave", "Valor"],
    "Academias": ["Academia", "Director_Nombre", "Director_Email", "Zona_Horaria"],
    "Categorias": ["Academia", "Categoria", "Jugadores", "Entrenadores_Esperados", "Dias_Entrenamiento",
                   "Duracion_Sesion_Min", "Materiales", "Espacios"],
    "Entrenadores": ["ID", "Nombre", "Correo_Actual", "Correos_Anteriores", "Academia", "Categorias",
                     "Estado", "Primera_Respuesta", "Ultima_Respuesta"],
    # Tarea_ID y Ajustes (29/11/2026): vínculo con el catálogo y lo que se ajustó para esa sesión (JSON:
    # jugadores, espacio_m, duracion_min, foco_en). Van al final para que el Sheet viejo se siga leyendo.
    "Planificacion": ["Academia", "Fase", "Semana", "Dia", "Categoria", "Tarea", "Titulo", "Texto_ES",
                      "Texto_EN", "Observar_EN", "Diagrama", "Estado", "Tarea_ID", "Ajustes"],
    "Calendario": ["Fecha", "Academia", "Categoria", "Fase", "Semana", "Dia", "Estado"],
    "Envios": ["Paquete", "Academia", "Fase", "Semana", "Fecha_Hora", "Destinatarios", "Adjuntos", "Resultado"],
    "Cumplimiento_Diario": ["Fecha", "Academia", "Categoria", "Entrenador", "Estado", "Hora_Respuesta", "Objetivos"],
    "Alertas": ["Fecha", "Tipo", "Entrenador", "Detalle", "Estado"],
    "Capacitaciones": ["Fecha", "Tema", "Objetivo", "Material", "Grabacion", "Tarea_Entre_Zooms", "Estado"],
}

# Columnas agregadas al esquema que el Sheet todavía puede no tener. Mientras falten, la pestaña se lee igual
# (vacías) pero no se escribe: se agregan con un botón de la pantalla de Planificación cuando Nico lo autorice.
COLUMNAS_NUEVAS = {"Planificacion": ["Tarea_ID", "Ajustes"]}

# Columnas que se escriben como número (el resto se escribe como texto).
COLUMNAS_NUMERICAS = {"Categorias": ["Jugadores", "Duracion_Sesion_Min"]}

ESTADOS_ENTRENADOR = ["Esperado", "Activo", "Alerta", "Baja"]

# Capacitaciones.Estado (M3)
ESTADOS_CAPACITACION = ["Pendiente", "Programada", "Hecha", "Suspendida"]

# Planificacion.Estado
ESTADO_PLANIFICADA = "Planificada"
ESTADO_NO_SE_REALIZA = "No se realiza"  # la categoría no entrena ese día/semana: no bloquea el envío

# Cumplimiento_Diario.Estado (hoja de ruta, M2)
CUMPLIO, TARDE, NO_RESPONDIO = "Cumplió", "Respondió tarde", "No respondió"

# Alertas.Tipo (hoja de ruta, M2)
ALERTA_CORREO_NUEVO = "Correo nuevo para un entrenador conocido"
ALERTA_SIN_RESPUESTAS = "Entrenador esperado sin respuestas"
ALERTA_NO_REGISTRADO = "Respuesta de alguien no registrado"
ALERTA_SIN_SESION = "Respuesta que no coincide con ninguna sesión"

# Pestaña de respaldo: la app la crea sola y anota el contenido anterior antes de cada guardado.
TAB_RESPALDO = "Respaldo"
COLUMNAS_RESPALDO = ["Fecha_UTC", "Pestana", "Filas", "Contenido_JSON"]

# ------------------------------------------------------------------ formulario de devoluciones (M2)
TAB_DEVOLUCIONES = "Devoluciones"
# Fichas de observación del Diagnóstico (M4): la crea el segundo Google Form (29/11/2026). Columnas en
# catalogo/ficha_diagnostico_s1.json (diagnostico_nivel.columnas_items).
TAB_DIAGNOSTICO = "Diagnostico"
# Clave interna → título de la pregunta en el Google Form (hoja de ruta, sección 8). El formulario todavía no
# existe: cuando se cree, estos títulos tienen que coincidir (o se corrigen acá). Las grillas de Forms generan
# una columna por fila con el formato "Pregunta [T1]".
FORM_COLUMNAS = {
    "marca": "Timestamp",
    "fecha_sesion": "Date of the session",
    "academia": "Academy",
    "categoria": "Category",
    "nombre": "Your name",
    "correo": "Your email",
    "objetivo": "Was the objective achieved?",
    "comprension": "Did you understand the task well?",
    "diagrama": "Was the diagram clear?",
    "obstaculo": "If something was partly or not: what got in the way?",
    "funciono": "What worked well today?",
    "cambiaria": "What would you change next time?",
}
FORM_TAREAS = ["T1", "T2", "T3"]
# Google escribe el encabezado de la marca de tiempo en el idioma del Sheet: el de India (es_ES) dice "Marca temporal"
# (verificado al vincular el formulario el 29/11/2026). Se acepta cualquiera de estos.
FORM_MARCA_TITULOS = ("Timestamp", "Marca temporal", "Marca de tiempo")

# Opciones bilingües de los formularios (01/12/2026): "English / বাংলা" (ej. "Not achieved / অর্জিত হয়নি").
# Los títulos y las filas de las grillas siguen solo en inglés (son los encabezados del Sheet).
SEPARADOR_BILINGUE = " / "


def valor_en(texto) -> str:
    """Parte en inglés de una respuesta bilingüe: 'Partly / আংশিক' → 'Partly'. Las respuestas viejas, solo en inglés,
    quedan igual. En las casillas (varias opciones separadas por coma) traduce cada una: 'Session 1 / সেশন ১,
    Session 2 / সেশন ২' → 'Session 1, Session 2'."""
    partes = [p.split(SEPARADOR_BILINGUE)[0].strip() for p in str(texto or "").split(",")]
    return ", ".join(p for p in partes if p)
