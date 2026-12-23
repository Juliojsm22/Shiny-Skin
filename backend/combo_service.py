"""
Motor de Combos Navideños Virtuales (BOM / Recetas de Componentes) — SISCO Shiny Skin.

Cada Combo Navideño (NAV-CMB-001 .. NAV-CMB-044) es un paquete armable a partir de
productos individuales del inventario físico real:
  - Su stock disponible (Tienda, Casa y Total) se calcula automáticamente según las
    existencias reales de sus productos componentes (mínimo armable).
  - Al vender un combo (Web, Pedidos Manuales, POS Facturación o Colectivo), se
    descuentan automáticamente cada producto componente (y tono/variante elegido) con
    su costo PEPS/FIFO real, y se sincroniza la disponibilidad de todos los combos.
  - Al cancelar un pedido o anular una factura con combo, se devuelven exactamente
    los componentes, tonos y lotes PEPS originales.
  - En Inventario General, KPIs y Cierre de Mes, los combos NO duplican unidades ni
    valor monetario del inventario físico.
"""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Optional

from models import (
    db,
    Product,
    InventoryLot,
    InventoryMovement,
    Order,
    OrderItem,
    Invoice,
    InvoiceItem,
    SystemState,
)
from fifo_service import consume_fifo_lots, restore_fifo_lots, sync_product_cost_from_lots

COMBO_BOM_SYNC_VERSION = '2026-combo-bom-v1'
COMBO_MOV_MARKER = '[combo-bom]'


def _norm(text: str) -> str:
    s = unicodedata.normalize('NFKD', str(text or '').strip().lower())
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    s = s.replace('\u2019', "'").replace('\u2018', "'").replace('`', "'")
    s = re.sub(r'\s+', ' ', s)
    return s.strip()


