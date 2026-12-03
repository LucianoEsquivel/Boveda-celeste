"""Exportación de reportes de observación astronómica a CSV y JSON."""

import csv
import json
from pathlib import Path

from app.config import (
    DIRECTORIO_EXPORTACIONES,
    MAGNITUD_MAXIMA_ESTRELLAS_REPORTE,
)
from app.modelos import (
    BovedaCelesteError,
    CuerpoSolar,
    Estrella,
    ObjetoCieloProfundo,
    RespuestaCielo,
)

COLUMNAS_REPORTE: tuple[str, ...] = (
    "categoria",
    "nombre",
    "constelacion",
    "magnitud",
    "altitud_deg",
    "azimut_deg",
    "ascension_recta",
    "declinacion",
)

AstroExportable = CuerpoSolar | ObjetoCieloProfundo | Estrella


def _construir_nombre_archivo(cielo: RespuestaCielo, extension: str) -> str:
    """Generar un nombre descriptivo para el archivo de exportación.

    Args:
        cielo: Estado calculado de la bóveda celeste.
        extension: Extensión del archivo sin punto ('csv' o 'json').

    Returns:
        Nombre de archivo seguro con fecha y hora UTC.
    """
    marca = cielo.fecha_utc.strftime("%Y%m%d_%H%M")
    return f"reporte_cielo_{marca}_utc.{extension}"


def _preparar_ruta(cielo: RespuestaCielo, extension: str) -> Path:
    """Asegurar el directorio de exportación y construir la ruta destino.

    Args:
        cielo: Estado calculado de la bóveda celeste.
        extension: Extensión del archivo sin punto ('csv' o 'json').

    Returns:
        Ruta completa donde se guardará el archivo generado.
    """
    DIRECTORIO_EXPORTACIONES.mkdir(parents=True, exist_ok=True)
    return DIRECTORIO_EXPORTACIONES / _construir_nombre_archivo(
        cielo, extension
    )


def _crear_fila(
    categoria: str,
    nombre: str,
    constelacion: str,
    magnitud: float | str,
    astro: AstroExportable,
) -> dict[str, object]:
    """Construir una fila tabular homogénea a partir de cualquier astro.

    Args:
        categoria: Tipo o categoría astronómica del objeto.
        nombre: Nombre o código identificatorio del astro.
        constelacion: Nombre de la constelación o '-' si no aplica.
        magnitud: Magnitud aparente o cadena vacía si no está disponible.
        astro: Instancia de astro con coordenadas calculadas.

    Returns:
        Diccionario con las columnas definidas en COLUMNAS_REPORTE.
    """
    return {
        "categoria": categoria,
        "nombre": nombre,
        "constelacion": constelacion,
        "magnitud": magnitud,
        "altitud_deg": astro.altitud,
        "azimut_deg": astro.azimut,
        "ascension_recta": astro.ascension_recta,
        "declinacion": astro.declinacion,
    }


def _construir_filas_reporte(
    cielo: RespuestaCielo,
) -> list[dict[str, object]]:
    """Aplanar los astros visibles en registros homogéneos para CSV.

    Incluye cuerpos del sistema solar visibles, objetos de cielo
    profundo y estrellas con nombre propio o magnitud destacada.

    Args:
        cielo: Estado calculado de la bóveda celeste.

    Returns:
        Lista de diccionarios lista para escribir en formato tabular.
    """
    filas: list[dict[str, object]] = []

    for cuerpo in cielo.cuerpos_solares:
        if not cuerpo.visible:
            continue
        magnitud: float | str = (
            "" if cuerpo.magnitud is None else cuerpo.magnitud
        )
        filas.append(
            _crear_fila(
                cuerpo.tipo.capitalize(),
                cuerpo.nombre,
                "-",
                magnitud,
                cuerpo,
            )
        )

    for objeto in cielo.cielo_profundo:
        filas.append(
            _crear_fila(
                objeto.tipo,
                f"{objeto.codigo} - {objeto.nombre}",
                objeto.constelacion,
                objeto.magnitud,
                objeto,
            )
        )

    for estrella in cielo.estrellas:
        es_tenue_sin_nombre = (
            estrella.nombre is None
            and estrella.magnitud > MAGNITUD_MAXIMA_ESTRELLAS_REPORTE
        )
        if es_tenue_sin_nombre:
            continue
        etiqueta = estrella.nombre or f"HIP {estrella.hip_id}"
        filas.append(
            _crear_fila(
                "Estrella",
                etiqueta,
                estrella.constelacion or "-",
                estrella.magnitud,
                estrella,
            )
        )

    return filas


def exportar_reporte_csv(cielo: RespuestaCielo) -> Path:
    """Guardar un reporte tabular CSV de los astros destacados visibles.

    Args:
        cielo: Estado calculado de la bóveda celeste.

    Returns:
        Ruta al archivo CSV generado en la carpeta de exportaciones.

    Raises:
        BovedaCelesteError: Si ocurre un error al escribir en disco.
    """
    filas = _construir_filas_reporte(cielo)

    try:
        ruta = _preparar_ruta(cielo, "csv")
        with ruta.open("w", encoding="utf-8-sig", newline="") as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS_REPORTE)
            escritor.writeheader()
            escritor.writerows(filas)
    except OSError as error:
        raise BovedaCelesteError(
            f"No se pudo guardar el reporte CSV: {error}"
        ) from error

    return ruta


def exportar_reporte_json(cielo: RespuestaCielo) -> Path:
    """Guardar un reporte estructurado en JSON con el cielo completo.

    Args:
        cielo: Estado calculado de la bóveda celeste.

    Returns:
        Ruta al archivo JSON generado en la carpeta de exportaciones.

    Raises:
        BovedaCelesteError: Si ocurre un error al escribir en disco.
    """
    datos = cielo.model_dump(mode="json")

    try:
        ruta = _preparar_ruta(cielo, "json")
        with ruta.open("w", encoding="utf-8") as archivo:
            json.dump(datos, archivo, ensure_ascii=False, indent=2)
    except OSError as error:
        raise BovedaCelesteError(
            f"No se pudo guardar el reporte JSON: {error}"
        ) from error

    return ruta
