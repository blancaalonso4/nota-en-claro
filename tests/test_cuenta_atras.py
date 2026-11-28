from datetime import date

from app.cuenta_atras import estado_cuenta_atras, hoy

HOY = date(2026, 11, 28)


def test_sin_fecha_no_hay_cuenta_atras():
    assert estado_cuenta_atras(None, HOY) is None


def test_futura_hoy_y_pasada():
    assert estado_cuenta_atras(date(2026, 12, 8), HOY) == ('futuro', 10)
    assert estado_cuenta_atras(HOY, HOY) == ('hoy', 0)
    assert estado_cuenta_atras(date(2026, 11, 27), HOY) == ('pasado', 1)
    assert estado_cuenta_atras(date(2026, 11, 18), HOY) == ('pasado', 10)


def test_hoy_por_defecto_es_una_fecha():
    assert isinstance(hoy(), date) and estado_cuenta_atras(hoy()) == ('hoy', 0)
