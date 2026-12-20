import json
import os
from werkzeug.security import generate_password_hash
from models import (
    db, User, Category, Brand, Product, Order, OrderItem,
    Invoice, InvoiceItem, InventoryMovement, Motorizado,
    OrderStatusHistory, LoyaltyTransaction, SystemState
)
from catalog_data import (
    CATALOG_VERSION, CATALOG_MEDIA_VERSION, CATALOG_STOCK_SYNC_VERSION,
    CATALOG_CODES_SYNC_VERSION, MERGED_LEGACY_SKUS, CATEGORIES_DATA, BRANDS_DATA, PRODUCTS_DATA
)
from product_codes_data import PRODUCT_EXCEL_CODES
from christmas_combos_data import (
    CATALOG_HOLIDAY_SYNC_VERSION, HOLIDAY_CATEGORIES_DATA,
    HOLIDAY_BRANDS_DATA, HOLIDAY_COMBOS_DATA
)


def replace_catalog_with_official_2026(clean_demo_transactions: bool = True) -> dict:
    """
    Reemplaza completamente el catálogo por el Catálogo Oficial Shiny Skin 2026 (Canva).
    Seguro para SQLite y PostgreSQL (respeta orden estricto de llaves foráneas).
    Conserva usuarios, clientes, motorizados, gastos, promociones y configuración de puntos.
    """
    if clean_demo_transactions:
        # Limpiar transacciones de puntos asociadas a pedidos/facturas de prueba (conserva bonos de bienvenida)
        LoyaltyTransaction.query.filter(
            db.or_(
                LoyaltyTransaction.order_id.isnot(None),
                LoyaltyTransaction.invoice_id.isnot(None),
            )
        ).delete(synchronize_session=False)
        OrderStatusHistory.query.delete(synchronize_session=False)
        InvoiceItem.query.delete(synchronize_session=False)
        Invoice.query.delete(synchronize_session=False)
        OrderItem.query.delete(synchronize_session=False)
        Order.query.delete(synchronize_session=False)
        InventoryMovement.query.delete(synchronize_session=False)
    else:
        # Si se conservaran pedidos/facturas, desvincular product_id nullable antes de limpiar catálogo
        OrderItem.query.update({OrderItem.product_id: None}, synchronize_session=False)
        InvoiceItem.query.update({InvoiceItem.product_id: None}, synchronize_session=False)
        InventoryMovement.query.delete(synchronize_session=False)

    # Eliminar productos, marcas y categorías (rompiendo primero la auto-referencia parent_id para PostgreSQL)
    Product.query.delete(synchronize_session=False)
    Brand.query.delete(synchronize_session=False)
    Category.query.update({Category.parent_id: None}, synchronize_session=False)
    Category.query.delete(synchronize_session=False)
    db.session.flush()

    # 1. Insertar líneas principales (parent=None)
    cat_map = {}
    for cdata in CATEGORIES_DATA:
        if cdata['parent'] is None:
            cat = Category(
                nombre=cdata['nombre'],
                linea=cdata['linea'],
                descripcion=cdata.get('descripcion'),
                icono=cdata.get('icono'),
                parent_id=None,
            )
            db.session.add(cat)
            cat_map[cdata['nombre']] = cat
    db.session.flush()

    # 2. Insertar subcategorías enlazadas a su línea padre
    for cdata in CATEGORIES_DATA:
        if cdata['parent'] is not None:
            parent_obj = cat_map.get(cdata['parent'])
            cat = Category(
                nombre=cdata['nombre'],
                linea=cdata['linea'],
                descripcion=cdata.get('descripcion'),
                icono=cdata.get('icono'),
                parent_id=parent_obj.id if parent_obj else None,
            )
            db.session.add(cat)
            cat_map[cdata['nombre']] = cat
    db.session.flush()

    # 3. Insertar las 42 marcas del catálogo oficial
    brand_map = {}
    for bdata in BRANDS_DATA:
        brand = Brand(
            nombre=bdata['nombre'],
            pais_origen=bdata.get('pais_origen'),
            descripcion=bdata.get('descripcion'),
        )
        db.session.add(brand)
        brand_map[bdata['nombre']] = brand
    db.session.flush()

    # 4. Insertar todos los productos/SKUs del catálogo oficial 2026
    created_products = 0
    for pdata in PRODUCTS_DATA:
        cat_obj = cat_map.get(pdata['categoria'])
        brand_obj = brand_map.get(pdata['marca'])
        prod = Product(
            nombre=pdata['nombre'],
            sku=pdata['sku'],
            codigo=pdata.get('codigo'),
            descripcion=pdata.get('descripcion'),
            beneficios=pdata.get('beneficios'),
            ingredientes=pdata.get('ingredientes'),
            tamano=pdata.get('tamano'),
            tono=pdata.get('tono'),
            fecha_vencimiento=pdata.get('fecha_vencimiento'),
            precio_costo=pdata['precio_costo'],
            porcentaje_ganancia=pdata['porcentaje_ganancia'],
            precio_venta=pdata['precio_venta'],
            descuento=pdata.get('descuento', 0),
            stock_fisico=pdata['stock_fisico'],
            stock_online=pdata['stock_online'],
            stock=pdata['stock'],
            stock_minimo=pdata['stock_minimo'],
            category_id=cat_obj.id if cat_obj else None,
            brand_id=brand_obj.id if brand_obj else None,
            imagen_url=pdata.get('imagen_url'),
            imagen_url2=pdata.get('imagen_url2'),
            imagenes_tonos=json.dumps(pdata['imagenes_tonos'], ensure_ascii=False) if pdata.get('imagenes_tonos') else None,
            stock_tonos=json.dumps(pdata['stock_tonos'], ensure_ascii=False) if pdata.get('stock_tonos') else None,
            codigos_tonos=json.dumps(pdata['codigos_tonos'], ensure_ascii=False) if pdata.get('codigos_tonos') else None,
            es_nuevo=pdata.get('es_nuevo', False),
            es_destacado=pdata.get('es_destacado', False),
            activo=pdata.get('activo', True),
        )
        db.session.add(prod)
        created_products += 1

    # 5. Registrar marcas de versión para que las migraciones automáticas solo corran una vez
    for k, v in (
        ('catalog_sync_version', CATALOG_VERSION),
        ('catalog_media_version', CATALOG_MEDIA_VERSION),
        ('catalog_stock_sync_version', CATALOG_STOCK_SYNC_VERSION),
        ('catalog_codes_sync_version', CATALOG_CODES_SYNC_VERSION),
    ):
        state = db.session.get(SystemState, k)
        if state:
            state.value = v
        else:
            db.session.add(SystemState(key=k, value=v))

    db.session.commit()
    summary = {
        'version': CATALOG_VERSION,
        'media_version': CATALOG_MEDIA_VERSION,
        'categories': len(cat_map),
        'brands': len(brand_map),
        'products': created_products,
    }
    print(f"[CATALOG SYNC] Catálogo {CATALOG_VERSION} cargado: {summary}", flush=True)
    sync_christmas_combos()
    return summary


