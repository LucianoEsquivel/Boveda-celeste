"""Motor de cálculos astronómicos usando Skyfield, NumPy y Pandas."""

import logging
import math
from datetime import datetime
from typing import Any

import numpy as np
from skyfield.api import Star, wgs84
from skyfield.magnitudelib import planetary_magnitude

from app.catalogos import RepositorioCatalogos
from app.config import (
    ALTITUD_MINIMA_GRADOS,
    CUERPOS_SOLARES,
    MAGNITUD_MAXIMA_DEFECTO,
    MAGNITUD_MAXIMA_PERMITIDA,
    MAGNITUD_MINIMA_PERMITIDA,
    MAGNITUD_SOL,
)
from app.modelos import (
    CalculoAstronomicoError,
    Constelacion,
    CuerpoSolar,
    Estrella,
    ObjetoCieloProfundo,
    RespuestaCielo,
    SegmentoConstelacion,
)
from app.utilidades import (
    color_por_indice_bv,
    formatear_dec,
    formatear_ra,
    normalizar_fecha_utc,
    promedio_circular_grados,
)


logger = logging.getLogger(__name__)


def _calcular_magnitud_cuerpo(clave: str, aparente: Any) -> float | None:
    """Obtener la magnitud aparente de un cuerpo del sistema solar.

    Args:
        clave: Identificador del cuerpo en el archivo de efemérides.
        aparente: Posición aparente calculada por Skyfield.

    Returns:
        Magnitud aparente redondeada o None si no está disponible.
    """
    if clave == "sun":
        return MAGNITUD_SOL
    if clave == "moon":
        return None
    try:
        valor = float(planetary_magnitude(aparente))
        if math.isnan(valor):
            return None
        return round(valor, 2)
    except (ValueError, KeyError, TypeError) as error:
        logger.warning(
            "No se pudo calcular la magnitud de '%s': %s", clave, error
        )
        return None


def _mapear_estrellas_constelacion(
    repositorio: RepositorioCatalogos,
) -> dict[int, str]:
    """Construir un índice rápido que asocia cada HIP con su constelación.

    Args:
        repositorio: Contenedor de catálogos inicializado.

    Returns:
        Diccionario {hip_id: nombre_constelacion_en_espanol}.
    """
    mapa: dict[int, str] = {}
    for codigo, aristas in repositorio.lineas_constelaciones:
        nombre = repositorio.nombres_constelaciones.get(codigo, codigo)
        for hip_inicio, hip_fin in aristas:
            mapa.setdefault(hip_inicio, nombre)
            mapa.setdefault(hip_fin, nombre)
    return mapa


