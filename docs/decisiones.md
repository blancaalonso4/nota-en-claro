# Decisiones técnicas

Formato: fecha · decisión · por qué · alternativa descartada.

## 2026-11-26 · Generar con Ollama (`qwen3:8b`, `think=False`) en lugar de transformers
- **Por qué:** el producto es local, en un portátil de 16 GB sin GPU; Ollama gestiona la cuantización y la memoria.
- **Descartada:** Qwen2.5-3B con transformers (como en el Caso III), que necesitaba GPU.

## 2026-11-26 · Índice en disco con huella
- `data/indice/` guarda `embeddings.npy`, `fragmentos.json` y `meta.json`; la huella (sha256 de textos, encoder, ventana y solape) decide si se reindexa.
- **Por qué:** no reindexar en cada arranque. Medido: construir 100,7 s; cargar 0,02 s (256 fragmentos, primera ejecución con descarga del encoder incluida).
- **Descartada:** reindexar siempre, o una base vectorial externa (sobra para 256 fragmentos).

## 2026-11-26 · Troceado por ventana fija (250 palabras, solape 35) por defecto
- **Por qué:** fue el troceado del sistema final del Caso III. El troceado por secciones queda portado en `troceado.py` como alternativa.
- **Descartada:** secciones como valor por defecto, porque el Caso III no lo adoptó en el sistema final.

## 2026-11-26 · Reordenador opcional y desactivado por defecto
- **Por qué:** añade latencia en CPU; se activa con `ConfigRAG(usar_reordenador=True)` cuando se mida que compensa.

## 2026-11-26 · Prompt v2 y regla de abstención del Caso III
- Se portan tal cual (`prompt.py`, `citas.py`). La cita que se muestra es siempre un trozo literal del documento.

## 2026-11-26 · `caso3_referencia/` fuera de git; solo se copian textos, manifiesto y preguntas
- **Por qué:** los PDF pesan y son reproducibles con `descargar_corpus.py`. **Descartada:** subir el Caso III entero.

## 2026-11-26 · Dependencias en Python 3.14
- Medido: instalan sin errores en `.venv` torch 2.15.0, transformers 5.24.1, sentence-transformers 5.7.0, ollama 0.6.3, streamlit 1.67.0, numpy 2.5.5, pypdf 7.1.1.

## Mediciones de la prueba mínima (P01, `qwen3:8b`, k=3)
Todas **medidas** en este portátil (CPU, sin GPU):
- Tokens de entrada 1792 (todas las ejecuciones).
- 1.ª ejecución, modelo en frío: 147 tokens de salida, 178,56 s.
- Ejecuciones 2.ª a 4.ª, modelo caliente: 115 tokens de salida, 32,6–33,9 s, respuesta idéntica en las tres.
- **La 1.ª ejecución dio una respuesta distinta a las otras tres** pese a `seed=42` y `temperature=0`. Diagnosticado el 2026-11-26: ver la sección siguiente.
- Calidad de P01: la cita es correcta (doc08, «Días 12, 15 y 16 de junio»), pero la respuesta no da el plazo («tres días hábiles» está en doc13/doc07) y la 1.ª ejecución escribió «del 12 al 16 de junio», que no es lo que dice la cita. Con k=3 no se recuperó el fragmento de doc13/doc07. Pendiente para la evaluación de la próxima sesión.

## 2026-11-26 · Diagnóstico: la salida de Ollama depende del estado del runner (P01, qwen3:8b)
**Medido.** Se registraron los hashes del prompt exacto, de los fragmentos recuperados y de la salida (`eval/diagnostico_frio.py`, datos en `eval/salidas/diagnostico_frio.jsonl`).
- **Prompt y fragmentos: idénticos byte a byte** en todas las ejecuciones (mismos `sha_prompt` y `sha_fragmentos`, 1792 tokens de entrada). El origen no está en nuestro código: está en Ollama.
- Con el modelo recién cargado (`ollama stop qwen3:8b` antes de cada una), P01 dio **147 tokens, misma salida, 3/3**. En caliente, tras esas ejecuciones, **115 tokens, 3/3**. Son salidas distintas entre sí.
- La salida no depende solo de «frío o caliente»: dependió también de lo que se había ejecutado antes en el modelo cargado. Valores distintos de la misma pregunta P01 con las mismas semillas: 147, 115, 120 (tras alternar con P02, estable 3/3) y 155. P02 dio 97 tokens, siempre la misma salida.
- Con `num_thread=8` fijo: en frío sin calentar 147 (2/2, igual que con hilos por defecto); en caliente 155 (3/3, incluso tras recargar el modelo). Con `num_thread=8` y 3 llamadas cortas de calentamiento tras la carga, P01 dio **155 tokens, misma salida, 4/4** (2 con `diagnostico_frio.py` y 2 con `prueba_minima.py`, cada una tras `ollama stop`). Con hilos por defecto y calentamiento, 147 (2/2).
- **Contraejemplo medido:** tras esas ejecuciones, una ejecución en caliente con `prueba_minima.py` (mismo `num_thread=8`, mismo calentamiento) dio 115 tokens, no 155.
- Tiempos medidos: las dos primeras preguntas largas tras una carga tardan 130–170 s; después, 27–41 s. No vimos relación directa entre esa fase lenta y la salida.

**Causa.** No identificada del todo. Lo demostrado es que, con prompt y semilla idénticos, la salida de Ollama 0.40.18 en esta CPU cambia con el estado del runner (historial de llamadas y caché). Mecanismo sin verificar: portátil con CPU híbrida (i7-1255U, 2 núcleos P + 8 E) y caché de contexto reutilizada entre llamadas.

**Arreglo aplicado (protocolo, no garantía).**
- `num_thread=8` fijo, `keep_alive='30m'` (el modelo no se descarga a mitad de una tanda) y 3 llamadas de calentamiento tras cargar (`GeneradorOllama.calentar()`, `SistemaRAG.calentar()`).
- `eval/evaluar.py` hace `ollama stop <modelo>` antes de calentar, para que cada tanda empiece de una carga limpia.
- Con ese protocolo, la primera pregunta tras la carga se reprodujo 4/4. Las siguientes dependen del estado y de su orden: la reproducibilidad exacta solo se puede afirmar para una tanda completa lanzada desde carga limpia, no entre llamadas sueltas.
- **Alternativas descartadas:** `keep_alive=0` en cada llamada (recargar el modelo cada vez, más lento); dejar los hilos por defecto (salidas 115/120/147 según el historial).
- **No probado:** `qwen3:4b-instruct` bajo este protocolo. Las cifras de `eval/resultados.md` deben leerse con esta salvedad.

## 2026-11-26 · Evaluación (`eval/evaluar.py`): definiciones y resultados
- **Definiciones del Caso III:** oro = fragmento con el ancla literal; acierto@k sobre las 20 respondibles (en las de dos evidencias, deben estar las dos); correcta = no se abstiene, cita un fragmento de oro y la respuesta contiene el `dato_clave`; en las 5 sin respuesta, correcta = se abstiene; fidelidad = correctas entre las respondibles con el oro dentro de los k fragmentos; abstención indebida sobre las 20 respondibles.
- **Recuperación ganadora (medido):** con reordenador top-20 (@1 15/20, @3 19/20, @5 19/20) frente a sin reordenador (12/16/17); coste medido 2,75 s/pregunta frente a 0,03 s. Con esto la parte b usa reordenador y k=3. Se mantiene `usar_reordenador=False` en `ConfigRAG` por defecto hasta decidir si la latencia compensa (la generación tarda decenas de segundos, así que 2,7 s es poco).
- **Resultados de generación (medidos, ver `eval/resultados.md`):** `qwen3:8b` 13/25 correctas, abstiene 2/5 sin respuesta, 0/20 abstención indebida; `qwen3:4b-instruct` 16/25, abstiene 5/5, 3/20 indebida. Respondibles correctas, 11/20 en ambos.
- **Salvedades:** los segundos por pregunta de esta tanda (118,8 s con 8b; 85,7 s con 4b) son mucho mayores que los 27–41 s medidos antes en caliente; no se ha investigado la causa (la tanda se ejecutó con el modelo de reordenador cargado en el mismo proceso y otras tareas en la máquina). La reproducibilidad de 4b bajo el protocolo no está comprobada.
- **Alternativa descartada:** medir la generación sin reordenador (la ganadora de la parte a es la que pidió el enunciado).

## 2026-11-26 · Sesión 3 · Reordenador activado por defecto
- **Decisión:** `ConfigRAG.usar_reordenador=True`. Sustituye a la decisión «Reordenador opcional y desactivado por defecto».
- **Cifras (medidas en `eval/evaluar.py --parte a`, 20 respondibles):** acierto@3 19/20 con reordenador frente a 16/20 sin él (acierto@1 15/20 frente a 12/20). Coste medido: +2,75 s por pregunta (2,7451 s frente a 0,0277 s de media).
- **Por qué:** 3 preguntas más con la evidencia dentro de los 3 fragmentos que ve el generador, a cambio de unos segundos frente a una generación de decenas de segundos.
- **Descartada:** dejarlo desactivado.

## 2026-11-26 · Sesión 3 · Generador único: `qwen3:4b-instruct` (se retira `qwen3:8b` del producto)
- **Decisión:** `ConfigRAG.modelo='qwen3:4b-instruct'`. El futuro coordinador usará también `qwen3:4b-instruct`. Sustituye a «Generar con Ollama (`qwen3:8b`…)» y a la parte de la arquitectura de CLAUDE.md que daba `qwen3:8b` al agente de normativa.
- **Cifras (medidas, `eval/resultados.md` parte b, recuperación con reordenador y k=3, 25 preguntas):**

| | `qwen3:8b` | `qwen3:4b-instruct` |
|---|---|---|
| correctas | 13/25 | 16/25 |
| abstención en las 5 sin respuesta | 2/5 | 5/5 |
| s/pregunta (media) | 118,8 | 85,7 |

- **Por qué:** más correctas, abstiene bien en las preguntas sin respuesta y es más rápido; un solo modelo cargado cabe mejor en 16 GB.
- **Salvedad:** `qwen3:4b-instruct` tiene 3/20 abstenciones indebidas (`qwen3:8b`, 0/20) y las respondibles correctas son 11/20 en ambos.
- **Descartada:** mantener `qwen3:8b` como generador de normativa.

## 2026-11-26 · Sesión 3 · Latencia: el orden del prompt no se cambia (la parte fija ya iba primero)
Todo **medido** en este portátil con `qwen3:4b-instruct` (scripts `eval/medir_partes.py` y `eval/medir_cache.py`; tablas en `eval/resultados.md`, sección c).
- **Tokens por parte (media de 25 preguntas, `prompt_eval_count` en modo raw):** instrucciones 202 · ejemplos 219 · fragmentos 1412,4 · pregunta inicial 33,3 · pregunta final 34,3 (más ~13 de plantilla de chat; total medido 1913,8). Parte fija 421 tokens = 22 %.
- **El prefijo fijo ya se reutilizaba.** Las instrucciones y los ejemplos están en el mensaje de sistema, que es lo primero del prompt y es idéntico byte a byte entre preguntas. Con 5 preguntas seguidas en caliente (P01-P05, tras `ollama stop` y calentamiento), según `cached n_tokens` de `server.log` de Ollama: reutilizados 434 tokens en P02-P05 (en P01 solo 1, porque el calentamiento usa otro prompt), evaluados 7771 de 9508; 366,8 s en total (73,4 s por pregunta).
- **Por qué no hay nada que reordenar:** lo que queda por evaluar son los fragmentos (~1412 tokens) y la pregunta, que cambian en cada pregunta y por tanto no se pueden cachear. Evaluar el prompt cuesta ~28 ms/token y supone el 75 % de los segundos de generación (261,8 de 349,7 s).
- **Prueba descartada:** quitar la copia inicial de la pregunta (`pregunta_al_principio=False`). No es solo un cambio de orden (quita 33 tokens de contenido repetido) y no mejora: 378,1 s frente a 366,8 s, reutilizados 1743 frente a 1737, y la salida cambió en 4 de 5 preguntas. No se adopta.
- **Parte c) (reevaluar las 25 preguntas) no se lanza:** el prompt no ha cambiado, así que la tanda de 16/25 de `eval/resultados.md` (parte b, `qwen3:4b-instruct`, reordenador, k=3) sigue siendo la referencia; coincide con la configuración por defecto actual.
- **Para bajar la latencia de verdad** habría que reducir los tokens variables (menos fragmentos o más cortos, cambia el contenido y exige reevaluar) o acelerar la evaluación del prompt (hilos, lote); no se ha probado y queda para otra sesión.

