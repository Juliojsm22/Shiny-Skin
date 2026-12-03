from flask import Blueprint, jsonify, request
from sqlalchemy import func
from models import db, Product, InventoryMovement, OrderItem, InvoiceItem
from routes.utils import admin_required, get_current_user_obj

inventory_bp = Blueprint('inventory', __name__)


@inventory_bp.route('/movimientos', methods=['GET'])
@admin_required
def get_movements():
    product_id = request.args.get('product_id', type=int)
    tipo = request.args.get('tipo')
    ubicacion = request.args.get('ubicacion')
    query = InventoryMovement.query
    if product_id:
        query = query.filter_by(product_id=product_id)
    if tipo:
        query = query.filter_by(tipo=tipo)
    if ubicacion:
        query = query.filter_by(ubicacion=ubicacion)
    movs = query.order_by(InventoryMovement.fecha.desc()).limit(250).all()
    return jsonify([m.to_dict() for m in movs])


@inventory_bp.route('/entrada', methods=['POST'])
@admin_required
def entrada_stock():
    """FRQ-0010 / UC5: Entrada manual de inventario por importación o compra."""
    data = request.get_json(silent=True) or {}
    pid = data.get('product_id')
    try:
        cantidad = int(data.get('cantidad') or 0)
    except (TypeError, ValueError):
        return jsonify({'error': 'La cantidad debe ser un número entero válido.'}), 400
    ubicacion = (data.get('ubicacion') or 'total').lower()

    if not pid or cantidad <= 0:
        return jsonify({'error': 'Selecciona un producto e ingresa una cantidad mayor a cero.'}), 400

    product = Product.query.get_or_404(pid)
    stock_ant = product.stock or 0
    tono_raw = (data.get('tono') or '').strip()
    st_map = product.get_stock_tonos()
    tkey = product.resolve_tone_key(tono_raw) if (tono_raw and st_map) else None

    if tkey is not None:
        if ubicacion == 'online':
            st_map[tkey]['online'] += cantidad
            ubicacion_log = 'online'
        elif ubicacion == 'fisico':
            st_map[tkey]['fisico'] += cantidad
            ubicacion_log = 'fisico'
        else:
            st_map[tkey]['fisico'] += cantidad
            ubicacion_log = 'general'
        st_map[tkey]['stock'] = st_map[tkey]['fisico'] + st_map[tkey]['online']
        product.set_stock_tonos(st_map, resync_totals=True)
    else:
        if ubicacion == 'online':
            product.stock_online = (product.stock_online or 0) + cantidad
            ubicacion_log = 'online'
        elif ubicacion == 'fisico':
            product.stock_fisico = (product.stock_fisico or 0) + cantidad
            ubicacion_log = 'fisico'
        else:
            product.stock_fisico = (product.stock_fisico or 0) + cantidad
            ubicacion_log = 'general'
        product.sync_stock()

    user = get_current_user_obj()
    motivo_txt = (data.get('motivo') or 'Entrada de inventario').strip()
    if tkey:
        motivo_txt = f'{motivo_txt} [{tkey}]'[:200]
    mov = InventoryMovement(
        product_id=product.id,
        tipo='entrada',
        ubicacion=ubicacion_log,
        cantidad=cantidad,
        stock_anterior=stock_ant,
        stock_nuevo=product.stock,
        motivo=motivo_txt,
        user_id=user.id if user else data.get('user_id')
    )
    db.session.add(mov)
    db.session.commit()
    return jsonify({
        'message': 'Entrada de inventario registrada exitosamente.',
        'stock_nuevo': product.stock,
        'stock_fisico': product.stock_fisico,
        'stock_online': product.stock_online,
        'stock_tonos': product.get_stock_tonos(),
        'movimiento': mov.to_dict()
    })


