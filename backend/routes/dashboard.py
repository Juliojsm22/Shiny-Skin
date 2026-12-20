from flask import Blueprint, jsonify, request
from models import (
    db, Product, Category, Brand, Order, OrderItem, Invoice, InvoiceItem,
    Expense, Purchase, PurchasePayment, Client, Motorizado, InventoryMovement, User, StorePromotion
)
from routes.expenses import get_reference_exchange_rate
from routes.utils import admin_required, today_ni, month_ni, now_ni
from combo_service import is_combo_product
from sqlalchemy import func
from datetime import timedelta

dashboard_bp = Blueprint('dashboard', __name__)

ESTADOS_PEDIDO_VALIDOS = ('confirmado', 'en_camino', 'entregado')


@dashboard_bp.route('/kpis', methods=['GET'])
@admin_required
def get_kpis():
    hoy = today_ni()
    inicio_mes = hoy.replace(day=1)
    mes_str = month_ni()

    # Ventas por pedidos (Web, WhatsApp, Instagram, etc.)
    ventas_pedidos_hoy = db.session.query(func.sum(Order.total)).filter(
        func.date(Order.fecha) == hoy,
        Order.estado.in_(ESTADOS_PEDIDO_VALIDOS)
    ).scalar() or 0

    # Ventas directas en POS / Concept Store (sin pedido padre para no duplicar)
    ventas_pos_hoy = db.session.query(func.sum(Invoice.total)).filter(
        func.date(Invoice.fecha) == hoy,
        Invoice.order_id.is_(None),
        Invoice.estado == 'pagada'
    ).scalar() or 0

    ventas_pedidos_mes = db.session.query(func.sum(Order.total)).filter(
        func.date(Order.fecha) >= inicio_mes,
        Order.estado.in_(ESTADOS_PEDIDO_VALIDOS)
    ).scalar() or 0

    ventas_pos_mes = db.session.query(func.sum(Invoice.total)).filter(
        func.date(Invoice.fecha) >= inicio_mes,
        Invoice.order_id.is_(None),
        Invoice.estado == 'pagada'
    ).scalar() or 0

    ventas_hoy = float(ventas_pedidos_hoy) + float(ventas_pos_hoy)
    ventas_mes = float(ventas_pedidos_mes) + float(ventas_pos_mes)

    tc_ref = get_reference_exchange_rate(mes_str)

    # Gastos Operativos del mes (devengo) + Flujo de caja (pagados) + CxP gastos pendientes
    all_expenses = Expense.query.all()
    gastos_mes = 0.0
    gastos_mes_usd = 0.0
    gastos_pagados_mes = 0.0
    cxp_gastos_c = 0.0
    cxp_gastos_usd = 0.0
    cxp_gastos_cnt = 0
    for g in all_expenses:
        _, _, _, m_c, m_usd = g.effective_currency_values(tc_ref)
        est = (g.estado_pago or 'pagado').strip().lower()
        if (g.fecha or '').startswith(mes_str):
            gastos_mes += m_c
            gastos_mes_usd += m_usd
        if est == 'pagado' and ((g.fecha_pago or g.fecha) or '').startswith(mes_str):
            gastos_pagados_mes += m_c
        if est != 'pagado':
            cxp_gastos_c += m_c
            cxp_gastos_usd += m_usd
            cxp_gastos_cnt += 1

    # Compras a proveedores: compras del mes, pagos desembolsados en el mes (caja), CxP y tránsito
    all_purchases = Purchase.query.all()
    compras_mes_c = 0.0
    compras_mes_usd = 0.0
    cxp_compras_c = 0.0
    cxp_compras_usd = 0.0
    cxp_compras_cnt = 0
    en_transito_usd = 0.0
    for p in all_purchases:
        if (p.fecha_compra or '').startswith(mes_str):
            compras_mes_c += float(p.monto_c or 0.0)
            compras_mes_usd += float(p.monto_usd or 0.0)
            if (p.tipo_compra or '').upper() == 'OPERATIVO':
                gastos_mes += float(p.monto_c or 0.0)
                gastos_mes_usd += float(p.monto_usd or 0.0)
        if (p.estado_pago or 'pendiente') in ('pendiente', 'parcial') and float(p.saldo_pendiente_usd or 0.0) > 0:
            cxp_compras_c += float(p.saldo_pendiente_c or 0.0)
            cxp_compras_usd += float(p.saldo_pendiente_usd or 0.0)
            cxp_compras_cnt += 1
        if (p.tipo_compra or '').upper() == 'MERCADERIA' and (p.estado_recepcion or '') == 'en_transito':
            en_transito_usd += float(p.monto_usd or 0.0)

    pagos_compras_mes = db.session.query(func.sum(PurchasePayment.monto_c)).filter(
        PurchasePayment.fecha_pago.like(f'{mes_str}%')
    ).scalar() or 0.0
    pagos_compras_mes_usd = db.session.query(func.sum(PurchasePayment.monto_usd)).filter(
        PurchasePayment.fecha_pago.like(f'{mes_str}%')
    ).scalar() or 0.0

    pedidos_pendientes = Order.query.filter_by(estado='pendiente').count()
    pedidos_hoy = Order.query.filter(func.date(Order.fecha) == hoy).count()

    activos_fisicos = [p for p in Product.query.filter_by(activo=True).all() if not is_combo_product(p)]
    total_productos = len(activos_fisicos)
    stock_critico = sum(1 for p in activos_fisicos if (p.stock or 0) <= (p.stock_minimo if p.stock_minimo is not None else 5))

    facturas_pendientes = Invoice.query.filter_by(estado='emitida').count()
    total_clientes = Client.query.count()

    cxp_total_c = round(cxp_compras_c + cxp_gastos_c, 2)
    cxp_total_usd = round(cxp_compras_usd + cxp_gastos_usd, 2)
    flujo_caja_mes = round(ventas_mes - gastos_pagados_mes - float(pagos_compras_mes), 2)

    return jsonify({
        'ventas_hoy': round(ventas_hoy, 2),
        'ventas_mes': round(ventas_mes, 2),
        'gastos_mes': round(float(gastos_mes), 2),
        'gastos_mes_usd': round(float(gastos_mes_usd), 2),
        'gastos_pagados_mes': round(float(gastos_pagados_mes), 2),
        'compras_mes_c': round(compras_mes_c, 2),
        'compras_mes_usd': round(compras_mes_usd, 2),
        'pagos_compras_mes': round(float(pagos_compras_mes), 2),
        'pagos_compras_mes_usd': round(float(pagos_compras_mes_usd), 2),
        'cxp_total_c': cxp_total_c,
        'cxp_total_usd': cxp_total_usd,
        'cxp_cantidad': cxp_compras_cnt + cxp_gastos_cnt,
        'en_transito_usd': round(en_transito_usd, 2),
        'balance_mes': round(ventas_mes - float(gastos_mes), 2),
        'flujo_caja_mes': flujo_caja_mes,
        'tipo_cambio_ref': tc_ref,
        'pedidos_pendientes': pedidos_pendientes,
        'pedidos_hoy': pedidos_hoy,
        'total_productos': total_productos,
        'stock_critico': stock_critico,
        'facturas_pendientes': facturas_pendientes,
        'total_clientes': total_clientes
    })


