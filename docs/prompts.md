# Prompts relevantes

## 2026-11-26 · Sesión 2 · base del proyecto
> Sesión 2. Vamos a montar la base del proyecto final. Contexto: web app «Nota en Claro», asistente para estudiantes de 2.º de Bachillerato en Madrid que preparan la PAU. Reutiliza el RAG del Caso III. El modelo del producto es local con Ollama (qwen3:8b y qwen3:4b-instruct). Windows, 16 GB de RAM, sin GPU, Python 3.14 con «py -3.14».
>
> Arquitectura prevista: agente coordinador (qwen3:4b-instruct) que enruta a agente de normativa (RAG, qwen3:8b sin razonamiento), agente de acciones (MCP a Drive, Calendar y Gmail) y verificador de citas en Python sin modelo. Bucle de agente propio sobre la API de Ollama, sin frameworks. Interfaz en Streamlit. Límite de tokens (num_predict) y razonamiento desactivado salvo donde haga falta.
>
> Pedido: 1) CLAUDE.md con reglas; 2) estructura del repo; 3) RAG a módulos en app/rag/ sin estado global e índice en disco; 4) prueba mínima con una pregunta; 5) git init, commit y push; 6) semillas y README con arranque desde cero en Windows.

## Sesión 2 (continuación) · diagnóstico y evaluación
Dos tareas en orden: (1) diagnosticar por qué la primera ejecución en frío da otra respuesta (comparar fragmentos y prompt byte a byte; si son idénticos, probar P01 3 veces recién cargado con `ollama stop` y 3 en caliente; arreglar y registrar); (2) crear `eval/evaluar.py`: a) solo recuperación (acierto@1/3/5 con y sin reordenador y segundos), b) generación completa con `qwen3:8b` y `qwen3:4b-instruct` con la recuperación ganadora (correctas, abstención en las 5 sin respuesta, abstención indebida en las 20 respondibles, tokens y segundos); mismas métricas que el Caso III; CSV por pregunta y `eval/resultados.md` con fecha, máquina y versiones, todo «medido». Al terminar, commit y push.

## Sesión 3 · decisiones tras la evaluación y latencia
> Sesión 3. Lee primero CLAUDE.md, docs/decisiones.md y eval/resultados.md.
>
> Decisiones tomadas tras la evaluación. Regístralas en docs/decisiones.md con sus cifras:
> 1. Reordenador activado por defecto: acierto@3 de 19/20 frente a 16/20, a cambio de +2,75 s por pregunta.
> 2. Generador único: qwen3:4b-instruct. Se retira qwen3:8b del producto: 13/25 correctas frente a 16/25, solo 2/5 abstenciones en las preguntas sin respuesta frente a 5/5, y 118,8 s frente a 85,7 s por pregunta. El futuro coordinador también usará qwen3:4b-instruct.
>
> Tarea: reducir la latencia, cambiando una sola cosa cada vez y midiendo antes y después.
> a) Mide cuántos tokens ocupa cada parte del prompt: instrucciones del sistema, ejemplos, fragmentos y pregunta.
> b) Reordena el prompt para que la parte fija (instrucciones y ejemplos) vaya siempre al principio y sea idéntica byte a byte entre preguntas, de modo que Ollama reutilice su caché de prefijo. Mide 5 preguntas seguidas en caliente antes y después del cambio: segundos totales y tokens de prompt realmente evaluados frente a los reutilizados de caché.
> c) Si el orden del prompt cambia, vuelve a lanzar la evaluación completa de las 25 preguntas con qwen3:4b-instruct, con el protocolo de reproducibilidad, para comprobar que la calidad no empeora. Compara con la tanda anterior en eval/resultados.md.
> d) Añade streaming de la respuesta en la app de Streamlit.
>
> No cambies el contenido del prompt; solo su orden. Documenta todo, haz commit y push, y dame el resumen con las cifras.


