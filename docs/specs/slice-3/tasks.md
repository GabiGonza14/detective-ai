# Tareas — Spec 003 Slice 3: acusación final y evaluación (nivel fácil)

- **Spec:** [`spec.md`](spec.md) · **Plan:** [`plan.md`](plan.md) · **Issue:** #34
- **Autor:** architect (propuesta) · **Aprobación:** director
- **Estado:** APROBADO por el director el 08/12/2026 (Q-1..Q-6, P-1..P-5 y
  S3-D-1..S3-D-11; plan §0). La implementación empieza tras el merge de la
  documentación, con `FakeAiProvider` primero (bloque A).

**Convenciones:**

- **Red → Green:** el `qa-engineer` escribe la prueba y la ve fallar, el
  director la valida y el `developer` implementa hasta verde. El `reviewer`
  revisa cada PR con el diff y la salida real de las pruebas.
- Rutas: `be/` = `backend/` y `fe/` = `frontend/`. Tamaño: **P** (≤ 1 sesión)
  o **M** (1–2 sesiones). Sin dependencias nuevas.
- **Orden por vertical slice:**
  - **A (T0–T5):** acusación y evaluación determinista de punta a punta por la
    API, con `FakeAiProvider` y siempre la retroalimentación mínima.
  - **B (T6–T12):** agente Evaluador por IA.
  - **C (T13–T14):** interfaz de acusación y resultados.
  - **D (T15–T16):** smoke y documentación viva.

## Tareas

