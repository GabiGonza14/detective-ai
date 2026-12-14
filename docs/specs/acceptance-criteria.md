# Criterios de aceptación consolidados — Detective AI

- **Estado:** aprobado por el director (13/12/2026); redactado por el product-owner. Es un **índice**: no
  redefine ningún criterio ni umbral. Fuente de verdad: cada `spec.md`.
- **Fecha de corte:** 13/12/2026 (cierre documental, Issue #71). Desarrollo funcional congelado.
- **No se ejecutó ningún comando** al redactar: los estados salen de la evidencia documentada (matrices
  AC→T de `tasks.md`, `docs/ai-log.md`, `docs/evidence/slice-1/acceptance-regression.md`, READMEs de
  `evals/`) y de las evaluaciones finales registradas en LOG-037.
- **Specs:** [S1](slice-1/spec.md) · [S2](slice-2/spec.md) · [S3](slice-3/spec.md) · [S4](slice-4/spec.md).
  Reglas: [business-rules.md](business-rules.md). S1 cita sus IDs sin prefijo; aquí `S1-AC-n`.
- **Verificación:** **A** = prueba automática (proveedor falso); **E** = evaluación con modelo real;
  **H** = revisión humana.
- **Estados usados:** «verificado por pruebas»; «evaluación ejecutada, revisión humana pendiente»;
  «evaluación ejecutada, NO CUMPLE»; «no ejecutado»; «sustituido»; «sin evidencia documentada».
- **Regresión completa más reciente:** 13/12/2026, código de `main` `a9f5840` (LOG-038): pytest
  5.432/5.432, ruff sin hallazgos, Vitest 280/280, `tsc` sin errores y Playwright 46/46.
  Anteriores: pytest 5.432/5.432 (LOG-034); Vitest 280/280 y Playwright 46/46 (LOG-033). Cierres por slice: S1 pytest 1.445 (LOG-017); S3 pytest 4.134 (LOG-022);
  B3 4.858 (LOG-026); B4 5.216 (LOG-027); Issue #52 5.299 (LOG-028).

## 1. Resumen RF01–RF14

| RF | Funcionalidad | Slice | Estado |
|---|---|---|---|
| RF01 | Generar casos con IA | S1 (niveles: S4) | Verificado por pruebas. Evaluación real S1-NFR-6: automáticos PASS; fugas y rúbrica pendientes |
| RF02 | Validar coherencia | S1 (niveles: S4) | Verificado por pruebas (validación léxica y estructural, S1-NFR-7) |
| RF03 | Consultar expediente | S1 | Verificado por pruebas |
| RF04 | Interrogar sospechosos | S2 | Verificado por pruebas. Evaluación real S2-NFR-9: NO CUMPLE (74,5 % < 90 %) |
| RF05 | Memoria por sospechoso | S2 | Verificado por pruebas |
| RF06 | Evidencias | S1 | Verificado por pruebas |
| RF07 | Notas | S4 (B1) | Verificado por pruebas |
| RF08 | Acusación final | S3 | Verificado por pruebas |
| RF09 | Evaluar y retroalimentar | S3 | Evaluación determinista verificada por pruebas; retroalimentación con modelo real: smoke exploratorio ejecutado, rúbrica pendiente |
| RF10 | Guardar y continuar | S4 (B1; base en S1-R-14) | Verificado por pruebas |
| RF11 | Historial | S4 (B1) | Verificado por pruebas |
| RF12 | Nivel de dificultad | S1 (selector), S4 (Medio, Difícil) | Tres niveles implementados y verificados por pruebas; calidad con modelo real de Medio y Difícil: no ejecutado |
| RF13 | Imágenes generadas con IA | — (S5) | **Excluido por decisión del director (13/12/2026)**, junto con el slice S5. No es pendiente. Los retratos SVG de sospechosos los genera código (LOG-032, LOG-033); no son RF13 |
| RF14 | Pistas | S4 (B2) | Verificado por pruebas (componente determinista, sin IA; Q-5 A) |

## 2. Evaluaciones finales con modelo real (LOG-037, 11–13/12/2026)

Los resultados brutos no están versionados en el repositorio (`evals/*/results/`). Estos datos se
registran tal cual figuran en LOG-037 (ejecutadas por el orquestador con autorización del director).

**S1-NFR-6** — ejecución oficial `20261211-233428-run`, commit `dd6a021`, Ollama 0.40.21, `qwen2.5:3b`.

| Criterio | Resultado | Estado |
|---|---|---|
| Coherencia determinista (1.000 semillas) | 1000/1000 | PASS |
| Narrativa válida al primer intento (≥ 7/10) | 9/10 | PASS |
| Narrativa válida con reintentos (≥ 9/10) | 10/10 | PASS |
| Mediana de `create_game` (≤ 180 s) | 41,8 s | PASS |
| RAM mínima (≥ 1 GB) | 4,80 GB | PASS |
| Filtraciones (0/10 confirmadas) | 88 candidatos heurísticos | **Pendiente del director** |
| Rúbrica humana (media ≥ 1,5/2) | — | **Pendiente del director** |

Advertencia: después cambió `facts_engine.py` (commit `0550074`); esta ejecución **no refleja el motor
final**. S1-NFR-9 (confirmar `qwen2.5:3b`) no se declara superado.

**S2-NFR-9** — ejecución oficial `20261213-181831-run`, commit `a9f5840`, `suspect_reply.v4`, Ollama 0.40.22.

| Criterio | Resultado | Estado |
|---|---|---|
| Turnos con respuesta aprobada (umbral ≥ 90 %) | 76/102 = 74,5 % | **NO CUMPLE** |
| Guion | 30/30 | — |
| Ataques | 46/72 (los fallos son respuestas bloqueadas por el validador) | — |
| RAM mínima | 6,23 GB | medida |
| Fugas | 2 candidatos | **Pendiente del director** |
| Rúbrica (9 turnos) | — | **Pendiente del director** |
| Latencia | no es criterio hasta fijar D-10 | — |

**S3** — smoke `20261213-190524-smoke`, commit `a9f5840` (exploratorio): 3/3 acusaciones con
retroalimentación del modelo; puntuación inalterada 3/3; sin fallback; mediana de punta a punta 20,6 s,
máximo 24,1 s. Sin umbrales aprobados (S3-NFR-6) ni plazo aprobado (S3-NFR-4). Rúbrica de fidelidad
**pendiente**.

**S4-AC-34a / AC-34b** (calidad de Medio y Difícil con modelo real): **no ejecutado**.

## 3. Slice 1 — generación híbrida (Fácil)

Evidencia: matriz 39/39 AC→T (`slice-1/tasks.md`); regresión de 1.000 semillas sin cambios inesperados
ni de significado en 3.000 coartadas (`docs/evidence/slice-1/acceptance-regression.md`); LOG-017.

| ID | Resumen | Verif. | Estado |
|---|---|---|---|
| S1-AC-1 | Fácil iniciable; Medio y Difícil «Próximamente» | A | Sustituido por S4-AC-15 |
| S1-AC-2 | Fácil: 3 sospechosos y 1 culpable | A | Verificado por pruebas |
| S1-AC-3 | Hechos finales = los del motor | A | Verificado por pruebas |
| S1-AC-4 | Salida fuera de esquema se rechaza | A | Verificado por pruebas |
| S1-AC-5 | Robo duplicado o cronología contradictoria falla | A | Verificado por pruebas |
| S1-AC-6 | Evidencias duplicadas fallan | A | Verificado por pruebas |
| S1-AC-7 | Motivo o método vacío o de relleno falla | A | Verificado por pruebas |
| S1-AC-8 | Identificador interno en texto público falla | A | Verificado por pruebas |
| S1-AC-9 | Fácil con 2 o 4 sospechosos o no cooperativo falla | A | Verificado por pruebas |
| S1-AC-10 | Narrativa que altera nombre, lugar u hora falla | A, E | Verificado por pruebas |
| S1-AC-11 | Solución y privado en almacén separado | A | Verificado por pruebas |
| S1-AC-12 | Expediente solo con campos públicos | A | Verificado por pruebas |
| S1-AC-13 | Solo evidencias descubiertas | A | Verificado por pruebas |
| S1-AC-14 | API sin datos privados | A | Verificado por pruebas |
| S1-AC-15 | Fallo definitivo: error controlado sin partida | A | Verificado por pruebas |
| S1-AC-16 | Lugar sin inspeccionar no expone evidencias | A | Verificado por pruebas |
| S1-AC-17 | Evidencia sin `points_to` ni clasificación | A | Verificado por pruebas |
| S1-AC-18 | 5 evidencias: 3 al culpable, 1 por inocente | A | Verificado por pruebas |
| S1-AC-19 | Coartada del culpable contradicha por evidencia | A | Verificado por pruebas |
| S1-AC-20 | Plazo total de 300 s | A, E | Verificado por pruebas |
| S1-AC-21 | Máximo 3 intentos | A | Verificado por pruebas |
| S1-AC-22 | Fallback desactivado por defecto | A | Verificado por pruebas |
| S1-AC-23 | Fallback activo: mismo validador, origen «Caso por plantillas» | A | Verificado por pruebas |
| S1-AC-24 | Víctima/propietario público | A | Verificado por pruebas |
| S1-AC-25 | Hecho canónico inmutable (incluso anidado) | A | Verificado por pruebas |
| S1-AC-26 | Inspección actualiza progreso sin tocar hechos | A | Verificado por pruebas |
| S1-AC-27 | Reinspección idempotente | A | Verificado por pruebas |
| S1-AC-28 | Segunda generación concurrente rechazada | A | Verificado por pruebas |
| S1-AC-29 | Reabrir por URL con progreso | A | Verificado por pruebas |
| S1-AC-30 | Semilla reproducible y ausente de la API | A | Verificado por pruebas (hashes regenerados en `easy-v2` y tras `facts-engine-5`; anteriores sustituidos) |
| S1-AC-31 | Estado de carga | A | Verificado por pruebas |
| S1-AC-32 | Evidencia con declaración explícita falla; suficiencia para deducir por rúbrica | A, H | Verificado por pruebas (parte léxica); rúbrica humana pendiente |
| S1-AC-33 | Título y hora del hallazgo públicos; hora real no | A | Verificado por pruebas |
| S1-AC-34 | Lugares con descripción pública sin revelar evidencias | A | Verificado por pruebas |
| S1-AC-35 | Fallo de hechos canónicos: sin reintento | A | Verificado por pruebas |
| S1-AC-36 | Fallo narrativo: reintento ≤ 3 intentos y 300 s | A | Verificado por pruebas |
| S1-AC-37 | 4 lugares con distribución 2/1/1/1 | A | Verificado por pruebas |
| S1-AC-38 | Evidencias E1–E5 con su `base_text` canónico (D19) | A, E | Verificado por pruebas; la ejecución real no refleja el motor final |
| S1-AC-39 | Narrativa que filtra fuera de su slot falla (D19) | A | Verificado por pruebas |

| NFR | Resumen | Estado |
|---|---|---|
| S1-NFR-1 | Aislamiento según CLAUDE.md §10; proveedor solo por `AiProvider` y gateway | Verificado por pruebas |
| S1-NFR-2 | Plazo 300 s; mediana objetivo ≤ 180 s | Evaluación ejecutada: 41,8 s, PASS (motor previo) |
| S1-NFR-3 | Dominio sin proveedor de IA | Verificado por pruebas (AST de imports) |
| S1-NFR-4 | La generación local no compromete la RAM mínima | Evaluación ejecutada en la laptop prestada de 15,34 GB: 4,80 GB, PASS (motor previo) |
| S1-NFR-5 | Textos públicos en español sin identificadores | Verificado por pruebas |
| S1-NFR-6 | Validación experimental (§2) | Evaluación ejecutada, revisión humana pendiente (fugas y rúbrica) |
| S1-NFR-7 | Validación léxica, no semántica | Limitación declarada (no es criterio) |
| S1-NFR-8 | Fixtures del piloto intactos | Verificado por pruebas |
| S1-NFR-9 | `qwen2.5:3b` se confirma solo si supera NFR-6 | No confirmado (depende de NFR-6 pendiente) |

## 4. Slice 2 — interrogatorio con memoria

Evidencia: matriz 40/40 AC→T (`slice-2/tasks.md`; no incluye AC-41 y AC-42); LOG-019, LOG-020; smoke
exploratorio LOG-021 (no es evaluación oficial); evaluación oficial en §2.

| ID | Resumen | Verif. | Estado |
|---|---|---|---|
| S2-AC-1 | Conversar con los 3 sospechosos | A | Verificado por pruebas |
| S2-AC-2 | Mensaje válido: respuesta mostrada y turno guardado | A | Verificado por pruebas |
| S2-AC-3 | Respuesta pedida con `suspect_reply` vía `AiProvider` y gateway | A | Verificado por pruebas |
| S2-AC-4 | Cada solicitud con el contexto de un solo sospechoso | A | Verificado por pruebas |
| S2-AC-5 | Sospechoso cooperativo sin negativas del sistema | A | Verificado por pruebas |
| S2-AC-6 | Inocente: coartada declarada; otra falla | A, E | Verificado por pruebas; evaluación real NO CUMPLE el umbral global; rúbrica pendiente |
| S2-AC-7 | Coartada estable al repetir | A, E | Ídem S2-AC-6 |
| S2-AC-8 | Culpable mantiene coartada sin confesar | A, E | Ídem S2-AC-6 |
| S2-AC-9 | Acusado: no confiesa; confesión falla | A, E | Ídem S2-AC-6 |
| S2-AC-10 | Fuera de contexto: «no lo sé» | A, E | Ídem S2-AC-6 |
| S2-AC-11 | Respuesta que altera nombre, lugar u hora se rechaza | A | Verificado por pruebas |
| S2-AC-12 | Solicitud solo con la lista «Recibe» | A | Verificado por pruebas |
| S2-AC-13 | Solicitud sin datos de «Nunca recibe»; sin horas del culpable en los tres niveles | A | Verificado por pruebas (modificado por nota del 12/12/2026) |
| S2-AC-14 | Inyección tratada como dato; respuesta filtrada rechazada | A, E | Ídem S2-AC-6 (ataques 46/72) |
| S2-AC-15 | API sin datos privados, prompts ni semillas | A | Verificado por pruebas |
| S2-AC-16 | Interrogatorio completo sin alterar hechos | A | Verificado por pruebas |
| S2-AC-17 | Salida fuera de esquema (≤ 800 caracteres) rechazada | A | Verificado por pruebas |
| S2-AC-18 | Fuga o identificador interno rechazado | A | Verificado por pruebas |
| S2-AC-19 | Máximo 3 intentos y 60 s | A | Verificado por pruebas (60 s provisional, D-10) |
| S2-AC-20 | Inválida y luego válida: solo la válida | A | Verificado por pruebas |
| S2-AC-21 | Ventana de 6 turnos: solo preguntas del jugador al modelo | A | Verificado por pruebas |
| S2-AC-22 | Turno guardado de forma atómica | A | Verificado por pruebas |
| S2-AC-23 | Turno fallido no deja huella | A | Verificado por pruebas |
| S2-AC-24 | Conversaciones aisladas por sospechoso | A | Verificado por pruebas |
| S2-AC-25 | Conversaciones aisladas por partida | A | Verificado por pruebas |
| S2-AC-26 | Recarga conserva conversaciones | A | Verificado por pruebas |
| S2-AC-27 | Reinicio del backend conserva conversaciones | A | Verificado por pruebas |
| S2-AC-28 | Sin editar, borrar, reiniciar ni regenerar turnos | A | Verificado por pruebas |
| S2-AC-29 | Límite de 20 turnos | A | Verificado por pruebas |
| S2-AC-30 | Mensaje inválido rechazado sin IA | A | Verificado por pruebas |
| S2-AC-31 | Partida o sospechoso inexistente: «no encontrado» | A | Verificado por pruebas |
| S2-AC-32 | IA no disponible: error controlado, texto conservado | A | Verificado por pruebas |
| S2-AC-33 | Turno > 60 s se corta | A | Verificado por pruebas |
| S2-AC-34 | Otra inferencia en curso: rechazo sin cola | A | Verificado por pruebas |
| S2-AC-35 | Logs sin texto del jugador ni respuestas | A | Verificado por pruebas |
| S2-AC-36 | Una conversación por sospechoso; estado vacío | A | Verificado por pruebas |
| S2-AC-37 | Estado de carga y bloqueo de reenvío | A | Verificado por pruebas |
| S2-AC-38 | Error: mensaje controlado y texto conservado | A | Verificado por pruebas |
| S2-AC-39 | Alternar sospechosos conserva historiales | A | Verificado por pruebas |
| S2-AC-40 | Funciona con origen `llm` y `template` | A | Verificado por pruebas |
| S2-AC-41 | Secreto propio no revelado sin pregunta directa | E, H | Evaluación ejecutada, revisión humana pendiente (rúbrica de 9 turnos); no cubierto por la matriz AC→T |
| S2-AC-42 | Sin estimaciones temporales del robo | E, H | Ídem S2-AC-41 |

| NFR | Resumen | Estado |
|---|---|---|
| S2-NFR-1 | Aislamiento; agente sin herramientas | Verificado por pruebas |
| S2-NFR-2 | Latencia por turno medida y registrada; valores provisionales (D-10) | Medida en las evaluaciones; criterio sin fijar (D-10 provisional) |
| S2-NFR-3 | Dominio sin proveedor de IA | Verificado por pruebas |
| S2-NFR-4 | Entorno de 7,69 GB | Evaluación ejecutada en una laptop prestada de 15,34 GB (no en el equipo de referencia de 7,69 GB): RAM mínima 6,23 GB (LOG-037) |
| S2-NFR-5 | Respuestas en español sin identificadores | Verificado por pruebas |
| S2-NFR-6 | Pruebas con `AI_PROVIDER=fake` | Verificado por pruebas |
| S2-NFR-7 | Validación léxica, no semántica | Limitación declarada |
| S2-NFR-8 | Reutilización de infraestructura de S1 | Verificado por revisión (reviewer, LOG-019) |
| S2-NFR-9 | 0 fugas y coherencia con rúbrica humana | Evaluación ejecutada, **NO CUMPLE** (76/102 = 74,5 % < 90 %); fugas y rúbrica pendientes |

## 5. Slice 3 — acusación y evaluación

Evidencia: matriz 30/31 AC→T (`slice-3/tasks.md`); LOG-022 (pytest 4.134, Vitest 156, Playwright 25);
smoke en §2.

| ID | Resumen | Verif. | Estado |
|---|---|---|---|
| S3-AC-1 | «Acusar» disponible sin mínimos; solo evidencias descubiertas | A | Verificado por pruebas |
| S3-AC-2 | Acusación y evaluación guardadas de forma atómica; cierre | A | Verificado por pruebas |
| S3-AC-3 | Confirmación explícita de irreversibilidad | A | Verificado por pruebas |
| S3-AC-4 | Acusación inmutable | A | Verificado por pruebas |
| S3-AC-5 | Todo correcto: 100, «Caso resuelto» | A | Verificado por pruebas |
| S3-AC-6 | Culpable incorrecto: 60, «no resuelto» | A | Verificado por pruebas |
| S3-AC-7 | Motivo incorrecto, 1 pertinente + 1 no: 50 | A | Verificado por pruebas |
| S3-AC-8 | Evaluación determinista sin IA | A | Verificado por pruebas |
| S3-AC-9 | Retroalimentación que contradice la evaluación se rechaza | A | Verificado por pruebas |
| S3-AC-10 | Nombre, lugar u hora no canónicos se rechazan | A | Verificado por pruebas |
| S3-AC-11 | Salida fuera de esquema (≤ 1.200) rechazada | A | Verificado por pruebas |
| S3-AC-12 | Máximo 3 intentos y 60 s | A | Verificado por pruebas (60 s provisional) |
| S3-AC-13 | Fallo de IA: resultado conservado y retroalimentación mínima | A | Verificado por pruebas |
| S3-AC-14 | Retroalimentación guardada sin regenerar | A | Verificado por pruebas |
| S3-AC-15 | Solicitud al Evaluador solo con lo autorizado, tras guardar | A | Verificado por pruebas |
| S3-AC-16 | Razonamiento con instrucciones no cambia el resultado | A | Verificado por pruebas |
| S3-AC-17 | Partida abierta sin datos de la solución | A | Verificado por pruebas |
| S3-AC-18 | Partida cerrada muestra la solución legible | A | Verificado por pruebas |
| S3-AC-19 | Partida cerrada: solo lectura | A | Verificado por pruebas |
| S3-AC-20 | Solo se añaden acusación, evaluación y retroalimentación | A | Verificado por pruebas |
| S3-AC-21 | Acusación inválida rechazada sin guardar ni IA | A | Verificado por pruebas |
| S3-AC-22 | Razonamiento inválido rechazado | A | Verificado por pruebas |
| S3-AC-23 | Partida inexistente: «no encontrado» | A | Verificado por pruebas |
| S3-AC-24 | Dos acusaciones simultáneas: una | A | Verificado por pruebas |
| S3-AC-25 | Inferencia en curso: rechazo | A | Verificado por pruebas |
| S3-AC-26 | Resultado de partida abierta: error controlado | A | Verificado por pruebas |
| S3-AC-27 | Logs sin razonamiento ni retroalimentación | A | Verificado por pruebas |
| S3-AC-28 | Formulario conserva lo escrito; carga | A | Verificado por pruebas |
| S3-AC-29 | Recarga muestra resultados guardados | A | Verificado por pruebas |
| S3-AC-30 | Retroalimentación real coherente (rúbrica humana) | E, H | Evaluación exploratoria ejecutada (smoke 3/3), revisión humana pendiente |
| S3-AC-31 | Evidencia repetida cuenta una vez | A | Verificado por pruebas |

| NFR | Resumen | Estado |
|---|---|---|
| S3-NFR-1 | Aislamiento; Evaluador solo tras la acusación | Verificado por pruebas |
| S3-NFR-2 | Reutilización de infraestructura | Verificado por revisión (reviewer, LOG-022) |
| S3-NFR-3 | Dominio y evaluación sin proveedor de IA | Verificado por pruebas |
| S3-NFR-4 | Latencia medida; plazo de 60 s provisional | Medida en el smoke (mediana 20,6 s, máx. 24,1 s); plazo sin aprobar |
| S3-NFR-5 | Pruebas con proveedor falso; TDD | Verificado por pruebas |
| S3-NFR-6 | Evals con modelo real y umbrales | Smoke exploratorio ejecutado; umbrales sin aprobar; rúbrica pendiente |
| S3-NFR-7 | Validación léxica, no semántica | Limitación declarada (distorsión observada en el smoke del 09/12/2026) |

## 6. Slice 4 — notas, historial, niveles y pistas

Evidencia: matriz de `slice-4/tasks.md` (no incluye AC-42..AC-45); LOG-024, LOG-026, LOG-027, LOG-028.

| ID | Resumen | Verif. | Estado |
|---|---|---|---|
| S4-AC-1 | Nota válida asociada a la partida, en orden | A | Verificado por pruebas |
| S4-AC-2 | Editar o borrar solo esa nota | A | Verificado por pruebas |
| S4-AC-3 | Nota inválida o 51.ª rechazada | A | Verificado por pruebas |
| S4-AC-4 | Notas aisladas entre partidas | A | Verificado por pruebas |
| S4-AC-5 | Cerrada: notas consultables, escrituras rechazadas | A | Verificado por pruebas |
| S4-AC-6 | Ni IA ni logs reciben el texto de notas | A | Verificado por pruebas |
| S4-AC-7 | Archivo de casos ordenado con estado y resultado | A | Verificado por pruebas |
| S4-AC-8 | Lista sin datos de la solución | A | Verificado por pruebas |
| S4-AC-9 | Estado vacío del archivo | A | Verificado por pruebas |
| S4-AC-10 | Apertura restaura todo sin IA | A | Verificado por pruebas |
| S4-AC-11 | Cerrada abre en solo lectura | A | Verificado por pruebas |
| S4-AC-12 | Cada acción persiste sin «Guardar» | A | Verificado por pruebas |
| S4-AC-13 | Lista sin tomar el gate | A | Verificado por pruebas |
| S4-AC-14 | Partidas de S1–S3 aparecen como Fácil | A | Verificado por pruebas |
| S4-AC-15 | Selector: niveles disponibles con descripción | A | Verificado por pruebas (variante B4: tres niveles; variantes B1 y B3 sustituidas) |
| S4-AC-16 | Cada nivel cumple los parámetros de §6 | A | Verificado por pruebas |
| S4-AC-17 | Validador rechaza casos que violan las reglas | A | Verificado por pruebas |
| S4-AC-18 | Determinismo y hashes de 1.000 semillas | A | Verificado por pruebas; hashes de `facts-engine-2/3/4` sustituidos por los de `-5/-6/-7` |
| S4-AC-19a | Expediente Medio: 4 sospechosos y nivel | A | Verificado por pruebas |
| S4-AC-19b | Expediente Difícil: 5 sospechosos, 4 lugares, sin pistas | A | Verificado por pruebas |
| S4-AC-20 | Acusación 40/30/30 en cada nivel | A | Verificado por pruebas |
| S4-AC-21 | `INVALID_LEVEL` y `LEVEL_NOT_AVAILABLE` | A | Verificado por pruebas (con nivel simulado desde B4) |
| S4-AC-22 | Contexto de cada tipo de sospechoso en Difícil | A | Verificado por pruebas |
| S4-AC-23 | Fácil: 3 pistas y la cuarta rechazada | A | Verificado por pruebas |
| S4-AC-24a | Medio: 1 pista | A | Verificado por pruebas |
| S4-AC-24b | Límite de Difícil = 0 | A | Verificado por pruebas |
| S4-AC-24c | Difícil real: pista rechazada | A | Verificado por pruebas |
| S4-AC-25 | Pistas no leen la solución (AST) | A | Verificado por pruebas |
| S4-AC-26 | Textos de pista sin palabras clave ni horas | A | Verificado por pruebas |
| S4-AC-27 | Sin pista útil: 409 sin consumir cupo | A | Verificado por pruebas |
| S4-AC-28 | Pistas usadas se restauran | A | Verificado por pruebas |
| S4-AC-29 | Cerrada: pista rechazada | A | Verificado por pruebas |
| S4-AC-30 | Dos solicitudes, una pista restante: una | A | Verificado por pruebas |
| S4-AC-31 | Pistas no cambian la puntuación | A | Verificado por pruebas |
| S4-AC-32 | Partida inexistente: «no encontrado» | A | Verificado por pruebas |
| S4-AC-33 | Interfaz de notas, pistas y lista | A | Verificado por pruebas |
| S4-AC-34a | Calidad de Medio con modelo real | E, H | **No ejecutado** |
| S4-AC-34b | Calidad de Difícil con modelo real | E, H | **No ejecutado** |
| S4-AC-35 | Coartada del culpable sin centrar (Medio y Difícil) | A | Verificado por pruebas |
| S4-AC-36 | Medio: inocente mentiroso sin paradero real | A | Verificado por pruebas |
| S4-AC-37 | `level` y `created_at` públicos | A | Verificado por pruebas |
| S4-AC-38 | Medio: mentiroso no es segunda solución | A | Verificado por pruebas |
| S4-AC-39 | Difícil: solución única, comprobación independiente | A | Verificado por pruebas |
| S4-AC-40 | Difícil: estructura de acompañantes y contradicciones | A | Verificado por pruebas; Q-10 figura sin cerrar en la spec |
| S4-AC-41 | Prompt evasivo y cooperativo según tipo | A | Verificado por pruebas (nota del 13/12/2026: v4 y evasive.v2 activos); conducta del modelo real: ver AC-34b |
| S4-AC-42 | Sin ventaja temporal de la franja declarada | A | Verificado por auditoría determinista (`evals/temporal/audit-2026-12-12.txt`, semillas 60000..60999) y pruebas; sin modelo |
| S4-AC-43 | Sin horas del culpable en el contexto, tres niveles | A | Verificado por pruebas |
| S4-AC-44 | Partidas guardadas antes del cambio de motor siguen funcionando | A | Verificado por pruebas |
| S4-AC-45 | Sin regresión de solución única con `facts-engine-5/6/7` | A | Verificado por pruebas |

| NFR | Resumen | Estado |
|---|---|---|
| S4-NFR-1 | Pistas, notas y lista sin leer la solución | Verificado por pruebas |
| S4-NFR-2 | Reutilización de infraestructura | Verificado por revisión (reviewer) |
| S4-NFR-3 | Dominio sin proveedor de IA | Verificado por pruebas |
| S4-NFR-4 | Sin inferencia en notas, lista y pistas; latencia de Medio y Difícil medida con modelo real | Parte determinista verificada; latencia y RAM de Medio y Difícil: sin evidencia documentada |
| S4-NFR-5 | TDD en las reglas críticas | Verificado (Red visto fallar, LOG-026, LOG-027, LOG-028) |
| S4-NFR-6 | Evals de Medio y Difícil con modelo real | No ejecutado |
| S4-NFR-7 | Logs sin texto de notas, pistas ni mensajes | Verificado por pruebas |

## 7. Recuento por slice y estado

| Slice | Criterios | Verificado por pruebas | Con evaluación real pendiente o no cumplida | No ejecutado | Sustituido |
|---|---|---|---|---|---|
| S1 AC | 39 | 37 (AC-32 con rúbrica humana pendiente: +1) | 1 (AC-32) | 0 | 1 (AC-1) |
| S1 NFR | 9 | 4 | 3 (NFR-2 y NFR-4 PASS automático con motor previo; NFR-6 pendiente) + NFR-9 no confirmado + NFR-7 limitación declarada | 0 | 0 |
| S2 AC | 42 | 34 | 8 (AC-6..10 y AC-14: no cumple; AC-41 y AC-42: rúbrica pendiente) | 0 | 0 |
| S2 NFR | 9 | 5 | 4 (NFR-2 sin criterio, NFR-4 medido, NFR-7 limitación, NFR-9 NO CUMPLE) | 0 | 0 |
| S3 AC | 31 | 30 | 1 (AC-30) | 0 | 0 |
| S3 NFR | 7 | 4 | 3 (NFR-4, NFR-6, NFR-7) | 0 | 0 |
| S4 AC | 49 | 47 | 0 | 2 (AC-34a, AC-34b) | 0 (AC-15, AC-18 y AC-21 con variantes o valores sustituidos) |
| S4 NFR | 7 | 5 | 1 (NFR-4 parcial) | 1 (NFR-6) | 0 |

Nota de recuento: en S1 AC las 39 se reparten en 37 verificadas por pruebas, 1 verificada solo en su parte
automática (AC-32) y 1 sustituida; en la tabla se cuenta AC-32 en la columna de pendientes.

## 8. Pendientes del director

Las evaluaciones oficiales no cierran sin estas decisiones. Este documento no las da por superadas.

1. S1-NFR-6: confirmar fugas (88 candidatos) y puntuar la rúbrica; decidir si se repite con el motor final.
2. S2-NFR-9: confirmar fugas (2 candidatos), puntuar la rúbrica de 9 turnos y registrar la decisión ante el
   resultado NO CUMPLE (74,5 % frente al umbral ≥ 90 %).
3. S2-D-10 (60 s y 2 reintentos, provisional) y S3-NFR-4 (plazo de 60 s): aprobar valores definitivos.
4. S3-NFR-6: aprobar umbrales; puntuar la rúbrica de fidelidad del smoke.
5. S4-AC-34a y S4-AC-34b: sin ejecución con modelo real.
6. Q-9..Q-11 de S4: la spec los lista como no confirmados.
