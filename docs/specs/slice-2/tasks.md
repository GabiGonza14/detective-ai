# Tareas — Spec 002 Slice 2: interrogatorio de sospechosos con memoria (nivel fácil)

- **Spec:** [`spec.md`](spec.md) · **Plan:** [`plan.md`](plan.md) · **Issue:** #26
- **Autor:** architect (propuesta) · **Aprobación:** director
- **Estado:** Aprobado (director, 07/12/2026), con la spec, el plan y P-1..P-3.
  Primera entrega autorizada tras el merge de la documentación: S2-T0 a
  S2-T11 con `FakeAiProvider`, sin Ollama ni dependencias nuevas. Prioridades:
  aislamiento de memoria, protección de la solución, persistencia atómica
  de turnos e interfaz de interrogación.

**Convenciones:**

- **Red → Green:** el `qa-engineer` escribe la prueba y la ve fallar, el
  director la valida y el `developer` implementa hasta verde.
- Rutas: `be/` = `backend/` y `fe/` = `frontend/`.
- Tamaño: **P** (≤ 1 sesión) o **M** (1–2 sesiones).
- Sin dependencias nuevas.
- **Vertical slice con Fake: S2-T0..S2-T11.** S2-T12..S2-T15 integran MCP real
  y la validación experimental.

## Tareas