| ID | Objetivo | Archivos | Depende de | Agentes | S3-AC | Verificación (prueba Red → Green) | Tam. |
|---|---|---|---|---|---|---|---|
| S3-T0 | Habilitadora: línea base | — | — | orquestador | — | Ver los criterios de finalización | P |
| S3-T1 | Modelos de acusación, `validate_accusation` y `evaluate` (Q-1..Q-3, P-1, P-2) | `be/app/domain/accusation.py`, `scoring.py`, `be/tests/unit/test_scoring.py`, `test_accusation_input.py` | T0 | qa → developer | 5, 6, 7, 8, 16, 21, 22, 31 | AC-5/6/7 literales (100, 60, 50); evidencia repetida cuenta una vez (AC-31); propiedades con 50 semillas × combinaciones (rango 0..100, suma por componente, veredicto = culpable, misma entrada → mismo resultado); razonamiento con instrucciones no cambia el resultado; todos los inválidos de AC-21/22 → `InvalidAccusation` | M |
| S3-T2 | Revelación y retroalimentación mínima | `be/app/domain/revelation.py`, `be/tests/unit/test_revelation.py` | T1 | qa → developer | 13, 18 | Cronología de 50 semillas: una línea por evento con plantilla fija, solo nombres y `HH:MM`, sin claves ni UUID; clave sin resolver → `InconsistentCaseData`; mínima con veredicto, puntuación y desglose correctos en las 8 combinaciones | P |
| S3-T3 | Migración v3, tablas, triggers y repositorio | `be/app/infra/schema_v3.sql`, `schema_sql.py`, `sqlite_repository.py`, `be/app/domain/ports.py`, `be/tests/integration/test_accusation_repository.py`, ajuste de `user_version` a 3 (aprobado por el director) | T1 | qa → developer | 2, 4, 14, 19, 20, 24 | v0/v1/v2 → 3 con datos intactos; `UPDATE`/`DELETE` en las 3 tablas → `IntegrityError`; 2.ª acusación → `AccusationConflict`; FK de evidencia de otra partida → error; inspección (también `INSERT OR IGNORE` repetida) y turno tras el cierre → abortan; `load_evaluation_basis` = esperado desde el `CanonicalCase` (50 semillas) y su SQL no lee `seed` ni `suspect_private`; `test_schema_sql` cubre v3 | M |
| S3-T4 | `AccusationService` sin IA y `GameClosed` en mensajes e inspecciones | `be/app/domain/accusation_service.py`, `interrogation_service.py`, `game_service.py`, `be/tests/unit/test_accusation_service.py` | T2, T3 | qa → developer | 2, 8, 13, 19, 20, 21, 23, 24, 25, 26, 27 | Acusación válida → 1 fila + evidencias y resultado; inválida, inexistente o cerrada → 0 filas; gate ocupado → `InferenceInProgress`, 0 filas; acusación concurrente con otra → 1 aceptada; `get_result` abierta → `GameNotClosed` sin leer la solución (espía del repositorio); reinspección de un lugar ya inspeccionado tras el cierre → `GameClosed`; mensajes e inspecciones tras el cierre → `GameClosed`; hash de tablas de S1/S2 sin cambios; `caplog` sin razonamiento | M |
| S3-T5 | API: rutas, DTO, errores, `GET /api/motives`, `closed`, composición | `be/app/api/{routes,dto,errors}.py`, `be/app/main.py`, `be/tests/integration/test_api_accusation.py`, `test_api_no_private_data.py`, `be/tests/architecture/test_imports.py` | T4 | qa → developer | 1, 2, 4, 14, 17, 18, 19, 21, 22, 23, 24, 25, 26, 27, 29 | Códigos y mensajes de plan §6; escaneo de culpable, método, motivo, cronología, hora del robo y privados en todas las respuestas y errores antes del cierre; tras el cierre, solución legible; `PUT`/`PATCH`/`DELETE` → 404; nueva app sobre la misma base → mismo resultado; motivos idénticos en todas las partidas; solo `accusation_service` usa `load_evaluation_basis`, `build_evaluator_input` y el `FeedbackWriter` (AST, P-5); partida cerrada: expediente, evidencias e historial siguen consultables (P-3). **Cierra el bloque A** | M |
| S3-T6 | Contrato `accusation_feedback` | `be/contracts/accusation.py`, `be/tests/unit/test_accusation_contract.py` | T0 | qa → developer | 11, 15 | Claves extra → error; límites (evidencias 1..5, razonamiento ≤ 1.000, `timeline` ≤ 8, `feedback` ≤ 4); draft = solo `feedback: string`; no importa `app` | P |
| S3-T7 | `build_evaluator_input`, agente Evaluador, puertos y Fake | `be/app/domain/accusation.py`, `ports.py`, `be/app/agents/evaluator_agent.py`, `be/app/ai/fake_provider.py`, `be/tests/unit/test_evaluator_input.py`, `test_evaluator_agent.py` | T5, T6 | qa → developer | 15, 16 | 50 semillas: «Recibe» exacto y ningún valor de «Nunca recibe» (plan §2.1); razonamiento literal solo en `accusation.reasoning`; 1 llamada por intento (registro del Fake); texto por defecto del Fake válido | M |
| S3-T8 | `FeedbackValidator` F-1..F-7 y feedback fijo | `be/app/domain/feedback_validator.py`, `lexicon.py` (si hay extracción), `be/tests/unit/test_feedback_validator.py` | T2, T7 | qa → developer | 9, 10, 11 | Negativos por regla (veredicto opuesto, acierto inventado, nombre, lugar u hora ajenos, UUID, `snake_case`, puntos falsos, JSON, «modelo de lenguaje», > 1.200); positivos: mínima y texto del Fake con 1.000 semillas × 8 combinaciones; frases mixtas («no acertaste el culpable, pero sí el motivo») aceptadas; suite de S2 sin editar en verde | M |
| S3-T9 | Habilitadora (refactor): núcleo genérico de reintentos en `reply_policy.py` | `be/app/domain/reply_policy.py` | T0 | developer → reviewer | — | Ver los criterios de finalización | P |
| S3-T10 | `FeedbackPolicy` e integración en `AccusationService` | `be/app/domain/feedback_policy.py`, `accusation_service.py`, `be/tests/unit/test_feedback_policy.py`, ampliación de `test_accusation_service.py` | T4, T8, T9 | qa → developer | 9, 12, 13, 14, 16, 27 | Reloj virtual: inválida ×3 → mínima, ≤ 3 intentos, ≤ 60 s compartidos; `AiUnavailable` → sin reintento; inválida y después válida → guardada; Fake que obedece la inyección → rechazo F-6 y mínima con resultado intacto; fallo de IA o de `save_feedback` → 1 acusación, 0 retroalimentaciones y reenvío → `GameClosed` (P-4); el Evaluador no se invoca antes del commit (P-5); recarga → mismo texto sin llamadas; `caplog` sin textos | M |
| S3-T11 | Gateway: herramienta `accusation_feedback` y prompt v1 | `be/gateway/server.py`, `prompts/accusation_feedback.v1.md`, `be/tests/unit/test_gateway_accusation_feedback.py` | T6 | qa → developer | 15, 16, 27 | `MockTransport`: system + user, datos delimitados y escapados, `format` del draft, `num_predict` 500, `num_ctx` 4096; > 16 KB o inválido → `INVALID_REQUEST`; reglas 1..9 literales; reserva del prompt; stderr sin contenido; `case_narrate` y `suspect_reply` intactos (SHA-256) | M |
| S3-T12 | `McpAiProvider.accusation_feedback` + integración con el gateway real y Ollama falso | `be/app/ai/mcp_provider.py`, `be/tests/integration/test_mcp_accusation_feedback.py` | T10, T11 | qa → developer | 13, 15, 25 | Mismo PID para las 3 herramientas; cuerpo HTTP sin UUID, secretos, coartadas ni turnos; Ollama caído → 201 con la mínima; acusación durante una generación lenta → 409; pruebas MCP de S1/S2 en verde. **Cierra el bloque B** | M |
| S3-T13 | Frontend: `AccusationForm`, `ResultView`, modo cerrado y cliente | `fe/src/api.ts`, `fe/src/components/{AccusationForm,ResultView}.tsx`, `CaseFileView.tsx`, `InterrogationPanel.tsx`, `fe/tests/{AccusationForm,ResultView}.test.tsx` | T5 | qa → developer | 1, 3, 13, 18, 19, 28, 29 | 3 sospechosos, 7 motivos, solo evidencias descubiertas (máx. 5), contador de 1.000; sin evidencias → aviso y envío deshabilitado; confirmación obligatoria; carga y bloqueo; error → texto conservado; resultados con aviso de la mínima; cerrada → mensajes e inspección deshabilitados | M |
| S3-T14 | E2E Playwright (Fake) | `fe/e2e/slice3.spec.ts` | T13 | qa | 1, 3, 17, 19, 28, 29 | Acusar, confirmar, ver resultados; recargar y abrir por URL; 409 simulado con `page.route` → texto conservado; DOM y red sin solución antes del cierre. **Cierra el bloque C** | P |
| S3-T15 | Arnés `evals/s3` (`dry-run`; `smoke` con autorización aparte) y rúbrica | `evals/s3/{run_eval.py,README.md,rubric.md}`, `be/tests/unit/test_run_eval_s3.py` | T12 | qa | 30 | `dry-run` produce los artefactos (config, intentos, códigos F-n, latencia, RAM); reutiliza `evals/s1` como módulo sin modificarlo; smoke solo con autorización y RAM; si no se ejecuta: «no ejecutado» | M |
| S3-T16 | Habilitadora: documentación viva de S3 | `docs/specs/architecture.md`, `data-model.md`, `api.md` | T12, T13 | architect | — | Ver los criterios de finalización | P |

