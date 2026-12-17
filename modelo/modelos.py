"""Los tres pronósticos que se comparan, y cómo pasar de yardas a probabilidad."""
import numpy as np
import pandas as pd

VARIABLES = ["qb_previo", "rival_dif", "favorito_por", "total_linea", "local", "techo"]


class Liga:
    """Piso mínimo: a todos les toca el promedio de la liga."""
    nombre = "liga"

    def ajustar(self, t: pd.DataFrame) -> "Liga":
        return self

    def predecir(self, t: pd.DataFrame) -> np.ndarray:
        return t["liga_yardas"].to_numpy(float)


class Base(Liga):
    """Modelo base: promedio reciente del QB, acercado a la liga."""
    nombre = "base"

    def predecir(self, t: pd.DataFrame) -> np.ndarray:
        return t["qb_previo"].to_numpy(float)


class Lineal(Liga):
    """Mínimos cuadrados con rival, líneas del partido, localía y techo."""
    nombre = "lineal"

    def _x(self, t: pd.DataFrame) -> np.ndarray:
        return np.column_stack([np.ones(len(t)), t[VARIABLES].to_numpy(float)])

    def ajustar(self, t: pd.DataFrame) -> "Lineal":
        self.coef = np.linalg.lstsq(self._x(t), t["yardas"].to_numpy(float), rcond=None)[0]
        return self

    def predecir(self, t: pd.DataFrame) -> np.ndarray:
        return self._x(t) @ self.coef


MODELOS = {m.nombre: m for m in (Liga, Base, Lineal)}


def utilizables(t: pd.DataFrame) -> pd.DataFrame:
    """Filas con todas las variables disponibles antes del partido."""
    return t.dropna(subset=["liga_yardas", *VARIABLES])


def prob_mas_de(prediccion: np.ndarray, linea: float, errores: np.ndarray) -> np.ndarray:
    """P(yardas > línea): cuántos errores pasados alcanzarían para superarla."""
    orden = np.sort(errores)
    faltan = linea - np.asarray(prediccion, float)
    return 1 - np.searchsorted(orden, faltan, side="right") / len(orden)


def momio_a_prob(momio: float) -> float:
    """Porcentaje de aciertos necesario para salir tablas con un momio americano."""
    if abs(momio) < 100:
        raise ValueError("Un momio americano es de +100 o más, o de -100 o menos")
    return 100 / (momio + 100) if momio > 0 else -momio / (-momio + 100)
