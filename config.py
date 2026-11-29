"""Constantes de la app AFA India."""
from datetime import date

# Sheet "AFA India - Base de datos" (carpeta AFA > INDIA del Drive de institutovelez).
# El id no es secreto; se puede sobrescribir con el secreto sheet.id.
SHEET_ID_DEFECTO = "1_6s67ouDvSMuM7JqEuRkGhLxh3YtRP2xNhOMjblYk_s"

FECHA_INICIO_DEFECTO = date(2026, 12, 15)
ZONA_HORARIA_DEFECTO = "Asia/Kolkata"
ZONA_NICO = "Europe/Madrid"

# Hitos de la hoja de ruta (v7). El estado se calcula solo por fecha.
HITOS = [
    (date(2026, 11, 27), "Relevamiento completo", "El director deportivo manda los datos de las academias."),
    (date(2026, 12, 2), "Demo del avance", "Se muestra la app a Nico."),
    (date(2026, 12, 7), "Base y planificación listas", "Empieza la capacitación con los entrenadores."),
    (date(2026, 12, 10), "Objetivo de la herramienta", "Fecha flexible: si no llega, los planes se envían después."),
    (date(2026, 12, 12), "Fin de la capacitación", "La capacitación va del 7 al 12/12."),
    (date(2026, 12, 15), "Inicio de la academia", "La semana 1 completa tiene que estar enviada antes."),
]
