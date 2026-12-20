from flask import Blueprint, jsonify, request
from sqlalchemy import func
from models import db, Product, InventoryLot, InventoryMovement, OrderItem, InvoiceItem
from routes.utils import admin_required, get_current_user_obj
from fifo_service import (
    get_default_exchange_rate,
    parse_lot_cost,
    register_lot_entry,
    consume_fifo_lots,
    transfer_fifo_lots,
    get_lots_valuation_map,
    sync_product_cost_from_lots,
)
from combo_service import (
    is_combo_product,
    sync_all_combo_stocks,
    reconcile_historical_combo_sales,
)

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
    """FRQ-0010 / UC5: Entrada manual de inventario por importación/paquetería con lote PEPS en C$ o $ USD."""
    data = request.get_json(silent=True) or {}
    pid = data.get('product_id')
    try:
        cantidad = int(data.get('cantidad') or 0)
    except (TypeError, ValueError):
        return jsonify({'error': 'La cantidad debe ser un número entero válido.'}), 400
    ubicacion = (data.get('ubicacion') or 'fisico').lower()

    if not pid or cantidad <= 0:
        return jsonify({'error': 'Selecciona un producto e ingresa una cantidad mayor a cero.'}), 400

    product = Product.query.get_or_404(pid)
    if is_combo_product(product):
        return jsonify({'error': 'Los Combos Navideños calculan su stock automáticamente según sus productos individuales. Registra la entrada en cada producto componente.'}), 400
    stock_ant = product.stock or 0
    tono_raw = (data.get('tono') or '').strip()
    st_map = product.get_stock_tonos()
    tkey = product.resolve_tone_key(tono_raw) if (tono_raw and st_map) else None

    # Capturar stock previo ANTES de sumar para que el motor PEPS cree el Lote Base con el costo viejo
    if tkey is not None:
        pre_fis = max(0, int(st_map[tkey]['fisico']))
        pre_onl = max(0, int(st_map[tkey]['online']))
    else:
        pre_fis = max(0, int(product.stock_fisico or 0))
        pre_onl = max(0, int(product.stock_online or 0))

    raw_cost = data.get('costo')
    if raw_cost in (None, ''):
        raw_cost = data.get('costo_unitario')
    moneda = data.get('moneda') or 'NIO'
    tipo_cambio = data.get('tipo_cambio')
    modo_costo = data.get('modo_costo') or 'unitario'
    fecha_vencimiento = (data.get('fecha_vencimiento') or '').strip() or None
    user = get_current_user_obj()
    motivo_txt = (data.get('motivo') or 'Entrada de paquetería').strip()
    referencia_txt = (data.get('referencia') or motivo_txt).strip()

    lot, cost_info, err_cost = register_lot_entry(
        product=product,
        qty=cantidad,
        ubicacion=ubicacion,
        tono=tkey,
        raw_cost=raw_cost,
        moneda=moneda,
        tipo_cambio=tipo_cambio,
        modo_costo=modo_costo,
        referencia=referencia_txt,
        fecha_vencimiento=fecha_vencimiento,
        user_id=user.id if user else data.get('user_id'),
        pre_fis=pre_fis,
        pre_onl=pre_onl,
    )
    if err_cost:
        db.session.rollback()
        return jsonify({'error': err_cost}), 400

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

    sync_product_cost_from_lots(product)

    cost_tag = ''
    if cost_info and cost_info.get('custom_cost_provided'):
        if cost_info['moneda'] == 'USD':
            cost_tag = f" · ${cost_info['costo_unitario_usd']:.2f} (C$ {cost_info['costo_unitario_c']:.2f})"
        else:
            cost_tag = f" · C$ {cost_info['costo_unitario_c']:.2f}"
    if tkey:
        motivo_log = f'{motivo_txt} [{tkey}]{cost_tag}'[:200]
    else:
        motivo_log = f'{motivo_txt}{cost_tag}'[:200]

    mov = InventoryMovement(
        product_id=product.id,
        tipo='entrada',
        ubicacion=ubicacion_log,
        cantidad=cantidad,
        stock_anterior=stock_ant,
        stock_nuevo=product.stock,
        moneda=cost_info['moneda'],
        costo_original=cost_info['costo_original'],
        tipo_cambio=cost_info['tipo_cambio'],
        costo_unitario_c=cost_info['costo_unitario_c'],
        costo_total_c=cost_info['costo_total_c'],
        lot_id=lot.id if lot else None,
        motivo=motivo_log,
        user_id=user.id if user else data.get('user_id')
    )
    db.session.add(mov)
    sync_all_combo_stocks()
    db.session.commit()
    return jsonify({
        'message': 'Entrada de inventario y lote PEPS registrados exitosamente.',
        'stock_nuevo': product.stock,
        'stock_fisico': product.stock_fisico,
        'stock_online': product.stock_online,
        'stock_tonos': product.get_stock_tonos(),
        'precio_costo': round(float(product.precio_costo or 0), 2),
        'lote': lot.to_dict() if lot else None,
        'movimiento': mov.to_dict()
    })


