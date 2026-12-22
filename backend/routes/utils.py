import re
import unicodedata
from datetime import datetime, date, timezone, timedelta
from functools import wraps
from flask import jsonify, request
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity, get_jwt, decode_token
from models import db, User, Client

NI_TZ = timezone(timedelta(hours=-6))

FULL_NAME_RE = re.compile(r'^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+(?:\s+[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)*$')
PHONE_ALLOWED_CHARS_RE = re.compile(r'^\+?[\d\s\-()]+$')
NI_LOCAL_PHONE_RE = re.compile(r'^[2578]\d{7}$')


def validate_full_name(raw_value, required: bool = True, field_label: str = 'El nombre completo'):
    """Valida que el nombre completo contenga únicamente letras (incluyendo tildes/ñ) y espacios."""
    cleaned = ' '.join(str(raw_value or '').strip().split())
    if not cleaned:
        if required:
            return None, f'{field_label} es obligatorio.'
        return None, None
    if len(cleaned) < 2 or len(cleaned) > 100:
        return None, f'{field_label} debe tener entre 2 y 100 caracteres.'
    if not FULL_NAME_RE.match(cleaned):
        return None, f'{field_label} solo debe contener letras y espacios (sin números ni símbolos).'
    return cleaned, None


def validate_ni_phone(raw_value, required: bool = True, field_label: str = 'El número telefónico'):
    """Valida y normaliza números telefónicos de Nicaragua (+505 opcional + 8 dígitos iniciando en 2, 5, 7 u 8)."""
    raw = str(raw_value or '').strip()
    if not raw:
        if required:
            return None, f'{field_label} es obligatorio.'
        return None, None
    err_msg = f'{field_label} debe ser un número de Nicaragua válido (8 dígitos iniciando en 2, 5, 7 u 8, opcional +505).'
    if not PHONE_ALLOWED_CHARS_RE.match(raw):
        return None, err_msg
    digits = re.sub(r'\D', '', raw)
    if raw.startswith('+') and not digits.startswith('505'):
        return None, err_msg
    if len(digits) == 11 and digits.startswith('505'):
        local = digits[3:]
    elif len(digits) == 8:
        local = digits
    else:
        return None, err_msg
    if not NI_LOCAL_PHONE_RE.match(local):
        return None, err_msg
    return f'{local[:4]}-{local[4:]}', None


def now_ni() -> datetime:
    """Fecha y hora actual de Managua, Nicaragua (UTC-6) con tzinfo."""
    return datetime.now(NI_TZ)


def now_ni_naive() -> datetime:
    """Fecha y hora actual de Managua, Nicaragua (UTC-6) sin tzinfo para almacenamiento consistente."""
    return datetime.now(NI_TZ).replace(tzinfo=None)


def today_ni() -> date:
    """Fecha calendario local de Nicaragua (evita reinicio diario a las 6:00 PM)."""
    return datetime.now(NI_TZ).date()


def month_ni() -> str:
    """Mes calendario local de Nicaragua en formato YYYY-MM."""
    return datetime.now(NI_TZ).strftime('%Y-%m')


def parse_sale_datetime(raw_value, allow_future: bool = False):
    """
    Convierte una fecha opcional de venta ('YYYY-MM-DD' o 'YYYY-MM-DDTHH:MM') en datetime naive local de Nicaragua.
    - Si viene vacía, devuelve la fecha y hora exacta actual (now_ni_naive()).
    - Si es una fecha de hoy ('YYYY-MM-DD' == today_ni()), conserva la hora actual exacta.
    - Si es una fecha de un día anterior ('YYYY-MM-DD' < today_ni()), combina esa fecha con la hora local actual
      para mantener orden cronológico cuando se registran varias ventas del mismo día anterior.
    - Rechaza fechas futuras (si allow_future=False) y formatos inválidos.
    """
    if raw_value is None:
        return now_ni_naive(), None
    raw = str(raw_value).strip()
    if not raw:
        return now_ni_naive(), None

    now_local = now_ni_naive()
    today_local = now_local.date()

    parsed_dt = None
    date_only = False
    for fmt, is_date_only in (
        ('%Y-%m-%d', True),
        ('%Y-%m-%dT%H:%M', False),
        ('%Y-%m-%d %H:%M', False),
        ('%Y-%m-%dT%H:%M:%S', False),
        ('%Y-%m-%d %H:%M:%S', False),
    ):
        try:
            parsed_dt = datetime.strptime(raw[:19], fmt)
            date_only = is_date_only
            break
        except ValueError:
            continue

    if parsed_dt is None:
        return None, 'La fecha de la venta no tiene un formato válido (usa AAAA-MM-DD).'

    if parsed_dt.year < 2020:
        return None, 'La fecha de la venta debe ser del año 2020 en adelante.'

    if not allow_future and parsed_dt.date() > today_local:
        return None, 'La fecha de la venta no puede ser futura.'

    if date_only:
        if parsed_dt.date() == today_local:
            return now_local, None
        return datetime.combine(parsed_dt.date(), now_local.time().replace(microsecond=0)), None

    return parsed_dt.replace(microsecond=0), None