class MotorAstronomico:
    """Servicio que calcula el estado de la bóveda celeste en un instante."""

    def __init__(self, repositorio: RepositorioCatalogos) -> None:
        """Inicializar el motor con los catálogos cargados en memoria.

        Args:
            repositorio: Instancia de RepositorioCatalogos ya inicializada.
        """
        self.repositorio = repositorio
        self._estrella_constelacion = _mapear_estrellas_constelacion(
            repositorio
        )

    def _validar_parametros(
        self, latitud: float, longitud: float, magnitud_maxima: float
    ) -> None:
        """Validar rangos de coordenadas geográficas y magnitud límite.

        Args:
            latitud: Latitud geográfica en grados (-90 a 90).
            longitud: Longitud geográfica en grados (-180 a 180).
            magnitud_maxima: Magnitud límite de estrellas a incluir.

        Raises:
            CalculoAstronomicoError: Si algún parámetro está fuera de rango.
        """
        if not (-90.0 <= latitud <= 90.0 and -180.0 <= longitud <= 180.0):
            raise CalculoAstronomicoError(
                "Las coordenadas geográficas están fuera de rango válido."
            )
        fuera_de_rango = not (
            MAGNITUD_MINIMA_PERMITIDA
            <= magnitud_maxima
            <= MAGNITUD_MAXIMA_PERMITIDA
        )
        if fuera_de_rango:
            raise CalculoAstronomicoError(
                "La magnitud máxima debe estar entre "
                f"{MAGNITUD_MINIMA_PERMITIDA} y {MAGNITUD_MAXIMA_PERMITIDA}."
            )

    def _crear_observador(self, latitud: float, longitud: float) -> Any:
        """Crear un observador topocéntrico sobre la superficie terrestre.

        Args:
            latitud: Latitud en grados decimales (-90 a 90).
            longitud: Longitud en grados decimales (-180 a 180).

        Returns:
            Objeto vector de Skyfield para el punto de observación.
        """
        tierra = self.repositorio.efemerides["earth"]
        return tierra + wgs84.latlon(latitud, longitud)

    def _calcular_posiciones_estrellas(
        self, observador: Any, tiempo: Any
    ) -> dict[int, tuple[float, float]]:
        """Calcular Altitud y Azimut vectorizados para todo el catálogo.

        Args:
            observador: Punto de observación en la Tierra.
            tiempo: Instante astronómico de Skyfield.

        Returns:
            Diccionario {hip_id: (altitud_grados, azimut_grados)}.
        """
        tabla = self.repositorio.estrellas_df
        estrellas_sky = Star(
            ra_hours=tabla["ra_hours"].to_numpy(),
            dec_degrees=tabla["dec_degrees"].to_numpy(),
        )
        aparente = observador.at(tiempo).observe(estrellas_sky).apparent()
        altitudes, azimuts, _ = aparente.altaz()

        hips = tabla.index.to_numpy()
        alt_arr = np.asarray(altitudes.degrees, dtype=float)
        az_arr = np.asarray(azimuts.degrees, dtype=float)
        return {
            int(hip): (float(alt), float(az))
            for hip, alt, az in zip(hips, alt_arr, az_arr, strict=True)
        }

    def _construir_estrellas(
        self,
        posiciones: dict[int, tuple[float, float]],
        magnitud_maxima: float,
    ) -> list[Estrella]:
        """Filtrar y serializar las estrellas visibles sobre el horizonte.

        Args:
            posiciones: Mapa {hip_id: (altitud, azimut)}.
            magnitud_maxima: Límite superior de magnitud aparente.

        Returns:
            Lista de estrellas visibles ordenadas de más brillante a tenue.
        """
        tabla = self.repositorio.estrellas_df
        filtradas = tabla[tabla["magnitude"] <= magnitud_maxima].sort_values(
            by="magnitude"
        )
        estrellas: list[Estrella] = []

        for hip_id, fila in filtradas.iterrows():
            hip_int = int(hip_id)
            altitud, azimut = posiciones[hip_int]
            if altitud < ALTITUD_MINIMA_GRADOS:
                continue
            estrellas.append(
                Estrella(
                    hip_id=hip_int,
                    nombre=self.repositorio.nombres_estrellas.get(hip_int),
                    constelacion=self._estrella_constelacion.get(hip_int),
                    magnitud=round(float(fila["magnitude"]), 2),
                    color=color_por_indice_bv(fila.get("bv")),
                    altitud=round(altitud, 3),
                    azimut=round(azimut, 3),
                    ascension_recta=formatear_ra(float(fila["ra_hours"])),
                    declinacion=formatear_dec(float(fila["dec_degrees"])),
                )
            )
        return estrellas

    def _calcular_cuerpos_solares(
        self, observador: Any, tiempo: Any
    ) -> list[CuerpoSolar]:
        """Calcular posición y visibilidad del Sol, la Luna y los planetas.

        Args:
            observador: Punto de observación en la Tierra.
            tiempo: Instante astronómico de Skyfield.

        Returns:
            Lista con los cuerpos del sistema solar y sus coordenadas.
        """
        cuerpos: list[CuerpoSolar] = []
        efemerides = self.repositorio.efemerides

        for clave, meta in CUERPOS_SOLARES.items():
            aparente = observador.at(tiempo).observe(efemerides[clave])
            aparente = aparente.apparent()
            altitud, azimut, distancia = aparente.altaz()
            ra, dec, _ = aparente.radec()
            alt_deg = float(altitud.degrees)

            cuerpos.append(
                CuerpoSolar(
                    id=clave.split()[0],
                    nombre=meta["nombre"],
                    tipo=meta["tipo"],
                    color=meta["color"],
                    altitud=round(alt_deg, 3),
                    azimut=round(float(azimut.degrees), 3),
                    ascension_recta=formatear_ra(float(ra.hours)),
                    declinacion=formatear_dec(float(dec.degrees)),
                    distancia_ua=round(float(distancia.au), 4),
                    magnitud=_calcular_magnitud_cuerpo(clave, aparente),
                    visible=alt_deg >= 0.0,
                )
            )
        return cuerpos

    def _calcular_cielo_profundo(
        self, observador: Any, tiempo: Any
    ) -> list[ObjetoCieloProfundo]:
        """Calcular la posición de nebulosas, galaxias y cúmulos visibles.

        Args:
            observador: Punto de observación en la Tierra.
            tiempo: Instante astronómico de Skyfield.

        Returns:
            Lista de objetos de cielo profundo sobre el límite de altitud.
        """
        objetos: list[ObjetoCieloProfundo] = []

        for item in self.repositorio.cielo_profundo:
            astro = Star(
                ra_hours=item.ra_horas,
                dec_degrees=item.dec_grados,
            )
            aparente = observador.at(tiempo).observe(astro).apparent()
            altitud, azimut, _ = aparente.altaz()
            alt_deg = float(altitud.degrees)

            if alt_deg < ALTITUD_MINIMA_GRADOS:
                continue

            objetos.append(
                ObjetoCieloProfundo(
                    codigo=item.codigo,
                    nombre=item.nombre,
                    tipo=item.tipo,
                    constelacion=item.constelacion,
                    magnitud=item.magnitud,
                    distancia_al=item.distancia_al,
                    descripcion=item.descripcion,
                    altitud=round(alt_deg, 3),
                    azimut=round(float(azimut.degrees), 3),
                    ascension_recta=formatear_ra(item.ra_horas),
                    declinacion=formatear_dec(item.dec_grados),
                )
            )
        return objetos

    def _construir_constelaciones(
        self, posiciones: dict[int, tuple[float, float]]
    ) -> list[Constelacion]:
        """Construir los segmentos y centros de constelaciones visibles.

        Args:
            posiciones: Mapa {hip_id: (altitud, azimut)}.

        Returns:
            Lista de constelaciones con al menos un segmento visible.
        """
        constelaciones: list[Constelacion] = []

        for codigo, aristas in self.repositorio.lineas_constelaciones:
            segmentos: list[SegmentoConstelacion] = []
            altitudes_visibles: list[float] = []
            azimuts_visibles: list[float] = []

            for hip_inicio, hip_fin in aristas:
                if hip_inicio not in posiciones or hip_fin not in posiciones:
                    continue
                alt_ini, az_ini = posiciones[hip_inicio]
                alt_fin, az_fin = posiciones[hip_fin]
                if (
                    alt_ini < ALTITUD_MINIMA_GRADOS
                    and alt_fin < ALTITUD_MINIMA_GRADOS
                ):
                    continue

                segmentos.append(
                    SegmentoConstelacion(
                        hip_inicio=hip_inicio,
                        hip_fin=hip_fin,
                        alt_inicio=round(alt_ini, 3),
                        az_inicio=round(az_ini, 3),
                        alt_fin=round(alt_fin, 3),
                        az_fin=round(az_fin, 3),
                    )
                )
                altitudes_visibles.extend([alt_ini, alt_fin])
                azimuts_visibles.extend([az_ini, az_fin])

            if not segmentos:
                continue

            nombre = self.repositorio.nombres_constelaciones.get(
                codigo, codigo
            )
            constelaciones.append(
                Constelacion(
                    codigo=codigo,
                    nombre=nombre,
                    alt_centro=round(
                        sum(altitudes_visibles) / len(altitudes_visibles), 3
                    ),
                    az_centro=round(
                        promedio_circular_grados(azimuts_visibles), 3
                    ),
                    segmentos=segmentos,
                )
            )
        return constelaciones

    def calcular_cielo(
        self,
        fecha: datetime,
        latitud: float,
        longitud: float,
        magnitud_maxima: float = MAGNITUD_MAXIMA_DEFECTO,
    ) -> RespuestaCielo:
        """Calcular el estado completo de la bóveda celeste.

        Args:
            fecha: Fecha y hora de observación.
            latitud: Latitud geográfica del observador (-90 a 90).
            longitud: Longitud geográfica del observador (-180 a 180).
            magnitud_maxima: Magnitud límite de estrellas a incluir.

        Returns:
            Objeto RespuestaCielo con estrellas, planetas, constelaciones
            y objetos de cielo profundo visibles.

        Raises:
            CalculoAstronomicoError: Si los parámetros son inválidos o
                falla el cálculo astronómico.
        """
        self._validar_parametros(latitud, longitud, magnitud_maxima)
        fecha_utc = normalizar_fecha_utc(fecha)
        try:
            tiempo = self.repositorio.escala_tiempo.from_datetime(fecha_utc)
            observador = self._crear_observador(latitud, longitud)
            posiciones = self._calcular_posiciones_estrellas(
                observador, tiempo
            )
            estrellas = self._construir_estrellas(posiciones, magnitud_maxima)
            cuerpos = self._calcular_cuerpos_solares(observador, tiempo)
            cielo_profundo = self._calcular_cielo_profundo(observador, tiempo)
            constelaciones = self._construir_constelaciones(posiciones)
        except CalculoAstronomicoError:
            raise
        except Exception as error:
            logger.exception("Error inesperado al calcular la bóveda celeste")
            raise CalculoAstronomicoError(
                f"Error al calcular la bóveda celeste: {error}"
            ) from error

        return RespuestaCielo(
            fecha_utc=fecha_utc,
            latitud=round(latitud, 4),
            longitud=round(longitud, 4),
            magnitud_maxima=magnitud_maxima,
            total_estrellas=len(estrellas),
            estrellas=estrellas,
            cuerpos_solares=cuerpos,
            cielo_profundo=cielo_profundo,
            constelaciones=constelaciones,
        )