@dashboard_bp.route('/ventas-semana', methods=['GET'])
@admin_required
def ventas_semana():
    resultado = []
    hoy = today_ni()
    for i in range(6, -1, -1):
        dia = hoy - timedelta(days=i)
        total_ped = db.session.query(func.sum(Order.total)).filter(
            func.date(Order.fecha) == dia,
            Order.estado.in_(ESTADOS_PEDIDO_VALIDOS)
        ).scalar() or 0
        total_pos = db.session.query(func.sum(Invoice.total)).filter(
            func.date(Invoice.fecha) == dia,
            Invoice.order_id.is_(None),
            Invoice.estado == 'pagada'
        ).scalar() or 0
        resultado.append({
            'fecha': dia.strftime('%d/%m'),
            'total': round(float(total_ped) + float(total_pos), 2)
        })
    return jsonify(resultado)


@dashboard_bp.route('/top-productos', methods=['GET'])
@admin_required
def top_productos():
    acumulado = {}

    ped_rows = db.session.query(
        OrderItem.nombre_producto,
        func.sum(OrderItem.cantidad),
        func.sum(OrderItem.subtotal)
    ).join(Order, Order.id == OrderItem.order_id).filter(
        Order.estado != 'cancelado'
    ).group_by(OrderItem.nombre_producto).all()

    for nombre, cant, ing in ped_rows:
        if not nombre:
            continue
        entry = acumulado.setdefault(nombre, {'producto': nombre, 'total_vendido': 0, 'ingresos': 0.0})
        entry['total_vendido'] += int(cant or 0)
        entry['ingresos'] += float(ing or 0)

    pos_rows = db.session.query(
        InvoiceItem.nombre_producto,
        func.sum(InvoiceItem.cantidad),
        func.sum(InvoiceItem.subtotal)
    ).join(Invoice, Invoice.id == InvoiceItem.invoice_id).filter(
        Invoice.order_id.is_(None),
        Invoice.estado == 'pagada',
        InvoiceItem.product_id.isnot(None)
    ).group_by(InvoiceItem.nombre_producto).all()

    for nombre, cant, ing in pos_rows:
        if not nombre:
            continue
        entry = acumulado.setdefault(nombre, {'producto': nombre, 'total_vendido': 0, 'ingresos': 0.0})
        entry['total_vendido'] += int(cant or 0)
        entry['ingresos'] += float(ing or 0)

    top = sorted(acumulado.values(), key=lambda x: (x['total_vendido'], x['ingresos']), reverse=True)[:5]
    for item in top:
        item['ingresos'] = round(item['ingresos'], 2)
    return jsonify(top)


