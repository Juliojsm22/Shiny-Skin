"""
Módulo de Compras a Proveedores, Fechas de Pago y Cuentas por Pagar (CxP) — SISCO Shiny Skin.

Principios contables aplicados:
  - Compra de MERCADERIA: Activo (Mercadería en Tránsito hasta recibirse en inventario).
    NO se resta como Gasto Operativo en el Estado de Resultados porque el costo se reconoce
    vía Costo de Ventas (COGS) al venderse cada producto.
  - Compra de EQUIPO: Activo Fijo (mobiliario, exhibidores, equipo). NO afecta utilidad mensual.
  - Compra OPERATIVO: Insumos / fletes no capitalizados. Sí entra en el Estado de Resultados
    en el mes de fecha_compra (principio de devengo).
  - Pagos / Abonos (PurchasePayment): Registran la fecha exacta en que salió el dinero,
    impactando el Flujo de Caja del mes de pago y reduciendo Cuentas por Pagar (Pasivo).
"""

from flask import Blueprint, jsonify, request
from sqlalchemy import func
from models import db, Purchase, PurchasePayment
from routes.expenses import get_reference_exchange_rate, CATEGORIAS_VALIDAS
from routes.utils import admin_required, get_current_user_obj, now_ni, month_ni

purchases_bp = Blueprint('purchases', __name__)

TIPOS_COMPRA_VALIDOS = ('MERCADERIA', 'EQUIPO', 'OPERATIVO')
METODOS_PAGO_COMPRA = ('efectivo', 'transferencia', 'tarjeta_debito', 'tarjeta_credito', 'credito_proveedor', 'otro')
ESTADOS_RECEPCION = ('en_transito', 'recibido', 'no_aplica')


def _next_purchase_code() -> str:
    last_id = db.session.query(func.max(Purchase.id)).scalar() or 0
    seq = int(last_id) + 1
    code = f'CMP-{seq:05d}'
    while Purchase.query.filter_by(codigo=code).first():
        seq += 1
        code = f'CMP-{seq:05d}'
    return code


def _safe_float(val, default=0.0) -> float:
    try:
        if val is None or val == '':
            return float(default)
        return float(val)
    except (TypeError, ValueError):
        return float(default)


@purchases_bp.route('/', methods=['GET'])
@admin_required
def list_purchases():
    mes = (request.args.get('mes') or '').strip()  # YYYY-MM o vacío para todas
    filtro_fecha = (request.args.get('filtro_fecha') or 'compra').strip().lower()  # compra | pago | todos
    tipo_compra = (request.args.get('tipo_compra') or '').strip().upper()
    estado_pago = (request.args.get('estado_pago') or '').strip().lower()
    estado_recepcion = (request.args.get('estado_recepcion') or '').strip().lower()
    moneda = (request.args.get('moneda') or '').strip().upper()
    q = (request.args.get('q') or '').strip().lower()

    query = Purchase.query
    if tipo_compra in TIPOS_COMPRA_VALIDOS:
        query = query.filter(Purchase.tipo_compra == tipo_compra)
    if estado_pago in ('pendiente', 'parcial', 'pagado'):
        query = query.filter(Purchase.estado_pago == estado_pago)
    elif estado_pago == 'abiertas':
        query = query.filter(Purchase.estado_pago.in_(('pendiente', 'parcial')))
    if estado_recepcion in ESTADOS_RECEPCION:
        query = query.filter(Purchase.estado_recepcion == estado_recepcion)
    if moneda in ('USD', 'NIO'):
        query = query.filter(Purchase.moneda == moneda)

    if mes and filtro_fecha != 'todos':
        if filtro_fecha == 'pago':
            paid_ids = [
                r[0] for r in db.session.query(PurchasePayment.purchase_id)
                .filter(PurchasePayment.fecha_pago.like(f'{mes}%'))
                .distinct().all()
            ]
            if paid_ids:
                query = query.filter(Purchase.id.in_(paid_ids))
            else:
                return jsonify([])
        else:
            query = query.filter(Purchase.fecha_compra.like(f'{mes}%'))

    purchases = query.order_by(Purchase.fecha_compra.desc(), Purchase.id.desc()).all()
    results = [p.to_dict(include_pagos=True) for p in purchases]

    if estado_pago == 'vencidas':
        results = [r for r in results if r['vencida']]

    if q:
        results = [
            r for r in results
            if q in f"{r['codigo']} {r['proveedor']} {r['concepto']} {r['referencia']} {r['notas']}".lower()
        ]

    return jsonify(results)


