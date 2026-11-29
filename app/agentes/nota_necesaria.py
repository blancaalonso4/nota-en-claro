"""«¿Qué nota necesito?»: la nota mínima que hay que sacar en la PAU para llegar a una nota de corte. Python puro, sin modelo.

Supuesto (decidido por el equipo el 28-11): la MISMA nota X en todos los exámenes de la PAU, incluidas las dos materias que ponderan
(la de modalidad de la fase de acceso, con la ponderación `a`, y una de la fase de admisión, con `b`). Se reutiliza `nota_admision.calcular`
(mismas fórmulas, redondeos y mínimos: PAU >= 4, CAU >= 5, ponderan solo materias >= 5, máximo 14) y se busca por bisección la X mínima,
en milésimas, y se devuelve redondeada hacia arriba a CENTÉSIMAS porque cada ejercicio de la PAU se califica con dos cifras decimales (RD 534/2024, art. 14.1, `FUENTES['ejercicio']`): con el redondeo a tres decimales de la fórmula, por ejemplo, un 8,999 ya da 12,000 y se dice «9,00». La nota de admisión sigue a tres decimales. Tal que la nota de admisión sea >= objetivo. La nota de admisión no decrece al subir X, así que la bisección es válida.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal

from app.agentes.nota_admision import FUENTES, MAXIMO_ADMISION, Materia, _cita, fmt
from app.agentes.nota_admision import calcular as calcular_admision

SUPUESTO = 'Supongo que sacas la misma nota en todos los exámenes de la PAU, también en las dos materias que ponderan.'
MILESIMA = Decimal('0.001')


@dataclass
class ResultadoNecesaria:
    estado: str                       # 'ok' | 'imposible_14' | 'imposible_maximo'
    objetivo: Decimal
    a: Decimal
    b: Decimal
    cfb: Decimal
    x: Decimal | None = None          # nota mínima (estado 'ok')
    maximo: Decimal | None = None     # lo máximo que se puede sacar con esas ponderaciones (X = 10)
    salto_en_5: bool = False          # la X sale justo en 5 porque a partir de ahí empiezan a ponderar las materias
    media_minima: Decimal | None = None   # estado 'imposible_maximo': media de Bachillerato mínima (centésimas, hacia arriba) con un 10 en todo; None si ni con un 10 de media se llega


def admision_con(cfb: Decimal, x: Decimal, a: Decimal, b: Decimal) -> Decimal | None:
    """Nota de admisión si sacas `x` en todo; None si con esa X no se cumplen los requisitos de acceso (PAU < 4 o CAU < 5)."""
    r = calcular_admision(cfb, [Materia('Modalidad', x, 'acceso', a), Materia('Materia de admisión', x, 'admision', b)])
    return r.admision


def media_minima_bachillerato(objetivo: Decimal, a: Decimal, b: Decimal) -> Decimal | None:
    """Media de Bachillerato mínima (en centésimas, la primera que llega; la nota de admisión no decrece al subirla) para alcanzar `objetivo`
    sacando un 10 en todos los exámenes, con las mismas fórmulas que `calcular_admision`. None si ni con un 10 de media se llega."""
    centesima = Decimal('0.01')
    adm = admision_con(Decimal(10), Decimal(10), a, b)
    if adm is None or adm < objetivo:
        return None
    bajo, alto = 0, 1000                          # media en centésimas; `alto` (10,00) cumple
    while bajo < alto:
        medio = (bajo + alto) // 2
        adm = admision_con(Decimal(medio) * centesima, Decimal(10), a, b)
        if adm is not None and adm >= objetivo:
            alto = medio
        else:
            bajo = medio + 1
    return Decimal(alto) * centesima


def calcular_necesaria(cfb: Decimal, objetivo: Decimal, a: Decimal, b: Decimal) -> ResultadoNecesaria:
    r = ResultadoNecesaria('ok', objetivo, a, b, cfb)
    if objetivo > MAXIMO_ADMISION:
        r.estado = 'imposible_14'
        return r
    r.maximo = admision_con(cfb, Decimal(10), a, b)
    if r.maximo is None or r.maximo < objetivo:
        r.estado = 'imposible_maximo'
        r.media_minima = media_minima_bachillerato(objetivo, a, b)
        return r
    bajo, alto = 0, 10000                         # X en milésimas; `alto` cumple, `bajo`..: se busca la primera que cumple
    while bajo < alto:
        medio = (bajo + alto) // 2
        adm = admision_con(cfb, Decimal(medio) * MILESIMA, a, b)
        if adm is not None and adm >= objetivo:
            alto = medio
        else:
            bajo = medio + 1
    minima = Decimal(alto) * MILESIMA
    r.x = minima.quantize(Decimal('0.01'), ROUND_CEILING)      # se muestra redondeada hacia ARRIBA a centésimas: nunca se promete una nota que no llega
    if r.x == 5 and (a or b):
        antes = admision_con(cfb, Decimal('4.999'), a, b)
        r.salto_en_5 = antes is None or antes < objetivo
    return r


def calcular(cfb, objetivo, a, b) -> ResultadoNecesaria:           # nombre pedido en el plan
    return calcular_necesaria(Decimal(str(cfb)), Decimal(str(objetivo)), Decimal(str(a)), Decimal(str(b)))


def explicar(r: ResultadoNecesaria, origen: str | None = None) -> str:
    """Texto para el estudiante. `origen` dice de dónde sale la media de Bachillerato usada («de tu hoja de Google» o «de las notas que has escrito a mano»): se dice siempre, porque con otra fuente el resultado sería otro."""
    media = f'Con tu media de Bachillerato de {fmt(r.cfb)}' + (f' ({origen})' if origen else '')
    if r.estado == 'imposible_14':
        return (f'**Imposible**: la nota de admisión tiene un máximo de 14 puntos y buscas {fmt(r.objetivo)}. ({media}.)\n\n'
                f'Fuente: {_cita("maximo")}')
    if r.estado == 'imposible_maximo':
        if r.media_minima is not None:
            salida = (f'Para llegar a {fmt(r.objetivo)} necesitarías una media de Bachillerato de al menos {fmt(r.media_minima, 2)}.')
        else:
            salida = (f'Para llegar a {fmt(r.objetivo)} no basta ni con un 10 de media de Bachillerato: con esas ponderaciones '
                      f'es imposible. Prueba con otras ponderaciones (las de tu grado) o con otra nota de corte.')
        return (f'**Imposible con esas ponderaciones**: {media}, el máximo que puedes sacar es {fmt(r.maximo, 3)}, aunque saques un 10 '
                f'en todo. {salida}\n\n{SUPUESTO}\n\nFuentes:\n- {_cita("cau")}\n- {_cita("formula")}')
    cab = (f'{media}, para llegar a **{fmt(r.objetivo)}** con ponderaciones {fmt(r.a)} y {fmt(r.b)} '
           f'necesitas sacar al menos **{fmt(r.x, 2)}** en cada examen de la PAU.')
    extra, fuentes = [SUPUESTO], ['ejercicio', 'pau', 'cau', 'formula']
    if r.x == 4:
        extra.append('Basta con un 4, el mínimo para que cuente la PAU: con menos no se puede tener en cuenta.')
    if r.salto_en_5:
        extra.append('Sale justo un 5 porque solo ponderan las materias con nota de 5 o más: por debajo de 5 no suman nada y no llegas.')
        fuentes.append('minimo_materia')
    extra.append('Las ponderaciones dependen del grado y de la universidad: comprueba en su tabla oficial que son las que has elegido.')
    return cab + '\n\n' + '\n'.join(extra) + '\n\nFuentes:\n' + '\n'.join(f'- {_cita(k)}' for k in fuentes)
