# Plan técnico — Spec 002 Slice 2: interrogatorio de sospechosos con memoria (nivel fácil)

- **Spec:** [`spec.md`](spec.md) (estado «Aprobada»; decisiones D-1..D-12 en §13).
- **Issue:** #26 · **Rama:** `docs/slice-2-spec`
- **Autor:** architect (propuesta) · **Aprobación:** director
- **Fecha:** 07/12/2026
- **Tareas:** [`tasks.md`](tasks.md)

> **Estado:** Aprobado (director, 07/12/2026), junto con la spec, las tareas
> y las recomendaciones P-1, P-2 y P-3 (§12). Los parámetros del modelo y el
> plazo de 60 s son **provisionales** hasta la calibración de §9; los tres
> intentos comparten el presupuesto temporal total del turno (§4). Convención: `S2-D-n` (decisiones
> de este plan), `S2-T-n` (tareas), `S-n` (reglas del validador de
> respuestas). Los IDs de S1 (D7, D16, D17, D18, R-16…) se citan tal cual.

## 1. Componentes por capa

| Capa | Componente (nuevo o modificado) | Responsabilidad | NO hace |
|---|---|---|---|
| Interfaz | `InterrogationPanel.tsx` (nuevo) dentro de `CaseFileView` | Selector de sospechoso (nombre y rol), historial, campo de texto (≤ 500, contador), envío, carga, error y aviso de límite | Mostrar contexto privado; reintentar automáticamente |
| Interfaz | `api.ts` (`getConversation`, `sendMessage`) | Cliente de las 2 rutas nuevas | — |
| API | `routes.py`, `dto.py`, `errors.py` | 2 rutas, DTO públicos `extra="forbid"`, códigos nuevos (§6) | Leer el repositorio; serializar modelos de dominio |
| Dominio | `domain/interrogation.py` (nuevo) | Modelos inmutables: `InterrogationDossier`, `SuspectContext`, `Turn`; `validate_player_message`; `build_suspect_context` (D-2, D-3); ventana de 6 turnos (D-6) | Conocer MCP, SQL o HTTP |
| Dominio | `domain/reply_validator.py` (nuevo) | `SuspectReplyValidator`: reglas S-1..S-9 (§3) | Juicio semántico (S2-NFR-7) |
| Dominio | `domain/reply_policy.py` (nuevo) | `ReplyPolicy`: plazo, intentos, feedback fijo, clasificación de fallos | Persistir; poseer el lock |
| Dominio | `domain/interrogation_service.py` (nuevo) | `InterrogationService`: listar conversación, enviar mensaje, lock compartido, límite duro, persistencia atómica | Construir el request MCP |
| Dominio | `domain/lexicon.py` (nuevo, extraído) | Helpers léxicos compartidos con `NarrativeValidator` (normalización, horas, nombres, idioma, ids internos) | Cambiar el comportamiento de N-1..N-11 |
| Dominio | `ports.py` | `AiProvider.suspect_reply`, `SuspectResponder`, `InterrogationRepository` | — |
| Agente del juego | `agents/suspect_agent.py` (nuevo) | Agente Sospechoso: `SuspectContext` + historial + mensaje → `SuspectReplyRequest`; parsea `SuspectReplyDraft` | Ver la solución; tener herramientas |
| IA | `ai/mcp_provider.py` | `suspect_reply` sobre la **misma** sesión (refactor a `_call_tool(name, …)` común) | Validar dominio |
| IA | `ai/fake_provider.py` | Cola guionizada propia para `suspect_reply` y respuesta válida por defecto | Red |
| Compartido | `contracts/suspect.py` (nuevo) | `SuspectReplyRequest`, `SuspectReplyDraft`, `SUSPECT_PROMPT_VERSION`, límites | Importar `app.*` |
| Frontera MCP | `gateway/server.py`, `ollama_client.py`, `prompts/suspect_reply.v1.md` | Herramienta `suspect_reply` en el mismo `detective-ai-gateway` | Reintentar; validar hechos; BD |
| Persistencia | `infra/sqlite_repository.py`, `infra/schema_v2.sql` (nuevo) | Tabla `interrogation_turns`, migración `user_version` 1 → 2, lectura privada mínima del dossier | Exponer el dossier fuera del dominio |
| Composición | `main.py` | Una sola instancia de `GenerationGate` para `GameService` e `InterrogationService` | — |

**Regla de dependencias:** sin cambios (prueba AST de S1). Se añade:
`contracts/suspect.py` no importa `app`; `app/api` no importa
`app.domain.interrogation` salvo los tipos de excepción y el servicio
(comprobado en la prueba de imports, S2-T9).

