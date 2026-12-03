"""Modelos de datos Pydantic y excepciones propias del sistema."""

from datetime import datetime

from pydantic import BaseModel, Field


class ObjetoCatalogo(BaseModel):
    """Objeto de cielo profundo tal como figura en el catálogo local."""

    codigo: str
    nombre: str
    tipo: str
    constelacion: str
    ra_horas: float = Field(ge=0.0, lt=24.0)
    dec_grados: float = Field(ge=-90.0, le=90.0)
    magnitud: float
    distancia_al: float
    descripcion: str


class BovedaCelesteError(Exception):
    """Excepción base para errores controlados de la aplicación."""


class CatalogoError(BovedaCelesteError):
    """Se lanza cuando falla la carga o lectura de un catálogo."""


class CalculoAstronomicoError(BovedaCelesteError):
    """Se lanza ante fallos al calcular posiciones celestes."""


class Ciudad(BaseModel):
    """Ubicación geográfica predefinida para observar el cielo."""

    id: str = Field(..., description="Identificador único de la ciudad.")
    nombre: str = Field(..., description="Nombre visible de la ciudad.")
    pais: str = Field(..., description="País correspondiente.")
    latitud: float = Field(..., ge=-90.0, le=90.0)
    longitud: float = Field(..., ge=-180.0, le=180.0)
    zona_horaria: str = Field(..., description="Desfase UTC de referencia.")


class Estrella(BaseModel):
    """Representación de una estrella proyectada en la bóveda."""

    hip_id: int
    nombre: str | None = None
    constelacion: str | None = None
    magnitud: float
    color: str
    altitud: float
    azimut: float
    ascension_recta: str
    declinacion: str


class CuerpoSolar(BaseModel):
    """Representación del Sol, la Luna o un planeta del sistema solar."""

    id: str
    nombre: str
    tipo: str
    color: str
    altitud: float
    azimut: float
    ascension_recta: str
    declinacion: str
    distancia_ua: float
    magnitud: float | None = None
    visible: bool


class ObjetoCieloProfundo(BaseModel):
    """Nebulosa, galaxia o cúmulo estelar visible en el cielo."""

    codigo: str
    nombre: str
    tipo: str
    constelacion: str
    magnitud: float
    distancia_al: float
    descripcion: str
    altitud: float
    azimut: float
    ascension_recta: str
    declinacion: str


class SegmentoConstelacion(BaseModel):
    """Línea que une dos estrellas pertenecientes a una constelación."""

    hip_inicio: int
    hip_fin: int
    alt_inicio: float
    az_inicio: float
    alt_fin: float
    az_fin: float


class Constelacion(BaseModel):
    """Agrupación de segmentos y etiqueta de una constelación."""

    codigo: str
    nombre: str
    alt_centro: float
    az_centro: float
    segmentos: list[SegmentoConstelacion]


class RespuestaCielo(BaseModel):
    """Carga completa devuelta por la API para renderizar la bóveda."""

    fecha_utc: datetime
    latitud: float
    longitud: float
    magnitud_maxima: float
    total_estrellas: int
    estrellas: list[Estrella]
    cuerpos_solares: list[CuerpoSolar]
    cielo_profundo: list[ObjetoCieloProfundo]
    constelaciones: list[Constelacion]