@inventory_bp.route('/salida', methods=['POST'])
@admin_required
def salida_stock():
    """FRQ-0011 / UC5: Salida manual justificada por merma, daño o vencimiento."""
    data = request.get_json(silent=True) or {}
    pid = data.get('product_id')
    try:
        cantidad = int(data.get('cantidad') or 0)
    except (TypeError, ValueError):
        return jsonify({'error': 'La cantidad debe ser un número entero válido.'}), 400
    ubicacion = (data.get('ubicacion') or 'total').lower()
    motivo = (data.get('motivo') or 'Salida por merma / daño').strip()

    if not pid or cantidad <= 0:
        return jsonify({'error': 'Selecciona un producto y una cantidad válida a retirar.'}), 400

    product = Product.query.get_or_404(pid)
    stock_ant = product.stock or 0
    tono_raw = (data.get('tono') or '').strip()
    st_map = product.get_stock_tonos()
    tkey = product.resolve_tone_key(tono_raw) if (tono_raw and st_map) else None

    if tkey is not None:
        if ubicacion == 'fisico':
            disponible = st_map[tkey]['fisico']
            if cantidad > disponible:
                return jsonify({'error': f'Stock insuficiente para "{tkey}" (disponible: {disponible} uds).'}), 400
            st_map[tkey]['fisico'] = disponible - cantidad
            st_map[tkey]['stock'] = st_map[tkey]['fisico'] + st_map[tkey]['online']
            product.set_stock_tonos(st_map, resync_totals=True)
            ubicacion_log = 'fisico'
        elif ubicacion == 'online':
            disponible = st_map[tkey]['online']
            if cantidad > disponible:
                return jsonify({'error': f'Stock insuficiente para "{tkey}" (disponible: {disponible} uds).'}), 400
            st_map[tkey]['online'] = disponible - cantidad
            st_map[tkey]['stock'] = st_map[tkey]['fisico'] + st_map[tkey]['online']
            product.set_stock_tonos(st_map, resync_totals=True)
            ubicacion_log = 'online'
        else:
            disponible = st_map[tkey]['stock']
            if cantidad > disponible:
                return jsonify({'error': f'Stock insuficiente para "{tkey}" (disponible: {disponible} uds).'}), 400
            product.deduct_stock(cantidad, prefer_fisico=True, tono=tkey)
            ubicacion_log = 'general'
        motivo = f'{motivo} [{tkey}]'[:200]
    else:
        if ubicacion == 'fisico':
            disponible = product.stock_fisico or 0
            if cantidad > disponible:
                return jsonify({'error': f'Stock insuficiente (disponible: {disponible} uds).'}), 400
            product.stock_fisico = disponible - cantidad
            product.sync_stock()
            ubicacion_log = 'fisico'
        elif ubicacion == 'online':
            disponible = product.stock_online or 0
            if cantidad > disponible:
                return jsonify({'error': f'Stock insuficiente (disponible: {disponible} uds).'}), 400
            product.stock_online = disponible - cantidad
            product.sync_stock()
            ubicacion_log = 'online'
        else:
            disponible = product.stock or 0
            if cantidad > disponible:
                return jsonify({'error': f'Stock insuficiente (disponible: {disponible} uds).'}), 400
            product.deduct_stock(cantidad, prefer_fisico=True)
            ubicacion_log = 'general'

    user = get_current_user_obj()
    mov = InventoryMovement(
        product_id=product.id,
        tipo='salida',
        ubicacion=ubicacion_log,
        cantidad=cantidad,
        stock_anterior=stock_ant,
        stock_nuevo=product.stock,
        motivo=motivo,
        user_id=user.id if user else None
    )
    db.session.add(mov)
    db.session.commit()
    return jsonify({
        'message': 'Salida por merma/ajuste registrada.',
        'stock_nuevo': product.stock,
        'stock_fisico': product.stock_fisico,
        'stock_online': product.stock_online,
        'stock_tonos': product.get_stock_tonos(),
        'movimiento': mov.to_dict()
    })


