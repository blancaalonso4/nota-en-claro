"""Interfaz Streamlit con AppTest: orquestador y servicios falsos (sin Ollama ni Google)."""
import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from app import servicios
from app.agentes import coordinador as co
from app.agentes.plan_calendario import PREGUNTA_SUSTITUIR
from app.tabla_notas import PATRON_NOTA, tabla_a_notas, tabla_vacia
from app.agentes.puente_mcp import ResultadoLlamada
from app.peticiones import Trabajo
from app.rag.config import ConfigRAG

INTERFAZ = str(Path(__file__).resolve().parents[1] / 'app' / 'interfaz.py')
ORI = 'orientador@ejemplo.com'


class Cliente:
    """Coordinador falso: responde siempre con la intención indicada."""

    def __init__(self, intencion):
        self.intencion = intencion

    def chat(self, **kw):
        return NS(message=NS(content=json.dumps({'intencion': self.intencion, 'dias': 7})), prompt_eval_count=140, eval_count=11)


class RagFalso:
    def responder_stream(self, p):
        yield {'trozo': 'RESPUESTA: tres días'}
        yield {'resultado': {'abstiene': False, 'respuesta': 'Tienes tres días hábiles.', 'cita': 'tres días hábiles',
                             'tokens_entrada': 1800, 'tokens_salida': 50, 'segundos_generar': 30.0,
                             'fuente': {'doc_id': 'doc13', 'titulo': 'Preguntas frecuentes', 'fecha': '2025', 'pagina': 2, 'chunk_id': 'c1'}}}


class AccionesFalso:
    ultimo_contacto = None

    def ejecutar(self, intencion, peticion, dias, contacto=None):
        AccionesFalso.ultimo_contacto = contacto
        borrador = {'borrador_id': 'R1', 'destinatario': ORI, 'asunto': 'Reunión', 'cuerpo': 'Hola, ¿nos vemos el jueves?'}
        return NS(ok=True, texto='He creado un borrador para el orientador (sin enviar).', error='',
                  borrador=borrador if intencion == 'correo_orientador' else None, eventos=[], informe=None)


class AccionesPlan:
    """Agente que solo propone el plan (no escribe nada en el calendario)."""

    franjas = []     # franja recibida en cada llamada

    def ejecutar(self, intencion, peticion, dias, contacto=None, franja=None):
        AccionesPlan.franjas.append(franja)
        propuesta = [{'titulo': 'Estudio: Física', 'inicio': '2026-12-02T16:00:00+01:00', 'fin': '2026-12-02T17:30:00+01:00'}]
        return NS(ok=True, texto='Te propongo 1 sesiones:\n- miércoles 2 dic 16:00–17:30 · Estudio: Física', error='',
                  borrador=None, eventos=[], informe=None, plan_propuesto=propuesta, huecos=[], dias=7)


class PuenteFalso:
    existentes = 0       # sesiones que «ya hay» en el calendario de la app

    def __init__(self):
        self.enviados, self.cuerpos, self.plan_llamadas = [], [], []

    def aplicar_plan(self, eventos, *, huecos, dias, zona, franja=None, confirmado=False, ahora=None):
        self.plan_llamadas.append(confirmado)
        if self.existentes and not confirmado:
            return ResultadoLlamada(True, datos={'aplicado': False, 'existentes': self.existentes})
        return ResultadoLlamada(True, datos={'aplicado': True, 'creados': [dict(e, id='E') for e in eventos], 'existentes': self.existentes,
                                             'borrados': self.existentes, 'no_borrados': 0, 'calendario_id': 'CAL'})

    def enviar_correo_confirmado(self, borrador_id, orientador, cuerpo=None):
        self.enviados.append((borrador_id, orientador))
        self.cuerpos.append(cuerpo)
        return ResultadoLlamada(True, datos={'enviado': True}, segundos=0.4)

    NOTAS_HOJA = {'nota_media_bachillerato': 8, 'materias': [{'asignatura': 'Física', 'nota': 8.5, 'fase': 'acceso'},
                                                              {'asignatura': 'Historia', 'nota': 4.5, 'fase': ''}, {'asignatura': 'Dibujo', 'nota': ''}]}

    def llamar(self, nombre, args=None):
        if nombre == 'leer_notas':
            self.lecturas = getattr(self, 'lecturas', 0) + 1
            return ResultadoLlamada(True, datos=self.NOTAS_HOJA, segundos=0.1)
        return ResultadoLlamada(True, datos={'url': 'https://docs.google.com/spreadsheets/d/H1', 'creada': True})


@pytest.fixture
def app(monkeypatch):
    st.cache_resource.clear()
    puente = PuenteFalso()
    recursos = servicios.Recursos(RagFalso(), puente, ConfigRAG())
    monkeypatch.setattr(servicios, 'crear_recursos', lambda: recursos)
    monkeypatch.setattr(servicios, 'estado_google', lambda: {'credenciales': True, 'tokens': {'drive': True, 'calendar': True, 'gmail': True},
                                                              'orientador': ORI, 'lista': True, 'hoja_notas_id': 'H1'})

    def preparar(intencion, acciones=None, seccion=None):
        monkeypatch.setattr(servicios, 'crear_orquestador', lambda rec, traza: co.Orquestador(
            co.Coordinador(traza, rec.cfg, Cliente(intencion)), traza, rag=rec.rag, acciones=acciones or AccionesFalso(),
            puente=rec.puente))
        at = AppTest.from_file(INTERFAZ, default_timeout=30)
        at.run()
        assert not at.exception
        return ir_a(at, seccion) if seccion else at
    preparar.puente = puente
    return preparar


def ir_a(at, seccion):
    """Elige una sección de la barra de pestañas (como haría el estudiante) y vuelve a pintar."""
    at.segmented_control(key='seccion').set_value(seccion).run()
    assert not at.exception
    return at


