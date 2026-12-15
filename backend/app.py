import codecs
import encodings.ascii  # noqa: F401
import encodings.idna  # noqa: F401
import encodings.latin_1  # noqa: F401
import encodings.utf_8  # noqa: F401
import os
import socket
import threading
import time
from flask import Flask, Response, jsonify, request, send_from_directory

# Pre-cargar codec IDNA en el hilo principal antes de abrir hilos en Gunicorn gthread (evita LookupError: unknown encoding: idna)
codecs.lookup('idna')
'localhost'.encode('idna')
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from sqlalchemy import event
from models import db, UploadedMedia
from config import config
from events import order_event_bus

from routes.products import products_bp
from routes.orders import orders_bp
from routes.invoices import invoices_bp
from routes.inventory import inventory_bp
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.clients import clients_bp
from routes.expenses import expenses_bp
from routes.purchases import purchases_bp
from routes.promotions import promotions_bp
from routes.loyalty import loyalty_bp
from routes.colectivo import colectivo_bp
from routes.closing import closing_bp
from routes.utils import now_ni
from migrate_db import run_schema_migrations, run_data_migrations
from seed import seed_db


def _get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'


def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config.get(config_name, config['default']))
    app.url_map.strict_slashes = False

    frontend_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'frontend')

    # Inicializar extensiones
    db.init_app(app)
    CORS(
        app,
        resources={r"/api/*": {"origins": app.config.get('CORS_ORIGINS', '*')}},
        allow_headers=['Content-Type', 'Authorization', 'Cache-Control'],
        methods=['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS']
    )
    jwt = JWTManager(app)

    @jwt.unauthorized_loader
    def _unauth(reason):
        return jsonify({'error': 'Autenticación requerida.', 'detalle': reason}), 401

    @jwt.invalid_token_loader
    def _invalid_tok(reason):
        return jsonify({'error': 'Sesión inválida o expirada. Inicia sesión nuevamente.', 'detalle': reason}), 401

    @jwt.expired_token_loader
    def _expired_tok(jwt_header, jwt_payload):
        return jsonify({'error': 'Tu sesión ha expirado. Inicia sesión nuevamente.'}), 401

    # Registrar blueprints REST
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(products_bp, url_prefix='/api/productos')
    app.register_blueprint(orders_bp, url_prefix='/api/pedidos')
    app.register_blueprint(invoices_bp, url_prefix='/api/facturas')
    app.register_blueprint(inventory_bp, url_prefix='/api/inventario')
    app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
    app.register_blueprint(clients_bp, url_prefix='/api/clientes')
    app.register_blueprint(expenses_bp, url_prefix='/api/gastos')
    app.register_blueprint(purchases_bp, url_prefix='/api/compras')
    app.register_blueprint(promotions_bp, url_prefix='/api/promocion')
    app.register_blueprint(loyalty_bp, url_prefix='/api/puntos')
    app.register_blueprint(colectivo_bp, url_prefix='/api/colectivo')
    app.register_blueprint(closing_bp, url_prefix='/api/cierre')

    # Manejadores de errores amigables en JSON para rutas API (NFR-0010)
    @app.errorhandler(404)
    def handle_404(err):
        if request.path.startswith('/api/'):
            return jsonify({'error': 'El recurso solicitado no fue encontrado.'}), 404
        return send_from_directory(frontend_dir, 'index.html')

    @app.errorhandler(413)
    def handle_413(err):
        return jsonify({'error': 'El archivo supera el tamaño máximo permitido (8 MB).'}), 413

    @app.errorhandler(500)
    def handle_500(err):
        db.session.rollback()
        if request.path.startswith('/api/'):
            return jsonify({'error': 'Ocurrió un error interno al procesar la solicitud. Intenta nuevamente.'}), 500
        return 'Error interno del servidor', 500

    # Health check con estado de base de datos y tiempo real
    @app.route('/api/health')
    def health():
        db_uri = app.config.get('SQLALCHEMY_DATABASE_URI', '')
        db_engine = 'postgresql' if db_uri.startswith('postgresql') else 'sqlite'
        return jsonify({
            'status': 'ok',
            'mode': 'server',
            'sistema': 'SISCO - Shiny Skin',
            'version': '2.1.0',
            'database': db_engine,
            'db_ready': bool(getattr(app, '_db_ready', False)),
            'db_error': getattr(app, '_db_last_error', None),
            'pid': os.getpid(),
            'realtime_sse': True,
            'sse_clients': order_event_bus.subscriber_count,
            'server_time': now_ni().isoformat(),
            'modulos': ['auth', 'productos', 'inventario', 'pedidos', 'facturas', 'clientes', 'gastos', 'compras', 'cierre', 'dashboard', 'promocion', 'puntos']
        })

    # Evitar que buscadores (Google/Bing) indexen accesos internos de Administración y Caja Colectivo
    @app.route('/robots.txt')
    def robots_txt():
        body = (
            "User-agent: *\n"
            "Disallow: /admin\n"
            "Disallow: /admin/\n"
            "Disallow: /staff\n"
            "Disallow: /staff.html\n"
            "Disallow: /equipo\n"
            "Disallow: /colectivo\n"
            "Disallow: /colectivo.html\n"
            "Disallow: /pos\n"
            "Disallow: /caja\n"
            "Disallow: /api/\n"
        )
        return body, 200, {'Content-Type': 'text/plain; charset=utf-8'}

    # Servir imágenes subidas desde el Panel Admin (persistentes en PostgreSQL/SQLite con respaldo en disco)
    @app.route('/uploads/<path:filename>')
    def serve_uploaded_media(filename):
        safe_name = os.path.basename(filename or '')
        if not safe_name:
            return '', 404
        try:
            media = UploadedMedia.query.filter_by(filename=safe_name).first()
        except Exception:
            db.session.rollback()
            media = None
        if media and media.data:
            return Response(
                media.data,
                mimetype=media.content_type or 'image/jpeg',
                headers={'Cache-Control': 'public, max-age=31536000, immutable'},
            )
        upload_dir = os.path.join(frontend_dir, 'uploads')
        candidate = os.path.join(upload_dir, safe_name)
        if os.path.isfile(candidate):
            return send_from_directory(upload_dir, safe_name)
        return '', 404

    # Servir archivos del frontend (tienda pública + panel admin)
    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def serve_frontend(path):
        if path.startswith('api/'):
            return jsonify({'error': 'Endpoint de API no encontrado.'}), 404
        clean_path = path.strip('/')
        if clean_path == 'admin':
            return send_from_directory(os.path.join(frontend_dir, 'admin'), 'dashboard.html')
        if clean_path in ('staff', 'equipo'):
            return send_from_directory(frontend_dir, 'staff.html')
        if clean_path in ('colectivo', 'pos', 'caja'):
            return send_from_directory(frontend_dir, 'colectivo.html')
        if clean_path in ('navidad', 'combos', 'combos-navidenos'):
            return send_from_directory(frontend_dir, 'navidad.html')
        if clean_path:
            candidate = os.path.join(frontend_dir, clean_path)
            if os.path.isfile(candidate):
                return send_from_directory(frontend_dir, clean_path)
        return send_from_directory(frontend_dir, 'index.html')

    # Estado de inicialización seguro frente a os.fork() en Gunicorn (--preload o workers)
    app._db_ready = False
    app._db_last_error = None
    app._lock_pid = os.getpid()
    app._db_init_lock = threading.Lock()

    def _ensure_process_local_lock():
        cur_pid = os.getpid()
        if app._lock_pid != cur_pid:
            app._lock_pid = cur_pid
            app._db_init_lock = threading.Lock()
            app._db_ready = False
            try:
                with app.app_context():
                    db.engine.dispose()
            except Exception:
                pass
        return app._db_init_lock

    def _run_db_bootstrap() -> bool:
        lock = _ensure_process_local_lock()
        if app._db_ready:
            return True
        if not lock.acquire(timeout=25):
            app._db_last_error = 'Inicialización de BD ocupada; reintentando...'
            return False
        try:
            if app._db_ready:
                return True
            try:
                with app.app_context():
                    db.create_all()
                    schema_ok = run_schema_migrations()
                    if not schema_ok:
                        app._db_last_error = 'Migración de esquema pendiente de reintento.'
                        db.session.remove()
                        return False
                    seed_db()
                    run_data_migrations()
                    db.session.remove()
                    app._db_ready = True
                    app._db_last_error = None
                    return True
            except Exception as exc:
                app._db_last_error = str(exc)[:220]
                print(f"[BOOT pid={os.getpid()}] Aviso al inicializar BD (se reintentará): {exc}", flush=True)
                try:
                    with app.app_context():
                        db.session.remove()
                except Exception:
                    pass
                return False
        finally:
            lock.release()

    with app.app_context():
        db_uri_now = app.config.get('SQLALCHEMY_DATABASE_URI', '')
        if db_uri_now.startswith('sqlite:'):
            @event.listens_for(db.engine, 'connect')
            def _set_sqlite_pragma(dbapi_connection, connection_record):
                cursor = dbapi_connection.cursor()
                try:
                    cursor.execute('PRAGMA journal_mode=WAL')
                    cursor.execute('PRAGMA synchronous=NORMAL')
                    cursor.execute('PRAGMA busy_timeout=15000')
                    cursor.execute('PRAGMA foreign_keys=ON')
                finally:
                    cursor.close()
        elif db_uri_now.startswith('postgresql'):
            @event.listens_for(db.engine, 'connect')
            def _set_pg_timeouts(dbapi_connection, connection_record):
                cursor = dbapi_connection.cursor()
                try:
                    cursor.execute("SET lock_timeout = '4000ms'")
                    cursor.execute("SET idle_in_transaction_session_timeout = '30000ms'")
                    try:
                        dbapi_connection.commit()
                    except Exception:
                        pass
                except Exception:
                    try:
                        dbapi_connection.rollback()
                    except Exception:
                        pass
                finally:
                    cursor.close()

    def _start_background_bootstrap():
        def _deferred_bootstrap_worker():
            for attempt in range(60):
                if attempt > 0:
                    time.sleep(2)
                if _run_db_bootstrap():
                    print(f"[BOOT pid={os.getpid()}] Inicialización y migraciones de BD completadas con éxito.", flush=True)
                    break

        threading.Thread(target=_deferred_bootstrap_worker, daemon=True).start()

    # Si Gunicorn hace fork() con --preload, reiniciar lock/pool de PostgreSQL y bootstrap en el worker hijo
    if hasattr(os, 'register_at_fork'):
        def _on_after_fork_child():
            _ensure_process_local_lock()
            _start_background_bootstrap()
        os.register_at_fork(after_in_child=_on_after_fork_child)

    # En Render: NO bloquear create_app() antes de abrir $PORT (evita Port Scan Timeout en zero-downtime deploys)
    if os.getenv('RENDER'):
        _start_background_bootstrap()
    elif not _run_db_bootstrap():
        _start_background_bootstrap()

    @app.before_request
    def _ensure_db_ready_before_api():
        if not app._db_ready and request.path.startswith('/api/') and request.path != '/api/health':
            if not _run_db_bootstrap():
                return jsonify({
                    'error': 'La base de datos se está inicializando en este momento. Intenta nuevamente en unos segundos.',
                    'detalle': getattr(app, '_db_last_error', None)
                }), 503

    return app


app = create_app()

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    lan_ip = _get_lan_ip()
    print('=' * 64)
    print('  SISCO - Shiny Skin | Servidor Omnicanal en Vivo (v2.1)')
    print(f'  Local (esta PC):        http://localhost:{port}')
    print(f'  Otros dispositivos LAN: http://{lan_ip}:{port}')
    print(f'  Panel Administrativo:   http://localhost:{port}/admin/dashboard.html')
    print('=' * 64)
    app.run(debug=app.config.get('DEBUG', True), host='0.0.0.0', port=port, threaded=True)
