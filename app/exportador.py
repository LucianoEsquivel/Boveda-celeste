"""Exportación de reportes de observación astronómica a CSV y JSON."""

import csv
import json
from pathlib import Path

from app.config import DIRECTORIO_EXPORTACIONES
from app.modelos import BovedaCelesteError, RespuestaCielo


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


def _construir_filas_reporte(
    cielo: RespuestaCielo,
) -> list[dict[str, object]]:
    """Aplanar los astros visibles en registros homogéneos para CSV.

    Incluye cuerpos del sistema solar visibles, objetos de cielo
    profundo y estrellas con nombre propio o magnitud <= 3.0.

    Args:
        cielo: Estado calculado de la bóveda celeste.

    Returns:
        Lista de diccionarios lista para escribir en formato tabular.
    """
    filas: list[dict[str, object]] = []

    for cuerpo in cielo.cuerpos_solares:
        if not cuerpo.visible:
            continue
        magnitud = "" if cuerpo.magnitud is None else cuerpo.magnitud
        filas.append(
            {
                "categoria": cuerpo.tipo.capitalize(),
                "nombre": cuerpo.nombre,
                "constelacion": "-",
                "magnitud": magnitud,
                "altitud_deg": cuerpo.altitud,
                "azimut_deg": cuerpo.azimut,
                "ascension_recta": cuerpo.ascension_recta,
                "declinacion": cuerpo.declinacion,
            }
        )

    for objeto in cielo.cielo_profundo:
        filas.append(
            {
                "categoria": objeto.tipo,
                "nombre": f"{objeto.codigo} - {objeto.nombre}",
                "constelacion": objeto.constelacion,
                "magnitud": objeto.magnitud,
                "altitud_deg": objeto.altitud,
                "azimut_deg": objeto.azimut,
                "ascension_recta": objeto.ascension_recta,
                "declinacion": objeto.declinacion,
            }
        )

    for estrella in cielo.estrellas:
        if estrella.nombre is None and estrella.magnitud > 3.0:
            continue
        etiqueta = estrella.nombre or f"HIP {estrella.hip_id}"
        filas.append(
            {
                "categoria": "Estrella",
                "nombre": etiqueta,
                "constelacion": estrella.constelacion or "-",
                "magnitud": estrella.magnitud,
                "altitud_deg": estrella.altitud,
                "azimut_deg": estrella.azimut,
                "ascension_recta": estrella.ascension_recta,
                "declinacion": estrella.declinacion,
            }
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
    DIRECTORIO_EXPORTACIONES.mkdir(parents=True, exist_ok=True)
    ruta = DIRECTORIO_EXPORTACIONES / _construir_nombre_archivo(cielo, "csv")
    filas = _construir_filas_reporte(cielo)
    columnas = [
        "categoria",
        "nombre",
        "constelacion",
        "magnitud",
        "altitud_deg",
        "azimut_deg",
        "ascension_recta",
        "declinacion",
    ]

    try:
        with ruta.open("w", encoding="utf-8-sig", newline="") as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=columnas)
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
    DIRECTORIO_EXPORTACIONES.mkdir(parents=True, exist_ok=True)
    ruta = DIRECTORIO_EXPORTACIONES / _construir_nombre_archivo(cielo, "json")
    datos = cielo.model_dump(mode="json")

    try:
        with ruta.open("w", encoding="utf-8") as archivo:
            json.dump(datos, archivo, ensure_ascii=False, indent=2)
    except OSError as error:
        raise BovedaCelesteError(
            f"No se pudo guardar el reporte JSON: {error}"
        ) from error

    return ruta