def textos(at):
    return [m.markdown[0].value for m in at.chat_message if m.markdown]


def test_normativa_con_fuente_y_traza(app):
    at = app('normativa')
    at.chat_input[0].set_value('¿Cuántos días tengo para reclamar?').run()
    assert not at.exception
    assert any('Tienes tres días hábiles.' in t and 'doc13' in t for t in textos(at))
    assert any('Tipo de petición: normativa' in c.value for c in at.caption)
    # panel de traza: coordinador + normativa, con tokens
    assert any('2 pasos' in c.value for c in at.caption if 'pasos' in c.value)
    filas = at.dataframe[-1].value
    assert list(filas['agente']) == ['coordinador', 'normativa'] and list(filas['tokens_entrada']) == [140, 1800]


def test_fuera_de_ambito(app):
    at = app('fuera_de_ambito')
    at.chat_input[0].set_value('cuéntame un chiste').run()
    assert any(co.FUERA_DE_AMBITO in t for t in textos(at))


def test_correo_muestra_el_borrador_y_enviar_exige_pulsar_el_boton(app):
    at = app('correo_orientador')
    at.chat_input[0].set_value('escribe a mi orientador').run()
    assert not app.puente.enviados                                 # crear el borrador no envía nada
    assert any('Borrador pendiente' in s.value for s in at.subheader)
    assert any(ORI in m.value for m in at.markdown)
    boton = next(b for b in at.button if b.label == 'Enviar al orientador')
    boton.click().run()
    assert app.puente.enviados == [('R1', ORI)]
    assert any('Correo enviado' in t for t in textos(at)) and not any('Borrador pendiente' in s.value for s in at.subheader)
    assert any(p == 'confirmar' for p in at.dataframe[-1].value['permiso'])    # el envío queda en la traza con su permiso


def test_el_borrador_sale_en_una_caja_editable_y_se_envia_el_texto_editado(app):
    at = app('correo_orientador')
    at.chat_input[0].set_value('escribe a mi orientador').run()
    caja = at.text_area[0]
    assert caja.value == 'Hola, ¿nos vemos el jueves?'            # el texto del borrador, editable
    caja.set_value('Hola, Marta. ¿Nos vemos el viernes?\n\nUn saludo, Luis.').run()
    assert not app.puente.enviados                                 # editar no envía nada
    next(b for b in at.button if b.label == 'Enviar al orientador').click().run()
    assert app.puente.enviados == [('R1', ORI)]
    assert app.puente.cuerpos == ['Hola, Marta. ¿Nos vemos el viernes?\n\nUn saludo, Luis.']      # lo editado, no el original


def test_no_se_envia_un_texto_con_marcadores_ni_vacio(app):
    at = app('correo_orientador')
    at.chat_input[0].set_value('escribe a mi orientador').run()
    for malo, frase in (('Hola [Nombre del orientador]', 'huecos por rellenar'), ('   ', 'vacío')):
        at.text_area[0].set_value(malo).run()
        next(b for b in at.button if b.label == 'Enviar al orientador').click().run()
        assert any(frase in e.value for e in at.error), malo
    assert app.puente.enviados == []
    assert any('Borrador pendiente' in s.value for s in at.subheader)     # el borrador sigue pendiente


def test_descartar_no_envia(app):
    at = app('correo_orientador')
    at.chat_input[0].set_value('escribe a mi orientador').run()
    next(b for b in at.button if b.label == 'Descartar').click().run()
    assert app.puente.enviados == [] and any('No lo he enviado' in t for t in textos(at))


def sin_google(monkeypatch):
    monkeypatch.setattr(servicios, 'estado_google', lambda: {'credenciales': False, 'tokens': {'drive': False, 'calendar': False, 'gmail': False},
                                                              'orientador': None, 'lista': False, 'hoja_notas_id': None})


def test_formulario_de_notas_esta_en_el_area_principal_y_con_cabeceras(app, monkeypatch):
    sin_google(monkeypatch)
    at = app('nota_admision', seccion='Mis notas')
    assert any('La parte de Google no está lista' in w.value for w in at.sidebar.warning)
    # el formulario ya no vive en la barra lateral: no hay editor ni número de media ahí
    assert not at.sidebar.number_input and not at.sidebar.text_input and not [e for e in at.sidebar if e.type == 'dataframe']
    # la media es un campo de texto (coma o punto) en el área principal, ya no un número
    assert not at.main.number_input and 'Nota media de Bachillerato (0-10, sin Religión)' in [e.label for e in at.main.text_input]
    assert any(e.label == 'Introducir mis notas a mano' for e in at.expander)
    # el editor está dentro del formulario del área principal y es la primera tabla de la página (la de la traza va después)
    cabeceras = json.loads(at.dataframe[0].proto.columns)
    assert all(c in cabeceras for c in ('Asignatura', 'Nota', 'Fase', 'Ponderación', 'Segunda lengua'))
    assert at.dataframe[0].proto.editing_mode == 2   # DYNAMIC: se pueden añadir filas


def test_tabla_a_notas_ignora_filas_vacias_y_traduce_las_columnas():
    tabla = tabla_vacia()
    tabla.loc[0, ['Asignatura', 'Nota', 'Fase', 'Ponderación']] = ['Matemáticas II', 8.5, 'acceso', '0,2']
    tabla.loc[1, ['Asignatura', 'Nota', 'Fase']] = ['Inglés', 7.0, 'admisión']
    tabla.loc[1, 'Segunda lengua'] = True
    tabla.loc[2, 'Nota'] = 9.0                       # sin asignatura: se ignora
    d = tabla_a_notas(tabla, 8.5)
    assert d == {'nota_media_bachillerato': 8.5, 'materias': [
        {'asignatura': 'Matemáticas II', 'nota': 8.5, 'fase': 'acceso', 'ponderacion': '0,2', 'segunda_lengua': ''},
        {'asignatura': 'Inglés', 'nota': 7.0, 'fase': 'admisión', 'ponderacion': '', 'segunda_lengua': 'sí'}]}


