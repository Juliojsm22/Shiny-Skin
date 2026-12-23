"""
Módulo de Cierre de Mes y Exportación a Excel (.xlsx) para SISCO – Shiny Skin.
Replica fielmente la estructura contable de SHINY_SKIN_2026.xlsx:
  - Hoja 1: Reportes (Resumen por canal, Métodos de pago, Gastos, Utilidad Neta, Capital)
  - Hoja 2: Salidas (ONLINE + POS — detalle línea a línea con costo, utilidad y % utilidad)
  - Hoja 3: Gastos (Gastos operativos detallados + resumen por categoría)
  - Hoja 4: Entradas (Reposiciones / ingresos de inventario valorizados)
  - Hoja 5: INVENTARIO <MES> (Tabla lado a lado TIENDA (SHAP) y CASA valorizadas)
"""

import json
import re
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, Response
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity, get_jwt, decode_token

from models import (
    db,
    User,
    Product,
    Order,
    Invoice,
    Expense,
    Purchase,
    PurchasePayment,
    InventoryMovement,
    MonthlyClosing,
)
from routes.utils import admin_required, month_ni, now_ni_naive, _extract_uid
from fifo_service import get_lots_valuation_map
from combo_service import is_combo_product, get_combo_units_per_pack
from xlsx_builder import (
    XlsxWorkbook,
    col_letter,
    STYLE_BANNER,
    STYLE_SUBTITLE,
    STYLE_SECTION,
    STYLE_TH,
    STYLE_TH_ROSE,
    STYLE_TH_TEAL,
    STYLE_TEXT,
    STYLE_TEXT_ZEBRA,
    STYLE_INT,
    STYLE_INT_ZEBRA,
    STYLE_USD,
    STYLE_USD_ZEBRA,
    STYLE_NIO,
    STYLE_NIO_ZEBRA,
    STYLE_PCT,
    STYLE_PCT_ZEBRA,
    STYLE_CENTER,
    STYLE_CENTER_ZEBRA,
    STYLE_TOT_LABEL,
    STYLE_TOT_INT,
    STYLE_TOT_USD,
    STYLE_TOT_NIO,
    STYLE_TOT_PCT,
    STYLE_OK_USD,
    STYLE_OK_NIO,
    STYLE_BAD_USD,
    STYLE_BAD_NIO,
    STYLE_OK_LABEL,
    STYLE_BAD_LABEL,
    STYLE_META_LABEL,
    STYLE_CAPITAL_USD,
    STYLE_CAPITAL_NIO,
    STYLE_CAPITAL_LABEL,
    STYLE_SUBTOTAL_LABEL,
    STYLE_SUBTOTAL_USD,
    STYLE_SUBTOTAL_NIO,
)

closing_bp = Blueprint('closing', __name__)

ESTADOS_PEDIDO_VALIDOS = ('confirmado', 'en_camino', 'entregado')
MES_RE = re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')

MESES_ES = {
    1: 'ENERO', 2: 'FEBRERO', 3: 'MARZO', 4: 'ABRIL',
    5: 'MAYO', 6: 'JUNIO', 7: 'JULIO', 8: 'AGOSTO',
    9: 'SEPTIEMBRE', 10: 'OCTUBRE', 11: 'NOVIEMBRE', 12: 'DICIEMBRE',
}

DEFAULT_CAPITAL = {
    'efectivo_c': 0.0,
    'efectivo_usd': 0.0,
    'bac_c': 0.0,
    'bac_usd': 0.0,
    'lafise_c': 0.0,
    'lafise_usd': 0.0,
    'banpro_c': 0.0,
    'ficohsa_c': 0.0,
    'cxc_tienda_usd': 0.0,
    'cxc_motorizado_usd': 0.0,
    'paquetes_faltantes_usd': 0.0,
    'otros_activos_label': 'Otros activos / cuentas',
    'otros_activos_usd': 0.0,
    'prestamos_usd': 0.0,
}

CATEGORIA_GASTO_LABELS = {
    'ALQUILER': 'Alquiler Tienda / SHAP',
    'IMPORTACION': 'Importación & Aduana',
    'ENVIO': 'Logística & Envíos',
    'EMPAQUE': 'Empaque / Bolsas / Material',
    'PUBLICIDAD': 'Publicidad & Redes',
    'SERVICIOS': 'Servicios, Impuestos & POS',
    'OTRO': 'Otros Gastos Operativos',
}

TIPO_COMPRA_LABELS = {
    'MERCADERIA': 'Mercadería / Inventario',
    'EQUIPO': 'Equipo / Activo Fijo',
    'OPERATIVO': 'Compra Operativa / Insumos',
}


def _safe_float(val, default=0.0) -> float:
    try:
        if val is None or val == '':
            return float(default)
        return float(val)
    except (TypeError, ValueError):
        return float(default)


def _parse_mes(raw_mes: str):
    mes = (raw_mes or '').strip() or month_ni()
    if not MES_RE.match(mes):
        return None, None, None, None, None, None
    year = int(mes[:4])
    month = int(mes[5:7])
    start_dt = datetime(year, month, 1, 0, 0, 0)
    if month == 12:
        end_dt = datetime(year + 1, 1, 1, 0, 0, 0)
    else:
        end_dt = datetime(year, month + 1, 1, 0, 0, 0)
    if month == 1:
        prev_mes = f'{year - 1}-12'
    else:
        prev_mes = f'{year}-{month - 1:02d}'
    return mes, year, month, start_dt, end_dt, prev_mes


def _normalize_metodo(raw_metodo: str) -> tuple[str, bool]:
    """Devuelve (etiqueta_legible, es_pos_tarjeta)."""
    m = (raw_metodo or 'efectivo').strip().lower()
    if 'tarjeta' in m or 'pos' in m:
        return 'TARJETA / POS', True
    if 'transferencia' in m or 'bac' in m or 'lafise' in m or 'banpro' in m:
        return 'TRANSFERENCIA', False
    if 'efectivo_entrega' in m:
        return 'EFECTIVO ENTREGA', False
    if 'whatsapp' in m:
        return 'WHATSAPP / COORD.', False
    if 'efectivo' in m:
        return 'EFECTIVO', False
    return (raw_metodo or 'EFECTIVO').strip().upper(), False


def _format_via_order(canal: str) -> str:
    c = (canal or 'web').strip().lower()
    mapping = {
        'web': 'Web',
        'whatsapp': 'WhatsApp',
        'instagram': 'Instagram',
        'tienda_fisica': 'Tienda Física',
    }
    return mapping.get(c, c.title())


def _get_admin_from_header_or_query():
    """Valida JWT estrictamente de rol admin por header Authorization o query ?token=."""
    # 1. Header Authorization
    try:
        verify_jwt_in_request(optional=True)
        uid = _extract_uid(get_jwt_identity())
        if uid:
            claims = get_jwt() or {}
            user = db.session.get(User, uid)
            if not user or not user.activo:
                return None, 401
            if user.rol != 'admin':
                return None, 403
            if claims.get('pos_scope') == 'colectivo' and user.rol != 'admin':
                return None, 403
            return user, 200
    except Exception:
        pass

    # 2. Query ?token=
    raw_token = (request.args.get('token') or '').strip()
    if not raw_token:
        return None, 401
    try:
        decoded = decode_token(raw_token)
        uid = _extract_uid(decoded.get('sub'))
        if not uid:
            return None, 401
        user = db.session.get(User, uid)
        if not user or not user.activo:
            return None, 401
        if user.rol != 'admin':
            return None, 403
        return user, 200
    except Exception:
        return None, 401


def _build_inventory_rows(tipo_cambio: float) -> dict:
    """Genera filas de inventario valorizado Tienda (SHAP) vs Casa con costos reales de lotes PEPS (excluyendo combos virtuales)."""
    products = [
        p for p in (
            Product.query
            .filter_by(activo=True)
            .order_by(Product.sku.asc(), Product.nombre.asc())
            .all()
        )
        if not is_combo_product(p)
    ]
    lots_val = get_lots_valuation_map()
    items = []
    tot_uds_tienda = 0
    tot_uds_casa = 0
    tot_val_tienda_c = 0.0
    tot_val_casa_c = 0.0

    def _compute_loc_vals(pid, tono_key, fis, onl, fallback_c):
        lv = lots_val.get((pid, tono_key))
        if lv and (lv['fis_qty'] + lv['onl_qty']) > 0:
            val_t = round(lv['fis_val_c'] + max(0, fis - lv['fis_qty']) * fallback_c, 2)
            val_c = round(lv['onl_val_c'] + max(0, onl - lv['onl_qty']) * fallback_c, 2)
            eff_cost = round((val_t + val_c) / (fis + onl), 4) if (fis + onl) > 0 else fallback_c
            return val_t, val_c, eff_cost
        return round(fis * fallback_c, 2), round(onl * fallback_c, 2), fallback_c

    for p in products:
        fallback_c = round(float(p.precio_costo or 0.0), 4)
        sku = (p.sku or f'P{p.id:03d}').strip()
        st = p.get_stock_tonos()
        if st:
            for tono_name, entry in st.items():
                fis = max(0, int(entry.get('fisico') or 0))
                onl = max(0, int(entry.get('online') or 0))
                val_t_c, val_c_c, costo_c = _compute_loc_vals(p.id, tono_name, fis, onl, fallback_c)
                costo_usd = round(costo_c / tipo_cambio, 4) if tipo_cambio > 0 else 0.0
                val_t_usd = round(val_t_c / tipo_cambio, 2) if tipo_cambio > 0 else 0.0
                val_c_usd = round(val_c_c / tipo_cambio, 2) if tipo_cambio > 0 else 0.0
                tot_uds_tienda += fis
                tot_uds_casa += onl
                tot_val_tienda_c += val_t_c
                tot_val_casa_c += val_c_c
                items.append({
                    'product_id': p.id,
                    'codigo': sku,
                    'producto': f'{p.nombre} ({tono_name})',
                    'stock_tienda': fis,
                    'stock_casa': onl,
                    'stock_total': fis + onl,
                    'costo_c': round(costo_c, 2),
                    'costo_usd': round(costo_usd, 4),
                    'valor_tienda_c': val_t_c,
                    'valor_tienda_usd': val_t_usd,
                    'valor_casa_c': val_c_c,
                    'valor_casa_usd': val_c_usd,
                })
        else:
            fis = max(0, int(p.stock_fisico if p.stock_fisico is not None else (p.stock or 0)))
            onl = max(0, int(p.stock_online or 0))
            val_t_c, val_c_c, costo_c = _compute_loc_vals(p.id, None, fis, onl, fallback_c)
            costo_usd = round(costo_c / tipo_cambio, 4) if tipo_cambio > 0 else 0.0
            val_t_usd = round(val_t_c / tipo_cambio, 2) if tipo_cambio > 0 else 0.0
            val_c_usd = round(val_c_c / tipo_cambio, 2) if tipo_cambio > 0 else 0.0
            tot_uds_tienda += fis
            tot_uds_casa += onl
            tot_val_tienda_c += val_t_c
            tot_val_casa_c += val_c_c
            items.append({
                'product_id': p.id,
                'codigo': sku,
                'producto': p.nombre,
                'stock_tienda': fis,
                'stock_casa': onl,
                'stock_total': fis + onl,
                'costo_c': round(costo_c, 2),
                'costo_usd': round(costo_usd, 4),
                'valor_tienda_c': val_t_c,
                'valor_tienda_usd': val_t_usd,
                'valor_casa_c': val_c_c,
                'valor_casa_usd': val_c_usd,
            })

    tot_val_tienda_c = round(tot_val_tienda_c, 2)
    tot_val_casa_c = round(tot_val_casa_c, 2)
    tot_val_tienda_usd = round(tot_val_tienda_c / tipo_cambio, 2) if tipo_cambio > 0 else 0.0
    tot_val_casa_usd = round(tot_val_casa_c / tipo_cambio, 2) if tipo_cambio > 0 else 0.0

    return {
        'items': items,
        'total_skus': len(items),
        'unidades_tienda': tot_uds_tienda,
        'unidades_casa': tot_uds_casa,
        'unidades_total': tot_uds_tienda + tot_uds_casa,
        'valor_tienda_c': tot_val_tienda_c,
        'valor_tienda_usd': tot_val_tienda_usd,
        'valor_casa_c': tot_val_casa_c,
        'valor_casa_usd': tot_val_casa_usd,
        'valor_total_c': round(tot_val_tienda_c + tot_val_casa_c, 2),
        'valor_total_usd': round(tot_val_tienda_usd + tot_val_casa_usd, 2),
    }


def _compute_capital_summary(
    saved_cap: dict,
    inv_tienda_usd: float,
    inv_casa_usd: float,
    tipo_cambio: float,
    prev_capital_usd=None,
    mercaderia_transito_usd: float = 0.0,
    cxp_compras_usd: float = 0.0,
    cxp_gastos_usd: float = 0.0,
) -> dict:
    cap = dict(DEFAULT_CAPITAL)
    for k, default_v in DEFAULT_CAPITAL.items():
        if k in saved_cap:
            if k == 'otros_activos_label':
                cap[k] = str(saved_cap.get(k) or default_v).strip() or default_v
            else:
                cap[k] = round(_safe_float(saved_cap.get(k), 0.0), 2)

    tc = tipo_cambio if tipo_cambio > 0 else 37.0
    efectivo_c_usd = round(cap['efectivo_c'] / tc, 2)
    bac_c_usd = round(cap['bac_c'] / tc, 2)
    lafise_c_usd = round(cap['lafise_c'] / tc, 2)
    banpro_c_usd = round(cap['banpro_c'] / tc, 2)
    ficohsa_c_usd = round(cap['ficohsa_c'] / tc, 2)

    transito_usd = round(max(0.0, float(mercaderia_transito_usd or 0.0)), 2)
    cxp_cmp_usd = round(max(0.0, float(cxp_compras_usd or 0.0)), 2)
    cxp_gas_usd = round(max(0.0, float(cxp_gastos_usd or 0.0)), 2)
    prestamos_man_usd = round(max(0.0, cap['prestamos_usd']), 2)

    total_activos_usd = round(
        inv_casa_usd
        + inv_tienda_usd
        + transito_usd
        + efectivo_c_usd
        + cap['efectivo_usd']
        + bac_c_usd
        + cap['bac_usd']
        + lafise_c_usd
        + cap['lafise_usd']
        + banpro_c_usd
        + ficohsa_c_usd
        + cap['cxc_tienda_usd']
        + cap['cxc_motorizado_usd']
        + cap['paquetes_faltantes_usd']
        + cap['otros_activos_usd'],
        2,
    )
    total_pasivos_usd = round(cxp_cmp_usd + cxp_gas_usd + prestamos_man_usd, 2)
    total_capital_usd = round(total_activos_usd - total_pasivos_usd, 2)
    total_capital_c = round(total_capital_usd * tc, 2)

    variacion_usd = None
    if prev_capital_usd is not None:
        variacion_usd = round(total_capital_usd - float(prev_capital_usd), 2)

    return {
        'inputs': cap,
        'inventario_casa_usd': round(inv_casa_usd, 2),
        'inventario_casa_c': round(inv_casa_usd * tc, 2),
        'inventario_tienda_usd': round(inv_tienda_usd, 2),
        'inventario_tienda_c': round(inv_tienda_usd * tc, 2),
        'mercaderia_transito_usd': transito_usd,
        'mercaderia_transito_c': round(transito_usd * tc, 2),
        'efectivo_c_usd': efectivo_c_usd,
        'bac_c_usd': bac_c_usd,
        'lafise_c_usd': lafise_c_usd,
        'banpro_c_usd': banpro_c_usd,
        'ficohsa_c_usd': ficohsa_c_usd,
        'cxp_compras_usd': cxp_cmp_usd,
        'cxp_compras_c': round(cxp_cmp_usd * tc, 2),
        'cxp_gastos_usd': cxp_gas_usd,
        'cxp_gastos_c': round(cxp_gas_usd * tc, 2),
        'prestamos_manual_usd': prestamos_man_usd,
        'total_activos_usd': total_activos_usd,
        'total_pasivos_usd': total_pasivos_usd,
        'total_capital_usd': total_capital_usd,
        'total_capital_c': total_capital_c,
        'prev_capital_usd': round(float(prev_capital_usd), 2) if prev_capital_usd is not None else None,
        'variacion_usd': variacion_usd,
    }


