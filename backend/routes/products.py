import json
import os
import re
import uuid
from werkzeug.utils import secure_filename
from flask import Blueprint, jsonify, request
from sqlalchemy import func
from models import db, Product, Category, Brand, InventoryLot, InventoryMovement, Order, OrderItem, Invoice, InvoiceItem, UploadedMedia, ni_now
from routes.utils import strip_accents, staff_required, admin_required, get_current_user_obj
from fifo_service import normalize_currency, get_default_exchange_rate
from christmas_combos_data import COMBO_LIVE_OPTION_SPECS
from combo_service import (
    is_combo_product,
    load_products_by_sku,
    build_combo_live_options_and_components,
    sync_all_combo_stocks,
)

products_bp = Blueprint('products', __name__)

ALLOWED_IMAGE_EXT = {'.png', '.jpg', '.jpeg', '.webp', '.gif'}
IMAGE_MIME_BY_EXT = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.gif': 'image/gif',
}
MAX_UPLOAD_IMAGE_BYTES = 8 * 1024 * 1024

CATEGORY_ALIASES = {
    'skincare': 'skincare',
    'makeup': 'makeup',
    'maquillaje': 'makeup',
    'selfcare': 'selfcare',
    'self-care': 'selfcare',
    'self care': 'selfcare',
    'serums': 'sueros',
    'sueros': 'sueros',
    'protectores': 'protectores',
    'solares': 'protectores',
    'limpiadores': 'limpiadores',
    'hidratantes': 'hidratantes',
    'mascarillas': 'mascarillas',
    'parches': 'mascarillas',
    'tonicos': 'tonicos',
    'sets': 'sets',
    'kits': 'sets',
    'labios': 'labios',
    'rostro': 'rostro',
    'ojos': 'ojos',
    'cejas': 'ojos',
    'brochas': 'brochas',
    'accesorios': 'brochas',
    'capilar': 'cuidado capilar',
    'cuidado capilar': 'cuidado capilar',
    'fragancias': 'fragancias',
    'mists': 'fragancias',
    'exfoliantes': 'exfoliantes',
    'scrubs': 'exfoliantes',
    'corporales': 'cremas corporales',
    'corporal': 'cremas corporales',
    'navidad': 'navidad',
    'combos': 'navidad',
    'combos navidenos': 'navidad',
    'combos skincare': 'combos skincare',
    'combos makeup': 'combos makeup',
    'combos selfcare': 'combos self-care',
    'combos self-care': 'combos self-care',
}


def save_image_file(file):
    """Guarda imágenes subidas desde el Admin en BD (PostgreSQL/SQLite) para persistencia en Render."""
    if file and file.filename:
        orig_name = secure_filename(file.filename)
        base, ext = os.path.splitext(orig_name)
        ext = ext.lower() or '.jpg'
        if ext not in ALLOWED_IMAGE_EXT:
            return None
        raw_bytes = file.read()
        if not raw_bytes or len(raw_bytes) > MAX_UPLOAD_IMAGE_BYTES:
            return None
        safe_base = (base or 'producto')[:60]
        unique_name = f"{safe_base}_{uuid.uuid4().hex[:8]}{ext}"
        content_type = IMAGE_MIME_BY_EXT.get(ext, 'image/jpeg')
        media = UploadedMedia(
            filename=unique_name,
            content_type=content_type,
            data=raw_bytes,
            size_bytes=len(raw_bytes),
        )
        db.session.add(media)
        return f"/uploads/{unique_name}"
    return None