def test_nota_con_notas_a_mano_sin_google(app, monkeypatch):
    sin_google(monkeypatch)
    at = app('nota_admision', seccion='Mis notas')
    at.text_input(key='media_notas').set_value('8,5')
    filas = [('Acceso 1', 8.0, 'acceso', None), ('Acceso 2', 8.0, 'acceso', None), ('Acceso 3', 7.74, 'acceso', None),
             ('Matemáticas II', 8.5, 'acceso', '0,2'), ('Física', 7.5, 'admisión', '0,2')]
    at.session_state['editor_notas'] = {'edited_rows': {i: {'Asignatura': n, 'Nota': nota, 'Fase': fase, 'Ponderación': pond}
                                                         for i, (n, nota, fase, pond) in enumerate(filas)},
                                        'added_rows': [], 'deleted_rows': []}
    next(b for b in at.button if b.label == 'Usar estas notas').click().run()
    assert not at.exception
    assert at.session_state.notas_manuales is not None
    ir_a(at, 'Chat')
    at.chat_input[0].set_value('calcula mi nota de admisión').run()
    assert not at.exception
    assert any('11,524' in t and 'las notas introducidas a mano' in t for t in textos(at))


def test_crear_hoja_de_notas(app):
    at = app('normativa')
    next(b for b in at.sidebar.button if b.label == 'Crear mi hoja de notas').click().run()
    assert any('Hoja creada' in s.value and 'docs.google.com/spreadsheets/d/H1' in s.value for s in at.sidebar.success)
    assert any('Ábrela con la cuenta de Google conectada, rellénala y luego pídeme «calcula mi nota de admisión»' in m.value for m in at.sidebar.markdown)


def test_la_columna_ponderacion_tiene_ancho_suficiente_y_la_tabla_cabe(app, monkeypatch):
    from app.tabla_notas import ANCHOS_TABLA
    sin_google(monkeypatch)
    at = app('nota_admision', seccion='Mis notas')
    config = json.loads(at.dataframe[0].proto.columns)
    anchos = {k: v.get('width') for k, v in config.items() if k in ANCHOS_TABLA}
    assert anchos['Ponderación'] >= 120                       # «Ponderación» (11 letras) y su desplegable se ven enteros
    assert anchos == {k: ANCHOS_TABLA[k] for k in anchos} and len(anchos) == 5
    assert sum(ANCHOS_TABLA.values()) <= 620                  # con el margen del editor cabe en la columna central de Streamlit con la barra lateral abierta


# --- datos de contacto del estudiante (sesión 6) ---------------------------------------------------------------------------

def campos_contacto(at):
    return {t.label: t for t in at.main.text_input}


def test_los_campos_de_contacto_estan_junto_a_la_tabla_de_notas(app):
    at = app('correo_orientador', seccion='Mis datos')
    # los tres campos de contacto están en el área principal y ninguno en la barra lateral (no se compara el conjunto exacto de campos)
    assert set(campos_contacto(at)) >= {'Mi nombre', 'Nombre de mi orientador', 'Correo de mi orientador'}
    assert any(e.label == 'Mis datos de contacto (para el correo a mi orientador)' for e in at.expander)
    assert not at.sidebar.text_input                                   # ya no se configuran en la barra lateral ni en .env


def test_lo_guardado_en_los_campos_llega_al_agente_de_correo(app):
    at = app('correo_orientador', seccion='Mis datos')
    c = campos_contacto(at)
    c['Mi nombre'].set_value('Luis Pérez')
    c['Nombre de mi orientador'].set_value('Marta Gil')
    c['Correo de mi orientador'].set_value(' marta.gil@instituto.es ')
    next(b for b in at.button if b.label == 'Guardar mis datos').click().run()
    assert any('Datos guardados' in x.value for x in at.success)
    ir_a(at, 'Chat')
    at.chat_input[0].set_value('escribe a mi orientador').run()
    contacto = AccionesFalso.ultimo_contacto
    assert (contacto.nombre_estudiante, contacto.nombre_orientador, contacto.correo_orientador) == ('Luis Pérez', 'Marta Gil', 'marta.gil@instituto.es')


def test_un_correo_no_valido_no_se_guarda(app):
    at = app('correo_orientador', seccion='Mis datos')
    for malo in ('marta', 'a@b.es, c@d.es'):
        campos_contacto(at)['Correo de mi orientador'].set_value(malo)
        next(b for b in at.button if b.label == 'Guardar mis datos').click().run()
        assert any('no es válido' in e.value for e in at.error), malo
    assert at.session_state['contacto_manual'] is None


def test_el_aviso_de_falta_de_correo_sale_como_respuesta(app, monkeypatch):
    from app.agentes.acciones import AgenteAcciones
    from app.contacto import MENSAJE_FALTA_CORREO
    monkeypatch.setattr(servicios, 'estado_google', lambda: {'credenciales': True, 'tokens': {'drive': True, 'calendar': True, 'gmail': True},
                                                              'orientador': None, 'lista': True, 'hoja_notas_id': 'H1'})
    r = AgenteAcciones(None, None, cliente=object()).ejecutar('correo_orientador', 'escribe')
    assert not r.ok and r.error == MENSAJE_FALTA_CORREO and 'Correo de tu orientador' in r.error


# --- plan de estudio: tarjeta para sustituir el plan anterior ---------------------------------------------------------------

def pedir_plan(app, existentes):
    app.puente.existentes = existentes
    at = app('plan_estudio', acciones=AccionesPlan())
    at.chat_input[0].set_value('Hazme un plan de estudio para esta semana').run()
    assert not at.exception
    return at


