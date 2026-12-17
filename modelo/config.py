"""Rutas y parámetros del proyecto."""
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CRUDOS = RAIZ / "datos" / "crudos"
SALIDA = RAIZ / "datos" / "salida"
TABLA = SALIDA / "tabla_qb.parquet"

URL_BASE = "https://github.com/nflverse/nflverse-data/releases/download"
REGISTRO = RAIZ / "registro" / "lineas.db"  # fuera de datos/: no se puede regenerar
WEB = RAIZ / "web" / "publico"

PRIMERA_TEMPORADA = 2018
PRIMERA_PRUEBA = 2023  # todo lo anterior solo sirve para entrenar

VENTANA = 8  # partidos recientes que se promedian
PESO_LIGA = 4  # partidos "imaginarios" con el promedio de la liga

# Franquicias que cambiaron de sede: se usa siempre la clave actual.
EQUIPOS = {"OAK": "LV", "SD": "LAC", "STL": "LA", "LAR": "LA"}


class ErrorUsuario(Exception):
    """Algo que la persona puede corregir; se muestra sin traza."""


class SinJornada(ErrorUsuario):
    """No quedan partidos por jugar: normal fuera de temporada."""


def temporada_actual(hoy: date | None = None) -> int:
    """La temporada lleva el año en que empieza; enero y febrero son de la anterior."""
    hoy = hoy or date.today()
    return hoy.year if hoy.month >= 9 else hoy.year - 1