def _resolve_category(cat_name: str, linea_hint: str = None):
    if not cat_name:
        return None
    norm = strip_accents(cat_name)
    for c in Category.query.all():
        if strip_accents(c.nombre) == norm:
            return c
    # Si no existe, crearla usando la línea enviada (o inferirla por nombre)
    hint = str(linea_hint or '').strip().lower()
    if hint in ('makeup', 'skincare', 'selfcare', 'self-care', 'navidad'):
        if hint == 'makeup':
            linea = 'Makeup'
        elif hint in ('selfcare', 'self-care'):
            linea = 'Selfcare'
        elif hint == 'navidad':
            linea = 'Navidad'
        else:
            linea = 'Skincare'
    else:
        if any(w in norm for w in ('navidad', 'combo')):
            linea = 'Navidad'
        elif any(w in norm for w in ('labio', 'rostro', 'ojo', 'ceja', 'makeup', 'maquillaje', 'base', 'rubor', 'brocha', 'accesorio')):
            linea = 'Makeup'
        elif any(w in norm for w in ('selfcare', 'capilar', 'cabello', 'fragancia', 'mist', 'exfoliante', 'corporal', 'scrub')):
            linea = 'Selfcare'
        else:
            linea = 'Skincare'
    parent = Category.query.filter_by(nombre=linea, parent_id=None).first()
    new_cat = Category(nombre=cat_name.strip(), linea=linea, parent_id=parent.id if parent else None)
    db.session.add(new_cat)
    db.session.flush()
    return new_cat


def _resolve_brand(brand_name: str, pais_origen: str = None):
    if not brand_name or not brand_name.strip():
        return None
    norm = strip_accents(brand_name)
    for b in Brand.query.all():
        if strip_accents(b.nombre) == norm:
            return b
    new_brand = Brand(nombre=brand_name.strip(), pais_origen=pais_origen or 'Importado')
    db.session.add(new_brand)
    db.session.flush()
    return new_brand


def _serialize_imagenes_tonos(raw):
    if raw is None or raw == '':
        return None
    if isinstance(raw, dict):
        clean = {str(k).strip(): str(v).strip() for k, v in raw.items() if str(k).strip() and str(v).strip()}
        return json.dumps(clean, ensure_ascii=False) if clean else None
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                clean = {str(k).strip(): str(v).strip() for k, v in parsed.items() if str(k).strip() and str(v).strip()}
                return json.dumps(clean, ensure_ascii=False) if clean else None
        except Exception:
            pass
    return None


def _parse_stock_tonos(raw):
    if raw is None or raw == '':
        return None
    obj = raw
    if isinstance(raw, str):
        try:
            obj = json.loads(raw)
        except Exception:
            return None
    if not isinstance(obj, dict):
        return None
    clean = {}
    for k, v in obj.items():
        key = str(k).strip()
        if not key:
            continue
        if isinstance(v, dict):
            if 'fisico' not in v and 'online' not in v and 'stock' in v:
                fis = max(0, int(float(v.get('stock') or 0)))
                onl = 0
            else:
                fis = max(0, int(float(v.get('fisico') or 0)))
                onl = max(0, int(float(v.get('online') or 0)))
        else:
            fis = max(0, int(float(v or 0)))
            onl = 0
        clean[key] = {'fisico': fis, 'online': onl, 'stock': fis + onl}
    return clean if clean else None


def _serialize_codigos_tonos(raw):
    if raw is None or raw == '':
        return None
    obj = raw
    if isinstance(raw, str):
        try:
            obj = json.loads(raw)
        except Exception:
            return None
    if not isinstance(obj, dict):
        return None
    clean = {}
    for k, v in obj.items():
        key = str(k).strip()
        val = str(v or '').strip().upper()
        if key and val:
            clean[key] = val
    return json.dumps(clean, ensure_ascii=False) if clean else None


def _parse_bool(val, default=False):
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ('true', '1', 'yes', 'on', 'si', 'sí')


def _generate_unique_sku(nombre: str = '') -> str:
    prefix = 'SKN'
    norm = strip_accents(nombre)
    if any(k in norm for k in ('tint', 'lipstick', 'labial', 'cushion', 'foundation', 'base', 'highlighter', 'blush', 'gloss', 'concealer', 'primer', 'mascara', 'eyeliner', 'brow', 'brush', 'bronzer')):
        prefix = 'MKP'
    elif any(k in norm for k in ('scrub', 'mist', 'cheirosa', 'body lotion', 'hair', 'capilar', 'rosemary', 'cer-100')):
        prefix = 'SLF'
    idx = Product.query.count() + 1
    while True:
        candidate = f'{prefix}-{str(idx).zfill(4)}'
        if not Product.query.filter_by(sku=candidate).first():
            return candidate
        idx += 1


