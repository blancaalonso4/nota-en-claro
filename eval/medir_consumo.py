"""Consumo de tokens y tiempo por TIPO de petición, con el modelo real (Ollama) y Google simulado. Todo MEDIDO.

    python eval/medir_consumo.py [--n 3]

Se pasa cada petición por el Orquestador real (coordinador + trabajador), exactamente como la interfaz. Por petición:
- llamadas al modelo, tokens de entrada y de salida: los suma `Traza` a partir de lo que reporta Ollama en cada llamada
  (`prompt_eval_count`, que en esta versión INCLUYE los tokens reutilizados de la caché, y `eval_count`);
- tokens reutilizados de caché: línea «cached n_tokens» de `server.log` de Ollama (una por llamada), igual que eval/medir_cache.py;
- segundos: reloj de pared de toda la petición (incluye recuperar + reordenar en normativa y el puente simulado).
Protocolo de siempre: modelo en limpio (`ollama stop`), num_thread 8, 3 llamadas de calentamiento, semilla 42, temperature 0,
think False. Google simulado (sin tocar Google real). Resultado: eval/salidas/consumo/consumo.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / 'eval'))
sys.stdout.reconfigure(encoding='utf-8')

from escenarios_acciones import AHORA, huecos, ok  # noqa: E402
from app.agentes.acciones import AgenteAcciones  # noqa: E402
from app.agentes.coordinador import Coordinador, Orquestador  # noqa: E402
from app.agentes.puente_mcp import ResultadoLlamada  # noqa: E402
from app.agentes.traza import Traza  # noqa: E402
from app.mcp_servers.mcp_drive import sesiones_sugeridas  # noqa: E402
from app.rag.config import ConfigRAG, fijar_semillas  # noqa: E402
from app.rag.pipeline import SistemaRAG  # noqa: E402

LOG = Path(os.environ['LOCALAPPDATA']) / 'Ollama' / 'server.log'
SALIDA = RAIZ / 'eval' / 'salidas' / 'consumo'
CONTACTO = {'nombre_estudiante': 'Luis Pérez', 'nombre_orientador': 'Marta Gil', 'correo_orientador': 'orientador@ejemplo.com'}

# Tres frases de estudiante distintas por tipo (una ejecución de cada una)
PETICIONES = {
    'normativa': ['¿Cuántos días tengo para pedir la revisión de una nota de la PAU?',
                  '¿Cuál es el plazo de preinscripción en las universidades públicas de Madrid?',
                  '¿Cuántas veces puedo presentarme a la PAU para subir nota?'],
    'nota': ['¿Cuál es mi nota de admisión con las notas que tengo?',
             'Calcula mi nota de admisión',
             '¿Con mis notas, qué nota de admisión me sale?'],
    'plan': ['Hazme un plan de estudio para esta semana',
             'Necesito organizar mis estudios de los próximos días, ¿me haces un plan?',
             'Prepárame un calendario de estudio para estos 7 días'],
    'informe': ['Guárdame un informe con mis notas',
                'Hazme un informe de cómo voy en cada asignatura',
                'Quiero un informe de mis notas en mi Drive'],
    'correo': ['Escribe un correo a mi orientador pidiéndole una reunión para hablar de mi grado',
               'Redacta un mensaje para mi orientador pidiéndole una cita para hablar de qué grado elegir',
               'Mándale un correo a mi orientador contándole que estoy agobiado con los exámenes'],
}


def materias():
    filas = [('Lengua', 8.5, 'acceso', 0), ('Historia', 8.0, 'acceso', 0), ('Matemáticas II', 8.5, 'acceso', 0),
             ('Inglés', 9.0, 'acceso', 0), ('Física', 8.5, 'admision', 0.2), ('Química', 8.0, 'admision', 0.2)]
    return [{'asignatura': a, 'nota': n, 'fase': f, 'ponderacion': p, 'segunda_lengua': False} for a, n, f, p in filas]


class PuenteSimulado:
    """Google simulado: mismos esquemas de herramientas que los servidores reales, respuestas fijas, sin red."""

    def __init__(self):
        m = materias()
        self.resp = {
            'leer_notas': ok({'nota_media_bachillerato': 8.4, 'avisos': [], 'materias': m, 'sesiones_sugeridas': sesiones_sugeridas(m)}),
            'huecos_libres': ok({'huecos': huecos(), 'reintentos': 0}),
            'guardar_informe': ok({'id': 'INF1', 'url': 'https://ejemplo.invalid/informe'}),
            'leer_correos_orientador': ok({'correos': []}),
            'crear_borrador': lambda a: ok({'borrador_id': 'R1', 'destinatario': a.get('destinatario', ''),
                                            'asunto': a.get('asunto', ''), 'cuerpo': a.get('cuerpo', '')}),
        }
        self._p = None

    def herramientas(self, nombres):
        from unittest.mock import MagicMock
        from app.agentes.puente_mcp import PuenteMCP, en_memoria
        from app.mcp_servers import mcp_calendar, mcp_drive, mcp_gmail
        if self._p is None:
            self._p = PuenteMCP(en_memoria({'drive': mcp_drive.construir(MagicMock()), 'calendar': mcp_calendar.construir(MagicMock()),
                                            'gmail': mcp_gmail.construir(MagicMock())}))
        return self._p.herramientas(nombres)

    def llamar(self, nombre, args=None):
        r = self.resp.get(nombre)
        r = r(args or {}) if callable(r) else r
        return r or ResultadoLlamada(False, mensaje='herramienta sin respuesta simulada')

    def aplicar_plan(self, eventos, **kw):
        return ResultadoLlamada(True, datos={'existentes': 0, 'aplicado': True, 'creados': eventos, 'borrados': 0,
                                             'no_borrados': 0, 'calendario_id': 'CAL'})

    def cerrar(self):
        if self._p:
            self._p.cerrar()


def cacheados(desde: int) -> list[tuple[int, int]]:
    """(tokens del prompt, tokens reutilizados) de cada llamada registrada en server.log desde el byte `desde`."""
    with open(LOG, 'rb') as fh:
        fh.seek(desde)
        txt = fh.read().decode('utf-8', 'replace')
    out, total = [], None
    for linea in txt.splitlines():
        m = re.search(r'new prompt,.*task\.n_tokens = (\d+)', linea)
        if m:
            total = int(m.group(1))
        m = re.search(r'cached n_tokens = (\d+)', linea)
        if m and total is not None:
            out.append((total, int(m.group(1))))
            total = None
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=3)
    n = ap.parse_args().n
    cfg = ConfigRAG()
    fijar_semillas(cfg.semilla)
    rag = SistemaRAG(cfg)
    rag.recuperar('calentamiento del reordenador')       # carga del reordenador fuera de la medida
    subprocess.run(['ollama', 'stop', cfg.modelo], capture_output=True)
    time.sleep(3)
    rag.calentar()
    puente = PuenteSimulado()
    SALIDA.mkdir(parents=True, exist_ok=True)
    filas = []
    for tipo, frases in PETICIONES.items():
        for i, frase in enumerate(frases[:n], 1):
            traza = Traza(carpeta=SALIDA / 'trazas', sesion=f'consumo_{tipo}_{i}')
            acciones = AgenteAcciones(puente, traza, cfg, orientador=CONTACTO['correo_orientador'], ahora_fn=lambda: AHORA,
                                      nombre_estudiante=CONTACTO['nombre_estudiante'], nombre_orientador=CONTACTO['nombre_orientador'])
            orq = Orquestador(Coordinador(traza, cfg), traza, rag=rag, acciones=acciones, puente=puente)
            marca = LOG.stat().st_size
            t0 = time.perf_counter()
            res = None
            for ev in orq.atender(frase, contacto_manual=CONTACTO, fuente_notas='hoja'):
                if 'resultado' in ev:
                    res = ev['resultado']
            seg = time.perf_counter() - t0
            time.sleep(0.7)
            reg = cacheados(marca)
            tot = traza.totales()
            modelo = [p for p in traza.pasos if p['tipo'] == 'modelo']
            f = {'tipo': tipo, 'n': i, 'peticion': frase, 'intencion': res.get('intencion') if res else None,
                 'error': bool(res.get('error')) if res else True,
                 'llamadas_modelo': tot['llamadas_modelo'], 'tokens_entrada': tot['tokens_entrada'],
                 'tokens_salida': tot['tokens_salida'], 'llamadas_en_log': len(reg),
                 'tokens_reutilizados': sum(c for _, c in reg) if len(reg) == tot['llamadas_modelo'] else None,
                 'detalle_llamadas': [{'agente': p['agente'], 'entrada': p['tokens_entrada'], 'salida': p['tokens_salida'],
                                       'segundos': p['segundos']} for p in modelo],
                 'detalle_log': reg, 'segundos': round(seg, 2), 'texto': (res or {}).get('texto', '')[:200]}
            filas.append(f)
            print(json.dumps({k: v for k, v in f.items() if k not in ('detalle_log', 'texto')}, ensure_ascii=False), flush=True)
            (SALIDA / 'consumo.jsonl').write_text('\n'.join(json.dumps(x, ensure_ascii=False) for x in filas) + '\n', encoding='utf-8')
    puente.cerrar()
    (SALIDA / 'protocolo.json').write_text(json.dumps({
        'fecha': datetime.now(ZoneInfo('Europe/Madrid')).isoformat(timespec='seconds'), 'modelo': cfg.modelo, 'semilla': cfg.semilla,
        'temperature': cfg.temperature, 'think': cfg.think, 'num_thread': cfg.num_thread, 'num_ctx': cfg.num_ctx,
        'num_predict_rag': cfg.num_predict, 'k': cfg.k, 'google': 'simulado'}, indent=1, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
