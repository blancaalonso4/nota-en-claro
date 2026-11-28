"""Panel «Mis notas en gráfico»: de las notas (hoja de Google o tabla a mano) a las filas del gráfico. Sin Streamlit, para poder probarlo."""
from app.agentes.nota_admision import a_decimal, fmt

APROBADA, SUSPENSA = 'aprobada', 'suspensa'
APROBADO = 5          # nota mínima de aprobado (la línea del gráfico)


def filas_grafico(datos: dict | None) -> tuple[list[dict], list[str]]:
    """`datos` = {'materias': [{'asignatura', 'nota', 'fase', ...}]} como lo devuelve `leer_notas` o el formulario a mano.
    Devuelve (filas, sin_nota): una fila por asignatura con nota válida (0-10) y los nombres de las que no tienen nota (o no es válida)."""
    filas, sin_nota = [], []
    for m in (datos or {}).get('materias') or []:
        nombre = str(m.get('asignatura') or '').strip()
        if not nombre:
            continue
        try:
            nota = a_decimal(m.get('nota'))
        except ValueError:
            nota = None
        if nota is None or not 0 <= nota <= 10:
            sin_nota.append(nombre)
            continue
        fase = str(m.get('fase') or '').strip()
        filas.append({'asignatura': nombre, 'nota': float(nota), 'nota_texto': fmt(nota), 'fase': fase if fase and fase != '—' else 'sin fase',
                      'estado': APROBADA if nota >= APROBADO else SUSPENSA})
    return filas, sin_nota