@purchases_bp.route('/resumen', methods=['GET'])
@admin_required
def purchases_summary():
    mes = (request.args.get('mes') or '').strip() or month_ni()
    tc_ref = get_reference_exchange_rate(mes)

    all_purchases = Purchase.query.order_by(Purchase.fecha_compra.desc(), Purchase.id.desc()).all()
    all_payments = PurchasePayment.query.order_by(PurchasePayment.fecha_pago.desc(), PurchasePayment.id.desc()).all()

    comprado_mes_c = 0.0
    comprado_mes_usd = 0.0
    cantidad_compras_mes = 0
    comprado_mercaderia_mes_usd = 0.0
    comprado_equipo_mes_usd = 0.0
    comprado_operativo_mes_usd = 0.0

    pendiente_total_c = 0.0
    pendiente_total_usd = 0.0
    cantidad_pendientes = 0
    vencidas_count = 0
    vencidas_usd = 0.0

    en_transito_count = 0
    en_transito_c = 0.0
    en_transito_usd = 0.0
    pendientes_detalle = []

    for p in all_purchases:
        pd = p.to_dict(include_pagos=True)
        if (p.fecha_compra or '').startswith(mes):
            comprado_mes_c += pd['monto_c']
            comprado_mes_usd += pd['monto_usd']
            cantidad_compras_mes += 1
            if pd['tipo_compra'] == 'MERCADERIA':
                comprado_mercaderia_mes_usd += pd['monto_usd']
            elif pd['tipo_compra'] == 'EQUIPO':
                comprado_equipo_mes_usd += pd['monto_usd']
            elif pd['tipo_compra'] == 'OPERATIVO':
                comprado_operativo_mes_usd += pd['monto_usd']

        if pd['estado_pago'] in ('pendiente', 'parcial') and pd['saldo_pendiente_usd'] > 0:
            pendiente_total_c += pd['saldo_pendiente_c']
            pendiente_total_usd += pd['saldo_pendiente_usd']
            cantidad_pendientes += 1
            pendientes_detalle.append(pd)
            if pd['vencida']:
                vencidas_count += 1
                vencidas_usd += pd['saldo_pendiente_usd']

        if pd['tipo_compra'] == 'MERCADERIA' and pd['estado_recepcion'] == 'en_transito':
            en_transito_count += 1
            en_transito_c += pd['monto_c']
            en_transito_usd += pd['monto_usd']

    pagado_mes_c = 0.0
    pagado_mes_usd = 0.0
    pagos_mes_detalle = []
    for pay in all_payments:
        if (pay.fecha_pago or '').startswith(mes):
            d = pay.to_dict()
            pagado_mes_c += d['monto_c']
            pagado_mes_usd += d['monto_usd']
            pagos_mes_detalle.append(d)

    # Ordenar pendientes: vencidas primero, luego por fecha de vencimiento más próxima
    pendientes_detalle.sort(key=lambda x: (
        0 if x['vencida'] else 1,
        x['fecha_vencimiento'] or '9999-12-31',
        x['fecha_compra'] or ''
    ))

    return jsonify({
        'mes': mes,
        'tipo_cambio_ref': tc_ref,
        'comprado_mes_c': round(comprado_mes_c, 2),
        'comprado_mes_usd': round(comprado_mes_usd, 2),
        'cantidad_compras_mes': cantidad_compras_mes,
        'comprado_mercaderia_mes_usd': round(comprado_mercaderia_mes_usd, 2),
        'comprado_equipo_mes_usd': round(comprado_equipo_mes_usd, 2),
        'comprado_operativo_mes_usd': round(comprado_operativo_mes_usd, 2),
        'pagado_mes_c': round(pagado_mes_c, 2),
        'pagado_mes_usd': round(pagado_mes_usd, 2),
        'cantidad_pagos_mes': len(pagos_mes_detalle),
        'pagos_mes_detalle': pagos_mes_detalle,
        'pendiente_total_c': round(pendiente_total_c, 2),
        'pendiente_total_usd': round(pendiente_total_usd, 2),
        'cantidad_pendientes': cantidad_pendientes,
        'pendientes_detalle': pendientes_detalle,
        'vencidas_count': vencidas_count,
        'vencidas_usd': round(vencidas_usd, 2),
        'en_transito_count': en_transito_count,
        'en_transito_c': round(en_transito_c, 2),
        'en_transito_usd': round(en_transito_usd, 2),
    })


