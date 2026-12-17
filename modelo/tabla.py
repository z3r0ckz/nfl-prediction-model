"""Arma la tabla: una fila por quarterback titular y partido.

Regla principal: las variables de un partido solo usan partidos ANTERIORES.
Por eso cada promedio lleva shift(1).

Uso: python -m modelo.tabla
"""
import pandas as pd

from . import config


def partidos_por_equipo(juegos: pd.DataFrame) -> pd.DataFrame:
    """Convierte cada partido en dos filas, una por equipo."""
    filas = []
    # nflverse publica la hora del Este; se guarda en UTC.
    inicio = (pd.to_datetime(juegos["gameday"] + " " + juegos["gametime"])
              .dt.tz_localize("America/New_York").dt.tz_convert("UTC"))
    for lado, rival, signo in (("home", "away", 1), ("away", "home", -1)):
        filas.append(pd.DataFrame({
            "game_id": juegos["game_id"],
            "temporada": juegos["season"],
            "semana": juegos["week"],
            "fecha": pd.to_datetime(juegos["gameday"]),
            "inicio": inicio,
            "qb_id": juegos[f"{lado}_qb_id"],
            "qb": juegos[f"{lado}_qb_name"],
            "equipo": juegos[f"{lado}_team"].replace(config.EQUIPOS),
            "rival": juegos[f"{rival}_team"].replace(config.EQUIPOS),
            "local": int(lado == "home"),
            # En nflverse, spread_line positivo = favorito el local.
            "favorito_por": signo * juegos["spread_line"],
            "total_linea": juegos["total_line"],
            "techo": juegos["roof"].isin(["dome", "closed"]).astype(int),
            "jugado": juegos["home_score"].notna(),
        }))
    return pd.concat(filas, ignore_index=True)


def media_previa(serie: pd.Series, grupos: pd.Series, liga: pd.Series) -> pd.Series:
    """Media de los últimos partidos previos, acercada a la liga si hay pocos."""
    previos = serie.groupby(grupos).shift(1).groupby(grupos)
    suma = previos.rolling(config.VENTANA, min_periods=1).sum().droplevel(0)
    n = previos.rolling(config.VENTANA, min_periods=1).count().droplevel(0)
    suma, n = suma.reindex(serie.index).fillna(0), n.reindex(serie.index).fillna(0)
    return (suma + config.PESO_LIGA * liga) / (n + config.PESO_LIGA)


def construir(juegos: pd.DataFrame, stats: pd.DataFrame) -> pd.DataFrame:
    juegos = juegos[juegos["season"] >= config.PRIMERA_TEMPORADA]
    base = partidos_por_equipo(juegos)
    base = base[base["qb_id"].notna()]  # semanas futuras aún sin titular publicado

    pases = stats.loc[stats["attempts"] > 0,
                      ["game_id", "player_id", "attempts", "passing_yards"]]
    pases = pases.rename(columns={"player_id": "qb_id", "attempts": "intentos",
                                  "passing_yards": "yardas"})
    t = base.merge(pases, on=["game_id", "qb_id"], how="left", validate="one_to_one")

    # Lo que permite una defensa suma a todos los que lanzaron, no solo al titular.
    por_equipo = (stats.assign(equipo=stats["team"].replace(config.EQUIPOS))
                  .groupby(["game_id", "equipo"], as_index=False)["passing_yards"].sum()
                  .rename(columns={"passing_yards": "yardas_equipo"}))
    t = t.merge(por_equipo, on=["game_id", "equipo"], how="left", validate="one_to_one")

    # Partidos jugados sin estadística del titular no sirven para entrenar.
    t = t[~(t["jugado"] & t["yardas"].isna())]
    t = t.sort_values(["fecha", "game_id", "local"]).reset_index(drop=True)

    # Promedio de la liga hasta el día anterior (últimos ~300 titulares).
    for origen, destino in (("yardas", "liga_yardas"), ("yardas_equipo", "liga_equipo")):
        dia = t.groupby("fecha")[origen].agg(["sum", "count"])
        ventana = dia.rolling(60, min_periods=1).sum().shift(1)
        t[destino] = t["fecha"].map(ventana["sum"] / ventana["count"])

    t["qb_previo"] = media_previa(t["yardas"], t["qb_id"], t["liga_yardas"])
    t["rival_permite"] = media_previa(t["yardas_equipo"], t["rival"], t["liga_equipo"])
    t["rival_dif"] = t["rival_permite"] - t["liga_equipo"]
    t["partidos_previos"] = t.groupby("qb_id").cumcount()
    return t


def cargar() -> pd.DataFrame:
    juegos = pd.read_parquet(config.CRUDOS / "games.parquet")
    archivos = sorted(config.CRUDOS.glob("stats_*.parquet"))
    if not archivos:
        raise config.ErrorUsuario("Faltan datos. Corre: python -m modelo.actualizar")
    columnas = ["game_id", "player_id", "team", "attempts", "passing_yards"]
    stats = pd.concat([pd.read_parquet(a, columns=columnas) for a in archivos])
    return construir(juegos, stats)


def guardar() -> None:
    t = cargar()
    config.SALIDA.mkdir(parents=True, exist_ok=True)
    t.to_parquet(config.TABLA, index=False)
    print(f"{int(t['jugado'].sum())} partidos de QB jugados, "
          f"{int((~t['jugado']).sum())} por jugar -> {config.TABLA}")


def leer() -> pd.DataFrame:
    if not config.TABLA.exists():
        raise config.ErrorUsuario("Faltan datos. Corre: python -m modelo.actualizar")
    return pd.read_parquet(config.TABLA)


def main() -> None:
    try:
        guardar()
    except config.ErrorUsuario as e:
        raise SystemExit(str(e))


if __name__ == "__main__":
    main()
