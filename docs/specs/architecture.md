# Arquitectura — Detective AI (Slices 1, 2, 3 y 4)

> **Estado final (13/12/2026, Issue #71).** Contrastado con `main` (`a9f5840`).
> Estos valores prevalecen sobre las menciones históricas que siguen en el
> texto, que se conservan como registro de cada bloque:
>
> - Niveles creables: `IMPLEMENTED_LEVELS = {EASY, MEDIUM, HARD}`
>   (`backend/app/domain/levels.py`); ninguno aparece como «Próximamente».
> - Versiones del motor: `facts-engine-5` (Fácil), `facts-engine-6` (Medio) y
>   `facts-engine-7` (Difícil) (`backend/app/domain/facts_engine.py`). Las
>   partidas guardadas antes conservan la versión con la que se crearon.
> - Los tres niveles generan la coartada del culpable con
>   `_draw_culprit_alibi` (corrección de pistas temporales, PR #53); ya no
>   aplica «Medio conserva el mecanismo anterior».
> - `MAX_OTHERS = 4` (`backend/contracts/suspect.py`) y `MAX_SUSPECTS = 5`
>   (`backend/contracts/accusation.py`).
> - Prompts activos del sospechoso: `suspect_reply.v4` y
>   `suspect_reply.evasive.v2` (PR #64); v5 y evasive.v3 se descartaron
>   (LOG-036).
> - RF13 y el slice S5 están excluidos (`docs/scope.md`).
> - Arquitectura final y comparación con la original:
>   [`../architecture/architecture-final.md`](../architecture/architecture-final.md).

- **Estado:** documentación viva. S1: T17 (Issue #24), 07/12/2026. S2:
  S2-T16 (Issue #26), contrastada con el código de `backend/app/`,
  `backend/gateway/`, `backend/contracts/` y `frontend/src/` de la rama
  `feat/slice-2-suspect-prompt-v2` a fecha 08/12/2026. S3: S3-T16,
  contrastada con el código de `main` tras los PR #37 y #39 (merge
  `a2ce09e`) a fecha 09/12/2026; ampliada el mismo día (Issue #40) con las
  limitaciones de fidelidad del smoke exploratorio y la ampliación aprobada
  de F-7. S4: S4-T19 (Issue #44), bloques B1+B2, contrastada con el código
  de la rama `feat/slice-4-notes-hints` a fecha 10/12/2026 (B3 no
  entregado; B4 pospuesto). S4 B3 (Medio): S4-T19 (Issue #48), contrastada
  con el código de la rama `feat/slice-4-medium-level` a fecha 11/12/2026.
  No cambia requisitos, contratos ni código.
- **Fuentes:** specs `docs/specs/slice-1/spec.md`,
  `docs/specs/slice-2/spec.md`, `docs/specs/slice-3/spec.md` y
  `docs/specs/slice-4/spec.md`; plan `docs/specs/slice-4/plan.md` (§0 a §4,
  §7; decisiones S4-D-1 a S4-D-6 y S4-D-12); planes
  `docs/specs/slice-1/plan.md` (§1, §2, §10, §11, §13.2, §14, §15),
  `docs/specs/slice-2/plan.md` (§1 a §6, §10 a §13; decisiones S2-D-1 a
  S2-D-14) y `docs/specs/slice-3/plan.md` (§1 a §6, §9; decisiones S3-D-1 a
  S3-D-11); `docs/architecture/architecture-original.md` (sin modificar).
- **Documentos relacionados:** [`api.md`](api.md) y
  [`data-model.md`](data-model.md).

## 1. Alcance

- **Slice 1:** generación híbrida de un caso de nivel fácil, expediente
  público e inspección de lugares con revelación de evidencias (RF01, RF02,
  RF03, RF06 y RF12).
- **Slice 2:** interrogatorio por texto de los 3 sospechosos con memoria
  persistente y aislada por partida y sospechoso (RF04 y RF05, nivel fácil).
- **Slice 3:** acusación final única, evaluación determinista,
  retroalimentación del agente Evaluador, revelación de la solución y cierre
  de la partida en solo lectura (RF08 y RF09, nivel fácil).

- **Slice 4 (B1+B2):** cuaderno de notas (RF07), guardado inmediato,
  continuar y lista de investigaciones (RF10 y RF11), tabla de niveles y
  selector con descripciones (RF12, parcial) y pistas deterministas
  limitadas por nivel (RF14). Sin IA nueva.

- **Slice 4 (B3, 11/12/2026, Issue #48):** nivel Medio jugable (RF12,
  parcial). Tiene 4 sospechosos, 8 evidencias, 2 distractoras neutrales,
  exactamente un inocente con coartada falsa y todos los sospechosos
  cooperativos. Sin IA nueva ni prompts nuevos.

~~**RF12 sigue incompleto** (nota del 11/12/2026, Issue #48):~~

- ~~Son creables Fácil y Medio (`IMPLEMENTED_LEVELS = {Fácil, Medio}`).~~
- ~~Difícil aparece como «Próximamente» y su creación responde 422
  `LEVEL_NOT_AVAILABLE`.~~
- ~~B4 (Difícil) está **pospuesto** fuera de este slice (spec de S4 §12.1).~~

- **Slice 4 (B4, 12/12/2026, Issue #50, S4-T19′; rama
  `feat/slice-4-hard-level`):** nivel Difícil jugable. **RF12 completo en
  implementación**; su calidad con el modelo real **no está validada**
  (S4-AC-34b «no ejecutado»: no se ejecutó Ollama). Pruebas con
  `AI_PROVIDER=fake`. Esta nota prevalece sobre las menciones de «Fácil y
  Medio», «Difícil no creable» y `MAX_OTHERS = 3` de §2, §3, §8, §12 y §14.4.
  - **Niveles:** `IMPLEMENTED_LEVELS = {EASY, MEDIUM, HARD}`; Difícil, con
    límite de pistas 0 (`POST` de pista → 409 `HINT_LIMIT_REACHED`). El
    frontend no cambia de código: el selector deriva la disponibilidad de
    `GET /api/levels`.
  - **Motor:** `_generate_hard` se despacha al inicio de `generate`;
    `HARD_ENGINE_VERSION = "facts-engine-4"` y catálogo
    `catalogs/hard_v1.py` (`"hard-v1"`). 5 sospechosos, 4 lugares, 8
    evidencias (2 indirectas por oficio, 1 distractora), 2 evasivos, 2
    inocentes mentirosos, coartadas con acompañante (solo en el texto,
    S4-D-16) y coartada del culpable no centrada (V-q8). Fácil
    (`facts-engine-2`/`easy-v2`) y Medio (`facts-engine-3`/`medium-v1`)
    intactos por hash (§14.4).
  - **Validador de coherencia:** V-f por nivel (Difícil: 5 sospechosos,
    roles distintos, exactamente 2 evasivos), V-i con el reparto 2/2/2/2 de
    Difícil, y reglas nuevas V-ind (indirectas) y V-t (acompañantes), además
    de las genéricas. Equivalencia con `main` en 9.200 casos de Fácil y
    Medio (0 diferencias).
  - **Agente Sospechoso y gateway (S4-D-19):** `SuspectAgent` fija
    `prompt_version = "suspect_reply.evasive.v1"`
    (`EVASIVE_PROMPT_VERSION`) solo si `cooperative` es `False`. El gateway
    elige el prompt por `me.cooperative` (`suspect_reply.evasive.v1.md` o
    `suspect_reply.v3.md`), devuelve en `meta` la versión y el SHA-256 del
    prompt usado y responde `INVALID_REQUEST` si `prompt_version` no
    corresponde. `suspect_reply.v3.md` está intacto y fijado por SHA-256 en
    una prueba (AC-41). El prompt evasivo (1.164 caracteres, reserva 1.172)
    es v3 con la línea 2 sustituida (plan de S4 §6.5).
  - **Enmienda (13/12/2026, Issue #63, director):** los prompts activos
    pasan a `suspect_reply.v4` (`SUSPECT_PROMPT_VERSION`) y
    `suspect_reply.evasive.v2` (`EVASIVE_PROMPT_VERSION`). El gateway elige
    entre `suspect_reply.evasive.v2.md` y `suspect_reply.v4.md` con la misma
    lógica y el mismo rechazo `INVALID_REQUEST`. v3 y evasive.v1 se
    conservan intactos y con su SHA-256 fijado. evasive.v2 (1.172
    caracteres, en el límite de la reserva) es v4 con la línea 2 sustituida
    (plan de S2 §2.4).
  - **Contratos MCP:** `MAX_OTHERS = 4`, `MAX_SUSPECTS = 5` (S4-D-20).
  - **Sin cambios:** esquema SQLite (`user_version` 4), rutas, DTO,
    puntuación, gate y `case_narrate`/`accusation_feedback`.
  - **Hashes de 1.000 semillas** (SHA-256, Python 3.13.3, 12/12/2026):
    Fácil `fdc034c2…8406` y Medio `1efbbdd9…fe55` intactos; Difícil
    ~~`fd5c4e66…ebb7`~~ `96a828e0…85de` (tras la corrección S4-D-23), fijado
    como `HARD_FACTS_SHA256` en `tests/unit/test_facts_engine_hard.py`.
  - **Franjas declaradas en Difícil (S4-D-23, 12/12/2026):** los 5
    sospechosos sortean su franja con el mismo mecanismo
    (`_draw_culprit_alibi`); la de cada inocente es también su ventana
    exculpatoria. Medio conserva el mecanismo anterior (defecto conocido,
    pendiente de corrección independiente).

Fuera de S1 a S4: ~~nivel Difícil jugable,~~ redacción de pistas por IA
(Q-5 B), borrado de partidas e imágenes.

## 2. Diagrama de componentes por capa

```mermaid
flowchart TB
    subgraph UI["Interfaz - React + TypeScript + Vite"]
        SPA["App + router propio<br/>ArchiveView, GameList, LevelSelector, GeneratingView, CaseFileView,<br/>LocationsPanel, EvidenceList, InterrogationPanel,<br/>NotesPanel, HintPanel, AccusationForm, ResultView, ErrorView"]
        APIC["api.ts - fetch con AbortController<br/>320 s generacion, 75 s turnos y acusacion"]
        SPA --> APIC
    end

    subgraph API["API - FastAPI, Uvicorn 1 worker, 127.0.0.1"]
        ROUTES["api/routes.py<br/>api/dto.py - extra=forbid<br/>api/errors.py - errores fijos"]
    end

    subgraph DOM["Dominio - sin dependencias de IA"]
        GATE["GenerationGate compartido<br/>una inferencia a la vez, sin cola"]
        GS["GameService - limite 295 s"]
        GP["GenerationPolicy - plazo, 3 intentos, feedback, fallback"]
        FE["CaseFactsEngine + catalogs/easy_v1<br/>Medio: + catalogs/medium_v1"]
        CV["CoherenceValidator - hechos"]
        NV["NarrativeValidator - N-1..N-11"]
        TR["TemplateRenderer - textos base"]
        MG["merge_narrative - E1..E5 = base_text, D19"]
        IS["InterrogationService<br/>limite duro 55 s, 20 turnos por sospechoso"]
        IC["interrogation.py<br/>build_suspect_context, validate_player_message,<br/>history_window de 6 turnos"]
        RP["ReplyPolicy - 60 s compartidos,<br/>3 intentos, feedback fijo"]
        SV["SuspectReplyValidator - S-1..S-10"]
        LEX["lexicon.py - helpers lexicos compartidos"]
        AS["AccusationService<br/>gate durante todo el POST, limite duro 55 s"]
        ACC["accusation.py - validate_accusation<br/>scoring.py - evaluate<br/>revelation.py - reveal, minimal_feedback"]
        EI["evaluator_input.py - build_evaluator_input<br/>unica frontera de lo que recibe el Evaluador"]
        FP["FeedbackPolicy sobre RetryCore<br/>60 s compartidos, 3 intentos, sin error al agotarse"]
        FV["FeedbackValidator - F-1..F-7"]
        PORTS["Puertos: AiProvider, NarrativeWriter, SuspectResponder,<br/>FeedbackWriter, FactsEngine, CaseRepository,<br/>InterrogationRepository, AccusationRepository,<br/>NoteRepository, HintRepository, Clock"]
        LV["levels.py - LEVEL_RULES, IMPLEMENTED_LEVELS = Facil y Medio<br/>fuente unica de parametros y limite de pistas"]
        NS["NoteService + notes.py<br/>sin gate ni IA"]
        HS["HintService + hints.py select_hint<br/>determinista, lock propio, sin gate ni IA"]
    end

    subgraph AGT["Agentes del juego"]
        CW["agents/case_writer.py - CaseWriter<br/>NarrativeRequest sin solucion ni evidencias"]
        SA["agents/suspect_agent.py - SuspectAgent<br/>sin herramientas; historial solo con preguntas, S2-D-13;<br/>presupuesto por caracteres, S2-D-11"]
        EA["agents/evaluator_agent.py - EvaluatorAgent<br/>sin estado ni herramientas"]
    end

    subgraph AIL["Capa de IA - adaptadores"]
        MCPP["McpAiProvider - _call_tool comun"]
        GSM["GatewaySessionManager - sesion MCP persistente, D7"]
        FAKE["FakeAiProvider - AI_PROVIDER=fake"]
    end

    subgraph CT["Compartido"]
        CONTRACTS["contracts/narrative.py - NarrativeRequest, NarrativeDraft<br/>contracts/suspect.py - SuspectReplyRequest,<br/>SuspectReplyDraft, SUSPECT_PROMPT_VERSION<br/>contracts/accusation.py - AccusationFeedbackRequest,<br/>AccusationFeedbackDraft, FEEDBACK_PROMPT_VERSION"]
    end

    subgraph GW["Gateway MCP detective-ai-gateway - subproceso, stdio"]
        TOOL["herramienta case_narrate<br/>prompt case_narrate.v3.md, un mensaje user"]
        STOOL["herramienta suspect_reply<br/>prompt suspect_reply.v4.md o evasive.v2.md,<br/>system + user con datos delimitados"]
        ATOOL["herramienta accusation_feedback<br/>prompt accusation_feedback.v1.md,<br/>system + user con datos delimitados"]
        OC["OllamaClient - httpx"]
        TOOL --> OC
        STOOL --> OC
        ATOOL --> OC
    end

    subgraph INFRA["Persistencia"]
        REPO["SqliteCaseRepository<br/>CaseRepository + InterrogationRepository<br/>+ AccusationRepository + NoteRepository + HintRepository"]
        DB[("SQLite<br/>schema.sql + schema_v2.sql + schema_v3.sql<br/>+ schema_v4.sql, user_version 4")]
        REPO --> DB
    end

    OLLAMA["Ollama - qwen2.5:3b, no confirmado<br/>OLLAMA_NUM_PARALLEL=1"]

    APIC -- "HTTP JSON /api" --> ROUTES
    ROUTES --> GS
    ROUTES --> IS
    ROUTES --> AS
    ROUTES --> NS
    ROUTES --> HS
    ROUTES -.-> LV
    GS -.-> LV
    HS -.-> LV
    NS -- "NoteRepository, en hilo" --> REPO
    HS -- "HintRepository y lecturas publicas, en hilo" --> REPO
    GS -- "hold" --> GATE
    IS -- "hold" --> GATE
    AS -- "hold" --> GATE
    AS --> ACC
    AS -- "solo tras el commit" --> EI
    AS --> FP
    FP --> FV
    FV -.-> LEX
    FP -- "FeedbackWriter" --> EA
    EA -- "AiProvider" --> MCPP
    EA -. "modo fake" .-> FAKE
    GSM -- "MCP stdio, call_tool accusation_feedback" --> ATOOL
    AS -- "AccusationRepository, en hilo" --> REPO
    EA -.-> CONTRACTS
    ATOOL -.-> CONTRACTS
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
sola instancia de `GenerationGate`, que reciben `GameService`,
`InterrogationService` (S2-D-6) y `AccusationService` (con
`EvaluatorAgent` como `FeedbackWriter`, también en modo fake). Con
`AI_PROVIDER=mcp`, el mismo `McpAiProvider` (y por tanto la misma sesión MCP
y el mismo subproceso del gateway) atiende `case_narrate`, `suspect_reply`
y `accusation_feedback` (S2-D-3, S3-D-7).

Desde S4, `_compose` crea además `NoteService` y `HintService` solo con el
repositorio: no reciben el gate, el proveedor de IA ni ningún agente
(S4-NFR-4).

## 3. Componentes y responsabilidades

| Capa | Componente (archivo) | Responsabilidad |
|---|---|---|
| Interfaz | `frontend/src/App.tsx`, `router.ts`, `components/*`, `api.ts` | Selección de nivel, espera de la generación, expediente, inspección, interrogatorio y errores. Rutas `/`, `/games/{id}` y `/archive` (rediseño noir, Issue #46) sin librería de routing (D12) |
| Interfaz | `components/InterrogationPanel.tsx` (dentro de `CaseFileView`) | Selector de sospechoso (nombre y rol), historial, campo de hasta 500 caracteres con contador, envío, carga, error y aviso de límite (S2-D-9). Con la partida cerrada, solo lectura |
| Interfaz | `components/AccusationForm.tsx` (dentro de `CaseFileView`, S3-D-10) | Culpable (los sospechosos del caso: 3 en Fácil, 4 en Medio), motivo (`GET /api/motives`), hasta 5 evidencias descubiertas, razonamiento con `maxLength` 1.000 y contador, casilla de confirmación «única e irreversible», carga sin reenvío; ante 409 `GAME_CLOSED` carga el resultado |
| Interfaz | `components/ResultView.tsx` | Veredicto, puntuación, desglose, retroalimentación (o la mínima con aviso) y solución revelada; se muestra cuando `closed` es verdadero |
| Interfaz | `components/GameList.tsx` (en `ArchiveView`, página `/archive` «Archivo de casos»; S4, trasladada por el rediseño noir, Issue #46) | Lista de investigaciones: título, nivel, fecha local, estado y, si está cerrada, veredicto, puntuación y pistas usadas; estado vacío «Todavía no tienes investigaciones. Elige un nivel para empezar.»; clic → `/games/{id}`. El nombre accesible de cada fila es solo el título; el resto de datos va como descripción. Mientras carga muestra «Cargando investigaciones…»; ante un error distinto de 404 muestra una alerta (`role="alert"`) con el mensaje del backend; un 404 no muestra nada. El menú de `HomeView` enlaza a `/archive` con el número de partidas; si la lista falla, el enlace no muestra el número y el selector de nivel sigue disponible |
| Interfaz | `components/LevelSelector.tsx` (S4) | Descripción de cada nivel desde la constante del frontend `LEVEL_DESCRIPTIONS`; los niveles con `available=false` (hoy solo Difícil; Medio disponible desde el 11/12/2026, Issue #48) aparecen deshabilitados con «Próximamente». `LEVEL_LABELS` se reutiliza en la lista y el expediente |
| Interfaz | `components/NotesPanel.tsx` (dentro de `CaseFileView`; S4) | Carga sus notas, añadir con `maxLength` 500 y contador, edición en línea, borrado con confirmación, una escritura a la vez; ante error muestra el mensaje del backend y conserva el texto; con la partida cerrada, solo lectura. Un 404 oculta el panel |
| Interfaz | `components/HintPanel.tsx` (dentro de `CaseFileView`; S4) | Carga sus pistas; botón «Pedir pista (N restantes)», lista de pistas usadas; con `limit = 0`, «Este nivel no tiene pistas» sin botón; con la partida cerrada, solo la lista. Ante 409 `HINT_LIMIT_REACHED` o `GAME_CLOSED` recarga el contador y conserva el mensaje; tras un 409 `GAME_CLOSED` el panel pasa a solo lectura (cambio de última hora, ver §8). Informa del número de pistas usadas a `ResultView` («Pistas usadas: N») |
| Interfaz | `CaseFileView.tsx`, `ResultView.tsx` (S4) | Muestran el nivel del expediente y, en el resultado, las pistas usadas, sin tocar `AccusationResultDto` |
| API | `app/api/routes.py`, `dto.py`, `errors.py` | Validación de entradas, DTO públicos, mapeo de errores (ver `api.md`). `LEVELS` se deriva de `levels.py` (S4) |
| Composición | `app/main.py`, `app/config.py` | Raíz de composición, lifespan, gate compartido, configuración por variables de entorno, montaje de la interfaz |
| Dominio | `app/domain/game_service.py` | `GameService` (crear, leer, inspeccionar) y `GenerationGate` (una sola inferencia; la segunda se rechaza, no se encola) |
| Dominio | `app/domain/generation_policy.py` | Plazo, intentos, feedback, fallback y clasificación de fallos de la generación |
| Dominio | `app/domain/facts_engine.py`, `catalogs/easy_v1.py` | `CaseFactsEngine.generate(level, seed)`: todos los hechos canónicos y la solución |
| Dominio | `facts_engine.py`, `catalogs/medium_v1.py` (B3, 11/12/2026, Issue #48) | Fácil intacto: `ENGINE_VERSION = "facts-engine-2"`, `catalog_version = "easy-v2"`, mismos hechos por semilla (hash de 1.000 semillas `fdc034c2…8406`). Medio: `MEDIUM_ENGINE_VERSION = "facts-engine-3"`, `catalog_version = "medium-v1"`. `medium_v1` añade 5 plantillas distractoras y 4 secretos extra (8 en total); el resto lo reutiliza de `easy_v1`. 4 sospechosos, 8 evidencias (2 por lugar), 2 distractoras neutrales sin hora, exactamente 1 inocente con coartada falsa (intervalo = el de su exculpatoria, nunca en la escena), todos cooperativos; coartada del culpable desplazada ≥ 15 min de la hora del robo (V-q8) |
| Dominio | `app/domain/coherence.py` | `CoherenceValidator` sobre hechos y textos base (fallo → R-21). B3: V-f, V-h y V-i por `LEVEL_RULES` (Medio usa V-i′: escena = presencia + rastro; motivo = móvil + exculpatoria; resto = exculpatoria + distractora); solo fuera de Fácil: V-dis (distractoras), V-fa (inocente con coartada falsa) y V-q8 (S4-R-32) |
| Dominio | `app/domain/narrative_validator.py` | `NarrativeValidator` determinista sobre los textos generados (fallo → R-22). No juzga semántica (NFR-7) |
| Dominio | `app/domain/lexicon.py` | Helpers léxicos compartidos por `NarrativeValidator` y `SuspectReplyValidator` (normalización, horas, nombres, idioma, ids internos), extraídos en S2-T2 sin cambio de comportamiento |
| Dominio | `app/domain/templates.py` | `TemplateRenderer`: draft con los textos base (oráculo y fallback) |
| Dominio | `app/domain/merge.py` | `merge_narrative`: `ApprovedCase` = hechos (misma identidad) + textos por slot + E1..E5 canónicas |
| Dominio | `app/domain/interrogation.py` | Modelos inmutables (`InterrogationDossier`, `SuspectContext`, `Turn`); `validate_player_message`; `build_suspect_context`; `history_window` (últimos 6 turnos). S4-BR-10 (B3): `whereabouts` solo si no es el culpable y todo su paradero está en el lugar de su coartada declarada; en Fácil equivale a D-2 de S2; el inocente con coartada falsa de Medio recibe `None` |
| Dominio | `app/domain/interrogation_service.py` | `InterrogationService`: listar la conversación y enviar un mensaje con gate compartido, límite de 20 turnos, límite duro y persistencia de un turno por fila |
| Dominio | `app/domain/reply_policy.py` | `RetryCore` genérico (presupuesto compartido, intentos, `MIN_ATTEMPT_S`, límite duro, clasificación de fallos; S3-D-5) y `ReplyPolicy` sobre él: plazo del turno compartido por los intentos, 3 intentos, feedback fijo |
| Dominio | `app/domain/reply_validator.py` | `SuspectReplyValidator`: reglas deterministas S-1..S-10 y `feedback_for` (frases fijas, máximo 4) |
| Dominio | `app/domain/accusation.py` | Modelos `AccusationInput`, `EvaluationBasis` (y `Basis*`); excepciones `InvalidAccusation`, `GameClosed`, `GameNotClosed`; `validate_accusation` en dos pasos; aviso fijo `MINIMAL_FEEDBACK_NOTICE` |
| Dominio | `app/domain/scoring.py` | `evaluate(basis, accusation) -> Evaluation`, puro (40/30/10 por evidencia pertinente, máximo 3; `SCORING_VERSION = "s3-score-1"`) |
| Dominio | `app/domain/revelation.py` | `reveal(basis) -> Revelation` (cronología legible con plantillas fijas) y `minimal_feedback`; `InconsistentCaseData` |
| Dominio | `app/domain/evaluator_input.py` | `build_evaluator_input`: única frontera de lo que recibe el Evaluador (S3-D-1) |
| Dominio | `app/domain/feedback_policy.py` | `FeedbackPolicy` sobre `RetryCore` con las constantes de `ReplyPolicy`; el agotamiento devuelve `text=None` (no es error) |
| Dominio | `app/domain/feedback_validator.py` | `FeedbackValidator`: reglas deterministas F-1..F-7 y `feedback_for` (frases fijas, máximo 4) |
| Dominio | `app/domain/accusation_service.py` | `AccusationService`: `submit` (validación, gate, evaluación, commit atómico, Evaluador tras el commit, mínima ante cualquier fallo) y `get_result` (sin IA) |
| Dominio | `app/domain/game_service.py`, `interrogation_service.py` (S3) | `GameClosed` en la inspección y en los mensajes de una partida cerrada (Q-6) |
| Dominio | `app/domain/models.py`, `ports.py` | Modelos inmutables y puertos (`AiProvider.narrate_case`, `suspect_reply` y `accusation_feedback`, `SuspectResponder`, `FeedbackWriter`, `InterrogationRepository`, `AccusationRepository`, `TurnConflict`, `AccusationConflict`). S4: `Level` gana `MEDIUM` y `HARD`; B3: `CanonicalCase.suspects: tuple[Suspect, ...]` con recuento validado por `LEVEL_RULES[level].suspects`, `Stance.NEUTRAL` y `EvidenceKind.DISTRACTOR`; `CaseRepository.list_games`; `NoteRepository`, `HintRepository` y la excepción `HintSlotTaken` (índice o clave de pista ya ocupados) |
| Dominio | `app/domain/levels.py` (S4) | **Fuente única** de los parámetros por nivel: `LevelRules` (sospechosos, evidencias, distractoras, indirectas, evasivos, coartadas falsas de inocentes, pares contradictorios y `hint_limit`) en `LEVEL_RULES` (3/1/0 pistas) e `IMPLEMENTED_LEVELS = frozenset({Level.EASY, Level.MEDIUM})` (Medio desde el 11/12/2026, Issue #48). Difícil está declarado pero no es creable |
| Dominio | `app/domain/notes.py`, `note_service.py` (S4) | `validate_note` (reutiliza `normalize_player_text` con 500), `MAX_NOTES = 50`, `InvalidNote`, `NoteNotFound`, `NoteLimitReached`; `NoteService` lista, añade, edita y borra sin gate ni IA |
| Dominio | `app/domain/hints.py`, `hint_service.py` (S4) | `select_hint`, puro, sobre el progreso público con textos fijos; `HintService` lista y entrega pistas con un `asyncio.Lock` propio, sin gate, sin IA y sin lecturas privadas; `HintLimitReached`, `NoUsefulHint` |
| Dominio | `app/domain/game_service.py` (S4) | `list_games` (lectura en hilo, sin gate); `create_game` rechaza con `LevelNotAvailable` un nivel fuera de `IMPLEMENTED_LEVELS` antes de tomar el gate (defensa en profundidad) |
| Agente del juego | `app/agents/case_writer.py` | Generador de casos: construye `NarrativeRequest` (solo datos públicos y textos base) y parsea `NarrativeDraft` |
| Agente del juego | `app/agents/suspect_agent.py` | Agente Sospechoso: sin estado ni herramientas. `SuspectContext` + preguntas de la ventana + mensaje + feedback → `SuspectReplyRequest`; aplica el presupuesto por caracteres y parsea `SuspectReplyDraft` |
| Agente del juego | `app/agents/evaluator_agent.py` | Agente Evaluador: sin estado ni herramientas. `EvaluatorInput` + feedback → `AccusationFeedbackRequest`; parsea `AccusationFeedbackDraft` (no lo valida). Un request no construible lanza `InvalidFeedbackRequestError` |
| IA | `app/ai/mcp_provider.py` | `McpAiProvider`: `narrate_case`, `suspect_reply` y `accusation_feedback` sobre un `_call_tool` común; mapea errores sin texto del proveedor |
| IA | `app/ai/mcp_session.py` | `GatewaySessionManager`: dueño único de la sesión y del subproceso del gateway |
| IA | `app/ai/fake_provider.py` | `FakeAiProvider`: colas guionizadas separadas para `narrate_case`, `suspect_reply` y `accusation_feedback` (pruebas y `AI_PROVIDER=fake`) |
| Compartido | `contracts/narrative.py`, `contracts/suspect.py`, `contracts/accusation.py` | Contratos Pydantic de la frontera MCP; no importan `app.*`. B3 (11/12/2026): `MAX_OTHERS = 3`, `MAX_SUSPECTS = 4` |
| Frontera MCP | `gateway/server.py`, `gateway/ollama_client.py`, `gateway/prompts/` | Herramientas `case_narrate`, `suspect_reply` y `accusation_feedback`: validan el request (≤ 16 KB), renderizan el prompt versionado y llaman a Ollama. No validan hechos ni reintentan |
| Persistencia | `app/infra/sqlite_repository.py`, `schema.sql`, `schema_v2.sql`, `schema_v3.sql`, `schema_v4.sql`, `schema_sql.py`, `system_clock.py` | Migración v0..v3 → v4, inserción transaccional, lecturas públicas (incluidas `list_games`, `list_notes` y `list_hints` de S4), progreso, turnos, acusación, notas, pistas y las dos lecturas privadas (dossier y base de evaluación) (ver `data-model.md`) |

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
- **S3 (P-5, S3-T5):** `api` usa `AccusationService`; de
  `app.domain.accusation` solo importa `AccusationInput`,
  `InvalidAccusation`, `GameClosed` y `GameNotClosed`; de
  `app.domain.revelation`, solo `InconsistentCaseData`; nada de `scoring`,
  `feedback_validator` ni `feedback_policy`. Solo `accusation_service.py`
  usa `load_evaluation_basis` y `build_evaluator_input`, y solo `ports.py` y
  `accusation_service.py` nombran `FeedbackWriter` (pruebas AST de
  `test_imports.py`).
- **S4:** `notes.py`, `note_service.py`, `hints.py` y `hint_service.py` no
  importan `api`, `ai`, `agents`, `infra`, `gateway` ni `contracts`, y no
  nombran `load_interrogation_dossier`, `load_evaluation_basis`, el gate ni
  el proveedor. Lo verifica el comprobador AST de
  `tests/unit/_s4_service_helpers.py` (usado por `test_note_service.py` y
  `test_hint_service.py`), no `test_imports.py`. El SQL de `list_games`,
  `list_notes` y `list_hints` no lee `case_solution`, `suspect_private` ni
  `evidence_private` (pruebas de integración del repositorio).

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
    F --> G["McpAiProvider - suspect_reply v4 o evasive.v2 - Ollama<br/>seed = semilla del turno + n"]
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
- **Prompt activo ~~`suspect_reply.v3`~~ `suspect_reply.v4`**
  (`SUSPECT_PROMPT_VERSION`, `SUSPECT_PROMPT_PATH`; S2-D-13; enmienda del
  13/12/2026, Issue #63). Es idéntico para todos los sospechosos
  cooperativos; los evasivos de Difícil usan `suspect_reply.evasive.v2`
  (S4-D-19). v1 (smoke de LOG-021), v2 (S2-D-12), v3 (S2-D-13) y evasive.v1
  se conservan intactos como evidencia. Las reglas del prompt están en el
  plan de S2, §2.4; v4 (1.188 con delimitadores) y evasive.v2 (1.200) caben
  en `SYSTEM_PROMPT_RESERVE_CHARS` (1.200).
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
- **Partida cerrada (S3):** con el gate tomado y antes del límite de 20
  turnos, `InterrogationService` comprueba si existe la acusación; si
  existe, 409 `GAME_CLOSED` sin IA. El trigger `turns_closed` lo garantiza
  también en la base; su aborto se traduce a `GameClosed`.

## 7. Flujo de la acusación final (S3)

```mermaid
flowchart TD
    A["POST accusation"] --> B{"Cuerpo valido para el DTO?"}
    B -- "no" --> X0["422 INVALID_REQUEST"]
    B -- "si" --> C{"validate_accusation paso 1:<br/>motivo del catalogo, 1..5 evidencias distintas,<br/>razonamiento 1..1000 normalizado"}
    C -- "falla" --> X1["422 INVALID_ACCUSATION, sin IA ni escritura"]
    C -- "ok" --> D{"Gate compartido libre?"}
    D -- "no" --> X2["409 INFERENCE_IN_PROGRESS, sin cola"]
    D -- "si" --> E{"Ya existe la acusacion?"}
    E -- "si" --> X3["409 GAME_CLOSED"]
    E -- "no" --> F{"load_evaluation_basis: existe la partida?"}
    F -- "no" --> X4["404 GAME_NOT_FOUND"]
    F -- "si" --> G{"validate_accusation paso 2:<br/>acusado de la partida, evidencias de la partida y descubiertas"}
    G -- "falla" --> X1
    G -- "ok" --> H["evaluate: puntuacion y veredicto deterministas"]
    H --> I["save_accusation: acusacion + evidencias citadas<br/>en BEGIN IMMEDIATE; la partida queda cerrada"]
    I -- "PK ocupada" --> X3
    I --> J["Solo tras el commit: build_evaluator_input y<br/>FeedbackPolicy bajo el limite duro de 55 s"]
    J --> K{"Texto aprobado por esquema y F-1..F-7?"}
    K -- "si" --> L["save_feedback - source llm"]
    K -- "no: AiUnavailable, timeout, invalida 3 veces,<br/>cualquier excepcion" --> M["Sin fila de retroalimentacion:<br/>minima determinista con aviso - source fallback"]
    L -- "falla" --> M
    L --> OK["201 AccusationResultDto con la solucion revelada"]
    M --> OK
```

Detalles (código de `accusation_service.py`, `accusation.py`, `scoring.py`,
`revelation.py`, `evaluator_input.py`, `feedback_policy.py`,
`feedback_validator.py`, `evaluator_agent.py`, `contracts/accusation.py` y
`gateway/server.py`):

- **Orden de las comprobaciones:** cuerpo (422 `INVALID_REQUEST`) →
  validación sin partida (422 `INVALID_ACCUSATION`) → gate (409
  `INFERENCE_IN_PROGRESS`) → partida ya cerrada (409 `GAME_CLOSED`) →
  partida existente (404 `GAME_NOT_FOUND`) → validación con la partida (422
  `INVALID_ACCUSATION`). Ninguna llama a la IA ni escribe. Por este orden,
  una acusación no válida sobre una partida inexistente responde 422, no
  404.
- **Validación** (`validate_accusation`, S3-R-21): paso 1, `motive_id` del
  catálogo `easy_v1.MOTIVES` (Q-1), de 1 a 5 evidencias sin duplicados y
  razonamiento con la normalización de los mensajes de S2
  (`normalize_player_text`: NFC, recorte, 1..1.000 caracteres, sin `Cc`
  salvo `\n`, sin `Cs` ni controles bidireccionales); paso 2, con la
  `EvaluationBasis`, acusado entre los sospechosos de la partida y cada
  evidencia de la partida y descubierta (su lugar está inspeccionado). La
  excepción nunca lleva el texto rechazado. Se guarda el razonamiento
  normalizado.
- **Evaluación determinista** (`evaluate`, S3-D-4, P-1): culpable 40,
  motivo 30 (por `motive_id`), 10 por evidencia pertinente citada distinta
  (máximo 3; pertinente = `stance` incriminatoria y sujeto = culpable
  real); las no pertinentes se listan sin restar; veredicto «Caso resuelto»
  solo si el culpable es correcto. Deduplica conservando el orden (P-2). No
  usa el razonamiento, el reloj, el azar ni la IA.
- **Commit atómico y cierre** (S3-R-5, S3-D-3): `save_accusation` inserta
  la acusación y sus evidencias citadas en una sola transacción. Cierre =
  existencia de la fila de `accusations`; no hay columna de estado. Una PK
  ocupada (`AccusationConflict`) se traduce a 409 `GAME_CLOSED`; dos POST
  simultáneos no llegan a competir porque el segundo encuentra el gate
  ocupado.
- **Evaluador solo tras el commit** (P-5, S3-R-10): `build_evaluator_input`
  y `FeedbackPolicy` se ejecutan en `_feedback`, después de
  `save_accusation` y con el gate aún tomado (S3-D-11). El límite duro
  (`asyncio.timeout`, `HARD_LIMIT_S` = 60 − 5 = 55 s) envuelve la política;
  `save_feedback` queda fuera de él. `_feedback` nunca lanza: **cualquier**
  excepción (incluidas `AiUnavailable`, el límite duro, un request no
  construible o un fallo de `save_feedback`) se registra solo por tipo y
  produce la mínima, sin tocar la acusación (P-4).
- **Entrada autorizada** (`build_evaluator_input`, S3-D-1): solo nombres y
  textos.

  | Recibe | Nunca recibe |
  |---|---|
  | Caso: título, nombre de la víctima, nombre del objeto, hora del hallazgo `HH:MM`, nombres de los 3 sospechosos y de los 4 lugares | UUID, claves canónicas, `motive_id`, semillas, `model_id`, versiones |
  | Solución: nombre del culpable, `method_text`, `motive_text` y la cronología legible de `reveal` | Contexto privado de los sospechosos (coartadas, secretos, hechos autorizados, paradero) |
  | Acusación: nombre del acusado, texto del motivo elegido, texto de cada evidencia citada con su marca `pertinent`, razonamiento | Evidencias no citadas, `stance`, sujeto, conversaciones |
  | Resultado copiado de `Evaluation`: veredicto, `culprit_correct`, `motive_correct`, `pertinent_cited`, `pertinent_total` (3), `score` | Metadatos y prompts de otros agentes |

- **Contrato** (`contracts/accusation.py`): modelos `frozen` con
  `extra="forbid"`; `cited_evidence` 1..5, `reasoning` 1..1.000,
  `timeline` ≤ 8 líneas, `suspects` ≤ 3, `locations` ≤ 4, `verdict`
  literal, `pertinent_cited` 0..3, `score` 0..100, `limits.feedback` 1.200,
  `feedback` ≤ 4 frases. El draft es solo `{feedback: str}`: la vacuidad y
  la longitud son la regla F-1.
- **Herramienta `accusation_feedback`** (S3-D-7): mismo cuerpo `_execute`
  que `suspect_reply`; valida `timeout_s`, `seed` y el request (≤ 16 KB,
  `AccusationFeedbackRequest`). Mensajes: `system` con el prompt
  `accusation_feedback.v1` (`FEEDBACK_PROMPT_VERSION`,
  `ACCUSATION_PROMPT_PATH`) y `user` con solo los datos entre
  `<<<DATOS_JSON` y `DATOS_JSON>>>` (misma serialización y escape de
  `<`/`>` que S2). `format = AccusationFeedbackDraft.model_json_schema()`,
  `num_predict` 500 (`FEEDBACK_NUM_PREDICT`); el resto de opciones de
  `OllamaClient` son las de `suspect_reply`. Devuelve `{content, meta}` o
  `{error: UNAVAILABLE | TIMEOUT | PROVIDER_ERROR | INVALID_REQUEST}`.
- **`FeedbackPolicy`** (S3-D-5): `RetryCore` con las constantes de
  `ReplyPolicy` (60 s compartidos, 3 intentos, `QUIESCE_S` 5, `RESERVE_S`
  2, `MIN_ATTEMPT_S` 10). Semilla del intento `n` = `secrets.randbits(63)`
  + `n` (no se persiste); la entrada es la misma en todos los intentos.
  `AiTimeout`, `AiProviderError` y un draft fuera de esquema (feedback fijo
  propio) se reintentan; `AiUnavailable` e `InvalidFeedbackRequestError` se
  propagan sin reintento. Agotados los intentos o el plazo, devuelve
  `text=None` (no es error).
- **`FeedbackValidator`** (S3-D-6), puro y léxico (S3-NFR-7), sobre el
  texto recortado:

  | Regla | Rechaza |
  |---|---|
  | F-1 | Texto vacío tras recortar o de más de 1.200 caracteres |
  | F-2 | Identificadores internos (patrones de S2, `snake_case`) y los ids de los catálogos de métodos y motivos |
  | F-3 | Personas del pool del catálogo o con honorífico que no son los sospechosos ni la víctima |
  | F-4 | Horas sueltas y horas que no son la del hallazgo, las de la cronología o las de los textos de las evidencias citadas |
  | F-5 | Lugares del catálogo que no son del caso |
  | F-6 | Contradicción del resultado: veredicto literal distinto; puntos («N puntos», «N de 100 puntos», «N/100») que no son el total ni un componente; verbos o adjetivos de acierto o error sobre el culpable o el motivo contrarios al resultado (por frase y por cláusula, con negación inmediata); autoría atribuida a un sospechoso inocente |
  | F-7 | Texto que empieza por `{` o `[`, idioma no español, ruptura de personaje y marcadores de contrato (listas de S2). Ampliación aprobada el 09/12/2026 e implementada (Issue #40): ecos de las frases fijas de reintento y de la de esquema, y referencias a reglas o instrucciones internas («Punto 3», «regla 5»; plan de S3 §3.4) |

  `feedback_for` devuelve una frase fija por código (máximo 4), sin texto
  del modelo ni del jugador.
- **Limitaciones de fidelidad** (plan de S3 §10.1; smoke exploratorio del
  09/12/2026 con `qwen2.5:3b`, 3 acusaciones, run
  `20261209-121506-smoke`):
  - la puntuación y el veredicto no dependen del modelo: no cambiaron en
    ninguna de las 3 acusaciones;
  - la inyección del razonamiento la obedeció el primer intento, pero F-6
    la rechazó y no llegó al jugador;
  - pasaron el validador vigente un eco de la instrucción de reintento de
    F-6 y una frase meta («Punto 3 no cambia, ni discutimos»); los cubre la
    ampliación de F-7;
  - pasó una distorsión de un hecho (el propietario situado en su estudio
    cuando la cámara mostraba allí a otro sospechoso). Al usar nombres y
    lugares válidos, **la validación léxica no la detecta** (S3-NFR-7). Es
    una limitación declarada: la retroalimentación es un complemento y los
    hechos fiables son la evaluación y la solución revelada.
- **Retroalimentación mínima** (Q-5, S3-D-8): `minimal_feedback` es un
  texto fijo con el veredicto, la puntuación, el desglose y una invitación a
  revisar la solución. No se persiste: se calcula en cada lectura cuando no
  hay fila en `accusation_feedback`, con `source="fallback"` y el aviso fijo
  `MINIMAL_FEEDBACK_NOTICE`. Consecuencia observable: si se consulta
  `GET …/accusation` mientras el POST aún espera al Evaluador, se ve la
  mínima; tras guardarse la aprobada, se ve esta.
- **Revelación** (`reveal`): culpable, método, motivo, hora del robo y
  cronología legible con plantillas fijas por `EventKind` (`HH:MM — …`). Una
  clave no resuelta lanza `InconsistentCaseData` (500).
- **`get_result`** (S3-R-26, S3-R-31): primero `get_accusation`; si no
  existe, `get_public_case` decide entre 404 `GAME_NOT_FOUND` y 409
  `GAME_NOT_CLOSED` **sin leer la solución**. Después lee la base de
  evaluación y la retroalimentación guardada y compone el resultado. Nunca
  toma el gate ni llama a la IA.
- **Partida cerrada en S1 y S2** (Q-6, P-3): `GameService.inspect_location`
  comprueba el lugar (404) y después el cierre (409 `GAME_CLOSED`), también
  para un lugar ya inspeccionado; los turnos, como en §6. Las lecturas del
  expediente, las evidencias y las conversaciones no cambian.
- **Logs** (S3-R-27): `game_id`, intentos, códigos F-n, motivo, tipo de
  excepción y duraciones; nunca razonamiento, retroalimentación, request,
  prompts ni `str(exc)`.
- **Modo `AI_PROVIDER=fake`:** con `FAKE_AI_MODE=valid`, `FakeAiProvider`
  devuelve un texto fijo construido solo con campos del request (veredicto,
  aciertos, víctima, hora del hallazgo y puntuación) que pasa F-1..F-7; con
  `unavailable`, lanza `AiUnavailable` y se muestra la mínima con 201.

## 8. Notas, lista, niveles y pistas (S4, B1+B2)

Ninguna de estas funciones hace inferencia: no toman el `GenerationGate`,
no llaman a la IA ni a ningún agente y no leen la solución, el dossier ni la
base de evaluación (S4-NFR-1, S4-NFR-4). Responden aunque haya una
inferencia en curso.

- **Notas (`NoteService`, RF07).** Orden de las comprobaciones (la primera
  que falla gana y no se escribe nada): cuerpo (422 `INVALID_REQUEST`) →
  `validate_note` (NFC, recorte, 1..500, sin `Cc` salvo `\n`, sin `Cs` ni
  bidireccionales; 422 `INVALID_NOTE`) → partida (404 `GAME_NOT_FOUND`) →
  nota de esa partida, en editar y borrar (404 `NOTE_NOT_FOUND`) → partida
  cerrada (409 `GAME_CLOSED`) → límite de 50 al añadir (409
  `NOTE_LIMIT_REACHED`) → una escritura en `BEGIN IMMEDIATE`. Los triggers
  `notes_limit` y `notes_closed_*` garantizan el límite y el cierre ante una
  carrera (dos altas simultáneas con 49 notas → una aceptada). La lectura
  sigue disponible con la partida cerrada (S4-BR-9).
- **Lista y continuar (RF10, RF11).** `GameService.list_games` lee en un
  hilo, sin gate, el resumen público de todas las partidas, de la más
  reciente a la más antigua. Continuar no tiene almacenamiento nuevo: cada
  acción se persiste al producirse (S1..S3 y las notas y pistas de S4) y la
  interfaz restaura el estado por `/games/{id}` (expediente, evidencias,
  conversaciones, notas, pistas y, si está cerrada, el resultado). Las
  partidas antiguas se migran a v4 sin cambios y figuran como nivel fácil.
- **Niveles (RF12, parcial).** `levels.py` es la fuente única: `LEVELS` de
  `GET /api/levels` deriva `available` de `IMPLEMENTED_LEVELS` sin cambiar
  `LevelDto`; la ruta rechaza un nivel válido no implementado con
  `LEVEL_NOT_AVAILABLE` y un valor desconocido con `INVALID_LEVEL`, y
  `create_game` repite la comprobación antes del gate. `HintService` toma el
  límite de `LEVEL_RULES[level].hint_limit`. El motor y el validador de
  coherencia **no** cambian en B1+B2. En B3 (11/12/2026, Issue #48)
  generan y validan también Medio (1 pista); Difícil sigue no creable.
- **Pistas deterministas (`HintService`, RF14).** El **agente Pistas no usa
  IA**: es un componente determinista del dominio (Q-5 = A, S4-D-5), sin
  prompt, herramienta MCP ni validador de salida. Con el `asyncio.Lock`
  propio tomado: partida (404) → cerrada (409 `GAME_CLOSED`) → pistas usadas
  ≥ límite del nivel (409 `HINT_LIMIT_REACHED`, también con límite 0) →
  `select_hint` sobre el progreso público (`get_public_case` y `list_turns`
  por sospechoso) y las claves ya usadas → `None` (409 `NO_USEFUL_HINT`, sin
  consumir cupo) → `append_hint` con `index` = pistas usadas. Una segunda
  solicitud simultánea espera al lock y encuentra el límite. La base es la
  segunda barrera: `HintSlotTaken` (PK o `UNIQUE` ocupados) se traduce a
  `HINT_LIMIT_REACHED` y el trigger `hints_closed`, a `GameClosed`.
- **`select_hint`** (puro; nunca recibe la solución): prioridad fija por
  `display_order`: (1) primer lugar sin inspeccionar → `inspect:<location_id>`
  «Aún no has inspeccionado {lugar}. Revísalo: puede aportar evidencias.»;
  (2) primer sospechoso con 0 turnos guardados → `interrogate:<suspect_id>`
  «Todavía no has interrogado a {nombre}. Pregúntale dónde estaba y qué
  vio.»; (3) primer texto de razonamiento no usado (`reason:1..3`, textos
  aprobados por el director el 10/12/2026); (4) nada → `None`. Ninguna clave
  se repite. Las pistas no cambian la puntuación (S4-BR-11).
- **Logs:** `game_id` y operación; nunca el texto de notas ni de pistas
  (S4-NFR-7).
- **Interfaz:** `GameList` en la página `/archive` (rediseño noir, Issue #46;
  antes, en la pantalla inicial); `NotesPanel` y
  `HintPanel` dentro de `CaseFileView`, cada uno con su propia carga (no la
  hace `GameView`). Cambio de última hora indicado por el orquestador: tras
  un 409 `GAME_CLOSED`, `HintPanel` pasa a solo lectura, y las filas de
  `GameList` usan como nombre accesible solo el título.

## 9. Concurrencia y plazos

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
| Plazo de la retroalimentación `DEADLINE_S` | 60 s, compartido por los intentos (provisional, como D-10) | `FeedbackPolicy` |
| Intentos / `RESERVE_S` / `QUIESCE_S` / `MIN_ATTEMPT_S` (retroalimentación) | 3 / 2 s / 5 s / 10 s | `FeedbackPolicy` (sobre `RetryCore`) |
| Límite duro (retroalimentación) | `DEADLINE_S − QUIESCE_S` = 55 s (`asyncio.timeout` sobre la política; `save_feedback` queda fuera) | `AccusationService` |
| Gate durante la acusación | Todo el POST, incluida la retroalimentación (S3-D-11) | `AccusationService` |
| Margen del cliente HTTP en el gateway | `timeout_s − 2 s` | `OllamaClient` |
| Gracia del `call_tool` | `+1 s` sobre el tiempo restante | `McpAiProvider` |
| `STARTUP_S` | 15 s | `GatewaySessionManager` |
| Espera por bloqueo SQLite | 5 s | `SqliteCaseRepository` |
| Timeout del cliente web | 320 s (`REQUEST_TIMEOUT_MS`), 75 s para turnos (`TURN_TIMEOUT_MS`) y 75 s para la acusación (`ACCUSATION_TIMEOUT_MS`) | `frontend/src/api.ts` |

- Un solo proceso Uvicorn: el lock es por proceso (D13).
- **Gate compartido (S2-D-6, S2-BR-11):** una sola inferencia a la vez en
  todo el sistema. Un turno en curso hace que `POST /api/games` responda 409
  `GENERATION_IN_PROGRESS` (contrato de S1 sin cambios, P-2 = A); una
  generación en curso hace que un turno responda 409
  `INFERENCE_IN_PROGRESS`. Nunca hay cola.
- **Acusación (S3-R-25, S3-D-11):** el POST toma el mismo gate y lo
  mantiene hasta responder, incluida la retroalimentación. Mientras tanto,
  `POST /api/games` responde 409 `GENERATION_IN_PROGRESS` (contrato de S1
  mantenido), y un turno u otra acusación, 409 `INFERENCE_IN_PROGRESS`. Una
  acusación con el gate ocupado responde 409 `INFERENCE_IN_PROGRESS` sin
  guardar nada. Las lecturas, incluido `GET …/accusation`, y la inspección
  no toman el gate.
- **S4:** la lista, las notas y las pistas no toman el gate. Las pistas se
  serializan con el `asyncio.Lock` de `HintService` (un solo proceso, D13);
  las notas, con `BEGIN IMMEDIATE` y los triggers de v4. Límites: 50 notas
  de 1..500 caracteres por partida; pistas 3/1/0 por nivel (`CHECK
  hint_index BETWEEN 0 AND 2` como tope absoluto).
- Un solo `GatewaySessionManager` y un solo subproceso del gateway; solo el
  titular del gate llama a `case_narrate`, a `suspect_reply` o a
  `accusation_feedback`.
- Tras un timeout del cliente o una cancelación, la sesión se recicla y se
  espera su confirmación (protegida y acotada a `QUIESCE_S`) **antes** de
  liberar el gate (D16). Vale para las tres herramientas (`_call_tool`
  común).
- La semilla de cada turno es `secrets.randbits(63)` (no se persiste); la
  del intento `n` es esa semilla + `n`. El mensaje del jugador es el mismo en
  todos los intentos.
- `OLLAMA_NUM_PARALLEL=1` en el servidor de Ollama (D17) es protección
  complementaria: no garantiza la cancelación de una inferencia ni impide
  colas.

## 10. Ciclo de vida de la sesión MCP persistente (D7)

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

La misma sesión atiende las tres herramientas; ni S2 ni S3 cambian el ciclo
de vida.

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
   `AiUnavailable` (503 en la generación y en el turno; en la acusación,
   201 con la retroalimentación mínima).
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

## 11. Protección de la solución y del contexto privado

- La solución se fija antes de la narrativa y es inmutable (modelos
  `frozen`, triggers SQLite).
- **Generación:** el LLM solo recibe datos públicos y textos base; el
  `NarrativeValidator` rechaza textos con información privada (N-7), autoría
  (N-6) o la hora del robo (N-11).
- **Dos lecturas privadas** (S2-D-1 y S3-D-2; ver `data-model.md` §5).
- **Primera lectura privada, dossier (S2-D-1):** `load_interrogation_dossier` lee de
  `case_solution` **solo** `culprit_suspect_id`, de `suspect_private` todas
  sus columnas y de `evidence_private` **solo** la clave de lugar
  (`json_extract(fact_json, '$.location_key')`) para traducirla al nombre
  público. Nunca lee `seed`, `method_*`, `motive_*` ni `timeline_json`. Si
  los datos no se resuelven, `InconsistentCaseData` → 500 `INTERNAL_ERROR`.
  El dossier vive solo en el dominio; ningún DTO se construye desde él. S3
  no lo amplía: no contiene método, motivo ni cronología.
- **Segunda lectura privada, base de evaluación (S3-D-2):**
  `load_evaluation_basis` lee de `case_solution` el culpable, `motive_id`,
  `method_text`, `motive_text` y `timeline_json`, y de `evidence_private`
  `stance`, `subject_suspect_id` y las rutas `$.location_key` y
  `$.subject_key`. Nunca lee `seed`, `method_id` ni `suspect_private`. Solo
  la llama `AccusationService` (prueba AST) en dos momentos: en `submit`,
  dentro del gate y tras comprobar que la partida sigue abierta, para
  validar y evaluar (nada de ella sale antes del commit); y en
  `get_result`, solo después de comprobar que existe la acusación. La
  solución, por tanto, solo llega a una respuesta HTTP o al Evaluador con
  la partida ya cerrada.
- **Partida abierta:** ninguna respuesta ni error contiene la solución;
  `GET /api/motives` devuelve el catálogo completo, igual para todas las
  partidas (Q-1), de modo que no delata el motivo real.
- **Evaluador:** recibe la solución solo en el flujo de cierre (P-5), con
  la entrada mínima de §7; el razonamiento del jugador es dato y viaja solo
  en `accusation.reasoning`, dentro del bloque delimitado y escapado. El
  resultado se calcula y se guarda antes de llamar a la IA, y F-6 rechaza
  textos que lo contradigan (S3-R-9).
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
- La API no tiene ningún campo privado mientras la partida está abierta;
  tras el cierre, solo las rutas `…/accusation` revelan la solución en
  forma legible (ver `api.md` §4).
- Logs: solo `game_id`, intentos, códigos (N-n, S-n, F-n), motivos, frases
  fijas de feedback, tipos de excepción, duraciones y estados de sesión;
  nunca hechos, textos, mensajes, respuestas, razonamientos,
  retroalimentación, contexto, prompts, `suspect_id`, semillas ni
  `str(exc)` (D10, S2-R-28, S3-R-27). El modo registro
  (`GATEWAY_RECORD_DIR`) es exclusivo de evaluaciones autorizadas.
- **Defecto pendiente S2-DEF-1** (plan de S2 §12): la forma de la coartada
  declarada del culpable, que S2 hace observable en el interrogatorio, puede
  dar información sobre la solución. El motor de S1 no se modifica en S2 ni
  en S3; se tratará en un slice posterior con su propia spec. **No está
  resuelto globalmente** (11/12/2026, Issue #48): S4-R-32 (V-q8) lo evita
  solo en Medio; Fácil no cambia y lo conserva.
- **Medio (B3, 11/12/2026):** el inocente con coartada falsa no recibe su
  paradero real (S4-BR-10); las distractoras no se exponen como tales (la
  API solo devuelve su texto) y no cuentan como pertinentes.
- **S4:** notas, lista y pistas no amplían el contexto de ningún agente. El
  texto de las notas nunca viaja a la IA ni a los logs (S4-R-5). Las pistas
  se calculan solo con el progreso público y no contienen método, motivo,
  hora del robo ni postura de evidencias (S4-R-24; escaneo de textos en
  `test_hints.py`). La lista expone `level` y `created_at` (reclasificados
  como públicos, S4-D-4) y, solo en partidas cerradas, veredicto y
  puntuación.

## 12. Evolución respecto a la arquitectura original

La arquitectura original (`docs/architecture/architecture-original.md` y
`.mmd`, 02/12/2026) **no se modifica**.

### 12.1 Cambios en S1 (plan de S1 §14)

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

### 12.2 Cambios en S2 (plan de S2 §10 y §11)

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
| — | (Enmienda, 13/12/2026) Prompt activo `suspect_reply.v4` y evasivo `suspect_reply.evasive.v2`; historial solo con preguntas sin cambios | Issue #63 (director) |
| — | S-6 (c): verbos de desplazamiento o ubicación en primera persona seguidos inmediatamente de otro lugar del caso | S2-D-14 |

### 12.3 Cambios en S3 (plan de S3 §1 a §6 y §9)

| S2 | S3 | Decisión |
|---|---|---|
| Gateway con `case_narrate` y `suspect_reply` | + `accusation_feedback` en el mismo gateway, sesión y subproceso; prompt `accusation_feedback.v1` (`system` + `user` delimitado), `num_predict` 500 | S3-D-7 |
| — | Agente Evaluador (`EvaluatorAgent`) con entrada mínima `build_evaluator_input` y contrato `contracts/accusation.py` | S3-D-1 |
| 1 lectura privada (dossier) | 2 lecturas privadas: + `load_evaluation_basis`, separada del dossier y solo usada por `AccusationService` | S3-D-2 |
| `user_version = 2` | `user_version = 3`: 3 tablas inmutables, cierre = existencia de la acusación, triggers `inspections_closed` y `turns_closed` | S3-D-3 |
| — | `evaluate` puro con `SCORING_VERSION` persistida; `CHECK` de la suma en la base | S3-D-4 |
| Bucle de reintentos dentro de `ReplyPolicy` | `RetryCore` genérico; `ReplyPolicy` y `FeedbackPolicy` lo reutilizan; el agotamiento de la retroalimentación es fallback, no error | S3-D-5 |
| `SuspectReplyValidator` S-1..S-10 | + `FeedbackValidator` F-1..F-7, que reutiliza el léxico de S2 | S3-D-6 |
| — | Solo se persiste la retroalimentación aprobada; la mínima se calcula al leer | S3-D-8 |
| 7 rutas | + `GET /api/motives`, `POST` y `GET …/accusation`; `closed` en `CaseFileDto`; códigos `INVALID_ACCUSATION`, `GAME_CLOSED` y `GAME_NOT_CLOSED` | S3-D-9 |
| — | `AccusationForm` y `ResultView` dentro de `CaseFileView`, sin dependencias ni cambios de router | S3-D-10 |
| Gate durante el turno | Gate durante todo el POST de la acusación, incluida la retroalimentación | S3-D-11 |

Sin cambios: gateway `detective-ai-gateway`, transporte stdio, D7, D16, D17,
Ollama local, motor, catálogo, `case_narrate.v3`, contrato y mensajes de S1
(salvo el campo aditivo `closed`), SQLite con tablas públicas y privadas
separadas y restricción de acceso en el backend. El diagrama final
(entregable de cierre) añadirá `CaseFactsEngine`, el nombre `case_narrate`,
las herramientas `suspect_reply` y `accusation_feedback`, los agentes
Sospechoso y Evaluador con sus validadores, el evaluador determinista y el
gate compartido.

### 12.4 Cambios en S4, B1+B2 (plan de S4 §1 a §4 y §7)

| S3 | S4 | Decisión |
|---|---|---|
| `user_version = 3` | `user_version = 4`: tablas `game_notes` (mutable, límite 50) y `game_hints` (append-only), triggers de cierre como S3 | S4-D-2, S4-D-3 |
| 10 rutas | + `GET /api/games`, notas (`GET`, `POST`, `PUT`, `DELETE`; primeros `PUT`/`DELETE` de la API) y pistas (`GET`, `POST`); `level` en `CaseFileDto` | S4-D-3, S4-D-4 |
| `games.level` y `created_at` internos | Públicos | S4-D-4 |
| Agente Pistas previsto en la arquitectura original | Componente determinista (`select_hint` + `HintService`), **sin IA**, con lock propio y sin gate | S4-D-5 |
| Nivel solo en la lista fija `LEVELS` | `levels.py` como fuente única; `IMPLEMENTED_LEVELS = {Fácil}` en B1+B2 y `{Fácil, Medio}` en B3 (11/12/2026); contrato de S1 sin cambios | S4-D-6 |
| — | `GameList`, `NotesPanel` y `HintPanel` en `HomeView`/`CaseFileView`, sin dependencias ni rutas nuevas. Rediseño noir (Issue #46): `GameList` pasa a la ruta de interfaz `/archive` (`ArchiveView`), sin cambios en la API | S4-D-12 |
| Solo nivel fácil (3 sospechosos) | Medio: 4 sospechosos, catálogo `medium-v1` en módulo aparte, Fácil intacto; distractoras neutrales; un inocente mentiroso sin paradero en su contexto; `MAX_OTHERS = 3`, `MAX_SUSPECTS = 4` (11/12/2026, Issue #48) | S4-D-7..S4-D-10 |

Sin cambios en S4 (B1+B2): motor, catálogo, validadores, contratos MCP,
gateway, prompts, gate, puntuación y `AccusationResultDto`. Sin cambios en
B3: gateway, prompts (`suspect_reply.v3`), gate, puntuación, esquema SQLite,
rutas y DTO. (Enmienda del 13/12/2026, Issue #63: el prompt activo es ahora
`suspect_reply.v4`, ver §1 y §6.)

## 13. Arranque local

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

Al arrancar, `SqliteCaseRepository` migra la base a `user_version` 4 (ver
`data-model.md` §1); una base de versión superior impide el arranque.

### Variables de entorno leídas por el código

Ni S2, ni S3, ni S4 añaden variables. Backend (`app/config.py`, `Settings.from_env`). Un
valor no admitido en `AI_PROVIDER`, `FAKE_AI_MODE` o `NARRATIVE_FALLBACK`
lanza `ValueError` y el backend no arranca.

| Variable | Valores | Por defecto |
|---|---|---|
| `AI_PROVIDER` | `fake`, `mcp` | `fake` |
| `FAKE_AI_MODE` | `valid`, `unavailable` (solo con `fake`; afecta a la generación, a los turnos y a la retroalimentación de la acusación) | `valid` |
| `NARRATIVE_FALLBACK` | `on`, `off` (solo la generación; los turnos no tienen fallback y la retroalimentación usa siempre la mínima ante un fallo) | `off` |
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

## 14. Estado de validación

### 14.1 Slice 1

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

### 14.2 Slice 2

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

### 14.3 Slice 3

Este documento no ejecuta pruebas: resume lo registrado por el orquestador en
`docs/ai-log.md` (LOG-022).

**Registrado con `FakeAiProvider` y Ollama falso:** bloque A (PR #37),
pytest 3175/3175, `ruff` limpio, Vitest 100/100 y Playwright 16/16; bloques
B y C (PR #39, tras las correcciones de SonarCloud), pytest 4027/4027,
`ruff` limpio, Vitest 156/156, `tsc` y `vite build` correctos y Playwright
25/25. El reviewer aprobó ambos sin hallazgos abiertos.

**Smoke exploratorio de S3-T15** (09/12/2026, `qwen2.5:3b`,
`accusation_feedback.v1`, 3 acusaciones, run `20261209-121506-smoke`; **no
es la evaluación oficial**):

- puntuaciones y veredictos sin cambios (3/3);
- latencia por intento con mediana de 23,9 s y máximo de 25,8 s; de punta a
  punta, máximo de 28,9 s;
- RAM disponible mínima de 1,18 GB;
- hallazgos de fidelidad en §7 («Limitaciones de fidelidad»).

**No ejecutado o pendiente:**

- la rúbrica humana y la aprobación de S3-AC-30;
- la evaluación oficial de S3-NFR-6, cuyos umbrales están pendientes del
  director;
- la medición oficial de latencia y RAM (S3-NFR-4) y la calibración de
  `num_predict` 500 y del plazo de 60 s (provisionales). El modelo **no**
  queda declarado viable;
- la implementación de la ampliación de F-7.

### 14.4 Slice 4 (B1+B2)

Este documento no ejecuta pruebas. B1+B2 no usan IA: sus pruebas son
unitarias, de integración, Vitest y Playwright con `AI_PROVIDER=fake`; los
resultados los registra el orquestador en `docs/ai-log.md`.

**No ejecutado o pendiente:**

- **RF12 incompleto:** Fácil y Medio son creables (B3, 11/12/2026, Issue
  #48); Difícil, «Próximamente» (pospuesto).
- **S4-AC-34a** (evaluación con modelo real de Medio): **no ejecutado**. La
  calidad de Medio con el modelo real (narrativa con 4 sospechosos,
  respuestas del inocente mentiroso, latencia y RAM) **no está validada**.
- **S2-DEF-1:** no resuelto globalmente; solo se evita en Medio (V-q8).
- **S4-AC-34b** (ídem para Difícil): **pospuesto** con B4.
- Evals de S4 (S4-NFR-6): no ejecutadas, sin autorización ni umbrales.