@purchases_bp.route('/<int:id>', methods=['GET'])
@admin_required
def get_purchase(id):
    p = db.session.get(Purchase, id)
    if not p:
        return jsonify({'error': 'Compra no encontrada.'}), 404
    return jsonify(p.to_dict(include_pagos=True))


@purchases_bp.route('/', methods=['POST'])
@admin_required
def create_purchase():
    data = request.get_json(silent=True) or {}
    proveedor = (data.get('proveedor') or '').strip()[:140]
    concepto = (data.get('concepto') or '').strip()[:240]
    if not proveedor or not concepto:
        return jsonify({'error': 'Indica el proveedor y el concepto o descripción de la compra.'}), 400

    tipo_compra = (data.get('tipo_compra') or 'MERCADERIA').strip().upper()
    if tipo_compra not in TIPOS_COMPRA_VALIDOS:
        tipo_compra = 'MERCADERIA'

    categoria_gasto = None
    if tipo_compra == 'OPERATIVO':
        cat = (data.get('categoria_gasto') or 'IMPORTACION').strip().upper()
        categoria_gasto = cat if cat in CATEGORIAS_VALIDAS else 'OTRO'

    moneda = (data.get('moneda') or 'USD').strip().upper()
    if moneda not in ('USD', 'NIO'):
        moneda = 'USD'

    fecha_compra = (data.get('fecha_compra') or now_ni().strftime('%Y-%m-%d')).strip()[:10]
    tc = _safe_float(data.get('tipo_cambio'), get_reference_exchange_rate(fecha_compra[:7]))
    if tc <= 0:
        return jsonify({'error': 'El tipo de cambio debe ser mayor a cero.'}), 400

    monto_original = _safe_float(data.get('monto_original') if data.get('monto_original') not in (None, '') else data.get('monto'), 0.0)
    if monto_original <= 0:
        return jsonify({'error': 'El monto total de la compra debe ser mayor a cero.'}), 400

    fecha_vencimiento = (data.get('fecha_vencimiento') or '').strip()[:10] or None

    if tipo_compra == 'MERCADERIA':
        estado_recepcion = (data.get('estado_recepcion') or 'en_transito').strip().lower()
        if estado_recepcion not in ('en_transito', 'recibido'):
            estado_recepcion = 'en_transito'
        fecha_recepcion = ((data.get('fecha_recepcion') or '').strip()[:10] or fecha_compra) if estado_recepcion == 'recibido' else None
    else:
        estado_recepcion = 'recibido'
        fecha_recepcion = fecha_compra

    metodo_previsto = (data.get('metodo_pago_previsto') or data.get('metodo_pago') or 'tarjeta_credito').strip().lower()
    if metodo_previsto not in METODOS_PAGO_COMPRA:
        metodo_previsto = 'otro'

    user = get_current_user_obj()
    purchase = Purchase(
        codigo=_next_purchase_code(),
        tipo_compra=tipo_compra,
        categoria_gasto=categoria_gasto,
        proveedor=proveedor,
        concepto=concepto,
        referencia=(data.get('referencia') or '').strip()[:100] or None,
        moneda=moneda,
        monto_original=round(monto_original, 2),
        tipo_cambio=round(tc, 4),
        fecha_compra=fecha_compra,
        fecha_vencimiento=fecha_vencimiento,
        estado_recepcion=estado_recepcion,
        fecha_recepcion=fecha_recepcion,
        metodo_pago_previsto=metodo_previsto,
        notas=(data.get('notas') or '').strip() or None,
        user_id=user.id if user else None,
    )
    purchase.sync_amounts()
    db.session.add(purchase)
    db.session.flush()

    # Manejo del pago inicial (contado / pagada / pago parcial / pendiente)
    modo_pago = (data.get('modo_pago_inicial') or data.get('estado_pago') or 'pendiente').strip().lower()
    if modo_pago == 'pagado':
        f_pago = (data.get('fecha_pago') or fecha_compra).strip()[:10]
        pay = PurchasePayment(
            purchase_id=purchase.id,
            fecha_pago=f_pago,
            moneda=purchase.moneda,
            monto_original=purchase.monto_original,
            tipo_cambio=purchase.tipo_cambio,
            metodo_pago=metodo_previsto,
            cuenta_origen=(data.get('cuenta_origen') or '').strip()[:60] or None,
            referencia=(data.get('referencia_pago') or data.get('referencia') or '').strip()[:100] or None,
            notas=(data.get('notas_pago') or 'Pago total de compra').strip() or None,
            user_id=user.id if user else None,
        )
        pay.sync_amounts()
        db.session.add(pay)
        db.session.flush()
    elif modo_pago == 'parcial':
        abono_amt = _safe_float(data.get('monto_pago_inicial'), 0.0)
        if abono_amt <= 0:
            db.session.rollback()
            return jsonify({'error': 'Indica el monto del abono inicial mayor a cero.'}), 400
        abono_mon = (data.get('moneda_pago') or purchase.moneda).strip().upper()
        if abono_mon not in ('USD', 'NIO'):
            abono_mon = purchase.moneda
        abono_tc = _safe_float(data.get('tipo_cambio_pago'), purchase.tipo_cambio)
        if abono_tc <= 0:
            abono_tc = purchase.tipo_cambio
        f_pago = (data.get('fecha_pago') or fecha_compra).strip()[:10]
        pay = PurchasePayment(
            purchase_id=purchase.id,
            fecha_pago=f_pago,
            moneda=abono_mon,
            monto_original=round(abono_amt, 2),
            tipo_cambio=round(abono_tc, 4),
            metodo_pago=metodo_previsto,
            cuenta_origen=(data.get('cuenta_origen') or '').strip()[:60] or None,
            referencia=(data.get('referencia_pago') or '').strip()[:100] or None,
            notas=(data.get('notas_pago') or 'Abono inicial').strip() or None,
            user_id=user.id if user else None,
        )
        pay.sync_amounts()
        db.session.add(pay)
        db.session.flush()

    db.session.refresh(purchase)
    purchase.recalc_payment_status()
    db.session.commit()
    return jsonify(purchase.to_dict(include_pagos=True)), 201


