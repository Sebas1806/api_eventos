"""
API de Eventos - Barranquilla
Flask REST API con base de datos SQLite y actualización automática.
"""
import os
import sys
# Forzar UTF-8 en la salida de consola (Windows)
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from flasgger import Swagger
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime
import atexit

# Aseguramos que el directorio raíz del backend esté en el path
sys.path.insert(0, os.path.dirname(__file__))

from scrapers.google_news import obtener_eventos_google_news
from scrapers.elheraldo import obtener_eventos_elheraldo
from models import db, Evento

# ─────────────────────────────────────────────
# Configuración de la app Flask
# ─────────────────────────────────────────────
# Ruta al directorio frontend (relativa al backend/)
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
FRONTEND_DIR = os.path.abspath(FRONTEND_DIR)

app = Flask(__name__)
CORS(app)  # Permite peticiones del frontend (HTML/JS)

# Configuración Swagger
swagger_config = {
    "headers": [],
    "specs": [{"endpoint": "apispec_1", "route": "/apispec_1.json", "rule_filter": lambda rule: True, "model_filter": lambda tag: True}],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/apidocs/"
}
Swagger(app, config=swagger_config, template={"info": {"title": "API Eventos Barranquilla", "version": "1.1.0"}})

# Configuración de Base de Datos
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///eventos.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

with app.app_context():
    db.create_all()

# ─────────────────────────────────────────────
# Estado Global (reemplaza a _cache para metadatos)
# ─────────────────────────────────────────────
_status = {
    "ultima_actualizacion": None,
    "error": None,
}

CATEGORIAS_ORDEN = [
    "Eventos", "Cultura", "Festivales", "Música", "Deportes",
    "Arte", "Gastronomía", "Entretenimiento", "Barranquilla"
]


def _actualizar_cache():
    """Recopila eventos de todas las fuentes y actualiza la BD."""
    global _status
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Actualizando eventos en BD...")
    try:
        eventos_google = obtener_eventos_google_news()
        eventos_heraldo = obtener_eventos_elheraldo()

        todos = eventos_google + eventos_heraldo
        nuevos_eventos = 0

        with app.app_context():
            for ev in todos:
                # Comprobar si existe por enlace
                existente = Evento.query.filter_by(enlace=ev['url']).first()
                if not existente:
                    nuevo_evento = Evento(
                        titulo=ev['titulo'],
                        descripcion=ev.get('descripcion', ''),
                        enlace=ev['url'],
                        imagen=ev.get('imagen', ''),
                        fecha=ev.get('fecha', ''),
                        categoria=ev.get('categoria', 'Otros'),
                        origen=ev.get('origen', 'desconocido'),
                        fuente=ev.get('fuente', 'Desconocido')
                    )
                    db.session.add(nuevo_evento)
                    nuevos_eventos += 1
            
            db.session.commit()

        _status["ultima_actualizacion"] = datetime.now().isoformat()
        _status["error"] = None
        print(f"  -> {nuevos_eventos} eventos nuevos agregados a la BD de {len(todos)} encontrados.")

    except Exception as e:
        _status["error"] = str(e)
        print(f"  -> Error al actualizar BD: {e}")


# ─────────────────────────────────────────────
# Scheduler — actualización cada 30 minutos
# ─────────────────────────────────────────────
scheduler = BackgroundScheduler()
scheduler.add_job(
    func=_actualizar_cache,
    trigger="interval",
    minutes=30,
    id="actualizar_eventos",
    name="Actualizar eventos Barranquilla",
    replace_existing=True
)
scheduler.start()
atexit.register(lambda: scheduler.shutdown())

# Carga inicial al arrancar
# Como usamos BD, tal vez no queremos bloquear el arranque siempre,
# pero es util para tener datos inmediatos la primera vez.
with app.app_context():
    if Evento.query.count() == 0:
        _actualizar_cache()


# ─────────────────────────────────────────────
# Endpoints de la API
# ─────────────────────────────────────────────

