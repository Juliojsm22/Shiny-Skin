from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date, timezone, timedelta
import json

db = SQLAlchemy()

NI_TZ = timezone(timedelta(hours=-6))


def ni_now() -> datetime:
    """Hora local de Managua, Nicaragua (UTC-6) como datetime naive consistente."""
    return datetime.now(NI_TZ).replace(tzinfo=None)


def ni_today() -> date:
    """Fecha local de Managua, Nicaragua (UTC-6)."""
    return datetime.now(NI_TZ).date()


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    rol = db.Column(db.String(20), default='cliente')  # admin, vendedor, cliente
    telefono = db.Column(db.String(20))
    direccion = db.Column(db.Text)
    activo = db.Column(db.Boolean, default=True)
    pos_pin_hash = db.Column(db.String(255), nullable=True)
    pos_pin_enabled = db.Column(db.Boolean, default=False)
    puntos_saldo = db.Column(db.Integer, default=0)
    puntos_acumulados = db.Column(db.Integer, default=0)
    ultimo_acceso = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=ni_now)
    orders = db.relationship('Order', backref='usuario_cliente', lazy=True, foreign_keys='Order.user_id')

    def to_dict(self):
        return {
            'id': self.id,
            'nombre': self.nombre,
            'username': self.username,
            'email': self.email,
            'rol': self.rol,
            'telefono': self.telefono,
            'direccion': self.direccion,
            'activo': self.activo,
            'pos_pin_enabled': bool(self.pos_pin_enabled),
            'tiene_pin': bool(self.pos_pin_hash),
            'puntos_saldo': int(self.puntos_saldo or 0),
            'puntos_acumulados': int(self.puntos_acumulados or 0),
            'ultimo_acceso': self.ultimo_acceso.isoformat() if self.ultimo_acceso else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class PasswordResetToken(db.Model):
    __tablename__ = 'password_reset_tokens'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    token = db.Column(db.String(120), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=ni_now)
    user = db.relationship('User')


class PasswordRecoveryLog(db.Model):
    """Bitácora auditable para Administración de cada solicitud y cambio de contraseña de clientes."""
    __tablename__ = 'password_recovery_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    email = db.Column(db.String(150), nullable=False)
    nombre_usuario = db.Column(db.String(120), nullable=True)
    estado = db.Column(db.String(30), nullable=False, default='codigo_enviado')
    # codigo_enviado, completado, fallido_envio, bloqueado
    canal_envio = db.Column(db.String(30), nullable=True)
    ip_origen = db.Column(db.String(64), nullable=True)
    detalle = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=ni_now)
    completed_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'email': self.email,
            'nombre_usuario': self.nombre_usuario or '—',
            'estado': self.estado,
            'canal_envio': self.canal_envio or '—',
            'ip_origen': self.ip_origen or '—',
            'detalle': self.detalle or '',
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
        }


class Category(db.Model):
    __tablename__ = 'categories'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    linea = db.Column(db.String(30), nullable=True)  # Skincare, Makeup, Selfcare
    descripcion = db.Column(db.Text)
    icono = db.Column(db.String(50))
    parent_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=True)
    subcategorias = db.relationship('Category', backref=db.backref('parent', remote_side=[id]))
    products = db.relationship('Product', backref='categoria', lazy=True)

    @property
    def linea_efectiva(self):
        if self.linea:
            return self.linea
        if self.parent:
            return self.parent.nombre
        return self.nombre

    def to_dict(self):
        return {
            'id': self.id,
            'nombre': self.nombre,
            'linea': self.linea_efectiva,
            'descripcion': self.descripcion,
            'icono': self.icono,
            'parent_id': self.parent_id
        }


class Brand(db.Model):
    __tablename__ = 'brands'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    pais_origen = db.Column(db.String(50))
    descripcion = db.Column(db.Text)
    products = db.relationship('Product', backref='marca', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'nombre': self.nombre,
            'pais_origen': self.pais_origen,
            'descripcion': self.descripcion
        }


