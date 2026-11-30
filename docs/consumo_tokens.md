# Consumo de tokens y coste de construcción

Sesión 15 · 2026-11-29. Todas las cifras de este documento son **medidas** (Medida 1) o **leídas** de ccusage (Medida 2); no hay estimaciones. Los datos crudos están en `eval/salidas/consumo/`.

## Medida 1 · Consumo por tipo de petición (medido)

### Cómo se ha medido
- Script: `eval/medir_consumo.py`. Cada petición pasa por el `Orquestador` real (coordinador + trabajador), como en la interfaz, con `qwen3:4b-instruct` real en Ollama, **Google simulado** (mismos esquemas de herramientas que los servidores MCP, respuestas fijas, sin red) y datos de contacto de prueba.
- Protocolo de siempre: `ollama stop`, `num_thread` 8, 3 llamadas de calentamiento, semilla 42, `temperature` 0, `think` False, `num_predict` 300 (RAG) / 600 (acciones) / 40 (coordinador), recuperación con reordenador, k = 3. Una sola tanda, sin `ollama stop` entre peticiones (como en la app). CPU sin GPU. Parámetros en `eval/salidas/consumo/protocolo.json`.
- **Frases:** 3 por tipo, todas distintas (frases normales de estudiante, una ejecución de cada una), no la misma frase tres veces: así el rango recoge también la variación de la formulación.
- **Llamadas, tokens de entrada y de salida:** los suma `Traza` de lo que reporta Ollama en cada llamada (`prompt_eval_count` y `eval_count`). En esta versión de Ollama `prompt_eval_count` **incluye** los tokens reutilizados de la caché.
- **Tokens de entrada reutilizados de caché:** Ollama no los devuelve por la API, pero sí los escribe en su registro. Se lee la línea `cached n_tokens = N` de `%LOCALAPPDATA%\Ollama\server.log` (una por llamada al modelo) entre el inicio y el final de cada petición y se suman. Se comprueba que hay tantas líneas como llamadas del modelo (en las 15 peticiones coinciden). Es el mismo método que `eval/medir_cache.py`.
- **Segundos:** reloj de pared de toda la petición (coordinador + trabajador; en normativa incluye recuperar y reordenar). Medido con `time.perf_counter`.
- «Reutilizada» depende del orden: la caché de prefijo de Ollama reaprovecha lo que ya procesó la petición anterior (por ejemplo, el prompt fijo del coordinador y el del agente de acciones), así que la primera petición tras la carga reutiliza casi nada. Los valores de abajo son los de esta tanda y orden, no una garantía.

### Resultado: media (mín–máx) por petición, n = 3 por tipo (medido)

| Tipo | llamadas al modelo | tokens de entrada | tokens de salida | entrada reutilizada de caché | segundos |
|---|---|---|---|---|---|
| Duda de normativa | 2,0 (2,0–2,0) | 2080 (1966–2171) | 155 (27–319) | 145 (4–216) | 87,6 (66,2–120,2) |
| Cálculo de nota | 1,0 (1,0–1,0) | 228 (223–231) | 21 (21–21) | 212 (211–213) | 2,9 (2,6–3,3) |
| Plan de estudio | 3,7 (3,0–4,0) | 3628 (2540–4181) | 361 (262–410) | 2721 (1916–3521) | 83,4 (58,7–107,7) |
| Informe | 3,0 (3,0–3,0) | 1354 (1351–1357) | 252 (214–297) | 863 (617–987) | 44,8 (40,5–47,3) |
| Borrador de correo | 3,0 (3,0–3,0) | 1382 (1378–1384) | 170 (161–174) | 1118 (777–1289) | 27,9 (23,7–36,1) |

Lectura rápida (medido): el cálculo de nota cuesta una sola llamada corta del coordinador (el cálculo es Python); la normativa es lo más lento por la generación del RAG (~1 900 tokens de prompt con los fragmentos); el plan de estudio es lo que más tokens consume (3–4 vueltas del agente).

### Petición a petición (medido)

