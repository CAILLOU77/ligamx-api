from datetime import datetime

from app.services.sync_service import calculate_week_numbers


def _match(date: datetime, week=None):
    return {"match_date": date, "week": week}


def test_preserva_jornada_oficial_en_fecha_doble():
    matches = [
        _match(datetime(2026, 7, 18), 1),
        _match(datetime(2026, 7, 21), 2),
        _match(datetime(2026, 7, 24), "2"),
    ]

    calculate_week_numbers(matches)

    assert [match["week"] for match in matches] == [1, 2, 2]


def test_infiere_por_fecha_solo_cuando_falta_week():
    matches = [
        _match(datetime(2026, 7, 18)),
        _match(datetime(2026, 7, 25)),
    ]

    calculate_week_numbers(matches)

    assert [match["week"] for match in matches] == [1, 2]


def test_faltante_hereda_jornada_oficial_de_su_ventana():
    matches = [
        _match(datetime(2026, 7, 25), 4),
        _match(datetime(2026, 7, 26)),
    ]

    calculate_week_numbers(matches)

    assert [match["week"] for match in matches] == [4, 4]


CLUBES = [f"Club {n}" for n in range(18)]


def _jornada(numero, dias, phase="torneo-clausura"):
    """Nueve partidos ficticios repartidos en ``dias``; rota los rivales."""
    locales, visitantes = CLUBES[:9], CLUBES[9:]
    return [{
        "match_date": dias[i % len(dias)], "week": None, "phase": phase, "esperada": numero,
        "home_team": locales[i], "away_team": visitantes[(i + numero) % 9],
    } for i in range(9)]


def _temporada_con_doble():
    return [
        *_jornada(1, [datetime(2026, 8, 7), datetime(2026, 8, 9)]),
        *_jornada(2, [datetime(2026, 8, 14), datetime(2026, 8, 16)]),
        *_jornada(3, [datetime(2026, 8, 18), datetime(2026, 8, 19)]),
        *_jornada(4, [datetime(2026, 8, 21), datetime(2026, 8, 23)]),
    ]


def test_jornada_doble_sin_numero_oficial_se_separa_y_no_desplaza_las_siguientes():
    matches = _temporada_con_doble()
    calculate_week_numbers(list(reversed(matches)))
    assert [m["week"] for m in matches] == [m["esperada"] for m in matches]
    assert all(m["week_inferred"] for m in matches)


def test_aplazado_entre_semana_no_crea_una_jornada():
    matches = [
        *_jornada(1, [datetime(2026, 8, 7)]),
        *_jornada(2, [datetime(2026, 8, 14)]),
        {"match_date": datetime(2026, 8, 18), "week": None, "home_team": "Club 0", "away_team": "Club 12"},
        *_jornada(3, [datetime(2026, 8, 21)]),
    ]
    calculate_week_numbers(matches)
    assert [m["week"] for m in matches] == [1] * 9 + [2] * 9 + [2] + [3] * 9


def test_aplazado_dentro_de_una_jornada_doble_conserva_el_resto():
    matches = _temporada_con_doble()
    matches.append({"match_date": datetime(2026, 8, 17), "week": None, "home_team": "Club 0", "away_team": "Club 17"})
    calculate_week_numbers(matches)
    assert [m["week"] for m in matches[:-1]] == [m["esperada"] for m in matches[:-1]]


def test_liguilla_con_ida_y_vuelta_en_la_ventana_no_se_separa():
    matches = [
        *_jornada(1, [datetime(2026, 8, 7)]),
        *_jornada(1, [datetime(2026, 8, 14)], phase="clausura---finals"),
        *_jornada(1, [datetime(2026, 8, 18)], phase="clausura---finals"),
    ]
    calculate_week_numbers(matches)
    assert [m["week"] for m in matches] == [1] * 9 + [2] * 18


def test_la_jornada_oficial_sigue_mandando_en_una_doble():
    matches = _temporada_con_doble()
    for match in matches:
        match["week"] = match["esperada"]
    calculate_week_numbers(matches)
    assert [m["week"] for m in matches] == [m["esperada"] for m in matches]
    assert not any(m.get("week_inferred") for m in matches)
