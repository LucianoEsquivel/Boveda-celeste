"""Punto de entrada de la API FastAPI y servicio de archivos estáticos."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.astronomia import MotorAstronomico
from app.catalogos import RepositorioCatalogos
from app.config import (
    DIRECTORIO_ESTATICOS,
    LATITUD_DEFECTO,
    LONGITUD_DEFECTO,
    MAGNITUD_MAXIMA_DEFECTO,
    MAGNITUD_MAXIMA_PERMITIDA,
    MAGNITUD_MINIMA_PERMITIDA,
)
from app.exportador import exportar_reporte_csv, exportar_reporte_json
from app.modelos import (
    BovedaCelesteError,
    CalculoAstronomicoError,
    Ciudad,
    RespuestaCielo,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

FechaQuery = Annotated[
    datetime | None,
    Query(description="Fecha y hora en formato ISO-8601 (UTC por defecto)."),
]
LatitudQuery = Annotated[
    float,
    Query(
        ge=-90.0,
        le=90.0,
        description="Latitud del observador en grados decimales.",
    ),
]
LongitudQuery = Annotated[
    float,
    Query(
        ge=-180.0,
        le=180.0,
        description="Longitud del observador en grados decimales.",
    ),
]
MagnitudQuery = Annotated[
    float,
    Query(
        ge=MAGNITUD_MINIMA_PERMITIDA,
        le=MAGNITUD_MAXIMA_PERMITIDA,
        description="Magnitud aparente máxima de estrellas a incluir.",
    ),
]


class EstadoServidor:
    """Contenedor de dependencias inicializadas durante el arranque."""

    def __init__(self) -> None:
        """Inicializar el estado sin servicios cargados."""
        self.repositorio: RepositorioCatalogos | None = None
        self.motor: MotorAstronomico | None = None


estado = EstadoServidor()


@asynccontextmanager
async def ciclo_de_vida(_aplicacion: FastAPI) -> AsyncIterator[None]:
    """Administrar el ciclo de vida del servidor y cargar catálogos."""
    repositorio = RepositorioCatalogos()
    repositorio.inicializar()
    estado.repositorio = repositorio
    estado.motor = MotorAstronomico(repositorio)
    yield


def _obtener_repositorio() -> RepositorioCatalogos:
    """Devolver el repositorio inicializado o lanzar error 503.

    Returns:
        Instancia activa de RepositorioCatalogos.

    Raises:
        HTTPException: Si el servicio todavía no finalizó su arranque.
    """
    if estado.repositorio is None:
        raise HTTPException(
            status_code=503,
            detail="Los catálogos todavía no están disponibles.",
        )
    return estado.repositorio


def _obtener_motor() -> MotorAstronomico:
    """Devolver el motor astronómico inicializado o lanzar error 503.

    Returns:
        Instancia activa de MotorAstronomico.

    Raises:
        HTTPException: Si el servicio todavía no finalizó su arranque.
    """
    if estado.motor is None:
        raise HTTPException(
            status_code=503,
            detail="El motor astronómico todavía no está disponible.",
        )
    return estado.motor


def _calcular_cielo(
    fecha: datetime | None,
    lat: float,
    lon: float,
    mag_max: float,
) -> RespuestaCielo:
    """Calcular el cielo y traducir errores de dominio a HTTP 400.

    Args:
        fecha: Fecha y hora de observación; si se omite, usa UTC actual.
        lat: Latitud geográfica en grados.
        lon: Longitud geográfica en grados.
        mag_max: Límite superior de magnitud aparente.

    Returns:
        Objeto RespuestaCielo con todos los astros visibles.

    Raises:
        HTTPException: Con código 400 si el cálculo falla o es inválido.
    """
    motor = _obtener_motor()
    fecha_objetivo = fecha or datetime.now(timezone.utc)
    try:
        return motor.calcular_cielo(
            fecha=fecha_objetivo,
            latitud=lat,
            longitud=lon,
            magnitud_maxima=mag_max,
        )
    except CalculoAstronomicoError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


app = FastAPI(
    title="Bóveda Celeste API",
    description=(
        "Simulador astronómico interactivo con Skyfield, "
        "Pandas y NumPy."
    ),
    version="1.0.0",
    lifespan=ciclo_de_vida,
)

if DIRECTORIO_ESTATICOS.exists():
    app.mount(
        "/static",
        StaticFiles(directory=str(DIRECTORIO_ESTATICOS)),
        name="static",
    )


@app.get("/", include_in_schema=False, response_model=None)
def inicio() -> FileResponse | RedirectResponse:
    """Servir la interfaz web o redirigir a la documentación de la API.

    Returns:
        Archivo HTML principal si existe, o redirección a /docs.
    """
    archivo_index = DIRECTORIO_ESTATICOS / "index.html"
    if archivo_index.exists():
        return FileResponse(archivo_index)
    return RedirectResponse(url="/docs")


@app.get("/api/salud")
def estado_salud() -> dict[str, object]:
    """Informar el estado del servidor y los catálogos cargados.

    Returns:
        Diccionario con conteos básicos de estrellas y constelaciones.
    """
    if estado.repositorio is None:
        return {"estado": "iniciando"}
    return {
        "estado": "ok",
        "estrellas_en_catalogo": len(estado.repositorio.estrellas_df),
        "constelaciones": len(estado.repositorio.lineas_constelaciones),
        "ciudades": len(estado.repositorio.ciudades),
    }


@app.get("/api/ciudades", response_model=list[Ciudad])
def listar_ciudades() -> list[Ciudad]:
    """Listar las ciudades predefinidas disponibles para observar.

    Returns:
        Lista de objetos Ciudad cargados desde el catálogo local.
    """
    return _obtener_repositorio().ciudades


@app.get("/api/cielo", response_model=RespuestaCielo)
def obtener_cielo(
    fecha: FechaQuery = None,
    lat: LatitudQuery = LATITUD_DEFECTO,
    lon: LongitudQuery = LONGITUD_DEFECTO,
    mag_max: MagnitudQuery = MAGNITUD_MAXIMA_DEFECTO,
) -> RespuestaCielo:
    """Calcular y devolver el estado de la bóveda celeste.

    Args:
        fecha: Fecha y hora de observación; si se omite, usa UTC actual.
        lat: Latitud geográfica en grados.
        lon: Longitud geográfica en grados.
        mag_max: Límite superior de magnitud aparente.

    Returns:
        Objeto RespuestaCielo con todos los astros visibles.
    """
    return _calcular_cielo(fecha=fecha, lat=lat, lon=lon, mag_max=mag_max)


@app.get("/api/exportar")
def exportar_cielo(
    formato: Annotated[
        Literal["csv", "json"],
        Query(description="Formato a exportar ('csv' o 'json')."),
    ] = "csv",
    fecha: FechaQuery = None,
    lat: LatitudQuery = LATITUD_DEFECTO,
    lon: LongitudQuery = LONGITUD_DEFECTO,
    mag_max: MagnitudQuery = MAGNITUD_MAXIMA_DEFECTO,
) -> FileResponse:
    """Generar y descargar un reporte de observación en CSV o JSON.

    Args:
        formato: Tipo de archivo solicitado ('csv' o 'json').
        fecha: Fecha y hora de observación.
        lat: Latitud geográfica en grados.
        lon: Longitud geográfica en grados.
        mag_max: Límite superior de magnitud aparente.

    Returns:
        Respuesta descargable con el archivo generado en disco.

    Raises:
        HTTPException: Con código 400 o 500 ante errores de cálculo o disco.
    """
    cielo = _calcular_cielo(fecha=fecha, lat=lat, lon=lon, mag_max=mag_max)
    try:
        if formato == "csv":
            ruta = exportar_reporte_csv(cielo)
            tipo_mime = "text/csv; charset=utf-8"
        else:
            ruta = exportar_reporte_json(cielo)
            tipo_mime = "application/json"
    except BovedaCelesteError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error

    return FileResponse(path=ruta, filename=ruta.name, media_type=tipo_mime)
