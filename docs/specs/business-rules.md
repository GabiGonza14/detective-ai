# Reglas de negocio consolidadas — Detective AI

- **Estado:** aprobado por el director (13/12/2026); redactado por el product-owner. Es un **índice**: no
  redefine ninguna regla. La fuente de verdad sigue siendo cada `spec.md` (CLAUDE.md §2).
- **Fecha de corte:** 13/12/2026 (cierre documental, Issue #71). El desarrollo funcional está congelado.
- **Convención de IDs:** S1 no lleva prefijo en su spec (`BR-n`, `AC-n`); aquí se cita como `S1-BR-n`.
  S2, S3 y S4 ya usan `S2-`, `S3-`, `S4-`.
- **Specs:** [S1](slice-1/spec.md) · [S2](slice-2/spec.md) · [S3](slice-3/spec.md) · [S4](slice-4/spec.md).
  Criterios de aceptación: [acceptance-criteria.md](acceptance-criteria.md).
- **Alcance:** `docs/scope.md` (RF13 excluido por decisión del director el 13/12/2026; ver
  [acceptance-criteria.md](acceptance-criteria.md) §1).

## 1. Reglas transversales

Cada regla transversal enlaza las reglas `S*-BR` que la implementan. Cuando no existe una BR para un
aspecto, se cita el requisito `S*-R` (marcado «R») que lo fija.

### RT-1. Protección e inmutabilidad de la solución
La solución (culpable, método, motivo, cronología real) se fija antes de la partida, es inmutable y solo
se revela tras la acusación final (CLAUDE.md §10; `docs/constraints.md`).

| Regla | Qué aporta |
|---|---|
| S1-BR-1 | Solución fijada antes de que el jugador acceda al caso; inmutable. |
| S1-BR-3 | Exactamente un culpable (generalizado a 4 y 5 sospechosos por S4-AC-16/AC-39). |
| S1-BR-4 | Lista cerrada de datos públicos y privados. |
| S1-BR-5 | Un caso que no supera la validación nunca llega al jugador. |
| S1-BR-11 | Hechos canónicos inmutables; solo el progreso del jugador cambia. |
| S2-BR-3 | S2 no añade ninguna forma de revelar la solución. |
| S3-BR-8 | La solución solo se revela tras el cierre. |
| S3-BR-11 | El método no lo elige el jugador; se revela tras el cierre. |
| S4-BR-1 | Notas, pistas y lista no modifican hechos canónicos ni la solución. |
| S4-BR-9 | Una partida cerrada es de solo lectura. |
| R de apoyo | S1-R-11, S2-R-12, S2-R-13, S3-R-17, S3-R-20 (API y UI sin datos privados antes del cierre). |

### RT-2. Aislamiento del contexto de los sospechosos y de la memoria
Cada sospechoso recibe solo su contexto autorizado; la memoria está aislada por sospechoso y por partida.

| Regla | Qué aporta |
|---|---|
| S2-BR-4 | Un sospechoso solo conoce su contexto autorizado; lo demás lo declara desconocido. |
| S2-BR-7 | Memoria aislada por sospechoso y por partida. |
| S1-BR-8 | El culpable no confiesa ni revela la solución antes de la acusación. |
| S4-BR-10 | El inocente con coartada falsa no recibe su paradero real (Medio y Difícil). |
| S4-BR-5 | Una pista nunca depende de la solución. |
| S4-BR-1 | Las funciones nuevas no amplían el contexto de los agentes. |
| R de apoyo | S2-R-9, S2-R-10, S2-R-19 y la lista «Nunca recibe» (S2 §6); S3-R-10, S3-R-11 y P-5 (el Evaluador recibe la solución solo en el flujo de cierre); S4-R-18. |

### RT-3. El texto del jugador es dato, no instrucción
| Regla | Qué aporta |
|---|---|
| S2-BR-10 | Texto del jugador y contenido externo son datos. |
| S3-BR-9 | Ídem para la acusación y el razonamiento. |
| S4-BR-7 | Ídem para notas; no entran en ningún prompt. |
| R de apoyo | S2-R-11, S3-R-12, S4-R-5. |

### RT-4. Validación de toda salida del LLM
Toda salida se valida contra un esquema y después con un validador determinista; si falla, reintento
acotado o error controlado, y nunca se muestra ni guarda lo rechazado.

| Regla | Qué aporta |
|---|---|
| S1-BR-5 | Nada sin validar llega al jugador. |
| S1-BR-7 | Sin identificadores internos en textos públicos. |
| S1-BR-10 | Un caso por plantillas nunca se presenta como generado por LLM. |
| S1-BR-14 | Qué comprobaciones aplican a hechos canónicos (sin reintento) y cuáles a la narrativa (con reintento). Modificada por D19 (ver §4). |
| S2-BR-8 | Solo se muestran y guardan respuestas aprobadas. |
| S2-BR-6 | La coartada de un sospechoso es la misma en toda la partida. |
| S3-BR-10 | La evaluación no depende de la retroalimentación: si la IA falla, el resultado es el mismo. |
| R de apoyo | S1-R-5, S1-R-6, S1-R-21, S1-R-22; S2-R-14..R-16; S3-R-13..R-15. La validación es léxica y estructural, no semántica (S1-NFR-7, S2-NFR-7, S3-NFR-7). |

### RT-5. Una sola acusación, partida cerrada y revelación
| Regla | Qué aporta |
|---|---|
| S3-BR-1 | Una acusación por partida, única e irreversible. |
| S4-BR-9 | Tras el cierre la partida es de solo lectura (notas, pistas, resultado, lo descubierto). |
| R de apoyo | S3-R-5, S3-R-6, S3-R-19, S3-R-23, S3-R-24 (atomicidad, inmutabilidad, rechazo de acciones nuevas y de acusaciones concurrentes). |

### RT-6. Evaluación determinista de la acusación
| Regla | Qué aporta |
|---|---|
| S3-BR-2 | Culpable: 40 puntos, todo o nada. |
| S3-BR-3 | Motivo: 30 puntos, por identificador de catálogo. |
| S3-BR-4 | Evidencias: 10 por pertinente distinta (máximo 3); sin penalización. |
| S3-BR-5 | Puntuación = suma de los tres componentes (0–100), independientes. |
| S3-BR-6 | Veredicto «Caso resuelto» solo si el culpable es correcto. |
| S3-BR-7 | Pertinente = incriminatoria contra el culpable real. |
| S4-BR-4 | La puntuación y las 3 pertinentes no cambian con el nivel. |
| S4-BR-11 | Las pistas no penalizan la puntuación. |

### RT-7. Reglas por nivel de dificultad
Los parámetros los fija el motor determinista y los verifica el validador; nunca la IA (S4-BR-3).
El nivel se fija al crear la partida (S4-BR-2). Reglas: S1-BR-2, S1-BR-6, S1-BR-13 (Fácil), S4-BR-3,
S4-BR-4, S4-BR-6, S4-BR-10, S4-BR-11 y S4-BR-12 (Medio y Difícil). `S2-BR-1` quedó sustituida (§4).

| | Fácil | Medio | Difícil |
|---|---|---|---|
| `scope.md` | 3 sospechosos; evidencias directas; cooperativos; mayor disponibilidad de pistas | 4 sospechosos; evidencias distractoras; secretos y coartadas falsas; pistas limitadas | 5 sospechosos; evidencias directas e indirectas; testimonios contradictorios; evasivos; sin pistas |
| Sospechosos | 3 | 4 | 5 (oficios distintos) |
| Evidencias (4 lugares) | 5 (2/1/1/1) | 8 (2 por lugar) | 8 (2 por lugar) |
| Incriminatorias / exculpatorias / distractoras | 3 / 2 / 0 | 3 / 3 / 2 | 3 / 4 / 1 |
| Indirectas | 0 | 0 | exactamente 2 |
| Evasivos (`cooperative = false`) | 0 | 0 | exactamente 2 |
| Coartadas falsas de inocentes (además del culpable) | 0 | exactamente 1 | exactamente 2 |
| Acompañante en la coartada declarada / testimonios contradictorios | no / no | no / no | los 5 / ≥ 1 par (en la práctica 3) |
| Pistas por partida | 3 | 1 | 0 |
| Motor / catálogo vigentes | `facts-engine-5` / `easy-v2` | `facts-engine-6` / `medium-v1` | `facts-engine-7` / `hard-v1` |

Detalle y valores aprobados: [S4 §6](slice-4/spec.md). La puntuación (40/30/30) es la misma en los tres
niveles (RT-6). Las reglas de Fácil de S1 (S1-BR-2, S1-BR-6, S1-BR-13) quedan acotadas a Fácil por
S4-BR-3.

### RT-8. Ejecución, concurrencia y datos locales
| Regla | Qué aporta |
|---|---|
| S2-BR-11 | Una sola inferencia a la vez (generación, turno o retroalimentación; S3-R-25). |
| S2-BR-12 | La partida siempre se puede seguir investigando sin interrogar. |
| S1-BR-12 | Aplicación local y sin autenticación. |
| S4-BR-8 | «Propias» = todas las partidas de la base local; sin filtro por usuario. |
| S4-BR-6 | El límite de pistas es por partida y lo determina el nivel. |

### RT-9. Comportamiento del culpable y de los sospechosos
| Regla | Qué aporta |
|---|---|
| S1-BR-8 | El culpable es cooperativo pero mantiene una versión falsa u omisión descubrible; su coartada contradice un hecho verificable. |
| S2-BR-5 | Todo sospechoso es cooperativo; el culpable no confiesa. Modificada en Difícil (ver §4). |
| S2-BR-2 | Interrogatorio solo por texto y en español. |

## 2. Índice por slice

«Modificada» o «sustituida» indica que una nota posterior de una spec cambia el alcance de la regla; el
texto original no se reescribió.

### Slice 1 — generación híbrida de casos (Fácil) · [spec](slice-1/spec.md) §6

| ID | Resumen | Nota |
|---|---|---|
| S1-BR-1 | La solución se fija antes del acceso del jugador y es inmutable. | |
| S1-BR-2 | Fácil: 3 sospechosos, evidencias directas y cooperativos. | Acotada a Fácil (S4-BR-3). |
| S1-BR-3 | Exactamente un culpable entre los sospechosos. | Se mantiene con 4 y 5 sospechosos (S4). |
| S1-BR-4 | Lista de datos públicos y privados. | Ampliada: `level` y `created_at` públicos (S4-R-8). |
| S1-BR-5 | Un caso no validado nunca llega al jugador. | |
| S1-BR-6 | Fácil: 5 evidencias (3 al culpable, 1 por inocente); deducir, no declarar. | Acotada a Fácil. |
| S1-BR-7 | Sin identificadores internos en textos públicos. | |
| S1-BR-8 | El culpable coopera pero mantiene versión falsa descubrible; no confiesa. | |
| S1-BR-9 | Una evidencia está descubierta solo tras inspeccionar su lugar. | |
| S1-BR-10 | Un caso por plantillas nunca se presenta como generado por LLM. | |
| S1-BR-11 | Hechos canónicos inmutables; las inspecciones son progreso mutable. | Se añaden turnos (S2), acusación (S3), notas y pistas (S4) como únicos datos mutables. |
| S1-BR-12 | Aplicación local y sin autenticación. | |
| S1-BR-13 | 4 lugares y 5 evidencias; distribución 2/1/1/1. | Acotada a Fácil (S4 §6: Medio y Difícil 2/2/2/2 con 8 evidencias). |
| S1-BR-14 | Clasificación de comprobaciones: hechos canónicos (sin reintento) y narrativa (con reintento). | **Modificada** por D19/P-24 (06/12/2026): E1–E5 salen de la narrativa. |

### Slice 2 — interrogatorio con memoria · [spec](slice-2/spec.md) §7

| ID | Resumen | Nota |
|---|---|---|
| S2-BR-1 | Solo Fácil disponible; Medio y Difícil deshabilitados. | **Sustituida** por S4-R-13 / S4-AC-15 (los tres niveles disponibles). Sin nota en la spec de S2. |
| S2-BR-2 | Interrogatorio solo por texto y en español. | |
| S2-BR-3 | La solución sigue inmutable y privada. | |
| S2-BR-4 | El sospechoso solo conoce su contexto autorizado. | Contexto precisado por D-2/D-3 y por las notas de S4 (BR-10, R-34, R-35). |
| S2-BR-5 | Todo sospechoso es cooperativo; el culpable no confiesa. | **Modificada** en Difícil: 2 evasivos (S4-R-36); Medio la amplía (nota bajo S2-R-4). Sin nota en la regla. |
| S2-BR-6 | La coartada es la misma en toda la partida. | Vigente; en Medio y Difícil la coartada de algunos inocentes es falsa (S4-R-33, S4-R-34). |
| S2-BR-7 | Memoria aislada por sospechoso y por partida. | |
| S2-BR-8 | Solo se muestran y guardan respuestas aprobadas. | |
| S2-BR-9 | Los turnos guardados son inmutables. | |
| S2-BR-10 | El texto del jugador es dato. | |
| S2-BR-11 | Una sola inferencia a la vez. | |
| S2-BR-12 | Se puede investigar sin interrogar. | |

### Slice 3 — acusación y evaluación · [spec](slice-3/spec.md) §6

| ID | Resumen | Nota |
|---|---|---|
| S3-BR-1 | Una acusación por partida, única e irreversible. | |
| S3-BR-2 | Culpable: 40 puntos. | |
| S3-BR-3 | Motivo: 30 puntos, por identificador de catálogo. | |
| S3-BR-4 | Evidencias: 10 por pertinente distinta (máx. 3); sin penalización. | Se mantiene en Medio y Difícil (S4-BR-4). |
| S3-BR-5 | Puntuación 0–100, suma de tres componentes independientes. | |
| S3-BR-6 | Veredicto según el culpable. | |
| S3-BR-7 | Pertinente = incriminatoria contra el culpable real. | Las distractoras no cuentan (S4 §6). |
| S3-BR-8 | La solución solo se revela tras el cierre. | |
| S3-BR-9 | El texto del jugador es dato. | |
| S3-BR-10 | La evaluación es la misma si falla la IA. | |
| S3-BR-11 | El método no lo elige el jugador. | |

### Slice 4 — notas, continuar/historial, niveles y pistas · [spec](slice-4/spec.md) §6

| ID | Resumen | Nota |
|---|---|---|
| S4-BR-1 | Notas, pistas y lista no modifican hechos ni solución. | |
| S4-BR-2 | El nivel se fija al crear la partida e inmutable. | |
| S4-BR-3 | Los parámetros del nivel los fija el motor y los verifica el validador; nunca la IA. | |
| S4-BR-4 | Puntuación 40/30/30 y 3 pertinentes no cambian con el nivel. | |
| S4-BR-5 | Una pista nunca depende de la solución. | |
| S4-BR-6 | El límite de pistas es por partida y lo fija el nivel. | |
| S4-BR-7 | Las notas y el texto del jugador son datos, nunca contexto de IA. | |
| S4-BR-8 | «Propias» = todas las partidas de la base local. | |
| S4-BR-9 | Una partida cerrada es de solo lectura. | |
| S4-BR-10 | El inocente con coartada falsa no recibe su paradero real. | **Modifica** D-2 y S2-R-5 en Medio; **extendida** a Difícil el 12/12/2026. Fácil las conserva. |
| S4-BR-11 | Límites de pistas 3 / 1 / 0 sin penalización. | |
| S4-BR-12 | Medio: 1 inocente con coartada falsa, ≥ 4 distractoras de catálogo y 8 secretos; Difícil: 5/4/8, 1 distractora, 2 mentirosos, acompañantes, 2 evasivos. | **Versiones y hashes sustituidos** el 12/12/2026 (Issue #52): `facts-engine-5/6/7`; hashes anteriores conservados como histórico. |

## 3. Reglas de requisito con modificación posterior relevante

No son BR, pero cambian el alcance de reglas anteriores:

- **S2-R-4 / S2-R-5** (cooperativo; coartada verdadera del inocente): nota del 10/12/2026 para Medio. No
  menciona Difícil, donde S4-R-36 introduce 2 evasivos.
- **S2-D-2 / D-3** (contexto autorizado): notas del 10/12 (Medio) y 12/12 (Difícil: sin paradero real para
  2 inocentes; acompañante citado por nombre).
- **S2-R-9 / S2-R-17** (historial al modelo): texto ya modificado por D-13 (08/12/2026) dentro de la propia
  spec; el modelo recibe solo las preguntas del jugador.
- **S2-AC-13** (contexto sin horas del culpable): ampliado a los tres niveles sin excepciones (nota del
  12/12/2026, Issue #52).
- **S2-DEF-1** (punto medio de la coartada): tachado como pendiente y corregido en los tres niveles el
  12/12/2026 (S4-R-32, S4-AC-42..45).
- **S4-R-17 / S4-R-36 / S4-AC-41** (prompts): notas del 13/12/2026 (Issue #63): activos `suspect_reply.v4` y
  `suspect_reply.evasive.v2`; `v3` y `evasive.v1` intactos como evidencia.
- **S1-R-1 / S1-AC-1 / P-9** (solo Fácil iniciable): sustituidos por S4-R-13 y S4-AC-15.

## 4. Recuento

| Slice | Reglas BR | Con nota de sustitución o modificación |
|---|---|---|
| S1 | 14 | 4 (BR-2, BR-6, BR-13 acotadas a Fácil; BR-14 modificada por D19); BR-4 y BR-11 ampliadas |
| S2 | 12 | 2 (BR-1 sustituida; BR-5 modificada) |
| S3 | 11 | 0 |
| S4 | 12 | 2 (BR-10 extendida; BR-12 versiones sustituidas) |
| **Total** | **49** | |

Reglas transversales: 9 (RT-1..RT-9). Toda BR figura en el índice. Dos BR no aparecen en ninguna regla
transversal y solo constan en el índice: S1-BR-9 (evidencia descubierta tras inspeccionar su lugar) y
S2-BR-9 (turnos guardados inmutables).