def tiene_tarjeta_plan(at):
    return any('Plan de estudio pendiente' in s.value for s in at.subheader)


def test_calendario_vacio_crea_el_plan_sin_tarjeta(app):
    at = pedir_plan(app, existentes=0)
    assert not tiene_tarjeta_plan(at) and app.puente.plan_llamadas == [False]
    assert any('He creado 1 sesiones' in t for t in textos(at))


def test_con_plan_anterior_sale_la_tarjeta_con_la_pregunta_exacta(app):
    at = pedir_plan(app, existentes=6)
    assert tiene_tarjeta_plan(at) and app.puente.plan_llamadas == [False]       # solo se ha preguntado: nada borrado
    pregunta = PREGUNTA_SUSTITUIR.format(n=6)
    assert pregunta == ('Ya tienes un plan con 6 sesiones en el calendario «Nota en Claro · Estudio». '
                        'Si lo sustituyes, se borrarán todas, también las que hayas editado. ¿Sustituirlo?')
    assert any(m.value == pregunta for m in at.markdown)
    assert any('Estudio: Física' in m.value for m in at.markdown if m.value.startswith('Plan propuesto'))
    assert {b.label for b in at.button} >= {'Sustituir mi plan', 'Cancelar'}


def test_cancelar_no_llama_a_aplicar_plan_con_confirmacion_y_lo_dice(app):
    at = pedir_plan(app, existentes=6)
    next(b for b in at.button if b.label == 'Cancelar').click().run()
    assert app.puente.plan_llamadas == [False]                  # ninguna llamada confirmada: el plan anterior sigue igual
    assert any('No he cambiado tu calendario: tu plan anterior sigue igual.' in t for t in textos(at))
    assert not tiene_tarjeta_plan(at)


def test_sustituir_mi_plan_llama_con_confirmado_y_lo_dice(app):
    at = pedir_plan(app, existentes=6)
    next(b for b in at.button if b.label == 'Sustituir mi plan').click().run()
    assert app.puente.plan_llamadas == [False, True]
    assert any('He creado 1 sesiones' in t and 'He borrado las 6 sesiones del plan anterior' in t for t in textos(at))
    assert not tiene_tarjeta_plan(at)


def test_pedir_otro_plan_reemplaza_la_propuesta_pendiente(app):
    at = pedir_plan(app, existentes=6)
    app.puente.existentes = 4
    at.chat_input[0].set_value('Hazme otro plan').run()
    assert [s for s in at.subheader if 'Plan de estudio pendiente' in s.value] and \
        any(m.value == PREGUNTA_SUSTITUIR.format(n=4) for m in at.markdown)
    assert not any(m.value == PREGUNTA_SUSTITUIR.format(n=6) for m in at.markdown if m.value.startswith('Ya tienes'))


def test_la_traza_muestra_los_campos_del_plan_y_ninguna_celda_dice_none(app):
    at = pedir_plan(app, existentes=6)
    next(b for b in at.button if b.label == 'Sustituir mi plan').click().run()
    filas = at.dataframe[-1].value
    assert 'detalle' in filas.columns
    paso = filas[(filas['herramienta'] == 'aplicar_plan_estudio') & (filas['detalle'] != '')].iloc[-1]
    for trozo in ('existentes=6', 'borrados=6', 'no_borrados=0', 'creados=1', 'calendario=Nota en Claro · Estudio',
                  'calendario_id=CAL', 'confirmado_por_usuario=sí'):
        assert trozo in paso['detalle']
    assert 'Física' not in paso['detalle'] and '2026' not in paso['detalle']      # nunca títulos ni fechas
    assert not filas.isin(['None']).any().any() and not filas.isna().any().any()


def test_cancelar_deja_cancelado_en_el_detalle_de_la_traza(app):
    at = pedir_plan(app, existentes=6)
    next(b for b in at.button if b.label == 'Cancelar').click().run()
    assert any('cancelado=sí' in d for d in at.dataframe[-1].value['detalle'])


class OrquestadorContado:
    """Orquestador falso que cuenta cuántas veces se le pide cada petición."""
    llamadas = []

    def atender(self, peticion, **kw):
        OrquestadorContado.llamadas.append(peticion)
        time.sleep(0.05)
        yield {'resultado': {'intencion': 'nota_admision', 'texto': f'respuesta a {peticion}'}}


def test_la_peticion_se_procesa_una_vez_aunque_el_estudiante_toque_otro_control(app, monkeypatch):
    OrquestadorContado.llamadas = []
    at = app('nota_admision')
    monkeypatch.setattr(servicios, 'crear_orquestador', lambda rec, traza: OrquestadorContado())
    at.chat_input[0].set_value('calcula mi nota').run()
    next(s for s in at.sidebar.slider if s.label == 'Fin de semana').set_range(12, 20).run()     # toca otro control: recarga el script
    at.run()
    assert not at.exception and OrquestadorContado.llamadas == ['calcula mi nota']
    assert textos(at).count('respuesta a calcula mi nota') == 1 and at.session_state.trabajo is None


def test_dos_peticiones_seguidas_se_procesan_cada_una_una_vez_y_en_orden(app, monkeypatch):
    OrquestadorContado.llamadas = []
    at = app('nota_admision')
    monkeypatch.setattr(servicios, 'crear_orquestador', lambda rec, traza: OrquestadorContado())
    at.chat_input[0].set_value('primera').run()
    at.chat_input[0].set_value('segunda').run()
    assert OrquestadorContado.llamadas == ['primera', 'segunda']
    assert [t for r, t in at.session_state.mensajes] == ['primera', 'respuesta a primera', 'segunda', 'respuesta a segunda']


