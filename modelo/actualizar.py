"""Todo lo de cada semana en un paso: descarga, tabla, pronósticos y resultados.

Uso: python -m modelo.actualizar
"""
import urllib.error

from . import descargar, pronosticar, registro, tabla
from .config import ErrorUsuario, SinJornada


def actualizar() -> None:
    try:
        descargar.descargar()
    except (urllib.error.URLError, TimeoutError) as e:
        raise ErrorUsuario(f"No se pudo descargar de nflverse. Revisa tu conexión. ({e})")
    tabla.guardar()
    print(f"Registro: {registro.liquidar()} líneas con resultado")
    datos = pronosticar.guardar()
    print(f"Pronósticos: semana {datos['semana']} de {datos['temporada']}")


def main() -> None:
    try:
        actualizar()
    except SinJornada as e:
        print(e)  # los datos sí se actualizaron; no es una falla
    except ErrorUsuario as e:
        raise SystemExit(str(e))


if __name__ == "__main__":
    main()