@inventory_bp.route('/salida', methods=['POST'])
@admin_required
def salida_stock():
    """FRQ-0011 / UC5: Salida manual justificada por merma, daño o vencimiento (descuento PEPS)."""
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
    if is_combo_product(product):
        return jsonify({'error': 'Los Combos Navideños calculan su stock automáticamente según sus productos individuales. Registra la salida en cada producto componente.'}), 400
    stock_ant = product.stock or 0
    tono_raw = (data.get('tono') or '').strip()
    st_map = product.get_stock_tonos()
    tkey = product.resolve_tone_key(tono_raw) if (tono_raw and st_map) else None

    # Validar disponibilidad primero antes de consumir lotes FIFO
    if tkey is not None:
        if ubicacion == 'fisico' and cantidad > st_map[tkey]['fisico']:
            return jsonify({'error': f'Stock en Tienda insuficiente para "{tkey}" (disponible: {st_map[tkey]["fisico"]} uds).'}), 400
        if ubicacion == 'online' and cantidad > st_map[tkey]['online']:
            return jsonify({'error': f'Stock en Casa insuficiente para "{tkey}" (disponible: {st_map[tkey]["online"]} uds).'}), 400
        if ubicacion not in ('fisico', 'online') and cantidad > st_map[tkey]['stock']:
            return jsonify({'error': f'Stock insuficiente para "{tkey}" (disponible: {st_map[tkey]["stock"]} uds).'}), 400
    else:
        if ubicacion == 'fisico' and cantidad > (product.stock_fisico or 0):
            return jsonify({'error': f'Stock en Tienda insuficiente (disponible: {product.stock_fisico or 0} uds).'}), 400
        if ubicacion == 'online' and cantidad > (product.stock_online or 0):
            return jsonify({'error': f'Stock en Casa insuficiente (disponible: {product.stock_online or 0} uds).'}), 400
        if ubicacion not in ('fisico', 'online') and cantidad > (product.stock or 0):
            return jsonify({'error': f'Stock insuficiente (disponible: {product.stock or 0} uds).'}), 400

    fifo = consume_fifo_lots(
        product,
        cantidad,
        prefer_fisico=(ubicacion != 'online'),
        tono=tkey,
        only_location=ubicacion if ubicacion in ('fisico', 'online') else None,
    )

    if tkey is not None:
        if ubicacion == 'fisico':
            st_map[tkey]['fisico'] -= cantidad
            st_map[tkey]['stock'] = st_map[tkey]['fisico'] + st_map[tkey]['online']
            product.set_stock_tonos(st_map, resync_totals=True)
            ubicacion_log = 'fisico'
        elif ubicacion == 'online':
            st_map[tkey]['online'] -= cantidad
            st_map[tkey]['stock'] = st_map[tkey]['fisico'] + st_map[tkey]['online']
            product.set_stock_tonos(st_map, resync_totals=True)
            ubicacion_log = 'online'
        else:
            product.deduct_stock(cantidad, prefer_fisico=True, tono=tkey)
            ubicacion_log = 'general'
        motivo = f'{motivo} [{tkey}]'[:200]
    else:
        if ubicacion == 'fisico':
            product.stock_fisico = (product.stock_fisico or 0) - cantidad
            product.sync_stock()
            ubicacion_log = 'fisico'
        elif ubicacion == 'online':
            product.stock_online = (product.stock_online or 0) - cantidad
            product.sync_stock()
            ubicacion_log = 'online'
        else:
            product.deduct_stock(cantidad, prefer_fisico=True)
            ubicacion_log = 'general'

    sync_product_cost_from_lots(product)

    user = get_current_user_obj()
    mov = InventoryMovement(
        product_id=product.id,
        tipo='salida',
        ubicacion=ubicacion_log,
        cantidad=cantidad,
        stock_anterior=stock_ant,
        stock_nuevo=product.stock,
        costo_unitario_c=fifo['costo_unitario_c'],
        costo_total_c=fifo['costo_total_c'],
        lot_id=fifo['lot_id'],
        motivo=motivo,
        user_id=user.id if user else None
    )
    db.session.add(mov)
    sync_all_combo_stocks()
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
    """FRQ-0009: Traslado de existencias entre Concept Store (Físico) y E-commerce (Online), preservando lotes PEPS."""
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
    if is_combo_product(product):
        return jsonify({'error': 'Los Combos Navideños calculan su stock automáticamente según sus productos individuales. Traslada el stock de cada producto componente.'}), 400
    tono_raw = (data.get('tono') or '').strip()
    st_map = product.get_stock_tonos()
    tkey = product.resolve_tone_key(tono_raw) if (tono_raw and st_map) else None

    if tkey is not None:
        pre_fis = max(0, int(st_map[tkey]['fisico']))
        pre_onl = max(0, int(st_map[tkey]['online']))
        if origen == 'online':
            if pre_onl < cantidad:
                return jsonify({'error': f'Stock en Casa insuficiente para "{tkey}" (disponible: {pre_onl} uds).'}), 400
            transfer_fifo_lots(product, cantidad, origen='online', tono=tkey, pre_fis=pre_fis, pre_onl=pre_onl)
            st_map[tkey]['online'] -= cantidad
            st_map[tkey]['fisico'] += cantidad
            detalle = f'Traslado [{tkey}]: Casa → Tienda'
            destino = 'fisico'
        else:
            if pre_fis < cantidad:
                return jsonify({'error': f'Stock en Tienda insuficiente para "{tkey}" (disponible: {pre_fis} uds).'}), 400
            transfer_fifo_lots(product, cantidad, origen='fisico', tono=tkey, pre_fis=pre_fis, pre_onl=pre_onl)
            st_map[tkey]['fisico'] -= cantidad
            st_map[tkey]['online'] += cantidad
            detalle = f'Traslado [{tkey}]: Tienda → Casa'
            destino = 'online'
        st_map[tkey]['stock'] = st_map[tkey]['fisico'] + st_map[tkey]['online']
        product.set_stock_tonos(st_map, resync_totals=True)
    else:
        pre_fis = max(0, int(product.stock_fisico or 0))
        pre_onl = max(0, int(product.stock_online or 0))
        if origen == 'online':
            if pre_onl < cantidad:
                return jsonify({'error': f'Stock en Casa insuficiente (disponible: {pre_onl} uds).'}), 400
            transfer_fifo_lots(product, cantidad, origen='online', tono=None, pre_fis=pre_fis, pre_onl=pre_onl)
            product.stock_online -= cantidad
            product.stock_fisico = pre_fis + cantidad
            detalle = 'Traslado: Casa → Tienda'
            destino = 'fisico'
        else:
            if pre_fis < cantidad:
                return jsonify({'error': f'Stock en Tienda insuficiente (disponible: {pre_fis} uds).'}), 400
            transfer_fifo_lots(product, cantidad, origen='fisico', tono=None, pre_fis=pre_fis, pre_onl=pre_onl)
            product.stock_fisico -= cantidad
            product.stock_online = pre_onl + cantidad
            detalle = 'Traslado: Tienda → Casa'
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
    sync_all_combo_stocks()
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
    if is_combo_product(product):
        return jsonify({'error': 'Los Combos Navideños calculan su stock automáticamente según sus productos individuales. Ajusta las existencias en cada producto componente.'}), 400
    stock_ant = product.stock or 0
    tono_raw = (data.get('tono') or '').strip()
    st_map = product.get_stock_tonos()
    tkey = product.resolve_tone_key(tono_raw) if (tono_raw and st_map) else None
    user = get_current_user_obj()
    motivo_txt = (data.get('motivo') or 'Conteo físico de inventario').strip()

    if tkey is not None:
        pre_fis = max(0, int(st_map[tkey]['fisico']))
        pre_onl = max(0, int(st_map[tkey]['online']))
    else:
        pre_fis = max(0, int(product.stock_fisico or 0))
        pre_onl = max(0, int(product.stock_online or 0))

    target_loc = 'online' if ubicacion == 'online' else ('fisico' if ubicacion == 'fisico' else 'general')
    cur_loc_qty = pre_onl if target_loc == 'online' else (pre_fis if target_loc == 'fisico' else (pre_fis + pre_onl))
    delta_loc = nuevo_stock - cur_loc_qty
    fifo_info = None
    created_lot = None

    if delta_loc > 0 and (data.get('costo') not in (None, '') or InventoryLot.query.filter_by(product_id=product.id).first() is not None):
        created_lot, c_info, err_c = register_lot_entry(
            product=product,
            qty=delta_loc,
            ubicacion='online' if target_loc == 'online' else 'fisico',
            tono=tkey,
            raw_cost=data.get('costo'),
            moneda=data.get('moneda') or 'NIO',
            tipo_cambio=data.get('tipo_cambio'),
            modo_costo=data.get('modo_costo') or 'unitario',
            referencia=f'Ajuste (+{delta_loc}): {motivo_txt}',
            fecha_vencimiento=(data.get('fecha_vencimiento') or '').strip() or None,
            user_id=user.id if user else data.get('user_id'),
            pre_fis=pre_fis,
            pre_onl=pre_onl,
        )
        if err_c:
            db.session.rollback()
            return jsonify({'error': err_c}), 400
        fifo_info = c_info
    elif delta_loc < 0:
        fifo_info = consume_fifo_lots(
            product,
            abs(delta_loc),
            prefer_fisico=(target_loc != 'online'),
            tono=tkey,
            only_location=target_loc if target_loc in ('fisico', 'online') else None,
        )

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

    sync_product_cost_from_lots(product)

    diferencia = product.stock - stock_ant
    if tkey:
        motivo_txt = f'{motivo_txt} [{tkey}]'[:200]
    mov = InventoryMovement(
        product_id=product.id,
        tipo='ajuste',
        ubicacion=ubicacion_log,
        cantidad=abs(diferencia),
        stock_anterior=stock_ant,
        stock_nuevo=product.stock,
        costo_unitario_c=fifo_info.get('costo_unitario_c') if fifo_info else None,
        costo_total_c=fifo_info.get('costo_total_c') if fifo_info else None,
        lot_id=created_lot.id if created_lot else (fifo_info.get('lot_id') if fifo_info else None),
        motivo=motivo_txt,
        user_id=user.id if user else data.get('user_id')
    )
    db.session.add(mov)
    sync_all_combo_stocks()
    db.session.commit()
    return jsonify({
        'message': 'Ajuste de inventario aplicado correctamente.',
        'stock_nuevo': product.stock,
        'stock_fisico': product.stock_fisico,
        'stock_online': product.stock_online,
        'stock_tonos': product.get_stock_tonos(),
        'precio_costo': round(float(product.precio_costo or 0), 2),
        'movimiento': mov.to_dict()
    })