def test_una_peticion_repetida_mientras_otra_igual_sigue_trabajando_no_se_cuela(app, monkeypatch):
    OrquestadorContado.llamadas = []
    at = app('nota_admision')
    monkeypatch.setattr(servicios, 'crear_orquestador', lambda rec, traza: OrquestadorContado())
    soltar = threading.Event()
    at.session_state.trabajo = Trabajo('calcula mi nota', lambda: iter(soltar.wait(5) and []))     # una igual sigue en marcha
    at.chat_input[0].set_value('calcula mi nota').run()          # la recarga que entrega otra vez el mismo texto
    soltar.set()
    assert OrquestadorContado.llamadas == [] and at.session_state.pendientes == []
    assert [r for r, t in at.session_state.mensajes] == []


def test_la_columna_detalle_va_justo_despues_de_herramienta_y_cancelar_lo_dice(app):
    at = pedir_plan(app, existentes=6)
    next(b for b in at.button if b.label == 'Cancelar').click().run()
    columnas = list(at.dataframe[-1].value.columns)
    assert columnas.index('detalle') == columnas.index('herramienta') + 1
    assert any('cancelado=sí' in d for d in at.dataframe[-1].value['detalle'])
    assert any('No he cambiado tu calendario: tu plan anterior sigue igual.' in t for t in textos(at))


# --- tu horario de estudio (1.2) ---------------------------------------------------------------------------------------------

def test_la_franja_por_defecto_llega_al_orquestador(app):
    AccionesPlan.franjas.clear()
    at = pedir_plan(app, existentes=0)
    assert [s.label for s in at.sidebar.slider] == ['Entre semana', 'Fin de semana']
    assert [s.value for s in at.sidebar.slider] == [(16, 21), (10, 20)]
    assert AccionesPlan.franjas == [{'laborable': (16, 21), 'fin_de_semana': (10, 20)}]


def test_la_franja_cambiada_llega_al_orquestador_y_a_la_propuesta_pendiente(app):
    AccionesPlan.franjas.clear()
    app.puente.existentes = 6
    at = app('plan_estudio', acciones=AccionesPlan())
    next(s for s in at.sidebar.slider if s.label == 'Entre semana').set_range(18, 20)
    at.chat_input[0].set_value('Hazme un plan de estudio').run()
    assert not at.exception
    assert AccionesPlan.franjas == [{'laborable': (18, 20), 'fin_de_semana': (10, 20)}]
    assert at.session_state.plan_pendiente['franja'] == {'laborable': (18, 20), 'fin_de_semana': (10, 20)}


def test_un_rango_de_menos_de_una_hora_da_error_y_usa_el_de_por_defecto(app):
    AccionesPlan.franjas.clear()
    at = app('plan_estudio', acciones=AccionesPlan())
    next(s for s in at.sidebar.slider if s.label == 'Fin de semana').set_range(12, 12)
    at.chat_input[0].set_value('Hazme un plan de estudio').run()
    assert any('al menos 1 hora' in e.value for e in at.sidebar.error)
    assert AccionesPlan.franjas == [{'laborable': (16, 21), 'fin_de_semana': (10, 20)}]


# --- selector de la fuente de notas (1.3) --------------------------------------------------------------------------------------

class OrquestadorEspia:
    """Orquestador falso que guarda con qué fuente de notas se le pide calcular."""
    fuentes = []

    def __init__(self, *a, **kw):
        pass

    def atender(self, peticion, notas_manuales=None, contacto_manual=None, franja=None, fuente_notas=None):
        OrquestadorEspia.fuentes.append((fuente_notas, notas_manuales is not None))
        yield {'resultado': {'intencion': 'nota_admision', 'texto': 'ok'}}


def con_espia(app, monkeypatch):
    OrquestadorEspia.fuentes = []
    at = app('nota_admision')
    monkeypatch.setattr(servicios, 'crear_orquestador', lambda rec, traza: OrquestadorEspia())
    return at


def test_el_selector_de_fuente_esta_visible_con_su_linea_explicativa_y_por_defecto_es_la_hoja(app):
    at = app('nota_admision')
    r = at.sidebar.radio(key='fuente_notas')
    assert r.label == '¿Con qué notas calculo?' and r.options == ['Hoja de Google', 'Simulación a mano'] and r.value == 'Hoja de Google'
    assert any('El plan de estudio y el informe usan siempre tu hoja de Google, porque actúan sobre tus datos reales. '
               'La simulación a mano sirve para probar escenarios.' in c.value for c in at.sidebar.caption)


def test_sin_google_el_selector_empieza_en_simulacion_a_mano(app, monkeypatch):
    sin_google(monkeypatch)
    at = app('nota_admision')
    assert at.sidebar.radio(key='fuente_notas').value == 'Simulación a mano'


def test_la_fuente_elegida_llega_al_orquestador(app, monkeypatch):
    at = con_espia(app, monkeypatch)
    at.chat_input[0].set_value('calcula mi nota').run()
    at.sidebar.radio(key='fuente_notas').set_value('Simulación a mano').run()
    at.chat_input[0].set_value('calcula mi nota otra vez').run()
    assert not at.exception
    assert [f for f, _ in OrquestadorEspia.fuentes] == ['hoja', 'formulario']


def test_con_notas_a_mano_guardadas_y_fuente_hoja_se_lee_la_hoja(app, monkeypatch):
    at = app('nota_admision')
    at.session_state['notas_manuales'] = {'nota_media_bachillerato': 8.5, 'materias': []}
    monkeypatch.setattr(servicios, 'crear_orquestador', lambda rec, traza: OrquestadorEspia())
    OrquestadorEspia.fuentes = []
    at.chat_input[0].set_value('calcula mi nota').run()
    assert OrquestadorEspia.fuentes == [('hoja', True)]       # las notas a mano están guardadas, pero se pide la hoja


def test_simulacion_a_mano_sin_notas_guardadas_lo_dice_de_punta_a_punta(app, monkeypatch):
    at = app('nota_admision')
    at.sidebar.radio(key='fuente_notas').set_value('Simulación a mano').run()
    at.chat_input[0].set_value('calcula mi nota de admisión').run()
    assert not at.exception
    assert any('Has elegido «Simulación a mano», pero aún no has guardado notas' in t for t in textos(at))