def sync_catalog_media_urls() -> int:
    """
    Actualización NO destructiva de fotos HD principales, imágenes por tono/aroma (imagenes_tonos)
    y consolidación segura de variantes agrupadas (Tree Hut y eos) haciendo match por SKU.
    Conserva pedidos, facturas, stock y productos nuevos del admin.
    """
    catalog_by_sku = {p['sku']: p for p in PRODUCTS_DATA}
    consolidated_parents = set(MERGED_LEGACY_SKUS.values())

    # 1. Consolidar SKUs heredados ya fusionados en su producto padre (sin romper FKs en PostgreSQL)
    merged_removed = 0
    for old_sku, parent_sku in MERGED_LEGACY_SKUS.items():
        old_prod = Product.query.filter_by(sku=old_sku).first()
        if not old_prod:
            continue
        parent_prod = Product.query.filter_by(sku=parent_sku).first()
        if parent_prod:
            InventoryMovement.query.filter_by(product_id=old_prod.id).update(
                {InventoryMovement.product_id: parent_prod.id}, synchronize_session=False
            )
            OrderItem.query.filter_by(product_id=old_prod.id).update(
                {OrderItem.product_id: parent_prod.id}, synchronize_session=False
            )
            InvoiceItem.query.filter_by(product_id=old_prod.id).update(
                {InvoiceItem.product_id: parent_prod.id}, synchronize_session=False
            )
        else:
            InventoryMovement.query.filter_by(product_id=old_prod.id).delete(synchronize_session=False)
            OrderItem.query.filter_by(product_id=old_prod.id).update(
                {OrderItem.product_id: None}, synchronize_session=False
            )
            InvoiceItem.query.filter_by(product_id=old_prod.id).update(
                {InvoiceItem.product_id: None}, synchronize_session=False
            )
        db.session.delete(old_prod)
        merged_removed += 1
    if merged_removed:
        db.session.flush()

    # 2. Actualizar fotos HD, mapa imagenes_tonos y metadatos de productos consolidados
    updated = 0
    for prod in Product.query.all():
        pdata = catalog_by_sku.get(prod.sku)
        if not pdata:
            continue
        if pdata.get('imagen_url'):
            prod.imagen_url = pdata['imagen_url']
        if pdata.get('imagenes_tonos'):
            prod.imagenes_tonos = json.dumps(pdata['imagenes_tonos'], ensure_ascii=False)
        if prod.sku in consolidated_parents:
            prod.nombre = pdata['nombre']
            prod.tono = pdata.get('tono')
            prod.descripcion = pdata.get('descripcion')
            prod.beneficios = pdata.get('beneficios')
            prod.ingredientes = pdata.get('ingredientes')
        updated += 1

    state = db.session.get(SystemState, 'catalog_media_version')
    if state:
        state.value = CATALOG_MEDIA_VERSION
    else:
        db.session.add(SystemState(key='catalog_media_version', value=CATALOG_MEDIA_VERSION))

    db.session.commit()
    print(
        f"[MEDIA SYNC] Fotos HD + variantes ({CATALOG_MEDIA_VERSION}) actualizadas en {updated} productos "
        f"({merged_removed} SKUs fusionados).",
        flush=True
    )
    return updated