class Product(db.Model):
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(200), nullable=False)
    sku = db.Column(db.String(50), unique=True, nullable=True)
    codigo = db.Column(db.String(50), nullable=True, index=True)  # Código oficial Excel Shiny Skin (ej. SS001, LM002)
    descripcion = db.Column(db.Text)
    beneficios = db.Column(db.Text)
    ingredientes = db.Column(db.Text)
    tamano = db.Column(db.String(50), nullable=True)  # Ej: 50 ml, 200 ml, 4 g
    tono = db.Column(db.Text, nullable=True)          # Ej: 21 Natural Beige o lista de tonos disponibles
    fecha_vencimiento = db.Column(db.String(20), nullable=True)  # YYYY-MM-DD
    precio_costo = db.Column(db.Float, nullable=False, default=0)
    porcentaje_ganancia = db.Column(db.Float, nullable=True, default=0)
    precio_venta = db.Column(db.Float, nullable=False, default=0)
    descuento = db.Column(db.Float, default=0)  # porcentaje 0-100
    stock = db.Column(db.Integer, default=0)
    stock_fisico = db.Column(db.Integer, default=0)  # Concept Store (Camino de Oriente)
    stock_online = db.Column(db.Integer, default=0)  # E-commerce y redes sociales
    stock_minimo = db.Column(db.Integer, default=5)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'))
    brand_id = db.Column(db.Integer, db.ForeignKey('brands.id'))
    imagen_url = db.Column(db.String(500))
    imagen_url2 = db.Column(db.String(500))
    imagenes_tonos = db.Column(db.Text, nullable=True)  # JSON dict: {"Nombre Tono": "/img/productos/tonos/...jpg"}
    stock_tonos = db.Column(db.Text, nullable=True)     # JSON dict: {"Nombre Tono": {"fisico": 2, "online": 1, "stock": 3}}
    codigos_tonos = db.Column(db.Text, nullable=True)   # JSON dict: {"Nombre Tono": "LM001"}
    es_nuevo = db.Column(db.Boolean, default=False)
    es_destacado = db.Column(db.Boolean, default=False)
    activo = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=ni_now)
    movements = db.relationship('InventoryMovement', backref='producto', lazy=True)

    def sync_stock(self):
        """Mantiene sincronizado el stock total con stock_fisico + stock_online."""
        fis = max(0, int(self.stock_fisico or 0))
        onl = max(0, int(self.stock_online or 0))
        self.stock_fisico = fis
        self.stock_online = onl
        self.stock = fis + onl

    @property
    def precio_final(self):
        desc = float(self.descuento or 0)
        venta = float(self.precio_venta or 0)
        if desc > 0:
            return round(venta * (1 - desc / 100), 2)
        return round(venta, 2)

    @property
    def stock_critico(self):
        return (self.stock or 0) <= (self.stock_minimo if self.stock_minimo is not None else 5)

    @property
    def linea_nombre(self):
        if not self.categoria:
            return None
        return self.categoria.linea_efectiva

    @property
    def dias_para_vencer(self):
        if not self.fecha_vencimiento:
            return None
        try:
            exp = datetime.strptime(self.fecha_vencimiento[:10], '%Y-%m-%d').date()
            return (exp - ni_today()).days
        except Exception:
            return None

    def get_imagenes_tonos(self) -> dict:
        if not self.imagenes_tonos:
            return {}
        try:
            parsed = json.loads(self.imagenes_tonos)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}

    def get_codigos_tonos(self) -> dict:
        if not self.codigos_tonos:
            return {}
        try:
            parsed = json.loads(self.codigos_tonos)
            if not isinstance(parsed, dict):
                return {}
            clean = {}
            for k, v in parsed.items():
                key = str(k).strip()
                val = str(v or '').strip().upper()
                if key and val:
                    clean[key] = val
            return clean
        except Exception:
            return {}

    def set_codigos_tonos(self, mapping):
        if not mapping or not isinstance(mapping, dict):
            self.codigos_tonos = None
            return
        clean = {}
        for k, v in mapping.items():
            key = str(k).strip()
            val = str(v or '').strip().upper()
            if key and val:
                clean[key] = val
        self.codigos_tonos = json.dumps(clean, ensure_ascii=False) if clean else None

    def get_all_codes(self) -> list:
        codes = []
        if self.codigo and str(self.codigo).strip():
            codes.append(str(self.codigo).strip().upper())
        for v in self.get_codigos_tonos().values():
            if v and v not in codes:
                codes.append(v)
        return codes

    def resolve_tone_code(self, tone_name: str):
        if not tone_name:
            return (self.codigo or '').strip().upper() or None
        ct = self.get_codigos_tonos()
        if not ct:
            return (self.codigo or '').strip().upper() or None
        raw = str(tone_name).strip()
        if raw in ct:
            return ct[raw]
        low = raw.lower().replace('\u2019', "'")
        for k, v in ct.items():
            if k.lower().replace('\u2019', "'") == low:
                return v
        return (self.codigo or '').strip().upper() or None

    def get_stock_tonos(self) -> dict:
        if not self.stock_tonos:
            return {}
        try:
            parsed = json.loads(self.stock_tonos)
            if not isinstance(parsed, dict):
                return {}
            clean = {}
            for k, v in parsed.items():
                key = str(k).strip()
                if not key:
                    continue
                if isinstance(v, dict):
                    fis = max(0, int(v.get('fisico') or 0))
                    onl = max(0, int(v.get('online') or 0))
                    clean[key] = {'fisico': fis, 'online': onl, 'stock': fis + onl}
                else:
                    tot = max(0, int(v or 0))
                    clean[key] = {'fisico': tot, 'online': 0, 'stock': tot}
            return clean
        except Exception:
            return {}

    def set_stock_tonos(self, mapping, resync_totals: bool = True):
        if not mapping or not isinstance(mapping, dict):
            self.stock_tonos = None
            return
        clean = {}
        tot_fis = 0
        tot_onl = 0
        for k, v in mapping.items():
            key = str(k).strip()
            if not key:
                continue
            if isinstance(v, dict):
                if 'fisico' not in v and 'online' not in v and 'stock' in v:
                    fis = max(0, int(v.get('stock') or 0))
                    onl = 0
                else:
                    fis = max(0, int(v.get('fisico') or 0))
                    onl = max(0, int(v.get('online') or 0))
            else:
                fis = max(0, int(v or 0))
                onl = 0
            clean[key] = {'fisico': fis, 'online': onl, 'stock': fis + onl}
            tot_fis += fis
            tot_onl += onl
        self.stock_tonos = json.dumps(clean, ensure_ascii=False) if clean else None
        if resync_totals and clean:
            self.stock_fisico = tot_fis
            self.stock_online = tot_onl
            self.stock = tot_fis + tot_onl

    def resolve_tone_key(self, tone_name: str):
        if not tone_name:
            return None
        st = self.get_stock_tonos()
        if not st:
            return None
        raw = str(tone_name).strip()
        if raw in st:
            return raw
        low = raw.lower().replace('\u2019', "'")
        for k in st.keys():
            if k.lower().replace('\u2019', "'") == low:
                return k
        return None

    @staticmethod
    def _extract_trailing_paren(text_name: str):
        """Extrae el contenido del paréntesis final balanceado, soportando paréntesis anidados."""
        if not text_name or not text_name.endswith(')') or '(' not in text_name:
            return None
        depth = 0
        for idx in range(len(text_name) - 1, -1, -1):
            ch = text_name[idx]
            if ch == ')':
                depth += 1
            elif ch == '(':
                depth -= 1
                if depth == 0:
                    return text_name[idx + 1:-1].strip()
        return text_name[text_name.rfind('(') + 1:-1].strip()

    def extract_tone_from_line_name(self, nombre_linea: str):
        """Extrae el tono desde el nombre guardado en OrderItem/InvoiceItem: 'Producto (Tono)'."""
        st = self.get_stock_tonos()
        if not st or not nombre_linea:
            return None
        text_name = str(nombre_linea).strip()
        candidate = self._extract_trailing_paren(text_name)
        if candidate:
            resolved = self.resolve_tone_key(candidate)
            if resolved:
                return resolved
        return None

    def resolve_line_item_code(self, nombre_linea: str):
        """Resuelve el código oficial exacto (SS### / LM###) de un ítem vendido, respetando su tono."""
        tone = self.extract_tone_from_line_name(nombre_linea)
        if not tone and nombre_linea:
            ct = self.get_codigos_tonos()
            text_name = str(nombre_linea).strip()
            cand = self._extract_trailing_paren(text_name) if ct else None
            if cand:
                low = cand.lower().replace('\u2019', "'")
                for k, v in ct.items():
                    if k.lower().replace('\u2019', "'") == low:
                        return v
        if tone:
            code = self.resolve_tone_code(tone)
            if code:
                return code
        return (self.codigo or '').strip().upper() or None

    def get_tone_stock(self, tone_name: str):
        key = self.resolve_tone_key(tone_name)
        if not key:
            return None
        return self.get_stock_tonos()[key]['stock']

    def deduct_stock(self, qty: int, prefer_fisico: bool = False, tono: str = None) -> str:
        """Descuenta stock (y stock_tonos si el producto maneja existencias por tono/aroma) y devuelve la ubicación real descontada."""
        qty = max(0, int(qty or 0))
        st = self.get_stock_tonos()
        tkey = self.resolve_tone_key(tono) if st else None
        if tkey is not None:
            fis = max(0, int(st[tkey]['fisico']))
            onl = max(0, int(st[tkey]['online']))
            if prefer_fisico:
                take_fis = min(fis, qty)
                take_onl = min(onl, qty - take_fis)
            else:
                take_onl = min(onl, qty)
                take_fis = min(fis, qty - take_onl)
            fis -= take_fis
            onl -= take_onl
            st[tkey] = {'fisico': fis, 'online': onl, 'stock': fis + onl}
            self.set_stock_tonos(st, resync_totals=True)
            if take_fis > 0 and take_onl > 0:
                return 'ambos'
            return 'fisico' if take_fis > 0 else ('online' if take_onl > 0 else ('fisico' if prefer_fisico else 'online'))

        fis = max(0, int(self.stock_fisico or 0))
        onl = max(0, int(self.stock_online or 0))
        if fis + onl == 0 and (self.stock or 0) > 0:
            if prefer_fisico:
                fis = int(self.stock)
            else:
                onl = int(self.stock)
        if prefer_fisico:
            take_fis = min(fis, qty)
            take_onl = min(onl, qty - take_fis)
        else:
            take_onl = min(onl, qty)
            take_fis = min(fis, qty - take_onl)
        self.stock_fisico = fis - take_fis
        self.stock_online = onl - take_onl
        self.sync_stock()
        if take_fis > 0 and take_onl > 0:
            return 'ambos'
        return 'fisico' if take_fis > 0 else ('online' if take_onl > 0 else ('fisico' if prefer_fisico else 'online'))

    def restore_stock(self, qty: int, to_fisico: bool = False, tono: str = None) -> str:
        """Restaura stock al cancelar pedido o anular factura (respetando stock_tonos)."""
        qty = max(0, int(qty or 0))
        st = self.get_stock_tonos()
        tkey = self.resolve_tone_key(tono) if st else None
        if tkey is not None:
            fis = max(0, int(st[tkey]['fisico']))
            onl = max(0, int(st[tkey]['online']))
            if to_fisico:
                fis += qty
                ubicacion = 'fisico'
            else:
                onl += qty
                ubicacion = 'online'
            st[tkey] = {'fisico': fis, 'online': onl, 'stock': fis + onl}
            self.set_stock_tonos(st, resync_totals=True)
            return ubicacion

        if to_fisico:
            self.stock_fisico = max(0, int(self.stock_fisico or 0)) + qty
            ubicacion = 'fisico'
        else:
            self.stock_online = max(0, int(self.stock_online or 0)) + qty
            ubicacion = 'online'
        self.sync_stock()
        return ubicacion

    def to_dict(self):
        dias_venc = self.dias_para_vencer
        crit = self.stock_critico
        return {
            'id': self.id,
            'nombre': self.nombre,
            'sku': self.sku,
            'codigo': (self.codigo or '').strip().upper() or None,
            'descripcion': self.descripcion,
            'beneficios': self.beneficios,
            'ingredientes': self.ingredientes,
            'tamano': self.tamano,
            'tono': self.tono,
            'fecha_vencimiento': self.fecha_vencimiento,
            'dias_para_vencer': dias_venc,
            'vencido': dias_venc is not None and dias_venc < 0,
            'por_vencer': dias_venc is not None and dias_venc <= 60,
            'precio_costo': round(float(self.precio_costo or 0), 2),
            'porcentaje_ganancia': round(float(self.porcentaje_ganancia or 0), 2),
            'precio_venta': round(float(self.precio_venta or 0), 2),
            'descuento': round(float(self.descuento or 0), 2),
            'precio_final': self.precio_final,
            'stock': self.stock or 0,
            'stock_fisico': self.stock_fisico if self.stock_fisico is not None else (self.stock or 0),
            'stock_online': self.stock_online if self.stock_online is not None else 0,
            'stock_minimo': self.stock_minimo if self.stock_minimo is not None else 5,
            'stock_critico': crit,
            'alerta_stock': crit,
            'category_id': self.category_id,
            'categoria': self.categoria.nombre if self.categoria else None,
            'linea': self.linea_nombre,
            'brand_id': self.brand_id,
            'marca': self.marca.nombre if self.marca else None,
            'pais_origen': self.marca.pais_origen if self.marca else None,
            'imagen_url': self.imagen_url,
            'imagen_url2': self.imagen_url2,
            'imagenes_tonos': self.get_imagenes_tonos(),
            'stock_tonos': self.get_stock_tonos(),
            'codigos_tonos': self.get_codigos_tonos(),
            'es_combo': str(self.sku or '').strip().upper().startswith('NAV-CMB-'),
            'es_nuevo': bool(self.es_nuevo),
            'es_destacado': bool(self.es_destacado),
            'activo': bool(self.activo),
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class InventoryLot(db.Model):
    """Lote PEPS (FIFO) de entrada de inventario con costo exacto en C$ y USD."""
    __tablename__ = 'inventory_lots'
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False, index=True)
    tono = db.Column(db.String(80), nullable=True, index=True)
    cantidad_inicial = db.Column(db.Integer, nullable=False, default=0)
    cantidad_disponible = db.Column(db.Integer, nullable=False, default=0)
    cantidad_fisico = db.Column(db.Integer, nullable=False, default=0)
    cantidad_online = db.Column(db.Integer, nullable=False, default=0)
    moneda = db.Column(db.String(10), nullable=False, default='NIO')  # NIO, USD
    costo_original = db.Column(db.Float, nullable=False, default=0.0)  # Costo unitario en moneda original
    tipo_cambio = db.Column(db.Float, nullable=False, default=37.0)
    costo_unitario_c = db.Column(db.Float, nullable=False, default=0.0)
    costo_unitario_usd = db.Column(db.Float, nullable=False, default=0.0)
    referencia = db.Column(db.String(120), nullable=True)
    fecha_vencimiento = db.Column(db.String(20), nullable=True)
    fecha_ingreso = db.Column(db.DateTime, default=ni_now, index=True)
    es_lote_inicial = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    notas = db.Column(db.String(200), nullable=True)

    producto = db.relationship('Product', backref=db.backref('lotes', lazy=True))
    usuario = db.relationship('User')

    def sync_disponible(self):
        self.cantidad_fisico = max(0, int(self.cantidad_fisico or 0))
        self.cantidad_online = max(0, int(self.cantidad_online or 0))
        self.cantidad_disponible = self.cantidad_fisico + self.cantidad_online

    def to_dict(self):
        disp = max(0, int(self.cantidad_disponible or 0))
        fis = max(0, int(self.cantidad_fisico or 0))
        onl = max(0, int(self.cantidad_online or 0))
        cu_c = round(float(self.costo_unitario_c or 0.0), 4)
        cu_u = round(float(self.costo_unitario_usd or 0.0), 4)
        p = self.producto
        codigo = None
        if p:
            codigo = p.resolve_tone_code(self.tono) if self.tono else (p.codigo or p.sku)
        return {
            'id': self.id,
            'product_id': self.product_id,
            'producto': p.nombre if p else f'Producto #{self.product_id}',
            'sku': p.sku if p else None,
            'codigo': codigo,
            'tamano': p.tamano if p else None,
            'tono': self.tono or None,
            'cantidad_inicial': int(self.cantidad_inicial or 0),
            'cantidad_disponible': disp,
            'cantidad_fisico': fis,
            'cantidad_online': onl,
            'moneda': (self.moneda or 'NIO').upper(),
            'costo_original': round(float(self.costo_original or 0.0), 4),
            'tipo_cambio': round(float(self.tipo_cambio or 37.0), 4),
            'costo_unitario_c': round(cu_c, 2),
            'costo_unitario_usd': round(cu_u, 4),
            'valor_disponible_c': round(disp * cu_c, 2),
            'valor_disponible_usd': round(disp * cu_u, 2),
            'referencia': self.referencia or '',
            'fecha_vencimiento': self.fecha_vencimiento or None,
            'fecha_ingreso': self.fecha_ingreso.isoformat() if self.fecha_ingreso else None,
            'es_lote_inicial': bool(self.es_lote_inicial),
            'usuario': self.usuario.nombre if self.usuario else 'Sistema',
            'notas': self.notas or '',
        }


