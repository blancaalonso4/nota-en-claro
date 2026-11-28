"""Cada petición del chat se procesa exactamente una vez, aunque el estudiante toque otro control mientras espera.

Problema (visto en la prueba manual de la fase 1B y reproducido en el navegador, Streamlit 1.67): al tocar cualquier control
(un deslizador, un botón) Streamlit relanza el script entero. Si el modelo estaba trabajando DENTRO del script, la recarga arranca
mientras el script viejo sigue bloqueado: la petición se podía procesar dos veces (Streamlit puede entregar de nuevo el mismo texto
de `st.chat_input`) o, al contrario, el resultado del script viejo se perdía.

Solución: el trabajo del orquestador corre en un hilo propio (`Trabajo`), que NO depende de ningún script. Los scripts (cada recarga)
solo lo vigilan y dibujan; el resultado lo recoge exactamente una vez el script que llegue primero (`reclamar`). El hilo no usa
Streamlit: solo escribe en su propio objeto.
"""
from __future__ import annotations

import threading


def descartar_repetida(estado, peticion: str | None) -> str | None:
    """Llamar al principio de cada recarga con lo que entrega `st.chat_input`. `estado` es `st.session_state` o un dict.

    Se descarta un texto idéntico al de la petición que está trabajando (`estado['trabajo'].peticion`) o a uno de la cola
    (`estado['pendientes']`): es la repetición que puede entregar Streamlit al recargar. Reenviar la misma frase cuando ya
    terminó sí cuenta como petición nueva."""
    if not peticion:
        return None
    trabajo = estado.get('trabajo')
    if (trabajo is not None and trabajo.peticion == peticion) or peticion in estado.get('pendientes', ()):
        return None
    return peticion


class Trabajo:
    """Una petición en marcha en su hilo. `crear_eventos()` devuelve el generador de eventos del orquestador
    ({'trozo': ...} y al final {'resultado': {...}}); se recorre entero, una sola vez."""

    def __init__(self, peticion: str, crear_eventos):
        self.peticion = peticion
        self.parcial = ''            # texto crudo que va llegando (solo normativa)
        self.resultado = None
        self.error = None            # excepción del orquestador, si la hubo
        self.hecho = threading.Event()
        self.aplicado = threading.Event()     # lo marca quien reclama, al terminar de aplicar el resultado a la sesión
        self._reclamado = False
        self._cerrojo = threading.Lock()
        threading.Thread(target=self._correr, args=(crear_eventos,), daemon=True, name='peticion').start()

    def _correr(self, crear_eventos) -> None:
        try:
            for ev in crear_eventos():
                if 'trozo' in ev:
                    self.parcial += ev['trozo']
                elif 'resultado' in ev:
                    self.resultado = ev['resultado']
        except Exception as e:       # se relanza en el script, que sabe mostrarla
            self.error = e
        finally:
            self.hecho.set()

    def reclamar(self) -> bool:
        """True solo la primera vez que se llama (y solo cuando el trabajo ha terminado): quien la recibe aplica el resultado."""
        with self._cerrojo:
            if not self.hecho.is_set() or self._reclamado:
                return False
            self._reclamado = True
            return True
