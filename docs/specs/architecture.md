# Arquitectura — Detective AI (Slice 1)

- **Estado:** documentación viva (T17, Issue #24), contrastada con el código de
  `backend/app/`, `backend/gateway/`, `backend/contracts/` y `frontend/src/` a
  fecha 07/12/2026. No cambia requisitos, contratos ni código.
- **Fuentes:** spec `docs/specs/slice-1/spec.md`, plan
  `docs/specs/slice-1/plan.md` (§1, §2, §10, §11, §13.2, §14, §15) y
  `docs/architecture/architecture-original.md` (sin modificar).
- **Documentos relacionados:** [`api.md`](api.md) y
  [`data-model.md`](data-model.md).

## 1. Alcance

Slice 1: generación híbrida de un caso de nivel fácil, expediente público e
inspección de lugares con revelación de evidencias (RF01, RF02, RF03, RF06 y
RF12). Fuera de S1: interrogatorio, pistas, acusación, evaluación e imágenes.

## 2. Diagrama de componentes por capa

```mermaid
flowchart TB
    subgraph UI["Interfaz - React + TypeScript + Vite"]
        SPA["App + router propio<br/>LevelSelector, GeneratingView, CaseFileView,<br/>LocationsPanel, EvidenceList, ErrorView"]
        APIC["api.ts - fetch con AbortController 320 s"]
        SPA --> APIC
    end

    subgraph API["API - FastAPI, Uvicorn 1 worker, 127.0.0.1"]
        ROUTES["api/routes.py<br/>api/dto.py - extra=forbid<br/>api/errors.py - errores fijos"]
    end

    subgraph DOM["Dominio - sin dependencias de IA"]
        GS["GameService + GenerationGate - lock, limite 295 s"]
        GP["GenerationPolicy - plazo, 3 intentos, feedback, fallback"]
        FE["CaseFactsEngine + catalogs/easy_v1"]
        CV["CoherenceValidator - hechos"]
        NV["NarrativeValidator - N-1..N-11"]
        TR["TemplateRenderer - textos base"]
        MG["merge_narrative - E1..E5 = base_text, D19"]
        PORTS["Puertos: AiProvider, NarrativeWriter,<br/>FactsEngine, CaseRepository, Clock"]
    end

    subgraph AGT["Agente del juego"]
        CW["agents/case_writer.py - CaseWriter<br/>NarrativeRequest sin solucion ni evidencias"]
    end

    subgraph AIL["Capa de IA - adaptadores"]
        MCPP["McpAiProvider"]
        GSM["GatewaySessionManager - sesion MCP persistente, D7"]
        FAKE["FakeAiProvider - AI_PROVIDER=fake"]
    end

    subgraph CT["Compartido"]
        CONTRACTS["contracts/narrative.py<br/>NarrativeRequest, NarrativeDraft, PROMPT_VERSION"]
    end

    subgraph GW["Gateway MCP detective-ai-gateway - subproceso, stdio"]
        TOOL["herramienta case_narrate<br/>prompt case_narrate.v3.md"]
        OC["OllamaClient - httpx"]
        TOOL --> OC
    end

    subgraph INFRA["Persistencia"]
        REPO["SqliteCaseRepository"]
        DB[("SQLite<br/>schema.sql, user_version 1")]
        REPO --> DB
    end

    OLLAMA["Ollama - qwen2.5:3b<br/>OLLAMA_NUM_PARALLEL=1"]

    APIC -- "HTTP JSON /api" --> ROUTES
    ROUTES --> GS
    GS --> FE
    GS --> GP
    GP --> CV
    GP --> NV
    GP --> TR
    GP --> MG
    GP -- "NarrativeWriter" --> CW
    CW -- "AiProvider" --> MCPP
    CW -. "modo fake" .-> FAKE
    MCPP --> GSM
    GSM -- "MCP stdio, call_tool case_narrate" --> TOOL
    OC -- "HTTP POST /api/chat" --> OLLAMA
    GS -- "CaseRepository, en hilo" --> REPO
    CW -.-> CONTRACTS
    TOOL -.-> CONTRACTS
```

El backend sirve también la interfaz compilada (`frontend/dist`) en el mismo
origen cuando existe; en desarrollo, Vite hace de proxy de `/api` hacia
`127.0.0.1:8000`.

## 3. Componentes y responsabilidades

| Capa | Componente (archivo) | Responsabilidad |
|---|---|---|
| Interfaz | `frontend/src/App.tsx`, `router.ts`, `components/*`, `api.ts` | Selección de nivel, espera de la generación, expediente, inspección, errores. Rutas `/` y `/games/{id}` sin librería de routing (D12) |
| API | `app/api/routes.py`, `dto.py`, `errors.py` | Validación de entradas, DTO públicos, mapeo de errores (ver `api.md`) |
| Composición | `app/main.py`, `app/config.py` | Raíz de composición, lifespan, configuración por variables de entorno, montaje de la interfaz |
| Dominio | `app/domain/game_service.py` | `GameService` (crear, leer, inspeccionar) y `GenerationGate` (una sola generación; la segunda se rechaza, no se encola) |
| Dominio | `app/domain/generation_policy.py` | Plazo, intentos, feedback, fallback y clasificación de fallos |
| Dominio | `app/domain/facts_engine.py`, `catalogs/easy_v1.py` | `CaseFactsEngine.generate(level, seed)`: todos los hechos canónicos y la solución |
| Dominio | `app/domain/coherence.py` | `CoherenceValidator` sobre hechos y textos base (fallo → R-21) |
| Dominio | `app/domain/narrative_validator.py` | `NarrativeValidator` determinista sobre los textos generados (fallo → R-22). No juzga semántica (NFR-7) |
| Dominio | `app/domain/templates.py` | `TemplateRenderer`: draft con los textos base (oráculo y fallback) |
| Dominio | `app/domain/merge.py` | `merge_narrative`: `ApprovedCase` = hechos (misma identidad) + textos por slot + E1..E5 canónicas |
| Dominio | `app/domain/models.py`, `ports.py` | Modelos inmutables y puertos |
| Agente del juego | `app/agents/case_writer.py` | Generador de casos: construye `NarrativeRequest` (solo datos públicos y textos base) y parsea `NarrativeDraft` |
| IA | `app/ai/mcp_provider.py` | `McpAiProvider`: `AiProvider` sobre la sesión MCP; mapea errores sin texto del proveedor |
| IA | `app/ai/mcp_session.py` | `GatewaySessionManager`: dueño único de la sesión y del subproceso del gateway |
| IA | `app/ai/fake_provider.py` | `FakeAiProvider`: respuestas guionizadas (pruebas y `AI_PROVIDER=fake`) |
| Compartido | `contracts/narrative.py` | Contrato Pydantic de la frontera MCP; no importa `app.*` |
| Frontera MCP | `gateway/server.py`, `gateway/ollama_client.py`, `gateway/prompts/` | Herramienta `case_narrate`: valida el request (≤ 16 KB), renderiza el prompt versionado y llama a Ollama. No valida hechos ni reintenta |
| Persistencia | `app/infra/sqlite_repository.py`, `schema.sql`, `system_clock.py` | Inserción transaccional, lecturas públicas y progreso (ver `data-model.md`) |

**Regla de dependencias** (plan §1, verificada por una prueba de imports):
`domain` no importa `api`, `ai`, `agents`, `infra`, `gateway`, `httpx` ni
`mcp`; `gateway` no importa `app.*` (solo `contracts`); `api` no importa
`infra` (usa `GameService`).

## 4. Flujo extremo a extremo

1. La SPA pide `GET /api/levels` y después `POST /api/games {"level":"easy"}`
   y muestra la vista de espera.
2. `GameService.create_game` toma el `GenerationGate`; si ya está ocupado,
   lanza `GenerationInProgress` (409) sin esperar.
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
  reintenta: se pasa directamente a la conclusión (fallback o 503). El feedback son frases fijas en español con el slot (solo si cumple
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

## 6. Concurrencia y plazos

| Parámetro | Valor | Dónde |
|---|---|---|
| Plazo total `DEADLINE_S` | 300 s | `GenerationPolicy` |
| Intentos `MAX_ATTEMPTS` | 3 | `GenerationPolicy` |
| `RESERVE_S` / `QUIESCE_S` | 5 s / 5 s | `GenerationPolicy`, `mcp_session` |
| `MIN_ATTEMPT_S` | 60 s (no se reintenta con menos) | `GenerationPolicy` |
| Timeout por intento | `restante − RESERVE_S − QUIESCE_S` | `GenerationPolicy` |
| Límite duro | `DEADLINE_S − QUIESCE_S` = 295 s (`asyncio.timeout`) | `GameService` |
| Margen del cliente HTTP en el gateway | `timeout_s − 2 s` | `OllamaClient` |
| Gracia del `call_tool` | `+1 s` sobre el tiempo restante | `McpAiProvider` |
| `STARTUP_S` | 15 s | `GatewaySessionManager` |
| Espera por bloqueo SQLite | 5 s | `SqliteCaseRepository` |

- Un solo proceso Uvicorn: el lock es por proceso (D13).
- Un solo `GatewaySessionManager` y un solo subproceso del gateway; solo el
  titular del lock llama a `case_narrate`.
- Tras un timeout del cliente o una cancelación, la sesión se recicla y se
  espera su confirmación (protegida y acotada a `QUIESCE_S`) **antes** de
  liberar el lock (D16).
- `OLLAMA_NUM_PARALLEL=1` en el servidor de Ollama (D17) es protección
  complementaria: no garantiza la cancelación de una inferencia ni impide
  colas.

## 7. Ciclo de vida de la sesión MCP persistente (D7)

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
   `AiUnavailable` (503).
4. **Reciclado por timeout o cancelación:** `McpAiProvider` llama a
   `recycle()`, que señala a la tarea propietaria, cierra el subproceso y
   espera (protegida) la confirmación de que los PID terminaron.
5. **Caída:** `McpError CONNECTION_CLOSED`, `ClosedResourceError` o
   `BrokenResourceError` → `mark_dead()` y `AiUnavailable`; la siguiente
   generación recrea la sesión.
6. **Estado `unconfirmed`:** si los procesos anteriores no se confirman
   terminados, no se lanza otro gateway; cada generación responde 503 hasta
   confirmarlo. Con identidad desconocida requiere la recuperación manual de
   plan §10.1.1 (detener el backend, comprobar que no queda
   `gateway.server`, reiniciar). Los PID solo se consultan; nunca se usan
   para terminar procesos.
7. **Apagado:** al cerrar, el lifespan llama a `manager.close()` (acotado a
   `STARTUP_S + QUIESCE_S + 2 s + QUIESCE_S` = 27 s) y cancela el task group.

## 8. Protección de la solución y del contexto privado

- La solución se fija antes de la narrativa y es inmutable (modelos
  `frozen`, triggers SQLite).
- El LLM solo recibe datos públicos y textos base; el `NarrativeValidator`
  rechaza textos con información privada (N-7), autoría (N-6) o la hora del
  robo (N-11).
- La API no tiene ningún campo privado y el repositorio no tiene métodos de
  lectura privados en S1 (ver `api.md` §4).
- Logs: solo `game_id`, intentos, códigos, frases fijas de feedback,
  duraciones y estados de sesión; nunca hechos, textos, prompts, semillas ni
  `str(exc)` (D10). El modo registro (`GATEWAY_RECORD_DIR`) es exclusivo de
  evaluaciones autorizadas.

## 9. Evolución respecto a la arquitectura original

La arquitectura original (`docs/architecture/architecture-original.md` y
`.mmd`, 02/12/2026) **no se modifica**. Cambios en S1 (plan §14):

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

Sin cambios: gateway `detective-ai-gateway`, transporte stdio, Ollama local,
SQLite con tablas públicas y privadas separadas, restricción de acceso en el
backend. El diagrama final (entregable de cierre) añadirá `CaseFactsEngine` y
el nombre `case_narrate`.

## 10. Arranque local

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

### Variables de entorno leídas por el código

Backend (`app/config.py`, `Settings.from_env`). Un valor no admitido en
`AI_PROVIDER`, `FAKE_AI_MODE` o `NARRATIVE_FALLBACK` lanza `ValueError` y el
backend no arranca.

| Variable | Valores | Por defecto |
|---|---|---|
| `AI_PROVIDER` | `fake`, `mcp` | `fake` |
| `FAKE_AI_MODE` | `valid`, `unavailable` (solo con `fake`) | `valid` |
| `NARRATIVE_FALLBACK` | `on`, `off` | `off` |
| `DETECTIVE_DB_PATH` | ruta del archivo SQLite (se crea su carpeta) | `backend/var/detective.sqlite3` |
| `FRONTEND_DIST` | carpeta de la interfaz compilada (se monta solo si contiene `index.html`) | `frontend/dist` |
| `OLLAMA_BASE_URL` | URL de Ollama; vacía = por defecto; se pasa al gateway | `http://127.0.0.1:11434` |
| `OLLAMA_MODEL` | modelo; vacío = por defecto; se pasa al gateway | `qwen2.5:3b` |
| `GATEWAY_RECORD_DIR` | carpeta del modo registro; se pasa al gateway solo si está definida | sin definir (no usar fuera de evaluaciones) |

Gateway (`gateway/server.py`): lee `OLLAMA_BASE_URL` (por defecto
`http://127.0.0.1:11434`), `OLLAMA_MODEL` (por defecto `qwen2.5:3b`) y
`GATEWAY_RECORD_DIR` (sin definir). Recibe del backend solo esas variables,
más el entorno básico que añade el SDK MCP (`get_default_environment`).

Entorno de Ollama (no lo lee el código): `OLLAMA_NUM_PARALLEL=1`.

## 11. Estado de validación del Slice 1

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
