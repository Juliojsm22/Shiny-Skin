"""
Motor PEPS (FIFO - Primero en Entrar, Primero en Salir) para SISCO – Shiny Skin.
Gestiona lotes de inventario con costo exacto en Córdobas (C$) y Dólares ($ USD),
consumo FIFO en ventas/mermas, traslados entre Tienda y Casa conservando costos,
restauración exacta por lote al anular facturas o cancelar pedidos, y valorización real.
"""

import json
from datetime import timedelta
from models import db, Product, InventoryLot, MonthlyClosing, ni_now

DEFAULT_EXCHANGE_RATE = 37.0


def get_default_exchange_rate() -> float:
    """Devuelve el tipo de cambio vigente (último cierre mensual guardado o 37.0)."""
    try:
        latest = MonthlyClosing.query.order_by(MonthlyClosing.mes.desc()).first()
        if latest and latest.tipo_cambio and float(latest.tipo_cambio) > 0:
            return round(float(latest.tipo_cambio), 4)
    except Exception:
        pass
    return DEFAULT_EXCHANGE_RATE


def normalize_currency(raw_moneda) -> str:
    m = str(raw_moneda or 'NIO').strip().upper()
    if m in ('USD', '$', 'US$', 'DOLAR', 'DOLARES', 'DÓLAR', 'DÓLARES'):
        return 'USD'
    return 'NIO'


def parse_lot_cost(
    raw_cost,
    moneda='NIO',
    tipo_cambio=None,
    modo_costo='unitario',
    cantidad=1,
    fallback_cost_c=0.0,
):
    """
    Convierte y valida el costo de entrada de una paquetería/lote en $ USD o C$ NIO.
    Soporta costo unitario o costo total del lote.
    Retorna (dict_costos, error_msg).
    """
    mon = normalize_currency(moneda)
    try:
        tc = float(tipo_cambio) if tipo_cambio not in (None, '') else get_default_exchange_rate()
    except (TypeError, ValueError):
        return None, 'El tipo de cambio debe ser un número válido.'
    if tc <= 0:
        return None, 'El tipo de cambio debe ser mayor a cero.'

    qty = max(1, int(cantidad or 1))
    modo = str(modo_costo or 'unitario').strip().lower()
    if modo not in ('unitario', 'total'):
        modo = 'unitario'

    if raw_cost in (None, ''):
        unit_c = max(0.0, float(fallback_cost_c or 0.0))
        unit_usd = round(unit_c / tc, 4) if tc > 0 else 0.0
        return {
            'moneda': 'NIO',
            'tipo_cambio': round(tc, 4),
            'costo_original': round(unit_c, 4),
            'costo_unitario_c': round(unit_c, 4),
            'costo_unitario_usd': unit_usd,
            'costo_total_c': round(unit_c * qty, 2),
            'costo_total_usd': round(unit_usd * qty, 2),
            'custom_cost_provided': False,
        }, None

    try:
        val = float(raw_cost)
    except (TypeError, ValueError):
        return None, 'El costo del lote debe ser un número válido.'
    if val < 0:
        return None, 'El costo del lote no puede ser negativo.'

    unit_orig = (val / qty) if modo == 'total' else val
    if mon == 'USD':
        unit_usd = round(unit_orig, 4)
        unit_c = round(unit_orig * tc, 4)
    else:
        unit_c = round(unit_orig, 4)
        unit_usd = round(unit_orig / tc, 4)

    return {
        'moneda': mon,
        'tipo_cambio': round(tc, 4),
        'costo_original': round(unit_orig, 4),
        'costo_unitario_c': unit_c,
        'costo_unitario_usd': unit_usd,
        'costo_total_c': round(unit_c * qty, 2),
        'costo_total_usd': round(unit_usd * qty, 2),
        'custom_cost_provided': True,
    }, None


def _resolve_canonical_tone(product: Product, tono: str = None):
    if not product or not tono:
        return None
    st = product.get_stock_tonos()
    if st:
        return product.resolve_tone_key(tono) or str(tono).strip()[:80]
    return None


def _get_variant_stock(product: Product, tkey: str = None) -> tuple[int, int]:
    """Devuelve (stock_fisico, stock_online) actual de un producto o de su tono."""
    if tkey:
        st = product.get_stock_tonos()
        entry = st.get(tkey)
        if entry:
            return max(0, int(entry.get('fisico') or 0)), max(0, int(entry.get('online') or 0))
        return 0, 0
    return max(0, int(product.stock_fisico or 0)), max(0, int(product.stock_online or 0))


