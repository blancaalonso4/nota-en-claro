# Escenarios del agente de acciones (2026-11-28)

Modelo `qwen3:4b-instruct`, seed 42, temperature 0.0, num_predict 600, think False. Windows-11-10.0.26200-SP0, CPU sin GPU.
Cifras **medidas**: tokens (los reporta Ollama por llamada), segundos (reloj, `time.perf_counter`), vueltas (llamadas al modelo). Herramientas de Google simuladas.

| Escenario | vueltas | herramientas (en orden) | eventos | repetidas el mismo día | rechazos del verificador | tokens entrada | tokens salida | s total | resultado |
|---|---|---|---|---|---|---|---|---|---|
| plan, Física floja (5,0) | 3 | leer_notas → huecos_libres | 4 | 0 | 1 | [838, 1406, 1583] | [66, 123, 123] | 72.95 | {'Física': 2, 'Matemáticas II': 0, 'Química': 1, 'Inglés': 0, 'Lengua': 0, 'Historia': 1} |
| plan, Historia floja (4,5) | 3 | leer_notas → huecos_libres | 3 | 0 | 1 | [838, 1393, 1568] | [66, 122, 97] | 67.74 | {'Física': 0, 'Matemáticas II': 0, 'Química': 1, 'Inglés': 0, 'Lengua': 0, 'Historia': 2} |
| plan, calendario lleno | 2 | leer_notas → huecos_libres | 0 | 0 | 0 | [838, 1223] | [66, 30] | 26.43 | No hay huecos libres en el rango de fechas indicado, por lo  |
