"""
Servicio de Notificaciones Web Push (VAPID) + Recordatorios Automáticos de Pedidos Pendientes.
- Genera y persiste automáticamente llaves VAPID (P-256) en SystemState si no se definen en entorno.
- Envía notificaciones push de alta prioridad (Urgency: high) para despertar celulares Android en reposo.
- Ejecuta un hilo de respaldo ligero que recuerda periódicamente mientras existan pedidos en estado 'pendiente'.
"""

import base64
import json
import os
import threading
import time
from datetime import timedelta

from models import db, Order, PushSubscription, SystemState, User, ni_now

try:
    from pywebpush import webpush, WebPushException
    from py_vapid import Vapid
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    PUSH_AVAILABLE = True
except Exception:
    webpush = None
    WebPushException = Exception
    Vapid = None
    serialization = None
    ec = None
    PUSH_AVAILABLE = False

DEFAULT_REMINDER_CONFIG = {
    'enabled': True,
    'interval_minutes': 10,
    'max_reminders': 12,
}

_VAPID_LOCK = threading.Lock()


def get_vapid_subject() -> str:
    subj = (os.getenv('VAPID_SUBJECT') or '').strip()
    if subj and (subj.startswith('mailto:') or subj.startswith('https://')):
        return subj
    return 'mailto:admin@shinyskin.ni'


def _generate_vapid_keypair() -> tuple[str, str]:
    """Genera un par de llaves ECDSA P-256 (pública 65B sin comprimir y privada 32B) en base64url sin padding."""
    priv = ec.generate_private_key(ec.SECP256R1())
    priv_bytes = priv.private_numbers().private_value.to_bytes(32, 'big')
    pub_bytes = priv.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    priv_b64 = base64.urlsafe_b64encode(priv_bytes).rstrip(b'=').decode('ascii')
    pub_b64 = base64.urlsafe_b64encode(pub_bytes).rstrip(b'=').decode('ascii')
    return pub_b64, priv_b64


def get_or_create_vapid_keys() -> tuple[str | None, str | None]:
    """
    Obtiene las llaves VAPID desde variables de entorno (si existen) o desde SystemState en BD.
    Si aún no existen y las librerías criptográficas están instaladas, las genera y guarda una sola vez.
    """
    env_pub = (os.getenv('VAPID_PUBLIC_KEY') or '').strip()
    env_priv = (os.getenv('VAPID_PRIVATE_KEY') or '').strip()
    if env_pub and env_priv:
        return env_pub, env_priv

    if not PUSH_AVAILABLE:
        return None, None

    with _VAPID_LOCK:
        pub_row = db.session.get(SystemState, 'vapid_public_key')
        priv_row = db.session.get(SystemState, 'vapid_private_key')
        if pub_row and priv_row and pub_row.value and priv_row.value:
            return pub_row.value.strip(), priv_row.value.strip()

        pub_b64, priv_b64 = _generate_vapid_keypair()
        try:
            if pub_row:
                pub_row.value = pub_b64
            else:
                db.session.add(SystemState(key='vapid_public_key', value=pub_b64))
            if priv_row:
                priv_row.value = priv_b64
            else:
                db.session.add(SystemState(key='vapid_private_key', value=priv_b64))
            db.session.commit()
            print("[PUSH] Par de llaves VAPID generado y guardado en base de datos.", flush=True)
            return pub_b64, priv_b64
        except Exception:
            db.session.rollback()
            pub_row = db.session.get(SystemState, 'vapid_public_key')
            priv_row = db.session.get(SystemState, 'vapid_private_key')
            if pub_row and priv_row and pub_row.value and priv_row.value:
                return pub_row.value.strip(), priv_row.value.strip()
            return pub_b64, priv_b64


def _build_vapid_signer(private_key_str: str):
    cleaned = (private_key_str or '').strip().replace('\\n', '\n')
    if 'BEGIN' in cleaned:
        return Vapid.from_pem(cleaned.encode('utf-8'))
    return Vapid.from_raw(cleaned.encode('utf-8'))


def get_push_reminder_config() -> dict:
    cfg = dict(DEFAULT_REMINDER_CONFIG)
    row = db.session.get(SystemState, 'push_reminder_config')
    if row and row.value:
        try:
            parsed = json.loads(row.value)
            if isinstance(parsed, dict):
                cfg['enabled'] = bool(parsed.get('enabled', True))
                cfg['interval_minutes'] = max(3, min(60, int(parsed.get('interval_minutes', 10))))
                cfg['max_reminders'] = max(1, min(30, int(parsed.get('max_reminders', 12))))
        except Exception:
            pass
    return cfg


