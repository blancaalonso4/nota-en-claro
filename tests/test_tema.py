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
def config():
    return tomllib.loads(CONFIG.read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def tema(config):
    return config['theme']


FONDO_BARRA = '#d6e4f5'      # barra lateral (config.toml, [theme.sidebar])
BLANCO = '#ffffff'           # tarjetas, campos y desplegables


def test_el_tema_usa_azul_marino_naranja_fondo_azul_clarito_y_barra_de_otro_azul(config, tema):
    assert tema['primaryColor'] == '#1b365d' and tema['backgroundColor'] == '#eaf2fc'
    assert config['theme']['sidebar']['backgroundColor'] == FONDO_BARRA
    assert tema['backgroundColor'] not in ('#ffffff', FONDO_BARRA) and FONDO_BARRA != BLANCO      # ni blanco, ni gris, y la barra se distingue
    assert tema['orangeColor'] == tema['yellowColor'] == NARANJA            # los avisos (st.warning) salen en naranja


def test_el_grafico_y_el_css_usan_los_mismos_colores_que_el_tema():
    codigo = INTERFAZ.read_text(encoding='utf-8')
    assert "'#1b365d', '#c2410c'" in codigo and codigo.count('#c2410c') >= 4       # aprobadas azul marino, suspensas naranja, y el CSS mínimo
    assert 'background: #1b365d' in codigo and ".st-key-cabecera" in codigo        # banda azul marino de la cabecera


def test_el_contraste_del_texto_es_al_menos_4_5_en_todas_las_zonas(tema):
    fondo, barra = tema['backgroundColor'], FONDO_BARRA
    pares = {
        'texto sobre el fondo principal': (tema['textColor'], fondo),
        'texto sobre la barra lateral': (tema['textColor'], barra),
        'texto sobre tarjetas y campos (blanco)': (tema['textColor'], BLANCO),
        'texto sobre un aviso': (tema['textColor'], tema['orangeBackgroundColor']),
        'texto del aviso sobre su fondo': (tema['orangeTextColor'], tema['orangeBackgroundColor']),
        'azul marino sobre el fondo principal': (tema['primaryColor'], fondo),
        'azul marino sobre la barra lateral': (tema['primaryColor'], barra),
        'blanco sobre azul marino (botón y cabecera)': (BLANCO, tema['primaryColor']),
        'naranja sobre el fondo principal (cuenta atrás)': (NARANJA, fondo),
        'naranja sobre blanco': (NARANJA, BLANCO),
        'blanco sobre naranja (pestaña activa)': (BLANCO, NARANJA),
    }
    for nombre, (texto, color_fondo) in pares.items():
        assert contraste(texto, color_fondo) >= 4.5, f'{nombre}: {contraste(texto, color_fondo):.2f}'


def test_las_fuentes_estan_en_el_repositorio_con_su_licencia_y_el_tema_las_usa(config, tema):
    carpeta = INTERFAZ.parent / 'static' / 'fuentes'
    assert config['server']['enableStaticServing'] is True            # Streamlit sirve app/static: no hace falta internet
    caras = {c['family']: c for c in tema['fontFaces']}
    assert tema['font'] in caras and tema['headingFont'] in caras and tema['font'] != tema['headingFont']
    for cara in caras.values():
        archivo = carpeta / cara['url'].rsplit('/', 1)[1]
        assert cara['url'] == f'app/static/fuentes/{archivo.name}' and archivo.stat().st_size > 10_000
    licencia = (carpeta / 'LICENCIA-OFL.txt').read_text(encoding='utf-8')
    assert 'SIL OPEN FONT LICENSE Version 1.1' in licencia and 'Adobe' in licencia


def test_el_aviso_de_ia_va_en_la_cabecera_en_blanco_sobre_azul_marino_con_contraste_suficiente(tema):
    """El aviso (art. 50.1 del AI Act) se pinta dentro de la banda de la cabecera: texto blanco sobre #1b365d (12,12:1 medido)."""
    codigo = INTERFAZ.read_text(encoding='utf-8')
    assert 'st.caption(AVISO_IA)' in codigo and codigo.index('st.caption(AVISO_IA)') < codigo.index('barra_lateral(recursos)\n    cuenta')
    assert 'background: #1b365d' in codigo and '.st-key-cabecera * { color: #ffffff !important; opacity: 1 !important' in codigo
    assert contraste(BLANCO, tema['primaryColor']) >= 4.5
