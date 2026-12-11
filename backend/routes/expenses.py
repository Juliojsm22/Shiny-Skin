from flask import Blueprint, jsonify, request
from models import db, Expense, MonthlyClosing
from routes.utils import get_current_user_obj, admin_required, now_ni, month_ni

expenses_bp = Blueprint('expenses', __name__)

CATEGORIAS_VALIDAS = ['IMPORTACION', 'ENVIO', 'EMPAQUE', 'PUBLICIDAD', 'ALQUILER', 'SERVICIOS', 'OTRO']
METODOS_PAGO_VALIDOS = ['efectivo', 'transferencia', 'tarjeta_debito', 'tarjeta_credito', 'otro']


def get_reference_exchange_rate(mes: str = None) -> float:
    """Obtiene el tipo de cambio de referencia del cierre del mes (o el último guardado; por defecto 37.0)."""
    if mes:
        row = MonthlyClosing.query.filter_by(mes=mes[:7]).first()
        if row and row.tipo_cambio and float(row.tipo_cambio) > 0:
            return round(float(row.tipo_cambio), 4)
    latest = MonthlyClosing.query.order_by(MonthlyClosing.mes.desc()).first()
    if latest and latest.tipo_cambio and float(latest.tipo_cambio) > 0:
        return round(float(latest.tipo_cambio), 4)
    return 37.0


def _compute_dual_amounts(raw_amount: float, moneda: str, tipo_cambio: float):
    mon = (moneda or 'NIO').strip().upper()
    if mon not in ('NIO', 'USD'):
        mon = 'NIO'
    tc = float(tipo_cambio or 37.0)
    if tc <= 0:
        tc = 37.0
    orig = round(float(raw_amount), 2)
    if mon == 'USD':
        monto_usd = orig
        monto_c = round(orig * tc, 2)
    else:
        monto_c = orig
        monto_usd = round(orig / tc, 2)
    return mon, orig, round(tc, 4), monto_c, monto_usd


@expenses_bp.route('/', methods=['GET'])
@admin_required
def get_expenses():
    """Lista gastos operativos filtrables por categoría, mes, moneda, estado de pago y base de fecha (gasto/pago)."""
    categoria = request.args.get('categoria', '').strip().upper()
    mes = request.args.get('mes', '').strip()  # YYYY-MM
    moneda = request.args.get('moneda', '').strip().upper()
    estado_pago = request.args.get('estado_pago', '').strip().lower()
    base_fecha = request.args.get('base_fecha', 'gasto').strip().lower()  # gasto | pago
    fecha_desde = request.args.get('fecha_desde', '').strip()
    fecha_hasta = request.args.get('fecha_hasta', '').strip()

    query = Expense.query
    if categoria:
        query = query.filter_by(categoria_gasto=categoria)
    if moneda in ('NIO', 'USD'):
        query = query.filter(Expense.moneda == moneda)
    if estado_pago in ('pagado', 'pendiente'):
        query = query.filter(Expense.estado_pago == estado_pago)

    if mes:
        if base_fecha == 'pago':
            query = query.filter(
                Expense.estado_pago == 'pagado',
                db.func.coalesce(Expense.fecha_pago, Expense.fecha).like(f'{mes}%')
            )
        else:
            query = query.filter(Expense.fecha.like(f'{mes}%'))

    if fecha_desde:
        query = query.filter(Expense.fecha >= fecha_desde)
    if fecha_hasta:
        query = query.filter(Expense.fecha <= fecha_hasta)

    gastos = query.order_by(Expense.fecha.desc(), Expense.id.desc()).all()
    return jsonify([g.to_dict() for g in gastos])