@inventory_bp.route('/traslado', methods=['POST'])
@admin_required
def traslado_stock():
    """FRQ-0009: Traslado de existencias entre Concept Store (Físico) y E-commerce (Online)."""
    data = request.get_json(silent=True) or {}
    pid = data.get('product_id')
    try:
        cantidad = int(data.get('cantidad') or 0)
    except (TypeError, ValueError):
        return jsonify({'error': 'La cantidad debe ser un número entero válido.'}), 400
    origen = (data.get('origen') or 'online').lower()

    if not pid or cantidad <= 0:
        return jsonify({'error': 'Selecciona producto y cantidad mayor a cero para trasladar.'}), 400

    product = Product.query.get_or_404(pid)
    tono_raw = (data.get('tono') or '').strip()
    st_map = product.get_stock_tonos()
    tkey = product.resolve_tone_key(tono_raw) if (tono_raw and st_map) else None

    if tkey is not None:
        if origen == 'online':
            if st_map[tkey]['online'] < cantidad:
                return jsonify({'error': f'Stock Online insuficiente para "{tkey}" (disponible: {st_map[tkey]["online"]} uds).'}), 400
            st_map[tkey]['online'] -= cantidad
            st_map[tkey]['fisico'] += cantidad
            detalle = f'Traslado [{tkey}]: Online → Tienda Física (Colectivo)'
            destino = 'fisico'
        else:
            if st_map[tkey]['fisico'] < cantidad:
                return jsonify({'error': f'Stock en Tienda Física insuficiente para "{tkey}" (disponible: {st_map[tkey]["fisico"]} uds).'}), 400
            st_map[tkey]['fisico'] -= cantidad
            st_map[tkey]['online'] += cantidad
            detalle = f'Traslado [{tkey}]: Tienda Física (Colectivo) → Online'
            destino = 'online'
        st_map[tkey]['stock'] = st_map[tkey]['fisico'] + st_map[tkey]['online']
        product.set_stock_tonos(st_map, resync_totals=True)
    else:
        if origen == 'online':
            if (product.stock_online or 0) < cantidad:
                return jsonify({'error': f'Stock Online insuficiente (disponible: {product.stock_online or 0} uds).'}), 400
            product.stock_online -= cantidad
            product.stock_fisico = (product.stock_fisico or 0) + cantidad
            detalle = 'Traslado: Online → Tienda Física (Colectivo)'
            destino = 'fisico'
        else:
            if (product.stock_fisico or 0) < cantidad:
                return jsonify({'error': f'Stock en Tienda Física insuficiente (disponible: {product.stock_fisico or 0} uds).'}), 400
            product.stock_fisico -= cantidad
            product.stock_online = (product.stock_online or 0) + cantidad
            detalle = 'Traslado: Tienda Física (Colectivo) → Online'
            destino = 'online'
        product.sync_stock()

    user = get_current_user_obj()
    mov = InventoryMovement(
        product_id=product.id,
        tipo='traslado',
        ubicacion=destino,
        cantidad=cantidad,
        stock_anterior=product.stock,
        stock_nuevo=product.stock,
        motivo=(data.get('motivo') or detalle)[:200],
        user_id=user.id if user else None
    )
    db.session.add(mov)
    db.session.commit()
    return jsonify({
        'message': detalle,
        'stock_nuevo': product.stock,
        'stock_fisico': product.stock_fisico,
        'stock_online': product.stock_online,
        'stock_tonos': product.get_stock_tonos(),
        'movimiento': mov.to_dict()
    })


@inventory_bp.route('/ajuste', methods=['POST'])
@admin_required
def ajuste_stock():
    data = request.get_json(silent=True) or {}
    pid = data.get('product_id')
    raw_nuevo = data.get('nuevo_stock') if data.get('nuevo_stock') is not None else data.get('stock_nuevo')
    if not pid or raw_nuevo is None:
        return jsonify({'error': 'Producto y nuevo stock exacto son requeridos.'}), 400

    try:
        nuevo_stock = max(0, int(raw_nuevo))
    except (TypeError, ValueError):
        return jsonify({'error': 'El nuevo stock debe ser un número entero válido.'}), 400
    ubicacion = (data.get('ubicacion') or 'total').lower()
    product = Product.query.get_or_404(pid)
    stock_ant = product.stock or 0
    tono_raw = (data.get('tono') or '').strip()
    st_map = product.get_stock_tonos()
    tkey = product.resolve_tone_key(tono_raw) if (tono_raw and st_map) else None

    if tkey is not None:
        if ubicacion == 'fisico':
            st_map[tkey]['fisico'] = nuevo_stock
            ubicacion_log = 'fisico'
        elif ubicacion == 'online':
            st_map[tkey]['online'] = nuevo_stock
            ubicacion_log = 'online'
        else:
            st_map[tkey]['fisico'] = nuevo_stock
            st_map[tkey]['online'] = 0
            ubicacion_log = 'general'
        st_map[tkey]['stock'] = st_map[tkey]['fisico'] + st_map[tkey]['online']
        product.set_stock_tonos(st_map, resync_totals=True)
    else:
        if ubicacion == 'fisico':
            product.stock_fisico = nuevo_stock
            ubicacion_log = 'fisico'
        elif ubicacion == 'online':
            product.stock_online = nuevo_stock
            ubicacion_log = 'online'
        else:
            product.stock_fisico = nuevo_stock
            product.stock_online = 0
            ubicacion_log = 'general'
        product.sync_stock()

    diferencia = product.stock - stock_ant
    user = get_current_user_obj()
    motivo_txt = (data.get('motivo') or 'Conteo físico de inventario').strip()
    if tkey:
        motivo_txt = f'{motivo_txt} [{tkey}]'[:200]
    mov = InventoryMovement(
        product_id=product.id,
        tipo='ajuste',
        ubicacion=ubicacion_log,
        cantidad=abs(diferencia),
        stock_anterior=stock_ant,
        stock_nuevo=product.stock,
        motivo=motivo_txt,
        user_id=user.id if user else data.get('user_id')
    )
    db.session.add(mov)
    db.session.commit()
    return jsonify({
        'message': 'Ajuste de inventario aplicado correctamente.',
        'stock_nuevo': product.stock,
        'stock_fisico': product.stock_fisico,
        'stock_online': product.stock_online,
        'stock_tonos': product.get_stock_tonos(),
        'movimiento': mov.to_dict()
    })


