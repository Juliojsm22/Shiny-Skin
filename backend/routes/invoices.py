from flask import Blueprint, jsonify, request, current_app, send_file, Response
from sqlalchemy import or_, func
from models import db, Invoice, InvoiceItem, Order, Product, InventoryMovement, User
from routes.utils import (
    get_current_user_obj, get_staff_from_request_or_query,
    staff_required, upsert_client, now_ni, now_ni_naive, today_ni,
    validate_full_name, validate_ni_phone, parse_sale_datetime,
    matches_sale_search
)
from routes.loyalty import (
    get_or_create_loyalty_config, find_customer_user,
    calculate_points_earned, compute_redemption, apply_loyalty_tx,
    has_active_clearance_items,
)
from fifo_service import (
    consume_fifo_lots,
    restore_fifo_lots,
    transfer_fifo_lots,
    sync_product_cost_from_lots,
)
from combo_service import (
    is_combo_product,
    load_products_by_sku,
    validate_sale_lines_with_combos,
    deduct_combo_components,
    restore_combo_components,
    sync_all_combo_stocks,
)
from datetime import datetime
import io
import html
import random
import string

invoices_bp = Blueprint('invoices', __name__)


def generar_numero_factura(ref_dt=None):
    base_dt = ref_dt or now_ni()
    prefix = 'FAC-' + base_dt.strftime('%Y%m') + '-'
    for _ in range(25):
        code = prefix + ''.join(random.choices(string.digits, k=4))
        if not Invoice.query.filter_by(numero_factura=code).first():
            return code
    return prefix + now_ni().strftime('%H%M%S')


def _deduct_pos_stock(product: Product, qty: int, tono: str = None, prefer_fisico: bool = True) -> str:
    return product.deduct_stock(qty, prefer_fisico=prefer_fisico, tono=tono)


