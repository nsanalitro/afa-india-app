# AFA India (app)

App de Streamlit para acompañar a los entrenadores de las academias de AFA Internacional en India. Es una app nueva y separada de la del club. La base de datos es el Google Sheet **AFA India - Base de datos** (carpeta AFA > INDIA del Drive).

## Qué hay hoy

| Pantalla | Qué hace |
|---|---|
| Inicio | Cuenta regresiva al inicio (15/12), hitos de la hoja de ruta y cantidades cargadas. |
| Relevamiento | Se cargan y editan las academias, las categorías y los entrenadores esperados, con validaciones. Antes de cada guardado respalda lo anterior en la pestaña `Respaldo` y después verifica releyendo el Sheet. Si el Sheet cambió mientras tenías la pantalla abierta, no pisa nada. |
| Planificación y envío (M1) | 1) Arma la semana de una categoría desde una plantilla del catálogo (`catalogo/planes/`), con los ajustes de jugadores, espacio y duración, y la guarda en `Planificacion`. 2) PDF por categoría con sus bloqueos. 3) Correo único al director con un PDF por categoría: vista previa, **envío de prueba obligatorio** y envío real con confirmación; queda registrado en `Envios`. |
| Devoluciones y cumplimiento (M2) | Calendario de sesiones (desde los días de cada categoría), cumplimiento del día (cumplió / tarde / no respondió, hasta las 23:59 hora de la academia) y alertas. Se guarda en `Calendario`, `Cumplimiento_Diario` y `Alertas`. Espera a que exista el formulario (pestaña `Devoluciones`). |
| Diagnóstico · nivel (M4) | Lee las fichas de observación del Diagnóstico (pestaña `Diagnostico`, segundo formulario). Promedia los bloques B1 control y pase, B2 1v1 y B3 espacio por categoría y sugiere el nivel: inicial, intermedio o buen dominio. Como segunda señal usa el % de T1 "Not achieved" del formulario diario de la semana 1. Muestra el detalle por conducta y lo que contestaron los entrenadores. La regla y los umbrales están en `catalogo/ficha_diagnostico_s1.json` (aprobados el 01/12). El nivel lo decide Nico. |
| Capacitación (M3) | Temas de los zooms con y sin fecha, estado (Pendiente, Programada, Hecha, Suspendida), link al material y a la grabación y tarea entre zooms. Resumen con el próximo zoom. Si la pestaña está vacía, trae el borrador de la capacitación de lanzamiento (no se guarda hasta apretar Guardar). |

**Bloqueos del envío (M1):** falta el link del formulario; falta el correo del director; una tarea no está en `lista_india` o le falta el inglés o el diagrama; **Players, Space o Duration en TBC o vacíos** (Nico, 29/11); hay menos días planificados que los que entrena la categoría; el paquete ya se envió. Una fila en estado «No se realiza» no bloquea.

Con esto están todos los módulos P0 de la hoja de ruta (M0 a M3). Sigue la hoja de ruta (`../Hoja_de_ruta_AFA_India.md`).

## Archivos

- `app.py`: entrada, acceso con contraseña y navegación.
- `paginas/`: una pantalla por archivo.
- `sheets_manager.py`: lectura y escritura del Sheet (gspread, cuenta de servicio).
- `esquema.py`: pestañas y columnas del Sheet. Es la única fuente de verdad; si cambia el Sheet, se cambia acá.
- `config.py`: id del Sheet, fecha de inicio y hitos.
- `verificar_conexion.py`: chequeo de solo lectura de la conexión y los encabezados.
- `catalogo/`: catálogo de tareas AFA (una tarea por JSON en `tareas/`, `indice.csv` para buscar, glosario ES→EN, imágenes reducidas de las tareas planificadas en `img/`). Lo arman los scripts de `../herramientas/kb/`; ver `../CLAUDE.md`.
- `catalogo_tareas.py`: pasa una tarea del catálogo a una fila de `Planificacion` (copia congelada) y dice qué bloquea su envío.
- `diagramas.py`: dibuja los diagramas redibujados (ReportLab).
- `planificacion.py`: lógica de M1 (plantilla → filas → plan por categoría → bloqueos → correo).
- `correo.py`: envío por SMTP de Gmail con los PDF adjuntos (secretos `[smtp]` y `[correo] prueba`).
- `calendario.py` y `cumplimiento.py`: lógica de M2 (calendario, cumplimiento diario y alertas).
- `diagnostico_nivel.py` y `paginas/nivel_diagnostico.py`: M4 (promedios por bloque y nivel sugerido por categoría).
- `capacitacion.py`: lógica de M3 (validaciones, resumen y borrador de la capacitación de lanzamiento).
- `paginas/planificacion_envio.py`, `paginas/devoluciones.py` y `paginas/zooms_capacitacion.py`: pantallas de M1, M2 y M3 (los nombres no repiten los de los módulos para que Python no los confunda).
- `tests/`: pruebas con datos inventados, sin Sheet ni correos: `python -m pytest -q tests`.
- `pdf_categoria.py`: PDF de la semana para una categoría, en inglés (M1). Vista previa sin tocar el Sheet: `python -I -X utf8 ..\herramientas\m1_vista_previa.py`.

