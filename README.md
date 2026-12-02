# Nota en Claro

Asistente para estudiantes de 2.º de Bachillerato en Madrid que preparan la PAU, con modelo local en Ollama. Hoy hace cinco cosas:

- **Dudas de normativa con cita:** RAG sobre 20 documentos oficiales; cada respuesta cita el fragmento y un verificador en Python descarta las citas o cifras no respaldadas (si no consta, se abstiene).
- **Cálculo de nota:** nota de admisión y «¿Qué nota necesito?», hechos en Python, no por el modelo.
- **Plan de estudio en el calendario:** crea sesiones en un calendario propio de la app, «Nota en Claro · Estudio».
- **Informe en Drive** con las notas del estudiante y **borrador de correo al orientador** en Gmail (solo se envía si el estudiante pulsa «Enviar»).
- La parte de Google está probada con Google real (cuenta demo), además de con servicios simulados (`docs/decisiones.md`, sesiones 5 y 6; `eval/salidas/prueba_plan_real.md`).

## Requisitos
- Windows y Python 3.14 (`py -3.14`).
- Ollama **0.40.19** (versión con la que se ha probado; `ollama --version`) y el modelo `qwen3:4b-instruct`.
- Dependencias de `requirements.txt` (versiones fijadas).

## Arranque desde cero en Windows (PowerShell)
1. **Instalar Ollama** desde https://ollama.com/download y comprobar `ollama --version`.
2. **Descargar el modelo:**
   ```powershell
   ollama pull qwen3:4b-instruct
   ```
3. **Instalar Python 3.14** y comprobar `py -3.14 --version`.
4. **Abrir la terminal DENTRO de la carpeta del proyecto** (la que contiene `README.md` y la carpeta `app/`). Si la abres en otra carpeta, los comandos siguientes fallan.
   - **Forma fácil:** en el Explorador de archivos entra en la carpeta del proyecto, haz clic derecho en un hueco vacío y elige **«Abrir en Terminal»**.
   - **Alternativa:** abre PowerShell y entra con `cd`, por ejemplo:
     ```powershell
     cd C:\Users\<usuario>\nota-en-claro-main
     ```
   - **Cuidado con el zip de GitHub:** se descomprime como `nota-en-claro-main` y a veces deja una carpeta dentro de otra con el mismo nombre. Entra hasta la carpeta interior, la que tiene `README.md` y `app/` dentro (compruébalo con `dir`).
   - **Descomprime fuera de OneDrive** (por ejemplo en `C:\Users\<usuario>`): OneDrive intentaría sincronizar los miles de ficheros del entorno virtual y todo iría lento o fallaría.
5. **Crear el entorno virtual y activarlo:**
   ```powershell
   py -3.14 -m venv .venv
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .venv\Scripts\Activate.ps1
   ```
   `Set-ExecutionPolicy -Scope Process` solo afecta a esa ventana de la terminal (al cerrarla se olvida) y evita el error «la ejecución de scripts está deshabilitada en este sistema» al activar. Si abres otra terminal, repite los dos últimos comandos. Sabrás que el entorno está activo porque la línea empieza por `(.venv)`.
6. **Instalar dependencias:**
   ```powershell
   pip install -r requirements.txt
   ```
7. **Lanzar la app** (un solo comando, desde la raíz del proyecto y con el entorno activado). Comprueba que Ollama responde y que `qwen3:4b-instruct` está descargado (si no, dice qué hacer), construye el índice en `data/indice/` si falta (la primera vez descarga el encoder) y abre la interfaz de Streamlit:
   ```powershell
   python -m app.app
   ```
   **La primera pregunta tarda más** (hasta unos 3 minutos) porque Ollama carga el modelo en memoria; es normal, no está colgada. Las siguientes van más rápido.

   Opcional, prueba mínima por consola: `python eval/prueba_minima.py --id P01`.

## La interfaz
Tres secciones en una barra con aspecto de pestañas: **Mis notas**, **Mis datos** y **Chat** (se abre en «Chat»).
- **Mis notas:** tabla de notas, gráfico y «¿Qué nota necesito?».
- **Mis datos:** datos de contacto para el correo al orientador.
- **Chat:** dudas de normativa, cálculo de nota, plan de estudio, informe y correo. El plan y el borrador esperan tu confirmación aquí.

Barra lateral: estado de Google y «Crear mi hoja de notas»; selector «¿Con qué notas calculo?» con **«Hoja de Google»** o **«Simulación a mano»**; «Mi horario de estudio» y «Mi PAU» (fecha del primer examen, con cuenta atrás). El plan de estudio y el informe usan siempre la hoja de Google; la simulación a mano solo sirve para probar escenarios del cálculo de nota.