class InventoryMovement(db.Model):
    __tablename__ = 'inventory_movements'
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    tipo = db.Column(db.String(20))  # entrada, salida, venta, anulacion, traslado, ajuste
    ubicacion = db.Column(db.String(20), default='online')  # fisico, online, ambos
    cantidad = db.Column(db.Integer, nullable=False)
    stock_anterior = db.Column(db.Integer)
    stock_nuevo = db.Column(db.Integer)
    moneda = db.Column(db.String(10), nullable=True)
    costo_original = db.Column(db.Float, nullable=True)
    tipo_cambio = db.Column(db.Float, nullable=True)
    costo_unitario_c = db.Column(db.Float, nullable=True)
    costo_total_c = db.Column(db.Float, nullable=True)
    lot_id = db.Column(db.Integer, nullable=True)
    motivo = db.Column(db.String(200))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    fecha = db.Column(db.DateTime, default=ni_now)
    usuario = db.relationship('User')

    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'producto': self.producto.nombre if self.producto else None,
            'sku': self.producto.sku if self.producto else None,
            'tipo': self.tipo,
            'ubicacion': self.ubicacion or 'general',
            'cantidad': self.cantidad,
            'stock_anterior': self.stock_anterior,
            'stock_nuevo': self.stock_nuevo,
            'moneda': self.moneda,
            'costo_original': round(float(self.costo_original), 4) if self.costo_original is not None else None,
            'tipo_cambio': round(float(self.tipo_cambio), 4) if self.tipo_cambio is not None else None,
            'costo_unitario_c': round(float(self.costo_unitario_c), 2) if self.costo_unitario_c is not None else None,
            'costo_total_c': round(float(self.costo_total_c), 2) if self.costo_total_c is not None else None,
            'lot_id': self.lot_id,
            'motivo': self.motivo,
            'usuario': self.usuario.nombre if self.usuario else 'Sistema',
            'fecha': self.fecha.isoformat() if self.fecha else None
        }


