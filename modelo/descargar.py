"""Descarga calendario y estadísticas semanales de nflverse.

Uso: python -m modelo.descargar [--forzar]
"""
import argparse
import shutil
import urllib.request
from pathlib import Path

from . import config


def bajar(ruta_remota: str, destino: Path) -> None:
    """Baja a un temporal y renombra, para no dejar archivos a medias."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".tmp")
    with urllib.request.urlopen(f"{config.URL_BASE}/{ruta_remota}", timeout=60) as r:
        with temporal.open("wb") as f:
            shutil.copyfileobj(r, f)
    temporal.replace(destino)


def descargar(forzar: bool = False) -> None:
    actual = config.temporada_actual()
    # El calendario y la temporada en curso cambian cada semana: siempre se bajan.
    bajar("schedules/games.parquet", config.CRUDOS / "games.parquet")
    print("Calendario: listo")
    for anio in range(config.PRIMERA_TEMPORADA, actual + 1):
        destino = config.CRUDOS / f"stats_{anio}.parquet"
        if destino.exists() and anio < actual and not forzar:
            print(f"{anio}: ya estaba")
            continue
        bajar(f"stats_player/stats_player_week_{anio}.parquet", destino)
        print(f"{anio}: listo")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--forzar", action="store_true", help="vuelve a bajar todo")
    descargar(p.parse_args().forzar)


if __name__ == "__main__":
    main()
