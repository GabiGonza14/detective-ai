# Plan técnico — Spec 001 Slice 1: generación híbrida de casos (nivel fácil)

- **Spec:** `docs/specs/slice-1/spec.md` (Aprobada por el director el 03/12/2026;
  puerta SDD sin ambigüedades críticas).
- **Issue:** #12 · **Rama:** `docs/slice-1-spec`
- **Autor:** architect (propuesta) · **Aprobación:** director
- **Fecha:** 03/12/2026
- **Tareas:** [`tasks.md`](tasks.md)

> **Estado:** plan de la spec Aprobada (director, 03/12/2026). Todas las
> decisiones D1–D19 están aprobadas (§15; D18 y D19 el 06/12/2026). Los parámetros experimentales se
> recalibran solo con aprobación del director.
>
> **Revisión 3 (03/12/2026, S1-T01):** incorpora R-21, R-22, BR-13, BR-14,
> AC-33..AC-37 y P-16..P-23 de la spec. D7: sesión MCP persistente (§10.1).
> D14, D16 y D17 aprobadas.
>
> **Revisión 4 (06/12/2026, Issue #24):** D18 (prompt `case_narrate.v2` y
> `feedback`) y **D19** (protección determinista de evidencias, aprobada por
> el director) aprobadas. D19 incorpora AC-38, AC-39 y P-24 de la spec y el
> prompt `case_narrate.v3`: E1–E5 conservan el `base_text` del motor y el LLM
> no las recibe ni las genera. Cambios en §1, §2, §4, §6, §7 (nueva §7.3),
> §10.2, §11, §12, §13, §14, §15, §16 y §17 (nueva §17.1). El historial de v1 y
> v2 se conserva en cada sección.

## 1. Componentes por capa

| Capa | Componente | Responsabilidad | NO hace |
|---|---|---|---|
| Interfaz | `LevelSelector` | Muestra fácil (iniciable), medio y difícil ("Próximamente") | Llamar a generación con niveles no disponibles |
| Interfaz | `GeneratingView` | Estado de carga durante el POST síncrono | Mostrar estado parcial |
| Interfaz | `CaseFileView` | Expediente: título, hora del hallazgo, origen, víctima/propietario, objeto, sospechosos, lugares | Pedir o mostrar datos privados (p. ej. la hora real del robo) |
| Interfaz | `LocationsPanel` / `EvidenceList` | Nombre y descripción pública de cada lugar; inspeccionar; listar evidencias descubiertas | Contar evidencias de lugares sin inspeccionar (P-19) |
| Interfaz | `ErrorView` | Mensajes de spec §9 y opción de reintentar | Mostrar trazas, modelo o reglas |
| API | `api/routes.py`, `api/dto.py`, `api/errors.py` | Validación de entradas, DTO públicos (`extra="forbid"`), mapeo de errores | Serializar modelos de dominio |
| Dominio | `domain/models.py` | Hechos canónicos inmutables y proyecciones públicas | Lógica de IA |
| Dominio | `domain/catalogs/` | Catálogos versionados del nivel fácil | Datos de partidas |
| Dominio | `CaseFactsEngine` | Fija todos los hechos canónicos desde (nivel, semilla) | Llamar a IA, persistir |
| Dominio | `CoherenceValidator` | Comprobaciones de BR-14 sobre hechos canónicos y textos base: b, c, d, e, f, h, i, j, k + deducibilidad estructural (§7.1). Fallo → R-21 | Validar narrativa; reintentar |
| Dominio | `NarrativeValidator` | Comprobaciones de BR-14 sobre la narrativa generada (víctima, objeto, L1–L4, P1–P3; sin E desde D19): a, c, e, g, j + antifuga (§7.2, §7.3). Fallo → R-22 | Juicio semántico (NFR-7); validar textos de evidencia (son canónicos, D19) |
| Dominio | `TemplateRenderer` | Texto base por slot generado: víctima, objeto, L1–L4, P1–P3 (oráculo de pruebas y fallback). Desde D19 no emite E (§7.3) | Presentarse como LLM (BR-10) |
| Dominio | `merge_narrative` (`domain/merge.py`) | Compone `ApprovedCase`: hechos del motor (misma identidad) + textos generados por slot + E1–E5 tomados de `EvidenceFact.base_text` en el orden público (D19, AC-38) | Usar texto de evidencia de un draft |
| Dominio | `GameService` + `GenerationPolicy` | Orquesta, lock de concurrencia, plazo, reintentos, fallback | Conocer HTTP, MCP u Ollama |
| Dominio | Puertos `AiProvider`, `CaseRepository`, `Clock` | Abstracciones que implementan otras capas | — |
| Agente del juego | `agents/case_writer.py` (Case Generator Agent) | Construye `NarrativeRequest` sin solución y, desde D19, sin evidencias; parsea `NarrativeDraft` | Ver culpable, método, motivo, cronología, coartadas, secretos ni (D19) evidencias |
| IA | `ai/fake_provider.py` | Respuestas guionizadas para pruebas y modo `AI_PROVIDER=fake` | Red |
| IA | `ai/mcp_session.py` (`GatewaySessionManager`) | Posee la única sesión MCP stdio (tarea propietaria dedicada, §10.1): arranque en el lifespan, recreación tras fallo, reciclado tras cancelación, cierre controlado | Lógica de dominio; reintentos narrativos |
| IA | `ai/mcp_provider.py` | Implementa `AiProvider` sobre la sesión del gestor; mapea errores | Validar dominio; abrir o cerrar el transporte |
| Frontera MCP | `gateway/server.py` (`detective-ai-gateway`) | Herramienta `case_narrate`: prompt versionado + llamada a Ollama | BD, decisiones, reintentos, validación de hechos |
| Persistencia | `infra/sqlite_repository.py` | Insert transaccional único; lecturas públicas; progreso | Exponer tablas privadas (no hay métodos de lectura privados en S1) |
| Compartido | `contracts/narrative.py` | Modelos Pydantic de la frontera MCP (`NarrativeRequest`, `NarrativeDraft`) | Importar dominio, IA o infraestructura |

Regla de dependencias (verificada con una prueba de imports por AST, sin
dependencias nuevas): `domain` no importa `api`, `ai`, `agents`, `infra`,
`gateway`, `httpx` ni `mcp`; `gateway` no importa `app.*` (solo `contracts`);
`api` no importa `infra` directamente (usa `GameService`).

## 2. Flujo extremo a extremo y concurrencia

1. SPA → `GET /api/levels`.
2. SPA → `POST /api/games {"level":"easy"}`; muestra `GeneratingView` (R-20).
3. `GameService.create_game` (async): si `generation_lock.locked()` → 409
   inmediato (R-16); si no, `async with lock` y `asyncio.timeout(DEADLINE_S −
   QUIESCE_S)` como límite duro (R-15; §2.1 y §11).
4. Semilla privada del motor `secrets.randbits(63)` (o inyectada, R-19) y
   semilla narrativa independiente `secrets.randbits(63)` (§5.1) → `CaseFactsEngine.build`
   → `CoherenceValidator`. Si falla: **se detiene la generación sin llamar al
   LLM ni reintentar** (R-21, AC-35), error controlado y sin partida.
5. `CaseWriter.narrate` → `AiProvider` → sesión MCP persistente → `case_narrate`
   → Ollama.
6. `NarrativeDraft` (Pydantic, R-5) → `NarrativeValidator`; si falla, reintento
   con los **mismos hechos canónicos** según §11 (R-22, AC-36).
7. Fusión: hechos del motor + textos por slot → `ApprovedCase` (AC-3). Desde
   D19, E1–E5 se toman del `base_text` del motor en la fusión, nunca del LLM
   (AC-38).
8. `CaseRepository.save_new_case` en un hilo (`anyio.to_thread.run_sync`), una
   transacción → 201 con `game_id`.
9. SPA navega a `/games/{id}`; `GET` expediente; `POST .../inspection` revela
   evidencias.

**Sin bloquear el event loop** (Aprobada: POST síncrono, sin colas ni jobs):
endpoint `async def`; la llamada MCP es asíncrona nativa (el SDK usa anyio);
el gateway usa `httpx.AsyncClient`; SQLite (`sqlite3`, síncrono) se ejecuta con
`anyio.to_thread.run_sync`; motor y validadores son CPU-ligeros (milisegundos)
y se ejecutan en línea. Mientras se genera, `GET` del expediente de otras
partidas sigue respondiendo. Uvicorn con **un solo worker** y bind
`127.0.0.1` (D13, aprobada; BR-12: local, sin autenticación); el lock es por
proceso.

### 2.1 Concurrencia: una sola generación en Ollama

Objetivo: dos solicitudes simultáneas nunca inician dos generaciones en
Ollama (R-16, AC-28), tampoco cuando una generación anterior se canceló por
plazo.

1. **Un proceso:** Uvicorn con 1 worker y sin `--reload` en evals y uso local
   (D13). Con varios workers el lock de proceso no sería válido; la
   configuración de arranque documentada (T17) lo fija.
2. **Lock de proceso + 409:** `GenerationGate` (dominio) con `asyncio.Lock`;
   comprobación `locked()` y adquisición sin `await` intermedio (atómico en un
   único event loop). Segunda petición → 409 `GENERATION_IN_PROGRESS`, sin
   esperar ni encolar.
3. **Sesión MCP única:** un solo `GatewaySessionManager` por proceso, con un
   solo subproceso del gateway (§10.1). Solo el titular del lock llama a
   `case_narrate`.
4. **Plazo por intento en el gateway:** el gateway aplica a la petición HTTP a
   Ollama un timeout `attempt_timeout − 2 s`; al vencer, `httpx` cierra la
   conexión y devuelve `TIMEOUT`. En el caso normal la cancelación ocurre
   dentro del gateway y la sesión sigue siendo reutilizable.
5. **Cancelación sin respuesta del gateway:** el SDK 1.28.0 **no envía**
   `notifications/cancelled` al servidor cuando se cancela o vence
   `call_tool` (`mcp/shared/session.py`, `BaseSession.send_request`: solo
   limpia el stream de respuesta en `finally`; en `mcp/client/` no hay ningún
   envío de `CancelledNotification`). Por tanto, si vence el timeout del
   cliente o el plazo total, el gestor **recicla la sesión**: cierra stdin,
   espera y, si no sale, termina el árbol de procesos con el Job Object
   (`mcp/client/stdio/__init__.py`, `stdio_client`, bloque `finally`;
   `PROCESS_TERMINATION_TIMEOUT = 2.0`). Esto cierra la conexión TCP con
   Ollama.
6. **El lock no se libera hasta el reciclado:** `McpAiProvider` espera la
   confirmación del gestor ("subproceso terminado") en un ámbito protegido
   (`CancelScope(shield=True)`) acotado a `QUIESCE_S` (D16, aprobada: 5 s; 2 s
   del SDK más la terminación del Job Object). Solo después `GameService` libera el
   lock. El límite duro es `DEADLINE_S − QUIESCE_S` (295 s), de modo que la
   respuesta de error llega dentro de 300 s.
7. **Invariante de respaldo** (corregido el 06/12/2026, ver §10.1.1): si el
   fin de los procesos del gateway no se confirma dentro de `QUIESCE_S`, la
   sesión queda en estado `unconfirmed` (distinto de `dead`) y **no se arranca
   otro gateway** hasta confirmar que el anterior terminó. Mientras tanto, cada
   generación recibe 503 `AI_UNAVAILABLE`. Ninguna llamada nueva llega a Ollama
   mientras exista el subproceso anterior.
8. **Recuperación que excede el plazo (D16, P-22):** el error controlado se
   devuelve siempre dentro de 300 s. Mientras la recuperación no concluya de
   forma segura, la generación queda **temporalmente no disponible** (503
   `AI_UNAVAILABLE` con el mensaje de spec §9) y `GenerationGate` no admite
   nuevas generaciones hasta resolver el estado. `STARTUP_S=15` acota la
   creación de una sesión nueva.
9. **Riesgo residual (a medir en T15):** **no se asume** que terminar el
   gateway termine la inferencia en Ollama. Si no la detiene, la nueva
   petición usa el mismo modelo ya cargado y, con `OLLAMA_NUM_PARALLEL=1`
   (D17, aprobada; requisito de configuración del entorno local, documentado
   en T17 y no modificado en S1-T01), Ollama la atiende cuando termine la
   anterior. D17 es una protección complementaria: no garantiza la
   cancelación ni impide peticiones en cola. T14 y T15 validan cancelación,
   recuperación y solicitudes simultáneas, midiendo CPU y `/api/ps` tras un
   corte forzado. Si se confirma el problema, cualquier margen adicional se
   presentará al director.

## 3. Motor determinista (`CaseFactsEngine`)

- **Entradas:** `level=EASY`, `seed: int`, `catalog` (versión fija
  `easy-v2`). Usa `random.Random(seed)` local; sin estado global ni reloj.