class Client(db.Model):
    __tablename__ = 'clients'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(25), nullable=True)
    email = db.Column(db.String(150), nullable=True)
    direccion = db.Column(db.Text, nullable=True)
    notas = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=ni_now)
    orders = db.relationship('Order', backref='cliente_cartera', lazy=True)

    def to_dict(self, include_orders=False):
        ordenes_validas = [o for o in self.orders if o.estado != 'cancelado']
        data = {
            'id': self.id,
            'nombre': self.nombre,
            'telefono': self.telefono,
            'email': self.email,
            'direccion': self.direccion,
            'notas': self.notas,
            'cantidad_pedidos': len(ordenes_validas),
            'total_compras': round(sum(o.total or 0 for o in ordenes_validas), 2),
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        if include_orders:
            data['pedidos'] = [o.to_dict() for o in sorted(self.orders, key=lambda x: x.fecha or datetime.min, reverse=True)]
        return data


class Motorizado(db.Model):
    __tablename__ = 'motorizados'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(25), nullable=False)
    empresa = db.Column(db.String(80), nullable=True)
    activo = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=ni_now)
    orders = db.relationship('Order', backref='motorizado', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'nombre': self.nombre,
            'telefono': self.telefono,
            'empresa': self.empresa or 'Independiente',
            'activo': bool(self.activo),
            'pedidos_asignados': len([o for o in self.orders if o.estado == 'en_camino'])
        }


class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True)
    numero_pedido = db.Column(db.String(20), unique=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    client_id = db.Column(db.Integer, db.ForeignKey('clients.id'), nullable=True)
    motorizado_id = db.Column(db.Integer, db.ForeignKey('motorizados.id'), nullable=True)
    nombre_cliente = db.Column(db.String(100))
    telefono_cliente = db.Column(db.String(20))
    email_cliente = db.Column(db.String(150))
    metodo_entrega = db.Column(db.String(20), default='domicilio')  # domicilio, retiro
    direccion_entrega = db.Column(db.Text)
    estado = db.Column(db.String(30), default='pendiente')
    # pendiente, confirmado, en_camino, entregado, cancelado
    subtotal = db.Column(db.Float, default=0)
    descuento = db.Column(db.Float, default=0)
    costo_envio = db.Column(db.Float, default=0)
    iva = db.Column(db.Float, default=0)
    total = db.Column(db.Float, default=0)
    puntos_usados = db.Column(db.Integer, default=0)
    descuento_puntos = db.Column(db.Float, default=0)
    puntos_ganados = db.Column(db.Integer, default=0)
    puntos_acreditados = db.Column(db.Boolean, default=False)
    metodo_pago = db.Column(db.String(50), default='efectivo_entrega')
    monto_pago_cliente = db.Column(db.Float, nullable=True)
    cambio_entregar = db.Column(db.Float, default=0)
    notas = db.Column(db.Text)
    canal = db.Column(db.String(30), default='web')  # web, whatsapp, instagram, tienda_fisica
    fecha = db.Column(db.DateTime, default=ni_now)
    fecha_entrega = db.Column(db.DateTime, nullable=True)
    last_push_reminder_at = db.Column(db.DateTime, nullable=True)
    push_reminders_sent = db.Column(db.Integer, default=0)
    items = db.relationship('OrderItem', backref='pedido', lazy=True, cascade='all, delete-orphan')
    invoice = db.relationship('Invoice', backref='pedido', lazy=True, uselist=False)
    historial = db.relationship('OrderStatusHistory', backref='pedido', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'numero_pedido': self.numero_pedido,
            'client_id': self.client_id,
            'motorizado_id': self.motorizado_id,
            'motorizado_nombre': self.motorizado.nombre if self.motorizado else None,
            'motorizado_telefono': self.motorizado.telefono if self.motorizado else None,
            'nombre_cliente': self.nombre_cliente,
            'telefono_cliente': self.telefono_cliente,
            'email_cliente': self.email_cliente,
            'metodo_entrega': self.metodo_entrega or 'domicilio',
            'direccion_entrega': self.direccion_entrega,
            'estado': self.estado,
            'subtotal': round(float(self.subtotal or 0), 2),
            'descuento': round(float(self.descuento or 0), 2),
            'costo_envio': round(float(self.costo_envio or 0), 2),
            'iva': round(float(self.iva or 0), 2),
            'total': round(float(self.total or 0), 2),
            'user_id': self.user_id,
            'puntos_usados': int(self.puntos_usados or 0),
            'descuento_puntos': round(float(self.descuento_puntos or 0), 2),
            'puntos_ganados': int(self.puntos_ganados or 0),
            'puntos_acreditados': bool(self.puntos_acreditados),
            'metodo_pago': self.metodo_pago,
            'monto_pago_cliente': round(float(self.monto_pago_cliente), 2) if self.monto_pago_cliente else None,
            'cambio_entregar': round(float(self.cambio_entregar or 0), 2),
            'notas': self.notas,
            'canal': self.canal,
            'factura_id': self.invoice.id if self.invoice else None,
            'numero_factura': self.invoice.numero_factura if self.invoice else None,
            'fecha': self.fecha.isoformat() if self.fecha else None,
            'fecha_entrega': self.fecha_entrega.isoformat() if self.fecha_entrega else None,
            'items': [item.to_dict() for item in self.items],
            'historial': [h.to_dict() for h in sorted(self.historial, key=lambda x: x.fecha or datetime.min)]
        }


class OrderItem(db.Model):
    __tablename__ = 'order_items'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'))
    nombre_producto = db.Column(db.String(200))
    cantidad = db.Column(db.Integer, nullable=False)
    precio_unitario = db.Column(db.Float, nullable=False)
    subtotal = db.Column(db.Float, nullable=False)
    costo_unitario_c = db.Column(db.Float, nullable=True)
    costo_total_c = db.Column(db.Float, nullable=True)
    costo_lotes_json = db.Column(db.Text, nullable=True)
    product = db.relationship('Product')

    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'nombre_producto': self.nombre_producto,
            'codigo': self.product.resolve_line_item_code(self.nombre_producto) if self.product else None,
            'sku': self.product.sku if self.product else None,
            'cantidad': self.cantidad,
            'precio_unitario': round(float(self.precio_unitario or 0), 2),
            'subtotal': round(float(self.subtotal or 0), 2),
            'costo_unitario_c': round(float(self.costo_unitario_c), 2) if self.costo_unitario_c is not None else None,
            'costo_total_c': round(float(self.costo_total_c), 2) if self.costo_total_c is not None else None,
        }


class OrderStatusHistory(db.Model):
    __tablename__ = 'order_status_history'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    estado_anterior = db.Column(db.String(30), nullable=True)
    estado_nuevo = db.Column(db.String(30), nullable=False)
    observacion = db.Column(db.String(200), nullable=True)
    fecha = db.Column(db.DateTime, default=ni_now)

    def to_dict(self):
        return {
            'id': self.id,
            'estado_anterior': self.estado_anterior,
            'estado_nuevo': self.estado_nuevo,
            'observacion': self.observacion,
            'fecha': self.fecha.isoformat() if self.fecha else None
        }


