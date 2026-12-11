import re
import secrets
import time
from datetime import timedelta
from flask import Blueprint, jsonify, request
from models import (
    db, User, PasswordResetToken, PasswordRecoveryLog, InventoryMovement,
    Order, OrderStatusHistory, Invoice, Expense, Purchase, PurchasePayment, LoyaltyTransaction
)
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from routes.utils import admin_required, now_ni_naive, _extract_uid, validate_full_name, validate_ni_phone
from routes.loyalty import get_or_create_loyalty_config, apply_loyalty_tx
from mailer import get_mail_provider_status, send_recovery_code_email, send_test_email

auth_bp = Blueprint('auth', __name__)

_RECOVERY_CODE_RE = re.compile(r'^\d{6}$')
_RECOVERY_REQ_LIMIT = {}   # key -> [timestamps]
_RECOVERY_FAIL_LIMIT = {}  # key -> [timestamps]


def _client_ip() -> str:
    fwd = (request.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
    return (fwd or request.remote_addr or 'local')[:64]


def _rate_check(bucket: dict, key: str, max_hits: int, window_sec: int, record: bool = False) -> bool:
    now = time.time()
    recent = [t for t in bucket.get(key, []) if now - t < window_sec]
    if len(recent) >= max_hits:
        bucket[key] = recent
        return True
    if record:
        recent.append(now)
    bucket[key] = recent
    return False


def _issue_token(user: User) -> str:
    return create_access_token(
        identity=str(user.id),
        additional_claims={
            'email': user.email,
            'rol': user.rol,
            'nombre': user.nombre
        }
    )


@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json(silent=True) or {}
    nombre, err_n = validate_full_name(data.get('nombre'), required=True, field_label='El nombre completo')
    if err_n:
        return jsonify({'error': err_n}), 400
    telefono, err_t = validate_ni_phone(data.get('telefono'), required=False, field_label='El teléfono / WhatsApp')
    if err_t:
        return jsonify({'error': err_t}), 400
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    if not email or not password:
        return jsonify({'error': 'Por favor completa correo electrónico y contraseña.'}), 400
    if len(password) < 6:
        return jsonify({'error': 'La contraseña debe tener al menos 6 caracteres.'}), 400
    if User.query.filter(db.func.lower(User.email) == email).first():
        return jsonify({'error': 'Este correo electrónico ya está registrado.'}), 400

    base_user = email.split('@')[0]
    username = base_user
    suffix = 1
    while User.query.filter(db.func.lower(User.username) == username.lower()).first():
        username = f'{base_user}{suffix}'
        suffix += 1

    user = User(
        nombre=nombre,
        username=username,
        email=email,
        password_hash=generate_password_hash(password),
        telefono=telefono,
        direccion=(data.get('direccion') or '').strip() or None,
        rol='cliente',
        ultimo_acceso=now_ni_naive()
    )
    db.session.add(user)
    db.session.flush()

    # Regalar puntos de bienvenida (por defecto +100 pts) al registrar cuenta nueva
    cfg_loy = get_or_create_loyalty_config()
    bono_bienvenida = int(cfg_loy.puntos_bienvenida if cfg_loy.puntos_bienvenida is not None else 100) if cfg_loy.activo else 0
    if bono_bienvenida > 0:
        apply_loyalty_tx(
            user,
            tipo='ganado',
            puntos_delta=bono_bienvenida,
            descripcion=f'Regalo de bienvenida (+{bono_bienvenida} pts) por crear tu cuenta en Shiny Skin',
            count_towards_lifetime=True,
        )

    db.session.commit()
    token = _issue_token(user)
    return jsonify({'token': token, 'user': user.to_dict(), 'puntos_bienvenida': bono_bienvenida}), 201


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get('email') or data.get('username') or '').strip().lower()
    password = data.get('password') or ''

    if not identifier or not password:
        return jsonify({'error': 'Ingresa tu correo o usuario y contraseña.'}), 400

    user = User.query.filter(
        (db.func.lower(User.email) == identifier) |
        (db.func.lower(User.username) == identifier)
    ).first()

    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({'error': 'Credenciales incorrectas. Verifica tu correo/usuario y contraseña.'}), 401
    if not user.activo:
        return jsonify({'error': 'Tu cuenta se encuentra desactivada. Contacta a la administración.'}), 403

    user.ultimo_acceso = now_ni_naive()
    db.session.commit()
    token = _issue_token(user)
    return jsonify({'token': token, 'user': user.to_dict()})


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    uid = _extract_uid(get_jwt_identity())
    user = db.session.get(User, uid) if uid else None
    if not user or not user.activo:
        return jsonify({'error': 'Usuario no encontrado o inactivo.'}), 404
    return jsonify(user.to_dict())


