"""Tabla de notas a mano: patrón de validación, coma decimal y celdas vacías sin None (sin Streamlit)."""
import re

import pandas as pd
import pytest

from app.tabla_notas import PATRON_NOTA, con_coma, nota_a_float, normalizar_tabla, tabla_a_notas, tabla_vacia


@pytest.mark.parametrize('texto', ['8,5', '8.5', '10', '10,0', '10.000', '0', '0,5', '7,125', ''])
def test_el_patron_acepta_notas_con_coma_o_punto_y_vacio(texto):
    assert re.fullmatch(PATRON_NOTA, texto)


@pytest.mark.parametrize('texto', ['11', '8,5555', 'abc', '-1', '10,5', '8,', ',5', '8 5', '08', '8,5a'])
def test_el_patron_rechaza_lo_que_no_es_una_nota(texto):
    assert not re.fullmatch(PATRON_NOTA, texto)


def test_con_coma():
    assert con_coma('8.5') == '8,5' and con_coma('8,5') == '8,5' and con_coma(' 8.50 ') == '8,50' and con_coma(8.5) == '8,5'
    assert con_coma('') == '' and con_coma(None) == '' and con_coma(float('nan')) == '' and con_coma('  ') == ''


def test_la_tabla_vacia_no_tiene_none_ni_nan():
    t = tabla_vacia()
    assert not t.isna().any().any()
    assert all(v == '' for c in ('Asignatura', 'Nota') for v in t[c])
    assert all(v == '—' for c in ('Fase', 'Ponderación') for v in t[c])     # los desplegables pintan «None» si la celda está vacía
    assert not t['Segunda lengua'].any()


def test_nota_a_float_acepta_coma_punto_y_numeros_y_rechaza_el_resto():
    assert nota_a_float('8,5') == 8.5 and nota_a_float('8.5') == 8.5 and nota_a_float(7.0) == 7.0 and nota_a_float('10') == 10.0
    assert nota_a_float('') is None and nota_a_float(None) is None and nota_a_float(float('nan')) is None
    for mala in ('11', 'abc', '-1', '8,5,5'):
        with pytest.raises(ValueError, match='0 a 10'):
            nota_a_float(mala, 'Física')


def test_tabla_a_notas_convierte_la_nota_con_coma_y_acepta_floats():
    t = tabla_vacia()
    t.loc[0, ['Asignatura', 'Nota', 'Fase']] = ['Física', '8,5', 'acceso']
    t.loc[1, ['Asignatura', 'Nota']] = ['Inglés', 7.25]              # un float (como en los tests antiguos) también vale
    t.loc[2, ['Asignatura', 'Nota']] = ['Lengua', '']                # sin nota todavía
    d = tabla_a_notas(t, '8,5')
    assert [(m['asignatura'], m['nota']) for m in d['materias']] == [('Física', 8.5), ('Inglés', 7.25), ('Lengua', None)]
    assert d['nota_media_bachillerato'] == '8,5'


def test_tabla_a_notas_con_una_nota_mala_lanza_un_error_que_nombra_la_asignatura():
    t = tabla_vacia()
    t.loc[0, ['Asignatura', 'Nota']] = ['Física', '11']
    with pytest.raises(ValueError, match='Física'):
        tabla_a_notas(t, None)


def test_normalizar_tabla_deja_la_coma_y_celdas_vacias_como_texto():
    t = tabla_vacia()
    t.loc[0, ['Asignatura', 'Nota', 'Fase', 'Ponderación']] = ['Física', '8.5', 'admisión', None]
    n = normalizar_tabla(t)
    assert n.loc[0, 'Nota'] == '8,5' and n.loc[0, 'Ponderación'] == '—' and n.loc[0, 'Fase'] == 'admisión'
    assert not n.isna().any().any() and t.loc[0, 'Nota'] == '8.5'     # no modifica la tabla original
    assert isinstance(n, pd.DataFrame) and list(n.columns) == list(t.columns)


def test_el_guion_de_sin_elegir_cuenta_como_vacio_en_la_calculadora():
    t = tabla_vacia()
    t.loc[0, 'Asignatura'] = 'Física'
    m = tabla_a_notas(t, None)['materias'][0]
    assert m['fase'] == '' and m['ponderacion'] == ''