**Orden recomendado:** T0 → T1 → (T2 ∥ T3) → T4 → T5 [bloque A] → (T6 ∥ T9) →
T7 → T8 → T10 → T11 → T12 [bloque B] → T13 → T14 [bloque C] → T15 → T16.
T13 solo depende de T5 y puede adelantarse si el director lo prioriza.

## Criterios de finalización de las tareas habilitadoras

Estas tareas no cubren AC ni añaden requisitos. Se cierran con la salida real
de los comandos que ejecuta el orquestador.

**S3-T0**

1. Sin instalaciones; `pyproject.toml`, `package.json` y los lockfiles sin
   cambios.
2. Línea base en verde y registrada: `pytest`, `ruff check`, `vitest run`,
   `tsc --noEmit`, `vite build` y `playwright test` (Fake).
3. Verificar y anotar: que todo sospechoso es `subject` de al menos una
   evidencia (necesario para traducir `actor_key`); el número máximo de
   eventos de la cronología (hoy 6); qué helpers de S-2..S-9 son privados en
   `reply_validator.py`; y qué pruebas dependen de `user_version` o del
   conjunto exacto de campos de `CaseFileDto`.
4. `references/`, `experiments/` y `.env` sin cambios.

**S3-T9**

1. `ReplyPolicy` delega en el núcleo genérico; firmas públicas sin cambios.
2. Ninguna prueba de S2 editada; toda la suite en verde.
3. El reviewer confirma que no hay cambios de comportamiento (presupuesto
   compartido, `MIN_ATTEMPT_S`, límite duro, clasificación y logs).

**S3-T16**

1. `architecture.md`: `accusation_feedback`, `AccusationService`, flujo de la
   acusación y evolución respecto de S2.
2. `data-model.md` = `schema.sql` + `schema_v2.sql` + `schema_v3.sql`,
   columna a columna, con triggers, `user_version` 3 y la segunda lectura
   privada.
3. `api.md` = rutas, DTO y códigos implementados.
4. El reviewer no informa discrepancias abiertas.

## Matriz S3-AC → T

| AC | Tareas | AC | Tareas |
|---|---|---|---|
| 1 | T5, T13, T14 | 16 | T1, T7, T10, T11 |
| 2 | T3, T4, T5 | 17 | T5, T14 |
| 3 | T13, T14 | 18 | T2, T5, T13 |
| 4 | T3, T5 | 19 | T3, T4, T5, T13, T14 |
| 5 | T1 | 20 | T3, T4 |
| 6 | T1 | 21 | T1, T4, T5 |
| 7 | T1 | 22 | T1, T5 |
| 8 | T1, T4 | 23 | T4, T5 |
| 9 | T8, T10 | 24 | T3, T4, T5 |
| 10 | T8 | 25 | T4, T5, T12 |
| 11 | T6, T8 | 26 | T4, T5 |
| 12 | T10 | 27 | T4, T5, T10, T11 |
| 13 | T2, T4, T10, T12, T13 | 28 | T13, T14 |
| 14 | T3, T5, T10 | 29 | T5, T13, T14 |
| 15 | T6, T7, T11, T12 | 30 | T15 |
| | | 31 | T1 |

**Cobertura:** 30/31 S3-AC con pruebas automatizadas. S3-AC-30 depende de un
smoke con modelo real y rúbrica humana (T15), que requiere autorización aparte
y puede quedar «no ejecutado» por RAM. T0, T9 y T16 son habilitadoras.