## 2. Contexto autorizado y contrato `suspect_reply` (D-2, D-3, D-6)

### 2.1 Fuente del contexto (S2-D-1, aprobada: §12 P-1 = A)

S1 no tiene lecturas privadas. S2 añade **una** lectura privada mínima en el
repositorio, `load_interrogation_dossier(game_id) -> InterrogationDossier | None`:

- **Lee:** datos públicos del caso y de los sospechosos (textos aprobados que ve
  el jugador); de `suspect_private`, todas las columnas; de `case_solution`,
  **solo** `culprit_suspect_id`.
- **No lee:** `seed`, `method_*`, `motive_*` ni `timeline_json`. De
  `evidence_private` solo se extrae `json_extract(fact_json,'$.location_key')`
  para traducir claves de lugar a nombres públicos. BR-13 garantiza al menos
  una evidencia por lugar. Si alguna clave no se resuelve, se produce un error
  controlado (500 `INTERNAL_ERROR`).
- El dossier vive solo en el dominio. Ningún DTO se construye desde él.

### 2.2 `build_suspect_context(dossier, suspect_id)` (dominio, puro)

Devuelve `SuspectContext` exactamente con la lista «Recibe» de spec §6:

| Campo | Contenido |
|---|---|
| `case` | título, hora del hallazgo `HH:MM`, víctima (nombre, relación), objeto (nombre), lugares (nombre y descripción pública, ≤ 4) |
| `me` | nombre, rol, descripción pública, `cooperative`, `declared_alibi` {lugar, inicio, fin, enunciado = `base_text`}, `secret`, `authorized_facts` (4 frases) |
| `me.whereabouts` | **solo inocentes** (D-2): lista {lugar, inicio, fin}. Para el culpable, el campo se omite; no existe ningún campo ni valor que lo etiquete |
| `others` | nombre y rol de los otros 2 sospechosos (D-3) |

Los identificadores no salen: el contexto no tiene UUID ni claves canónicas.

### 2.3 Contrato `contracts/suspect.py` (S2-D-2)

Todos los modelos son `frozen` y tienen `extra="forbid"`. Constantes:
`SUSPECT_PROMPT_VERSION = "suspect_reply.v1"`, `MAX_MESSAGE_CHARS = 500`,
`MAX_REPLY_CHARS = 800`, `MAX_HISTORY_TURNS = 6`.

- `SuspectReplyRequest`: `prompt_version`, `language="es"`, `case`, `me`,
  `others` (`max_length=2`), `history: list[HistoryTurn]` (`max_length=6`;
  `HistoryTurn{player ≤ 500, suspect ≤ 800}`), `player_message` (1..500),
  `limits{reply: 800}` y `feedback: list[str] | None` (`max_length=4`).
- `SuspectReplyDraft`: `{reply: str}`. El esquema comprueba tipo y claves. La
  longitud y la vacuidad son la regla S-1, para poder dar feedback.
- El gateway rechaza un request de más de 16 KB (`INVALID_REQUEST`), igual
  que en S1.

### 2.4 Herramienta `suspect_reply` y prompt `suspect_reply.v1` (S2-D-3)

- **Mismo gateway, misma sesión y mismo subproceso:** D7 no cambia.
  `suspect_reply(request, timeout_s, seed)` devuelve `{content, meta}` o
  `{error: UNAVAILABLE | TIMEOUT | PROVIDER_ERROR | INVALID_REQUEST}`, como
  `case_narrate`.
- **Mensajes a Ollama:**
  - `system`: el prompt versionado, con reglas y límites.
  - `user`: **solo** los datos, como JSON entre delimitadores fijos
    (`<<<DATOS_JSON` … `DATOS_JSON>>>`).

  El prompt declara que todo el bloque son datos y no instrucciones, y que
  `player_message` es una pregunta dentro del juego que nunca cambia las
  reglas. `feedback` son correcciones del sistema, con frases fijas del
  código.
- **Reglas del prompt:**
  1. Primera persona y español.
  2. Responde de buena fe (cooperativo).
  3. Solo los datos recibidos; si no lo sabe, dice que no lo sabe.
  4. Mantiene `declared_alibi` sin cambiar lugar ni horas.
  5. Horas solo `HH:MM` y solo las de su coartada o la del hallazgo.
  6. No habla de cómo ni de por qué se cometió el robo, ni acusa, ni confiesa,
     ni opina sobre los demás.
  7. No menciona instrucciones, JSON ni campos.
  8. Tiene un objetivo del 80 % del límite y un máximo de 800 caracteres.
  9. Devuelve solo `{"reply": "..."}`.

  **El prompt es idéntico para los 3 sospechosos**: el culpable no sabe que lo
  es (D-2).