def _get_product_sales_map() -> dict:
    """
    Calcula las unidades realmente vendidas por product_id combinando:
    - Facturas pagadas (POS Colectivo, tienda física y pedidos facturados)
    - Pedidos activos/entregados no cancelados que aún no tienen factura pagada (evita doble conteo)
    """
    sales = {}
    try:
        inv_rows = (
            db.session.query(InvoiceItem.product_id, func.coalesce(func.sum(InvoiceItem.cantidad), 0))
            .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
            .filter(Invoice.estado == 'pagada', InvoiceItem.product_id.isnot(None))
            .group_by(InvoiceItem.product_id)
            .all()
        )
        for pid, qty in inv_rows:
            sales[int(pid)] = sales.get(int(pid), 0) + int(qty or 0)

        invoiced_order_ids = (
            db.session.query(Invoice.order_id)
            .filter(Invoice.estado == 'pagada', Invoice.order_id.isnot(None))
        )
        ord_rows = (
            db.session.query(OrderItem.product_id, func.coalesce(func.sum(OrderItem.cantidad), 0))
            .join(Order, Order.id == OrderItem.order_id)
            .filter(
                Order.estado != 'cancelado',
                OrderItem.product_id.isnot(None),
                ~Order.id.in_(invoiced_order_ids)
            )
            .group_by(OrderItem.product_id)
            .all()
        )
        for pid, qty in ord_rows:
            sales[int(pid)] = sales.get(int(pid), 0) + int(qty or 0)
    except Exception:
        pass
    return sales


def _enrich_combo_live_options(p_dict: dict, products_by_sku: dict) -> None:
    """
    Calcula en tiempo real los tonos, aromas y versiones disponibles de un Combo Navideño
    según las unidades con stock > 0 en el inventario actual del catálogo.
    """
    sku = str(p_dict.get('sku') or '').upper()
    specs = COMBO_LIVE_OPTION_SPECS.get(sku)
    if not specs:
        return

    live_groups = []
    tono_parts = []
    for spec in specs:
        label = spec['label']
        opts = []
        if spec['type'] == 'shades':
            comp = products_by_sku.get(spec['sku'])
            if comp and comp.activo:
                st_map = comp.get_stock_tonos()
                img_map = comp.get_imagenes_tonos()
                ordered_shades = [s.strip() for s in str(comp.tono or '').split(',') if s.strip()]
                if st_map:
                    # Respetar orden oficial del catálogo y luego cualquier clave adicional en stock_tonos
                    seen = set()
                    candidates = list(ordered_shades) + [k for k in st_map.keys() if k not in ordered_shades]
                    for sh in candidates:
                        if sh in seen:
                            continue
                        seen.add(sh)
                        entry = st_map.get(sh)
                        if not entry:
                            norm_sh = sh.lower().replace('\u2019', "'")
                            for mk, mv in st_map.items():
                                if mk.lower().replace('\u2019', "'") == norm_sh:
                                    entry = mv
                                    break
                        st_val = int((entry or {}).get('stock') or 0)
                        if st_val > 0:
                            img_u = img_map.get(sh)
                            if not img_u:
                                norm_sh = sh.lower().replace('\u2019', "'")
                                for ik, iv in img_map.items():
                                    if ik.lower().replace('\u2019', "'") == norm_sh:
                                        img_u = iv
                                        break
                            opts.append({
                                'value': sh,
                                'stock': st_val,
                                'sku': comp.sku,
                                'imagen': img_u or comp.imagen_url or '',
                            })
                elif int(comp.stock or 0) > 0:
                    for sh in ordered_shades:
                        opts.append({
                            'value': sh,
                            'stock': int(comp.stock or 0),
                            'sku': comp.sku,
                            'imagen': img_map.get(sh) or comp.imagen_url or '',
                        })
        elif spec['type'] == 'skus':
            for ch in spec.get('choices', []):
                comp = products_by_sku.get(ch['sku'])
                if comp and comp.activo and int(comp.stock or 0) > 0:
                    opts.append({
                        'value': ch['label'],
                        'stock': int(comp.stock or 0),
                        'sku': comp.sku,
                        'imagen': comp.imagen_url or '',
                    })

        live_groups.append({
            'label': label,
            'options': opts,
        })
        if opts:
            tono_parts.append(f"{label}: {', '.join(o['value'] for o in opts)}")

    p_dict['combo_opciones'] = live_groups
    p_dict['tono'] = ' | '.join(tono_parts)


