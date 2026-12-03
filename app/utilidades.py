"""Funciones puras de formato, colorimetría, fechas y geometría angular."""

import math
from datetime import datetime, timezone
from typing import Any

from app.config import (
    ANIO_MAXIMO_EFEMERIDES,
    ANIO_MINIMO_EFEMERIDES,
    COLOR_BV_MAS_ROJO,
    COLOR_SIN_BV,
    UMBRALES_COLOR_BV,
)
from app.modelos import CalculoAstronomicoError


def normalizar_fecha_utc(fecha: datetime) -> datetime:
    """Convertir una fecha a UTC y validar el rango de efemérides.

    Args:
        fecha: Fecha y hora solicitada (con o sin zona horaria).

    Returns:
        Objeto datetime con zona horaria UTC.

    Raises:
        CalculoAstronomicoError: Si el año queda fuera del rango de421.
    """
    if fecha.tzinfo is None:
        fecha_utc = fecha.replace(tzinfo=timezone.utc)
    else:
        fecha_utc = fecha.astimezone(timezone.utc)

    fuera_de_rango = not (
        ANIO_MINIMO_EFEMERIDES <= fecha_utc.year <= ANIO_MAXIMO_EFEMERIDES
    )
    if fuera_de_rango:
        raise CalculoAstronomicoError(
            "Las efemérides soportan fechas entre los años "
            f"{ANIO_MINIMO_EFEMERIDES} y {ANIO_MAXIMO_EFEMERIDES}."
        )
    return fecha_utc


def color_por_indice_bv(indice_bv: Any) -> str:
    """Estimar el color hexadecimal de una estrella según su índice B-V.

    Args:
        indice_bv: Valor numérico del índice de color B-V o NaN/None.

    Returns:
        Código hexadecimal del color aproximado de la estrella.
    """
    if indice_bv is None:
        return COLOR_SIN_BV

    bv = float(indice_bv)
    if math.isnan(bv):
        return COLOR_SIN_BV

    for limite, color in UMBRALES_COLOR_BV:
        if bv < limite:
            return color
    return COLOR_BV_MAS_ROJO


def formatear_ra(horas: float) -> str:
    """Formatear la ascensión recta en formato sexagesimal (HHh MMm SSs).

    Args:
        horas: Ascensión recta expresada en horas decimales (0 a 24).

    Returns:
        Cadena legible con horas, minutos y segundos.
    """
    total_segundos = int(round((horas % 24.0) * 3600))
    hh = (total_segundos // 3600) % 24
    mm = (total_segundos % 3600) // 60
    ss = total_segundos % 60
    return f"{hh:02d}h {mm:02d}m {ss:02d}s"


def formatear_dec(grados: float) -> str:
    """Formatear la declinación en formato sexagesimal (+DD° MM' SS").

    Args:
        grados: Declinación expresada en grados decimales (-90 a +90).

    Returns:
        Cadena legible con signo, grados, minutos y segundos de arco.
    """
    signo = "+" if grados >= 0 else "-"
    total_segundos = int(round(abs(grados) * 3600))
    dd = total_segundos // 3600
    mm = (total_segundos % 3600) // 60
    ss = total_segundos % 60
    return f"{signo}{dd:02d}° {mm:02d}' {ss:02d}\""


def promedio_circular_grados(angulos: list[float]) -> float:
    """Calcular el ángulo promedio evitando saltos entre 0° y 360°.

    Args:
        angulos: Lista de ángulos en grados.

    Returns:
        Ángulo promedio normalizado en el rango [0, 360).
    """
    radianes = [math.radians(angulo) for angulo in angulos]
    seno_medio = sum(math.sin(rad) for rad in radianes) / len(radianes)
    coseno_medio = sum(math.cos(rad) for rad in radianes) / len(radianes)
    angulo = math.degrees(math.atan2(seno_medio, coseno_medio)) % 360.0
    return 0.0 if angulo >= 360.0 else angulo