# Receta oficial (BOM) de los 44 Combos Navideños verificada al centavo contra el catálogo oficial
COMBO_BOM_SPECS: dict[str, list[dict]] = {
    'NAV-CMB-001': [
        {'type': 'fixed', 'sku': 'SKN-S14-012'},  # SKIN1004 Hyalu-Cica Sun Serum Twin Pack
        {'type': 'fixed', 'sku': 'SKN-CSX-001'},  # COSRX Acne Pimple Master Patch
    ],
    'NAV-CMB-002': [
        {'type': 'shades', 'sku': 'MKP-MAY-010', 'label': 'Tono Base Maybelline Fit Me (30 ml)'},
        {'type': 'shades', 'sku': 'MKP-SHG-002', 'label': 'Tono Blush SHEGLAM'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-003': [
        {'type': 'fixed', 'sku': 'SKN-S14-003'},  # SKIN1004 Madagascar Centella Double Cleansing Duo
    ],
    'NAV-CMB-004': [
        {'type': 'fixed', 'sku': 'SKN-S14-007'},  # SKIN1004 Madagascar Centella Ampoule Kit
    ],
    'NAV-CMB-005': [
        {'type': 'skus', 'label': 'Versión Gel Bioderma (500 ml)', 'choices': [
            {'label': 'Sensibio (Piel Sensible)', 'sku': 'SKN-BDM-001'},
            {'label': 'Sébium (Piel Mixta/Grasa)', 'sku': 'SKN-BDM-003'},
        ]},
        {'type': 'shades', 'sku': 'SKN-BDM-005', 'label': 'Agua Micelar Bioderma (100 ml)'},
    ],
    'NAV-CMB-006': [
        {'type': 'shades', 'sku': 'MKP-HDA-001', 'label': 'Tono Polvo HUDA BEAUTY (6 g)'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-007': [
        {'type': 'fixed', 'sku': 'SKN-ORD-013'},  # The Ordinary Vitamin C Suspension 23% + HA
        {'type': 'fixed', 'sku': 'SKN-CSX-004'},  # COSRX Centella Water Alcohol-Free Toner
    ],
    'NAV-CMB-008': [
        {'type': 'fixed', 'sku': 'SKN-PRT-001'},  # Purito Seoul Mighty Bamboo Panthenol Cream
        {'type': 'fixed', 'sku': 'SKN-BDC-001'},  # Biodance Bio-Collagen Real Deep Mask (Unidad)
    ],
    'NAV-CMB-009': [
        {'type': 'fixed', 'sku': 'SLF-MIE-001'},  # MIELLE Rosemary Mint Oil
        {'type': 'fixed', 'sku': 'SLF-ELZ-001'},  # Elizavecca CER-100 Hair Protein Treatment
    ],
    'NAV-CMB-010': [
        {'type': 'shades', 'sku': 'MKP-MSH-001', 'label': 'Tono MISSHA BB Cream SPF 42 (50 ml)'},
        {'type': 'shades', 'sku': 'MKP-SHG-002', 'label': 'Tono Blush SHEGLAM'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-011': [
        {'type': 'fixed', 'sku': 'SLF-ELZ-001'},  # Elizavecca CER-100 Hair Protein Treatment
        {'type': 'fixed', 'sku': 'SLF-ELZ-002'},  # Elizavecca CER-100 Protein Ion Injection
    ],
    'NAV-CMB-012': [
        {'type': 'fixed', 'sku': 'SKN-BOJ-001'},  # Beauty of Joseon Matte Sun Stick
        {'type': 'shades', 'sku': 'MKP-ETD-001', 'label': 'Tono ETUDE Dear Darling Water Tint'},
    ],
    'NAV-CMB-013': [
        {'type': 'fixed', 'sku': 'SKN-CLX-001'},  # celimax The Real Noni Acne Bubble Cleanser
        {'type': 'fixed', 'sku': 'SKN-CSX-001'},  # COSRX Acne Pimple Master Patch
    ],
    'NAV-CMB-014': [
        {'type': 'shades', 'sku': 'MKP-ELF-013', 'label': 'Tono Contorno e.l.f. Camo'},
        {'type': 'shades', 'sku': 'MKP-ELF-002', 'label': 'Tono Blush e.l.f. Camo'},
    ],
    'NAV-CMB-015': [
        {'type': 'shades', 'sku': 'MKP-TIR-002', 'label': 'Tono TIRTIR Cushion Mini (4.5 g)'},
        {'type': 'shades', 'sku': 'MKP-ELF-002', 'label': 'Tono Blush e.l.f. Camo'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-016': [
        {'type': 'shades', 'sku': 'MKP-NYX-006', 'label': 'Tono NYX Jelly Job Lip Gloss (7.5 ml)'},
        {'type': 'skus', 'label': 'Tono Maybelline Sunkisser Blush', 'choices': [
            {'label': 'Shades On', 'sku': 'MKP-MAY-002'},
            {'label': 'City Sizzle', 'sku': 'MKP-MAY-003'},
        ]},
    ],
    'NAV-CMB-017': [
        {'type': 'skus', 'label': 'Primer producto Good Molecules', 'choices': [
            {'label': 'Hydrating Facial Cleansing Gel (200 ml)', 'sku': 'SKN-GDM-007'},
            {'label': 'Discoloration Correcting Serum (30 ml)', 'sku': 'SKN-GDM-004'},
        ]},
        {'type': 'fixed', 'sku': 'SKN-GDM-002'},  # Good Molecules Hyaluronic Acid Serum
    ],
    'NAV-CMB-018': [
        {'type': 'fixed', 'sku': 'SKN-CLX-002'},  # celimax The Real Noni Energy Ampoule
        {'type': 'fixed', 'sku': 'SKN-ELZ-001'},  # Elizavecca Witch Piggy Blemish Spot Patch
    ],
    'NAV-CMB-019': [
        {'type': 'shades', 'sku': 'MKP-NYX-001', 'label': 'Tono NYX Fat Oil Lip Drip'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-020': [
        {'type': 'shades', 'sku': 'MKP-ELF-005', 'label': 'Tono e.l.f. Glow Reviver Lip Oil'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-021': [
        {'type': 'shades', 'sku': 'MKP-RHD-001', 'label': 'Tono rhode Peptide Lip Tint'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-022': [
        {'type': 'shades', 'sku': 'MKP-SHG-002', 'label': 'Tono Blush SHEGLAM'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-023': [
        {'type': 'shades', 'sku': 'MKP-PIX-001', 'label': 'Tono Pixi On-the-Glow Blush'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-024': [
        {'type': 'shades', 'sku': 'MKP-ELF-003', 'label': 'Tono e.l.f. Halo Glow (31.5 ml)'},
        {'type': 'shades', 'sku': 'MKP-ELF-005', 'label': 'Tono e.l.f. Lip Oil'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-025': [
        {'type': 'fixed', 'sku': 'SKN-S14-016'},  # SKIN1004 Poremizing Travel Kit
    ],
    'NAV-CMB-026': [
        {'type': 'fixed', 'sku': 'MKP-BSM-001'},  # BS-MALL Makeup Brush Set 18 Pcs
        {'type': 'shades', 'sku': 'MKP-ELF-002', 'label': 'Tono Blush e.l.f. Camo'},
    ],
    'NAV-CMB-027': [
        {'type': 'shades', 'sku': 'MKP-MAY-011', 'label': 'Tono Base Maybelline Super Stay 30H (30 ml)'},
        {'type': 'fixed', 'sku': 'MKP-TIR-003'},  # TIRTIR Mask Fit Makeup Fixer
    ],
    'NAV-CMB-028': [
        {'type': 'fixed', 'sku': 'SKN-ORD-015'},  # The Ordinary The Acne Set (3 Productos)
        {'type': 'fixed', 'sku': 'SKN-CSX-001'},  # COSRX Acne Pimple Master Patch
    ],
    'NAV-CMB-029': [
        {'type': 'shades', 'sku': 'MKP-ELF-009', 'label': 'Aroma e.l.f. Squeeze Me Duo Balm'},
        {'type': 'fixed', 'sku': 'MKP-ELF-014'},  # e.l.f. Instant Lift Brow Pencil
    ],
    'NAV-CMB-030': [
        {'type': 'skus', 'label': 'Aroma Sol de Janeiro Mist (90 ml)', 'choices': [
            {'label': 'Cheirosa 40', 'sku': 'SLF-SDJ-001'},
            {'label': 'Cheirosa 59', 'sku': 'SLF-SDJ-002'},
            {'label': 'Cheirosa 62', 'sku': 'SLF-SDJ-003'},
            {'label': 'Cheirosa 68', 'sku': 'SLF-SDJ-004'},
        ]},
        {'type': 'fixed', 'sku': 'SLF-ELZ-001'},  # Elizavecca CER-100 Hair Protein Treatment
    ],
    'NAV-CMB-031': [
        {'type': 'fixed', 'sku': 'SKN-S14-015'},  # SKIN1004 Hyalu-Cica Travel Kit
    ],
    'NAV-CMB-032': [
        {'type': 'shades', 'sku': 'MKP-TIR-001', 'label': 'Tono TIRTIR Cushion Full Size (18 g)'},
        {'type': 'shades', 'sku': 'MKP-SHG-002', 'label': 'Tono Blush SHEGLAM'},
    ],
    'NAV-CMB-033': [
        {'type': 'fixed', 'sku': 'SKN-CRV-014'},  # CeraVe Moisturizing Cream (19 oz)
        {'type': 'fixed', 'sku': 'MKP-AQP-001'},  # Aquaphor Lip Repair Stick
    ],
    'NAV-CMB-034': [
        {'type': 'skus', 'label': 'Versión Gel Bioderma (200 ml)', 'choices': [
            {'label': 'Sensibio (Piel Sensible)', 'sku': 'SKN-BDM-002'},
            {'label': 'Sébium (Piel Mixta/Grasa)', 'sku': 'SKN-BDM-004'},
        ]},
        {'type': 'fixed', 'sku': 'SKN-GDM-002'},  # Good Molecules Hyaluronic Acid Serum
    ],
    'NAV-CMB-035': [
        {'type': 'shades', 'sku': 'MKP-MAY-007', 'label': 'Tono Maybelline Lifter Gloss'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-036': [
        {'type': 'shades', 'sku': 'MKP-NYX-006', 'label': 'Tono NYX Jelly Job Lip Gloss (7.5 ml)'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-037': [
        {'type': 'shades', 'sku': 'MKP-MAY-006', 'label': 'Tono Maybelline Matte Ink'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-038': [
        {'type': 'shades', 'sku': 'MKP-MAY-008', 'label': 'Tono Maybelline Vinyl Ink'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-039': [
        {'type': 'shades', 'sku': 'MKP-MAY-001', 'label': 'Tono Maybelline Teddy Tint'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-040': [
        {'type': 'shades', 'sku': 'MKP-ELF-011', 'label': 'Tono e.l.f. Glow Reviver Slipstick'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-041': [
        {'type': 'shades', 'sku': 'MKP-ELF-006', 'label': 'Tono e.l.f. Melting Lip Balm'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-042': [
        {'type': 'shades', 'sku': 'MKP-ETD-001', 'label': 'Tono ETUDE Dear Darling Water Tint'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-043': [
        {'type': 'shades', 'sku': 'MKP-ELF-009', 'label': 'Aroma e.l.f. Squeeze Me Duo Balm'},
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
    'NAV-CMB-044': [
        {'type': 'fixed', 'sku': 'MKP-AQP-001'},  # Aquaphor Lip Repair Stick
        {'type': 'shades', 'sku': 'MKP-ELF-004', 'label': 'Tono Lip Liner e.l.f.'},
    ],
}


def is_combo_sku(sku: Optional[str]) -> bool:
    return str(sku or '').strip().upper() in COMBO_BOM_SPECS


def is_combo_product(product: Optional[Product]) -> bool:
    if not product:
        return False
    return is_combo_sku(product.sku)


def get_combo_units_per_pack(product_or_sku) -> int:
    """Devuelve la cantidad real de productos físicos incluidos en 1 unidad del combo (1 si no es combo)."""
    sku = product_or_sku.sku if hasattr(product_or_sku, 'sku') else product_or_sku
    bom = COMBO_BOM_SPECS.get(str(sku or '').strip().upper())
    if not bom:
        return 1
    return max(1, sum(max(1, int(slot.get('qty', 1))) for slot in bom))


def load_products_by_sku() -> dict[str, Product]:
    return {
        str(p.sku).strip().upper(): p
        for p in Product.query.all()
        if p.sku
    }


def _short_slot_label(label: str) -> str:
    txt = re.sub(r'^(Tono|Aroma|Versi[oó]n|Primer producto)\s+', '', str(label or '').strip(), flags=re.I)
    txt = re.sub(r'\([^)]*\)', '', txt)
    return re.sub(r'\s+', ' ', txt).strip()


def compute_combo_availability(sku: str, products_by_sku: dict[str, Product]) -> dict:
    """
    Calcula en tiempo real cuántos combos pueden armarse con el inventario físico
    actual de sus productos componentes (Tienda, Casa y Total) más el costo real
    y detalle de cada componente.
    """
    sku_u = str(sku or '').strip().upper()
    bom = COMBO_BOM_SPECS.get(sku_u)
    if not bom:
        return {
            'stock_fisico': 0,
            'stock_online': 0,
            'stock': 0,
            'costo_c': 0.0,
            'componentes': [],
        }

    slot_totals = []
    slot_fisicos = []
    costo_sum = 0.0
    comp_summary = []

    for slot in bom:
        qty_req = max(1, int(slot.get('qty') or 1))
        stype = slot['type']
        if stype == 'skus':
            tot = 0
            fis = 0
            onl = 0
            chosen_cost = None
            first_cost = None
            choice_details = []
            for ch in slot.get('choices', []):
                c_sku = str(ch['sku']).strip().upper()
                comp = products_by_sku.get(c_sku)
                c_tot = max(0, int(comp.stock or 0)) if (comp and comp.activo) else 0
                c_fis = max(0, int(comp.stock_fisico or 0)) if (comp and comp.activo) else 0
                c_onl = max(0, int(comp.stock_online or 0)) if (comp and comp.activo) else 0
                tot += c_tot
                fis += c_fis
                onl += c_onl
                if comp:
                    c_val = float(comp.precio_costo or 0.0)
                    if first_cost is None:
                        first_cost = c_val
                    if c_tot > 0 and chosen_cost is None:
                        chosen_cost = c_val
                choice_details.append({
                    'sku': c_sku,
                    'label': ch['label'],
                    'stock': c_tot,
                    'stock_fisico': c_fis,
                    'stock_online': c_onl,
                })
            slot_totals.append(tot // qty_req)
            slot_fisicos.append(fis // qty_req)
            costo_sum += (chosen_cost if chosen_cost is not None else (first_cost or 0.0)) * qty_req
            comp_summary.append({
                'tipo': 'elegible',
                'label': slot.get('label') or 'Opción',
                'stock': tot,
                'stock_fisico': fis,
                'stock_online': onl,
                'qty': qty_req,
                'opciones': choice_details,
            })
        else:
            c_sku = str(slot['sku']).strip().upper()
            comp = products_by_sku.get(c_sku)
            c_tot = max(0, int(comp.stock or 0)) if (comp and comp.activo) else 0
            c_fis = max(0, int(comp.stock_fisico or 0)) if (comp and comp.activo) else 0
            c_onl = max(0, int(comp.stock_online or 0)) if (comp and comp.activo) else 0
            slot_totals.append(c_tot // qty_req)
            slot_fisicos.append(c_fis // qty_req)
            if comp:
                costo_sum += float(comp.precio_costo or 0.0) * qty_req
            comp_summary.append({
                'tipo': 'tonos' if stype == 'shades' else 'fijo',
                'sku': c_sku,
                'product_id': comp.id if comp else None,
                'nombre': comp.nombre if comp else c_sku,
                'codigo': (comp.codigo or '').strip().upper() if comp and comp.codigo else None,
                'stock': c_tot,
                'stock_fisico': c_fis,
                'stock_online': c_onl,
                'qty': qty_req,
            })

    avail_total = min(slot_totals) if slot_totals else 0
    avail_fisico = min(avail_total, min(slot_fisicos)) if slot_fisicos else 0
    avail_online = max(0, avail_total - avail_fisico)
    return {
        'stock_fisico': avail_fisico,
        'stock_online': avail_online,
        'stock': avail_total,
        'costo_c': round(costo_sum, 2),
        'componentes': comp_summary,
    }


def sync_all_combo_stocks(products_by_sku: Optional[dict[str, Product]] = None) -> dict:
    """
    Sincroniza stock_fisico, stock_online, stock, precio_costo y porcentaje_ganancia
    de todos los Combos Navideños existentes a partir del inventario real de sus
    productos componentes, y limpia cualquier lote PEPS fantasma sobre SKUs de combo.
    NO hace commit (lo controla el caller).
    """
    by_sku = products_by_sku if products_by_sku is not None else load_products_by_sku()
    updated = 0
    combo_ids = []
    for sku, prod in by_sku.items():
        if sku not in COMBO_BOM_SPECS:
            continue
        combo_ids.append(prod.id)
        avail = compute_combo_availability(sku, by_sku)
        prod.stock_fisico = avail['stock_fisico']
        prod.stock_online = avail['stock_online']
        prod.stock = avail['stock']
        if avail['costo_c'] > 0:
            prod.precio_costo = avail['costo_c']
            if (prod.precio_final or 0) > 0:
                prod.porcentaje_ganancia = round(((prod.precio_final - prod.precio_costo) / prod.precio_costo) * 100.0, 2)
        updated += 1

    # Los combos son paquetes virtuales: nunca deben tener lotes PEPS propios duplicando valoración
    if combo_ids:
        InventoryLot.query.filter(InventoryLot.product_id.in_(combo_ids)).delete(synchronize_session=False)

    return {'combos_synced': updated}


def build_combo_live_options_and_components(p_dict: dict, products_by_sku: dict[str, Product]) -> None:
    """
    Enriquece el dict de un producto Combo con:
      - es_combo: True
      - stock, stock_fisico, stock_online calculados al instante desde componentes
      - combo_componentes: detalle de existencias de cada producto que conforma el combo
      - combo_opciones: grupos seleccionables con solo tonos/versiones con stock > 0
      - tono: resumen legible de las opciones disponibles
    """
    sku = str(p_dict.get('sku') or '').strip().upper()
    bom = COMBO_BOM_SPECS.get(sku)
    if not bom:
        p_dict['es_combo'] = False
        return

    avail = compute_combo_availability(sku, products_by_sku)
    p_dict['es_combo'] = True
    p_dict['stock_fisico'] = avail['stock_fisico']
    p_dict['stock_online'] = avail['stock_online']
    p_dict['stock'] = avail['stock']
    p_dict['stock_critico'] = avail['stock'] <= int(p_dict.get('stock_minimo') or 0)
    p_dict['combo_componentes'] = avail['componentes']

    live_groups = []
    tono_parts = []
    for slot in bom:
        stype = slot['type']
        if stype == 'fixed':
            continue
        label = slot['label']
        opts = []
        if stype == 'shades':
            comp = products_by_sku.get(str(slot['sku']).strip().upper())
            if comp and comp.activo:
                st_map = comp.get_stock_tonos()
                img_map = comp.get_imagenes_tonos()
                ct_map = comp.get_codigos_tonos()
                ordered_shades = [s.strip() for s in str(comp.tono or '').split(',') if s.strip()]
                if st_map:
                    seen = set()
                    candidates = list(ordered_shades) + [k for k in st_map.keys() if k not in ordered_shades]
                    for sh in candidates:
                        if sh in seen:
                            continue
                        seen.add(sh)
                        entry = st_map.get(sh)
                        if not entry:
                            norm_sh = _norm(sh)
                            for mk, mv in st_map.items():
                                if _norm(mk) == norm_sh:
                                    entry = mv
                                    break
                        st_val = int((entry or {}).get('stock') or 0)
                        if st_val > 0:
                            img_u = img_map.get(sh)
                            if not img_u:
                                norm_sh = _norm(sh)
                                for ik, iv in img_map.items():
                                    if _norm(ik) == norm_sh:
                                        img_u = iv
                                        break
                            t_code = ct_map.get(sh) or comp.resolve_tone_code(sh) or ''
                            opts.append({
                                'value': sh,
                                'stock': st_val,
                                'stock_fisico': int((entry or {}).get('fisico') or 0),
                                'stock_online': int((entry or {}).get('online') or 0),
                                'sku': comp.sku,
                                'codigo': t_code,
                                'imagen': img_u or comp.imagen_url or '',
                            })
                elif int(comp.stock or 0) > 0:
                    for sh in ordered_shades:
                        opts.append({
                            'value': sh,
                            'stock': int(comp.stock or 0),
                            'stock_fisico': int(comp.stock_fisico or 0),
                            'stock_online': int(comp.stock_online or 0),
                            'sku': comp.sku,
                            'codigo': comp.codigo or '',
                            'imagen': img_map.get(sh) or comp.imagen_url or '',
                        })
        elif stype == 'skus':
            for ch in slot.get('choices', []):
                comp = products_by_sku.get(str(ch['sku']).strip().upper())
                if comp and comp.activo and int(comp.stock or 0) > 0:
                    opts.append({
                        'value': ch['label'],
                        'stock': int(comp.stock or 0),
                        'stock_fisico': int(comp.stock_fisico or 0),
                        'stock_online': int(comp.stock_online or 0),
                        'sku': comp.sku,
                        'codigo': comp.codigo or '',
                        'imagen': comp.imagen_url or '',
                    })

        live_groups.append({
            'label': label,
            'options': opts,
        })
        if opts:
            tono_parts.append(f"{label}: {', '.join(o['value'] for o in opts)}")

    if live_groups:
        p_dict['combo_opciones'] = live_groups
        p_dict['tono'] = ' | '.join(tono_parts)


def _extract_combo_option_segments(tono_text: str) -> list[tuple[str, str]]:
    """
    Parsea cadenas de opciones de combo como:
      "Base Maybelline Fit Me: 222 · Blush SHEGLAM: Candy Apple · Lip Liner e.l.f.: Truth or Bare"
    o "Lip Combo 3 (...) (rhode Peptide Lip Tint: Espresso · Lip Liner e.l.f.: Dark Cocoa)"
    en pares [(label_norm, value_raw), ...].
    """
    raw = str(tono_text or '').strip()
    if not raw:
        return []
    # Si viene el nombre completo del item "Nombre Combo (opt1 · opt2)", extraer el último bloque entre paréntesis
    if raw.endswith(')') and '(' in raw:
        # Buscar si hay paréntesis con ":" o "·" que representen opciones elegidas
        depth = 0
        last_open = -1
        for i in range(len(raw) - 1, -1, -1):
            if raw[i] == ')':
                depth += 1
            elif raw[i] == '(':
                depth -= 1
                if depth == 0:
                    last_open = i
                    break
        if last_open > 0:
            inner = raw[last_open + 1:-1].strip()
            if ':' in inner or '·' in inner or '|' in inner:
                raw = inner

    parts = [p.strip() for p in re.split(r'\s*[·|]\s*', raw) if p.strip()]
    segments = []
    for part in parts:
        if ':' in part:
            k, v = part.split(':', 1)
            segments.append((_norm(k), v.strip()))
        else:
            segments.append(('', part.strip()))
    return segments


def _match_shade_value(comp: Product, raw_val: str) -> Optional[str]:
    if not raw_val:
        return None
    direct = comp.resolve_tone_key(raw_val)
    if direct:
        return direct
    st_map = comp.get_stock_tonos()
    if not st_map:
        return None
    nv = _norm(raw_val)
    if not nv:
        return None
    # Coincidencia normalizada (sin acentos) o prefijo/inclusión (p.ej. si vino truncado a 80 chars)
    for k in st_map.keys():
        if _norm(k) == nv:
            return k
    if len(nv) >= 3:
        for k in st_map.keys():
            nk = _norm(k)
            if nk.startswith(nv) or nv.startswith(nk) or nv in nk:
                return k
    return None


def _pick_best_shade(comp: Product, prefer_fisico: bool = False) -> Optional[str]:
    st_map = comp.get_stock_tonos()
    if not st_map:
        return None
    candidates = []
    for k, info in st_map.items():
        tot = int(info.get('stock') or 0)
        pref = int(info.get('fisico') or 0) if prefer_fisico else int(info.get('online') or 0)
        if tot > 0:
            candidates.append((pref, tot, k))
    if not candidates:
        return None
    candidates.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    return candidates[0][2]


def _pick_best_choice(choices: list[dict], products_by_sku: dict[str, Product], prefer_fisico: bool = False) -> Optional[tuple[Product, str]]:
    cands = []
    for ch in choices:
        comp = products_by_sku.get(str(ch['sku']).strip().upper())
        if not comp or not comp.activo:
            continue
        tot = int(comp.stock or 0)
        pref = int(comp.stock_fisico or 0) if prefer_fisico else int(comp.stock_online or 0)
        if tot > 0:
            cands.append((pref, tot, comp, ch['label']))
    if not cands:
        return None
    cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return cands[0][2], cands[0][3]


def resolve_combo_components(
    sku: str,
    tono_text: str,
    products_by_sku: dict[str, Product],
    prefer_fisico: bool = False,
    strict: bool = True,
) -> tuple[list[dict], str, Optional[str]]:
    """
    Resuelve los componentes exactos (product, tono, qty_per_combo, display_choice)
    para un Combo Navideño dado el texto de opciones elegidas.

    Retorna: (resolved_list, canonical_tono_str, error_msg_or_None)
    """
    sku_u = str(sku or '').strip().upper()
    bom = COMBO_BOM_SPECS.get(sku_u)
    if not bom:
        return [], '', f'Receta de combo no definida para {sku_u}.'

    segments = _extract_combo_option_segments(tono_text)
    used_seg_idxs = set()
    resolved = []
    canon_parts = []

    def _find_segment_for_slot(slot_label: str, matcher_fn):
        short_n = _norm(_short_slot_label(slot_label))
        full_n = _norm(slot_label)
        # 1. Buscar segmento cuya etiqueta coincida con el slot
        for idx, (lbl_n, val_raw) in enumerate(segments):
            if idx in used_seg_idxs:
                continue
            if lbl_n and (lbl_n == short_n or lbl_n == full_n or (len(lbl_n) >= 4 and (lbl_n in full_n or short_n in lbl_n))):
                matched = matcher_fn(val_raw)
                if matched is not None:
                    used_seg_idxs.add(idx)
                    return matched
        # 2. Buscar segmento cuyo valor coincida directamente con una opción válida del slot
        for idx, (lbl_n, val_raw) in enumerate(segments):
            if idx in used_seg_idxs:
                continue
            matched = matcher_fn(val_raw)
            if matched is not None:
                used_seg_idxs.add(idx)
                return matched
        return None

    for slot in bom:
        qty_req = max(1, int(slot.get('qty') or 1))
        stype = slot['type']
        slot_label = slot.get('label') or ''
        short_lbl = _short_slot_label(slot_label)

        if stype == 'fixed':
            c_sku = str(slot['sku']).strip().upper()
            comp = products_by_sku.get(c_sku)
            if not comp:
                return [], '', f'El componente "{c_sku}" del combo no existe en catálogo.'
            resolved.append({
                'product': comp,
                'tono': None,
                'qty': qty_req,
                'label': comp.nombre,
            })

        elif stype == 'shades':
            c_sku = str(slot['sku']).strip().upper()
            comp = products_by_sku.get(c_sku)
            if not comp:
                return [], '', f'El componente "{c_sku}" del combo no existe en catálogo.'
            st_map = comp.get_stock_tonos()
            if not st_map:
                resolved.append({'product': comp, 'tono': None, 'qty': qty_req, 'label': comp.nombre})
                continue

            avail_shades = [k for k, info in st_map.items() if int(info.get('stock') or 0) > 0]
            matched_shade = _find_segment_for_slot(slot_label, lambda v: _match_shade_value(comp, v))

            if matched_shade is None:
                if len(avail_shades) == 1:
                    matched_shade = avail_shades[0]
                elif not strict:
                    matched_shade = _pick_best_shade(comp, prefer_fisico=prefer_fisico)
                else:
                    if not avail_shades:
                        return [], '', f'El componente "{comp.nombre}" del combo está agotado.'
                    return [], '', f'Debes seleccionar "{slot_label}" para el combo.'

            if matched_shade is not None:
                canon_parts.append(f'{short_lbl}: {matched_shade}' if short_lbl else matched_shade)
            resolved.append({
                'product': comp,
                'tono': matched_shade,
                'qty': qty_req,
                'label': f'{comp.nombre} ({matched_shade})' if matched_shade else comp.nombre,
            })

        elif stype == 'skus':
            choices = slot.get('choices', [])

            def _match_sku_choice(val_raw: str):
                nv = _norm(val_raw)
                if not nv:
                    return None
                for ch in choices:
                    cl = _norm(ch['label'])
                    c_sku = str(ch['sku']).strip().upper()
                    comp = products_by_sku.get(c_sku)
                    if not comp:
                        continue
                    if nv == cl or nv == _norm(c_sku) or (len(nv) >= 3 and (nv in cl or cl.startswith(nv) or nv in _norm(comp.nombre))):
                        return (comp, ch['label'])
                return None

            matched_pair = _find_segment_for_slot(slot_label, _match_sku_choice)
            if matched_pair is None:
                avail_choices = [
                    (products_by_sku[str(ch['sku']).strip().upper()], ch['label'])
                    for ch in choices
                    if str(ch['sku']).strip().upper() in products_by_sku
                    and products_by_sku[str(ch['sku']).strip().upper()].activo
                    and int(products_by_sku[str(ch['sku']).strip().upper()].stock or 0) > 0
                ]
                if len(avail_choices) == 1:
                    matched_pair = avail_choices[0]
                elif not strict:
                    matched_pair = _pick_best_choice(choices, products_by_sku, prefer_fisico=prefer_fisico)
                else:
                    if not avail_choices:
                        return [], '', f'"{slot_label}" del combo está agotado.'
                    return [], '', f'Debes seleccionar "{slot_label}" para el combo.'

            if matched_pair is None:
                # Incluso en modo no estricto si todas las opciones están en 0, usar la primera para trazabilidad
                first_comp = products_by_sku.get(str(choices[0]['sku']).strip().upper())
                if not first_comp:
                    return [], '', f'Componente no encontrado para "{slot_label}".'
                matched_pair = (first_comp, choices[0]['label'])

            comp, ch_lbl = matched_pair
            canon_parts.append(f'{short_lbl}: {ch_lbl}' if short_lbl else ch_lbl)
            resolved.append({
                'product': comp,
                'tono': None,
                'qty': qty_req,
                'label': f'{comp.nombre}',
            })

    return resolved, ' · '.join(canon_parts), None


def validate_sale_lines_with_combos(
    lineas_raw: list[tuple[Product, str, int]],
    products_by_sku: dict[str, Product],
    prefer_fisico: bool = False,
) -> tuple[dict, Optional[str]]:
    """
    Valida la disponibilidad REAL y COMBINADA de todos los productos individuales y
    componentes de combos en una misma venta (impide sobreventa cuando el carrito
    mezcla un combo con uno de sus productos individuales o dos combos que comparten
    un mismo producto/tono).

    lineas_raw: lista de (product, tono_raw, qty)
    Retorna: (resolved_meta_by_index, error_msg_or_None)
    """
    demand_prod_total: dict[int, int] = {}
    demand_prod_tone: dict[tuple[int, str], int] = {}
    prod_objs: dict[int, Product] = {}
    resolved_meta: dict[int, dict] = {}

    for idx, (product, tono_raw, qty) in enumerate(lineas_raw):
        qty = int(qty or 0)
        if is_combo_product(product):
            comp_list, canon_tono, err = resolve_combo_components(
                product.sku,
                tono_raw,
                products_by_sku,
                prefer_fisico=prefer_fisico,
                strict=True,
            )
            if err:
                return {}, f'{product.nombre}: {err}'
            resolved_meta[idx] = {
                'is_combo': True,
                'canonical_tono': canon_tono,
                'components': comp_list,
            }
            for c in comp_list:
                comp = c['product']
                c_qty = int(c['qty']) * qty
                c_tono = c['tono']
                prod_objs[comp.id] = comp
                demand_prod_total[comp.id] = demand_prod_total.get(comp.id, 0) + c_qty
                if c_tono:
                    tk = (comp.id, c_tono)
                    demand_prod_tone[tk] = demand_prod_tone.get(tk, 0) + c_qty
        else:
            st_map = product.get_stock_tonos()
            canon_tono = tono_raw or ''
            if st_map:
                if not canon_tono:
                    return {}, f'Debes seleccionar el tono/variante para "{product.nombre}".'
                tkey = product.resolve_tone_key(canon_tono)
                if tkey is None:
                    return {}, f'El tono/variante "{canon_tono}" no existe para "{product.nombre}".'
                canon_tono = tkey
            resolved_meta[idx] = {
                'is_combo': False,
                'canonical_tono': canon_tono,
                'components': [],
            }
            prod_objs[product.id] = product
            demand_prod_total[product.id] = demand_prod_total.get(product.id, 0) + qty
            if canon_tono and st_map:
                tk = (product.id, canon_tono)
                demand_prod_tone[tk] = demand_prod_tone.get(tk, 0) + qty

    # Validar stock acumulado por tono específico
    for (pid, tkey), req_qty in demand_prod_tone.items():
        comp = prod_objs[pid]
        avail_t = comp.get_tone_stock(tkey)
        if avail_t is not None and avail_t < req_qty:
            return {}, (
                f'Stock insuficiente para "{comp.nombre}" en variante "{tkey}" '
                f'(disponible: {avail_t}, solicitado en esta venta: {req_qty}).'
            )

    # Validar stock total acumulado por producto
    for pid, req_qty in demand_prod_total.items():
        comp = prod_objs[pid]
        avail = int(comp.stock or 0)
        if avail < req_qty:
            return {}, (
                f'Stock insuficiente para "{comp.nombre}" '
                f'(disponible: {avail}, solicitado en esta venta: {req_qty}).'
            )

    return resolved_meta, None


def deduct_combo_components(
    combo_product: Product,
    qty: int,
    resolved_components: list[dict],
    prefer_fisico: bool,
    ref_label: str,
    user_id: Optional[int],
    sale_dt,
    allow_clamp: bool = False,
) -> dict:
    """
    Descuenta del inventario físico real y de lotes PEPS cada componente de un combo
    vendido, registrando movimientos de Kardex trazables con marcador [combo-bom].
    Retorna el costo FIFO agregado y el breakdown JSON para reversión exacta.
    """
    qty = max(1, int(qty or 1))
    total_cost_c = 0.0
    comp_records = []

    for c in resolved_components:
        comp: Product = c['product']
        c_tono: Optional[str] = c.get('tono') or None
        req_qty = max(1, int(c.get('qty') or 1)) * qty

        stock_ant = int(comp.stock or 0)
        if allow_clamp:
            if c_tono and comp.get_stock_tonos():
                avail_here = int(comp.get_tone_stock(c_tono) or 0)
            else:
                avail_here = stock_ant
            deduct_qty = min(req_qty, max(0, avail_here))
        else:
            deduct_qty = req_qty

        if deduct_qty > 0:
            fifo = consume_fifo_lots(comp, deduct_qty, prefer_fisico=prefer_fisico, tono=c_tono)
            ubicacion = comp.deduct_stock(deduct_qty, prefer_fisico=prefer_fisico, tono=c_tono)
            sync_product_cost_from_lots(comp)
            c_unit = float(fifo['costo_unitario_c'] or 0.0)
            c_tot = float(fifo['costo_total_c'] or 0.0)
            lots_list = json.loads(fifo['breakdown_json']) if fifo.get('breakdown_json') else []

            motivo = (
                f'{ref_label} · Componente de {combo_product.sku}'
                + (f' [{c_tono}]' if c_tono else '')
                + f' {COMBO_MOV_MARKER}'
            )[:200]
            db.session.add(InventoryMovement(
                product_id=comp.id,
                tipo='venta',
                ubicacion=ubicacion,
                cantidad=deduct_qty,
                stock_anterior=stock_ant,
                stock_nuevo=comp.stock,
                costo_unitario_c=c_unit,
                costo_total_c=c_tot,
                lot_id=fifo.get('lot_id'),
                motivo=motivo,
                user_id=user_id,
                fecha=sale_dt,
            ))
        else:
            c_unit = round(float(comp.precio_costo or 0.0), 4)
            c_tot = round(c_unit * req_qty, 2)
            ubicacion = 'fisico' if prefer_fisico else 'online'
            lots_list = []

        total_cost_c += c_tot
        comp_records.append({
            'product_id': comp.id,
            'sku': comp.sku,
            'tono': c_tono,
            'qty': deduct_qty if allow_clamp else req_qty,
            'ubicacion': ubicacion,
            'costo_unitario_c': round(c_unit, 4),
            'costo_total_c': round(c_tot, 2),
            'lots': lots_list,
        })

    total_cost_c = round(total_cost_c, 2)
    unit_cost_c = round(total_cost_c / qty, 4) if qty > 0 else 0.0
    breakdown_payload = {
        'is_combo': True,
        'combo_sku': combo_product.sku,
        'components': comp_records,
    }
    return {
        'costo_unitario_c': unit_cost_c,
        'costo_total_c': total_cost_c,
        'breakdown_json': json.dumps(breakdown_payload, ensure_ascii=False),
        'components': comp_records,
    }


def restore_combo_components(
    combo_product: Product,
    qty: int,
    item_nombre: str,
    to_fisico: bool,
    ref_label: str,
    user_id: Optional[int],
    now_ts,
    breakdown_json: Optional[str] = None,
    products_by_sku: Optional[dict[str, Product]] = None,
) -> None:
    """
    Restaura los productos componentes, tonos y lotes PEPS exactos de un combo cuando
    se cancela un pedido o se anula una factura.
    """
    parsed = None
    if breakdown_json:
        try:
            obj = json.loads(breakdown_json)
            if isinstance(obj, dict) and obj.get('is_combo') and isinstance(obj.get('components'), list):
                parsed = obj['components']
        except Exception:
            parsed = None

    if parsed:
        for rec in parsed:
            comp = db.session.get(Product, int(rec['product_id'])) if rec.get('product_id') else None
            if not comp:
                continue
            c_qty = max(0, int(rec.get('qty') or 0))
            if c_qty <= 0:
                continue
            c_tono = rec.get('tono') or None
            rec_to_fis = (rec.get('ubicacion') == 'fisico') if rec.get('ubicacion') in ('fisico', 'online') else to_fisico
            stock_ant = int(comp.stock or 0)
            ubicacion = comp.restore_stock(c_qty, to_fisico=rec_to_fis, tono=c_tono)
            lots_json = json.dumps(rec.get('lots') or [], ensure_ascii=False) if rec.get('lots') else None
            restore_fifo_lots(
                comp,
                c_qty,
                to_fisico=rec_to_fis,
                tono=c_tono,
                breakdown_json=lots_json,
                fallback_costo_c=rec.get('costo_unitario_c'),
            )
            sync_product_cost_from_lots(comp)
            motivo = (
                f'{ref_label} · Devolución componente {combo_product.sku}'
                + (f' [{c_tono}]' if c_tono else '')
                + f' {COMBO_MOV_MARKER}'
            )[:200]
            db.session.add(InventoryMovement(
                product_id=comp.id,
                tipo='anulacion',
                ubicacion=ubicacion,
                cantidad=c_qty,
                stock_anterior=stock_ant,
                stock_nuevo=comp.stock,
                costo_unitario_c=rec.get('costo_unitario_c'),
                costo_total_c=rec.get('costo_total_c'),
                motivo=motivo,
                user_id=user_id,
                fecha=now_ts,
            ))
        return

    # Respaldo si era una venta antigua sin breakdown_json: resolver desde receta BOM
    by_sku = products_by_sku if products_by_sku is not None else load_products_by_sku()
    comp_list, _, err = resolve_combo_components(
        combo_product.sku,
        item_nombre,
        by_sku,
        prefer_fisico=to_fisico,
        strict=False,
    )
    if err or not comp_list:
        return
    for c in comp_list:
        comp: Product = c['product']
        c_tono = c.get('tono') or None
        c_qty = max(1, int(c.get('qty') or 1)) * max(1, int(qty or 1))
        stock_ant = int(comp.stock or 0)
        ubicacion = comp.restore_stock(c_qty, to_fisico=to_fisico, tono=c_tono)
        restore_fifo_lots(comp, c_qty, to_fisico=to_fisico, tono=c_tono, fallback_costo_c=comp.precio_costo)
        motivo = (
            f'{ref_label} · Devolución componente {combo_product.sku}'
            + (f' [{c_tono}]' if c_tono else '')
            + f' {COMBO_MOV_MARKER}'
        )[:200]
        db.session.add(InventoryMovement(
            product_id=comp.id,
            tipo='anulacion',
            ubicacion=ubicacion,
            cantidad=c_qty,
            stock_anterior=stock_ant,
            stock_nuevo=comp.stock,
            costo_unitario_c=comp.precio_costo,
            costo_total_c=round(float(comp.precio_costo or 0) * c_qty, 2),
            motivo=motivo,
            user_id=user_id,
            fecha=now_ts,
        ))


def reconcile_historical_combo_sales(force: bool = False) -> dict:
    """
    Conciliación retroactiva única e idempotente para ventas de combos registradas
    ANTES de activar el descuento automático por componentes (BOM):
      - Revisa todos los pedidos activos (estado != 'cancelado') y facturas directas
        activas (order_id IS NULL, estado != 'anulada') que contengan un Combo Navideño.
      - Si esa venta todavía no tiene su breakdown_json de combo ('is_combo': True)
        ni movimientos [combo-bom] asociados, descuenta las unidades correspondientes
        de cada producto componente (respetando tono/variante y canal) y registra
        movimientos auditables en Kardex.
      - Finalmente sincroniza el stock de los 44 Combos Navideños desde las existencias
        reales actuales de sus componentes.
    """
    state_row = db.session.get(SystemState, 'combo_bom_sync_version')
    by_sku = load_products_by_sku()

    if not force and state_row and state_row.value == COMBO_BOM_SYNC_VERSION:
        sync_res = sync_all_combo_stocks(by_sku)
        db.session.commit()
        return {'already_reconciled': True, 'reconciled_items': 0, **sync_res}

    combo_by_id = {p.id: p for sku, p in by_sku.items() if sku in COMBO_BOM_SPECS}
    reconciled_items = 0
    details = []

    def _already_has_bom(item_obj, ref_code: str) -> bool:
        if item_obj.costo_lotes_json:
            try:
                parsed = json.loads(item_obj.costo_lotes_json)
                if isinstance(parsed, dict) and parsed.get('is_combo'):
                    return True
            except Exception:
                pass
        if ref_code:
            existing_mv = InventoryMovement.query.filter(
                InventoryMovement.motivo.like(f'%{ref_code}%'),
                InventoryMovement.motivo.like(f'%{COMBO_MOV_MARKER}%'),
            ).first()
            if existing_mv:
                return True
        return False

    # 1. Pedidos activos con combos
    if combo_by_id:
        active_order_items = (
            OrderItem.query
            .join(Order, Order.id == OrderItem.order_id)
            .filter(
                Order.estado != 'cancelado',
                OrderItem.product_id.in_(list(combo_by_id.keys())),
            )
            .order_by(Order.fecha.asc(), OrderItem.id.asc())
            .all()
        )
        for oi in active_order_items:
            order = oi.pedido
            combo = combo_by_id.get(oi.product_id)
            if not order or not combo:
                continue
            if _already_has_bom(oi, order.numero_pedido):
                continue
            prefer_fis = (order.canal == 'tienda_fisica')
            comp_list, _, err = resolve_combo_components(
                combo.sku,
                oi.nombre_producto or '',
                by_sku,
                prefer_fisico=prefer_fis,
                strict=False,
            )
            if err or not comp_list:
                continue
            res = deduct_combo_components(
                combo_product=combo,
                qty=int(oi.cantidad or 1),
                resolved_components=comp_list,
                prefer_fisico=prefer_fis,
                ref_label=f'Ajuste retroactivo Pedido {order.numero_pedido}',
                user_id=None,
                sale_dt=order.fecha,
                allow_clamp=True,
            )
            oi.costo_unitario_c = res['costo_unitario_c']
            oi.costo_total_c = res['costo_total_c']
            oi.costo_lotes_json = res['breakdown_json']
            # Si había factura vinculada a este pedido, propagar el costo FIFO real
            if order.invoice:
                for fi in order.invoice.items:
                    if fi.product_id == oi.product_id and fi.cantidad == oi.cantidad and not fi.costo_lotes_json:
                        fi.costo_unitario_c = res['costo_unitario_c']
                        fi.costo_total_c = res['costo_total_c']
                        fi.costo_lotes_json = res['breakdown_json']
                        break
            reconciled_items += 1
            details.append({
                'ref': order.numero_pedido,
                'combo_sku': combo.sku,
                'qty': int(oi.cantidad or 1),
                'components': [(c['sku'], c['tono'], c['qty']) for c in res['components']],
            })

        # 2. Facturas directas POS / Colectivo activas (order_id IS NULL) con combos
        active_inv_items = (
            InvoiceItem.query
            .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
            .filter(
                Invoice.order_id.is_(None),
                Invoice.estado != 'anulada',
                InvoiceItem.product_id.in_(list(combo_by_id.keys())),
            )
            .order_by(Invoice.fecha.asc(), InvoiceItem.id.asc())
            .all()
        )
        for fi in active_inv_items:
            inv = fi.factura
            combo = combo_by_id.get(fi.product_id)
            if not inv or not combo:
                continue
            if _already_has_bom(fi, inv.numero_factura):
                continue
            prefer_fis = (inv.canal != 'online')
            comp_list, _, err = resolve_combo_components(
                combo.sku,
                fi.nombre_producto or '',
                by_sku,
                prefer_fisico=prefer_fis,
                strict=False,
            )
            if err or not comp_list:
                continue
            res = deduct_combo_components(
                combo_product=combo,
                qty=int(fi.cantidad or 1),
                resolved_components=comp_list,
                prefer_fisico=prefer_fis,
                ref_label=f'Ajuste retroactivo Factura {inv.numero_factura}',
                user_id=inv.user_id,
                sale_dt=inv.fecha,
                allow_clamp=True,
            )
            fi.costo_unitario_c = res['costo_unitario_c']
            fi.costo_total_c = res['costo_total_c']
            fi.costo_lotes_json = res['breakdown_json']
            reconciled_items += 1
            details.append({
                'ref': inv.numero_factura,
                'combo_sku': combo.sku,
                'qty': int(fi.cantidad or 1),
                'components': [(c['sku'], c['tono'], c['qty']) for c in res['components']],
            })

    sync_res = sync_all_combo_stocks(by_sku)

    if state_row:
        state_row.value = COMBO_BOM_SYNC_VERSION
    else:
        db.session.add(SystemState(key='combo_bom_sync_version', value=COMBO_BOM_SYNC_VERSION))

    db.session.commit()
    summary = {
        'version': COMBO_BOM_SYNC_VERSION,
        'reconciled_items': reconciled_items,
        'details': details,
        **sync_res,
    }
    print(f"[COMBO BOM] Conciliación retroactiva y sincronización aplicada: {summary}", flush=True)
    return summary