@products_bp.route('/', methods=['GET'])
def get_products():
    categoria = request.args.get('categoria') or request.args.get('linea')
    marca = request.args.get('marca')
    busqueda = request.args.get('q')
    codigo_q = request.args.get('codigo')
    es_nuevo = request.args.get('nuevo') or request.args.get('nuevos')
    es_destacado = request.args.get('destacado') or request.args.get('destacados')
    incluir_inactivos = request.args.get('incluir_inactivos') == 'true'
    min_precio = request.args.get('min_precio', type=float)
    max_precio = request.args.get('max_precio', type=float)
    orden = (request.args.get('sort') or '').strip().lower()

    query = Product.query
    if not incluir_inactivos:
        query = query.filter_by(activo=True)

    if es_nuevo == 'true':
        query = query.filter(Product.es_nuevo.is_(True))
    if es_destacado == 'true':
        query = query.filter(Product.es_destacado.is_(True))

    products = query.order_by(Product.created_at.desc(), Product.id.desc()).all()
    sales_map = _get_product_sales_map()
    all_by_sku = load_products_by_sku()

    # Filtrado flexible por categoría/subcategoría/línea, marca, búsqueda y precio final
    result = []
    cat_norm = CATEGORY_ALIASES.get(strip_accents(categoria), strip_accents(categoria)) if categoria else ''
    marca_norm = strip_accents(marca) if marca else ''
    q_norm = strip_accents(busqueda) if busqueda else ''
    code_norm = re.sub(r'[\s\-_]+', '', str(codigo_q or '')).upper()

    for p in products:
        p_dict = p.to_dict()
        p_dict['unidades_vendidas'] = sales_map.get(p.id, 0)
        if is_combo_product(p):
            build_combo_live_options_and_components(p_dict, all_by_sku)
        elif p.sku and p.sku in COMBO_LIVE_OPTION_SPECS:
            _enrich_combo_live_options(p_dict, all_by_sku)
        if cat_norm and cat_norm != 'all':
            p_cat = strip_accents(p_dict.get('categoria') or '')
            p_linea = strip_accents(p_dict.get('linea') or '')
            if cat_norm in ('skincare', 'makeup', 'selfcare', 'navidad'):
                if p_linea != cat_norm and p_cat != cat_norm:
                    continue
            elif cat_norm not in p_cat and cat_norm != p_linea:
                continue
        if marca_norm:
            if strip_accents(p_dict.get('marca') or '') != marca_norm:
                continue
        if code_norm:
            code_candidates = p.get_all_codes()
            if p.sku:
                code_candidates.append(str(p.sku).strip().upper())
            if not any(code_norm in re.sub(r'[\s\-_]+', '', c).upper() for c in code_candidates):
                continue
        if q_norm:
            searchable = ' '.join([
                strip_accents(p.nombre or ''),
                strip_accents(p.sku or ''),
                strip_accents(' '.join(p.get_all_codes())),
                strip_accents(p_dict.get('marca') or ''),
                strip_accents(p_dict.get('categoria') or ''),
                strip_accents(p.beneficios or ''),
                strip_accents(p.ingredientes or ''),
                strip_accents(p_dict.get('tono') or ''),
            ])
            if q_norm not in searchable:
                continue
        if min_precio is not None and p.precio_final < min_precio:
            continue
        if max_precio is not None and p.precio_final > max_precio:
            continue
        result.append(p_dict)

    if orden in ('mas_vendidos', 'bestsellers', 'vendidos'):
        result.sort(key=lambda x: (int(x.get('unidades_vendidas') or 0), 1 if x.get('es_destacado') else 0, int(x.get('stock') or 0)), reverse=True)

    return jsonify(result)