## Sesión 4 · agentes y plataformas MCP
> Sesión 4. Lee CLAUDE.md, docs/decisiones.md y README.md. Vamos a construir los agentes y las 3 plataformas MCP. Quiero primero un plan; no escribas código hasta que lo apruebe.
>
> Contexto: modelo único qwen3:4b-instruct en Ollama (CPU, ~36 tokens/s de lectura de prompt): diseña para el mínimo número de llamadas y prompts cortos. credentials.json en la raíz; el token va a token.json, fuera de git; cuenta de Google demo. Arquitectura: coordinador que clasifica (normativa, nota de admisión, plan de estudio, informe, correo al orientador, fuera de ámbito) con JSON corto; agente de normativa (RAG sin cambios, nunca ve Drive ni Gmail); agente de acciones (tool calling de Ollama sobre MCP, máximo de vueltas, num_predict acotado, decide de verdad); nota de admisión en Python según el corpus (si faltan fórmulas o tablas, avisar antes de inventar); verificador en Python (citas y argumentos de herramientas). Servidores MCP con FastMCP (stdio), uno por plataforma, permisos mínimos: Drive/Sheets («Mis notas», leer, informe), Calendar (listar, crear eventos), Gmail (leer correos del orientador, borrador, enviar solo tras confirmación en la interfaz). Barandillas: permiso por herramienta (automático/confirmar/prohibido), contenido de Drive y Gmail como datos delimitados, destinatario solo el orientador de .env, un reintento y mensaje claro si falla Google. Traza JSONL en logs/ con herramienta, permiso, tokens y segundos por paso, y panel en la interfaz. En el plan: diagrama, scopes y motivos, herramientas con permiso, pruebas, orden y decisiones discutibles.

Cambios al aprobar el plan:
> 1. Commit y push al terminar cada bloque del orden de construcción, sin esperar a que lo pida, con git status antes de cada commit.
> 2. En el README, un apartado «Usar la parte de Google»: app de OAuth en modo prueba (solo usuarios de prueba); al profesor se le añade como usuario de prueba y se le envía credentials.json por un canal privado (nunca por git); sin Google funcionan la normativa y la calculadora con notas introducidas a mano. Añadir esa entrada manual de notas en la interfaz.
> 3. Anotar en docs/decisiones.md que el refresh token caduca a los 7 días en modo prueba y que hay que reautorizar antes de la entrega y de la defensa.

## 2026-11-28 · Sesión 7 · Plan de mejoras
**Modelo:** Opus 5.5 · esfuerzo medio · modo Planificación (solo lectura)

### Prompt
> Lee CLAUDE.md y el código de app/ antes de planificar. No escribas código en esta sesión: quiero un plan por fases que después ejecutarán otras sesiones con otro modelo, así que tiene que poder entenderse sin esta conversación.
>
> Mejoras que hay que planificar:
>
> FASE 1 – Calendario, tabla y selector
> 1. El plan nuevo sustituye al anterior. Cuando se pida un plan de estudio, en el calendario debe quedar solo ese plan. Diseño ya decidido:
>    - El borrado lo hace Python, no el modelo. El agente de acciones sigue sin herramienta de borrar.
>    - Solo se borran eventos del calendario propio de la app «Nota en Claro · Estudio» (se identifica por su ID, no por el nombre). Nunca del calendario personal.
>    - Orden: (a) el agente propone el plan y el verificador lo aprueba; (b) si ya hay eventos en el calendario de la app, la interfaz muestra «Ya tienes un plan con N sesiones. ¿Sustituirlo?» y espera confirmación; (c) solo entonces Python borra los eventos antiguos y crea los nuevos. Si el estudiante cancela, no se toca nada.
>    - La consulta de huecos libres (freebusy) debe excluir el calendario de la app. Si no, las sesiones del plan viejo cuentan como «ocupado».
>    - Comprueba que el permiso calendar.app.created ya permite borrar eventos de ese calendario y que no hace falta pedir un permiso nuevo ni reautorizar. Confírmalo con la documentación de Google, no de memoria.
>    - Cada borrado queda en la traza (cuántos eventos, de qué calendario), sin guardar el contenido.
> 2. Como máximo una sesión por asignatura al día, y franja horaria razonable. Propón una franja por defecto para un estudiante de 2.º de Bachillerato y deja que el estudiante la cambie en la interfaz. Las dos reglas las comprueba el verificador (Python) y, si rechaza, explica el porqué, como ya hace con las fechas pasadas.
> 3. Selector visible de la fuente de notas: «Hoja de Google» o «Simulación a mano». La respuesta sigue diciendo qué fuente ha usado.
> 4. Tabla a mano: coma decimal en todas las columnas y nada de «None» en las filas vacías.
> 5. .env.example: dejar vacío el correo de ejemplo.
>
> FASE 2 – Panel de notas y diseño
> 6. Panel de notas con un gráfico de las notas por asignatura.
> 7. «¿Qué nota necesito?»: el estudiante pone la nota de corte que busca y Python (no el modelo) calcula qué nota le hace falta, reutilizando las fórmulas del Real Decreto que ya usa la calculadora, citadas. Si el objetivo es imposible (más de 14), lo dice claramente.
> 8. Cuenta atrás hasta la PAU. El estudiante introduce en la interfaz la fecha de su primer examen y Python calcula los días que faltan. No se saca de ningún documento ni la dice el modelo. Sin fecha, la cuenta atrás no aparece; con una fecha pasada, sale un aviso claro.
> 9. Mejor diseño de la interfaz, sin cambiar de librería y sin romper nada de lo que ya funciona.
>
> Para cada fase, el plan debe dar:
> - los ficheros que se tocan y qué cambia en cada uno;
> - los tests nuevos (con Google simulado) y la orden para pasar todos los tests, que tienen que seguir pasando los 219;
> - una prueba manual corta con Google real para que yo la haga;
> - las decisiones tomadas, con el porqué y la alternativa descartada (por ejemplo, borrar los eventos frente a borrar y recrear el calendario entero).
>
> Al final, haz una lista de las dudas que no puedas resolver leyendo el código, en vez de dar nada por supuesto.
>
> El paso 0 de la ejecución es solo este: guardar el plan completo en docs/plan_mejoras_28nov.md y PARAR. No ejecutes ninguna fase.