def sync_november_inventory() -> dict:
    """
    Sincronización NO destructiva del inventario real de Noviembre 2026 (SHAP → Físico, CASA → Online):
    - Agrega las marcas y los 9 productos nuevos con sus fotos HD y precios del Excel si aún no existen.
    - Actualiza stock_fisico, stock_online, stock, stock_tonos, precio_costo real y porcentaje_ganancia
      de los 178 SKUs oficiales haciendo match por SKU.
    - Conserva pedidos, facturas, clientes, precios de venta actuales y productos creados manualmente.
    """
    # 1. Asegurar categorías y marcas oficiales
    cat_map = {c.nombre: c for c in Category.query.all()}
    for cdata in CATEGORIES_DATA:
        if cdata['parent'] is None and cdata['nombre'] not in cat_map:
            cat = Category(
                nombre=cdata['nombre'],
                linea=cdata['linea'],
                descripcion=cdata.get('descripcion'),
                icono=cdata.get('icono'),
                parent_id=None,
            )
            db.session.add(cat)
            db.session.flush()
            cat_map[cdata['nombre']] = cat
    for cdata in CATEGORIES_DATA:
        if cdata['parent'] is not None and cdata['nombre'] not in cat_map:
            parent_obj = cat_map.get(cdata['parent'])
            cat = Category(
                nombre=cdata['nombre'],
                linea=cdata['linea'],
                descripcion=cdata.get('descripcion'),
                icono=cdata.get('icono'),
                parent_id=parent_obj.id if parent_obj else None,
            )
            db.session.add(cat)
            db.session.flush()
            cat_map[cdata['nombre']] = cat

    brand_map = {b.nombre: b for b in Brand.query.all()}
    brands_added = 0
    for bdata in BRANDS_DATA:
        if bdata['nombre'] not in brand_map:
            brand = Brand(
                nombre=bdata['nombre'],
                pais_origen=bdata.get('pais_origen'),
                descripcion=bdata.get('descripcion'),
            )
            db.session.add(brand)
            db.session.flush()
            brand_map[bdata['nombre']] = brand
            brands_added += 1

    # 2. Actualizar SKUs existentes e insertar los 9 nuevos del inventario de noviembre
    existing_by_sku = {p.sku: p for p in Product.query.all() if p.sku}
    updated = 0
    created = 0
    for pdata in PRODUCTS_DATA:
        sku = pdata['sku']
        prod = existing_by_sku.get(sku)
        st_json = json.dumps(pdata['stock_tonos'], ensure_ascii=False) if pdata.get('stock_tonos') else None
        if prod:
            prod.stock_fisico = int(pdata['stock_fisico'])
            prod.stock_online = int(pdata['stock_online'])
            prod.stock = int(pdata['stock_fisico']) + int(pdata['stock_online'])
            prod.stock_tonos = st_json
            prod.precio_costo = float(pdata['precio_costo'])
            if prod.precio_costo > 0 and prod.precio_venta > 0:
                prod.porcentaje_ganancia = round(((prod.precio_venta - prod.precio_costo) / prod.precio_costo) * 100.0, 2)
            else:
                prod.porcentaje_ganancia = float(pdata['porcentaje_ganancia'])
            if pdata.get('imagen_url'):
                prod.imagen_url = pdata['imagen_url']
            if pdata.get('imagenes_tonos'):
                prod.imagenes_tonos = json.dumps(pdata['imagenes_tonos'], ensure_ascii=False)
            updated += 1
        else:
            cat_obj = cat_map.get(pdata['categoria'])
            brand_obj = brand_map.get(pdata['marca'])
            new_prod = Product(
                nombre=pdata['nombre'],
                sku=sku,
                codigo=pdata.get('codigo'),
                descripcion=pdata.get('descripcion'),
                beneficios=pdata.get('beneficios'),
                ingredientes=pdata.get('ingredientes'),
                tamano=pdata.get('tamano'),
                tono=pdata.get('tono'),
                fecha_vencimiento=pdata.get('fecha_vencimiento'),
                precio_costo=float(pdata['precio_costo']),
                porcentaje_ganancia=float(pdata['porcentaje_ganancia']),
                precio_venta=float(pdata['precio_venta']),
                descuento=float(pdata.get('descuento', 0)),
                stock_fisico=int(pdata['stock_fisico']),
                stock_online=int(pdata['stock_online']),
                stock=int(pdata['stock']),
                stock_minimo=int(pdata['stock_minimo']),
                category_id=cat_obj.id if cat_obj else None,
                brand_id=brand_obj.id if brand_obj else None,
                imagen_url=pdata.get('imagen_url'),
                imagen_url2=pdata.get('imagen_url2'),
                imagenes_tonos=json.dumps(pdata['imagenes_tonos'], ensure_ascii=False) if pdata.get('imagenes_tonos') else None,
                stock_tonos=st_json,
                codigos_tonos=json.dumps(pdata['codigos_tonos'], ensure_ascii=False) if pdata.get('codigos_tonos') else None,
                es_nuevo=pdata.get('es_nuevo', False),
                es_destacado=pdata.get('es_destacado', False),
                activo=pdata.get('activo', True),
            )
            db.session.add(new_prod)
            created += 1

    state = db.session.get(SystemState, 'catalog_stock_sync_version')
    if state:
        state.value = CATALOG_STOCK_SYNC_VERSION
    else:
        db.session.add(SystemState(key='catalog_stock_sync_version', value=CATALOG_STOCK_SYNC_VERSION))

    db.session.flush()
    from combo_service import sync_all_combo_stocks
    sync_all_combo_stocks()
    db.session.commit()
    summary = {
        'version': CATALOG_STOCK_SYNC_VERSION,
        'brands_added': brands_added,
        'updated': updated,
        'created': created,
    }
    print(f"[STOCK SYNC] Inventario Noviembre 2026 ({CATALOG_STOCK_SYNC_VERSION}) aplicado: {summary}", flush=True)
    return summary