def _query_active_lots(product_id: int, tkey: str = None) -> list[InventoryLot]:
    q = InventoryLot.query.filter(
        InventoryLot.product_id == product_id,
        InventoryLot.cantidad_disponible > 0,
    )
    if tkey is not None:
        q = q.filter(InventoryLot.tono == tkey)
    else:
        q = q.filter(InventoryLot.tono.is_(None))
    return q.order_by(InventoryLot.fecha_ingreso.asc(), InventoryLot.id.asc()).all()


def _has_any_lots(product_id: int, tkey: str = None) -> bool:
    q = InventoryLot.query.filter(InventoryLot.product_id == product_id)
    if tkey is not None:
        q = q.filter(InventoryLot.tono == tkey)
    else:
        q = q.filter(InventoryLot.tono.is_(None))
    return db.session.query(q.exists()).scalar()


def ensure_baseline_lot(
    product: Product,
    tono: str = None,
    current_fis: int = None,
    current_onl: int = None,
    tipo_cambio: float = None,
) -> InventoryLot | None:
    """
    Asegura que cualquier stock previo sin lote quede materializado como Lote Inicial
    al costo actual del producto (con fecha anterior a los lotes nuevos) para que PEPS
    siempre consuma primero las existencias anteriores antes que la nueva paquetería.
    """
    tkey = _resolve_canonical_tone(product, tono)
    if current_fis is None or current_onl is None:
        actual_fis, actual_onl = _get_variant_stock(product, tkey)
    else:
        actual_fis = max(0, int(current_fis))
        actual_onl = max(0, int(current_onl))

    active = _query_active_lots(product.id, tkey)
    lot_fis = sum(max(0, int(l.cantidad_fisico or 0)) for l in active)
    lot_onl = sum(max(0, int(l.cantidad_online or 0)) for l in active)

    missing_fis = max(0, actual_fis - lot_fis)
    missing_onl = max(0, actual_onl - lot_onl)

    if missing_fis + missing_onl > 0:
        tc = float(tipo_cambio or get_default_exchange_rate())
        if tc <= 0:
            tc = DEFAULT_EXCHANGE_RATE
        base_cost_c = round(float(product.precio_costo or 0.0), 4)
        base_cost_usd = round(base_cost_c / tc, 4)

        now_ts = ni_now()
        if active:
            earliest = min((l.fecha_ingreso for l in active if l.fecha_ingreso), default=now_ts)
            base_dt = earliest - timedelta(seconds=10)
        elif product.created_at and product.created_at < now_ts:
            base_dt = product.created_at
        else:
            base_dt = now_ts - timedelta(seconds=10)

        base_lot = InventoryLot(
            product_id=product.id,
            tono=tkey,
            cantidad_inicial=missing_fis + missing_onl,
            cantidad_disponible=missing_fis + missing_onl,
            cantidad_fisico=missing_fis,
            cantidad_online=missing_onl,
            moneda='NIO',
            costo_original=base_cost_c,
            tipo_cambio=tc,
            costo_unitario_c=base_cost_c,
            costo_unitario_usd=base_cost_usd,
            referencia='Inventario base existente',
            fecha_vencimiento=product.fecha_vencimiento or None,
            fecha_ingreso=base_dt,
            es_lote_inicial=True,
        )
        db.session.add(base_lot)
        db.session.flush()
        return base_lot

    # Si los lotes exceden el stock real (por edición manual), recortar exceso PEPS
    excess_fis = max(0, lot_fis - actual_fis)
    excess_onl = max(0, lot_onl - actual_onl)
    if excess_fis > 0:
        for l in active:
            if excess_fis <= 0:
                break
            take = min(excess_fis, max(0, int(l.cantidad_fisico or 0)))
            if take > 0:
                l.cantidad_fisico -= take
                l.sync_disponible()
                excess_fis -= take
    if excess_onl > 0:
        for l in active:
            if excess_onl <= 0:
                break
            take = min(excess_onl, max(0, int(l.cantidad_online or 0)))
            if take > 0:
                l.cantidad_online -= take
                l.sync_disponible()
                excess_onl -= take
    return None