| Tipo | n | petición | llamadas | entrada | salida | reutilizada | s | resultado |
|---|---|---|---|---|---|---|---|---|
| Duda de normativa | 1 | ¿Cuántos días tengo para pedir la revisión de una nota de la PAU? | 2 | 2102 | 27 | 4 | 66.2 | abstención |
| Duda de normativa | 2 | ¿Cuál es el plazo de preinscripción en las universidades públicas de Madrid? | 2 | 2171 | 319 | 216 | 120.2 | abstención |
| Duda de normativa | 3 | ¿Cuántas veces puedo presentarme a la PAU para subir nota? | 2 | 1966 | 118 | 216 | 76.4 | normativa |
| Cálculo de nota | 1 | ¿Cuál es mi nota de admisión con las notas que tengo? | 1 | 231 | 21 | 213 | 2.6 | nota_admision |
| Cálculo de nota | 2 | Calcula mi nota de admisión | 1 | 223 | 21 | 211 | 2.9 | nota_admision |
| Cálculo de nota | 3 | ¿Con mis notas, qué nota de admisión me sale? | 1 | 229 | 21 | 211 | 3.3 | nota_admision |
| Plan de estudio | 1 | Hazme un plan de estudio para esta semana | 4 | 4164 | 410 | 2727 | 107.7 | plan_estudio |
| Plan de estudio | 2 | Necesito organizar mis estudios de los próximos días, ¿me haces un plan? | 3 | 2540 | 262 | 1916 | 58.7 | plan_estudio |
| Plan de estudio | 3 | Prepárame un calendario de estudio para estos 7 días | 4 | 4181 | 410 | 3521 | 83.8 | plan_estudio |
| Informe | 1 | Guárdame un informe con mis notas | 3 | 1351 | 214 | 617 | 47.3 | informe |
| Informe | 2 | Hazme un informe de cómo voy en cada asignatura | 3 | 1357 | 245 | 987 | 40.5 | informe |
| Informe | 3 | Quiero un informe de mis notas en mi Drive | 3 | 1354 | 297 | 986 | 46.6 | informe |
| Borrador de correo | 1 | Escribe un correo a mi orientador pidiéndole una reunión para hablar de mi grado | 3 | 1378 | 161 | 777 | 36.1 | correo_orientador |
| Borrador de correo | 2 | Redacta un mensaje para mi orientador pidiéndole una cita para hablar de qué grado elegir | 3 | 1384 | 174 | 1289 | 23.9 | correo_orientador |
| Borrador de correo | 3 | Mándale un correo a mi orientador contándole que estoy agobiado con los exámenes | 3 | 1384 | 174 | 1289 | 23.7 | correo_orientador |

Observaciones (medidas en esta tanda):
- Las dos primeras dudas de normativa acabaron en abstención («No consta en los documentos…»): en la 1.ª el modelo respondió en 8 tokens; en la 2.ª generó 300 tokens (el tope `num_predict`) y el validador de citas la convirtió en abstención. Por eso el rango de salida de normativa es tan ancho (27–319). La pregunta 1.ª tiene solo 4 tokens reutilizados porque es la primera petición tras el calentamiento.
- En normativa casi toda la caché reutilizada es el prompt del coordinador (~213 tokens); el prompt del RAG apenas se reutiliza (3 tokens), porque los fragmentos recuperados cambian con cada pregunta.
- **Fallo de enrutado, medido en la tanda anterior (conservada en `eval/salidas/consumo/tanda1_con_errores_de_enrutado/`):** de las 15 frases de la primera tanda, 2 las clasificó mal el coordinador como `nota_admision` («¿Qué nota mínima necesito en la PAU para poder acceder a la universidad?» y «Redacta un mensaje para mi orientador: quiero preguntarle por las notas de corte»). Esas ejecuciones no medían su tipo, así que **sustituí esas dos frases** y repetí la tanda completa; la tabla de arriba es la segunda tanda. La muestra es pequeña (2/15) y las frases se cambiaron después de ver el resultado: no es una tasa de error del coordinador (esa se mide con `eval/evaluar_coordinador.py`).

### Acierto del coordinador con frases nuevas (medido, primera tanda: 13/15)
En la primera tanda cada una de las 15 frases (3 por tipo, escritas para esta medida y que no están en `data/eval/intenciones*.json`) pasó por el coordinador real (`qwen3:4b-instruct`, salida JSON por esquema, mismo protocolo). La intención esperada es el tipo que se pretendía medir. Resultado: **13/15** correctas (87 %). Datos: `eval/salidas/consumo/tanda1_con_errores_de_enrutado/consumo.jsonl` (campo `intencion`).

Las dos que clasificó mal:

| Frase | Esperada | Elegida por el coordinador |
|---|---|---|
| «¿Qué nota mínima necesito en la PAU para poder acceder a la universidad?» | normativa | nota_admision |
| «Redacta un mensaje para mi orientador: quiero preguntarle por las notas de corte» | correo_orientador | nota_admision |

Ambas acabaron en la calculadora de nota (una sola llamada, sin RAG ni correo), así que el estudiante habría recibido el cálculo de su nota en vez de la respuesta pedida. Es una muestra pequeña (15) y solo una tanda con semilla 42: indica el tipo de fallo (peticiones que mencionan «nota» o «notas» sin pedir calcular la propia), no una tasa fiable. No se ha cambiado el coordinador. Con las frases sustituidas, la segunda tanda dio 15/15, pero no cuenta como acierto: las sustitutas se eligieron después de ver el fallo.

