"""Pruebas unitarias para las funciones puras de app.utilidades."""

from datetime import datetime, timedelta, timezone

import pytest

from app.config import COLOR_BV_MAS_ROJO, COLOR_SIN_BV
from app.modelos import CalculoAstronomicoError
from app.utilidades import (
    color_por_indice_bv,
    formatear_dec,
    formatear_ra,
    normalizar_fecha_utc,
    promedio_circular_grados,
)


def test_formatear_ra_media_hora() -> None:
    """Formatear correctamente una ascensión recta decimal."""
    assert formatear_ra(5.5) == "05h 30m 00s"


def test_formatear_ra_envuelve_24_horas() -> None:
    """Normalizar 24 horas exactas al origen 00h."""
    assert formatear_ra(24.0) == "00h 00m 00s"


def test_formatear_dec_positiva_y_negativa() -> None:
    """Preservar el signo y formato sexagesimal de la declinación."""
    assert formatear_dec(12.25) == "+12° 15' 00\""
    assert formatear_dec(-34.5) == "-34° 30' 00\""


@pytest.mark.parametrize(
    "angulos",
    [[350.0, 10.0], [359.0, 1.0], [355.0, 5.0]],
)
def test_promedio_circular_cruza_el_norte(angulos: list[float]) -> None:
    """Devolver un ángulo en [0, 360) incluso simétrico al norte."""
    resultado = promedio_circular_grados(angulos)
    assert 0.0 <= resultado < 360.0
    assert resultado == pytest.approx(0.0)


def test_color_por_indice_bv() -> None:
    """Devolver el color esperado según umbrales B-V y valores nulos."""
    assert color_por_indice_bv(None) == COLOR_SIN_BV
    assert color_por_indice_bv(float("nan")) == COLOR_SIN_BV
    assert color_por_indice_bv(-0.2) == "#9bb8ff"
    assert color_por_indice_bv(1.5) == COLOR_BV_MAS_ROJO


def test_normalizar_fecha_utc_convierte_zona() -> None:
    """Convertir una fecha con huso horario local a UTC."""
    zona_ba = timezone(timedelta(hours=-3))
    fecha_local = datetime(2026, 12, 3, 21, 0, tzinfo=zona_ba)
    resultado = normalizar_fecha_utc(fecha_local)
    assert resultado == datetime(2026, 12, 4, 0, 0, tzinfo=timezone.utc)


def test_normalizar_fecha_utc_fuera_de_rango() -> None:
    """Lanzar error si el año queda fuera del rango de421."""
    fecha_invalida = datetime(1850, 1, 1, tzinfo=timezone.utc)
    with pytest.raises(CalculoAstronomicoError):
        normalizar_fecha_utc(fecha_invalida)
