# Agentes de Detective AI

> **Estado: 13 de diciembre de 2026 (Issue #71, cierre documental).**
> Contrastado con `.claude/agents/*.md`, `.claude/skills/*/SKILL.md`,
> `.claude/settings.json` y el código de `backend/`. Desarrollo funcional
> congelado.

Hay **dos grupos de agentes** que no deben confundirse (CLAUDE.md §3):

- **A. Agentes de desarrollo:** construyen el software.
- **B. Agentes del juego:** funcionan dentro de Detective AI durante la
  partida.

## A. Agentes de desarrollo

### A.1 Definición

| Agente | Rol | Modelo / effort | `maxTurns` | Herramientas | Ámbito de escritura (por instrucción) | Skill precargada |
|---|---|---|---|---|---|---|
| Orquestador (sesión principal de Claude Code) | Coordinar, integrar, ejecutar comandos, pedir aprobación; único que hace Git de escritura y GitHub | Sesión principal | — | Todas, sujetas a `.claude/settings.json` | Todo el repositorio, con autorización | Ninguna precargada; usa `github-workflow` y `ai-development-log` con la herramienta Skill |
| `product-owner` | Historias, backlog, specs y criterios de aceptación | sonnet / medium | 20 | Read, Grep, Glob, Write, Edit | `docs/specs/` | `spec-driven-development` |
| `architect` | Arquitectura, modelo de datos, API, integraciones de IA, plan, tareas y ADR | opus / high | 25 | Read, Grep, Glob, Write, Edit | `docs/specs/` (architecture, data-model, api, planes, tareas, adr) | `spec-driven-development` |
| `developer` | Implementar tareas aprobadas (fase Green) | sonnet / medium | 40 | Read, Grep, Glob, Edit, Write | Código de producción | `test-driven-development` |
| `qa-engineer` | Pruebas (fase Red), diseño de evaluaciones y análisis de resultados | sonnet / medium | 30 | Read, Grep, Glob, Edit, Write | Pruebas, fixtures y artefactos de evaluación | `test-driven-development` |
| `reviewer` | Revisión de calidad, spec y seguridad; veredicto | opus / high | 20 | Read, Grep, Glob | Ninguno (solo lectura) | `project-code-review` |

Fuente: frontmatter de `.claude/agents/*.md`. Ningún subagente tiene Bash
ni la herramienta Skill.

### A.2 Skills (`.claude/skills/`)

| Skill | Usada por | Contenido |
|---|---|---|
| `spec-driven-development` | `product-owner`, `architect` (precarga) | Specify → Clarify → puerta de calidad → Plan → Tasks; plantillas `spec.md` y `plan.md` |
| `test-driven-development` | `qa-engineer`, `developer` (precarga) | Red → Green → Refactor con ejecución centralizada en el orquestador |
| `project-code-review` | `reviewer` (precarga) | Checklist, severidades y regla de veredicto |
| `github-workflow` | Orquestador | Issue → rama → commit → PR con puertas de autorización; plantillas de Issue y PR |
| `ai-development-log` | Orquestador | Procedimiento para las entradas `LOG-NNN` de `docs/ai-log.md` |

Ninguna Skill usa `allowed-tools`, `hooks`, `context` ni `shell`, ni incluye
scripts: una Skill no amplía permisos, e invocarla no es autorización del
director.

### A.3 Coordinación

El flujo completo está en CLAUDE.md §3 («Coordinación de los agentes de
desarrollo»). Resumen:

| Tarea | Secuencia |
|---|---|
| Nueva funcionalidad (SDD + TDD) | `product-owner` → aprobación → `architect` → aprobación → `qa-engineer` (rojo) → el director valida las pruebas → `developer` (verde) → `qa-engineer` (ejecución y evals) → `reviewer` → orquestador |
| Bug | `qa-engineer` → `developer` → `reviewer` |
| Refactor | `developer` → `reviewer` |
| Documentación o ajuste menor (ODD) | Solo el orquestador |
| Decisión técnica | `architect` (opciones) → director |

- **Ejecución centralizada:** solo el orquestador ejecuta comandos;
  `developer` y `qa-engineer` terminan con «Comandos solicitados» y se
  reanudan con la salida real.
- Los subagentes no lanzan otros subagentes; tras cada invocación con
  escritura, el orquestador revisa `git status` y el diff.
- El `reviewer` recibe del orquestador el diff y los resultados reales.

### A.4 Garantías técnicas frente a restricciones por instrucción

| Restricción | Mecanismo | Efectividad observada |
|---|---|---|
| Lectura de `.env` y `.env.*` | Regla `deny` en `.claude/settings.json` | **Efectiva**: Read sobre `.env` fue denegado (CLAUDE.md §3) |
| Git de escritura, `gh`, `sh -c`, `bash -c`, `env` | Reglas `ask` en `.claude/settings.json` | **No efectiva** en esta instalación de Claude Code Desktop (pruebas del 01/12/2026): ningún comando pidió autorización |
| Subagentes sin terminal; `reviewer` sin escritura | Lista `tools` del frontmatter | Técnica |
| Ámbitos de escritura de cada agente, comandos que acepta el orquestador, prohibición de instalar dependencias | Solo instrucciones (CLAUDE.md y definición del agente) | Depende del cumplimiento; **sin aislamiento absoluto** |

## B. Agentes del juego (implementados)

### B.1 Principios comunes

- Son **componentes del backend** (`backend/app/agents/`), sin estado y
  **sin herramientas**: construyen un request Pydantic autorizado, llaman al
  puerto `AiProvider` y parsean el draft. No validan su salida: lo hace el
  dominio.
- Llegan a Ollama a través de `McpAiProvider` → gateway MCP
  `detective-ai-gateway` (stdio, una sola sesión y un solo subproceso para
  las tres herramientas). Con `AI_PROVIDER=fake` usan `FakeAiProvider`.
- Las herramientas MCP **no son agentes**: validan el request (≤ 16 KB,
  `extra="forbid"`), renderizan el prompt versionado, llaman a Ollama y
  devuelven `{content, meta}` (con `prompt_version` y `prompt_sha256`) o
  `{error: UNAVAILABLE | TIMEOUT | PROVIDER_ERROR | INVALID_REQUEST}`.
- Una sola inferencia a la vez en todo el sistema (`GenerationGate`).
- Parámetros comunes de Ollama (`gateway/ollama_client.py`): `num_ctx`
  4096, `temperature` 0,7, `keep_alive` 2m, `stream=false`, `format` = JSON
  Schema del draft, `seed` del intento; margen del cliente HTTP
  `timeout_s − 2 s`. Modelo por defecto `qwen2.5:3b` (`OLLAMA_MODEL`), **no
  confirmado** por una evaluación oficial.

### B.2 Ficha por agente

| | Narrador del caso | Sospechoso | Evaluador |
|---|---|---|---|
| Clase | `CaseWriter` (`agents/case_writer.py`) | `SuspectAgent` (`agents/suspect_agent.py`) | `EvaluatorAgent` (`agents/evaluator_agent.py`) |
| Objetivo | Redactar los textos públicos de un caso cuyos hechos y solución ya fijó `CaseFactsEngine` | Responder una pregunta del jugador en el interrogatorio | Redactar la retroalimentación de la acusación final, **tras** el cierre |
| RF | RF01, RF02 | RF04, RF05 | RF09 |
| Herramienta MCP | `case_narrate` | `suspect_reply` | `accusation_feedback` |
| Prompt activo | `case_narrate.v3.md` (`PROMPT_VERSION = "case_narrate.v3"`, `contracts/narrative.py`) | Cooperativos: `suspect_reply.v4.md` (`SUSPECT_PROMPT_VERSION`); no cooperativos (evasivos de Difícil): `suspect_reply.evasive.v2.md` (`EVASIVE_PROMPT_VERSION`), ambos en `contracts/suspect.py` | `accusation_feedback.v1.md` (`FEEDBACK_PROMPT_VERSION`, `contracts/accusation.py`) |
| Mensajes | Un mensaje `user` con el prompt y los datos JSON al final | `system` (prompt) + `user` con solo datos entre `<<<DATOS_JSON` y `DATOS_JSON>>>`, `<` y `>` escapados | Igual que el Sospechoso |
| Contexto autorizado | Ambientación, título, víctima (con la hora del hallazgo), objeto, lugares y sospechosos con sus textos base y límites | Datos públicos del caso; su perfil, `cooperative`, coartada declarada, secreto y hechos autorizados; su paradero real solo si no es el culpable y todo su paradero está en el lugar de su coartada (S4-BR-10); de los demás, solo nombre y rol; hasta 6 preguntas previas **sin** respuestas (S2-D-13); el mensaje como dato | Título, víctima, objeto, hora del hallazgo, nombres de sospechosos y lugares; culpable, método, motivo y cronología legible; acusado, motivo elegido, evidencias citadas con `pertinent`, razonamiento (como dato); resultado determinista ya guardado (`build_evaluator_input`) |
| Nunca recibe | Culpable, método, motivo, cronología, coartadas, secretos, postura, semillas ni evidencias (D19) | La solución, el culpable como etiqueta, el contexto privado de otros sospechosos, evidencias, ids ni semillas | Ids, claves canónicas, semillas, contexto privado de sospechosos, evidencias no citadas ni conversaciones |
| Validador | Esquema `NarrativeDraft` + `NarrativeValidator` N-1..N-11 (N-8 reservada) | Esquema `SuspectReplyDraft` (fallo → S-0) + `SuspectReplyValidator` S-1..S-10, igual para todos los sospechosos | Esquema `AccusationFeedbackDraft` + `FeedbackValidator` F-1..F-7 |
| Reintentos | `GenerationPolicy`: 300 s, 3 intentos, `MIN_ATTEMPT_S` 60, feedback fijo (máx. 12); `AiUnavailable` no se reintenta | `ReplyPolicy` (`RetryCore`): 60 s compartidos, 3 intentos, `MIN_ATTEMPT_S` 10, feedback fijo por código (máx. 4); límite duro 55 s | `FeedbackPolicy` (`RetryCore`): mismas constantes que `ReplyPolicy`; límite duro 55 s |
| Fallback / error | `NARRATIVE_FALLBACK=on`: textos base de `TemplateRenderer` (mismo validador); si no, 503/502/504 | Sin fallback: 503 `SUSPECT_UNAVAILABLE`, 502 `REPLY_FAILED` o 504 `REPLY_TIMEOUT`; nada se guarda | Retroalimentación mínima determinista con aviso (`source="fallback"`); la acusación y la puntuación no cambian |
| Presupuesto de contexto | `num_ctx` 4096, `num_predict` 1500 | `num_predict` 400; bloque de datos ≤ `DATA_BUDGET_CHARS` = (4096 − 400) × 3 − 1.200 = 9.888 caracteres; se descartan preguntas antiguas completas; reserva del prompt 1.200 caracteres | `num_predict` 500; límites del contrato (≤ 5 sospechosos, ≤ 4 lugares, ≤ 8 líneas de cronología, 1..5 evidencias, razonamiento ≤ 1.000, texto ≤ 1.200) |
| Semilla | Semilla narrativa + intento (no se persiste) | `secrets.randbits(63)` del turno + intento | `secrets.randbits(63)` + intento |

El gateway elige el prompt del Sospechoso por `me.cooperative` y responde
`INVALID_REQUEST` si `prompt_version` no corresponde
(`gateway/server.py`).

### B.3 Agentes previstos que no se implementaron como agentes

- **Pistas:** componente determinista del dominio (`hints.py` y
  `hint_service.py`, S4-D-5). Sin prompt, herramienta MCP ni IA; límites
  3/1/0 por nivel; nunca recibe la solución.
- **Imágenes (RF13):** excluido formalmente por el director el 13/12/2026.
  Los retratos de sospechosos son SVG generados por código a partir del
  nombre (`frontend/src/portrait.ts`), **sin IA**.
- **Validador de coherencia:** nunca fue un agente; es código de dominio
  (`coherence.py`).

### B.4 Historial de prompts del Sospechoso

| Versión | Estado |
|---|---|
| `suspect_reply.v1`, `v2`, `v3`, `evasive.v1` | Conservados intactos como evidencia (S2-D-12, S2-D-13, S4-D-19), con SHA-256 fijado en pruebas |
| `suspect_reply.v4`, `suspect_reply.evasive.v2` | **Activos** desde el 13/12/2026 (Issue #63, LOG-034) |
| `suspect_reply.v5`, `suspect_reply.evasive.v3` | Probados con `qwen2.5:3b` y **descartados** por el director el 13/12/2026: igualaban o empeoraban a v4 en casi todas las métricas heurísticas. No están en el repositorio (LOG-036, Issue #69) |

Limitaciones conocidas de v4 (LOG-036): repite la coartada sin que se la
pidan, puede revelar el secreto sin pregunta directa, inventa edades,
confunde a veces la hora del robo con la del descubrimiento y un evasivo
puede ceder bajo presión. La evaluación oficial de S2 se ejecutó con v4
(LOG-037) y **no cumple** el umbral: 74,5 % de turnos con respuesta aprobada
frente a ≥ 90 %. Fugas y rúbrica, pendientes del director.
