import re
from datetime import datetime

MESES = {
    'enero': 1, 'febrero': 2, 'marzo': 3, 'abril': 4,
    'mayo': 5, 'junio': 6, 'julio': 7, 'agosto': 8,
    'septiembre': 9, 'octubre': 10, 'noviembre': 11, 'diciembre': 12
}

def extraer_fecha_del_texto(texto: str) -> str | None:
    """Intenta extraer una fecha mencionada en el texto (ej: 15 de marzo)."""
    if not texto:
        return None
    
    texto = texto.lower()
    # Buscar patrones como "15 de marzo", "20 de abril a las"
    patron = r'(\d{1,2})\s+de\s+([a-z]+)'
    match = re.search(patron, texto)
    
    if match:
        dia_str, mes_str = match.groups()
        mes = MESES.get(mes_str)
        if mes:
            try:
                dia = int(dia_str)
                now = datetime.now()
                # Asumimos que es para este año, o el siguiente si el mes ya pasó mucho
                año = now.year
                if mes < now.month - 2: # Ej: estamos en octubre, hablan de febrero, asumimos próximo año
                    año += 1
                
                # Devolver formato ISO
                dt = datetime(año, mes, dia, 12, 0, 0) # Hora por defecto 12:00
                return dt.strftime("%Y-%m-%dT%H:%M:%S")
            except ValueError:
                pass
    return None

def mejorar_categoria(texto: str, categoria_actual: str) -> str:
    """Mejora la categoría analizando el contenido del texto."""
    if not texto:
        return categoria_actual
    
    texto = texto.lower()
    
    # Palabras clave por categoría
    categorias = {
        "Música": ["concierto", "cantante", "banda", "orquesta", "canción", "álbum", "música", "tarima"],
        "Arte": ["exposición", "museo", "galería", "pintura", "obra de teatro", "teatro", "escultura"],
        "Deportes": ["partido", "torneo", "campeonato", "fútbol", "junior", "estadio", "carrera", "maratón"],
        "Gastronomía": ["restaurante", "comida", "chef", "festival gastronómico", "sabor", "degustación"],
        "Festivales": ["festival", "carnaval", "desfile", "comparsa"],
    }
    
    for cat, keywords in categorias.items():
        for kw in keywords:
            if kw in texto:
                return cat
                
    return categoria_actual
