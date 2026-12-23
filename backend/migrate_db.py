from datetime import datetime
import json
import re
from sqlalchemy import inspect, text
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, Product, Category, Motorizado, User, Expense, SystemState, MonthlyClosing, Invoice, InventoryMovement
from catalog_data import (
    CATALOG_VERSION, CATALOG_MEDIA_VERSION, CATALOG_STOCK_SYNC_VERSION,
    CATALOG_CODES_SYNC_VERSION
)
from christmas_combos_data import CATALOG_HOLIDAY_SYNC_VERSION
from combo_service import COMBO_BOM_SYNC_VERSION, reconcile_historical_combo_sales


SCHEMA_MIGRATIONS_VERSION = '2026-schema-v5'
DATA_MIGRATIONS_VERSION = '2026-data-v14'
DEC2026_ONLINE_INVOICES_FIX_VERSION = '2026-dec-online-5fac-v1'
DEC2026_ONLINE_INVOICE_NUMBERS = (
    'FAC-202612-3209',  # 2026-12-17 Dalia Gonzalez
    'FAC-202612-7827',  # 2026-12-17 Nahomy
    'FAC-202612-2610',  # 2026-12-10 Ruth Chavarria
    'FAC-202612-8857',  # 2026-12-01 Jennifer Garcia
    'FAC-202612-7600',  # 2026-12-01 Jennifer Garcia
)
DEC2026_INVOICE_DATES_FIX_VERSION = '2026-dec-dates-2fac-v1'
DEC2026_INVOICE_DATES_FIX_MAP = {
    'FAC-202612-5916': (2026, 12, 17),  # SS102 Biodance Mask (17/12)
    'FAC-202612-0092': (2026, 12, 17),  # LM129 e.l.f. Instant Lift Brow (17/12)
}