# --- tabla a mano y media con coma, sin «None» (1.4) -------------------------------------------------------------------------

def guardar_notas(at, filas, media):
    """Rellena el editor con `filas` [(asignatura, nota, fase, ponderación)] y la media, y pulsa «Usar estas notas»."""
    if at.session_state.seccion != 'Mis notas':
        ir_a(at, 'Mis notas')
    at.text_input(key='media_notas').set_value(media)
    at.session_state['editor_notas'] = {'edited_rows': {i: {'Asignatura': n, 'Nota': nota, 'Fase': fase, 'Ponderación': pond}
                                                         for i, (n, nota, fase, pond) in enumerate(filas)},
                                        'added_rows': [], 'deleted_rows': []}
    return next(b for b in at.button if b.label == 'Usar estas notas').click().run()


def test_la_tabla_inicial_no_tiene_celdas_none(app, monkeypatch):
    sin_google(monkeypatch)
    at = app('nota_admision', seccion='Mis notas')
    editor = at.dataframe[0].value
    assert not editor.isna().any().any() and not editor.isin(['None']).any().any()
    assert list(editor['Nota']) == [''] * len(editor)
    config = json.loads(at.dataframe[0].proto.columns)
    assert config['Nota']['type_config']['type'] == 'text' and config['Nota']['type_config']['validate'] == PATRON_NOTA     # texto con coma


def test_la_nota_con_punto_se_guarda_como_numero_y_se_muestra_con_coma(app, monkeypatch):
    sin_google(monkeypatch)
    at = app('nota_admision')
    guardar_notas(at, [('Matemáticas II', '8.5', 'acceso', '0,2'), ('Física', '7,25', 'admisión', None)], '8.5')
    assert not at.exception
    materias = at.session_state.notas_manuales['materias']
    assert [(m['asignatura'], m['nota']) for m in materias] == [('Matemáticas II', 8.5), ('Física', 7.25)]
    # tras guardar, lo que se ve es siempre la coma: en la tabla y en la media
    assert list(at.dataframe[0].value['Nota'])[:2] == ['8,5', '7,25']
    assert at.text_input(key='media_notas').value == '8,5'
    assert any('Notas guardadas' in s.value for s in at.success)


def test_la_media_con_punto_se_muestra_con_coma_y_el_calculo_la_entiende(app, monkeypatch):
    sin_google(monkeypatch)
    at = app('nota_admision')
    filas = [('Acceso 1', '8', 'acceso', None), ('Acceso 2', '8', 'acceso', None), ('Acceso 3', '7.74', 'acceso', None),
             ('Matemáticas II', '8.5', 'acceso', '0,2'), ('Física', '7,5', 'admisión', '0,2')]
    guardar_notas(at, filas, '8.5')
    assert at.text_input(key='media_notas').value == '8,5'
    ir_a(at, 'Chat')
    at.chat_input[0].set_value('calcula mi nota de admisión').run()
    assert any('11,524' in t and 'las notas introducidas a mano' in t for t in textos(at))


def test_una_nota_fuera_de_rango_da_error_y_no_se_guarda(app, monkeypatch):
    sin_google(monkeypatch)
    at = app('nota_admision')
    guardar_notas(at, [('Física', '11', 'acceso', None)], '8')
    assert at.session_state.notas_manuales is None and any('0 a 10' in e.value and 'Física' in e.value for e in at.error)


def test_una_media_que_no_vale_da_error_y_no_se_guarda(app, monkeypatch):
    sin_google(monkeypatch)
    at = app('nota_admision')
    guardar_notas(at, [('Física', '8', 'acceso', None)], 'abc')
    assert at.session_state.notas_manuales is None and any('La nota media' in e.value for e in at.error)


def test_lo_editado_despues_de_guardar_se_suma_a_la_tabla_normalizada(app, monkeypatch):
    sin_google(monkeypatch)
    at = app('nota_admision')
    guardar_notas(at, [('Física', '8.5', 'acceso', None)], '')
    at.session_state['editor_notas'] = {'edited_rows': {1: {'Asignatura': 'Inglés', 'Nota': '9'}}, 'added_rows': [], 'deleted_rows': []}
    next(b for b in at.button if b.label == 'Usar estas notas').click().run()
    assert [(m['asignatura'], m['nota']) for m in at.session_state.notas_manuales['materias']] == [('Física', 8.5), ('Inglés', 9.0)]


# --- .env.example sin datos de ejemplo (1.5) ---------------------------------------------------------------------------------

def test_env_example_trae_vacios_el_correo_y_los_dos_nombres():
    texto = (Path(__file__).resolve().parents[1] / '.env.example').read_text(encoding='utf-8')
    valores = {l.split('=', 1)[0]: l.split('=', 1)[1].strip() for l in texto.splitlines() if l and not l.startswith('#') and '=' in l}
    assert valores['ORIENTADOR_EMAIL'] == '' and valores['NOMBRE_ESTUDIANTE'] == '' and valores['NOMBRE_ORIENTADOR'] == ''
    assert valores['ZONA_HORARIA'] == 'Europe/Madrid'


def test_con_env_example_vacio_no_hay_valor_por_defecto(monkeypatch):
    from app import contacto
    for k in ('ORIENTADOR_EMAIL', 'NOMBRE_ESTUDIANTE', 'NOMBRE_ORIENTADOR'):
        monkeypatch.setenv(k, '')
    c = contacto.desde_env()
    assert (c.nombre_estudiante, c.nombre_orientador, c.correo_orientador) == ('', '', '') and not c.correo_ok


# --- panel de notas en gráfico (2.6) -------------------------------------------------------------------------------------------

