# Tareas — Spec 004 Slice 4: cuaderno, continuar e historial, niveles y pistas

- **Spec:** [`spec.md`](spec.md) · **Plan:** [`plan.md`](plan.md) · **Issue:** #42
- **Autor:** architect · **Aprobación:** director
- **Estado:** APROBADO con alcance reducido (10/12/2026) por el director (Q-1..Q-8 y
  S4-D-1..S4-D-12; plan, encabezado): **B1+B2 obligatorios**, implementados juntos en **un solo Issue, rama y PR**
  tras el merge de esta documentación; **B3 condicionado** al tiempo (punto de corte: 12/12);
  **B4 POSPUESTO** (sus tareas quedan como referencia, fuera de este slice). RF12 no queda completo
  y el agente Pistas es determinista (sin IA).
- **Nota (10/12/2026, Issue #48, rama `feat/slice-4-medium-level`):** B3 se inicia. El director
  aprobó las decisiones de B3 (plan §5, nota de cabecera). Se añade S4-T0′ (línea base de Fácil) y
  se revisan S4-T9..T13: `MAX_OTHERS = 3` / `MAX_SUSPECTS = 4` (corrección de S4-D-10), catálogo
  `medium_v1`, V-fa/V-dis, AC-38 y la lista de ediciones de pruebas de plan §5.6.
- **Nota (12/12/2026, Issue #50, rama `feat/slice-4-hard-level`):** B4 pasa a **condicionado**, con corte el
  13/12/2026 a las 12:00 (T16 en verde). Se sustituyen T14..T18 de referencia por S4-T0″, S4-T14..T18 y
  S4-T19′ (plan §6). Son **propuesta pendiente de aprobación del director**, junto con los textos de plan
  §6.2 y §6.5 y las ediciones de plan §6.8.
- **Nota de estado (12/12/2026, Issue #50, S4-T19′):** S4-T0″ y S4-T14..T18 **completadas**; S4-T16 en verde el
  12/12/2026, antes del corte (no hay aplazamiento; el punto 2 de los criterios de S4-T19′ no aplica). S4-T19′:
  puntos 1 y 3 cumplidos (documentación viva y hashes: Fácil y Medio intactos, Difícil fijado como
  `HARD_FACTS_SHA256`; evidencia en plan, nota de estado del 12/12/2026); punto 4 (`docs/ai-log.md`) a cargo del
  orquestador; punto 5 pendiente del reviewer. En la matriz, «B4 (cond.)» se lee como **B4 entregado**; AC-34b
  sigue «no ejecutado». **RF12 completo en implementación**; calidad con el modelo real no validada.

**Convenciones:**

- **Red → Green:** `qa-engineer` escribe la prueba y la ve fallar → el director la valida →
  `developer` implementa hasta verde → `reviewer` revisa con el diff y la salida real.
- Rutas: `be/` = `backend/`, `fe/` = `frontend/`. Tamaño: **P** (≤ 1 sesión) o **M** (1–2 sesiones).
  Sin dependencias nuevas. Todas las pruebas con `AI_PROVIDER=fake`.

## Tareas

| ID | Objetivo | Archivos | Depende de | Agentes | S4-AC | Verificación (Red → Green) | Tam. |
|---|---|---|---|---|---|---|---|
| **B1+B2 (obligatorios; un PR)** | | | | | | | |
| S4-T0 | Habilitadora: línea base | — | — | orquestador | — | Ver criterios de finalización | P |
| S4-T1 | `validate_note`; `levels.py` (`Level` ampliado, `LEVEL_RULES`, `IMPLEMENTED_LEVELS`) | `be/app/domain/{notes,levels}.py`, `models.py`, `be/tests/unit/{test_notes,test_levels}.py` | T0 | qa → developer → reviewer | 3, 21, 24b | Nota vacía, solo espacios, 501, `Cc`, `Cs`, bidi → `InvalidNote` sin texto; 500 con `\n` válida; límites 3/1/0; `IMPLEMENTED_LEVELS` = {Fácil}; Medio y Difícil no implementados | P |
| S4-T2 | Migración v4 (notas y pistas), triggers y lecturas públicas | `be/app/infra/schema_v4.sql`, `schema_sql.py`, `sqlite_repository.py`, `be/app/domain/ports.py`, `be/tests/integration/{test_notes_repository,test_hints_repository}.py`, `test_schema_sql.py`; edición de las pruebas de `user_version` 3 → 4 (`test_repository.py`, `test_interrogation_repository.py`, `test_accusation_repository.py`; derivada de S4-D-2) | T1 | qa → developer → reviewer | 1, 2, 4, 5, 8, 12, 14, 37 | v0..v3 → v4 con datos intactos; antiguas con `level='easy'`; notas por partida y en orden; editar/borrar solo esa nota; 51.ª → aborta; escrituras de notas y pistas en cerrada → `GameClosed`; `UPDATE`/`DELETE` de pistas → abortan; `list_games` en orden, con `level` y `created_at` y sin SQL de tablas privadas | M |
| S4-T3 | `NoteService` y `GameService.list_games` | `be/app/domain/note_service.py`, `game_service.py`, `be/tests/unit/{test_note_service,test_game_service}.py` | T2 | qa → developer → reviewer | 1, 2, 3, 4, 5, 6, 9, 13, 32 | Orden de errores (plan §3.2); 0 escrituras ante error; inexistente → `GameNotFound`; carrera en la nota 50 → una aceptada; lista con el gate tomado sin esperar; 0 llamadas al Fake; `caplog` sin texto; AST sin lecturas privadas ni gate | M |
| S4-T4 | `select_hint` puro y textos fijos (**no empieza hasta que el director revise los textos de plan §4.2**) | `be/app/domain/hints.py`, `be/tests/unit/test_hints.py` | T1 + revisión de textos | qa → developer → reviewer | 25, 26, 27 | Prioridad lugar → sospechoso → razonamiento; sin repetir claves; sin opciones → `None`; mismo progreso con dos soluciones → mismo tipo y objetivo; textos sin palabras clave del catálogo, horas, postura ni autoría; AST | M |
| S4-T5 | Repositorio de pistas y `HintService` | `be/app/infra/sqlite_repository.py`, `be/app/domain/{hint_service,ports}.py`, `be/tests/unit/test_hint_service.py` | T2, T4 | qa → developer → reviewer | 23, 24b, 25, 27, 28, 29, 30, 32 | Fácil: 3 distintas, la 4.ª → `HintLimitReached`; AC-24b con la tabla de reglas: límite de Difícil = 0 y una solicitud con ese límite (partida de prueba con nivel fijado en el repositorio, no creada por la API) → `HintLimitReached`; «sin pista útil» no escribe; cerrada → `GameClosed` y las usadas se leen; 2 concurrentes con 1 restante → 1; sin Fake ni gate | M |
| S4-T6 | API: notas, lista, pistas, `level` en el expediente, niveles desde `levels.py` (sin cambiar `LevelDto`) | `be/app/api/{routes,dto,errors}.py`, `be/app/main.py`, `be/tests/integration/{test_api_notes,test_api_games_list,test_api_hints,test_api_levels,test_api_no_private_data}.py`, `be/tests/architecture/test_imports.py`; edición de `GAME_KEYS` en `test_api.py:65-75,308` (añade `level`; derivada de S4-D-4/AC-37) | T3, T5 | qa → developer → reviewer | 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 21, 23, 28, 29, 30, 31, 32, 37 | Códigos y mensajes (plan §3.4, §4.4); lista: abiertas con `verdict`/`score` nulos; escaneo de solución y privados en todas las respuestas nuevas; base de S3 → lista y apertura; crear `medium` o `hard` → 422 `LEVEL_NOT_AVAILABLE` y valor desconocido → 422 `INVALID_LEVEL` (`test_api.py:47-49,213,711` intactas; ninguna partida Difícil se crea); dos POST de pista concurrentes → un 201; misma acusación con y sin pistas → misma puntuación; Fake: ningún request con texto de notas | M |
| S4-T7 | Interfaz: `GameList`, `NotesPanel`, `HintPanel`, `LevelSelector`, nivel y pistas en resultado | `fe/src/{api.ts,App.tsx}`, `fe/src/components/{GameList,NotesPanel,HintPanel,LevelSelector,CaseFileView,ResultView}.tsx`, `fe/tests/{GameList,NotesPanel,HintPanel,LevelSelector}.test.tsx` | T6 | qa → developer → reviewer | 1, 3, 5, 7, 9, 10, 11, 15, 23, 28, 29, 31, 33 | Lista y estado vacío; notas: añadir, editar, borrar, contador, texto conservado ante error, solo lectura si cerrada; pista: contador, oculta con límite 0, 409 → mensaje; selector: descripciones desde la constante `LEVEL_DESCRIPTIONS` del frontend, Fácil disponible, Medio y Difícil «Próximamente» deshabilitados; resultado y lista con pistas usadas | M |
| S4-T8 | E2E de B1+B2 | `fe/e2e/slice4.spec.ts` | T7 | qa | 10, 11, 12, 15, 23, 28, 33 | Partida con inspección, 2 turnos, 1 nota y 1 pista → recarga y apertura desde la lista lo restauran todo; cada acción persiste tras recargar; cerrada en solo lectura; DOM y red sin solución antes del cierre. **Cierra el PR de B1+B2** | P |
| **B3 Medio (Issue #48, rama `feat/slice-4-medium-level`, un PR). Decisiones de D-2, S2-R-5 y ediciones de plan §5.6 aprobadas por el director (10/12/2026); textos de plan §5.7 pendientes de revisión antes de S4-T9** | | | | | | | |
| S4-T0′ | Habilitadora: línea base de B3 sobre `main` (61adff3), antes de cualquier cambio | — (el hash se fija como constante en `be/tests/unit/test_facts_engine_medium.py` en T9) | T8 | orquestador | 18 | Ver criterios de finalización | P |
| S4-T9 | Modelo y catálogo para Medio | `be/app/domain/models.py`, `be/app/domain/catalogs/medium_v1.py` (nuevo; **`easy_v1.py` sin cambios**), `be/tests/unit/{test_models_levels,test_catalog_medium,test_facts_engine_medium}.py` | T0′ + revisión de §5.7 | qa → developer → reviewer | 16, 18 | `suspects: tuple[Suspect, ...]` con recuento por `LEVEL_RULES[level]` en `_check_integrity` (Fácil con 2 o 4 falla; Medio con 4 se construye); `test_models.py` y `test_coherence.py` sin editar y en verde; `Stance.NEUTRAL`, `EvidenceKind.DISTRACTOR`; `medium_v1`: `CATALOG_VERSION = "medium-v1"`, 5 distractoras y 4 secretos de §5.7, ids únicos, solo `{suspect}`/`{place}`, sin dígitos, palabras clave, autoría ni `EVIDENCE_TERMS_RE`, secretos ≤ 76; hash de Fácil de T0′ idéntico | P |
| S4-T10 | Validador por nivel (Medio): V-f, V-h, V-i′, V-dis, V-fa, V-q8 | `be/app/domain/coherence.py`, `be/tests/unit/test_coherence_levels.py` | T9 | qa → developer → reviewer | 16, 17, 35, 38 | Negativos (plan §5.3): 3 o 5 sospechosos; evasivo; incriminatoria extra; sin distractoras, distractora con hora, palabra clave, autoría, postura no neutral o plantilla ajena → V-dis; 0 o 2 mentirosos, mentiroso en la escena, intervalo ≠ exculpatoria, extremo = hora del robo → V-fa; exculpatoria del mentiroso en la escena o sin cubrir la ventana → V-ded; `V-q8` (centrada, 7 min, extremo = hora del robo → rechazo; 15 min → aceptada); `test_coherence.py` sin editar | M |
| S4-T11 | Motor: nivel Medio | `be/app/domain/facts_engine.py`, `be/tests/unit/test_facts_engine_medium.py`; edición aprobada de `test_facts_engine.py:225` (quitar `"medium"`); `:217` no se edita (Fácil conserva `facts-engine-2`; Medio guarda `facts-engine-3`) | T10 | qa → developer → reviewer | 16, 18, 35, 38 | 1.000 semillas: parámetros de §6, validador aprobado, `catalog_version = "medium-v1"`; 1 mentiroso con (a)–(d) de V-fa; textos de coartada y `authorized_facts[1]` con el lugar declarado; distractoras en A y B; aserción independiente de única solución (plan §5.3); desplazamiento de la coartada del culpable ≥ 15 min, ambos signos y ≥ 3 valores; punto medio del mentiroso con ambos signos y ≥ 3 valores; caso centrado no se persiste; determinismo (AC-18); hash de Fácil de T0′ idéntico | M |
| S4-T12 | Contratos, contexto y validadores con 4 sospechosos | `be/contracts/{suspect,accusation}.py`, `be/app/domain/interrogation.py`, `be/tests/unit/{test_suspect_context_medium,test_reply_validator_medium,test_feedback_validator,test_evaluator_input}.py`; ediciones aprobadas (plan §5.6) de `test_suspect_contract.py:350-356`, `test_gateway_suspect_reply.py:191,243-249,770`, `test_accusation_contract.py:376-383` | T11 | qa → developer → reviewer | 20, 36 | `MAX_OTHERS = 3` (4 falla), `MAX_SUSPECTS = 4` (5 falla); peor caso con 3 `others` dentro de `CONTEXT_BUDGET_CHARS` y `MAX_REQUEST_BYTES`; mentiroso: `whereabouts = None`, sin solución ni contexto de otros (Fake que registra); Fácil = D-2 de S2; S-6 del mentiroso: lugar declarado aceptado, lugar real con horas de la coartada → S-6; 1.ª respuesta del Fake aceptada por S-1..S-10 y F-n con 1.000 semillas de Medio | M |
| S4-T13 | Medio disponible y E2E | `be/app/domain/levels.py`, `fe/e2e/slice4-medium.spec.ts`, `be/tests/integration/{test_api_medium,test_api_hints}.py`; ediciones aprobadas (plan §5.6) de `test_levels.py:115-123`, `test_api.py:48,231`, `test_api_levels.py:21,42,86`, `test_api_no_private_data.py:234`, `test_api_no_private_data_s4.py:67`, `fe/e2e/slice1.spec.ts:158-160`, `fe/e2e/slice4.spec.ts:358-372` | T12 | qa → developer → reviewer | 15, 19a, 20, 24a | `MEDIUM` en `IMPLEMENTED_LEVELS`; `hard` sigue → 422 `LEVEL_NOT_AVAILABLE`; selector con Fácil y Medio, Difícil «Próximamente»; expediente con 4 sospechosos y nivel; escaneo sin solución ni privados de una partida Medio (sustituye a `medium` en las pruebas de 422); 1 pista y la 2.ª rechazada; acusación 40/30/30 con distractora citada no pertinente. **Cierra B3** | P |
| **B4 Difícil (Issue #50, rama `feat/slice-4-hard-level`, un PR; CONDICIONADO, corte 13/12/2026 12:00 con T16 en verde). Diseño: plan §6** | | | | | | | |
| S4-T0″ | Habilitadora: línea base de B4 sobre la rama, antes de cualquier cambio | — (constantes fijadas en T14/T17, ver criterios) | T13 (B3 integrado, `main` dd6a021) | orquestador | 18, 41 | Ver criterios de finalización | P |
| S4-T14 | Modelo, reglas y catálogo de Difícil (**no empieza hasta que el director revise los textos de plan §6.2**) | `be/app/domain/models.py` (`directness`), `be/app/domain/levels.py` (`LEVEL_RULES[HARD]`; **sin** tocar `IMPLEMENTED_LEVELS`), `be/app/domain/catalogs/hard_v1.py` (nuevo), `be/tests/unit/{test_catalog_hard,test_models_levels}.py`; ediciones de plan §6.8: `test_models.py:201-205`, `test_coherence.py:290` | T0″ + revisión de §6.2 | qa → developer → reviewer | 16, 18 | **Red esperado:** `hard_v1` no existe (`ImportError`); `directness="indirect"` rechazado; `LEVEL_RULES[HARD].evidence == 7` y `distractors == 0`. **Verde:** `indirect` válido y valor desconocido → `ValidationError`; caso Difícil de 5 sospechosos se construye y con 4 o 6 falla; `hard-v1`: 3 exculpatorias por oficio sin `{suspect}` ni «a {role}», 3 coartadas con `{companion}`, ids únicos; en los 4 escenarios ninguna forma de rol es subcadena de otra del mismo escenario y ningún nombre del catálogo es prefijo de palabra de otro (plan §6.2); `test_coherence_levels.py` sin editar y en verde; hashes de Fácil y Medio (T0″) idénticos | P |
| S4-T15 | Validador de Difícil: V-f (Difícil), V-i″, V-ind, V-t y genéricas (V-h, V-dis, V-fa, V-q8, V-k, V-ded) | `be/app/domain/coherence.py`, `be/tests/unit/test_coherence_hard.py` (nuevo; caso Difícil válido construido a mano) | T14 + confirmación de Q-9..Q-11 | qa → developer → reviewer | 17, 35 (Difícil) | **Red esperado:** el caso Difícil válido falla con V-f («easy or medium»), V-h (7 evidencias) y V-i. **Verde:** el válido pasa; **un negativo por cada rechazo de S4-AC-17** con su código: 4 o 6 sospechosos u oficios repetidos (V-f); evasivos ≠ 2 (V-f); 2/2/2/2 roto o pareja honesta separada (V-i); distractoras ≠ 1 o distractora que apunta, incrimina o exculpa (V-h/V-dis); indirectas ≠ 2, indirecta con nombre, rastro sin el rol del culpable o exculpatoria indirecta sobre el culpable (V-ind); mentirosos ≠ 2, mentiroso en la escena o con un extremo = hora del robo (V-fa); coartada sin acompañante, que se nombra a sí misma o nombra a un no sospechoso; honestos no mutuos o en lugares distintos; culpable o mentiroso en el mismo lugar que su acompañante (V-t); coartada centrada (V-q8); exculpatoria de un mentiroso en la escena (V-ded). `test_coherence.py` y `test_coherence_levels.py` sin cambios de resultado | M |
| S4-T16 | Motor de Difícil (`_generate_hard`, `facts-engine-4`). **Puerta del corte del 13/12 12:00** | `be/app/domain/facts_engine.py`, `be/tests/unit/test_facts_engine_hard.py` (nuevo); ediciones de plan §6.8: `test_facts_engine.py:225`, `test_facts_engine_medium.py:517-520` | T15 | qa → developer → reviewer | 16, 18, 35, 39, 40 | **Red esperado:** `generate(level=HARD)` → `ValueError`. **Verde, con 1.000 semillas:** parámetros de spec §6 (5/4/8, 2/2/2/2, 3+4+1, 2 indirectas, 2 evasivos, 2 mentirosos, 0 pistas); validador aprobado en todas; `engine_version="facts-engine-4"`, `catalog_version="hard-v1"`; **unicidad independiente del validador** (AC-39, plan §6.7: código propio sin importar `coherence`, sujetos identificados por el texto; compatibles == {culpable}; mentirosos descartados por su exculpatoria); estructura de acompañantes (AC-40 a–d, tolerancia ≤ 0,06); V-q8: desplazamiento ≥ 15 min, ambos signos y ≥ 3 valores; un caso centrado no se persiste; coartada ≤ 140 y hechos ≤ 120; determinismo (misma semilla, mismo caso). **Hashes de Fácil y Medio idénticos a T0″. Hash de Difícil:** el orquestador lo calcula en verde y se fija como `HARD_FACTS_SHA256` | M |
| S4-T17 | Contratos 4/5, prompt evasivo, agente y gateway; contexto y validadores con 5 sospechosos (**no empieza hasta que el director revise el prompt de plan §6.5**) | `be/contracts/{suspect,accusation}.py`, `be/app/agents/suspect_agent.py`, `be/gateway/server.py`, `be/gateway/prompts/suspect_reply.evasive.v1.md` (nuevo), `be/tests/unit/{test_suspect_context_hard,test_reply_validator_hard,test_gateway_suspect_reply_evasive,test_feedback_validator_hard}.py`; ediciones de plan §6.8: `test_suspect_contract.py:350-356`, `test_gateway_suspect_reply.py:187-254,770`, `test_accusation_contract.py:376-385`, `test_gateway_accusation_feedback.py:558` | T16 + revisión del prompt | qa → developer → reviewer | 20, 22, 41 | **Red esperado:** 4 `others` y 5 sospechosos → `ValidationError`; el prompt evasivo no existe; el request del evasivo lleva `suspect_reply.v3`. **Verde:** `MAX_OTHERS=4` (5 falla) y `MAX_SUSPECTS=5` (6 falla); **AC-41:** v3 con el SHA-256 de T0″ y el request del evasivo con `prompt_version` evasivo y su coartada (lugar, franja y acompañante); gateway (`MockTransport`, sin red) con el prompt evasivo para `cooperative=false` y v3 para Fácil, Medio y los cooperativos de Difícil; desajuste de `prompt_version` → `INVALID_REQUEST` sin HTTP; prompt evasivo + delimitadores ≤ 1.200; peor caso (4 `others`, coartada 140, hechos 120; v3 y evasivo) ≤ 11.088 caracteres y ≤ 16.384 bytes, con las 6 preguntas conservadas; **AC-22** (Fake que registra; evasivo, cooperativo, mentiroso y culpable) sin solución, sin el paradero del mentiroso y sin la coartada, el secreto o el paradero del acompañante; primera respuesta del Fake aceptada por S-1..S-10 para los 5 sospechosos en 1.000 semillas (S-3/S-6 con acompañante); F-n y `build_evaluator_input` con 5 sospechosos y 8 líneas de cronología; comprobaciones «verificar en T17» de plan §6.5 | M |
| S4-T18 | Difícil disponible, API y E2E | `be/app/domain/levels.py` (`IMPLEMENTED_LEVELS`), `be/tests/integration/test_api_hard.py` (nuevo), `fe/e2e/slice4-hard.spec.ts` (nuevo); ediciones de plan §6.8: `test_levels.py:115-123`, `test_api.py:49,231`, `test_api_levels.py:22,42,86,100`, `test_api_medium.py:161-166`, `test_api_no_private_data.py:234`, `test_api_no_private_data_s4.py:68`, `fe/e2e/slice1.spec.ts:159-160`, `fe/e2e/slice4.spec.ts:358-376` | T17 | qa → developer → reviewer | 15, 19b, 20, 21, 24c | **Red esperado:** `POST /api/games {"level":"hard"}` → 422 `LEVEL_NOT_AVAILABLE`. **Verde:** `HARD` en `IMPLEMENTED_LEVELS`; `GET /api/levels` con los tres disponibles; nivel simulado no implementado → 422 `LEVEL_NOT_AVAILABLE` y valor desconocido → `INVALID_LEVEL` (AC-21); expediente con 5 sospechosos, 4 lugares y el nivel, sin solución (AC-19b); escaneo sin solución ni privados de una partida Difícil; `POST` de pista → 409 `HINT_LIMIT_REACHED` y panel sin botón (AC-24c); acusación 40/30/30 con la distractora citada no pertinente (AC-20); E2E: selector con los tres niveles con descripción y ninguno «Próximamente», partida Difícil, interrogatorio con Fake y sin botón de pista. **Cierra B4** | P |
| **Cierre** | | | | | | | |
| S4-T19 | Habilitadora: documentación viva | `docs/specs/{architecture,data-model,api}.md` | T8 (y T13 si se entrega B3) | architect | 34a | Ver criterios de finalización | P |
| S4-T19′ | Habilitadora: cierre de B4 (documentación viva y registro) | `docs/specs/{architecture,data-model,api}.md`, `docs/specs/slice-4/{plan,tasks}.md` (estado), `docs/ai-log.md` (orquestador) | T18, o el aplazamiento formal | architect; orquestador (ai-log) | 34b | Ver criterios de finalización | P |

**Orden:** T0 → T1 → T2 → (T3 ∥ T4) → T5 → T6 → T7 → T8 [**un PR: B1+B2**] → T19 (B1+B2) → si hay
tiempo: T0′ → T9 → T10 → T11 → T12 → T13 [B3, Issue #48] → T19 (ampliación). **B4 (Issue #50, un PR):**
T0″ → T14 → T15 → T16 [**corte: 13/12/2026 12:00**] → T17 → T18 → T19′. La parte de prompt y gateway de
T17 puede prepararse en paralelo con T15–T16 si el director lo autoriza. Si T16 no está en verde al corte,
T17–T18 no se ejecutan, `HARD` queda fuera de `IMPLEMENTED_LEVELS` y T19′ registra el aplazamiento. Estimación
de B4: 1,5–2 días.

## Criterios de finalización de las tareas habilitadoras

**S4-T0**

1. Sin instalaciones; `pyproject.toml`, `package.json` y lockfiles sin cambios.
2. Línea base en verde y registrada: `pytest`, `ruff check`, `vitest run`, `tsc --noEmit`,
   `vite build`, `playwright test` (Fake).
3. Registrar un hash de los hechos de Fácil para las 1.000 semillas de S1 (regresión de B3).
4. Confirmar la lista exacta de pruebas existentes que se editan en B1+B2 (solo `user_version` y
   `GAME_KEYS` de `test_api.py:65-75,308`; plan §3.4) y que `test_api.py:47-49,213,711` siguen en
   verde sin editarse; listar las de plan §5.6 (B3) con su línea; confirmar que `TemplateRenderer`, `merge_narrative`, `NarrativeValidator`,
   `SuspectReplyValidator`, `FeedbackValidator` y `build_evaluator_input` no suponen 3 sospechosos.
5. `references/`, `experiments/` y `.env` sin cambios.

**S4-T0′ (10/12/2026, Issue #48)**

1. Sobre `main` 61adff3, antes de tocar el código: suite en verde (`pytest`, `ruff check`,
   `vitest run`, `tsc --noEmit`, `vite build`, `playwright test` con Fake), registrada.
2. Hash de regresión de Fácil:
   - Semillas: las mismas 1.000 del fixture `cases` de `test_facts_engine.py`; la lista exacta la
     confirma el qa.
   - Cálculo: SHA-256 de `"\n".join(case.model_dump_json())`, en orden de semilla (decisión
     definitiva del director, 10/12/2026: Fácil conserva `facts-engine-2`).
   - Incluye `catalog_version` (`"easy-v2"`) y `engine_version` (`"facts-engine-2"`) en todas.
   - Se registran el valor y la versión de Python (3.13). T9 lo fija como constante.
3. Confirmar si algún código depende de `catalog_version` o `engine_version` al leer (plan §5.1;
   «no verificado» hasta ahora).
4. Confirmar que las líneas de plan §5.6 siguen siendo las de `main` y que no hay otras pruebas que
   fijen Medio no disponible, `MAX_OTHERS = 2` o `MAX_SUSPECTS = 3`.
5. Sin instalaciones; `references/`, `experiments/` y `.env` sin cambios.

**S4-T0″ (12/12/2026, Issue #50)**

1. Sobre la rama `feat/slice-4-hard-level` (base `main` dd6a021), antes de tocar el código: suite en verde
   (`pytest`, `ruff check`, `vitest run`, `tsc --noEmit`, `vite build`, `playwright test` con Fake), registrada.
2. Hashes de regresión, con el mismo procedimiento de T0′ (semillas 0..999, SHA-256 de
   `"\n".join(case.model_dump_json())`, Python 3.13):
   - Fácil = `fdc034c23fad7442762a9ce18004f98611268633e55690d00ab5e5465d588406`.
   - Medio = `1efbbdd9f08672cc03ff6606355f74b43ebf0d4cdbcc91f1407bc92d3e7afe55`.
   - Si alguno no coincide, **se detiene** B4 y se informa al director.
   - El de Medio, que hoy no está fijado, se fija como `MEDIUM_FACTS_SHA256` en T14 (prueba nueva o
     constante nueva en `test_facts_engine_medium.py`; es una adición, no una edición).
3. SHA-256 de `be/gateway/prompts/suspect_reply.v3.md` (`Get-FileHash -Algorithm SHA256`), registrado. Se
   fija en T17 (AC-41) antes de crear el prompt evasivo.
4. Confirmar las líneas de plan §6.8 en la rama y que no hay otras pruebas que fijen: Difícil no
   disponible, `MAX_OTHERS = 3`, `MAX_SUSPECTS = 4`, `directness` solo `direct`, o `LEVEL_RULES[HARD]` con 7
   evidencias o 0 distractoras.
5. Sin instalaciones; `references/`, `experiments/` y `.env` sin cambios.

**S4-T19′ (12/12/2026, Issue #50)**

1. Si B4 se entregó:
   - `architecture.md`: motor `facts-engine-4`/`hard-v1`, validador de Difícil, prompt evasivo y selección en
     el gateway.
   - `api.md`: `MAX_OTHERS = 4`, `MAX_SUSPECTS = 5`, `GET /api/levels` con los tres disponibles.
   - `data-model.md`: `directness` admite `indirect` (dentro de `fact_json`, sin cambio de esquema).
   - Declarar RF12 completo **en implementación**, con AC-34b «no ejecutado».
2. Si B4 se aplazó: plan y tareas marcados «aplazado formalmente» con la hora del corte; rige spec §12.1.
3. Hash de Difícil fijado (si T16 llegó a verde) y hashes de Fácil y Medio intactos, con la evidencia.
4. El orquestador añade la entrada de `docs/ai-log.md` en la misma rama y PR.
5. El reviewer no informa discrepancias abiertas.

**S4-T19**

1. `architecture.md`: notas, lista, pistas deterministas, `levels.py` y Medio si se entregó;
   declarar que **RF12 está incompleto** y que el agente Pistas **no** usa IA.
2. `data-model.md` = esquemas v1..v4 columna a columna, triggers y reclasificación de `games.level` y
   `created_at`.
3. `api.md` = rutas, DTO y códigos implementados (`LEVEL_NOT_AVAILABLE` para niveles válidos no
   implementados e `INVALID_LEVEL` para valores desconocidos, como en S1; `LevelDto` sin cambios y
   `CaseFileDto` con `level`).
4. S4-AC-34a consta como «no ejecutado» (si se entregó B3) y S4-AC-34b como pospuesto.
5. El reviewer no informa discrepancias abiertas.

## Matriz S4-AC → T

Estado según spec §9.1: **B1**, **B2**, **B3 (cond.)** = condicionado, **B4 (posp.)** = pospuesto.

| AC | Estado | Tareas | AC | Estado | Tareas |
|---|---|---|---|---|---|
| 1 | B1 | T2, T3, T6, T7 | 24a | B3 (cond.) | T13 |
| 2 | B1 | T2, T3, T6 | 24b | B2 | T1, T5 |
| 3 | B1 | T1, T3, T6, T7 | 24c | B4 (cond.) | T18 |
| 4 | B1 | T2, T3, T6 | 25 | B2 | T4, T5 |
| 5 | B1 | T2, T3, T6, T7 | 26 | B2 | T4 |
| 6 | B1 | T3, T6 | 27 | B2 | T4, T5 |
| 7 | B1 | T6, T7 | 28 | B2 | T5, T6, T7, T8 |
| 8 | B1 | T2, T6 | 29 | B2 | T5, T6, T7 |
| 9 | B1 | T3, T6, T7 | 30 | B2 | T5, T6 |
| 10 | B1, B2 | T7, T8 | 31 | B2 | T6, T7 |
| 11 | B1 | T6, T7, T8 | 32 | B1, B2 | T3, T5, T6 |
| 12 | B1, B2 | T2, T6, T8 | 33 | B1, B2 | T7, T8 |
| 13 | B1 | T3, T6 | 34a | B3 (cond.) | T19 («no ejecutado») |
| 14 | B1 | T2, T6 | 34b | B4 (cond.) | T19′ («no ejecutado») |
| 15 | B1 (solo Fácil disponible); B3 (cond., añade Medio); B4 (cond., los tres) | T7, T8 (B1); T13 (B3); T18 (B4) | 35 | B3 (cond.); B4 (cond.) | T10, T11; T15, T16 |
| 16 | B3 (cond.); B4 (cond.) | T9, T10, T11; T14, T16 | 36 | B3 (cond.) | T12 |
| 17 | B3 (cond.); B4 (cond.) | T10; T15 | 37 | B1 | T2, T6 |
| 18 | B3 (cond.); B4 (cond.) | T0′, T9, T11; T0″, T14, T16 | 38 | B3 (cond.; 10/12/2026, Issue #48) | T10, T11 |
| 19a | B3 (cond.) | T13 | 39 | B4 (cond.) | T16 |
| 19b | B4 (cond.) | T18 | 40 | B4 (cond.) | T16 |
| 20 | B3 (cond.); B4 (cond.) | T12, T13; T17, T18 | 41 | B4 (cond.) | T0″, T17 |
| 21 | B1; B4 (adaptación con nivel simulado) | T1, T6; T18 | | | |
| 22 | B4 (cond.) | T17 | | | |
| 23 | B2 | T5, T6, T7, T8 | | | |

**Cobertura:** 100 % de los AC no pospuestos (38 de 42 IDs, contando los divididos y AC-38,
añadido el 10/12/2026, Issue #48).
- **B1+B2:** 28 AC con pruebas automatizadas, incluido AC-15 con solo Fácil disponible.
- **B3 (condicionado):** AC-15 (Medio), AC-16, AC-17, AC-18, AC-19a, AC-20, AC-24a, AC-35, AC-36 y
  AC-38 con pruebas; AC-34a solo con una evaluación autorizada aparte y hasta entonces «no ejecutado» (T19).
  Si B3 no se entrega, pasan a pospuestos (spec §12.1).
- ~~**Pospuestos (B4):** AC-19b, AC-22, AC-24c, AC-34b y la parte Difícil de AC-16, 17, 18 y 20.~~
  **B4 (condicionado, 12/12/2026, Issue #50):** AC-15 (variante B4), AC-19b, AC-21 (nivel simulado), AC-22,
  AC-24c, AC-39, AC-40, AC-41 y la parte Difícil de AC-16, 17, 18, 20 y 35 con pruebas (T0″, T14..T18);
  AC-34b «no ejecutado» (T19′). Si B4 se aplaza en el corte, vuelven a pospuestos (spec §12.1).