class Invoice(db.Model):
    __tablename__ = 'invoices'
    id = db.Column(db.Integer, primary_key=True)
    numero_factura = db.Column(db.String(25), unique=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=True)
    client_id = db.Column(db.Integer, db.ForeignKey('clients.id'), nullable=True)
    cliente_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    nombre_cliente = db.Column(db.String(100))
    telefono_cliente = db.Column(db.String(25), nullable=True)
    email_cliente = db.Column(db.String(150))
    canal = db.Column(db.String(20), default='colectivo')  # colectivo, online
    tipo_descuento = db.Column(db.String(15), default='monto')  # monto, porcentaje
    subtotal = db.Column(db.Float, default=0)
    descuento = db.Column(db.Float, default=0)
    iva = db.Column(db.Float, default=0)
    total = db.Column(db.Float, default=0)
    puntos_usados = db.Column(db.Integer, default=0)
    descuento_puntos = db.Column(db.Float, default=0)
    puntos_ganados = db.Column(db.Integer, default=0)
    puntos_acreditados = db.Column(db.Boolean, default=False)
    metodo_pago = db.Column(db.String(30), default='efectivo')  # efectivo, transferencia, tarjeta
    monto_recibido = db.Column(db.Float, nullable=True)
    cambio = db.Column(db.Float, default=0)
    estado = db.Column(db.String(20), default='pagada')  # emitida, pagada, anulada
    motivo_anulacion = db.Column(db.String(200), nullable=True)
    fecha = db.Column(db.DateTime, default=ni_now)
    notas = db.Column(db.Text)
    items = db.relationship('InvoiceItem', backref='factura', lazy=True, cascade='all, delete-orphan')
    emisor = db.relationship('User', foreign_keys=[user_id])
    cliente_usuario = db.relationship('User', foreign_keys=[cliente_user_id])

    def to_dict(self):
        # Si no tiene invoice_items propios pero viene de un pedido, mostrar los items del pedido
        rendered_items = [it.to_dict() for it in self.items]
        if not rendered_items and self.pedido:
            rendered_items = [it.to_dict() for it in self.pedido.items]
        return {
            'id': self.id,
            'numero_factura': self.numero_factura,
            'order_id': self.order_id,
            'numero_pedido': self.pedido.numero_pedido if self.pedido else None,
            'nombre_cliente': self.nombre_cliente or 'Consumidor Final',
            'telefono_cliente': self.telefono_cliente,
            'email_cliente': self.email_cliente,
            'canal': self.canal or 'colectivo',
            'tipo_descuento': self.tipo_descuento or 'monto',
            'subtotal': round(float(self.subtotal or 0), 2),
            'descuento': round(float(self.descuento or 0), 2),
            'iva': round(float(self.iva or 0), 2),
            'total': round(float(self.total or 0), 2),
            'cliente_user_id': self.cliente_user_id,
            'puntos_usados': int(self.puntos_usados or 0),
            'descuento_puntos': round(float(self.descuento_puntos or 0), 2),
            'puntos_ganados': int(self.puntos_ganados or 0),
            'puntos_acreditados': bool(self.puntos_acreditados),
            'metodo_pago': self.metodo_pago or 'efectivo',
            'monto_recibido': round(float(self.monto_recibido), 2) if self.monto_recibido is not None else None,
            'cambio': round(float(self.cambio or 0), 2),
            'estado': self.estado,
            'motivo_anulacion': self.motivo_anulacion,
            'notas': self.notas,
            'emisor': self.emisor.nombre if self.emisor else 'Caja Shiny Skin',
            'fecha': self.fecha.isoformat() if self.fecha else None,
            'items': rendered_items
        }


class InvoiceItem(db.Model):
    __tablename__ = 'invoice_items'
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoices.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=True)
    nombre_producto = db.Column(db.String(200), nullable=False)
    cantidad = db.Column(db.Integer, nullable=False, default=1)
    precio_unitario = db.Column(db.Float, nullable=False, default=0)
    descuento = db.Column(db.Float, default=0)
    subtotal = db.Column(db.Float, nullable=False, default=0)
    costo_unitario_c = db.Column(db.Float, nullable=True)
    costo_total_c = db.Column(db.Float, nullable=True)
    costo_lotes_json = db.Column(db.Text, nullable=True)
    product = db.relationship('Product')

    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'nombre_producto': self.nombre_producto,
            'codigo': self.product.resolve_line_item_code(self.nombre_producto) if self.product else None,
            'sku': self.product.sku if self.product else None,
            'cantidad': self.cantidad,
            'precio_unitario': round(float(self.precio_unitario or 0), 2),
            'descuento': round(float(self.descuento or 0), 2),
            'subtotal': round(float(self.subtotal or 0), 2),
            'costo_unitario_c': round(float(self.costo_unitario_c), 2) if self.costo_unitario_c is not None else None,
            'costo_total_c': round(float(self.costo_total_c), 2) if self.costo_total_c is not None else None,
        }