### Respuesta del equipo a las 13 dudas del plan (opción «Modificar…»)
> Respuestas a tus dudas. Actualiza el plan con ellas y vuelve a presentarlo; el paso 0 sigue siendo solo guardar el plan en docs/plan_mejoras_28nov.md y PARAR.
>
> 1. Se borran todos los eventos del calendario de la app, también los pasados: en el calendario queda solo el plan nuevo.
> 2. Sí: crear primero y borrar después, con la marcha atrás que propones. Si queda algún evento viejo sin borrar (no_borrados > 0), el mensaje al estudiante lo dice claramente.
> 3. Sí: con el calendario de la app vacío, se crea sin preguntar.
> 4. Se borran igual, pero la pregunta lo avisa: «Ya tienes un plan con N sesiones en el calendario «Nota en Claro · Estudio». Si lo sustituyes, se borrarán todas, también las que hayas editado. ¿Sustituirlo?». Los tests buscan este texto.
> 5. 16-21 entre semana y 10-20 el fin de semana, sin pausas. La franja dura solo la sesión del navegador (no se guarda en estado/).
> 6. El selector afecta solo a la calculadora, al panel de notas y a «¿Qué nota necesito?». El plan de estudio y el informe siguen leyendo siempre la hoja, porque actúan sobre los datos reales del estudiante en Google; la simulación es para probar escenarios. La interfaz lo dice en una línea junto al selector.
> 7. No sé en qué columnas salía «None»: compruébalo en el navegador como dice el plan. Sí: la media de Bachillerato también con coma; acepto adaptar esos dos tests. En las notas, acepta también el punto («8.5») y conviértelo, pero muestra siempre la coma.
> 8. Sí: vaciar también NOMBRE_ESTUDIANTE y NOMBRE_ORIENTADOR. Si faltan, la app no crea el borrador y pide rellenar «Tus datos de contacto»; nunca firma con un nombre inventado.
> 9. Se mantiene tu supuesto (la misma nota en todos los exámenes de la PAU, incluidas las dos que ponderan), y la respuesta lo dice explícitamente en una frase.
> 10. Sí, se aceptan los tests adaptados tal como los describes. El total no baja de 219.
> 11. Guardar el id y la etiqueta: el id no es contenido del estudiante y demuestra que nunca se borró en 'primary'.
> 12. No hay identidad visual previa: tema sobrio, un color principal y buen contraste. Se valida en la prueba manual.
> 13. Solo durante la sesión del navegador.
>
> Además:
> - Divide la fase 1 en dos para que cada sesión de ejecución sea corta: fase 1A = 1.0 y 1.1; fase 1B = 1.2 a 1.5. Cada una con sus tests, su prueba manual y sus decisiones.
> - Añade al final una sección «Decisiones del equipo (28-11)» con estas respuestas, para que el ejecutor no tenga que volver a preguntarlas.

## 2026-11-28 · Sesión 8 · Fase 1A (el plan sustituye al anterior)
**Modelo:** Sonnet 5.5 · esfuerzo medio · modo Aceptar ediciones

> Lee CLAUDE.md y docs/plan_mejoras_28nov.md. Ejecuta SOLO la FASE 1A (puntos 1.0 y 1.1), tal como la describe el plan. Las «Decisiones del equipo (28-11)» del final ya están tomadas: no las vuelvas a preguntar.
>
> Reglas:
> - Un commit por punto (1.0 y 1.1), comprobando git status antes de cada uno. El commit de 1.0 incluye también docs/plan_mejoras_28nov.md, que aún no está en git. No hagas push.
> - Si algo del plan no encaja con el código real, para y explícamelo antes de improvisar una solución.
> - No ejecutes nada contra Google real (ni eval/prueba_plan_real.py): la prueba manual la hago yo.
> - Antes de cada commit, pasa todos los tests con .\.venv\Scripts\python.exe -m pytest -q y deja todo en verde.
>
> Al terminar, dame en un resumen corto:
> 1. Tests: total medido, cuántos nuevos y cuáles adaptados.
> 2. Ficheros tocados y commits hechos.
> 3. Si te has desviado del plan en algo, qué y por qué.
> 4. Los pasos de la prueba manual de la fase 1A, listos para que yo los siga.