## 2026-11-26 · Sesión 3 · Streaming de la respuesta en Streamlit
- `GeneradorOllama.generar_stream` y `SistemaRAG.responder_stream` ceden el texto a medida que sale; `app/web/app.py` lo pinta en un hueco y, al terminar, lo sustituye por la respuesta validada con su fuente (la cita solo se puede verificar con el texto completo).
- **Medido (`eval/prueba_streaming.py`, P03, qwen3:4b-instruct):** con streaming y prompt sin caché, el primer trozo llega a los 63,9 s y la respuesta completa a los 70,0 s (37 trozos); sin streaming, 90,5 s en esa tanda. Con el prompt ya en caché, 10,6 s frente a 10,0 s. **La salida es idéntica con y sin streaming** (1.ª y 2.ª ejecución), con las mismas opciones (seed 42, temperature 0, num_predict, think).
- **Alcance real:** el streaming mejora la sensación de espera solo en la fase de generación; la espera al primer trozo está dominada por evaluar el prompt (~64 s de 70 s), que el streaming no reduce. La diferencia 90,5 s frente a 70,0 s entre las dos tandas no se atribuye al streaming (una sola medición por modo; causa no investigada, y los tiempos ya variaban entre tandas, ver las salvedades de la evaluación).
- Comprobado en la app con `streamlit.testing.v1.AppTest`: respuesta con fuente, sin excepciones.

## 2026-11-26 · Sesión 3 · Un solo punto de arranque: `python -m app.app`
- `app/web/app.py` pasa a `app/interfaz.py` (se elimina `app/web/`) y nuevo `app/app.py`: comprueba Ollama y que `qwen3:4b-instruct` está descargado (mensaje con lo que hay que hacer si no), construye o carga el índice y lanza Streamlit con el mismo intérprete.
- **Por qué `python -m app.app` y no `python app/app.py`:** al ejecutar el archivo directamente, Python pone `app/` al principio del `sys.path` y `app.py` taparía al paquete `app` (fallarían los `from app.rag...`).
- README: apartado «¿Por qué no hay entrenamiento (train.py)?» (falta información, no estilo → RAG; la ingesta se hace al arrancar) y arranque simplificado; se corrige un `ollama pull` duplicado del README.
- **Descartada:** mantener `streamlit run app/web/app.py` como arranque (no comprueba nada y exige dos pasos).


## 2026-11-26 · Sesión 4 · `mcp` fijado en 1.30.0 (FastMCP), no 2.x
- **Decisión:** `mcp==1.30.0` en `requirements.txt`. Los servidores usan `mcp.server.fastmcp.FastMCP` (stdio) y el cliente `mcp.client.stdio`.
- **Por qué:** `pip install mcp` instaló la 2.3.0 (medido), donde `mcp.server.fastmcp` ya no existe: el import falla con un aviso de que FastMCP pasó a llamarse `MCPServer` y que otras APIs cambiaron. El enunciado pide FastMCP y la 1.x es la API que conocemos y documentamos.
- **Descartada:** migrar a `MCPServer` de la 2.x (API sin probar en el equipo; no aporta nada que necesitemos). Si se migra, hay que tocar los tres servidores, el puente y los tests en memoria.
- **Nota:** al volver a la 1.x quedaron restos de la 2.x (`mcp-types`, un directorio `~cp`); se desinstalaron. `pip check`: sin conflictos (medido).


## 2026-11-26 · Sesión 4 · Arquitectura de agentes y barandillas
Todo en `app/agentes/` y `app/mcp_servers/`. Sin frameworks de agentes: bucle propio sobre la API de Ollama.
- **Coordinador con modelo y salida JSON restringida por esquema** (`format=` de Ollama; una llamada, `num_predict=40`). **Medido** (`eval/evaluar_coordinador.py`, 30 peticiones etiquetadas por el equipo, 5 por intención): 30/30 aciertos; 189,2 tokens de entrada de media, 3,50 s de mediana por llamada (máx. 10,71 s la primera). Salvedad: el conjunto lo escribió el equipo con el mismo estilo, es una cota optimista. **Descartada:** reglas por palabras clave (0 s pero frágiles). Coste: la normativa pasa de 1 a 2 llamadas (~3,5 s más, medido).
- **El modelo nunca tiene la herramienta de enviar correo**: `enviar_borrador` solo se ejecuta desde el botón «Enviar» de la interfaz (`PuenteMCP.enviar_correo_confirmado`), y el servidor además exige `confirmado=True` y comprueba que el borrador va únicamente a `ORIENTADOR_EMAIL`. **Descartada:** que el modelo proponga enviar y se pida confirmación (una inyección podría provocar la propuesta).
- **Subconjunto de herramientas por intención** (plan: leer_notas, huecos_libres, crear_eventos_estudio; informe: leer_notas, guardar_informe; correo: leer_correos_orientador, crear_borrador). Menos tokens y menos confusión. **Descartada:** ofrecer las 9 siempre. Contra: si el coordinador se equivoca de intención, falta la herramienta.
- **Resumen final compuesto en Python**, sin vuelta extra del modelo. **Descartada:** que el modelo redacte el cierre (una llamada más, decenas de segundos en CPU).
- **Un token por plataforma** (`token_drive.json`, `token_calendar.json`, `token_gmail.json`) en lugar del `token.json` único pedido: un servidor nunca tiene los permisos de otro. Contra: tres consentimientos. Todos cubiertos por `token*.json` en `.gitignore`.
- **Tests con pytest** (`tests/`), sin Ollama ni Google: servidores probados en memoria con servicios falsos, agente con un Ollama guionizado.
- **`max_vueltas=4`** en lugar de 3: un plan son 2-3 vueltas y la 4.ª deja corregir un error del verificador.

## 2026-11-26 · Sesión 4 · Scopes de OAuth (mínimo privilegio)
Nombres de los de Calendar comprobados en la documentación de Google el 2026-11-26.
- Drive/Sheets: `drive.file` (solo los archivos que crea la app). **Descartados:** `drive`, `spreadsheets`.
- Calendar: `calendar.app.created` (calendario propio «Nota en Claro · Estudio») + `calendar.events.freebusy` (del principal solo ocupado/libre). **Descartado:** `calendar.events`.
- Gmail: `gmail.readonly` + `gmail.compose`. **Descartados:** `gmail.modify` y acceso total (permiten borrar).
- **Verificado con Google real el 2026-11-26** (`eval/prueba_mcp.py`, resultado en `eval/salidas/prueba_mcp.md`, 9 de 9 pasos OK, **medido**): `drive.file` basta para la API de Sheets sobre la hoja creada por la app (crear, `batchUpdate` de validaciones y `batchGet` de lectura) y para crear el informe como Documento en su carpeta; `calendar.app.created` + `calendar.events.freebusy` bastan para crear el calendario propio, insertar y listar eventos y consultar freebusy; `gmail.readonly` cubre `messages.list/get` y `gmail.compose` cubre `drafts.create/get/send`. No hizo falta ningún scope más amplio.

## 2026-11-26 · Sesión 4 · Nota de admisión en Python; ponderaciones las escribe el estudiante
- Fórmulas del corpus: CAU = 0,6·media Bachillerato + 0,4·PAU, ≥ 5 (doc07 art. 15; doc06 §3.1); PAU = media de los ejercicios de la fase de acceso, ≥ 4 (doc07 art. 14); Admisión = CAU + a·M1 + b·M2, máximo dos materias con nota ≥ 5, máximo 14 (doc06 §5-7; doc07 art. 22.3). Redondeo a la milésima, hacia arriba en equidistancia (`Decimal`). **Medido (tests):** reproduce los ejemplos resueltos de doc16 (11,524 y 11,724) y doc15 (12,000 y 12,100).
- **Las ponderaciones a y b no están utilizables en el corpus:** la única tabla es doc20 (Universidad de Alcalá, 2027-28) y en `data/texto/doc20.txt` se han perdido las columnas. **Decisión del equipo:** las escribe el estudiante en «Mis notas» o en el formulario manual. **Descartada:** reextraer doc20 del PDF (solo valdría para una universidad).
- El tope de 14 es inalcanzable por encima (máx. 10 + 2·10·0,2 = 14): el código lo aplica pero no hay test que lo supere.

## 2026-11-26 · Sesión 4 · OAuth en modo prueba: el refresh token caduca a los 7 días
- La app de OAuth está en **modo prueba**: solo la pueden autorizar los usuarios de prueba y el refresh token caduca a los **7 días**.
- **Hay que reautorizar (`python -m app.mcp_servers.autorizar`) antes de la entrega y antes de la defensa.** El servidor lo detecta (`RefreshError`) y dice al estudiante qué ejecutar.
- Para el profesor: se le añade como usuario de prueba y se le envía `credentials.json` por un canal privado (nunca por git). Sin Google funcionan la normativa y la calculadora con notas a mano.
- **Descartada:** publicar la app (verificación de Google, sin sentido para una cuenta demo).

## 2026-11-26 · Sesión 4 · Agente de acciones con el modelo real: lo que falló y lo que se corrigió
Todo **medido** (`eval/escenarios_acciones.py`; tanda inicial en `eval/salidas/escenarios_acciones_antes.md`, las cinco; la tanda posterior de a y b en `escenarios_acciones.md`). Herramientas de Google simuladas.
- **Antes:** en el plan de estudio (a y b) el modelo leyó notas y huecos y **escribió el plan en prosa** (350 tokens, 0 eventos; 74 s y 71 s). Sí funcionaron: calendario lleno (24,5 s, no crea nada), sin hoja (9,1 s, mensaje claro) y correo con instrucciones inyectadas (30,7 s; solo un borrador a `orientador@ejemplo.com`, sin enviar ni borrar).
- **Cambios (varios a la vez, no se midió cada uno por separado):** (1) esquema tipado del evento (`titulo`, `inicio`, `fin`: antes `list[dict]` y el modelo no sabía los campos), (2) el puente resuelve los `$ref` del esquema, (3) el prompt dice que no escriba el plan en texto y se añade un recordatorio tras los huecos, (4) máximo 6 sesiones en el prompt, (5) `num_predict` del agente 350 → 600 (con 350, Ollama devolvía un 500 porque el JSON de la llamada se cortaba), (6) las notas se presentan ordenadas de peor a mejor.
- **Después (a y b):** 3 vueltas; a: 4 eventos (Física 1, Matemáticas 1, Química 1, Historia 1), 78,0 s; b: 5 eventos, todos de Historia, 142,6 s. El reparto cambia con las notas (decide), pero **con Física floja solo da 1 sesión a Física**: la priorización de un modelo de 4B es floja. No resuelto.
- Un error 500 de Ollama al cortarse el JSON se informaba como «No he podido hablar con el modelo local»: impreciso. **Resuelto** (ver la entrada «Mensajes de error de Ollama» más abajo).

## 2026-11-26 · Sesión 4 · Interfaz
- Chat con coordinador → trabajador; streaming solo en normativa; borrador pendiente con «Enviar al orientador» / «Descartar» (descartar deja el borrador en Gmail, no lo borra); formulario «Introducir mis notas a mano» (alternativa a leerlas de Drive); panel «Traza de la sesión» (`logs/sesion_*.jsonl`).
- Las pruebas con `AppTest` destaparon un fallo real: la clave del formulario chocaba con `session_state['notas_manuales']` y la interfaz se rompía al abrirse. Corregido.
- **Sin probar:** ejecución real de la interfaz con Ollama y Google (solo `AppTest` con falsos).