def strip_accents(value: str) -> str:
    if not value:
        return ''
    return ''.join(
        c for c in unicodedata.normalize('NFD', str(value))
        if unicodedata.category(c) != 'Mn'
    ).lower().strip()


def _extract_uid(identity):
    if isinstance(identity, dict):
        raw = identity.get('id')
    else:
        raw = identity
    try:
        return int(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


def get_current_user_obj():
    """Devuelve el objeto User autenticado si hay JWT criptográficamente válido, o None."""
    try:
        verify_jwt_in_request(optional=True)
        identity = get_jwt_identity()
        uid = _extract_uid(identity)
        if not uid:
            return None
        user = db.session.get(User, uid)
        if user and user.activo:
            return user
        return None
    except Exception:
        return None


def get_staff_from_request_or_query():
    """Valida JWT de personal (admin o vendedor de panel completo) por header Authorization o query ?token=."""
    try:
        verify_jwt_in_request(optional=True)
        claims = get_jwt() or {}
        uid = _extract_uid(get_jwt_identity())
        if uid:
            user = db.session.get(User, uid)
            if user and user.activo and user.rol in ('admin', 'vendedor'):
                if claims.get('pos_scope') == 'colectivo' and user.rol != 'admin':
                    return None
                return user
    except Exception:
        pass

    raw_token = (request.args.get('token') or '').strip()
    if not raw_token:
        return None
    try:
        decoded = decode_token(raw_token)
        uid = _extract_uid(decoded.get('sub'))
        if not uid:
            return None
        user = db.session.get(User, uid)
        if user and user.activo and user.rol in ('admin', 'vendedor'):
            if decoded.get('pos_scope') == 'colectivo' and user.rol != 'admin':
                return None
            return user
    except Exception:
        return None
    return None


def is_staff_request() -> bool:
    """Indica si la solicitud proviene de un usuario autenticado con rol 'admin' o 'vendedor' de panel completo."""
    return bool(get_staff_from_request_or_query())


def staff_required(fn):
    """Permite acceso únicamente a usuarios autenticados con rol 'admin' o 'vendedor' (excluye sesiones aisladas de Colectivo)."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            verify_jwt_in_request()
        except Exception:
            return jsonify({'error': 'Debes iniciar sesión para realizar esta operación.'}), 401

        identity = get_jwt_identity()
        claims = get_jwt() or {}
        uid = _extract_uid(identity)
        rol_claim = identity.get('rol') if isinstance(identity, dict) else claims.get('rol')

        user = db.session.get(User, uid) if uid else None
        if not user or not user.activo:
            return jsonify({'error': 'Sesión inválida o cuenta inactiva. Inicia sesión nuevamente.'}), 401
        rol_real = user.rol or rol_claim
        if rol_real not in ('admin', 'vendedor'):
            return jsonify({'error': 'Acceso restringido al personal autorizado de Shiny Skin.'}), 403
        if claims.get('pos_scope') == 'colectivo' and rol_real != 'admin':
            return jsonify({'error': 'Tu sesión de Caja Colectivo solo tiene acceso al Punto de Venta.'}), 403
        return fn(*args, **kwargs)
    return wrapper


def colectivo_required(fn):
    """Permite acceso al POS del Colectivo a vendedoras con PIN activo o a la Administradora."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            verify_jwt_in_request()
        except Exception:
            return jsonify({'error': 'Ingresa tu PIN en la Caja del Colectivo para continuar.'}), 401

        uid = _extract_uid(get_jwt_identity())
        user = db.session.get(User, uid) if uid else None
        if not user or not user.activo:
            return jsonify({'error': 'Tu acceso fue pausado o desactivado por Administración.'}), 401
        if user.rol == 'admin':
            return fn(*args, **kwargs)
        if user.rol == 'vendedor' and user.pos_pin_enabled and user.pos_pin_hash:
            return fn(*args, **kwargs)
        return jsonify({'error': 'Tu cuenta no tiene acceso habilitado al Punto de Venta del Colectivo.'}), 403
    return wrapper


def admin_required(fn):
    """Permite acceso únicamente a usuarios autenticados con rol 'admin'."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            verify_jwt_in_request()
        except Exception:
            return jsonify({'error': 'Debes iniciar sesión como Administrador.'}), 401

        identity = get_jwt_identity()
        uid = _extract_uid(identity)
        user = db.session.get(User, uid) if uid else None
        if not user or not user.activo or user.rol != 'admin':
            return jsonify({'error': 'Esta función requiere permisos de Administrador.'}), 403
        return fn(*args, **kwargs)
    return wrapper


def upsert_client(nombre: str, telefono: str = None, email: str = None, direccion: str = None):
    """Busca o registra automáticamente un cliente en la cartera (HU-05 / UC20)."""
    if not nombre or nombre.strip().lower() in ('consumidor final', 'cliente general', ''):
        return None
    nombre_clean = nombre.strip()
    tel_clean = (telefono or '').strip() or None
    email_clean = (email or '').strip().lower() or None
    dir_clean = (direccion or '').strip() or None

    client = None
    if tel_clean:
        client = Client.query.filter_by(telefono=tel_clean).first()
    if not client and email_clean:
        client = Client.query.filter(db.func.lower(Client.email) == email_clean).first()
    if not client:
        client = Client.query.filter(db.func.lower(Client.nombre) == nombre_clean.lower()).first()

    if client:
        if tel_clean and not client.telefono:
            client.telefono = tel_clean
        if email_clean and not client.email:
            client.email = email_clean
        if dir_clean:
            client.direccion = dir_clean
    else:
        client = Client(
            nombre=nombre_clean,
            telefono=tel_clean,
            email=email_clean,
            direccion=dir_clean
        )
        db.session.add(client)
        db.session.flush()
    return client


def matches_sale_search(
    raw_query: str,
    numero: str = '',
    nombre_cliente: str = '',
    telefono: str = '',
    notas: str = '',
    items=None,
    extra_ref: str = '',
) -> bool:
    """
    Coincidencia inteligente para buscar facturas o pedidos por:
      - N.° de factura / pedido, nombre o teléfono del cliente, notas
      - Código oficial del producto/tono (SS###, LM###, respetando el tono exacto vendido)
      - SKU (ej. SKN-S14-012, NAV-CMB-001) o nombre/marca/tono del producto
    """
    raw = (raw_query or '').strip()
    if not raw:
        return True
    q_norm = strip_accents(raw)
    code_norm = re.sub(r'[\s\-_]+', '', q_norm).upper()
    tokens = [t for t in q_norm.split() if t]

    header_bits = [
        strip_accents(numero or ''),
        strip_accents(extra_ref or ''),
        strip_accents(nombre_cliente or ''),
        strip_accents(telefono or ''),
        strip_accents(notas or ''),
    ]
    header_hay = ' '.join(b for b in header_bits if b)
    if q_norm in header_hay:
        return True
    if code_norm:
        for ref_s in (numero, extra_ref, telefono):
            ref_code = re.sub(r'[\s\-_]+', '', str(ref_s or '')).upper()
            if ref_code and code_norm in ref_code:
                return True

    all_hay_parts = [header_hay]
    for it in (items or []):
        it_name = strip_accents(getattr(it, 'nombre_producto', '') or '')
        if it_name:
            if q_norm in it_name:
                return True
            all_hay_parts.append(it_name)
        prod = getattr(it, 'product', None)
        if prod:
            p_name = strip_accents(prod.nombre or '')
            p_brand = strip_accents(prod.marca.nombre) if getattr(prod, 'marca', None) else ''
            p_sku = str(prod.sku or '').strip().upper()
            item_code = prod.resolve_line_item_code(getattr(it, 'nombre_producto', '') or '')

            if p_name and q_norm in p_name:
                return True
            if p_sku:
                sku_clean = re.sub(r'[\s\-_]+', '', p_sku)
                if code_norm and code_norm in sku_clean:
                    return True
                all_hay_parts.append(p_sku.lower())
            if item_code:
                ic_clean = re.sub(r'[\s\-_]+', '', item_code).upper()
                if code_norm and code_norm in ic_clean:
                    return True
                all_hay_parts.append(item_code.lower())
            else:
                # Respaldo solo si el ítem no tiene tono específico resuelto
                for c in prod.get_all_codes():
                    c_clean = re.sub(r'[\s\-_]+', '', c).upper()
                    if code_norm and code_norm in c_clean:
                        return True
                    all_hay_parts.append(c.lower())
            if p_name:
                all_hay_parts.append(p_name)
            if p_brand:
                all_hay_parts.append(p_brand)

    if len(tokens) >= 2 and not re.match(r'^(?:ss|lm|nav)\s*[-]?\s*\d+$', q_norm):
        full_hay = ' '.join(all_hay_parts)
        if all(tk in full_hay for tk in tokens):
            return True
    return False