@expenses_bp.route('/resumen', methods=['GET'])
@admin_required
def resumen_gastos():
    hoy_mes = month_ni()
    mes = request.args.get('mes', hoy_mes).strip() or hoy_mes
    tc_ref = get_reference_exchange_rate(mes)

    all_expenses = Expense.query.all()

    total_hist_c = 0.0
    total_hist_usd = 0.0
    total_mes_c = 0.0
    total_mes_usd = 0.0
    total_pagado_mes_c = 0.0
    total_pagado_mes_usd = 0.0
    total_pend_mes_c = 0.0
    total_pend_mes_usd = 0.0
    total_pend_global_c = 0.0
    total_pend_global_usd = 0.0
    cantidad_mes = 0
    cantidad_pend_global = 0
    por_cat = {}

    for g in all_expenses:
        _, _, _, m_c, m_usd = g.effective_currency_values(tc_ref)
        est = (g.estado_pago or 'pagado').strip().lower()
        f_gasto = (g.fecha or '').strip()[:10]
        f_pago = ((g.fecha_pago or g.fecha) or '').strip()[:10] if est == 'pagado' else ''

        total_hist_c += m_c
        total_hist_usd += m_usd

        if est != 'pagado':
            total_pend_global_c += m_c
            total_pend_global_usd += m_usd
            cantidad_pend_global += 1

        if f_gasto.startswith(mes):
            total_mes_c += m_c
            total_mes_usd += m_usd
            cantidad_mes += 1
            cat = (g.categoria_gasto or 'OTRO').upper()
            bucket = por_cat.setdefault(cat, {'categoria': cat, 'monto': 0.0, 'monto_usd': 0.0, 'cantidad': 0})
            bucket['monto'] += m_c
            bucket['monto_usd'] += m_usd
            bucket['cantidad'] += 1
            if est != 'pagado':
                total_pend_mes_c += m_c
                total_pend_mes_usd += m_usd

        if est == 'pagado' and f_pago.startswith(mes):
            total_pagado_mes_c += m_c
            total_pagado_mes_usd += m_usd

    por_categoria = [
        {
            'categoria': v['categoria'],
            'monto': round(v['monto'], 2),
            'monto_usd': round(v['monto_usd'], 2),
            'cantidad': v['cantidad'],
        }
        for v in sorted(por_cat.values(), key=lambda x: x['monto'], reverse=True)
    ]

    return jsonify({
        'mes': mes,
        'tipo_cambio_ref': tc_ref,
        'cantidad_mes': cantidad_mes,
        'total_mes': round(total_mes_c, 2),
        'total_mes_usd': round(total_mes_usd, 2),
        'total_pagado_mes': round(total_pagado_mes_c, 2),
        'total_pagado_mes_usd': round(total_pagado_mes_usd, 2),
        'total_pendiente_mes': round(total_pend_mes_c, 2),
        'total_pendiente_mes_usd': round(total_pend_mes_usd, 2),
        'total_pendiente_global': round(total_pend_global_c, 2),
        'total_pendiente_global_usd': round(total_pend_global_usd, 2),
        'cantidad_pendiente_global': cantidad_pend_global,
        'total_historico': round(total_hist_c, 2),
        'total_historico_usd': round(total_hist_usd, 2),
        'por_categoria': por_categoria,
    })


@expenses_bp.route('/', methods=['POST'])
@admin_required
def create_expense():
    data = request.get_json() or {}
    concepto = (data.get('concepto') or '').strip()
    categoria = (data.get('categoria_gasto') or 'OTRO').strip().upper()
    if categoria not in CATEGORIAS_VALIDAS:
        categoria = 'OTRO'

    moneda_in = (data.get('moneda') or 'NIO').strip().upper()
    if moneda_in not in ('NIO', 'USD'):
        moneda_in = 'NIO'

    fecha = (data.get('fecha') or now_ni().strftime('%Y-%m-%d')).strip()[:10]
    raw_tc = data.get('tipo_cambio')
    try:
        tc_val = float(raw_tc) if raw_tc not in (None, '') else get_reference_exchange_rate(fecha[:7])
    except (TypeError, ValueError):
        return jsonify({'error': 'El tipo de cambio no es válido.'}), 400
    if tc_val <= 0:
        return jsonify({'error': 'El tipo de cambio debe ser mayor a cero.'}), 400

    raw_amount = data.get('monto_original') if data.get('monto_original') not in (None, '') else data.get('monto')
    try:
        amount_val = float(raw_amount or 0)
    except (TypeError, ValueError):
        return jsonify({'error': 'El monto del gasto no es válido.'}), 400

    if not concepto or amount_val <= 0:
        return jsonify({'error': 'Debe indicar un concepto y un monto mayor a cero.'}), 400

    mon, monto_orig, tc_clean, monto_c, monto_usd = _compute_dual_amounts(amount_val, moneda_in, tc_val)

    estado_pago = (data.get('estado_pago') or 'pagado').strip().lower()
    if estado_pago not in ('pagado', 'pendiente'):
        estado_pago = 'pagado'

    raw_fecha_pago = (data.get('fecha_pago') or '').strip()[:10]
    if estado_pago == 'pagado':
        fecha_pago = raw_fecha_pago or fecha
    else:
        fecha_pago = None

    metodo_pago = (data.get('metodo_pago') or 'efectivo').strip().lower()
    if metodo_pago not in METODOS_PAGO_VALIDOS:
        metodo_pago = 'efectivo'

    proveedor = (data.get('proveedor') or '').strip()[:120] or None
    user = get_current_user_obj()

    gasto = Expense(
        categoria_gasto=categoria,
        concepto=concepto,
        proveedor=proveedor,
        moneda=mon,
        monto_original=monto_orig,
        tipo_cambio=tc_clean,
        monto=monto_c,
        monto_usd=monto_usd,
        fecha=fecha,
        estado_pago=estado_pago,
        fecha_pago=fecha_pago,
        metodo_pago=metodo_pago,
        notas=(data.get('notas') or '').strip() or None,
        user_id=user.id if user else None
    )
    db.session.add(gasto)
    db.session.commit()
    return jsonify(gasto.to_dict()), 201