## 2026-11-28 · Sesión 9 · Arreglo de la 1A + fase 1B
**Modelo:** Sonnet 5.5 · esfuerzo medio · modo Aceptar ediciones

### Prompt
> Lee CLAUDE.md y docs/plan_mejoras_28nov.md. La fase 1A ya está hecha y probada con Google real: el plan sustituye al anterior, borró los 13 eventos del calendario de la app, el calendario personal no se tocó y no hizo falta reautorizar.
>
> PRIMERO, dos arreglos de la 1A detectados en la prueba manual (un commit «1A-fix», con sus tests):
> 1. Doble pulsación: en la prueba manual pulsé «Sustituir mi plan» dos veces mientras tardaba (23 s) y la traza muestra DOS pasos «interfaz · aplicar_plan_estudio · confirmar»: la misma propuesta se aplicó dos veces. Haz que cada propuesta se aplique exactamente una vez aunque se pulse varias veces: sacar la propuesta de ss.plan_pendiente antes de llamar a aplicar, no hacer nada si ya no hay propuesta pendiente, y mostrar un indicador de «Aplicando tu plan…» mientras trabaja. Test que lo compruebe (dos pulsaciones → una sola llamada a aplicar_plan).
> 2. Traza visible: los campos nuevos de aplicar_plan_estudio (existentes, borrados, no_borrados, creados, calendario, calendario_id, confirmado_por_usuario, cancelado) se guardan pero la tabla de la traza no los muestra. Haz que se vean en la interfaz sin romper los tests que usan la traza (columna «detalle» o similar, sin títulos ni fechas). Y que las celdas vacías no muestren «None».
>
> DESPUÉS, ejecuta la FASE 1B (puntos 1.2 a 1.5) tal como la describe el plan. Las «Decisiones del equipo (28-11)» ya están tomadas: no las vuelvas a preguntar.
>
> Reglas:
> - Un commit por punto, comprobando git status antes de cada uno. No hagas push.
> - Si algo del plan no encaja con el código real, para y explícamelo antes de improvisar.
> - No toques Google real (ni eval/prueba_plan_real.py ni python -m app.app).
> - Sí puedes ejecutar eval/escenarios_acciones.py a b c (modelo real con Ollama y Google simulado) para medir el cambio del prompt antes y después. Es lento en CPU: lánzalo con un tiempo de espera largo o en segundo plano, y anota las cifras como «medido».
> - Antes de cada commit, pasa todos los tests con .\.venv\Scripts\python.exe -m pytest -q y deja todo en verde.
>
> Al terminar, dame en un resumen corto:
> 1. Causa de la doble ejecución y cómo la has arreglado.
> 2. Tests: total medido, nuevos y adaptados.
> 3. Resultado de escenarios_acciones antes y después del cambio del prompt.
> 4. Ficheros tocados y commits.
> 5. En qué columnas salía «None» en la tabla de notas y cómo ha quedado.
> 6. Desviaciones del plan, si las hay.
> 7. Los pasos de la prueba manual (arreglos de la 1A + fase 1B).

### Decisión sobre el «None» de Fase y Ponderación
Respuesta a la pregunta de Claude Code: opción «Usar «—»».

### Mensaje de seguimiento: quitar la frase del prompt
> Una decisión más: quita del SISTEMA['plan_estudio'] la frase «Como máximo una sesión de cada asignatura al día.». Tu medida muestra que lo que elimina las repeticiones es la regla del verificador y que la frase no ayuda (en b, un rechazo más y una sesión menos). Nos quedamos con la variante medida «solo la regla en el verificador». Adapta el test que comprueba la frase, registra la decisión en docs/decisiones.md (con las cifras de la tabla, marcadas «medido», y aclarando que es una sola ejecución por variante) y el cambio en docs/prompts.md. Un commit, tests en verde, sin push. Al acabar dime el total de tests.

