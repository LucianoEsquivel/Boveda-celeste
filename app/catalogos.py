"""Carga, caché y validación de catálogos astronómicos y archivos locales."""

import json
import logging
import re
import urllib.request
from pathlib import Path
from typing import Any, TypeVar

import pandas as pd
from pydantic import BaseModel, ValidationError
from skyfield.api import Loader
from skyfield.data import stellarium

from app.config import (
    ARCHIVO_CIELO_PROFUNDO,
    ARCHIVO_CIUDADES,
    ARCHIVO_CONSTELACIONES,
    ARCHIVO_EFEMERIDES,
    ARCHIVO_HIPPARCOS_CACHE,
    DIRECTORIO_CACHE,
    MAGNITUD_MAXIMA_PERMITIDA,
    TIMEOUT_DESCARGA_SEGUNDOS,
    URL_CONSTELACIONES,
    URL_NOMBRES_ESTRELLAS,
    URLS_CATALOGO_ESTRELLAS,
    USER_AGENT,
)
from app.modelos import CatalogoError, Ciudad, ObjetoCatalogo

logger = logging.getLogger(__name__)
PATRON_NOMBRE_ESTRELLA = re.compile(r'^\s*(\d+)\s*\|\s*_\("([^"]+)"\)')
ModeloT = TypeVar("ModeloT", bound=BaseModel)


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


def _cargar_lista_validada(ruta: Path, modelo: type[ModeloT]) -> list[ModeloT]:
    """Leer un JSON de registros y validar cada ítem con Pydantic.

    Args:
        ruta: Ruta al archivo JSON que contiene una lista de objetos.
        modelo: Clase Pydantic usada para validar cada elemento.

    Returns:
        Lista de instancias validadas del modelo indicado.

    Raises:
        CatalogoError: Si los datos no cumplen el esquema del modelo.
    """
    datos = leer_json(ruta)
    try:
        return [modelo(**item) for item in datos]
    except (TypeError, ValidationError) as error:
        raise CatalogoError(
            f"Formato inválido en {ruta.name}: {error}"
        ) from error


def cargar_ciudades() -> list[Ciudad]:
    """Cargar y validar la lista de ciudades predefinidas.

    Returns:
        Lista de objetos Ciudad validados con Pydantic.

    Raises:
        CatalogoError: Si los datos del archivo no cumplen el esquema.
    """
    return _cargar_lista_validada(ARCHIVO_CIUDADES, Ciudad)


def cargar_cielo_profundo() -> list[ObjetoCatalogo]:
    """Cargar y validar el catálogo local de objetos de cielo profundo.

    Returns:
        Lista de objetos ObjetoCatalogo validados con Pydantic.

    Raises:
        CatalogoError: Si los datos del archivo no cumplen el esquema.
    """
    return _cargar_lista_validada(ARCHIVO_CIELO_PROFUNDO, ObjetoCatalogo)


def cargar_nombres_constelaciones() -> dict[str, str]:
    """Cargar el mapeo de códigos IAU de constelaciones a español.

    Returns:
        Diccionario con código de tres letras y nombre en español.
    """
    return leer_json(ARCHIVO_CONSTELACIONES)


def _convertir_bv(valor: Any) -> float | None:
    """Convertir el índice de color B-V a flotante si es válido.

    Args:
        valor: Dato crudo proveniente del catálogo estelar.

    Returns:
        Valor numérico del índice B-V o None si está ausente.
    """
    if valor in (None, ""):
        return None
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def parsear_geojson_estrellas(datos: dict[str, Any]) -> pd.DataFrame:
    """Transformar un catálogo GeoJSON de estrellas en DataFrame.

    Extrae identificador Hipparcos, magnitud, índice de color B-V
    y coordenadas ecuatoriales normalizadas en grados (0 a 360).

    Args:
        datos: Diccionario deserializado con la colección GeoJSON.

    Returns:
        DataFrame de Pandas filtrado por la magnitud máxima permitida.
    """
    registros: list[dict[str, Any]] = []
    for elemento in datos.get("features", []):
        hip_id = elemento.get("id")
        propiedades = elemento.get("properties") or {}
        coordenadas = (elemento.get("geometry") or {}).get("coordinates")
        magnitud = propiedades.get("mag")
        if hip_id is None or magnitud is None or not coordenadas:
            continue
        try:
            mag_float = float(magnitud)
            if mag_float > MAGNITUD_MAXIMA_PERMITIDA:
                continue
            ra_grados = float(coordenadas[0]) % 360.0
            dec_grados = float(coordenadas[1])
            registros.append(
                {
                    "hip": int(hip_id),
                    "magnitude": mag_float,
                    "ra_degrees": ra_grados,
                    "dec_degrees": dec_grados,
                    "bv": _convertir_bv(propiedades.get("bv")),
                }
            )
        except (TypeError, ValueError, IndexError):
            continue
    return pd.DataFrame(registros)