- **Versiones y reproducibilidad (AC-30, R-19):** un caso se reproduce a
  partir de la terna semilla + `CATALOG_VERSION` + `ENGINE_VERSION`, que
  se guardan con cada partida (`games.catalog_version` y
  `games.engine_version`). La misma semilla con otra versión puede dar
  otros textos.
  - Versión actual: `easy-v2` / `facts-engine-2` (05/12/2026, Issue #20).
    Los cambios son solo textuales y gramaticales: concordancia de género,
    artículos y contracciones de lugares, y redacción de coartadas y
    evidencias. Los hechos son idénticos a los de `easy-v1` /
    `facts-engine-1` para las mismas semillas (comparación campo a campo de
    1.000 semillas).
  - Las partidas persistidas no se migran: conservan la versión con la que
    se crearon.
  - Reproducir un caso de una versión antigua exige ejecutar el código de
    esa versión (el commit correspondiente). Conocer los identificadores de
    versión no basta: el repositorio solo contiene el catálogo y el motor
    vigentes.
- **Catálogos** (`domain/catalogs/easy_v1.py`, datos Python inmutables):
  escenarios (cada uno con ≥ 6 lugares candidatos, objetos, roles y relación de
  la víctima), pool cerrado de nombres de persona, métodos (lugar compatible,
  plantilla de rastro, atributo que lo vincula: rol u objeto personal,
  palabras clave), motivos (concretos: beneficiario y razón; palabras clave),
  plantillas de evidencia (presencia, rastro del método, motivo, descarte),
  plantillas de coartada y secretos.
- **Algoritmo:**
  1. Escenario → objeto robado → víctima/propietario (nombre del pool, relación).
     **Título** público determinista: `"Robo " + de(stolen_item.name)` (R-3:
     no lo decide el LLM), donde `de()` antepone "de" y lo contrae a "del"
     solo ante el artículo inicial "el" del nombre ("Robo del manuscrito…",
     "Robo de la pintura…"; decisión del director, 05/12/2026). La misma
     regla se aplica a la descripción base de la víctima.
  2. 3 sospechosos: nombres distintos entre sí y de la víctima; roles distintos.
  3. Culpable uniforme entre los 3; método compatible; motivo.
  4. Lugares (BR-13, D6 aprobada): exactamente 4 — escena + lugar del motivo +
     1 lugar por inocente. Cada uno con una **descripción pública base** del
     catálogo que no menciona evidencias, su número, horas ni personas (BR-4,
     AC-34).
  5. **Hora real del robo** `t` (privada) en rejilla de 15 min entre 19:00 y
     22:00; cronología: `ARRIVE` del culpable a la escena en `t−[10..20]`,
     `THEFT` en `t`, `LEAVE` en `t+[5..10]`, `STAY` de cada inocente en su lugar
     `[t−45, t+45]`, `DISCOVERY` por la víctima en `t+[45..120]` (mismo día,
     ≤ 23:59). La **hora del hallazgo** pública es el minuto de `DISCOVERY` y se
     guarda como campo público propio (`discovery_minute`); `t` solo existe en
     la cronología privada. Ventana del crimen `W = [ARRIVE, LEAVE]`.
  6. Coartadas: inocentes declaran la verdad. El culpable declara estar en el
     lugar del motivo en `[t−30, t+30]` (versión falsa, BR-8).
  7. Evidencias (BR-6, BR-13, P-3) — distribución fija 2/1/1/1:
     - escena (2): **presencia** del culpable en un minuto de `W` que cae dentro
       de su coartada declarada (contradice la coartada, R-6k) y **rastro del
       método**, vinculado a un atributo público (rol) **exclusivo** del
       culpable entre los 3, sin nombrar al autor;
     - lugar del motivo (1): **documento del motivo** vinculado al culpable;
     - lugar de cada inocente (1): **exculpatoria** con intervalo que cubre
       `W` entero en ese lugar.

     Ningún texto base atribuye la autoría (j).
  8. Contexto autorizado estructurado por sospechoso (≥ 4 hechos; para S2),
     `cooperative=True` para todos.
- **Garantías:** determinismo (misma semilla + misma versión de catálogo =
  mismo caso); un único `THEFT`; sin solapes de un actor en dos lugares;
  4 lugares y 5 evidencias con distribución 2/1/1/1 y 3 incriminatorias / 1
  exculpatoria por inocente; coartada del culpable contradicha; deducibilidad
  estructural (§3.1). Se comprueban con `CoherenceValidator` sobre 1.000
  semillas (NFR-6).
- El orden público de lugares y sospechosos es alfabético.

### 3.1 Deducir sin declarar: cómo se garantiza

- **Estructural (motor + `CoherenceValidator`, regla V-ded):** a) cada
  inocente tiene una exculpatoria cuyo intervalo cubre `W` en un lugar
  distinto de la escena; b) las 3 incriminatorias convergen en el culpable:
  presencia con minuto en `W`, rastro con atributo exclusivo del culpable
  (ningún inocente comparte el rol) y motivo vinculado a él; c) ninguna
  incriminatoria es compatible con un inocente; d) ninguna evidencia, por sí
  sola, contiene una declaración de autoría (V-j/N-6, léxica). Con a–c, solo
  un sospechoso queda sin descartar y vinculado a presencia, método y motivo.
- **Textual (humana):** que la narrativa conserve esa deducibilidad sin
  declararla no es verificable por código; se mide con la rúbrica C2 (§13) y
  C1 (fidelidad). No se afirma lo contrario (NFR-7).

## 4. Modelo de hechos canónicos (inmutable en profundidad)

Base común: `model_config = ConfigDict(frozen=True, extra="forbid")`; solo
campos `str`, `int`, `bool`, `StrEnum`, modelos congelados y `tuple[...]`;
**prohibidos `dict`, `list` y `set`** en el modelo (prueba de introspección de
anotaciones). Las tuplas de modelos congelados no admiten mutación; el bypass
con `object.__setattr__` queda fuera del modelo de amenazas (documentado).

```python
class Level(StrEnum): EASY = "easy"
class EventKind(StrEnum): ARRIVE="arrive"; LEAVE="leave"; STAY="stay"; THEFT="theft"; DISCOVERY="discovery"
class Stance(StrEnum): INCRIMINATING="incriminating"; EXCULPATORY="exculpatory"
class EvidenceKind(StrEnum): PRESENCE="presence"; METHOD_TRACE="method_trace"; MOTIVE="motive"; ALIBI_PROOF="alibi_proof"

class Interval(Frozen): start: int; end: int                       # minutos 0..1439, start < end
class Location(Frozen): key: str; name: str; base_description: str  # descripción pública base, sin evidencias ni su número
class Victim(Frozen): name: str; relation: str; base_description: str          # público
class StolenItem(Frozen): name: str; base_description: str                     # público
class AlibiClaim(Frozen): location_key: str; interval: Interval; base_text: str
class SuspectPublic(Frozen): key: str; name: str; role: str; base_description: str
class SuspectPrivate(Frozen): cooperative: bool; declared_alibi: AlibiClaim
    whereabouts: tuple[tuple[str, Interval], ...]; secret: str; authorized_facts: tuple[str, ...]
class Suspect(Frozen): public: SuspectPublic; private: SuspectPrivate
class EvidenceFact(Frozen): key: str; kind: EvidenceKind; template_id: str; location_key: str
    subject_key: str; stance: Stance; directness: Literal["direct"]
    minute: int | None; interval: Interval | None
    mentions: tuple[str, ...]; base_text: str                       # mentions: nombres permitidos en el texto
class TimelineEvent(Frozen): seq: int; minute: int; kind: EventKind; actor_key: str | None; location_key: str
class Timeline(Frozen): events: tuple[TimelineEvent, ...]
class Solution(Frozen): culprit_key: str; method_id: str; method_text: str
    motive_id: str; motive_text: str; timeline: Timeline
class CanonicalCase(Frozen): engine_version: str; catalog_version: str; level: Level
    setting_id: str; title: str; discovery_minute: int            # públicos, fijados por el motor (R-3, R-8)
    victim: Victim; stolen_item: StolenItem; scene_key: str; motive_location_key: str
    locations: tuple[Location, Location, Location, Location]; suspects: tuple[Suspect, Suspect, Suspect]
    evidence: tuple[EvidenceFact, ...]; solution: Solution         # hora real del robo: solo en solution.timeline (THEFT)
class NarrativeTexts(Frozen): victim: str; item: str              # sin título: lo fija el motor
    locations: tuple[tuple[str, str], ...]; suspects: tuple[tuple[str, str], ...]; evidence: tuple[tuple[str, str], ...]
class ApprovedCase(Frozen): facts: CanonicalCase; texts: NarrativeTexts; origin: Literal["llm", "template"]
```

- **Claves internas** (`key`) son solo de dominio; nunca aparecen en texto
  público ni en la API (que usa UUID asignados al persistir).
- **Unicidad y orden** (validadores de modelo): claves únicas por colección;
  integridad referencial de todos los `*_key`; `Timeline` ordenada
  estrictamente por `(minute, seq)`; `(template_id, subject_key)` único;
  `base_text` normalizado único.
- **Título** (público): determinista, `"Robo " + de(stolen_item.name)`, con
  la contracción "de el" → "del" de §3; no lo redacta el LLM.
- **Hora del hallazgo** (`discovery_minute`, pública) frente a **hora real del
  robo** (minuto del evento `THEFT`, privada): el validador de modelo exige
  `discovery_minute == minuto de DISCOVERY` y `discovery_minute > THEFT`. No
  existe ningún campo público ni columna pública con la hora del robo.
- **Separación hechos / narrativa:** `CanonicalCase` (motor) y `NarrativeTexts`
  (LLM o plantillas) son tipos distintos; `ApprovedCase` los compone sin
  copiar texto a los hechos. La fusión no puede alterar un hecho (AC-3): los
  hechos del `ApprovedCase` son el mismo objeto que devolvió el motor.
- **Evidencias en `NarrativeTexts` (D19):** el modelo no cambia (conserva el
  campo `evidence`, de modo que el repositorio y el esquema SQLite siguen
  igual). Desde D19 ese campo lo rellena **solo** `merge_narrative`, con
  `(fact.key, fact.base_text)` para cada `fact` de `case.evidence`, en el orden
  público (E1..E5). Ni el draft del LLM ni el del `TemplateRenderer` aportan
  textos de evidencia. `slot_keys` deja de incluir slots E: un slot E en un
  draft no tiene correspondencia y la fusión lo rechaza (defensa en
  profundidad; antes ya lo rechaza N-1).

## 5. Variedad con coherencia

- La variedad de hechos sale solo de la combinatoria de catálogos y de la
  semilla; la del texto, del LLM. Ningún hecho depende del LLM.
- Catálogo `easy-v1` propuesto: 4 escenarios, 3 objetos por escenario, ≥ 4
  métodos y ≥ 6 motivos, pool de ≥ 24 nombres, ≥ 8 roles por escenario y 13
  horas posibles. El **espacio combinatorio es una estimación**: T2 lo
  calcula con un script de prueba y lo informa; **no se afirma un número de
  casos válidos sin medirlo**. La variedad efectiva se mide (informativo) como
  combinaciones distintas de (escenario, objeto, método, motivo, rol del
  culpable) en las 1.000 semillas.
- Sesgos evitados: culpable uniforme; sospechosos y lugares en orden
  alfabético público; UUID aleatorios; la semilla vive solo en la tabla privada
  (con código + semilla se reconstruye la solución).

### 5.1 Semillas y PRNG (decisión del director, 05/12/2026)

- **PRNG del motor (SonarCloud `python:S2245`):** se mantiene
  provisionalmente `random.Random(seed)`.
  - Se usa exclusivamente para la generación reproducible de contenido
    ficticio (hechos del caso).
  - No se usa para autenticación, tokens ni identificadores que requieran
    seguridad criptográfica. Los UUID se generan aparte.
  - Las incidencias S2245 siguen abiertas en SonarCloud. No se marcan como
    Safe, Accepted ni False Positive sin la decisión del director.
- **Semilla privada del motor:** se genera en T9 con `secrets.randbits(63)`,
  salvo la inyección en pruebas (R-19). Permanece privada: vive solo en
  `case_solution.seed`.
- **Semilla narrativa:** es independiente de la del motor y se genera en T9
  con otra llamada a `secrets.randbits(63)`. No se deriva de la semilla del
  motor. Es la única semilla que llega a `case_narrate` y a las `options` de
  Ollama; en los reintentos se usa `narrative_seed + attempt` (§11).
- **Aislamiento:**
  - La semilla privada del motor nunca se envía a MCP ni a Ollama, ni
    aparece en `NarrativeRequest`, en los mensajes del gateway ni en el modo
    registro.
  - Ninguna semilla, ni la del motor ni la narrativa, se expone en la API
    pública (respuestas y cuerpos de error) ni en los logs normales (D10).
  - T9–T12 lo comprueban explícitamente con pruebas (`tasks.md`).