class Expense(db.Model):
    __tablename__ = 'expenses'
    id = db.Column(db.Integer, primary_key=True)
    categoria_gasto = db.Column(db.String(30), nullable=False, default='OTRO')
    # IMPORTACION, ENVIO, EMPAQUE, PUBLICIDAD, ALQUILER, SERVICIOS, OTRO
    concepto = db.Column(db.String(200), nullable=False)
    proveedor = db.Column(db.String(120), nullable=True)
    moneda = db.Column(db.String(10), nullable=False, default='NIO')  # NIO, USD
    monto_original = db.Column(db.Float, nullable=True)
    tipo_cambio = db.Column(db.Float, nullable=False, default=37.0)
    monto = db.Column(db.Float, nullable=False)  # Siempre en Córdobas (C$)
    monto_usd = db.Column(db.Float, nullable=True)  # Equivalente exacto en USD ($)
    fecha = db.Column(db.String(20), nullable=False)  # YYYY-MM-DD (Fecha de gasto / devengo)
    estado_pago = db.Column(db.String(20), nullable=False, default='pagado')  # pagado, pendiente
    fecha_pago = db.Column(db.String(20), nullable=True)  # YYYY-MM-DD (Fecha real de desembolso)
    metodo_pago = db.Column(db.String(40), nullable=True, default='efectivo')
    notas = db.Column(db.Text, nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=ni_now)
    usuario = db.relationship('User')

    def effective_currency_values(self, fallback_tc: float = 37.0):
        tc = float(self.tipo_cambio or 0) or float(fallback_tc or 37.0)
        if tc <= 0:
            tc = 37.0
        moneda = (self.moneda or 'NIO').strip().upper()
        if moneda not in ('NIO', 'USD'):
            moneda = 'NIO'
        if moneda == 'USD':
            orig = float(self.monto_original) if self.monto_original is not None else (
                float(self.monto_usd) if self.monto_usd is not None else round(float(self.monto or 0) / tc, 2)
            )
            usd_val = round(orig, 2)
            nio_val = round(float(self.monto or 0), 2) if self.monto else round(usd_val * tc, 2)
        else:
            nio_val = round(float(self.monto or 0), 2)
            orig = float(self.monto_original) if self.monto_original is not None else nio_val
            usd_val = round(float(self.monto_usd), 2) if self.monto_usd is not None else round(nio_val / tc, 2)
        return moneda, round(orig, 2), round(tc, 4), nio_val, usd_val

    def is_unpaid_as_of(self, end_date_str: str) -> bool:
        """Indica si el gasto devengado <= end_date_str seguía pendiente de pago al cierre de esa fecha."""
        if not self.fecha or self.fecha > end_date_str:
            return False
        est = (self.estado_pago or 'pagado').strip().lower()
        if est != 'pagado':
            return True
        fp = (self.fecha_pago or self.fecha or '').strip()[:10]
        return bool(fp and fp > end_date_str)

    def to_dict(self):
        moneda, monto_orig, tc, monto_c, monto_usd = self.effective_currency_values()
        estado_pago = (self.estado_pago or 'pagado').strip().lower()
        if estado_pago not in ('pagado', 'pendiente'):
            estado_pago = 'pagado'
        fecha_pago = self.fecha_pago if estado_pago == 'pagado' else None
        if estado_pago == 'pagado' and not fecha_pago:
            fecha_pago = self.fecha
        return {
            'id': self.id,
            'categoria_gasto': self.categoria_gasto,
            'concepto': self.concepto,
            'proveedor': self.proveedor or '',
            'moneda': moneda,
            'monto_original': monto_orig,
            'tipo_cambio': tc,
            'monto': monto_c,
            'monto_c': monto_c,
            'monto_usd': monto_usd,
            'fecha': self.fecha,
            'estado_pago': estado_pago,
            'fecha_pago': fecha_pago,
            'metodo_pago': self.metodo_pago or 'efectivo',
            'notas': self.notas,
            'usuario': self.usuario.nombre if self.usuario else 'Administrador',
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Purchase(db.Model):
    """
    Registro contable de Compras a Proveedores / Importaciones y Control de Fechas de Pago (Cuentas por Pagar).
    - MERCADERIA: Activo (Mercadería en Tránsito -> Inventario). NO se duplica en Gastos Operativos.
    - EQUIPO: Activo Fijo (mobiliario, exhibidores, equipo). NO afecta utilidad mensual.
    - OPERATIVO: Compra operativa (insumos/fletes no capitalizados). Entra en Estado de Resultados por devengo.
    """
    __tablename__ = 'purchases'
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(25), unique=True, nullable=True, index=True)
    tipo_compra = db.Column(db.String(30), nullable=False, default='MERCADERIA')  # MERCADERIA, EQUIPO, OPERATIVO
    categoria_gasto = db.Column(db.String(30), nullable=True)  # Solo si tipo_compra == 'OPERATIVO'
    proveedor = db.Column(db.String(140), nullable=False)
    concepto = db.Column(db.String(240), nullable=False)
    referencia = db.Column(db.String(100), nullable=True)  # N° orden, factura proveedor, guía tracking
    moneda = db.Column(db.String(10), nullable=False, default='USD')  # USD, NIO
    monto_original = db.Column(db.Float, nullable=False, default=0.0)
    tipo_cambio = db.Column(db.Float, nullable=False, default=37.0)
    monto_c = db.Column(db.Float, nullable=False, default=0.0)
    monto_usd = db.Column(db.Float, nullable=False, default=0.0)
    fecha_compra = db.Column(db.String(20), nullable=False, index=True)  # YYYY-MM-DD
    fecha_vencimiento = db.Column(db.String(20), nullable=True)  # YYYY-MM-DD (tarjeta / crédito proveedor)
    estado_pago = db.Column(db.String(20), nullable=False, default='pendiente')  # pendiente, parcial, pagado
    fecha_pago = db.Column(db.String(20), nullable=True)  # YYYY-MM-DD (fecha último/único pago)
    monto_pagado_c = db.Column(db.Float, nullable=False, default=0.0)
    monto_pagado_usd = db.Column(db.Float, nullable=False, default=0.0)
    saldo_pendiente_c = db.Column(db.Float, nullable=False, default=0.0)
    saldo_pendiente_usd = db.Column(db.Float, nullable=False, default=0.0)
    estado_recepcion = db.Column(db.String(20), nullable=False, default='en_transito')  # en_transito, recibido, no_aplica
    fecha_recepcion = db.Column(db.String(20), nullable=True)  # YYYY-MM-DD
    metodo_pago_previsto = db.Column(db.String(40), nullable=True, default='tarjeta_credito')
    notas = db.Column(db.Text, nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=ni_now)
    updated_at = db.Column(db.DateTime, default=ni_now, onupdate=ni_now)
    usuario = db.relationship('User')
    pagos = db.relationship(
        'PurchasePayment',
        backref='compra',
        lazy=True,
        cascade='all, delete-orphan',
        order_by='PurchasePayment.fecha_pago.asc(), PurchasePayment.id.asc()',
    )

    def sync_amounts(self):
        tc = float(self.tipo_cambio or 37.0)
        if tc <= 0:
            tc = 37.0
        self.tipo_cambio = round(tc, 4)
        self.moneda = (self.moneda or 'USD').strip().upper()
        if self.moneda not in ('USD', 'NIO'):
            self.moneda = 'USD'
        orig = round(max(0.0, float(self.monto_original or 0.0)), 2)
        self.monto_original = orig
        if self.moneda == 'USD':
            self.monto_usd = orig
            self.monto_c = round(orig * tc, 2)
        else:
            self.monto_c = orig
            self.monto_usd = round(orig / tc, 2)

    def recalc_payment_status(self):
        self.sync_amounts()
        pagos_list = list(self.pagos or [])
        pag_c = round(sum(float(p.monto_c or 0.0) for p in pagos_list), 2)
        pag_usd = round(sum(float(p.monto_usd or 0.0) for p in pagos_list), 2)
        self.monto_pagado_c = pag_c
        self.monto_pagado_usd = pag_usd

        if self.moneda == 'USD':
            saldo_usd = round(self.monto_usd - pag_usd, 2)
            if saldo_usd <= 0.01:
                saldo_usd = 0.0
            saldo_c = round(saldo_usd * self.tipo_cambio, 2) if saldo_usd > 0 else 0.0
        else:
            saldo_c = round(self.monto_c - pag_c, 2)
            if saldo_c <= 0.05:
                saldo_c = 0.0
            saldo_usd = round(saldo_c / self.tipo_cambio, 2) if saldo_c > 0 else 0.0

        self.saldo_pendiente_c = max(0.0, saldo_c)
        self.saldo_pendiente_usd = max(0.0, saldo_usd)

        if not pagos_list or (pag_c <= 0 and pag_usd <= 0):
            self.estado_pago = 'pendiente'
            self.fecha_pago = None
        elif self.saldo_pendiente_usd <= 0 and self.saldo_pendiente_c <= 0:
            self.estado_pago = 'pagado'
            fechas = [p.fecha_pago for p in pagos_list if p.fecha_pago]
            self.fecha_pago = max(fechas) if fechas else self.fecha_compra
        else:
            self.estado_pago = 'parcial'
            fechas = [p.fecha_pago for p in pagos_list if p.fecha_pago]
            self.fecha_pago = max(fechas) if fechas else None

    def as_of_summary(self, end_date_str: str) -> dict:
        """Calcula el saldo por pagar y estado de tránsito exacto al corte de end_date_str (YYYY-MM-DD)."""
        tc = float(self.tipo_cambio or 37.0) or 37.0
        pagos_corte = [p for p in (self.pagos or []) if (p.fecha_pago or '') <= end_date_str]
        pag_c = round(sum(float(p.monto_c or 0.0) for p in pagos_corte), 2)
        pag_usd = round(sum(float(p.monto_usd or 0.0) for p in pagos_corte), 2)

        if (self.moneda or 'USD').upper() == 'USD':
            saldo_usd = round(float(self.monto_usd or 0.0) - pag_usd, 2)
            if saldo_usd <= 0.01:
                saldo_usd = 0.0
            saldo_c = round(saldo_usd * tc, 2) if saldo_usd > 0 else 0.0
        else:
            saldo_c = round(float(self.monto_c or 0.0) - pag_c, 2)
            if saldo_c <= 0.05:
                saldo_c = 0.0
            saldo_usd = round(saldo_c / tc, 2) if saldo_c > 0 else 0.0

        saldo_c = max(0.0, saldo_c)
        saldo_usd = max(0.0, saldo_usd)
        if not pagos_corte or (pag_c <= 0 and pag_usd <= 0):
            est_corte = 'pendiente'
            f_pago_corte = None
        elif saldo_usd <= 0 and saldo_c <= 0:
            est_corte = 'pagado'
            fechas = [p.fecha_pago for p in pagos_corte if p.fecha_pago]
            f_pago_corte = max(fechas) if fechas else self.fecha_compra
        else:
            est_corte = 'parcial'
            fechas = [p.fecha_pago for p in pagos_corte if p.fecha_pago]
            f_pago_corte = max(fechas) if fechas else None

        en_transito = False
        if (self.tipo_compra or 'MERCADERIA').upper() == 'MERCADERIA' and (self.fecha_compra or '') <= end_date_str:
            rec = (self.estado_recepcion or 'en_transito').lower()
            if rec == 'en_transito':
                en_transito = True
            elif rec == 'recibido' and self.fecha_recepcion and self.fecha_recepcion > end_date_str:
                en_transito = True

        return {
            'pagado_c': pag_c,
            'pagado_usd': pag_usd,
            'saldo_c': saldo_c,
            'saldo_usd': saldo_usd,
            'estado_pago': est_corte,
            'fecha_pago': f_pago_corte,
            'en_transito': en_transito,
        }

    def to_dict(self, include_pagos: bool = True):
        hoy_str = ni_today().strftime('%Y-%m-%d')
        vencida = False
        dias_vencimiento = None
        if self.fecha_vencimiento and self.estado_pago != 'pagado':
            try:
                due_d = datetime.strptime(self.fecha_vencimiento[:10], '%Y-%m-%d').date()
                dias_vencimiento = (due_d - ni_today()).days
                vencida = dias_vencimiento < 0
            except Exception:
                pass
        dias_hasta_pago = None
        if self.fecha_compra and self.fecha_pago and self.estado_pago == 'pagado':
            try:
                c_d = datetime.strptime(self.fecha_compra[:10], '%Y-%m-%d').date()
                p_d = datetime.strptime(self.fecha_pago[:10], '%Y-%m-%d').date()
                dias_hasta_pago = (p_d - c_d).days
            except Exception:
                pass

        data = {
            'id': self.id,
            'codigo': self.codigo or f'CMP-{self.id:05d}',
            'tipo_compra': (self.tipo_compra or 'MERCADERIA').upper(),
            'categoria_gasto': self.categoria_gasto,
            'proveedor': self.proveedor,
            'concepto': self.concepto,
            'referencia': self.referencia or '',
            'moneda': (self.moneda or 'USD').upper(),
            'monto_original': round(float(self.monto_original or 0.0), 2),
            'tipo_cambio': round(float(self.tipo_cambio or 37.0), 4),
            'monto_c': round(float(self.monto_c or 0.0), 2),
            'monto_usd': round(float(self.monto_usd or 0.0), 2),
            'fecha_compra': self.fecha_compra,
            'fecha_vencimiento': self.fecha_vencimiento,
            'estado_pago': self.estado_pago or 'pendiente',
            'fecha_pago': self.fecha_pago,
            'monto_pagado_c': round(float(self.monto_pagado_c or 0.0), 2),
            'monto_pagado_usd': round(float(self.monto_pagado_usd or 0.0), 2),
            'saldo_pendiente_c': round(float(self.saldo_pendiente_c or 0.0), 2),
            'saldo_pendiente_usd': round(float(self.saldo_pendiente_usd or 0.0), 2),
            'estado_recepcion': self.estado_recepcion or 'en_transito',
            'fecha_recepcion': self.fecha_recepcion,
            'metodo_pago_previsto': self.metodo_pago_previsto or 'tarjeta_credito',
            'vencida': vencida,
            'dias_vencimiento': dias_vencimiento,
            'dias_hasta_pago': dias_hasta_pago,
            'cantidad_pagos': len(self.pagos or []),
            'notas': self.notas or '',
            'usuario': self.usuario.nombre if self.usuario else 'Administrador',
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'hoy': hoy_str,
        }
        if include_pagos:
            data['pagos'] = [p.to_dict() for p in (self.pagos or [])]
        return data


