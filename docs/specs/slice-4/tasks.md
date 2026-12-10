# Tareas — Spec 004 Slice 4: cuaderno, continuar e historial, niveles y pistas

- **Spec:** [`spec.md`](spec.md) · **Plan:** [`plan.md`](plan.md) · **Issue:** #42
- **Autor:** architect · **Aprobación:** director
- **Estado:** APROBADO con alcance reducido (10/12/2026) por el director (Q-1..Q-8 y
  S4-D-1..S4-D-12; plan, encabezado): **B1+B2 obligatorios**, implementados juntos en **un solo Issue, rama y PR**
  tras el merge de esta documentación; **B3 condicionado** al tiempo (punto de corte: 12/12);
  **B4 POSPUESTO** (sus tareas quedan como referencia, fuera de este slice). RF12 no queda completo
  y el agente Pistas es determinista (sin IA).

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
| **B3 Medio (condicionado; otro Issue y PR). Antes de iniciarlo, el director debe aprobar las ediciones de pruebas de plan §5.6 y confirmar los cambios de D-2 y S2-R-5 de S2 (plan §5.4)** | | | | | | | |
| S4-T9 | Modelo y catálogo para Medio | `be/app/domain/models.py`, `catalogs/easy_v1.py`, `be/tests/unit/{test_models,test_facts_engine}.py` | T8 | qa → developer → reviewer | 18 | `suspects` variable; `Stance.NEUTRAL`, `EvidenceKind.DISTRACTOR`; tuplas nuevas sin horas ni palabras clave; Fácil idéntico a la línea base de T0 | P |
| S4-T10 | Validador por nivel (Medio), incluida `V-q8` | `be/app/domain/coherence.py`, `be/tests/unit/test_coherence_levels.py` | T9 | qa → developer → reviewer | 17, 35 | Negativos: 3 o 5 sospechosos, incriminatoria extra, sin distractoras, distractora con hora o palabra clave, sin coartada falsa, no deducible; `V-q8` según plan §5.3 (centrada, desplazada 7 min, extremo = hora del robo → rechazo; 15 min → aceptada); `test_coherence.py` sin editar | M |
| S4-T11 | Motor: nivel Medio | `be/app/domain/facts_engine.py`, `be/tests/unit/test_facts_engine_medium.py`; ediciones aprobadas de `test_facts_engine.py:217` (`facts-engine-3`) y `:225-228` (Medio sin `ValueError`) | T10 | qa → developer → reviewer | 16, 18, 35 | 1.000 semillas: parámetros de §6 y validador aprobado; desplazamiento de la coartada del culpable ≥ 15 min, con ambos signos y ≥ 3 valores; caso centrado no se persiste; determinismo; Fácil sin cambios | M |
| S4-T12 | Contratos, contexto y validadores con 4 sospechosos | `be/contracts/{suspect,accusation}.py`, `be/app/domain/interrogation.py`, `be/tests/unit/{test_suspect_context,test_reply_validator,test_feedback_validator,test_evaluator_input}.py`; ediciones aprobadas de las pruebas que fijan `MAX_OTHERS`/`MAX_SUSPECTS` | T11 | qa → developer → reviewer | 20, 36 | `MAX_OTHERS = 4`, `MAX_SUSPECTS = 5`; inocente mentiroso: sin paradero, solución ni contexto de otros (Fake que registra); Fácil = D-2 de S2; texto del Fake aceptado por S-n y F-n con 1.000 semillas de Medio | M |
| S4-T13 | Medio disponible y E2E | `be/app/domain/levels.py`, `fe/e2e/slice4-medium.spec.ts`, `be/tests/integration/{test_api_levels,test_api_hints}.py`; ediciones aprobadas de `test_api.py:47-49,213,711` (`medium` disponible) | T12 | qa → developer → reviewer | 15, 19a, 20, 24a | `MEDIUM` en `IMPLEMENTED_LEVELS`; selector con Fácil y Medio, Difícil «Próximamente»; expediente con 4 sospechosos y nivel; 1 pista y la 2.ª rechazada; acusación 40/30/30 sin solución antes del cierre. **Cierra B3** | P |
| **B4 Difícil (POSPUESTO; referencia, fuera de este slice)** | | | | | | | |
| S4-T14 | Modelo y catálogo de Difícil | `models.py`, `catalogs/easy_v1.py` | T13 | — | 18 (Difícil) | `directness` indirecta; `Testimony`; secretos extra; exculpatorias por oficio | P |
| S4-T15 | Validador de Difícil | `coherence.py` | T14 | — | 17 (Difícil) | `V-ind`, `V-ev`, `V-t`, ≥ 2 coartadas falsas | M |
| S4-T16 | Motor de Difícil | `facts_engine.py` | T15 | — | 16, 18 (Difícil) | 1.000 semillas y determinismo | M |
| S4-T17 | S-4 ampliada, prompt `suspect_reply.v4`, Fake evasivo | `reply_validator.py`, `gateway/prompts/suspect_reply.v4.md` | T16 | — | 22 | Horas de hechos propios; pin SHA-256; contexto del evasivo | M |
| S4-T18 | Difícil disponible y E2E | `levels.py`, `fe/e2e/slice4-hard.spec.ts` | T17 | — | 19b, 20 (Difícil), 24c | 5 sospechosos; sin botón de pista y POST → 409 | P |
| **Cierre** | | | | | | | |
| S4-T19 | Habilitadora: documentación viva | `docs/specs/{architecture,data-model,api}.md` | T8 (y T13 si se entrega B3) | architect | 34a | Ver criterios de finalización | P |

