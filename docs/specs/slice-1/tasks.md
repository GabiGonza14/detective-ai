# Tareas — Spec 001 Slice 1: generación híbrida de casos (nivel fácil)

- **Spec:** [`spec.md`](spec.md) · **Plan:** [`plan.md`](plan.md) · **Issue:** #12
- **Autor:** architect (propuesta) · **Aprobación:** director
- **Estado:** Aprobado (director, 03/12/2026)
- **Revisión 2 (03/12/2026, S1-T01):** cubre AC-33..AC-37, R-21, R-22, BR-13 y
  BR-14; decisiones D1–D17 aprobadas según plan §15.
- **Revisión 3 (06/12/2026, Issue #24):** D19 aprobada (protección
  determinista de evidencias, AC-38, AC-39, P-24). Trabajo nuevo descrito en
  «Notas D19». Implementadas en verde T5, T6, T7, T9/T10, T13 y T15-D19
  (pendientes de la aprobación del director y del commit); T16-D19 pendiente
  de autorización.

Convenciones:
- **Red → Green:** el `qa-engineer` escribe la prueba indicada (debe verse
  fallar), el director la valida y el `developer` implementa hasta verde.
- Rutas relativas a la raíz del repositorio. `be/` = `backend/`, `fe/` = `frontend/`.
- Tamaño: **P** (pequeña, ≤ 1 sesión) o **M** (mediana, 1–2 sesiones).
- **Primer vertical slice completo con `FakeAiProvider`: T0–T12** (selector →
  generación → expediente → inspección → reabrir por URL, sin modelo real).
  T13–T16 conectan el modelo real y ejecutan la validación experimental.

## Tareas