def run_schema_migrations() -> bool:
    """
    Agrega de forma segura columnas nuevas a tablas existentes (SQLite y PostgreSQL)
    y amplía products.tono a TEXT en PostgreSQL para soportar listas completas de tonos.
    """
    try:
        st_schema = db.session.get(SystemState, 'schema_migrations_version')
        if st_schema and st_schema.value == SCHEMA_MIGRATIONS_VERSION:
            db.session.remove()
            return True
    except Exception:
        db.session.rollback()
    db.session.remove()

    inspector = inspect(db.engine)
    existing_tables = set(inspector.get_table_names())
    is_pg = db.engine.dialect.name == 'postgresql'

    alter_map = {
        'users': [
            ('username', 'VARCHAR(50)'),
            ('ultimo_acceso', 'TIMESTAMP'),
            ('pos_pin_hash', 'VARCHAR(255)'),
            ('pos_pin_enabled', 'BOOLEAN DEFAULT FALSE'),
            ('puntos_saldo', 'INTEGER DEFAULT 0'),
            ('puntos_acumulados', 'INTEGER DEFAULT 0'),
        ],
        'categories': [
            ('linea', 'VARCHAR(30)'),
        ],
        'products': [
            ('codigo', 'VARCHAR(50)'),
            ('tamano', 'VARCHAR(50)'),
            ('tono', 'TEXT'),
            ('fecha_vencimiento', 'VARCHAR(20)'),
            ('porcentaje_ganancia', 'FLOAT DEFAULT 0'),
            ('stock_fisico', 'INTEGER DEFAULT 0'),
            ('stock_online', 'INTEGER DEFAULT 0'),
            ('imagenes_tonos', 'TEXT'),
            ('stock_tonos', 'TEXT'),
            ('codigos_tonos', 'TEXT'),
        ],
        'inventory_movements': [
            ('ubicacion', "VARCHAR(20) DEFAULT 'online'"),
            ('moneda', 'VARCHAR(10)'),
            ('costo_original', 'FLOAT'),
            ('tipo_cambio', 'FLOAT'),
            ('costo_unitario_c', 'FLOAT'),
            ('costo_total_c', 'FLOAT'),
            ('lot_id', 'INTEGER'),
        ],
        'order_items': [
            ('costo_unitario_c', 'FLOAT'),
            ('costo_total_c', 'FLOAT'),
            ('costo_lotes_json', 'TEXT'),
        ],
        'invoice_items': [
            ('costo_unitario_c', 'FLOAT'),
            ('costo_total_c', 'FLOAT'),
            ('costo_lotes_json', 'TEXT'),
        ],
        'orders': [
            ('client_id', 'INTEGER'),
            ('motorizado_id', 'INTEGER'),
            ('metodo_entrega', "VARCHAR(20) DEFAULT 'domicilio'"),
            ('costo_envio', 'FLOAT DEFAULT 0'),
            ('monto_pago_cliente', 'FLOAT'),
            ('cambio_entregar', 'FLOAT DEFAULT 0'),
            ('fecha_entrega', 'TIMESTAMP'),
            ('puntos_usados', 'INTEGER DEFAULT 0'),
            ('descuento_puntos', 'FLOAT DEFAULT 0'),
            ('puntos_ganados', 'INTEGER DEFAULT 0'),
            ('puntos_acreditados', 'BOOLEAN DEFAULT FALSE'),
            ('last_push_reminder_at', 'TIMESTAMP'),
            ('push_reminders_sent', 'INTEGER DEFAULT 0'),
        ],
        'invoices': [
            ('client_id', 'INTEGER'),
            ('cliente_user_id', 'INTEGER'),
            ('user_id', 'INTEGER'),
            ('telefono_cliente', 'VARCHAR(25)'),
            ('canal', "VARCHAR(20) DEFAULT 'colectivo'"),
            ('tipo_descuento', "VARCHAR(15) DEFAULT 'monto'"),
            ('metodo_pago', "VARCHAR(30) DEFAULT 'efectivo'"),
            ('monto_recibido', 'FLOAT'),
            ('cambio', 'FLOAT DEFAULT 0'),
            ('motivo_anulacion', 'VARCHAR(200)'),
            ('puntos_usados', 'INTEGER DEFAULT 0'),
            ('descuento_puntos', 'FLOAT DEFAULT 0'),
            ('puntos_ganados', 'INTEGER DEFAULT 0'),
            ('puntos_acreditados', 'BOOLEAN DEFAULT FALSE'),
            ('last_push_reminder_at', 'TIMESTAMP'),
            ('push_reminders_sent', 'INTEGER DEFAULT 0'),
        ],
        'loyalty_config': [
            ('puntos_bienvenida', 'INTEGER DEFAULT 100'),
        ],
        'expenses': [
            ('proveedor', 'VARCHAR(120)'),
            ('moneda', "VARCHAR(10) DEFAULT 'NIO'"),
            ('monto_original', 'FLOAT'),
            ('tipo_cambio', 'FLOAT DEFAULT 37.0'),
            ('monto_usd', 'FLOAT'),
            ('estado_pago', "VARCHAR(20) DEFAULT 'pagado'"),
            ('fecha_pago', 'VARCHAR(20)'),
            ('metodo_pago', "VARCHAR(40) DEFAULT 'efectivo'"),
        ],
        'purchases': [
            ('codigo', 'VARCHAR(25)'),
            ('tipo_compra', "VARCHAR(30) DEFAULT 'MERCADERIA'"),
            ('categoria_gasto', 'VARCHAR(30)'),
            ('referencia', 'VARCHAR(100)'),
            ('moneda', "VARCHAR(10) DEFAULT 'USD'"),
            ('monto_original', 'FLOAT DEFAULT 0'),
            ('tipo_cambio', 'FLOAT DEFAULT 37.0'),
            ('monto_c', 'FLOAT DEFAULT 0'),
            ('monto_usd', 'FLOAT DEFAULT 0'),
            ('fecha_vencimiento', 'VARCHAR(20)'),
            ('estado_pago', "VARCHAR(20) DEFAULT 'pendiente'"),
            ('fecha_pago', 'VARCHAR(20)'),
            ('monto_pagado_c', 'FLOAT DEFAULT 0'),
            ('monto_pagado_usd', 'FLOAT DEFAULT 0'),
            ('saldo_pendiente_c', 'FLOAT DEFAULT 0'),
            ('saldo_pendiente_usd', 'FLOAT DEFAULT 0'),
            ('estado_recepcion', "VARCHAR(20) DEFAULT 'en_transito'"),
            ('fecha_recepcion', 'VARCHAR(20)'),
            ('metodo_pago_previsto', "VARCHAR(40) DEFAULT 'tarjeta_credito'"),
            ('notas', 'TEXT'),
            ('user_id', 'INTEGER'),
        ],
        'purchase_payments': [
            ('moneda', "VARCHAR(10) DEFAULT 'USD'"),
            ('monto_original', 'FLOAT DEFAULT 0'),
            ('tipo_cambio', 'FLOAT DEFAULT 37.0'),
            ('monto_c', 'FLOAT DEFAULT 0'),
            ('monto_usd', 'FLOAT DEFAULT 0'),
            ('metodo_pago', "VARCHAR(40) DEFAULT 'transferencia'"),
            ('cuenta_origen', 'VARCHAR(60)'),
            ('referencia', 'VARCHAR(100)'),
            ('notas', 'TEXT'),
            ('user_id', 'INTEGER'),
        ],
        'monthly_closings': [
            ('comision_shap_pct', 'FLOAT DEFAULT 2.0'),
        ],
    }

    # Leer columnas actuales ANTES de abrir transacciones de escritura
    missing_alters = []
    need_widen_tono = False
    for table_name, cols in alter_map.items():
        if table_name not in existing_tables:
            continue
        col_info = {c['name']: c for c in inspector.get_columns(table_name)}
        for col_name, col_type in cols:
            if col_name not in col_info:
                missing_alters.append((table_name, col_name, col_type))
        if is_pg and table_name == 'products' and 'tono' in col_info:
            col_len = getattr(col_info['tono'].get('type'), 'length', None)
            if col_len is not None and col_len < 255:
                need_widen_tono = True

    pending = 0
    for table_name, col_name, col_type in missing_alters:
        try:
            with db.engine.begin() as conn:
                if is_pg:
                    conn.execute(text("SET LOCAL lock_timeout = '3000ms'"))
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS {col_name} {col_type}"))
                else:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}"))
        except Exception as exc:
            pending += 1
            print(f"[MIGRATE] Aviso en {table_name}.{col_name} (se reintentará): {exc}", flush=True)

    if need_widen_tono:
        try:
            with db.engine.begin() as conn:
                conn.execute(text("SET LOCAL lock_timeout = '3000ms'"))
                conn.execute(text("ALTER TABLE products ALTER COLUMN tono TYPE TEXT"))
        except Exception as exc:
            pending += 1
            print(f"[MIGRATE] Aviso ampliando products.tono (se reintentará): {exc}", flush=True)

    if pending == 0:
        try:
            st_schema = db.session.get(SystemState, 'schema_migrations_version')
            if st_schema:
                st_schema.value = SCHEMA_MIGRATIONS_VERSION
            else:
                db.session.add(SystemState(key='schema_migrations_version', value=SCHEMA_MIGRATIONS_VERSION))
            db.session.commit()
        except Exception:
            db.session.rollback()

    return pending == 0