**Orden:** T0 → T1 → T2 → (T3 ∥ T4) → T5 → T6 → T7 → T8 [**un PR: B1+B2**] → T19 (B1+B2) → si hay
tiempo: T9 → T10 → T11 → T12 → T13 [B3] → T19 (ampliación). T14..T18 no se ejecutan en este slice.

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
| 3 | B1 | T1, T3, T6, T7 | 24c | B4 (posp.) | (T18) |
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
| 14 | B1 | T2, T6 | 34b | B4 (posp.) | — |
| 15 | B1 (solo Fácil disponible); B3 (cond., añade Medio) | T7, T8 (B1); T13 (B3) | 35 | B3 (cond.) | T10, T11 |
| 16 | B3 (cond.); Difícil posp. | T11; (T16) | 36 | B3 (cond.) | T12 |
| 17 | B3 (cond.); Difícil posp. | T10; (T15) | 37 | B1 | T2, T6 |
| 18 | B3 (cond.); Difícil posp. | T9, T11; (T14, T16) | | | |
| 19a | B3 (cond.) | T13 | | | |
| 19b | B4 (posp.) | (T18) | | | |
| 20 | B3 (cond.); Difícil posp. | T12, T13; (T18) | | | |
| 21 | B1 | T1, T6 | | | |
| 22 | B4 (posp.) | (T17) | | | |
| 23 | B2 | T5, T6, T7, T8 | | | |

**Cobertura:** 100 % de los AC no pospuestos (37 de 41 IDs, contando los divididos).
- **B1+B2:** 28 AC con pruebas automatizadas, incluido AC-15 con solo Fácil disponible.
- **B3 (condicionado):** AC-15 (Medio), AC-16, AC-17, AC-18, AC-19a, AC-20, AC-24a, AC-35 y AC-36 con
  pruebas; AC-34a solo con una evaluación autorizada aparte y hasta entonces «no ejecutado» (T19).
  Si B3 no se entrega, pasan a pospuestos (spec §12.1).
- **Pospuestos (B4):** AC-19b, AC-22, AC-24c, AC-34b y la parte Difícil de AC-16, 17, 18 y 20. Sus
  tareas entre paréntesis son solo de referencia.