def save_push_reminder_config(data: dict) -> dict:
    cur = get_push_reminder_config()
    if 'enabled' in data:
        cur['enabled'] = bool(data['enabled'])
    if 'interval_minutes' in data:
        cur['interval_minutes'] = max(3, min(60, int(float(data['interval_minutes']))))
    if 'max_reminders' in data:
        cur['max_reminders'] = max(1, min(30, int(float(data['max_reminders']))))
    val = json.dumps(cur, ensure_ascii=False)
    row = db.session.get(SystemState, 'push_reminder_config')
    if row:
        row.value = val
    else:
        db.session.add(SystemState(key='push_reminder_config', value=val))
    db.session.commit()
    return cur


def get_active_staff_subscriptions(user_id: int | None = None) -> list[PushSubscription]:
    q = (
        PushSubscription.query
        .join(User, User.id == PushSubscription.user_id)
        .filter(
            PushSubscription.activo.is_(True),
            User.activo.is_(True),
            User.rol.in_(('admin', 'vendedor')),
        )
    )
    if user_id is not None:
        q = q.filter(PushSubscription.user_id == int(user_id))
    return q.order_by(PushSubscription.updated_at.desc()).all()


def send_push_to_subscriptions(subs: list[PushSubscription], payload: dict, ttl: int = 3600) -> dict:
    """Envía una notificación Web Push a una lista de suscripciones y limpia las expiradas (404/410)."""
    if not PUSH_AVAILABLE:
        return {'sent': 0, 'failed': len(subs), 'removed': 0, 'errors': ['pywebpush no instalado en el servidor.']}
    if not subs:
        return {'sent': 0, 'failed': 0, 'removed': 0, 'errors': []}

    _, priv_key = get_or_create_vapid_keys()
    if not priv_key:
        return {'sent': 0, 'failed': len(subs), 'removed': 0, 'errors': ['Llaves VAPID no disponibles.']}

    vapid_signer = _build_vapid_signer(priv_key)
    claims = {'sub': get_vapid_subject()}
    serialized = json.dumps(payload, ensure_ascii=False)

    sent = 0
    failed = 0
    removed = 0
    errors = []
    now_ts = ni_now()

    for sub in subs:
        sub_info = {
            'endpoint': sub.endpoint,
            'keys': {
                'p256dh': sub.p256dh,
                'auth': sub.auth,
            },
        }
        try:
            webpush(
                subscription_info=sub_info,
                data=serialized,
                vapid_private_key=vapid_signer,
                vapid_claims=claims,
                ttl=ttl,
                headers={'Urgency': 'high'},
                timeout=10,
            )
            sub.last_success_at = now_ts
            sub.last_error = None
            sent += 1
        except WebPushException as exc:
            status = getattr(getattr(exc, 'response', None), 'status_code', None)
            err_msg = f'HTTP {status}: {str(exc)[:180]}' if status else str(exc)[:200]
            sub.last_error = err_msg[:250]
            if status in (404, 410):
                sub.activo = False
                removed += 1
            else:
                failed += 1
                errors.append(err_msg)
        except Exception as exc:
            err_msg = str(exc)[:200]
            sub.last_error = err_msg[:250]
            failed += 1
            errors.append(err_msg)

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()

    return {'sent': sent, 'failed': failed, 'removed': removed, 'errors': errors}


def build_new_order_payload(order_dict: dict) -> dict:
    order_id = order_dict.get('id')
    num = order_dict.get('numero_pedido') or f'#{order_id}'
    total = float(order_dict.get('total') or 0)
    cliente = (order_dict.get('nombre_cliente') or 'Cliente').strip()
    entrega = 'Retiro en tienda' if order_dict.get('metodo_entrega') == 'retiro' else 'Domicilio'
    items = order_dict.get('items') or []
    qty_sum = sum(int(it.get('cantidad') or 1) for it in items)
    items_lbl = f'{qty_sum} ud' if qty_sum == 1 else f'{qty_sum} uds'
    return {
        'type': 'new_order',
        'title': f'Nuevo Pedido {num} · C$ {total:,.2f}',
        'body': f'{cliente} · {entrega} ({items_lbl}) — Toca para confirmar',
        'order_id': order_id,
        'numero_pedido': num,
        'url': f'/admin/pedidos.html?highlight={order_id}' if order_id else '/admin/pedidos.html',
        'tag': f'sisco-order-{order_id or num}',
        'renotify': True,
        'requireInteraction': True,
        'vibrate': [240, 100, 240, 100, 320],
        'icon': '/img/icon-192.png',
        'badge': '/img/badge-96.png',
    }


def notify_new_pending_order_async(app, order_dict: dict) -> None:
    """Dispara el Web Push en segundo plano para no retrasar el checkout del cliente."""
    if not PUSH_AVAILABLE or not order_dict:
        return
    if (order_dict.get('estado') or 'pendiente') != 'pendiente':
        return

    payload = build_new_order_payload(order_dict)

    def _worker():
        with app.app_context():
            try:
                subs = get_active_staff_subscriptions()
                if subs:
                    res = send_push_to_subscriptions(subs, payload, ttl=3600)
                    print(f"[PUSH] Nuevo pedido {payload.get('numero_pedido')} -> {res}", flush=True)
            except Exception as exc:
                print(f"[PUSH] Error enviando notificación de nuevo pedido: {exc}", flush=True)
            finally:
                db.session.remove()

    threading.Thread(target=_worker, daemon=True).start()