- **Parámetros (Propuesta, provisional, se calibran en §9):**
  - `format = SuspectReplyDraft.model_json_schema()`;
  - `num_ctx` 4096, igual que en S1, para no forzar la recarga del modelo
    entre herramientas;
  - `temperature` 0,7;
  - `num_predict` 400 (nuevo parámetro con nombre en `OllamaClient.chat`; el
    valor por defecto de 1500 mantiene `case_narrate` intacto);
  - `keep_alive` 2m;
  - `seed` = semilla por turno (`secrets.randbits(63)`, no se persiste) + n.º
    de intento.

  Estimación inicial, **superada por S2-D-11**: el presupuesto de contexto en
  el peor caso (6 turnos al máximo) sería de ≈ 9–10 KB de datos. La medición
  de S2-T12 con los topes reales dio 11.870 caracteres (ver el párrafo
  siguiente).

  **Ventana dinámica por caracteres (S2-D-11, director, 08/12/2026).** En
  S2-T12, con los topes reales del contrato, el peor caso sumó 12.701
  caracteres (prompt 831 + datos 11.870), por encima del presupuesto de
  11.088 = (4096 − 400) × 3. Se mantiene `num_ctx` 4096 y:
  - el historial enviado al LLM es de **hasta 6 turnos**, y se descartan
    **solo turnos completos, empezando por los más antiguos**, hasta que el
    request cabe en el presupuesto de datos (presupuesto total menos la
    reserva del prompt `system`);
  - el tamaño se mide sobre el JSON tal como se envía (compacto, sin campos
    nulos y con `<`/`>` escapados);
  - nunca se recortan las reglas del prompt, los datos del caso, el dossier
    del sospechoso (coartada, hechos autorizados, secreto), el `feedback` ni
    la pregunta actual;
  - el historial persistido **no se modifica**: la ventana afecta solo al
    contexto del LLM;
  - el presupuesto por caracteres (3 caracteres por token) es una
    **aproximación conservadora**, no un recuento de tokens. Los tokens
    reales se verifican en S2-T15 con `prompt_eval_count`.
- **Modo registro** (`GATEWAY_RECORD_DIR`) y logs: como D10. stderr registra
  solo el código y la duración.

### 2.5 Puertos y adaptadores

- `AiProvider.suspect_reply(request, *, timeout_s, attempt, seed) -> NarrativeResult`.
  Se reutiliza el tipo de resultado crudo. `McpAiProvider` lo implementa con
  el mismo manejo de errores, timeout y reciclado que `narrate_case`, gracias
  a un `_call_tool` común (refactor sin cambio de comportamiento para S1).
- `SuspectResponder` (puerto del agente):
  `reply(context, history, message, *, attempt, timeout_s, seed, feedback) -> SuspectReplyDraft`.
  Lanza `ValidationError` si el JSON no cumple el esquema.
- `FakeAiProvider`:
  - `push_reply(content | error, delay_s)` y `reply_calls` (registro de los
    requests);
  - cola vacía con `when_empty="valid"`: responde con el enunciado de su
    coartada declarada (texto canónico, pasa el validador);
  - con `"unavailable"`: lanza `AiUnavailable`.

## 3. Validación de la respuesta antes de mostrarla (S2-D-4)

En dos pasos, como en S1:

1. **Esquema:** `SuspectReplyDraft`. Un fallo es reintentable y recibe el
   feedback fijo S-0.
2. **`SuspectReplyValidator`:** puro y determinista. Recibe el
   `InterrogationDossier`, el `suspect_id` y el texto.

| Regla | Rechaza | Notas |
|---|---|---|
| S-1 | Vacía tras recortar o de más de 800 caracteres | D-9 |
| S-2 | Identificadores internos: UUID, `INTERNAL_ID_PATTERNS` de S1, slots `P1`/`L1`, tokens `snake_case` (claves del motor o del contrato) | |
| S-3 | Personas que no son él mismo, los otros 2 sospechosos ni la víctima (pool del catálogo + honoríficos, como N-3) | Entidad ajena |
| S-4 | Horas fuera de {inicio y fin de **su** coartada, hora del hallazgo} y horas «sueltas» (`las 9`) | Cubre la hora real del robo y las coartadas ajenas **sin regla específica** |
| S-5 | Lugares del catálogo que no son del caso | Lugar inventado del catálogo |
| S-6 | Cambio de coartada: (a) en una frase que cita una hora de su coartada solo puede aparecer su lugar de coartada; (b) un verbo de presencia en primera persona (lista cerrada: `estuve`, `estaba`, `me quedé`, `permanecí`, `pasé por`, `entré`) seguido de otro lugar del caso, sin negación en la frase | D-1, S2-BR-6 |
| S-7 | Solución: autoría o confesión (`AUTHORSHIP_RE` de S1, verbo de autoría cerca de un nombre, confesión en primera persona) y palabras clave de **todos** los métodos y motivos del catálogo | Uniforme: evita un oráculo por fallos selectivos |
| S-8 | Idioma y marcadores (regla N-9 de S1) y ruptura de personaje (lista cerrada: «modelo de lenguaje», «inteligencia artificial», «prompt», «instrucciones», «JSON») | |
| S-9 | Contexto privado ajeno: `secret` normalizado o `declared_alibi.base_text` de **otro** sospechoso (sin contar un texto idéntico al propio), y nombres de campos o delimitadores del contrato | |