@inventory_bp.route('/lotes', methods=['GET'])
@admin_required
def get_lotes():
    """Lista los lotes PEPS (FIFO) con costos en C$ y USD, filtrables por producto o estado."""
    product_id = request.args.get('product_id', type=int)
    solo_activos = str(request.args.get('solo_activos', '1')).strip().lower() not in ('0', 'false', 'no')
    query = InventoryLot.query
    if product_id:
        query = query.filter_by(product_id=product_id)
    if solo_activos:
        query = query.filter(InventoryLot.cantidad_disponible > 0)
    lots = query.order_by(InventoryLot.product_id.asc(), InventoryLot.fecha_ingreso.asc(), InventoryLot.id.asc()).all()

    # Calcular orden de salida PEPS (1 = próximo a salir) dentro de cada (product_id, tono) activo
    queue_pos = {}
    items = []
    tot_uds = 0
    tot_val_c = 0.0
    tot_val_usd = 0.0
    for l in lots:
        d = l.to_dict()
        if l.cantidad_disponible > 0:
            k = (l.product_id, l.tono or '')
            queue_pos[k] = queue_pos.get(k, 0) + 1
            d['orden_fifo'] = queue_pos[k]
            tot_uds += d['cantidad_disponible']
            tot_val_c += d['valor_disponible_c']
            tot_val_usd += d['valor_disponible_usd']
        else:
            d['orden_fifo'] = None
        items.append(d)

    return jsonify({
        'tipo_cambio_default': get_default_exchange_rate(),
        'total_lotes': len(items),
        'total_unidades': tot_uds,
        'valor_total_c': round(tot_val_c, 2),
        'valor_total_usd': round(tot_val_usd, 2),
        'lotes': items,
    })