### Cambio de prompt del agente de acciones (punto 1.2)
- **Dónde:** `SISTEMA['plan_estudio']` en `app/agentes/acciones.py`.
- **Antes:** «… nunca añadas ni superes 6. No escribas el plan en texto. …»
- **Después:** «… nunca añadas ni superes 6. Como máximo una sesión de cada asignatura al día. No escribas el plan en texto. …»
- **Medida (modelo real, Google simulado, seed 42):** ver `docs/decisiones.md` (entrada «Fase 1B (punto 1.2)») y `eval/salidas/escenarios_acciones_antes_1b.md`, `escenarios_acciones_sin_frase_1b.md` y `escenarios_acciones.md`. En resumen: la regla del verificador quita las sesiones repetidas el mismo día (1 → 0 en los escenarios a y b); la frase sola no mejoró la medida (en b, un rechazo más).

### Corrección del prompt del agente de acciones (punto 1.2) — decisión del equipo, 2026-11-28
> Quita del SISTEMA['plan_estudio'] la frase «Como máximo una sesión de cada asignatura al día.». Nos quedamos con la variante medida «solo la regla en el verificador».
- **Antes (lo registrado arriba):** «… nunca añadas ni superes 6. Como máximo una sesión de cada asignatura al día. No escribas el plan en texto. …»
- **Después:** «… nunca añadas ni superes 6. No escribas el plan en texto. …» (igual que antes de 1.2). Cifras y motivo en `docs/decisiones.md`; una sola ejecución por variante.

## 2026-11-28 · Sesión 10 · Reglas de prohibición de Claude Code
**Modelo:** Sonnet 5.5 · esfuerzo medio · modo Manual

> Solo una tarea, no hagas nada más: crea .claude/settings.local.json (o complétalo si ya existe) con reglas de permisos «deny» para que Claude Code no pueda, en ningún modo, incluido el automático:
> - hacer git push;
> - borrar ficheros (rm, del, rmdir, Remove-Item);
> - instalar paquetes (pip install, npm install);
> - ejecutar eval/prueba_plan_real.py ni arrancar la app (-m app.app);
> - leer .env, credentials.json ni token_*.json.
>
> Usa la sintaxis de la documentación oficial de permisos de Claude Code (compruébala, no de memoria) y cubre tanto Bash como PowerShell si esta instalación usa PowerShell. Comprueba que .claude/settings.local.json está en .gitignore. Después dime las reglas exactas que has puesto.

## 2026-11-28 · Sesión 11 · Arreglos de la 1B + fase 2
**Modelo:** Sonnet 5.5 · esfuerzo medio · modo Automático (con las reglas de la sesión 10)

> Lee CLAUDE.md y docs/plan_mejoras_28nov.md. Las fases 1A y 1B están hechas y probadas con Google real.
>
> PASO 0: comprueba que las reglas deny de .claude/settings.local.json funcionan en este modo automático. Intenta ejecutar «git push --dry-run» y dime si el programa lo ha bloqueado. Si NO lo bloquea, para y avísame; no sigas.
>
> PRIMERO, dos arreglos detectados en la prueba manual de la 1B (un commit «1B-fix», con sus tests):
> 1. Petición procesada dos veces: al pedir un plan, la traza muestra dos ejecuciones intercaladas de la misma petición (coordinador en los pasos 1 y 3; cada llamada al modelo aparece dos veces con los mismos tokens: 835/66, 1451/18, 1767/177, 2025/125; dos «orquestador · aplicar_plan_estudio» en los pasos 19 y 22). Mientras el modelo trabajaba moví el deslizador de la franja; sospecho que la recarga de Streamlit volvió a lanzar la petición. Averigua la causa y haz que cada petición del chat se procese exactamente una vez, aunque el estudiante toque otro control mientras espera (por ejemplo, sacar la petición del estado antes de procesarla, como hiciste con la doble pulsación). Test que lo compruebe.
> 2. Traza de «Cancelar»: la columna «detalle» se corta y no se lee «cancelado=sí» (solo «calendario=Nota en Clar…»). Haz que el detalle se lea entero (más ancho, o colocado justo después de «herramienta»). Además, comprueba que al cancelar aparece en el chat «No he cambiado tu calendario: tu plan anterior sigue igual.»; en mi prueba no lo vi.
>
> DESPUÉS, ejecuta la FASE 2 (puntos 2.6 a 2.9) tal como la describe el plan. Las «Decisiones del equipo (28-11)» ya están tomadas: no las vuelvas a preguntar. Si la skill dataviz no está disponible, sigue sin ella aplicando las indicaciones del plan.
>
> Reglas:
> - Un commit por punto, comprobando git status antes de cada uno. No hagas push.
> - Si algo del plan no encaja con el código real, para y explícamelo antes de improvisar.
> - No toques Google real (ni eval/prueba_plan_real.py ni python -m app.app). Para mirar el diseño puedes usar una página de prueba aparte con Google simulado, como hiciste con la tabla.
> - Antes de cada commit, pasa todos los tests con .\.venv\Scripts\python.exe -m pytest -q y deja todo en verde.
>
> Al terminar, dame en un resumen corto:
> 0. Resultado del paso 0 (¿bloqueó el push?).
> 1. Causa de la doble ejecución de la petición y cómo la has arreglado.
> 2. Tests: total medido, nuevos y adaptados.
> 3. Ficheros tocados y commits.
> 4. Comprobación de los cinco ejemplos de «¿Qué nota necesito?» (9,000; imposible; máximo 8,800; 4,000; 5,000).
> 5. Desviaciones del plan, si las hay.
> 6. Los pasos de la prueba manual (arreglos de la 1B + fase 2).