def descargar_catalogo_hipparcos(ruta_destino: Path) -> pd.DataFrame:
    """Descargar el catálogo estelar Hipparcos y guardarlo en caché CSV.

    Recorre espejos públicos en GitHub y CDN para evitar depender de un
    único servidor astronómico externo.

    Args:
        ruta_destino: Ruta donde se escribirá el archivo CSV en caché.

    Returns:
        DataFrame con las estrellas visibles descargadas.

    Raises:
        CatalogoError: Si ningún espejo responde, devuelve datos vacíos
            o falla la escritura de la caché en disco.
    """
    tabla: pd.DataFrame | None = None
    ultimo_error: Exception | None = None

    for url in URLS_CATALOGO_ESTRELLAS:
        solicitud = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT},
        )
        try:
            with urllib.request.urlopen(
                solicitud, timeout=TIMEOUT_DESCARGA_SEGUNDOS
            ) as resp:
                datos = json.loads(resp.read().decode("utf-8"))
            candidata = parsear_geojson_estrellas(datos)
            if not candidata.empty:
                tabla = candidata
                break
            logger.warning(
                "El espejo %s devolvió un catálogo vacío.", url
            )
            ultimo_error = CatalogoError(
                f"El espejo {url} devolvió un catálogo vacío."
            )
        except (OSError, ValueError) as error:
            logger.warning("Falló el espejo %s: %s", url, error)
            ultimo_error = error

    if tabla is None:
        raise CatalogoError(
            f"No se pudo descargar el catálogo estelar: {ultimo_error}"
        ) from ultimo_error

    try:
        tabla.to_csv(ruta_destino, index=False)
    except OSError as error:
        raise CatalogoError(
            f"No se pudo guardar la caché de Hipparcos: {error}"
        ) from error

    return tabla


def cargar_estrellas_hipparcos() -> pd.DataFrame:
    """Cargar el catálogo estelar Hipparcos filtrado en un DataFrame.

    Lee la caché local en CSV si ya existe; en caso contrario, descarga
    el catálogo desde los espejos configurados.

    Returns:
        DataFrame de Pandas indexado por identificador Hipparcos (HIP).

    Raises:
        CatalogoError: Si falla la descarga o la lectura del CSV.
    """
    sin_cache = (
        not ARCHIVO_HIPPARCOS_CACHE.exists()
        or ARCHIVO_HIPPARCOS_CACHE.stat().st_size == 0
    )
    if sin_cache:
        tabla = descargar_catalogo_hipparcos(ARCHIVO_HIPPARCOS_CACHE)
    else:
        try:
            tabla = pd.read_csv(ARCHIVO_HIPPARCOS_CACHE)
        except (OSError, ValueError) as error:
            raise CatalogoError(
                f"Error al leer la caché de Hipparcos: {error}"
            ) from error

    tabla["hip"] = tabla["hip"].astype(int)
    tabla["ra_hours"] = tabla["ra_degrees"] / 15.0
    tabla = tabla.drop_duplicates(subset=["hip"]).set_index("hip")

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
    except (OSError, ValueError) as error:
        raise CatalogoError(
            f"No se pudieron cargar las constelaciones: {error}"
        ) from error


def cargar_nombres_estrellas(cargador: Loader) -> dict[int, str]:
    """Cargar nombres propios de estrellas desde el archivo de Stellarium.

    Si la descarga falla, registra una advertencia y devuelve un
    diccionario vacío para no impedir el funcionamiento del simulador.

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
                    nombres.setdefault(hip_id, coincidencia.group(2))
    except OSError as error:
        logger.warning(
            "No se pudieron cargar los nombres de estrellas: %s", error
        )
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
        self.cielo_profundo: list[ObjetoCatalogo] = []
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
        except (OSError, ValueError) as error:
            raise CatalogoError(
                f"No se pudieron cargar las efemérides: {error}"
            ) from error

        self.ciudades = cargar_ciudades()
        self.cielo_profundo = cargar_cielo_profundo()
        self.nombres_constelaciones = cargar_nombres_constelaciones()
        self.estrellas_df = cargar_estrellas_hipparcos()
        self.lineas_constelaciones = cargar_lineas_constelaciones(
            self.cargador
        )
        self.nombres_estrellas = cargar_nombres_estrellas(self.cargador)