@dashboard_bp.route('/stock-critico', methods=['GET'])
@admin_required
def productos_stock_critico():
    productos = [
        p for p in Product.query.filter(
            Product.activo.is_(True),
            Product.stock <= Product.stock_minimo
        ).order_by(Product.stock.asc()).all()
        if not is_combo_product(p)
    ][:10]
    return jsonify([p.to_dict() for p in productos])


@dashboard_bp.route('/backup', methods=['GET'])
@admin_required
def export_backup():
    """NFR-0016: Exporta respaldo íntegro de la base de datos real del servidor (sin hashes de contraseña)."""
    return jsonify({
        'sistema': 'SISCO - Shiny Skin',
        'version': '2.1.0',
        'exported_at': now_ni().isoformat(),
        'source': 'server_database',
        'categorias': [c.to_dict() for c in Category.query.order_by(Category.id.asc()).all()],
        'marcas': [b.to_dict() for b in Brand.query.order_by(Brand.id.asc()).all()],
        'productos': [p.to_dict() for p in Product.query.order_by(Product.id.asc()).all()],
        'clientes': [c.to_dict(include_orders=False) for c in Client.query.order_by(Client.id.asc()).all()],
        'motorizados': [m.to_dict() for m in Motorizado.query.order_by(Motorizado.id.asc()).all()],
        'pedidos': [o.to_dict() for o in Order.query.order_by(Order.id.desc()).all()],
        'facturas': [f.to_dict() for f in Invoice.query.order_by(Invoice.id.desc()).all()],
        'gastos': [e.to_dict() for e in Expense.query.order_by(Expense.id.desc()).all()],
        'compras': [p.to_dict(include_pagos=True) for p in Purchase.query.order_by(Purchase.id.desc()).all()],
        'movimientos': [mv.to_dict() for mv in InventoryMovement.query.order_by(InventoryMovement.id.desc()).limit(500).all()],
        'usuarios': [u.to_dict() for u in User.query.order_by(User.id.asc()).all()],
        'promocion': (lambda p: p.to_dict() if p else None)(StorePromotion.query.order_by(StorePromotion.id.asc()).first()),
    })