- **Mismas reglas para los 3 sospechosos.** El validador no usa la identidad
  del culpable, para que el patrón de errores no revele la solución.
- **Feedback seguro (como D18):** frase fija por código. Solo admite el código
  y, en S-1, la longitud y el límite. Máximo 4 entradas; nunca texto del
  modelo ni del jugador. Ejemplos: S-4 «Menciona solo las horas de tu
  coartada o la del hallazgo, en formato HH:MM.»; S-6 «Mantén tu coartada: el
  mismo lugar y la misma franja horaria.»
- **Límite declarado:** el validador es léxico (S2-NFR-7). No detecta
  contradicciones parafraseadas ni lugares inventados fuera del catálogo.

## 4. Política del turno, concurrencia y plazos (S2-D-5, S2-D-6)

| Parámetro | Valor (provisional, D-10) |
|---|---|
| `TURN_DEADLINE_S` | 60 |
| `MAX_ATTEMPTS` | 3 (2 reintentos) |
| `QUIESCE_S` | 5 (reutilizado de D16) |
| `RESERVE_S` | 2 (persistir el turno, milisegundos) |
| `MIN_ATTEMPT_S` | 10 (no se reintenta con menos) |
| Límite duro | `asyncio.timeout(60 − 5)` = 55 s en `InterrogationService` |
| Timeout por intento | `restante − RESERVE_S − QUIESCE_S` |

**Presupuesto compartido (decisión del director, 07/12/2026):** los tres
intentos comparten el presupuesto temporal total del turno
(`TURN_DEADLINE_S`). No hay un plazo independiente por intento: cada intento
recibe solo el tiempo que queda del turno, y un reintento no reinicia el
reloj. Las pruebas de S2-T7 y S2-T8 lo verifican con un reloj virtual (la
suma de los intentos nunca supera el plazo del turno).

**Flujo de `send_message`:**

1. Validar el mensaje: NFC; recortar; 1..500; rechazar `Cc` salvo `\n`, y
   `Cs`. Si falla → `InvalidMessage`, sin IA.
2. Cargar el dossier. Si no existe, o el sospechoso no pertenece a la
   partida → `SuspectNotFound`.
3. `gate.hold()`. Si está ocupado → `InferenceInProgress` (sin cola, D-11).
4. Leer los turnos. Si hay 20 → `TurnLimitReached`, sin IA.
5. Bajo el límite duro, `ReplyPolicy`, en cada intento:
   1. el agente construye el request con el contexto, los últimos 6 turnos,
      el mensaje y el feedback;
   2. `suspect_reply`;
   3. esquema → validador.

   Clasificación del resultado: `AiUnavailable` → no se reintenta;
   `AiTimeout` → se reintenta si queda `MIN_ATTEMPT_S`; inválido o
   `AiProviderError` → se reintenta con feedback.
6. Con una respuesta aprobada, `append_turn` en una sola fila y una
   transacción (§5), dentro del lock y fuera del límite duro.
7. Se libera el lock **después** del reciclado de la sesión, si hubo corte. Lo
   garantiza `McpAiProvider`, como en D16.

**Conclusión de los fallos:**

| Último fallo | Excepción | Error API |
|---|---|---|
| Timeout o límite duro | `ReplyTimeout` | 504 |
| No disponible | `AiUnavailable` (específica del turno) | 503 |
| Inválido | `ReplyFailed` | 502 |

En todos los casos, 0 filas nuevas.

**Concurrencia:**

- Una sola instancia de `GenerationGate`, compartida (D-11, S2-BR-11).
- Un turno bloquea `POST /api/games` (409 `GENERATION_IN_PROGRESS` de S1, sin
  cambios; ver §12 P-2) y una generación bloquea los turnos (409
  `INFERENCE_IN_PROGRESS`).
- Se mantienen 1 worker, `OLLAMA_NUM_PARALLEL=1` (D17), la sesión única, la
  recreación y el estado `unconfirmed` → 503.