def sync_product_cost_from_lots(product: Product) -> None:
    """
    Sincroniza product.precio_costo al costo promedio ponderado de todos los lotes
    activos restantes del producto (y actualiza porcentaje_ganancia).
    Esto mantiene el catálogo y márgenes siempre reflejando el inventario vivo.
    """
    active_all = InventoryLot.query.filter(
        InventoryLot.product_id == product.id,
        InventoryLot.cantidad_disponible > 0,
    ).all()
    if not active_all:
        return

    tot_qty = sum(max(0, int(l.cantidad_disponible or 0)) for l in active_all)
    if tot_qty <= 0:
        return

    tot_val = sum(max(0, int(l.cantidad_disponible or 0)) * float(l.costo_unitario_c or 0.0) for l in active_all)
    avg_cost = round(tot_val / tot_qty, 2)
    product.precio_costo = avg_cost
    if avg_cost > 0 and (product.precio_venta or 0) > 0:
        product.porcentaje_ganancia = round(((float(product.precio_venta) - avg_cost) / avg_cost) * 100.0, 2)

    # Actualizar fecha de vencimiento más próxima entre lotes activos con fecha
    exp_dates = sorted(str(l.fecha_vencimiento).strip() for l in active_all if l.fecha_vencimiento and str(l.fecha_vencimiento).strip())
    if exp_dates:
        product.fecha_vencimiento = exp_dates[0]


def register_lot_entry(
    product: Product,
    qty: int,
    ubicacion: str = 'fisico',
    tono: str = None,
    raw_cost=None,
    moneda: str = 'NIO',
    tipo_cambio=None,
    modo_costo: str = 'unitario',
    referencia: str = None,
    fecha_vencimiento: str = None,
    user_id: int = None,
    pre_fis: int = None,
    pre_onl: int = None,
):
    """
    Registra un nuevo lote PEPS al ingresar mercadería/paquetería.
    DEBE recibir pre_fis y pre_onl (existencias ANTES de sumar esta entrada)
    para preservar el costo del stock anterior en su propio Lote Base.
    """
    qty = max(0, int(qty or 0))
    if qty <= 0:
        return None, None, 'La cantidad debe ser mayor a cero.'

    cost_info, err = parse_lot_cost(
        raw_cost=raw_cost,
        moneda=moneda,
        tipo_cambio=tipo_cambio,
        modo_costo=modo_costo,
        cantidad=qty,
        fallback_cost_c=float(product.precio_costo or 0.0),
    )
    if err:
        return None, None, err

    tkey = _resolve_canonical_tone(product, tono)
    # 1. Materializar stock previo al costo viejo ANTES de crear el nuevo lote.
    # Si el producto maneja tonos y es su primera vez con lotes, respaldar TODOS los tonos con stock
    # para que actualizar product.precio_costo al promedio no altere el costo de otros tonos.
    st_map = product.get_stock_tonos()
    if st_map:
        for other_tone, info in st_map.items():
            o_fis = max(0, int(info.get('fisico') or 0))
            o_onl = max(0, int(info.get('online') or 0))
            if other_tone == tkey:
                ensure_baseline_lot(
                    product,
                    tono=other_tone,
                    current_fis=pre_fis if pre_fis is not None else o_fis,
                    current_onl=pre_onl if pre_onl is not None else o_onl,
                    tipo_cambio=cost_info['tipo_cambio'],
                )
            elif o_fis + o_onl > 0:
                ensure_baseline_lot(
                    product,
                    tono=other_tone,
                    current_fis=o_fis,
                    current_onl=o_onl,
                    tipo_cambio=cost_info['tipo_cambio'],
                )
    else:
        ensure_baseline_lot(
            product,
            tono=None,
            current_fis=pre_fis,
            current_onl=pre_onl,
            tipo_cambio=cost_info['tipo_cambio'],
        )

    ubi = (ubicacion or 'fisico').strip().lower()
    fis_add = 0 if ubi == 'online' else qty
    onl_add = qty if ubi == 'online' else 0
    exp_clean = (str(fecha_vencimiento).strip()[:20] if fecha_vencimiento else None) or None

    lot = InventoryLot(
        product_id=product.id,
        tono=tkey,
        cantidad_inicial=qty,
        cantidad_disponible=qty,
        cantidad_fisico=fis_add,
        cantidad_online=onl_add,
        moneda=cost_info['moneda'],
        costo_original=cost_info['costo_original'],
        tipo_cambio=cost_info['tipo_cambio'],
        costo_unitario_c=cost_info['costo_unitario_c'],
        costo_unitario_usd=cost_info['costo_unitario_usd'],
        referencia=(str(referencia or 'Entrada de paquetería').strip()[:120]),
        fecha_vencimiento=exp_clean,
        fecha_ingreso=ni_now(),
        es_lote_inicial=False,
        user_id=user_id,
    )
    db.session.add(lot)
    db.session.flush()
    sync_product_cost_from_lots(product)
    return lot, cost_info, None