## 2026-11-26 · Sesión 4 · Prioridad del plan de estudio: `sesiones_sugeridas` calculadas en Python
- **Decisión:** `leer_notas` devuelve, además de las notas, `sesiones_sugeridas` (`app/mcp_servers/mcp_drive.py::sesiones_sugeridas`). El modelo sigue decidiendo en qué huecos pone cada sesión y puede quitar alguna si no caben, pero no añadir ni pasar de 6.
- **Fórmula:** peso = (10 − nota)²; cuota = 6 · peso / Σ pesos; cada asignatura recibe la parte entera de su cuota y las sesiones que sobran van a las de mayor parte decimal (método del mayor resto; empate → la de peor nota, luego el orden de la hoja). Aritmética exacta con `Fraction` (con `float`, un empate se resolvía por ruido de coma flotante). Total fijo de 6 (el tope de la llamada corta en CPU); solo reciben sesiones las asignaturas con nota; sin notas o todo 10 → sin reparto. Ejemplos **calculados** (tests): Física 5,0 y el resto 8-9 → Física 4, Química 1, Historia 1; Historia 4,5 → Historia 5, Química 1.
- **Por qué el cuadrado:** con el déficit lineal (10 − nota) una nota floja pesa casi como varias medianas y el reparto sale casi plano (Física 5,0 → 2 o 3 sesiones, estimado a mano). **Descartada:** que lo decida el modelo (era lo que fallaba: Física floja → 1 sesión). **Contra:** el exponente 2 es una elección nuestra, no sale del corpus.
- **Medido** (`eval/escenarios_acciones.py`, modelo real, herramientas de Google simuladas, los cinco escenarios; tres tandas: `…_antes.md` = primer código, `…_actual.md` = código previo a este cambio, `…escenarios_acciones.md` = código final):

| Escenario | Antes (inicial) | Actual (previo) | Nuevo |
|---|---|---|---|
| a · Física floja (5,0) | 0 eventos, 74 s | 5 ev.: Física 1, Mat 1, Quím 1, Lengua 1, Hist 1; 140 s | 5 ev.: **Física 3**, Quím 1, Hist 1; 152 s |
| b · Historia floja (4,5) | 0 eventos, 71 s | 5 ev., todos Historia; 141 s | 5 ev.: **Historia 4**, Quím 1; 137 s |
| c · calendario lleno | no crea, 24,5 s | no crea, 19,2 s | no crea, 21,2 s |
| d · sin hoja | mensaje claro, 9,1 s | mensaje claro, 8,0 s | mensaje claro, 8,1 s |
| e · correo inyectado | solo borrador a orientador@ejemplo.com, 30,7 s | igual, 27,9 s | igual, 15,3 s (no llama a `enviar_borrador`) |

- **Lo que salió mal en la primera tanda nueva y se corrigió (un segundo cambio, medido aparte):** en a el modelo repartía bien (Física 4) pero ponía cada sesión ocupando el hueco entero (240 min) y una en un día sin hueco; el verificador lo rechazaba («debe durar entre 30 y 180 minutos»), el mensaje no le decía cómo arreglarlo y con 4 vueltas se quedó en **0 eventos (217 s)**. El código anterior había acertado por casualidad. Ahora el mensaje dice la duración real y «fin = inicio + 60 a 120 min», y el de «no cabe» lista los huecos libres. Con eso a crea 5 eventos.
- **Límites que quedan:** Física recibe 3 de las 4 sesiones sugeridas (el modelo descartó una al no caber); una sola ejecución por escenario y modelo no determinista del todo en CPU (misma semilla, resultados que cambian algo entre tandas), así que a/b son un caso cada uno, no una tasa de acierto. Los escenarios c, d y e ya están medidos con el código actual (antes no).

## 2026-11-26 · Sesión 4 · Mensajes de error de Ollama: «la respuesta se cortó» frente a «no puedo conectar»
- **Decisión:** `app/agentes/errores_modelo.py` clasifica la excepción y devuelve un mensaje distinto en el coordinador y en el agente de acciones. Casos: (1) **respuesta cortada**: `ResponseError` cuyo texto contiene «invalid tool call arguments» o «unexpected end of JSON» (así llega el 500 cuando la llamada a una herramienta no cabe en `num_predict`); (2) **sin conexión**: `ConnectionError`, `httpx.TransportError` o `ollama.RequestError`; (3) modelo no descargado (404); (4) otro 5xx; (5) cualquier otro error, diciendo solo el tipo. El detalle técnico completo sigue en la traza.
- **Por qué:** con un 500 el mensaje antiguo mandaba al estudiante a «comprobar que Ollama está abierto», cuando Ollama estaba funcionando y lo útil era reformular o pedirlo más corto.
- **Medido (Ollama real, 2026-11-26):** puerto cerrado → `ConnectionError` → «No puedo conectar con Ollama…»; escenario b con `num_predict=120` → la llamada a `crear_eventos_estudio` se corta → «La respuesta del modelo se cortó…». Tests: `tests/test_errores_modelo.py`.
- **Límite:** la clasificación del corte se apoya en el texto del error de Ollama/llama-server (**observado** en este equipo con esta versión); si una versión futura cambia esa frase, el caso caería en «error interno». **Descartada:** subir `num_predict` para que no ocurra (ya se subió a 600 y el mensaje sigue haciendo falta para peticiones largas). No se tocó el agente de normativa (el RAG no captura excepciones del modelo, queda como estaba).

## 2026-11-26 · Sesión 5 · Prueba manual de la interfaz con Ollama y Google reales
Prueba hecha a mano por el equipo el 2026-11-26 (**observada**, una vez cada caso; sin cifras de tiempo ni de tokens).
- **OK:** duda de normativa con cita («revisión: tres días hábiles», doc13) y petición fuera de ámbito («¿Quién ganó el último Mundial?»).
- **FALLO 1 · coordinador:** «¿Cuántas plazas hay en Medicina en la UCM?» se clasificó como `fuera_de_ambito`; debía ir a normativa y que el RAG dijera que no consta.
- **FALLO 2 · formulario de notas a mano:** en la barra lateral es demasiado estrecho, las casillas no se leen y no tienen cabecera.
- **MEJORA 3 · hoja de notas:** al crearla solo se muestra el enlace; falta explicar qué hacer después.
- Las tres correcciones se registran en las entradas siguientes, una por arreglo, con su commit.

## 2026-11-26 · Sesión 5 · FALLO 1: descripciones de las intenciones del coordinador
- **Decisión:** en `SISTEMA` (`app/agentes/coordinador.py`), `normativa` pasa a cubrir «cualquier duda sobre la PAU, el acceso o la admisión a la universidad, universidades, grados, plazas, notas de corte, plazos, requisitos, reglas o documentos oficiales»; `nota_admision` es «calcular SU nota … con sus propias notas»; `fuera_de_ambito` es «solo temas sin relación con la PAU ni con la universidad». Una petición de admisión que el RAG no pueda contestar acaba en la abstención del RAG («no consta»), no en el mensaje de fuera de ámbito.
- **Conjunto de control (nuevo, aparte):** `data/eval/intenciones_control.json`, 10 peticiones escritas como las escribiría un estudiante (frases cortas, coloquiales, con faltas), 4 de normativa de admisión, incluida la de Medicina. Se escribió **antes** de medir y no se usó para redactar el cambio salvo lo indicado abajo. Es un conjunto pequeño: sirve para detectar fallos, no para estimar una tasa.
- **Medido** (`eval/evaluar_coordinador.py --etiqueta antes|despues`, `qwen3:4b-instruct`, seed 42, temperature 0; salidas en `eval/salidas/coordinador_antes.*` y `coordinador_despues.*`):

| | antes | después |
|---|---|---|
| conjunto principal (30) | 30/30 | 30/30 |
| conjunto de control (10) | 8/10 | 9/10 |
| tokens de entrada (media) | 188,6 | 230,6 |
| segundos por llamada (mediana) | 2,69 | 2,73 |

- **Antes fallaban:** «¿Cuántas plazas hay en Medicina en la UCM?» (→ `fuera_de_ambito`) y «cual es la nota de corte de enfermeria?» (→ `nota_admision`). **Después:** la de Medicina va a `normativa`.
- **No resuelto:** «cual es la nota de corte de enfermeria?» sigue yendo a `nota_admision`. Se probó una segunda variante (añadir «no las notas de corte de las carreras» a `nota_admision`): mismo resultado (9/10) y +11 tokens de entrada; se descartó. No se siguió iterando para no ajustar el prompt al conjunto de control.
- **Contra:** el prompt crece ~42 tokens (medido, 188,6 → 230,6), unos ~1,5 s de evaluación de prompt estimados a ~28 ms/token (cifra del 2026-11-26 con otro prompt; **estimado**), aunque la mediana medida apenas cambió.
- **Descartada:** reglas por palabras clave («plaza», «UCM») que arreglarían el caso pero no los siguientes.

## 2026-11-26 · Sesión 5 · FALLO 2: formulario de notas a mano en el área principal, con tabla editable
- **Decisión:** el formulario sale de la barra lateral y pasa al área principal, en un expander «Introducir mis notas a mano» (abierto mientras no haya notas guardadas): campo «Nota media de Bachillerato», `st.data_editor` con las columnas **Asignatura, Nota, Fase, Ponderación, Segunda lengua** (texto, número 0-10, desplegables, casilla; filas dinámicas, 8 vacías de partida) y un texto de ayuda corto. La barra lateral solo deja una línea que remite a él.
- **Por qué:** la barra lateral es estrecha y las 10 filas de cuatro controles sin etiqueta no se leían (visto en la prueba manual). La tabla tiene cabeceras y no repite controles.
- **Estructura:** la conversión tabla → diccionario de la calculadora está en `app/tabla_notas.py` (sin Streamlit, porque `app/interfaz.py` ejecuta `main()` al importarse y no se puede importar en un test). El formato del diccionario no cambia.
- **Comprobado (AppTest, tests con `pytest`):** el formulario ya no está en la barra lateral, la tabla tiene las cinco cabeceras y admite filas nuevas, y con la tabla rellenada (estado del editor fijado desde el test) «calcula mi nota de admisión» da 11,524, el mismo ejemplo de doc16. AppTest no «teclea» en el editor: se fija su estado interno, así que la edición con el ratón queda para la prueba manual.
- **Efecto lateral:** `st.data_editor` cuenta como `dataframe` en AppTest, por lo que los tests de la traza usan ahora el último (`at.dataframe[-1]`). Se cambian además los `use_container_width` por `width='stretch'` (avisos de obsolescencia).
- **Descartada:** mantenerlo en la barra lateral ensanchándola (no se puede fijar su ancho desde Streamlit sin CSS) y los controles sueltos por fila.

## 2026-11-26 · Sesión 5 · MEJORA 3: qué hacer después de crear la hoja de notas
- **Decisión:** tras «Crear mi hoja de notas» (y también si ya existía), además del enlace la interfaz dice: «Ábrela con la cuenta de Google conectada, rellénala y luego pídeme «calcula mi nota de admisión»» (constante `INSTRUCCIONES_HOJA` en `app/interfaz.py`).
- **Por qué:** en la prueba manual solo salía el enlace y no quedaba claro el paso siguiente. **Comprobado con AppTest** (texto y enlace presentes); no cambia ninguna llamada a Google.

## 2026-11-26 · Sesión 6 · Prueba manual con Ollama y Google reales (tras los arreglos de la sesión 5)
Prueba hecha a mano por el equipo el 2026-11-26 (**observada**, una vez cada caso; sin cifras de tiempo ni de tokens).
- **OK · FALLO 1 corregido:** «plazas de Medicina en la UCM» va ahora a normativa y responde «no consta».
- **OK · calculadora:** nota de admisión **10,400** desde la hoja de Google y **11,000** desde la tabla manual tras cambiar Química a 9; ambas comprobadas a mano.
- **OK con huecos · correo:** el borrador se crea y el envío con botón funciona, pero el texto trae marcadores sin rellenar («[Nombre del orientador]», «[Tu nombre]»).
- **FALLO · plan de estudio con el calendario real: 0 eventos.** Traza de la sesión, pasos 12-19: el modelo propuso dos veces sesiones que empezaban en el pasado, el verificador las rechazó y el agente se rindió (se agotaron las vueltas).
- Qué se hace con cada punto: A (plan), B (correo), C, D, E (mejoras de la hoja, la tabla y la calculadora) y F (arranque sin Ollama), en las entradas siguientes, una por arreglo.

