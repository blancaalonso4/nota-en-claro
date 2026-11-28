"""Cuenta atrás hasta el primer examen de la PAU. Sin Streamlit, para poder probarla. La fecha la pone el estudiante (solo en la sesión del navegador)."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.mcp_servers import comun


def hoy() -> date:
    """«Hoy» en la zona horaria de la app (`comun.zona_horaria()`)."""
    return datetime.now(ZoneInfo(comun.zona_horaria())).date()


def estado_cuenta_atras(fecha: date | None, hoy_: date | None = None):
    """None si no hay fecha; ('futuro', días), ('hoy', 0) o ('pasado', días desde que pasó). `hoy_` es inyectable en los tests."""
    if fecha is None:
        return None
    dias = (fecha - (hoy_ or hoy())).days
    if dias > 0:
        return 'futuro', dias
    return ('hoy', 0) if dias == 0 else ('pasado', -dias)