def graficos(at):
    return at.get('arrow_vega_lite_chart') + at.get('vega_lite_chart')


def boton(at, etiqueta):
    return next(b for b in at.button if b.label == etiqueta)


def test_el_grafico_aparece_con_notas_a_mano_y_nombra_la_fuente(app):
    at = app('nota_admision', seccion='Mis notas')
    at.radio(key='fuente_notas').set_value('Simulación a mano').run()
    assert not graficos(at) and any('Aún no has guardado notas a mano' in c.value for c in at.caption)
    guardar_notas(at, [('Física', '8.5', 'acceso', '0,2')], '8,5')
    assert len(graficos(at)) == 1 and any('las notas introducidas a mano' in c.value for c in at.caption)
    assert not any('Cargar mis notas de la hoja' == b.label for b in at.button)


def test_cargar_notas_de_la_hoja_llama_una_vez_a_leer_notas_y_no_en_cada_recarga(app):
    at = app('nota_admision', seccion='Mis notas')
    assert not graficos(at) and getattr(app.puente, 'lecturas', 0) == 0
    boton(at, 'Cargar mis notas de la hoja').click().run()
    at.run()
    at.run()
    assert app.puente.lecturas == 1 and len(graficos(at)) == 1
    assert any('Sin nota:' in m.value and 'Dibujo' in m.value for m in at.markdown)
    assert any('tu hoja de Google' in c.value for c in at.caption)
    assert any(p.get('herramienta') == 'leer_notas' and p.get('agente') == 'interfaz' for p in at.session_state.traza.pasos)


def test_el_grafico_no_usa_dataframes_nuevos(app):
    at = app('nota_admision', seccion='Mis notas')
    boton(at, 'Cargar mis notas de la hoja').click().run()
    assert len(at.dataframe) == 1          # solo el editor: la traza vive en «Chat» y el gráfico no añade ninguna tabla


# --- ¿Qué nota necesito? (2.7) -----------------------------------------------------------------------------------------------

def calcular_necesito(at, corte):
    at.text_input[next(i for i, t in enumerate(at.text_input) if t.label == 'Nota de corte que buscas')].set_value(corte)
    return boton(at, 'Calcular').click().run()


def alertas(at):
    return [e.value for e in at.warning] + [e.value for e in at.success] + [e.value for e in at.error]


def test_que_nota_necesito_con_notas_a_mano_da_9_y_el_supuesto(app):
    at = app('nota_admision')
    at.radio(key='fuente_notas').set_value('Simulación a mano').run()
    guardar_notas(at, [('Física', '8', 'acceso', '0,2')], '8')
    calcular_necesito(at, '12')
    assert any('9,00' in t and '9,000' not in t and 'misma nota en todos los exámenes de la PAU' in t for t in alertas(at))


def test_que_nota_necesito_imposible_con_14_5(app):
    at = app('nota_admision')
    at.radio(key='fuente_notas').set_value('Simulación a mano').run()
    guardar_notas(at, [('Física', '8', 'acceso', '0,2')], '8')
    calcular_necesito(at, '14,5')
    assert any('Imposible' in w.value for w in at.warning)


def test_que_nota_necesito_sin_notas_lo_dice_y_no_calcula(app):
    at = app('nota_admision', seccion='Mis notas')
    calcular_necesito(at, '12')                       # fuente «Hoja de Google» y aún no cargada
    assert any('Cargar mis notas de la hoja' in w.value for w in at.warning)
    assert not getattr(app.puente, 'lecturas', 0)     # no lee la hoja por su cuenta


# --- cuenta atrás hasta la PAU (2.8) ---------------------------------------------------------------------------------------------

def con_fecha(at, fecha):
    at.session_state['fecha_pau'] = fecha
    return at.run()


def test_sin_fecha_no_se_muestra_nada_de_la_cuenta_atras(app):
    at = app('nota_admision')
    assert not at.metric and not any('primer examen' in w.value for w in at.warning)
    assert [d.label for d in at.sidebar.date_input] == ['Fecha de tu primer examen de la PAU']


def test_fecha_futura_muestra_los_dias_y_la_pasada_avisa(app):
    from datetime import timedelta
    from app import cuenta_atras
    at = app('nota_admision')
    con_fecha(at, cuenta_atras.hoy() + timedelta(days=10))
    assert [(m.label, m.value) for m in at.metric] == [('Días para mi primer examen', '10')]
    con_fecha(at, cuenta_atras.hoy() - timedelta(days=1))
    assert not at.metric and any('Esa fecha ya ha pasado (hace 1 días)' in w.value for w in at.warning)
    con_fecha(at, cuenta_atras.hoy())
    assert any('¡Hoy es tu primer examen!' in s.value for s in at.success)
    con_fecha(at, None)
    assert not at.metric and not at.warning


# --- secciones con aspecto de pestañas (sesión 13) -----------------------------------------------------------------------------

def seccion_actual(at):
    return at.segmented_control(key='seccion').value


def test_la_barra_tiene_tres_secciones_en_orden_y_se_abre_en_chat(app):
    at = app('normativa')
    barra = at.segmented_control(key='seccion')
    assert barra.options == ['Mis notas', 'Mis datos', 'Chat'] and barra.value == 'Chat'
    assert at.chat_input and not at.main.text_input and [e.label for e in at.expander] == ['Traza de la sesión']      # solo se dibuja el Chat


def test_cada_seccion_dibuja_solo_lo_suyo(app):
    at = app('normativa', seccion='Mis notas')
    assert {e.label for e in at.expander} == {'Introducir mis notas a mano', 'Mis notas en gráfico', '¿Qué nota necesito?'}
    assert not at.chat_input and not at.main.subheader
    ir_a(at, 'Mis datos')
    assert [e.label for e in at.expander] == ['Mis datos de contacto (para el correo a mi orientador)'] and not at.chat_input
    ir_a(at, 'Chat')
    assert [e.label for e in at.expander] == ['Traza de la sesión'] and at.chat_input