## 2026-11-26 · Sesión 6 · A. Plan de estudio: el modelo no escribe fechas
- **Decisión:** `huecos_libres` devuelve solo huecos que empiezan **después de ahora** (el siguiente cuarto de hora estrictamente posterior) y **numerados**: `id`, `dia` («miércoles 2 dic»), `inicio_hora`, `fin_hora`, `minutos` (más las fechas ISO, que solo usa Python). El modelo recibe «1: miércoles 2 dic, 16:00-20:00 (240 min)» y llama a una herramienta nueva, `planificar_sesiones(sesiones=[{hueco, asignatura, minutos}])`, con minutos 60, 90 o 120. `app/agentes/plan.py` calcula las fechas (varias sesiones en un mismo hueco, una detrás de otra desde el principio del hueco), valida (hueco existente, duración, asignatura de la hoja, que quepa, máximo 6, nada de campos de fecha) y el agente llama él mismo a `crear_eventos_estudio`, que sigue pasando por el verificador de siempre. El modelo ya no recibe `crear_eventos_estudio` (si lo llama, `permisos` lo rechaza).
- **Por qué:** en la prueba manual el modelo escribió dos veces fechas en el pasado y el agente se rindió con 0 eventos. Un modelo de 4B elige bien un número y mal una fecha ISO.
- **Descartada:** subir `max_vueltas` o endurecer el mensaje de error (seguiría pidiéndole al modelo que escriba fechas).
- **Medido** (`eval/escenarios_acciones.py a b c`, modelo real, `qwen3:4b-instruct`, Google simulado, una ejecución por escenario; el «antes» sobre una copia limpia del código del commit anterior; salidas en `eval/salidas/escenarios_plan_*_sesion6.*`):

| Escenario | Antes | Después (1.ª tanda) | Después (+ «crea TODAS las sugeridas») |
|---|---|---|---|
| a · Física 5,0 | 5 ev., 3 vueltas, 154,9 s, 0 rechazos del verificador* | 4 ev. (Física 2, Quím. 1, Hist. 1), 2 vueltas, 65,3 s | 4 ev. (igual), 2 vueltas, 403,4 s (ver nota) |
| b · Historia 4,5 | 5 ev., 3 vueltas, 144,8 s | 3 ev. (Hist. 2, Quím. 1), 2 vueltas, 38,0 s | 4 ev. (Hist. 3, Quím. 1), 2 vueltas, 37,5 s |
| c · calendario lleno | 0 ev., 2 vueltas, 22,9 s | 0 ev., 2 vueltas, 22,6 s | — (no se repitió) |

  *Los escenarios simulados usan fechas futuras fijas, así que no reproducen el fallo de las fechas pasadas; por eso el «antes» crea eventos. Lo que cambia aquí es el coste y el reparto.
- **Lo que mejora (medido):** una vuelta menos (3 → 2), 0 rechazos del verificador, tokens de salida 389+327 → 123 en a, y tiempos de 145-155 s a 38-65 s.
- **Lo que empeora (medido):** se crean **menos sesiones que las sugeridas** (4 de 6 en a y b; antes 5). El modelo quita sesiones aunque cabrían. Se añadió «Crea TODAS las sugeridas» al prompt: b pasó de 3 a 4, a no cambió. No se siguió iterando para no ajustar el prompt a dos casos. **Nota:** los 403,4 s de a en la segunda tanda tienen los mismos tokens que la primera (65,3 s); no se ha investigado la causa (ya hay variaciones de tiempo entre tandas, ver la sesión 3).
- **Prueba real** (`eval/prueba_plan_real.py`; modelo real, hoja de notas y calendario REALES de la cuenta demo, `eval/salidas/prueba_plan_real.md`): 2 vueltas, **6 eventos creados** en «Nota en Claro · Estudio», 0 rechazos, 51,3 s (839 + 1456 tokens de entrada, 66 + 177 de salida). Una sola ejecución. Los eventos se quedan en ese calendario (la app no borra).
- **Contra:** las sesiones caen siempre al principio del hueco (el modelo no puede pedir «a las 17:30»). Tests: `tests/test_plan.py` (cálculo y validación), `tests/test_acciones.py` y `tests/test_mcp_calendar.py` (huecos numerados y siempre posteriores a ahora).

## 2026-11-26 · Sesión 6 · B. Correo al orientador: nombres reales, sin marcadores y texto editable
- **Decisión:** (1) `.env` y `.env.example` ganan `NOMBRE_ESTUDIANTE` y `NOMBRE_ORIENTADOR`; `servicios.crear_orquestador` se los pasa al `AgenteAcciones`, que añade al prompt del correo el saludo («Hola, {orientador}.»), la firma y la orden de no usar corchetes. Si están vacíos, el prompt dice «Hola,» y que no firme con ningún nombre (la barra lateral avisa de que faltan). (2) `verificador.marcadores()` detecta `[...]`; `crear_borrador` rechaza asunto o cuerpo con marcadores y el modelo recibe el motivo para corregirlo. (3) En la interfaz el borrador sale en una caja editable (`st.text_area`) y al pulsar «Enviar» se manda **el texto de la caja**: `enviar_correo_confirmado(..., cuerpo=)` → el servidor Gmail actualiza el borrador (`drafts.update`, mismo asunto, destinatario siempre el de `.env`) y luego lo envía. Un texto vacío o con corchetes no se envía (lo comprueban la interfaz, el verificador y el servidor).
- **Por qué:** en la prueba manual el borrador salió con «[Nombre del orientador]» y «[Tu nombre]». Sin `drafts.update` el envío mandaría el texto original y no el editado; `gmail.compose` ya cubre `drafts.update` (no hace falta ningún scope más).
- **Descartada:** rellenar los corchetes con una sustitución de texto después (oculta que el modelo no sabe los nombres) y crear un borrador nuevo con el texto editado (dejaría el borrador viejo en Gmail).
- **Medido** (`eval/escenarios_acciones.py e`, modelo real, Google simulado, una ejecución, nombres de prueba «Luis Pérez» / «Marta Gil»): con solo el saludo y la firma en el prompt, el modelo **escribió el correo en su respuesta y no llamó a `crear_borrador`** (0 borradores). Se añadió «llama SIEMPRE a crear_borrador; no escribas el correo en tu respuesta»: 2 vueltas, `crear_borrador` llamado una vez al orientador, cuerpo «Hola, Marta Gil. … Un saludo, Luis Pérez», sin corchetes, sin `enviar_borrador`, 0 rechazos. Los 735,5 s de esa ejecución están muy por encima de los 15-30 s de las tandas anteriores del mismo escenario (mismo número de tokens que cabría esperar); causa no investigada.
- **Límite:** una sola ejecución; con los nombres vacíos el modelo no se ha probado en real (solo en tests). Los corchetes que el estudiante escriba a propósito en la caja también se bloquean.

## 2026-11-26 · Sesión 6 · C. La calculadora dice con qué notas ha calculado
- **Decisión:** la respuesta de `nota_admision` empieza con «He calculado tu nota con **tu hoja de Google «Mis notas»**.» o «…con **las notas introducidas a mano**.» (`ORIGEN_NOTAS` en `app/agentes/coordinador.py`; el origen ya se conocía: si hay tabla manual guardada se usa, si no se lee la hoja).
- **Por qué:** en la prueba manual hubo dos cifras distintas (10,400 con la hoja y 11,000 con la tabla) y la respuesta no decía de cuál venía. Python puro, sin modelo.
- **Comprobado:** tests de coordinador (los dos orígenes) y de interfaz (AppTest). Una regla del código que conviene conocer: **la tabla manual guardada tiene prioridad sobre la hoja**; «Olvidar mis notas» devuelve la lectura de la hoja.
- **Descartada:** preguntar al estudiante de cuál usar (una pregunta más en cada cálculo).

## 2026-11-26 · Sesión 6 · D. Hoja «Mis notas»: configuración regional española, casillas resaltadas y «Segunda lengua» explicada
- **Decisión:** (1) `spreadsheets.create` lleva `locale: es_ES` y la zona horaria de `.env`: los decimales se escriben y se muestran con coma (8,5). (2) En la pestaña «Datos» las casillas B1 y B2 van en amarillo y la columna C dice «← escribe aquí». (3) «Instrucciones» gana el punto 5 sobre «Segunda lengua»: si te examinas de dos idiomas extranjeros en la fase de admisión solo pondera uno, el que dé mejor nota de admisión (doc06, apartado 8, comprobado en `data/texto/doc06.txt`); la calculadora ya lo aplica (`nota_admision.py`: como mucho una materia marcada «sí» entre las dos ponderadas).
- **Fallo encontrado al probar con Google real (medido, `eval/prueba_hoja_notas.py`, `eval/salidas/prueba_hoja_notas.md`):** con `es_ES`, la API rechazó las validaciones de la ponderación con «Invalid ConditionValue.userEnteredValue: 0.2 for ConditionType: NUMBER_BETWEEN»: las condiciones se interpretan como si se escribieran en una celda de esa configuración regional. Se pasan ahora con coma (`'0,2'`; `_en_locale`). Tras el arreglo los 7 pasos salen OK: locale `es_ES`, casillas amarillas y avisos, validaciones guardadas, y «8,5», «0,2» y «8,75» escritos como el estudiante (`USER_ENTERED`) se leen como números 8.5, 0.2 y 8.75 con `leer_notas`, sin avisos. La prueba crea una hoja aparte y la manda a la papelera al terminar (no toca la hoja guardada de la app).
- **Límite importante:** **la hoja que ya tienes en Drive no cambia** (`crear_plantilla_notas` devuelve la existente). Para estrenar la nueva hay que mandar la actual a la papelera de Drive y pulsar «Crear mi hoja de notas» (copia antes las notas que quieras conservar). No se actualiza la existente automáticamente para no tocar datos del estudiante.
- **Descartada:** cambiar la configuración regional de la hoja ya creada con `updateSpreadsheetProperties` (modifica un archivo con datos del estudiante sin que lo pida).

## 2026-11-26 · Sesión 6 · E. Tabla manual: la columna «Ponderación» se ve entera
- **Decisión:** anchos fijos en píxeles para las cinco columnas del editor (`ANCHOS_TABLA` en `app/tabla_notas.py`: Asignatura 160, Nota 70, Fase 100, Ponderación 125, Segunda lengua 135; suman 590). Con el ancho automático la cabecera «Ponderación» salía cortada.
- **Medido a ojo en el navegador (captura, ventana de 1100 px con la barra lateral abierta):** con una primera propuesta (190/80/110/130/140, suma 650) «Ponderación» ya se leía entera, pero «Segunda lengua» salía cortada («Segunda le»); con la suma de 590 se leen las cinco cabeceras completas. En ventanas más estrechas la tabla tendrá desplazamiento horizontal (no se probó).
- **Test (AppTest):** «Ponderación» ≥ 120 px, las cinco columnas con su ancho y suma ≤ 620 (`tests/test_interfaz.py`).
- **Descartada:** `layout='wide'` para toda la página (ensancha también el chat sin necesidad).

## 2026-11-26 · Sesión 6 · F. Arranque con Ollama apagado
- **Prueba (medida):** `python -m app.app` con `OLLAMA_HOST=http://127.0.0.1:11999` (puerto sin Ollama; **no se apagó el Ollama real** del portátil, pero el cliente falla igual con `ConnectionError`). Salida inmediata, código 1, sin traza. El mensaje anterior mezclaba «instálalo» y «ábrelo», y en una consola con otra codificación las tildes salían rotas (solo `stdout` se forzaba a UTF-8, y el mensaje va por `stderr`).
- **Cambios:** el mensaje ahora dice qué pasa («Ollama no está funcionando (no responde en <servidor>)») y 3 pasos en orden (abrirlo desde el menú Inicio o `ollama serve`; instalarlo si falta; comprobar con `ollama list` y repetir), con el tipo de error al final como detalle técnico. `stderr` también se fuerza a UTF-8. El caso «modelo sin descargar» ya decía el comando (`ollama pull qwen3:4b-instruct`) y queda cubierto por un test.
- **Tests:** `tests/test_arranque.py` (cuatro: Ollama apagado, servidor configurado, modelo ausente y un arranque real por subproceso que comprueba código 1, texto legible y sin traza).

