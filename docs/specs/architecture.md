# Arquitectura — Detective AI (Slices 1 y 2)

- **Estado:** documentación viva. S1: T17 (Issue #24), 07/12/2026. S2:
  S2-T16 (Issue #26), contrastada con el código de `backend/app/`,
  `backend/gateway/`, `backend/contracts/` y `frontend/src/` de la rama
  `feat/slice-2-suspect-prompt-v2` a fecha 08/12/2026. No cambia requisitos,
  contratos ni código.
- **Fuentes:** specs `docs/specs/slice-1/spec.md` y
  `docs/specs/slice-2/spec.md`; planes `docs/specs/slice-1/plan.md` (§1, §2,
  §10, §11, §13.2, §14, §15) y `docs/specs/slice-2/plan.md` (§1 a §6, §10 a
  §13; decisiones S2-D-1 a S2-D-14); `docs/architecture/architecture-original.md`
  (sin modificar).
- **Documentos relacionados:** [`api.md`](api.md) y
  [`data-model.md`](data-model.md).

## 1. Alcance

- **Slice 1:** generación híbrida de un caso de nivel fácil, expediente
  público e inspección de lugares con revelación de evidencias (RF01, RF02,
  RF03, RF06 y RF12).
- **Slice 2:** interrogatorio por texto de los 3 sospechosos con memoria
  persistente y aislada por partida y sospechoso (RF04 y RF05, nivel fácil).

Fuera de S1 y S2: pistas, acusación, evaluación de la acusación e imágenes.

## 2. Diagrama de componentes por capa

```mermaid
flowchart TB
    subgraph UI["Interfaz - React + TypeScript + Vite"]
        SPA["App + router propio<br/>LevelSelector, GeneratingView, CaseFileView,<br/>LocationsPanel, EvidenceList, InterrogationPanel, ErrorView"]
        APIC["api.ts - fetch con AbortController<br/>320 s generacion, 75 s turnos"]
        SPA --> APIC
    end

    subgraph API["API - FastAPI, Uvicorn 1 worker, 127.0.0.1"]
        ROUTES["api/routes.py<br/>api/dto.py - extra=forbid<br/>api/errors.py - errores fijos"]
    end

    subgraph DOM["Dominio - sin dependencias de IA"]
        GATE["GenerationGate compartido<br/>una inferencia a la vez, sin cola"]
        GS["GameService - limite 295 s"]
        GP["GenerationPolicy - plazo, 3 intentos, feedback, fallback"]
        FE["CaseFactsEngine + catalogs/easy_v1"]
        CV["CoherenceValidator - hechos"]
        NV["NarrativeValidator - N-1..N-11"]
        TR["TemplateRenderer - textos base"]
        MG["merge_narrative - E1..E5 = base_text, D19"]
        IS["InterrogationService<br/>limite duro 55 s, 20 turnos por sospechoso"]
        IC["interrogation.py<br/>build_suspect_context, validate_player_message,<br/>history_window de 6 turnos"]
        RP["ReplyPolicy - 60 s compartidos,<br/>3 intentos, feedback fijo"]
        SV["SuspectReplyValidator - S-1..S-10"]
        LEX["lexicon.py - helpers lexicos compartidos"]
        PORTS["Puertos: AiProvider, NarrativeWriter, SuspectResponder,<br/>FactsEngine, CaseRepository, InterrogationRepository, Clock"]
    end

    subgraph AGT["Agentes del juego"]
        CW["agents/case_writer.py - CaseWriter<br/>NarrativeRequest sin solucion ni evidencias"]
        SA["agents/suspect_agent.py - SuspectAgent<br/>sin herramientas; historial solo con preguntas, S2-D-13;<br/>presupuesto por caracteres, S2-D-11"]
    end

    subgraph AIL["Capa de IA - adaptadores"]
        MCPP["McpAiProvider - _call_tool comun"]
        GSM["GatewaySessionManager - sesion MCP persistente, D7"]
        FAKE["FakeAiProvider - AI_PROVIDER=fake"]
    end

    subgraph CT["Compartido"]
        CONTRACTS["contracts/narrative.py - NarrativeRequest, NarrativeDraft<br/>contracts/suspect.py - SuspectReplyRequest,<br/>SuspectReplyDraft, SUSPECT_PROMPT_VERSION"]
    end

    subgraph GW["Gateway MCP detective-ai-gateway - subproceso, stdio"]
        TOOL["herramienta case_narrate<br/>prompt case_narrate.v3.md, un mensaje user"]
        STOOL["herramienta suspect_reply<br/>prompt suspect_reply.v3.md,<br/>system + user con datos delimitados"]
        OC["OllamaClient - httpx"]
        TOOL --> OC
        STOOL --> OC
    end

    subgraph INFRA["Persistencia"]
        REPO["SqliteCaseRepository<br/>CaseRepository + InterrogationRepository"]
        DB[("SQLite<br/>schema.sql + schema_v2.sql, user_version 2")]
        REPO --> DB
    end

    OLLAMA["Ollama - qwen2.5:3b, no confirmado<br/>OLLAMA_NUM_PARALLEL=1"]

    APIC -- "HTTP JSON /api" --> ROUTES
    ROUTES --> GS
    ROUTES --> IS
    GS -- "hold" --> GATE
    IS -- "hold" --> GATE
    GS --> FE
    GS --> GP
    GP --> CV
    GP --> NV
    GP --> TR
    GP --> MG
    GP -- "NarrativeWriter" --> CW
    IS --> IC
    IS --> RP
    RP --> SV
    NV -.-> LEX
    SV -.-> LEX
    RP -- "SuspectResponder" --> SA
    CW -- "AiProvider" --> MCPP
    SA -- "AiProvider" --> MCPP
    CW -. "modo fake" .-> FAKE
    SA -. "modo fake" .-> FAKE
    MCPP --> GSM
    GSM -- "MCP stdio, call_tool case_narrate" --> TOOL
    GSM -- "MCP stdio, call_tool suspect_reply" --> STOOL
    OC -- "HTTP POST /api/chat" --> OLLAMA
    GS -- "CaseRepository, en hilo" --> REPO
    IS -- "InterrogationRepository, en hilo" --> REPO
    CW -.-> CONTRACTS
    SA -.-> CONTRACTS
    TOOL -.-> CONTRACTS
    STOOL -.-> CONTRACTS
```

El backend sirve también la interfaz compilada (`frontend/dist`) en el mismo
origen cuando existe; en desarrollo, Vite hace de proxy de `/api` hacia
`127.0.0.1:8000`.

`main._compose` crea **un solo** repositorio, un solo proveedor de IA y una
sola instancia de `GenerationGate`, que reciben tanto `GameService` como
`InterrogationService` (S2-D-6). Con `AI_PROVIDER=mcp`, el mismo
`McpAiProvider` (y por tanto la misma sesión MCP y el mismo subproceso del
gateway) atiende `case_narrate` y `suspect_reply` (S2-D-3).

## 3. Componentes y responsabilidades

| Capa | Componente (archivo) | Responsabilidad |
|---|---|---|
| Interfaz | `frontend/src/App.tsx`, `router.ts`, `components/*`, `api.ts` | Selección de nivel, espera de la generación, expediente, inspección, interrogatorio y errores. Rutas `/` y `/games/{id}` sin librería de routing (D12) |
| Interfaz | `components/InterrogationPanel.tsx` (dentro de `CaseFileView`) | Selector de sospechoso (nombre y rol), historial, campo de hasta 500 caracteres con contador, envío, carga, error y aviso de límite (S2-D-9) |
| API | `app/api/routes.py`, `dto.py`, `errors.py` | Validación de entradas, DTO públicos, mapeo de errores (ver `api.md`) |
| Composición | `app/main.py`, `app/config.py` | Raíz de composición, lifespan, gate compartido, configuración por variables de entorno, montaje de la interfaz |
| Dominio | `app/domain/game_service.py` | `GameService` (crear, leer, inspeccionar) y `GenerationGate` (una sola inferencia; la segunda se rechaza, no se encola) |
| Dominio | `app/domain/generation_policy.py` | Plazo, intentos, feedback, fallback y clasificación de fallos de la generación |
| Dominio | `app/domain/facts_engine.py`, `catalogs/easy_v1.py` | `CaseFactsEngine.generate(level, seed)`: todos los hechos canónicos y la solución |
| Dominio | `app/domain/coherence.py` | `CoherenceValidator` sobre hechos y textos base (fallo → R-21) |
| Dominio | `app/domain/narrative_validator.py` | `NarrativeValidator` determinista sobre los textos generados (fallo → R-22). No juzga semántica (NFR-7) |
| Dominio | `app/domain/lexicon.py` | Helpers léxicos compartidos por `NarrativeValidator` y `SuspectReplyValidator` (normalización, horas, nombres, idioma, ids internos), extraídos en S2-T2 sin cambio de comportamiento |
| Dominio | `app/domain/templates.py` | `TemplateRenderer`: draft con los textos base (oráculo y fallback) |
| Dominio | `app/domain/merge.py` | `merge_narrative`: `ApprovedCase` = hechos (misma identidad) + textos por slot + E1..E5 canónicas |
| Dominio | `app/domain/interrogation.py` | Modelos inmutables (`InterrogationDossier`, `SuspectContext`, `Turn`); `validate_player_message`; `build_suspect_context`; `history_window` (últimos 6 turnos) |
| Dominio | `app/domain/interrogation_service.py` | `InterrogationService`: listar la conversación y enviar un mensaje con gate compartido, límite de 20 turnos, límite duro y persistencia de un turno por fila |
| Dominio | `app/domain/reply_policy.py` | `ReplyPolicy`: plazo del turno compartido por los intentos, 3 intentos, feedback fijo y clasificación de fallos |
| Dominio | `app/domain/reply_validator.py` | `SuspectReplyValidator`: reglas deterministas S-1..S-10 y `feedback_for` (frases fijas, máximo 4) |
| Dominio | `app/domain/models.py`, `ports.py` | Modelos inmutables y puertos (`AiProvider.narrate_case` y `suspect_reply`, `SuspectResponder`, `InterrogationRepository`, `TurnConflict`) |
| Agente del juego | `app/agents/case_writer.py` | Generador de casos: construye `NarrativeRequest` (solo datos públicos y textos base) y parsea `NarrativeDraft` |
| Agente del juego | `app/agents/suspect_agent.py` | Agente Sospechoso: sin estado ni herramientas. `SuspectContext` + preguntas de la ventana + mensaje + feedback → `SuspectReplyRequest`; aplica el presupuesto por caracteres y parsea `SuspectReplyDraft` |
| IA | `app/ai/mcp_provider.py` | `McpAiProvider`: `narrate_case` y `suspect_reply` sobre un `_call_tool` común; mapea errores sin texto del proveedor |
| IA | `app/ai/mcp_session.py` | `GatewaySessionManager`: dueño único de la sesión y del subproceso del gateway |
| IA | `app/ai/fake_provider.py` | `FakeAiProvider`: colas guionizadas separadas para `narrate_case` y `suspect_reply` (pruebas y `AI_PROVIDER=fake`) |
| Compartido | `contracts/narrative.py`, `contracts/suspect.py` | Contratos Pydantic de la frontera MCP; no importan `app.*` |
| Frontera MCP | `gateway/server.py`, `gateway/ollama_client.py`, `gateway/prompts/` | Herramientas `case_narrate` y `suspect_reply`: validan el request (≤ 16 KB), renderizan el prompt versionado y llaman a Ollama. No validan hechos ni reintentan |
| Persistencia | `app/infra/sqlite_repository.py`, `schema.sql`, `schema_v2.sql`, `schema_sql.py`, `system_clock.py` | Migración v0/v1 → v2, inserción transaccional, lecturas públicas, progreso, turnos y la única lectura privada (dossier) (ver `data-model.md`) |

**Regla de dependencias** (planes de S1 §1 y de S2 §1, verificada por
`tests/architecture/test_imports.py`):

- `domain` no importa `api`, `ai`, `agents`, `infra`, `gateway`, `httpx` ni
  `mcp`. Sí usa constantes de `contracts.suspect` (límites de mensaje,
  respuesta, historial y feedback).
- `gateway` no importa `app.*` (solo `contracts`); `contracts` no importa
  `app.*`.
- `api` no importa `infra` (usa `GameService` e `InterrogationService`).
  De `app.domain.interrogation` solo importa `InvalidMessage`; de
  `app.domain.reply_policy`, solo `ReplyFailed` y `ReplyTimeout`; nada de
  `reply_validator` ni de `lexicon`.

## 4. Flujo extremo a extremo de la generación (S1)

1. La SPA pide `GET /api/levels` y después `POST /api/games {"level":"easy"}`
   y muestra la vista de espera.
2. `GameService.create_game` toma el `GenerationGate`; si ya está ocupado
   (por otra generación o por un turno), lanza `GenerationInProgress` (409)
   sin esperar.
3. Dos semillas independientes de 63 bits (`secrets.randbits`): la del motor
   (privada, se persiste en `case_solution`) y la narrativa (no se persiste).
4. `CaseFactsEngine.generate` fija los hechos y la solución;
   `GenerationPolicy.generate` los valida y obtiene la narrativa (§5).
5. `merge_narrative` compone el `ApprovedCase`; `save_new_case` lo persiste en
   un hilo (`anyio.to_thread.run_sync`) y en una sola transacción, fuera del
   límite duro, para no descartar un caso ya aprobado.
6. 201 `{"game_id"}`; la SPA navega a `/games/{id}`, pide el expediente e
   inspecciona lugares para revelar evidencias.

## 5. Flujo híbrido de generación

```mermaid
flowchart TD
    A["Semillas motor y narrativa"] --> B["CaseFactsEngine.generate"]
    B --> C{"CoherenceValidator"}
    C -- "falla" --> X1["GenerationFailed facts - 500, sin LLM ni reintento"]
    C -- "ok" --> D["Intento n: CaseWriter construye NarrativeRequest<br/>sin solucion ni evidencias, con feedback"]
    D --> E["McpAiProvider - case_narrate v3 - Ollama<br/>seed = narrative_seed + n"]
    E -- "AiUnavailable" --> K
    E --> F{"NarrativeDraft valido por esquema?"}
    F -- "no" --> R["Fallo reintentable + feedback fijo N-1"]
    F -- "si" --> G{"NarrativeValidator"}
    G -- "ok" --> M["merge_narrative: textos LLM + E1..E5 base_text<br/>origin = llm"]
    G -- "falla" --> R2["Fallo reintentable + feedback por slot"]
    R --> H{"Quedan intentos y tiempo >= 60 s?"}
    R2 --> H
    H -- "si" --> D
    H -- "no" --> K{"Ultimo fallo por timeout?"}
    K -- "si" --> X2["GenerationTimeout - 504"]
    K -- "no" --> L{"NARRATIVE_FALLBACK=on?"}
    L -- "si" --> T["TemplateRenderer + mismo NarrativeValidator<br/>origin = template"]
    L -- "no" --> X3["503 si no disponible, 502 si narrativa invalida"]
    T --> M2["merge_narrative con E1..E5 base_text"]
```

Detalles (código de `generation_policy.py`, `case_writer.py`, `merge.py`,
`gateway/`):

- **Hechos primero.** El motor fija todos los hechos canónicos y la solución
  antes de llamar al LLM. Si `CoherenceValidator` los rechaza, la generación
  se detiene sin llamar al LLM ni activar el fallback (R-21).
- **Petición sin solución.** `build_narrative_request` envía solo ambientación,
  título, víctima (con la hora del hallazgo), objeto, lugares (`L1`..`L4`) y
  sospechosos (`P1`..`P3`) con sus textos base y límites. Nunca culpable,
  método, motivo, cronología, coartadas, secretos, postura, semillas del
  motor ni, desde D19, evidencias.
- **Prompt `case_narrate.v3`** (`PROMPT_VERSION`; `PROMPT_PATH` del gateway).
  Los datos se insertan al final como JSON y se declaran datos, no
  instrucciones. Objetivo orientativo del 80 % de cada límite (no es regla de
  validación). v1 y v2 se conservan intactos por trazabilidad.
- **Llamada a Ollama:** `POST /api/chat`, `stream=false`,
  `format = NarrativeDraft.model_json_schema()`, `num_ctx` 4096,
  `temperature` 0,7, `num_predict` 1500, `seed` narrativa, `keep_alive` 2m.
  El gateway no parsea el draft; devuelve `{content, meta}` o
  `{error: UNAVAILABLE | TIMEOUT | PROVIDER_ERROR | INVALID_REQUEST}`.
- **Validación en dos pasos:** esquema Pydantic (`NarrativeDraft`,
  `extra="forbid"`) y `NarrativeValidator` (N-1 estructura y longitud; N-2 ids
  internos; N-3 nombres; N-4 horas; N-5 lugares según el contexto del slot;
  N-6 autoría; N-7 información privada; N-9 idioma y marcadores; N-10 textos
  de lugar; N-11 hora del robo; N-8 reservada y no emitida desde D19).
- **Reintentos con feedback** (D18): máximo 3 intentos con los **mismos**
  hechos. Si el proveedor no está disponible (`AiUnavailable`), no se
  reintenta: se pasa directamente a la conclusión (fallback o 503). El
  feedback son frases fijas en español con el slot (solo si cumple
  `victim`, `item` o `[LP][1-9][0-9]?`), longitudes y límites; nunca texto
  del modelo ni datos del caso; como máximo 12 entradas. N-5 tiene dos
  frases explicativas (lugar ajeno y lugar en slot no permitido).
- **Evidencias siempre canónicas (D19):** el draft no tiene evidencias;
  `merge_narrative` rellena E1..E5 con `EvidenceFact.base_text` en orden
  público, tanto con origen `llm` como `template`.
- **Fallback configurable** (`NARRATIVE_FALLBACK`, `off` por defecto): si
  está activo y la narrativa falló por invalidez o por indisponibilidad, el
  `TemplateRenderer` produce los textos base, que pasan por el **mismo**
  `NarrativeValidator`, y el caso se persiste con `origin="template"`. No se
  activa ante fallos de hechos ni cuando el último intento terminó por
  timeout.
- **Modo `AI_PROVIDER=fake`:** `FakeAiProvider` devuelve los textos base
  (`FAKE_AI_MODE=valid`) o `AiUnavailable` (`unavailable`); el caso se
  persiste con `origin="template"` y `model_id="fake"` (BR-10).

## 6. Flujo de un turno de interrogatorio (S2)

```mermaid
flowchart TD
    A["POST messages de un sospechoso"] --> B{"validate_player_message"}
    B -- "falla" --> X1["422 INVALID_MESSAGE, sin IA"]
    B -- "ok" --> C{"Partida existe y el sospechoso es suyo?"}
    C -- "no" --> X2["404 SUSPECT_NOT_FOUND, sin IA"]
    C -- "si" --> D{"Gate compartido libre?"}
    D -- "no" --> X3["409 INFERENCE_IN_PROGRESS, sin cola"]
    D -- "si" --> E{"Menos de 20 turnos?"}
    E -- "no" --> X4["409 TURN_LIMIT_REACHED, sin IA"]
    E -- "si" --> F["Intento n, bajo el limite duro de 55 s:<br/>SuspectAgent construye SuspectReplyRequest con el contexto autorizado,<br/>las preguntas de hasta 6 turnos, el mensaje y el feedback"]
    F --> G["McpAiProvider - suspect_reply v3 - Ollama<br/>seed = semilla del turno + n"]
    G -- "AiUnavailable" --> X5["503 SUSPECT_UNAVAILABLE, sin reintento"]
    G -- "AiTimeout o AiProviderError" --> R3["Fallo reintentable, conserva el feedback anterior"]
    G --> H{"SuspectReplyDraft valido por esquema?"}
    H -- "no" --> R["Fallo reintentable + feedback fijo S-0"]
    H -- "si" --> I{"SuspectReplyValidator S-1..S-10"}
    I -- "falla" --> R2["Fallo reintentable + feedback por codigo, maximo 4"]
    I -- "ok" --> P["append_turn: una fila en BEGIN IMMEDIATE,<br/>dentro del gate y fuera del limite duro"]
    P --> OK["201 turno + turns_remaining"]
    R --> J{"Quedan intentos y timeout del intento >= 10 s?"}
    R2 --> J
    R3 --> J
    J -- "si" --> F
    J -- "no" --> K{"Ultimo fallo por timeout?"}
    K -- "si" --> X6["504 REPLY_TIMEOUT"]
    K -- "no" --> X7["502 REPLY_FAILED"]
```

Detalles (código de `interrogation_service.py`, `interrogation.py`,
`reply_policy.py`, `reply_validator.py`, `suspect_agent.py`,
`contracts/suspect.py` y `gateway/server.py`):

- **Orden de las comprobaciones:** mensaje (422) → dossier y pertenencia del
  sospechoso (404) → gate (409 `INFERENCE_IN_PROGRESS`) → límite de 20
  turnos (409 `TURN_LIMIT_REACHED`, comprobado con el gate tomado). Ninguna
  de ellas llama a la IA. `GET …/conversation` no toma el gate: las lecturas
  nunca esperan a una inferencia.
- **Mensaje del jugador** (`validate_player_message`): NFC, recorte de
  espacios, 1..500 caracteres; rechaza los caracteres de control `Cc` (salvo
  `\n`), los `Cs` y los controles bidireccionales. La excepción nunca lleva el
  texto rechazado.
- **Contexto autorizado** (`build_suspect_context`, S2-D-1, spec §6): datos
  públicos del caso (título, hora del hallazgo, víctima, objeto, lugares con
  su descripción pública), su perfil, su atributo cooperativo, su coartada
  declarada, su secreto, sus hechos autorizados y, **solo si no es el
  culpable**, su paradero real; de los otros dos sospechosos, solo nombre y
  rol. Sin identificadores ni claves canónicas.
- **Historial al LLM solo con preguntas (S2-D-13):** `InterrogationService`
  pasa `history_window(turns)` (los últimos 6 `Turn` completos) a
  `ReplyPolicy`, que los entrega al agente y al validador. El agente proyecta
  solo la pregunta (`HistoryTurn{player}`); las respuestas guardadas nunca
  viajan al LLM. SQLite, la API y la interfaz conservan los turnos completos.
- **Presupuesto por caracteres (S2-D-11):** `_fit_history` mide el bloque de
  datos tal como se envía (`request_data_chars`: JSON compacto, sin nulos y
  con `<`/`>` escapados) y descarta **turnos completos, empezando por los más
  antiguos**, hasta que cabe en `DATA_BUDGET_CHARS` = (4096 − 400) × 3 −
  1.200 = 9.888. Nunca recorta el caso, el perfil, el feedback ni el mensaje
  actual, y no modifica el historial persistido. Es una aproximación de 3
  caracteres por token, no un recuento de tokens.
- **Herramienta `suspect_reply` (S2-D-3):** valida `timeout_s` (finito y
  positivo), `seed` (entero) y el request (≤ 16 KB, `SuspectReplyRequest`
  con `extra="forbid"`; un historial con respuestas es `INVALID_REQUEST`).
  Envía a Ollama dos mensajes: `system` con el prompt versionado y `user` con
  **solo** los datos entre los delimitadores fijos `<<<DATOS_JSON` y
  `DATOS_JSON>>>`. Opciones: `format = SuspectReplyDraft.model_json_schema()`,
  `num_ctx` 4096, `temperature` 0,7, `num_predict` 400, `keep_alive` 2m y
  `seed` del intento. Devuelve `{content, meta}` (con `prompt_version` y
  `prompt_sha256`) o `{error: UNAVAILABLE | TIMEOUT | PROVIDER_ERROR |
  INVALID_REQUEST}`, igual que `case_narrate`.
- **Prompt activo `suspect_reply.v3`** (`SUSPECT_PROMPT_VERSION`,
  `SUSPECT_PROMPT_PATH`; S2-D-13). Es idéntico para los 3 sospechosos. v1
  (smoke de LOG-021) y v2 (S2-D-12) se conservan intactos como evidencia. Las
  reglas del prompt están en el plan de S2, §2.4; v3 cabe en
  `SYSTEM_PROMPT_RESERVE_CHARS` (1.200) junto con los delimitadores.
- **Validación en dos pasos:** esquema `SuspectReplyDraft` (`{reply}`,
  `extra="forbid"`; fallo → feedback fijo S-0) y `SuspectReplyValidator`,
  puro y determinista, igual para los 3 sospechosos y sin usar la identidad
  del culpable:

  | Regla | Rechaza |
  |---|---|
  | S-1 | Respuesta vacía o de más de 800 caracteres |
  | S-2 | Identificadores internos (UUID, patrones de S1, slots, tokens `snake_case`) |
  | S-3 | Personas ajenas al caso (pool del catálogo y honoríficos) |
  | S-4 | Horas que no son el inicio o el fin de **su** coartada o la del hallazgo, y horas «sueltas» |
  | S-5 | Lugares del catálogo que no son del caso |
  | S-6 | Cambio de coartada: (a) una hora de su coartada junto a otro lugar del caso; (b) un verbo de presencia en primera persona seguido de otro lugar del caso, sin negación en la frase; (c) desde S2-D-14, un verbo de desplazamiento con tilde (`fui`, `volví`, `bajé`…) seguido inmediatamente de `a`, `al`, `hacia` o `hasta` y otro lugar del caso, o `me encontraba` o `me encontré` seguido inmediatamente de `en` y otro lugar del caso (artículo opcional), sin negación en la frase. Detalle normativo en el plan §3 de Slice 2 |
  | S-7 | Autoría, confesión o palabras clave de **todos** los métodos y motivos del catálogo |
  | S-8 | Idioma, marcadores y ruptura de personaje (lista cerrada) |
  | S-9 | Secreto o enunciado de coartada de **otro** sospechoso, y nombres de campos o delimitadores del contrato |
  | S-10 | Casi duplicado (Jaccard ≥ 0,7 sobre trigramas) de una respuesta guardada de la ventana ante una pregunta no equivalente; no juzga respuestas de menos de 8 palabras (S2-D-12) |

  El validador es léxico (S2-NFR-7): no detecta contradicciones
  parafraseadas.
- **Feedback seguro:** frase fija por código, sin texto del modelo ni del
  jugador; en S-1 solo la longitud y el límite; como máximo 4 entradas.
- **Persistencia:** solo una respuesta aprobada produce una fila
  (`append_turn`, `BEGIN IMMEDIATE`). Cualquier fallo deja 0 filas nuevas.
  Un índice ya ocupado lanza `TurnConflict` (sin sobrescribir); dentro del
  gate es inalcanzable y, si ocurriera, terminaría en 500 `INTERNAL_ERROR`
  (riesgo residual aceptado, plan de S2 §13).
- **Modo `AI_PROVIDER=fake`:** con `FAKE_AI_MODE=valid`, `FakeAiProvider`
  responde con el enunciado de la coartada declarada en el primer turno y con
  una frase fija breve (`FAKE_FOLLOW_UP_REPLY`, menos de 8 palabras) cuando
  hay historial; con `unavailable`, lanza `AiUnavailable` (503).

## 7. Concurrencia y plazos

| Parámetro | Valor | Dónde |
|---|---|---|
| Plazo total `DEADLINE_S` (generación) | 300 s | `GenerationPolicy` |
| Intentos `MAX_ATTEMPTS` (generación) | 3 | `GenerationPolicy` |
| `RESERVE_S` / `QUIESCE_S` (generación) | 5 s / 5 s | `GenerationPolicy`, `mcp_session` |
| `MIN_ATTEMPT_S` (generación) | 60 s (no se reintenta con menos) | `GenerationPolicy` |
| Timeout por intento (generación y turno) | `restante − RESERVE_S − QUIESCE_S` | `GenerationPolicy`, `ReplyPolicy` |
| Límite duro (generación) | `DEADLINE_S − QUIESCE_S` = 295 s (`asyncio.timeout`) | `GameService` |
| Plazo del turno `TURN_DEADLINE_S` | 60 s, compartido por los intentos (provisional, D-10) | `ReplyPolicy` |
| Intentos `MAX_ATTEMPTS` (turno) | 3 | `ReplyPolicy` |
| `RESERVE_S` / `QUIESCE_S` (turno) | 2 s / 5 s | `ReplyPolicy` |
| `MIN_ATTEMPT_S` (turno) | 10 s (no se reintenta con menos) | `ReplyPolicy` |
| Límite duro (turno) | `TURN_DEADLINE_S − QUIESCE_S` = 55 s (`asyncio.timeout`; además, una respuesta que llega después se descarta) | `InterrogationService`, `ReplyPolicy` |
| Turnos por sospechoso y partida | 20 (`TURN_LIMIT`; `CHECK turn_index BETWEEN 0 AND 19`) | `InterrogationService`, `schema_v2.sql` |
| Margen del cliente HTTP en el gateway | `timeout_s − 2 s` | `OllamaClient` |
| Gracia del `call_tool` | `+1 s` sobre el tiempo restante | `McpAiProvider` |
| `STARTUP_S` | 15 s | `GatewaySessionManager` |
| Espera por bloqueo SQLite | 5 s | `SqliteCaseRepository` |
| Timeout del cliente web | 320 s (`REQUEST_TIMEOUT_MS`) y 75 s para turnos (`TURN_TIMEOUT_MS`) | `frontend/src/api.ts` |

- Un solo proceso Uvicorn: el lock es por proceso (D13).
- **Gate compartido (S2-D-6, S2-BR-11):** una sola inferencia a la vez en
  todo el sistema. Un turno en curso hace que `POST /api/games` responda 409
  `GENERATION_IN_PROGRESS` (contrato de S1 sin cambios, P-2 = A); una
  generación en curso hace que un turno responda 409
  `INFERENCE_IN_PROGRESS`. Nunca hay cola.
- Un solo `GatewaySessionManager` y un solo subproceso del gateway; solo el
  titular del gate llama a `case_narrate` o a `suspect_reply`.
- Tras un timeout del cliente o una cancelación, la sesión se recicla y se
  espera su confirmación (protegida y acotada a `QUIESCE_S`) **antes** de
  liberar el gate (D16). Vale para las dos herramientas (`_call_tool`
  común).
- La semilla de cada turno es `secrets.randbits(63)` (no se persiste); la
  del intento `n` es esa semilla + `n`. El mensaje del jugador es el mismo en
  todos los intentos.
- `OLLAMA_NUM_PARALLEL=1` en el servidor de Ollama (D17) es protección
  complementaria: no garantiza la cancelación de una inferencia ni impide
  colas.

## 8. Ciclo de vida de la sesión MCP persistente (D7)

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> starting: lifespan arranca run()
    starting --> ready: initialize() ok y PID validos
    starting --> dead: fallo antes de lanzar el proceso
    starting --> unconfirmed: proceso lanzado sin identidad valida
    ready --> recycling: recycle() o mark_dead() o close()
    recycling --> dead: PID terminados dentro de QUIESCE_S
    recycling --> unconfirmed: PID vivos tras QUIESCE_S
    dead --> starting: ensure_ready() pide un arranque
    unconfirmed --> dead: ensure_ready() confirma PID terminados
    recycling --> closed: cierre solicitado por close()
    dead --> closed: close()
    unconfirmed --> closed: close()
    closed --> [*]
```

La misma sesión atiende las dos herramientas; S2 no cambia el ciclo de vida.

1. **Arranque en el lifespan** (`main.create_app`): con `AI_PROVIDER=mcp`, el
   lifespan crea el gestor con `build_server_parameters` (`python -m
   gateway.server`, `cwd=backend/`, `env` con `OLLAMA_BASE_URL`,
   `OLLAMA_MODEL` y `GATEWAY_RECORD_DIR` solo si está definido) y lanza
   `manager.run()` en un task group propio. `run()` es la **tarea
   propietaria**: abre `stdio_client` y `ClientSession` y los cierra en la
   misma tarea; captura sus errores, de modo que la aplicación arranca
   aunque el gateway u Ollama fallen. Con `AI_PROVIDER=fake` no hay gestor.
2. **Identidad:** el gateway anuncia `{"pid","ppid"}` en `instructions` de
   `initialize`. Sin PID válidos la sesión nunca pasa a `ready`.
3. **Reutilización:** cada intento llama a `ensure_ready(timeout)`, que
   devuelve la sesión `ready` o, si está `dead`, pide un único arranque y
   espera como mucho `min(timeout, STARTUP_S)`; si no lo logra →
   `AiUnavailable` (503 en la generación y en el turno).
4. **Reciclado por timeout o cancelación:** `McpAiProvider` llama a
   `recycle()`, que señala a la tarea propietaria, cierra el subproceso y
   espera (protegida) la confirmación de que los PID terminaron.
5. **Caída:** `McpError CONNECTION_CLOSED`, `ClosedResourceError` o
   `BrokenResourceError` → `mark_dead()` y `AiUnavailable`; la siguiente
   inferencia recrea la sesión.
6. **Estado `unconfirmed`:** si los procesos anteriores no se confirman
   terminados, no se lanza otro gateway; cada inferencia responde 503 hasta
   confirmarlo. Con identidad desconocida requiere la recuperación manual de
   plan de S1 §10.1.1 (detener el backend, comprobar que no queda
   `gateway.server`, reiniciar). Los PID solo se consultan; nunca se usan
   para terminar procesos.
7. **Apagado:** al cerrar, el lifespan llama a `manager.close()` (acotado a
   `STARTUP_S + QUIESCE_S + 2 s + QUIESCE_S` = 27 s) y cancela el task group.

## 9. Protección de la solución y del contexto privado

- La solución se fija antes de la narrativa y es inmutable (modelos
  `frozen`, triggers SQLite).
- **Generación:** el LLM solo recibe datos públicos y textos base; el
  `NarrativeValidator` rechaza textos con información privada (N-7), autoría
  (N-6) o la hora del robo (N-11).
- **Única lectura privada (S2-D-1):** `load_interrogation_dossier` lee de
  `case_solution` **solo** `culprit_suspect_id`, de `suspect_private` todas
  sus columnas y de `evidence_private` **solo** la clave de lugar
  (`json_extract(fact_json, '$.location_key')`) para traducirla al nombre
  público. Nunca lee `seed`, `method_*`, `motive_*` ni `timeline_json`. Si
  los datos no se resuelven, `InconsistentCaseData` → 500 `INTERNAL_ERROR`.
  El dossier vive solo en el dominio; ningún DTO se construye desde él.
- **Aislamiento por sospechoso:** cada request lleva solo el contexto
  autorizado de ese sospechoso y las preguntas de **su** conversación en
  **esa** partida. La identidad del culpable solo se usa para omitir su
  paradero real; no existe ningún campo ni valor que lo etiquete. El prompt y
  el validador son los mismos para los 3 sospechosos, de modo que el patrón
  de rechazos no revela la solución.
- **El mensaje del jugador es dato:** viaja solo en `player_message`, dentro
  del bloque delimitado del mensaje `user`; `<` y `>` se escapan para que no
  pueda cerrar el bloque.
- **Respuestas validadas antes de mostrarse** (S-1..S-10). Una respuesta
  rechazada no se guarda ni se muestra.
- La API no tiene ningún campo privado (ver `api.md` §4).
- Logs: solo `game_id`, intentos, códigos (N-n, S-n), motivos, frases fijas de
  feedback, duraciones y estados de sesión; nunca hechos, textos, mensajes,
  respuestas, contexto, prompts, `suspect_id`, semillas ni `str(exc)` (D10,
  S2-R-28). El modo registro (`GATEWAY_RECORD_DIR`) es exclusivo de
  evaluaciones autorizadas.
- **Defecto pendiente S2-DEF-1** (plan de S2 §12): la forma de la coartada
  declarada del culpable, que S2 hace observable en el interrogatorio, puede
  dar información sobre la solución. El motor de S1 no se modifica en S2; se
  tratará en un slice posterior con su propia spec.

## 10. Evolución respecto a la arquitectura original

La arquitectura original (`docs/architecture/architecture-original.md` y
`.mmd`, 02/12/2026) **no se modifica**.

### 10.1 Cambios en S1 (plan de S1 §14)

| Original | Slice 1 | Decisión |
|---|---|---|
| El Generador de casos invoca `case_generate` | `CaseFactsEngine` (dominio, determinista) fija los hechos; el Generador invoca `case_narrate` solo para redactar | D1, D2 |
| `case_generate` recibe nivel y reglas y produce la solución canónica | `case_narrate` recibe hechos públicos y textos base; nunca culpable, método, motivo, cronología, coartadas ni secretos | D2, P-6 |
| Validación de la salida del caso completo | Validación en dos fases: `CoherenceValidator` (hechos) y `NarrativeValidator` (textos) | D1 |
| — | Módulo compartido `contracts/` para la frontera MCP; prompt versionado en el gateway | D9 |
| Cliente MCP sin detalle de ciclo de vida | Sesión stdio persistente con tarea propietaria, recreación, reciclado y cierre controlado | D7 |
| — | Reciclado antes de liberar el lock; `QUIESCE_S=5`, `STARTUP_S=15`; plazo interno 295 s | D16 |
| — | `OLLAMA_NUM_PARALLEL=1` como requisito del entorno de Ollama | D17 |
| — | Prompt `case_narrate.v2` con objetivo del 80 % y `feedback` explícito de reintento (sustituido por v3; el feedback se conserva) | D18 |
| El LLM redacta todos los textos del caso | `case_narrate` redacta solo víctima, objeto, lugares y sospechosos; E1..E5 son el `base_text` del motor, incorporado en la fusión; prompt `case_narrate.v3` | D19 |

### 10.2 Cambios en S2 (plan de S2 §10 y §11)

| S1 | S2 | Decisión |
|---|---|---|
| Gateway con `case_narrate` | + `suspect_reply` en el mismo gateway, la misma sesión y el mismo subproceso; `_call_tool` común en `McpAiProvider` | S2-D-3 |
| Prompt en un único mensaje `user` | `suspect_reply`: `system` (reglas) + `user` (solo datos delimitados) | S2-D-3 |
| Repositorio sin lecturas privadas | 1 lectura privada mínima (dossier; solo `culprit_suspect_id` de la solución) | S2-D-1 |
| — | Contrato estricto `contracts/suspect.py` | S2-D-2 |
| `GenerationGate` de la generación | Mismo gate para cualquier inferencia; 409 `INFERENCE_IN_PROGRESS` para los turnos | S2-D-6, D-11 |
| — | `ReplyPolicy`: 60 s compartidos, 3 intentos, `MIN_ATTEMPT_S` 10, `RESERVE_S` 2 (provisionales) | S2-D-5 |
| `user_version = 1` | `user_version = 2`, tabla append-only `interrogation_turns` | S2-D-7 |
| — | 2 rutas y 7 códigos de error nuevos | S2-D-8 |
| — | `InterrogationPanel` dentro de `CaseFileView`, sin dependencias | S2-D-9 |
| `NarrativeValidator` | + `SuspectReplyValidator` S-1..S-9; helpers léxicos extraídos a `lexicon.py` | S2-D-4 |
| — | Historial de hasta 6 turnos con ventana dinámica por caracteres, solo en el contexto del LLM | S2-D-11 |
| — | Prompt `suspect_reply.v2` y regla S-10 de repetición | S2-D-12 |
| — | Historial al LLM solo con preguntas; prompt activo `suspect_reply.v3` | S2-D-13 |
| — | S-6 (c): verbos de desplazamiento o ubicación en primera persona seguidos inmediatamente de otro lugar del caso | S2-D-14 |

Sin cambios: gateway `detective-ai-gateway`, transporte stdio, D7, D16, D17,
Ollama local, motor, catálogo, `case_narrate.v3`, contrato y mensajes de S1,
SQLite con tablas públicas y privadas separadas y restricción de acceso en el
backend. El diagrama final (entregable de cierre) añadirá `CaseFactsEngine`,
el nombre `case_narrate`, la herramienta `suspect_reply`, el agente
Sospechoso con su validador y el gate compartido.

## 11. Arranque local

Requisitos fijos (D13, D17, D10):

- **Un solo worker**, bind **`127.0.0.1`** y **sin `--reload`** (con
  `--reload`, Uvicorn en Windows puede usar un bucle sin subprocesos
  asíncronos y el SDK MCP recurre a `FallbackProcess`).
- **Sin `GATEWAY_RECORD_DIR`** fuera del arnés de evaluación.
- **`OLLAMA_NUM_PARALLEL=1`** en el entorno del **servidor de Ollama**. El
  backend no lee esta variable: es un requisito del entorno.

```powershell
# Terminal 1 (solo con Ollama real)
$env:OLLAMA_NUM_PARALLEL = '1'; ollama serve

# Terminal 2, desde la raíz del repositorio
cd backend; $env:AI_PROVIDER = 'mcp'; $env:NARRATIVE_FALLBACK = 'off'; .venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Sin Ollama, omitir la terminal 1 y `AI_PROVIDER` (por defecto `fake`).
Interfaz en desarrollo: `npm run dev --prefix frontend` (Vite en
`127.0.0.1`, proxy de `/api` a `127.0.0.1:8000`). Con `frontend/dist`
compilado, el backend la sirve en `http://127.0.0.1:8000`.

Al arrancar, `SqliteCaseRepository` migra la base a `user_version` 2 (ver
`data-model.md` §1); una base de versión superior impide el arranque.

### Variables de entorno leídas por el código

S2 no añade variables. Backend (`app/config.py`, `Settings.from_env`). Un
valor no admitido en `AI_PROVIDER`, `FAKE_AI_MODE` o `NARRATIVE_FALLBACK`
lanza `ValueError` y el backend no arranca.

| Variable | Valores | Por defecto |
|---|---|---|
| `AI_PROVIDER` | `fake`, `mcp` | `fake` |
| `FAKE_AI_MODE` | `valid`, `unavailable` (solo con `fake`; afecta a la generación y a los turnos) | `valid` |
| `NARRATIVE_FALLBACK` | `on`, `off` (solo la generación; los turnos no tienen fallback) | `off` |
| `DETECTIVE_DB_PATH` | ruta del archivo SQLite (se crea su carpeta) | `backend/var/detective.sqlite3` |
| `FRONTEND_DIST` | carpeta de la interfaz compilada (se monta solo si contiene `index.html`) | `frontend/dist` |
| `OLLAMA_BASE_URL` | URL de Ollama; vacía = por defecto; se pasa al gateway | `http://127.0.0.1:11434` |
| `OLLAMA_MODEL` | modelo; vacío = por defecto; se pasa al gateway | `qwen2.5:3b` |
| `GATEWAY_RECORD_DIR` | carpeta del modo registro; se pasa al gateway solo si está definida | sin definir (no usar fuera de evaluaciones) |

Gateway (`gateway/server.py`): lee `OLLAMA_BASE_URL` (por defecto
`http://127.0.0.1:11434`), `OLLAMA_MODEL` (por defecto `qwen2.5:3b`) y
`GATEWAY_RECORD_DIR` (sin definir) en cada llamada a una herramienta. Recibe
del backend solo esas variables, más el entorno básico que añade el SDK MCP
(`get_default_environment`).

Entorno de Ollama (no lo lee el código): `OLLAMA_NUM_PARALLEL=1`.

## 12. Estado de validación

### 12.1 Slice 1

**Demostrado:**

- Suite automatizada con `FakeAiProvider`: pytest (unitarias, integración de
  API y ciclo de vida MCP), Vitest 56/56 y Playwright 11/11; `tsc` y
  `vite build` limpios.
- Smoke exploratorio 3 con `qwen2.5:3b` y `case_narrate.v3`: el validador de
  entonces aceptó el caso en el primer intento (71,75 s de extremo a
  extremo), con integridad exacta de evidencias PASS y entre un 32 % y un
  35 % menos tokens que con v2. La revisión manual encontró un defecto de
  fidelidad en el slot del objeto, que lo situaba en un lugar de la coartada
  de un sospechoso. Ese defecto llevó a la regla N-5 contextual.
- `cut` exploratorio: cancelación, recuperación y solicitud simultánea
  (`GenerationInProgress`) con limpieza verificada; RAM mínima disponible
  1,385 GB. N-5 contextual rechazó correctamente dos intentos con defectos
  reales (verdaderos positivos).
- Smoke y `cut` usaron la puerta de RAM excepcional de 2,7 GB autorizada por
  el director **solo** para esas corridas exploratorias. Son evidencia de
  funcionamiento, no de NFR-6.

**No ejecutado por insuficiencia de RAM** (limitación de hardware aceptada por
el director el 07/12/2026, sin cambiar los umbrales; aborto en 1 GB):

- la evaluación oficial NFR-6 (`run`, T16 y T16-D19), cuya puerta de RAM en
  el arnés es 3,6 GB (`MIN_AVAIL_GB` en `evals/s1/run_eval.py`; plan §13);
- la prueba de extremo a extremo con navegador abierto, que no superó su
  puerta de 2,7 GB: 2,614 GB con Brave y 2,245 GB con Edge.

**Consecuencias:** NFR-6 **no está aprobado**, `qwen2.5:3b` **no queda
confirmado** como modelo y D8 sigue sin recalibrar. No se verificó la
generación real desde la interfaz.

### 12.2 Slice 2

Este documento no ejecuta pruebas: resume lo registrado por el orquestador en
`docs/ai-log.md` (LOG-021).

**Registrado con `FakeAiProvider`:** tras S2-D-13, backend 2.648/2.648,
`ruff` sin hallazgos y Playwright 16/16; tras S2-D-14 (versión final de
S-6 c), backend 2.701/2.701.

**Smokes exploratorios de S2-T15** (`qwen2.5:3b`, parámetros provisionales,
puerta excepcional de 2,7 GB y aborto en 1 GB, una sola sonda; **no son la
evaluación oficial** ni aplican los umbrales de S2-NFR-9):

- con `suspect_reply.v1` (29 de 33 turnos antes del aborto por RAM) se
  observó que el modelo copiaba su respuesta anterior, lo que motivó
  S2-D-12;
- con v2, S-10 detectó la repetición, pero el modelo no la corrigió (5 de 9
  turnos aprobados en la corrida completa), lo que motivó S2-D-13;
- con v3, 9 de 9 turnos aprobados, sin rechazos por S-10, con
  `prompt_eval_count` entre 897 y 998 (máximo observado en todos los smokes:
  1.756, dentro de las 3.696 posiciones disponibles) y latencia por intento
  con mediana de 18,3 s y máximo de 39,6 s;
- hallazgos abiertos de calidad: la coartada se repite al inicio de las
  respuestas, aparece una estimación temporal del robo (S2-AC-42) y una
  contradicción de coartada que el validador no detectaba y que motivó
  S2-D-14.

**No ejecutado o pendiente:**

- la evaluación oficial (`run`, puerta de 3,6 GB) de S2-NFR-2 y S2-NFR-9:
  ninguna evaluación de S2 está aprobada;
- el cierre de D-10 (plazo e intentos definitivos);
- la confirmación de `qwen2.5:3b` (S2-NFR-4);
- la rúbrica humana y la confirmación de fugas por el director;
- la medición con tokens reales del peor caso de la ventana dinámica
  (S2-D-11), que en los smokes no llegó a recortar.
