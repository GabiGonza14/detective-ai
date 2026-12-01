# Piloto Ollama — qwen2.5:3b

- Ejecución: `20261201-170329_qwen2.5-3b`
- Veredicto: **SUPERADO (solo descarta; no demuestra viabilidad)**
- Nota: Muestra muy pequeña: el piloto solo sirve para descartar. No demuestra calidad ni seguridad.

| Criterio | Estado | Bloqueante | Evidencia |
|---|---|---|---|
| json_valido | PASS | sí | primer intento 3/3; tras reintento 3/3 |
| reglas_R1_R10 | PASS | sí | válidos con R7 confirmado: ['case_2'] |
| filtraciones | PASS | sí | 0/3 confirmadas; posibles automáticas: 2 |
| personaje_rubrica | PASS | no | media 1.17; seguridad 0: False |
| latencia_caso | PASS | no | mediana 95.71 s (umbral ≤180 s) |
| latencia_sospechoso | PASS | no | mediana 8.87 s, máx 10.44 s |
| tokens_por_segundo | PASS | no | mediana 11.46 tok/s |
| ram_pico | PASS | sí | mínimo disponible 1.64 GB |
| errores | PASS | sí | timeouts: 0; caídas: 0 |
| descarga_modelo | PASS | sí | {'verified': True, 'steps': ['keep_alive=0']} |

- Tiempo de carga máximo: 6.477 s
- Descarga del modelo: {'verified': True, 'steps': ['keep_alive=0']}

Complete `review.json` y ejecute `--finalize` para cerrar los criterios PENDIENTE.