@inventory_bp.route('/lotes/<int:lot_id>', methods=['PUT'])
@admin_required
def update_lote(lot_id):
    """Permite corregir el costo ($ USD o C$), tipo de cambio, referencia o vencimiento de un lote PEPS específico."""
    lot = InventoryLot.query.get_or_404(lot_id)
    data = request.get_json(silent=True) or {}
    product = db.session.get(Product, lot.product_id)

    if 'costo' in data or 'costo_original' in data or 'moneda' in data or 'tipo_cambio' in data:
        raw_cost = data.get('costo') if data.get('costo') not in (None, '') else data.get('costo_original')
        if raw_cost in (None, ''):
            raw_cost = lot.costo_original
        moneda = data.get('moneda') or lot.moneda or 'NIO'
        tc = data.get('tipo_cambio') if data.get('tipo_cambio') not in (None, '') else (lot.tipo_cambio or get_default_exchange_rate())
        modo_costo = data.get('modo_costo') or 'unitario'
        cost_info, err = parse_lot_cost(
            raw_cost=raw_cost,
            moneda=moneda,
            tipo_cambio=tc,
            modo_costo=modo_costo,
            cantidad=max(1, int(lot.cantidad_inicial or lot.cantidad_disponible or 1)),
            fallback_cost_c=float(lot.costo_unitario_c or 0.0),
        )
        if err:
            return jsonify({'error': err}), 400
        lot.moneda = cost_info['moneda']
        lot.costo_original = cost_info['costo_original']
        lot.tipo_cambio = cost_info['tipo_cambio']
        lot.costo_unitario_c = cost_info['costo_unitario_c']
        lot.costo_unitario_usd = cost_info['costo_unitario_usd']

        # Mantener sincronizado el costo de entrada registrado en Kardex para este lote
        entry_mov = InventoryMovement.query.filter_by(lot_id=lot.id, tipo='entrada').first()
        if entry_mov:
            entry_mov.moneda = lot.moneda
            entry_mov.costo_original = lot.costo_original
            entry_mov.tipo_cambio = lot.tipo_cambio
            entry_mov.costo_unitario_c = lot.costo_unitario_c
            entry_mov.costo_total_c = round(float(lot.costo_unitario_c) * max(1, int(entry_mov.cantidad or 1)), 2)

    if 'referencia' in data:
        ref = (data.get('referencia') or '').strip()[:120]
        if ref:
            lot.referencia = ref
    if 'fecha_vencimiento' in data:
        lot.fecha_vencimiento = (data.get('fecha_vencimiento') or '').strip()[:20] or None

    if product:
        sync_product_cost_from_lots(product)
        sync_all_combo_stocks()

    db.session.commit()
    return jsonify({
        'message': 'Costo del lote PEPS actualizado.',
        'lote': lot.to_dict(),
        'precio_costo_promedio': round(float(product.precio_costo or 0), 2) if product else None,
    })


