"""Interfaz Streamlit de Nota en Claro: chat -> coordinador -> trabajador. No se lanza a mano: la arranca `python -m app.app`.

- Chat con streaming para la normativa; para las acciones, un aviso de espera.
- Correo al orientador: se muestra el borrador y solo «Enviar» (confirmación explícita) lo manda.
- Plan de estudio: si ya hay sesiones en el calendario, solo «Sustituir mi plan» (confirmación explícita) las borra.
- Notas: se pueden leer de la hoja «Mis notas» de Drive o introducir a mano (funciona sin Google).
- Panel «Traza de la sesión» con cada paso: agente, herramienta, permiso, tokens, segundos y fallos.
- Tres secciones en una barra con aspecto de pestañas («Mis notas», «Mis datos», «Chat»); se abre en «Chat». La elegida vive en el estado
  de la sesión (no es `st.tabs`: mientras el modelo trabaja la página se recarga sola y `st.tabs` puede volver a la primera pestaña).
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

import altair as alt  # noqa: E402
import pandas as pd  # noqa: E402

from app import cuenta_atras, panel_notas, peticiones, servicios  # noqa: E402
from app.agentes import plan, plan_calendario  # noqa: E402
from app.agentes.traza import Traza, fila_tabla  # noqa: E402
from app.agentes.verificador import correo_valido, marcadores  # noqa: E402
from app.agentes import nota_necesaria  # noqa: E402
from app.agentes.nota_admision import a_decimal  # noqa: E402
from app.mcp_servers import comun  # noqa: E402
from app.tabla_notas import (ANCHOS_TABLA, OPCIONES_FASE, OPCIONES_PONDERACION, PATRON_NOTA, con_coma, nota_a_float, normalizar_tabla,  # noqa: E402
                             tabla_a_notas, tabla_vacia)



FUENTES_NOTAS = ['Hoja de Google', 'Simulación a mano']      # selector de la barra lateral: de dónde sale la nota que calcula la calculadora
FUENTE_DE = {'Hoja de Google': 'hoja', 'Simulación a mano': 'formulario'}
SECCIONES = ['Mis notas', 'Mis datos', 'Chat']      # orden de la barra de pestañas; al abrir la app se muestra «Chat»
SECCION_INICIAL = 'Chat'
CAMPOS_QUE_SOBREVIVEN = ('media_notas', 'corte_notas', 'pond_a', 'pond_b')   # widgets que solo se dibujan en «Mis notas»
INSTRUCCIONES_HOJA = ('Ábrela con la cuenta de Google conectada, rellénala y luego pídeme «calcula mi nota de admisión».')


@st.cache_resource
def cargar_recursos():
    return servicios.crear_recursos()


def iniciar_sesion():
    ss = st.session_state
    if 'traza' not in ss:
        ss.traza = Traza()
        ss.mensajes = []          # [(rol, texto)]
        ss.borrador = None        # borrador pendiente de confirmar
        ss.pendientes = []        # peticiones del chat en cola (cada una se procesa exactamente una vez)
        ss.trabajo = None         # petición que está trabajando ahora, en su propio hilo (ver app/peticiones.py)
        ss.plan_pendiente = None  # plan propuesto que sustituiría al que ya hay en el calendario (espera confirmación)
        ss.notas_manuales = None
        ss.notas_hoja = None      # notas leídas de la hoja con el botón del panel (solo esta sesión; no se vuelven a leer en cada recarga)
        ss.fecha_pau = None       # fecha del primer examen de la PAU (la escribe el estudiante; solo esta sesión del navegador)
        ss.franja = dict(plan.FRANJA_POR_DEFECTO)   # horas de estudio (solo esta sesión del navegador, no se guarda)
        ss.contacto_manual = None   # nombre del estudiante, del orientador y correo del orientador (alternativa a la hoja de Drive)


def formulario_notas():
    """Entrada manual de notas en el área principal: alternativa a leerlas de Drive. Devuelve (diccionario, tabla normalizada) o None
    si no se envió o hay un dato que no vale. Las notas y la media se escriben con coma o punto y se muestran siempre con coma."""
    ss = st.session_state
    if ss.get('normalizar'):
        # antes de crear los widgets: vaciar lo editado y mostrar la tabla y la media ya con coma (la tabla guardada pasa a ser la base)
        ss.pop('editor_notas', None)
        ss['media_notas'] = ss.pop('media_normalizada', '')
        ss.normalizar = False
    base = ss.get('tabla_notas')
    with st.form('form_notas'):
        st.caption('Una fila por asignatura (con el botón + o la última fila puedes añadir más). Las notas, con coma o punto (8,5 u 8.5). '
                   'La ponderación (0, 0,1 o 0,2) solo cuenta en la fase de admisión y en la materia obligatoria de modalidad de la fase de acceso.')
        media = st.text_input('Nota media de Bachillerato (0-10, sin Religión)', key='media_notas')
        tabla = st.data_editor(
            tabla_vacia() if base is None else base, key='editor_notas', num_rows='dynamic', hide_index=True, width='stretch',
            column_config={
                'Asignatura': st.column_config.TextColumn('Asignatura', help='Por ejemplo: Matemáticas II', width=ANCHOS_TABLA['Asignatura']),
                'Nota': st.column_config.TextColumn('Nota', validate=PATRON_NOTA, help='Con coma: 8,5', width=ANCHOS_TABLA['Nota']),
                'Fase': st.column_config.SelectboxColumn('Fase', options=OPCIONES_FASE, width=ANCHOS_TABLA['Fase']),
                'Ponderación': st.column_config.SelectboxColumn('Ponderación', options=OPCIONES_PONDERACION, width=ANCHOS_TABLA['Ponderación']),
                'Segunda lengua': st.column_config.CheckboxColumn('Segunda lengua', help='Marca la segunda lengua extranjera', width=ANCHOS_TABLA['Segunda lengua']),
            })
        enviado = st.form_submit_button('Usar estas notas')
    if not enviado:
        return None
    try:
        m = nota_a_float(media, 'Bachillerato') if media.strip() else None
        datos = tabla_a_notas(tabla, con_coma(media) or None)
    except ValueError as e:
        st.error(str(e).replace('La nota de Bachillerato', 'La nota media'))
        return None
    ss.media_normalizada = con_coma(media)
    return datos, normalizar_tabla(tabla)


def zona_notas_manuales():
    ss = st.session_state
    with st.expander('Introducir mis notas a mano', expanded=ss.notas_manuales is None):
        if ss.pop('aviso_notas', False):
            st.success('Notas guardadas para esta sesión. Pídeme que calcule tu nota de admisión.')
        r = formulario_notas()
        if r is not None:
            ss.notas_manuales, ss.tabla_notas = r
            ss.normalizar, ss.aviso_notas = True, True
            st.rerun()          # se vuelve a pintar con las notas y la media con coma
        if ss.notas_manuales is not None and st.button('Olvidar mis notas'):
            ss.notas_manuales = None
            st.rerun()


COLOR_APROBADA, COLOR_SUSPENSA, COLOR_LINEA = '#1b365d', '#c2410c', '#4a5568'      # azul marino (aprobada), naranja (suspensa), gris de la línea del 5 (los mismos del tema)


def grafico_notas(filas: list[dict]):
    """Barras horizontales: eje 0-10 fijo, color por aprobada/suspensa, línea en el 5 y tooltip con la nota con coma."""
    df = pd.DataFrame(filas)
    color = alt.Color('estado:N', legend=alt.Legend(title=None, orient='top'),
                      scale=alt.Scale(domain=[panel_notas.APROBADA, panel_notas.SUSPENSA], range=[COLOR_APROBADA, COLOR_SUSPENSA]))
    barras = alt.Chart(df).mark_bar(size=14, cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(
        y=alt.Y('asignatura:N', sort=None, title=None, axis=alt.Axis(labelLimit=220)),
        x=alt.X('nota:Q', scale=alt.Scale(domain=[0, 10]), title='Nota (0-10)', axis=alt.Axis(values=list(range(0, 11)), grid=True)),
        color=color,
        tooltip=[alt.Tooltip('asignatura:N', title='Asignatura'), alt.Tooltip('nota_texto:N', title='Nota'),
                 alt.Tooltip('fase:N', title='Fase'), alt.Tooltip('estado:N', title='Estado')])
    linea = alt.Chart(pd.DataFrame({'x': [panel_notas.APROBADO]})).mark_rule(color=COLOR_LINEA, strokeDash=[4, 3], strokeWidth=1.5).encode(x='x:Q')
    return (barras + linea).properties(height=alt.Step(34))       # 34 px por asignatura (con una altura fija total Streamlit aplastaba las barras en una sola fila)


def zona_panel_notas(recursos):
    """Expander «Mis notas en gráfico». La fuente es la del selector: «Simulación a mano» usa las notas guardadas en la sesión; «Hoja de Google»
    las lee solo al pulsar el botón (una llamada de Python al puente, registrada en la traza), nunca en cada recarga."""
    ss = st.session_state
    hoja = FUENTE_DE.get(ss.get('fuente_notas')) == 'hoja'
    with st.expander('Mis notas en gráfico'):
        if hoja:
            if st.button('Cargar mis notas de la hoja'):
                with st.spinner('Leyendo tu hoja…'):
                    r = recursos.puente.llamar('leer_notas')
                ss.traza.registrar('herramienta', 'interfaz', herramienta='leer_notas', permiso='automatico', segundos=r.segundos,
                                   fallo=not r.ok, error=(r.detalle or r.mensaje) if not r.ok else '', reintento=r.reintentos > 0)
                if r.ok:
                    ss.notas_hoja = r.datos
                else:
                    st.error(r.mensaje)
            datos, origen = ss.notas_hoja, 'tu hoja de Google «Mis notas»'
            if datos is None:
                st.caption('Pulsa «Cargar mis notas de la hoja» para verlas aquí.')
                return
        else:
            datos, origen = ss.notas_manuales, 'las notas introducidas a mano'
            if datos is None:
                st.caption('Aún no has guardado notas a mano: rellena la tabla «Introducir mis notas a mano» y pulsa «Usar estas notas».')
                return
        filas, sin_nota = panel_notas.filas_grafico(datos)
        if filas:
            st.altair_chart(grafico_notas(filas), width='stretch')
        else:
            st.caption('No hay ninguna asignatura con nota.')
        if sin_nota:
            st.markdown('**Sin nota:** ' + ', '.join(sin_nota))
        st.caption(f'Fuente: {origen}.')


def zona_que_nota_necesito():
    """Expander «¿Qué nota necesito?»: formulario propio (el número lo escribe el estudiante y lo lee Python; no pasa por el modelo).
    La media de Bachillerato sale de la fuente del selector: las notas a mano guardadas o las de la hoja ya cargadas con el botón del panel."""
    ss = st.session_state
    hoja = FUENTE_DE.get(ss.get('fuente_notas')) == 'hoja'
    with st.expander('¿Qué nota necesito?'):
        st.caption('Dime la nota de admisión que buscas y las ponderaciones de tus dos materias, y te calculo la nota mínima que necesitas en la PAU.')
        with st.form('form_necesito'):
            corte = st.text_input('Nota de corte que buscas', key='corte_notas')
            c1, c2 = st.columns(2)
            ss.setdefault('pond_a', '0,2')       # valor inicial por el estado (con `index` y a la vez un valor guardado, Streamlit avisa)
            ss.setdefault('pond_b', '0,2')
            a = c1.selectbox('Ponderación de la materia de modalidad (fase de acceso)', nota_necesaria_opciones(), key='pond_a')
            b = c2.selectbox('Ponderación de la materia de la fase de admisión', nota_necesaria_opciones(), key='pond_b')
            enviado = st.form_submit_button('Calcular')
        if not enviado:
            return
        datos = ss.notas_hoja if hoja else ss.notas_manuales
        if datos is None:
            st.warning('Primero pulsa «Cargar mis notas de la hoja» en «Mis notas en gráfico».' if hoja else
                       'Primero guarda tus notas a mano: rellena «Introducir mis notas a mano» (con la nota media) y pulsa «Usar estas notas».')
            return
        try:
            media = a_decimal(datos.get('nota_media_bachillerato'))
            objetivo = a_decimal(corte)
            pa, pb = a_decimal(a), a_decimal(b)
        except ValueError as e:
            st.error(f'No entiendo ese número: {e}.')
            return
        if media is None or not 0 <= media <= 10:
            st.warning('Falta la nota media de Bachillerato (entre 0 y 10) en tus notas: ponla y vuelve a calcular.')
            return
        if objetivo is None or objetivo < 0:
            st.error('Escribe la nota de corte que buscas (por ejemplo 12,5).')
            return
        r = nota_necesaria.calcular_necesaria(media, objetivo, pa, pb)
        origen = 'de tu hoja de Google' if hoja else 'de las notas que has escrito a mano'
        (st.warning if r.estado != 'ok' else st.success)(nota_necesaria.explicar(r, origen))


def nota_necesaria_opciones():
    return ['0', '0,1', '0,2']


def zona_contacto():
    """Datos de contacto a mano (para quien no usa Google): junto a la tabla de notas. Si están vacíos se usan los de la hoja o, en la demo, los de .env."""
    ss = st.session_state
    c = ss.contacto_manual or {}
    with st.expander('Mis datos de contacto (para el correo a mi orientador)', expanded=not c):
        with st.form('form_contacto'):
            st.caption('El correo se escribe siempre a la dirección que pongas aquí; el modelo no puede cambiarla. '
                       'Si dejas un campo vacío se usa el de la pestaña «Datos» de tu hoja «Mis notas».')
            nombre = st.text_input('Mi nombre', value=c.get('nombre_estudiante', ''))
            nombre_ori = st.text_input('Nombre de mi orientador', value=c.get('nombre_orientador', ''))
            correo = st.text_input('Correo de mi orientador', value=c.get('correo_orientador', ''))
            guardar = st.form_submit_button('Guardar mis datos')
        if guardar:
            if correo.strip() and not correo_valido(correo):
                st.error('El correo del orientador no es válido: pon una sola dirección, sin espacios (por ejemplo orientador@instituto.es).')
            else:
                ss.contacto_manual = {'nombre_estudiante': nombre.strip(), 'nombre_orientador': nombre_ori.strip(),
                                      'correo_orientador': correo.strip()}
                st.success('Datos guardados para esta sesión.')


def barra_lateral(recursos):
    ss = st.session_state
    g = servicios.estado_google()
    with st.sidebar:
        st.subheader('Google')
        if g['lista']:
            st.success('Google conectado')
        else:
            faltan = [p for p, ok in g['tokens'].items() if not ok]
            st.warning('La parte de Google no está lista. La normativa y la calculadora con notas a mano funcionan igual.')
            if not g['credenciales']:
                st.caption('Falta `credentials.json` en la raíz del proyecto.')
            elif faltan:
                st.caption(f'Falta autorizar: {", ".join(faltan)}. Ejecuta `python -m app.mcp_servers.autorizar`.')
        if st.button('Crear mi hoja de notas', disabled=not g['credenciales']):
            r = recursos.puente.llamar('crear_plantilla_notas')
            ss.traza.registrar('herramienta', 'interfaz', herramienta='crear_plantilla_notas', permiso='automatico',
                               segundos=r.segundos, fallo=not r.ok, error=(r.detalle or r.mensaje) if not r.ok else '',
                               reintento=r.reintentos > 0)
            if r.ok:
                st.success(('Hoja creada: ' if r.datos.get('creada') else 'Ya tenías tu hoja: ') + r.datos['url'])
                st.markdown(INSTRUCCIONES_HOJA)
            else:
                st.error(r.mensaje)
        st.divider()
        st.subheader('Mis notas y fuente')
        st.caption('Sin Google, rellena la tabla «Introducir mis notas a mano» de la página principal.')
        st.radio('¿Con qué notas calculo?', FUENTES_NOTAS, index=0 if g['lista'] else 1, key='fuente_notas', horizontal=True)
        st.caption('El plan de estudio y el informe usan siempre tu hoja de Google, porque actúan sobre tus datos reales. '
                   'La simulación a mano sirve para probar escenarios.')
        st.divider()
        seccion_franja()
        st.divider()
        seccion_pau()


def seccion_pau():
    """Barra lateral «Mi PAU»: la fecha de tu primer examen. Sin fecha no se muestra nada. La fecha no sale de ningún documento ni del modelo."""
    st.subheader('Mi PAU')
    st.date_input('Fecha de tu primer examen de la PAU', value=None, format='DD/MM/YYYY', key='fecha_pau')


def cuenta_atras_cabecera():
    """Arriba de la página: días que faltan (o aviso si la fecha ya pasó)."""
    estado = cuenta_atras.estado_cuenta_atras(st.session_state.get('fecha_pau'))
    if estado is None:
        return
    tipo, dias = estado
    if tipo == 'futuro':
        with st.container(key='cuenta_atras'):         # la clave solo sirve para pintar el número en naranja (ver ESTILO_MINIMO)
            st.metric('Días para mi primer examen', dias)
    elif tipo == 'hoy':
        st.success('¡Hoy es tu primer examen!')
    else:
        st.warning(f'Esa fecha ya ha pasado (hace {dias} días): revisa la fecha de tu primer examen.')


def seccion_franja():
    """Barra lateral «Mi horario de estudio»: dos sliders de rango (horas enteras). Si un rango es de menos de 1 h, se usa el de por defecto."""
    ss, d = st.session_state, plan.FRANJA_POR_DEFECTO
    st.subheader('Mi horario de estudio')
    st.caption('El plan solo pone sesiones dentro de estas horas.')
    semana = st.slider('Entre semana', 7, 23, d['laborable'], step=1, format='%d:00', key='franja_laborable')
    finde = st.slider('Fin de semana', 7, 23, d['fin_de_semana'], step=1, format='%d:00', key='franja_finde')
    franja = {}
    for clave, rango, nombre in (('laborable', semana, 'entre semana'), ('fin_de_semana', finde, 'el fin de semana')):
        if rango[1] - rango[0] < 1:
            st.error(f'El horario de {nombre} debe durar al menos 1 hora: uso el de por defecto ({d[clave][0]}:00-{d[clave][1]}:00).')
            rango = d[clave]
        franja[clave] = (int(rango[0]), int(rango[1]))
    ss.franja = franja


def tarjeta_borrador(recursos):
    ss, b = st.session_state, st.session_state.borrador
    if not b:
        return
    with st.container(border=True):
        st.subheader('Borrador pendiente (aún NO enviado)')
        st.markdown(f"**Para:** {b['destinatario']}  \n**Asunto:** {b['asunto']}")
        # caja editable: lo que se envía es el texto que haya aquí cuando se pulsa el botón, no el del borrador original
        texto = st.text_area('Texto del correo (puedes editarlo antes de enviarlo)', value=b['cuerpo'], height=280,
                             key=f"cuerpo_{b['borrador_id']}")
        c1, c2 = st.columns(2)
        if c1.button('Enviar al orientador', type='primary'):
            pendientes = marcadores(texto)
            if not texto.strip():
                st.error('El correo está vacío: escribe el texto antes de enviarlo.')
                return
            if pendientes:
                st.error(f"Aún hay huecos por rellenar ({', '.join(pendientes[:3])}). Sustitúyelos por el texto real y vuelve a pulsar «Enviar».")
                return
            t0 = time.perf_counter()
            r = recursos.puente.enviar_correo_confirmado(b['borrador_id'], b['destinatario'], cuerpo=texto)
            ss.traza.registrar('herramienta', 'interfaz', herramienta='enviar_borrador', permiso='confirmar',
                               segundos=time.perf_counter() - t0, fallo=not r.ok, error=(r.detalle or r.mensaje) if not r.ok else '',
                               reintento=r.reintentos > 0, confirmado_por_usuario=True)
            if r.ok:
                ss.mensajes.append(('assistant', f"Correo enviado a {b['destinatario']}."))
                ss.borrador = None
                st.rerun()
            else:
                st.error(r.mensaje)
        if c2.button('Descartar'):
            ss.mensajes.append(('assistant', 'No lo he enviado. El borrador sigue en tus borradores de Gmail por si lo quieres usar.'))
            ss.borrador = None
            st.rerun()


def tarjeta_plan(recursos):
    """Plan nuevo pendiente: solo el botón «Sustituir mi plan» (confirmación explícita) borra el plan anterior."""
    ss, p = st.session_state, st.session_state.plan_pendiente
    if not p:
        return
    with st.container(border=True):
        st.subheader('Plan de estudio pendiente (aún NO aplicado)')
        st.markdown(plan_calendario.PREGUNTA_SUSTITUIR.format(n=p['existentes']))
        st.markdown('Plan propuesto:\n' + plan.lineas_eventos(p['eventos']))
        c1, c2 = st.columns(2)
        if c1.button('Sustituir mi plan', type='primary'):
            # la propuesta sale de ss.plan_pendiente ANTES de llamar a Google: una segunda pulsación no la aplica otra vez
            with st.spinner('Aplicando tu plan… (puede tardar unos 20 segundos)'):
                ap = plan_calendario.aplicar_pendiente(ss, recursos.puente, ss.traza, zona=comun.zona_horaria())
                if ap is not None:
                    ss.mensajes.append(('assistant', ap.texto))
            st.rerun()
        if c2.button('Cancelar'):
            texto = plan_calendario.cancelar_pendiente(ss, ss.traza)
            if texto:
                ss.mensajes.append(('assistant', texto))
            st.rerun()


def panel_traza():
    t = st.session_state.traza
    with st.expander('Traza de la sesión'):
        if not t.pasos:
            st.caption('Todavía no hay pasos.')
            return
        tot = t.totales()
        st.caption(f"{tot['pasos']} pasos · {tot['llamadas_modelo']} llamadas al modelo · {tot['tokens_entrada']} tokens de entrada · "
                   f"{tot['tokens_salida']} de salida · {tot['segundos']} s · {tot['fallos']} fallos · registro: `logs/{t.archivo.name}`")
        # «detalle» va justo después de «herramienta» y ancho: ahí está «cancelado=sí», «borrados=6»…
        cols = ['paso', 'agente', 'tipo', 'herramienta', 'detalle', 'permiso', 'tokens_entrada', 'tokens_salida', 'segundos', 'fallo',
                'reintento', 'error']
        st.dataframe([fila_tabla(p, cols) for p in t.pasos], width='stretch', hide_index=True,
                     column_config={'detalle': st.column_config.TextColumn('detalle', width=420)})


def lanzar_siguiente(recursos):
    """Si no hay ninguna petición trabajando, saca la siguiente de `ss.pendientes` y la lanza en su hilo (`peticiones.Trabajo`).
    Sin llamadas a `st.*` entre sacarla de la cola y guardar el trabajo: Streamlit solo interrumpe el script en esas llamadas."""
    ss = st.session_state
    if ss.trabajo is not None or not ss.pendientes:
        return
    orq = servicios.crear_orquestador(recursos, ss.traza)
    argumentos = dict(notas_manuales=ss.notas_manuales, contacto_manual=ss.contacto_manual, franja=ss.franja,
                      fuente_notas=FUENTE_DE.get(ss.get('fuente_notas')))
    peticion = ss.pendientes.pop(0)
    ss.trabajo = peticiones.Trabajo(peticion, lambda: orq.atender(peticion, **argumentos))


def mostrar_trabajo(visible=True):
    """Vigila la petición que está trabajando y, cuando termina, aplica su resultado a la sesión exactamente una vez.

    Si el estudiante toca otro control, Streamlit relanza el script mientras el viejo sigue vigilando: el viejo muere en su siguiente
    dibujo (por eso se dibuja en cada vuelta, también sin texto) y el nuevo vuelve a vigilar el MISMO trabajo, sin volver a llamar al
    modelo. El resultado se guarda antes de salir del spinner (su salida es otra llamada a `st.*` que puede interrumpir).

    Con `visible=False` (el estudiante está en otra sección) se vigila igual, pero sin dibujar el chat: solo un aviso de espera."""
    ss, t = st.session_state, st.session_state.trabajo
    with st.chat_message('assistant') if visible else st.container():
        hueco = st.empty()
        with st.spinner('Pensando... (en CPU puede tardar uno o dos minutos)' if visible else
                        'El chat sigue trabajando en mi petición… (puedes seguir aquí; la respuesta estará en «Chat»)'):
            while not t.hecho.wait(0.3):
                hueco.markdown((t.parcial or ' ') if visible else ' ')       # texto crudo del modelo mientras llega; luego se sustituye por el validado
            if t.reclamar():                            # solo un script aplica el resultado; el otro espera a que termine
                ss.trabajo = None
                if t.error is None:
                    if t.resultado.get('borrador'):
                        ss.borrador = t.resultado['borrador']
                    if t.resultado.get('intencion') == 'plan_estudio':
                        ss.plan_pendiente = t.resultado.get('plan_pendiente')      # pedir otro plan reemplaza la propuesta pendiente
                    ss.mensajes.append(('assistant', t.resultado['texto']))
                t.aplicado.set()
            else:
                t.aplicado.wait(5)
        if t.error is not None:
            raise t.error
        if not visible:
            return
        hueco.markdown(t.resultado['texto'])
        if t.resultado.get('intencion'):
            st.caption(f"Tipo de petición: {t.resultado['intencion']}")


def ir_al_chat():
    """Callback del botón del aviso: cambia la sección ANTES de que se dibuje la barra (así se puede escribir su clave)."""
    st.session_state.seccion = 'Chat'


# Artículo 50.1 del AI Act: se avisa siempre de que se habla con una IA. Va en la banda de la cabecera (blanco sobre azul marino, 12,12:1).
AVISO_IA = ('Nota en Claro es un asistente de inteligencia artificial: puede equivocarse. '
            'Comprueba siempre la fuente citada y consulta las dudas importantes con tu orientador.')


ESTILO_MINIMO = """
<style>
/* Único CSS propio. El tema de .streamlit/config.toml (colores, fuentes, esquinas redondeadas) hace casi todo; esto cubre lo que el tema no
   tiene. Se apoya en cosas que Streamlit documenta: la clase st-key-<clave> de un widget con clave, data-testid y aria-checked. Si una versión
   futura las cambiara, la app seguiría funcionando: solo se perdería ese detalle (la banda, la sombra o el naranja). */
