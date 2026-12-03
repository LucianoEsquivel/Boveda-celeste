"""Configuración centralizada y constantes de la plataforma."""

from pathlib import Path

# Directorios principales del proyecto
DIRECTORIO_BASE: Path = Path(__file__).resolve().parent.parent
DIRECTORIO_DATOS: Path = DIRECTORIO_BASE / "data"
DIRECTORIO_CACHE: Path = DIRECTORIO_DATOS / "cache"
DIRECTORIO_EXPORTACIONES: Path = DIRECTORIO_BASE / "exports"
DIRECTORIO_ESTATICOS: Path = DIRECTORIO_BASE / "static"

# Archivos locales de catálogos
ARCHIVO_CIUDADES: Path = DIRECTORIO_DATOS / "ciudades.json"
ARCHIVO_CIELO_PROFUNDO: Path = (
    DIRECTORIO_DATOS / "objetos_cielo_profundo.json"
)
ARCHIVO_CONSTELACIONES: Path = DIRECTORIO_DATOS / "constelaciones.json"

# Recursos astronómicos externos (Skyfield / NASA JPL)
ARCHIVO_EFEMERIDES: str = "de421.bsp"

# Parámetros astronómicos por defecto (Buenos Aires)
LATITUD_DEFECTO: float = -34.6037
LONGITUD_DEFECTO: float = -58.3816
ALTITUD_MINIMA_GRADOS: float = -5.0
MAGNITUD_MAXIMA_DEFECTO: float = 5.5
MAGNITUD_MINIMA_PERMITIDA: float = 1.0
MAGNITUD_MAXIMA_PERMITIDA: float = 6.5

# Cuerpos del sistema solar soportados por las efemérides de421.bsp
CUERPOS_SOLARES: dict[str, dict[str, str]] = {
    "sun": {"nombre": "Sol", "tipo": "estrella", "color": "#fff4b8"},
    "moon": {"nombre": "Luna", "tipo": "satelite", "color": "#e5e7eb"},
    "mercury": {
        "nombre": "Mercurio",
        "tipo": "planeta",
        "color": "#cbd5e1",
    },
    "venus": {"nombre": "Venus", "tipo": "planeta", "color": "#fef08a"},
    "mars": {"nombre": "Marte", "tipo": "planeta", "color": "#f87171"},
    "jupiter barycenter": {
        "nombre": "Júpiter",
        "tipo": "planeta",
        "color": "#fed7aa",
    },
    "saturn barycenter": {
        "nombre": "Saturno",
        "tipo": "planeta",
        "color": "#fde68a",
    },
    "uranus barycenter": {
        "nombre": "Urano",
        "tipo": "planeta",
        "color": "#7dd3fc",
    },
    "neptune barycenter": {
        "nombre": "Neptuno",
        "tipo": "planeta",
        "color": "#60a5fa",
    },
}

# Catálogos de constelaciones y nombres estelares (Stellarium)
URL_STELLARIUM_BASE: str = (
    "https://raw.githubusercontent.com/Stellarium/stellarium/"
    "v0.21.3/skycultures/western"
)
URL_CONSTELACIONES: str = f"{URL_STELLARIUM_BASE}/constellationship.fab"
URL_NOMBRES_ESTRELLAS: str = f"{URL_STELLARIUM_BASE}/star_names.fab"

# Caché local y espejos GitHub/CDN del catálogo estelar Hipparcos
ARCHIVO_HIPPARCOS_CACHE: Path = (
    DIRECTORIO_CACHE / "hipparcos_visible.csv"
)
URLS_CATALOGO_ESTRELLAS: tuple[str, ...] = (
    "https://raw.githubusercontent.com/ofrohn/d3-celestial/"
    "master/data/stars.8.json",
    "https://raw.githubusercontent.com/ofrohn/d3-celestial/"
    "master/data/stars.6.json",
    "https://cdn.jsdelivr.net/gh/ofrohn/d3-celestial@master/"
    "data/stars.6.json",
)

# Rango temporal de las efemérides de421.bsp y constantes de reporte
ANIO_MINIMO_EFEMERIDES: int = 1900
ANIO_MAXIMO_EFEMERIDES: int = 2050
MAGNITUD_SOL: float = -26.74
MAGNITUD_MAXIMA_ESTRELLAS_REPORTE: float = 3.0

# Parámetros de descarga HTTP
TIMEOUT_DESCARGA_SEGUNDOS: int = 20
USER_AGENT: str = "BovedaCeleste/1.0"

# Tabla de umbrales del índice de color B-V a color hexadecimal
UMBRALES_COLOR_BV: tuple[tuple[float, str], ...] = (
    (0.0, "#9bb8ff"),
    (0.3, "#cad8ff"),
    (0.6, "#f8f7ff"),
    (0.85, "#fff4d6"),
    (1.2, "#ffd2a1"),
)
COLOR_BV_MAS_ROJO: str = "#ffad6b"
COLOR_SIN_BV: str = "#e2e8f0"
