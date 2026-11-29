"""Envío del correo semanal por SMTP de Gmail (contraseña de aplicación), con un PDF adjunto por categoría.

Las credenciales van en los secretos de la app (nunca en el Sheet ni en el chat):
    [smtp]
    email = "cuenta@afa-internacional.com"
    app_password = "…"            # contraseña de aplicación propia de la app de India
    [correo]
    prueba = "tu-correo@…"        # destinatario del envío de prueba (obligatorio antes del envío real)

El correo sale solo cuando Nico aprieta el botón en la pantalla de Planificación.
"""
import smtplib
from email.message import EmailMessage


def credenciales(secrets) -> tuple[str, str]:
    try:
        smtp = secrets["smtp"]
        return smtp["email"], smtp["app_password"]
    except (KeyError, FileNotFoundError):
        raise RuntimeError("Faltan las credenciales SMTP en los secretos ([smtp] email y app_password).") from None


def construir(remitente: str, destinatarios: list[str], asunto: str, cuerpo: str,
              adjuntos: list[tuple[str, bytes]]) -> EmailMessage:
    if not destinatarios:
        raise ValueError("No hay destinatarios")
    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = remitente
    msg["To"] = ", ".join(destinatarios)
    msg.set_content(cuerpo)
    for nombre, datos in adjuntos:
        msg.add_attachment(datos, maintype="application", subtype="pdf", filename=nombre)
    return msg


def enviar(secrets, destinatarios: list[str], asunto: str, cuerpo: str, adjuntos: list[tuple[str, bytes]]) -> None:
    remitente, clave = credenciales(secrets)
    msg = construir(remitente, destinatarios, asunto, cuerpo, adjuntos)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(remitente, clave)
        server.send_message(msg)
