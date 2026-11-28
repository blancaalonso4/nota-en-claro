"""Cada petición del chat se procesa exactamente una vez (app/peticiones.py): sin Streamlit."""
import threading
import time

from app.peticiones import Trabajo, descartar_repetida


def eventos_lentos(contador, soltar=None):
    def crear():
        contador.append(1)
        if soltar is not None:
            soltar.wait(5)
        yield {'trozo': 'hola '}
        yield {'resultado': {'intencion': 'normativa', 'texto': 'listo'}}
    return crear


def test_el_trabajo_llama_una_sola_vez_y_guarda_el_resultado_y_el_texto_parcial():
    llamadas = []
    t = Trabajo('pregunta', eventos_lentos(llamadas))
    assert t.hecho.wait(5)
    assert llamadas == [1] and t.resultado['texto'] == 'listo' and t.parcial == 'hola ' and t.error is None


def test_solo_un_script_reclama_el_resultado_aunque_vigilen_dos_a_la_vez():
    soltar = threading.Event()
    t = Trabajo('pregunta', eventos_lentos([], soltar))
    assert t.reclamar() is False          # aún trabajando: nadie puede aplicar nada
    ganadores = []
    vigilantes = [threading.Thread(target=lambda: (t.hecho.wait(5), ganadores.append(t.reclamar()))) for _ in range(2)]
    for v in vigilantes:
        v.start()
    soltar.set()
    for v in vigilantes:
        v.join(5)
    assert sorted(ganadores) == [False, True]       # el script viejo y el nuevo vigilan el mismo trabajo: aplica uno solo
    assert t.reclamar() is False


def test_un_fallo_del_orquestador_se_guarda_y_el_trabajo_termina():
    def crear():
        raise RuntimeError('Ollama no responde')
        yield
    t = Trabajo('x', crear)
    assert t.hecho.wait(5) and isinstance(t.error, RuntimeError) and t.resultado is None and t.reclamar()


def test_una_recarga_que_repite_el_texto_no_lo_procesa_otra_vez():
    soltar = threading.Event()
    estado = {'trabajo': Trabajo('Hazme un plan', eventos_lentos([], soltar)), 'pendientes': []}
    assert descartar_repetida(estado, 'Hazme un plan') is None          # misma petición aún trabajando: repetición de la recarga
    assert descartar_repetida(estado, 'Otra cosa') == 'Otra cosa'       # otra distinta sí es nueva
    estado['pendientes'] = ['Otra cosa']
    assert descartar_repetida(estado, 'Otra cosa') is None              # ya en cola
    assert descartar_repetida(estado, None) is None and descartar_repetida(estado, '') is None
    soltar.set()


def test_reenviar_la_misma_frase_cuando_ya_termino_cuenta_como_nueva():
    estado = {'trabajo': None, 'pendientes': []}
    assert descartar_repetida(estado, 'calcula mi nota') == 'calcula mi nota'

