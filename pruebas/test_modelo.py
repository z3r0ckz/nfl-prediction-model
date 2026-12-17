from datetime import date

import numpy as np
import pandas as pd
import pytest

from modelo import config, tabla
from modelo.modelos import momio_a_prob, prob_mas_de
from modelo.pronosticar import proxima_jornada


def datos(n=12):
    """Dos equipos que juegan n veces, siempre con los mismos QB."""
    juegos = pd.DataFrame([{
        "game_id": f"g{i:02}", "season": 2024, "week": i + 1,
        "gameday": f"2024-09-{i + 1:02}", "gametime": "20:15", "home_team": "SF", "away_team": "OAK",
        "home_qb_id": "a", "home_qb_name": "A", "away_qb_id": "b", "away_qb_name": "B",
        "spread_line": 3.0, "total_line": 45.0, "roof": "outdoors", "home_score": 20.0,
    } for i in range(n)])
    stats = pd.DataFrame([
        {"game_id": f"g{i:02}", "player_id": q, "team": e, "attempts": 30,
         "passing_yards": y + 10 * i}
        for i in range(n) for q, e, y in (("a", "SF", 200), ("b", "LV", 250))])
    return juegos, stats


VARS = ["qb_previo", "rival_permite", "rival_dif", "liga_yardas"]


def test_no_usa_el_futuro():
    """Cambiar un partido no altera sus variables ni las de partidos anteriores."""
    juegos, stats = datos()
    antes = tabla.construir(juegos, stats)
    stats.loc[stats["game_id"] == "g06", "passing_yards"] = 900
    despues = tabla.construir(juegos, stats)
    hasta = antes["game_id"] <= "g06"
    pd.testing.assert_frame_equal(antes.loc[hasta, VARS], despues.loc[hasta, VARS])
    assert not np.allclose(antes.loc[~hasta, "qb_previo"], despues.loc[~hasta, "qb_previo"])


def test_promedio_a_mano():
    juegos, stats = datos(3)
    t = tabla.construir(juegos, stats).query("game_id == 'g02' and qb_id == 'a'").iloc[0]
    liga = (200 + 250 + 210 + 260) / 4
    assert t["liga_yardas"] == pytest.approx(liga)
    assert t["qb_previo"] == pytest.approx((200 + 210 + 4 * liga) / 6)
    assert t["rival_permite"] == pytest.approx((200 + 210 + 4 * liga) / 6)


def test_equipo_y_signo_de_la_linea():
    t = tabla.construir(*datos(2))
    assert set(t["equipo"]) == {"SF", "LV"}
    assert (t.loc[t["equipo"] == "SF", "favorito_por"] == 3).all()
    assert (t.loc[t["equipo"] == "LV", "favorito_por"] == -3).all()


def test_probabilidad():
    errores = np.array([-20.0, -10.0, 10.0, 20.0])
    assert prob_mas_de([250], 250, errores)[0] == 0.5
    assert prob_mas_de([250], 300, errores)[0] == 0
    assert prob_mas_de([250], 200, errores)[0] == 1


def test_momios():
    assert momio_a_prob(175) == pytest.approx(0.3636, abs=1e-4)
    assert momio_a_prob(-200) == pytest.approx(2 / 3)
    with pytest.raises(ValueError):
        momio_a_prob(50)


def test_temporada():
    assert config.temporada_actual(date(2027, 1, 10)) == 2026
    assert config.temporada_actual(date(2026, 12, 17)) == 2026


def test_fuera_de_temporada():
    t = tabla.construir(*datos(2))  # todos jugados
    with pytest.raises(config.SinJornada):
        proxima_jornada(t)
