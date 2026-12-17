from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from modelo import config, registro
from modelo.config import ErrorUsuario

INICIO = datetime(2026, 12, 18, 1, 15, tzinfo=timezone.utc)
ANTES = INICIO - timedelta(hours=5)
PREP = (pd.DataFrame([{"game_id": "g1", "qb_id": "a", "qb": "A", "equipo": "SF", "rival": "LAC",
                       "temporada": 2026, "semana": 15, "inicio": pd.Timestamp(INICIO)}]),
        np.array([270.0]), np.array([-30.0, -10.0, 0.0, 10.0, 30.0]))


@pytest.fixture(autouse=True)
def base_temporal(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REGISTRO", tmp_path / "r" / "lineas.db")


def agregar(linea=263.5, mas=-110, menos=-110, casa="Playdoit", momento=ANTES):
    return registro.agregar(PREP, "g1", "a", casa, linea, mas, menos, momento)


def stats(yardas, qb="a", partido="g1"):
    return pd.DataFrame([{"game_id": partido, "player_id": qb, "attempts": 30,
                          "passing_yards": yardas}])


def test_guarda_el_pronostico_congelado():
    agregar()
    x = registro.leer()["lineas"][0]
    assert (x["probMas"], x["yardasEsperadas"], x["lado"]) == (0.6, 270, "mas")
    assert x["estado"] == "pendiente"


def test_nada_despues_del_inicio():
    with pytest.raises(ErrorUsuario, match="ya empezó"):
        agregar(momento=INICIO)
    id_ = agregar()
    with pytest.raises(ErrorUsuario, match="ya empezó"):
        registro.borrar(id_, INICIO)
    registro.borrar(id_, ANTES)
    assert registro.leer()["lineas"] == []


@pytest.mark.parametrize("datos", [
    {"linea": 263}, {"linea": float("nan")}, {"linea": -1.5}, {"mas": 50},
    {"mas": 110, "menos": 110}, {"casa": "  "}])
def test_rechaza_capturas_malas(datos):
    with pytest.raises(ErrorUsuario):
        agregar(**datos)


def test_resumen_a_mano():
    agregar()                                          # cuenta: modelo 60%, mercado 50%
    agregar(linea=267.5, casa="playdoit", momento=ANTES + timedelta(hours=1))
    registro.liquidar(stats(265))
    d = registro.leer()
    r = d["resumen"]
    assert [x["primera"] for x in d["lineas"]] == [False, True]
    assert r["cerradas"] == 1
    assert r["brierModelo"] == pytest.approx(0.16)
    assert r["brierMercado"] == pytest.approx(0.25)
    assert r["simuladas"] == {"total": 1, "ganadas": 1, "unidades": pytest.approx(100 / 110)}
    assert r["movimiento"] == {"total": 1, "yardas": 4}


def test_lado_menos():
    agregar(linea=285.5, mas=-110, menos=-110)         # modelo: más 20%
    registro.liquidar(stats(300))
    r = registro.leer()["resumen"]
    assert r["simuladas"] == {"total": 1, "ganadas": 0, "unidades": -1}


def test_sin_publicar_y_anulada():
    agregar()
    assert registro.liquidar(stats(200, partido="otro")) == 0
    assert registro.leer()["lineas"][0]["estado"] == "pendiente"
    registro.liquidar(stats(200, qb="suplente"))
    assert registro.leer()["lineas"][0]["estado"] == "anulada"
    assert registro.leer()["resumen"]["cerradas"] == 0