@purchases_bp.route('/<int:id>', methods=['PUT'])
@admin_required
def update_purchase(id):
    purchase = db.session.get(Purchase, id)
    if not purchase:
        return jsonify({'error': 'Compra no encontrada.'}), 404

    data = request.get_json(silent=True) or {}
    if 'proveedor' in data and (data['proveedor'] or '').strip():
        purchase.proveedor = data['proveedor'].strip()[:140]
    if 'concepto' in data and (data['concepto'] or '').strip():
        purchase.concepto = data['concepto'].strip()[:240]
    if 'referencia' in data:
        purchase.referencia = (data.get('referencia') or '').strip()[:100] or None
    if 'tipo_compra' in data:
        tc_tipo = (data.get('tipo_compra') or 'MERCADERIA').strip().upper()
        if tc_tipo in TIPOS_COMPRA_VALIDOS:
            purchase.tipo_compra = tc_tipo
    if purchase.tipo_compra == 'OPERATIVO':
        if 'categoria_gasto' in data:
            cat = (data.get('categoria_gasto') or 'OTRO').strip().upper()
            purchase.categoria_gasto = cat if cat in CATEGORIAS_VALIDAS else 'OTRO'
        elif not purchase.categoria_gasto:
            purchase.categoria_gasto = 'OTRO'
    else:
        purchase.categoria_gasto = None

    if 'fecha_compra' in data and (data['fecha_compra'] or '').strip():
        purchase.fecha_compra = data['fecha_compra'].strip()[:10]
    if 'fecha_vencimiento' in data:
        purchase.fecha_vencimiento = (data.get('fecha_vencimiento') or '').strip()[:10] or None

    if 'moneda' in data:
        m = (data.get('moneda') or purchase.moneda).strip().upper()
        if m in ('USD', 'NIO'):
            purchase.moneda = m
    if 'tipo_cambio' in data and data['tipo_cambio'] not in (None, ''):
        tc = _safe_float(data['tipo_cambio'], purchase.tipo_cambio)
        if tc <= 0:
            return jsonify({'error': 'El tipo de cambio debe ser mayor a cero.'}), 400
        purchase.tipo_cambio = round(tc, 4)
    if 'monto_original' in data or 'monto' in data:
        raw_m = data.get('monto_original') if data.get('monto_original') not in (None, '') else data.get('monto')
        amt = _safe_float(raw_m, 0.0)
        if amt <= 0:
            return jsonify({'error': 'El monto total de la compra debe ser mayor a cero.'}), 400
        purchase.monto_original = round(amt, 2)

    if 'metodo_pago_previsto' in data:
        mp = (data.get('metodo_pago_previsto') or 'otro').strip().lower()
        if mp in METODOS_PAGO_COMPRA:
            purchase.metodo_pago_previsto = mp

    if purchase.tipo_compra == 'MERCADERIA':
        if 'estado_recepcion' in data:
            er = (data.get('estado_recepcion') or 'en_transito').strip().lower()
            if er in ('en_transito', 'recibido'):
                purchase.estado_recepcion = er
                if er == 'recibido':
                    purchase.fecha_recepcion = (data.get('fecha_recepcion') or purchase.fecha_recepcion or now_ni().strftime('%Y-%m-%d')).strip()[:10]
                else:
                    purchase.fecha_recepcion = None
        elif 'fecha_recepcion' in data and purchase.estado_recepcion == 'recibido':
            purchase.fecha_recepcion = (data.get('fecha_recepcion') or '').strip()[:10] or purchase.fecha_recepcion
    else:
        purchase.estado_recepcion = 'recibido'
        purchase.fecha_recepcion = purchase.fecha_compra

    if 'notas' in data:
        purchase.notas = (data.get('notas') or '').strip() or None

    purchase.sync_amounts()

    # Sincronización inteligente si la compra tiene 0 o 1 pago y el usuario editó fecha_pago/estado desde el formulario
    modo_pago = (data.get('modo_pago_inicial') or '').strip().lower()
    user = get_current_user_obj()
    if modo_pago == 'pagado':
        f_pago = (data.get('fecha_pago') or purchase.fecha_compra).strip()[:10]
        if len(purchase.pagos) == 0:
            pay = PurchasePayment(
                purchase_id=purchase.id,
                fecha_pago=f_pago,
                moneda=purchase.moneda,
                monto_original=purchase.monto_original,
                tipo_cambio=purchase.tipo_cambio,
                metodo_pago=purchase.metodo_pago_previsto,
                cuenta_origen=(data.get('cuenta_origen') or '').strip()[:60] or None,
                referencia=(data.get('referencia_pago') or '').strip()[:100] or None,
                notas='Pago total de compra',
                user_id=user.id if user else None,
            )
            pay.sync_amounts()
            db.session.add(pay)
            db.session.flush()
        elif len(purchase.pagos) == 1:
            p0 = purchase.pagos[0]
            p0.fecha_pago = f_pago
            p0.moneda = purchase.moneda
            p0.monto_original = purchase.monto_original
            p0.tipo_cambio = purchase.tipo_cambio
            if data.get('cuenta_origen') is not None:
                p0.cuenta_origen = (data.get('cuenta_origen') or '').strip()[:60] or None
            if data.get('metodo_pago_previsto'):
                p0.metodo_pago = purchase.metodo_pago_previsto
            p0.sync_amounts()
            db.session.flush()
    elif modo_pago == 'pendiente' and len(purchase.pagos) == 1 and data.get('limpiar_pago_unico'):
        db.session.delete(purchase.pagos[0])
        db.session.flush()

    db.session.refresh(purchase)
    purchase.recalc_payment_status()
    db.session.commit()
    return jsonify(purchase.to_dict(include_pagos=True))