def consume_fifo_lots(
    product: Product,
    qty: int,
    prefer_fisico: bool = True,
    tono: str = None,
    only_location: str = None,
) -> dict:
    """
    Consume unidades en estricto orden PEPS (lotes más antiguos primero)
    respetando ubicación (Tienda/Casa) y tono.
    Debe llamarse ANTES de product.deduct_stock() para ver el stock previo exacto.
    Devuelve costo unitario/total exacto congelado y desglose JSON de lotes consumidos.
    """
    qty = max(0, int(qty or 0))
    if qty <= 0:
        return {'costo_unitario_c': 0.0, 'costo_total_c': 0.0, 'breakdown': [], 'breakdown_json': None, 'lot_id': None}

    tkey = _resolve_canonical_tone(product, tono)
    fallback_c = round(float(product.precio_costo or 0.0), 4)

    # Si este producto/tono nunca ha tenido lotes en inventory_lots, congelar su costo actual sin crear filas innecesarias
    if not _has_any_lots(product.id, tkey):
        tot_c = round(fallback_c * qty, 2)
        return {
            'costo_unitario_c': round(fallback_c, 4),
            'costo_total_c': tot_c,
            'breakdown': [],
            'breakdown_json': None,
            'lot_id': None,
        }

    # Sincronizar cualquier stock sin respaldo de lote antes de consumir
    ensure_baseline_lot(product, tono=tkey)
    active = _query_active_lots(product.id, tkey)

    remaining = qty
    by_lot = {}  # lot_id -> {'lot': lot, 'fisico': int, 'online': int}

    if only_location in ('fisico', 'online'):
        passes = [only_location]
    else:
        passes = ['fisico', 'online'] if prefer_fisico else ['online', 'fisico']

    for loc in passes:
        if remaining <= 0:
            break
        for lot in active:
            if remaining <= 0:
                break
            avail = max(0, int(lot.cantidad_fisico if loc == 'fisico' else lot.cantidad_online))
            if avail <= 0:
                continue
            take = min(remaining, avail)
            if loc == 'fisico':
                lot.cantidad_fisico -= take
            else:
                lot.cantidad_online -= take
            lot.sync_disponible()
            remaining -= take
            rec = by_lot.setdefault(lot.id, {'lot': lot, 'fisico': 0, 'online': 0})
            rec[loc] += take

    breakdown = []
    total_cost_c = 0.0
    for lot_id, rec in by_lot.items():
        lot = rec['lot']
        taken = rec['fisico'] + rec['online']
        cu_c = round(float(lot.costo_unitario_c or 0.0), 4)
        total_cost_c += taken * cu_c
        breakdown.append({
            'lot_id': lot.id,
            'qty': taken,
            'fisico': rec['fisico'],
            'online': rec['online'],
            'costo_c': cu_c,
            'costo_usd': round(float(lot.costo_unitario_usd or 0.0), 4),
            'moneda': lot.moneda or 'NIO',
            'referencia': lot.referencia or '',
        })

    # Si por alguna inconsistencia previa faltaron unidades en lotes, completar al costo actual
    if remaining > 0:
        total_cost_c += remaining * fallback_c
        breakdown.append({
            'lot_id': None,
            'qty': remaining,
            'fisico': remaining if prefer_fisico else 0,
            'online': 0 if prefer_fisico else remaining,
            'costo_c': fallback_c,
            'costo_usd': round(fallback_c / get_default_exchange_rate(), 4),
            'moneda': 'NIO',
            'referencia': 'Costo de respaldo',
        })

    total_cost_c = round(total_cost_c, 2)
    unit_cost_c = round(total_cost_c / qty, 4)
    sync_product_cost_from_lots(product)

    first_lot_id = next((b['lot_id'] for b in breakdown if b.get('lot_id')), None)
    return {
        'costo_unitario_c': unit_cost_c,
        'costo_total_c': total_cost_c,
        'breakdown': breakdown,
        'breakdown_json': json.dumps(breakdown, ensure_ascii=False) if breakdown else None,
        'lot_id': first_lot_id,
    }