def sync_christmas_combos() -> dict:
    """
    Sincronización NO destructiva de los 34 Combos Navideños oficiales de Shiny Skin:
    - Asegura la línea 'Navidad' y sus subcategorías ('Combos Skincare', 'Combos Makeup', 'Combos Self-Care').
    - Asegura la marca 'Shiny Skin Holiday'.
    - Inserta o actualiza por SKU (NAV-CMB-001..034) sin alterar pedidos, facturas ni el resto del catálogo.
    """
    cat_map = {c.nombre: c for c in Category.query.all()}
    for cdata in HOLIDAY_CATEGORIES_DATA:
        if cdata['parent'] is None and cdata['nombre'] not in cat_map:
            cat = Category(
                nombre=cdata['nombre'],
                linea=cdata['linea'],
                descripcion=cdata.get('descripcion'),
                icono=cdata.get('icono', ''),
                parent_id=None,
            )
            db.session.add(cat)
            db.session.flush()
            cat_map[cdata['nombre']] = cat
    for cdata in HOLIDAY_CATEGORIES_DATA:
        if cdata['parent'] is not None and cdata['nombre'] not in cat_map:
            parent_obj = cat_map.get(cdata['parent'])
            cat = Category(
                nombre=cdata['nombre'],
                linea=cdata['linea'],
                descripcion=cdata.get('descripcion'),
                icono=cdata.get('icono', ''),
                parent_id=parent_obj.id if parent_obj else None,
            )
            db.session.add(cat)
            db.session.flush()
            cat_map[cdata['nombre']] = cat

    brand_map = {b.nombre: b for b in Brand.query.all()}
    for bdata in HOLIDAY_BRANDS_DATA:
        if bdata['nombre'] not in brand_map:
            brand = Brand(
                nombre=bdata['nombre'],
                pais_origen=bdata.get('pais_origen'),
                descripcion=bdata.get('descripcion'),
            )
            db.session.add(brand)
            db.session.flush()
            brand_map[bdata['nombre']] = brand

    existing_by_sku = {p.sku: p for p in Product.query.all() if p.sku}
    created = 0
    updated = 0
    for pdata in HOLIDAY_COMBOS_DATA:
        sku = pdata['sku']
        cat_obj = cat_map.get(pdata['categoria'])
        brand_obj = brand_map.get(pdata['marca'])
        prod = existing_by_sku.get(sku)
        if prod:
            prod.nombre = pdata['nombre']
            prod.descripcion = pdata.get('descripcion')
            prod.beneficios = pdata.get('beneficios')
            prod.ingredientes = pdata.get('ingredientes')
            prod.tamano = pdata.get('tamano')
            prod.tono = pdata.get('tono')
            prod.precio_costo = float(pdata['precio_costo'])
            prod.porcentaje_ganancia = float(pdata['porcentaje_ganancia'])
            prod.precio_venta = float(pdata['precio_venta'])
            prod.descuento = float(pdata.get('descuento', 0))
            prod.imagen_url = pdata.get('imagen_url')
            if cat_obj:
                prod.category_id = cat_obj.id
            if brand_obj:
                prod.brand_id = brand_obj.id
            prod.es_destacado = bool(pdata.get('es_destacado', False))
            updated += 1
        else:
            new_prod = Product(
                nombre=pdata['nombre'],
                sku=sku,
                descripcion=pdata.get('descripcion'),
                beneficios=pdata.get('beneficios'),
                ingredientes=pdata.get('ingredientes'),
                tamano=pdata.get('tamano'),
                tono=pdata.get('tono'),
                fecha_vencimiento=pdata.get('fecha_vencimiento'),
                precio_costo=float(pdata['precio_costo']),
                porcentaje_ganancia=float(pdata['porcentaje_ganancia']),
                precio_venta=float(pdata['precio_venta']),
                descuento=float(pdata.get('descuento', 0)),
                stock_fisico=int(pdata['stock_fisico']),
                stock_online=int(pdata['stock_online']),
                stock=int(pdata['stock']),
                stock_minimo=int(pdata['stock_minimo']),
                category_id=cat_obj.id if cat_obj else None,
                brand_id=brand_obj.id if brand_obj else None,
                imagen_url=pdata.get('imagen_url'),
                imagen_url2=pdata.get('imagen_url2'),
                imagenes_tonos=None,
                stock_tonos=None,
                es_nuevo=bool(pdata.get('es_nuevo', False)),
                es_destacado=bool(pdata.get('es_destacado', False)),
                activo=bool(pdata.get('activo', True)),
            )
            db.session.add(new_prod)
            created += 1

    state = db.session.get(SystemState, 'catalog_holiday_sync_version')
    if state:
        state.value = CATALOG_HOLIDAY_SYNC_VERSION
    else:
        db.session.add(SystemState(key='catalog_holiday_sync_version', value=CATALOG_HOLIDAY_SYNC_VERSION))

    db.session.flush()
    from combo_service import sync_all_combo_stocks
    sync_all_combo_stocks()
    db.session.commit()
    summary = {
        'version': CATALOG_HOLIDAY_SYNC_VERSION,
        'created': created,
        'updated': updated,
        'total_combos': len(HOLIDAY_COMBOS_DATA),
    }
    print(f"[HOLIDAY SYNC] Combos Navideños ({CATALOG_HOLIDAY_SYNC_VERSION}) sincronizados: {summary}", flush=True)
    return summary