| ID | Objetivo | Archivos / carpetas previstos | Depende de | R | AC | Prueba (Red → Green) | Tam. |
|---|---|---|---|---|---|---|---|
| T0 | Inicializar estructura, herramientas y dependencias. **D11: selección aprobada; instalación NO autorizada todavía** — se pide autorización explícita al director antes de instalar (lista abajo). Criterios de finalización: ver sección "Criterios de finalización de T0 y T17" | `be/pyproject.toml`, `be/app/{__init__,main,config}.py`, `be/app/{api,domain,domain/catalogs,agents,ai,infra}/`, `be/contracts/`, `be/gateway/`, `be/tests/{unit,integration,architecture,fixtures/adapted_from_pilot}/`, `fe/package.json`, `fe/{vite.config.ts,tsconfig.json,index.html,playwright.config.ts}`, `fe/src/`, `fe/tests/`, `fe/e2e/`, `evals/s1/` | — | — (habilitadora) | — | Pruebas humo: `pytest` descubre una prueba trivial; `vitest run` renderiza `App`; `playwright test --list` sin errores; `ruff check` y `tsc --noEmit` limpios | P |
| T1 | Modelos canónicos inmutables en profundidad y proyecciones públicas (incluye víctima/propietario, título, `discovery_minute`, 4 lugares; hechos y narrativa en tipos separados) | `be/app/domain/models.py`, `be/tests/unit/test_models.py` | T0 | R-3, R-7 | AC-25, AC-24 | Asignar un campo anidado (sospechoso, evidencia, evento) falla; introspección: ningún `dict`/`list`/`set` en anotaciones; claves duplicadas o referencias inexistentes fallan | P |
| T2 | Catálogo `easy-v1` y prueba de integridad; script de estimación del espacio combinatorio | `be/app/domain/catalogs/easy_v1.py`, `be/tests/unit/test_catalog_easy_v1.py` | T1 | R-3, R-6 d/e/j | AC-7, AC-8, AC-32 | Catálogo: nombres únicos, ≥ 24 nombres, métodos y motivos ≥ 20 caracteres y fuera de la lista de relleno, ningún texto con IDs internos ni léxico de autoría; descripciones base de lugar sin horas, nombres ni términos de evidencia; imprime la estimación combinatoria (informativa) | M |
| T3 | `CoherenceValidator` sobre hechos canónicos y textos base según BR-14 (V-b…V-k, V-ded, V-loc; plan §7.1) y fixtures adaptados del piloto con procedencia | `be/app/domain/coherence.py`, `be/tests/fixtures/adapted_from_pilot/*.json`, `be/tests/unit/test_coherence.py`, `be/tests/architecture/test_pilot_fixtures_intact.py` | T1 | R-6 b–f, h–k; BR-2, BR-3, BR-6, BR-8, BR-13, BR-14 | AC-2, AC-5, AC-6, AC-7, AC-8, AC-9, AC-18, AC-19, AC-33, AC-34, AC-37 | Fixtures: robo duplicado, evidencia duplicada, motivo de relleno, "escritorio de s1", 2/4 sospechosos, no cooperativo, distribución ≠ 3/1/1, coartada del culpable no contradicha, inocente sin exculpatoria que cubra `W`, rastro compatible con un inocente, 3 o 5 lugares, lugar sin evidencias o con 3, escena ≠ 2, hora del hallazgo ≠ `DISCOVERY`, descripción de lugar con hora/nombre/recuento → falla con el código esperado; un caso válido construido a mano → pasa; SHA-256 de los originales del piloto = `SHA256SUMS.txt` | M |
| T4 | `CaseFactsEngine` (semilla, título, hora del hallazgo, 4 lugares con distribución BR-13, cronología, coartadas, 5 evidencias deducibles, contexto autorizado) | `be/app/domain/facts_engine.py`, `be/tests/unit/test_facts_engine.py` | T2, T3 | R-2, R-3, R-19; BR-1, BR-6, BR-8, BR-13 | AC-2, AC-3, AC-18, AC-19, AC-30, AC-33, AC-37 | Misma semilla → caso idéntico; semillas 0–999 pasan `CoherenceValidator` (incluidas V-ded, V-i/BR-13 y V-loc; evidencia NFR-6); título = `"Robo de " + objeto`; `discovery_minute` = `DISCOVERY` > `THEFT`; culpable con distribución aproximadamente uniforme; métrica de variedad informada | M |
| T5 | Contratos de la frontera MCP, `TemplateRenderer` y construcción de `NarrativeRequest` sin solución | `be/contracts/narrative.py`, `be/app/domain/templates.py`, `be/app/agents/case_writer.py` (construcción del request), `be/tests/unit/test_narrative_contract.py` | T4 | R-4, R-5; NFR-1 | AC-4, AC-14 | JSON que no cumple `NarrativeDraft` → rechazado; `NarrativeRequest` de 50 semillas no contiene método, motivo, coartadas, secretos, `stance`, `subject_key`, clave del culpable ni campo de hora del robo; los slots de lugar llevan `times: []` y no referencian evidencias; `NarrativeDraft` no tiene campo de título | P |
| T6 | `NarrativeValidator` sobre la narrativa según BR-14 (N-1…N-11; plan §7.2) y fusión hechos + textos en `ApprovedCase` | `be/app/domain/narrative_validator.py`, `be/app/domain/merge.py`, `be/tests/unit/test_narrative_validator.py` | T5 | R-6 a, c, e, g, j; R-11; BR-7, BR-14 | AC-3, AC-4, AC-6, AC-8, AC-10, AC-14, AC-32, AC-33, AC-34 | Textos del `TemplateRenderer` → pasan; cambiar nombre, lugar u hora, añadir persona ajena, "s1"/"P2", "fue quien robó", palabra clave del motivo en un sospechoso, evidencias casi iguales, lugar que menciona pistas o su número, víctima con una hora distinta del hallazgo → fallan; tras la fusión los hechos son el mismo objeto que devolvió el motor | M |
| T7 | Puerto `AiProvider`, `Clock`, `FakeAiProvider`, `CaseWriter.narrate` y `GenerationPolicy` (D8: plazo 300 s, 3 intentos, `MIN_ATTEMPT_S`, `QUIESCE_S`; clasificación BR-14; fallback) | `be/app/domain/ports.py`, `be/app/domain/generation_policy.py`, `be/app/ai/fake_provider.py`, `be/app/agents/case_writer.py`, `be/tests/unit/test_generation_policy.py` | T6 | R-5, R-10, R-15, R-17, R-21, R-22; BR-5, BR-10, BR-14 | AC-4, AC-15, AC-20, AC-21, AC-22, AC-23, AC-35, AC-36 | Con reloj falso: JSON roto ×3 → 3 intentos y fallo; narrativa inválida ×2 y válida → éxito con el mismo `CanonicalCase` (identidad); sin reintento si el plazo restante < mínimo; límite duro 295 s + reciclado ≤ 300 s → `GenerationTimeout`; hechos inválidos → 0 llamadas al proveedor, sin reintento ni fallback; `AiUnavailable` sin reintento; fallback off → no hay caso; fallback on → caso validado con `origin="template"`; `caplog` sin datos privados | M |
| T8 | Esquema SQLite (incluye `case_public.discovery_minute`, `locations.text`), triggers limitados y `CaseRepository` | `be/app/infra/schema.sql`, `be/app/infra/sqlite_repository.py`, `be/tests/integration/test_repository.py` | T1 | R-7, R-12, R-13, R-14; BR-11 | AC-11, AC-15, AC-25, AC-26, AC-27, AC-29, AC-33 | Privados solo en tablas privadas; ninguna tabla pública con columna de hora del robo ni de recuento de evidencias; UPDATE/DELETE en tablas de hechos y columnas protegidas de `games` → `IntegrityError`; inspección se inserta; reinspección idempotente; fallo a mitad de inserción → ninguna fila | M |
| T9 | `GameService` + `GenerationGate`: semilla privada, lock de proceso + 409, orquestación (hechos → R-21; narrativa → R-22), liberación del lock solo tras el reciclado, persistencia en hilo | `be/app/domain/game_service.py`, `be/tests/unit/test_game_service.py` | T4, T7, T8 | R-2, R-3, R-10, R-14, R-16, R-18, R-19, R-21, R-22 | AC-2, AC-3, AC-15, AC-23, AC-28, AC-30, AC-35, AC-36 | Con Fake: crea partida con hechos = motor; segunda petición durante una generación → `GenerationInProgress`; con un Fake que simula reciclado lento, el lock sigue tomado hasta su confirmación (≤ `QUIESCE_S`); hechos inválidos → 0 filas y 0 llamadas al proveedor; fallo definitivo → 0 filas en `games`; regenerar → `game_id` distinto; semilla inyectada reproducible; **aislamiento de semillas (plan §5.1):** semilla privada del motor y semilla narrativa generadas con `secrets.randbits(63)` e independientes, el Fake registra que solo recibe la semilla narrativa (nunca la del motor) y `caplog` no contiene ninguna de las dos | P |
| T10 | API REST: rutas, DTO públicos (título, hora del hallazgo, descripción de lugar), errores, endpoint async sin bloquear el event loop, servicio de la SPA en producción local (D12) | `be/app/api/{routes,dto,errors}.py`, `be/app/main.py`, `be/tests/integration/test_api.py`, `be/tests/integration/test_api_no_private_data.py`, `be/tests/architecture/test_imports.py` | T9 | R-1, R-8, R-9, R-10, R-11, R-12, R-13, R-14, R-16, R-21, R-22 | AC-1, AC-12, AC-13, AC-14, AC-15, AC-16, AC-17, AC-23, AC-24, AC-26, AC-27, AC-28, AC-29, AC-30, AC-33, AC-34, AC-35, AC-36 | Escaneo de claves y valores privados (incluidas la semilla del motor y la semilla narrativa, plan §5.1) en todas las respuestas, cuerpos de error y logs normales capturados de 20 partidas Fake; `title` y `discovery_time` = hechos; sin clave de hora del robo y su valor solo dentro de evidencias descubiertas que lo contengan; lugares sin `evidence_count`; evidencias de lugares no inspeccionados ausentes; reinspección estable; 409 concurrente con un Fake lento mientras un `GET` responde; hechos inválidos → 500 genérico; narrativa reintentada → 201; errores con mensajes de spec §9; `GET /games/{id}` sin `/api` → `index.html` y `/api/inexistente` → 404 JSON; reglas de imports por AST | M |
| T11 | Frontend: selector, carga, expediente (título, hora del hallazgo, descripción de lugares), lugares/evidencias, error, origen, enrutado propio con recarga y acceso directo (D12) | `fe/src/{App,router,api}.ts(x)`, `fe/src/components/{LevelSelector,GeneratingView,CaseFileView,LocationsPanel,EvidenceList,ErrorView}.tsx`, `fe/tests/*.test.tsx` | T10 | R-1, R-8, R-9, R-10, R-14, R-17, R-20 | AC-1, AC-12, AC-13, AC-15, AC-23, AC-24, AC-29, AC-31, AC-33, AC-34 | Vitest con `fetch` simulado: medio y difícil deshabilitados con "Próximamente"; estado de carga visible durante la promesa; expediente con título y hora del hallazgo y sin coartada; lugares con descripción y sin recuento; "Caso por plantillas" cuando `origin="template"` (Q-3 pendiente); mensaje de error genérico; el router resuelve `/games/{id}` desde `location.pathname`; el cuerpo de `POST /api/games` solo contiene `level` y la interfaz no maneja ni muestra semillas (plan §5.1) | M |
| T12 | E2E Playwright con `AI_PROVIDER=fake` — **cierra el primer vertical slice** | `fe/e2e/slice1.spec.ts`, `fe/playwright.config.ts` | T11 | R-1, R-8, R-9, R-10, R-11, R-14, R-20 | AC-1, AC-13, AC-14, AC-15, AC-29, AC-31, AC-33, AC-34 | Flujo completo; recarga y acceso directo a `/games/{id}` conservan lugares inspeccionados; expediente con título, hora del hallazgo y descripciones de lugar; DOM y red sin datos privados ni semillas (plan §5.1); Fake configurado para fallar → error y sin partida | P |
| T13 | Gateway MCP `detective-ai-gateway`: herramienta `case_narrate`, prompt `v1` (D9; implementado en T13), sustituido por `case_narrate.v2` (D18, Issue #24; `v1` se conserva por trazabilidad), `httpx` → Ollama con timeout `timeout_s − 2`, modo registro (D10), logs `WARNING` | `be/gateway/server.py`, `be/gateway/ollama_client.py`, `be/gateway/prompts/case_narrate.v1.md`, `be/gateway/prompts/case_narrate.v2.md` (D18), `be/tests/unit/test_gateway.py`, `be/tests/unit/test_prompt_v2.py` (D18) | T5 (en paralelo a T8–T12) | R-4; NFR-1 | AC-4, AC-14, AC-20 | Con `httpx.MockTransport`: envía `format`, `num_ctx=4096`, `seed`, `stream=false`, `keep_alive` corto; conexión rechazada → `UNAVAILABLE`; timeout → `TIMEOUT`; request > 16 KB o inválido → error; sin `GATEWAY_RECORD_DIR` no se escribe ningún archivo; stderr sin contenido del request ni de la respuesta; el gateway no importa `app.*` | M |
| T14 | `GatewaySessionManager` (sesión persistente, D7) y `McpAiProvider` (stdio, entorno, timeouts, reciclado) | `be/app/ai/mcp_session.py`, `be/app/ai/mcp_provider.py`, `be/app/main.py` (lifespan), `be/tests/integration/test_mcp_provider.py`, `be/tests/integration/test_mcp_session_lifecycle.py` | T7, T13 | R-4, R-15, R-16; NFR-1, NFR-3 | AC-15, AC-20, AC-28 | Subproceso real del gateway contra un Ollama falso (servidor HTTP de la stdlib): éxito; dos generaciones reutilizan el mismo PID; caída de Ollama → `AiUnavailable`; subproceso matado → la siguiente generación recrea la sesión; timeout del cliente → reciclado y PID terminado antes de devolver; arranque con gateway roto → la app arranca y responde `GET`; apagado del lifespan sin `RuntimeError` de cancel scope; solicitud simultánea durante una generación o recuperación → 409 o 503 sin llegar a Ollama (D16); recuperación que excede el plazo → error controlado dentro de 300 s y generación no disponible hasta resolver el estado (D16); se registran el tipo de bucle (Proactor o `FallbackProcess`) y los tiempos de arranque y reciclado | M |
| T15 | Prueba manual con Ollama real (1 caso), medición de cancelación y arnés de evals | `evals/s1/{run_eval.py,seeds.json,README.md}` | T14 | R-2–R-6, R-15; NFR-2, NFR-4, NFR-6 | AC-3, AC-10, AC-20, AC-32 | Smoke manual: 1 caso real persistido y validado; corte forzado durante una inferencia real con CPU de `ollama` y `/api/ps` registrados 30 s, sin asumir que terminar el gateway termina la inferencia (plan §2.1 puntos 8 y 9; D16); cancelación, recuperación y solicitud simultánea verificadas con Ollama real; `seeds.json` comprometido antes de la corrida; el arnés produce todos los artefactos de plan §13 con un Fake (dry-run) y solo activa `GATEWAY_RECORD_DIR` en su carpeta de resultados | M |
| T16 | Ejecución de la validación experimental NFR-6, rúbrica del director e informe; recalibrar D8 | `evals/s1/results/<run_id>/` | T15 | NFR-2, NFR-4, NFR-6, NFR-7, NFR-9 | AC-32 (parte humana) | Criterios de plan §13; resultado PASS/FAIL por criterio con evidencia; sin declarar `qwen2.5:3b` confirmado si falla alguno | M |
| T17 | Documentación viva: `architecture.md` (incluida la evolución y la sesión MCP persistente), `data-model.md`, `api.md`, instrucciones de arranque local, incluido `OLLAMA_NUM_PARALLEL=1` como requisito del entorno (D17) | `docs/specs/architecture.md`, `docs/specs/data-model.md`, `docs/specs/api.md` | T10 y T14 (contenido estable) | — (habilitadora) | — | Criterios de finalización verificables (sección siguiente) y revisión del `reviewer` contra el código y el plan | P |

**Orden recomendado:** T0 → T1 → (T2 ∥ T3 ∥ T8) → T4 → T5 → (T6 ∥ T13) →
T7 → T9 → T10 → T11 → T12 [slice completo con Fake] → T14 → T15 → T16;
T17 tras T10 y T14.

## Notas D19 (06/12/2026, Issue #24; plan §6.1, §7.3, §13.1, §17.1)

Estado (07/12/2026): Red → Green completados para T5, T6, T7, T9/T10, T13 y
T15-D19, con revisión del reviewer, aprobados por el director e integrados
(commit `8a9f4c0`). T15: smoke y `cut` exploratorios ejecutados (puerta
excepcional de 2,7 GB). **T16 y T16-D19 (evaluación oficial `run`, NFR-6) no
ejecutadas por insuficiencia de RAM**, al igual que la prueba con navegador
abierto (2,614 GB con Brave y 2,245 GB con Edge, < 2,7 GB). El director aceptó
la limitación de hardware sin reducir los umbrales; NFR-6 queda **sin
aprobar** y `qwen2.5:3b` sin confirmar. T17 ejecutada tras esa decisión.
Orden: T5-D19
→ (T6-D19 ∥ T13-D19) → T7-D19 → T9/T10-D19 → T15-D19 → T16-D19; T11/T12 solo
se vuelven a ejecutar. T17 quedó fuera de D19. Sin cambios en `schema.sql`, DTO,
frontend, motor, catálogo, modelo ni parámetros.

| Tarea | Cambio | Archivos de producción | Pruebas (Red primero) | AC |
|---|---|---|---|---|
| T5-D19 | Contrato sin evidencias: eliminar `NarrativeEvidence`, `NarrativeRequest.evidence`, `NarrativeLimits.evidence`, `NarrativeDraft.evidence` y `EVIDENCE_PREFIX`; `PROMPT_VERSION = "case_narrate.v3"`; `build_narrative_request` sin evidencias; `TemplateRenderer.render` sin E; `slot_keys` solo L y P | `be/contracts/narrative.py`, `be/app/agents/case_writer.py`, `be/app/domain/templates.py` | `be/tests/unit/test_narrative_contract.py`: request de 50 semillas sin clave `evidence` ni ningún `base_text` de evidencia; JSON Schema de `NarrativeDraft` sin `evidence`; draft con `evidence` → `ValidationError`; `limits` sin `evidence`; renderer sin E | AC-4, AC-14, AC-38 |
| T6-D19 | Validador según plan §7.3 (N-1 sin E; N-3/N-4/N-5 sin rama E; N-7 en todos los slots generados; N-8 sin objeto, no se emite (decisión del director, 06/12/2026); N-11 sin excepción); `merge_narrative` rellena E1..E5 desde `fact.base_text` en orden público | `be/app/domain/narrative_validator.py`, `be/app/domain/merge.py` | `be/tests/unit/test_narrative_validator.py` (actualizar casos con E; negativos AC-39 de plan §12); nueva `be/tests/unit/test_evidence_integrity.py`: integridad exacta, slot E en draft rechazado, 1.000 plantillas (validador + fusión), hechos = mismo objeto | AC-3, AC-6, AC-32, AC-38, AC-39 |
| T7-D19 | Patrón de slot seguro del `feedback` `[LP][1-9][0-9]?`; `FakeAiProvider` sin evidencias | `be/app/domain/generation_policy.py`, `be/app/ai/fake_provider.py` | `be/tests/unit/test_narrative_feedback.py` (`E1` → texto fijo sin eco; `L5`/`P4` → eco), `be/tests/unit/test_generation_policy.py` (drafts sin `evidence`; reintento AC-39) | AC-36, AC-39 |
| T9/T10-D19 | Solo pruebas: caso con origen `llm` y draft con textos L/P distintos del base → evidencias persistidas y servidas = `base_text` exacto, una vez, en su lugar y orden; ninguna antes de inspeccionar. Ajustar la redacción de la prueba de AC-33 («evidencia cuyo `base_text` contiene la hora») | — | `be/tests/unit/test_game_service.py`, `be/tests/integration/test_api.py` (y revisar `test_api_no_private_data.py`) | AC-16, AC-33, AC-38 |
| T13-D19 | Gateway a v3: nuevo `case_narrate.v3.md` (= v2 sin líneas ni límites de evidencia); `PROMPT_PATH` → v3; `_LIMIT_KINDS` sin `evidence`; v1 y v2 intactos | `be/gateway/prompts/case_narrate.v3.md`, `be/gateway/server.py` | nueva `be/tests/unit/test_prompt_v3.py` (v3 activo, sin `evidence` ni placeholders de evidencia, resto igual a v2, `meta` v3, SHA-256 de v1 y v2 sin cambios); `test_prompt_v2.py` (retirar o adaptar las aserciones de «v2 activo» y conservar las de integridad de v1/v2); `test_gateway.py` y `test_mcp_provider_unit.py` (fixtures sin `NarrativeEvidence`; `format` sin `evidence`) | AC-4, AC-14, AC-38 |
| T15-D19 | Arnés: `PROMPT_PATH` → v3; integridad exacta de evidencias del expediente final; comprobación de que los mensajes registrados no contienen `base_text` de evidencia; `detect_leaks`/`base_slot_texts` sin cambios de lógica | `evals/s1/run_eval.py`, `evals/s1/README.md` | `be/tests/unit/test_run_eval.py` (dry-run con Fake: integridad OK; un texto E alterado → fallo; request con evidencia → fallo) | AC-38 |
| T16-D19 | Nueva corrida autorizada con v3 y mismas semillas; informe por separado y con la nota de no comparabilidad con v1/v2 (plan §13.1) | `evals/s1/results/<run_id>/` | Criterios NFR-6 sin cambios + integridad exacta en todos los casos completados («n/n», decisión del director, 07/12/2026) + request sin evidencias en todos los casos | AC-32, AC-38 (evidencia experimental) |
| T11/T12 | Sin cambios de código; volver a ejecutar Vitest y Playwright (Fake) | — | Existentes | AC-1, AC-13, AC-34 |

## Criterios de finalización de T0 y T17

T0 y T17 son habilitadoras: no cubren AC ni añaden requisitos funcionales.
Se dan por terminadas solo si se cumplen todos sus criterios, con la salida
real de los comandos ejecutados por el orquestador.

**T0**

1. Autorización explícita del director para instalar, registrada antes de
   cualquier instalación (D11).
2. Existen exactamente las carpetas y archivos listados en la fila T0; `git
   status --untracked-files=all` no muestra archivos fuera de esa lista (salvo
   los lockfiles generados por los gestores de paquetes).
3. Solo se instalan los paquetes de la tabla de dependencias; las versiones
   instaladas se fijan en `be/pyproject.toml` y `fe/package.json` (+ lockfile).
4. Ejecutan limpio (código de salida 0): `pytest` (1 prueba trivial
   descubierta y en verde), `ruff check`, `vitest run` (renderiza `App`),
   `tsc --noEmit`, `playwright test --list` y `vite build`.
5. `experiments/`, `references/` y `.env` sin cambios ni nuevos archivos
   versionados.

**T17**

1. Existen `docs/specs/architecture.md`, `data-model.md` y `api.md`.
2. `api.md` enumera exactamente las rutas, DTO y códigos de error
   implementados en `be/app/api/` (comprobado contra el código por el
   `reviewer`); ningún DTO documentado contiene campos privados.
3. `data-model.md` coincide tabla a tabla y columna a columna con
   `be/app/infra/schema.sql`, incluida la clase pública/privada y los triggers.
4. `architecture.md` incluye el diagrama de componentes por capa, la
   evolución de plan §14 (sin modificar `docs/architecture/architecture-original.*`)
   y el ciclo de vida de la sesión MCP (D7).
5. Las instrucciones de arranque local fijan 1 worker, `127.0.0.1`, sin
   `--reload` y sin `GATEWAY_RECORD_DIR`.
6. El `reviewer` no informa discrepancias abiertas entre documentos, código y
   este plan.

## Dependencias propuestas para T0 (D11: selección aprobada; instalación NO autorizada todavía)

| Ámbito | Paquete | Uso | Tipo |
|---|---|---|---|
| Backend | Python 3.13 (ya instalado en el equipo de referencia) | Intérprete | Entorno |
| Backend | `fastapi` | API | Ejecución |
| Backend | `uvicorn` | Servidor ASGI local | Ejecución |
| Backend | `pydantic` (v2) | Modelos y validación | Ejecución |
| Backend | `mcp` (SDK oficial de Python) | Cliente y servidor stdio | Ejecución |
| Gateway | `httpx` (aprobado; además llega con `mcp`) | Cliente HTTP de Ollama | Ejecución |
| Backend | `pytest` | Pruebas (asíncronas con el plugin de `anyio`, que ya trae `anyio`) | Desarrollo |
| Backend | `ruff` | Linter y formato | Desarrollo |
| Evals | `psutil` (ya usado en el piloto) | Medición de RAM | Desarrollo |
| Frontend | Node.js LTS (a verificar en T0) | Entorno | Entorno |
| Frontend | `react`, `react-dom` | Interfaz | Ejecución |
| Frontend | `vite`, `@vitejs/plugin-react`, `typescript`, `@types/react`, `@types/react-dom` | Build y tipos | Desarrollo |
| Frontend | `vitest`, `jsdom`, `@testing-library/react` | Pruebas de componentes | Desarrollo |
| Frontend | `@playwright/test` + navegador Chromium | E2E | Desarrollo |

Sin `react-router-dom`, ESLint, Celery, Redis, colas ni ORM. `sqlite3` es de la
biblioteca estándar. Ollama y `qwen2.5:3b` ya están instalados (piloto).

## Matriz AC → T

| AC | Tareas | AC | Tareas |
|---|---|---|---|
| AC-1 | T10, T11, T12 | AC-20 | T7, T13, T14, T15 |
| AC-2 | T3, T4, T9 | AC-21 | T7 |
| AC-3 | T4, T6, T9, T15 | AC-22 | T7 |
| AC-4 | T5, T6, T7, T13 | AC-23 | T7, T9, T10, T11 |
| AC-5 | T3 | AC-24 | T1, T10, T11 |
| AC-6 | T3, T6 | AC-25 | T1, T8 |
| AC-7 | T2, T3 | AC-26 | T8, T10 |
| AC-8 | T2, T3, T6 | AC-27 | T8, T10 |
| AC-9 | T3 | AC-28 | T9, T10, T14 |
| AC-10 | T6, T15 | AC-29 | T8, T10, T11, T12 |
| AC-11 | T8 | AC-30 | T4, T9, T10 |
| AC-12 | T10, T11 | AC-31 | T11, T12 |
| AC-13 | T10, T11, T12 | AC-32 | T2, T6, T15, T16 |
| AC-14 | T5, T6, T10, T12, T13 | AC-33 | T3, T4, T6, T8, T10, T11, T12 |
| AC-15 | T7, T8, T9, T10, T11, T12, T14 | AC-34 | T3, T6, T10, T11, T12 |
| AC-16 | T10 | AC-35 | T7, T9, T10 |
| AC-17 | T10 | AC-36 | T7, T9, T10 |
| AC-18 | T3, T4 | AC-37 | T3, T4 |
| AC-19 | T3, T4 | AC-38 | T5, T6, T9, T10, T13, T15, T16 (D19) |
| | | AC-39 | T6, T7 (D19) |

**Cobertura:** 39/39 AC cubiertos (AC-38 y AC-39 con tareas D19 en verde; la evidencia experimental de T16-D19 está pendiente). T0 y T17 son habilitadoras y no cubren
ningún AC; tienen criterios de finalización verificables (plan §18.5).

## Matriz R / BR nuevos → T

| Elemento | Tareas |
|---|---|
| R-21 (fallo de hechos canónicos, sin reintento) | T3, T7, T9, T10 |
| R-22 (fallo narrativo, reintento ≤ 3 intentos y 300 s) | T6, T7, T9, T10 |
| BR-13 (4 lugares, distribución 2/1/1/1) | T3, T4 |
| BR-14 (clasificación de comprobaciones) | T3 (hechos y textos base), T6 (narrativa), T7 (política) |