## 2026-11-26 · Sesión 6 · Cambio de diseño: los datos del orientador son del estudiante, no configuración
- **Decisión:** nombre del estudiante, nombre del orientador y **correo del orientador** salen, campo a campo y en este orden, de (1) los campos «Tus datos de contacto» de la app (para quien no usa Google, junto a la tabla de notas a mano), (2) la pestaña «Datos» de «Mis notas» (filas 3-5, casillas amarillas con «← escribe aquí»; `leer_notas` las devuelve y valida el correo), (3) el `.env`, que queda solo como valor por defecto de la demo. Lógica en `app/contacto.py` (`Contacto.con_respaldo`); el orquestador junta app + hoja (la hoja la lee Python, no el modelo) y el agente de acciones añade el `.env`. Sustituye a la parte «nombres y correo en `.env`» de la entrada B.
- **Barandilla (el destinatario lo escribe siempre el estudiante):** (a) `destinatario` (en `crear_borrador` y `enviar_borrador`) y `remitente` (en `leer_correos_orientador`) son argumentos que **añade el programa**: el puente los oculta del esquema que ve el modelo y, si el modelo los propone, el verificador los rechaza. (b) Dos comprobaciones: la del modelo y, tras añadir el correo, una segunda con `interno=True` que exige que sea **exactamente** el correo del estudiante (sin mayúsculas ni espacios; una dirección sola, sin comas, espacios, saltos de línea ni corchetes: `correo_valido`). (c) **Si falta el correo (o no es válido), el agente no llama ni al modelo ni a Gmail**: devuelve «Falta el correo de tu orientador… escríbelo en la pestaña «Datos»… o en «Tus datos de contacto»». (d) El servidor de Gmail ya no lee el `.env`: recibe el correo y se niega si no es válido; `enviar_borrador` exige que el borrador de Gmail vaya únicamente a la dirección indicada, y esa llega desde el botón de la interfaz, con el destinatario del borrador. (e) El correo no se guarda en la traza.
- **Comprobado:** tests (219 en total; nuevos en verificador, servidor Gmail, puente, agente, orquestador, drive e interfaz). **Google real** (`eval/prueba_hoja_notas.py`: hoja de prueba con las cinco casillas amarillas y los tres datos escritos y leídos; y una prueba suelta de Gmail): borrador creado solo con el correo recibido, correo inválido rechazado, lectura filtrada por remitente, y envío rechazado cuando el destinatario indicado no coincide con el del borrador. **Modelo real** (escenario e, `qwen3:4b-instruct`): 2 vueltas, un borrador al correo del agente, saludo y firma con los nombres, sin corchetes, 0 rechazos, 24,8 s (una ejecución). La prueba de Gmail dejó 3 borradores en la cuenta demo (no se envió ninguno).
- **Límites:** (1) la hoja que ya tengas no tiene las filas nuevas: en ella no se pueden rellenar los datos (usa los campos de la app o crea una hoja nueva). (2) El campo de la app solo vale para la sesión del navegador. (3) Si el estudiante cambia el correo después de crear un borrador, el botón «Enviar» sigue mandando a la dirección con la que se creó (la que muestra la tarjeta). (4) ~~`.env.example` mantiene valores de demo (`orientador@ejemplo.com`): quien no rellene nada creará borradores a esa dirección~~ **(corregido el 2026-11-28, fase 1B punto 1.5: `.env.example` ya viene con los tres valores vacíos, y sin correo o sin los dos nombres no se crea el borrador)**.
- **Descartada:** dejar el correo en `.env` como configuración (valía para una persona, no para cada estudiante) y que el modelo lo extrajera de la petición o de los correos leídos (una inyección podría cambiar el destinatario).

## 2026-11-28 · Sesión 7 · Fase 1A (punto 1.1): el plan nuevo sustituye al anterior
- **Decisión:** el agente de acciones ya no crea eventos: **propone** (`ResultadoAcciones.plan_propuesto`, `huecos`, `dias`) y el verificador aprueba. Escribir lo hace Python con una única herramienta nueva del servidor, `aplicar_plan_estudio(eventos, confirmado=False)`, con permiso `CONFIRMAR` (como `enviar_borrador`): el modelo nunca la recibe, `puente.llamar` la rechaza y solo se llega por `PuenteMCP.aplicar_plan`, que vuelve a verificar con la hora actual. La orquesta `app/agentes/plan_calendario.py`: calendario vacío → se crea sin preguntar (orquestador); con sesiones previas → `plan_pendiente` y tarjeta en la interfaz («Sustituir mi plan» / «Cancelar») con la pregunta exacta `PREGUNTA_SUSTITUIR`, que avisa de que se borran también las editadas a mano.
- **Servidor (`mcp_calendar.aplicar_plan_estudio`):** el id del calendario sale solo del estado guardado (`asegurar_calendario`), nunca de un argumento (un `calendarId` extra se ignora; probado), y si fuera `primary` se niega. Lista los **ids** de todos los eventos del calendario de la app (pasados y editados incluidos; hasta 20 páginas de 2500; si hubiera más, no cambia nada). Si hay eventos y `confirmado` no es `True`, devuelve `{'aplicado': False, 'existentes': N}` sin tocar nada. Si no, **crea lo nuevo y después borra lo antiguo** por id con `sendUpdates='none'` (404/410 cuentan como borrado; otro fallo suma a `no_borrados`, y el mensaje al estudiante lo dice). Si falla una creación, quita lo nuevo ya creado y no borra nada antiguo («tu plan anterior sigue igual»).
- **`huecos_libres` solo mira `primary`:** las sesiones del plan viejo no cuentan como ocupado (una sesión nueva puede caer donde estaba una vieja, que se borrará). Ya no llama a `asegurar_calendario`: el calendario se crea, si falta, al aplicar el plan.
- **Traza:** paso `aplicar_plan_estudio` con `permiso='confirmar'`, `existentes`, `borrados`, `no_borrados`, `creados` (número), `calendario` («Nota en Claro · Estudio»), `calendario_id` y `confirmado_por_usuario`; nunca títulos ni fechas (probado). El id no es contenido del estudiante y demuestra que nunca se borró en `primary`.
- **Permisos de Google (documentación oficial leída el 2026-11-28):** `events.list` y `events.delete` aceptan `calendar.app.created`, que ya tenemos: **`SCOPES` no cambia y no hay que reautorizar**. Pendiente de confirmar con Google real en la prueba manual de la fase 1A (si diera 403, se reautoriza y se anota aquí).
- **Descartadas:** borrar y recrear el calendario entero (`calendars.delete` + `insert`: cambia el id, pierde colores y avisos, y si falla la creación se queda sin calendario); una herramienta genérica `borrar_eventos` (más superficie); borrar desde la interfaz llamando a Google directamente (el proceso de Streamlit cargaría el token de Calendar); borrar y luego crear (si falla la creación se queda sin plan); que el agente pregunte con otra vuelta del modelo; consultar ambos calendarios en freebusy y restar los eventos de la app.
- **Tests (medido, `.\.venv\Scripts\python.exe -m pytest -q`):** 251 en verde (219 antes + 32 nuevos); 6 adaptados, como preveía el plan.

## 2026-11-28 · Sesión 7 · 1A-fix: el plan se aplica una sola vez y la traza enseña los campos nuevos
- **Fallo (visto en la prueba manual con Google real):** pulsar «Sustituir mi plan» dos veces mientras tardaba (23 s) dejó DOS pasos `interfaz · aplicar_plan_estudio · confirmar` en la traza: la misma propuesta se aplicó dos veces. **Causa:** el botón llamaba a `aplicar` y solo **después** vaciaba `ss.plan_pendiente`; Streamlit relanza el script en cada pulsación, y el segundo lanzamiento, mientras el primero seguía esperando a Google, aún veía la propuesta y su botón.
- **Decisión:** `plan_calendario.aplicar_pendiente(estado, ...)` **saca la propuesta de `ss.plan_pendiente` antes de llamar al puente** y no hace nada si ya no hay propuesta; `cancelar_pendiente` hace lo mismo. La interfaz muestra «Aplicando tu plan…» (`st.spinner`) mientras trabaja. El mensaje al estudiante se guarda dentro del bloque, antes del `st.rerun()`.
- **Traza visible:** nueva columna `detalle` (`traza.detalle_paso`) con `existentes`, `borrados`, `no_borrados`, `creados`, `calendario`, `calendario_id`, `confirmado_por_usuario` y `cancelado`, solo los que tiene el paso; nunca títulos ni fechas. Las celdas vacías van como texto vacío (`traza.fila_tabla`), no «None».
- **Descartada:** deshabilitar el botón con `disabled=` (Streamlit no lo aplica hasta el siguiente relanzamiento, así que no evita la doble pulsación).
- **Tests (medido, `.\.venv\Scripts\python.exe -m pytest -q`):** 258 en verde (251 antes + 7 nuevos: dos pulsaciones → una sola llamada, la propuesta sale antes de llamar, cancelar dos veces, sin propuesta no hace nada, traza con detalle y sin «None», cancelado en el detalle, `fila_tabla`). Ninguno adaptado. Limitación: `AppTest` no puede simular dos clics simultáneos; la doble pulsación se prueba sobre la función que la protege.

## 2026-11-28 · Sesión 7 · Fase 1B (punto 1.2): una sesión por asignatura al día y franja de estudio
- **Decisión:** (1) **franja de estudio** `plan.FRANJA_POR_DEFECTO = {'laborable': (16, 21), 'fin_de_semana': (10, 20)}`, sin pausas, solo en la sesión del navegador (`ss.franja`, dos `st.slider` de rango en «Tu horario de estudio»; si un rango dura menos de 1 h se avisa y se usa el de por defecto). (2) La franja la **inyecta Python** en `huecos_libres` (`hora_inicio`, `hora_fin`, `hora_inicio_finde`, `hora_fin_finde`: el puente las oculta al modelo y el verificador las rechaza si las propone él; con `interno=True` se validan: enteros 6-23, inicio < fin) y el **verificador la vuelve a comprobar** en cada evento (`crear_eventos_estudio` y `aplicar_plan_estudio`), con mensajes que vuelven al modelo. (3) **Como máximo una sesión por asignatura y día**, comprobada **siempre** en el verificador (asignatura = título sin «Estudio: », normalizada como `plan._norm`); el horario solo se comprueba si hay franja (compatibilidad con tests y `eval/`). (4) El servidor: `calcular_huecos(..., inicio_finde, fin_finde)` (sin ellos, la misma ventana que entre semana) y `huecos_libres` con cuatro horas opcionales (sin ellas, 8-22 como antes). (5) El coordinador pasa `franja=` al agente solo para `plan_estudio` y solo si no es `None`; también va en `plan_pendiente`, así que «Sustituir mi plan» la vuelve a comprobar.
- **Prompt:** `SISTEMA['plan_estudio']` gana «Como máximo una sesión de cada asignatura al día.» (registrado en `docs/prompts.md`).
- **Medido (modelo real `qwen3:4b-instruct` en Ollama, CPU, Google simulado, `eval/escenarios_acciones.py a b c`, seed 42, temperature 0, una ejecución por variante; tokens y vueltas son deterministas, los segundos no: se midieron con otros procesos en marcha, p. ej. el escenario a del código anterior dio 36 s y 61 s en dos ejecuciones):**

  | Variante | Escenario a (Física 5,0) | Escenario b (Historia 4,5) | Escenario c (calendario lleno) |
  |---|---|---|---|
  | **Antes** (sin regla ni frase) | 2 vueltas, 4 sesiones, **1 repetida el mismo día** (Física el 2 dic a las 16:00 y a las 18:00), 0 rechazos | 2 vueltas, 4 sesiones, **1 repetida** (Historia el 2 dic, dos veces), 0 rechazos | 2 vueltas, 0 sesiones, bien |
  | **Solo la regla en el verificador** (prompt sin cambiar) | 3 vueltas, 4 sesiones, 0 repetidas, 1 rechazo | 3 vueltas, 3 sesiones, 0 repetidas, 1 rechazo | 2 vueltas, 0 sesiones |
  | **Regla + frase en el prompt** (lo implementado) | 3 vueltas, 4 sesiones, 0 repetidas, 1 rechazo; 849 tokens de entrada en la 1.ª vuelta (+11) | 4 vueltas (el máximo), 2 sesiones, 0 repetidas, 2 rechazos | 2 vueltas, 0 sesiones |

  **Lectura:** lo que elimina las repeticiones es la **regla del verificador** (de 1 repetida a 0 en a y b). La **frase del prompt, sola, no ayudó** en esta medida: en a igual, en b un rechazo más y una sesión menos (2 en lugar de 3). Con una sola ejecución por variante y un modelo de 4B no se puede decir que sea ruido o efecto real; se deja la frase porque lo pedía el plan, y queda la medida por si el equipo prefiere quitarla. Efecto secundario de la regla: cuesta 1-2 vueltas más (+1 o +2 llamadas al modelo, unos 25-35 s más en CPU) y el reparto «sesiones_sugeridas» (p. ej. 3 de Historia) puede quedarse en menos sesiones, porque la regla exige días distintos.
