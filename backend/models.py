from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Evento(db.Model):
    __tablename__ = 'eventos'
    
    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(255), nullable=False)
    descripcion = db.Column(db.Text, nullable=True)
    enlace = db.Column(db.String(500), nullable=False, unique=True)
    imagen = db.Column(db.String(500), nullable=True)
    fecha = db.Column(db.String(100), nullable=True) # Se guardará como texto inicialmente, luego mejoraremos la extracción
    categoria = db.Column(db.String(100), nullable=False, default='Otros')
    origen = db.Column(db.String(50), nullable=False) # 'google_news' o 'elheraldo'
    fuente = db.Column(db.String(100), nullable=True) # Nombre real del periódico
    creado_en = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "titulo": self.titulo,
            "descripcion": self.descripcion,
            "url": self.enlace,
            "imagen": self.imagen,
            "fecha": self.fecha,
            "categoria": self.categoria,
            "origen": self.origen,
            "fuente": self.fuente or self.origen,
            "creado_en": self.creado_en.isoformat() if self.creado_en else None
        }
