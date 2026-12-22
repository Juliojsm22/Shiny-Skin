import json
import re
import secrets
import time
from datetime import datetime, timedelta
from flask import Blueprint, jsonify, request, current_app
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Product, Invoice, InvoiceItem, InventoryMovement, SystemState
from routes.utils import (
    admin_required, colectivo_required, get_current_user_obj,
    now_ni_naive, today_ni, strip_accents, upsert_client,
    validate_full_name, validate_ni_phone, parse_sale_datetime
)
from routes.invoices import generar_numero_factura
from fifo_service import consume_fifo_lots, sync_product_cost_from_lots
from combo_service import (
    is_combo_product,
    load_products_by_sku,
    build_combo_live_options_and_components,
    validate_sale_lines_with_combos,
    deduct_combo_components,
    sync_all_combo_stocks,
)

colectivo_bp = Blueprint('colectivo', __name__)

PIN_RE = re.compile(r'^\d{4,6}$')
DEFAULT_COLECTIVO_CONFIG = {
    'activo': True,
    'permitir_descuentos': True,
    'max_descuento_pct': 20.0,
    'ver_ventas_hoy': False,
}

# Protección simple en memoria contra fuerza bruta de PIN (máx. 10 fallos en 5 min por IP)
_PIN_FAILS = {}
_PIN_WINDOW_SEC = 300
_PIN_MAX_FAILS = 10