class PurchasePayment(db.Model):
    """Cada pago o abono realizado a una compra (determina la salida real en Flujo de Caja)."""
    __tablename__ = 'purchase_payments'
    id = db.Column(db.Integer, primary_key=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey('purchases.id'), nullable=False, index=True)
    fecha_pago = db.Column(db.String(20), nullable=False, index=True)  # YYYY-MM-DD
    moneda = db.Column(db.String(10), nullable=False, default='USD')  # USD, NIO
    monto_original = db.Column(db.Float, nullable=False, default=0.0)
    tipo_cambio = db.Column(db.Float, nullable=False, default=37.0)
    monto_c = db.Column(db.Float, nullable=False, default=0.0)
    monto_usd = db.Column(db.Float, nullable=False, default=0.0)
    metodo_pago = db.Column(db.String(40), nullable=True, default='transferencia')
    cuenta_origen = db.Column(db.String(60), nullable=True)  # BAC $, LAFISE C$, Efectivo $, etc.
    referencia = db.Column(db.String(100), nullable=True)
    notas = db.Column(db.Text, nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=ni_now)
    usuario = db.relationship('User')

    def sync_amounts(self):
        tc = float(self.tipo_cambio or 37.0)
        if tc <= 0:
            tc = 37.0
        self.tipo_cambio = round(tc, 4)
        self.moneda = (self.moneda or 'USD').strip().upper()
        if self.moneda not in ('USD', 'NIO'):
            self.moneda = 'USD'
        orig = round(max(0.0, float(self.monto_original or 0.0)), 2)
        self.monto_original = orig
        if self.moneda == 'USD':
            self.monto_usd = orig
            self.monto_c = round(orig * tc, 2)
        else:
            self.monto_c = orig
            self.monto_usd = round(orig / tc, 2)

    def to_dict(self):
        return {
            'id': self.id,
            'purchase_id': self.purchase_id,
            'compra_codigo': self.compra.codigo if self.compra else None,
            'compra_proveedor': self.compra.proveedor if self.compra else None,
            'compra_concepto': self.compra.concepto if self.compra else None,
            'compra_tipo': self.compra.tipo_compra if self.compra else None,
            'compra_fecha': self.compra.fecha_compra if self.compra else None,
            'fecha_pago': self.fecha_pago,
            'moneda': (self.moneda or 'USD').upper(),
            'monto_original': round(float(self.monto_original or 0.0), 2),
            'tipo_cambio': round(float(self.tipo_cambio or 37.0), 4),
            'monto_c': round(float(self.monto_c or 0.0), 2),
            'monto_usd': round(float(self.monto_usd or 0.0), 2),
            'metodo_pago': self.metodo_pago or 'transferencia',
            'cuenta_origen': self.cuenta_origen or '',
            'referencia': self.referencia or '',
            'notas': self.notas or '',
            'usuario': self.usuario.nombre if self.usuario else 'Administrador',
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class StorePromotion(db.Model):
    """Descuento general de la tienda habilitado o deshabilitado por la Administradora."""
    __tablename__ = 'store_promotions'
    id = db.Column(db.Integer, primary_key=True)
    activo = db.Column(db.Boolean, default=False, nullable=False)
    codigo = db.Column(db.String(40), nullable=False, default='SHINY10')
    porcentaje = db.Column(db.Float, nullable=False, default=10.0)
    descripcion = db.Column(db.String(200), nullable=True, default='Descuento especial en toda la tienda')
    updated_at = db.Column(db.DateTime, default=ni_now, onupdate=ni_now)
    updated_by = db.Column(db.String(100), nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'activo': bool(self.activo),
            'codigo': (self.codigo or '').strip().upper(),
            'porcentaje': round(float(self.porcentaje or 0), 2),
            'descripcion': self.descripcion or 'Descuento especial en toda la tienda',
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'updated_by': self.updated_by,
        }


class LoyaltyConfig(db.Model):
    """Configuración del programa de puntos Club Shiny Points (1 pt por $1 / 250 pts = $10 OFF)."""
    __tablename__ = 'loyalty_config'
    id = db.Column(db.Integer, primary_key=True)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    tasa_cambio = db.Column(db.Float, default=36.62, nullable=False)  # C$ por $1 USD
    cordobas_por_punto = db.Column(db.Float, default=36.62, nullable=False)  # C$ gastados para ganar 1 pt
    puntos_por_canje = db.Column(db.Integer, default=250, nullable=False)  # Meta por bloque de canje
    valor_canje_usd = db.Column(db.Float, default=10.0, nullable=False)  # Valor de 1 bloque en USD
    valor_canje_cordobas = db.Column(db.Float, default=366.20, nullable=False)  # Valor de 1 bloque en C$
    puntos_bienvenida = db.Column(db.Integer, default=100, nullable=False)  # Bono gratis al crear cuenta
    updated_at = db.Column(db.DateTime, default=ni_now, onupdate=ni_now)
    updated_by = db.Column(db.String(100), nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'activo': bool(self.activo),
            'tasa_cambio': round(float(self.tasa_cambio or 36.62), 2),
            'cordobas_por_punto': round(float(self.cordobas_por_punto or 36.62), 2),
            'puntos_por_canje': int(self.puntos_por_canje or 250),
            'valor_canje_usd': round(float(self.valor_canje_usd or 10.0), 2),
            'valor_canje_cordobas': round(float(self.valor_canje_cordobas or 366.20), 2),
            'puntos_bienvenida': int(self.puntos_bienvenida if self.puntos_bienvenida is not None else 100),
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'updated_by': self.updated_by,
        }


class LoyaltyTransaction(db.Model):
    """Historial auditable (Kardex) de puntos ganados, canjeados, revertidos o ajustados."""
    __tablename__ = 'loyalty_transactions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    tipo = db.Column(db.String(25), nullable=False)  # ganado, canjeado, reversion, ajuste
    puntos = db.Column(db.Integer, nullable=False)  # positivo o negativo
    saldo_resultante = db.Column(db.Integer, nullable=False, default=0)
    monto_relacionado = db.Column(db.Float, default=0.0)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoices.id'), nullable=True)
    descripcion = db.Column(db.String(240), nullable=True)
    fecha = db.Column(db.DateTime, default=ni_now)
    usuario = db.relationship('User', foreign_keys=[user_id])

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'usuario': self.usuario.nombre if self.usuario else None,
            'tipo': self.tipo,
            'puntos': int(self.puntos or 0),
            'saldo_resultante': int(self.saldo_resultante or 0),
            'monto_relacionado': round(float(self.monto_relacionado or 0), 2),
            'order_id': self.order_id,
            'invoice_id': self.invoice_id,
            'descripcion': self.descripcion,
            'fecha': self.fecha.isoformat() if self.fecha else None,
        }