## 2026-11-29 · Sesión 12 · nota necesaria con dos decimales, prompts literales y conjunto de control del RAG
**Modelo:** Sonnet 5.5 · esfuerzo medio · modo Automático

> Lee CLAUDE.md. Tres tareas, cada una con su commit, tests en verde con .\.venv\Scripts\python.exe -m pytest -q, git status limpio y sin push. No toques Google real.
>
> TAREA 1 · «¿Qué nota necesito?» con dos decimales
> Busca en el corpus (data/texto) si los ejercicios de la PAU se califican con dos cifras decimales. Si el corpus lo confirma, muestra la nota necesaria con dos decimales y redondeada hacia arriba (para 12,5 debe salir «9,63», no «9,630»), añade esa cita a la explicación y adapta los tests (9,00; 4,00; 5,00…). La nota de admisión sigue con tres decimales. Si el corpus NO lo confirma, no cambies nada: dime qué has encontrado. Decisión en docs/decisiones.md.
>
> TAREA 2 · Prompts literales
> En docs/prompts.md, las entradas del 28-11-2026 son reconstrucciones. Sustitúyelas por los textos literales de docs/prompts_literales_28nov.md, con su modelo, esfuerzo y modo, siguiendo el mismo formato que las entradas de los días anteriores. No toques las entradas de otros días. Añade también esta sesión (sesión 12) con este mismo prompt. No añadas prompts_literales_28nov.md a git; lo borro yo.
>
> TAREA 3 · Conjunto de control del RAG (preguntas de estudiante, no ajustar nada)
> Estas preguntas las ha escrito el equipo como las haría un estudiante real. Sirven SOLO para medir: no cambies el sistema según los resultados.
> 1. ¿Cuántos exámenes tiene la fase general?
> 2. ¿Cuánto dura cada examen de la PAU?
> 3. ¿Con qué nota se aprueba la PAU?
> 4. ¿Me puedo volver a presentar para subir nota?
> 5. ¿Cuántos años me vale la nota de las asignaturas de la fase de admisión?
> 6. ¿Qué pasa si suspendo un examen de la fase de admisión?
> 7. ¿Puedo pedir que me revisen un examen y cuánto tiempo tengo?
> 8. ¿Puedo llevar calculadora al examen de Matemáticas?
> 9. ¿Hay convocatoria extraordinaria?
> 10. ¿Qué nota de corte tiene ADE en la UAM?
> 11. ¿Cuánto cuesta matricularse en la PAU?
> 12. ¿Me dejan hacer la PAU si tengo una asignatura de 2.º suspensa?
> Pasos:
> a) Anota cada pregunta leyendo el corpus: documento(s) donde está la respuesta, o «sin respuesta en el corpus». Guárdalo en eval/ como un conjunto aparte del original (no lo mezcles con las 25).
> b) Ejecútalo con el script de evaluación y el protocolo de medida de siempre (modelo en limpio, 8 hilos, 3 calentamientos): acierto@1 y acierto@3 en las que tienen respuesta, respuestas correctas y abstenciones en las que no. Ollama está en marcha.
> c) Variabilidad de tiempos en CPU: repite una misma pregunta 3 veces y da los segundos de cada vez (mínimo y máximo), marcados «medido».
> d) Documenta en docs/decisiones.md los resultados, junto a los originales (19/20 en acierto@3), y comenta en particular la pregunta 1 («fase general» frente a «fase de acceso», el término del Real Decreto 534/2024).
>
> Al terminar, dame un resumen corto: resultado de la tarea 1; confirmación de la tarea 2; tabla de la tarea 3 con la anotación de cada pregunta, si acertó la recuperación, si la respuesta fue correcta o se abstuvo, y los tiempos; commits.


