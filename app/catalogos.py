"""Carga, caché y validación de catálogos astronómicos y archivos locales."""

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import ValidationError
from skyfield.api import Loader
from skyfield.data import hipparcos, stellarium

from app.config import (
    ARCHIVO_CIELO_PROFUNDO,
    ARCHIVO_CIUDADES,
    ARCHIVO_CONSTELACIONES,
    ARCHIVO_EFEMERIDES,
    DIRECTORIO_CACHE,
    MAGNITUD_MAXIMA_PERMITIDA,
    URL_CONSTELACIONES,
    URL_NOMBRES_ESTRELLAS,
)
from app.modelos import CatalogoError, Ciudad

PATRON_NOMBRE_ESTRELLA = re.compile(r'^\s*(\d+)\s*\|\s*_\("([^"]+)"\)')


def leer_json(ruta: Path) -> Any:
    """Leer y decodificar un archivo JSON desde disco.

    Args:
        ruta: Ruta completa al archivo JSON.

    Returns:
        Estructura de datos deserializada (lista o diccionario).

    Raises:
        CatalogoError: Si el archivo no existe o tiene formato inválido.
    """
    try:
        with ruta.open("r", encoding="utf-8") as archivo:
            return json.load(archivo)
    except FileNotFoundError as error:
        raise CatalogoError(
            f"No se encontró el archivo de catálogo: {ruta.name}"
        ) from error
    except (json.JSONDecodeError, OSError) as error:
        raise CatalogoError(
            f"Error al leer el archivo {ruta.name}: {error}"
        ) from error


def cargar_ciudades() -> list[Ciudad]:
    """Cargar y validar la lista de ciudades predefinidas.

    Returns:
        Lista de objetos Ciudad validados con Pydantic.

    Raises:
        CatalogoError: Si los datos del archivo no cumplen el esquema.
    """
    datos = leer_json(ARCHIVO_CIUDADES)
    try:
        return [Ciudad(**item) for item in datos]
    except (TypeError, ValidationError) as error:
        raise CatalogoError(
            f"Formato inválido en {ARCHIVO_CIUDADES.name}: {error}"
        ) from error


def cargar_cielo_profundo() -> list[dict[str, Any]]:
    """Cargar el catálogo local de nebulosas, galaxias y cúmulos.

    Returns:
        Lista de diccionarios con datos de objetos de cielo profundo.
    """
    return leer_json(ARCHIVO_CIELO_PROFUNDO)


def cargar_nombres_constelaciones() -> dict[str, str]:
    """Cargar el mapeo de códigos IAU de constelaciones a español.

    Returns:
        Diccionario con código de tres letras y nombre en español.
    """
    return leer_json(ARCHIVO_CONSTELACIONES)


def cargar_estrellas_hipparcos(cargador: Loader) -> pd.DataFrame:
    """Descargar y filtrar el catálogo estelar Hipparcos con Pandas.

    Mantiene únicamente estrellas con coordenadas válidas y magnitud
    aparente dentro del rango visible para optimizar los cálculos.

    Args:
        cargador: Instancia de Skyfield Loader apuntando a la caché.

    Returns:
        DataFrame de Pandas indexado por identificador Hipparcos (HIP).

    Raises:
        CatalogoError: Si falla la descarga o lectura del catálogo.
    """
    try:
        with cargador.open(hipparcos.URL) as archivo:
            tabla = hipparcos.load_dataframe(archivo)
    except Exception as error:
        raise CatalogoError(
            f"No se pudo cargar el catálogo Hipparcos: {error}"
        ) from error

    filtro_valido = (
        tabla["magnitude"].notna()
        & (tabla["magnitude"] <= MAGNITUD_MAXIMA_PERMITIDA)
        & tabla["ra_degrees"].notna()
        & tabla["dec_degrees"].notna()
    )
    return tabla.loc[filtro_valido].copy()


def cargar_lineas_constelaciones(
    cargador: Loader,
) -> list[tuple[str, list[tuple[int, int]]]]:
    """Descargar y parsear las aristas de las 88 constelaciones.

    Args:
        cargador: Instancia de Skyfield Loader apuntando a la caché.

    Returns:
        Lista de tuplas (codigo_constelacion, lista_de_pares_hip).

    Raises:
        CatalogoError: Si no se puede obtener el archivo de Stellarium.
    """
    try:
        with cargador.open(URL_CONSTELACIONES) as archivo:
            return stellarium.parse_constellations(archivo)
    except Exception as error:
        raise CatalogoError(
            f"No se pudieron cargar las constelaciones: {error}"
        ) from error


def cargar_nombres_estrellas(cargador: Loader) -> dict[int, str]:
    """Cargar nombres propios de estrellas desde el archivo de Stellarium.

    Si la descarga falla, devuelve un diccionario vacío para no impedir
    el funcionamiento principal del simulador.

    Args:
        cargador: Instancia de Skyfield Loader apuntando a la caché.

    Returns:
        Diccionario que asocia cada identificador HIP con su nombre.
    """
    nombres: dict[int, str] = {}
    try:
        with cargador.open(URL_NOMBRES_ESTRELLAS) as archivo:
            for linea_bytes in archivo:
                linea = linea_bytes.decode("utf-8", errors="ignore")
                coincidencia = PATRON_NOMBRE_ESTRELLA.match(linea)
                if coincidencia:
                    hip_id = int(coincidencia.group(1))
                    nombres[hip_id] = coincidencia.group(2)
    except Exception:
        return {}
    return nombres


class RepositorioCatalogos:
    """Contenedor centralizado que mantiene los catálogos en memoria."""

    def __init__(self) -> None:
        """Inicializar el repositorio y asegurar el directorio de caché."""
        DIRECTORIO_CACHE.mkdir(parents=True, exist_ok=True)
        self.cargador = Loader(str(DIRECTORIO_CACHE))
        self.escala_tiempo = self.cargador.timescale()
        self.efemerides: Any = None
        self.estrellas_df: pd.DataFrame = pd.DataFrame()
        self.ciudades: list[Ciudad] = []
        self.cielo_profundo: list[dict[str, Any]] = []
        self.lineas_constelaciones: list[
            tuple[str, list[tuple[int, int]]]
        ] = []
        self.nombres_constelaciones: dict[str, str] = {}
        self.nombres_estrellas: dict[int, str] = {}

    def inicializar(self) -> None:
        """Cargar en memoria todos los catálogos y efemérides NASA/JPL.

        Raises:
            CatalogoError: Si algún recurso esencial no puede cargarse.
        """
        try:
            self.efemerides = self.cargador(ARCHIVO_EFEMERIDES)
        except Exception as error:
            raise CatalogoError(
                f"No se pudieron cargar las efemérides: {error}"
            ) from error

        self.ciudades = cargar_ciudades()
        self.cielo_profundo = cargar_cielo_profundo()
        self.nombres_constelaciones = cargar_nombres_constelaciones()
        self.estrellas_df = cargar_estrellas_hipparcos(self.cargador)
        self.lineas_constelaciones = cargar_lineas_constelaciones(
            self.cargador
        )
        self.nombres_estrellas = cargar_nombres_estrellas(self.cargador)