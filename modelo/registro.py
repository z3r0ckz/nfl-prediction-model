"""Registro de líneas: guarda lo que ofrecía la casa junto a lo que decía el modelo.

Reglas:
- Solo se guarda antes de que empiece el partido.
- El pronóstico queda congelado: si el modelo cambia después, el registro no.
- Se evalúa la primera captura; las siguientes sirven para ver cómo se movió la línea.

Uso:
  python -m modelo.registro agregar --jugador "Brock Purdy" --linea 263.5 --mas -112 --menos -112
  python -m modelo.registro ver
  python -m modelo.registro borrar 3
"""
import argparse
import math
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

import pandas as pd

from . import config, tabla
from .config import ErrorUsuario
from .modelos import momio_a_prob, prob_mas_de
from .pronosticar import preparar

META = 200  # con menos líneas cerradas, el resultado dice poco
MODELO = "lineal"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS lineas (
    id INTEGER PRIMARY KEY,
    capturada TEXT NOT NULL,
    temporada INTEGER NOT NULL,
    semana INTEGER NOT NULL,
    partido_id TEXT NOT NULL,
    inicio TEXT NOT NULL,
    qb_id TEXT NOT NULL,
    qb TEXT NOT NULL,
    equipo TEXT NOT NULL,
    rival TEXT NOT NULL,
    casa TEXT NOT NULL,
    linea REAL NOT NULL,
    momio_mas REAL NOT NULL,
    momio_menos REAL NOT NULL,
    modelo TEXT NOT NULL,
    yardas_esperadas REAL NOT NULL,
    prob_mas REAL NOT NULL,
    estado TEXT NOT NULL DEFAULT 'pendiente',
    yardas REAL
)"""


def ahora() -> datetime:
    return datetime.now(timezone.utc)


def abrir() -> sqlite3.Connection:
    config.REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.REGISTRO)
    con.row_factory = sqlite3.Row
    con.execute(ESQUEMA)
    return con


def ganancia(momio: float) -> float:
    """Unidades netas que paga un acierto por cada unidad apostada."""
    return momio / 100 if momio > 0 else 100 / -momio


def validar(linea: float, momio_mas: float, momio_menos: float) -> None:
    if not all(math.isfinite(x) for x in (linea, momio_mas, momio_menos)):
        raise ErrorUsuario("La línea y los momios deben ser números.")
    if not 0 < linea < 700 or linea % 1 != 0.5:
        raise ErrorUsuario("La línea debe terminar en .5, por ejemplo 263.5.")
    if min(abs(momio_mas), abs(momio_menos)) < 100:
        raise ErrorUsuario("Cada momio debe ser +100 o más, o -100 o menos.")
    if momio_a_prob(momio_mas) + momio_a_prob(momio_menos) < 1:
        raise ErrorUsuario("Esos dos momios juntos no dejan margen a la casa. Revisa los signos.")


def calcular(prob_mas: float, momio_mas: float, momio_menos: float) -> dict:
    """Compara el modelo con los momios de ambos lados."""
    t_mas, t_menos = momio_a_prob(momio_mas), momio_a_prob(momio_menos)
    valor = {"mas": prob_mas * (1 + ganancia(momio_mas)) - 1,
             "menos": (1 - prob_mas) * (1 + ganancia(momio_menos)) - 1}
    mejor = max(valor, key=valor.get)
    return {"probMas": prob_mas, "probMenos": 1 - prob_mas,
            "tablasMas": t_mas, "tablasMenos": t_menos,
            "mercadoMas": t_mas / (t_mas + t_menos), "margen": t_mas + t_menos - 1,
            "lado": mejor if valor[mejor] > 0 else None}


def pronostico(preparado, partido_id: str, qb_id: str, linea: float):
    """Fila del QB, yardas esperadas y probabilidad de superar la línea."""
    jornada, pred, errores = preparado
    es = ((jornada["game_id"] == partido_id) & (jornada["qb_id"] == qb_id)).to_numpy()
    if es.sum() != 1:
        raise ErrorUsuario("Ese QB ya no está en la próxima jornada. Actualiza los datos.")
    y = float(pred[es][0])
    return jornada[es].iloc[0], y, float(prob_mas_de([y], linea, errores)[0])


def agregar(preparado, partido_id: str, qb_id: str, casa: str, linea: float,
            momio_mas: float, momio_menos: float, momento: datetime | None = None) -> int:
    momento = momento or ahora()
    casa = casa.strip()
    if not casa or len(casa) > 40:
        raise ErrorUsuario("Escribe el nombre de la casa (hasta 40 letras).")
    validar(linea, momio_mas, momio_menos)
    f, y, prob = pronostico(preparado, partido_id, qb_id, linea)
    if momento >= f["inicio"]:
        raise ErrorUsuario("El partido ya empezó; esa línea ya no cuenta para el registro.")
    with closing(abrir()) as con, con:
        # Misma casa escrita distinto ("playdoit", "Playdoit") = misma casa.
        previa = con.execute("SELECT casa FROM lineas WHERE lower(casa) = lower(?) LIMIT 1",
                             (casa,)).fetchone()
        return con.execute(
            """INSERT INTO lineas (capturada, temporada, semana, partido_id, inicio, qb_id, qb,
               equipo, rival, casa, linea, momio_mas, momio_menos, modelo, yardas_esperadas,
               prob_mas) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (momento.isoformat(timespec="seconds"), int(f["temporada"]), int(f["semana"]),
             partido_id, f["inicio"].isoformat(), qb_id, f["qb"], f["equipo"], f["rival"],
             previa["casa"] if previa else casa, linea, momio_mas, momio_menos, MODELO, y,
             prob)).lastrowid