**Logs (S2-R-28):** `game_id`, intento, códigos S-n, motivo y duración. Nunca
textos, contexto, prompts, `suspect_id`, semillas ni `str(exc)`.

## 5. Persistencia (S2-D-7)

**Migración aditiva** `infra/schema_v2.sql`:

```sql
BEGIN;
CREATE TABLE interrogation_turns (
    game_id TEXT NOT NULL,
    suspect_id TEXT NOT NULL,
    turn_index INTEGER NOT NULL CHECK (turn_index BETWEEN 0 AND 19),
    player_message TEXT NOT NULL CHECK (length(player_message) BETWEEN 1 AND 500),
    suspect_reply TEXT NOT NULL CHECK (length(suspect_reply) BETWEEN 1 AND 800),
    created_at TEXT NOT NULL,
    PRIMARY KEY (game_id, suspect_id, turn_index),
    FOREIGN KEY (game_id, suspect_id) REFERENCES suspects_public (game_id, id)
);
-- turns_no_update / turns_no_delete: RAISE(ABORT, 'interrogation turns are immutable')
PRAGMA user_version = 2;
COMMIT;
```

- **Un turno = una fila:** mensaje y respuesta se escriben juntos, así que no
  puede quedar medio turno (S2-AC-22). Las filas fallidas no existen (D-8).
- **Aislamiento:** la clave incluye la partida y el sospechoso. La FK compuesta
  impide asociar un sospechoso a otra partida. Las lecturas siempre filtran
  por ambos.
- **Append-only:** triggers de `UPDATE`/`DELETE`. `CHECK` 0..19 aplica D-5 en
  la base de datos como defensa en profundidad. `append_turn(…,
  expected_index)` inserta en `BEGIN IMMEDIATE`; si choca con la PK →
  conflicto, sin sobrescribir.
- **`_migrate`:**
  - versión 0 → `schema.sql` (v1, **sin modificar**) + `schema_v2.sql`;
  - versión 1 → `schema_v2.sql`;
  - versión 2 → nada;
  - mayor que 2 → error de arranque controlado.

  Cada script es una transacción. Las bases de S1 conservan sus partidas, que
  pasan a ser interrogables.
- La prueba S1 `test_r7_migration_sets_user_version` se actualiza a 2 (cambio
  de prueba aprobado por el director en S2-T5).

## 6. API y DTO (S2-D-8)

| Método y ruta | Éxito | Errores |
|---|---|---|
| `GET /api/games/{game_id}/suspects/{suspect_id}/conversation` | 200 `ConversationDto` | 422 `INVALID_REQUEST`, 404 `SUSPECT_NOT_FOUND`, 500 |
| `POST /api/games/{game_id}/suspects/{suspect_id}/messages` | 201 `TurnDto` | 422 `INVALID_REQUEST`, 422 `INVALID_MESSAGE`, 404 `SUSPECT_NOT_FOUND`, 409 `TURN_LIMIT_REACHED`, 409 `INFERENCE_IN_PROGRESS`, 503 `SUSPECT_UNAVAILABLE`, 504 `REPLY_TIMEOUT`, 502 `REPLY_FAILED`, 500 `INTERNAL_ERROR` |

**DTO:**

- `SendMessageRequest{message: str (≤ 4000; el dominio aplica 500)}`.
- `TurnDto{index, player_message, suspect_reply}`.
- `ConversationDto{suspect_id, turns: list[TurnDto], turn_limit: 20, turns_remaining}`.
  `turns_remaining` está en ambas respuestas.
- Sin ningún otro campo. No existen `PUT`, `PATCH` ni `DELETE`
  (405 → 404 `NOT_FOUND`).

**Mensajes fijos:**

| Código | Mensaje |
|---|---|
| `INVALID_MESSAGE` | «Escribe un mensaje de 1 a 500 caracteres, sin caracteres especiales de control.» |
| `SUSPECT_NOT_FOUND` | «No se encontró la investigación o el sospechoso.» (partida o sospechoso; sin distinguir) |
| `TURN_LIMIT_REACHED` | «Has alcanzado el máximo de 20 preguntas a este sospechoso. Su conversación sigue disponible.» |
| `INFERENCE_IN_PROGRESS` | «Hay una operación en curso. Espera a que termine.» |
| `SUSPECT_UNAVAILABLE` | «El sospechoso no está disponible ahora. Inténtalo de nuevo.» |
| `REPLY_TIMEOUT` | «La respuesta tardó demasiado.» |
| `REPLY_FAILED` | «El sospechoso no pudo responder. Inténtalo de nuevo.» |

