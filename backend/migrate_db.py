from datetime import datetime
import json
import re
from sqlalchemy import inspect, text
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, Product, Category, Motorizado, User, Expense, SystemState, MonthlyClosing, Invoice, InvoiceItem, InventoryMovement, StorePromotion
from catalog_data import (
    CATALOG_VERSION, CATALOG_MEDIA_VERSION, CATALOG_STOCK_SYNC_VERSION,
    CATALOG_CODES_SYNC_VERSION
)
from christmas_combos_data import CATALOG_HOLIDAY_SYNC_VERSION
from combo_service import COMBO_BOM_SYNC_VERSION, reconcile_historical_combo_sales, sync_all_combo_stocks
from fifo_service import consume_fifo_lots, restore_fifo_lots, transfer_fifo_lots, sync_product_cost_from_lots


SCHEMA_MIGRATIONS_VERSION = '2026-schema-v6'
DATA_MIGRATIONS_VERSION = '2026-data-v18'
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
DEC2026_SHAP_PENDING_HOLDS_VERSION = '2026-dec-shap-pending-43u-v1'
# 35 productos (43 unidades) faltantes en vitrina SHAP el 23/12/2026 puestos en estado 'emitida' (pendiente confirmación corte SHAP 19/12–23/12)
# Formato: (codigo, sku, tono_o_vacio, cantidad)
DEC2026_SHAP_PENDING_ITEMS = (
    ('SS065', 'SKN-BOJ-002', '', 2),
    ('SS102', 'SKN-BDC-001', '', 3),
    ('SS019', 'SKN-BDM-002', '', 1),
    ('SS026', 'SKN-CSX-001', '', 3),
    ('SS106', 'SKN-DRA-001', '', 1),
    ('SS112', 'SKN-DRA-002', '', 2),
    ('SS070', 'SKN-ELZ-001', '', 1),
    ('SS016', 'SKN-EUC-001', '', 1),
    ('SS124', 'SKN-JMS-001', '', 1),
    ('SS149', 'SKN-MDC-005', '', 1),
    ('SS104', 'SKN-S14-014', '', 2),
    ('SS084', 'SKN-S14-007', '', 1),
    ('SS071', 'SKN-S14-003', '', 1),
    ('SS098', 'SKN-S14-006', '', 1),
    ('SS090', 'SKN-S14-017', '', 1),
    ('SS148', 'SKN-S14-009', '', 2),
    ('SS025', 'SKN-ORD-002', '', 1),
    ('SS004', 'SKN-ORD-008', '', 1),
    ('SS030', 'SKN-ORD-013', '', 1),
    ('SS056', 'MKP-AQP-001', '', 1),
    ('LM179', 'MKP-0230', '', 1),
    ('LM141', 'MKP-ELF-013', '2 Fair Light', 1),
    ('LM118', 'MKP-ELF-004', 'Mauve Aside', 1),
    ('LM050', 'MKP-ELF-005', 'Pink Quartz', 1),
    ('LM049', 'MKP-ELF-005', 'Rose Envy', 1),
    ('LM155', 'MKP-ELF-011', 'Trufflemaker', 1),
    ('LM007', 'MKP-ELF-001', 'Light Sand', 1),
    ('LM129', 'MKP-ELF-014', '', 1),
    ('LM170', 'MKP-ELF-015', 'Muted Mauve', 1),
    ('LM160', 'MKP-ELF-009', 'Bubblegum & Cherry', 1),
    ('LM130', 'MKP-LOR-002', '', 1),
    ('LM072', 'MKP-MAY-009', '15 Light', 1),
    ('LM066', 'MKP-MAY-005', '', 1),
    ('SS139', 'SLF-EOS-001', 'Fresh & Cozy', 1),
    ('SS094', 'SLF-TRH-001', 'Vanilla', 1),
)
DEC2026_DEC24_RECON_VERSION = '2026-dec24-shap-recon-v1'
# Traslados Casa -> Tienda (SHAP) confirmados al cierre del 24/12/2026: (codigo, sku, tono, stock_fisico_objetivo)
DEC2026_DEC24_TRANSFERS = (
    ('SS019', 'SKN-BDM-002', '', 6),  # Bioderma Sensibio Gel Moussant (200 ml): Casa 9->3, Tienda 0->6
    ('SS143', 'SKN-CRV-014', '', 2),  # CeraVe Moisturizing Cream (19 oz): Casa 2->0, Tienda 0->2
)
# 16 productos (-1 ud c/u) faltantes en conteo físico 24/12 sin venta en Tienda en SISCO -> Pendiente Corte SHAP ('emitida')
# Formato: (codigo, sku, tono_o_vacio, stock_fisico_objetivo_24dic, nota_extra)
DEC2026_DEC24_PENDING_ITEMS = (
    ('LM002', 'MKP-ELF-007', '', 1, ''),
    ('LM004', 'MKP-NYX-001', '08 Status Update', 2, ''),
    ('LM025', 'MKP-ELF-001', 'Fair Warm', 3, ''),
    ('LM078', 'MKP-ETD-001', 'Red Grapefruit Ade', 1, ''),
    ('LM144', 'MKP-OSZ-001', '', 1, ''),
    ('LM162', 'MKP-NYX-006', 'Jelly Filled', 1, ''),
    ('SS002', 'SKN-ORD-005', '', 0, ''),
    ('SS026', 'SKN-CSX-001', '', 6, ''),
    ('SS050', 'SKN-BDM-001', '', 0, ''),
    ('SS060', 'SKN-ORD-015', '', 1, ''),
    ('SS071', 'SKN-S14-003', '', 2, ''),
    ('SS102', 'SKN-BDC-001', '', 15, ''),
    ('SS105', 'SKN-OTD-001', '', 3, ''),
    ('SS126', 'SKN-S14-018', '', 0, ''),
    ('SS134', 'SKN-S14-015', '', 0, 'Revisar vs combo NAV-CMB-031 descontado de Casa el 24/12'),
    ('SS135', 'SKN-S14-013', '', 0, ''),
)
DEC2026_OLA1_ACTIVATION_VERSION = '2026-dec26-ola1-v1'
# Liquidación Blindada Cierre de Año (26 – 31 Dic 2026): 33 productos con techos rentables incluso en SHAP Tarjeta (-8%)
DEC2026_OLA1_DISCOUNTS = (
    ('MKP-MAY-010', 35.0),  # Maybelline Fit Me Matte + Poreless Foundation
    ('MKP-PIX-001', 25.0),  # Pixi On-the-Glow Blush
    ('MKP-NYX-006', 25.0),  # NYX Jelly Job Lip Gloss
    ('MKP-MAY-011', 30.0),  # Maybelline Super Stay Lumi-Matte Foundation
    ('MKP-SHG-002', 30.0),  # SHEGLAM Color Bloom Liquid Blush
    ('MKP-MAY-007', 25.0),  # Maybelline Lifter Gloss
    ('MKP-ELF-002', 30.0),  # e.l.f. Camo Liquid Blush
    ('MKP-MAY-006', 30.0),  # Maybelline Super Stay Matte Ink Liquid Lipstick
    ('MKP-NYX-001', 30.0),  # NYX Fat Oil Lip Drip
    ('MKP-TIR-001', 25.0),  # TIRTIR Mask Fit Red Cushion (Full Size)
    ('SKN-PRT-001', 30.0),  # Purito Seoul Mighty Bamboo Panthenol Cream
    ('MKP-MAY-002', 30.0),  # Maybelline Sunkisser Liquid Blush – Shades On
    ('SKN-BOJ-001', 25.0),  # Beauty of Joseon Matte Sun Stick Mugwort + Camelia
    ('MKP-MSH-001', 35.0),  # MISSHA M Perfect Cover BB Cream SPF 42 PA+++
    ('MKP-MAY-008', 25.0),  # Maybelline Super Stay Vinyl Ink
    ('SLF-MIE-001', 30.0),  # MIELLE Rosemary Mint Scalp & Hair Strengthening Oil
    ('MKP-ELF-006', 30.0),  # e.l.f. Glow Reviver Melting Lip Balm
    ('MKP-ELF-013', 30.0),  # e.l.f. Camo Liquid Bronzer & Contour
    ('MKP-MAY-001', 35.0),  # Maybelline Super Stay Teddy Lip Tint
    ('MKP-TIR-002', 20.0),  # TIRTIR Mask Fit Red Cushion (Mini Size)
    ('SLF-ELZ-002', 35.0),  # Elizavecca CER-100 Collagen Coating Protein Ion Injection
    ('SLF-ELZ-001', 40.0),  # Elizavecca CER-100 Collagen Coating Hair Protein Treatment
    ('SKN-CLX-001', 20.0),  # celimax The Real Noni Acne Bubble Cleanser (piso estricto -20%)
    ('MKP-ELF-003', 30.0),  # e.l.f. Halo Glow Liquid Filter
    ('SKN-CRV-010', 25.0),  # CeraVe Resurfacing Retinol Serum
    ('SKN-ORD-015', 30.0),  # The Ordinary The Acne Set (3 Productos)
    ('MKP-NYX-002', 30.0),  # NYX Buttermelt Blush
    ('SKN-CSX-002', 30.0),  # COSRX Low pH Good Morning Gel Cleanser (150 ml)
    ('SKN-CLX-002', 25.0),  # celimax The Real Noni Energy Ampoule
    ('SKN-CRV-011', 25.0),  # CeraVe Acne Control Gel
    ('SKN-CSX-007', 25.0),  # COSRX Centella Blemish Cream
    ('SKN-GDM-004', 25.0),  # Good Molecules Discoloration Correcting Serum
    ('SKN-GDM-002', 30.0),  # Good Molecules Hyaluronic Acid Serum
)
DEC2026_CORTE28_RECON_VERSION = '2026-dec28-shap-recon-v1'
# Paso 1: 34 pendientes SHAP (SHAP-PEND-* / SHAP-PEND24-*) confirmados 100% en las 2 hojas del corte 19/12–28/12/2026
# Formato: (codigo, sku, tono_o_vacio, fecha_ymd, metodo_pago, precio_shap, nota_ref)
DEC2026_CORTE28_CONFIRM_PENDINGS = (
    ('SS065', 'SKN-BOJ-002', '', '2026-12-21', 'efectivo', 805.00, 'Confirmado corte SHAP H1#08 (21/12)'),
    ('SS065', 'SKN-BOJ-002', '', '2026-12-21', 'efectivo', 806.00, 'Confirmado corte SHAP H1#12 (21/12)'),
    ('SS102', 'SKN-BDC-001', '', '2026-12-21', 'tarjeta', 220.00, 'Confirmado corte SHAP H1#16 (21/12 · digitado LM102)'),
    ('SS102', 'SKN-BDC-001', '', '2026-12-24', 'tarjeta', 222.00, 'Confirmado corte SHAP H2#08 (24/12)'),
    ('SS019', 'SKN-BDM-002', '', '2026-12-22', 'tarjeta', 989.00, 'Confirmado corte SHAP H1#21 (22/12)'),
    ('SS106', 'SKN-DRA-001', '', '2026-12-22', 'efectivo', 1062.00, 'Confirmado corte SHAP H1#26 (22/12)'),
    ('SS112', 'SKN-DRA-002', '', '2026-12-19', 'tarjeta', 910.00, 'Confirmado corte SHAP H1#02 (19/12)'),
    ('SS084', 'SKN-S14-007', '', '2026-12-23', 'transferencia', 996.00, 'Confirmado corte SHAP H2#04 (23/12)'),
    ('SS071', 'SKN-S14-003', '', '2026-12-21', 'tarjeta', 999.00, 'Confirmado corte SHAP H1#15 (21/12 · Combo NAV-CMB-003)'),
    ('SS071', 'SKN-S14-003', '', '2026-12-22', 'efectivo', 1209.00, 'Confirmado corte SHAP H1#22 (22/12)'),
    ('SS098', 'SKN-S14-006', '', '2026-12-22', 'tarjeta', 989.00, 'Confirmado corte SHAP H1#19 (22/12)'),
    ('SS090', 'SKN-S14-017', '', '2026-12-22', 'efectivo', 916.00, 'Confirmado corte SHAP H1#25 (22/12)'),
    ('SS148', 'SKN-S14-009', '', '2026-12-21', 'efectivo', 592.00, 'Confirmado corte SHAP H1#09 (21/12)'),
    ('SS148', 'SKN-S14-009', '', '2026-12-21', 'efectivo', 592.00, 'Confirmado corte SHAP H1#10 (21/12)'),
    ('LM179', 'MKP-0230', '', '2026-12-22', 'tarjeta', 775.00, 'Confirmado corte SHAP H1#18 (22/12)'),
    ('LM141', 'MKP-ELF-013', '2 Fair Light', '2026-12-19', 'tarjeta', 527.00, 'Confirmado corte SHAP H1#01 (19/12)'),
    ('LM118', 'MKP-ELF-004', 'Mauve Aside', '2026-12-21', 'tarjeta', 203.52, 'Confirmado corte SHAP H1#14 (21/12 · parte de LM050-LM118 COMBO C$668.70)'),
    ('LM050', 'MKP-ELF-005', 'Pink Quartz', '2026-12-21', 'tarjeta', 465.18, 'Confirmado corte SHAP H1#14 (21/12 · parte de LM050-LM118 COMBO C$668.70)'),
    ('LM049', 'MKP-ELF-005', 'Rose Envy', '2026-12-20', 'tarjeta', 586.00, 'Confirmado corte SHAP H1#03 (20/12)'),
    ('LM129', 'MKP-ELF-014', '', '2026-12-20', 'tarjeta', 293.00, 'Confirmado corte SHAP H1#05 (20/12)'),
    ('LM170', 'MKP-ELF-015', 'Muted Mauve', '2026-12-20', 'tarjeta', 476.00, 'Confirmado corte SHAP H1#04 (20/12)'),
    ('LM160', 'MKP-ELF-009', 'Bubblegum & Cherry', '2026-12-22', 'tarjeta', 549.00, 'Confirmado corte SHAP H1#27 (22/12)'),
    ('LM072', 'MKP-MAY-009', '15 Light', '2026-12-21', 'transferencia', 586.00, 'Confirmado corte SHAP H1#06 (21/12)'),
    ('LM066', 'MKP-MAY-005', '', '2026-12-22', 'tarjeta', 586.00, 'Confirmado corte SHAP H1#17 (22/12)'),
    ('SS094', 'SLF-TRH-001', 'Vanilla', '2026-12-21', 'tarjeta', 732.00, 'Confirmado corte SHAP H1#13 (21/12)'),
    ('LM025', 'MKP-ELF-001', 'Fair Warm', '2026-12-24', 'tarjeta', 476.00, 'Confirmado corte SHAP H2#07 (24/12)'),
    ('LM078', 'MKP-ETD-001', 'Red Grapefruit Ade', '2026-12-24', 'tarjeta', 330.00, 'Confirmado corte SHAP H2#06 (24/12)'),
    ('LM144', 'MKP-OSZ-001', '', '2026-12-23', 'efectivo', 1073.00, 'Confirmado corte SHAP H2#03 (23/12)'),
    ('SS002', 'SKN-ORD-005', '', '2026-12-23', 'tarjeta', 659.00, 'Confirmado corte SHAP H1#32 (23/12)'),
    ('SS060', 'SKN-ORD-015', '', '2026-12-23', 'tarjeta', 1282.00, 'Confirmado corte SHAP H2#02 (23/12)'),
    ('SS105', 'SKN-OTD-001', '', '2026-12-23', 'tarjeta', 659.00, 'Confirmado corte SHAP H1#33 (23/12)'),
    ('SS126', 'SKN-S14-018', '', '2026-12-23', 'tarjeta', 659.00, 'Confirmado corte SHAP H1#35 (23/12)'),
    ('SS134', 'SKN-S14-015', '', '2026-12-21', 'efectivo', 989.00, 'Confirmado corte SHAP H1#11 (21/12)'),
    ('SS135', 'SKN-S14-013', '', '2026-12-23', 'tarjeta', 1036.00, 'Confirmado corte SHAP H1#28 (23/12 · COMBO/SS135)'),
)
# Paso 2: Devolver al stock pendiente que reapareció en estante el 24/12/2026
DEC2026_CORTE28_RETURN_PENDINGS = (
    ('LM130', 'MKP-LOR-002', '', 'Devuelto al stock: reapareció en conteo físico 24/12/2026 (corte SHAP)'),
)
# Paso 3: Ventas faltantes del corte 23–28/12 (4 uds SS150 + 5 ventas nuevas 26–28/12 = 9 uds en 8 facturas)
# Formato: (numero_factura, codigo, sku, tono_o_vacio, cantidad, fecha_ymd, metodo_pago, precio_unitario, nota_ref)
DEC2026_CORTE28_NEW_SALES = (
    ('SHAP-C28-01', 'SS150', 'SKN-MDC-006', '', 2, '2026-12-23', 'tarjeta', 222.00, 'Corte SHAP H1#34 (23/12)'),
    ('SHAP-C28-02', 'SS150', 'SKN-MDC-006', '', 1, '2026-12-24', 'tarjeta', 220.00, 'Corte SHAP H2#12 (24/12)'),
    ('SHAP-C28-03', 'SS150', 'SKN-MDC-006', '', 1, '2026-12-26', 'efectivo', 222.00, 'Corte SHAP H2#19 (26/12)'),
    ('SHAP-C28-04', 'LM141', 'MKP-ELF-013', '2 Fair Light', 1, '2026-12-26', 'tarjeta', 527.00, 'Corte SHAP H2#15 (26/12)'),
    ('SHAP-C28-05', 'SS060', 'SKN-ORD-015', '', 1, '2026-12-26', 'tarjeta', 906.50, 'Corte SHAP H2#16 (26/12 · Promoción -30%)'),
    ('SHAP-C28-06', 'LM126', 'MKP-MAY-001', 'Petalcore', 1, '2026-12-26', 'tarjeta', 384.80, 'Corte SHAP H2#17 (26/12 · Promoción -35%)'),
    ('SHAP-C28-07', 'LM167', 'MKP-PTK-001', "She's Blushing", 1, '2026-12-28', 'tarjeta', 1295.00, 'Corte SHAP H2#20 (28/12)'),
    ('SHAP-C28-08', 'SS019', 'SKN-BDM-002', '', 1, '2026-12-28', 'tarjeta', 989.00, 'Corte SHAP H2#23 (28/12)'),
)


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
    need_widen_sys_val = False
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
    if is_pg and 'system_state' in existing_tables:
        ss_cols = {c['name']: c for c in inspector.get_columns('system_state')}
        if 'value' in ss_cols:
            ss_len = getattr(ss_cols['value'].get('type'), 'length', None)
            if ss_len is not None:
                need_widen_sys_val = True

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

    if need_widen_sys_val:
        try:
            with db.engine.begin() as conn:
                conn.execute(text("SET LOCAL lock_timeout = '3000ms'"))
                conn.execute(text("ALTER TABLE system_state ALTER COLUMN value TYPE TEXT"))
        except Exception as exc:
            pending += 1
            print(f"[MIGRATE] Aviso ampliando system_state.value (se reintentará): {exc}", flush=True)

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
            and states.get('dec2026_shap_pending_holds_version') == DEC2026_SHAP_PENDING_HOLDS_VERSION
            and states.get('dec2026_dec24_recon_version') == DEC2026_DEC24_RECON_VERSION
            and states.get('dec2026_ola1_activation_version') == DEC2026_OLA1_ACTIVATION_VERSION
            and states.get('dec2026_corte28_recon_version') == DEC2026_CORTE28_RECON_VERSION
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

    # 8d. Reserva única en estado pendiente ('emitida') de las 43 unidades faltantes en vitrina SHAP (23/12/2026)
    # Descuenta del stock físico (web) sin sumar a ingresos hasta que la admin confirme con el corte de SHAP (19/12–23/12).
    shap_hold_st = db.session.get(SystemState, 'dec2026_shap_pending_holds_version')
    if not shap_hold_st or shap_hold_st.value != DEC2026_SHAP_PENDING_HOLDS_VERSION:
        admin_u = User.query.filter_by(rol='admin', activo=True).order_by(User.id.asc()).first()
        admin_uid = admin_u.id if admin_u else None
        all_active = Product.query.filter_by(activo=True).all()
        by_sku = {(p.sku or '').strip().upper(): p for p in all_active if p.sku}
        by_code = {(p.codigo or '').strip().upper(): p for p in all_active if p.codigo}
        hold_dt = datetime(2026, 12, 23, 18, 30, 0)
        seq = 0
        created_any = False
        for code, sku, raw_tono, req_qty in DEC2026_SHAP_PENDING_ITEMS:
            prod = by_sku.get(sku.upper()) or by_code.get(code.upper())
            if not prod:
                continue
            st_map = prod.get_stock_tonos()
            tkey = prod.resolve_tone_key(raw_tono) if (raw_tono and st_map) else None
            if tkey and tkey in st_map:
                avail_fis = max(0, int(st_map[tkey].get('fisico', 0)))
            else:
                avail_fis = max(0, int(prod.stock_fisico or 0))
            take = min(int(req_qty), avail_fis)
            for _ in range(take):
                seq += 1
                num_fac = f'SHAP-PEND-{seq:02d}'
                if Invoice.query.filter_by(numero_factura=num_fac).first():
                    continue
                precio = round(float(prod.precio_final or prod.precio_venta or 0.0), 2)
                nombre_linea = (
                    f'{prod.nombre} ({tkey})'
                    if tkey and tkey.lower() not in (prod.nombre or '').lower()
                    else (prod.nombre or 'Producto')
                )[:200]
                stock_ant = int(prod.stock or 0)
                fifo = consume_fifo_lots(prod, 1, prefer_fisico=True, tono=tkey)
                ubic_real = prod.deduct_stock(1, prefer_fisico=True, tono=tkey)
                sync_product_cost_from_lots(prod)
                inv_hold = Invoice(
                    numero_factura=num_fac,
                    order_id=None,
                    user_id=admin_uid,
                    nombre_cliente='Pendiente Corte SHAP',
                    canal='colectivo',
                    tipo_descuento='monto',
                    subtotal=precio,
                    descuento=0.0,
                    iva=0.0,
                    total=precio,
                    metodo_pago='efectivo',
                    estado='emitida',
                    fecha=hold_dt,
                    notas=f'Pendiente confirmación corte SHAP (19/12–23/12) · [{code}]',
                    items=[
                        InvoiceItem(
                            product_id=prod.id,
                            nombre_producto=nombre_linea,
                            cantidad=1,
                            precio_unitario=precio,
                            descuento=0.0,
                            subtotal=precio,
                            costo_unitario_c=fifo['costo_unitario_c'],
                            costo_total_c=fifo['costo_total_c'],
                            costo_lotes_json=fifo['breakdown_json'],
                        )
                    ],
                )
                db.session.add(inv_hold)
                db.session.add(InventoryMovement(
                    product_id=prod.id,
                    tipo='venta',
                    ubicacion=ubic_real,
                    cantidad=1,
                    stock_anterior=stock_ant,
                    stock_nuevo=prod.stock,
                    costo_unitario_c=fifo['costo_unitario_c'],
                    costo_total_c=fifo['costo_total_c'],
                    lot_id=fifo['lot_id'],
                    motivo=(f'Reserva Pendiente SHAP {num_fac}' + (f' · {tkey}' if tkey else ''))[:200],
                    user_id=admin_uid,
                    fecha=hold_dt,
                ))
                created_any = True
        if created_any:
            sync_all_combo_stocks()
        if shap_hold_st:
            shap_hold_st.value = DEC2026_SHAP_PENDING_HOLDS_VERSION
        else:
            db.session.add(SystemState(
                key='dec2026_shap_pending_holds_version',
                value=DEC2026_SHAP_PENDING_HOLDS_VERSION,
            ))

    # 8e. Conciliación cierre 24/12/2026:
    #     (a) 2 traslados Casa -> Tienda (SS019 x6 y SS143 x2) preservando lotes PEPS
    #     (b) 16 reservas individuales ('emitida') para los faltantes del 24/12 sin venta en Tienda en SISCO
    #     Idempotente y con guarda contra doble descuento: solo descuenta si stock_fisico actual > conteo físico 24/12.
    dec24_st = db.session.get(SystemState, 'dec2026_dec24_recon_version')
    if not dec24_st or dec24_st.value != DEC2026_DEC24_RECON_VERSION:
        admin_u = User.query.filter_by(rol='admin', activo=True).order_by(User.id.asc()).first()
        admin_uid = admin_u.id if admin_u else None
        all_active = Product.query.filter_by(activo=True).all()
        by_sku = {(p.sku or '').strip().upper(): p for p in all_active if p.sku}
        by_code = {(p.codigo or '').strip().upper(): p for p in all_active if p.codigo}
        changed_24 = False

        # (a) Traslados Casa -> Tienda confirmados el 24/12
        transfer_dt = datetime(2026, 12, 24, 18, 0, 0)
        for code, sku, raw_tono, target_fis in DEC2026_DEC24_TRANSFERS:
            prod = by_sku.get(sku.upper()) or by_code.get(code.upper())
            if not prod:
                continue
            pre_fis = max(0, int(prod.stock_fisico or 0))
            pre_onl = max(0, int(prod.stock_online or 0))
            need_move = max(0, int(target_fis) - pre_fis)
            move_qty = min(need_move, pre_onl)
            if move_qty <= 0:
                continue
            transfer_fifo_lots(prod, move_qty, origen='online', tono=None, pre_fis=pre_fis, pre_onl=pre_onl)
            prod.stock_online = pre_onl - move_qty
            prod.stock_fisico = pre_fis + move_qty
            prod.sync_stock()
            sync_product_cost_from_lots(prod)
            db.session.add(InventoryMovement(
                product_id=prod.id,
                tipo='traslado',
                ubicacion='fisico',
                cantidad=move_qty,
                stock_anterior=prod.stock,
                stock_nuevo=prod.stock,
                motivo=f'Traslado Casa → Tienda (cierre 24/12) · [{code}]',
                user_id=admin_uid,
                fecha=transfer_dt,
            ))
            changed_24 = True

        # (b) 16 reservas individuales en estado pendiente ('emitida') del 24/12
        hold24_dt = datetime(2026, 12, 24, 19, 0, 0)
        for idx, (code, sku, raw_tono, target_fis_24, extra_note) in enumerate(DEC2026_DEC24_PENDING_ITEMS, start=1):
            num_fac = f'SHAP-PEND24-{idx:02d}'
            if Invoice.query.filter_by(numero_factura=num_fac).first():
                continue
            prod = by_sku.get(sku.upper()) or by_code.get(code.upper())
            if not prod:
                continue
            st_map = prod.get_stock_tonos()
            tkey = prod.resolve_tone_key(raw_tono) if (raw_tono and st_map) else None
            if tkey and tkey in st_map:
                avail_fis = max(0, int(st_map[tkey].get('fisico', 0)))
            else:
                avail_fis = max(0, int(prod.stock_fisico or 0))
            take = min(1, max(0, avail_fis - int(target_fis_24)))
            if take <= 0:
                continue
            precio = round(float(prod.precio_final or prod.precio_venta or 0.0), 2)
            nombre_linea = (
                f'{prod.nombre} ({tkey})'
                if tkey and tkey.lower() not in (prod.nombre or '').lower()
                else (prod.nombre or 'Producto')
            )[:200]
            stock_ant = int(prod.stock or 0)
            fifo = consume_fifo_lots(prod, 1, prefer_fisico=True, tono=tkey)
            ubic_real = prod.deduct_stock(1, prefer_fisico=True, tono=tkey)
            sync_product_cost_from_lots(prod)
            nota_txt = f'Pendiente confirmación corte SHAP (cierre 24/12) · [{code}]'
            if extra_note:
                nota_txt = f'{nota_txt} · {extra_note}'
            inv_hold = Invoice(
                numero_factura=num_fac,
                order_id=None,
                user_id=admin_uid,
                nombre_cliente='Pendiente Corte SHAP',
                canal='colectivo',
                tipo_descuento='monto',
                subtotal=precio,
                descuento=0.0,
                iva=0.0,
                total=precio,
                metodo_pago='efectivo',
                estado='emitida',
                fecha=hold24_dt,
                notas=nota_txt[:300],
                items=[
                    InvoiceItem(
                        product_id=prod.id,
                        nombre_producto=nombre_linea,
                        cantidad=1,
                        precio_unitario=precio,
                        descuento=0.0,
                        subtotal=precio,
                        costo_unitario_c=fifo['costo_unitario_c'],
                        costo_total_c=fifo['costo_total_c'],
                        costo_lotes_json=fifo['breakdown_json'],
                    )
                ],
            )
            db.session.add(inv_hold)
            db.session.add(InventoryMovement(
                product_id=prod.id,
                tipo='venta',
                ubicacion=ubic_real,
                cantidad=1,
                stock_anterior=stock_ant,
                stock_nuevo=prod.stock,
                costo_unitario_c=fifo['costo_unitario_c'],
                costo_total_c=fifo['costo_total_c'],
                lot_id=fifo['lot_id'],
                motivo=(f'Reserva Pendiente SHAP {num_fac}' + (f' · {tkey}' if tkey else ''))[:200],
                user_id=admin_uid,
                fecha=hold24_dt,
            ))
            changed_24 = True

        if changed_24:
            sync_all_combo_stocks()
        if dec24_st:
            dec24_st.value = DEC2026_DEC24_RECON_VERSION
        else:
            db.session.add(SystemState(
                key='dec2026_dec24_recon_version',
                value=DEC2026_DEC24_RECON_VERSION,
            ))

    # 8f. Desactivación de los 44 Combos Navideños + Activación Ola 1 (Gran Cierre de Año 26–31 Dic 2026)
    #     - Desactiva todos los NAV-CMB-* (activo=False) preservando el historial de ventas y Cierre de Mes.
    #     - Apaga el Descuento Global de Tienda para evitar doble descuento.
    #     - Respalda descuentos previos de los 33 SKUs y aplica los porcentajes blindados de Ola 1.
    ola1_st = db.session.get(SystemState, 'dec2026_ola1_activation_version')
    if not ola1_st or ola1_st.value != DEC2026_OLA1_ACTIVATION_VERSION:
        # (a) Desactivar Combos Navideños sin borrar historial
        nav_cat_ids = {
            c.id for c in Category.query.all()
            if (c.linea or '').strip().lower() == 'navidad'
            or 'navide' in (c.nombre or '').strip().lower()
            or (c.nombre or '').strip().lower().startswith('combos ')
        }
        for p in Product.query.all():
            sku_u = (p.sku or '').strip().upper()
            if sku_u.startswith('NAV-CMB-') or (p.category_id in nav_cat_ids):
                if p.activo:
                    p.activo = False
                    db.session.add(p)

        # (b) Apagar Descuento Global de Tienda (Cero doble descuento durante Liquidación Blindada)
        for promo in StorePromotion.query.filter_by(activo=True).all():
            promo.activo = False
            promo.updated_at = datetime(2026, 12, 26, 10, 0, 0)
            promo.updated_by = 'Activación Ola 1 Cierre de Año'
            db.session.add(promo)

        # (c) Aplicar los 33 descuentos blindados de Ola 1 guardando respaldo de los descuentos anteriores
        prev_map = {}
        prev_st = db.session.get(SystemState, 'dec2026_ola1_prev_discounts_json')
        by_sku_all = {(p.sku or '').strip().upper(): p for p in Product.query.all() if p.sku}
        for sku_key, new_pct in DEC2026_OLA1_DISCOUNTS:
            prod = by_sku_all.get(sku_key.upper())
            if not prod:
                continue
            prev_map[sku_key.upper()] = round(float(prod.descuento or 0.0), 4)
            prod.descuento = float(new_pct)
            db.session.add(prod)

        if not prev_st:
            db.session.add(SystemState(
                key='dec2026_ola1_prev_discounts_json',
                value=json.dumps(prev_map, ensure_ascii=False, separators=(',', ':')),
            ))
        if ola1_st:
            ola1_st.value = DEC2026_OLA1_ACTIVATION_VERSION
        else:
            db.session.add(SystemState(
                key='dec2026_ola1_activation_version',
                value=DEC2026_OLA1_ACTIVATION_VERSION,
            ))

    # 8g. Conciliación Corte SHAP 19/12–28/12/2026 (3 pasos idempotentes):
    #     (1) Confirmar como 'pagada' los 34 pendientes (SHAP-PEND-* / SHAP-PEND24-*) con fecha, pago y precio real
    #         sin volver a descontar stock ni lotes PEPS.
    #     (2) Anular y devolver al stock físico el pendiente LM130 (reapareció en estante el 24/12).
    #     (3) Ingresar las 8 ventas faltantes (4 uds SS150 del 23–26/12 + 5 ventas nuevas del 26–28/12) con guarda
    #         estricta contra doble cobro y sin tocar stock de Casa.
    corte28_st = db.session.get(SystemState, 'dec2026_corte28_recon_version')
    if not corte28_st or corte28_st.value != DEC2026_CORTE28_RECON_VERSION:
        admin_u = User.query.filter_by(rol='admin', activo=True).order_by(User.id.asc()).first()
        admin_uid = admin_u.id if admin_u else None
        all_prods = Product.query.all()
        by_id_all = {p.id: p for p in all_prods}
        by_sku_all = {(p.sku or '').strip().upper(): p for p in all_prods if p.sku}
        by_code_all = {
            (p.codigo or '').strip().upper(): p
            for p in all_prods
            if p.codigo and not (p.sku or '').strip().upper().startswith('NAV-CMB-')
        }

        open_pendings = (
            Invoice.query
            .filter(
                Invoice.estado == 'emitida',
                Invoice.order_id.is_(None),
                Invoice.numero_factura.like('SHAP-PEND%'),
            )
            .order_by(Invoice.numero_factura.asc())
            .all()
        )
        used_pending_ids = set()
        stock_changed_28 = False

        def _norm_tone_val(s: str) -> str:
            return re.sub(r'\s+', ' ', str(s or '').strip().lower().replace('\u2019', "'"))

        def _find_open_pending(prod, raw_tono: str, code: str):
            st_map = prod.get_stock_tonos()
            want_tkey = prod.resolve_tone_key(raw_tono) if (raw_tono and st_map) else None
            want_norm = _norm_tone_val(want_tkey or raw_tono)
            tag_code = f'[{code.upper()}]'
            best_fallback = None
            for inv in open_pendings:
                if inv.id in used_pending_ids or not inv.items:
                    continue
                it0 = inv.items[0]
                if it0.product_id != prod.id:
                    continue
                it_tkey = prod.extract_tone_from_line_name(it0.nombre_producto) if st_map else None
                it_norm = _norm_tone_val(it_tkey)
                if want_norm and it_norm != want_norm:
                    continue
                if not want_norm and st_map and it_norm:
                    continue
                if tag_code in (inv.notas or '').upper():
                    return inv
                if best_fallback is None:
                    best_fallback = inv
            return best_fallback

        # (1) Confirmar los 34 pendientes SHAP confirmados en corte 19/12–24/12
        for code, sku, raw_tono, ymd, mp, precio_shap, nota_ref in DEC2026_CORTE28_CONFIRM_PENDINGS:
            prod = by_sku_all.get(sku.upper()) or by_code_all.get(code.upper())
            if not prod:
                continue
            inv = _find_open_pending(prod, raw_tono, code)
            if not inv:
                continue
            used_pending_ids.add(inv.id)
            y, m, d = [int(x) for x in ymd.split('-')]
            sale_dt = datetime(y, m, d, 14, 0, 0)
            precio_val = round(float(precio_shap), 2)
            inv.estado = 'pagada'
            inv.nombre_cliente = 'Consumidor Final'
            inv.metodo_pago = mp
            inv.fecha = sale_dt
            inv.tipo_descuento = 'monto'
            inv.subtotal = precio_val
            inv.descuento = 0.0
            inv.iva = 0.0
            inv.total = precio_val
            inv.notas = f'{nota_ref} · [{code}]'
            for it in inv.items:
                qty_i = max(1, int(it.cantidad or 1))
                it.precio_unitario = round(precio_val / qty_i, 2)
                it.descuento = 0.0
                it.subtotal = precio_val
                db.session.add(it)
            db.session.add(inv)
            for mv in InventoryMovement.query.filter(
                InventoryMovement.tipo == 'venta',
                InventoryMovement.motivo.ilike(f'%{inv.numero_factura}%'),
            ).all():
                mv.fecha = sale_dt
                db.session.add(mv)

        # (2) Anular y devolver al stock físico LM130 (reapareció el 24/12)
        return_dt = datetime(2026, 12, 30, 12, 0, 0)
        for code, sku, raw_tono, motivo_ret in DEC2026_CORTE28_RETURN_PENDINGS:
            prod = by_sku_all.get(sku.upper()) or by_code_all.get(code.upper())
            if not prod:
                continue
            inv = _find_open_pending(prod, raw_tono, code)
            if not inv:
                continue
            used_pending_ids.add(inv.id)
            inv.estado = 'anulada'
            inv.motivo_anulacion = motivo_ret[:200]
            db.session.add(inv)
            for it in inv.items:
                p_it = by_id_all.get(it.product_id) if it.product_id else None
                if not p_it:
                    continue
                qty_i = max(1, int(it.cantidad or 1))
                stock_ant = int(p_it.stock or 0)
                tkey_i = p_it.extract_tone_from_line_name(it.nombre_producto)
                ubic_rest = p_it.restore_stock(qty_i, to_fisico=True, tono=tkey_i)
                restore_fifo_lots(
                    p_it,
                    qty_i,
                    to_fisico=True,
                    tono=tkey_i,
                    breakdown_json=it.costo_lotes_json,
                    fallback_costo_c=it.costo_unitario_c,
                )
                sync_product_cost_from_lots(p_it)
                db.session.add(InventoryMovement(
                    product_id=p_it.id,
                    tipo='anulacion',
                    ubicacion=ubic_rest,
                    cantidad=qty_i,
                    stock_anterior=stock_ant,
                    stock_nuevo=p_it.stock,
                    costo_unitario_c=it.costo_unitario_c,
                    costo_total_c=it.costo_total_c,
                    motivo=(f'Anulación {inv.numero_factura}: {motivo_ret}' + (f' · {tkey_i}' if tkey_i else ''))[:200],
                    user_id=admin_uid,
                    fecha=return_dt,
                ))
                stock_changed_28 = True

        # (3) Ingresar las 8 ventas faltantes del 23–28/12 (4 uds SS150 + 5 ventas nuevas 26–28/12)
        for num_fac, code, sku, raw_tono, qty, ymd, mp, precio_u, nota_ref in DEC2026_CORTE28_NEW_SALES:
            if Invoice.query.filter_by(numero_factura=num_fac).first():
                continue
            prod = by_sku_all.get(sku.upper()) or by_code_all.get(code.upper())
            if not prod:
                continue
            st_map = prod.get_stock_tonos()
            tkey = prod.resolve_tone_key(raw_tono) if (raw_tono and st_map) else None
            avail_fis = (
                max(0, int(st_map[tkey].get('fisico', 0)))
                if (tkey and tkey in st_map)
                else max(0, int(prod.stock_fisico or 0))
            )
            if avail_fis < int(qty):
                continue

            y, m, d = [int(x) for x in ymd.split('-')]
            day_start = datetime(y, m, d, 0, 0, 0)
            day_end = datetime(y, m, d, 23, 59, 59)
            want_norm = _norm_tone_val(tkey or raw_tono)
            already_same_day = False
            for existing_inv in Invoice.query.filter(
                Invoice.estado == 'pagada',
                Invoice.canal == 'colectivo',
                Invoice.metodo_pago == mp,
                Invoice.fecha >= day_start,
                Invoice.fecha <= day_end,
            ).all():
                for eit in existing_inv.items:
                    if eit.product_id != prod.id or int(eit.cantidad or 0) != int(qty):
                        continue
                    etkey = prod.extract_tone_from_line_name(eit.nombre_producto) if st_map else None
                    if _norm_tone_val(etkey) == want_norm:
                        already_same_day = True
                        break
                if already_same_day:
                    break
            if already_same_day:
                continue

            sale_dt = datetime(y, m, d, 15, 0, 0)
            qty_i = int(qty)
            unit_p = round(float(precio_u), 2)
            sub_val = round(unit_p * qty_i, 2)
            nombre_linea = (
                f'{prod.nombre} ({tkey})'
                if tkey and tkey.lower() not in (prod.nombre or '').lower()
                else (prod.nombre or 'Producto')
            )[:200]
            stock_ant = int(prod.stock or 0)
            fifo = consume_fifo_lots(prod, qty_i, prefer_fisico=True, tono=tkey)
            ubic_real = prod.deduct_stock(qty_i, prefer_fisico=True, tono=tkey)
            sync_product_cost_from_lots(prod)
            new_inv = Invoice(
                numero_factura=num_fac,
                order_id=None,
                user_id=admin_uid,
                nombre_cliente='Consumidor Final',
                canal='colectivo',
                tipo_descuento='monto',
                subtotal=sub_val,
                descuento=0.0,
                iva=0.0,
                total=sub_val,
                metodo_pago=mp,
                estado='pagada',
                fecha=sale_dt,
                notas=f'{nota_ref} · [{code}]',
                items=[
                    InvoiceItem(
                        product_id=prod.id,
                        nombre_producto=nombre_linea,
                        cantidad=qty_i,
                        precio_unitario=unit_p,
                        descuento=0.0,
                        subtotal=sub_val,
                        costo_unitario_c=fifo['costo_unitario_c'],
                        costo_total_c=fifo['costo_total_c'],
                        costo_lotes_json=fifo['breakdown_json'],
                    )
                ],
            )
            db.session.add(new_inv)
            db.session.add(InventoryMovement(
                product_id=prod.id,
                tipo='venta',
                ubicacion=ubic_real,
                cantidad=qty_i,
                stock_anterior=stock_ant,
                stock_nuevo=prod.stock,
                costo_unitario_c=fifo['costo_unitario_c'],
                costo_total_c=fifo['costo_total_c'],
                lot_id=fifo['lot_id'],
                motivo=(f'Venta POS {num_fac}' + (f' · {tkey}' if tkey else ''))[:200],
                user_id=admin_uid,
                fecha=sale_dt,
            ))
            stock_changed_28 = True

        if stock_changed_28:
            sync_all_combo_stocks()
        if corte28_st:
            corte28_st.value = DEC2026_CORTE28_RECON_VERSION
        else:
            db.session.add(SystemState(
                key='dec2026_corte28_recon_version',
                value=DEC2026_CORTE28_RECON_VERSION,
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