@auth_bp.route('/forgot-password', methods=['POST'])
def forgot_password():
    """Recuperación automática por correo con código de 6 dígitos (solo clientes) + bitácora Admin."""
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()
    if not email or '@' not in email:
        return jsonify({'error': 'Ingresa un correo electrónico válido.'}), 400

    ip = _client_ip()
    rate_key = f'{email}|{ip}'
    if _rate_check(_RECOVERY_REQ_LIMIT, rate_key, max_hits=3, window_sec=600, record=True):
        return jsonify({'error': 'Has solicitado varios códigos seguidos. Espera unos minutos antes de intentar de nuevo.'}), 429

    generic_ok = {
        'message': 'Si tu correo está registrado en Club Shiny, recibirás un código de 6 dígitos en los próximos instantes. Revisa tu bandeja de entrada o carpeta de Spam.'
    }

    user = User.query.filter(db.func.lower(User.email) == email).first()
    if not user or not user.activo:
        return jsonify(generic_ok), 200

    # Bloqueo estricto para cuentas de personal (admin / vendedor) con registro auditable
    if user.rol in ('admin', 'vendedor'):
        db.session.add(PasswordRecoveryLog(
            user_id=user.id,
            email=user.email,
            nombre_usuario=user.nombre,
            estado='bloqueado',
            canal_envio='sistema',
            ip_origen=ip,
            detalle=f'Intento de recuperación pública bloqueado sobre cuenta {user.rol}',
        ))
        db.session.commit()
        return jsonify(generic_ok), 200

    # Invalidar códigos previos sin usar del mismo cliente
    PasswordResetToken.query.filter_by(user_id=user.id, used=False).update({'used': True}, synchronize_session=False)

    code = ''.join(secrets.choice('0123456789') for _ in range(6))
    stored_token = f'{user.id}:{code}:{secrets.token_hex(4)}'
    reset_row = PasswordResetToken(
        user_id=user.id,
        token=stored_token,
        expires_at=now_ni_naive() + timedelta(minutes=15),
        used=False,
    )
    db.session.add(reset_row)
    db.session.flush()

    ok, provider, detail = send_recovery_code_email(user.email, user.nombre, code, expires_minutes=15)
    if not ok:
        reset_row.used = True
        db.session.add(PasswordRecoveryLog(
            user_id=user.id,
            email=user.email,
            nombre_usuario=user.nombre,
            estado='fallido_envio',
            canal_envio=provider,
            ip_origen=ip,
            detalle=detail[:250],
        ))
        db.session.commit()
        return jsonify({
            'error': 'En este momento el servicio de correo automático no está disponible. Intenta nuevamente más tarde.'
        }), 503

    db.session.add(PasswordRecoveryLog(
        user_id=user.id,
        email=user.email,
        nombre_usuario=user.nombre,
        estado='codigo_enviado',
        canal_envio=provider,
        ip_origen=ip,
        detalle=f'Código de 6 dígitos enviado al correo ({provider})',
    ))
    db.session.commit()
    return jsonify(generic_ok), 200