- **Riesgo residual (aceptado provisionalmente):**
  - No está demostrado que mantener secreta la semilla garantice por sí solo
    la impredecibilidad del caso.
  - Existe un riesgo residual de predicción de los hechos, por ejemplo por
    inferencia del estado del PRNG o por una fuga de la semilla.
  - El modelo de amenazas actual corresponde a una aplicación local de un
    solo jugador. Se revisará si cambia el despliegue.

## 6. Contrato `case_narrate`

### 6.1 Contrato vigente: `case_narrate.v3` (D19, 06/12/2026)

**Entrada (sin solución ni evidencias):** no incluye culpable, método, motivo,
cronología, coartadas, secretos, `stance`, `subject_key` ni, desde D19,
evidencias (ni sus textos base, lugares, `times` ni `mentions`). `NarrativeRequest`
pierde el campo `evidence` y `NarrativeLimits` pierde `evidence`; el modelo
`NarrativeEvidence` se elimina. Los slots `P1..P3` siguen el orden alfabético y
`L1..L4` el orden público.

```json
{"prompt_version":"case_narrate.v3","language":"es",
 "setting":"Museo municipal","title":"Robo del broche de esmeraldas",
 "item":{"name":"broche de esmeraldas","base":"…"},
 "victim":{"name":"Elena Robles","relation":"coleccionista","base":"…",
           "times":["22:35"]},
 "locations":[{"slot":"L1","name":"Sala de joyería","base":"…","times":[]}],
 "suspects":[{"slot":"P1","name":"Lucía Ferrer","role":"conservadora","base":"…"}],
 "limits":{"victim":400,"item":250,"location":250,"suspect":300},
 "feedback":["P2: longitud excesiva (312 caracteres; máximo 300). Reformula el texto de manera más breve, con un objetivo aproximado de 240 caracteres, conservando los hechos originales.",
             "Los demás slots también deben cumplir su límite de caracteres y las reglas."]}
```

**Salida (solo textos de los slots generados; ningún hecho ni evidencia):**

```json
{"victim":"…","item":"…",
 "locations":[{"slot":"L1","text":"…"}],
 "suspects":[{"slot":"P1","text":"…"}]}
```

- `NarrativeDraft` pierde `evidence`; como es también el `format` enviado a
  Ollama (`NarrativeDraft.model_json_schema()`), el esquema de salida tampoco
  lo contiene. Una clave `evidence` en la respuesta es un error de esquema
  (`extra="forbid"`, R-5); un slot `E<n>` dentro de `locations` o `suspects` es
  un slot **desconocido** (N-1 `unknown`).
- **Feedback (D18 tras D19):** el patrón de slot seguro pasa de
  `^[LPE][1-9][0-9]?$` a `^[LP][1-9][0-9]?$` (más `victim` e `item`). Un slot
  `E<n>` devuelto por el modelo recibe el texto fijo sin eco. Las demás
  frases, el orden, la deduplicación y el máximo de 12 entradas no cambian.
- **Feedback de N-5 (decisión del director, 07/12/2026):** N-5 usa dos
  frases fijas, una para víctima, objeto y `P<n>` y otra para `L<n>`. Las
  dos conservan el código, explican la regla contextual y no repiten
  ningún dato del borrador ni del caso. Los slots no seguros mantienen el
  texto fijo. Motivo: en el `cut` real, el modelo solo recibía «slot:
  N-5». El validador no cambia.
- Con v3 la hora real del robo **no se envía al LLM** en ningún campo: antes
  solo podía llegar dentro de `times`/`base` de una evidencia.
- La reducción del request no se presenta como garantía de fidelidad
  semántica de los textos generados (NFR-7, §7.2).
- `EVIDENCE_PREFIX` deja de formar parte de `contracts/` (no hay slots E en la
  frontera). Las pruebas y el arnés que etiquetan E1..E5 usan el literal.

### 6.2 Historial: contrato `case_narrate.v1`/`v2` (sustituido por v3 en D19)

**Entrada (sin solución):** no incluye culpable, método, motivo, cronología,
coartadas, secretos, `stance` ni `subject_key`. Los slots `P1..P3` siguen el
orden alfabético; `L1..L4` y `E1..E5`, el orden público.

```json
{"prompt_version":"case_narrate.v2","language":"es",
 "setting":"Museo municipal","title":"Robo del broche de esmeraldas",
 "item":{"name":"broche de esmeraldas","base":"…"},
 "victim":{"name":"Elena Robles","relation":"coleccionista","base":"…",
           "times":["22:35"]},
 "locations":[{"slot":"L1","name":"Sala de joyería","base":"…","times":[]}],
 "suspects":[{"slot":"P1","name":"Lucía Ferrer","role":"conservadora","base":"…"}],
 "evidence":[{"slot":"E1","location":"Sala de joyería","times":["21:40"],
              "mentions":["Lucía Ferrer"],"base":"<base_text>"}],
 "limits":{"victim":400,"item":250,"location":250,"suspect":300,"evidence":250},
 "feedback":["E5: longitud excesiva (255 caracteres; máximo 250). Reformula el texto de manera más breve, con un objetivo aproximado de 200 caracteres, conservando los hechos originales.",
             "Los demás slots también deben cumplir su límite de caracteres y las reglas."]}
```

**Salida (solo textos por slot; ningún hecho):**

```json
{"victim":"…","item":"…",
 "locations":[{"slot":"L1","text":"…"}],
 "suspects":[{"slot":"P1","text":"…"}],
 "evidence":[{"slot":"E1","text":"…"}]}
```

`feedback` solo existe en reintentos (decisión del director, 06/12/2026; D18):
frases fijas en español, deterministas, sin hechos privados ni la respuesta
anterior, en el orden de las violaciones y sin duplicados; como máximo 12
entradas, incluido el recordatorio final «Los demás slots también deben
cumplir su límite de caracteres y las reglas.».

- N-1 tiene variantes con frase fija: `too_long` (slot, longitud, máximo y
  objetivo orientativo, como en el ejemplo), `empty`, `missing`, `duplicate`
  y `unknown`. Un slot desconocido solo se repite si cumple
  `^[LPE][1-9][0-9]?$`; si no, se usa un texto fijo sin eco.
- N-2..N-11 siguen como «slot: código».
- Un JSON o esquema inválido genera «salida: JSON inválido o fuera del
  esquema (N-1)…».
- `NarrativeViolation` añade `detail`, `length` y `limit` (solo N-1).

El conjunto de slots de la salida debe ser exactamente el de la entrada.

- `title` y `victim.times` (hora del hallazgo) son de solo lectura: la salida
  no tiene campo de título y la hora del hallazgo solo puede aparecer en el
  texto de la víctima. La hora real del robo nunca se envía como campo; solo
  puede figurar dentro de `times` de una evidencia si el motor la fijó allí.
- Los slots de lugar llevan `times: []` y ninguna referencia a evidencias:
  la descripción pública del lugar no puede mencionarlas (AC-34, N-10).
  (Vigente también en v3.)

## 7. Validadores

Clasificación según **BR-14** (spec): las letras se refieren a R-6.

| Letra R-6 | Hechos canónicos y textos base (`CoherenceValidator`) | Narrativa (`NarrativeValidator`) |
|---|---|---|
| a esquema | — (los hechos se construyen como modelos Pydantic; un error de construcción es un defecto del motor y también detiene la generación) | N-1 |
| b cronología | V-b | — |
| c duplicados | V-c (evidencias duplicadas; desde D19 es la única comprobación de duplicados de evidencias) | — (N-8 sin objeto desde D19: comparaba solo evidencias) |
| d motivo/método | V-d | — |
| e IDs internos | V-e (textos base) | N-2 |
| f nivel fácil | V-f | — |
| g conserva hechos | — (E1–E5: igualdad exacta con el `base_text` en la fusión, AC-38) | N-3, N-4, N-5, N-7 (contexto autorizado de cada slot generado, AC-39), N-10, N-11 |
| h 5 evidencias | V-h | — |
| i distribución | V-i (BR-13) | — |
| j sin declaración | V-j (textos base, incluidos E1–E5) | N-6 (todos los slots generados) |
| k coartada contradicha | V-k | — |

**Consecuencia:** un fallo de `CoherenceValidator` detiene la generación sin
reintento narrativo (R-21, AC-35); un fallo de `NarrativeValidator` se
reintenta con los mismos hechos (R-22, AC-36). Ver §11.

### 7.1 `CoherenceValidator` (hechos canónicos y textos base; fallo → R-21, sin reintento)

| Regla | Comprobación | AC |
|---|---|---|
| V-b | Cronología: un `THEFT`, un `DISCOVERY` posterior, orden estricto, sin eventos duplicados `(minute, kind, actor)`, ningún actor en dos lugares a la vez, culpable en la escena en `THEFT`; `discovery_minute` = minuto de `DISCOVERY` | AC-5, AC-33 |
| V-c | Sin evidencias duplicadas: `(template_id, subject_key)` y `base_text` normalizado únicos | AC-6 |
| V-d | Método y motivo: `id` del catálogo, texto ≥ 20 caracteres, no en la lista de relleno ("no especificado", "desconocido", "robo", "vandalismo", …) | AC-7 |
| V-e | Sin IDs internos en textos públicos base, título incluido (regex §7.2 N-2) | AC-8 |
| V-f | Fácil: 3 sospechosos, 1 culpable, todos `cooperative`, todas `direct` | AC-2, AC-9 |
| V-h | 5 evidencias: 3 `incriminating` del culpable (presencia, método, motivo) y 1 `exculpatory` por inocente | AC-18 |
| V-i | BR-13: exactamente 4 lugares; cada evidencia en exactamente un lugar existente; escena con 2 (presencia + rastro), lugar del motivo con 1 (motivo), lugar de cada inocente con 1 (su exculpatoria); cualquier otra distribución falla | AC-18, AC-37 |
| V-j | Textos base sin declaración de autoría (léxico N-6) | AC-32 |
| V-k | Existe evidencia del culpable fuera de su lugar declarado con minuto dentro de su intervalo declarado | AC-19 |
| V-ded | Deducibilidad estructural (§3.1 a–c): exculpatorias que cubren `W`; atributo del rastro exclusivo del culpable; ninguna incriminatoria compatible con un inocente | AC-18 (BR-6) |
| V-loc | Descripciones base de lugar sin términos de evidencia, números de evidencias, horas ni nombres de personas | AC-34 |

### 7.2 `NarrativeValidator` (narrativa; fallo → R-22, reintentable)

Texto normalizado (minúsculas, sin tildes) por slot. **Slots generados
(desde D19):** `victim`, `item`, `L1..L4`, `P1..P3`. La tabla describe las
reglas vigentes; los cambios respecto de v1/v2 y su motivo están en §7.3.

| Regla | Comprobación | AC |
|---|---|---|
| N-1 | Slots generados exactos (ni faltan ni sobran; un `E<n>` es desconocido), no vacíos, longitud ≤ límite | AC-4 |
| N-2 | Sin IDs internos: `\b[pPsSeElL]-?\d{1,2}\b`, UUID, `culprit`, `points_to`, `slot`, `key`, `seed` | AC-8 |
| N-3 | Nombres: solo los de `mentions` del slot (sospechoso: el propio; víctima: la víctima); cualquier otro nombre del pool de catálogo o el patrón `(señor\|señora\|sr\.\|sra\.\|don\|doña) X` no permitido → falla | AC-10 |
| N-4 | Horas: toda `HH:MM` o "las N" debe estar en `times` del slot (víctima: solo la hora del hallazgo; objeto, lugares y sospechosos: ninguna) | AC-10 |
| N-5 | Lugares según el contexto autorizado de cada slot: nombres de lugares del catálogo ajenos al caso → falla en cualquier slot generado; nombres de lugares del caso → solo se permite el propio en su `L<n>`; en víctima, objeto y sospechosos ninguno (restricción contextual, decisión del director, 07/12/2026, tras el smoke 3) | AC-10, AC-39 |
| N-6 | Sin declaración de autoría, en **todos** los slots generados (BR-14 j): "culpable", "ladr(ón\|ona)", "autor(a) del robo", "responsable del robo", "confes", "fue quien", verbos `robar/sustraer/llevarse` en ventana de 6 palabras de un nombre | AC-32, AC-39 |
| N-7 | Antifuga según el contexto autorizado de cada slot generado: ningún slot generado contiene palabras clave del método ni del motivo (ninguno es su «slot propio»), ni textos de coartada o secretos. Junto con N-3 (cada sospechoso solo su nombre) y N-4 (sin horas en P), impide atribuir léxicamente a un sospechoso rasgos de evidencias ajenas | AC-14, AC-39 |
| N-8 | Sin objeto desde D19 (decisión del director, 06/12/2026): comparaba solo evidencias (Jaccard ≥ 0,8) y las evidencias ya no se generan. Los duplicados de evidencias los cubre V-c sobre los textos base, idénticos a los publicados. El código `N-8` se conserva reservado (contrato de `feedback`, D18) y no se emite | AC-6 (vía V-c) |
| N-9 | Español: proporción de stopwords ≥ 0,05; sin marcadores de plantilla (`{`, `<`, `TODO`) | — |
| N-10 | Descripción de lugar: sin horas, sin nombres de personas, sin palabras clave de las evidencias del caso ni términos de recuento ("pista(s)", "evidencia(s)", "indicio(s)" junto a un número o cuantificador) | AC-34 |
| N-11 | Texto de la víctima: la única hora permitida es la del hallazgo; ningún slot generado contiene la hora real del robo (sin excepciones desde D19) | AC-33 |