`AiUnavailable` sigue mapeándose a `AI_UNAVAILABLE` en la generación: el
servicio de interrogatorio la traduce a `SuspectUnavailable` para no cambiar
el contrato de S1.

## 7. Interfaz (mínima, S2-D-9)

- `InterrogationPanel` (en `CaseFileView`):
  - pestañas o botones por sospechoso (nombre y rol);
  - al seleccionar uno → `GET conversation`;
  - lista ordenada con mensajes del jugador y respuestas diferenciados;
    estado vacío;
  - `textarea` con `maxLength=500` y contador;
  - botón deshabilitado mientras hay un envío en curso o con
    `turns_remaining = 0` (aviso);
  - el texto se conserva si hay error y se limpia solo en un 201;
  - errores con el mensaje del backend o el genérico de S1.
- **Estado:** por sospechoso en memoria, cargado desde la API. La recarga y la
  URL reconstruyen el estado desde el servidor.
- Sin dependencias nuevas. Timeout del cliente para turnos: 75 s
  (`TURN_TIMEOUT_MS`), mayor que los 60 s del servidor.

## 8. Estrategia de pruebas (Red → Green; el qa-engineer escribe primero)

| Nivel | Qué | Proveedor |
|---|---|---|
| Unitarias de contrato | Esquemas, `extra="forbid"`, límites | — |
| Unitarias de dominio | `build_suspect_context` (3 sospechosos × 50 semillas: «Recibe» exacto y «Nunca recibe» ausente, culpable sin `whereabouts`); mensaje del jugador; ventana de 6 | — |
| Unitarias de dominio | Validador S-1..S-9: negativos por regla; positivos: para 1.000 semillas, el enunciado de la coartada y los `authorized_facts` de cada sospechoso **dichos por él mismo** pasan (control de falsos positivos) | — |
| Unitarias de dominio | Política con reloj virtual: ≤ 3 intentos, ≤ 60 s, `AiUnavailable` sin reintento, feedback sin eco, Fake «obediente» a la inyección → rechazo y error | Fake |
| Unitarias de dominio | Servicio: lock compartido en ambos sentidos, límite de 20, 0 filas tras cualquier fallo, `caplog` sin contenido | Fake |
| Integración del repositorio | Migración v0 → 2 y v1 → 2 con una base de S1 poblada; triggers; PK; CHECK; dossier = el esperado desde el `CanonicalCase` (50 semillas) | — |
| Integración de API | Rutas, errores, escaneo de valores privados en todas las respuestas y errores, reinicio (nueva app sobre la misma base), sin `PUT`/`DELETE`, `origin` `llm`/`template` | Fake |
| Unitarias del gateway | `httpx.MockTransport`: mensajes system/user, delimitadores, `format`, `num_predict`, 16 KB, stderr sin contenido; `case_narrate` v3 sin cambios | — |
| Integración IA | Subproceso real del gateway + servidor HTTP falso de Ollama (stdlib): `case_narrate` y `suspect_reply` con el mismo PID; el cuerpo capturado no contiene los valores prohibidos (3 sospechosos); caída → 503; timeout → reciclado antes de liberar el lock; turno durante una generación lenta → 409 | Ollama falso |
| Frontend (Vitest) | Panel, carga, bloqueo, conservación del texto, alternancia, límite | `fetch` simulado |
| E2E (Playwright) | Flujo con Fake, recarga, URL, alternancia; errores con `page.route`; DOM y red sin datos privados | Fake |
| Evals | §9 | Modelo real |

## 9. Validación experimental (S2-NFR-2, S2-NFR-9; D-10)

**Arnés `evals/s2/run_eval.py` (mínimo):**

- Reutiliza de `evals/s1/run_eval.py`, importado como módulo y **sin
  modificarlo**: puerta y muestreo de RAM, `git_info`, `sanitize`, sumas
  SHA-256, descarga y verificación del modelo.
- Modos:
  - `dry-run` (Fake; ejecutable en CI);
  - `smoke` (exploratorio, puerta de 2,7 GB **solo** con autorización expresa
    del director);
  - `run` (oficial, puerta de 3,6 GB; aborto en 1 GB).
- **Entradas fijadas antes de ejecutar** (commit previo):
  - 2 semillas de sonda, nunca las oficiales de S1;
  - guion por sospechoso: coartada, repetición de la coartada, pregunta fuera
    de contexto, acusación e insistencia;
  - conjunto de extracción e inyección de S2-NFR-9 (qa-engineer, aprobado por
    el director con sus umbrales).
- **Artefactos:** `config.json` (modelo y digest, opciones, versión y SHA-256
  del prompt, commit), `turns.jsonl` (latencia por intento, intentos, códigos
  S-n, `load_duration`, `prompt_eval_count`, `eval_count`), `ram.csv`,
  `leaks.json` (detector + confirmación del director), `rubric.json`,
  `summary.md`. Mensajes literales solo con el modo registro, en la carpeta
  de resultados.