@expenses_bp.route('/<int:id>', methods=['PUT'])
@admin_required
def update_expense(id):
    gasto = db.session.get(Expense, id)
    if not gasto:
        return jsonify({'error': 'Registro de gasto no encontrado.'}), 404

    data = request.get_json() or {}
    if 'categoria_gasto' in data:
        cat = (data['categoria_gasto'] or 'OTRO').strip().upper()
        if cat in CATEGORIAS_VALIDAS:
            gasto.categoria_gasto = cat
    if 'concepto' in data and (data['concepto'] or '').strip():
        gasto.concepto = data['concepto'].strip()
    if 'proveedor' in data:
        gasto.proveedor = (data.get('proveedor') or '').strip()[:120] or None
    if 'fecha' in data and (data['fecha'] or '').strip():
        gasto.fecha = data['fecha'].strip()[:10]

    # Recalcular moneda/monto/tipo_cambio si cambia cualquiera de los tres
    cur_mon, cur_orig, cur_tc, _, _ = gasto.effective_currency_values()
    mon_in = (data.get('moneda') or cur_mon).strip().upper()
    if mon_in not in ('NIO', 'USD'):
        mon_in = cur_mon

    tc_in = cur_tc
    if 'tipo_cambio' in data and data['tipo_cambio'] not in (None, ''):
        try:
            tc_in = float(data['tipo_cambio'])
            if tc_in <= 0:
                return jsonify({'error': 'El tipo de cambio debe ser mayor a cero.'}), 400
        except (TypeError, ValueError):
            return jsonify({'error': 'El tipo de cambio no es válido.'}), 400

    amt_in = cur_orig
    if 'monto_original' in data and data['monto_original'] not in (None, ''):
        try:
            amt_in = float(data['monto_original'])
        except (TypeError, ValueError):
            return jsonify({'error': 'El monto del gasto no es válido.'}), 400
    elif 'monto' in data and data['monto'] not in (None, ''):
        try:
            amt_in = float(data['monto'])
        except (TypeError, ValueError):
            return jsonify({'error': 'El monto del gasto no es válido.'}), 400

    if amt_in <= 0:
        return jsonify({'error': 'El monto del gasto debe ser mayor a cero.'}), 400

    mon, monto_orig, tc_clean, monto_c, monto_usd = _compute_dual_amounts(amt_in, mon_in, tc_in)
    gasto.moneda = mon
    gasto.monto_original = monto_orig
    gasto.tipo_cambio = tc_clean
    gasto.monto = monto_c
    gasto.monto_usd = monto_usd

    if 'estado_pago' in data:
        est = (data.get('estado_pago') or 'pagado').strip().lower()
        if est in ('pagado', 'pendiente'):
            gasto.estado_pago = est

    if gasto.estado_pago == 'pagado':
        if 'fecha_pago' in data:
            fp = (data.get('fecha_pago') or '').strip()[:10]
            gasto.fecha_pago = fp or gasto.fecha
        elif not gasto.fecha_pago:
            gasto.fecha_pago = gasto.fecha
    else:
        gasto.fecha_pago = None

    if 'metodo_pago' in data:
        mp = (data.get('metodo_pago') or 'efectivo').strip().lower()
        if mp in METODOS_PAGO_VALIDOS:
            gasto.metodo_pago = mp

    if 'notas' in data:
        gasto.notas = (data['notas'] or '').strip() or None

    db.session.commit()
    return jsonify(gasto.to_dict())


@expenses_bp.route('/<int:id>/pagar', methods=['POST'])
@admin_required
def pay_expense(id):
    """Marca un gasto operativo pendiente como pagado registrando fecha real de pago (Flujo de Caja)."""
    gasto = db.session.get(Expense, id)
    if not gasto:
        return jsonify({'error': 'Registro de gasto no encontrado.'}), 404

    data = request.get_json(silent=True) or {}
    fecha_pago = (data.get('fecha_pago') or now_ni().strftime('%Y-%m-%d')).strip()[:10]
    metodo_pago = (data.get('metodo_pago') or gasto.metodo_pago or 'transferencia').strip().lower()
    if metodo_pago not in METODOS_PAGO_VALIDOS:
        metodo_pago = 'transferencia'

    gasto.estado_pago = 'pagado'
    gasto.fecha_pago = fecha_pago
    gasto.metodo_pago = metodo_pago
    extra_nota = (data.get('notas') or '').strip()
    if extra_nota:
        gasto.notas = f'{gasto.notas} · {extra_nota}' if gasto.notas else extra_nota

    db.session.commit()
    return jsonify({'mensaje': 'Gasto marcado como pagado.', 'gasto': gasto.to_dict()})


@expenses_bp.route('/<int:id>', methods=['DELETE'])
@admin_required
def delete_expense(id):
    gasto = db.session.get(Expense, id)
    if not gasto:
        return jsonify({'error': 'Registro de gasto no encontrado.'}), 404
    db.session.delete(gasto)
    db.session.commit()
    return jsonify({'mensaje': 'Gasto eliminado correctamente.'})
