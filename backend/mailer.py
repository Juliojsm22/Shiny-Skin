"""
Servicio de envío de correos electrónicos para SISCO – Shiny Skin
(100% biblioteca estándar de Python: smtplib + email.mime + urllib.request).

Soporta automáticamente cualquiera de estos 3 proveedores vía variables de entorno:
  1. Resend HTTPS API (puerto 443, ideal en Render): RESEND_API_KEY + MAIL_FROM
  2. Brevo HTTPS API  (puerto 443, gratis 300/día):  BREVO_API_KEY + MAIL_FROM
  3. SMTP estándar (ej. Gmail con App Password):     SMTP_USER + SMTP_PASSWORD
     (opcionales: SMTP_HOST=smtp.gmail.com, SMTP_PORT=587 o 465, MAIL_FROM)
"""

import json
import os
import smtplib
import ssl
import urllib.error
import urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape as _html_esc


def get_mail_provider_status() -> dict:
    """Devuelve el estado actual de configuración de correo (sin exponer secretos)."""
    resend_key = (os.getenv('RESEND_API_KEY') or '').strip()
    brevo_key = (os.getenv('BREVO_API_KEY') or '').strip()
    smtp_user = (os.getenv('SMTP_USER') or '').strip()
    smtp_pass = (os.getenv('SMTP_PASSWORD') or '').strip()
    smtp_host = (os.getenv('SMTP_HOST') or 'smtp.gmail.com').strip()
    smtp_port = int(os.getenv('SMTP_PORT') or 587)
    mail_from = (os.getenv('MAIL_FROM') or smtp_user or '').strip()

    if resend_key:
        return {
            'configured': True,
            'provider': 'resend',
            'label': 'Resend API (HTTPS)',
            'sender': mail_from or 'onboarding@resend.dev',
        }
    if brevo_key and mail_from:
        return {
            'configured': True,
            'provider': 'brevo',
            'label': 'Brevo API (HTTPS)',
            'sender': mail_from,
        }
    if smtp_user and smtp_pass:
        return {
            'configured': True,
            'provider': 'smtp',
            'label': f'SMTP ({smtp_host}:{smtp_port})',
            'sender': mail_from or smtp_user,
        }
    return {
        'configured': False,
        'provider': 'no_configurado',
        'label': 'No configurado aún',
        'sender': mail_from or None,
    }