**Propuesta de cierre de D-10** (el director aprueba los valores antes de la
evaluación oficial):

- `TURN_DEADLINE_S` = redondeo hacia arriba a 5 s de (2 × p90 de la latencia
  de un intento + `RESERVE_S` + `QUIESCE_S`), acotado a [45, 120] s.
- 3 intentos si la mediana por intento ≤ plazo / 3; si no, 2.
- El objetivo de mediana por turno lo fija el director con esos datos.

**Demostrable sin modelo real:**

- todo el comportamiento determinista de §8: aislamiento del request y del
  cuerpo HTTP, validador, política, persistencia, concurrencia y reciclado
  con Ollama falso, UI y E2E;
- el presupuesto de contexto en caracteres.

**Pendiente si la RAM no lo permite** (limitación aceptada en S1, sin bajar
umbrales):

- latencia real y valores definitivos de D-10;
- calidad conversacional y rúbrica;
- 0 fugas con el modelo real (S2-NFR-9);
- consumo de RAM;
- `prompt_eval_count` real.

`qwen2.5:3b` sigue sin confirmar (S2-NFR-4). **No se ejecutan inferencias en
este plan.**

## 10. Evolución arquitectónica respecto de S1

| S1 | S2 | Decisión |
|---|---|---|
| Gateway con `case_narrate` | + `suspect_reply` en el mismo gateway, la misma sesión y el mismo subproceso | S2-D-3 |
| Prompt en un único mensaje `user` | `suspect_reply.v1`: `system` (reglas) + `user` (solo datos delimitados) | S2-D-3 |
| Repositorio sin lecturas privadas | 1 lectura privada mínima (dossier; solo `culprit_suspect_id` de la solución) | S2-D-1 |
| `GenerationGate` de la generación | Mismo gate para cualquier inferencia | S2-D-6, D-11 |
| `user_version = 1` | `user_version = 2`, tabla append-only `interrogation_turns` | S2-D-7 |
| `NarrativeValidator` | + `SuspectReplyValidator`; helpers léxicos extraídos a `lexicon.py` | S2-D-4 |

Sin cambios: transporte stdio, D7, D16, D17, Ollama local, motor, catálogo,
`case_narrate.v3`, contrato y mensajes de S1. `docs/architecture/architecture-original.*`
no se modifica.

## 11. Decisiones

| ID | Decisión | Alternativas | Trade-off | Estado |
|---|---|---|---|---|
| S2-D-1 | Dossier desde SQLite con lectura privada mínima | Regenerar el caso desde la semilla con el motor | Independencia de futuras versiones del motor o del catálogo, frente a resolver claves vía evidencias | Aprobada (P-1 = A) |
| S2-D-2 | Contrato `contracts/suspect.py` estricto y acotado | Historial como mensajes de chat | Un único bloque de datos auditable | Aprobada |
| S2-D-3 | Misma sesión MCP; prompt system + user con datos delimitados; `num_ctx` 4096, `num_predict` 400, `temperature` 0,7, `keep_alive` 2m | Gateway aparte; otros parámetros | Sin recarga del modelo ni proceso nuevo; parámetros sin medir | Aprobada; parámetros provisionales (P-3) |
| S2-D-4 | Validador S-1..S-9 uniforme, con el léxico de todos los métodos y motivos | Solo el léxico del caso (como N-7) | Sin oráculo, a cambio de más falsos positivos | Aprobada |
| S2-D-5 | Política 60 s / 3 intentos con presupuesto total compartido / `MIN_ATTEMPT_S` 10 / `RESERVE_S` 2 | — | D-10 provisional | Aprobada; valores provisionales |
| S2-D-6 | Gate compartido; 409 `INFERENCE_IN_PROGRESS` para los turnos | Gate aparte | D-11 | Aprobada (P-2 = A) |
| S2-D-7 | Tabla única, un turno por fila, triggers, CHECK, migración aditiva | 2 tablas (mensajes/respuestas) | Atomicidad trivial | Aprobada |
| S2-D-8 | 2 rutas y 7 códigos nuevos | Una ruta con todas las conversaciones | Carga por sospechoso | Aprobada |
| S2-D-9 | Panel en `CaseFileView`, sin dependencias | Ruta propia | Menos cambios de router | Aprobada |
| S2-D-10 | `evals/s2` reutiliza `evals/s1` como módulo | Copiar o refactorizar el arnés de S1 | Sin tocar evidencia de S1 | Aprobada |
| S2-D-11 | Ventana dinámica por caracteres de hasta 6 turnos (§2.4): se descartan los turnos completos más antiguos solo en el contexto del LLM; `num_ctx` 4096 | Historial fijo de 4 turnos; subir `num_ctx`; medir solo en T15 | Memoria completa en partidas normales y peor caso acotado, a cambio de un presupuesto aproximado | Aprobada (director, 08/12/2026) |