def _client_ip() -> str:
    fwd = (request.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
    return fwd or (request.remote_addr or 'local')


def _is_pin_rate_limited(ip: str) -> bool:
    now = time.time()
    recent = [t for t in _PIN_FAILS.get(ip, []) if now - t < _PIN_WINDOW_SEC]
    _PIN_FAILS[ip] = recent
    return len(recent) >= _PIN_MAX_FAILS


def _record_pin_fail(ip: str):
    now = time.time()
    recent = [t for t in _PIN_FAILS.get(ip, []) if now - t < _PIN_WINDOW_SEC]
    recent.append(now)
    _PIN_FAILS[ip] = recent


def _clear_pin_fails(ip: str):
    _PIN_FAILS.pop(ip, None)


def get_colectivo_config() -> dict:
    cfg = dict(DEFAULT_COLECTIVO_CONFIG)
    row = db.session.get(SystemState, 'colectivo_config')
    if row and row.value:
        try:
            parsed = json.loads(row.value)
            if isinstance(parsed, dict):
                cfg['activo'] = bool(parsed.get('activo', True))
                cfg['permitir_descuentos'] = bool(parsed.get('permitir_descuentos', True))
                cfg['max_descuento_pct'] = max(0.0, min(100.0, float(parsed.get('max_descuento_pct', 20.0))))
                cfg['ver_ventas_hoy'] = bool(parsed.get('ver_ventas_hoy', False))
        except Exception:
            pass
    return cfg


def save_colectivo_config(cfg: dict) -> dict:
    clean = {
        'activo': bool(cfg.get('activo', True)),
        'permitir_descuentos': bool(cfg.get('permitir_descuentos', True)),
        'max_descuento_pct': round(max(0.0, min(100.0, float(cfg.get('max_descuento_pct', 20.0)))), 1),
        'ver_ventas_hoy': bool(cfg.get('ver_ventas_hoy', False)),
    }
    row = db.session.get(SystemState, 'colectivo_config')
    val = json.dumps(clean, ensure_ascii=False)
    if row:
        row.value = val
    else:
        db.session.add(SystemState(key='colectivo_config', value=val))
    db.session.commit()
    return clean


def _find_pin_collision(pin: str, exclude_user_id: int = None):
    """Evita que dos vendedoras activas compartan exactamente el mismo PIN (para ingreso directo en 4 toques)."""
    q = User.query.filter(
        User.rol == 'vendedor',
        User.activo.is_(True),
        User.pos_pin_enabled.is_(True),
        User.pos_pin_hash.isnot(None)
    )
    if exclude_user_id:
        q = q.filter(User.id != exclude_user_id)
    for other in q.all():
        if check_password_hash(other.pos_pin_hash, pin):
            return other
    return None


def _issue_colectivo_token(user: User) -> str:
    return create_access_token(
        identity=str(user.id),
        expires_delta=timedelta(hours=14),
        additional_claims={
            'email': user.email,
            'rol': user.rol,
            'nombre': user.nombre,
            'pos_scope': 'colectivo',
        }
    )


def _sale_safe_product(p: Product, all_by_sku: dict = None) -> dict:
    """Versión pública/caja de producto: SIN precio_costo ni porcentaje_ganancia."""
    d = {
        'id': p.id,
        'nombre': p.nombre,
        'sku': p.sku,
        'codigo': (p.codigo or '').strip().upper() or None,
        'marca': p.marca.nombre if p.marca else None,
        'linea': p.linea_nombre,
        'categoria': p.categoria.nombre if p.categoria else None,
        'tamano': p.tamano,
        'tono': p.tono,
        'precio_venta': round(float(p.precio_venta or 0), 2),
        'descuento': round(float(p.descuento or 0), 2),
        'precio_final': p.precio_final,
        'stock': int(p.stock or 0),
        'stock_fisico': int(p.stock_fisico if p.stock_fisico is not None else (p.stock or 0)),
        'stock_online': int(p.stock_online if p.stock_online is not None else 0),
        'imagen_url': p.imagen_url,
        'imagenes_tonos': p.get_imagenes_tonos(),
        'stock_tonos': p.get_stock_tonos(),
        'codigos_tonos': p.get_codigos_tonos(),
        'es_combo': is_combo_product(p),
        'es_nuevo': bool(p.es_nuevo),
        'es_destacado': bool(p.es_destacado),
        'activo': bool(p.activo),
    }
    if all_by_sku is not None and is_combo_product(p):
        build_combo_live_options_and_components(d, all_by_sku)
    return d


# ==================== ENDPOINTS POS COLECTIVO (VENDEDORAS) ====================

@colectivo_bp.route('/estado', methods=['GET'])
def estado_colectivo():
    """Devuelve si el POS del Colectivo está abierto y los nombres visibles de las chicas habilitadas."""
    cfg = get_colectivo_config()
    sellers = User.query.filter(
        User.rol == 'vendedor',
        User.activo.is_(True),
        User.pos_pin_enabled.is_(True),
        User.pos_pin_hash.isnot(None)
    ).order_by(User.nombre.asc()).all()
    return jsonify({
        'activo': cfg['activo'],
        'vendedoras': [
            {
                'id': u.id,
                'nombre': u.nombre,
                'primer_nombre': (u.nombre or 'V').split()[0],
                'inicial': (u.nombre or 'V')[0].upper(),
            }
            for u in sellers
        ],
    })


@colectivo_bp.route('/login-pin', methods=['POST'])
def login_pin():
    """Ingreso ultra-rápido por PIN de 4–6 dígitos para vendedoras del Colectivo (sin usuario ni correo)."""
    ip = _client_ip()
    if _is_pin_rate_limited(ip):
        return jsonify({'error': 'Demasiados intentos incorrectos. Espera unos minutos e intenta nuevamente.'}), 429

    cfg = get_colectivo_config()
    if not cfg['activo']:
        return jsonify({'error': 'El Punto de Venta del Colectivo está bloqueado temporalmente por Administración.'}), 403

    data = request.get_json(silent=True) or {}
    pin = str(data.get('pin') or '').strip()
    target_uid = data.get('user_id')

    if not PIN_RE.match(pin):
        _record_pin_fail(ip)
        return jsonify({'error': 'Ingresa un PIN numérico válido (4 a 6 dígitos).'}), 400

    q = User.query.filter(
        User.rol == 'vendedor',
        User.activo.is_(True),
        User.pos_pin_enabled.is_(True),
        User.pos_pin_hash.isnot(None)
    )
    if target_uid not in (None, ''):
        try:
            q = q.filter(User.id == int(target_uid))
        except (TypeError, ValueError):
            return jsonify({'error': 'Vendedora inválida.'}), 400

    matched = None
    for candidate in q.all():
        if check_password_hash(candidate.pos_pin_hash, pin):
            matched = candidate
            break

    if not matched:
        _record_pin_fail(ip)
        return jsonify({'error': 'PIN incorrecto o acceso desactivado. Verifica con Administración.'}), 401

    _clear_pin_fails(ip)
    matched.ultimo_acceso = now_ni_naive()
    db.session.commit()

    token = _issue_colectivo_token(matched)
    return jsonify({
        'token': token,
        'vendedora': {
            'id': matched.id,
            'nombre': matched.nombre,
            'primer_nombre': (matched.nombre or 'V').split()[0],
            'inicial': (matched.nombre or 'V')[0].upper(),
            'rol': 'vendedor',
            'pos_scope': 'colectivo',
        },
        'config': cfg,
    })


@colectivo_bp.route('/catalogo', methods=['GET'])
@colectivo_required
def catalogo_colectivo():
    """Catálogo seguro para caja POS (solo precios de venta, fotos, tonos y existencias — sin costos ni márgenes)."""
    user = get_current_user_obj()
    cfg = get_colectivo_config()
    if not cfg['activo'] and user.rol != 'admin':
        return jsonify({'error': 'El Punto de Venta del Colectivo fue bloqueado por Administración.'}), 403

    products = Product.query.filter_by(activo=True).order_by(Product.nombre.asc()).all()
    raw_codigo = (request.args.get('codigo') or '').strip()
    if raw_codigo:
        needle = re.sub(r'[\s\-_]+', '', raw_codigo).upper()
        filtered = []
        for p in products:
            candidates = p.get_all_codes()
            if p.sku:
                candidates.append(str(p.sku).strip().upper())
            if any(needle in re.sub(r'[\s\-_]+', '', c).upper() for c in candidates):
                filtered.append(p)
        products = filtered
    all_by_sku = load_products_by_sku()
    return jsonify({
        'config': cfg,
        'productos': [_sale_safe_product(p, all_by_sku) for p in products],
    })


@colectivo_bp.route('/venta', methods=['POST'])
@colectivo_required
def registrar_venta_colectivo():
    """Registra una venta rápida en el Colectivo, descuenta stock físico (SHAP) y tono exacto, y devuelve comprobante."""
    user = get_current_user_obj()
    cfg = get_colectivo_config()
    if not cfg['activo'] and user.rol != 'admin':
        return jsonify({'error': 'El Punto de Venta del Colectivo está bloqueado por Administración.'}), 403

    data = request.get_json(silent=True) or {}
    sale_dt, err_fecha = parse_sale_datetime(data.get('fecha') or data.get('fecha_venta'))
    if err_fecha:
        return jsonify({'error': err_fecha}), 400

    items_data = data.get('items') or []
    if not isinstance(items_data, list) or not items_data:
        return jsonify({'error': 'Agrega al menos un producto a la venta.'}), 400

    raw_nombre = (data.get('nombre_cliente') or 'Consumidor Final').strip() or 'Consumidor Final'
    nombre_cliente, err_n = validate_full_name(raw_nombre, required=True, field_label='El nombre del cliente')
    if err_n:
        return jsonify({'error': err_n}), 400

    metodo_pago = (data.get('metodo_pago') or 'efectivo').strip().lower()
    if metodo_pago not in ('efectivo', 'transferencia', 'tarjeta'):
        metodo_pago = 'efectivo'

    # Agrupar cantidades por producto y por variante (tono/aroma/opciones de combo)
    lineas_detalle = {}
    for raw in items_data:
        if not isinstance(raw, dict):
            return jsonify({'error': 'Formato inválido en los productos de la venta.'}), 400
        pid = raw.get('product_id') or raw.get('id')
        tono_item = str(raw.get('tono') or '').strip()[:180]
        try:
            pid = int(pid)
            qty = int(raw.get('cantidad', 1))
        except (TypeError, ValueError):
            return jsonify({'error': 'Cantidad o producto inválido.'}), 400
        if qty <= 0:
            return jsonify({'error': 'La cantidad debe ser mayor a cero.'}), 400
        line_key = (pid, tono_item)
        lineas_detalle[line_key] = lineas_detalle.get(line_key, 0) + qty

    productos_map = {}
    lineas_raw_list = []
    for (pid, tono_item), qty in lineas_detalle.items():
        if pid not in productos_map:
            product = db.session.get(Product, pid)
            if not product or not product.activo:
                return jsonify({'error': f'El producto #{pid} no está disponible.'}), 400
            productos_map[pid] = product
        lineas_raw_list.append((productos_map[pid], tono_item, qty))

    all_by_sku = load_products_by_sku()
    resolved_meta, err_stock = validate_sale_lines_with_combos(
        lineas_raw_list,
        all_by_sku,
        prefer_fisico=True,
    )
    if err_stock:
        return jsonify({'error': err_stock}), 400

    # Calcular subtotal (precios oficiales del servidor, NO manipulables por cliente)
    subtotal = 0.0
    inv_items = []
    lineas_canon_list = []
    for idx, (product, _raw_t, qty) in enumerate(lineas_raw_list):
        meta = resolved_meta[idx]
        tono_item = meta.get('canonical_tono') or ''
        precio = product.precio_final
        item_sub = round(precio * qty, 2)
        subtotal += item_sub
        nombre_linea = f'{product.nombre} ({tono_item})' if tono_item and tono_item.lower() not in product.nombre.lower() else product.nombre
        inv_item = InvoiceItem(
            product_id=product.id,
            nombre_producto=nombre_linea[:200],
            cantidad=qty,
            precio_unitario=round(precio, 2),
            descuento=0,
            subtotal=item_sub,
        )
        inv_items.append(inv_item)
        lineas_canon_list.append((product, tono_item, qty, inv_item, meta))
    subtotal = round(subtotal, 2)

    # Descuento manual en caja Colectivo (soporta porcentaje % o monto fijo en C$, respetando el tope Admin)
    descuento_monto = 0.0
    tipo_descuento = (data.get('tipo_descuento') or '').strip().lower()
    raw_desc_pct = 0.0
    raw_desc_amt = data.get('descuento') if data.get('descuento') not in (None, '') else data.get('descuento_monto')
    has_pct = data.get('descuento_pct') not in (None, '', 0, '0')
    has_amt = raw_desc_amt not in (None, '', 0, '0')

    if tipo_descuento not in ('porcentaje', 'monto'):
        tipo_descuento = 'monto' if (has_amt and not has_pct) else 'porcentaje'

    desc_tag = ''
    if (tipo_descuento == 'porcentaje' and has_pct) or (tipo_descuento == 'monto' and has_amt):
        if not cfg['permitir_descuentos'] and user.rol != 'admin':
            return jsonify({'error': 'Los descuentos manuales en caja están deshabilitados por Administración.'}), 403
        max_pct_cfg = float(cfg.get('max_descuento_pct', 20.0))
        if tipo_descuento == 'monto':
            try:
                amt_val = max(0.0, round(float(raw_desc_amt or 0), 2))
            except (TypeError, ValueError):
                return jsonify({'error': 'Monto de descuento inválido.'}), 400
            descuento_monto = min(subtotal, amt_val)
            max_allowed_c = round(subtotal * (max_pct_cfg / 100.0), 2)
            if user.rol != 'admin' and descuento_monto > max_allowed_c + 0.05:
                return jsonify({
                    'error': f'El descuento máximo permitido en caja es {max_pct_cfg:g}% (hasta C$ {max_allowed_c:.2f} en esta venta).'
                }), 400
            if descuento_monto > 0:
                desc_tag = f'[Desc: -C$ {descuento_monto:.2f}]'
        else:
            try:
                raw_desc_pct = max(0.0, float(data.get('descuento_pct') or 0))
            except (TypeError, ValueError):
                return jsonify({'error': 'Porcentaje de descuento inválido.'}), 400
            if raw_desc_pct > max_pct_cfg and user.rol != 'admin':
                return jsonify({'error': f'El descuento máximo permitido en caja es {max_pct_cfg:g}%.'}), 400
            descuento_monto = min(subtotal, round(subtotal * (raw_desc_pct / 100.0), 2))
            if descuento_monto > 0:
                desc_tag = f'[Desc: -{raw_desc_pct:g}%]'

    base_imponible = max(0.0, round(subtotal - descuento_monto, 2))
    iva_rate = float(current_app.config.get('IVA_RATE', 0.0))
    iva = round(base_imponible * iva_rate, 2)
    total = round(base_imponible + iva, 2)

    monto_recibido = data.get('monto_recibido')
    cambio = 0.0
    if metodo_pago == 'efectivo' and monto_recibido not in (None, ''):
        try:
            monto_recibido = float(monto_recibido)
        except (TypeError, ValueError):
            return jsonify({'error': 'El efectivo recibido debe ser un monto válido.'}), 400
        if monto_recibido < total:
            return jsonify({'error': f'El efectivo recibido (C$ {monto_recibido:.2f}) es menor al total (C$ {total:.2f}).'}), 400
        cambio = max(0.0, round(monto_recibido - total, 2))
    else:
        monto_recibido = total if metodo_pago != 'efectivo' else None

    client = upsert_client(nombre_cliente)
    numero_factura = generar_numero_factura(ref_dt=sale_dt)
    notas = (data.get('notas') or '').strip()
    motivo_desc = (data.get('motivo_descuento') or '').strip()
    extra_notes = ' · '.join(x for x in (desc_tag, motivo_desc, notas) if x)
    notas_full = f'[Colectivo · {user.nombre}]' + (f' {extra_notes}' if extra_notes else '')

    invoice = Invoice(
        numero_factura=numero_factura,
        order_id=None,
        client_id=client.id if client else None,
        user_id=user.id,
        nombre_cliente=nombre_cliente,
        canal='colectivo',
        tipo_descuento=tipo_descuento,
        subtotal=subtotal,
        descuento=descuento_monto,
        iva=iva,
        total=total,
        metodo_pago=metodo_pago,
        monto_recibido=monto_recibido,
        cambio=cambio,
        estado='pagada',
        fecha=sale_dt,
        notas=notas_full[:250],
        items=inv_items,
    )
    db.session.add(invoice)
    db.session.flush()

    # Descontar stock priorizando tienda física (SHAP) — individuales o componentes de combo (con PEPS/FIFO)
    updated_products = []
    affected_prods = {}
    for product, tono_item, qty, inv_item, meta in lineas_canon_list:
        if meta.get('is_combo'):
            combo_res = deduct_combo_components(
                combo_product=product,
                qty=qty,
                resolved_components=meta['components'],
                prefer_fisico=True,
                ref_label=f'Venta Colectivo {numero_factura} ({user.nombre})',
                user_id=user.id,
                sale_dt=sale_dt,
            )
            inv_item.costo_unitario_c = combo_res['costo_unitario_c']
            inv_item.costo_total_c = combo_res['costo_total_c']
            inv_item.costo_lotes_json = combo_res['breakdown_json']
            for c in meta['components']:
                affected_prods[c['product'].id] = c['product']
        else:
            stock_ant = product.stock or 0
            fifo = consume_fifo_lots(product, qty, prefer_fisico=True, tono=tono_item or None)
            inv_item.costo_unitario_c = fifo['costo_unitario_c']
            inv_item.costo_total_c = fifo['costo_total_c']
            inv_item.costo_lotes_json = fifo['breakdown_json']
            ubicacion = product.deduct_stock(qty, prefer_fisico=True, tono=tono_item or None)
            sync_product_cost_from_lots(product)
            motivo_k = f'Venta Colectivo {numero_factura} ({user.nombre})' + (f' · {tono_item}' if tono_item else '')
            db.session.add(InventoryMovement(
                product_id=product.id,
                tipo='venta',
                ubicacion=ubicacion,
                cantidad=qty,
                stock_anterior=stock_ant,
                stock_nuevo=product.stock,
                costo_unitario_c=fifo['costo_unitario_c'],
                costo_total_c=fifo['costo_total_c'],
                lot_id=fifo['lot_id'],
                motivo=motivo_k[:200],
                user_id=user.id,
                fecha=sale_dt,
            ))
            affected_prods[product.id] = product

    sync_all_combo_stocks(all_by_sku)
    # Incluir combos afectados en productos_actualizados para refrescar la caja al instante
    for sku_k, p_obj in all_by_sku.items():
        if is_combo_product(p_obj):
            affected_prods[p_obj.id] = p_obj

    db.session.commit()
    for p_obj in affected_prods.values():
        updated_products.append(_sale_safe_product(p_obj, all_by_sku))

    return jsonify({
        'factura': invoice.to_dict(),
        'productos_actualizados': updated_products,
    }), 201


@colectivo_bp.route('/mis-ventas-hoy', methods=['GET'])
@colectivo_required
def mis_ventas_hoy():
    """Solo disponible si Administración habilita ver_ventas_hoy en configuración del Colectivo."""
    user = get_current_user_obj()
    cfg = get_colectivo_config()
    if not cfg['ver_ventas_hoy'] and user.rol != 'admin':
        return jsonify({'error': 'La consulta de historial de ventas está deshabilitada por Administración.'}), 403

    hoy_inicio = datetime.combine(today_ni(), datetime.min.time())
    q = Invoice.query.filter(
        Invoice.canal == 'colectivo',
        Invoice.estado != 'anulada',
        Invoice.fecha >= hoy_inicio,
    )
    if user.rol != 'admin':
        q = q.filter(Invoice.user_id == user.id)
    facturas = q.order_by(Invoice.fecha.desc()).all()
    return jsonify({
        'ventas': [f.to_dict() for f in facturas],
        'total_hoy': round(sum(float(f.total or 0) for f in facturas), 2),
        'cantidad': len(facturas),
    })


# ==================== CONTROL TOTAL DEL ADMIN ====================

@colectivo_bp.route('/admin/config', methods=['GET'])
@admin_required
def admin_get_colectivo_config():
    cfg = get_colectivo_config()
    hoy_inicio = datetime.combine(today_ni(), datetime.min.time())

    # Ventas de hoy en Colectivo desglosadas por vendedora
    ventas_hoy = Invoice.query.filter(
        Invoice.canal == 'colectivo',
        Invoice.estado != 'anulada',
        Invoice.fecha >= hoy_inicio,
    ).all()

    stats_by_uid = {}
    efectivo_hoy = 0.0
    transferencia_hoy = 0.0
    tarjeta_hoy = 0.0
    for inv in ventas_hoy:
        tot = float(inv.total or 0)
        mp = (inv.metodo_pago or 'efectivo').lower()
        if mp == 'efectivo':
            efectivo_hoy += tot
        elif mp == 'transferencia':
            transferencia_hoy += tot
        else:
            tarjeta_hoy += tot
        uid = inv.user_id or 0
        bucket = stats_by_uid.setdefault(uid, {'ventas': 0, 'monto': 0.0})
        bucket['ventas'] += 1
        bucket['monto'] = round(bucket['monto'] + tot, 2)

    vendedoras = User.query.filter_by(rol='vendedor').order_by(User.pos_pin_enabled.desc(), User.nombre.asc()).all()
    v_list = []
    for u in vendedoras:
        st = stats_by_uid.get(u.id, {'ventas': 0, 'monto': 0.0})
        v_list.append({
            'id': u.id,
            'nombre': u.nombre,
            'username': u.username,
            'email': u.email,
            'telefono': u.telefono,
            'activo': bool(u.activo),
            'pos_pin_enabled': bool(u.pos_pin_enabled),
            'tiene_pin': bool(u.pos_pin_hash),
            'ultimo_acceso': u.ultimo_acceso.isoformat() if u.ultimo_acceso else None,
            'ventas_hoy': st['ventas'],
            'monto_hoy': st['monto'],
        })

    return jsonify({
        'config': cfg,
        'vendedoras': v_list,
        'resumen_hoy': {
            'total_ventas': len(ventas_hoy),
            'ingresos_hoy': round(sum(float(v.total or 0) for v in ventas_hoy), 2),
            'efectivo_hoy': round(efectivo_hoy, 2),
            'transferencia_hoy': round(transferencia_hoy, 2),
            'tarjeta_hoy': round(tarjeta_hoy, 2),
        },
    })


@colectivo_bp.route('/admin/config', methods=['PUT'])
@admin_required
def admin_update_colectivo_config():
    data = request.get_json(silent=True) or {}
    cfg = get_colectivo_config()
    if 'activo' in data:
        cfg['activo'] = bool(data['activo'])
    if 'permitir_descuentos' in data:
        cfg['permitir_descuentos'] = bool(data['permitir_descuentos'])
    if 'max_descuento_pct' in data:
        try:
            cfg['max_descuento_pct'] = float(data['max_descuento_pct'])
        except (TypeError, ValueError):
            return jsonify({'error': 'El porcentaje máximo de descuento debe ser un número válido.'}), 400
    if 'ver_ventas_hoy' in data:
        cfg['ver_ventas_hoy'] = bool(data['ver_ventas_hoy'])
    saved = save_colectivo_config(cfg)
    return jsonify({'message': 'Configuración del POS Colectivo actualizada.', 'config': saved})


@colectivo_bp.route('/admin/vendedoras', methods=['POST'])
@admin_required
def admin_create_vendedora_colectivo():
    """Crea una vendedora del Colectivo con solo Nombre + PIN (sin pedir correo ni contraseña)."""
    data = request.get_json(silent=True) or {}
    nombre, err_n = validate_full_name(data.get('nombre'), required=True, field_label='El nombre de la vendedora')
    if err_n:
        return jsonify({'error': err_n}), 400
    telefono, err_t = validate_ni_phone(data.get('telefono'), required=False, field_label='El teléfono')
    if err_t:
        return jsonify({'error': err_t}), 400

    pin = str(data.get('pin') or '').strip()
    if not PIN_RE.match(pin):
        return jsonify({'error': 'El PIN debe tener entre 4 y 6 dígitos numéricos (ej. 1425).'}), 400

    collision = _find_pin_collision(pin)
    if collision:
        return jsonify({'error': f'Ese PIN ya está asignado a "{collision.nombre}". Elige otro PIN distinto.'}), 400

    slug = re.sub(r'[^a-z0-9]+', '', strip_accents(nombre))[:18] or 'chica'
    base_user = f'colectivo_{slug}'
    username = base_user
    idx = 1
    while User.query.filter(db.func.lower(User.username) == username.lower()).first():
        username = f'{base_user}{idx}'
        idx += 1

    email = f'{username}@colectivo.shinyskin.ni'
    while User.query.filter(db.func.lower(User.email) == email.lower()).first():
        email = f'{username}_{secrets.randbelow(999)}@colectivo.shinyskin.ni'

    # Contraseña interna aleatoria fuerte (no la necesita; entra solo con PIN en /colectivo)
    user = User(
        nombre=nombre,
        username=username,
        email=email,
        password_hash=generate_password_hash(secrets.token_urlsafe(24)),
        rol='vendedor',
        telefono=telefono,
        activo=True,
        pos_pin_hash=generate_password_hash(pin),
        pos_pin_enabled=True,
    )
    db.session.add(user)
    db.session.commit()
    return jsonify({
        'message': f'Vendedora "{user.nombre}" agregada al POS Colectivo.',
        'vendedora': user.to_dict(),
    }), 201


@colectivo_bp.route('/admin/vendedoras/<int:user_id>', methods=['PUT'])
@admin_required
def admin_update_vendedora_colectivo(user_id):
    user = db.session.get(User, user_id)
    if not user or user.rol != 'vendedor':
        return jsonify({'error': 'Vendedora no encontrada.'}), 404

    data = request.get_json(silent=True) or {}
    if 'nombre' in data and str(data.get('nombre') or '').strip():
        nombre, err_n = validate_full_name(data.get('nombre'), required=True, field_label='El nombre de la vendedora')
        if err_n:
            return jsonify({'error': err_n}), 400
        user.nombre = nombre
    if 'telefono' in data:
        telefono, err_t = validate_ni_phone(data.get('telefono'), required=False, field_label='El teléfono')
        if err_t:
            return jsonify({'error': err_t}), 400
        user.telefono = telefono

    if 'pin' in data and str(data.get('pin') or '').strip():
        pin = str(data.get('pin')).strip()
        if not PIN_RE.match(pin):
            return jsonify({'error': 'El PIN debe tener entre 4 y 6 dígitos numéricos.'}), 400
        collision = _find_pin_collision(pin, exclude_user_id=user.id)
        if collision:
            return jsonify({'error': f'Ese PIN ya pertenece a "{collision.nombre}". Elige otro PIN distinto.'}), 400
        user.pos_pin_hash = generate_password_hash(pin)
        if 'pos_pin_enabled' not in data:
            user.pos_pin_enabled = True

    if 'pos_pin_enabled' in data:
        want_enable = bool(data['pos_pin_enabled'])
        if want_enable and not user.pos_pin_hash:
            return jsonify({'error': 'Asigna primero un PIN de 4–6 dígitos antes de habilitar el acceso al Colectivo.'}), 400
        user.pos_pin_enabled = want_enable
        if want_enable and not user.activo:
            user.activo = True

    if 'activo' in data:
        user.activo = bool(data['activo'])
        if not user.activo:
            user.pos_pin_enabled = False

    db.session.commit()
    return jsonify({
        'message': f'Acceso de "{user.nombre}" actualizado.',
        'vendedora': user.to_dict(),
    })


@colectivo_bp.route('/admin/vendedoras/<int:user_id>', methods=['DELETE'])
@admin_required
def admin_disable_vendedora_colectivo(user_id):
    user = db.session.get(User, user_id)
    if not user or user.rol != 'vendedor':
        return jsonify({'error': 'Vendedora no encontrada.'}), 404
    user.pos_pin_enabled = False
    if (user.email or '').endswith('@colectivo.shinyskin.ni'):
        user.activo = False
    db.session.commit()
    return jsonify({'message': f'Acceso al POS Colectivo desactivado para "{user.nombre}".'})