@inventory_bp.route('/tipo-cambio', methods=['GET'])
@admin_required
def get_tipo_cambio():
    return jsonify({'tipo_cambio': get_default_exchange_rate()})


@inventory_bp.route('/sincronizar-combos', methods=['POST'])
@admin_required
def sincronizar_combos():
    """Recalcula el stock de los 44 Combos Navideños desde sus componentes (y concilia ventas pendientes)."""
    data = request.get_json(silent=True) or {}
    reconciliar = bool(data.get('reconciliar_ventas', False))
    res = reconcile_historical_combo_sales(force=reconciliar)
    return jsonify({
        'message': 'Combos navideños sincronizados con el inventario real de sus componentes.',
        **res,
    })


@inventory_bp.route('/resumen', methods=['GET'])
@admin_required
def resumen():
    all_activos = Product.query.filter_by(activo=True).all()
    activos = [p for p in all_activos if not is_combo_product(p)]
    combos_activos = [p for p in all_activos if is_combo_product(p)]
    lots_val = get_lots_valuation_map()
    total_productos = len(activos)
    criticos = [p for p in activos if (p.stock or 0) <= (p.stock_minimo if p.stock_minimo is not None else 5)]
    stock_critico = sum(1 for p in activos if 0 < (p.stock or 0) <= (p.stock_minimo if p.stock_minimo is not None else 5))
    sin_stock = sum(1 for p in activos if (p.stock or 0) == 0)
    por_vencer = [p for p in activos if p.dias_para_vencer is not None and p.dias_para_vencer <= 60]
    unidades_fisico = sum(p.stock_fisico or 0 for p in activos)
    unidades_online = sum(p.stock_online or 0 for p in activos)

    valor_costo = 0.0
    for p in activos:
        st = p.get_stock_tonos()
        fallback_c = float(p.precio_costo or 0)
        if st:
            for tname, entry in st.items():
                fis = max(0, int(entry.get('fisico') or 0))
                onl = max(0, int(entry.get('online') or 0))
                lv = lots_val.get((p.id, tname))
                if lv and (lv['fis_qty'] + lv['onl_qty']) > 0:
                    extra_f = max(0, fis - lv['fis_qty'])
                    extra_o = max(0, onl - lv['onl_qty'])
                    valor_costo += lv['fis_val_c'] + lv['onl_val_c'] + (extra_f + extra_o) * fallback_c
                else:
                    valor_costo += (fis + onl) * fallback_c
        else:
            fis = max(0, int(p.stock_fisico or 0))
            onl = max(0, int(p.stock_online or 0))
            lv = lots_val.get((p.id, None))
            if lv and (lv['fis_qty'] + lv['onl_qty']) > 0:
                extra_f = max(0, fis - lv['fis_qty'])
                extra_o = max(0, onl - lv['onl_qty'])
                valor_costo += lv['fis_val_c'] + lv['onl_val_c'] + (extra_f + extra_o) * fallback_c
            else:
                valor_costo += (p.stock or 0) * fallback_c

    valor_costo = round(valor_costo, 2)
    valor_venta = round(sum((p.stock or 0) * (p.precio_final or 0) for p in activos), 2)
    return jsonify({
        'total_productos': total_productos,
        'total_combos': len(combos_activos),
        'combos_disponibles': sum(1 for c in combos_activos if (c.stock or 0) > 0),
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
        'ganancia_potencial': round(valor_venta - valor_costo, 2),
        'tipo_cambio_default': get_default_exchange_rate(),
    })


@inventory_bp.route('/rotacion', methods=['GET'])
@admin_required
def rotacion_inventario():
    """HU-11 / UC7: Clasificación en Bajo Stock, Sin Stock, Alta Rotación, Stock Estancado y Por Vencer."""
    activos = [p for p in Product.query.filter_by(activo=True).all() if not is_combo_product(p)]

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