@dashboard_bp.route('/restore', methods=['POST'])
@admin_required
def restore_backup():
    """NFR-0016: Importa productos, clientes, motorizados y gastos desde un archivo JSON de respaldo."""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload.get('productos'), list):
        return jsonify({'error': 'El archivo JSON no tiene una estructura válida de respaldo SISCO.'}), 400

    restored = {'productos': 0, 'clientes': 0, 'motorizados': 0, 'gastos': 0, 'compras': 0}

    for p in payload.get('productos', []):
        sku = (p.get('sku') or '').strip()
        nombre = (p.get('nombre') or '').strip()
        if not nombre:
            continue
        existing = Product.query.filter_by(sku=sku).first() if sku else Product.query.filter_by(nombre=nombre).first()
        if existing:
            existing.precio_costo = float(p.get('precio_costo') or existing.precio_costo or 0)
            existing.precio_venta = float(p.get('precio_venta') or existing.precio_venta or 0)
            existing.descuento = float(p.get('descuento') or 0)
            existing.stock_fisico = max(0, int(p.get('stock_fisico') or 0))
            existing.stock_online = max(0, int(p.get('stock_online') or 0))
            existing.sync_stock()
            existing.activo = bool(p.get('activo', True))
            restored['productos'] += 1

    for c in payload.get('clientes', []):
        nombre = (c.get('nombre') or '').strip()
        if not nombre:
            continue
        tel = (c.get('telefono') or '').strip() or None
        exists = (Client.query.filter_by(telefono=tel).first() if tel else None) or Client.query.filter(db.func.lower(Client.nombre) == nombre.lower()).first()
        if not exists:
            db.session.add(Client(
                nombre=nombre,
                telefono=tel,
                email=(c.get('email') or '').strip() or None,
                direccion=(c.get('direccion') or '').strip() or None,
                notas=(c.get('notas') or '').strip() or None
            ))
            restored['clientes'] += 1

    for m in payload.get('motorizados', []):
        nombre = (m.get('nombre') or '').strip()
        tel = (m.get('telefono') or '').strip()
        if nombre and tel and not Motorizado.query.filter_by(telefono=tel).first():
            db.session.add(Motorizado(nombre=nombre, telefono=tel, empresa=m.get('empresa') or 'Independiente', activo=bool(m.get('activo', True))))
            restored['motorizados'] += 1

    for g in payload.get('gastos', []):
        concepto = (g.get('concepto') or '').strip()
        fecha = (g.get('fecha') or '')[:10]
        monto = float(g.get('monto') or 0)
        if concepto and fecha and monto > 0:
            exists = Expense.query.filter_by(concepto=concepto, fecha=fecha, monto=monto).first()
            if not exists:
                mon = (g.get('moneda') or 'NIO').strip().upper()
                tc = float(g.get('tipo_cambio') or 37.0) or 37.0
                m_orig = float(g.get('monto_original') if g.get('monto_original') is not None else monto)
                m_usd = float(g.get('monto_usd') if g.get('monto_usd') is not None else round(monto / tc, 2))
                est_p = (g.get('estado_pago') or 'pagado').strip().lower()
                db.session.add(Expense(
                    categoria_gasto=g.get('categoria_gasto') or 'OTRO',
                    concepto=concepto,
                    proveedor=(g.get('proveedor') or '').strip() or None,
                    moneda=mon if mon in ('NIO', 'USD') else 'NIO',
                    monto_original=m_orig,
                    tipo_cambio=tc,
                    monto=monto,
                    monto_usd=m_usd,
                    fecha=fecha,
                    estado_pago=est_p if est_p in ('pagado', 'pendiente') else 'pagado',
                    fecha_pago=g.get('fecha_pago') or (fecha if est_p == 'pagado' else None),
                    metodo_pago=g.get('metodo_pago') or 'efectivo',
                    notas=g.get('notas')
                ))
                restored['gastos'] += 1

    for cmp_d in payload.get('compras', []):
        prov = (cmp_d.get('proveedor') or '').strip()
        conc = (cmp_d.get('concepto') or '').strip()
        fcmp = (cmp_d.get('fecha_compra') or '')[:10]
        morig = float(cmp_d.get('monto_original') or 0)
        if prov and conc and fcmp and morig > 0:
            codigo = (cmp_d.get('codigo') or '').strip() or None
            exists = Purchase.query.filter_by(codigo=codigo).first() if codigo else Purchase.query.filter_by(
                proveedor=prov, concepto=conc, fecha_compra=fcmp, monto_original=morig
            ).first()
            if not exists:
                p_obj = Purchase(
                    codigo=codigo,
                    tipo_compra=(cmp_d.get('tipo_compra') or 'MERCADERIA').upper(),
                    categoria_gasto=cmp_d.get('categoria_gasto'),
                    proveedor=prov,
                    concepto=conc,
                    referencia=cmp_d.get('referencia') or None,
                    moneda=(cmp_d.get('moneda') or 'USD').upper(),
                    monto_original=morig,
                    tipo_cambio=float(cmp_d.get('tipo_cambio') or 37.0) or 37.0,
                    fecha_compra=fcmp,
                    fecha_vencimiento=cmp_d.get('fecha_vencimiento') or None,
                    estado_recepcion=cmp_d.get('estado_recepcion') or 'recibido',
                    fecha_recepcion=cmp_d.get('fecha_recepcion') or None,
                    metodo_pago_previsto=cmp_d.get('metodo_pago_previsto') or 'tarjeta_credito',
                    notas=cmp_d.get('notas') or None,
                )
                p_obj.sync_amounts()
                db.session.add(p_obj)
                db.session.flush()
                for pay_d in cmp_d.get('pagos', []) or []:
                    fp = (pay_d.get('fecha_pago') or '')[:10]
                    pm = float(pay_d.get('monto_original') or 0)
                    if fp and pm > 0:
                        pay_obj = PurchasePayment(
                            purchase_id=p_obj.id,
                            fecha_pago=fp,
                            moneda=(pay_d.get('moneda') or p_obj.moneda).upper(),
                            monto_original=pm,
                            tipo_cambio=float(pay_d.get('tipo_cambio') or p_obj.tipo_cambio) or 37.0,
                            metodo_pago=pay_d.get('metodo_pago') or 'transferencia',
                            cuenta_origen=pay_d.get('cuenta_origen') or None,
                            referencia=pay_d.get('referencia') or None,
                            notas=pay_d.get('notas') or None,
                        )
                        pay_obj.sync_amounts()
                        db.session.add(pay_obj)
                db.session.flush()
                db.session.refresh(p_obj)
                p_obj.recalc_payment_status()
                restored['compras'] += 1

    db.session.commit()
    return jsonify({
        'message': 'Respaldo restaurado correctamente en la base de datos del servidor.',
        'restored': restored
    })