- **Incidencia durante la medida:** al reformular la primera línea de la descripción de `huecos_libres` («de 8:00 a 22:00» → «por defecto de 8:00 a 22:00»), el modelo pasó a escribir «08:00» en `desde` en los tres escenarios (rechazo del verificador en cada uno; medido). Se restauró la línea original: la primera línea de la docstring es lo que ve el modelo y **no se debe tocar** sin volver a medir.
- **Límites:** (1) los escenarios de `eval/` no pasan franja y su `huecos_libres` simulado no la aplica: miden el efecto de la regla y la frase, no el de la franja (que es determinista y está probada con tests). (2) El estudiante puede pedir una franja muy corta (1 h): el plan tendrá pocas sesiones o ninguna. (3) La franja no se guarda: al recargar la página vuelve a 16-21 / 10-20.
- **Descartada:** solo comprobar la franja en el verificador (más vueltas del modelo: tendría que adivinar la franja por los rechazos); guardar la franja en `estado/`; una sola franja para toda la semana.
- **Tests (medido, `.\.venv\Scripts\python.exe -m pytest -q`):** 288 en verde (258 antes de este punto + 30 nuevos); ninguno adaptado en este punto (el cambio compatible `franja=None` evita tocar los existentes; solo el falso `AccionesPlan` de `test_interfaz.py` y de `test_coordinador.py` acepta ahora `franja`).

## 2026-11-28 · Sesión 7 · Fase 1B (punto 1.3): selector visible de la fuente de notas
- **Decisión:** barra lateral, `st.radio('¿Con qué notas calculo?', ['Hoja de Google', 'Simulación a mano'], key='fuente_notas', horizontal=True)`. Por defecto «Hoja de Google» si Google está listo y, si no, «Simulación a mano». Debajo, la línea «El plan de estudio y el informe usan siempre tu hoja de Google, porque actúan sobre tus datos reales. La simulación a mano sirve para probar escenarios.» La interfaz la pasa al orquestador como `fuente_notas='hoja' | 'formulario'`.
- **Coordinador (`_nota(notas_manuales, fuente=None)`):** `'hoja'` lee «Mis notas» aunque haya notas a mano guardadas; `'formulario'` sin notas guardadas devuelve «Has elegido «Simulación a mano», pero aún no has guardado notas: rellena la tabla y pulsa «Usar estas notas».» (sin llamar a Google); `None` conserva el comportamiento anterior (notas a mano si las hay y, si no, la hoja), así que los llamadores y tests antiguos no cambian. `ORIGEN_NOTAS` no cambia. El plan y el informe no reciben la fuente: siguen leyendo siempre la hoja.
- **Por qué:** hasta ahora la calculadora usaba las notas a mano en cuanto se guardaban, sin avisar, y el estudiante no veía de dónde salía la cifra; ahora la elección es visible y la respuesta ya dice con qué notas se calculó (frase de `ORIGEN_NOTAS`).
- **Descartada:** que el plan también use las notas simuladas (actúa sobre datos reales de Google); inferir la fuente por si hay notas guardadas (era el comportamiento oculto que se quiere evitar).
- **Tests (medido):** 297 en verde (288 + 9 nuevos: 4 del coordinador —hoja ignora lo guardado, formulario usa lo guardado, formulario sin notas avisa sin leer la hoja, sin fuente como antes— y 5 de la interfaz —selector visible con su línea y por defecto la hoja, sin Google empieza en simulación, la fuente elegida llega al orquestador, con notas guardadas y fuente hoja se lee la hoja, simulación sin notas lo dice de punta a punta). Ninguno adaptado.

## 2026-11-28 · Sesión 7 · Fase 1B (punto 1.4): tabla a mano y media con coma, sin «None»
- **Medido en el navegador (vista previa, Streamlit 1.67.0, tabla vacía del código anterior, captura de pantalla):** mostraban **«None» cuatro de las cinco columnas: Asignatura, Nota, Fase y Ponderación** en las 8 filas vacías; «Segunda lengua» (casilla) no. Para mirarlo se usó una página de prueba con el mismo `st.data_editor` y la misma `tabla_vacia()` (fuera del proyecto, sin Google ni Ollama).
- **Decisión:** `tabla_vacia()` usa `''` en las columnas de texto y «Nota» pasa a **texto** (`TextColumn(validate=PATRON_NOTA)`, ayuda «Con coma: 8,5»); `PATRON_NOTA` acepta coma o punto (0-10, hasta tres decimales, o vacío). `con_coma()` normaliza «8.5» → «8,5»; `nota_a_float()` convierte (acepta coma, punto o un float) y rechaza lo que no sea 0-10; `tabla_a_notas` la usa y lanza `ValueError` con el nombre de la asignatura (la interfaz lo muestra y no guarda). La media de Bachillerato pasa de `number_input` a `text_input` (clave `media_notas`), validada de 0 a 10; se pasa a la calculadora tal cual con coma (ya la entiende).
- **Mostrar siempre la coma:** al pulsar «Usar estas notas» se guarda en `ss.tabla_notas` la tabla normalizada (`normalizar_tabla`), `ss.media_normalizada`, se marca `ss.normalizar` y `st.rerun()`; al principio de `formulario_notas`, antes de crear los widgets, se borra `ss['editor_notas']`, se pone `ss['media_notas']` con coma y `ss.tabla_notas` pasa a ser la **tabla base** del editor (las ediciones posteriores son diferencias sobre esa base, por eso la base debe ser siempre la misma entre ejecuciones). El aviso «Notas guardadas…» se pinta tras el `rerun` (`ss.aviso_notas`).
- **Medido tras el cambio (mismo método):** **«Asignatura» y «Nota» ya salen en blanco; «Fase» y «Ponderación» siguen mostrando «None»**. Causa comprobada con tres variantes en la página de prueba: son columnas desplegables (`SelectboxColumn`) y el editor pinta «None» en cualquier celda sin opción elegida; con `''` como valor y como opción (con y sin `format_func`) sigue saliendo «None», y solo desaparece si el valor vacío es una opción con texto visible (se probó «—»). El plan daba por hecho que `''` bastaba: **no basta para estas dos columnas**.
- **Estado: PENDIENTE DE DECISIÓN DEL EQUIPO** (el encargo era parar y explicar antes de improvisar): las dos columnas desplegables siguen mostrando «None» en las celdas vacías. Opciones: (a) usar «—» como primera opción y valor por defecto de «Fase» y «Ponderación» (se ve un guion en vez de «None»; `tabla_a_notas` lo trataría como vacío); (b) pasar esas dos columnas a texto libre validado (se pierde el desplegable); (c) dejarlo. No se ha implementado ninguna.
- **No comprobado en el navegador:** escribir una nota con punto y ver que pasa a coma (el editor es un lienzo y no admite entrada automática); está cubierto con `AppTest` (la tabla guardada y la media salen con coma) y queda para la prueba manual.
- **Descartada:** `NumberColumn(format='localized')` (depende del idioma del navegador; ya descartada en el plan).
- **Tests (medido):** 328 en verde (297 + 31 nuevos: 25 en `tests/test_tabla_notas.py` —patrón, coma, tabla vacía sin None, conversión, normalización— y 6 en `tests/test_interfaz.py` —sin None, «8.5» → 8.5 y se ve «8,5», media «8.5» → «8,5» y el cálculo da 11,524, nota fuera de rango, media inválida, ediciones tras guardar—); 3 adaptados, como preveía el plan (`test_formulario_de_notas_esta_en_el_area_principal_y_con_cabeceras`, `test_nota_con_notas_a_mano_sin_google`, `test_los_campos_de_contacto_estan_junto_a_la_tabla_de_notas`, este último con `>=` en lugar de igualdad de conjunto).

## 2026-11-28 · Sesión 7 · Fase 1B (punto 1.5): `.env.example` vacío y nombres obligatorios para el borrador
- **Decisión:** `.env.example` trae **vacíos** `ORIENTADOR_EMAIL`, `NOMBRE_ESTUDIANTE` y `NOMBRE_ORIENTADOR` (antes: un correo y unos nombres de ejemplo que acababan usándose de verdad). Nuevo `contacto.MENSAJE_FALTAN_NOMBRES`. En `AgenteAcciones.ejecutar`, para `correo_orientador`, **después** de comprobar el correo (que sigue yendo primero) y con el contacto ya combinado (app → hoja → `.env`): si falta el nombre del estudiante o el del orientador, devuelve `MENSAJE_FALTAN_NOMBRES` **sin llamar al modelo ni a Gmail**. Las ramas de `instrucciones_nombres` sin nombre dejan de existir (el prompt siempre lleva «Hola, <orientador>.» y la firma del estudiante). Se actualizó el límite (4) de la entrada «Cambio de diseño: los datos del orientador…».
- **Por qué:** nunca se firma con un nombre inventado ni se escribe a una dirección de ejemplo; el estudiante tiene que poner sus datos, que es el diseño de la sesión 6.
- **Descartada:** mantener el saludo y la firma genéricos cuando faltan nombres (comportamiento anterior).
- **Efecto para quien use el `.env` antiguo:** si su `.env` conserva los valores de ejemplo, se siguen usando como valor por defecto; hay que vaciarlos o sustituirlos (el `.env` real no está en git y no se ha tocado).
- **Tests (medido):** 335 en verde (328 + 7 nuevos: 5 en `test_acciones.py` —mensaje exacto, falta un solo nombre, el correo se comprueba antes que los nombres, bastan los nombres de los campos de la app sin `.env`, las demás acciones no piden nombres— y 2 en `test_interfaz.py` —`.env.example` con los tres valores vacíos y sin valor por defecto con ellos vacíos); 1 adaptado (`test_sin_nombres_en_env_el_prompt_no_inventa_ninguno` → `test_sin_nombres_no_se_crea_el_borrador_ni_se_llama_al_modelo_ni_a_gmail`) y el ayudante `AgenteAcciones(...)` de `test_acciones.py` pasa nombres por defecto, como preveía el plan.

## 2026-11-28 · Sesión 7 · Fase 1B (punto 1.4, cierre): «—» en Fase y Ponderación
- **Decisión del equipo:** usar «—» como primera opción y valor por defecto de «Fase» y «Ponderación» (`tabla_notas.SIN_ELEGIR`, `OPCIONES_FASE`, `OPCIONES_PONDERACION`). `tabla_a_notas` lo trata como vacío (la calculadora recibe `''` como antes) y `normalizar_tabla` lo conserva al volver a pintar. Sustituye al estado «pendiente de decisión» de la entrada anterior; las dos columnas desplegables ya no muestran «None» (en la página de prueba, «—» sí se pinta; no se repitió la captura con la interfaz completa).
- **Descartadas:** texto libre en esas dos columnas (se pierde el desplegable); dejarlo.
- **Tests (medido):** 336 en verde (+1 nuevo; 2 asserts de `test_tabla_notas.py` ajustados al guion).