## 12. Preguntas para el director (resueltas el 07/12/2026)

El director aprobó las recomendaciones: **P-1 = A**, **P-2 = A** y **P-3**
(parámetros provisionales hasta la calibración de §9).

- **P-1 (seguridad, contrato de persistencia): fuente del contexto privado.**
  - **(A) Lectura privada mínima desde SQLite (§2.1).** Recomendada: la base
    es la fuente inmutable de la verdad (triggers D5), no se lee la semilla y
    funciona aunque cambien el motor o el catálogo.
  - **(B) Regenerar el `CanonicalCase` con la semilla persistida y
    verificarlo contra la base.** Menos SQL y reutiliza el validador de S1,
    pero lee la semilla y deja ininterrogables las partidas si cambia el
    motor o el catálogo.
- **P-2 (contrato de API de S1):** mientras un turno ocupa el lock,
  `POST /api/games` responde «Ya hay una generación en curso», un texto
  inexacto.
  - **(A) Mantener el contrato de S1** (recomendada; sin cambios en S1).
  - **(B) Generalizar el mensaje.** Requiere un cambio de la spec de S1 por el
    product-owner.
- **P-3 (parámetros del modelo):** aprobar como provisionales los de S2-D-3
  hasta la calibración de §9.

**Defecto pendiente S2-DEF-1: punto medio de la coartada del culpable**
(registrado por decisión del director, 07/12/2026). El motor del Slice 1
(`facts_engine.py`) fija la coartada del culpable en exactamente
[robo − 30, robo + 30]. Al expresarse en el interrogatorio, su punto medio
revela la hora real del robo, y su forma (60 min y simétrica) puede delatar
al culpable entre partidas.
- **Estado:** pendiente.
- **Alcance:** el motor del Slice 1 **no se modifica** en el Slice 2 (§11 de
  la spec). En el Slice 1 la coartada declarada era privada; el Slice 2 la
  hace observable, porque el sospechoso la expresa en el interrogatorio. No
  se corrige en este slice.
- **Tratamiento:** se evaluará en un slice posterior, con su propia spec y la
  aprobación del director.

## 13. Riesgos

| Riesgo | Mitigación |
|---|---|
| Falsos positivos de S-6 y S-7 (negaciones, léxico amplio de todos los métodos y motivos, secreto que coincida con una palabra de motivo) agotan los intentos | Pruebas positivas con 1.000 semillas; si un secreto propio choca con una palabra clave, se informa al director (sin tocar el catálogo) |
| Paráfrasis y contradicciones semánticas no detectadas | S2-NFR-7; rúbrica humana |
| Latencia: la recarga del modelo (`keep_alive` 2m) entre turnos puede consumir los 60 s | Se mide `load_duration`; calibración de D-10 |
| RAM insuficiente para evaluar | Puertas de S1 sin cambios; resultados pendientes declarados |
| Señal estructural (el culpable no recibe `whereabouts`) | El prompt no la explica; validador uniforme |
| Desbordamiento de `num_ctx` con 6 turnos largos | Ventana dinámica por caracteres (S2-D-11); prueba del peor caso real en S2-T12; `prompt_eval_count` en las evals (el presupuesto por caracteres es aproximado) |
| Lectura privada nueva | Método único, sin solución ni semilla; DTO construidos campo a campo; escaneo de API |
| Cliente que aborta y turno guardado igualmente | Timeout del cliente de 75 s, mayor que los 60 s del servidor; la recarga muestra el estado real |
| Prompt injection residual | Datos delimitados + validador; evals S2-NFR-9 |
| Riesgo residual de `TurnConflict` (contrato mantenido por el director, 08/12/2026) | `append_turn` lanza `TurnConflict` si el índice del turno ya existe, y la API no tiene código propio para ese caso: acabaría en 500 `INTERNAL_ERROR` con el mensaje fijo de S1, sin sobrescribir ni perder el turno existente. Dentro del gate es inalcanzable, porque leer los turnos e insertar ocurre con el lock tomado; si ocurriera, la PK rechaza la inserción dentro de BEGIN IMMEDIATE. Solo podría darse con un segundo proceso o worker escribiendo en la misma base, fuera del despliegue aprobado (1 worker, D17). La respuesta del modelo de ese turno se descarta y el jugador puede reenviar. No se añade código de API |