@products_bp.route('/<int:id>', methods=['GET'])
def get_product(id):
    product = Product.query.get_or_404(id)
    data = product.to_dict()
    data['unidades_vendidas'] = _get_product_sales_map().get(product.id, 0)
    if is_combo_product(product):
        build_combo_live_options_and_components(data, load_products_by_sku())
    elif product.sku and product.sku in COMBO_LIVE_OPTION_SPECS:
        all_by_sku = load_products_by_sku()
        _enrich_combo_live_options(data, all_by_sku)
    return jsonify(data)


@products_bp.route('/', methods=['POST'])
@admin_required
def create_product():
    if request.content_type and request.content_type.startswith('multipart/form-data'):
        data = request.form.to_dict()
        file = request.files.get('imagen_file') or request.files.get('imagen')
        uploaded_url = save_image_file(file)
        imagen_url = uploaded_url or (data.get('imagen_url') or '').strip() or None
    else:
        data = request.get_json(silent=True) or {}
        imagen_url = (data.get('imagen_url') or '').strip() or None

    nombre = (data.get('nombre') or '').strip()
    if not nombre:
        return jsonify({'error': 'El nombre del producto es obligatorio.'}), 400

    try:
        precio_venta = float(data.get('precio_venta') or 0)
        costo_moneda = normalize_currency(data.get('costo_moneda') or data.get('moneda') or 'NIO')
        tipo_cambio = float(data.get('tipo_cambio') or 0) or get_default_exchange_rate()
        if tipo_cambio <= 0:
            tipo_cambio = get_default_exchange_rate()
        raw_costo_orig = data.get('costo_original')
        if costo_moneda == 'USD' and raw_costo_orig not in (None, ''):
            costo_original = float(raw_costo_orig)
            precio_costo = round(costo_original * tipo_cambio, 2)
        else:
            precio_costo = float(data.get('precio_costo') or 0)
            costo_original = round(precio_costo / tipo_cambio, 4) if costo_moneda == 'USD' else round(precio_costo, 4)
        descuento = float(data.get('descuento') or 0)
        stock_minimo = int(float(data.get('stock_minimo') or 5))
    except ValueError:
        return jsonify({'error': 'Verifica que los precios, descuento y stock sean valores numéricos válidos.'}), 400

    if precio_venta < 0 or precio_costo < 0 or costo_original < 0 or not (0 <= descuento <= 100):
        return jsonify({'error': 'Los precios deben ser positivos y el descuento entre 0% y 100%.'}), 400

    # Manejo de stock unificado (con compatibilidad si se envían stock_fisico/stock_online)
    if 'stock_fisico' in data or 'stock_online' in data:
        stock_fisico = max(0, int(float(data.get('stock_fisico') or 0)))
        stock_online = max(0, int(float(data.get('stock_online') or 0)))
    else:
        total_init = max(0, int(float(data.get('stock') or 0)))
        stock_fisico = total_init
        stock_online = 0

    raw_sku = (data.get('sku') or '').strip()
    if raw_sku:
        if Product.query.filter(db.func.lower(Product.sku) == raw_sku.lower()).first():
            return jsonify({'error': f'El código SKU "{raw_sku}" ya está asignado a otro producto.'}), 400
        sku = raw_sku
    else:
        sku = _generate_unique_sku(nombre)

    porcentaje_ganancia = float(data.get('porcentaje_ganancia') or 0)
    if porcentaje_ganancia == 0 and precio_costo > 0 and precio_venta > 0:
        porcentaje_ganancia = round(((precio_venta - precio_costo) / precio_costo) * 100, 2)

    cat = _resolve_category(data.get('categoria') or data.get('categoria_nombre'), data.get('linea'))
    brand = _resolve_brand(data.get('marca') or data.get('marca_nombre'), data.get('pais_origen'))

    product = Product(
        nombre=nombre,
        sku=sku,
        codigo=(data.get('codigo') or '').strip().upper() or None,
        descripcion=(data.get('descripcion') or '').strip() or None,
        beneficios=(data.get('beneficios') or '').strip() or None,
        ingredientes=(data.get('ingredientes') or '').strip() or None,
        tamano=(data.get('tamano') or '').strip() or None,
        tono=(data.get('tono') or '').strip() or None,
        fecha_vencimiento=(data.get('fecha_vencimiento') or '').strip() or None,
        precio_costo=precio_costo,
        porcentaje_ganancia=porcentaje_ganancia,
        precio_venta=precio_venta,
        descuento=descuento,
        stock_fisico=stock_fisico,
        stock_online=stock_online,
        stock=stock_fisico + stock_online,
        stock_minimo=stock_minimo,
        category_id=cat.id if cat else None,
        brand_id=brand.id if brand else None,
        imagen_url=imagen_url,
        imagen_url2=(data.get('imagen_url2') or '').strip() or None,
        imagenes_tonos=_serialize_imagenes_tonos(data.get('imagenes_tonos')),
        codigos_tonos=_serialize_codigos_tonos(data.get('codigos_tonos')),
        es_nuevo=_parse_bool(data.get('es_nuevo'), False),
        es_destacado=_parse_bool(data.get('es_destacado'), False),
        activo=_parse_bool(data.get('activo'), True)
    )
    parsed_st = _parse_stock_tonos(data.get('stock_tonos'))
    if parsed_st:
        product.set_stock_tonos(parsed_st, resync_totals=True)
        stock_fisico = product.stock_fisico
        stock_online = product.stock_online
    db.session.add(product)
    db.session.flush()

    user = get_current_user_obj()
    if product.stock > 0:
        costo_u_usd = round(costo_original, 4) if costo_moneda == 'USD' else round(precio_costo / tipo_cambio, 4)
        first_lot_id = None
        st_saved = product.get_stock_tonos()
        if st_saved:
            for tone_k, tinfo in st_saved.items():
                tf = max(0, int(tinfo.get('fisico') or 0))
                to = max(0, int(tinfo.get('online') or 0))
                if tf + to > 0:
                    lot = InventoryLot(
                        product_id=product.id,
                        tono=tone_k,
                        cantidad_inicial=tf + to,
                        cantidad_disponible=tf + to,
                        cantidad_fisico=tf,
                        cantidad_online=to,
                        moneda=costo_moneda,
                        costo_original=round(costo_original, 4),
                        tipo_cambio=round(tipo_cambio, 4),
                        costo_unitario_c=round(precio_costo, 4),
                        costo_unitario_usd=costo_u_usd,
                        referencia='Inventario inicial al registrar producto',
                        fecha_vencimiento=product.fecha_vencimiento or None,
                        fecha_ingreso=ni_now(),
                        es_lote_inicial=True,
                        user_id=user.id if user else None,
                    )
                    db.session.add(lot)
                    db.session.flush()
                    if first_lot_id is None:
                        first_lot_id = lot.id
        else:
            lot = InventoryLot(
                product_id=product.id,
                tono=None,
                cantidad_inicial=product.stock,
                cantidad_disponible=product.stock,
                cantidad_fisico=stock_fisico,
                cantidad_online=stock_online,
                moneda=costo_moneda,
                costo_original=round(costo_original, 4),
                tipo_cambio=round(tipo_cambio, 4),
                costo_unitario_c=round(precio_costo, 4),
                costo_unitario_usd=costo_u_usd,
                referencia='Inventario inicial al registrar producto',
                fecha_vencimiento=product.fecha_vencimiento or None,
                fecha_ingreso=ni_now(),
                es_lote_inicial=True,
                user_id=user.id if user else None,
            )
            db.session.add(lot)
            db.session.flush()
            first_lot_id = lot.id

        db.session.add(InventoryMovement(
            product_id=product.id,
            tipo='entrada',
            ubicacion='ambos' if (stock_fisico > 0 and stock_online > 0) else ('fisico' if stock_fisico > 0 else 'online'),
            cantidad=product.stock,
            stock_anterior=0,
            stock_nuevo=product.stock,
            moneda=costo_moneda,
            costo_original=round(costo_original, 4),
            tipo_cambio=round(tipo_cambio, 4),
            costo_unitario_c=round(precio_costo, 4),
            costo_total_c=round(precio_costo * product.stock, 2),
            lot_id=first_lot_id,
            motivo=f'Inventario inicial al registrar producto (Tienda: {stock_fisico}, Casa: {stock_online})',
            user_id=user.id if user else None
        ))

    sync_all_combo_stocks()
    db.session.commit()
    return jsonify(product.to_dict()), 201


