import secrets
from datetime import timedelta
from flask import Blueprint, jsonify, request
from models import (
    db, User, PasswordResetToken, InventoryMovement,
    Order, OrderStatusHistory, Invoice, Expense, LoyaltyTransaction
)
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from routes.utils import admin_required, now_ni_naive, _extract_uid, validate_full_name, validate_ni_phone
from routes.loyalty import get_or_create_loyalty_config, apply_loyalty_tx

auth_bp = Blueprint('auth', __name__)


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
    """Solicitud segura de recuperación de contraseña (sin exponer códigos ni cuentas de personal)."""
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()
    if not email:
        return jsonify({'error': 'Ingresa tu correo electrónico registrado.'}), 400

    # Nunca exponer ni emitir códigos de recuperación públicos para cuentas de personal ni en HTTP
    return jsonify({
        'message': 'Por seguridad, para restablecer tu contraseña contáctanos por el WhatsApp oficial de Shiny Skin con tu correo registrado.'
    }), 200


@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    """Restablecimiento de contraseña mediante código temporal (bloqueado para cuentas de personal)."""
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()
    token = (data.get('token') or '').strip()
    new_password = data.get('new_password') or ''

    if not email or not token or len(new_password) < 6:
        return jsonify({'error': 'Verifica el correo, el código de 6 dígitos y una nueva contraseña (mín. 6 caracteres).'}), 400

    user = User.query.filter(db.func.lower(User.email) == email).first()
    if not user or user.rol in ('admin', 'vendedor'):
        return jsonify({'error': 'El código de recuperación es inválido o ha expirado.'}), 400

    reset = PasswordResetToken.query.filter_by(user_id=user.id, token=token, used=False).first()
    if not reset or reset.expires_at < now_ni_naive():
        return jsonify({'error': 'El código de recuperación es inválido o ha expirado.'}), 400

    user.password_hash = generate_password_hash(new_password)
    reset.used = True
    db.session.commit()
    return jsonify({'message': 'Contraseña actualizada correctamente. Ya puedes iniciar sesión.'})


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
        LoyaltyTransaction.query.filter_by(user_id=user.id).delete(synchronize_session=False)
        InventoryMovement.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        Order.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        OrderStatusHistory.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        Invoice.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)
        Invoice.query.filter_by(cliente_user_id=user.id).update({'cliente_user_id': None}, synchronize_session=False)
        Expense.query.filter_by(user_id=user.id).update({'user_id': None}, synchronize_session=False)

        db.session.delete(user)
        db.session.commit()
        return jsonify({'message': f'Usuario "{nombre_borrado}" eliminado permanentemente.', 'deleted_id': user_id})

    user.activo = not user.activo
    db.session.commit()
    estado_txt = 'activado' if user.activo else 'desactivado'
    return jsonify({'message': f'Usuario {estado_txt} correctamente.', 'user': user.to_dict()})
