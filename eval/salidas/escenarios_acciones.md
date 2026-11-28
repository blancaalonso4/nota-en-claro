# Escenarios del agente de acciones (2026-11-28)

Modelo `qwen3:4b-instruct`, seed 42, temperature 0.0, num_predict 600, think False. Windows-11-10.0.26200-SP0, CPU sin GPU.
Cifras **medidas**: tokens (los reporta Ollama por llamada), segundos (reloj, `time.perf_counter`), vueltas (llamadas al modelo). Herramientas de Google simuladas.

| Escenario | vueltas | herramientas (en orden) | eventos | repetidas el mismo día | rechazos del verificador | tokens entrada | tokens salida | s total | resultado |
|---|---|---|---|---|---|---|---|---|---|
| plan, Física floja (5,0) | 3 | leer_notas → huecos_libres | 4 | 0 | 1 | [849, 1417, 1594] | [66, 123, 123] | 85.92 | {'Física': 2, 'Matemáticas II': 0, 'Química': 1, 'Inglés': 0, 'Lengua': 0, 'Historia': 1} |
| plan, Historia floja (4,5) | 4 | leer_notas → huecos_libres | 2 | 0 | 2 | [849, 1404, 1554, 1704] | [66, 97, 97, 72] | 79.58 | {'Física': 0, 'Matemáticas II': 0, 'Química': 1, 'Inglés': 0, 'Lengua': 0, 'Historia': 1} |
| plan, calendario lleno | 2 | leer_notas → huecos_libres | 0 | 0 | 0 | [849, 1234] | [66, 30] | 25.23 | No hay huecos libres en el rango de fechas indicado, por lo  |