def borrar(id_: int, momento: datetime | None = None) -> None:
    """Corrige errores de captura. Ya iniciado el partido no se borra, para no maquillar."""
    with closing(abrir()) as con, con:
        f = con.execute("SELECT inicio FROM lineas WHERE id = ?", (id_,)).fetchone()
        if f is None:
            raise ErrorUsuario("Esa línea ya no existe.")
        if (momento or ahora()) >= datetime.fromisoformat(f["inicio"]):
            raise ErrorUsuario("El partido ya empezó; la línea se queda en el registro.")
        con.execute("DELETE FROM lineas WHERE id = ?", (id_,))


def liquidar(stats: pd.DataFrame | None = None) -> int:
    """Anota las yardas reales. Se repite cada vez, por si la NFL corrige estadísticas."""
    with closing(abrir()) as con, con:
        filas = con.execute("SELECT id, temporada, partido_id, qb_id FROM lineas").fetchall()
        if not filas:
            return 0
        if stats is None:
            columnas = ["game_id", "player_id", "attempts", "passing_yards"]
            rutas = [config.CRUDOS / f"stats_{a}.parquet" for a in {f["temporada"] for f in filas}]
            partes = [pd.read_parquet(r, columns=columnas) for r in rutas if r.exists()]
            if not partes:
                return 0
            stats = pd.concat(partes)
        publicados = set(stats["game_id"])
        lanzo = stats[stats["attempts"] > 0].set_index(["game_id", "player_id"])["passing_yards"]
        n = 0
        for f in filas:
            if f["partido_id"] not in publicados:
                continue  # el partido no se juega o nflverse aún no lo publica
            yardas = lanzo.get((f["partido_id"], f["qb_id"]))
            # Sin intentos de pase se anula, como suele hacer la casa si el QB no juega.
            con.execute("UPDATE lineas SET estado = ?, yardas = ? WHERE id = ?",
                        ("anulada", None, f["id"]) if yardas is None
                        else ("cerrada", float(yardas), f["id"]))
            n += 1
        return n