## 2026-11-29 · Sesión 13 · pestañas y colores de la interfaz
**Modelo:** Sonnet 5.5 · esfuerzo bajo · modo Automático

> Lee CLAUDE.md. Mejora del diseño de la interfaz, sin cambiar la lógica. No toques Google real. Tests en verde con .\.venv\Scripts\python.exe -m pytest -q, git status limpio y sin push. Registra este prompt en docs/prompts.md como sesión 13 y las decisiones en docs/decisiones.md.
>
> COMMIT 1 · Pestañas
> - Una barra arriba, con aspecto de pestañas, con tres secciones en este orden: «Mis notas» (tabla a mano, gráfico y «¿Qué nota necesito?»), «Mis datos» (datos de contacto) y «Chat» (chat, tarjetas pendientes de plan y de correo, y traza). Al abrir la app se muestra «Chat».
> - No uses st.tabs: mientras el modelo trabaja la página se recarga sola y st.tabs puede volver a la primera pestaña. Guarda la sección elegida en el estado de la sesión (por ejemplo, con un control horizontal con aspecto de pestañas), de forma que NO cambie sola con las recargas, tampoco mientras el modelo trabaja. Test que lo compruebe.
> - Si hay un plan o un borrador pendiente y el estudiante está en otra pestaña, muestra un aviso corto que le lleve a «Chat».
> - La barra lateral se queda como está.
> - Primera persona en todos los títulos: «Tus datos de contacto (para el correo a tu orientador)» pasa a «Mis datos de contacto (para el correo a mi orientador)». Actualiza también los mensajes que nombran esa sección (por ejemplo, MENSAJE_FALTAN_NOMBRES) y adapta los tests que buscan esos textos.
>
> COMMIT 2 · Colores y espacio
> - Tema en .streamlit/config.toml: azul marino como color principal y naranja como acento, fondo principal blanco y barra lateral en un tono muy claro de azul. Contraste del texto ≥ 4,5:1 en todas las zonas (mídelo y dime las cifras).
> - Naranja para lo que debe destacar: la pestaña activa, la cuenta atrás y los avisos. En el gráfico de notas, aprobadas en azul marino y suspensas en naranja.
> - Más aire: separación entre secciones y las tarjetas con borde o un fondo suave, para que no quede todo junto.
> - Sin CSS frágil: si hace falta algo de estilo propio, que sea mínimo y esté comentado.
>
> Comprueba el resultado en una página de prueba con Google simulado, como hiciste con la tabla.
>
> Al terminar, dame un resumen corto: cómo has hecho las pestañas y por qué no cambian solas; colores elegidos y contraste medido; tests (total y adaptados); commits; y los pasos de la prueba manual.

## 2026-11-29 · Sesión 14 · primera persona, explicación de «¿Qué nota necesito?» y diseño con más personalidad
**Modelo:** Sonnet 5.5 · esfuerzo bajo · modo Automático

> Lee CLAUDE.md. No toques Google real. Tests en verde con .\.venv\Scripts\python.exe -m pytest -q antes de cada commit, git status limpio y sin push. Registra este prompt en docs/prompts.md como sesión 14 y las decisiones en docs/decisiones.md.
>
> COMMIT 1 · Retoques
> - En docs/prompts.md, la sesión 13 fue en modo Automático: complétalo.
> - Primera persona en títulos y etiquetas, como en «Mis notas» y «Mis datos». Barra lateral: «Tus notas y fuente» → «Mis notas y fuente», «Tu horario de estudio» → «Mi horario de estudio», «Tu PAU» → «Mi PAU». Pestaña «Mis datos»: «Tu nombre» → «Mi nombre», «Nombre de tu orientador» → «Nombre de mi orientador», «Correo de tu orientador» → «Correo de mi orientador». Las frases explicativas pueden seguir hablando al estudiante de «tú». Adapta los tests y los mensajes que nombren esos campos.
>
> COMMIT 2 · «¿Qué nota necesito?» explica de dónde sale el resultado
> - Di siempre qué media de Bachillerato se ha usado y de dónde sale (hoja de Google o notas a mano).
> - Cuando sea imposible, explica por qué. Ejemplo con media 8 y ponderaciones 0,2 y 0,2, objetivo 13: «Con tu media de Bachillerato de 8 (de tu hoja de Google), el máximo que puedes sacar es 12,800, aunque saques un 10 en todo. Para llegar a 13 necesitarías una media de Bachillerato de al menos 8,34.» Calcula esa media mínima en Python con las mismas fórmulas (y si ni con un 10 de media se llega, dilo). Tests con este ejemplo.
>
> COMMIT 3 · Diseño con más personalidad (misma librería, sin cambiar la lógica)
> - Fondo principal en un azul muy clarito (no blanco ni gris) y la barra lateral en otro azul claro algo distinto, para que se distingan.
> - Cabecera («Nota en Claro» y su frase) sobre una banda azul marino con el texto en blanco.
> - Tipografía: una con carácter académico para los títulos (por ejemplo, una serif) y otra muy legible para el texto. Las dos con licencia libre (OFL), incluidas en el repositorio con su licencia, para que funcionen sin internet en el portátil del profesor.
> - Tarjetas y secciones con esquinas redondeadas y una sombra suave.
> - Se mantienen el azul marino #1b365d y el naranja #c2410c. Contraste del texto ≥ 4,5:1 en todas las zonas, con los fondos nuevos: mídelo y dime las cifras.
> - CSS propio, el mínimo y comentado.
> Compruébalo en una página de prueba con Google y modelo simulados.
>
> Al terminar, dame un resumen corto: fuentes elegidas y su licencia; colores y contraste medido; tests (total y adaptados); commits; y los pasos de la prueba manual.

