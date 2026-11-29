"""Tema de .streamlit/config.toml: el contraste del texto se mide con la fórmula WCAG 2.x (mínimo 4,5:1 en todas las zonas)."""
import tomllib
from pathlib import Path

import pytest

NARANJA = '#c2410c'      # el de las pestañas, la cuenta atrás y el gráfico (mismos valores que en app/interfaz.py)
CONFIG = Path(__file__).resolve().parents[1] / '.streamlit' / 'config.toml'
INTERFAZ = Path(__file__).resolve().parents[1] / 'app' / 'interfaz.py'


def luminancia(hex_):
    c = [int(hex_.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contraste(a, b):
    x, y = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


@pytest.fixture(scope='module')
def tema():
    return tomllib.loads(CONFIG.read_text(encoding='utf-8'))['theme']


def test_el_tema_usa_azul_marino_naranja_fondo_blanco_y_barra_azul_claro(tema):
    assert tema['primaryColor'] == '#1b365d' and tema['backgroundColor'] == '#ffffff' and tema['secondaryBackgroundColor'] == '#eef3fb'
    assert tema['orangeColor'] == tema['yellowColor'] == NARANJA            # los avisos (st.warning) salen en naranja


def test_el_grafico_y_el_css_usan_los_mismos_colores_que_el_tema():
    codigo = INTERFAZ.read_text(encoding='utf-8')
    assert "'#1b365d', '#c2410c'" in codigo and codigo.count('#c2410c') >= 4       # aprobadas azul marino, suspensas naranja, y el CSS mínimo


def test_el_contraste_del_texto_es_al_menos_4_5_en_todas_las_zonas(tema):
    pares = {
        'texto sobre el fondo blanco': (tema['textColor'], tema['backgroundColor']),
        'texto sobre la barra lateral': (tema['textColor'], tema['secondaryBackgroundColor']),
        'texto sobre un aviso': (tema['textColor'], tema['orangeBackgroundColor']),
        'texto del aviso sobre su fondo': (tema['orangeTextColor'], tema['orangeBackgroundColor']),
        'azul marino sobre blanco': (tema['primaryColor'], tema['backgroundColor']),
        'azul marino sobre la barra lateral': (tema['primaryColor'], tema['secondaryBackgroundColor']),
        'blanco sobre azul marino (botón)': ('#ffffff', tema['primaryColor']),
        'naranja sobre blanco (cuenta atrás)': (NARANJA, tema['backgroundColor']),
        'blanco sobre naranja (pestaña activa)': ('#ffffff', NARANJA),
    }
    for nombre, (texto, fondo) in pares.items():
        assert contraste(texto, fondo) >= 4.5, f'{nombre}: {contraste(texto, fondo):.2f}'