## Usar la parte de Google
La app de OAuth está en **modo prueba**: solo pueden autorizarla los **usuarios de prueba** que figuren en el proyecto de Google, y el token caduca a los **7 días** (hay que volver a autorizar antes de la entrega y de la defensa).

- **Profesor/a:** le añadiremos como usuario de prueba y le enviaremos `credentials.json` por un canal privado (nunca por git; está en `.gitignore`).
- **Sin Google** funcionan igualmente la normativa y la calculadora de nota de admisión con las notas introducidas a mano (barra lateral → «Simulación a mano»; la tabla se rellena en «Mis notas»).

Pasos con Google:
1. Copia `.env.example` a `.env`. Los datos del orientador son de cada estudiante y se escriben en la app («Mis datos») o en la pestaña «Datos» de la hoja «Mis notas»; las variables `ORIENTADOR_EMAIL`, `NOMBRE_ESTUDIANTE` y `NOMBRE_ORIENTADOR` de `.env` son solo el valor por defecto de una demo.
2. Deja `credentials.json` (cliente OAuth de escritorio) en la raíz. En el proyecto de Google deben estar activadas las APIs de Drive, Sheets, Calendar y Gmail.
3. Autoriza (abre el navegador; una vez por plataforma, con la cuenta demo):
   ```powershell
   python -m app.mcp_servers.autorizar
   ```
   Se guardan `token_drive.json`, `token_calendar.json` y `token_gmail.json` (fuera de git). Si algo falla con «autorización caducada», repite este paso.
4. Lanza la app (`python -m app.app`); el arranque avisa de lo que falte. Pulsa «Crear mi hoja de notas» en la barra lateral.

Permisos pedidos (mínimos): Drive `drive.file`; Calendar `calendar.app.created` y `calendar.events.freebusy`; Gmail `gmail.readonly` y `gmail.compose`. El correo nunca se envía sin pulsar «Enviar al orientador» en la interfaz.

Pruebas sin Google ni Ollama: `python -m pytest -q`.

## Seguridad
- **Nunca se sube a git:** `.env`, `credentials.json`, `token_*.json` y `estado/` (además de `.venv/`, `logs/`, `data/indice/`, los PDF y `caso3_referencia/`); todo ello está en `.gitignore`. Se sube `.env.example`, sin valores reales.
- **Las credenciales las guardan los servidores MCP** (`app/mcp_servers/`), que leen `credentials.json` y los tokens. El modelo solo ve los nombres y resultados de las herramientas, nunca credenciales ni tokens.
- **El modelo no puede enviar correos:** `enviar_borrador` no está entre las herramientas que recibe; solo la llama la interfaz cuando el estudiante pulsa «Enviar al orientador», y el servidor la rechaza si el destinatario no coincide con el del borrador. Gmail se pide sin `gmail.modify`: no se puede borrar ni mover correo.
- **El modelo no puede borrar nada:** no existe ninguna herramienta para borrar ni compartir en Drive y lo no previsto está prohibido (`app/agentes/permisos.py`). Lo único que se borra son los eventos del calendario «Nota en Claro · Estudio» al pulsar «Sustituir mi plan», nunca el calendario principal.
- Lo que se lee de Drive y Gmail se trata como dato no fiable (se delimita y, tras leerlo, cualquier acción que saque algo de la cuenta exige confirmación).

## Problemas frecuentes
- **Ollama no está abierto:** el arranque lo detecta y lo dice. Ábrelo desde el menú Inicio o ejecuta `ollama serve`; si no está instalado, instálalo; comprueba con `ollama list` y vuelve a lanzar `python -m app.app`.
- **Falta el modelo:** `ollama pull qwen3:4b-instruct`.
- **«La ejecución de scripts está deshabilitada en este sistema»** al activar el entorno (`Activate.ps1`): ejecuta antes `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` y vuelve a activar. Solo afecta a esa ventana de la terminal.
- **Los comandos no encuentran `requirements.txt` o `app/`:** la terminal no está en la carpeta del proyecto (la que contiene `README.md` y `app/`). Ábrela allí con clic derecho → «Abrir en Terminal» o con `cd`; ojo con la carpeta doble `nota-en-claro-main\nota-en-claro-main`.
- **Todo va muy lento o falla al instalar:** el proyecto está dentro de OneDrive. Muévelo fuera (por ejemplo a `C:\Users\<usuario>`) y vuelve a crear el entorno.
- **La primera pregunta tarda hasta unos 3 minutos:** es normal, Ollama está cargando el modelo en memoria.
- **`ModuleNotFoundError`:** has ejecutado desde otra carpeta o sin el entorno. Colócate en la raíz del proyecto, activa el entorno (`.venv\Scripts\Activate.ps1`) y lanza `python -m app.app` desde ahí.
- **Autorización de Google caducada** (el token caduca a los 7 días en modo prueba): repite `python -m app.mcp_servers.autorizar`.