.st-key-cabecera { background: #1b365d; border-radius: 16px; padding: 1.1rem 1.75rem; box-shadow: 0 4px 14px rgba(27, 54, 93, .28); }
.st-key-cabecera * { color: #ffffff !important; opacity: 1 !important; margin-bottom: 0; }              /* blanco sobre azul marino: 12,12:1 */
[data-testid="stExpander"], [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] h3) {   /* expanders y tarjetas con borde (las del plan y el borrador, que llevan un subtítulo) */
  background: #ffffff; border-radius: 16px; box-shadow: 0 2px 10px rgba(27, 54, 93, .14); }               /* tarjetas: esquinas redondeadas y sombra suave */
.st-key-seccion button[aria-checked="true"] { background-color: #c2410c !important; border-color: #c2410c !important; }
.st-key-seccion button[aria-checked="true"] * { color: #ffffff !important; font-weight: 600; }          /* blanco sobre naranja: 5,18:1 */
.st-key-cuenta_atras [data-testid="stMetricValue"] { color: #c2410c !important; }                       /* naranja sobre azul clarito: 4,59:1 */
</style>
"""


def barra_secciones():
    """Barra de pestañas arriba. Es un control con clave `seccion`: su valor vive en el estado de la sesión, así que NO cambia con las
    recargas (tampoco mientras el modelo trabaja). Devuelve la sección activa (si se deselecciona, se queda la anterior)."""
    ss = st.session_state
    elegida = st.segmented_control('Sección', SECCIONES, default=SECCION_INICIAL, key='seccion', label_visibility='collapsed',
                                   width='stretch')
    ss.seccion_activa = elegida or ss.get('seccion_activa', SECCION_INICIAL)
    return ss.seccion_activa


def aviso_pendiente(seccion):
    """Si hay un plan o un borrador esperando confirmación y el estudiante está en otra pestaña, un aviso corto que le lleva a «Chat»."""
    ss = st.session_state
    if seccion == 'Chat' or not (ss.borrador or ss.plan_pendiente):
        return
    que = ' y '.join(n for n, hay in (('un plan de estudio', ss.plan_pendiente), ('un borrador de correo', ss.borrador)) if hay)
    with st.container(border=True):
        st.warning(f'Tienes {que} pendiente de confirmar en «Chat».')
        st.button('Ir a «Chat»', on_click=ir_al_chat)


def main():
    st.set_page_config(page_title='Nota en Claro', page_icon='📝')
    iniciar_sesion()
    ss = st.session_state
    for clave in CAMPOS_QUE_SOBREVIVEN:      # un widget que no se dibuja en una vuelta pierde su valor: así se conserva al cambiar de sección
        if clave in ss:
            ss[clave] = ss[clave]
    recursos = cargar_recursos()
    st.markdown(ESTILO_MINIMO, unsafe_allow_html=True)
    with st.container(key='cabecera'):         # banda azul marino con el título en blanco (ver ESTILO_MINIMO)
        st.title('Nota en Claro')
        st.caption('Dudas sobre la PAU de Madrid con la fuente citada, cálculo de tu nota de admisión, plan de estudio, informes y correo a tu orientador.')
        st.caption(AVISO_IA)                   # en todas las pestañas: la cabecera se dibuja siempre
    barra_lateral(recursos)
    cuenta_atras_cabecera()
    seccion = barra_secciones()
    st.space('small')
    aviso_pendiente(seccion)
    if seccion == 'Mis notas':
        zona_notas_manuales()
        st.space('medium')
        zona_panel_notas(recursos)
        st.space('medium')
        zona_que_nota_necesito()
    elif seccion == 'Mis datos':
        zona_contacto()
    else:
        peticion = peticiones.descartar_repetida(ss, st.chat_input('Escribe tu petición'))
        if peticion:
            ss.mensajes.append(('user', peticion))      # sin llamadas a st.* entre estas dos líneas: no se pierde una sin la otra
            ss.pendientes.append(peticion)
        for rol, texto in ss.mensajes:
            with st.chat_message(rol):
                st.markdown(texto)
    lanzar_siguiente(recursos)           # la cola sigue avanzando aunque el estudiante esté en otra sección
    if ss.trabajo is not None:
        mostrar_trabajo(visible=seccion == 'Chat')
        if seccion != 'Chat':
            st.rerun()                   # terminó fuera del chat: se vuelve a pintar para que salga el aviso de plan o borrador pendiente
    if ss.pendientes:
        st.rerun()
    if seccion == 'Chat':
        tarjeta_borrador(recursos)
        tarjeta_plan(recursos)
        st.space('medium')
        panel_traza()


main()