@app.route("/api/eventos", methods=["GET"])
def get_eventos():
    """
    Devuelve la lista de eventos.
    ---
    tags:
      - Eventos
    parameters:
      - name: categoria
        in: query
        type: string
        description: Filtrar por categoría (ej. Cultura, Deportes)
      - name: fuente
        in: query
        type: string
        description: Filtrar por origen (google_news, elheraldo)
      - name: q
        in: query
        type: string
        description: Búsqueda por palabra clave en título o descripción
      - name: limite
        in: query
        type: integer
        default: 50
        description: Número máximo de resultados a devolver (max 100)
    responses:
      200:
        description: Operación exitosa con la lista de eventos
    """
    categoria = request.args.get("categoria", "").strip()
    fuente = request.args.get("fuente", "").strip()
    q = request.args.get("q", "").strip().lower()

    query = Evento.query

    if categoria and categoria.lower() != "todos":
        query = query.filter(Evento.categoria.ilike(categoria))
        
    if fuente:
        query = query.filter(Evento.origen == fuente)
        
    if q:
        query = query.filter((Evento.titulo.ilike(f'%{q}%')) | (Evento.descripcion.ilike(f'%{q}%')))

    # Ordenar por fecha de creación desc (más recientes primero)
    query = query.order_by(Evento.creado_en.desc())

    try:
        limite = min(int(request.args.get("limite", 50)), 100)
    except ValueError:
        limite = 50
        
    eventos_db = query.limit(limite).all()
    eventos_json = [ev.to_dict() for ev in eventos_db]

    return jsonify({
        "ok": True,
        "total": len(eventos_json),
        "ultima_actualizacion": _status["ultima_actualizacion"],
        "eventos": eventos_json
    })


@app.route("/api/categorias", methods=["GET"])
def get_categorias():
    """
    Devuelve las categorías disponibles con conteo de eventos.
    ---
    tags:
      - Categorías
    responses:
      200:
        description: Lista de categorías con el total de eventos en cada una
    """
    from sqlalchemy import func
    conteo_db = db.session.query(Evento.categoria, func.count(Evento.id)).group_by(Evento.categoria).all()
    conteo = {cat: total for cat, total in conteo_db}

    categorias = [
        {"nombre": cat, "total": conteo[cat]}
        for cat in CATEGORIAS_ORDEN if cat in conteo
    ]
    for cat, total in conteo.items():
        if cat not in CATEGORIAS_ORDEN:
            categorias.append({"nombre": cat, "total": total})

    return jsonify({"ok": True, "categorias": categorias})


@app.route("/api/status", methods=["GET"])
def get_status():
    """
    Estado del servicio y próxima actualización.
    ---
    tags:
      - Sistema
    responses:
      200:
        description: Metadatos del estado del sistema y la base de datos
    """
    proxima_actualizacion = None
    job = scheduler.get_job("actualizar_eventos")
    if job and job.next_run_time:
        proxima_actualizacion = job.next_run_time.isoformat()

    total_eventos = Evento.query.count()

    return jsonify({
        "ok": True,
        "servicio": "API Eventos Barranquilla",
        "version": "1.1.0",
        "total_eventos": total_eventos,
        "ultima_actualizacion": _status["ultima_actualizacion"],
        "proxima_actualizacion": proxima_actualizacion,
        "intervalo_minutos": 30,
        "error": _status["error"],
        "fuentes": [
            {"nombre": "Google News RSS", "origen": "google_news"},
            {"nombre": "El Heraldo", "origen": "elheraldo"}
        ]
    })


@app.route("/api/refrescar", methods=["POST"])
def refrescar():
    """
    Fuerza una actualización inmediata de los eventos.
    ---
    tags:
      - Sistema
    responses:
      200:
        description: Eventos actualizados correctamente en la BD
    """
    _actualizar_cache()
    total_eventos = Evento.query.count()
    return jsonify({
        "ok": True,
        "mensaje": "Eventos actualizados correctamente en BD",
        "total": total_eventos,
        "ultima_actualizacion": _status["ultima_actualizacion"]
    })


@app.route("/", methods=["GET"])
def root():
    """Sirve el frontend (index.html) directamente desde la raiz."""
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.route("/<path:filename>", methods=["GET"])
def serve_static(filename):
    """Sirve los archivos estaticos del frontend (CSS, JS, imágenes)."""
    if os.path.exists(os.path.join(FRONTEND_DIR, filename)):
        return send_from_directory(FRONTEND_DIR, filename)
    from werkzeug.exceptions import NotFound
    raise NotFound()
@app.route("/api", methods=["GET"])
def api_info():
    return jsonify({
        "mensaje": "API de Eventos - Barranquilla",
        "endpoints": [
            "GET  /api/eventos",
            "GET  /api/eventos?categoria=Cultura",
            "GET  /api/eventos?q=festival",
            "GET  /api/categorias",
            "GET  /api/status",
            "POST /api/refrescar"
        ]
    })


# ─────────────────────────────────────────────
# Punto de entrada
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 50)
    print("  API Eventos Barranquilla (SQLite) arrancando...")
    print("  -> http://localhost:5000")
    print("  -> Actualizacion automatica cada 30 minutos")
    print("=" * 50)
    app.run(debug=False, port=5000, use_reloader=False)
