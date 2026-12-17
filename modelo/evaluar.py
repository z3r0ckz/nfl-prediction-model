"""Mide el error temporada por temporada, entrenando solo con las anteriores.

Uso: python -m modelo.evaluar
"""
import json

import numpy as np
import pandas as pd

from . import config, tabla
from .modelos import MODELOS, prob_mas_de, utilizables

LINEAS = [199.5, 224.5, 249.5, 274.5]


def probar(t: pd.DataFrame) -> pd.DataFrame:
    """Pronósticos fuera de muestra: un renglón por partido, modelo y línea."""
    t = utilizables(t[t["jugado"]])
    partes = []
    for anio in sorted(t.loc[t["temporada"] >= config.PRIMERA_PRUEBA, "temporada"].unique()):
        antes, prueba = t[t["temporada"] < anio], t[t["temporada"] == anio]
        for nombre, clase in MODELOS.items():
            m = clase().ajustar(antes)
            errores = antes["yardas"].to_numpy(float) - m.predecir(antes)
            pred = m.predecir(prueba)
            for linea in LINEAS:
                partes.append(pd.DataFrame({
                    "temporada": anio, "modelo": nombre, "linea": linea,
                    "pred": pred, "yardas": prueba["yardas"].to_numpy(float),
                    "prob": prob_mas_de(pred, linea, errores),
                }))
    r = pd.concat(partes, ignore_index=True)
    r["paso"] = (r["yardas"] > r["linea"]).astype(int)
    return r


def resumir(r: pd.DataFrame) -> dict:
    unicos = r[r["linea"] == LINEAS[0]]
    error = (unicos["yardas"] - unicos["pred"]).abs()
    mae = error.groupby(unicos["modelo"]).mean()
    por_anio = error.groupby([unicos["temporada"], unicos["modelo"]]).mean().unstack()
    brier = ((r["prob"] - r["paso"]) ** 2).groupby(r["modelo"]).mean()

    mejor = r[r["modelo"] == "lineal"]
    cortes = pd.cut(mejor["prob"], np.arange(0, 1.01, 0.1))
    cal = mejor.groupby(cortes, observed=True).agg(
        dijo=("prob", "mean"), paso=("paso", "mean"), casos=("paso", "size"))
    return {
        "partidos": int(len(unicos) / unicos["modelo"].nunique()),
        "mae": mae.round(2).to_dict(),
        "brier": brier.round(4).to_dict(),
        "mae_por_temporada": {int(k): v for k, v in por_anio.round(2).to_dict("index").items()},
        "calibracion_lineal": cal.round(3).to_dict("records"),
    }


def main() -> None:
    try:
        res = resumir(probar(tabla.leer()))
    except config.ErrorUsuario as e:
        raise SystemExit(str(e))
    (config.SALIDA / "evaluacion.json").write_text(
        json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Partidos de prueba: {res['partidos']}\n")
    print(f"{'modelo':<8}{'error medio (yds)':>19}{'Brier':>9}")
    for m in MODELOS:
        print(f"{m:<8}{res['mae'][m]:>19.1f}{res['brier'][m]:>9.4f}")
    print("\nError medio por temporada")
    print(pd.DataFrame(res["mae_por_temporada"]).T[list(MODELOS)].to_string())
    print("\nCalibración del lineal (dijo vs. pasó)")
    for c in res["calibracion_lineal"]:
        print(f"  {c['dijo']:>6.0%}  {c['paso']:>6.0%}   {c['casos']} casos")


if __name__ == "__main__":
    main()
