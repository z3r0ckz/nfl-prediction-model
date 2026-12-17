"""Pronostica la próxima jornada y deja un JSON para la web.

Uso:
  python -m modelo.pronosticar
  python -m modelo.pronosticar --jugador "Brock Purdy" --linea 267.5 --momio -112
"""
import argparse
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import config, tabla
from .modelos import MODELOS, momio_a_prob, prob_mas_de, utilizables

ESCALERA = [174.5, 199.5, 224.5, 249.5, 274.5, 299.5]


def proxima_jornada(t: pd.DataFrame) -> pd.DataFrame:
    pendientes = t[~t["jugado"]]
    if pendientes.empty:
        raise config.SinJornada("No hay partidos por jugar en los datos descargados.")
    primero = pendientes.sort_values("fecha").iloc[0]
    return pendientes[(pendientes["temporada"] == primero["temporada"])
                      & (pendientes["semana"] == primero["semana"])]


def preparar(t: pd.DataFrame, nombre: str):
    """Entrena con todo lo jugado y devuelve jornada, pronósticos y errores."""
    jugados = utilizables(t[t["jugado"]])
    jornada = utilizables(proxima_jornada(t))
    m = MODELOS[nombre]().ajustar(jugados)
    errores = jugados["yardas"].to_numpy(float) - m.predecir(jugados)
    return jornada, m.predecir(jornada), errores


def a_json(jornada: pd.DataFrame, pred: np.ndarray, errores: np.ndarray, nombre: str) -> dict:
    p10, p50, p90 = np.percentile(errores, [10, 50, 90])
    return {
        "version": 2,
        "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "modelo": nombre,
        "temporada": int(jornada["temporada"].iloc[0]),
        "semana": int(jornada["semana"].iloc[0]),
        "pronosticos": [{
            "partidoId": f.game_id,
            "fecha": f.fecha.date().isoformat(),
            "inicio": f.inicio.isoformat(),
            "qbId": f.qb_id,
            "qb": f.qb,
            "equipo": f.equipo,
            "rival": f.rival,
            "local": bool(f.local),
            "partidosPrevios": int(f.partidos_previos),
            "yardasEsperadas": round(float(y), 1),
            "rango80": [round(max(0.0, float(y + p10)), 1), round(float(y + p90), 1)],
            "mediana": round(float(y + p50), 1),
            "probMasDe": [{"linea": l, "prob": round(float(prob_mas_de([y], l, errores)[0]), 3)}
                          for l in ESCALERA],
        } for f, y in zip(jornada.itertuples(), pred)],
    }


def guardar(nombre: str = "lineal") -> dict:
    datos = a_json(*preparar(tabla.leer(), nombre), nombre)
    destino = config.SALIDA / "pronosticos.json"
    destino.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    return datos


def correr() -> None:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modelo", choices=list(MODELOS), default="lineal")
    p.add_argument("--jugador")
    p.add_argument("--linea", type=float)
    p.add_argument("--momio", type=float, help="momio americano de 'Más de'")
    a = p.parse_args()
    if a.jugador and a.linea is None:
        p.error("--jugador necesita --linea")

    if a.jugador:
        jornada, pred, errores = preparar(tabla.leer(), a.modelo)
        es = jornada["qb"].str.contains(a.jugador, case=False, regex=False).to_numpy()
        if es.sum() != 1:
            raise config.ErrorUsuario(f"Encontré {es.sum()} QB con '{a.jugador}' en la próxima jornada.")
        prob = float(prob_mas_de(pred[es], a.linea, errores)[0])
        print(f"{jornada.loc[es, 'qb'].iloc[0]}: {pred[es][0]:.0f} yardas esperadas")
        print(f"Más de {a.linea}: {prob:.1%}")
        if a.momio is not None:
            tablas = momio_a_prob(a.momio)
            print(f"Con {a.momio:+.0f} necesitas {tablas:.1%} para salir tablas "
                  f"(diferencia {100 * (prob - tablas):+.1f} puntos)")
            print("Ojo: una diferencia no demuestra ventaja; falta probarlo contra líneas reales.")
        return

    datos = guardar(a.modelo)
    print(f"Semana {datos['semana']} de {datos['temporada']}")
    for q in sorted(datos["pronosticos"], key=lambda q: -q["yardasEsperadas"]):
        print(f"  {q['qb']:<22}{q['equipo']:>4} vs {q['rival']:<4}{q['yardasEsperadas']:>6.0f} yds"
              f"   (80%: {q['rango80'][0]:.0f} a {q['rango80'][1]:.0f})")


def main() -> None:
    try:
        correr()
    except config.ErrorUsuario as e:
        raise SystemExit(str(e))


if __name__ == "__main__":
    main()