### Registros de evaluaciones anteriores (medido entonces, no repetido ahora)
| Fuente | Qué mide | Cifras (media y rango) |
|---|---|---|
| `eval/salidas/cache_qwen3_4b-instruct.jsonl` (25 preguntas del RAG, sin coordinador) | una llamada de normativa | entrada 1 913,8 (1 785–2 106); salida 136,5 (38–300); segundos de generar 85,7 (60,2–124,7); segundos de recuperar 4,9 (3,1–16,1). No registra caché. |
| `eval/salidas/cache_antes.json` y `cache_sin_pregunta_inicial.json` (5 preguntas, `server.log`) | normativa con caché | tokens reutilizados 347,4 y 348,6 (1–436); segundos totales 73,4 y 75,6 (63,5–81,1). |
| `eval/salidas/coordinador.jsonl` (30 peticiones) | solo el coordinador | entrada 189,2 (181–201); salida 20,6 (19–23); segundos 3,8 (2,9–10,7). Hoy el coordinador gasta ~228 de entrada: no he investigado a qué se debe la diferencia. |
| `eval/salidas/escenarios_acciones.jsonl` (herramientas falsas, sin coordinador, versión anterior del agente) | plan de estudio, 3 escenarios | 2–4 vueltas; entrada total 2 083–5 511; salida total 96–332; 25,2–85,9 s. |

Los 1 143 archivos de `logs/` mezclan ejecuciones de tests y de uso manual (a veces con modelos falsos) y no se han usado.

## Medida 2 · Coste de construcción (leído de ccusage, no estimado)

### Cómo se ha leído y filtrado
- Comando: `npx ccusage@latest session --project C--Users-34658-Desktop-Proyecto-Final-DL -z Europe/Madrid --json`. La opción `--project` de ccusage filtra por la carpeta de transcripciones de Claude Code (`~/.claude/projects/C--Users-34658-Desktop-Proyecto-Final-DL`, es decir, `Proyecto_Final_DL`).
- Comprobación: salen **15 sesiones** y sus identificadores son exactamente los 15 `.jsonl` de esa carpeta. La carpeta `...Educaci-n-Proyecto-DL` (otro proyecto) queda fuera. Sin el filtro ccusage devuelve todos los proyectos de la máquina.
- Por día: `ccusage daily` no admite `--project`, así que se ha lanzado `session --project … --since D --until D` para cada día (zona Europe/Madrid). La suma de los días coincide con el total.
- «USD» es el coste **equivalente** calculado por ccusage con tarifas de API; no es lo que se haya pagado. Los datos siguen creciendo mientras se escribe esta sesión: son los de la lectura hecha al final de ella (antes del commit). Datos crudos en `eval/salidas/consumo/ccusage/`.

| Día | sesiones | entrada | salida | escritura caché | lectura caché | USD |
|---|---|---|---|---|---|---|
| 2026-11-25 | 1 | 28 | 10.862 | 69.059 | 1.141.648 | 1.00 |
| 2026-11-26 | 5 | 838 | 501.559 | 1.258.007 | 66.944.242 | 17.77 |
| 2026-11-28 | 5 | 596 | 345.566 | 1.009.044 | 56.157.235 | 14.94 |
| 2026-11-29 | 4 | 406 | 147.658 | 496.510 | 26.567.953 | 6.07 |
| **Total** | **15** | 1.868 | 1.005.645 | 2.832.620 | 150.811.078 | 39.77 |

Por modelo (ccusage, USD equivalentes): Sonnet 5.5 32,07 · Opus 5.5 7,68 · Haiku 5.5 0,02. No hay sesiones del proyecto el 22, 23, 24 y 27 de noviembre.

## Coste por alumno · modelo financiero
El coste por alumno se calcula en [`docs/modelo_financiero.xlsx`](modelo_financiero.xlsx), a partir de los tokens **medidos** de la Medida 1 de este documento (hoja «Consumo»: tokens por tipo de petición × usos por alumno y mes). Los tokens son medidos; los usos por alumno y mes, los precios y el resto de supuestos son **estimaciones** del equipo y así se etiquetan en la columna «Tipo» de la hoja «Supuestos». Todo lo demás se calcula con fórmulas (hojas «Resumen» y «Mensual»). Comprobado el 2026-11-30 (leyendo el archivo): se abre, tiene 4 hojas (Resumen, Supuestos, Consumo, Mensual) y no contiene datos personales.