## ¿Por qué no hay entrenamiento (train.py)?
No ajustamos pesos (no hay fine-tuning) porque al modelo le falta **información**, no **estilo**: no conoce la normativa de la PAU de Madrid ni sus plazos, y eso se resuelve dándole los textos en el momento de responder, es decir, con RAG (según el árbol de decisión del tema B: falta conocimiento → RAG; falta forma o estilo → ajuste). La «fase que se hace una vez» es la **ingesta** (trocear, embeber, indexar), y la hace la app al arrancar si el índice falta o cambió el corpus (huella en `data/indice/meta.json`); después solo se carga de disco.

## Reproducibilidad
Semilla 42 en random, numpy y torch; `seed=42`, `temperature=0`, `num_predict` y `think=False` en cada llamada a Ollama. Ver la salvedad medida en `docs/decisiones.md` (la primera ejecución con el modelo en frío dio una respuesta distinta a las siguientes).

## Cifras medidas
Todas, con `qwen3:4b-instruct`, en un portátil sin GPU. Cada petición pasa por el coordinador y el trabajador reales, con Google simulado, semilla 42, `temperature` 0, 3 frases distintas por tipo. Media (mín–máx) por petición. **Fuente: `docs/consumo_tokens.md`, «Medida 1» (script `eval/medir_consumo.py`; datos en `eval/salidas/consumo/`).**

| Tipo de petición | llamadas al modelo | tokens de entrada | tokens de salida | segundos |
|---|---|---|---|---|
| Duda de normativa | 2,0 | 2080 (1966–2171) | 155 (27–319) | 87,6 (66,2–120,2) |
| Cálculo de nota | 1,0 | 228 (223–231) | 21 (21–21) | 2,9 (2,6–3,3) |
| Plan de estudio | 3,7 (3,0–4,0) | 3628 (2540–4181) | 361 (262–410) | 83,4 (58,7–107,7) |
| Informe | 3,0 | 1354 (1351–1357) | 252 (214–297) | 44,8 (40,5–47,3) |
| Borrador de correo | 3,0 | 1382 (1378–1384) | 170 (161–174) | 27,9 (23,7–36,1) |

- Índice: 256 fragmentos; construir 100,7 s (incluye la descarga del encoder) y cargar de disco 0,02 s (medido, primera ejecución; `docs/decisiones.md`, primera decisión del índice).
- Evaluación de las 25 preguntas del RAG con `qwen3:4b-instruct`, reordenador y k = 3: 16/25 correctas, abstiene 5/5 en las sin respuesta, 3/20 abstenciones indebidas (medido; `eval/resultados.md`).
- Acierto del coordinador con frases nuevas: 13/15 en la primera tanda; muestra pequeña, no es una tasa fiable (`docs/consumo_tokens.md`).
- Los tiempos varían con la carga del equipo y con la caché del modelo; son los de esa tanda, no una garantía.

## Estructura
```
app/
  app.py             arranque (comprueba Ollama y el modelo, construye el índice, lanza Streamlit)
  interfaz.py        interfaz Streamlit (Mis notas · Mis datos · Chat)
  panel_notas.py, tabla_notas.py, contacto.py, cuenta_atras.py, peticiones.py, servicios.py   piezas de la interfaz
  static/fuentes/    tipografías de la interfaz (licencia OFL)
  rag/               RAG: corpus, troceado, índice, recuperación, prompt, generador, citas (verificador), pipeline
  agentes/           coordinador, acciones, nota_admision, nota_necesaria, plan, plan_calendario, permisos, verificador, puente_mcp, traza, errores_modelo
  mcp_servers/       servidores MCP de Drive, Calendar y Gmail, comun.py y autorizar.py
data/                manifiesto.csv, texto/ (20 documentos en texto), eval/ (preguntas e intenciones); el índice (data/indice/) se genera y no se sube
eval/                scripts de evaluación y medida, resultados.md y salidas/
tests/               pruebas con pytest (sin Google ni Ollama)
docs/                decisiones.md, prompts.md, consumo_tokens.md, modelo_financiero.xlsx, plan_mejoras_28nov.md
.streamlit/          configuración de Streamlit
CLAUDE.md            reglas del proyecto
```
`caso3_referencia/` es solo de consulta y no se sube a git.