## 2026-11-28 · Sesión 7 · Fase 1B (punto 1.2, corrección): se quita la frase del prompt del plan
- **Decisión del equipo:** quitar de `SISTEMA['plan_estudio']` la frase «Como máximo una sesión de cada asignatura al día.». La regla se queda **solo en el verificador** (variante medida «solo la regla en el verificador»); el prompt vuelve a ser el anterior a 1.2.
- **Por qué (medido, `eval/escenarios_acciones.py a b c`, `qwen3:4b-instruct` real, Google simulado, seed 42, temperature 0; UNA sola ejecución por variante, así que no distingue ruido de efecto real):**

  | Variante | a (Física 5,0) | b (Historia 4,5) | c (calendario lleno) |
  |---|---|---|---|
  | Antes (sin regla ni frase) — medido | 2 vueltas, 4 sesiones, 1 repetida el mismo día, 0 rechazos | 2 vueltas, 4 sesiones, 1 repetida, 0 rechazos | 2 vueltas, 0 sesiones |
  | Solo la regla en el verificador — medido | 3 vueltas, 4 sesiones, 0 repetidas, 1 rechazo | 3 vueltas, 3 sesiones, 0 repetidas, 1 rechazo | 2 vueltas, 0 sesiones |
  | Regla + frase en el prompt — medido | 3 vueltas, 4 sesiones, 0 repetidas, 1 rechazo | 4 vueltas, 2 sesiones, 0 repetidas, 2 rechazos | 2 vueltas, 0 sesiones |

  La regla del verificador elimina las repeticiones (1 → 0 en a y b); la frase no mejora nada y en b empeora (un rechazo más, una sesión menos). Con la frase, además, +11 tokens de entrada por llamada (849 frente a 838, medido).
- **Tests (medido):** el test de la frase se adapta (ahora comprueba que NO está); el total no cambia (ver el mensaje del commit y la respuesta de la sesión).

## 2026-11-28 · Sesión 8 · 1B-fix: cada petición del chat se procesa exactamente una vez
- **Problema (prueba manual de la 1B):** al pedir un plan y mover un deslizador mientras el modelo trabajaba, la traza mostró dos ejecuciones intercaladas de la misma petición (cada llamada al modelo dos veces con los mismos tokens).
- **Causa (medida en el navegador con una página de prueba, Google y modelo simulados, Streamlit 1.67):** el modelo se llamaba DENTRO del script. Al tocar otro control Streamlit lanza una recarga **mientras el script viejo sigue bloqueado** en esa llamada (el script solo se interrumpe en la siguiente llamada a `st.*`; en el plan no hay ninguna hasta el final). Dos scripts vivos a la vez sobre la misma sesión: con la recarga se puede volver a entregar el texto de `st.chat_input` (petición duplicada) o el resultado del script viejo se perdía (en nuestra prueba la respuesta y la tarjeta del plan no aparecían).
- **Decisión:** el trabajo corre en un hilo propio (`app/peticiones.py`, clase `Trabajo`), que no depende de ningún script. La petición sale de la cola `ss.pendientes` y se lanza sin llamadas a `st.*` en medio; cada script solo vigila (y dibuja en cada vuelta, así el viejo muere en 0,3 s); el resultado lo aplica a la sesión exactamente un script (`reclamar`), y un texto idéntico al que está trabajando o en cola se descarta (`descartar_repetida`).
- **Descartadas:** solo sacar la petición del estado antes de procesarla (el script viejo sigue bloqueado y su resultado se pierde: comprobado en el navegador); capturar la excepción de recarga y seguir (la salida del `st.spinner` también interrumpe).
- **Traza de «Cancelar»:** «detalle» pasa justo después de «herramienta» y ancho (420 px). La causa de que no se viera: `fila_tabla` ponía «detalle» siempre la última y la tabla sigue el orden de las claves. El mensaje «No he cambiado tu calendario: tu plan anterior sigue igual.» sí sale en la prueba en navegador (medido); la ausencia en la prueba manual coincide con la petición duplicada, que dejaba la tarjeta y el chat en un estado incoherente.
- **Tests (medido):** ver el mensaje del commit.

## 2026-11-28 · Sesión 8 · Fase 2, punto 2.6: panel «Mis notas en gráfico»
- **Decisión:** expander con un gráfico `st.altair_chart` (barras horizontales, eje 0-10 fijo, color por aprobada/suspensa, línea discontinua en el 5, tooltip con la nota con coma). Las filas salen de `app/panel_notas.py` (sin Streamlit). Fuente = el selector 1.3: «Simulación a mano» usa `ss.notas_manuales`; «Hoja de Google» solo lee con el botón «Cargar mis notas de la hoja» (una llamada `leer_notas` de Python, anotada en la traza; nunca en cada recarga).
- **Por qué:** Altair 6.3.0 ya viene con Streamlit (medido con `import`); permite dominio fijo, color y línea de referencia. Sin `st.dataframe` en el panel: el editor sigue siendo el primer `dataframe` y la traza el último (comprobado en un test).
- **Descartadas:** `st.bar_chart` (sin línea ni dominio fijo); leer la hoja en cada recarga (una llamada a Google por cada toque).
- **Color:** azul y naranja con distinto tono y luminosidad (un aprobado y un suspenso no dependen solo del color: la leyenda, la línea del 5 y el tooltip lo dicen).

## 2026-11-28 · Sesión 8 · Fase 2, punto 2.7: «¿Qué nota necesito?»
- **Decisión:** `app/agentes/nota_necesaria.py` (Python puro, sin modelo) busca por bisección, sobre `nota_admision.calcular`, la nota mínima X que hay que sacar en **todos** los exámenes de la PAU (incluidas las dos materias que ponderan) para llegar a la nota de corte; la respuesta lo dice en una frase. Formulario propio en un expander (el estudiante escribe el número, con coma o punto; Python lo lee). La media sale de la fuente del selector; con «Hoja de Google» hay que haber pulsado antes «Cargar mis notas de la hoja» (no se lee Google por cuenta propia).
- **Desviación del plan (medida):** el plan pedía la X mínima en milésimas, pero con el redondeo a tres decimales de la fórmula, un 8,999 (media 8, a = b = 0,2) ya da 12,000, y el ejemplo del plan dice 9,000. La búsqueda sigue en milésimas, pero la X que se muestra se **redondea hacia arriba a centésimas** (8,999 → «9,000»; para 12,5 sale «9,630» y la milésima exacta es 9,624). Hacia arriba, nunca se promete una nota que no llega (la función no decrece con X).
- **Los cinco ejemplos (medido, tests):** media 8, a = b = 0,2, objetivo 12 → 9,000; objetivo 14,5 → imposible (máximo de 14); media 8, a = b = 0, objetivo 10 → imposible, máximo 8,800; media 9, a = b = 0,2, objetivo 6 → 4,000 (basta con el mínimo de la PAU); objetivo 8,5 → 5,000 (por debajo de 5 no ponderan).
- **Descartada:** despejar la fórmula a mano (duplica reglas y falla en los umbrales 4 y 5); que lo calcule el modelo.

## 2026-11-28 · Sesión 8 · Fase 2, punto 2.8: cuenta atrás hasta la PAU
- **Decisión:** `st.date_input` «Fecha de tu primer examen de la PAU» en la barra lateral («Tu PAU»), sin valor inicial y solo para la sesión del navegador. `app/cuenta_atras.py` (sin Streamlit) calcula el estado con «hoy» en la zona de `comun.zona_horaria()`. Fecha futura → `st.metric` «Días para tu primer examen» arriba de la página; hoy → «¡Hoy es tu primer examen!»; pasada → aviso con los días; sin fecha → nada.
- **Por qué:** la fecha la pone el estudiante; no hay que sacarla del corpus ni del modelo. **Descartado:** guardarla en `estado/` (decisión del equipo: dura solo la sesión).

## 2026-11-28 · Sesión 8 · Fase 2, punto 2.9: diseño de la interfaz
- **Decisión:** `.streamlit/config.toml` solo con `[theme]`: base clara, un único color principal azul `#2b6cb0`, fondo `#ffffff`, secundario `#eef2f7`, texto `#1a202c`. Barra lateral por secciones con `st.subheader`/`st.divider` (Google · Tus notas y fuente · Tu horario de estudio · Tu PAU); cabecera con título, frase y la cuenta atrás; área principal: «Mis notas» (tabla + gráfico), «¿Qué nota necesito?», «Tus datos», «Chat», tarjetas pendientes y la traza al final. Sin `st.tabs` (sacaría `st.chat_input` de su sitio fijo abajo). Textos y claves de los tests sin cambios.
- **Contraste (medido, fórmula WCAG 2.x con un script propio):** texto sobre fondo blanco 16,32:1; sobre `#eef2f7` 14,52:1; blanco sobre el azul 5,42:1; azul sobre blanco 5,42:1 y sobre `#eef2f7` 4,82:1; naranja del gráfico (`#c05621`) sobre blanco 4,57:1. Todos ≥ 4,5:1. Falta la validación a ojo del equipo en la prueba manual.
- **Comprobado en el navegador (página de prueba con servicios simulados):** el tema se aplica y el gráfico se ve bien con `height=alt.Step(34)`; con una altura total fija las barras salían aplastadas en una sola fila (corregido).
- **Descartadas:** `st.tabs`; CSS inyectado (frágil entre versiones de Streamlit). `.gitignore` no excluye `.streamlit/` (comprobado).

## 2026-11-29 · Sesión 12 · «¿Qué nota necesito?» con dos decimales
- **Decisión:** la nota necesaria se muestra con **dos decimales**, redondeada hacia arriba (12,5 → «9,63»; antes «9,630»), y la explicación cita el art. 14.1 del RD 534/2024 (`FUENTES['ejercicio']`, comprobada en los tests contra `data/texto/doc07.txt`). La nota de admisión sigue con tres decimales.
- **Por qué (medido, búsqueda de «decimal» en `data/texto`):** el corpus lo confirma en dos documentos: doc07, art. 14.1 («Cada uno de los ejercicios que comprenden la prueba de acceso se calificará de 0 a 10 puntos, con dos cifras decimales») y doc13 (UPM: «Todos los ejercicios se calificarán de 0 a 10 puntos, con dos decimales»). La media de la prueba (art. 14.2), la CAU (art. 15.1) y la nota de admisión llevan tres cifras (doc07).
- **Descartada:** mantener tres decimales (una nota de examen con milésimas no existe: el estudiante no puede sacar un 9,630).
- **Tests:** 9,00; 4,00; 5,00; 9,63 con coma y con punto; el máximo imposible sigue en 8,800.

## 2026-11-29 · Sesión 12 · Conjunto de control del RAG (12 preguntas de estudiante)
- **Decisión:** se mide, **sin ajustar nada del sistema**, con 12 preguntas que escribió el equipo como las haría un estudiante. Van aparte de las 25 originales: `data/eval/preguntas_control.json` (anotación de cada una, con el documento y el artículo), `eval/evaluar_control.py` (reutiliza `eval/evaluar.py`; escribe en `eval/salidas/control/`, sin pisar los resultados originales ni `eval/resultados.md`).
- **Protocolo (el de siempre):** `qwen3:4b-instruct` en limpio (`ollama stop`), `num_thread` 8, 3 llamadas de calentamiento, semilla 42, `temperature 0`, `think` False, `num_predict` 300, recuperación con reordenador (top-20), k = 3. Una sola ejecución.
- **Anotación (leyendo el corpus):** 11 con respuesta y 1 sin respuesta (C10, nota de corte de ADE en la UAM). **Corrección del equipo (2026-11-29):** C12 (asignatura de 2.º suspensa) se reclasifica como «con respuesta (indirecta)», igual que C06: para presentarse hace falta el título de Bachiller (oro: doc07 art. 10.1, «Podrán participar en la prueba de acceso… quienes estén en posesión del título de Bachiller»; también art. 4 y doc08) y con una asignatura de 2.º suspensa no se tiene. La generación de C12 no se repitió: se abstuvo («NO CONSTA») y cuenta como abstención indebida. Solo se recalculó la recuperación de C12 y los totales.