def run_pending_order_reminders_tick() -> dict:
    """
    Revisa pedidos en estado 'pendiente' que superaron el intervalo configurado sin ser confirmados
    y envía un recordatorio push de alta prioridad a todos los dispositivos del personal suscritos.
    """
    if not PUSH_AVAILABLE:
        return {'checked': 0, 'due': 0, 'sent': 0}

    cfg = get_push_reminder_config()
    if not cfg.get('enabled', True):
        return {'checked': 0, 'due': 0, 'sent': 0, 'disabled': True}

    subs = get_active_staff_subscriptions()
    if not subs:
        return {'checked': 0, 'due': 0, 'sent': 0}

    now_ts = ni_now()
    cutoff_24h = now_ts - timedelta(hours=24)
    interval_td = timedelta(minutes=int(cfg.get('interval_minutes', 10)))
    max_rem = int(cfg.get('max_reminders', 12))

    pending_orders = (
        Order.query
        .filter(Order.estado == 'pendiente', Order.fecha >= cutoff_24h)
        .order_by(Order.fecha.asc())
        .all()
    )
    if not pending_orders:
        return {'checked': 0, 'due': 0, 'sent': 0}

    due_orders = []
    for o in pending_orders:
        sent_cnt = int(o.push_reminders_sent or 0)
        if sent_cnt >= max_rem:
            continue
        baseline = o.last_push_reminder_at or o.fecha or now_ts
        if (now_ts - baseline) >= interval_td:
            due_orders.append(o)

    if not due_orders:
        return {'checked': len(pending_orders), 'due': 0, 'sent': 0}

    # Actualizar marca de tiempo antes de enviar para prevenir duplicados
    for o in due_orders:
        o.last_push_reminder_at = now_ts
        o.push_reminders_sent = int(o.push_reminders_sent or 0) + 1
    db.session.commit()

    if len(pending_orders) == 1:
        o = pending_orders[0]
        elapsed_min = max(1, int((now_ts - (o.fecha or now_ts)).total_seconds() // 60))
        payload = {
            'type': 'pending_reminder',
            'title': f'Recordatorio: Pedido {o.numero_pedido} sin confirmar',
            'body': f'Pendiente hace {elapsed_min} min · {o.nombre_cliente} (C$ {float(o.total or 0):,.2f}) — Toca para confirmar',
            'order_id': o.id,
            'numero_pedido': o.numero_pedido,
            'url': f'/admin/pedidos.html?highlight={o.id}',
            'tag': 'sisco-pending-reminder',
            'renotify': True,
            'requireInteraction': True,
            'vibrate': [300, 120, 300, 120, 400],
            'icon': '/img/icon-192.png',
            'badge': '/img/badge-96.png',
        }
    else:
        latest = pending_orders[-1]
        payload = {
            'type': 'pending_reminder',
            'title': f'Tienes {len(pending_orders)} pedidos pendientes por confirmar',
            'body': f'Último: {latest.numero_pedido} ({latest.nombre_cliente} · C$ {float(latest.total or 0):,.2f}) — Toca para atender',
            'order_id': latest.id,
            'numero_pedido': latest.numero_pedido,
            'url': f'/admin/pedidos.html?highlight={latest.id}',
            'tag': 'sisco-pending-reminder',
            'renotify': True,
            'requireInteraction': True,
            'vibrate': [300, 120, 300, 120, 400],
            'icon': '/img/icon-192.png',
            'badge': '/img/badge-96.png',
        }

    res = send_push_to_subscriptions(subs, payload, ttl=1800)
    print(f"[PUSH REMINDER] {len(pending_orders)} pendientes ({len(due_orders)} vencidos) -> {res}", flush=True)
    return {'checked': len(pending_orders), 'due': len(due_orders), **res}


def start_pending_order_reminder_worker(app) -> None:
    """Inicia el demonio periódico de recordatorios (una sola vez por proceso)."""
    if not PUSH_AVAILABLE:
        return
    cur_pid = os.getpid()
    if getattr(app, '_push_reminder_pid', None) == cur_pid:
        return
    app._push_reminder_pid = cur_pid

    def _loop():
        time.sleep(15)
        while True:
            try:
                if getattr(app, '_db_ready', False):
                    with app.app_context():
                        run_pending_order_reminders_tick()
                        db.session.remove()
            except Exception as exc:
                print(f"[PUSH REMINDER] Aviso en ciclo de recordatorios: {exc}", flush=True)
                try:
                    with app.app_context():
                        db.session.rollback()
                        db.session.remove()
                except Exception:
                    pass
            time.sleep(60)

    threading.Thread(target=_loop, daemon=True, name='sisco-push-reminders').start()