def sync_product_excel_codes() -> dict:
    """
    Sincronización NO destructiva de los códigos internos oficiales (SS### / LM###)
    extraídos de SHINY SKIN 2026.xlsx (tanto código directo como mapa por tono/aroma).
    Conserva stock, precios, pedidos, facturas y productos creados manualmente.
    """
    updated = 0
    for prod in Product.query.all():
        rec = PRODUCT_EXCEL_CODES.get(prod.sku)
        if not rec:
            continue
        code_val = (rec.get('codigo') or '').strip().upper() or None
        tone_map = rec.get('codigos_tonos')
        prod.codigo = code_val
        prod.set_codigos_tonos(tone_map if isinstance(tone_map, dict) else None)
        updated += 1

    state = db.session.get(SystemState, 'catalog_codes_sync_version')
    if state:
        state.value = CATALOG_CODES_SYNC_VERSION
    else:
        db.session.add(SystemState(key='catalog_codes_sync_version', value=CATALOG_CODES_SYNC_VERSION))

    db.session.commit()
    summary = {
        'version': CATALOG_CODES_SYNC_VERSION,
        'updated': updated,
        'total_defined': len(PRODUCT_EXCEL_CODES),
    }
    print(f"[CODES SYNC] Códigos oficiales Excel ({CATALOG_CODES_SYNC_VERSION}) aplicados: {summary}", flush=True)
    return summary