def _send_via_resend(to_email: str, subject: str, html_body: str, text_body: str) -> tuple[bool, str, str]:
    api_key = (os.getenv('RESEND_API_KEY') or '').strip()
    sender = (os.getenv('MAIL_FROM') or 'Shiny Skin <onboarding@resend.dev>').strip()
    payload = json.dumps({
        'from': sender,
        'to': [to_email],
        'subject': subject,
        'html': html_body,
        'text': text_body,
    }).encode('utf-8')
    req = urllib.request.Request(
        'https://api.resend.com/emails',
        data=payload,
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
            'User-Agent': 'SISCO-ShinySkin/2.1',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if 200 <= resp.status < 300:
                return True, 'resend', 'Correo enviado vía Resend API'
            return False, 'resend', f'Resend respondió HTTP {resp.status}'
    except urllib.error.HTTPError as e:
        detail = e.read().decode('utf-8', errors='ignore')[:180]
        return False, 'resend', f'Error Resend HTTP {e.code}: {detail}'
    except Exception as exc:
        return False, 'resend', f'Error de red Resend: {exc}'


def _send_via_brevo(to_email: str, subject: str, html_body: str, text_body: str) -> tuple[bool, str, str]:
    api_key = (os.getenv('BREVO_API_KEY') or '').strip()
    raw_from = (os.getenv('MAIL_FROM') or '').strip()
    sender_name = (os.getenv('MAIL_FROM_NAME') or 'Shiny Skin').strip()
    sender_email = raw_from
    if '<' in raw_from and '>' in raw_from:
        sender_name = raw_from.split('<')[0].strip().strip('"') or sender_name
        sender_email = raw_from.split('<')[1].split('>')[0].strip()

    payload = json.dumps({
        'sender': {'name': sender_name, 'email': sender_email},
        'to': [{'email': to_email}],
        'subject': subject,
        'htmlContent': html_body,
        'textContent': text_body,
    }).encode('utf-8')
    req = urllib.request.Request(
        'https://api.brevo.com/v3/smtp/email',
        data=payload,
        headers={
            'api-key': api_key,
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if 200 <= resp.status < 300:
                return True, 'brevo', 'Correo enviado vía Brevo API'
            return False, 'brevo', f'Brevo respondió HTTP {resp.status}'
    except urllib.error.HTTPError as e:
        detail = e.read().decode('utf-8', errors='ignore')[:180]
        return False, 'brevo', f'Error Brevo HTTP {e.code}: {detail}'
    except Exception as exc:
        return False, 'brevo', f'Error de red Brevo: {exc}'


def _send_via_smtp(to_email: str, subject: str, html_body: str, text_body: str) -> tuple[bool, str, str]:
    host = (os.getenv('SMTP_HOST') or 'smtp.gmail.com').strip()
    port = int(os.getenv('SMTP_PORT') or 587)
    user = (os.getenv('SMTP_USER') or '').strip()
    password = (os.getenv('SMTP_PASSWORD') or '').strip()
    sender = (os.getenv('MAIL_FROM') or f'Shiny Skin <{user}>').strip()

    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = sender
    msg['To'] = to_email
    msg.attach(MIMEText(text_body, 'plain', 'utf-8'))
    msg.attach(MIMEText(html_body, 'html', 'utf-8'))

    try:
        ctx = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=15, context=ctx) as server:
                server.login(user, password)
                server.sendmail(user, [to_email], msg.as_string())
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.ehlo()
                server.starttls(context=ctx)
                server.ehlo()
                server.login(user, password)
                server.sendmail(user, [to_email], msg.as_string())
        return True, 'smtp', f'Correo enviado vía SMTP ({host})'
    except Exception as exc:
        return False, 'smtp', f'Error SMTP ({host}:{port}): {str(exc)[:180]}'


def send_email(to_email: str, subject: str, html_body: str, text_body: str) -> tuple[bool, str, str]:
    """Envía un correo usando el proveedor configurado. Devuelve (ok, proveedor, detalle)."""
    status = get_mail_provider_status()
    if not status['configured']:
        return False, 'no_configurado', 'Falta configurar SMTP_USER/SMTP_PASSWORD, BREVO_API_KEY o RESEND_API_KEY en Render.'

    provider = status['provider']
    if provider == 'resend':
        return _send_via_resend(to_email, subject, html_body, text_body)
    if provider == 'brevo':
        return _send_via_brevo(to_email, subject, html_body, text_body)
    return _send_via_smtp(to_email, subject, html_body, text_body)


def send_recovery_code_email(to_email: str, nombre: str, code: str, expires_minutes: int = 15) -> tuple[bool, str, str]:
    """Envía el correo con código de 6 dígitos para recuperación de cuenta Club Shiny."""
    first_name = _html_esc((nombre or 'Clienta').split()[0])
    code_spaced = f'{code[:3]} {code[3:]}' if len(code) == 6 else code
    subject = f'Tu código de recuperación Shiny Skin: {code}'

    text_body = (
        f'Hola {(nombre or "Clienta").split()[0]},\n\n'
        f'Recibimos una solicitud para restablecer la contraseña de tu cuenta en Shiny Skin (Club Shiny Points).\n\n'
        f'Tu código de verificación es: {code}\n'
        f'Este código vence en {expires_minutes} minutos y solo puede usarse una vez.\n\n'
        f'Si no solicitaste este cambio, puedes ignorar este correo de forma segura.\n\n'
        f'— Equipo Shiny Skin Nicaragua'
    )

    html_body = f"""<!DOCTYPE html>
<html lang="es">
<body style="margin:0;padding:0;background:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <div style="max-width:520px;margin:28px auto;background:#ffffff;border-radius:20px;overflow:hidden;border:1px solid #dbeafe;box-shadow:0 12px 30px rgba(16,50,82,0.1);">
    <div style="background:linear-gradient(135deg,#103252,#256399);padding:26px 28px;text-align:center;">
      <div style="font-size:12px;letter-spacing:2px;text-transform:uppercase;color:#bae6fd;font-weight:700;">✨ SHINY SKIN · CLUB SHINY</div>
      <h1 style="margin:8px 0 0;font-size:22px;color:#ffffff;font-weight:800;">Recuperación de cuenta</h1>
    </div>
    <div style="padding:28px;color:#1e293b;line-height:1.6;font-size:15px;">
      <p style="margin:0 0 14px;">Hola <strong>{first_name}</strong>,</p>
      <p style="margin:0 0 20px;">Recibimos una solicitud para crear una nueva contraseña en tu cuenta de <strong>Shiny Skin</strong>. Ingresa este código en la página para continuar:</p>
      <div style="background:#f0f7ff;border:2px dashed #3b82b6;border-radius:16px;padding:20px;text-align:center;margin:0 0 20px;">
        <div style="font-size:11px;text-transform:uppercase;letter-spacing:1.4px;color:#256399;font-weight:700;margin-bottom:6px;">Código de verificación</div>
        <div style="font-size:34px;font-weight:800;letter-spacing:8px;color:#103252;font-family:'Courier New',monospace;">{_html_esc(code_spaced)}</div>
      </div>
      <p style="margin:0 0 12px;font-size:13px;color:#475569;">⏱️ Este código es de un solo uso y vence en <strong>{expires_minutes} minutos</strong>.</p>
      <p style="margin:0;font-size:13px;color:#64748b;">Si tú no solicitaste cambiar tu contraseña, simplemente ignora este mensaje; tu cuenta y tus puntos siguen seguros.</p>
    </div>
    <div style="background:#f8fafc;padding:14px 28px;text-align:center;font-size:12px;color:#94a3b8;border-top:1px solid #e2e8f0;">
      Shiny Skin Nicaragua · K-Beauty &amp; Skincare · Camino de Oriente, Managua
    </div>
  </div>
</body>
</html>"""

    return send_email(to_email, subject, html_body, text_body)


def send_test_email(to_email: str, admin_name: str = 'Administradora') -> tuple[bool, str, str]:
    """Envía un correo de verificación desde el Panel Admin para comprobar la configuración."""
    subject = '✅ Correo configurado correctamente – SISCO Shiny Skin'
    text_body = (
        f'Hola {admin_name},\n\n'
        f'Este es un correo de prueba enviado desde el panel administrativo SISCO de Shiny Skin.\n'
        f'Tus clientas ya pueden recuperar sus contraseñas automáticamente con código de 6 dígitos.\n'
    )
    html_body = f"""<!DOCTYPE html>
<html lang="es">
<body style="margin:0;padding:24px;background:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <div style="max-width:480px;margin:0 auto;background:#ffffff;border-radius:16px;padding:26px;border:1px solid #cbd5e1;">
    <h2 style="margin:0 0 10px;color:#103252;">✅ ¡Correo activo en Shiny Skin!</h2>
    <p style="color:#334155;font-size:14px;line-height:1.6;">Hola <strong>{_html_esc(admin_name)}</strong>, el servicio automático de recuperación de contraseñas para tus clientas está funcionando correctamente.</p>
  </div>
</body>
</html>"""
    return send_email(to_email, subject, html_body, text_body)
