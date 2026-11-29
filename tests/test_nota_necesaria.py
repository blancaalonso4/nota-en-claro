"""«¿Qué nota necesito?» (app/agentes/nota_necesaria.py): los cinco ejemplos calculados a mano con las fórmulas del código."""
from decimal import Decimal as D

import pytest

from app.agentes.nota_admision import FUENTES, a_decimal, fmt
from app.agentes.nota_necesaria import SUPUESTO, calcular, explicar
from app.rag.config import RAIZ
from app.rag.troceado import normaliza


def test_media_8_ponderaciones_02_objetivo_12_da_9():
    r = calcular(8, 12, '0.2', '0.2')          # 4,8 + 0,4X + 0,4X + 0,4X... = 4,8 + 0,8X = 12 -> X = 9
    assert r.estado == 'ok' and r.x == D('9.000') and fmt(r.x, 2) == '9,00'
    assert 'necesitas sacar al menos **9,00**' in explicar(r)


def test_objetivo_mayor_de_14_es_imposible_y_cita_el_maximo():
    r = calcular(8, '14.5', '0.2', '0.2')
    assert r.estado == 'imposible_14'
    t = explicar(r)
    assert 'Imposible' in t and 'máximo de 14 puntos' in t and FUENTES['maximo'][2] in t


def test_sin_ponderaciones_no_se_llega_a_10_y_dice_el_maximo_8800():
    r = calcular(8, 10, 0, 0)                  # 4,8 + 0,4·10 = 8,8
    assert r.estado == 'imposible_maximo' and r.maximo == D('8.800')
    assert 'el máximo que puedes sacar es 8,800' in explicar(r)


def test_basta_con_4_el_minimo_de_la_pau():
    r = calcular(9, 6, '0.2', '0.2')
    assert r.x == D('4.00') and 'Basta con un 4' in explicar(r)


def test_por_debajo_de_5_no_ponderan_y_sale_un_5_justo():
    r = calcular(9, '8.5', '0.2', '0.2')
    assert r.x == D('5.00') and r.salto_en_5
    assert 'solo ponderan las materias con nota de 5 o más' in explicar(r)


def test_la_respuesta_dice_el_supuesto_y_trae_citas_literales_de_los_documentos():
    t = explicar(calcular(8, 12, '0.2', '0.2'))
    assert SUPUESTO in t and 'Supongo que sacas la misma nota en todos los exámenes de la PAU, también en las dos materias que ponderan.' in t
    for clave in ('ejercicio', 'pau', 'cau', 'formula'):
        doc, _, cita = FUENTES[clave]
        assert cita in t
        texto = (RAIZ / 'data' / 'texto' / f'{doc}.txt').read_text(encoding='utf-8')
        assert f' {normaliza(cita)} ' in f' {normaliza(texto)} '


@pytest.mark.parametrize('escrito', ['12,5', '12.5'])
def test_el_objetivo_se_lee_con_coma_y_con_punto(escrito):
    r = calcular(8, a_decimal(escrito), '0.2', '0.2')       # 4,8 + 0,8X = 12,5 -> 9,625; con el redondeo de la fórmula llega desde 9,624 y se muestra 9,63
    assert r.x == D('9.63') and 'al menos **9,63** en cada' in explicar(r) and '9,630' not in explicar(r)


def test_la_nota_necesaria_lleva_dos_decimales_y_la_de_admision_sigue_con_tres():
    t = explicar(calcular(8, 12, '0.2', '0.2'))
    assert 'al menos **9,00**' in t and '9,000' not in t
    assert 'el máximo que puedes sacar es 8,800' in explicar(calcular(8, 10, 0, 0))


# --- sesión 14: de dónde sale la media y qué media haría falta -------------------------------------------------------------

TEXTO_EJEMPLO = ('Con tu media de Bachillerato de 8 (de tu hoja de Google), el máximo que puedes sacar es 12,800, aunque saques un 10 en todo. '
                 'Para llegar a 13 necesitarías una media de Bachillerato de al menos 8,34.')


def test_imposible_con_media_8_y_objetivo_13_explica_el_maximo_y_la_media_minima():
    r = calcular(8, 13, '0.2', '0.2')            # máximo: 0,6·8 + 0,4·10 + 0,2·10 + 0,2·10 = 12,8; con media m: 0,6·m + 8 >= 13 -> m >= 8,333 -> 8,34
    assert r.estado == 'imposible_maximo' and r.maximo == D('12.800') and r.media_minima == D('8.34')
    assert TEXTO_EJEMPLO in explicar(r, 'de tu hoja de Google')


def test_la_media_minima_llega_y_la_centesima_anterior_no():
    from app.agentes.nota_necesaria import admision_con
    m = calcular(8, 13, '0.2', '0.2').media_minima
    assert admision_con(m, D(10), D('0.2'), D('0.2')) >= 13 and admision_con(m - D('0.01'), D(10), D('0.2'), D('0.2')) < 13


def test_si_ni_con_un_10_de_media_se_llega_lo_dice():
    r = calcular(8, 12, 0, 0)                    # con 10 de media y sin ponderaciones el máximo es 6 + 4 = 10
    assert r.estado == 'imposible_maximo' and r.media_minima is None
    t = explicar(r, 'de las notas que has escrito a mano')
    assert 'ni con un 10 de media de Bachillerato' in t and 'de las notas que has escrito a mano' in t and 'necesitarías una media' not in t


def test_siempre_se_dice_la_media_usada_y_su_origen():
    t = explicar(calcular(8, 12, '0.2', '0.2'), 'de las notas que has escrito a mano')
    assert t.startswith('Con tu media de Bachillerato de 8 (de las notas que has escrito a mano)') and 'necesitas sacar al menos **9,00**' in t
    assert 'Con tu media de Bachillerato de 8 (de tu hoja de Google)' in explicar(calcular(8, '14.5', '0.2', '0.2'), 'de tu hoja de Google')