| ID | Objetivo | Archivos | Depende de | RF / S2-R | S2-AC | Verificación (prueba Red → Green) | Tam. |
|---|---|---|---|---|---|---|---|
| S2-T0 | Habilitadora: línea base y estructura (sin instalar nada) | `evals/s2/` | — | — | — | Ver los criterios de finalización | P |
| S2-T1 | Contrato `suspect_reply` | `be/contracts/suspect.py`, `be/tests/unit/test_suspect_contract.py` | T0 | RF04; R-3, R-9, R-14 | 12, 17 | Claves extra → error; `history` > 6, `others` > 2, `player_message` vacío o > 500, `feedback` > 4 → error; JSON Schema del draft = solo `reply: string`; no importa `app` | P |
| S2-T2 | Habilitadora (refactor): extraer los helpers léxicos a `domain/lexicon.py` sin cambiar el comportamiento | `be/app/domain/lexicon.py`, `narrative_validator.py` | T0 | — | — | Suite de S1 en verde **sin editar pruebas**; reviewer | P |
| S2-T3 | Modelos de interrogatorio, validación del mensaje y `build_suspect_context` | `be/app/domain/interrogation.py`, `be/tests/unit/test_suspect_context.py` | T1 | RF04, RF05; R-9, R-10, R-17, R-23 | 4, 12, 13, 21, 30 | 50 semillas × 3: campos = «Recibe»; ningún valor de «Nunca recibe» (método, motivo, hora del robo, semilla, secretos y coartadas ajenas, evidencias, claves); culpable sin `whereabouts` ni etiqueta; ventana de 6 turnos; mensaje vacío, solo espacios, > 500, con `Cc` (salvo `\n`) → `InvalidMessage` | M |
| S2-T4 | `SuspectReplyValidator` S-1..S-9 y feedback fijo | `be/app/domain/reply_validator.py`, `be/tests/unit/test_reply_validator.py` | T2, T3 | RF04; R-5..R-8, R-15; BR-6 | 5, 6, 7, 8, 9, 10, 11, 14, 17, 18 | Negativos por regla (cambio de lugar u hora, nombre o lugar ajeno, hora del robo, confesión, palabra clave de método o motivo, secreto ajeno, UUID, `snake_case`, «como modelo de lenguaje», > 800); positivos con 1.000 semillas (coartada y `authorized_facts` propios); mismas reglas para los 3; feedback sin eco y ≤ 4 entradas | M |
| S2-T5 | Migración v2, tabla `interrogation_turns`, dossier y turnos en el repositorio | `be/app/infra/schema_v2.sql`, `sqlite_repository.py`, `be/tests/integration/test_interrogation_repository.py`, ajuste de `test_repository.py` (user_version 2) | T3 | RF05; R-13, R-18..R-22 | 16, 22, 23, 24, 25, 27, 28, 29 | v0 → 2 y v1 → 2 con una base de S1 poblada (datos intactos); `UPDATE`/`DELETE` de turnos → `IntegrityError`; `turn_index` 20 → error; PK duplicada → conflicto; aislamiento por partida y sospechoso; nueva instancia del repositorio → turnos conservados; dossier = esperado (50 semillas); sin lectura de `seed`/`method`/`motive`/`timeline` (SQL inspeccionado) | M |
| S2-T6 | Puertos, `FakeAiProvider.suspect_reply` y agente Sospechoso | `be/app/domain/ports.py`, `be/app/ai/fake_provider.py`, `be/app/agents/suspect_agent.py`, `be/tests/unit/test_suspect_agent.py` | T1, T3 | RF04; R-3, R-9..R-11 | 3, 4, 12, 13, 14, 21 | Una llamada `suspect_reply` por intento (registro del Fake); request con solo su contexto y sus turnos; mensaje del jugador literal y solo en `player_message`; respuesta por defecto del Fake = enunciado de la coartada | P |
| S2-T7 | `ReplyPolicy` (60 s, 3 intentos, clasificación, feedback) | `be/app/domain/reply_policy.py`, `be/tests/unit/test_reply_policy.py` | T4, T6 | RF04; R-14..R-16, R-25, R-26, R-28 | 9, 10, 14, 17, 18, 19, 20, 32, 33, 35 | Reloj virtual: inválida ×3 → `ReplyFailed`; inválida y después válida → aprobada con el mismo mensaje; timeout → `ReplyTimeout` ≤ 60 s; los 3 intentos comparten el presupuesto total del turno (un reintento no reinicia el plazo y la suma nunca supera 60 s); `AiUnavailable` → sin reintento; Fake que obedece la inyección → rechazado; `caplog` sin textos | M |
| S2-T8 | `InterrogationService` con gate compartido y persistencia atómica | `be/app/domain/interrogation_service.py`, `be/tests/unit/test_interrogation_service.py` | T5, T7 | RF04, RF05; R-2, R-13, R-17..R-19, R-22, R-24, R-27, R-28 | 2, 5, 16, 19, 20, 21, 22, 23, 24, 25, 29, 31, 33, 34, 35, 40 | Turno OK → 1 fila; todo fallo → 0 filas; sospechoso de otra partida → `SuspectNotFound` sin IA; 20 turnos → `TurnLimitReached` sin IA; turno durante una generación y generación durante un turno → rechazo inmediato; límite duro de 55 s; hechos sin cambios (hash de las tablas de S1); `origin` `llm` y `template` | M |
| S2-T9 | API: rutas, DTO, errores, composición (gate compartido) | `be/app/api/{routes,dto,errors}.py`, `be/app/main.py`, `be/tests/integration/test_api_interrogation.py`, `test_api_no_private_data.py`, `be/tests/architecture/test_imports.py` | T8 | RF04, RF05; R-1, R-2, R-12, R-20..R-27 | 1, 2, 15, 23, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 40 | Códigos y mensajes de plan §6; escaneo de valores privados en respuestas y errores; `PUT`/`PATCH`/`DELETE` → 404; reinicio (nueva app, misma base) → historial y siguiente turno con historial; UUID inválido → 422; imports AST | M |
| S2-T10 | Frontend: `InterrogationPanel` y cliente | `fe/src/api.ts`, `fe/src/components/InterrogationPanel.tsx`, `CaseFileView.tsx`, `fe/tests/InterrogationPanel.test.tsx` | T9 | RF04, RF05; R-29..R-33 | 1, 26, 29, 30, 32, 36, 37, 38, 39 | 3 sospechosos con nombre y rol; estado vacío; carga y botón bloqueado; error → mensaje y texto conservado; alternar conserva los historiales; aviso de límite; contador de 500 | M |
| S2-T11 | E2E Playwright (Fake): **cierra el vertical slice** | `fe/e2e/slice2.spec.ts` | T10 | RF04, RF05 | 1, 2, 15, 26, 32, 36, 37, 38, 39 | Interrogar a los 3, recargar y abrir por URL, alternar; 503 y 504 simulados con `page.route` → mensaje y texto conservado; DOM y red sin datos privados | P |
| S2-T12 | Gateway: herramienta `suspect_reply`, prompt v1, `num_predict` parametrizable | `be/gateway/server.py`, `ollama_client.py`, `prompts/suspect_reply.v1.md`, `be/tests/unit/test_gateway_suspect_reply.py` | T1 | RF04; R-3, R-11, R-28 | 3, 5, 8, 14, 35 | `MockTransport`: system + user, datos entre delimitadores, `format` del draft, `num_predict` 400, `num_ctx` 4096; > 16 KB o inválido → `INVALID_REQUEST`; stderr sin contenido; `case_narrate` v3 intacto (SHA-256, opciones); peor caso de contexto calculado e informado | M |
| S2-T13 | `McpAiProvider.suspect_reply` (`_call_tool` común) + integración con el gateway real y Ollama falso | `be/app/ai/mcp_provider.py`, `be/tests/integration/test_mcp_suspect_reply.py` | T8, T12 | RF04; R-3, R-10, R-25..R-27 | 3, 4, 13, 32, 33, 34 | El mismo PID atiende `case_narrate` y `suspect_reply`; el cuerpo HTTP capturado no contiene valores prohibidos (3 sospechosos); Ollama caído → 503; timeout → reciclado antes de liberar el gate; turno durante una generación lenta → 409; pruebas MCP de S1 en verde | M |
| S2-T14 | Arnés `evals/s2` (dry-run con Fake; modos `smoke` y `run`) | `evals/s2/{run_eval.py,questions.json,README.md}`, `be/tests/unit/test_run_eval_s2.py` | T13 | S2-NFR-2, NFR-9 | 6, 8, 9, 10, 14 (evidencia) | El dry-run produce todos los artefactos de plan §9; la puerta de RAM se reutiliza sin cambios; el registro solo va a la carpeta de resultados; guion e inyecciones comprometidos antes de ejecutar | M |
| S2-T15 | Ejecución experimental (requiere autorización y RAM) y propuesta de D-10 | `evals/s2/results/<run_id>/` | T14 | S2-NFR-2, 4, 7, 9 | 6, 7, 8, 9, 10, 14 (humana) | Criterios aprobados antes de ejecutar; PASS/FAIL con evidencia; si no hay RAM: «no ejecutado», sin bajar umbrales | M |
| S2-T16 | Habilitadora: documentación viva de S2 | `docs/specs/architecture.md`, `data-model.md`, `api.md` | T9, T13 | — | — | Ver los criterios de finalización | P |