def compute_monthly_closing(mes_raw: str = None, tipo_cambio_override=None, comision_pos_override=None, comision_shap_override=None) -> dict:
    parsed = _parse_mes(mes_raw)
    if parsed[0] is None:
        raise ValueError('El formato del mes debe ser YYYY-MM (ejemplo: 2026-11).')
    mes, year, month, start_dt, end_dt, prev_mes = parsed
    mes_nombre = MESES_ES.get(month, str(month))

    saved_row = MonthlyClosing.query.filter_by(mes=mes).first()
    prev_row = MonthlyClosing.query.filter_by(mes=prev_mes).first()
    prev_capital_usd = None
    if prev_row:
        prev_snap = prev_row.get_snapshot()
        if 'total_capital_usd' in prev_snap:
            prev_capital_usd = _safe_float(prev_snap.get('total_capital_usd'), None)

    tipo_cambio = _safe_float(
        tipo_cambio_override,
        saved_row.tipo_cambio if saved_row and saved_row.tipo_cambio else 37.0,
    )
    if tipo_cambio <= 0:
        tipo_cambio = 37.0

    comision_shap_pct = _safe_float(
        comision_shap_override,
        saved_row.comision_shap_pct if saved_row and saved_row.comision_shap_pct is not None else 2.0,
    )
    comision_shap_pct = max(0.0, min(25.0, comision_shap_pct))

    comision_pos_pct = _safe_float(
        comision_pos_override,
        saved_row.comision_pos_pct if saved_row and saved_row.comision_pos_pct is not None else 6.0,
    )
    comision_pos_pct = max(0.0, min(25.0, comision_pos_pct))

    # Mapa rápido de productos para costo y SKU
    prod_map = {p.id: p for p in Product.query.all()}

    # =========================================================================
    # 1. INGRESOS / VENTAS DEL MES (Pedidos válidos + Facturas POS directas)
    # =========================================================================
    orders = (
        Order.query
        .filter(
            Order.estado.in_(ESTADOS_PEDIDO_VALIDOS),
            Order.fecha >= start_dt,
            Order.fecha < end_dt,
        )
        .order_by(Order.fecha.asc(), Order.id.asc())
        .all()
    )

    direct_invoices = (
        Invoice.query
        .filter(
            Invoice.order_id.is_(None),
            Invoice.estado == 'pagada',
            Invoice.fecha >= start_dt,
            Invoice.fecha < end_dt,
        )
        .order_by(Invoice.fecha.asc(), Invoice.id.asc())
        .all()
    )

    ventas_rows = []
    envios_cobrados_c = 0.0
    descuentos_totales_c = 0.0
    comisiones_shap_c = 0.0
    comisiones_pos_c = 0.0
    metodos_agg = {}
    canales_agg = {
        'EN LINEA': {'canal': 'EN LINEA', 'cantidad': 0, 'operaciones': 0, 'total_venta_c': 0.0, 'costo_total_c': 0.0, 'utilidad_c': 0.0},
        'TIENDA (SHAP)': {'canal': 'TIENDA (SHAP)', 'cantidad': 0, 'operaciones': 0, 'total_venta_c': 0.0, 'costo_total_c': 0.0, 'utilidad_c': 0.0},
    }

    def _add_metodo(label: str, monto_c: float):
        if label not in metodos_agg:
            metodos_agg[label] = {'metodo': label, 'operaciones': 0, 'total_c': 0.0}
        metodos_agg[label]['operaciones'] += 1
        metodos_agg[label]['total_c'] += monto_c

    # 1A. Pedidos (Web / WhatsApp / Instagram / Tienda)
    for o in orders:
        canal_bucket = 'TIENDA (SHAP)' if (o.canal or '').lower() == 'tienda_fisica' else 'EN LINEA'
        metodo_lbl, is_pos_card = _normalize_metodo(o.metodo_pago)
        via_lbl = _format_via_order(o.canal)
        fecha_str = o.fecha.strftime('%Y-%m-%d') if o.fecha else f'{mes}-01'

        sub_bruto = float(o.subtotal or 0.0)
        desc_ord = float(o.descuento or 0.0) + float(o.descuento_puntos or 0.0)
        descuentos_totales_c += desc_ord
        envio_ord = float(o.costo_envio or 0.0)
        envios_cobrados_c += envio_ord

        items_sum = sum(float(it.subtotal or (float(it.precio_unitario or 0) * int(it.cantidad or 0))) for it in o.items)
        base_neta = max(0.0, (sub_bruto if sub_bruto > 0 else items_sum) - desc_ord)
        disc_factor = (base_neta / items_sum) if items_sum > 0 else 1.0

        canales_agg[canal_bucket]['operaciones'] += 1
        order_net_venta_c = 0.0

        for it in o.items:
            line_qty = max(1, int(it.cantidad or 1))
            prod = prod_map.get(it.product_id) if it.product_id else None
            units_per_pack = get_combo_units_per_pack(prod)
            qty = line_qty * units_per_pack
            sku = (prod.sku if prod and prod.sku else 'SIN-SKU')
            raw_line_c = float(it.subtotal or (float(it.precio_unitario or 0) * line_qty))
            net_line_before_pos_c = raw_line_c * disc_factor
            shap_fee_c = (net_line_before_pos_c * (comision_shap_pct / 100.0)) if (canal_bucket == 'TIENDA (SHAP)' and comision_shap_pct > 0) else 0.0
            pos_fee_c = (net_line_before_pos_c * (comision_pos_pct / 100.0)) if (is_pos_card and comision_pos_pct > 0) else 0.0
            total_fee_c = shap_fee_c + pos_fee_c
            net_line_c = max(0.0, net_line_before_pos_c - total_fee_c)
            comisiones_shap_c += shap_fee_c
            comisiones_pos_c += pos_fee_c

            if it.costo_total_c is not None:
                costo_tot_c = float(it.costo_total_c)
            elif it.costo_unitario_c is not None:
                costo_tot_c = float(it.costo_unitario_c) * line_qty
            else:
                costo_tot_c = (float(prod.precio_costo or 0.0) if prod else 0.0) * line_qty
            costo_unit_c = costo_tot_c / qty
            util_c = net_line_c - costo_tot_c
            pct_util = (util_c / costo_tot_c) if costo_tot_c > 0 else 0.0

            venta_unit_c = net_line_before_pos_c / qty
            venta_unit_usd = venta_unit_c / tipo_cambio
            total_venta_usd = net_line_c / tipo_cambio
            costo_tot_usd = costo_tot_c / tipo_cambio
            util_usd = total_venta_usd - costo_tot_usd

            order_net_venta_c += net_line_c
            canales_agg[canal_bucket]['cantidad'] += qty
            canales_agg[canal_bucket]['total_venta_c'] += net_line_c
            canales_agg[canal_bucket]['costo_total_c'] += costo_tot_c
            canales_agg[canal_bucket]['utilidad_c'] += util_c

            ventas_rows.append({
                'ref': o.numero_pedido or f'PED-{o.id}',
                'tipo_doc': 'pedido',
                'fecha': fecha_str,
                'codigo': sku,
                'producto': it.nombre_producto or (prod.nombre if prod else 'Producto'),
                'cantidad': qty,
                'cantidad_paquetes': line_qty,
                'unidades_por_combo': units_per_pack,
                'tienda': canal_bucket,
                'metodo': metodo_lbl,
                'venta_unit_c': round(venta_unit_c, 2),
                'venta_unit_usd': round(venta_unit_usd, 2),
                'comision_shap_c': round(shap_fee_c, 2),
                'comision_shap_usd': round(shap_fee_c / tipo_cambio, 2),
                'comision_pos_c': round(pos_fee_c, 2),
                'comision_pos_usd': round(pos_fee_c / tipo_cambio, 2),
                'comision_total_c': round(total_fee_c, 2),
                'comision_total_usd': round(total_fee_c / tipo_cambio, 2),
                'total_venta_c': round(net_line_c, 2),
                'total_venta_usd': round(total_venta_usd, 2),
                'costo_unit_c': round(costo_unit_c, 2),
                'costo_unit_usd': round(costo_unit_c / tipo_cambio, 4),
                'costo_total_c': round(costo_tot_c, 2),
                'costo_total_usd': round(costo_tot_usd, 2),
                'utilidad_c': round(util_c, 2),
                'utilidad_usd': round(util_usd, 2),
                'pct_utilidad': round(pct_util, 4),
                'cliente': o.nombre_cliente or 'Cliente Web',
                'telefono': o.telefono_cliente or '',
                'via': via_lbl,
            })

        _add_metodo(metodo_lbl, order_net_venta_c + envio_ord)

    # 1B. Facturas POS Directas (Colectivo + POS Admin sin order_id)
    for inv in direct_invoices:
        canal_inv = (inv.canal or 'colectivo').strip().lower()
        canal_bucket = 'EN LINEA' if canal_inv == 'online' else 'TIENDA (SHAP)'
        metodo_lbl, is_pos_card = _normalize_metodo(inv.metodo_pago)
        emisor_name = inv.emisor.nombre if inv.emisor else 'Caja'
        via_lbl = f'POS Colectivo ({emisor_name})' if canal_inv == 'colectivo' else f'POS ({emisor_name})'
        fecha_str = inv.fecha.strftime('%Y-%m-%d') if inv.fecha else f'{mes}-01'

        sub_bruto = float(inv.subtotal or 0.0)
        desc_inv = float(inv.descuento or 0.0) + float(inv.descuento_puntos or 0.0)
        descuentos_totales_c += desc_inv

        items_sum = sum(float(it.subtotal or (float(it.precio_unitario or 0) * int(it.cantidad or 0))) for it in inv.items)
        base_neta = max(0.0, (sub_bruto if sub_bruto > 0 else items_sum) - desc_inv)
        disc_factor = (base_neta / items_sum) if items_sum > 0 else 1.0

        canales_agg[canal_bucket]['operaciones'] += 1
        inv_net_venta_c = 0.0

        for it in inv.items:
            line_qty = max(1, int(it.cantidad or 1))
            prod = prod_map.get(it.product_id) if it.product_id else None
            units_per_pack = get_combo_units_per_pack(prod)
            qty = line_qty * units_per_pack
            sku = (prod.sku if prod and prod.sku else 'SIN-SKU')
            raw_line_c = float(it.subtotal or (float(it.precio_unitario or 0) * line_qty))
            net_line_before_pos_c = raw_line_c * disc_factor
            shap_fee_c = (net_line_before_pos_c * (comision_shap_pct / 100.0)) if (canal_bucket == 'TIENDA (SHAP)' and comision_shap_pct > 0) else 0.0
            pos_fee_c = (net_line_before_pos_c * (comision_pos_pct / 100.0)) if (is_pos_card and comision_pos_pct > 0) else 0.0
            total_fee_c = shap_fee_c + pos_fee_c
            net_line_c = max(0.0, net_line_before_pos_c - total_fee_c)
            comisiones_shap_c += shap_fee_c
            comisiones_pos_c += pos_fee_c

            if it.costo_total_c is not None:
                costo_tot_c = float(it.costo_total_c)
            elif it.costo_unitario_c is not None:
                costo_tot_c = float(it.costo_unitario_c) * line_qty
            else:
                costo_tot_c = (float(prod.precio_costo or 0.0) if prod else 0.0) * line_qty
            costo_unit_c = costo_tot_c / qty
            util_c = net_line_c - costo_tot_c
            pct_util = (util_c / costo_tot_c) if costo_tot_c > 0 else 0.0

            venta_unit_c = net_line_before_pos_c / qty
            venta_unit_usd = venta_unit_c / tipo_cambio
            total_venta_usd = net_line_c / tipo_cambio
            costo_tot_usd = costo_tot_c / tipo_cambio
            util_usd = total_venta_usd - costo_tot_usd

            inv_net_venta_c += net_line_c
            canales_agg[canal_bucket]['cantidad'] += qty
            canales_agg[canal_bucket]['total_venta_c'] += net_line_c
            canales_agg[canal_bucket]['costo_total_c'] += costo_tot_c
            canales_agg[canal_bucket]['utilidad_c'] += util_c

            ventas_rows.append({
                'ref': inv.numero_factura or f'FAC-{inv.id}',
                'tipo_doc': 'factura_pos',
                'fecha': fecha_str,
                'codigo': sku,
                'producto': it.nombre_producto or (prod.nombre if prod else 'Producto'),
                'cantidad': qty,
                'cantidad_paquetes': line_qty,
                'unidades_por_combo': units_per_pack,
                'tienda': canal_bucket,
                'metodo': metodo_lbl,
                'venta_unit_c': round(venta_unit_c, 2),
                'venta_unit_usd': round(venta_unit_usd, 2),
                'comision_shap_c': round(shap_fee_c, 2),
                'comision_shap_usd': round(shap_fee_c / tipo_cambio, 2),
                'comision_pos_c': round(pos_fee_c, 2),
                'comision_pos_usd': round(pos_fee_c / tipo_cambio, 2),
                'comision_total_c': round(total_fee_c, 2),
                'comision_total_usd': round(total_fee_c / tipo_cambio, 2),
                'total_venta_c': round(net_line_c, 2),
                'total_venta_usd': round(total_venta_usd, 2),
                'costo_unit_c': round(costo_unit_c, 2),
                'costo_unit_usd': round(costo_unit_c / tipo_cambio, 4),
                'costo_total_c': round(costo_tot_c, 2),
                'costo_total_usd': round(costo_tot_usd, 2),
                'utilidad_c': round(util_c, 2),
                'utilidad_usd': round(util_usd, 2),
                'pct_utilidad': round(pct_util, 4),
                'cliente': inv.nombre_cliente or 'Consumidor Final',
                'telefono': inv.telefono_cliente or '',
                'via': via_lbl,
            })

        _add_metodo(metodo_lbl, inv_net_venta_c)

    ventas_rows.sort(key=lambda r: (r['fecha'], r['ref']))

    resumen_canales = []
    for key in ('EN LINEA', 'TIENDA (SHAP)'):
        c = canales_agg[key]
        v_c = round(c['total_venta_c'], 2)
        co_c = round(c['costo_total_c'], 2)
        u_c = round(c['utilidad_c'], 2)
        resumen_canales.append({
            'canal': key,
            'cantidad': c['cantidad'],
            'operaciones': c['operaciones'],
            'total_venta_c': v_c,
            'total_venta_usd': round(v_c / tipo_cambio, 2),
            'costo_total_c': co_c,
            'costo_total_usd': round(co_c / tipo_cambio, 2),
            'utilidad_c': u_c,
            'utilidad_usd': round(u_c / tipo_cambio, 2),
            'pct_utilidad': round((u_c / co_c), 4) if co_c > 0 else 0.0,
        })

    resumen_metodos = []
    for m_data in sorted(metodos_agg.values(), key=lambda x: x['total_c'], reverse=True):
        tc_val = round(m_data['total_c'], 2)
        resumen_metodos.append({
            'metodo': m_data['metodo'],
            'operaciones': m_data['operaciones'],
            'total_c': tc_val,
            'total_usd': round(tc_val / tipo_cambio, 2),
        })

    # =========================================================================
    # 2. GASTOS OPERATIVOS DEL MES (Devengo P&L + Flujo de Caja + CxP al cierre)
    # =========================================================================
    end_date_str = (end_dt - timedelta(days=1)).strftime('%Y-%m-%d')
    all_expenses_db = Expense.query.order_by(Expense.fecha.asc(), Expense.id.asc()).all()

    gastos_rows = []
    gastos_por_cat_c = {}
    gastos_por_cat_usd = {}
    gastos_operativos_c = 0.0
    gastos_operativos_usd = 0.0
    gastos_pagados_mes_c = 0.0
    gastos_pagados_mes_usd = 0.0
    cxp_gastos_rows = []
    cxp_gastos_c = 0.0
    cxp_gastos_usd = 0.0

    for g in all_expenses_db:
        mon, m_orig, tc_g, m_c, m_usd = g.effective_currency_values(tipo_cambio)
        est_pago = (g.estado_pago or 'pagado').strip().lower()
        if est_pago not in ('pagado', 'pendiente'):
            est_pago = 'pagado'
        f_gasto = (g.fecha or '').strip()[:10]
        f_pago = ((g.fecha_pago or g.fecha) or '').strip()[:10] if est_pago == 'pagado' else None
        cat = (g.categoria_gasto or 'OTRO').upper()

        # 2A. Devengo del mes (entra en Estado de Resultados del mes en que ocurrió)
        if f_gasto.startswith(mes):
            gastos_operativos_c += m_c
            gastos_operativos_usd += m_usd
            gastos_por_cat_c[cat] = gastos_por_cat_c.get(cat, 0.0) + m_c
            gastos_por_cat_usd[cat] = gastos_por_cat_usd.get(cat, 0.0) + m_usd
            gastos_rows.append({
                'id': g.id,
                'origen': 'gasto',
                'purchase_id': None,
                'fecha': f_gasto,
                'fecha_pago': f_pago,
                'estado_pago': est_pago,
                'metodo_pago': g.metodo_pago or 'efectivo',
                'proveedor': g.proveedor or '',
                'categoria_gasto': cat,
                'categoria_label': CATEGORIA_GASTO_LABELS.get(cat, cat),
                'concepto': g.concepto,
                'moneda': mon,
                'monto_original': m_orig,
                'tipo_cambio': tc_g,
                'monto_c': m_c,
                'monto_usd': m_usd,
                'notas': g.notas or '',
                'usuario': g.usuario.nombre if g.usuario else 'Administrador',
            })

        # 2B. Flujo de Caja del mes (efectivo que salió en este mes por fecha_pago)
        if est_pago == 'pagado' and f_pago and f_pago.startswith(mes):
            gastos_pagados_mes_c += m_c
            gastos_pagados_mes_usd += m_usd

        # 2C. Cuentas por Pagar de Gastos al cierre del mes (end_date_str)
        if g.is_unpaid_as_of(end_date_str):
            cxp_gastos_c += m_c
            cxp_gastos_usd += m_usd
            cxp_gastos_rows.append({
                'id': g.id,
                'fecha': f_gasto,
                'categoria_gasto': cat,
                'categoria_label': CATEGORIA_GASTO_LABELS.get(cat, cat),
                'proveedor': g.proveedor or '',
                'concepto': g.concepto,
                'moneda': mon,
                'monto_original': m_orig,
                'monto_c': m_c,
                'monto_usd': m_usd,
                'notas': g.notas or '',
            })

    # =========================================================================
    # 2D. COMPRAS A PROVEEDORES, PAGOS REALIZADOS (CAJA) Y CUENTAS POR PAGAR
    # =========================================================================
    all_purchases_db = Purchase.query.order_by(Purchase.fecha_compra.asc(), Purchase.id.asc()).all()
    all_purchase_payments_db = PurchasePayment.query.order_by(PurchasePayment.fecha_pago.asc(), PurchasePayment.id.asc()).all()

    compras_mes_rows = []
    compras_mes_c = 0.0
    compras_mes_usd = 0.0
    compras_mercaderia_mes_usd = 0.0
    compras_equipo_mes_usd = 0.0
    compras_operativo_mes_usd = 0.0

    cxp_compras_rows = []
    cxp_compras_c = 0.0
    cxp_compras_usd = 0.0

    transito_rows = []
    mercaderia_transito_c = 0.0
    mercaderia_transito_usd = 0.0

    for p in all_purchases_db:
        as_of = p.as_of_summary(end_date_str)
        tipo_c = (p.tipo_compra or 'MERCADERIA').upper()
        f_cmp = (p.fecha_compra or '').strip()[:10]
        p_m_c = round(float(p.monto_c or 0.0), 2)
        p_m_usd = round(float(p.monto_usd or 0.0), 2)
        p_tc = round(float(p.tipo_cambio or tipo_cambio), 4)

        if f_cmp.startswith(mes):
            compras_mes_c += p_m_c
            compras_mes_usd += p_m_usd
            if tipo_c == 'MERCADERIA':
                compras_mercaderia_mes_usd += p_m_usd
            elif tipo_c == 'EQUIPO':
                compras_equipo_mes_usd += p_m_usd
            elif tipo_c == 'OPERATIVO':
                compras_operativo_mes_usd += p_m_usd
                # Las compras de tipo OPERATIVO (insumos/fletes no capitalizados) entran al Estado de Resultados por devengo
                cat_op = (p.categoria_gasto or 'OTRO').upper()
                gastos_operativos_c += p_m_c
                gastos_operativos_usd += p_m_usd
                gastos_por_cat_c[cat_op] = gastos_por_cat_c.get(cat_op, 0.0) + p_m_c
                gastos_por_cat_usd[cat_op] = gastos_por_cat_usd.get(cat_op, 0.0) + p_m_usd
                gastos_rows.append({
                    'id': None,
                    'origen': 'compra_operativa',
                    'purchase_id': p.id,
                    'fecha': f_cmp,
                    'fecha_pago': as_of['fecha_pago'],
                    'estado_pago': as_of['estado_pago'],
                    'metodo_pago': p.metodo_pago_previsto or 'otro',
                    'proveedor': p.proveedor,
                    'categoria_gasto': cat_op,
                    'categoria_label': CATEGORIA_GASTO_LABELS.get(cat_op, cat_op),
                    'concepto': f'[{p.codigo or f"CMP-{p.id:05d}"}] {p.concepto}',
                    'moneda': (p.moneda or 'USD').upper(),
                    'monto_original': round(float(p.monto_original or 0.0), 2),
                    'tipo_cambio': p_tc,
                    'monto_c': p_m_c,
                    'monto_usd': p_m_usd,
                    'notas': p.notas or (f'Compra operativa ({p.proveedor})'),
                    'usuario': p.usuario.nombre if p.usuario else 'Administrador',
                })

            compras_mes_rows.append({
                'id': p.id,
                'codigo': p.codigo or f'CMP-{p.id:05d}',
                'tipo_compra': tipo_c,
                'tipo_label': TIPO_COMPRA_LABELS.get(tipo_c, tipo_c),
                'fecha_compra': f_cmp,
                'fecha_vencimiento': p.fecha_vencimiento,
                'proveedor': p.proveedor,
                'concepto': p.concepto,
                'referencia': p.referencia or '',
                'moneda': (p.moneda or 'USD').upper(),
                'monto_original': round(float(p.monto_original or 0.0), 2),
                'tipo_cambio': p_tc,
                'monto_c': p_m_c,
                'monto_usd': p_m_usd,
                'pagado_c': as_of['pagado_c'],
                'pagado_usd': as_of['pagado_usd'],
                'saldo_c': as_of['saldo_c'],
                'saldo_usd': as_of['saldo_usd'],
                'estado_pago': as_of['estado_pago'],
                'fecha_pago': as_of['fecha_pago'],
                'estado_recepcion': 'en_transito' if as_of['en_transito'] else (p.estado_recepcion or 'recibido'),
                'fecha_recepcion': p.fecha_recepcion,
                'notas': p.notas or '',
            })

        # CxP al cierre del mes (todas las compras hasta end_date_str que aún tenían saldo por pagar)
        if f_cmp <= end_date_str and as_of['saldo_usd'] > 0:
            cxp_compras_c += as_of['saldo_c']
            cxp_compras_usd += as_of['saldo_usd']
            cxp_compras_rows.append({
                'id': p.id,
                'codigo': p.codigo or f'CMP-{p.id:05d}',
                'tipo_compra': tipo_c,
                'tipo_label': TIPO_COMPRA_LABELS.get(tipo_c, tipo_c),
                'fecha_compra': f_cmp,
                'fecha_vencimiento': p.fecha_vencimiento or '',
                'proveedor': p.proveedor,
                'concepto': p.concepto,
                'monto_usd': p_m_usd,
                'monto_c': p_m_c,
                'pagado_usd': as_of['pagado_usd'],
                'pagado_c': as_of['pagado_c'],
                'saldo_usd': as_of['saldo_usd'],
                'saldo_c': as_of['saldo_c'],
                'estado_pago': as_of['estado_pago'],
            })

        # Mercadería en tránsito al cierre del mes (Activo)
        if as_of['en_transito']:
            mercaderia_transito_c += p_m_c
            mercaderia_transito_usd += p_m_usd
            transito_rows.append({
                'id': p.id,
                'codigo': p.codigo or f'CMP-{p.id:05d}',
                'fecha_compra': f_cmp,
                'proveedor': p.proveedor,
                'concepto': p.concepto,
                'estado_pago': as_of['estado_pago'],
                'monto_usd': p_m_usd,
                'monto_c': p_m_c,
            })

    pagos_compras_mes_rows = []
    pagos_compras_mes_c = 0.0
    pagos_compras_mes_usd = 0.0
    for pay in all_purchase_payments_db:
        if (pay.fecha_pago or '').startswith(mes):
            pd = pay.to_dict()
            pagos_compras_mes_c += pd['monto_c']
            pagos_compras_mes_usd += pd['monto_usd']
            pagos_compras_mes_rows.append(pd)

    gastos_rows.sort(key=lambda r: (r['fecha'] or '', r['concepto'] or ''))
    gastos_operativos_c = round(gastos_operativos_c, 2)
    gastos_operativos_usd = round(gastos_operativos_usd, 2)
    gastos_pagados_mes_c = round(gastos_pagados_mes_c, 2)
    gastos_pagados_mes_usd = round(gastos_pagados_mes_usd, 2)
    cxp_gastos_c = round(cxp_gastos_c, 2)
    cxp_gastos_usd = round(cxp_gastos_usd, 2)

    compras_mes_c = round(compras_mes_c, 2)
    compras_mes_usd = round(compras_mes_usd, 2)
    pagos_compras_mes_c = round(pagos_compras_mes_c, 2)
    pagos_compras_mes_usd = round(pagos_compras_mes_usd, 2)
    cxp_compras_c = round(cxp_compras_c, 2)
    cxp_compras_usd = round(cxp_compras_usd, 2)
    mercaderia_transito_c = round(mercaderia_transito_c, 2)
    mercaderia_transito_usd = round(mercaderia_transito_usd, 2)

    resumen_gastos_categoria = [
        {
            'categoria': cat,
            'label': CATEGORIA_GASTO_LABELS.get(cat, cat),
            'monto_c': round(val_c, 2),
            'monto_usd': round(gastos_por_cat_usd.get(cat, val_c / tipo_cambio), 2),
        }
        for cat, val_c in sorted(gastos_por_cat_c.items(), key=lambda x: x[1], reverse=True)
    ]

    # =========================================================================
    # 3. ENTRADAS Y SALIDAS/MERMAS DE INVENTARIO DEL MES
    # =========================================================================
    movs_db = (
        InventoryMovement.query
        .filter(
            InventoryMovement.tipo.in_(('entrada', 'salida')),
            InventoryMovement.fecha >= start_dt,
            InventoryMovement.fecha < end_dt,
        )
        .order_by(InventoryMovement.fecha.asc(), InventoryMovement.id.asc())
        .all()
    )
    entradas_rows = []
    mermas_rows = []
    tot_entradas_c = 0.0
    tot_entradas_uds = 0
    tot_mermas_c = 0.0
    tot_mermas_uds = 0

    for mv in movs_db:
        prod = prod_map.get(mv.product_id)
        sku = prod.sku if (prod and prod.sku) else f'P{mv.product_id:03d}'
        nombre_p = prod.nombre if prod else f'Producto #{mv.product_id}'
        qty = max(0, int(mv.cantidad or 0))
        if mv.costo_unitario_c is not None:
            costo_u_c = float(mv.costo_unitario_c)
            costo_tot_c = round(float(mv.costo_total_c), 2) if mv.costo_total_c is not None else round(costo_u_c * qty, 2)
        else:
            costo_u_c = float(prod.precio_costo or 0.0) if prod else 0.0
            costo_tot_c = round(costo_u_c * qty, 2)
        tc_mv = float(mv.tipo_cambio) if (mv.tipo_cambio and float(mv.tipo_cambio) > 0) else tipo_cambio
        if mv.moneda == 'USD' and mv.costo_original is not None:
            costo_u_usd = round(float(mv.costo_original), 4)
            costo_tot_usd = round(costo_u_usd * qty, 2)
        else:
            costo_u_usd = round(costo_u_c / tc_mv, 4) if tc_mv > 0 else 0.0
            costo_tot_usd = round(costo_tot_c / tc_mv, 2) if tc_mv > 0 else 0.0
        ubic_raw = (mv.ubicacion or 'online').lower()
        ubic_lbl = 'Tienda (SHAP)' if ubic_raw == 'fisico' else ('Casa (Online)' if ubic_raw == 'online' else 'Ambas')
        fecha_s = mv.fecha.strftime('%Y-%m-%d') if mv.fecha else f'{mes}-01'
        row_obj = {
            'id': mv.id,
            'id_entrada': f'E{mv.id:04d}' if mv.tipo == 'entrada' else f'S{mv.id:04d}',
            'fecha': fecha_s,
            'codigo': sku,
            'producto': nombre_p,
            'ubicacion': ubic_lbl,
            'cantidad': qty,
            'costo_unit_c': round(costo_u_c, 2),
            'costo_unit_usd': costo_u_usd,
            'total_c': costo_tot_c,
            'total_usd': costo_tot_usd,
            'motivo': mv.motivo or '',
            'usuario': mv.usuario.nombre if mv.usuario else 'Sistema',
        }
        if mv.tipo == 'entrada':
            entradas_rows.append(row_obj)
            tot_entradas_c += costo_tot_c
            tot_entradas_uds += qty
        else:
            mermas_rows.append(row_obj)
            tot_mermas_c += costo_tot_c
            tot_mermas_uds += qty

    tot_entradas_c = round(tot_entradas_c, 2)
    tot_mermas_c = round(tot_mermas_c, 2)

    # =========================================================================
    # 4. INVENTARIO VALORIZADO (TIENDA vs CASA) Y CAPITAL DEL MES
    # =========================================================================
    inventario = _build_inventory_rows(tipo_cambio)
    saved_cap = saved_row.get_capital() if saved_row else {}
    capital = _compute_capital_summary(
        saved_cap=saved_cap,
        inv_tienda_usd=inventario['valor_tienda_usd'],
        inv_casa_usd=inventario['valor_casa_usd'],
        tipo_cambio=tipo_cambio,
        prev_capital_usd=prev_capital_usd,
        mercaderia_transito_usd=mercaderia_transito_usd,
        cxp_compras_usd=cxp_compras_usd,
        cxp_gastos_usd=cxp_gastos_usd,
    )

    # =========================================================================
    # 5. TOTALES GENERALES DEL CIERRE (Estado de Resultados vs Flujo de Caja)
    # =========================================================================
    cantidad_vendida = sum(r['cantidad'] for r in resumen_canales)
    operaciones_venta = sum(r['operaciones'] for r in resumen_canales)
    ventas_productos_c = round(sum(r['total_venta_c'] for r in resumen_canales), 2)
    ventas_productos_usd = round(ventas_productos_c / tipo_cambio, 2)
    envios_cobrados_c = round(envios_cobrados_c, 2)
    envios_cobrados_usd = round(envios_cobrados_c / tipo_cambio, 2)
    ingresos_totales_c = round(ventas_productos_c + envios_cobrados_c, 2)
    ingresos_totales_usd = round(ingresos_totales_c / tipo_cambio, 2)

    costo_ventas_c = round(sum(r['costo_total_c'] for r in resumen_canales), 2)
    costo_ventas_usd = round(costo_ventas_c / tipo_cambio, 2)
    utilidad_bruta_c = round(ventas_productos_c - costo_ventas_c, 2)
    utilidad_bruta_usd = round(utilidad_bruta_c / tipo_cambio, 2)

    utilidad_neta_c = round(utilidad_bruta_c - gastos_operativos_c, 2)
    utilidad_neta_usd = round(utilidad_bruta_usd - gastos_operativos_usd, 2)

    egresos_caja_totales_c = round(gastos_pagados_mes_c + pagos_compras_mes_c, 2)
    egresos_caja_totales_usd = round(gastos_pagados_mes_usd + pagos_compras_mes_usd, 2)
    flujo_neto_caja_c = round(ingresos_totales_c - egresos_caja_totales_c, 2)
    flujo_neto_caja_usd = round(ingresos_totales_usd - egresos_caja_totales_usd, 2)

    cxp_total_c = round(cxp_compras_c + cxp_gastos_c, 2)
    cxp_total_usd = round(cxp_compras_usd + cxp_gastos_usd, 2)

    margen_sobre_costo = round((utilidad_bruta_c / costo_ventas_c), 4) if costo_ventas_c > 0 else 0.0
    margen_sobre_venta = round((utilidad_bruta_c / ventas_productos_c), 4) if ventas_productos_c > 0 else 0.0

    return {
        'mes': mes,
        'mes_nombre': mes_nombre,
        'anio': year,
        'periodo_label': f'{mes_nombre} {year}',
        'fecha_corte': end_date_str,
        'prev_mes': prev_mes,
        'tipo_cambio': round(tipo_cambio, 4),
        'comision_shap_pct': round(comision_shap_pct, 4),
        'comision_pos_pct': round(comision_pos_pct, 4),
        'generado_en': now_ni_naive().isoformat(),
        'cierre': saved_row.to_dict() if saved_row else {
            'id': None,
            'mes': mes,
            'estado': 'abierto',
            'tipo_cambio': round(tipo_cambio, 4),
            'comision_shap_pct': round(comision_shap_pct, 4),
            'comision_pos_pct': round(comision_pos_pct, 4),
            'capital': dict(DEFAULT_CAPITAL),
            'snapshot': {},
            'notas': '',
            'cerrado_por': None,
            'cerrado_at': None,
            'updated_at': None,
        },
        'resumen': {
            'cantidad_vendida': cantidad_vendida,
            'operaciones_venta': operaciones_venta,
            'ventas_productos_c': ventas_productos_c,
            'ventas_productos_usd': ventas_productos_usd,
            'envios_cobrados_c': envios_cobrados_c,
            'envios_cobrados_usd': envios_cobrados_usd,
            'ingresos_totales_c': ingresos_totales_c,
            'ingresos_totales_usd': ingresos_totales_usd,
            'descuentos_totales_c': round(descuentos_totales_c, 2),
            'comisiones_shap_c': round(comisiones_shap_c, 2),
            'comisiones_shap_usd': round(comisiones_shap_c / tipo_cambio, 2),
            'comisiones_pos_c': round(comisiones_pos_c, 2),
            'comisiones_pos_usd': round(comisiones_pos_c / tipo_cambio, 2),
            'comisiones_totales_c': round(comisiones_shap_c + comisiones_pos_c, 2),
            'comisiones_totales_usd': round((comisiones_shap_c + comisiones_pos_c) / tipo_cambio, 2),
            'costo_ventas_c': costo_ventas_c,
            'costo_ventas_usd': costo_ventas_usd,
            'utilidad_bruta_c': utilidad_bruta_c,
            'utilidad_bruta_usd': utilidad_bruta_usd,
            'margen_sobre_costo_pct': margen_sobre_costo,
            'margen_sobre_venta_pct': margen_sobre_venta,
            'gastos_operativos_c': gastos_operativos_c,
            'gastos_operativos_usd': gastos_operativos_usd,
            'gastos_pagados_mes_c': gastos_pagados_mes_c,
            'gastos_pagados_mes_usd': gastos_pagados_mes_usd,
            'utilidad_neta_c': utilidad_neta_c,
            'utilidad_neta_usd': utilidad_neta_usd,
            'compras_mes_c': compras_mes_c,
            'compras_mes_usd': compras_mes_usd,
            'compras_mercaderia_mes_usd': round(compras_mercaderia_mes_usd, 2),
            'compras_equipo_mes_usd': round(compras_equipo_mes_usd, 2),
            'compras_operativo_mes_usd': round(compras_operativo_mes_usd, 2),
            'pagos_compras_mes_c': pagos_compras_mes_c,
            'pagos_compras_mes_usd': pagos_compras_mes_usd,
            'egresos_caja_totales_c': egresos_caja_totales_c,
            'egresos_caja_totales_usd': egresos_caja_totales_usd,
            'flujo_neto_caja_c': flujo_neto_caja_c,
            'flujo_neto_caja_usd': flujo_neto_caja_usd,
            'cxp_compras_c': cxp_compras_c,
            'cxp_compras_usd': cxp_compras_usd,
            'cxp_gastos_c': cxp_gastos_c,
            'cxp_gastos_usd': cxp_gastos_usd,
            'cxp_total_c': cxp_total_c,
            'cxp_total_usd': cxp_total_usd,
            'mercaderia_transito_c': mercaderia_transito_c,
            'mercaderia_transito_usd': mercaderia_transito_usd,
            'uds_entradas': tot_entradas_uds,
            'total_entradas_c': tot_entradas_c,
            'total_entradas_usd': round(tot_entradas_c / tipo_cambio, 2),
            'uds_mermas': tot_mermas_uds,
            'total_mermas_c': tot_mermas_c,
            'total_mermas_usd': round(tot_mermas_c / tipo_cambio, 2),
        },
        'resumen_canales': resumen_canales,
        'resumen_metodos': resumen_metodos,
        'ventas': ventas_rows,
        'gastos': gastos_rows,
        'resumen_gastos_categoria': resumen_gastos_categoria,
        'cxp_gastos': cxp_gastos_rows,
        'compras_mes': compras_mes_rows,
        'pagos_compras_mes': pagos_compras_mes_rows,
        'cxp_compras': cxp_compras_rows,
        'mercaderia_transito': transito_rows,
        'entradas': entradas_rows,
        'mermas': mermas_rows,
        'inventario': inventario,
        'capital': capital,
    }