@invoices_bp.route('/', methods=['GET'])
@staff_required
def get_invoices():
    estado = request.args.get('estado', '').strip()
    canal = request.args.get('canal', '').strip()
    q = request.args.get('q', '').strip()
    fecha_desde = request.args.get('fecha_desde', '').strip()
    fecha_hasta = request.args.get('fecha_hasta', '').strip()

    query = Invoice.query
    if estado:
        query = query.filter_by(estado=estado)
    if canal:
        query = query.filter_by(canal=canal)
    if fecha_desde:
        try:
            dt_desde = datetime.strptime(fecha_desde, '%Y-%m-%d')
            query = query.filter(Invoice.fecha >= dt_desde)
        except ValueError:
            pass
    if fecha_hasta:
        try:
            dt_hasta = datetime.strptime(fecha_hasta, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
            query = query.filter(Invoice.fecha <= dt_hasta)
        except ValueError:
            pass

    invoices = query.order_by(Invoice.fecha.desc()).all()
    if q:
        filtered = []
        for inv in invoices:
            inv_items = list(inv.items) if inv.items else (list(inv.pedido.items) if inv.pedido else [])
            if matches_sale_search(
                q,
                numero=inv.numero_factura,
                extra_ref=inv.pedido.numero_pedido if inv.pedido else '',
                nombre_cliente=inv.nombre_cliente,
                telefono=inv.telefono_cliente,
                notas=inv.notas,
                items=inv_items,
            ):
                filtered.append(inv)
        invoices = filtered
    return jsonify([i.to_dict() for i in invoices])


@invoices_bp.route('/<int:id>', methods=['GET'])
@staff_required
def get_invoice(id):
    invoice = db.session.get(Invoice, id)
    if not invoice:
        return jsonify({'error': 'Factura no encontrada.'}), 404
    return jsonify(invoice.to_dict())


@invoices_bp.route('/', methods=['POST'])
@staff_required
def create_invoice():
    data = request.get_json() or {}
    user = get_current_user_obj()
    iva_rate = float(current_app.config.get('IVA_RATE', 0.0))

    sale_dt, err_fecha = parse_sale_datetime(data.get('fecha') or data.get('fecha_venta'))
    if err_fecha:
        return jsonify({'error': err_fecha}), 400

    order_id = data.get('order_id')
    if order_id:
        order = db.session.get(Order, int(order_id))
        if not order:
            return jsonify({'error': 'El pedido indicado no existe.'}), 404
        if order.estado == 'cancelado':
            return jsonify({'error': 'No se puede facturar un pedido cancelado.'}), 400

        existing = Invoice.query.filter(
            Invoice.order_id == order.id,
            Invoice.estado != 'anulada'
        ).first()
        if existing:
            return jsonify({'error': f'El pedido {order.numero_pedido} ya tiene la factura activa {existing.numero_factura}.'}), 400

        numero_factura = generar_numero_factura(ref_dt=sale_dt)
        inv_items = [
            InvoiceItem(
                product_id=it.product_id,
                nombre_producto=it.nombre_producto,
                cantidad=it.cantidad,
                precio_unitario=it.precio_unitario,
                descuento=0,
                subtotal=it.subtotal,
                costo_unitario_c=it.costo_unitario_c,
                costo_total_c=it.costo_total_c,
                costo_lotes_json=it.costo_lotes_json,
            )
            for it in order.items
        ]
        if (order.costo_envio or 0) > 0:
            inv_items.append(InvoiceItem(
                product_id=None,
                nombre_producto='Servicio de envío a domicilio',
                cantidad=1,
                precio_unitario=order.costo_envio,
                descuento=0,
                subtotal=order.costo_envio
            ))

        subtotal_fac = round((order.subtotal or 0) + (order.costo_envio or 0), 2)
        metodo_pago = data.get('metodo_pago') or order.metodo_pago or 'efectivo'
        monto_recibido = data.get('monto_recibido') if data.get('monto_recibido') is not None else order.monto_pago_cliente
        cambio = 0.0
        if monto_recibido not in (None, ''):
            monto_recibido = float(monto_recibido)
            cambio = max(0.0, round(monto_recibido - (order.total or 0), 2))
        else:
            monto_recibido = None

        invoice = Invoice(
            numero_factura=numero_factura,
            order_id=order.id,
            client_id=order.client_id,
            user_id=user.id if user else None,
            nombre_cliente=order.nombre_cliente or 'Consumidor Final',
            telefono_cliente=order.telefono_cliente,
            email_cliente=order.email_cliente,
            canal='colectivo' if order.canal == 'tienda_fisica' else 'online',
            tipo_descuento='monto',
            subtotal=subtotal_fac,
            descuento=round(order.descuento or 0, 2),
            iva=round(order.iva or 0, 2),
            total=round(order.total or 0, 2),
            metodo_pago=metodo_pago,
            monto_recibido=monto_recibido,
            cambio=cambio,
            estado=data.get('estado', 'pagada'),
            fecha=sale_dt,
            notas=data.get('notas') or f'Generada desde pedido {order.numero_pedido}',
            items=inv_items
        )
        if order.estado == 'pendiente':
            order.estado = 'confirmado'
        db.session.add(invoice)
        db.session.commit()
        return jsonify(invoice.to_dict()), 201

    # Venta directa POS / Concept Store (FRQ-0015 / UC3)
    items_data = data.get('items') or []
    raw_nombre = (data.get('nombre_cliente') or 'Consumidor Final').strip() or 'Consumidor Final'
    nombre_cliente, err_n = validate_full_name(raw_nombre, required=True, field_label='El nombre del cliente')
    if err_n:
        return jsonify({'error': err_n}), 400
    telefono_cliente, err_t = validate_ni_phone(data.get('telefono_cliente'), required=False, field_label='El teléfono del cliente')
    if err_t:
        return jsonify({'error': err_t}), 400
    email_cliente = (data.get('email_cliente') or '').strip() or None
    canal = (data.get('canal') or 'colectivo').strip()
    metodo_pago = (data.get('metodo_pago') or 'efectivo').strip()
    tipo_descuento = (data.get('tipo_descuento') or 'monto').strip()

    inv_items = []
    lineas_detalle = {}
    custom_prices = {}
    productos_map = {}
    lineas_exec = []
    all_by_sku = None

    if items_data:
        for raw in items_data:
            pid = raw.get('product_id') or raw.get('id')
            tono_item = str(raw.get('tono') or '').strip()[:180]
            try:
                pid = int(pid)
                qty = int(raw.get('cantidad', 1))
            except (TypeError, ValueError):
                return jsonify({'error': 'Formato inválido en los productos de la factura.'}), 400
            if qty <= 0:
                return jsonify({'error': 'La cantidad debe ser mayor a cero.'}), 400
            line_key = (pid, tono_item)
            lineas_detalle[line_key] = lineas_detalle.get(line_key, 0) + qty
            if raw.get('precio_unitario') is not None and line_key not in custom_prices:
                try:
                    custom_prices[line_key] = float(raw.get('precio_unitario'))
                except (TypeError, ValueError):
                    pass

        lineas_raw_list = []
        raw_keys_order = []
        for (pid, tono_item), qty in lineas_detalle.items():
            if pid not in productos_map:
                product = db.session.get(Product, pid)
                if not product or not product.activo:
                    return jsonify({'error': f'Producto #{pid} no disponible.'}), 400
                productos_map[pid] = product
            lineas_raw_list.append((productos_map[pid], tono_item, qty))
            raw_keys_order.append((pid, tono_item))

        all_by_sku = load_products_by_sku()
        resolved_meta, err_stock = validate_sale_lines_with_combos(
            lineas_raw_list,
            all_by_sku,
            prefer_fisico=(canal != 'online'),
        )
        if err_stock:
            return jsonify({'error': err_stock}), 400

        subtotal = 0.0
        for idx, (product, _raw_t, qty) in enumerate(lineas_raw_list):
            meta = resolved_meta[idx]
            canon_tono = meta.get('canonical_tono') or ''
            custom_price = custom_prices.get(raw_keys_order[idx])
            precio = custom_price if (custom_price is not None and custom_price >= 0) else product.precio_final
            item_sub = round(precio * qty, 2)
            subtotal += item_sub
            nombre_linea = f'{product.nombre} ({canon_tono})' if canon_tono and canon_tono.lower() not in product.nombre.lower() else product.nombre
            inv_it = InvoiceItem(
                product_id=product.id,
                nombre_producto=nombre_linea[:200],
                cantidad=qty,
                precio_unitario=round(precio, 2),
                descuento=0,
                subtotal=item_sub
            )
            inv_items.append(inv_it)
            lineas_exec.append((product, canon_tono, qty, inv_it, meta))
    else:
        # Compatibilidad con facturación manual rápida por monto
        try:
            subtotal = float(data.get('subtotal') or 0)
        except (TypeError, ValueError):
            subtotal = 0.0
        if subtotal <= 0:
            return jsonify({'error': 'Seleccione al menos un producto o indique un subtotal mayor a cero.'}), 400
        concepto = (data.get('notas') or 'Venta directa en tienda').strip()
        inv_items.append(InvoiceItem(
            product_id=None,
            nombre_producto=concepto[:195],
            cantidad=1,
            precio_unitario=round(subtotal, 2),
            descuento=0,
            subtotal=round(subtotal, 2)
        ))

    raw_desc = max(0.0, float(data.get('descuento') or 0))
    if tipo_descuento == 'porcentaje':
        porcentaje = min(100.0, raw_desc)
        descuento_manual = round(subtotal * (porcentaje / 100.0), 2)
    else:
        tipo_descuento = 'monto'
        descuento_manual = min(subtotal, round(raw_desc, 2))

    # Club Shiny Points en Caja POS (buscar cuenta por ID / teléfono / correo)
    loyalty_cfg = get_or_create_loyalty_config()
    customer_user = find_customer_user(
        user_id=data.get('cliente_user_id'),
        telefono=telefono_cliente,
        email=email_cliente
    )
    if customer_user and customer_user.rol != 'cliente' and not data.get('cliente_user_id'):
        customer_user = None

    try:
        canjear_bloques = int(data.get('canjear_bloques') or 0)
    except (TypeError, ValueError):
        return jsonify({'error': 'Cantidad de bloques de puntos a canjear inválida.'}), 400
    if canjear_bloques < 0:
        return jsonify({'error': 'Cantidad de bloques de puntos inválida.'}), 400
    if canjear_bloques > 0 and has_active_clearance_items([p for p, *_ in lineas_exec]):
        return jsonify({'error': 'Los precios de Liquidación Cierre de Año (26–31 Dic) no son acumulables con canje de puntos Club Shiny.'}), 400

    base_tras_manual = max(0.0, round(subtotal - descuento_manual, 2))
    puntos_usados, descuento_puntos, err_pts = compute_redemption(
        customer_user, canjear_bloques, base_tras_manual, loyalty_cfg
    )
    if err_pts:
        return jsonify({'error': err_pts}), 400

    descuento_monto = round(descuento_manual + descuento_puntos, 2)
    base_imponible = max(0.0, round(subtotal - descuento_monto, 2))
    iva = round(base_imponible * iva_rate, 2)
    total = round(base_imponible + iva, 2)
    puntos_ganados = calculate_points_earned(base_imponible, loyalty_cfg) if customer_user else 0

    monto_recibido = data.get('monto_recibido')
    cambio = 0.0
    if monto_recibido not in (None, ''):
        try:
            monto_recibido = float(monto_recibido)
            if metodo_pago == 'efectivo' and monto_recibido < total:
                return jsonify({'error': f'El monto recibido (C$ {monto_recibido:.2f}) es menor al total a pagar (C$ {total:.2f}).'}), 400
            cambio = max(0.0, round(monto_recibido - total, 2))
        except (TypeError, ValueError):
            monto_recibido = None
    else:
        monto_recibido = None

    client = upsert_client(nombre_cliente, telefono_cliente, email_cliente)
    numero_factura = generar_numero_factura(ref_dt=sale_dt)
    estado_fac = data.get('estado', 'pagada')
    if estado_fac not in ('emitida', 'pagada'):
        estado_fac = 'pagada'

    acreditar_pos = bool(customer_user and estado_fac == 'pagada' and puntos_ganados > 0)
    notas_pos = (data.get('notas') or '').strip()
    if descuento_puntos > 0:
        tag_pts = f'[Canje Club Shiny: -{puntos_usados} pts / -C$ {descuento_puntos:.2f}]'
        notas_pos = f'{tag_pts} {notas_pos}'.strip()

    invoice = Invoice(
        numero_factura=numero_factura,
        order_id=None,
        client_id=client.id if client else None,
        cliente_user_id=customer_user.id if customer_user else None,
        user_id=user.id if user else None,
        nombre_cliente=nombre_cliente,
        telefono_cliente=telefono_cliente,
        email_cliente=email_cliente,
        canal=canal,
        tipo_descuento=tipo_descuento,
        subtotal=round(subtotal, 2),
        descuento=descuento_monto,
        iva=iva,
        total=total,
        puntos_usados=puntos_usados,
        descuento_puntos=descuento_puntos,
        puntos_ganados=puntos_ganados,
        puntos_acreditados=acreditar_pos,
        metodo_pago=metodo_pago,
        monto_recibido=monto_recibido,
        cambio=cambio,
        estado=estado_fac,
        fecha=sale_dt,
        notas=notas_pos or None,
        items=inv_items
    )
    db.session.add(invoice)
    db.session.flush()

    # Registrar movimientos de puntos Club Shiny en Caja POS
    if customer_user and puntos_usados > 0:
        apply_loyalty_tx(
            customer_user,
            tipo='canjeado',
            puntos_delta=-puntos_usados,
            descripcion=f'Canje en Caja POS {numero_factura} (-C$ {descuento_puntos:.2f})',
            monto_relacionado=descuento_puntos,
            invoice_id=invoice.id,
            fecha=sale_dt,
        )
    if acreditar_pos:
        apply_loyalty_tx(
            customer_user,
            tipo='ganado',
            puntos_delta=puntos_ganados,
            descripcion=f'Compra en Tienda Física {numero_factura}',
            monto_relacionado=base_imponible,
            invoice_id=invoice.id,
            count_towards_lifetime=True,
            fecha=sale_dt,
        )

    # Descontar stock (respetando Tienda vs Casa según canal) de productos o componentes de combo (lotes PEPS)
    prefer_fis_pos = (canal != 'online')
    for product, tono_item, qty, inv_it, meta in lineas_exec:
        if meta.get('is_combo'):
            combo_res = deduct_combo_components(
                combo_product=product,
                qty=qty,
                resolved_components=meta['components'],
                prefer_fisico=prefer_fis_pos,
                ref_label=f'Venta POS {numero_factura}',
                user_id=user.id if user else None,
                sale_dt=sale_dt,
            )
            inv_it.costo_unitario_c = combo_res['costo_unitario_c']
            inv_it.costo_total_c = combo_res['costo_total_c']
            inv_it.costo_lotes_json = combo_res['breakdown_json']
        else:
            stock_ant = product.stock or 0
            fifo = consume_fifo_lots(product, qty, prefer_fisico=prefer_fis_pos, tono=tono_item or None)
            inv_it.costo_unitario_c = fifo['costo_unitario_c']
            inv_it.costo_total_c = fifo['costo_total_c']
            inv_it.costo_lotes_json = fifo['breakdown_json']
            ubicacion_real = _deduct_pos_stock(product, qty, tono=tono_item or None, prefer_fisico=prefer_fis_pos)
            sync_product_cost_from_lots(product)
            db.session.add(InventoryMovement(
                product_id=product.id,
                tipo='venta',
                ubicacion=ubicacion_real,
                cantidad=qty,
                stock_anterior=stock_ant,
                stock_nuevo=product.stock,
                costo_unitario_c=fifo['costo_unitario_c'],
                costo_total_c=fifo['costo_total_c'],
                lot_id=fifo['lot_id'],
                motivo=(f'Venta POS {numero_factura}' + (f' · {tono_item}' if tono_item else ''))[:200],
                user_id=user.id if user else None,
                fecha=sale_dt
            ))

    if lineas_exec:
        sync_all_combo_stocks(all_by_sku)

    db.session.commit()
    return jsonify(invoice.to_dict()), 201


@invoices_bp.route('/<int:id>', methods=['PUT'])
@staff_required
def update_invoice(id):
    """Edición administrativa de canal, fecha, cliente, método de pago o notas de una factura activa."""
    user = get_current_user_obj()
    if not user or user.rol != 'admin':
        return jsonify({'error': 'Solo la Administradora tiene permiso para editar facturas.'}), 403

    invoice = db.session.get(Invoice, id)
    if not invoice:
        return jsonify({'error': 'Factura no encontrada.'}), 404
    if invoice.estado == 'anulada':
        return jsonify({'error': 'No se puede editar una factura anulada.'}), 400

    data = request.get_json(silent=True) or {}
    canal_anterior = (invoice.canal or 'colectivo').strip().lower()
    nuevo_canal = canal_anterior

    if 'canal' in data and data.get('canal') is not None:
        cand_canal = str(data.get('canal') or '').strip().lower()
        if cand_canal not in ('colectivo', 'online'):
            return jsonify({'error': 'Canal de venta no válido. Usa "colectivo" o "online".'}), 400
        nuevo_canal = cand_canal

    if 'metodo_pago' in data and data.get('metodo_pago') is not None:
        cand_mp = str(data.get('metodo_pago') or '').strip().lower()
        if cand_mp not in ('efectivo', 'transferencia', 'tarjeta'):
            return jsonify({'error': 'Método de pago no válido.'}), 400
        invoice.metodo_pago = cand_mp

    if 'nombre_cliente' in data and data.get('nombre_cliente') is not None:
        raw_nombre = str(data.get('nombre_cliente') or '').strip() or 'Consumidor Final'
        nombre_val, err_n = validate_full_name(raw_nombre, required=True, field_label='El nombre del cliente')
        if err_n:
            return jsonify({'error': err_n}), 400
        invoice.nombre_cliente = nombre_val

    if 'notas' in data:
        notas_clean = str(data.get('notas') or '').strip()
        invoice.notas = notas_clean or None

    # Permitir ajustar descuento solo mientras la factura está pendiente ('emitida')
    if invoice.estado == 'emitida' and ('descuento' in data or 'tipo_descuento' in data):
        tipo_desc = str(data.get('tipo_descuento') or invoice.tipo_descuento or 'monto').strip().lower()
        try:
            raw_desc = max(0.0, float(data.get('descuento') if data.get('descuento') is not None else (invoice.descuento or 0)))
        except (TypeError, ValueError):
            return jsonify({'error': 'Valor de descuento inválido.'}), 400
        sub_val = float(invoice.subtotal or 0.0)
        if tipo_desc == 'porcentaje':
            desc_manual = round(sub_val * (min(100.0, raw_desc) / 100.0), 2)
        else:
            tipo_desc = 'monto'
            desc_manual = min(sub_val, round(raw_desc, 2))
        desc_total = round(desc_manual + float(invoice.descuento_puntos or 0.0), 2)
        base_imp = max(0.0, round(sub_val - desc_total, 2))
        iva_rate = float(current_app.config.get('IVA_RATE', 0.0))
        invoice.tipo_descuento = tipo_desc
        invoice.descuento = desc_total
        invoice.iva = round(base_imp * iva_rate, 2)
        invoice.total = round(base_imp + invoice.iva, 2)

    if 'fecha' in data and str(data.get('fecha') or '').strip():
        raw_fecha = str(data.get('fecha') or '').strip()
        cur_ymd = invoice.fecha.strftime('%Y-%m-%d') if invoice.fecha else ''
        if raw_fecha[:10] != cur_ymd:
            sale_dt, err_f = parse_sale_datetime(raw_fecha)
            if err_f:
                return jsonify({'error': err_f}), 400
            invoice.fecha = sale_dt
            for mv in InventoryMovement.query.filter(
                InventoryMovement.tipo == 'venta',
                InventoryMovement.motivo.ilike(f'%{invoice.numero_factura}%'),
            ).all():
                mv.fecha = sale_dt

    # Confirmación atómica de factura pendiente ('emitida' -> 'pagada') sin volver a descontar stock
    if 'estado' in data and data.get('estado') is not None:
        req_estado = str(data.get('estado') or '').strip().lower()
        if req_estado not in ('emitida', 'pagada'):
            return jsonify({'error': 'Estado no válido en edición. Usa "pagada" para confirmar o la acción Anular para devolver stock.'}), 400
        if invoice.estado == 'emitida' and req_estado == 'pagada':
            invoice.estado = 'pagada'
            if invoice.order_id is None and invoice.cliente_user_id and not invoice.puntos_acreditados and (invoice.puntos_ganados or 0) > 0:
                cust = db.session.get(User, invoice.cliente_user_id)
                if cust:
                    apply_loyalty_tx(
                        cust,
                        tipo='ganado',
                        puntos_delta=int(invoice.puntos_ganados),
                        descripcion=f'Compra confirmada en Tienda Física {invoice.numero_factura}',
                        monto_relacionado=max(0.0, round((invoice.subtotal or 0) - (invoice.descuento or 0), 2)),
                        invoice_id=invoice.id,
                        count_towards_lifetime=True,
                        fecha=invoice.fecha,
                    )
                    invoice.puntos_acreditados = True

    # Opcional: reubicar stock entre Tienda y Casa solo si el canal cambió y la admin lo pidió explícitamente
    ajustar_stock = bool(data.get('ajustar_stock', False))
    stock_reubicado = False
    if nuevo_canal != canal_anterior and ajustar_stock:
        if invoice.order_id is not None:
            return jsonify({
                'error': 'Esta factura proviene de un pedido. Cambia el canal sin marcar "reubicar stock" y ajusta existencias desde Pedidos o Inventario.'
            }), 400

        # Si pasó de colectivo -> online: originalmente salió de Tienda, debe quedar descontado de Casa => trasladar Casa (online) -> Tienda (fisico)
        # Si pasó de online -> colectivo: originalmente salió de Casa, debe quedar descontado de Tienda => trasladar Tienda (fisico) -> Casa (online)
        origen = 'online' if nuevo_canal == 'online' else 'fisico'
        destino = 'fisico' if origen == 'online' else 'online'
        ubic_origen_lbl = 'Casa' if origen == 'online' else 'Tienda'

        plan = []
        req_totals = {}
        for item in invoice.items:
            if not item.product_id:
                continue
            qty = max(0, int(item.cantidad or 0))
            if qty <= 0:
                continue
            product = db.session.get(Product, item.product_id)
            if not product:
                continue
            if is_combo_product(product):
                return jsonify({
                    'error': f'La factura incluye el combo "{product.nombre}". Cambia el canal sin marcar "reubicar stock" y, si hace falta, traslada sus componentes en Inventario.'
                }), 400
            tkey = product.extract_tone_from_line_name(item.nombre_producto)
            key = (product.id, tkey)
            req_totals[key] = req_totals.get(key, 0) + qty
            plan.append((product, tkey, qty))

        # Validar disponibilidad total antes de modificar nada
        for (pid, tkey), req_qty in req_totals.items():
            product = db.session.get(Product, pid)
            st_map = product.get_stock_tonos()
            if tkey and tkey in st_map:
                avail = max(0, int(st_map[tkey]['online'] if origen == 'online' else st_map[tkey]['fisico']))
                lbl = f'"{product.nombre}" ({tkey})'
            else:
                avail = max(0, int((product.stock_online or 0) if origen == 'online' else (product.stock_fisico or 0)))
                lbl = f'"{product.nombre}"'
            if avail < req_qty:
                return jsonify({
                    'error': f'Stock en {ubic_origen_lbl} insuficiente para reubicar {lbl} (requiere {req_qty}, disponible {avail}). Desmarca "reubicar stock" si tu inventario físico ya está cuadrado.'
                }), 400

        for product, tkey, qty in plan:
            st_map = product.get_stock_tonos()
            if tkey and tkey in st_map:
                pre_fis = max(0, int(st_map[tkey]['fisico']))
                pre_onl = max(0, int(st_map[tkey]['online']))
                transfer_fifo_lots(product, qty, origen=origen, tono=tkey, pre_fis=pre_fis, pre_onl=pre_onl)
                if origen == 'online':
                    st_map[tkey]['online'] -= qty
                    st_map[tkey]['fisico'] += qty
                else:
                    st_map[tkey]['fisico'] -= qty
                    st_map[tkey]['online'] += qty
                st_map[tkey]['stock'] = st_map[tkey]['fisico'] + st_map[tkey]['online']
                product.set_stock_tonos(st_map, resync_totals=True)
            else:
                pre_fis = max(0, int(product.stock_fisico or 0))
                pre_onl = max(0, int(product.stock_online or 0))
                transfer_fifo_lots(product, qty, origen=origen, tono=None, pre_fis=pre_fis, pre_onl=pre_onl)
                if origen == 'online':
                    product.stock_online = pre_onl - qty
                    product.stock_fisico = pre_fis + qty
                else:
                    product.stock_fisico = pre_fis - qty
                    product.stock_online = pre_onl + qty
                product.sync_stock()

            db.session.add(InventoryMovement(
                product_id=product.id,
                tipo='traslado',
                ubicacion=destino,
                cantidad=qty,
                stock_anterior=product.stock,
                stock_nuevo=product.stock,
                motivo=(f'Cambio de canal {invoice.numero_factura} ({canal_anterior} → {nuevo_canal})' + (f' · {tkey}' if tkey else ''))[:200],
                user_id=user.id,
            ))

        if plan:
            sync_all_combo_stocks()
            stock_reubicado = True

    if nuevo_canal != canal_anterior:
        invoice.canal = nuevo_canal
        if invoice.order_id is not None and invoice.pedido:
            if nuevo_canal == 'colectivo':
                invoice.pedido.canal = 'tienda_fisica'
            elif (invoice.pedido.canal or '').strip().lower() == 'tienda_fisica':
                invoice.pedido.canal = 'whatsapp'

    db.session.commit()
    resp = invoice.to_dict()
    resp['stock_reubicado'] = stock_reubicado
    return jsonify(resp)


@invoices_bp.route('/<int:id>/estado', methods=['PUT'])
@staff_required
def update_estado(id):
    invoice = db.session.get(Invoice, id)
    if not invoice:
        return jsonify({'error': 'Factura no encontrada.'}), 404

    data = request.get_json() or {}
    nuevo_estado = (data.get('estado') or invoice.estado).strip()
    if nuevo_estado not in ('emitida', 'pagada', 'anulada'):
        return jsonify({'error': 'Estado de factura no válido.'}), 400

    estado_anterior = invoice.estado
    user = get_current_user_obj()

    # Anulación de factura con devolución automática de stock — restringido solo a Administradora
    if nuevo_estado == 'anulada' and estado_anterior != 'anulada':
        if not user or user.rol != 'admin':
            return jsonify({'error': 'Solo la Administradora tiene permiso para anular facturas.'}), 403
        motivo = (data.get('motivo_anulacion') or data.get('motivo') or 'Anulación administrativa').strip()
        invoice.motivo_anulacion = motivo

        # Si es venta directa POS (sin pedido padre), devolver unidades (o componentes de combo) y revertir puntos
        if invoice.order_id is None:
            all_by_sku = load_products_by_sku()
            now_ts = now_ni_naive()
            for item in invoice.items:
                if item.product_id:
                    product = db.session.get(Product, item.product_id)
                    if product:
                        if is_combo_product(product):
                            restore_combo_components(
                                combo_product=product,
                                qty=item.cantidad,
                                item_nombre=item.nombre_producto or '',
                                to_fisico=(invoice.canal != 'online'),
                                ref_label=f'Anulación {invoice.numero_factura}: {motivo}',
                                user_id=user.id if user else None,
                                now_ts=now_ts,
                                breakdown_json=item.costo_lotes_json,
                                products_by_sku=all_by_sku,
                            )
                        else:
                            stock_ant = product.stock or 0
                            tono_item = product.extract_tone_from_line_name(item.nombre_producto)
                            restore_to_fis = (invoice.canal != 'online')
                            ubicacion_rest = product.restore_stock(item.cantidad, to_fisico=restore_to_fis, tono=tono_item)
                            restore_fifo_lots(
                                product,
                                item.cantidad,
                                to_fisico=restore_to_fis,
                                tono=tono_item,
                                breakdown_json=item.costo_lotes_json,
                                fallback_costo_c=item.costo_unitario_c,
                            )
                            sync_product_cost_from_lots(product)
                            db.session.add(InventoryMovement(
                                product_id=product.id,
                                tipo='anulacion',
                                ubicacion=ubicacion_rest,
                                cantidad=item.cantidad,
                                stock_anterior=stock_ant,
                                stock_nuevo=product.stock,
                                costo_unitario_c=item.costo_unitario_c,
                                costo_total_c=item.costo_total_c,
                                motivo=(f'Anulación {invoice.numero_factura}: {motivo}' + (f' · {tono_item}' if tono_item else ''))[:200],
                                user_id=user.id if user else None
                            ))
            sync_all_combo_stocks(all_by_sku)
            if invoice.cliente_user_id:
                cust = db.session.get(User, invoice.cliente_user_id)
                if cust:
                    if invoice.puntos_acreditados and (invoice.puntos_ganados or 0) > 0:
                        apply_loyalty_tx(
                            cust,
                            tipo='reversion',
                            puntos_delta=-int(invoice.puntos_ganados),
                            descripcion=f'Reversión por anulación de factura {invoice.numero_factura}',
                            invoice_id=invoice.id,
                        )
                        invoice.puntos_acreditados = False
                    if (invoice.puntos_usados or 0) > 0:
                        apply_loyalty_tx(
                            cust,
                            tipo='reversion',
                            puntos_delta=int(invoice.puntos_usados),
                            descripcion=f'Devolución de puntos canjeados por anulación de {invoice.numero_factura}',
                            monto_relacionado=invoice.descuento_puntos or 0,
                            invoice_id=invoice.id,
                        )

    # Si una factura POS emitida se marca como pagada, acreditar puntos pendientes
    if nuevo_estado == 'pagada' and estado_anterior != 'pagada' and invoice.order_id is None:
        if invoice.cliente_user_id and not invoice.puntos_acreditados and (invoice.puntos_ganados or 0) > 0:
            cust = db.session.get(User, invoice.cliente_user_id)
            if cust:
                apply_loyalty_tx(
                    cust,
                    tipo='ganado',
                    puntos_delta=int(invoice.puntos_ganados),
                    descripcion=f'Compra pagada en Tienda Física {invoice.numero_factura}',
                    monto_relacionado=max(0.0, round((invoice.subtotal or 0) - (invoice.descuento or 0), 2)),
                    invoice_id=invoice.id,
                    count_towards_lifetime=True,
                )
                invoice.puntos_acreditados = True

    invoice.estado = nuevo_estado
    db.session.commit()
    return jsonify(invoice.to_dict())


@invoices_bp.route('/<int:id>/pdf', methods=['GET'])
def download_invoice_pdf(id):
    """Genera el comprobante de factura en PDF (ReportLab) o HTML imprimible de respaldo (FRQ-0019)."""
    if not get_staff_from_request_or_query():
        return jsonify({'error': 'Autenticación de personal requerida para descargar comprobantes.'}), 401
    invoice = db.session.get(Invoice, id)
    if not invoice:
        return jsonify({'error': 'Factura no encontrada.'}), 404

    inv = invoice.to_dict()
    fecha_str = inv['fecha'][:16].replace('T', ' ') if inv.get('fecha') else now_ni().strftime('%Y-%m-%d %H:%M')

    try:
        from reportlab.lib.pagesizes import A5
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer, pagesize=A5,
            leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'ShinyTitle', parent=styles['Heading1'],
            fontSize=15, textColor=colors.HexColor('#1A4973'), spaceAfter=2
        )
        sub_style = ParagraphStyle(
            'ShinySub', parent=styles['Normal'],
            fontSize=8.5, textColor=colors.HexColor('#4A607A'), leading=11
        )
        normal_sm = ParagraphStyle(
            'ShinyBody', parent=styles['Normal'],
            fontSize=9, textColor=colors.HexColor('#1E293B'), leading=12
        )

        elements = [
            Paragraph('SHINY SKIN — Skincare & Makeup', title_style),
            Paragraph('Concept Store · Camino de Oriente, Managua, Nicaragua · Tel: +505 8888-0000', sub_style),
            Spacer(1, 8),
            Paragraph(f"<b>Comprobante:</b> {inv['numero_factura']} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Estado:</b> {inv['estado'].upper()}", normal_sm),
            Paragraph(f"<b>Fecha:</b> {fecha_str} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Canal:</b> {inv['canal'].capitalize()}", normal_sm),
            Paragraph(f"<b>Cliente:</b> {html.escape(inv['nombre_cliente'])}", normal_sm),
        ]
        if inv.get('numero_pedido'):
            elements.append(Paragraph(f"<b>Pedido asociado:</b> {inv['numero_pedido']}", normal_sm))
        elements.append(Spacer(1, 10))

        table_data = [['Producto', 'Cant.', 'P. Unit.', 'Subtotal']]
        for it in inv['items']:
            table_data.append([
                (it['nombre_producto'] or '')[:38],
                str(it['cantidad']),
                f"C$ {it['precio_unitario']:.2f}",
                f"C$ {it['subtotal']:.2f}"
            ])
        if len(table_data) == 1:
            table_data.append(['Venta general Shiny Skin', '1', f"C$ {inv['subtotal']:.2f}", f"C$ {inv['subtotal']:.2f}"])

        t = Table(table_data, colWidths=[175, 36, 68, 71])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1A4973')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8.5),
            ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('TOPPADDING', (0, 0), (-1, 0), 6),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#CBD5E1')),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 10))

        totals_data = [
            ['Subtotal:', f"C$ {inv['subtotal']:.2f}"],
        ]
        if inv['descuento'] > 0:
            totals_data.append(['Descuento:', f"-C$ {inv['descuento']:.2f}"])
        if inv['iva'] > 0:
            totals_data.append(['IVA:', f"C$ {inv['iva']:.2f}"])
        totals_data.append(['TOTAL:', f"C$ {inv['total']:.2f}"])
        if inv.get('monto_recibido'):
            totals_data.append(['Recibido:', f"C$ {inv['monto_recibido']:.2f}"])
            totals_data.append(['Cambio:', f"C$ {inv['cambio']:.2f}"])

        tt = Table(totals_data, colWidths=[265, 85])
        tt.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ]))
        elements.append(tt)
        elements.append(Spacer(1, 14))
        elements.append(Paragraph(
            '¡Gracias por elegir Shiny Skin!',
            sub_style
        ))

        doc.build(elements)
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype='application/pdf',
            as_attachment=request.args.get('download') == '1',
            download_name=f"{inv['numero_factura']}.pdf"
        )
    except Exception:
        # Respaldo HTML imprimible si ReportLab no está instalado en el intérprete actual
        rows = ''.join(
            f"<tr><td>{html.escape(it['nombre_producto'])}</td><td style='text-align:center'>{it['cantidad']}</td>"
            f"<td style='text-align:right'>C$ {it['precio_unitario']:.2f}</td>"
            f"<td style='text-align:right'>C$ {it['subtotal']:.2f}</td></tr>"
            for it in inv['items']
        ) or f"<tr><td>Venta Shiny Skin</td><td style='text-align:center'>1</td><td style='text-align:right'>C$ {inv['subtotal']:.2f}</td><td style='text-align:right'>C$ {inv['subtotal']:.2f}</td></tr>"

        html_doc = f"""<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">
        <title>Comprobante {inv['numero_factura']} - Shiny Skin</title>
        <style>
          body{{font-family:'Segoe UI',Arial,sans-serif;max-width:480px;margin:24px auto;padding:24px;color:#1e293b;border:1px solid #cbd5e1;border-radius:12px}}
          h1{{margin:0;color:#1a4973;font-size:20px}} .muted{{color:#64748b;font-size:12px;margin-bottom:14px}}
          table{{width:100%;border-collapse:collapse;margin:14px 0;font-size:13px}}
          th{{background:#1a4973;color:#fff;padding:7px;text-align:left}} td{{padding:7px;border-bottom:1px solid #e2e8f0}}
          .tot{{text-align:right;font-size:14px;margin-top:10px}} .grand{{font-size:18px;font-weight:700;color:#1a4973}}
          @media print{{.no-print{{display:none}} body{{border:none;margin:0}}}}
        </style></head><body>
        <div class="no-print" style="text-align:right;margin-bottom:10px"><button onclick="window.print()">Imprimir / Guardar PDF</button></div>
        <h1>SHINY SKIN</h1>
        <div class="muted">Concept Store · Camino de Oriente, Managua, Nicaragua</div>
        <div><strong>Factura:</strong> {inv['numero_factura']} &nbsp;|&nbsp; <strong>Estado:</strong> {inv['estado'].upper()}</div>
        <div><strong>Fecha:</strong> {fecha_str} &nbsp;|&nbsp; <strong>Pago:</strong> {inv['metodo_pago']}</div>
        <div><strong>Cliente:</strong> {html.escape(inv['nombre_cliente'])}</div>
        <table><thead><tr><th>Producto</th><th>Cant.</th><th>P. Unit.</th><th>Subtotal</th></tr></thead><tbody>{rows}</tbody></table>
        <div class="tot">
          <div>Subtotal: C$ {inv['subtotal']:.2f}</div>
          {f"<div>Descuento: -C$ {inv['descuento']:.2f}</div>" if inv['descuento'] > 0 else ""}
          <div class="grand">Total: C$ {inv['total']:.2f}</div>
        </div>
        <p class="muted" style="margin-top:18px;text-align:center">¡Gracias por tu compra en Shiny Skin!</p>
        </body></html>"""
        return Response(html_doc, mimetype='text/html')


@invoices_bp.route('/stats', methods=['GET'])
@staff_required
def invoice_stats():
    hoy = today_ni()
    total_facturas = Invoice.query.count()
    total_ingresos = db.session.query(func.sum(Invoice.total)).filter_by(estado='pagada').scalar() or 0
    ingresos_hoy = db.session.query(func.sum(Invoice.total)).filter(
        func.date(Invoice.fecha) == hoy,
        Invoice.estado == 'pagada'
    ).scalar() or 0
    pendientes = Invoice.query.filter_by(estado='emitida').count()
    anuladas = Invoice.query.filter_by(estado='anulada').count()
    return jsonify({
        'total_facturas': total_facturas,
        'total_ingresos': round(float(total_ingresos), 2),
        'total_facturado': round(float(total_ingresos), 2),
        'ingresos_hoy': round(float(ingresos_hoy), 2),
        'pendientes_pago': pendientes,
        'emitidas': pendientes,
        'anuladas': anuladas
    })