@purchases_bp.route('/<int:id>/pagos', methods=['POST'])
@admin_required
def add_purchase_payment(id):
    """Registra un pago total o abono parcial con su fecha exacta de desembolso (Flujo de Caja)."""
    purchase = db.session.get(Purchase, id)
    if not purchase:
        return jsonify({'error': 'Compra no encontrada.'}), 404

    data = request.get_json(silent=True) or {}
    fecha_pago = (data.get('fecha_pago') or now_ni().strftime('%Y-%m-%d')).strip()[:10]
    moneda = (data.get('moneda') or purchase.moneda or 'USD').strip().upper()
    if moneda not in ('USD', 'NIO'):
        moneda = 'USD'

    tc = _safe_float(data.get('tipo_cambio'), purchase.tipo_cambio or get_reference_exchange_rate(fecha_pago[:7]))
    if tc <= 0:
        return jsonify({'error': 'El tipo de cambio debe ser mayor a cero.'}), 400

    raw_amt = data.get('monto_original') if data.get('monto_original') not in (None, '') else data.get('monto')
    amt = _safe_float(raw_amt, 0.0)
    if amt <= 0:
        return jsonify({'error': 'El monto del pago debe ser mayor a cero.'}), 400

    metodo_pago = (data.get('metodo_pago') or 'transferencia').strip().lower()
    if metodo_pago not in METODOS_PAGO_COMPRA:
        metodo_pago = 'transferencia'

    user = get_current_user_obj()
    pay = PurchasePayment(
        purchase_id=purchase.id,
        fecha_pago=fecha_pago,
        moneda=moneda,
        monto_original=round(amt, 2),
        tipo_cambio=round(tc, 4),
        metodo_pago=metodo_pago,
        cuenta_origen=(data.get('cuenta_origen') or '').strip()[:60] or None,
        referencia=(data.get('referencia') or '').strip()[:100] or None,
        notas=(data.get('notas') or '').strip() or None,
        user_id=user.id if user else None,
    )
    pay.sync_amounts()

    # Prevenir sobrepago exagerado (tolerancia por redondeo de TC hasta 2%)
    purchase.recalc_payment_status()
    if purchase.moneda == 'USD' and purchase.saldo_pendiente_usd > 0:
        if pay.monto_usd > purchase.saldo_pendiente_usd * 1.05 + 1.0:
            return jsonify({
                'error': f'El monto excede el saldo pendiente (${purchase.saldo_pendiente_usd:.2f}). Ajusta el monto o edita el total de la compra.'
            }), 400
    elif purchase.moneda == 'NIO' and purchase.saldo_pendiente_c > 0:
        if pay.monto_c > purchase.saldo_pendiente_c * 1.05 + 10.0:
            return jsonify({
                'error': f'El monto excede el saldo pendiente (C$ {purchase.saldo_pendiente_c:.2f}). Ajusta el monto o edita el total de la compra.'
            }), 400

    db.session.add(pay)
    db.session.flush()
    db.session.refresh(purchase)
    purchase.recalc_payment_status()
    db.session.commit()

    return jsonify({
        'mensaje': 'Pago registrado correctamente.' if purchase.estado_pago == 'pagado' else 'Abono registrado correctamente.',
        'pago': pay.to_dict(),
        'compra': purchase.to_dict(include_pagos=True),
    }), 201