def restore_fifo_lots(
    product: Product,
    qty: int,
    to_fisico: bool = True,
    tono: str = None,
    breakdown_json: str = None,
    fallback_costo_c: float = None,
) -> None:
    """
    Devuelve unidades exactamente a los lotes originales consumidos al anular una factura
    o cancelar un pedido. Si es un ítem antiguo sin desglose y el producto ya maneja lotes,
    repone al lote más reciente compatible.
    """
    qty = max(0, int(qty or 0))
    if qty <= 0 or not product:
        return

    tkey = _resolve_canonical_tone(product, tono)
    restored_from_json = 0

    if breakdown_json:
        try:
            items = json.loads(breakdown_json)
        except Exception:
            items = []
        if isinstance(items, list):
            for entry in items:
                lot_id = entry.get('lot_id')
                q_e = max(0, int(entry.get('qty') or 0))
                if not lot_id or q_e <= 0:
                    continue
                lot = db.session.get(InventoryLot, int(lot_id))
                if not lot or lot.product_id != product.id:
                    continue
                f_e = max(0, int(entry.get('fisico') or 0))
                o_e = max(0, int(entry.get('online') or 0))
                if f_e + o_e != q_e:
                    f_e = q_e if to_fisico else 0
                    o_e = 0 if to_fisico else q_e
                lot.cantidad_fisico = max(0, int(lot.cantidad_fisico or 0)) + f_e
                lot.cantidad_online = max(0, int(lot.cantidad_online or 0)) + o_e
                lot.sync_disponible()
                restored_from_json += q_e

    rem = max(0, qty - restored_from_json)
    if rem > 0 and _has_any_lots(product.id, tkey):
        # Reponer al último lote existente del mismo producto/tono
        q = InventoryLot.query.filter(InventoryLot.product_id == product.id)
        if tkey is not None:
            q = q.filter(InventoryLot.tono == tkey)
        else:
            q = q.filter(InventoryLot.tono.is_(None))
        latest_lot = q.order_by(InventoryLot.fecha_ingreso.desc(), InventoryLot.id.desc()).first()
        if latest_lot:
            if to_fisico:
                latest_lot.cantidad_fisico = max(0, int(latest_lot.cantidad_fisico or 0)) + rem
            else:
                latest_lot.cantidad_online = max(0, int(latest_lot.cantidad_online or 0)) + rem
            latest_lot.sync_disponible()

    sync_product_cost_from_lots(product)


def transfer_fifo_lots(
    product: Product,
    qty: int,
    origen: str = 'online',
    tono: str = None,
    pre_fis: int = None,
    pre_onl: int = None,
) -> None:
    """
    Traslada unidades entre Tienda (fisico) y Casa (online) dentro de los lotes PEPS,
    preservando exactamente el costo unitario de cada lote movido.
    """
    qty = max(0, int(qty or 0))
    if qty <= 0 or not product:
        return

    tkey = _resolve_canonical_tone(product, tono)
    if not _has_any_lots(product.id, tkey):
        return

    ensure_baseline_lot(product, tono=tkey, current_fis=pre_fis, current_onl=pre_onl)
    active = _query_active_lots(product.id, tkey)
    remaining = qty
    from_online = (str(origen or 'online').strip().lower() == 'online')

    for lot in active:
        if remaining <= 0:
            break
        avail = max(0, int(lot.cantidad_online if from_online else lot.cantidad_fisico))
        if avail <= 0:
            continue
        move = min(remaining, avail)
        if from_online:
            lot.cantidad_online -= move
            lot.cantidad_fisico += move
        else:
            lot.cantidad_fisico -= move
            lot.cantidad_online += move
        lot.sync_disponible()
        remaining -= move


def get_lots_valuation_map() -> dict:
    """
    Devuelve mapa de valorización exacta desde lotes activos:
      (product_id, tono_or_none) -> {'fis_qty', 'onl_qty', 'fis_val_c', 'onl_val_c', 'lot_count'}
    Usado en Cierre Mensual (Hoja 5) y Resumen de Inventario.
    """
    active = InventoryLot.query.filter(InventoryLot.cantidad_disponible > 0).all()
    out = {}
    for l in active:
        key = (l.product_id, l.tono or None)
        rec = out.setdefault(key, {'fis_qty': 0, 'onl_qty': 0, 'fis_val_c': 0.0, 'onl_val_c': 0.0, 'lot_count': 0})
        fis = max(0, int(l.cantidad_fisico or 0))
        onl = max(0, int(l.cantidad_online or 0))
        cu = float(l.costo_unitario_c or 0.0)
        rec['fis_qty'] += fis
        rec['onl_qty'] += onl
        rec['fis_val_c'] += fis * cu
        rec['onl_val_c'] += onl * cu
        rec['lot_count'] += 1
    return out
