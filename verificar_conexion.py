"""Chequeo de solo lectura: abre el Sheet con las credenciales configuradas y compara pestañas y encabezados
con esquema.py. Se corre desde esta carpeta: python verificar_conexion.py"""
import logging
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))
logging.getLogger("streamlit").setLevel(logging.ERROR)

import sheets_manager as sm  # noqa: E402

try:
    libro = sm._libro()
    print("Sheet abierto:", libro.title)
    problemas = sm.verificar_esquema()
except Exception as e:  # noqa: BLE001
    print("ERROR:", e)
    sys.exit(1)

if problemas:
    print("Problemas con el esquema:")
    for p in problemas:
        print(" -", p)
    sys.exit(1)
print("OK: las", len(sm.TABS), "pestañas y sus encabezados coinciden con esquema.py.")