class SystemState(db.Model):
    """Banderas de estado y versión de sincronización automática (local y Render/PostgreSQL)."""
    __tablename__ = 'system_state'
    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.String(255), nullable=False)
    updated_at = db.Column(db.DateTime, default=ni_now, onupdate=ni_now)


class MonthlyClosing(db.Model):
    """Cierre de Mes contable y balance de Capital por mes (YYYY-MM), alineado con SHINY_SKIN_2026.xlsx."""
    __tablename__ = 'monthly_closings'
    id = db.Column(db.Integer, primary_key=True)
    mes = db.Column(db.String(7), unique=True, nullable=False, index=True)  # YYYY-MM
    estado = db.Column(db.String(20), default='abierto', nullable=False)    # abierto, cerrado
    tipo_cambio = db.Column(db.Float, default=37.0, nullable=False)         # C$ por $1 USD
    comision_shap_pct = db.Column(db.Float, default=2.0, nullable=False)    # % comisión Tienda/Colectivo SHAP (2%)
    comision_pos_pct = db.Column(db.Float, default=6.0, nullable=False)     # % comisión POS tarjeta adicional (6%)
    capital_json = db.Column(db.Text, nullable=True)
    snapshot_json = db.Column(db.Text, nullable=True)
    notas = db.Column(db.Text, nullable=True)
    cerrado_por = db.Column(db.String(100), nullable=True)
    cerrado_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, default=ni_now, onupdate=ni_now)

    def get_capital(self) -> dict:
        if not self.capital_json:
            return {}
        try:
            parsed = json.loads(self.capital_json)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}

    def get_snapshot(self) -> dict:
        if not self.snapshot_json:
            return {}
        try:
            parsed = json.loads(self.snapshot_json)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}

    def to_dict(self):
        return {
            'id': self.id,
            'mes': self.mes,
            'estado': self.estado or 'abierto',
            'tipo_cambio': round(float(self.tipo_cambio or 37.0), 4),
            'comision_shap_pct': round(float(self.comision_shap_pct if self.comision_shap_pct is not None else 2.0), 4),
            'comision_pos_pct': round(float(self.comision_pos_pct if self.comision_pos_pct is not None else 6.0), 4),
            'capital': self.get_capital(),
            'snapshot': self.get_snapshot(),
            'notas': self.notas or '',
            'cerrado_por': self.cerrado_por,
            'cerrado_at': self.cerrado_at.isoformat() if self.cerrado_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class UploadedMedia(db.Model):
    """Almacenamiento persistente en BD (PostgreSQL/SQLite) para imágenes subidas desde el Panel Admin."""
    __tablename__ = 'uploaded_media'
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(180), unique=True, nullable=False, index=True)
    content_type = db.Column(db.String(80), nullable=False, default='image/jpeg')
    data = db.Column(db.LargeBinary, nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=ni_now)


class PushSubscription(db.Model):
    """Suscripciones Web Push (VAPID) de celulares/dispositivos del personal para alertas de pedidos pendientes."""
    __tablename__ = 'push_subscriptions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    endpoint = db.Column(db.Text, nullable=False, unique=True)
    p256dh = db.Column(db.String(255), nullable=False)
    auth = db.Column(db.String(255), nullable=False)
    device_label = db.Column(db.String(120), nullable=True)
    user_agent = db.Column(db.String(255), nullable=True)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    last_success_at = db.Column(db.DateTime, nullable=True)
    last_error = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=ni_now)
    updated_at = db.Column(db.DateTime, default=ni_now, onupdate=ni_now)
    usuario = db.relationship('User', foreign_keys=[user_id])

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'usuario': self.usuario.nombre if self.usuario else None,
            'endpoint': self.endpoint,
            'device_label': self.device_label or 'Dispositivo móvil',
            'activo': bool(self.activo),
            'last_success_at': self.last_success_at.isoformat() if self.last_success_at else None,
            'last_error': self.last_error,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