**Orden recomendado:** T0 → T1 → (T2 ∥ T3 ∥ T12) → (T4 ∥ T5 ∥ T6) → T7 → T8 →
T9 → T10 → T11 [slice con Fake] → T13 → T14 → T15; T16 tras T9 y T13.

## Criterios de finalización de las tareas habilitadoras

Estas tareas no cubren AC ni añaden requisitos. Se cierran con la salida real
de los comandos que ejecuta el orquestador.

**S2-T0**

1. Sin instalaciones; `pyproject.toml`, `package.json` y los lockfiles sin
   cambios.
2. Línea base en verde y registrada: `pytest`, `ruff check`, `vitest run`,
   `tsc --noEmit`, `vite build` y `playwright test` (Fake).
3. Verificar y anotar: que el `sqlite3` del intérprete soporta
   `json_extract`; que `coherence` expone `INTERNAL_ID_PATTERNS`,
   `AUTHORSHIP_RE` y `HOUR_RES`; y que las pruebas de S1 que dependen de
   `user_version` son solo `test_repository.py`.
4. Existe `evals/s2/`. `references/`, `experiments/` y `.env` sin cambios.

**S2-T2**

1. Ninguna prueba de S1 editada; toda la suite en verde.
2. `NarrativeValidator` produce los mismos códigos sobre los fixtures
   existentes.
3. El reviewer confirma que no hay cambios de comportamiento.

**S2-T16**

1. `architecture.md`: diagrama con `suspect_reply`, `InterrogationService`,
   el gate compartido y la evolución de plan §10.
2. `data-model.md` = `schema.sql` + `schema_v2.sql`, columna a columna, con
   triggers y `user_version` 2.
3. `api.md` = rutas, DTO y códigos implementados.
4. El reviewer no informa discrepancias abiertas.

## Matriz S2-AC → T

| AC | Tareas | AC | Tareas |
|---|---|---|---|
| 1 | T9, T10, T11 | 21 | T3, T6, T8 |
| 2 | T8, T9, T11 | 22 | T5, T8 |
| 3 | T6, T12, T13 | 23 | T5, T8, T9 |
| 4 | T3, T6, T13 | 24 | T5, T8 |
| 5 | T4, T8, T12 | 25 | T5, T8 |
| 6 | T4, T14, T15 | 26 | T9, T10, T11 |
| 7 | T4, T15 | 27 | T5, T9 |
| 8 | T4, T12, T14, T15 | 28 | T5, T9 |
| 9 | T4, T7, T14, T15 | 29 | T5, T8, T9, T10 |
| 10 | T4, T7, T14, T15 | 30 | T3, T9, T10 |
| 11 | T4 | 31 | T8, T9 |
| 12 | T1, T3, T6 | 32 | T7, T9, T10, T11, T13 |
| 13 | T3, T6, T13 | 33 | T7, T8, T9, T13 |
| 14 | T4, T6, T7, T12, T14, T15 | 34 | T8, T9, T13 |
| 15 | T9, T11 | 35 | T7, T8, T9, T12 |
| 16 | T5, T8 | 36 | T9, T10, T11 |
| 17 | T1, T4, T7 | 37 | T10, T11 |
| 18 | T4, T7 | 38 | T10, T11 |
| 19 | T7, T8 | 39 | T10, T11 |
| 20 | T7, T8 | 40 | T8, T9 |

**Cobertura:** 40/40 S2-AC cubiertos con pruebas automatizadas. Las
evidencias con modelo real (T14 y T15) son complementarias y pueden quedar
pendientes por falta de RAM. T0, T2 y T16 son habilitadoras.
