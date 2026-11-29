"""Conjunto de CONTROL del RAG (12 preguntas de estudiante, data/eval/preguntas_control.json), aparte de las 25 originales.

Reutiliza las funciones de eval/evaluar.py (mismas definiciones y mismo protocolo: modelo en limpio con `ollama stop`, num_thread 8,
3 llamadas de calentamiento, semilla 42, temperature 0), pero escribe en eval/salidas/control/ para no pisar los resultados originales.
No se ajusta nada del sistema con estos resultados: solo se mide.

Uso:
    python eval/evaluar_control.py --parte a
    python eval/evaluar_control.py --parte b
    python eval/evaluar_control.py --parte tiempos [--id C01] [--n 3]
"""
import argparse
import dataclasses
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluar  # noqa: E402

from app.rag.config import ConfigRAG, fijar_semillas  # noqa: E402
from app.rag.pipeline import SistemaRAG  # noqa: E402
from app.rag.prompt import mensajes_para  # noqa: E402

SALIDAS = Path(__file__).parent / 'salidas' / 'control'
evaluar.SALIDAS = SALIDAS                    # parte_a/parte_b escriben aquí (leen SALIDAS en cada llamada)
CFG = dataclasses.replace(ConfigRAG(), preguntas=evaluar.RAIZ / 'data' / 'eval' / 'preguntas_control.json')


def tiempos(id_pregunta: str, n: int) -> list[float]:
    """Misma pregunta n veces seguidas, con el modelo en limpio y calentado como en la tanda (segundos de recuperar + generar)."""
    fijar_semillas(CFG.semilla)
    s = SistemaRAG(CFG)
    subprocess.run(['ollama', 'stop', CFG.modelo], capture_output=True)
    time.sleep(3)
    s.calentar()
    q = next(x for x in evaluar.cargar_preguntas(CFG) if x['id'] == id_pregunta)
    seg = []
    for _ in range(n):
        t0 = time.perf_counter()
        rec = s.recuperar(q['pregunta'])
        g = s.generador.generar(mensajes_para(q['pregunta'], rec, s.manifiesto))
        seg.append(round(time.perf_counter() - t0, 1))
        print(id_pregunta, seg[-1], 's', g['tokens_entrada'], '->', g['tokens_salida'], 'tok', flush=True)
    res = {'id': id_pregunta, 'segundos': seg, 'min': min(seg), 'max': max(seg)}
    (SALIDAS / 'tiempos.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    return seg


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--parte', choices=['a', 'b', 'tiempos'], required=True)
    ap.add_argument('--id', default='C01')
    ap.add_argument('--n', type=int, default=3)
    a = ap.parse_args()
    SALIDAS.mkdir(parents=True, exist_ok=True)
    if a.parte == 'a':
        evaluar.parte_a(CFG)
    elif a.parte == 'b':
        evaluar.parte_b(CFG, [CFG.modelo])
    else:
        tiempos(a.id, a.n)