def run_data_migrations():
    """
    Normaliza cuentas base y ejecuta una sola vez la sincronización limpia
    del Catálogo Oficial 2026 (tanto en SQLite local como en PostgreSQL/Render).
    """
    # Fast-path: si todas las versiones de catálogo y datos ya están aplicadas, evitar escaneos completos en cada arranque
    try:
        states = {s.key: s.value for s in SystemState.query.all()}
        if (
            states.get('data_migrations_version') == DATA_MIGRATIONS_VERSION
            and states.get('catalog_sync_version') == CATALOG_VERSION
            and states.get('catalog_media_version') == CATALOG_MEDIA_VERSION
            and states.get('catalog_stock_sync_version') == CATALOG_STOCK_SYNC_VERSION
            and states.get('catalog_holiday_sync_version') == CATALOG_HOLIDAY_SYNC_VERSION
            and states.get('catalog_codes_sync_version') == CATALOG_CODES_SYNC_VERSION
            and states.get('combo_bom_sync_version') == COMBO_BOM_SYNC_VERSION
            and states.get('dec2026_online_invoices_fix_version') == DEC2026_ONLINE_INVOICES_FIX_VERSION
            and states.get('dec2026_invoice_dates_fix_version') == DEC2026_INVOICE_DATES_FIX_VERSION
        ):
            return
    except Exception:
        db.session.rollback()
    # 1. Asignar usernames iniciales únicos si faltan y normalizar correos heredados (.com -> .ni)
    used_usernames = {u.username.lower() for u in User.query.all() if u.username}
    for u in User.query.all():
        if not u.username and u.email:
            base = u.email.split('@')[0].lower()
            candidate = base
            suffix = 1
            while candidate in used_usernames:
                candidate = f'{base}{suffix}'
                suffix += 1
            u.username = candidate
            used_usernames.add(candidate)

    legacy_admin = User.query.filter(db.func.lower(User.email) == 'admin@shinyskin.com').first()
    if legacy_admin and not User.query.filter(db.func.lower(User.email) == 'admin@shinyskin.ni').first():
        legacy_admin.email = 'admin@shinyskin.ni'
        legacy_admin.username = 'admin'

    legacy_vend = User.query.filter(db.func.lower(User.email) == 'vendedor@shinyskin.com').first()
    if legacy_vend and not User.query.filter(db.func.lower(User.email) == 'ventas@shinyskin.ni').first():
        legacy_vend.email = 'ventas@shinyskin.ni'
        if not User.query.filter(db.func.lower(User.username) == 'ventas', User.id != legacy_vend.id).first():
            legacy_vend.username = 'ventas'
        if check_password_hash(legacy_vend.password_hash, 'vendedor123'):
            legacy_vend.password_hash = generate_password_hash('ventas123')

    # 2. Sincronización automática única hacia el Catálogo Oficial 2026 (local + Render/PostgreSQL)
    sync_state = db.session.get(SystemState, 'catalog_sync_version')
    if not sync_state or sync_state.value != CATALOG_VERSION:
        from seed import replace_catalog_with_official_2026
        replace_catalog_with_official_2026(clean_demo_transactions=True)

    # 2b. Sincronización no destructiva de fotos HD + imágenes por tono (local + Render/PostgreSQL)
    media_state = db.session.get(SystemState, 'catalog_media_version')
    if not media_state or media_state.value != CATALOG_MEDIA_VERSION:
        from seed import sync_catalog_media_urls
        sync_catalog_media_urls()

    # 2c. Sincronización no destructiva del inventario real de Noviembre 2026 (SHAP/CASA, stock por tono, costos y 9 SKUs nuevos)
    stock_state = db.session.get(SystemState, 'catalog_stock_sync_version')
    if not stock_state or stock_state.value != CATALOG_STOCK_SYNC_VERSION:
        from seed import sync_november_inventory
        sync_november_inventory()

    # 2d. Sincronización no destructiva de los 34 Combos Navideños oficiales
    holiday_state = db.session.get(SystemState, 'catalog_holiday_sync_version')
    if not holiday_state or holiday_state.value != CATALOG_HOLIDAY_SYNC_VERSION:
        from seed import sync_christmas_combos
        sync_christmas_combos()

    # 2e. Sincronización no destructiva de códigos oficiales de producto (Excel SHINY SKIN 2026: SS### / LM###)
    codes_state = db.session.get(SystemState, 'catalog_codes_sync_version')
    if not codes_state or codes_state.value != CATALOG_CODES_SYNC_VERSION:
        from seed import sync_product_excel_codes
        sync_product_excel_codes()

    # 3. Asegurar línea en categorías (Skincare, Makeup, Selfcare, Navidad)
    skincare_cat = Category.query.filter_by(nombre='Skincare').first()
    makeup_cat = Category.query.filter_by(nombre='Makeup').first()
    selfcare_cat = Category.query.filter_by(nombre='Selfcare').first()
    navidad_cat = Category.query.filter_by(nombre='Navidad').first()
    for cat in Category.query.all():
        if not cat.linea:
            if cat.nombre in ('Navidad', 'Combos Navideños', 'Combos Skincare', 'Combos Makeup', 'Combos Self-Care'):
                cat.linea = 'Navidad'
            elif cat.nombre in ('Skincare', 'Limpiadores', 'Sueros & Esencias', 'Hidratantes & Cremas', 'Protectores Solares', 'Mascarillas', 'Mascarillas & Parches', 'Tónicos', 'Sets & Kits'):
                cat.linea = 'Skincare'
            elif cat.nombre in ('Makeup', 'Labios', 'Rostro', 'Cejas & Ojos', 'Brochas & Accesorios'):
                cat.linea = 'Makeup'
            elif cat.nombre in ('Selfcare', 'Cuidado Capilar', 'Fragancias & Mists', 'Exfoliantes Corporales', 'Cremas Corporales'):
                cat.linea = 'Selfcare'
            elif navidad_cat and cat.parent_id == navidad_cat.id:
                cat.linea = 'Navidad'
            elif skincare_cat and cat.parent_id == skincare_cat.id:
                cat.linea = 'Skincare'
            elif makeup_cat and cat.parent_id == makeup_cat.id:
                cat.linea = 'Makeup'
            elif selfcare_cat and cat.parent_id == selfcare_cat.id:
                cat.linea = 'Selfcare'

    # 4. Sincronizar stock dual, SKUs vacíos y porcentaje de ganancia
    for p in Product.query.all():
        if p.sku is None or p.sku.strip() == '':
            p.sku = f'SS-PRD-{str(p.id).zfill(3)}'
        total_st = int(p.stock or 0)
        fis_st = int(p.stock_fisico or 0)
        onl_st = int(p.stock_online or 0)
        if total_st > 0 and (fis_st + onl_st) == 0:
            p.stock_fisico = total_st // 2
            p.stock_online = total_st - p.stock_fisico
        else:
            p.sync_stock()

        if p.precio_costo and p.precio_costo > 0 and (not p.porcentaje_ganancia or p.porcentaje_ganancia == 0):
            p.porcentaje_ganancia = round(((p.precio_venta - p.precio_costo) / p.precio_costo) * 100, 1)

    # 5. Asegurar motorizados base si la tabla está vacía
    if Motorizado.query.count() == 0:
        db.session.add_all([
            Motorizado(nombre='Carlos Mendoza', telefono='505-8812-3456', empresa='Mandaditos Express Managua', activo=True),
            Motorizado(nombre='Luis Hernández', telefono='505-8745-9012', empresa='Delivery Rápido NI', activo=True),
            Motorizado(nombre='Javier Rivas', telefono='505-8633-7890', empresa='CargoTrans Departamental', activo=True),
        ])

    # 6. Inicialización única de configuración y PIN inicial del POS Colectivo
    col_cfg = db.session.get(SystemState, 'colectivo_config')
    if not col_cfg:
        col_cfg = SystemState(
            key='colectivo_config',
            value=json.dumps({
                'activo': True,
                'permitir_descuentos': True,
                'max_descuento_pct': 20.0,
                'ver_ventas_hoy': False,
            }, ensure_ascii=False)
        )
        db.session.add(col_cfg)
    col_disc_mig = db.session.get(SystemState, 'colectivo_discounts_enabled_v1')
    if not col_disc_mig:
        try:
            parsed_cfg = json.loads(col_cfg.value or '{}') if col_cfg else {}
            if not isinstance(parsed_cfg, dict):
                parsed_cfg = {}
            parsed_cfg['permitir_descuentos'] = True
            if float(parsed_cfg.get('max_descuento_pct', 10.0)) <= 10.0:
                parsed_cfg['max_descuento_pct'] = 20.0
            col_cfg.value = json.dumps(parsed_cfg, ensure_ascii=False)
        except Exception:
            pass
        db.session.add(SystemState(key='colectivo_discounts_enabled_v1', value='done'))
    col_seed = db.session.get(SystemState, 'colectivo_pos_seed_v1')
    if not col_seed:
        has_any_pin = User.query.filter(User.pos_pin_hash.isnot(None)).first()
        if not has_any_pin:
            default_seller = User.query.filter_by(rol='vendedor', activo=True).order_by(User.id.asc()).first()
            if default_seller:
                default_seller.pos_pin_hash = generate_password_hash('2026')
                default_seller.pos_pin_enabled = True
        db.session.add(SystemState(key='colectivo_pos_seed_v1', value='done'))

    # 7. Normalización multimoneda y control de pago en gastos operativos heredados
    legacy_usd_re = re.compile(r'Ingresado en USD \(\$([0-9]+(?:\.[0-9]+)?)\s*@\s*C\$([0-9]+(?:\.[0-9]+)?)\)')
    for g in Expense.query.all():
        changed = False
        if not g.moneda:
            g.moneda = 'NIO'
            changed = True
        if not g.tipo_cambio or float(g.tipo_cambio or 0) <= 0:
            g.tipo_cambio = 37.0
            changed = True
        if g.monto_original is None or g.monto_usd is None:
            m_usd_note = legacy_usd_re.search(g.notas or '')
            if m_usd_note:
                orig_u = round(float(m_usd_note.group(1)), 2)
                tc_u = round(float(m_usd_note.group(2)), 4) or 37.0
                g.moneda = 'USD'
                g.monto_original = orig_u
                g.tipo_cambio = tc_u
                g.monto_usd = orig_u
                g.monto = round(orig_u * tc_u, 2)
            else:
                tc_cur = float(g.tipo_cambio or 37.0)
                if (g.moneda or 'NIO').upper() == 'USD':
                    orig_u = round(float(g.monto or 0) / tc_cur, 2)
                    g.monto_original = orig_u
                    g.monto_usd = orig_u
                else:
                    g.moneda = 'NIO'
                    g.monto_original = round(float(g.monto or 0), 2)
                    g.monto_usd = round(float(g.monto or 0) / tc_cur, 2)
            changed = True
        if not g.estado_pago:
            g.estado_pago = 'pagado'
            changed = True
        if g.estado_pago == 'pagado' and not g.fecha_pago:
            g.fecha_pago = g.fecha
            changed = True
        if not g.metodo_pago:
            g.metodo_pago = 'efectivo'
            changed = True
        if changed:
            db.session.add(g)

    # 8. Inicialización única de comisiones por defecto en Cierre de Mes (2% SHAP + 6% POS Tarjeta) para cierres abiertos
    cierre_comm_mig = db.session.get(SystemState, 'cierre_shap_pos_defaults_v1')
    if not cierre_comm_mig:
        for mc in MonthlyClosing.query.all():
            if mc.comision_shap_pct is None:
                mc.comision_shap_pct = 2.0
            if (mc.estado or 'abierto') == 'abierto' and float(mc.comision_pos_pct or 0.0) == 0.0:
                mc.comision_pos_pct = 6.0
        db.session.add(SystemState(key='cierre_shap_pos_defaults_v1', value='done'))

    # 8b. Reclasificación única de 5 facturas de Diciembre 2026 que fueron ventas Online y quedaron como Colectivo (SHAP)
    online_fix_st = db.session.get(SystemState, 'dec2026_online_invoices_fix_version')
    if not online_fix_st or online_fix_st.value != DEC2026_ONLINE_INVOICES_FIX_VERSION:
        invs_to_fix = Invoice.query.filter(
            Invoice.numero_factura.in_(DEC2026_ONLINE_INVOICE_NUMBERS)
        ).all()
        for inv in invs_to_fix:
            if inv.estado != 'anulada' and (inv.canal or 'colectivo').strip().lower() != 'online':
                inv.canal = 'online'
                db.session.add(inv)
        if online_fix_st:
            online_fix_st.value = DEC2026_ONLINE_INVOICES_FIX_VERSION
        else:
            db.session.add(SystemState(
                key='dec2026_online_invoices_fix_version',
                value=DEC2026_ONLINE_INVOICES_FIX_VERSION,
            ))

    # 8c. Corrección única de fecha (22/12 -> 17/12) en las 2 facturas SHAP ingresadas hoy
    dates_fix_st = db.session.get(SystemState, 'dec2026_invoice_dates_fix_version')
    if not dates_fix_st or dates_fix_st.value != DEC2026_INVOICE_DATES_FIX_VERSION:
        invs_dates = Invoice.query.filter(
            Invoice.numero_factura.in_(tuple(DEC2026_INVOICE_DATES_FIX_MAP.keys()))
        ).all()
        for inv in invs_dates:
            if inv.estado == 'anulada':
                continue
            y, m, d = DEC2026_INVOICE_DATES_FIX_MAP[inv.numero_factura]
            new_dt = inv.fecha.replace(year=y, month=m, day=d) if inv.fecha else datetime(y, m, d, 12, 0, 0)
            inv.fecha = new_dt
            db.session.add(inv)
            movs = InventoryMovement.query.filter(
                InventoryMovement.tipo == 'venta',
                InventoryMovement.motivo.ilike(f'%{inv.numero_factura}%'),
            ).all()
            for mv in movs:
                mv.fecha = new_dt
                db.session.add(mv)
        if dates_fix_st:
            dates_fix_st.value = DEC2026_INVOICE_DATES_FIX_VERSION
        else:
            db.session.add(SystemState(
                key='dec2026_invoice_dates_fix_version',
                value=DEC2026_INVOICE_DATES_FIX_VERSION,
            ))

    st_data = db.session.get(SystemState, 'data_migrations_version')
    if st_data:
        st_data.value = DATA_MIGRATIONS_VERSION
    else:
        db.session.add(SystemState(key='data_migrations_version', value=DATA_MIGRATIONS_VERSION))

    db.session.commit()

    # 9. Conciliación retroactiva única de combos ya vendidos y sincronización de los 44 combos con componentes reales
    reconcile_historical_combo_sales(force=False)


def run_migrations():
    """Compatibilidad: ejecuta migración de esquema y normalización de datos."""
    run_schema_migrations()
    run_data_migrations()
