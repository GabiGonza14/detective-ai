# Arquitectura final — Detective AI

> **Arquitectura implementada (final) — 13 de diciembre de 2026.**
> Contrastada con el código de `main` (merge `a9f5840`): `backend/app/`,
> `backend/gateway/`, `backend/contracts/` y `frontend/src/`.

## 1. Estado

- **Tipo:** arquitectura final de cierre (Issue #71). Es el par de la
  [arquitectura original](architecture-original.md) del 02/12/2026, que
  **no se modifica**.
- **Detalle técnico:** este documento es la vista de alto nivel. El detalle
  por componente, los flujos y los parámetros están en
  [`docs/specs/architecture.md`](../specs/architecture.md); el esquema en
  [`docs/specs/data-model.md`](../specs/data-model.md); los contratos HTTP en
  [`docs/specs/api.md`](../specs/api.md); los agentes en
  [`agents.md`](agents.md).
- **Desarrollo funcional congelado** desde el 13/12/2026 (LOG-036).
- **RF13 y el slice S5 quedan excluidos formalmente** por decisión del
  director del 13/12/2026 (ver §4).

## 2. Diagrama

- Fuente Mermaid: [`architecture-final.mmd`](architecture-final.mmd)
  (idéntica al bloque siguiente).
- Imagen exportada por el director desde Mermaid Live Editor:
  [`architecture-final.svg`](../deliverables/architecture-final.svg).
- Vista de alto nivel; agrupa componentes. Los nombres de archivo están en
  §3.

```mermaid
---
title: "Arquitectura implementada (final) — 13 de diciembre de 2026"
config:
  theme: neutral
  flowchart:
    nodeSpacing: 30
    rankSpacing: 45
---
flowchart LR
    subgraph DEV["A. Entorno de desarrollo"]
        DIR["Director humano<br/>decide y aprueba"]
        CC["Claude Code<br/>orquestador · CLAUDE.md y Skills"]
        SUB["Subagentes de desarrollo<br/>product-owner · architect · developer<br/>qa-engineer · reviewer"]
        ART["docs/specs, pruebas y GitHub<br/>Pytest · Vitest · Playwright"]
    end

    subgraph RUN["B. Entorno de ejecución local"]
        USR["Jugador<br/>navegador web"]
        SPA["React + TypeScript + Vite<br/>escenas noir · router propio<br/>retratos SVG por código, sin IA"]

        subgraph BACK["Backend FastAPI + Pydantic · 1 worker · 127.0.0.1"]
            API["API REST /api<br/>DTO extra=forbid · errores fijos"]

            subgraph DOMAIN["Dominio determinista - sin dependencias de IA"]
                SVC["Servicios<br/>GameService · InterrogationService<br/>AccusationService"]
                GATE["GenerationGate compartido<br/>una inferencia a la vez, sin cola"]
                ENG["CaseFactsEngine + catálogos<br/>easy-v2 · medium-v1 · hard-v1<br/>levels.py: Fácil, Medio, Difícil"]
                COH["CoherenceValidator<br/>hechos y reglas del nivel"]
                POL["Políticas de reintento<br/>GenerationPolicy · ReplyPolicy<br/>FeedbackPolicy sobre RetryCore"]
                VAL["Validadores de salida del LLM<br/>N-1..N-11 · S-1..S-10 · F-1..F-7"]
                SCO["Evaluación determinista<br/>scoring · revelation"]
                NH["NoteService · HintService<br/>pistas deterministas, sin IA ni gate"]
            end

            subgraph AGENTS["Agentes del juego - sin estado ni herramientas"]
                CW["Narrador del caso<br/>CaseWriter"]
                SA["Sospechoso ×N<br/>SuspectAgent"]
                EA["Evaluador<br/>EvaluatorAgent, tras el cierre"]
            end

            subgraph AIL["Capa de IA - puerto AiProvider"]
                MCPP["McpAiProvider<br/>GatewaySessionManager"]
                FAKE["FakeAiProvider<br/>AI_PROVIDER=fake"]
            end
        end

        subgraph MCP["Servidor MCP detective-ai-gateway - subproceso stdio"]
            TOOLS["Herramientas, no agentes<br/>case_narrate · suspect_reply<br/>accusation_feedback"]
            PROMPTS["Prompts versionados<br/>case_narrate.v3 · suspect_reply.v4<br/>suspect_reply.evasive.v2 · accusation_feedback.v1"]
        end

        OLL["Ollama local<br/>qwen2.5:3b, no confirmado<br/>OLLAMA_NUM_PARALLEL=1"]

        subgraph DB["Persistencia SQLite - user_version 4"]
            DB_PUB["Tablas públicas y progreso<br/>partida, lugares, sospechosos, evidencias<br/>turnos, acusación, notas, pistas"]
            DB_SOL["Tablas privadas<br/>case_solution · suspect_private<br/>evidence_private · 2 lecturas privadas"]
        end
    end

    DIR -->|"aprueba"| CC
    CC -->|"delega"| SUB
    CC -->|"pruebas y Git"| ART
    SUB -.->|"construyen y verifican"| SVC

    USR -->|"acciones"| SPA
    SPA -->|"JSON sin solución en partida"| API
    API <--> SVC
    API <--> NH
    SVC -->|"hold"| GATE
    SVC --> ENG
    ENG --> COH
    SVC --> POL
    POL <-->|"valida salidas"| VAL
    SVC --> SCO
    POL -->|"contexto autorizado"| AGENTS
    CW --> MCPP
    SA --> MCPP
    EA --> MCPP
    AGENTS -.->|"modo fake"| FAKE
    MCPP -->|"stdio, sesión persistente"| TOOLS
    TOOLS --- PROMPTS
    TOOLS -->|"HTTP /api/chat"| OLL
    SVC -->|"estado"| DB_PUB
    NH -->|"solo lecturas públicas"| DB_PUB
    SVC -->|"acceso restringido en el backend"| DB_SOL

    classDef dev fill:#eef2f7,stroke:#64748b,color:#0f172a
    classDef ui fill:#dbeafe,stroke:#3b82f6,color:#0f172a
    classDef engine fill:#dcfce7,stroke:#16a34a,color:#052e16
    classDef gameAgent fill:#ffedd5,stroke:#ea580c,color:#431407
    classDef mcpTool fill:#ccfbf1,stroke:#0d9488,color:#042f2e
    classDef provider fill:#ede9fe,stroke:#7c3aed,color:#2e1065
    classDef data fill:#fef9c3,stroke:#ca8a04,color:#422006
    classDef restricted fill:#fee2e2,stroke:#dc2626,stroke-width:3px,color:#450a0a
    classDef fallback fill:#f9fafb,stroke:#9ca3af,stroke-dasharray:3 3,color:#1f2937

    class DIR,CC,SUB,ART dev
    class USR,SPA,API ui
    class SVC,GATE,ENG,COH,POL,VAL,SCO,NH engine
    class CW,SA,EA gameAgent
    class TOOLS,PROMPTS mcpTool
    class MCPP,OLL provider
    class FAKE fallback
    class DB_PUB data
    class DB_SOL restricted

    style DEV fill:#fafafa,stroke:#94a3b8
    style RUN fill:#ffffff,stroke:#94a3b8
    style BACK fill:#f8fafc,stroke:#64748b
    style DOMAIN fill:#f0fdf4,stroke:#16a34a
    style AGENTS fill:#fff7ed,stroke:#ea580c
    style AIL fill:#faf5ff,stroke:#7c3aed
    style MCP fill:#f0fdfa,stroke:#0d9488
    style DB fill:#fefce8,stroke:#ca8a04
```

### Leyenda

| Estilo | Significado |
|---|---|
| Gris azulado claro | Entorno de desarrollo (no forma parte del sistema en ejecución) |
| Azul | Interfaz y API |
| Verde | Dominio determinista: servicios, gate, motor de hechos, validadores, evaluación, notas y pistas |
| Naranja | Agentes del juego (componentes del backend, no procesos aparte) |
| Turquesa | Herramientas y prompts del servidor MCP (no son agentes) |
| Violeta | Adaptador MCP del proveedor de IA y Ollama |
| Gris discontinuo | Proveedor falso para pruebas y ejecución sin Ollama |
| Amarillo | Datos públicos y de progreso en SQLite |
| Rojo, borde grueso | Solución y contexto privado |
| Flecha doble | Petición y respuesta validada |
| Flecha discontinua | Relación condicional o de construcción |

## 3. Componentes implementados

| Capa | Componentes (archivos) | Responsabilidad |
|---|---|---|
| Interfaz | `frontend/src/App.tsx`, `router.ts`, `api.ts`, `components/*` | Escenas de la partida (Oficina, Expediente, Interrogatorio, Lugares, Evidencias, Cuaderno y pistas, Acusación, Resultados), archivo de casos y selector de nivel. Timeouts de cliente: 320 s (generación) y 75 s (turno y acusación) |
| Interfaz | `portrait.ts`, `components/SuspectPortrait.tsx` | Retratos decorativos en SVG generados **por código** (hash FNV-1a y mulberry32 sobre el nombre). **No son IA** y no son RF13 (LOG-032, LOG-033) |
| API | `app/api/routes.py`, `dto.py`, `errors.py` | Validación de entradas, DTO públicos sin solución en partida, errores fijos |
| Composición | `app/main.py`, `app/config.py` | Un repositorio, un proveedor de IA y un `GenerationGate` compartidos; arranque del gateway en el `lifespan` |
| Dominio | `facts_engine.py`, `catalogs/{easy_v1,medium_v1,hard_v1}.py`, `levels.py` | Hechos canónicos y solución fijados **antes** de cualquier LLM; tres niveles creables (`IMPLEMENTED_LEVELS`) |
| Dominio | `coherence.py` | Validador de coherencia determinista (no es un agente) |
| Dominio | `generation_policy.py`, `reply_policy.py` (`RetryCore`), `feedback_policy.py` | Plazos compartidos, 3 intentos, feedback fijo, fallback o error controlado |
| Dominio | `narrative_validator.py`, `reply_validator.py`, `feedback_validator.py`, `lexicon.py` | Validación léxica determinista de toda salida del LLM (N-n, S-n, F-n) |
| Dominio | `scoring.py`, `revelation.py`, `accusation.py`, `evaluator_input.py` | Puntuación y veredicto sin IA; revelación tras el cierre; entrada mínima del Evaluador |
| Dominio | `note_service.py`, `notes.py`, `hint_service.py`, `hints.py` | Cuaderno de notas y pistas deterministas; sin gate, sin IA, sin lecturas privadas |
| Agentes del juego | `app/agents/case_writer.py`, `suspect_agent.py`, `evaluator_agent.py` | Construyen el request autorizado y parsean el draft (ver [`agents.md`](agents.md)) |
| IA | `app/ai/mcp_provider.py`, `mcp_session.py`, `fake_provider.py` | Puerto `AiProvider` con adaptador MCP y adaptador falso |
| Compartido | `contracts/narrative.py`, `suspect.py`, `accusation.py` | Contratos Pydantic `frozen` y `extra="forbid"` de la frontera MCP |
| Frontera MCP | `gateway/server.py`, `ollama_client.py`, `prompts/` | `detective-ai-gateway` (FastMCP, stdio): `case_narrate`, `suspect_reply`, `accusation_feedback`; request ≤ 16 KB; prompt versionado con SHA-256 en `meta` |
| Generación local | Ollama | `qwen2.5:3b` por defecto (`OLLAMA_MODEL`), `num_ctx` 4096, `temperature` 0,7 |
| Persistencia | `app/infra/sqlite_repository.py`, `schema*.sql` | SQLite `user_version` 4; tablas públicas y privadas separadas; triggers de inmutabilidad y cierre |

## 4. Comparación con la arquitectura original

Fuente de las decisiones: `docs/specs/architecture.md` §12 y los planes de
`docs/specs/slice-1` a `slice-4`.

| Original (02/12/2026) | Final (13/12/2026) | Motivo / decisión |
|---|---|---|
| El Generador de casos invoca `case_generate`, que produce la solución canónica | `CaseFactsEngine` (dominio, determinista) fija hechos y solución; el agente narrador invoca `case_narrate` solo para redactar textos públicos | D1, D2, P-6 |
| Validación de la salida del caso completo | Dos fases: `CoherenceValidator` (hechos) y `NarrativeValidator` N-1..N-11 (textos) | D1 |
| El LLM redacta todos los textos | Víctima, objeto, lugares y sospechosos; las evidencias son siempre el `base_text` del motor | D19 |
| Cliente MCP sin ciclo de vida definido | Sesión stdio persistente con tarea propietaria, reciclado antes de liberar el gate y estado `unconfirmed` | D7, D16 |
| Modelo de Ollama por validar | `qwen2.5:3b` por defecto, **no confirmado** (sin evaluación oficial aprobada) | Piloto LOG-010; §5 |
| — | Módulo `contracts/` compartido y prompts versionados en el gateway | D9, D18 |
| — | `OLLAMA_NUM_PARALLEL=1` como requisito del entorno | D17 |
| Sospechoso con «control de fugas» genérico | `SuspectAgent` sin herramientas; contexto autorizado mínimo; historial al LLM solo con preguntas; validador S-1..S-10 | S2-D-1, S2-D-2, S2-D-4, S2-D-11..S2-D-14 |
| — | `suspect_reply` en el mismo gateway y sesión; mensajes `system` + `user` con datos delimitados | S2-D-3 |
| Una inferencia por operación, sin política de concurrencia | `GenerationGate` compartido por generación, turnos y acusación; 409 sin cola | S2-D-6, S3-D-11 |
| Evaluador invoca `accusation_feedback` | Puntuación y veredicto **deterministas** antes de la IA; el Evaluador solo redacta, tras el commit; F-1..F-7; retroalimentación mínima si falla | S3-D-1, S3-D-4..S3-D-8, S3-D-11 |
| Repositorio con acceso restringido a la solución | Dos lecturas privadas explícitas (dossier y base de evaluación), verificadas por pruebas AST | S2-D-1, S3-D-2 |
| Partida sin estado de cierre definido | Cierre = existencia de la fila de `accusations`; triggers de cierre | S3-D-3 |
| Agente **Pistas** con `hint_generate` | **No es un agente ni usa IA**: `select_hint` + `HintService` deterministas, con lock propio y sin gate | S4-D-5 (Q-5 = A) |
| — | Cuaderno de notas, archivo de casos y continuar partida (tablas `game_notes` y `game_hints`) | S4-D-2, S4-D-3, S4-D-12 |
| Reglas de nivel sin fuente definida | `levels.py` como fuente única; Fácil, Medio y Difícil creables | S4-D-6, S4-D-7..S4-D-10, S4-D-15, S4-D-16, S4-D-19, S4-D-20, S4-D-23 |
| — | Prompt evasivo para los sospechosos no cooperativos de Difícil | S4-D-19; enmienda del 13/12/2026 (Issue #63): `suspect_reply.v4` y `suspect_reply.evasive.v2` |
| Agente **Imágenes** con `image_generate` e imágenes predeterminadas de fallback | **No implementado.** RF13 y el slice S5 **excluidos formalmente** por decisión del director del 13/12/2026. La interfaz usa SVG estáticos y retratos generados por código, sin IA | Decisión del director, 13/12/2026 |
| Slices S1 a S5 | S1 a S4 implementados; S5 excluido | Decisión del director, 13/12/2026 |
| — | Proveedor `FakeAiProvider` (`AI_PROVIDER=fake`) para pruebas y ejecución sin Ollama | Plan de S1 |

**Sin cambios respecto al original:** separación interfaz / dominio / IA;
dominio sin dependencias de proveedor (`tests/architecture/test_imports.py`);
gateway `detective-ai-gateway` con transporte stdio; Ollama local; SQLite con
tablas públicas y privadas separadas y restricción en el backend; solución
fijada antes de la partida e inmutable; stack (React + TypeScript + Vite,
FastAPI + Pydantic, SQLite, Ollama, MCP SDK de Python, Pytest, Vitest y
Playwright); sin PostgreSQL, LangGraph, RAG, n8n ni Docker.

**Agentes del juego previstos frente a implementados:**

| Previsto | Implementado |
|---|---|
| Generador de casos | Sí, como narrador (`CaseWriter`): no decide hechos ni solución |
| Sospechoso (una instancia por sospechoso) | Sí (`SuspectAgent`, sin estado; una llamada por turno y sospechoso) |
| Evaluador de la acusación | Sí (`EvaluatorAgent`), solo redacta; no puntúa |
| Pistas | No como agente: componente determinista |
| Imágenes | No: RF13 excluido |

## 5. Limitaciones y decisiones abiertas

Resumen; el estado de validación por slice está en
`docs/specs/architecture.md` §14 y en `docs/ai-log.md`.

- **Modelo no confirmado.** `qwen2.5:3b` es el valor por defecto, pero
  ninguna evaluación con modelo real tiene veredicto aprobado (LOG-037): S1
  cumple los criterios automáticos con revisión humana pendiente; S2 no
  cumple el umbral de turnos aprobados (74,5 % < 90 %); S3 solo tiene un
  smoke sin umbrales; S4-AC-34a/b y S4-NFR-6 no se ejecutaron. Los plazos de 60 s y
  `num_predict` siguen siendo provisionales (D-10).
- **Validación léxica.** Los validadores N, S y F no detectan
  contradicciones parafraseadas (S2-NFR-7, S3-NFR-7).
- **Calidad conversacional del sospechoso** (v4, LOG-036): repite la
  coartada sin que se la pidan, puede revelar el secreto sin pregunta
  directa, inventa edades, confunde a veces la hora del robo con la del
  descubrimiento y un evasivo puede ceder bajo presión. v5 y evasive.v3 se
  probaron y descartaron.
- **El sospechoso no ve sus respuestas previas** (S2-D-13): riesgo
  aceptado; la revisión de esta decisión quedó pendiente (LOG-034) y no se
  abordará con el desarrollo congelado.
- **Un solo proceso.** El gate y el lock de pistas son por proceso (D13):
  Uvicorn con un worker, `127.0.0.1` y sin `--reload`.
- **Recuperación manual** si la sesión MCP queda en `unconfirmed` con
  identidad desconocida (plan de S1 §10.1.1).
- **RAM del equipo de referencia** (7,69 GB): las corridas con Ollama se
  hicieron con puertas excepcionales o en otro equipo de 16 GB; la
  evaluación oficial no se ejecutó en el equipo de referencia.
- **RF13 excluido** (decisión del director del 13/12/2026): ver
  [`docs/scope.md`](../scope.md), sección «Exclusiones formales».