def test_la_seccion_no_cambia_con_las_recargas_ni_mientras_el_modelo_trabaja(app, monkeypatch):
    OrquestadorContado.llamadas = []
    at = app('nota_admision', seccion='Mis datos')
    monkeypatch.setattr(servicios, 'crear_orquestador', lambda rec, traza: OrquestadorContado())
    at.session_state.pendientes.append('calcula mi nota')          # el modelo se pone a trabajar con el estudiante fuera del chat
    at.run()
    assert seccion_actual(at) == 'Mis datos' and OrquestadorContado.llamadas == ['calcula mi nota']
    assert at.session_state.trabajo is None and not at.chat_input and not at.chat_message      # se ha vigilado sin dibujar el chat
    next(s for s in at.sidebar.slider if s.label == 'Fin de semana').set_range(12, 20).run()    # tocar otro control tampoco la cambia
    at.run()
    assert seccion_actual(at) == 'Mis datos'
    ir_a(at, 'Chat')
    assert 'respuesta a calcula mi nota' in textos(at)             # la respuesta estaba esperando en el chat


def test_la_seccion_tampoco_cambia_si_el_modelo_trabaja_estando_en_el_chat(app, monkeypatch):
    OrquestadorContado.llamadas = []
    at = app('nota_admision')
    monkeypatch.setattr(servicios, 'crear_orquestador', lambda rec, traza: OrquestadorContado())
    at.chat_input[0].set_value('hola').run()
    at.run()
    assert seccion_actual(at) == 'Chat' and 'respuesta a hola' in textos(at)
    ir_a(at, 'Mis notas')
    at.run()
    assert seccion_actual(at) == 'Mis notas'


def test_la_media_escrita_sobrevive_a_cambiar_de_seccion(app, monkeypatch):
    sin_google(monkeypatch)
    at = app('nota_admision', seccion='Mis notas')
    guardar_notas(at, [('Física', '8.5', 'acceso', None)], '8.5')
    ir_a(at, 'Chat')
    ir_a(at, 'Mis notas')
    assert at.text_input(key='media_notas').value == '8,5' and at.session_state.notas_manuales is not None


def test_con_un_plan_pendiente_en_otra_pestana_sale_un_aviso_que_lleva_al_chat(app):
    at = pedir_plan(app, existentes=6)
    assert not any('pendiente de confirmar' in w.value for w in at.warning)      # en el chat no hace falta el aviso: la tarjeta está ahí
    ir_a(at, 'Mis notas')
    assert any(w.value == 'Tienes un plan de estudio pendiente de confirmar en «Chat».' for w in at.warning)
    assert not tiene_tarjeta_plan(at)                                           # la tarjeta solo se dibuja en «Chat»
    boton(at, 'Ir a «Chat»').click().run()
    assert seccion_actual(at) == 'Chat' and tiene_tarjeta_plan(at)
    assert not any('pendiente de confirmar' in w.value for w in at.warning) and app.puente.plan_llamadas == [False]


def test_con_un_borrador_pendiente_en_otra_pestana_sale_el_aviso_y_enviar_sigue_pidiendo_confirmacion(app):
    at = app('correo_orientador')
    at.chat_input[0].set_value('escribe a mi orientador').run()
    ir_a(at, 'Mis datos')
    assert any(w.value == 'Tienes un borrador de correo pendiente de confirmar en «Chat».' for w in at.warning)
    assert not app.puente.enviados and 'Enviar al orientador' not in [b.label for b in at.button]
    boton(at, 'Ir a «Chat»').click().run()
    assert seccion_actual(at) == 'Chat' and any('Borrador pendiente' in s.value for s in at.subheader) and not app.puente.enviados


def test_sin_nada_pendiente_no_hay_aviso(app):
    at = app('normativa', seccion='Mis notas')
    assert not at.warning and 'Ir a «Chat»' not in [b.label for b in at.button]


# --- sesión 14: «¿Qué nota necesito?» dice de dónde sale la media -------------------------------------------------------------

def test_que_nota_necesito_dice_que_la_media_sale_de_las_notas_a_mano_y_explica_el_imposible(app):
    at = app('nota_admision')
    at.radio(key='fuente_notas').set_value('Simulación a mano').run()
    guardar_notas(at, [('Física', '8', 'acceso', '0,2')], '8')
    calcular_necesito(at, '13')
    assert any('Con tu media de Bachillerato de 8 (de las notas que has escrito a mano), el máximo que puedes sacar es 12,800' in w.value
               and 'al menos 8,34' in w.value for w in at.warning)


def test_que_nota_necesito_dice_que_la_media_sale_de_la_hoja_de_google(app):
    at = app('nota_admision', seccion='Mis notas')
    at.session_state['notas_hoja'] = {'nota_media_bachillerato': 8, 'materias': []}
    at.run()
    calcular_necesito(at, '13')
    assert any('Con tu media de Bachillerato de 8 (de tu hoja de Google), el máximo que puedes sacar es 12,800, aunque saques un 10 en todo. '
               'Para llegar a 13 necesitarías una media de Bachillerato de al menos 8,34.' in w.value for w in at.warning)


@pytest.mark.parametrize('seccion', ['Chat', 'Mis notas', 'Mis datos'])
def test_el_aviso_de_que_es_una_ia_sale_en_las_tres_pestanas(app, seccion):
    """Artículo 50.1 del AI Act: el aviso está siempre a la vista, sea cual sea la pestaña."""
    aviso = ('Nota en Claro es un asistente de inteligencia artificial: puede equivocarse. '
             'Comprueba siempre la fuente citada y consulta las dudas importantes con tu orientador.')
    at = app(None, seccion=seccion)
    assert any(c.value == aviso for c in at.caption)