## Correrla en esta PC

```
cd "C:\Users\nicol\Claude\Projects\AFA - INDIA\app"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Hace falta `.streamlit/secrets.toml` (ver `secrets.toml.example`). El archivo real no se sube a git. Para entrar a la app se usa la contraseña del secreto `auth.password`.

Para no copiar la llave de la cuenta de servicio, en la PC el secreto `local.credenciales_path` apunta al JSON que ya existe. En Streamlit Cloud se pega el contenido del JSON en el secreto `gcp_service_account`.

## Cuenta de servicio y cuotas

Hoy el Sheet está compartido como editor con `streamlit-control@afa-control-carga.iam.gserviceaccount.com`, la misma cuenta que usan las otras apps. Es provisorio: antes del lanzamiento conviene una cuenta propia de India.

La API de Sheets permite 60 lecturas por minuto por usuario y por proyecto, y esa cuota la comparten todas las apps que usen la misma cuenta. La app lee una pestaña por llamada y guarda el resultado 60 segundos (el botón «Actualizar datos» lo borra).

## Formularios bilingües (inglés + bengalí)

Pedido de Nico, 01/12/2026, para los entrenadores de West Bengal:
- Los títulos de las preguntas y las filas de las grillas quedan solo en inglés, porque son los encabezados del Sheet.
- El bengalí va en la descripción de cada pregunta y en las opciones ("Partly / আংশিক").
- La app toma siempre la parte en inglés (`esquema.valor_en`), así que las respuestas viejas, solo en inglés, siguen sirviendo.
- Los textos están en `catalogo/formularios_bilingue.json` y los términos en `catalogo/glosario_en_bn.csv`.
- La traducción es una propuesta: hay que revisarla con un hablante nativo antes del 15/12.
- **Cargado en los dos Forms el 01/12:** descripción del formulario, descripción de cada pregunta, opciones de las
  grillas y de las casillas de sesiones, error del email y mensaje de confirmación. Verificado con gspread: los
  encabezados del Sheet no cambiaron (`Devoluciones` 18 columnas, `Diagnostico` 24, ninguno con bengalí).

## Seguridad

- `secrets.toml`, `credenciales*.json` y `.venv` están en `.gitignore`.
- El repo es **público** por decisión de Nico (01/12): no se sube nada sensible (ni secretos, ni datos personales,
  ni credenciales).
- Las escrituras al Sheet son en modo RAW: un texto que empiece con `=` queda como texto, no como fórmula.
- No se guardan datos de jugadores, solo cantidades por categoría.

## Columnas nuevas del Sheet

`esquema.py` ya tiene `Tarea_ID` y `Ajustes` al final de `Planificacion` (29/11). El Sheet todavía no: mientras
falten, la pestaña se lee igual pero no se escribe. Se agregan con el botón de la pantalla de Planificación (solo
escribe la fila de encabezados) cuando Nico lo autorice. El foco de cada sesión va dentro de `Ajustes`.

## Pendiente

- ~~Deploy en Streamlit Cloud~~: hecho el 01/12 (https://afa-india-app.streamlit.app/, repo `nsanalitro/afa-india-app`,
  rama `main`, archivo `app.py`). Los Secrets los cargó Nico.
- Fechas y temas de los zooms posteriores al lanzamiento (los pasa Nico).
- Cuenta de servicio propia de India.
- Datos que faltan para enviar: relevamiento (categorías, días, espacios), link del formulario, correo del director,
  contraseña de aplicación propia ([smtp]) y destinatario de prueba ([correo] prueba).
- Formulario: **creado el 29/11** ("AFA India - Coach feedback", cuenta institutovelez, carpeta AFA > INDIA,
  link https://forms.gle/tj8jvxSXmVKaTQqh7, ya cargado en `Config`). Responde cualquiera con el link. Está vinculado
  a la pestaña `Devoluciones`.
  - Verificado con una respuesta de prueba: la marca de tiempo sale en la zona del Sheet (America/Los_Angeles) con
    el encabezado "Marca temporal" (la app acepta también "Timestamp"); la fecha sale día/mes/año.
  - Falta reemplazar las opciones provisorias de Academy y Category cuando llegue el relevamiento, y borrar la
    respuesta de prueba ("TEST - delete") antes del 15/12.
- Segundo formulario (M4), **creado el 29/11**: "AFA India - Diagnosis observation (week 1)",
  https://forms.gle/gEynqU4pEnYWzxmp8, con las respuestas en la pestaña `Diagnostico`.
  - Lo completa cada entrenador una vez por categoría, al cerrar la semana 1. Las conductas y la regla de nivel
    están en `catalogo/ficha_diagnostico_s1.json`.
  - Texto y umbrales aprobados por Nico el 01/12. La app ya lo lee (M4, pantalla "Diagnóstico · nivel").
    Las opciones de Academy y Category también son provisorias.