@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    """Restablecimiento automático de contraseña con código de 6 dígitos (solo clientes) + bitácora Admin."""
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()
    code = re.sub(r'\s+', '', str(data.get('token') or data.get('codigo') or '').strip())
    new_password = data.get('new_password') or ''

    if not email or not _RECOVERY_CODE_RE.match(code) or len(new_password) < 6:
        return jsonify({'error': 'Verifica tu correo, el código de 6 dígitos y una nueva contraseña (mín. 6 caracteres).'}), 400

    ip = _client_ip()
    fail_key = f'{email}|{ip}'
    if _rate_check(_RECOVERY_FAIL_LIMIT, fail_key, max_hits=5, window_sec=900, record=False):
        return jsonify({'error': 'Demasiados intentos incorrectos. Solicita un código nuevo en unos minutos.'}), 429

    user = User.query.filter(db.func.lower(User.email) == email).first()
    if not user or not user.activo or user.rol != 'cliente':
        _rate_check(_RECOVERY_FAIL_LIMIT, fail_key, max_hits=5, window_sec=900, record=True)
        return jsonify({'error': 'El código de verificación es inválido o ha expirado.'}), 400

    now_dt = now_ni_naive()
    candidates = (
        PasswordResetToken.query
        .filter_by(user_id=user.id, used=False)
        .order_by(PasswordResetToken.id.desc())
        .all()
    )
    matched = None
    for cand in candidates:
        if cand.expires_at < now_dt:
            continue
        raw_tok = cand.token or ''
        cand_code = raw_tok.split(':')[1] if ':' in raw_tok else raw_tok
        if secrets.compare_digest(cand_code, code):
            matched = cand
            break

    if not matched:
        _rate_check(_RECOVERY_FAIL_LIMIT, fail_key, max_hits=5, window_sec=900, record=True)
        return jsonify({'error': 'El código de verificación es inválido o ha expirado.'}), 400

    user.password_hash = generate_password_hash(new_password)
    PasswordResetToken.query.filter_by(user_id=user.id, used=False).update({'used': True}, synchronize_session=False)
    _RECOVERY_FAIL_LIMIT.pop(fail_key, None)

    latest_log = (
        PasswordRecoveryLog.query
        .filter_by(user_id=user.id, estado='codigo_enviado')
        .order_by(PasswordRecoveryLog.id.desc())
        .first()
    )
    if latest_log:
        latest_log.estado = 'completado'
        latest_log.completed_at = now_dt
        latest_log.ip_origen = ip
        latest_log.detalle = 'Contraseña restablecida exitosamente por la clienta'
    else:
        db.session.add(PasswordRecoveryLog(
            user_id=user.id,
            email=user.email,
            nombre_usuario=user.nombre,
            estado='completado',
            canal_envio='correo',
            ip_origen=ip,
            detalle='Contraseña restablecida exitosamente por la clienta',
            completed_at=now_dt,
        ))

    db.session.commit()
    return jsonify({'message': '¡Contraseña actualizada correctamente! Ya puedes iniciar sesión.'}), 200


@auth_bp.route('/recuperaciones', methods=['GET'])
@admin_required
def list_password_recoveries():
    """Bitácora de recuperaciones de cuentas de clientes + estado del proveedor de correo."""
    logs = (
        PasswordRecoveryLog.query
        .order_by(PasswordRecoveryLog.created_at.desc(), PasswordRecoveryLog.id.desc())
        .limit(60)
        .all()
    )
    return jsonify({
        'mail_status': get_mail_provider_status(),
        'resumen': {
            'total': len(logs),
            'completados': sum(1 for x in logs if x.estado == 'completado'),
            'enviados': sum(1 for x in logs if x.estado == 'codigo_enviado'),
            'fallidos': sum(1 for x in logs if x.estado == 'fallido_envio'),
            'bloqueados': sum(1 for x in logs if x.estado == 'bloqueado'),
        },
        'logs': [x.to_dict() for x in logs],
    }), 200


@auth_bp.route('/recuperaciones/probar-correo', methods=['POST'])
@admin_required
def test_mail_configuration():
    """Envía un correo de prueba para verificar la configuración en Render."""
    uid = _extract_uid(get_jwt_identity())
    admin = db.session.get(User, uid) if uid else None
    body = request.get_json(silent=True) or {}
    target = (body.get('email') or (admin.email if admin else '')).strip().lower()
    if not target or '@' not in target:
        return jsonify({'error': 'Ingresa un correo de destino válido para la prueba.'}), 400

    ok, provider, detail = send_test_email(target, admin.nombre if admin else 'Administradora')
    if not ok:
        return jsonify({'ok': False, 'provider': provider, 'error': detail}), 400
    return jsonify({
        'ok': True,
        'provider': provider,
        'message': f'Correo de prueba enviado a {target} ({provider}). Revisa tu bandeja de entrada.',
    }), 200


# ---- Administración de Usuarios (FRQ-0003 / HU-14 / UC2) ----
@auth_bp.route('/usuarios', methods=['GET'])
@admin_required
def get_users():
    users = User.query.order_by(User.created_at.desc()).all()
    return jsonify([u.to_dict() for u in users])


@auth_bp.route('/usuarios', methods=['POST'])
@admin_required
def create_user_admin():
    data = request.get_json(silent=True) or {}
    nombre, err_n = validate_full_name(data.get('nombre'), required=True, field_label='El nombre completo')
    if err_n:
        return jsonify({'error': err_n}), 400
    telefono, err_t = validate_ni_phone(data.get('telefono'), required=False, field_label='El teléfono')
    if err_t:
        return jsonify({'error': err_t}), 400
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    rol = data.get('rol', 'vendedor')

    if not email or len(password) < 6:
        return jsonify({'error': 'Nombre, correo y contraseña (mín. 6 caracteres) son obligatorios.'}), 400
    if rol not in ('admin', 'vendedor', 'cliente'):
        return jsonify({'error': 'Rol no válido.'}), 400
    if User.query.filter(db.func.lower(User.email) == email).first():
        return jsonify({'error': 'Ya existe un usuario con ese correo electrónico.'}), 400

    username = (data.get('username') or email.split('@')[0]).strip().lower()
    if User.query.filter(db.func.lower(User.username) == username).first():
        username = f"{username}_{secrets.randbelow(999)}"

    user = User(
        nombre=nombre,
        username=username,
        email=email,
        password_hash=generate_password_hash(password),
        rol=rol,
        telefono=telefono,
        direccion=(data.get('direccion') or '').strip() or None,
        activo=bool(data.get('activo', True))
    )
    db.session.add(user)
    db.session.commit()
    return jsonify(user.to_dict()), 201