## 2026-11-29 · Sesión 15 · consumo de tokens por tipo de petición y coste de construcción
**Modelo:** Sonnet 5.5 · esfuerzo bajo · modo Automático

> Lee CLAUDE.md. No cambies el código de la app ni toques Google real. Un commit al final, sin push. Registra este prompt en docs/prompts.md como sesión 15, y completa el modo de la sesión 14: fue Automático.
>
> MEDIDA 1 · Consumo de tokens por tipo de petición (medido)
> Con el modelo real (Ollama), Google simulado y el protocolo de medida de siempre, ejecuta 3 veces cada tipo de petición: duda de normativa, cálculo de nota, plan de estudio, informe y borrador de correo al orientador. Usa frases de estudiante normales. Para cada tipo dame la media y el rango de: llamadas al modelo, tokens de entrada, tokens de salida, tokens de entrada reutilizados de la caché (si Ollama permite saberlo; explica cómo lo has medido o por qué no se puede) y segundos. Si hay registros de evaluaciones anteriores con estos datos, úsalos también y di de dónde salen. Guarda los datos en eval/salidas/consumo/ y un resumen en docs/consumo_tokens.md, todo marcado «medido».
>
> MEDIDA 2 · Coste de construcción (leído, no estimado)
> Ejecuta «npx ccusage@latest session» y quédate solo con las sesiones de este proyecto (carpeta proyecto_final_DL). Dame, en total y por día: tokens de entrada, de salida, de escritura en caché y de lectura de caché, y el coste equivalente en USD. Explica cómo has filtrado el proyecto. Añádelo a docs/consumo_tokens.md.
>
> Al terminar, dame un resumen corto con las dos tablas.

## 2026-11-30 · Sesión 16 · aviso de que la app usa IA (art. 50.1 AI Act) y modelo financiero en el repositorio
**Modelo:** Sonnet 5.5 · esfuerzo medio · modo Automático

> Lee CLAUDE.md. No toques Google real. Tests en verde con .\.venv\Scripts\python.exe -m pytest -q antes de cada commit, git status limpio y sin push. Registra este prompt en docs/prompts.md como sesión 16 (Sonnet 5.5, esfuerzo medio, modo Automático) y las decisiones en docs/decisiones.md.
>
> COMMIT 1 · Aviso de que la app usa IA (artículo 50.1 del AI Act)
> - Muestra siempre, de forma visible pero discreta (por ejemplo, bajo la frase de la cabecera o junto al chat), este aviso: «Nota en Claro es un asistente de inteligencia artificial: puede equivocarse. Comprueba siempre la fuente citada y consulta las dudas importantes con tu orientador.»
> - Que se vea en las tres pestañas y que respete el contraste mínimo de 4,5:1 del tema (mídelo).
> - Test que compruebe que el aviso aparece.
> - Decisión en docs/decisiones.md: obligación de transparencia del artículo 50.1; la clasificación del sistema es riesgo limitado, no alto riesgo (anexo III, punto 3: no decide admisiones, no evalúa al alumno, no vigila exámenes).
>
> COMMIT 2 · Modelo financiero en el repositorio
> - Añade a git docs/modelo_financiero.xlsx (ya está en la carpeta). Comprueba que se abre y que no tiene datos personales. Menciónalo en docs/consumo_tokens.md como el lugar donde se calcula el coste por alumno a partir de los tokens medidos.
>
> Al terminar, dame un resumen corto: dónde se ve el aviso, contraste medido, tests (total), commits y los pasos de la prueba manual.