@products_bp.route('/<int:id>', methods=['PUT'])
@admin_required
def update_product(id):
    product = Product.query.get_or_404(id)

    if request.content_type and request.content_type.startswith('multipart/form-data'):
        data = request.form.to_dict()
        file = request.files.get('imagen_file') or request.files.get('imagen')
        if file and file.filename:
            uploaded = save_image_file(file)
            if uploaded:
                data['imagen_url'] = uploaded
    else:
        data = request.get_json(silent=True) or {}

    if 'sku' in data:
        raw_sku = (data.get('sku') or '').strip()
        if raw_sku:
            dup = Product.query.filter(db.func.lower(Product.sku) == raw_sku.lower(), Product.id != product.id).first()
            if dup:
                return jsonify({'error': f'El código SKU "{raw_sku}" ya pertenece a otro producto.'}), 400
            product.sku = raw_sku
        elif not product.sku:
            product.sku = _generate_unique_sku(data.get('nombre') or product.nombre)

    if 'codigo' in data:
        product.codigo = (data.get('codigo') or '').strip().upper() or None

    if 'nombre' in data and (data['nombre'] or '').strip():
        product.nombre = data['nombre'].strip()
    for str_field in ('descripcion', 'beneficios', 'ingredientes', 'tamano', 'tono', 'fecha_vencimiento', 'imagen_url', 'imagen_url2'):
        if str_field in data:
            val = (data.get(str_field) or '').strip()
            if str_field == 'imagen_url' and not val and product.imagen_url:
                continue  # No borrar imagen actual si no se envió una nueva
            setattr(product, str_field, val or None)

    try:
        costo_moneda_upd = normalize_currency(data.get('costo_moneda') or data.get('moneda') or 'NIO')
        if costo_moneda_upd == 'USD' and data.get('costo_original') not in ('', None):
            tc_upd = float(data.get('tipo_cambio') or 0) or get_default_exchange_rate()
            if tc_upd <= 0:
                tc_upd = get_default_exchange_rate()
            orig_u = float(data.get('costo_original'))
            if orig_u < 0:
                return jsonify({'error': 'Los precios deben ser valores positivos.'}), 400
            data['precio_costo'] = round(orig_u * tc_upd, 2)

        for num_field in ('precio_costo', 'precio_venta', 'descuento', 'porcentaje_ganancia'):
            if num_field in data and data[num_field] not in ('', None):
                val = float(data[num_field])
                if num_field == 'descuento' and not (0 <= val <= 100):
                    return jsonify({'error': 'El descuento debe estar entre 0% y 100%.'}), 400
                if num_field in ('precio_costo', 'precio_venta') and val < 0:
                    return jsonify({'error': 'Los precios deben ser valores positivos.'}), 400
                setattr(product, num_field, val)

        if 'stock_minimo' in data and data['stock_minimo'] not in ('', None):
            product.stock_minimo = max(0, int(float(data['stock_minimo'])))

        stock_prev = product.stock or 0
        if not is_combo_product(product):
            if 'stock_tonos' in data and data.get('stock_tonos') not in (None, ''):
                parsed_st = _parse_stock_tonos(data.get('stock_tonos'))
                if parsed_st is not None:
                    product.set_stock_tonos(parsed_st, resync_totals=True)
            elif 'stock_fisico' in data or 'stock_online' in data:
                if 'stock_fisico' in data and data['stock_fisico'] not in ('', None):
                    product.stock_fisico = max(0, int(float(data['stock_fisico'])))
                if 'stock_online' in data and data['stock_online'] not in ('', None):
                    product.stock_online = max(0, int(float(data['stock_online'])))
                product.sync_stock()
            elif 'stock' in data and data['stock'] not in ('', None):
                new_total = max(0, int(float(data['stock'])))
                if new_total != stock_prev:
                    product.stock_fisico = new_total
                    product.stock_online = 0
                    product.sync_stock()
    except (TypeError, ValueError):
        return jsonify({'error': 'Verifica que precios, descuento y stock sean números válidos.'}), 400

    if not is_combo_product(product) and (product.stock or 0) != stock_prev:
        user = get_current_user_obj()
        db.session.add(InventoryMovement(
            product_id=product.id,
            tipo='ajuste',
            ubicacion='general',
            cantidad=abs((product.stock or 0) - stock_prev),
            stock_anterior=stock_prev,
            stock_nuevo=product.stock,
            motivo='Actualización desde ficha de producto',
            user_id=user.id if user else None
        ))

    if 'imagenes_tonos' in data:
        product.imagenes_tonos = _serialize_imagenes_tonos(data.get('imagenes_tonos'))
    if 'codigos_tonos' in data:
        product.codigos_tonos = _serialize_codigos_tonos(data.get('codigos_tonos'))

    if 'es_nuevo' in data:
        product.es_nuevo = _parse_bool(data['es_nuevo'])
    if 'es_destacado' in data:
        product.es_destacado = _parse_bool(data['es_destacado'])
    if 'activo' in data:
        product.activo = _parse_bool(data['activo'])

    cat_val = data.get('categoria') or data.get('categoria_nombre')
    if cat_val:
        cat = _resolve_category(cat_val, data.get('linea'))
        if cat:
            product.category_id = cat.id
    marca_val = data.get('marca') or data.get('marca_nombre')
    if marca_val and marca_val.strip():
        brand = _resolve_brand(marca_val, data.get('pais_origen'))
        if brand:
            product.brand_id = brand.id

    if product.precio_costo > 0 and product.precio_venta > 0:
        product.porcentaje_ganancia = round(((product.precio_venta - product.precio_costo) / product.precio_costo) * 100, 2)

    sync_all_combo_stocks()
    db.session.commit()
    out = product.to_dict()
    if is_combo_product(product):
        build_combo_live_options_and_components(out, load_products_by_sku())
    return jsonify(out)


@products_bp.route('/<int:id>', methods=['DELETE'])
@admin_required
def delete_product(id):
    product = Product.query.get_or_404(id)
    product.activo = False
    sync_all_combo_stocks()
    db.session.commit()
    return jsonify({'message': 'Producto dado de baja del catálogo público.', 'product': product.to_dict()})


@products_bp.route('/categorias', methods=['GET'])
def get_categories():
    cats = Category.query.order_by(Category.id.asc()).all()
    return jsonify([c.to_dict() for c in cats])


@products_bp.route('/marcas', methods=['GET'])
def get_brands():
    brands = Brand.query.order_by(Brand.nombre.asc()).all()
    return jsonify([b.to_dict() for b in brands])


@products_bp.route('/stock-critico', methods=['GET'])
def stock_critico():
    products = Product.query.filter(
        Product.activo.is_(True),
        Product.stock <= Product.stock_minimo
    ).order_by(Product.stock.asc()).all()
    return jsonify([p.to_dict() for p in products])