@auth_bp.route('/usuarios/<int:user_id>', methods=['PUT'])
@admin_required
def update_user_admin(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'Usuario no encontrado.'}), 404
    data = request.get_json(silent=True) or {}

    if 'nombre' in data and (data['nombre'] or '').strip():
        nombre, err_n = validate_full_name(data['nombre'], required=True, field_label='El nombre completo')
        if err_n:
            return jsonify({'error': err_n}), 400
        user.nombre = nombre
    if 'username' in data and (data['username'] or '').strip():
        new_username = data['username'].strip().lower()
        existing_u = User.query.filter(db.func.lower(User.username) == new_username, User.id != user.id).first()
        if existing_u:
            return jsonify({'error': f'El nombre de usuario "{new_username}" ya está en uso.'}), 400
        user.username = new_username
    if 'email' in data and (data['email'] or '').strip():
        new_email = data['email'].strip().lower()
        existing = User.query.filter(db.func.lower(User.email) == new_email, User.id != user.id).first()
        if existing:
            return jsonify({'error': 'Ese correo ya pertenece a otra cuenta.'}), 400
        user.email = new_email
    if 'rol' in data and data['rol'] in ('admin', 'vendedor', 'cliente'):
        user.rol = data['rol']
    if 'telefono' in data:
        telefono, err_t = validate_ni_phone(data['telefono'], required=False, field_label='El teléfono')
        if err_t:
            return jsonify({'error': err_t}), 400
        user.telefono = telefono
    if 'direccion' in data:
        user.direccion = (data['direccion'] or '').strip() or None
    if 'activo' in data:
        user.activo = bool(data['activo'])
    if data.get('password'):
        if len(data['password']) < 6:
            return jsonify({'error': 'La nueva contraseña debe tener al menos 6 caracteres.'}), 400
        user.password_hash = generate_password_hash(data['password'])

    db.session.commit()
    return jsonify(user.to_dict())


@auth_bp.route('/usuarios/<int:user_id>', methods=['DELETE'])
@admin_required
def deactivate_user_admin(user_id):
    current_id = _extract_uid(get_jwt_identity())
    permanent = str(request.args.get('permanent') or '').strip().lower() in ('1', 'true', 'yes')

    if current_id == user_id:
        msg = 'No puedes eliminar tu propia cuenta activa.' if permanent else 'No puedes desactivar tu propia cuenta activa.'
        return jsonify({'error': msg}), 400

    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'Usuario no encontrado.'}), 404

    if permanent:
        if user.rol == 'admin' and user.activo:
            other_admins = User.query.filter(
                User.rol == 'admin',
                User.activo.is_(True),
                User.id != user.id
            ).count()
            if other_admins == 0:
                return jsonify({'error': 'No puedes eliminar el último administrador activo del sistema.'}), 400

        nombre_borrado = user.nombre
        # Limpiar referencias FK sin perder historial comercial (pedidos, facturas, gastos, kardex)
        PasswordResetToken.query.filter_by(user_id=user.id).delete(synchronize_session=False)
        PasswordRecoveryLog.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        LoyaltyTransaction.query.filter_by(user_id=user.id).delete(synchronize_session=False)
        InventoryMovement.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        Order.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        OrderStatusHistory.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        Invoice.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        Invoice.query.filter_by(cliente_user_id=user.id).update({'cliente_user_id': None}, synchronize_session=False)
        Expense.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        Purchase.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        PurchasePayment.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)

        db.session.delete(user)
        db.session.commit()
        return jsonify({'message': f'Usuario "{nombre_borrado}" eliminado permanentemente.', 'deleted_id': user_id})

    user.activo = not user.activo
    db.session.commit()
    estado_txt = 'activado' if user.activo else 'desactivado'
    return jsonify({'message': f'Usuario {estado_txt} correctamente.', 'user': user.to_dict()})