def leer() -> dict:
    with closing(abrir()) as con:
        filas = [dict(f) for f in con.execute("SELECT * FROM lineas ORDER BY capturada, id")]
    grupos: dict[tuple, list[dict]] = {}
    lineas = []
    for f in filas:
        grupo = grupos.setdefault((f["partido_id"], f["qb_id"], f["casa"]), [])
        linea = {
            "id": f["id"], "capturada": f["capturada"], "temporada": f["temporada"],
            "semana": f["semana"], "partidoId": f["partido_id"], "inicio": f["inicio"],
            "qbId": f["qb_id"], "qb": f["qb"], "equipo": f["equipo"], "rival": f["rival"],
            "casa": f["casa"], "linea": f["linea"], "momioMas": f["momio_mas"],
            "momioMenos": f["momio_menos"], "yardasEsperadas": f["yardas_esperadas"],
            "probMas": f["prob_mas"], "primera": not grupo, "estado": f["estado"],
            "yardas": f["yardas"],
            "lado": calcular(f["prob_mas"], f["momio_mas"], f["momio_menos"])["lado"],
        }
        grupo.append(linea)
        lineas.append(linea)
    return {"resumen": resumir(list(grupos.values())), "lineas": lineas[::-1]}


def resumir(grupos: list[list[dict]]) -> dict:
    modelo, mercado, unidades, movs = [], [], [], []
    for g in grupos:
        a, ultima = g[0], g[-1]
        signo = {"mas": 1, "menos": -1, None: 0}[a["lado"]]
        if len(g) > 1 and signo:
            movs.append(signo * (ultima["linea"] - a["linea"]))
        if a["estado"] != "cerrada":
            continue
        paso = a["yardas"] > a["linea"]
        c = calcular(a["probMas"], a["momioMas"], a["momioMenos"])
        modelo.append((c["probMas"] - paso) ** 2)
        mercado.append((c["mercadoMas"] - paso) ** 2)
        if signo:
            momio = a["momioMas"] if signo > 0 else a["momioMenos"]
            unidades.append(ganancia(momio) if paso == (signo > 0) else -1.0)

    def media(x):
        return sum(x) / len(x) if x else None

    return {"cerradas": len(modelo), "meta": META,
            "brierModelo": media(modelo), "brierMercado": media(mercado),
            "simuladas": {"total": len(unidades), "ganadas": sum(u > 0 for u in unidades),
                          "unidades": sum(unidades)},
            "movimiento": {"total": len(movs), "yardas": media(movs)}}


def correr() -> None:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="accion", required=True)
    n = sub.add_parser("agregar")
    n.add_argument("--jugador", required=True)
    n.add_argument("--linea", type=float, required=True)
    n.add_argument("--mas", type=float, required=True, help="momio de 'Más de'")
    n.add_argument("--menos", type=float, required=True, help="momio de 'Menos de'")
    n.add_argument("--casa", default="Playdoit")
    sub.add_parser("ver")
    sub.add_parser("borrar").add_argument("id", type=int)
    a = p.parse_args()

    if a.accion == "agregar":
        prep = preparar(tabla.leer(), MODELO)
        es = prep[0]["qb"].str.contains(a.jugador, case=False, regex=False)
        if es.sum() != 1:
            raise ErrorUsuario(f"Encontré {es.sum()} QB con '{a.jugador}' en la próxima jornada.")
        f = prep[0][es].iloc[0]
        id_ = agregar(prep, f["game_id"], f["qb_id"], a.casa, a.linea, a.mas, a.menos)
        print(f"Línea {id_} guardada: {f['qb']} {a.linea}")
    elif a.accion == "borrar":
        borrar(a.id)
        print(f"Línea {a.id} borrada")
    else:
        datos = leer()
        for x in datos["lineas"]:
            real = f"{x['yardas']:.0f} yds" if x["yardas"] is not None else x["estado"]
            print(f"{x['id']:>4}  S{x['semana']:<3}{x['qb']:<22}{x['linea']:>6}"
                  f"  modelo más {x['probMas']:.0%}  {real}")
        r = datos["resumen"]
        print(f"\n{r['cerradas']} de {r['meta']} líneas cerradas")


def main() -> None:
    try:
        correr()
    except ErrorUsuario as e:
        raise SystemExit(str(e))


if __name__ == "__main__":
    main()