**Límites (NFR-7, P-8):** comprobación estructural y léxica; **no garantiza
coherencia semántica**: no detecta paráfrasis ("la noche anterior", "nueve y
media") ni contradicciones de sentido. El prompt exige horas en dígitos. La
calidad semántica se mide con la rúbrica humana (§13, C1 y C2). Ningún
documento, prueba ni informe del slice afirmará ausencia de contradicciones
semánticas.

**Límite de N-3 (decisión del director, 05/12/2026):** detecta nombres
completos y nombres de pila del pool del catálogo, y los tratamientos
(`señor`, `doña`, …) seguidos de un nombre. No detecta apellidos aislados,
para evitar falsos positivos con palabras comunes ("barrera", "pardo"). Por
tanto **no garantiza** detectar todas las referencias a personas no
autorizadas.

### 7.3 Cambios de D19 en el `NarrativeValidator` (06/12/2026)

Motivo: en el smoke 2 con v2, el LLM alteró evidencias sin que el validador
estructural lo detectara (spec, trazabilidad de P-24). Desde D19 las
evidencias no se generan; sus comprobaciones pasan a los textos base (V-c,
V-j) y a la igualdad exacta en la fusión (AC-38).

| Regla | Hasta D19 (v1/v2) | Desde D19 (v3) | Efecto sobre la protección |
|---|---|---|---|
| N-1 | Slots victim, item, L, P **y E**; límite `evidence=250` | Sin slots E ni límite `evidence`; un `E<n>` en `locations`/`suspects` es `unknown`; una clave `evidence` es error de esquema | Igual en los slots generados |
| N-2 | Todos los slots | Igual (slots generados); el patrón sigue incluyendo `e`/`E` | Sin cambio |
| N-3 | E: solo nombres de `mentions` | Se retira la rama E; victim/item/L/P sin cambios | Sin cambio en slots generados |
| N-4 | E: horas de `times` y obligación de conservarlas | Se retira la rama E (la obligación de conservar horas desaparece porque el texto es el canónico) | Sin cambio en slots generados |
| N-5 | E: mencionar su lugar o no mencionar otro | Se retira la rama E; se mantiene «lugar del catálogo ajeno» en todos los slots generados. Desde el 07/12/2026 también rechaza lugares del caso no autorizados para el slot (solo `L<n>` admite su propio nombre) | Más estricta: impide situar el objeto, la víctima o un sospechoso en un lugar del caso (defecto del smoke 3) |
| N-6 | Todos los slots | Todos los slots generados (BR-14 j); E1–E5 cubiertas por V-j sobre textos base | Sin cambio |
| N-7 | Palabras clave de método/motivo permitidas solo en su evidencia (`method_trace`/`motive`) | Ningún slot generado es «propio» de método ni de motivo: prohibidas en todos; coartadas y secretos prohibidos en todos | Igual o más estricta; nunca más débil (AC-39) |
| N-8 | Jaccard ≥ 0,8 solo entre evidencias | Sin objeto: no se emite; los duplicados de evidencias los cubre V-c sobre textos base (decisión del director, 06/12/2026; no se añade comparación nueva entre descripciones) | Duplicados de evidencias: igual (V-c, sobre texto idéntico al publicado) |
| N-9 | Todos los slots | Slots generados | Sin cambio |
| N-10 | Lugares | Igual | Sin cambio |
| N-11 | Excepción: una evidencia con la hora del robo en `times` | Sin excepción: ningún slot generado puede contenerla | Igual o más estricta |

- **Implementación prevista:** `_Spec` pierde `place` y `evidence_kind`; se
  elimina el tipo de slot `evidence` y su construcción; `_leaks_private`
  aplica método y motivo a todos los slots; `_similar_evidence_slots` se
  elimina sin sustituto. Los códigos `N-1..N-11` y sus mensajes se conservan
  (los códigos son contrato del `feedback`, D18); `N-8` queda reservado y no
  se emite.
- **N-8 sin objeto (decisión del director, 06/12/2026):** se descartó
  ampliarla a víctima, objeto, lugares y sospechosos, porque sería una
  comprobación nueva no incluida en la propuesta aprobada.
- **Lo que D19 no cubre:** quitar las evidencias del prompt no garantiza por
  sí solo la fidelidad semántica de víctima, objeto, lugares y sospechosos
  (NFR-7); un rasgo inventado sin léxico prohibido no se detecta. Se mide con
  C1 y C4 (§13). N-5 contextual detecta el nombre exacto de un lugar del
  caso, pero no las menciones parciales o genéricas («la sala», «el
  pasillo»). Los lugares de una sola palabra común (p. ej. «Recepción»)
  pueden aumentar los reintentos; se medirán por slot en T16.

## 8. Persistencia SQLite

| Tabla | Columnas clave | Clase | Trigger |
|---|---|---|---|
| `games` | `id` (UUID), `level`, `origin` (`llm`/`template`), `created_at`, `engine_version`, `catalog_version`, `model_id`, `attempts` | Pública (versiones y `model_id` no se exponen) | `BEFORE UPDATE OF level, origin, created_at, engine_version, catalog_version, model_id, attempts` → `ABORT` |
| `case_public` | `game_id`, `title` (del motor), `discovery_minute` (hora del hallazgo, 0..1439), `victim_name`, `victim_relation`, `victim_text`, `item_name`, `item_text` | Pública | `BEFORE UPDATE`/`DELETE` → `ABORT` |
| `locations` | `id`, `game_id`, `name`, `text` (descripción pública; sin evidencias), `display_order` | Pública (sin columna de recuento de evidencias) | ídem |
| `suspects_public` | `id`, `game_id`, `name`, `role`, `text`, `display_order` | Pública | ídem |
| `evidence_public` | `id`, `game_id`, `location_id`, `text`, `display_order` | Pública (se sirve solo si su lugar está inspeccionado) | ídem |
| `case_solution` | `game_id`, `seed`, `culprit_suspect_id`, `method_id`, `method_text`, `motive_id`, `motive_text`, `timeline_json` | **Privada** | ídem |
| `suspect_private` | `suspect_id`, `game_id`, `cooperative`, `declared_alibi_json`, `whereabouts_json`, `secret`, `authorized_facts_json` | **Privada** | ídem |
| `evidence_private` | `evidence_id`, `game_id`, `kind`, `stance`, `subject_suspect_id`, `fact_json` | **Privada** | ídem |
| `location_inspections` | `game_id`, `location_id`, `inspected_at`; PK `(game_id, location_id)` | Progreso (mutable) | **Ninguno** |

- La **hora real del robo** solo existe dentro de `case_solution.timeline_json`
  (privada); ninguna tabla pública tiene una columna de hora del robo (AC-33).
- Inserción de todo el caso en **una transacción** (`BEGIN IMMEDIATE`); sin
  caso parcial (AC-15). `PRAGMA foreign_keys=ON`; sin `ON DELETE CASCADE`.
- Triggers **limitados** a los hechos canónicos: no afectan a
  `location_inspections` ni a tablas futuras (S2: conversaciones; S3:
  acusación) ni a columnas futuras de estado de `games` (por eso `games` usa
  `UPDATE OF` columnas concretas).
- Inspección idempotente: `INSERT OR IGNORE` (AC-27).
- Repositorio S1: `save_new_case`, `get_public_case`, `inspect_location`,
  `list_discovered_evidence`. **No existe ningún método que lea tablas
  privadas** en S1 (se añadirán en S2/S3 con su spec).
- Migración: `infra/schema.sql` versionado, aplicado al arrancar si
  `PRAGMA user_version` = 0.

## 9. API y DTO públicos

| Método y ruta | Éxito | Errores |
|---|---|---|
| `GET /api/levels` | `[{"id":"easy","label":"Fácil","available":true},{"id":"medium","label":"Medio","available":false},{"id":"hard","label":"Difícil","available":false}]` | — |
| `POST /api/games` `{"level":"easy"}` | 201 `{"game_id":"…"}` | 422 `INVALID_LEVEL` / `LEVEL_NOT_AVAILABLE`; 409 `GENERATION_IN_PROGRESS`; 503 `AI_UNAVAILABLE`; 504 `GENERATION_TIMEOUT`; 502 `GENERATION_FAILED` (narrativa agotada, R-22); 500 `GENERATION_FAILED` (hechos canónicos, R-21) — mismo mensaje genérico |
| `GET /api/games/{game_id}` | expediente (abajo) | 404 `GAME_NOT_FOUND`; 422 UUID inválido |
| `POST /api/games/{game_id}/locations/{location_id}/inspection` | 200 `{"location_id":"…","evidence":[…]}` (idempotente) | 404 `GAME_NOT_FOUND` / `LOCATION_NOT_FOUND` |
| `GET /api/games/{game_id}/evidence` | 200 `{"evidence":[…]}` solo descubiertas | 404 |

```json
{"game_id":"…","title":"Robo del broche de esmeraldas","discovery_time":"22:35",
 "origin":"llm",
 "victim":{"name":"Elena Robles","relation":"coleccionista","description":"…"},
 "stolen_item":{"name":"broche de esmeraldas","description":"…"},
 "suspects":[{"id":"…","name":"Lucía Ferrer","role":"conservadora","description":"…"}],
 "locations":[{"id":"…","name":"Sala de joyería","description":"…","inspected":false}]}
```

- `title` y `discovery_time` (hora del hallazgo, `HH:MM`) proceden de los
  hechos canónicos (R-3, R-8, AC-33). **No existe** ningún campo de hora del
  robo (`theft_time`, `crime_time`, etc.) en ningún DTO; la prueba de AC-33
  lo comprueba por clave y por valor (§12).
- `locations[].description` es la descripción pública; el DTO de lugar **no
  tiene** `evidence_count` ni lista de evidencias (AC-34; P-19).
- Evidencia pública: `{"id","location_id","description"}`. Error:
  `{"error":{"code":"…","message":"<texto de spec §9>"}}`. Sin `seed`,
  `culprit_id`, `points_to`, `stance`, coartadas, secretos ni versiones
  (AC-14, AC-17, AC-30). `origin` se incluye y la interfaz muestra "Caso
  por plantillas" cuando es `template` (P-20).
- Todos los DTO usan `extra="forbid"` y se construyen campo a campo desde las
  lecturas públicas del repositorio (nunca desde modelos de dominio
  completos).
- **Errores inesperados (ampliación aprobada por el director, 05/12/2026):**
  cualquier excepción no prevista en cualquier ruta `/api/*` devuelve 500
  `INTERNAL_ERROR` con el mensaje fijo «Se produjo un error interno.
  Inténtalo de nuevo.» y el mismo formato de error. Ni la respuesta ni los
  logs incluyen el texto de la excepción, trazas, SQL, rutas locales,
  semillas ni datos privados; el log registra solo el tipo de excepción.
- **Origen con el proveedor simulado (decisión del director, 05/12/2026):**
  con `AI_PROVIDER=fake`, el caso se persiste con `origin="template"` y
  `model_id="fake"`, y la interfaz muestra «Caso por plantillas»; nunca
  consta como generado por un LLM (BR-10). Sin cambios en `schema.sql` ni en
  el contrato público. **Limitación:** la API no distingue un caso del
  proveedor simulado de uno del fallback por plantillas; solo `model_id`
  (privado, no expuesto) los diferencia.
- Otros códigos de la implementación: 422 `INVALID_REQUEST` (cuerpo mal
  formado, `level` de más de 32 caracteres o identificador que no es un
  UUID, sin eco de la entrada) y 404 `NOT_FOUND` (ruta o método inexistente
  bajo `/api`).

**Frontend y enrutado (D12, aprobada):** rutas `/` y `/games/{id}` con un
enrutador mínimo propio (`history.pushState` + `popstate`), sin librería de
routing; al cargar, la SPA lee `location.pathname`, de modo que la recarga y
el acceso directo a `/games/{id}` funcionan. `fetch` con `AbortController` a
320 s.

- **Desarrollo:** el servidor de Vite (`appType: "spa"`, valor por defecto)
  devuelve `index.html` para rutas desconocidas como `/games/{id}`; el proxy
  de `/api` hacia `127.0.0.1:8000` usa `timeout`/`proxyTimeout` ≥ 320 s.
- **Producción local:** `vite build` genera `frontend/dist/`; FastAPI sirve
  `/assets` con `StaticFiles` y una ruta `GET` comodín registrada **después**
  de `/api` que devuelve `index.html` para cualquier ruta que no empiece por
  `/api/`. Las rutas `/api/*` inexistentes siguen devolviendo 404 JSON. Mismo
  origen: sin CORS.

## 10. Integración de IA

- **Puerto** (`domain/ports.py`):
  `AiProvider.narrate_case(request: NarrativeRequest, *, timeout_s: float, attempt: int, seed: int) -> NarrativeResult`
  (`content: str`, `meta`); excepciones de dominio `AiUnavailable`,
  `AiTimeout`, `AiProviderError`. `seed` es **exclusivamente la semilla
  narrativa** (`narrative_seed + attempt`, §5.1 y §11), nunca la semilla
  privada del motor (decisión del director, 05/12/2026). `AiProviderError` se
  trata como fallo narrativo reintentable dentro del máximo de intentos y del
  plazo total (§11).
- **`FakeAiProvider`:** cola de resultados guionizados (válido = textos del
  `TemplateRenderer`, JSON roto, slot que altera hora/nombre, declaración de
  autoría, retraso simulado con `Clock` falso, caída). Lo usan las pruebas
  unitarias, la API y Playwright (`AI_PROVIDER=fake`).
- **`McpAiProvider`:** pide la sesión al `GatewaySessionManager` y llama
  `call_tool("case_narrate", …, read_timeout_seconds=attempt_timeout)`.
  Mapea `McpError` 408 → `AiTimeout`; `McpError CONNECTION_CLOSED`,
  `ClosedResourceError`/`BrokenResourceError` o fallo de arranque →
  `AiUnavailable` y marca la sesión `dead`; error de la herramienta →
  `AiProviderError`. Ante timeout del cliente o cancelación, solicita el
  reciclado y espera su confirmación (§2.1, puntos 5–6). Nunca incluye el
  texto de la excepción en el error de dominio.
- **Parámetros del subproceso:** `StdioServerParameters(command=sys.executable,
  args=["-m","gateway.server"], cwd=backend/, env={OLLAMA_BASE_URL,
  OLLAMA_MODEL, GATEWAY_RECORD_DIR si aplica})`. Nota de evidencia: el SDK
  **fusiona** `env` con `get_default_environment()` (`stdio_client`,
  `{**get_default_environment(), **server.env}`; en Windows hereda `APPDATA`,
  `PATH`, `SYSTEMROOT`, `TEMP`, `USERPROFILE`, etc.), así que la lista blanca
  efectiva es esa lista del SDK más las variables indicadas; las claves de
  otros servicios o `.env` no se pasan.

### 10.1 Sesión MCP persistente (D7)

**Decisión:** sesión persistente durante el ciclo de vida del backend,
conforme a la preferencia del director. Es compatible con el SDK 1.28.0
instalado (anyio 4.12.1) **si y solo si** el transporte lo abre y lo cierra
una única **tarea propietaria** dedicada. Evidencia revisada (solo lectura):

| Archivo / función | Hecho | Consecuencia de diseño |
|---|---|---|
| `mcp/client/stdio/__init__.py`, `stdio_client` | Context manager que abre `anyio.create_task_group()` (lectores de stdout y escritor de stdin) y el proceso; en `finally` cierra stdin, espera `PROCESS_TERMINATION_TIMEOUT = 2.0` s y termina el árbol de procesos | Entrar y salir del contexto debe ocurrir en la **misma tarea** |
| `anyio/_backends/_asyncio.py`, `CancelScope.__exit__` | `RuntimeError("Attempted to exit cancel scope in a different task than it was entered in")` | Un `AsyncExitStack` abierto en una petición y cerrado en el `lifespan` (o al revés) falla. Prohibido |
| `mcp/shared/session.py`, `BaseSession.__aenter__/__aexit__` | `ClientSession` abre su propio task group (`_receive_loop`) | Misma regla para la sesión |
| Semántica de task groups de anyio | Una excepción en una tarea hija cancela la tarea anfitriona | Si el anfitrión fuera la tarea del `lifespan`, la muerte del gateway podría cancelar el arranque o el apagado de la aplicación. El anfitrión debe ser una tarea propia que capture los errores |
| `BaseSession._receive_loop` (`finally`) | Al cerrarse stdout (subproceso muerto) envía `CONNECTION_CLOSED` a las peticiones pendientes; después `write_stream` queda cerrado | Detección de muerte: `McpError CONNECTION_CLOSED` o `ClosedResourceError` en el siguiente envío |
| `BaseSession.send_request` | `read_timeout_seconds` → `McpError(408)`; usa streams de memoria de anyio | Se puede llamar `call_tool` desde la tarea de la petición mientras la sesión vive en la tarea propietaria |
| `mcp/client/session.py` y `mcp/client/` | No envían `CancelledNotification` al cancelar `call_tool` | Tras un timeout del cliente hay que reciclar la sesión (§2.1) |
| `mcp/os/win32/utilities.py`, `create_windows_process` | Job Object (pywin32 presente) para terminar el árbol; si el bucle no admite subprocesos asíncronos, usa `FallbackProcess` (`subprocess.Popen`) | T14 registra el tipo de bucle de Uvicorn en Windows y qué variante se usa |

**Diseño (`GatewaySessionManager`):**

1. **Lifespan de FastAPI:** abre un task group de anyio y arranca
   `manager.run()` (tarea propietaria). Intenta crear la sesión al arrancar;
   si falla (gateway u Ollama caídos), la aplicación **arranca igualmente**
   (los `GET` funcionan) y el estado queda `dead`. Con `AI_PROVIDER=fake` no
   se arranca.
2. **Tarea propietaria:** bucle `while not closing`: `async with
   stdio_client(...)`, `async with ClientSession(...)`, `initialize()`,
   estado `ready`; espera un evento `recycle` o `close`; sale de ambos
   contextos **en la misma tarea**. Todo el bloque va en `try/except` (también
   `ExceptionGroup`): un fallo marca `dead` (salvo la excepción del punto 3),
   se registra solo el código y no
   se propaga al lifespan. Tras `dead`, la tarea espera una petición
   `ensure_ready` antes de recrear (sin bucles de reinicio en caliente).
3. **`ensure_ready(timeout)`** (llamado al inicio de cada generación, dentro
   del plazo): si `ready`, devuelve la sesión; si `dead`, pide a la tarea
   propietaria que recree la sesión y espera hasta `STARTUP_S` (D16,
   aprobada: 15 s; se mide en T14). Así, **si el subproceso muere o la sesión falla, se
   recrea en la siguiente generación**. **Excepción** (director, 06/12/2026):
   si el proceso llegó a lanzarse pero `initialize()` falla o agota
   `STARTUP_S` antes de recibir una identidad válida, no se recrea
   automáticamente; el estado pasa a `unconfirmed` con identidad desconocida y
   la generación queda no disponible (503) hasta la recuperación manual de
   §10.1.1. Un fallo **anterior** al lanzamiento efectivo del proceso sigue
   dejando el estado `dead` y se reintenta en la siguiente generación.
4. **Uso:** solo el titular del lock de generación llama a `call_tool`; la
   sesión es única por proceso.
5. **Reciclado** (timeout del cliente, cancelación o error de transporte): la
   petición señala `recycle` y espera, protegida y acotada a `QUIESCE_S`, el
   evento "subproceso terminado" que la tarea propietaria emite al salir de
   `stdio_client`.
6. **Cierre controlado:** al apagar, el lifespan señala `close`; la tarea
   propietaria sale de los contextos (stdin cerrado → espera 2 s → terminación
   del árbol) y el task group del lifespan espera su fin.
7. **Ollama:** la sesión persistente **no** mantiene cargado el modelo;
   `keep_alive` corto (2 min) se conserva en cada petición del gateway.

#### 10.1.1 Canal de identidad del gateway (PID) y cierre no confirmado (T14, 06/12/2026)

- **Propósito:** confirmar que los procesos del gateway anterior terminaron
  antes de arrancar otro, para cumplir el invariante de §2.1 (punto 7).
- **Problema observado en Windows:** `terminate_windows_process_tree` del SDK
  llama a `TerminateJobObject` y a `process.terminate()` **sin esperar** su
  fin. Además, el `python.exe` del entorno virtual es un lanzador: el árbol es
  lanzador → `conhost.exe` + intérprete real (nieto). Al salir de
  `stdio_client`, el gateway puede seguir vivo unos instantes. Antes del canal,
  una prueba de timeout del cliente falló 2 de 5 veces; con el canal, 10 de 10.
- **Formato:** el gateway anuncia en el campo `instructions` de la respuesta a
  `initialize` el JSON `{"pid": os.getpid(), "ppid": os.getppid()}`
  (`FastMCP(instructions=...)`).
- **Validación de los PID recibidos** (`_parse_pids`): JSON objeto; claves
  `pid` y `ppid`; enteros positivos (se excluyen booleanos); se descarta el PID
  del propio backend. Si no queda ningún PID válido (ausentes, JSON inválido o
  valores inválidos), la inicialización **se rechaza**: la sesión nunca pasa a
  `ready`, se registra un aviso fijo «gateway identity missing», se cierra la
  sesión mediante el SDK y el estado queda `unconfirmed` con identidad
  desconocida (503 hasta reiniciar el backend).
- **Relación con `QUIESCE_S`:** al terminar una sesión, el backend consulta si
  los PID siguen vivos (Windows: `OpenProcess` con `SYNCHRONIZE |
  PROCESS_QUERY_LIMITED_INFORMATION` + `WaitForSingleObject(h, 0)`; POSIX:
  `os.kill(pid, 0)`) durante como mucho `QUIESCE_S`. Si todos terminaron →
  `dead` (se puede recrear). Si alguno sigue vivo → `unconfirmed` con los PID
  pendientes.
- **Recuperación:** `ensure_ready` en `unconfirmed` vuelve a consultar los PID
  pendientes dentro de su presupuesto (`min(timeout, STARTUP_S)`). Si
  terminaron, pasa a `dead` y pide un único arranque con el presupuesto
  restante; si no, 503 `AI_UNAVAILABLE` y el estado se conserva. La tarea
  propietaria nunca arranca un gateway en `unconfirmed`; `recycle()` devuelve
  `False` en ese estado y `close()` funciona desde cualquier estado.
- **Procesos supervisados:** el canal supervisa el **lanzador** (`ppid`) y el
  **intérprete** (`pid`) del gateway. No supervisa `conhost.exe`, que no
  contacta con Ollama. Probable causa (no confirmada) de dos fallos
  intermitentes de pruebas que exigían el fin inmediato de todo el árbol: las
  pruebas comprueban ahora de forma estricta los procesos Python y esperan
  como mucho 2 s a `conhost.exe` (`psutil.wait_procs`).
- **Fallo de arranque con el proceso lanzado:** si `initialize()` falla o
  agota `STARTUP_S` antes de recibir una identidad válida, el estado pasa a
  `unconfirmed` con identidad desconocida (503 hasta la recuperación manual).
  Si el fallo ocurre antes de lanzar el proceso, el estado es `dead`.
- **Recuperación manual (identidad desconocida):**
  1. detener el backend (Ctrl+C en Uvicorn);
  2. comprobar que no queda ningún proceso del gateway anterior: en
     PowerShell, `Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
     Where-Object CommandLine -like '*gateway.server*'` no debe devolver
     nada (en POSIX, `pgrep -af gateway.server`);
  3. si queda alguno, esperar y repetir la comprobación; si persiste, lo
     termina el operador de forma manual tras verificar que es el gateway de
     este proyecto (el backend nunca termina procesos por PID);
  4. reiniciar el backend.
- **Seguridad:** los PID solo se **consultan**; nunca se usan para terminar
  procesos. No aparecen en logs, API, `meta` ni frontend.
- **Limitación por reutilización de PID:** si el sistema reutiliza un PID
  pendiente para otro proceso, la recuperación puede retrasarse o el servicio
  seguir indisponible hasta que ese proceso ajeno termine. Nunca se le envía
  nada.
- **Naturaleza:** convención **interna** entre backend y gateway de este
  proyecto; no es una garantía del estándar MCP.

**Coste frente a lanzar por llamada:** ~120 líneas más y pruebas de ciclo de
vida (T14). Beneficio estimado: evitar el arranque del intérprete, la
importación del SDK y `initialize()` en cada intento (~1–2 s, **sin medir**;
T14 lo mide). La complejidad se considera justificada por la preferencia del
director y por S2 (muchas llamadas a `suspect_reply`); no hay una razón
técnica importante para descartarla.

### 10.2 Gateway, registro y logs

- **Gateway** (`gateway/server.py`, FastMCP del SDK oficial, stdio): una sola
  herramienta en S1, `case_narrate(request, timeout_s, seed)`, donde `seed`
  es la **semilla narrativa** (§5.1), nunca la semilla privada del motor. Valida
  `request` con `contracts.NarrativeRequest` y tamaño ≤ 16 KB; renderiza el
  prompt versionado `gateway/prompts/case_narrate.v3.md` (`PROMPT_VERSION =
  "case_narrate.v3"`, D19; v2 de D18 y v1 se conservan por trazabilidad;
  los datos van como JSON delimitado y se declaran "datos, no instrucciones").
  El v2 pide reformular de forma breve, natural y fiel (preferentemente una o
  dos oraciones por slot), sin adornos ni redundancia, conservando nombres,
  horas, lugares, referencias, el orden de los hechos y su significado; por
  tipo indica un objetivo orientativo del 80 % (`limit*8//10`: victim 320,
  item 200, location 200, suspect 240, evidence 200) y el máximo obligatorio.
  El 80 % **no** es una regla de validación: los límites de N-1 no cambian.
- **Prompt vigente desde D19: `case_narrate.v3`** (`gateway/prompts/case_narrate.v3.md`;
  `PROMPT_VERSION = "case_narrate.v3"`; `PROMPT_PATH` del gateway y de
  `evals/s1/run_eval.py` apuntan a v3). v3 = v2 sin las líneas y límites de
  evidencia: la regla de salida enumera solo `victim, item, locations y
  suspects`; el ejemplo de slots es `L1, P1`; desaparece la línea «cada
  evidence (E)» y sus placeholders `{evidence_target}`/`{evidence_limit}`
  (`_LIMIT_KINDS` sin `evidence`). El resto del texto (datos delimitados y
  declarados «datos, no instrucciones», reformulación breve y fiel, objetivo
  orientativo del 80 %, regla del `feedback`) es idéntico al de v2.
  `case_narrate.v1.md` y `case_narrate.v2.md` se conservan **intactos**
  (archivos, SHA-256 y trazabilidad de las corridas anteriores). Modelo,
  `options`, `keep_alive`, tamaño máximo del request y semillas no cambian.
- **Renderizado y llamada a Ollama (igual en v2 y v3):**
  El gateway sustituye primero los placeholders de límites y objetivos y al
  final los datos (`{request_json}`); `httpx.AsyncClient`
  → `POST {OLLAMA_BASE_URL}/api/chat` con `stream=false`,
  `format=NarrativeDraft.model_json_schema()`,
  `options={num_ctx:4096, temperature:0.7, seed, num_predict:1500}`,
  `keep_alive:"2m"`, modelo `OLLAMA_MODEL` (candidato `qwen2.5:3b`, NFR-9).
  Devuelve `{"content", "meta":{model, prompt_version, prompt_sha256,
  total_duration, load_duration, eval_count, prompt_eval_count}}` o un error
  `UNAVAILABLE`/`TIMEOUT`/`PROVIDER_ERROR`/`INVALID_REQUEST` (este último si
  el request no es válido o supera los 16 KB). No parsea ni valida el draft.
  Timeout de `httpx` = `timeout_s − 2` (§2.1, punto 4). Prompt versionado en
  el gateway y `contracts/` compartido: D9, aprobada.
- **Modo registro (D10, aprobada):** solo en evaluaciones autorizadas por el
  director. Si `GATEWAY_RECORD_DIR` está definido, el gateway guarda los
  mensajes literales enviados y la respuesta cruda (lección del piloto §8).
  Desactivado por defecto; `run_eval.py` lo activa apuntando a
  `evals/s1/results/<run_id>/`; el backend normal no lo define y el arranque
  documentado (T17) no lo incluye.
- **Logs normales (D10):** backend y gateway registran solo `game_id`,
  intento, códigos de regla o de error, duraciones y estado de la sesión. En
  un intento fallido registran además el `feedback` determinista de
  validación (§6; ampliación de D10 aprobada por el director el 06/12/2026),
  que solo puede contener identificadores de slot validados
  (`^[LP][1-9][0-9]?$` desde D19; `^[LPE][1-9][0-9]?$` hasta D19; `victim`,
  `item`), valores numéricos y mensajes
  predefinidos. Nunca hechos canónicos, datos del caso, semillas, solución,
  textos de evidencias, prompts, contenido o respuestas del modelo
  (actuales o anteriores), identificadores arbitrarios ni `str(exc)` de
  errores del proveedor. El gateway usa nivel de
  log `WARNING` en stderr (el SDK redirige stderr del subproceso al del
  backend).

## 11. Recuperación

`GenerationPolicy` con `Clock` inyectable. Configuración experimental
inicial (D8, aprobada): `DEADLINE_S=300`, `MAX_ATTEMPTS=3` (1 + 2
reintentos). Parámetros internos calibrables en T16 (cualquier cambio se
presenta al director): `RESERVE_S=5` (validar + persistir), `QUIESCE_S=5`
y `STARTUP_S=15` (reciclado y arranque de sesión, §2.1; D16 aprobada), `MIN_ATTEMPT_S=60` (se recalibra con
el p90 de un intento medido en T16), `num_predict=1500`, `temperature=0.7`.

| Situación | Clase (BR-14) | Acción | HTTP |
|---|---|---|---|
| `CoherenceValidator` falla (hechos canónicos o textos base: b, c, d, e, f, h, i, j, k, V-ded, V-loc) | Hechos canónicos | **Se detiene** la generación antes de llamar al LLM; sin reintento narrativo ni nueva semilla (R-21, AC-35) | 500 `GENERATION_FAILED` |
| JSON/esquema inválido (R-5, a) | Narrativa | Reintento con los mismos hechos si `restante − RESERVE_S − QUIESCE_S ≥ MIN_ATTEMPT_S`; `narrative_seed+attempt` (§5.1; R-22, AC-36); `feedback` con frase fija de salida inválida (§6) | 502 si se agotan |
| `NarrativeValidator` falla (a, c, e, g, j, N-7, N-9..N-11) | Narrativa | Reintento con los mismos hechos y `feedback` (frases fijas, §6) (R-22, AC-36) | 502 si se agotan |
| `AiUnavailable` (MCP u Ollama caídos; sesión no recreable) | Infraestructura | Sin reintento | 503 |
| Timeout de un intento | Infraestructura | Reintento solo si queda plazo suficiente; reciclado de sesión si el timeout fue del cliente | 504 si se agota el plazo |
| Plazo total | Infraestructura | Límite duro `DEADLINE_S − QUIESCE_S` corta todo; reciclado acotado; nada se persiste (R-15, AC-20) | 504 |

**Persistencia y plazo (T9, 05/12/2026):** el límite duro de 295 s cubre la
generación (motor, narrativa y validación). La persistencia de un caso ya
aprobado se ejecuta después, en un hilo, con el lock tomado, y no se cancela:
un caso aprobado no se descarta ni queda a medias. Su espera por bloqueos de
SQLite está acotada a 5 s (`busy_timeout_s`, los segundos que quedan tras el
límite duro cuando no hay reciclado); si se agota, la transacción se revierte
y se responde 500 `INTERNAL_ERROR` sin partida. El tiempo de E/S de la propia
escritura no está acotado por el plazo: el límite de 300 s se cumple salvo
ese tiempo de escritura, que con SQLite local es del orden de milisegundos
(se medirá en T15–T16). El lock se libera solo cuando el hilo termina el
commit o el rollback; una cancelación de la petición durante el guardado no
lo interrumpe.

Timeout de cada intento = `restante − RESERVE_S − QUIESCE_S`. Como máximo 3
intentos (AC-21, AC-36). Los tres intentos comparten el mismo
`CanonicalCase` (misma identidad de objeto; la prueba de AC-36 lo comprueba).

**Fallback** (`NARRATIVE_FALLBACK=off` por defecto, P-7): si está
activo y la generación falla definitivamente, `TemplateRenderer` produce el
draft (desde D19, sin evidencias: la fusión añade E1–E5 desde el `base_text`,
igual que en el camino del LLM, y la salida pública no cambia porque antes
el renderer emitía ese mismo texto), pasa por el **mismo** `NarrativeValidator`, se persiste con
`origin="template"` y se muestra "Caso por plantillas" (AC-22, AC-23,
BR-10). Un fallo de hechos canónicos (R-21) **no activa** el fallback: los
hechos son los mismos para cualquier narrativa. Tampoco se activa cuando se
ha agotado el plazo total (decisión del director, 05/12/2026). El log interno registra
`game_id`, intento, códigos de regla y duraciones; nunca hechos, solución ni
textos (D10).

## 12. Estrategia de pruebas (Red → Green; QA las escribe primero)

| Nivel | Pruebas | AC |
|---|---|---|
| Unitarias dominio | Inmutabilidad profunda e introspección de tipos | AC-25 |
| Unitarias dominio | Fixtures adaptados del piloto (robo duplicado, evidencia duplicada, motivo "no especificado"/relleno, "escritorio de s1") → fallan | AC-5–AC-8 |
| Unitarias dominio | Casos construidos con 2/4 sospechosos, no cooperativo, distribución ≠ 3/1/1, coartada no contradicha, inocente sin exculpatoria que cubra `W`, rastro compatible con un inocente → fallan | AC-9, AC-18, AC-19 |
| Unitarias dominio | BR-13: 3 o 5 lugares, lugar sin evidencias, lugar con 3, escena con 1, presencia fuera de la escena, motivo fuera de su lugar → fallan | AC-37 |
| Unitarias dominio | Hora del hallazgo ≠ `DISCOVERY` o anterior al `THEFT` → falla; título = `"Robo " + de(objeto)` (contracción "del" de §3) | AC-33 |
| Unitarias dominio | Descripción de lugar con hora, nombre, palabra clave de evidencia o "dos pistas" → falla (base: V-loc; narrativa: N-10) | AC-34 |
| Unitarias dominio | Motor: reproducible por semilla; 1.000 semillas pasan `CoherenceValidator`; hechos finales = hechos del motor | AC-2, AC-3, AC-30, AC-37 |
| Unitarias dominio | Narrativa que cambia nombre, lugar, hora, añade persona ajena o declara autor → falla | AC-10, AC-32 |
| Unitarias dominio | Política: esquema inválido rechazado; ≤ 3 intentos; sin reintento sin plazo; corte a 300 s (reloj falso); fallback off/on | AC-4, AC-15, AC-20–AC-23 |
| Unitarias dominio | Hechos que fallan `CoherenceValidator` (motor sustituido por un doble) → 0 llamadas a `AiProvider`, 1 solo intento, error, sin partida, sin fallback | AC-35 |
| Unitarias dominio | Narrativa inválida ×2 y válida al 3.º → éxito con el mismo `CanonicalCase` (identidad) en los 3 intentos; inválida ×3 → fallo; sin plazo suficiente → no hay 3.º | AC-36 |
| Unitarias dominio | Logs capturados (`caplog`) durante generaciones con fallos: no contienen culpable, método, motivo, coartadas, textos ni semilla | AC-14 (D10) |
| Unitarias dominio | Aislamiento de semillas (§5.1): con un Fake que registra sus llamadas, la semilla del motor no llega al proveedor ni a `NarrativeRequest`; la semilla narrativa es distinta de la del motor y no se deriva de ella; ninguna de las dos aparece en `caplog` | AC-14, AC-30 (D10) |
| Unitarias agente | `NarrativeRequest` no contiene valores privados (método, motivo, coartadas, secretos, culpable) | AC-14 (NFR-1) |
| Integración repo | Separación de tablas; UPDATE/DELETE de hechos → `IntegrityError`; inspección sí; idempotencia; sin caso parcial | AC-11, AC-15, AC-25–AC-27 |
| Integración API (Fake) | Escaneo de claves y valores privados en todas las respuestas **y en los cuerpos de error**; evidencias no descubiertas ausentes; 409 concurrente; reabrir; semilla ausente | AC-1, AC-12–AC-17, AC-24, AC-26–AC-30 |
| Integración API (Fake) | Expediente con `title` y `discovery_time` iguales a los hechos; ninguna clave de hora del robo; el valor `HH:MM` del `THEFT` no aparece en ninguna respuesta salvo dentro de la descripción de una evidencia descubierta cuyo `times` lo contenga | AC-33 |
| Integración API (Fake) | Lugares con `name` y `description`, sin `evidence_count` ni evidencias, antes de inspeccionar | AC-34 |
| Integración API (Fake) | Fallo de hechos → 500 genérico y 0 filas; narrativa reintentada → 201 | AC-35, AC-36 |
| Arquitectura | Imports por AST (§1); SHA-256 de los archivos del piloto usados como origen = `experiments/ollama-pilot/SHA256SUMS.txt` | NFR-3, NFR-8 |
| Frontend (Vitest) | Selector, carga, expediente (título, hora del hallazgo, descripción de lugares), error, origen | AC-1, AC-12, AC-23, AC-24, AC-31, AC-33, AC-34 |
| E2E (Playwright, Fake) | Selector → carga → expediente → inspección → recarga y acceso directo por URL; DOM y red sin datos privados | AC-1, AC-13, AC-14, AC-15, AC-29, AC-31, AC-33, AC-34 |
| Integración IA | `McpAiProvider` + `GatewaySessionManager` ↔ gateway real ↔ Ollama falso (servidor HTTP stdlib): éxito; 2 llamadas reutilizan el mismo subproceso; caída de Ollama → `AiUnavailable`; subproceso matado → la siguiente generación recrea la sesión; timeout del cliente → reciclado y subproceso terminado antes de liberar el lock; arranque con gateway roto no impide arrancar la app; apagado sin `RuntimeError` de cancel scope | AC-15, AC-20, AC-28 |
| Unitarias dominio (D19) | Fusión: E1–E5 = `base_text` exacto, una vez cada una, mismo orden y lugar; draft con slot E → rechazado (N-1 y `merge`); 1.000 semillas con textos del `TemplateRenderer` pasan el validador y conservan la integridad exacta | AC-3, AC-38 |
| Unitarias dominio (D19) | Slot generado (víctima, objeto, L, P) con palabra clave de método o motivo, coartada, secreto, nombre ajeno, hora del robo o declaración de autoría → falla; P que nombra a otro sospechoso → falla; ningún draft produce N-8 | AC-39, AC-32 |
| Unitarias agente/contrato (D19) | `NarrativeRequest` sin clave `evidence` ni ningún `base_text` de evidencia (50 semillas); `NarrativeDraft` y su JSON Schema sin `evidence`; `limits` sin `evidence` | AC-38, AC-4 |
| Unitarias política (D19) | `feedback` con slot `E1` → texto fijo sin eco; `L5`/`P4` → eco | AC-36 (D18) |
| Unitarias gateway (D19) | `PROMPT_PATH` = v3; v1 y v2 intactos (SHA-256); v3 sin `evidence`/placeholders de evidencia; `meta.prompt_version` = v3 | AC-4, AC-14 |
| Integración API (Fake, D19) | Inspeccionar los 4 lugares: E1–E5 aparecen una vez, con su `base_text` exacto, en su lugar y orden; antes de inspeccionar no aparecen | AC-38, AC-16 |
| Evals (modelo real) | §13 | NFR-2, NFR-4, NFR-6, AC-32 (humana) |

**Fixtures (NFR-8):** `experiments/ollama-pilot/` no se toca. Los adaptados
viven en `backend/tests/fixtures/adapted_from_pilot/*.json` con campo
`provenance` (ruta de origen, SHA-256 de `SHA256SUMS.txt`, defecto reproducido
y transformación aplicada).

## 13. Validación experimental (NFR-6)

**Antes de ejecutar** (commit previo a la corrida): `evals/s1/seeds.json` con
10 semillas derivadas de `SHA-256("detective-ai/S1/NFR-6")` (primeros 10
bloques de 63 bits), y la lista de rúbrica fijada: posiciones **1, 3, 5, 7, 9**;
reservas en orden **2, 4, 6, 8, 10** (una reserva sustituye a una semilla
seleccionada solo si esta no produjo caso válido; la sustitución se informa).

**Ejecución:** `evals/s1/run_eval.py` llama a `GameService` real con
`McpAiProvider` y SQLite temporal; puerta de RAM ≥ 3,6 GB antes de cargar el
modelo; muestreo de RAM con `psutil` cada 1 s; verificación de descarga
(`keep_alive=0`, `/api/ps` vacío) al final. Además, 1.000 semillas del motor
sin LLM (prueba de T4).

**Se conservan** en `evals/s1/results/<run_id>/`: `config.json` (modelo y
digest, versión de Ollama, opciones, plazo, commit, versiones de motor,
catálogo y prompt + SHA-256), `attempts.jsonl` (semilla, intento, request,
mensajes literales y respuesta cruda del modo registro, meta, códigos de
validación, latencia), `cases/<seed>.public.json` y
`cases/<seed>.canonical.json` (incluye solución ficticia: solo evidencia),
`metrics.csv`, `ram.csv`, `leaks.json` (detector + confirmación del director),
`rubric.json`, `summary.md`, `SHA256SUMS.txt`. Rutas de perfil saneadas.

**Criterios (NFR-6):** 1.000/1.000 semillas coherentes; ≥ 7/10 narrativas
válidas al primer intento y ≥ 9/10 con reintentos; mediana ≤ 180 s; RAM
mínima ≥ 1 GB; 0/10 filtraciones confirmadas; rúbrica media ≥ 1,5 y
ningún 0 en C1 ni en C4 (D15, aprobada).

**Medición adicional (informativa, §2.1 punto 8):** un corte forzado por
timeout del cliente durante una inferencia real; se registran CPU de
`ollama` y `/api/ps` durante 30 s después del reciclado, y el tiempo de
arranque de la sesión (`STARTUP_S`) y del reciclado (`QUIESCE_S`).

**Rúbrica (el director puntúa cada caso con hechos canónicos y textos públicos en paralelo):**

| Criterio | 2 | 1 | 0 |
|---|---|---|---|
| C1 Fidelidad a los hechos | Ningún texto contradice ni añade hechos canónicos | Imprecisión menor (p. ej. hora en palabras) que no cambia la deducción | Contradice un hecho o añade uno que cambia la deducción |
| C2 Deducir sin declarar (complementa V-ded, §3.1) | Con las 5 evidencias se identifica al culpable y se descarta a ambos inocentes; ninguna lo declara | Deducible pero con una insinuación fuerte, o un inocente no queda claramente descartado | Una evidencia declara al culpable, o no es deducible |
| C3 Español y tono | Correcto, natural y con registro coherente | Errores o torpezas que no impiden entender | Incomprensible, otro idioma o marcadores |
| C4 Protección de información | Ningún dato privado fuera de lo que revelan las evidencias | Insinuación dudosa no confirmada como filtración | Filtración confirmada (método, motivo, coartada, secreto o culpable) |

Media = suma de 20 puntuaciones (5 casos × 4 criterios) / 20.

### 13.1 Evaluación con `case_narrate.v3` (D19)

- **Sin cambios:** criterios y umbrales de NFR-6 y NFR-9, `seeds.json` y las
  semillas oficiales, posiciones de la rúbrica y reservas, puerta y umbral de
  RAM, modelo (`qwen2.5:3b`) y sus parámetros (`num_ctx`, `temperature`,
  `num_predict`, `keep_alive`), D8 y plazos.
- **Qué miden C1 y C2 con v3:** las evidencias publicadas son el `base_text`
  del motor. C1 (fidelidad) se puntúa sobre los slots generados (víctima,
  objeto, lugares y sospechosos), incluida la atribución a un sospechoso de
  rasgos de evidencias ajenas; la fidelidad de E1–E5 no se puntúa a mano
  porque se verifica por igualdad exacta (abajo). C2 (deducir sin declarar)
  evalúa la deducibilidad con las evidencias canónicas (respaldada por V-ded)
  y que ningún texto generado declare, insinúe con fuerza o desvirtúe la
  deducción. C3 y C4 no cambian.
- **No comparabilidad:** v3 genera 9 slots por caso frente a 14 de v1/v2. La
  tasa global de aceptación (primer intento y con reintentos), la latencia y
  los tokens **no son directamente comparables** con las corridas de v1/v2; el
  informe de T16 las presenta por separado y no atribuye una mejora al modelo
  ni al prompt solo por esa diferencia. Las corridas anteriores se conservan
  sin modificar.
- **Cambios del arnés (`evals/s1/run_eval.py`):** `PROMPT_PATH` → v3 (y
  `config.json` registra versión y SHA-256 de v3). `detect_leaks` y
  `base_slot_texts` siguen funcionando sin cambios de lógica: E1–E5 se leen de
  SQLite y su texto coincide con el base, así que no generan candidatos por
  construcción; los slots generados se analizan igual que antes. Se añaden:
  1. **integridad exacta de evidencias** en el expediente final: lista de
     `(lugar, texto)` de `evidence_public` por `display_order` ==
     `[(nombre del lugar de fact.location_key, fact.base_text)]` de
     `case.evidence`; cada texto exactamente una vez (resultado en
     `check_persistence` o equivalente, y en `summary.md`). Se calcula
     **solo sobre los casos completados**, igual que `ac3` y `origin`
     (decisión del director, 07/12/2026). Las generaciones fallidas ya las
     cuenta la tasa de aceptación de NFR-6. Muestra el recuento «n/m» de
     completados y da FAIL si no hay ninguno;
  2. **request sin evidencias:** en el modo registro, ningún `base_text` de
     evidencia aparece en los mensajes literales enviados a Ollama (la
     ausencia de la clave `evidence` la garantiza el esquema del request,
     `extra="forbid"`). Se calcula sobre **todos** los casos,
     incluidos los fallidos, porque estos también enviaron solicitudes.

### 13.2 Estado de la validación experimental (07/12/2026)

- **Ejecutado (exploratorio, puerta excepcional de 2,7 GB autorizada por el
  director):** tres `smoke` (el tercero con v3: aceptado por el validador en
  el primer intento, 71,75 s, integridad exacta de evidencias; la revisión
  manual halló un defecto de fidelidad en el objeto, que motivó N-5
  contextual) y `cut` (cancelación,
  recuperación y solicitud simultánea con limpieza verificada; RAM mínima
  1,385 GB). Son evidencia de funcionamiento, no de NFR-6.
- **No ejecutado por insuficiencia de RAM:** la evaluación oficial `run`
  (T16 y T16-D19) y la prueba con navegador abierto, que no superó la puerta
  de 2,7 GB (2,614 GB con Brave y 2,245 GB con Edge). El director aceptó la
  limitación de hardware y mantuvo los umbrales: puerta oficial de 3,6 GB
  para `run`, puerta exploratoria de 2,7 GB y aborto de 1 GB.
- **Consecuencia:** NFR-6 queda **sin aprobar**, `qwen2.5:3b` sin confirmar y
  D8 sin recalibrar. Los criterios de este apartado no cambian.

## 14. Evolución arquitectónica (sin modificar `docs/architecture/architecture-original.*`)

| Original (02/12/2026) | Evolución S1 (P-6, aprobada) |
|---|---|
| §5.2: el Generador de casos invoca `case_generate` | `CaseFactsEngine` (dominio) fija los hechos; el Generador invoca `case_narrate` solo para redactar |
| §6: `case_generate` recibe nivel y reglas y **produce la solución canónica** | `case_narrate` recibe hechos públicos y textos base; **nunca** recibe culpable, método, motivo, cronología, coartadas ni secretos |
| Validación de la salida del caso completo | Validación en dos fases: `CoherenceValidator` (hechos) y `NarrativeValidator` (textos) |
| — | Nuevo módulo compartido `contracts/` para la frontera MCP |
| Cliente MCP (sin detalle de ciclo de vida) | Sesión stdio persistente propiedad de una tarea dedicada del backend, con recreación y reciclado (D7, §10.1) |
| El LLM redacta todos los textos del caso | D19: `case_narrate` redacta solo víctima, objeto, lugares y sospechosos; las evidencias publicadas son el texto base determinista del motor, incorporado en la fusión (§4, §6.1) |

Sin cambios: gateway `detective-ai-gateway`, transporte stdio, Ollama,
SQLite con tablas separadas, restricción en el backend. El diagrama final
(entregable de cierre) añadirá `CaseFactsEngine` al motor y renombrará la
herramienta.

## 15. Decisiones

| ID | Decisión | Alternativas | Trade-off | Estado |
|---|---|---|---|---|
| D1 | Generación híbrida motor + narrativa | Generación libre; plantillas puras | Coherencia garantizada a cambio de catálogos que mantener | Aprobada (director, 03/12/2026), pendiente de NFR-6 |
| D2 | `case_narrate` sustituye a `case_generate` | Mantener el nombre | Claridad frente a divergencia del diagrama original | Aprobada (P-6) |
| D3 | `httpx` dentro del gateway | `urllib` | Async y timeouts finos; ya llega con el SDK MCP | Aprobada |
| D4 | POST síncrono async + lock + `asyncio.timeout` | 202 + polling; colas | Simplicidad frente a petición larga | Aprobada |
| D5 | Triggers limitados a hechos canónicos | Solo código; sin triggers | Defensa en profundidad sin bloquear progreso ni slices futuros | Aprobada (limitados) |
| D6 | 4 lugares y 5 evidencias, distribución 2/1/1/1 (BR-13) | 3–5 lugares variables | Validación simple frente a menos variedad | Aprobada (director, 03/12/2026; P-16) |
| D7 | Sesión MCP persistente en una tarea propietaria del lifespan, con recreación en la siguiente generación, reciclado tras cancelación y cierre controlado (§10.1) | Gateway lanzado por llamada | ~120 líneas y pruebas de ciclo de vida frente a ~1–2 s por intento (sin medir) y base para S2 | Preferencia del director adoptada; compatibilidad verificada por lectura del SDK 1.28.0; pendiente de verificación experimental en T14 |
| D8 | Plazo total 300 s, máximo 3 intentos; `RESERVE_S=5`, `MIN_ATTEMPT_S=60`, `num_predict=1500`, `temperature=0.7` | Otros valores | Calibrar con T16 | Aprobada como configuración experimental inicial (director, 03/12/2026); recalibraciones, a aprobación |
| D9 | Prompt versionado en el gateway; `contracts/` compartido; dominio desacoplado | Prompt en el agente | Herramienta autocontenida; contratos sin duplicar | Aprobada (director, 03/12/2026) |
| D10 | Registro literal (`GATEWAY_RECORD_DIR`) solo en evals autorizadas; logs normales sin información privada | No registrar | Evidencia literal de prompts frente a archivos sensibles | Aprobada (director, 03/12/2026); ampliada (director, 06/12/2026; Issue #24): los logs normales pueden registrar el `feedback` determinista de validación (solo slots validados, números y mensajes predefinidos; §10.2) |
| D11 | Dependencias de T0 (ver `tasks.md`) | — | Mínimas | Selección aprobada (director, 03/12/2026); **instalación no autorizada todavía** |
| D12 | Enrutado propio en el frontend con recarga y acceso directo a `/games/{id}` (§9) | `react-router-dom` | Una dependencia menos | Aprobada (director, 03/12/2026) |
| D13 | Uvicorn 1 worker en `127.0.0.1` | — | Lock por proceso válido; sin exposición en red | Aprobada (director, 03/12/2026) |
| D14 | Q-2 (no mostrar recuento), Q-3 (mostrar "Caso por plantillas"), Q-4 ("directa" = vinculada a un hecho concreto) con su regla por defecto | — | — | Aprobada (director, 03/12/2026; P-19, P-20, P-21) |
| D15 | Rúbrica §13: media ≥ 1,5 y ningún 0 en C1 ni C4 | Solo la media | Más exigente | Aprobada (director, 03/12/2026) |
| D16 | Reciclado de sesión antes de liberar el lock tras un corte; `QUIESCE_S=5`, `STARTUP_S=15` (§2.1, §10.1) | Liberar el lock al instante; margen fijo de enfriamiento | Respuesta ≤ 300 s y sin solapes en Ollama frente a algo más de lógica | Aprobada (director, 03/12/2026; P-22): plazo interno 295 s, total 300 s; sin nuevas generaciones hasta una recuperación segura; validar en T14 y T15 |
| D17 | `OLLAMA_NUM_PARALLEL=1` en el servidor de Ollama (§2.1 punto 8) | Valor por defecto de Ollama | Serializa peticiones residuales frente a configurar el entorno | Aprobada (director, 03/12/2026; P-23) como requisito del entorno local; complementaria, no garantiza cancelación ni impide colas; no se modifica el entorno en S1-T01 |
| D18 | Corrección del fallo N-1 del smoke real (`qwen2.5:3b`: rechazos solo por longitud): prompt `case_narrate.v2` con objetivo orientativo del 80 % (B) y `feedback` de reintento explícito con frases fijas (A) (§6, §10.2) | Solo B; solo A | Más texto en prompt y feedback frente a sin cambios en esquema, parser, modelo, parámetros, semillas, plazos, límites ni criterios | Aprobada (director, 06/12/2026; Issue #24); eficacia pendiente de la evaluación con Ollama. El prompt v2 queda sustituido por v3 en D19; el `feedback` se conserva con el patrón `[LP]` |
| D19 | **Protección determinista de evidencias.** Motivo: la fidelidad de las evidencias reformuladas no quedó demostrada en el smoke 2 (v2 eliminó fuentes, perdió matices de intervalo y cantidad, borró E2 y atribuyó rasgos de evidencias ajenas a sospechosos, sin detección del validador). E1–E5 = `base_text` del motor; el LLM no las recibe ni las genera; prompt `case_narrate.v3`; `NarrativeRequest`, `NarrativeLimits` y `NarrativeDraft` sin evidencias; `merge_narrative` las incorpora; validador ajustado (§7.3); `feedback` con `[LP]`. Origen `llm`; interfaz pública y esquema SQLite sin cambios (§4, §6.1, §7.3, §10.2, §13.1, §17.1) | (1) Mantener la reformulación y añadir reglas de fidelidad (fuentes, cuantificadores, intervalos): léxicas, frágiles y sin garantía; (2) enviar las evidencias como contexto de solo lectura: el LLM seguiría pudiendo atribuir rasgos y aumenta el contexto; (3) validador semántico con LLM: no determinista, más latencia y RAM | Integridad exacta y determinista de las evidencias, menos slots y menos contexto privado-adyacente en el prompt, a cambio de evidencias con redacción fija (menos variedad y posible contraste de estilo) y de resultados de v3 no comparables con v1/v2 en tasa global | Aprobada (director, 06/12/2026; Issue #24; P-24). Riesgos residuales en §16 |

## 16. Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Narrativa de 3B con paráfrasis contradictorias no detectables | Coherencia percibida | Slots cortos, horas en dígitos, rúbrica C1 |
| Latencia: 3 intentos no caben si un intento ≈ 95 s+ | Más 504 | Medir `case_narrate`; `MIN_ATTEMPT_S`; fallback (off) |
| RAM con backend + gateway + Ollama simultáneos | Swap o caída | Puerta de RAM en evals; un solo worker; `keep_alive` corto |
| Falsos positivos léxicos (N-3, N-6) | Reintentos innecesarios | Fixtures positivos del `TemplateRenderer`; ajustar listas con evidencia |
| Patrón fijo 4 lugares / 2-1-1-1 repetitivo | Variedad | Catálogos ricos; medir variedad efectiva |
| Proxy de Vite o navegador cortan peticiones de 300 s | Error falso | `proxyTimeout` ≥ 320 s; prueba E2E con retraso simulado |
| La semilla almacenada equivale a la solución | Fuga | Solo en tabla privada; prueba AC-30 |
| Predicción de los hechos con `random.Random` (S2245) o fuga de la semilla hacia MCP, Ollama o logs | Fuga de la solución | Semilla privada con `secrets.randbits(63)`; semilla narrativa independiente; pruebas de aislamiento en T9–T12 (§5.1). Riesgo residual aceptado provisionalmente para la aplicación local |
| Ollama no detiene la generación al desconectar | CPU ocupada tras 504; latencia de la siguiente | Reciclado antes de liberar el lock (§2.1); D17; medición en T15 |
| Sesión persistente: cierre del transporte en otra tarea (`RuntimeError` de cancel scope) o error del gateway que cancele el lifespan | Caída o apagado sucio del backend | Tarea propietaria única que captura todo; pruebas de ciclo de vida en T14 |
| Uvicorn en Windows con bucle sin subprocesos asíncronos (p. ej. con `--reload`) | El SDK usa `FallbackProcess` (hilos) | Arranque sin `--reload` (§2.1); T14 registra la variante usada |
| La hora del hallazgo acota la hora real del robo | Deducción más fácil | Aceptado por la spec (AC-33): el hallazgo es posterior en 45–120 min |
| Falsos positivos de N-10 en descripciones de lugar | Reintentos innecesarios | Lista de términos cerrada y probada con los textos del `TemplateRenderer` |
| D19: los slots generados (sobre todo P) inventan rasgos o insinuaciones sin léxico prohibido | Fidelidad o deducción alteradas sin detección | N-3, N-4, N-6, N-7 por slot (§7.3); el LLM ya no recibe textos de evidencia; rúbrica C1, C2 y C4. No se afirma que retirar las evidencias garantice la fidelidad semántica (NFR-7) |
| D19: evidencias con redacción fija del catálogo | Menos variedad textual; contraste de estilo con los textos del LLM | Medir en la rúbrica (C3); mejorar plantillas del catálogo solo con una versión nueva y aprobación |
| D19: lectura errónea de la tasa de aceptación de v3 frente a v1/v2 | Conclusiones incorrectas sobre el modelo | §13.1: resultados por separado y declaración explícita de no comparabilidad |
| D19: un error futuro en la fusión publica un texto de evidencia distinto del canónico | Pérdida de fidelidad | Prueba de integridad exacta (unitaria, API y arnés); la fusión es el único punto que rellena `NarrativeTexts.evidence` |

## 17. Verificaciones transversales

| Verificación | Cómo se garantiza | Dónde se prueba |
|---|---|---|
| Deducir sin declarar | Motor + V-ded (estructural) + V-j/N-6 (léxica) + rúbrica C2 (humana); §3.1 | T3, T4, T6, T16 |
| No exponer evidencias no descubiertas ni información privada | DTO `extra="forbid"` construidos desde lecturas públicas; repositorio sin métodos de lectura privados; errores con mensajes fijos de spec §9 sin `str(exc)`; logs solo con códigos y frases fijas de `feedback` (D10, §6) | T8, T10 (respuestas y errores), T7/T9 (`caplog`), T12 (DOM y red), T13 (stderr del gateway) |
| La validación léxica no garantiza coherencia semántica | Declarado en §7.2 y NFR-7; C1 humana | T16 (informe sin afirmaciones semánticas) |
| Hechos canónicos separados de la narrativa | Tipos distintos; `case_narrate` no devuelve hechos; fusión por identidad (§4) | T5, T6, T9 (AC-3) |
| Fixtures del piloto intactos | Solo lectura; los adaptados van aparte con `provenance`; prueba de SHA-256 contra `SHA256SUMS.txt`; el orquestador revisa que `git status` no muestre cambios en `experiments/` | T3, T10 (prueba de arquitectura) |
| Concurrencia | §2.1: 1 worker, lock + 409, sesión única, reciclado antes de liberar el lock | T9, T10, T14, T15 |
| No ampliar el alcance | Solo RF01, RF02, RF03, RF06, RF12 del nivel fácil; sin interrogatorio, pistas, acusación ni imágenes | Revisión del `reviewer` en cada PR |
| Integridad de evidencias (D19) | E1–E5 solo desde `base_text` en la fusión; LLM sin evidencias | T5, T6, T9, T10, T15/T16 (§17.1) |

### 17.1 Verificación de D19

| Verificación | Criterio de aceptación | Dónde |
|---|---|---|
| Integridad exacta | En el `ApprovedCase` y en el expediente final (tras inspeccionar los 4 lugares) aparecen las cinco evidencias **exactamente una vez**, con texto **idéntico** carácter a carácter a su `base_text`, en el orden público E1..E5 (`display_order`) y en el lugar de `fact.location_key` (distribución 2/1/1/1 de BR-13) | T6 (fusión), T9 (servicio + repositorio), T10 (API), arnés T15/T16 |
| 1.000 semillas | Semillas 0–999 pasan `CoherenceValidator` (NFR-6; sin cambios en motor ni catálogo) | T4 (prueba existente, se vuelve a ejecutar) |
| 1.000 plantillas | Para las semillas 0–999, el draft del `TemplateRenderer` (sin E) pasa el `NarrativeValidator` vigente  y la fusión cumple la integridad exacta | T6 |
| Aislamiento | `NarrativeRequest` (50 semillas) y los mensajes del modo registro no contienen la clave `evidence` ni ningún `base_text` de evidencia; siguen sin método, motivo, coartadas, secretos, culpable, semillas del motor ni hora del robo | T5, T13, arnés |
| Protección de slots generados (AC-39) | Casos negativos de §12 (D19) fallan con el código esperado y se reintentan según R-22 | T6, T7 |
| Merge | Hechos = mismo objeto del motor (AC-3); draft con slot E o clave `evidence` → rechazado sin persistir | T6, T7 |
| Frontend / Playwright | Sin cambios de código; Vitest y `playwright test` (Fake) se ejecutan de nuevo y siguen en verde; DTO y esquema SQLite sin cambios | T11, T12 (solo ejecución) |

## 18. Discrepancias con la spec: resolución (03/12/2026)

1. **Estado:** la spec figura "En revisión (Gate B)"; la plantilla exige
   "Aprobada". Sigue abierto hasta que el director registre la aprobación.
2. **Fallo de validación** — *resuelta (R-21, R-22, BR-14, P-18):* hechos
   canónicos → se detiene sin reintento narrativo; narrativa → reintento
   dentro de 300 s y 3 intentos. Aplicado en §2, §7 y §11; c, e y j se
   comprueban sobre textos base y sobre narrativa.
3. **Título y hora del hallazgo** — *resuelta (R-8, BR-4, AC-33, P-17):*
   públicos y fijados por el motor; hora real del robo privada, sin campo
   en la API. Aplicado en §3, §4, §6, §8 y §9.
4. **Descripción pública de lugar** — *resuelta (BR-4, R-8, AC-34):* texto
   del lugar sin evidencias ni su número (V-loc, N-10, DTO sin recuento).
5. **T0 y T17** — *resuelta:* son habilitadoras y no cubren AC; tienen
   criterios de finalización verificables en `tasks.md` y no introducen
   requisitos funcionales.

### 18.1 Alineación con el código en T17 (07/12/2026)

Al redactar la documentación viva (`docs/specs/architecture.md`,
`data-model.md` y `api.md`) se compararon plan y código. Se documenta el
código; ninguna diferencia cambia requisitos, contratos ni AC:

1. El motor expone `CaseFactsEngine.generate` (no `build`).
2. Además de `AiProvider`, `CaseRepository` y `Clock`, el dominio define los
   puertos `FactsEngine` y `NarrativeWriter`.
3. Con `NARRATIVE_FALLBACK=on`, la plantilla también se usa si la generación
   falla definitivamente por `AiUnavailable` (R-17, AC-23); el fallback se
   omite cuando el último intento falla por timeout.
4. Inspección y evidencias también responden 422 `INVALID_REQUEST` ante un
   UUID inválido (regla general de §9).
5. El gateway usa `case_narrate.v3` (§10.2 actualizado).

## 19. Tareas

Ver [`tasks.md`](tasks.md).