def seed_db():
    """Poblar una base de datos nueva con cuentas base, motorizados y el Catálogo Oficial 2026 limpio."""
    if User.query.first():
        return

    print("[SEED] Iniciando seed limpio de SISCO - Shiny Skin (Catálogo 2026)...", flush=True)

    # --- USUARIOS INICIALES (sin cuentas demo de clientes en producción) ---
    admin_pwd = (os.getenv('ADMIN_INITIAL_PASSWORD') or '').strip() or 'admin123'
    ventas_pwd = (os.getenv('VENTAS_INITIAL_PASSWORD') or '').strip() or 'ventas123'

    admin = User(
        nombre='Geoconda Martínez',
        username='admin',
        email='admin@shinyskin.ni',
        password_hash=generate_password_hash(admin_pwd),
        rol='admin',
        telefono='505-8888-0001',
        direccion='Camino de Oriente, Managua'
    )
    vendedor = User(
        nombre='María Altamirano',
        username='ventas',
        email='ventas@shinyskin.ni',
        password_hash=generate_password_hash(ventas_pwd),
        rol='vendedor',
        telefono='505-8888-0002',
        direccion='Concept Store Camino de Oriente'
    )
    db.session.add_all([admin, vendedor])

    # --- MOTORIZADOS ---
    db.session.add_all([
        Motorizado(nombre='Carlos Mendoza', telefono='505-8812-3456', empresa='Mandaditos Express Managua', activo=True),
        Motorizado(nombre='Luis Hernández', telefono='505-8745-9012', empresa='Delivery Rápido NI', activo=True),
        Motorizado(nombre='Javier Rivas', telefono='505-8633-7890', empresa='CargoTrans Departamental', activo=True),
    ])
    db.session.flush()

    # --- CATÁLOGO OFICIAL 2026 (SIN PEDIDOS NI FACTURAS DE PRUEBA) ---
    replace_catalog_with_official_2026(clean_demo_transactions=False)
    print("[SEED] Completado exitosamente.", flush=True)
