"""Tabla de notas a mano: columnas del editor y paso al diccionario que entiende la calculadora (sin Streamlit, para poder probarla).

Todas las columnas de texto llevan `''` cuando están vacías (con `None` el editor de Streamlit pintaba la palabra «None» en cada celda
vacía) y la nota es texto, para poder escribirla y mostrarla siempre con coma («8,5»): `NumberColumn` no deja fijar la coma decimal.
"""
import re
from decimal import Decimal

import pandas as pd

from app.agentes.nota_admision import a_decimal

FILAS_NOTAS = 8
SIN_ELEGIR = '—'       # valor de «Fase» y «Ponderación» sin elegir: en los desplegables, el editor pinta «None» en cualquier celda vacía
FASES = ['acceso', 'admisión']
PONDERACIONES = ['0', '0,1', '0,2']
OPCIONES_FASE = [SIN_ELEGIR] + FASES
OPCIONES_PONDERACION = [SIN_ELEGIR] + PONDERACIONES
# Nota de 0 a 10 con coma o punto y hasta tres decimales, o vacía (la usa el editor para validar lo que se escribe y los tests)
PATRON_NOTA = r'^(10([.,]0{1,3})?|[0-9]([.,][0-9]{1,3})?)?$'
# Anchos en píxeles de las columnas del editor: suman 590 y caben con la barra lateral abierta (~620 con el margen del editor); «Ponderación» se lee entera con su cabecera
ANCHOS_TABLA = {'Asignatura': 160, 'Nota': 70, 'Fase': 100, 'Ponderación': 125, 'Segunda lengua': 135}


def tabla_vacia() -> pd.DataFrame:
    """Tabla inicial del editor: FILAS_NOTAS filas en blanco (texto vacío, nunca None) con el tipo de cada columna."""
    return pd.DataFrame({'Asignatura': pd.Series([''] * FILAS_NOTAS, dtype='object'),
                         'Nota': pd.Series([''] * FILAS_NOTAS, dtype='object'),
                         'Fase': pd.Series([SIN_ELEGIR] * FILAS_NOTAS, dtype='object'),
                         'Ponderación': pd.Series([SIN_ELEGIR] * FILAS_NOTAS, dtype='object'),
                         'Segunda lengua': pd.Series([False] * FILAS_NOTAS, dtype='bool')})


def _vacio(v) -> bool:
    return v is None or (not isinstance(v, str) and bool(pd.isna(v))) or (isinstance(v, str) and v.strip() in ('', SIN_ELEGIR))


def con_coma(valor) -> str:
    """Un número o texto con la coma decimal española: «8.5» → «8,5». Vacío o None → ''."""
    return '' if _vacio(valor) else str(valor).strip().replace('.', ',')


def nota_a_float(valor, nombre: str = '') -> float | None:
    """Nota escrita con coma o punto (o ya numérica) → float entre 0 y 10. Vacía → None. Lanza ValueError si no vale."""
    if _vacio(valor):
        return None
    try:
        d: Decimal | None = a_decimal(valor)
    except ValueError:
        d = None
    if d is None or not Decimal(0) <= d <= Decimal(10):
        raise ValueError(f'La nota{" de " + nombre if nombre else ""} («{valor}») debe ser un número de 0 a 10, por ejemplo 8,5.')
    return float(d)


def normalizar_tabla(tabla: pd.DataFrame) -> pd.DataFrame:
    """Copia de la tabla con las notas escritas con coma (para mostrarlas siempre así) y las celdas vacías como texto vacío."""
    t = tabla.copy()
    t['Nota'] = [con_coma(v) for v in t['Nota']]
    t['Asignatura'] = ['' if _vacio(v) else str(v) for v in t['Asignatura']]
    for c in ('Fase', 'Ponderación'):
        t[c] = [SIN_ELEGIR if _vacio(v) else str(v) for v in t[c]]
    return t


def tabla_a_notas(tabla: pd.DataFrame, media) -> dict:
    """Tabla del editor + media -> el diccionario que entiende la calculadora (se ignoran las filas sin asignatura).
    Lanza ValueError si alguna nota no es un número de 0 a 10."""
    materias = []
    for _, f in tabla.iterrows():
        nombre = '' if _vacio(f['Asignatura']) else str(f['Asignatura']).strip()
        if not nombre:
            continue
        materias.append({'asignatura': nombre, 'nota': nota_a_float(f['Nota'], nombre),
                         'fase': '' if _vacio(f['Fase']) else f['Fase'],
                         'ponderacion': '' if _vacio(f['Ponderación']) else f['Ponderación'],
                         'segunda_lengua': 'sí' if (not _vacio(f['Segunda lengua']) and bool(f['Segunda lengua'])) else ''})
    return {'nota_media_bachillerato': media, 'materias': materias}