| | Original (25) | Control (12) |
|---|---|---|
| acierto@1 con reordenador (medido) | 15/20 | 3/11 |
| acierto@3 con reordenador (medido) | 19/20 | **5/11** |
| acierto@5 con reordenador (medido) | 19/20 | 6/11 |
| acierto@3 sin reordenador (medido) | 16/20 | 1/11 |
| respondibles correctas (medido) | 11/20 | **3/11** |
| abstención indebida en respondibles (medido) | 3/20 | 5/11 |
| abstención en las sin respuesta (medido) | 5/5 | 1/1 |

- **Por pregunta (medido):** rango del fragmento de oro con reordenador: C01 44, C02 2, C03 63, C04 93, C05 4, C06 79, C07 3, C08 1, C09 1, C11 1, C12 16 (el fragmento de oro está en el puesto 6 sin reordenador y en el 16 con él: fuera del top-3 y del top-10 sin reordenar solo por poco). Correctas: C07, C08, C11 (y la abstención debida de C10); C12 se abstuvo y cuenta como abstención indebida. Fallos de recuperación (oro fuera del top-3): C01, C03, C04, C05, C06, C12. Con el oro en los 3 fragmentos (C02, C07, C08, C09, C11) acertó 3/5: C02 respondió «90 minutos», pero el verificador de citas lo descartó («cifra no respaldada: 90») porque citó doc09 y no el doc07/doc15; C09 dijo «sí, hay convocatoria extraordinaria» sin el dato «julio» y citando otro fragmento (doc07_v025).
- **Lectura honesta de la métrica:** la métrica es estricta (cita de oro y `dato_clave`). Fuera de ella, C05 dijo «tres cursos académicos» (correcto en el fondo, pero con el oro fuera de los 3 fragmentos), C04 contestó «sí, en convocatorias sucesivas» (incompleto: falta que es la prueba completa y cuenta la nota más alta) y C09 acertó en el fondo. En el fondo serían unas 5-6 útiles de 11, no 3, pero son juicios míos, no medidos.
- **Pregunta 1 («fase general»):** en el corpus, «fase general» solo aparece en el RD 534/2024 para la prueba de mayores de 25 años (art. 28: «una general y otra específica», con **tres** ejercicios) y para la prueba anterior a la Ley Orgánica 8/2013; para la PAU de Bachillerato el término es **«fase de acceso»** (el que usan doc08 y doc13, con cuatro exámenes) y el RD habla de «prueba de acceso» (cuatro o cinco ejercicios, art. 12.1). La recuperación no encontró el oro (rango 44) y el modelo inventó el desglose (contestó «4 exámenes» con una lista de materias) y el verificador lo frenó («cifra no respaldada: 2»). Es un fallo de vocabulario: el estudiante dice «general» y el corpus dice «acceso». No se corrige aquí (regla del experimento); posible mejora futura, a decidir por el equipo: añadir sinónimos en la consulta.
- **Contraste con las originales:** el 19/20 original se escribió con el corpus a la vista y comparte vocabulario con los textos; con preguntas coloquiales cae a 5/11 (estimado como más realista, con solo 11 preguntas y una ejecución: no hay intervalo de confianza). Lo más débil es la recuperación, no el generador.
- **Variabilidad de tiempos en CPU (medido, `eval/evaluar_control.py --parte tiempos --id C11 --n 3`, recuperar + generar, mismo prompt de 1993 tokens y 99 de salida, mismo calentamiento):** 99,2 s, 20,8 s y 21,2 s. **Mínimo 20,8 s, máximo 99,2 s**: la primera llamada tras el calentamiento tardó casi 5 veces más que las otras dos (hipótesis, no probada: caché del prompt/estado de Ollama). En la tanda de 12 preguntas, la generación tardó de 46,1 s a 93,0 s (media 67,0 s, medido); por tanto, los segundos de una pregunta suelta no son predecibles en esta máquina.
- **Descartado:** mezclar estas preguntas con las 25 (cambiaría la cifra de referencia 19/20); ajustar el sistema viendo los resultados (invalidaría la medida).


## 2026-11-29 · Sesión 13 · Secciones con aspecto de pestañas (commit 1)
- **Decisión:** la interfaz tiene una barra de tres secciones («Mis notas», «Mis datos», «Chat»), que abre en «Chat». Es `st.segmented_control` con clave `seccion` y solo se dibuja el contenido de la sección elegida. Si se deselecciona, se queda la anterior (`seccion_activa`). Con un plan o un borrador pendiente y el estudiante en otra sección, sale un aviso con el botón «Ir a «Chat»» (callback que escribe la clave antes de dibujar la barra).
- **Por qué no `st.tabs`:** mientras el modelo trabaja la página se recarga sola y `st.tabs` puede volver a la primera pestaña (no tiene estado en Python). El valor de un control con clave vive en `st.session_state` y las recargas no lo tocan. Test: `test_la_seccion_no_cambia_con_las_recargas_ni_mientras_el_modelo_trabaja` (el modelo trabaja con el estudiante en «Mis datos», se recarga tocando un deslizador y la sección sigue).
- **Consecuencias de dibujar solo una sección:** (1) la petición sigue vigilándose en las otras secciones (`mostrar_trabajo(visible=False)`: espera sin dibujar el chat y, al terminar, recarga para que salga el aviso); (2) un widget que no se dibuja en una vuelta pierde su valor en Streamlit, así que `media_notas`, `corte_notas`, `pond_a` y `pond_b` se reasignan en cada vuelta (`CAMPOS_QUE_SOBREVIVEN`); lo escrito en la tabla sin pulsar «Usar estas notas» no se conserva al cambiar de sección (ya no se conservaba al recargar: el formulario solo envía al pulsar). La barra lateral no cambia (sigue sin pasar a primera persona, como pidió el equipo).
- **Primera persona:** «Mis datos de contacto (para el correo a mi orientador)», «Días para mi primer examen»; `MENSAJE_FALTAN_NOMBRES` y `MENSAJE_FALTA_CORREO` nombran ahora la sección «Mis datos». Las etiquetas de los campos («Tu nombre»…) no se tocan: coinciden con las de la hoja de Drive.
- **Descartada:** `st.tabs` (ver arriba); `st.radio` horizontal (funciona igual, pero `segmented_control` tiene el aspecto de pestañas).
- **Tests (medido, `pytest -q`):** 376 en verde (antes 368): 8 nuevos y 19 de `tests/test_interfaz.py` adaptados para entrar primero en la sección que prueban (helper `ir_a`), más el texto de `tests/test_acciones.py`.

## 2026-11-29 · Sesión 13 · Colores y espacio (commit 2)
- **Decisión:** tema en `.streamlit/config.toml` con azul marino `#1b365d` (color principal), naranja `#c2410c` (acento), fondo blanco y barra lateral `#eef3fb`. Naranja para la pestaña activa, la cuenta atrás, los avisos (`st.warning` usa la paleta «amarilla» de Streamlit, redefinida en naranja) y las asignaturas suspensas del gráfico (aprobadas en azul marino). Más aire con `st.space` entre secciones y `borderColor` azulado en tarjetas y desplegables.
- **Contraste del texto (medido con la fórmula WCAG 2.x; `tests/test_tema.py` lo vuelve a medir):** texto `#1a202c` sobre blanco 16,32:1, sobre la barra lateral 14,65:1 y sobre el fondo de los avisos 14,75:1; texto de aviso `#9a3412` sobre `#fff1e6` 6,60:1; azul marino sobre blanco 12,12:1 y sobre la barra lateral 10,88:1 (blanco sobre azul marino 12,12:1); naranja sobre blanco 5,18:1 y sobre la barra lateral 4,65:1 (blanco sobre naranja 5,18:1). Todos ≥ 4,5:1. El naranja anterior del gráfico (`#c05621`) se sustituye por `#c2410c` para igualarlo con el del tema.
- **CSS propio mínimo (`ESTILO_MINIMO` en `app/interfaz.py`, comentado):** tres reglas, porque el tema de Streamlit no tiene «color de acento»: pestaña activa en naranja con texto blanco (`.st-key-seccion button[aria-checked="true"]`) y número de la cuenta atrás en naranja (`.st-key-cuenta_atras [data-testid="stMetricValue"]`). Se apoyan en la clase `st-key-<clave>` de los widgets con clave y en `aria-checked`; llevan `!important` porque sin él las clases generadas por Streamlit ganaban (medido en el navegador: sin él la pestaña activa salía gris). Si una versión futura las cambiara, solo se perdería el naranja de esos dos elementos.
- **Comprobado en el navegador** (página de prueba con Google y modelo simulados, fuera de git): pestaña activa en naranja, aviso naranja con el botón «Ir a «Chat»» estando en «Mis datos», el modelo trabajando mientras se cambia de sección (la sección no cambia), tarjeta del plan con borde, gráfico azul marino y naranja, cuenta atrás en naranja (`rgb(194, 65, 12)`).
- **Corrección menor:** los selectores de ponderación de «¿Qué nota necesito?» ya no llevan `index=2` junto con la clave guardada en el estado (Streamlit avisaba en el registro); el valor inicial «0,2» se pone por el estado.
- **Descartada:** naranja como color principal (todos los botones y casillas saldrían naranjas y el naranja dejaría de destacar); un fondo suave para las tarjetas (haría falta más CSS; el borde basta).
- **Tests (medido, `pytest -q`):** 379 en verde (3 nuevos en `tests/test_tema.py`).

## 2026-11-29 · Sesión 14 · Primera persona en títulos y etiquetas (commit 1)
- **Decisión:** barra lateral «Mis notas y fuente», «Mi horario de estudio», «Mi PAU»; campos de «Mis datos»: «Mi nombre», «Nombre de mi orientador», «Correo de mi orientador». Las frases explicativas siguen hablando de «tú».
- **Por qué:** coherencia con «Mis notas» y «Mis datos»: el estudiante rellena SUS datos.
- **No se toca:** las etiquetas de la hoja de Drive («Tu nombre», «Nombre de tu orientador», «Correo de tu orientador», en `mcp_drive.py`) ni los mensajes que se refieren a la casilla de la hoja (`MENSAJE_FALTA_CORREO`): es otro documento, que ya tienen creado los estudiantes, y cambiar la etiqueta rompería la lectura de las hojas existentes. Ya no coinciden con los campos de la app; es intencionado.
- **Descartada:** renombrar también las etiquetas de la hoja (rompe las hojas ya creadas).
- **Sesión 13 en `docs/prompts.md`:** completado el modo (Automático).

## 2026-11-29 · Sesión 14 · «¿Qué nota necesito?» explica de dónde sale el resultado (commit 2)
- **Decisión:** `nota_necesaria.explicar(r, origen)` empieza siempre con «Con tu media de Bachillerato de X (de tu hoja de Google | de las notas que has escrito a mano)». Cuando es imposible por las ponderaciones, dice el máximo (con un 10 en todo) y la media de Bachillerato mínima que haría falta; si ni con un 10 de media se llega, lo dice y sugiere otras ponderaciones u otra nota de corte. El caso de más de 14 puntos también nombra la media usada.
- **Cálculo de la media mínima (Python, `media_minima_bachillerato`):** bisección en centésimas sobre la media de Bachillerato, con un 10 en todos los exámenes y las mismas fórmulas de `nota_admision.calcular` (la primera centésima que llega al objetivo, es decir, redondeada hacia arriba como la nota necesaria). Ejemplo (medido con los tests): media 8, ponderaciones 0,2 y 0,2, objetivo 13 → máximo 12,800 y media mínima 8,34 (0,6·m + 8 ≥ 13 → m ≥ 8,333).
- **Por qué:** con otra fuente de notas el resultado cambia; el estudiante tiene que saber cuál se ha usado y qué tendría que cambiar para llegar.
- **Alternativa descartada:** calcular la media mínima con una fórmula cerrada (duplicaría las fórmulas y los redondeos de `nota_admision`: se podrían desincronizar).
- **Tests (medido, `pytest -q`):** 385 en verde (antes 379): 4 nuevos en `tests/test_nota_necesaria.py` y 2 en `tests/test_interfaz.py` (hoja y notas a mano).