@purchases_bp.route('/<int:id>/pagos/<int:payment_id>', methods=['DELETE'])
@admin_required
def delete_purchase_payment(id, payment_id):
    purchase = db.session.get(Purchase, id)
    if not purchase:
        return jsonify({'error': 'Compra no encontrada.'}), 404
    pay = PurchasePayment.query.filter_by(id=payment_id, purchase_id=purchase.id).first()
    if not pay:
        return jsonify({'error': 'Registro de pago no encontrado.'}), 404

    db.session.delete(pay)
    db.session.flush()
    db.session.refresh(purchase)
    purchase.recalc_payment_status()
    db.session.commit()
    return jsonify({
        'mensaje': 'Pago eliminado y saldo recalculado.',
        'compra': purchase.to_dict(include_pagos=True),
    })


@purchases_bp.route('/<int:id>/recepcion', methods=['PUT'])
@admin_required
def update_purchase_reception(id):
    purchase = db.session.get(Purchase, id)
    if not purchase:
        return jsonify({'error': 'Compra no encontrada.'}), 404
    data = request.get_json(silent=True) or {}
    nuevo = (data.get('estado_recepcion') or 'recibido').strip().lower()
    if nuevo not in ('en_transito', 'recibido'):
        return jsonify({'error': 'Estado de recepción inválido.'}), 400
    purchase.estado_recepcion = nuevo
    if nuevo == 'recibido':
        purchase.fecha_recepcion = (data.get('fecha_recepcion') or now_ni().strftime('%Y-%m-%d')).strip()[:10]
    else:
        purchase.fecha_recepcion = None
    db.session.commit()
    return jsonify({
        'mensaje': 'Mercadería marcada como recibida.' if nuevo == 'recibido' else 'Mercadería marcada en tránsito.',
        'compra': purchase.to_dict(include_pagos=True),
    })


@purchases_bp.route('/<int:id>', methods=['DELETE'])
@admin_required
def delete_purchase(id):
    purchase = db.session.get(Purchase, id)
    if not purchase:
        return jsonify({'error': 'Compra no encontrada.'}), 404
    db.session.delete(purchase)
    db.session.commit()
    return jsonify({'mensaje': 'Compra eliminada correctamente.'})