@inventory_bp.route('/resumen', methods=['GET'])
@admin_required
def resumen():
    activos = Product.query.filter_by(activo=True).all()
    total_productos = len(activos)
    criticos = [p for p in activos if (p.stock or 0) <= (p.stock_minimo if p.stock_minimo is not None else 5)]
    stock_critico = sum(1 for p in activos if 0 < (p.stock or 0) <= (p.stock_minimo if p.stock_minimo is not None else 5))
    sin_stock = sum(1 for p in activos if (p.stock or 0) == 0)
    por_vencer = [p for p in activos if p.dias_para_vencer is not None and p.dias_para_vencer <= 60]
    unidades_fisico = sum(p.stock_fisico or 0 for p in activos)
    unidades_online = sum(p.stock_online or 0 for p in activos)
    valor_costo = round(sum((p.stock or 0) * (p.precio_costo or 0) for p in activos), 2)
    valor_venta = round(sum((p.stock or 0) * (p.precio_final or 0) for p in activos), 2)
    return jsonify({
        'total_productos': total_productos,
        'total_unidades': unidades_fisico + unidades_online,
        'stock_critico': stock_critico,
        'stock_critico_count': len(criticos),
        'sin_stock': sin_stock,
        'por_vencer_count': len(por_vencer),
        'unidades_fisico': unidades_fisico,
        'unidades_online': unidades_online,
        'valor_inventario': valor_costo,
        'valor_costo_total': valor_costo,
        'valor_venta_total': valor_venta,
        'ganancia_potencial': round(valor_venta - valor_costo, 2)
    })


@inventory_bp.route('/rotacion', methods=['GET'])
@admin_required
def rotacion_inventario():
    """HU-11 / UC7: Clasificación en Bajo Stock, Sin Stock, Alta Rotación, Stock Estancado y Por Vencer."""
    activos = Product.query.filter_by(activo=True).all()

    # Calcular unidades vendidas por producto (pedidos no cancelados + ventas directas en POS no anuladas)
    from models import Order, Invoice
    ventas_pedidos = dict(
        db.session.query(OrderItem.product_id, func.sum(OrderItem.cantidad))
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.estado != 'cancelado', OrderItem.product_id.isnot(None))
        .group_by(OrderItem.product_id).all()
    )
    ventas_pos = dict(
        db.session.query(InvoiceItem.product_id, func.sum(InvoiceItem.cantidad))
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .filter(Invoice.estado != 'anulada', Invoice.order_id.is_(None), InvoiceItem.product_id.isnot(None))
        .group_by(InvoiceItem.product_id).all()
    )

    sin_stock = []
    bajo_stock = []
    alta_rotacion = []
    estancados = []
    por_vencer = []

    for p in activos:
        vendidos = int((ventas_pedidos.get(p.id) or 0) + (ventas_pos.get(p.id) or 0))
        d = p.to_dict()
        d['unidades_vendidas'] = vendidos

        if (p.stock or 0) == 0:
            sin_stock.append(d)
        elif (p.stock or 0) <= (p.stock_minimo or 5):
            bajo_stock.append(d)

        if vendidos >= 2:
            alta_rotacion.append(d)
        elif vendidos == 0 and (p.stock or 0) > (p.stock_minimo or 5):
            estancados.append(d)

        if d['dias_para_vencer'] is not None and d['dias_para_vencer'] <= 90:
            por_vencer.append(d)

    alta_rotacion.sort(key=lambda x: x['unidades_vendidas'], reverse=True)
    estancados.sort(key=lambda x: x['stock'], reverse=True)

    return jsonify({
        'bajo_stock': bajo_stock,
        'sin_stock': sin_stock,
        'alta_rotacion': alta_rotacion[:10],
        'stock_estancado': estancados,
        'proximos_vencer': por_vencer
    })
