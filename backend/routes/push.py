from flask import Blueprint, jsonify, request
from models import db, PushSubscription, ni_now
from routes.utils import staff_required, admin_required, get_current_user_obj
from push_service import (
    PUSH_AVAILABLE,
    get_or_create_vapid_keys,
    get_push_reminder_config,
    save_push_reminder_config,
    get_active_staff_subscriptions,
    send_push_to_subscriptions,
)

push_bp = Blueprint('push', __name__)


def _infer_device_label(ua: str, explicit_label: str = '') -> str:
    clean = (explicit_label or '').strip()[:120]
    if clean:
        return clean
    ua_l = (ua or '').lower()
    if 'android' in ua_l:
        os_name = 'Android'
    elif 'iphone' in ua_l or 'ipad' in ua_l:
        os_name = 'iPhone/iPad'
    elif 'windows' in ua_l:
        os_name = 'Windows'
    elif 'mac os' in ua_l or 'macintosh' in ua_l:
        os_name = 'Mac'
    else:
        os_name = 'Dispositivo'

    if 'edg/' in ua_l or 'edga/' in ua_l:
        br = 'Edge'
    elif 'samsungbrowser' in ua_l:
        br = 'Samsung Internet'
    elif 'firefox' in ua_l:
        br = 'Firefox'
    elif 'chrome' in ua_l or 'crios' in ua_l:
        br = 'Chrome'
    elif 'safari' in ua_l:
        br = 'Safari'
    else:
        br = 'Navegador'
    return f'{os_name} · {br}'


@push_bp.route('/config', methods=['GET'])
@staff_required
def get_push_config():
    user = get_current_user_obj()
    pub_key, _ = get_or_create_vapid_keys() if PUSH_AVAILABLE else (None, None)
    my_subs = get_active_staff_subscriptions(user_id=user.id) if user else []
    all_subs = get_active_staff_subscriptions()
    return jsonify({
        'supported': bool(PUSH_AVAILABLE and pub_key),
        'vapid_public_key': pub_key,
        'my_devices': [s.to_dict() for s in my_subs],
        'total_active_devices': len(all_subs),
        'reminder_config': get_push_reminder_config(),
    })


@push_bp.route('/subscribe', methods=['POST'])
@staff_required
def subscribe_push():
    if not PUSH_AVAILABLE:
        return jsonify({'error': 'El servidor aún no tiene instalada la librería pywebpush.'}), 503

    user = get_current_user_obj()
    data = request.get_json(silent=True) or {}
    sub_obj = data.get('subscription') if isinstance(data.get('subscription'), dict) else data
    endpoint = str(sub_obj.get('endpoint') or '').strip()
    keys = sub_obj.get('keys') if isinstance(sub_obj.get('keys'), dict) else {}
    p256dh = str(keys.get('p256dh') or '').strip()
    auth = str(keys.get('auth') or '').strip()

    if not endpoint.startswith('https://') or not p256dh or not auth:
        return jsonify({'error': 'Suscripción Web Push incompleta o inválida.'}), 400

    ua = (request.headers.get('User-Agent') or '')[:250]
    label = _infer_device_label(ua, data.get('device_label') or '')

    existing = PushSubscription.query.filter_by(endpoint=endpoint).first()
    if existing:
        existing.user_id = user.id
        existing.p256dh = p256dh
        existing.auth = auth
        existing.device_label = label
        existing.user_agent = ua
        existing.activo = True
        existing.last_error = None
        existing.updated_at = ni_now()
        sub = existing
    else:
        sub = PushSubscription(
            user_id=user.id,
            endpoint=endpoint,
            p256dh=p256dh,
            auth=auth,
            device_label=label,
            user_agent=ua,
            activo=True,
        )
        db.session.add(sub)

    db.session.commit()
    return jsonify({
        'message': f'Notificaciones Push activadas en "{label}".',
        'subscription': sub.to_dict(),
        'total_active_devices': len(get_active_staff_subscriptions()),
    }), 201


@push_bp.route('/unsubscribe', methods=['POST'])
@staff_required
def unsubscribe_push():
    user = get_current_user_obj()
    data = request.get_json(silent=True) or {}
    endpoint = str(data.get('endpoint') or '').strip()
    sub_id = data.get('id')

    sub = None
    if sub_id not in (None, ''):
        try:
            sub = db.session.get(PushSubscription, int(sub_id))
        except (TypeError, ValueError):
            return jsonify({'error': 'ID de dispositivo inválido.'}), 400
    elif endpoint:
        sub = PushSubscription.query.filter_by(endpoint=endpoint).first()

    if not sub:
        return jsonify({'message': 'Suscripción no encontrada o ya desactivada.'})

    if user.rol != 'admin' and sub.user_id != user.id:
        return jsonify({'error': 'No tienes permiso para eliminar otro dispositivo.'}), 403

    sub.activo = False
    sub.updated_at = ni_now()
    db.session.commit()
    return jsonify({
        'message': 'Notificaciones Push desactivadas en este dispositivo.',
        'total_active_devices': len(get_active_staff_subscriptions()),
    })


@push_bp.route('/test', methods=['POST'])
@staff_required
def send_test_push():
    if not PUSH_AVAILABLE:
        return jsonify({'error': 'pywebpush no está disponible en el servidor.'}), 503

    user = get_current_user_obj()
    data = request.get_json(silent=True) or {}
    endpoint = str(data.get('endpoint') or '').strip()
    send_all = bool(data.get('all')) and user.rol == 'admin'

    if endpoint:
        sub = PushSubscription.query.filter_by(endpoint=endpoint, activo=True).first()
        subs = [sub] if sub else []
    elif send_all:
        subs = get_active_staff_subscriptions()
    else:
        subs = get_active_staff_subscriptions(user_id=user.id)

    if not subs:
        return jsonify({'error': 'Aún no hay dispositivos suscritos. Toca primero "Activar Notificaciones Push".'}), 400

    payload = {
        'type': 'test',
        'title': 'Prueba SISCO · Shiny Skin',
        'body': '¡Listo! Así recibirás cada pedido pendiente y los recordatorios en tu celular.',
        'url': '/admin/pedidos.html',
        'tag': f'sisco-test-{int(ni_now().timestamp())}',
        'renotify': True,
        'requireInteraction': False,
        'vibrate': [200, 100, 200],
        'icon': '/img/icon-192.png',
        'badge': '/img/badge-96.png',
    }
    res = send_push_to_subscriptions(subs, payload, ttl=120)
    if res['sent'] == 0:
        err = (res.get('errors') or ['No se pudo entregar la notificación al dispositivo.'])[0]
        return jsonify({'error': f'No se pudo enviar el push de prueba: {err}', **res}), 502
    return jsonify({
        'message': f"Notificación push enviada a {res['sent']} dispositivo{'s' if res['sent'] != 1 else ''}.",
        **res,
    })


@push_bp.route('/reminder-config', methods=['PUT'])
@admin_required
def update_reminder_config():
    data = request.get_json(silent=True) or {}
    try:
        saved = save_push_reminder_config(data)
    except (TypeError, ValueError):
        return jsonify({'error': 'Los valores de intervalo y límite deben ser números válidos.'}), 400
    return jsonify({
        'message': 'Configuración de recordatorios automáticos actualizada.',
        'reminder_config': saved,
    })