def build_closing_excel(data: dict) -> bytes:
    """Construye el archivo Excel (.xlsx) multi-hoja replicando SHINY_SKIN_2026.xlsx."""
    wb = XlsxWorkbook()
    mes_nombre = data['mes_nombre']
    anio = data['anio']
    periodo = data['periodo_label']
    tc = float(data['tipo_cambio'] or 37.0)
    com_shap = float(data.get('comision_shap_pct', 2.0) or 0.0)
    com_pos = float(data.get('comision_pos_pct', 6.0) or 0.0)
    estado_lbl = 'CERRADO' if data['cierre'].get('estado') == 'cerrado' else 'ABIERTO (BORRADOR)'
    fecha_gen = (data.get('generado_en') or '')[:16].replace('T', ' ')

    inv_sheet_name = f'INVENTARIO {mes_nombre}'[:31]
    sh_rep = wb.add_sheet('Reportes')
    sh_sal = wb.add_sheet('Salidas')
    sh_gas = wb.add_sheet('Gastos')
    sh_cmp = wb.add_sheet('Compras y Pagos')
    sh_ent = wb.add_sheet('Entradas')
    sh_inv = wb.add_sheet(inv_sheet_name)

    inv_tab_ref = f"'{sh_inv.name}'"
    cmp_tab_ref = f"'{sh_cmp.name}'"

    # =========================================================================
    # HOJA 5: INVENTARIO <MES> (Se construye primero para conocer fila de totales)
    # =========================================================================
    sh_inv.set(1, 1, f'SHINY SKIN — INVENTARIO VALORIZADO {periodo} (TIENDA / SHAP vs CASA)', STYLE_BANNER)
    sh_inv.merge(1, 1, 1, 13, STYLE_BANNER)
    sh_inv.set_row_height(1, 28)

    sh_inv.set(2, 1, f'Tipo de cambio aplicado: C$ {tc:.2f} / $1 USD · Total SKUs/Tonos: {data["inventario"]["total_skus"]} · Generado: {fecha_gen}', STYLE_SUBTITLE)
    sh_inv.merge(2, 1, 2, 13, STYLE_SUBTITLE)
    sh_inv.set_row_height(2, 20)

    # Títulos lado a lado igual que SHINY_SKIN_2026.xlsx
    sh_inv.set(4, 1, f'TIENDA (SHAP) {periodo}', STYLE_TH_ROSE)
    sh_inv.merge(4, 1, 4, 6, STYLE_TH_ROSE)
    sh_inv.set(4, 8, f'CASA {periodo}', STYLE_TH_TEAL)
    sh_inv.merge(4, 8, 4, 13, STYLE_TH_TEAL)
    sh_inv.set_row_height(4, 22)

    inv_headers_t = ['Código', 'Producto', 'STOCK', 'COSTO ($)', 'STOCK $', 'STOCK C$']
    inv_headers_c = ['Código', 'Producto', 'STOCK', 'COSTO ($)', 'STOCK $', 'STOCK C$']
    for idx, h in enumerate(inv_headers_t, start=1):
        sh_inv.set(5, idx, h, STYLE_TH)
    for idx, h in enumerate(inv_headers_c, start=8):
        sh_inv.set(5, idx, h, STYLE_TH)
    sh_inv.set_row_height(5, 22)

    inv_items = data['inventario']['items']
    inv_start_row = 6
    for i, item in enumerate(inv_items):
        r = inv_start_row + i
        z = (i % 2 == 1)
        st_c = STYLE_CENTER_ZEBRA if z else STYLE_CENTER
        st_t = STYLE_TEXT_ZEBRA if z else STYLE_TEXT
        st_i = STYLE_INT_ZEBRA if z else STYLE_INT
        st_u = STYLE_USD_ZEBRA if z else STYLE_USD
        st_n = STYLE_NIO_ZEBRA if z else STYLE_NIO

        # Bloque TIENDA (Cols A-F)
        sh_inv.set(r, 1, item['codigo'], st_c)
        sh_inv.set(r, 2, item['producto'], st_t)
        sh_inv.set(r, 3, item['stock_tienda'], st_i)
        sh_inv.set(r, 4, item['costo_usd'], st_u)
        sh_inv.set_formula(r, 5, f'C{r}*D{r}', item['valor_tienda_usd'], st_u)
        sh_inv.set_formula(r, 6, f'E{r}*Reportes!$C$3', item['valor_tienda_c'], st_n)

        # Bloque CASA (Cols H-M)
        sh_inv.set(r, 8, item['codigo'], st_c)
        sh_inv.set(r, 9, item['producto'], st_t)
        sh_inv.set(r, 10, item['stock_casa'], st_i)
        sh_inv.set(r, 11, item['costo_usd'], st_u)
        sh_inv.set_formula(r, 12, f'J{r}*K{r}', item['valor_casa_usd'], st_u)
        sh_inv.set_formula(r, 13, f'L{r}*Reportes!$C$3', item['valor_casa_c'], st_n)

    inv_end_row = inv_start_row + len(inv_items) - 1
    inv_tot_row = max(inv_start_row, inv_end_row + 1)
    sh_inv.set(inv_tot_row, 1, 'TOTAL', STYLE_TOT_LABEL)
    sh_inv.set(inv_tot_row, 2, f'TOTAL TIENDA (SHAP) {periodo}', STYLE_TOT_LABEL)
    sh_inv.set(inv_tot_row, 8, 'TOTAL', STYLE_TOT_LABEL)
    sh_inv.set(inv_tot_row, 9, f'TOTAL CASA {periodo}', STYLE_TOT_LABEL)

    if inv_items:
        sh_inv.set_formula(inv_tot_row, 3, f'SUM(C{inv_start_row}:C{inv_end_row})', data['inventario']['unidades_tienda'], STYLE_TOT_INT)
        sh_inv.set(inv_tot_row, 4, '', STYLE_TOT_LABEL)
        sh_inv.set_formula(inv_tot_row, 5, f'SUM(E{inv_start_row}:E{inv_end_row})', data['inventario']['valor_tienda_usd'], STYLE_TOT_USD)
        sh_inv.set_formula(inv_tot_row, 6, f'SUM(F{inv_start_row}:F{inv_end_row})', data['inventario']['valor_tienda_c'], STYLE_TOT_NIO)

        sh_inv.set_formula(inv_tot_row, 10, f'SUM(J{inv_start_row}:J{inv_end_row})', data['inventario']['unidades_casa'], STYLE_TOT_INT)
        sh_inv.set(inv_tot_row, 11, '', STYLE_TOT_LABEL)
        sh_inv.set_formula(inv_tot_row, 12, f'SUM(L{inv_start_row}:L{inv_end_row})', data['inventario']['valor_casa_usd'], STYLE_TOT_USD)
        sh_inv.set_formula(inv_tot_row, 13, f'SUM(M{inv_start_row}:M{inv_end_row})', data['inventario']['valor_casa_c'], STYLE_TOT_NIO)
    else:
        for col_i, st_x in ((3, STYLE_TOT_INT), (5, STYLE_TOT_USD), (6, STYLE_TOT_NIO), (10, STYLE_TOT_INT), (12, STYLE_TOT_USD), (13, STYLE_TOT_NIO)):
            sh_inv.set(inv_tot_row, col_i, 0, st_x)
        sh_inv.set(inv_tot_row, 4, '', STYLE_TOT_LABEL)
        sh_inv.set(inv_tot_row, 11, '', STYLE_TOT_LABEL)

    sh_inv.set_row_height(inv_tot_row, 23)
    sh_inv.set_col_widths({
        1: 12, 2: 44, 3: 10, 4: 12, 5: 14, 6: 15,
        7: 4,
        8: 12, 9: 44, 10: 10, 11: 12, 12: 14, 13: 15,
    })
    sh_inv.freeze(row=5)

    # =========================================================================
    # HOJA 2: SALIDAS (ONLINE + POS — exacto a SHINY_SKIN_2026.xlsx)
    # =========================================================================
    sh_sal.set(1, 1, f'ONLINE + POS — VENTAS E INGRESOS {periodo}', STYLE_BANNER)
    sh_sal.merge(1, 1, 1, 16, STYLE_BANNER)
    sh_sal.set_row_height(1, 28)

    sh_sal.set(2, 1, f'Shiny Skin · Detalle línea a línea (Pedidos Web/Redes + Facturas POS Colectivo) · TC: C$ {tc:.2f} · Comisión SHAP: {com_shap:.2f}% · Comisión Tarjeta POS: {com_pos:.2f}%', STYLE_SUBTITLE)
    sh_sal.merge(2, 1, 2, 16, STYLE_SUBTITLE)
    sh_sal.set_row_height(2, 20)

    sal_headers = [
        'Ref / Doc', 'FECHA', 'Código', 'Producto', 'CANTIDAD',
        'TIENDA', 'Metodo', 'VENTA ($)', 'TOTAL VENTA ($)', 'COSTO Total ($)',
        'UTILIDAD ($)', '% UTILIDAD', 'TOTAL VENTA (C$)', 'Cliente', 'Telefono', 'VIA',
    ]
    for idx, h in enumerate(sal_headers, start=1):
        sh_sal.set(4, idx, h, STYLE_TH)
    sh_sal.set_row_height(4, 24)

    ventas = data['ventas']
    sal_start_row = 5
    for i, v in enumerate(ventas):
        r = sal_start_row + i
        z = (i % 2 == 1)
        st_c = STYLE_CENTER_ZEBRA if z else STYLE_CENTER
        st_t = STYLE_TEXT_ZEBRA if z else STYLE_TEXT
        st_i = STYLE_INT_ZEBRA if z else STYLE_INT
        st_u = STYLE_USD_ZEBRA if z else STYLE_USD
        st_n = STYLE_NIO_ZEBRA if z else STYLE_NIO
        st_p = STYLE_PCT_ZEBRA if z else STYLE_PCT

        sh_sal.set(r, 1, v['ref'], st_c)
        sh_sal.set(r, 2, v['fecha'], st_c)
        sh_sal.set(r, 3, v['codigo'], st_c)
        sh_sal.set(r, 4, v['producto'], st_t)
        sh_sal.set(r, 5, v['cantidad'], st_i)
        sh_sal.set(r, 6, v['tienda'], st_c)
        sh_sal.set(r, 7, v['metodo'], st_c)
        sh_sal.set(r, 8, v['venta_unit_usd'], st_u)
        sh_sal.set(r, 9, v['total_venta_usd'], st_u)
        sh_sal.set(r, 10, v['costo_total_usd'], st_u)
        sh_sal.set_formula(r, 11, f'I{r}-J{r}', v['utilidad_usd'], st_u)
        sh_sal.set_formula(r, 12, f'IF(J{r}>0,K{r}/J{r},0)', v['pct_utilidad'], st_p)
        sh_sal.set_formula(r, 13, f'I{r}*Reportes!$C$3', v['total_venta_c'], st_n)
        sh_sal.set(r, 14, v['cliente'], st_t)
        sh_sal.set(r, 15, v['telefono'], st_c)
        sh_sal.set(r, 16, v['via'], st_c)

    sal_end_row = sal_start_row + len(ventas) - 1
    sal_tot_row = max(sal_start_row, sal_end_row + 1)
    if not ventas:
        sh_sal.set(sal_start_row, 1, 'Sin ventas registradas en este mes.', STYLE_SUBTITLE)
        sh_sal.merge(sal_start_row, 1, sal_start_row, 16, STYLE_SUBTITLE)
        sal_tot_row = sal_start_row + 1

    sh_sal.set(sal_tot_row, 1, 'TOTALES', STYLE_TOT_LABEL)
    sh_sal.merge(sal_tot_row, 1, sal_tot_row, 4, STYLE_TOT_LABEL)
    if ventas:
        sh_sal.set_formula(sal_tot_row, 5, f'SUM(E{sal_start_row}:E{sal_end_row})', data['resumen']['cantidad_vendida'], STYLE_TOT_INT)
        sh_sal.set(sal_tot_row, 6, f'{data["resumen"]["operaciones_venta"]} ops', STYLE_TOT_LABEL)
        sh_sal.set(sal_tot_row, 7, '', STYLE_TOT_LABEL)
        sh_sal.set(sal_tot_row, 8, '', STYLE_TOT_LABEL)
        sh_sal.set_formula(sal_tot_row, 9, f'SUM(I{sal_start_row}:I{sal_end_row})', data['resumen']['ventas_productos_usd'], STYLE_TOT_USD)
        sh_sal.set_formula(sal_tot_row, 10, f'SUM(J{sal_start_row}:J{sal_end_row})', data['resumen']['costo_ventas_usd'], STYLE_TOT_USD)
        sh_sal.set_formula(sal_tot_row, 11, f'SUM(K{sal_start_row}:K{sal_end_row})', data['resumen']['utilidad_bruta_usd'], STYLE_TOT_USD)
        sh_sal.set_formula(sal_tot_row, 12, f'IF(J{sal_tot_row}>0,K{sal_tot_row}/J{sal_tot_row},0)', data['resumen']['margen_sobre_costo_pct'], STYLE_TOT_PCT)
        sh_sal.set_formula(sal_tot_row, 13, f'SUM(M{sal_start_row}:M{sal_end_row})', data['resumen']['ventas_productos_c'], STYLE_TOT_NIO)
        for c_empty in (14, 15, 16):
            sh_sal.set(sal_tot_row, c_empty, '', STYLE_TOT_LABEL)
        sh_sal.auto_filter = f'A4:P{sal_end_row}'
    else:
        for col_i, st_x in ((5, STYLE_TOT_INT), (9, STYLE_TOT_USD), (10, STYLE_TOT_USD), (11, STYLE_TOT_USD), (12, STYLE_TOT_PCT), (13, STYLE_TOT_NIO)):
            sh_sal.set(sal_tot_row, col_i, 0, st_x)
        for c_empty in (6, 7, 8, 14, 15, 16):
            sh_sal.set(sal_tot_row, c_empty, '', STYLE_TOT_LABEL)
    sh_sal.set_row_height(sal_tot_row, 23)

    # Sección opcional de Mermas / Salidas no-venta debajo de Salidas
    if data['mermas']:
        mr = sal_tot_row + 3
        sh_sal.set(mr, 1, f'OTRAS SALIDAS / MERMAS DE INVENTARIO ({periodo})', STYLE_SECTION)
        sh_sal.merge(mr, 1, mr, 9, STYLE_SECTION)
        mr += 1
        for idx, h in enumerate(['ID', 'Fecha', 'Código', 'Producto', 'Ubicación', 'Cantidad', 'Costo Unit. ($)', 'Costo Total ($)', 'Motivo'], start=1):
            sh_sal.set(mr, idx, h, STYLE_TH_ROSE)
        m_start = mr + 1
        for i, m in enumerate(data['mermas']):
            rr = m_start + i
            z = (i % 2 == 1)
            sh_sal.set(rr, 1, m['id_entrada'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
            sh_sal.set(rr, 2, m['fecha'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
            sh_sal.set(rr, 3, m['codigo'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
            sh_sal.set(rr, 4, m['producto'], STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
            sh_sal.set(rr, 5, m['ubicacion'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
            sh_sal.set(rr, 6, m['cantidad'], STYLE_INT_ZEBRA if z else STYLE_INT)
            sh_sal.set(rr, 7, m['costo_unit_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_sal.set_formula(rr, 8, f'F{rr}*G{rr}', m['total_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_sal.set(rr, 9, m['motivo'], STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
        m_end = m_start + len(data['mermas']) - 1
        m_tot = m_end + 1
        sh_sal.set(m_tot, 1, 'TOTAL MERMAS', STYLE_TOT_LABEL)
        sh_sal.merge(m_tot, 1, m_tot, 5, STYLE_TOT_LABEL)
        sh_sal.set_formula(m_tot, 6, f'SUM(F{m_start}:F{m_end})', data['resumen']['uds_mermas'], STYLE_TOT_INT)
        sh_sal.set(m_tot, 7, '', STYLE_TOT_LABEL)
        sh_sal.set_formula(m_tot, 8, f'SUM(H{m_start}:H{m_end})', data['resumen']['total_mermas_usd'], STYLE_TOT_USD)
        sh_sal.set(m_tot, 9, '', STYLE_TOT_LABEL)

    sh_sal.set_col_widths({
        1: 18, 2: 12, 3: 11, 4: 42, 5: 10, 6: 16, 7: 18,
        8: 12, 9: 15, 10: 15, 11: 14, 12: 12, 13: 16,
        14: 24, 15: 14, 16: 22,
    })
    sh_sal.freeze(row=4)

    # =========================================================================
    # HOJA 3: GASTOS OPERATIVOS (MULTIMONEDA USD / C$ + CONTROL DE PAGO)
    # =========================================================================
    sh_gas.set(1, 1, f'GASTOS OPERATIVOS — {periodo} (DEVENGO Y CONTROL DE PAGO)', STYLE_BANNER)
    sh_gas.merge(1, 1, 1, 13, STYLE_BANNER)
    sh_gas.set_row_height(1, 28)

    sh_gas.set(2, 1, f'Registro detallado multimoneda (C$ y $ USD) · Estado de Resultados por Fecha de Gasto · Flujo de Caja por Fecha de Pago · TC Cierre: C$ {tc:.2f}', STYLE_SUBTITLE)
    sh_gas.merge(2, 1, 2, 13, STYLE_SUBTITLE)
    sh_gas.set_row_height(2, 20)

    gas_headers = [
        'Fecha Gasto', 'Fecha Pago', 'Estado Pago', 'Categoría', 'Proveedor',
        'Concepto', 'Moneda', 'Monto Orig.', 'T.C.', 'Monto (C$)', 'Monto ($)',
        'Método / Notas', 'Registrado por'
    ]
    for idx, h in enumerate(gas_headers, start=1):
        sh_gas.set(4, idx, h, STYLE_TH_ROSE)
    sh_gas.set_row_height(4, 24)

    gastos = data['gastos']
    gas_start_row = 5
    for i, g in enumerate(gastos):
        r = gas_start_row + i
        z = (i % 2 == 1)
        st_c = STYLE_CENTER_ZEBRA if z else STYLE_CENTER
        st_t = STYLE_TEXT_ZEBRA if z else STYLE_TEXT
        st_n = STYLE_NIO_ZEBRA if z else STYLE_NIO
        st_u = STYLE_USD_ZEBRA if z else STYLE_USD
        mon_g = (g.get('moneda') or 'NIO').upper()
        est_lbl = 'Pagado' if (g.get('estado_pago') or 'pagado') == 'pagado' else 'Pendiente'
        nota_txt = f"{g.get('metodo_pago') or 'efectivo'}" + (f" · {g['notas']}" if g.get('notas') else '')

        sh_gas.set(r, 1, g['fecha'], st_c)
        sh_gas.set(r, 2, g.get('fecha_pago') or 'Pendiente', st_c)
        sh_gas.set(r, 3, est_lbl, st_c)
        sh_gas.set(r, 4, g['categoria_label'], st_c)
        sh_gas.set(r, 5, g.get('proveedor') or '—', st_t)
        sh_gas.set(r, 6, g['concepto'], st_t)
        sh_gas.set(r, 7, mon_g, st_c)
        sh_gas.set(r, 8, g.get('monto_original', g['monto_c']), st_u if mon_g == 'USD' else st_n)
        sh_gas.set(r, 9, g.get('tipo_cambio', tc), st_n)
        sh_gas.set_formula(r, 10, f'IF(G{r}="USD",H{r}*I{r},H{r})', g['monto_c'], st_n)
        sh_gas.set_formula(r, 11, f'IF(G{r}="USD",H{r},H{r}/I{r})', g['monto_usd'], st_u)
        sh_gas.set(r, 12, nota_txt, st_t)
        sh_gas.set(r, 13, g['usuario'], st_c)

    gas_end_row = gas_start_row + len(gastos) - 1
    gas_tot_row = max(gas_start_row, gas_end_row + 1)
    if not gastos:
        sh_gas.set(gas_start_row, 1, 'Sin gastos operativos registrados en este mes.', STYLE_SUBTITLE)
        sh_gas.merge(gas_start_row, 1, gas_start_row, 13, STYLE_SUBTITLE)
        gas_tot_row = gas_start_row + 1

    sh_gas.set(gas_tot_row, 1, f'TOTAL GASTOS OPERATIVOS {periodo}', STYLE_TOT_LABEL)
    sh_gas.merge(gas_tot_row, 1, gas_tot_row, 9, STYLE_TOT_LABEL)
    if gastos:
        sh_gas.set_formula(gas_tot_row, 10, f'SUM(J{gas_start_row}:J{gas_end_row})', data['resumen']['gastos_operativos_c'], STYLE_TOT_NIO)
        sh_gas.set_formula(gas_tot_row, 11, f'SUM(K{gas_start_row}:K{gas_end_row})', data['resumen']['gastos_operativos_usd'], STYLE_TOT_USD)
        sh_gas.auto_filter = f'A4:M{gas_end_row}'
    else:
        sh_gas.set(gas_tot_row, 10, 0, STYLE_TOT_NIO)
        sh_gas.set(gas_tot_row, 11, 0, STYLE_TOT_USD)
    sh_gas.set(gas_tot_row, 12, '', STYLE_TOT_LABEL)
    sh_gas.set(gas_tot_row, 13, '', STYLE_TOT_LABEL)
    sh_gas.set_row_height(gas_tot_row, 23)

    # Resumen por Categoría debajo
    cat_r = gas_tot_row + 3
    sh_gas.set(cat_r, 1, 'RESUMEN DE GASTOS POR CATEGORÍA', STYLE_SECTION)
    sh_gas.merge(cat_r, 1, cat_r, 5, STYLE_SECTION)
    cat_r += 1
    for idx, h in enumerate(['Código Cat.', 'Categoría', 'Registros', 'Total (C$)', 'Total ($)'], start=1):
        sh_gas.set(cat_r, idx, h, STYLE_TH)
    c_start = cat_r + 1
    for i, cat_item in enumerate(data['resumen_gastos_categoria']):
        rr = c_start + i
        z = (i % 2 == 1)
        cnt = sum(1 for x in gastos if x['categoria_gasto'] == cat_item['categoria'])
        sh_gas.set(rr, 1, cat_item['categoria'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
        sh_gas.set(rr, 2, cat_item['label'], STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
        sh_gas.set(rr, 3, cnt, STYLE_INT_ZEBRA if z else STYLE_INT)
        sh_gas.set(rr, 4, cat_item['monto_c'], STYLE_NIO_ZEBRA if z else STYLE_NIO)
        sh_gas.set(rr, 5, cat_item['monto_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)

    # Gastos Operativos Pendientes de Pago al Cierre (CxP Gastos — Pasivo)
    cxp_g_r = max(c_start + len(data['resumen_gastos_categoria']), c_start + 1) + 2
    sh_gas.set(cxp_g_r, 1, f'CUENTAS POR PAGAR — GASTOS OPERATIVOS PENDIENTES AL {data.get("fecha_corte", periodo)}', STYLE_TH_ROSE)
    sh_gas.merge(cxp_g_r, 1, cxp_g_r, 6, STYLE_TH_ROSE)
    cxp_g_r += 1
    for idx, h in enumerate(['Fecha Gasto', 'Categoría', 'Proveedor / Concepto', 'Total (C$)', 'Total ($)', 'Notas'], start=1):
        sh_gas.set(cxp_g_r, idx, h, STYLE_TH)
    cxp_g_start = cxp_g_r + 1
    cxp_gastos_list = data.get('cxp_gastos', [])
    if cxp_gastos_list:
        for i, cg in enumerate(cxp_gastos_list):
            rr = cxp_g_start + i
            z = (i % 2 == 1)
            lbl = f"{cg['proveedor']} — {cg['concepto']}" if cg.get('proveedor') else cg['concepto']
            sh_gas.set(rr, 1, cg['fecha'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
            sh_gas.set(rr, 2, cg['categoria_label'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
            sh_gas.set(rr, 3, lbl, STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
            sh_gas.set(rr, 4, cg['monto_c'], STYLE_NIO_ZEBRA if z else STYLE_NIO)
            sh_gas.set(rr, 5, cg['monto_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_gas.set(rr, 6, cg.get('notas', ''), STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
        cxp_g_end = cxp_g_start + len(cxp_gastos_list) - 1
        cxp_gas_tot_row = cxp_g_end + 1
        sh_gas.set(cxp_gas_tot_row, 1, 'TOTAL CxP GASTOS PENDIENTES', STYLE_BAD_LABEL)
        sh_gas.merge(cxp_gas_tot_row, 1, cxp_gas_tot_row, 3, STYLE_BAD_LABEL)
        sh_gas.set_formula(cxp_gas_tot_row, 4, f'SUM(D{cxp_g_start}:D{cxp_g_end})', data['resumen']['cxp_gastos_c'], STYLE_BAD_NIO)
        sh_gas.set_formula(cxp_gas_tot_row, 5, f'SUM(E{cxp_g_start}:E{cxp_g_end})', data['resumen']['cxp_gastos_usd'], STYLE_BAD_USD)
        sh_gas.set(cxp_gas_tot_row, 6, 'Pasivo al cierre', STYLE_CENTER)
    else:
        sh_gas.set(cxp_g_start, 1, 'Sin gastos operativos pendientes al cierre del mes.', STYLE_SUBTITLE)
        sh_gas.merge(cxp_g_start, 1, cxp_g_start, 6, STYLE_SUBTITLE)
        cxp_gas_tot_row = cxp_g_start + 1
        sh_gas.set(cxp_gas_tot_row, 1, 'TOTAL CxP GASTOS PENDIENTES', STYLE_BAD_LABEL)
        sh_gas.merge(cxp_gas_tot_row, 1, cxp_gas_tot_row, 3, STYLE_BAD_LABEL)
        sh_gas.set(cxp_gas_tot_row, 4, 0, STYLE_BAD_NIO)
        sh_gas.set(cxp_gas_tot_row, 5, 0, STYLE_BAD_USD)
        sh_gas.set(cxp_gas_tot_row, 6, 'Sin saldo pendiente', STYLE_CENTER)

    sh_gas.set_col_widths({
        1: 13, 2: 13, 3: 13, 4: 24, 5: 18, 6: 34, 7: 9,
        8: 14, 9: 10, 10: 15, 11: 14, 12: 26, 13: 16
    })
    sh_gas.freeze(row=4)

    # =========================================================================
    # HOJA 4: COMPRAS A PROVEEDORES, PAGOS REALIZADOS Y CUENTAS POR PAGAR
    # =========================================================================
    sh_cmp.set(1, 1, f'COMPRAS A PROVEEDORES, PAGOS Y CUENTAS POR PAGAR — {periodo}', STYLE_BANNER)
    sh_cmp.merge(1, 1, 1, 14, STYLE_BANNER)
    sh_cmp.set_row_height(1, 28)

    sh_cmp.set(2, 1, f'Control contable de fecha de compra vs fecha de pago · Mercadería en Tránsito (Activo) · Pagos del Mes (Flujo de Caja) · Cuentas por Pagar (Pasivo al {data.get("fecha_corte", periodo)})', STYLE_SUBTITLE)
    sh_cmp.merge(2, 1, 2, 14, STYLE_SUBTITLE)
    sh_cmp.set_row_height(2, 20)

    # Tabla 1: Compras realizadas en el mes
    sh_cmp.set(4, 1, f'1. COMPRAS REALIZADAS EN {periodo} (POR FECHA DE COMPRA)', STYLE_SECTION)
    sh_cmp.merge(4, 1, 4, 14, STYLE_SECTION)
    cmp_headers = [
        'Código', 'Fecha Compra', 'Tipo', 'Proveedor', 'Concepto', 'Moneda',
        'Monto Orig.', 'T.C.', 'Total ($)', 'Total (C$)', 'Pagado al Corte ($)',
        'Saldo Pend. ($)', 'Estado Pago', 'Recepción / Fecha Pago'
    ]
    for idx, h in enumerate(cmp_headers, start=1):
        sh_cmp.set(5, idx, h, STYLE_TH)
    sh_cmp.set_row_height(5, 24)

    compras_mes = data.get('compras_mes', [])
    cmp_start = 6
    for i, c in enumerate(compras_mes):
        r = cmp_start + i
        z = (i % 2 == 1)
        st_c = STYLE_CENTER_ZEBRA if z else STYLE_CENTER
        st_t = STYLE_TEXT_ZEBRA if z else STYLE_TEXT
        st_n = STYLE_NIO_ZEBRA if z else STYLE_NIO
        st_u = STYLE_USD_ZEBRA if z else STYLE_USD
        mon_c = c['moneda']
        rec_lbl = 'En tránsito' if c['estado_recepcion'] == 'en_transito' else 'Recibida'
        extra_lbl = f"{rec_lbl} · Pago: {c['fecha_pago']}" if c.get('fecha_pago') else rec_lbl

        sh_cmp.set(r, 1, c['codigo'], st_c)
        sh_cmp.set(r, 2, c['fecha_compra'], st_c)
        sh_cmp.set(r, 3, c['tipo_label'], st_c)
        sh_cmp.set(r, 4, c['proveedor'], st_t)
        sh_cmp.set(r, 5, c['concepto'], st_t)
        sh_cmp.set(r, 6, mon_c, st_c)
        sh_cmp.set(r, 7, c['monto_original'], st_u if mon_c == 'USD' else st_n)
        sh_cmp.set(r, 8, c['tipo_cambio'], st_n)
        sh_cmp.set_formula(r, 9, f'IF(F{r}="USD",G{r},G{r}/H{r})', c['monto_usd'], st_u)
        sh_cmp.set_formula(r, 10, f'IF(F{r}="USD",G{r}*H{r},G{r})', c['monto_c'], st_n)
        sh_cmp.set(r, 11, c['pagado_usd'], st_u)
        sh_cmp.set_formula(r, 12, f'MAX(0,I{r}-K{r})', c['saldo_usd'], st_u)
        sh_cmp.set(r, 13, c['estado_pago'].upper(), st_c)
        sh_cmp.set(r, 14, extra_lbl, st_c)

    cmp_end = cmp_start + len(compras_mes) - 1
    cmp_tot_row = max(cmp_start, cmp_end + 1)
    if not compras_mes:
        sh_cmp.set(cmp_start, 1, 'Sin compras registradas en este mes.', STYLE_SUBTITLE)
        sh_cmp.merge(cmp_start, 1, cmp_start, 14, STYLE_SUBTITLE)
        cmp_tot_row = cmp_start + 1

    sh_cmp.set(cmp_tot_row, 1, f'TOTAL COMPRAS {periodo}', STYLE_TOT_LABEL)
    sh_cmp.merge(cmp_tot_row, 1, cmp_tot_row, 8, STYLE_TOT_LABEL)
    if compras_mes:
        sh_cmp.set_formula(cmp_tot_row, 9, f'SUM(I{cmp_start}:I{cmp_end})', data['resumen']['compras_mes_usd'], STYLE_TOT_USD)
        sh_cmp.set_formula(cmp_tot_row, 10, f'SUM(J{cmp_start}:J{cmp_end})', data['resumen']['compras_mes_c'], STYLE_TOT_NIO)
        sh_cmp.set_formula(cmp_tot_row, 11, f'SUM(K{cmp_start}:K{cmp_end})', round(sum(x['pagado_usd'] for x in compras_mes), 2), STYLE_TOT_USD)
        sh_cmp.set_formula(cmp_tot_row, 12, f'SUM(L{cmp_start}:L{cmp_end})', round(sum(x['saldo_usd'] for x in compras_mes), 2), STYLE_TOT_USD)
    else:
        sh_cmp.set(cmp_tot_row, 9, 0, STYLE_TOT_USD)
        sh_cmp.set(cmp_tot_row, 10, 0, STYLE_TOT_NIO)
        sh_cmp.set(cmp_tot_row, 11, 0, STYLE_TOT_USD)
        sh_cmp.set(cmp_tot_row, 12, 0, STYLE_TOT_USD)
    sh_cmp.set(cmp_tot_row, 13, '', STYLE_TOT_LABEL)
    sh_cmp.set(cmp_tot_row, 14, '', STYLE_TOT_LABEL)
    sh_cmp.set_row_height(cmp_tot_row, 23)

    # Tabla 2: Pagos / Abonos a Proveedores Realizados en el Mes (Flujo de Caja)
    pay_sec_r = cmp_tot_row + 3
    sh_cmp.set(pay_sec_r, 1, f'2. PAGOS Y ABONOS REALIZADOS EN {periodo} (SALIDA DE EFECTIVO / FLUJO DE CAJA)', STYLE_TH_TEAL)
    sh_cmp.merge(pay_sec_r, 1, pay_sec_r, 11, STYLE_TH_TEAL)
    pay_hdr_r = pay_sec_r + 1
    for idx, h in enumerate(['Fecha Pago', 'Compra Ref.', 'Fecha Compra', 'Proveedor', 'Concepto', 'Cuenta / Método', 'Moneda', 'Monto Orig.', 'Pagado ($)', 'Pagado (C$)', 'Referencia'], start=1):
        sh_cmp.set(pay_hdr_r, idx, h, STYLE_TH)
    pay_start = pay_hdr_r + 1
    pagos_mes = data.get('pagos_compras_mes', [])
    for i, pay in enumerate(pagos_mes):
        r = pay_start + i
        z = (i % 2 == 1)
        st_c = STYLE_CENTER_ZEBRA if z else STYLE_CENTER
        st_t = STYLE_TEXT_ZEBRA if z else STYLE_TEXT
        st_n = STYLE_NIO_ZEBRA if z else STYLE_NIO
        st_u = STYLE_USD_ZEBRA if z else STYLE_USD
        cta_lbl = pay.get('cuenta_origen') or pay.get('metodo_pago') or 'Transferencia'
        sh_cmp.set(r, 1, pay['fecha_pago'], st_c)
        sh_cmp.set(r, 2, pay.get('compra_codigo') or '', st_c)
        sh_cmp.set(r, 3, pay.get('compra_fecha') or '', st_c)
        sh_cmp.set(r, 4, pay.get('compra_proveedor') or '', st_t)
        sh_cmp.set(r, 5, pay.get('compra_concepto') or '', st_t)
        sh_cmp.set(r, 6, cta_lbl, st_c)
        sh_cmp.set(r, 7, pay['moneda'], st_c)
        sh_cmp.set(r, 8, pay['monto_original'], st_u if pay['moneda'] == 'USD' else st_n)
        sh_cmp.set(r, 9, pay['monto_usd'], st_u)
        sh_cmp.set(r, 10, pay['monto_c'], st_n)
        sh_cmp.set(r, 11, pay.get('referencia') or '', st_c)

    pay_end = pay_start + len(pagos_mes) - 1
    pay_tot_row = max(pay_start, pay_end + 1)
    if not pagos_mes:
        sh_cmp.set(pay_start, 1, 'Sin pagos de compras desembolsados en este mes.', STYLE_SUBTITLE)
        sh_cmp.merge(pay_start, 1, pay_start, 11, STYLE_SUBTITLE)
        pay_tot_row = pay_start + 1

    sh_cmp.set(pay_tot_row, 1, f'TOTAL PAGOS A PROVEEDORES {periodo}', STYLE_TOT_LABEL)
    sh_cmp.merge(pay_tot_row, 1, pay_tot_row, 8, STYLE_TOT_LABEL)
    if pagos_mes:
        sh_cmp.set_formula(pay_tot_row, 9, f'SUM(I{pay_start}:I{pay_end})', data['resumen']['pagos_compras_mes_usd'], STYLE_TOT_USD)
        sh_cmp.set_formula(pay_tot_row, 10, f'SUM(J{pay_start}:J{pay_end})', data['resumen']['pagos_compras_mes_c'], STYLE_TOT_NIO)
    else:
        sh_cmp.set(pay_tot_row, 9, 0, STYLE_TOT_USD)
        sh_cmp.set(pay_tot_row, 10, 0, STYLE_TOT_NIO)
    sh_cmp.set(pay_tot_row, 11, 'Flujo de Caja', STYLE_TOT_LABEL)
    sh_cmp.set_row_height(pay_tot_row, 23)

    # Tabla 3: Cuentas por Pagar — Compras Pendientes al Cierre (Pasivo)
    cxp_sec_r = pay_tot_row + 3
    sh_cmp.set(cxp_sec_r, 1, f'3. CUENTAS POR PAGAR — COMPRAS PENDIENTES AL {data.get("fecha_corte", periodo)} (PASIVO)', STYLE_TH_ROSE)
    sh_cmp.merge(cxp_sec_r, 1, cxp_sec_r, 9, STYLE_TH_ROSE)
    cxp_hdr_r = cxp_sec_r + 1
    for idx, h in enumerate(['Código', 'Fecha Compra', 'Vencimiento', 'Proveedor', 'Concepto', 'Total ($)', 'Pagado al Corte ($)', 'Saldo Pendiente ($)', 'Saldo Pendiente (C$)'], start=1):
        sh_cmp.set(cxp_hdr_r, idx, h, STYLE_TH)
    cxp_start = cxp_hdr_r + 1
    cxp_cmp_list = data.get('cxp_compras', [])
    for i, cx in enumerate(cxp_cmp_list):
        r = cxp_start + i
        z = (i % 2 == 1)
        st_c = STYLE_CENTER_ZEBRA if z else STYLE_CENTER
        st_t = STYLE_TEXT_ZEBRA if z else STYLE_TEXT
        st_u = STYLE_USD_ZEBRA if z else STYLE_USD
        st_n = STYLE_NIO_ZEBRA if z else STYLE_NIO
        sh_cmp.set(r, 1, cx['codigo'], st_c)
        sh_cmp.set(r, 2, cx['fecha_compra'], st_c)
        sh_cmp.set(r, 3, cx.get('fecha_vencimiento') or '—', st_c)
        sh_cmp.set(r, 4, cx['proveedor'], st_t)
        sh_cmp.set(r, 5, cx['concepto'], st_t)
        sh_cmp.set(r, 6, cx['monto_usd'], st_u)
        sh_cmp.set(r, 7, cx['pagado_usd'], st_u)
        sh_cmp.set_formula(r, 8, f'MAX(0,F{r}-G{r})', cx['saldo_usd'], st_u)
        sh_cmp.set_formula(r, 9, f'H{r}*Reportes!$C$3', cx['saldo_c'], st_n)

    cxp_end = cxp_start + len(cxp_cmp_list) - 1
    cxp_cmp_tot_row = max(cxp_start, cxp_end + 1)
    if not cxp_cmp_list:
        sh_cmp.set(cxp_start, 1, 'Sin cuentas por pagar de compras al cierre del mes.', STYLE_SUBTITLE)
        sh_cmp.merge(cxp_start, 1, cxp_start, 9, STYLE_SUBTITLE)
        cxp_cmp_tot_row = cxp_start + 1

    sh_cmp.set(cxp_cmp_tot_row, 1, 'TOTAL CUENTAS POR PAGAR (COMPRAS)', STYLE_BAD_LABEL)
    sh_cmp.merge(cxp_cmp_tot_row, 1, cxp_cmp_tot_row, 7, STYLE_BAD_LABEL)
    if cxp_cmp_list:
        sh_cmp.set_formula(cxp_cmp_tot_row, 8, f'SUM(H{cxp_start}:H{cxp_end})', data['resumen']['cxp_compras_usd'], STYLE_BAD_USD)
        sh_cmp.set_formula(cxp_cmp_tot_row, 9, f'SUM(I{cxp_start}:I{cxp_end})', data['resumen']['cxp_compras_c'], STYLE_BAD_NIO)
    else:
        sh_cmp.set(cxp_cmp_tot_row, 8, 0, STYLE_BAD_USD)
        sh_cmp.set(cxp_cmp_tot_row, 9, 0, STYLE_BAD_NIO)
    sh_cmp.set_row_height(cxp_cmp_tot_row, 23)

    # Tabla 4: Mercadería en Tránsito al Cierre (Activo)
    tr_sec_r = cxp_cmp_tot_row + 3
    sh_cmp.set(tr_sec_r, 1, f'4. MERCADERÍA EN TRÁNSITO AL {data.get("fecha_corte", periodo)} (ACTIVO PENDIENTE DE INGRESAR A INVENTARIO)', STYLE_SECTION)
    sh_cmp.merge(tr_sec_r, 1, tr_sec_r, 7, STYLE_SECTION)
    tr_hdr_r = tr_sec_r + 1
    for idx, h in enumerate(['Código', 'Fecha Compra', 'Proveedor', 'Concepto', 'Estado Pago', 'Valor en Tránsito ($)', 'Valor en Tránsito (C$)'], start=1):
        sh_cmp.set(tr_hdr_r, idx, h, STYLE_TH)
    tr_start = tr_hdr_r + 1
    tr_list = data.get('mercaderia_transito', [])
    for i, tr in enumerate(tr_list):
        r = tr_start + i
        z = (i % 2 == 1)
        sh_cmp.set(r, 1, tr['codigo'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
        sh_cmp.set(r, 2, tr['fecha_compra'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
        sh_cmp.set(r, 3, tr['proveedor'], STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
        sh_cmp.set(r, 4, tr['concepto'], STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
        sh_cmp.set(r, 5, tr['estado_pago'].upper(), STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
        sh_cmp.set(r, 6, tr['monto_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
        sh_cmp.set_formula(r, 7, f'F{r}*Reportes!$C$3', tr['monto_c'], STYLE_NIO_ZEBRA if z else STYLE_NIO)

    tr_end = tr_start + len(tr_list) - 1
    tr_tot_row = max(tr_start, tr_end + 1)
    if not tr_list:
        sh_cmp.set(tr_start, 1, 'Sin mercadería en tránsito al cierre del mes.', STYLE_SUBTITLE)
        sh_cmp.merge(tr_start, 1, tr_start, 7, STYLE_SUBTITLE)
        tr_tot_row = tr_start + 1

    sh_cmp.set(tr_tot_row, 1, 'TOTAL MERCADERÍA EN TRÁNSITO (ACTIVO)', STYLE_TOT_LABEL)
    sh_cmp.merge(tr_tot_row, 1, tr_tot_row, 5, STYLE_TOT_LABEL)
    if tr_list:
        sh_cmp.set_formula(tr_tot_row, 6, f'SUM(F{tr_start}:F{tr_end})', data['resumen']['mercaderia_transito_usd'], STYLE_TOT_USD)
        sh_cmp.set_formula(tr_tot_row, 7, f'SUM(G{tr_start}:G{tr_end})', data['resumen']['mercaderia_transito_c'], STYLE_TOT_NIO)
    else:
        sh_cmp.set(tr_tot_row, 6, 0, STYLE_TOT_USD)
        sh_cmp.set(tr_tot_row, 7, 0, STYLE_TOT_NIO)
    sh_cmp.set_row_height(tr_tot_row, 23)

    sh_cmp.set_col_widths({
        1: 13, 2: 13, 3: 22, 4: 22, 5: 34, 6: 12,
        7: 14, 8: 11, 9: 14, 10: 15, 11: 17, 12: 15, 13: 13, 14: 24
    })
    sh_cmp.freeze(row=5)

    # =========================================================================
    # HOJA 4: ENTRADAS / REPOSICIONES DE INVENTARIO
    # =========================================================================
    sh_ent.set(1, 1, f'ENTRADAS Y REPOSICIONES DE INVENTARIO — {periodo}', STYLE_BANNER)
    sh_ent.merge(1, 1, 1, 10, STYLE_BANNER)
    sh_ent.set_row_height(1, 28)

    sh_ent.set(2, 1, f'Ingresos de mercadería registrados en SISCO durante {periodo} (formato equivalente a hoja Entradas de SHINY_SKIN_2026)', STYLE_SUBTITLE)
    sh_ent.merge(2, 1, 2, 10, STYLE_SUBTITLE)
    sh_ent.set_row_height(2, 20)

    ent_headers = ['Fecha', 'ID', 'Código', 'Producto', 'Ubicación', 'Cantidad', 'Costo ($)', 'Total entrante ($)', 'Total entrante (C$)', 'Motivo / Ref']
    for idx, h in enumerate(ent_headers, start=1):
        sh_ent.set(4, idx, h, STYLE_TH_TEAL)
    sh_ent.set_row_height(4, 24)

    entradas = data['entradas']
    ent_start_row = 5
    for i, e in enumerate(entradas):
        r = ent_start_row + i
        z = (i % 2 == 1)
        sh_ent.set(r, 1, e['fecha'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
        sh_ent.set(r, 2, e['id_entrada'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
        sh_ent.set(r, 3, e['codigo'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
        sh_ent.set(r, 4, e['producto'], STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
        sh_ent.set(r, 5, e['ubicacion'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
        sh_ent.set(r, 6, e['cantidad'], STYLE_INT_ZEBRA if z else STYLE_INT)
        sh_ent.set(r, 7, e['costo_unit_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
        sh_ent.set_formula(r, 8, f'F{r}*G{r}', e['total_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
        sh_ent.set_formula(r, 9, f'H{r}*Reportes!$C$3', e['total_c'], STYLE_NIO_ZEBRA if z else STYLE_NIO)
        sh_ent.set(r, 10, e['motivo'], STYLE_TEXT_ZEBRA if z else STYLE_TEXT)

    ent_end_row = ent_start_row + len(entradas) - 1
    ent_tot_row = max(ent_start_row, ent_end_row + 1)
    if not entradas:
        sh_ent.set(ent_start_row, 1, 'Sin entradas de inventario registradas en este mes.', STYLE_SUBTITLE)
        sh_ent.merge(ent_start_row, 1, ent_start_row, 10, STYLE_SUBTITLE)
        ent_tot_row = ent_start_row + 1

    sh_ent.set(ent_tot_row, 1, f'TOTAL ENTRADAS {periodo}', STYLE_TOT_LABEL)
    sh_ent.merge(ent_tot_row, 1, ent_tot_row, 5, STYLE_TOT_LABEL)
    if entradas:
        sh_ent.set_formula(ent_tot_row, 6, f'SUM(F{ent_start_row}:F{ent_end_row})', data['resumen']['uds_entradas'], STYLE_TOT_INT)
        sh_ent.set(ent_tot_row, 7, '', STYLE_TOT_LABEL)
        sh_ent.set_formula(ent_tot_row, 8, f'SUM(H{ent_start_row}:H{ent_end_row})', data['resumen']['total_entradas_usd'], STYLE_TOT_USD)
        sh_ent.set_formula(ent_tot_row, 9, f'SUM(I{ent_start_row}:I{ent_end_row})', data['resumen']['total_entradas_c'], STYLE_TOT_NIO)
        sh_ent.auto_filter = f'A4:J{ent_end_row}'
    else:
        sh_ent.set(ent_tot_row, 6, 0, STYLE_TOT_INT)
        sh_ent.set(ent_tot_row, 7, '', STYLE_TOT_LABEL)
        sh_ent.set(ent_tot_row, 8, 0, STYLE_TOT_USD)
        sh_ent.set(ent_tot_row, 9, 0, STYLE_TOT_NIO)
    sh_ent.set(ent_tot_row, 10, '', STYLE_TOT_LABEL)
    sh_ent.set_row_height(ent_tot_row, 23)
    sh_ent.set_col_widths({1: 12, 2: 10, 3: 11, 4: 44, 5: 15, 6: 10, 7: 12, 8: 16, 9: 17, 10: 28})
    sh_ent.freeze(row=4)

    # =========================================================================
    # HOJA 1: REPORTES (Dashboard Ejecutivo de Cierre de Mes)
    # =========================================================================
    sh_rep.set(1, 1, f'SHINY SKIN — CIERRE DE MES: {periodo}', STYLE_BANNER)
    sh_rep.merge(1, 1, 1, 10, STYLE_BANNER)
    sh_rep.set_row_height(1, 30)

    sh_rep.set(2, 1, f'Estado: {estado_lbl} · Generado por SISCO el {fecha_gen} · Valores en USD ($) y Córdobas (C$)', STYLE_SUBTITLE)
    sh_rep.merge(2, 1, 2, 10, STYLE_SUBTITLE)
    sh_rep.set_row_height(2, 20)

    # Fila 3: Parámetros clave (C3 = Tipo de Cambio usado en todas las fórmulas!)
    sh_rep.set(3, 1, 'Tipo de Cambio (C$ / $1):', STYLE_META_LABEL)
    sh_rep.merge(3, 1, 3, 2, STYLE_META_LABEL)
    sh_rep.set(3, 3, tc, STYLE_NIO)
    sh_rep.set(3, 4, 'Com. SHAP (%):', STYLE_META_LABEL)
    sh_rep.set(3, 5, com_shap / 100.0, STYLE_PCT)
    sh_rep.set(3, 6, 'Com. POS Tarjeta (%):', STYLE_META_LABEL)
    sh_rep.set(3, 7, com_pos / 100.0, STYLE_PCT)
    sh_rep.set(3, 8, 'Periodo:', STYLE_META_LABEL)
    sh_rep.set(3, 9, periodo, STYLE_CENTER)
    sh_rep.set(3, 10, estado_lbl, STYLE_CENTER)
    sh_rep.set_row_height(3, 22)

    # ---- Tabla 1: Resumen de Ingresos por Canal (igual al Pivot de Reportes) ----
    sh_rep.set(5, 1, f'RESUMEN DE INGRESOS POR CANAL — {periodo}', STYLE_SECTION)
    sh_rep.merge(5, 1, 5, 8, STYLE_SECTION)
    sh_rep.set_row_height(5, 22)

    can_headers = [
        'Canal / Tienda', 'Suma de CANTIDAD', 'Suma de TOTAL VENTA ($)',
        'Suma de COSTO Total ($)', 'Suma de UTILIDAD ($)', '% UTILIDAD',
        'TOTAL VENTA (C$)', 'UTILIDAD (C$)',
    ]
    for idx, h in enumerate(can_headers, start=1):
        sh_rep.set(6, idx, h, STYLE_TH)
    sh_rep.set_row_height(6, 24)

    can_start = 7
    for idx, c_row in enumerate(data['resumen_canales']):
        r = can_start + idx
        z = (idx % 2 == 1)
        cname = c_row['canal']
        sh_rep.set(r, 1, cname, STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
        if ventas:
            sh_rep.set_formula(r, 2, f'SUMIF(Salidas!$F${sal_start_row}:$F${sal_end_row},A{r},Salidas!$E${sal_start_row}:$E${sal_end_row})', c_row['cantidad'], STYLE_INT_ZEBRA if z else STYLE_INT)
            sh_rep.set_formula(r, 3, f'SUMIF(Salidas!$F${sal_start_row}:$F${sal_end_row},A{r},Salidas!$I${sal_start_row}:$I${sal_end_row})', c_row['total_venta_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_rep.set_formula(r, 4, f'SUMIF(Salidas!$F${sal_start_row}:$F${sal_end_row},A{r},Salidas!$J${sal_start_row}:$J${sal_end_row})', c_row['costo_total_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_rep.set_formula(r, 5, f'C{r}-D{r}', c_row['utilidad_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_rep.set_formula(r, 6, f'IF(D{r}>0,E{r}/D{r},0)', c_row['pct_utilidad'], STYLE_PCT_ZEBRA if z else STYLE_PCT)
            sh_rep.set_formula(r, 7, f'C{r}*$C$3', c_row['total_venta_c'], STYLE_NIO_ZEBRA if z else STYLE_NIO)
            sh_rep.set_formula(r, 8, f'E{r}*$C$3', c_row['utilidad_c'], STYLE_NIO_ZEBRA if z else STYLE_NIO)
        else:
            sh_rep.set(r, 2, 0, STYLE_INT_ZEBRA if z else STYLE_INT)
            sh_rep.set(r, 3, 0, STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_rep.set(r, 4, 0, STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_rep.set(r, 5, 0, STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_rep.set(r, 6, 0, STYLE_PCT_ZEBRA if z else STYLE_PCT)
            sh_rep.set(r, 7, 0, STYLE_NIO_ZEBRA if z else STYLE_NIO)
            sh_rep.set(r, 8, 0, STYLE_NIO_ZEBRA if z else STYLE_NIO)

    can_end = can_start + len(data['resumen_canales']) - 1  # row 8
    can_tot = can_end + 1  # row 9
    sh_rep.set(can_tot, 1, 'Total general', STYLE_TOT_LABEL)
    sh_rep.set_formula(can_tot, 2, f'SUM(B{can_start}:B{can_end})', data['resumen']['cantidad_vendida'], STYLE_TOT_INT)
    sh_rep.set_formula(can_tot, 3, f'SUM(C{can_start}:C{can_end})', data['resumen']['ventas_productos_usd'], STYLE_TOT_USD)
    sh_rep.set_formula(can_tot, 4, f'SUM(D{can_start}:D{can_end})', data['resumen']['costo_ventas_usd'], STYLE_TOT_USD)
    sh_rep.set_formula(can_tot, 5, f'SUM(E{can_start}:E{can_end})', data['resumen']['utilidad_bruta_usd'], STYLE_TOT_USD)
    sh_rep.set_formula(can_tot, 6, f'IF(D{can_tot}>0,E{can_tot}/D{can_tot},0)', data['resumen']['margen_sobre_costo_pct'], STYLE_TOT_PCT)
    sh_rep.set_formula(can_tot, 7, f'SUM(G{can_start}:G{can_end})', data['resumen']['ventas_productos_c'], STYLE_TOT_NIO)
    sh_rep.set_formula(can_tot, 8, f'SUM(H{can_start}:H{can_end})', data['resumen']['utilidad_bruta_c'], STYLE_TOT_NIO)
    sh_rep.set_row_height(can_tot, 23)

    next_after_can = can_tot
    if data['resumen']['envios_cobrados_c'] > 0:
        next_after_can += 1
        env_r = next_after_can
        sh_rep.set(env_r, 1, 'Envíos cobrados a clientes (adicional)', STYLE_SUBTOTAL_LABEL)
        sh_rep.set(env_r, 2, '', STYLE_SUBTOTAL_LABEL)
        sh_rep.set(env_r, 3, data['resumen']['envios_cobrados_usd'], STYLE_SUBTOTAL_USD)
        sh_rep.set(env_r, 4, 0, STYLE_SUBTOTAL_USD)
        sh_rep.set(env_r, 5, '', STYLE_SUBTOTAL_LABEL)
        sh_rep.set(env_r, 6, '', STYLE_SUBTOTAL_LABEL)
        sh_rep.set(env_r, 7, data['resumen']['envios_cobrados_c'], STYLE_SUBTOTAL_NIO)
        sh_rep.set(env_r, 8, '', STYLE_SUBTOTAL_LABEL)

    if data['resumen'].get('comisiones_totales_c', 0) > 0:
        next_after_can += 1
        com_r = next_after_can
        sh_rep.set(com_r, 1, f'Comisiones deducidas (SHAP {com_shap:g}% + POS {com_pos:g}%)', STYLE_SUBTOTAL_LABEL)
        sh_rep.set(com_r, 2, '', STYLE_SUBTOTAL_LABEL)
        sh_rep.set(com_r, 3, -abs(data['resumen']['comisiones_totales_usd']), STYLE_SUBTOTAL_USD)
        sh_rep.set(com_r, 4, f'SHAP: -${data["resumen"]["comisiones_shap_usd"]:.2f}', STYLE_CENTER)
        sh_rep.set(com_r, 5, f'POS: -${data["resumen"]["comisiones_pos_usd"]:.2f}', STYLE_CENTER)
        sh_rep.set(com_r, 6, '', STYLE_SUBTOTAL_LABEL)
        sh_rep.set(com_r, 7, -abs(data['resumen']['comisiones_totales_c']), STYLE_SUBTOTAL_NIO)
        sh_rep.set(com_r, 8, '', STYLE_SUBTOTAL_LABEL)

    # ---- Tabla 2: Resumen por Método de Pago (Cols A-D debajo) ----
    mp_header_r = next_after_can + 2
    sh_rep.set(mp_header_r, 1, f'INGRESOS POR MÉTODO DE PAGO — {periodo}', STYLE_SECTION)
    sh_rep.merge(mp_header_r, 1, mp_header_r, 4, STYLE_SECTION)
    sh_rep.set_row_height(mp_header_r, 22)
    for idx, h in enumerate(['Método de Pago', 'Operaciones', 'Total ($)', 'Total (C$)'], start=1):
        sh_rep.set(mp_header_r + 1, idx, h, STYLE_TH)
    mp_start = mp_header_r + 2
    if data['resumen_metodos']:
        for i, mp in enumerate(data['resumen_metodos']):
            rr = mp_start + i
            z = (i % 2 == 1)
            sh_rep.set(rr, 1, mp['metodo'], STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
            sh_rep.set(rr, 2, mp['operaciones'], STYLE_INT_ZEBRA if z else STYLE_INT)
            sh_rep.set(rr, 3, mp['total_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_rep.set_formula(rr, 4, f'C{rr}*$C$3', mp['total_c'], STYLE_NIO_ZEBRA if z else STYLE_NIO)
        mp_end = mp_start + len(data['resumen_metodos']) - 1
        mp_tot = mp_end + 1
        sh_rep.set(mp_tot, 1, 'Total cobrado', STYLE_TOT_LABEL)
        sh_rep.set_formula(mp_tot, 2, f'SUM(B{mp_start}:B{mp_end})', data['resumen']['operaciones_venta'], STYLE_TOT_INT)
        sh_rep.set_formula(mp_tot, 3, f'SUM(C{mp_start}:C{mp_end})', data['resumen']['ingresos_totales_usd'], STYLE_TOT_USD)
        sh_rep.set_formula(mp_tot, 4, f'SUM(D{mp_start}:D{mp_end})', data['resumen']['ingresos_totales_c'], STYLE_TOT_NIO)
    else:
        sh_rep.set(mp_start, 1, 'Sin cobros en este mes', STYLE_SUBTITLE)
        sh_rep.merge(mp_start, 1, mp_start, 4, STYLE_SUBTITLE)
        mp_tot = mp_start

    # =========================================================================
    # BLOQUE INFERIOR LADO A LADO: GASTOS + UTILIDAD (IZQ) Y CAPITAL (DER)
    # Exactamente igual a la estructura de SHINY_SKIN_2026.xlsx (Reportes R45-R68)
    # =========================================================================
    block_top = mp_tot + 3

    # --- IZQUIERDA (Cols A-D): GASTOS <MES> <AÑO> + UTILIDAD NETA ---
    sh_rep.set(block_top, 1, f'GASTOS {periodo}', STYLE_TH_ROSE)
    sh_rep.merge(block_top, 1, block_top, 4, STYLE_TH_ROSE)
    sh_rep.set_row_height(block_top, 23)

    sh_rep.set(block_top + 1, 1, 'Concepto / Gasto', STYLE_TH)
    sh_rep.set(block_top + 1, 2, 'Categoría', STYLE_TH)
    sh_rep.set(block_top + 1, 3, 'Monto ($)', STYLE_TH)
    sh_rep.set(block_top + 1, 4, 'Monto (C$)', STYLE_TH)

    g_row_start = block_top + 2
    if gastos:
        for i, g in enumerate(gastos):
            rr = g_row_start + i
            z = (i % 2 == 1)
            src_r = gas_start_row + i
            sh_rep.set(rr, 1, g['concepto'], STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
            sh_rep.set(rr, 2, g['categoria_gasto'], STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
            sh_rep.set_formula(rr, 3, f'Gastos!K{src_r}', g['monto_usd'], STYLE_USD_ZEBRA if z else STYLE_USD)
            sh_rep.set_formula(rr, 4, f'Gastos!J{src_r}', g['monto_c'], STYLE_NIO_ZEBRA if z else STYLE_NIO)
        g_row_end = g_row_start + len(gastos) - 1
        g_tot_row = g_row_end + 1
        sh_rep.set(g_tot_row, 1, 'Gastos Operativos (Devengados)', STYLE_BAD_LABEL)
        sh_rep.set(g_tot_row, 2, f'{len(gastos)} reg.', STYLE_BAD_LABEL)
        sh_rep.set_formula(g_tot_row, 3, f'SUM(C{g_row_start}:C{g_row_end})', data['resumen']['gastos_operativos_usd'], STYLE_BAD_USD)
        sh_rep.set_formula(g_tot_row, 4, f'SUM(D{g_row_start}:D{g_row_end})', data['resumen']['gastos_operativos_c'], STYLE_BAD_NIO)
    else:
        sh_rep.set(g_row_start, 1, 'Sin gastos registrados', STYLE_TEXT)
        sh_rep.set(g_row_start, 2, '—', STYLE_CENTER)
        sh_rep.set(g_row_start, 3, 0, STYLE_USD)
        sh_rep.set(g_row_start, 4, 0, STYLE_NIO)
        g_tot_row = g_row_start + 1
        sh_rep.set(g_tot_row, 1, 'Gastos Operativos (Devengados)', STYLE_BAD_LABEL)
        sh_rep.set(g_tot_row, 2, '0 reg.', STYLE_BAD_LABEL)
        sh_rep.set(g_tot_row, 3, 0, STYLE_BAD_USD)
        sh_rep.set(g_tot_row, 4, 0, STYLE_BAD_NIO)
    sh_rep.set_row_height(g_tot_row, 23)

    # Utilidad Bruta por Canal + Utilidad Neta del Mes (Estado de Resultados — Devengo)
    ub_row = g_tot_row + 2
    sh_rep.set(ub_row, 1, 'Utilidad Bruta (Ventas - Costo)', STYLE_SUBTOTAL_LABEL)
    sh_rep.set(ub_row, 2, 'TOTAL', STYLE_SUBTOTAL_LABEL)
    sh_rep.set_formula(ub_row, 3, f'E{can_tot}', data['resumen']['utilidad_bruta_usd'], STYLE_SUBTOTAL_USD)
    sh_rep.set_formula(ub_row, 4, f'H{can_tot}', data['resumen']['utilidad_bruta_c'], STYLE_SUBTOTAL_NIO)

    ub_online_r = ub_row + 1
    sh_rep.set(ub_online_r, 1, '   · En Línea', STYLE_TEXT)
    sh_rep.set(ub_online_r, 2, 'EN LINEA', STYLE_CENTER)
    sh_rep.set_formula(ub_online_r, 3, f'E{can_start}', data['resumen_canales'][0]['utilidad_usd'], STYLE_USD)
    sh_rep.set_formula(ub_online_r, 4, f'H{can_start}', data['resumen_canales'][0]['utilidad_c'], STYLE_NIO)

    ub_tienda_r = ub_row + 2
    sh_rep.set(ub_tienda_r, 1, '   · Tienda / SHAP (Colectivo)', STYLE_TEXT_ZEBRA)
    sh_rep.set(ub_tienda_r, 2, 'TIENDA', STYLE_CENTER_ZEBRA)
    sh_rep.set_formula(ub_tienda_r, 3, f'E{can_start + 1}', data['resumen_canales'][1]['utilidad_usd'], STYLE_USD_ZEBRA)
    sh_rep.set_formula(ub_tienda_r, 4, f'H{can_start + 1}', data['resumen_canales'][1]['utilidad_c'], STYLE_NIO_ZEBRA)

    un_row = ub_row + 3
    is_pos_profit = data['resumen']['utilidad_neta_usd'] >= 0
    sh_rep.set(un_row, 1, f'UTILIDAD NETA {periodo}', STYLE_OK_LABEL if is_pos_profit else STYLE_BAD_LABEL)
    sh_rep.set(un_row, 2, 'DEVENGO', STYLE_OK_LABEL if is_pos_profit else STYLE_BAD_LABEL)
    sh_rep.set_formula(un_row, 3, f'C{ub_row}-C{g_tot_row}', data['resumen']['utilidad_neta_usd'], STYLE_OK_USD if is_pos_profit else STYLE_BAD_USD)
    sh_rep.set_formula(un_row, 4, f'D{ub_row}-D{g_tot_row}', data['resumen']['utilidad_neta_c'], STYLE_OK_NIO if is_pos_profit else STYLE_BAD_NIO)
    sh_rep.set_row_height(un_row, 26)

    # Flujo de Caja Real del Mes (Efectivo cobrado vs desembolsado en el mes)
    fc_hdr = un_row + 2
    sh_rep.set(fc_hdr, 1, f'FLUJO DE CAJA REAL — {periodo}', STYLE_SECTION)
    sh_rep.merge(fc_hdr, 1, fc_hdr, 4, STYLE_SECTION)
    fc_ing = fc_hdr + 1
    sh_rep.set(fc_ing, 1, '(+) Ingresos Cobrados (Ventas + Envíos)', STYLE_TEXT)
    sh_rep.set(fc_ing, 2, 'COBRADO', STYLE_CENTER)
    if data['resumen_metodos']:
        sh_rep.set_formula(fc_ing, 3, f'C{mp_tot}', data['resumen']['ingresos_totales_usd'], STYLE_USD)
        sh_rep.set_formula(fc_ing, 4, f'D{mp_tot}', data['resumen']['ingresos_totales_c'], STYLE_NIO)
    else:
        sh_rep.set(fc_ing, 3, 0, STYLE_USD)
        sh_rep.set(fc_ing, 4, 0, STYLE_NIO)

    fc_gas = fc_hdr + 2
    sh_rep.set(fc_gas, 1, '(-) Gastos Operativos Pagados en el Mes', STYLE_TEXT_ZEBRA)
    sh_rep.set(fc_gas, 2, 'PAGADO', STYLE_CENTER_ZEBRA)
    sh_rep.set(fc_gas, 3, data['resumen']['gastos_pagados_mes_usd'], STYLE_USD_ZEBRA)
    sh_rep.set(fc_gas, 4, data['resumen']['gastos_pagados_mes_c'], STYLE_NIO_ZEBRA)

    fc_cmp = fc_hdr + 3
    sh_rep.set(fc_cmp, 1, '(-) Pagos de Compras / Proveedores', STYLE_TEXT)
    sh_rep.set(fc_cmp, 2, 'COMPRAS', STYLE_CENTER)
    sh_rep.set_formula(fc_cmp, 3, f'{cmp_tab_ref}!I{pay_tot_row}', data['resumen']['pagos_compras_mes_usd'], STYLE_USD)
    sh_rep.set_formula(fc_cmp, 4, f'{cmp_tab_ref}!J{pay_tot_row}', data['resumen']['pagos_compras_mes_c'], STYLE_NIO)

    fc_net = fc_hdr + 4
    is_pos_cash = data['resumen']['flujo_neto_caja_usd'] >= 0
    sh_rep.set(fc_net, 1, f'FLUJO NETO DE CAJA {periodo}', STYLE_OK_LABEL if is_pos_cash else STYLE_BAD_LABEL)
    sh_rep.set(fc_net, 2, 'EFECTIVO', STYLE_OK_LABEL if is_pos_cash else STYLE_BAD_LABEL)
    sh_rep.set_formula(fc_net, 3, f'C{fc_ing}-C{fc_gas}-C{fc_cmp}', data['resumen']['flujo_neto_caja_usd'], STYLE_OK_USD if is_pos_cash else STYLE_BAD_USD)
    sh_rep.set_formula(fc_net, 4, f'D{fc_ing}-D{fc_gas}-D{fc_cmp}', data['resumen']['flujo_neto_caja_c'], STYLE_OK_NIO if is_pos_cash else STYLE_BAD_NIO)
    sh_rep.set_row_height(fc_net, 25)

    # --- DERECHA (Cols F-J): CAPITAL <MES> <AÑO> (ACTIVOS - PASIVOS) ---
    cap = data['capital']
    cap_in = cap['inputs']
    sh_rep.set(block_top, 6, f'CAPITAL / BALANCE {periodo}', STYLE_TH_TEAL)
    sh_rep.merge(block_top, 6, block_top, 10, STYLE_TH_TEAL)

    sh_rep.set(block_top + 1, 6, 'Cuenta / Activo', STYLE_TH)
    sh_rep.set(block_top + 1, 7, 'Monto Original', STYLE_TH)
    sh_rep.set(block_top + 1, 8, 'Saldo ($)', STYLE_TH)
    sh_rep.set(block_top + 1, 9, 'Saldo (C$)', STYLE_TH)
    sh_rep.set(block_top + 1, 10, 'Detalle / Nota', STYLE_TH)

    cap_rows_spec = [
        # (label, orig_val, orig_style, usd_formula_or_val, usd_cached, note)
        ('Inventario Casa', None, STYLE_CENTER, f'={inv_tab_ref}!L{inv_tot_row}', cap['inventario_casa_usd'], f'{data["inventario"]["unidades_casa"]} uds'),
        ('Inventario Tienda (SHAP)', None, STYLE_CENTER, f'={inv_tab_ref}!E{inv_tot_row}', cap['inventario_tienda_usd'], f'{data["inventario"]["unidades_tienda"]} uds'),
        ('Mercadería en Tránsito (Compras)', None, STYLE_CENTER, f'={cmp_tab_ref}!F{tr_tot_row}', cap['mercaderia_transito_usd'], f'{len(tr_list)} pedidos'),
        ('Efectivo (C$)', cap_in['efectivo_c'], STYLE_NIO, '=G{r}/$C$3', cap['efectivo_c_usd'], 'Convertido a USD'),
        ('Efectivo ($)', cap_in['efectivo_usd'], STYLE_USD, '=G{r}', cap_in['efectivo_usd'], 'Caja USD'),
        ('BAC C$', cap_in['bac_c'], STYLE_NIO, '=G{r}/$C$3', cap['bac_c_usd'], 'Cuenta C$'),
        ('BAC $', cap_in['bac_usd'], STYLE_USD, '=G{r}', cap_in['bac_usd'], 'Cuenta USD'),
        ('LAFISE C$', cap_in['lafise_c'], STYLE_NIO, '=G{r}/$C$3', cap['lafise_c_usd'], 'Cuenta C$'),
        ('LAFISE $', cap_in['lafise_usd'], STYLE_USD, '=G{r}', cap_in['lafise_usd'], 'Cuenta USD'),
        ('BANPRO C$', cap_in['banpro_c'], STYLE_NIO, '=G{r}/$C$3', cap['banpro_c_usd'], 'Cuenta C$'),
        ('FICOHSA C$', cap_in['ficohsa_c'], STYLE_NIO, '=G{r}/$C$3', cap['ficohsa_c_usd'], 'Cuenta C$'),
        ('Cuentas por Cobrar Tienda / SHAP', cap_in['cxc_tienda_usd'], STYLE_USD, '=G{r}', cap_in['cxc_tienda_usd'], 'Por liquidar'),
        ('Cuentas por Cobrar Motorizado', cap_in['cxc_motorizado_usd'], STYLE_USD, '=G{r}', cap_in['cxc_motorizado_usd'], 'Entregas'),
        ('Paquetes faltantes / reclamos (Manual)', cap_in['paquetes_faltantes_usd'], STYLE_USD, '=G{r}', cap_in['paquetes_faltantes_usd'], 'Manual'),
        (cap_in['otros_activos_label'] or 'Otros activos', cap_in['otros_activos_usd'], STYLE_USD, '=G{r}', cap_in['otros_activos_usd'], 'Adicional'),
    ]

    cap_start = block_top + 2
    for i, (lbl, orig_v, orig_st, usd_expr, usd_cached, note) in enumerate(cap_rows_spec):
        rr = cap_start + i
        z = (i % 2 == 1)
        sh_rep.set(rr, 6, lbl, STYLE_TEXT_ZEBRA if z else STYLE_TEXT)
        if orig_v is None:
            sh_rep.set(rr, 7, 'Automático', STYLE_CENTER_ZEBRA if z else STYLE_CENTER)
        else:
            st_orig_z = (STYLE_NIO_ZEBRA if orig_st == STYLE_NIO else STYLE_USD_ZEBRA) if z else orig_st
            sh_rep.set(rr, 7, orig_v, st_orig_z)
        f_usd = usd_expr.format(r=rr)
        sh_rep.set_formula(rr, 8, f_usd, usd_cached, STYLE_USD_ZEBRA if z else STYLE_USD)
        sh_rep.set_formula(rr, 9, f'H{rr}*$C$3', round(usd_cached * tc, 2), STYLE_NIO_ZEBRA if z else STYLE_NIO)
        sh_rep.set(rr, 10, note, STYLE_CENTER_ZEBRA if z else STYLE_CENTER)

    cap_assets_end = cap_start + len(cap_rows_spec) - 1

    # Pasivos / Cuentas por Pagar (3 filas contables)
    pasivo_start = cap_assets_end + 1
    sh_rep.set(pasivo_start, 6, '(-) CxP Compras a Proveedores', STYLE_BAD_LABEL)
    sh_rep.set(pasivo_start, 7, 'Automático', STYLE_CENTER)
    sh_rep.set_formula(pasivo_start, 8, f'{cmp_tab_ref}!H{cxp_cmp_tot_row}', cap['cxp_compras_usd'], STYLE_BAD_USD)
    sh_rep.set_formula(pasivo_start, 9, f'H{pasivo_start}*$C$3', cap['cxp_compras_c'], STYLE_BAD_NIO)
    sh_rep.set(pasivo_start, 10, f'{len(cxp_cmp_list)} compras', STYLE_CENTER)

    pasivo_gas_row = pasivo_start + 1
    sh_rep.set(pasivo_gas_row, 6, '(-) CxP Gastos Operativos Pendientes', STYLE_BAD_LABEL)
    sh_rep.set(pasivo_gas_row, 7, 'Automático', STYLE_CENTER)
    sh_rep.set_formula(pasivo_gas_row, 8, f'Gastos!E{cxp_gas_tot_row}', cap['cxp_gastos_usd'], STYLE_BAD_USD)
    sh_rep.set_formula(pasivo_gas_row, 9, f'H{pasivo_gas_row}*$C$3', cap['cxp_gastos_c'], STYLE_BAD_NIO)
    sh_rep.set(pasivo_gas_row, 10, f'{len(cxp_gastos_list)} gastos', STYLE_CENTER)

    pasivo_end = pasivo_start + 2
    sh_rep.set(pasivo_end, 6, '(-) Préstamos / Otros por pagar (Manual)', STYLE_BAD_LABEL)
    sh_rep.set(pasivo_end, 7, cap_in['prestamos_usd'], STYLE_BAD_USD)
    sh_rep.set_formula(pasivo_end, 8, f'G{pasivo_end}', cap['prestamos_manual_usd'], STYLE_BAD_USD)
    sh_rep.set_formula(pasivo_end, 9, f'H{pasivo_end}*$C$3', round(cap['prestamos_manual_usd'] * tc, 2), STYLE_BAD_NIO)
    sh_rep.set(pasivo_end, 10, 'Manual (se resta)', STYLE_CENTER)

    cap_tot_row = pasivo_end + 1
    sh_rep.set(cap_tot_row, 6, f'TOTAL CAPITAL {periodo}', STYLE_CAPITAL_LABEL)
    sh_rep.set(cap_tot_row, 7, '', STYLE_CAPITAL_LABEL)
    sh_rep.set_formula(cap_tot_row, 8, f'SUM(H{cap_start}:H{cap_assets_end})-SUM(H{pasivo_start}:H{pasivo_end})', cap['total_capital_usd'], STYLE_CAPITAL_USD)
    sh_rep.set_formula(cap_tot_row, 9, f'H{cap_tot_row}*$C$3', cap['total_capital_c'], STYLE_CAPITAL_NIO)
    var_txt = ''
    if cap['variacion_usd'] is not None:
        sign = '+' if cap['variacion_usd'] >= 0 else ''
        var_txt = f'{sign}${cap["variacion_usd"]:,.2f} vs {data["prev_mes"]}'
    sh_rep.set(cap_tot_row, 10, var_txt or 'Balance Neto', STYLE_CAPITAL_LABEL)
    sh_rep.set_row_height(cap_tot_row, 26)

    if data['cierre'].get('notas'):
        nota_r = max(fc_net, cap_tot_row) + 2
        sh_rep.set(nota_r, 1, f'Observaciones del Cierre: {data["cierre"]["notas"]}', STYLE_SUBTITLE)
        sh_rep.merge(nota_r, 1, nota_r, 10, STYLE_SUBTITLE)

    sh_rep.set_col_widths({
        1: 30, 2: 16, 3: 18, 4: 18, 5: 16,
        6: 32, 7: 16, 8: 16, 9: 17, 10: 20,
    })
    sh_rep.freeze(row=3)

    return wb.to_bytes()


# =============================================================================
# ENDPOINTS REST DE CIERRE DE MES
# =============================================================================

@closing_bp.route('', methods=['GET'])
@closing_bp.route('/', methods=['GET'])
@admin_required
def get_monthly_closing():
    mes = (request.args.get('mes') or '').strip() or month_ni()
    tc_raw = request.args.get('tipo_cambio')
    com_raw = request.args.get('comision_pos_pct')
    shap_raw = request.args.get('comision_shap_pct')
    tc_override = _safe_float(tc_raw, None) if (tc_raw not in (None, '')) else None
    com_override = _safe_float(com_raw, None) if (com_raw not in (None, '')) else None
    shap_override = _safe_float(shap_raw, None) if (shap_raw not in (None, '')) else None
    try:
        payload = compute_monthly_closing(
            mes,
            tipo_cambio_override=tc_override,
            comision_pos_override=com_override,
            comision_shap_override=shap_override,
        )
        return jsonify(payload), 200
    except ValueError as err:
        return jsonify({'error': str(err)}), 400


@closing_bp.route('/guardar', methods=['POST'])
@admin_required
def save_monthly_closing():
    body = request.get_json(silent=True) or {}
    mes = (body.get('mes') or '').strip() or month_ni()
    if not MES_RE.match(mes):
        return jsonify({'error': 'El mes debe tener formato YYYY-MM (ejemplo: 2026-11).'}), 400

    uid = _extract_uid(get_jwt_identity())
    admin_user = db.session.get(User, uid) if uid else None
    admin_name = admin_user.nombre if admin_user else 'Administradora'

    tipo_cambio = _safe_float(body.get('tipo_cambio'), 37.0)
    if tipo_cambio <= 0:
        return jsonify({'error': 'El tipo de cambio debe ser mayor a 0.'}), 400
    comision_shap_pct = max(0.0, min(25.0, _safe_float(body.get('comision_shap_pct'), 2.0)))
    comision_pos_pct = max(0.0, min(25.0, _safe_float(body.get('comision_pos_pct'), 6.0)))

    estado = (body.get('estado') or 'abierto').strip().lower()
    if estado not in ('abierto', 'cerrado'):
        estado = 'abierto'

    raw_cap = body.get('capital') if isinstance(body.get('capital'), dict) else {}
    clean_cap = dict(DEFAULT_CAPITAL)
    for k, default_v in DEFAULT_CAPITAL.items():
        if k in raw_cap:
            if k == 'otros_activos_label':
                clean_cap[k] = str(raw_cap.get(k) or default_v).strip()[:80] or default_v
            else:
                clean_cap[k] = round(_safe_float(raw_cap.get(k), 0.0), 2)

    notas = str(body.get('notas') or '').strip()[:1000]

    row = MonthlyClosing.query.filter_by(mes=mes).first()
    if not row:
        row = MonthlyClosing(mes=mes)
        db.session.add(row)

    row.tipo_cambio = round(tipo_cambio, 4)
    row.comision_shap_pct = round(comision_shap_pct, 4)
    row.comision_pos_pct = round(comision_pos_pct, 4)
    row.capital_json = json.dumps(clean_cap, ensure_ascii=False)
    row.notas = notas
    row.estado = estado
    if estado == 'cerrado':
        row.cerrado_por = admin_name
        row.cerrado_at = now_ni_naive()

    db.session.flush()

    # Calcular y almacenar resumen instantáneo en snapshot_json (útil para historial y comparativa mes anterior)
    computed = compute_monthly_closing(
        mes,
        tipo_cambio_override=row.tipo_cambio,
        comision_pos_override=row.comision_pos_pct,
        comision_shap_override=row.comision_shap_pct,
    )
    snap = {
        'periodo_label': computed['periodo_label'],
        'cantidad_vendida': computed['resumen']['cantidad_vendida'],
        'operaciones_venta': computed['resumen']['operaciones_venta'],
        'ventas_productos_c': computed['resumen']['ventas_productos_c'],
        'ventas_productos_usd': computed['resumen']['ventas_productos_usd'],
        'ingresos_totales_c': computed['resumen']['ingresos_totales_c'],
        'ingresos_totales_usd': computed['resumen']['ingresos_totales_usd'],
        'costo_ventas_usd': computed['resumen']['costo_ventas_usd'],
        'utilidad_bruta_c': computed['resumen']['utilidad_bruta_c'],
        'utilidad_bruta_usd': computed['resumen']['utilidad_bruta_usd'],
        'gastos_operativos_c': computed['resumen']['gastos_operativos_c'],
        'gastos_operativos_usd': computed['resumen']['gastos_operativos_usd'],
        'utilidad_neta_c': computed['resumen']['utilidad_neta_c'],
        'utilidad_neta_usd': computed['resumen']['utilidad_neta_usd'],
        'compras_mes_usd': computed['resumen']['compras_mes_usd'],
        'pagos_compras_mes_usd': computed['resumen']['pagos_compras_mes_usd'],
        'flujo_neto_caja_usd': computed['resumen']['flujo_neto_caja_usd'],
        'cxp_total_usd': computed['resumen']['cxp_total_usd'],
        'mercaderia_transito_usd': computed['resumen']['mercaderia_transito_usd'],
        'inventario_tienda_usd': computed['inventario']['valor_tienda_usd'],
        'inventario_casa_usd': computed['inventario']['valor_casa_usd'],
        'total_capital_usd': computed['capital']['total_capital_usd'],
        'total_capital_c': computed['capital']['total_capital_c'],
    }
    row.snapshot_json = json.dumps(snap, ensure_ascii=False)
    db.session.commit()

    refreshed = compute_monthly_closing(
        mes,
        tipo_cambio_override=row.tipo_cambio,
        comision_pos_override=row.comision_pos_pct,
        comision_shap_override=row.comision_shap_pct,
    )
    msg = f'Cierre de mes {refreshed["periodo_label"]} cerrado y guardado.' if estado == 'cerrado' else f'Borrador de cierre {refreshed["periodo_label"]} guardado.'
    return jsonify({'mensaje': msg, 'data': refreshed}), 200


@closing_bp.route('/historial', methods=['GET'])
@admin_required
def get_closing_history():
    rows = MonthlyClosing.query.order_by(MonthlyClosing.mes.desc()).limit(36).all()
    return jsonify([r.to_dict() for r in rows]), 200


@closing_bp.route('/excel', methods=['GET'])
def download_closing_excel():
    user, code = _get_admin_from_header_or_query()
    if code == 401:
        return jsonify({'error': 'Debes iniciar sesión como Administrador para exportar el Cierre de Mes.'}), 401
    if code == 403 or not user:
        return jsonify({'error': 'Esta función requiere permisos de Administrador.'}), 403

    mes = (request.args.get('mes') or '').strip() or month_ni()
    tc_raw = request.args.get('tipo_cambio')
    com_raw = request.args.get('comision_pos_pct')
    shap_raw = request.args.get('comision_shap_pct')
    tc_override = _safe_float(tc_raw, None) if (tc_raw not in (None, '')) else None
    com_override = _safe_float(com_raw, None) if (com_raw not in (None, '')) else None
    shap_override = _safe_float(shap_raw, None) if (shap_raw not in (None, '')) else None

    try:
        data = compute_monthly_closing(
            mes,
            tipo_cambio_override=tc_override,
            comision_pos_override=com_override,
            comision_shap_override=shap_override,
        )
    except ValueError as err:
        return jsonify({'error': str(err)}), 400

    xlsx_bytes = build_closing_excel(data)
    safe_mes = mes.replace('-', '_')
    filename = f'SHINY_SKIN_CIERRE_{safe_mes}_{data["mes_nombre"]}.xlsx'
    return Response(
        xlsx_bytes,
        status=200,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={
            'Content-Disposition': f'attachment; filename="{filename}"',
            'Cache-Control': 'no-store',
        },
    )
