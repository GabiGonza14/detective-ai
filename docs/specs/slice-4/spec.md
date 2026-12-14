# Spec 004 — Slice 4: cuaderno, continuar e historial, niveles y pistas

- **Estado final (13/12/2026, Issue #71):** integrada en `main`. Las líneas de
  estado de este documento (preguntas abiertas, «pendiente», «no ejecutado»,
  niveles disponibles) son históricas. El estado vigente de cada criterio está en
  [`../acceptance-criteria.md`](../acceptance-criteria.md) y prevalece.
- **Estado:** APROBADA con alcance reducido (10/12/2026). B1 y B2 obligatorios; B3 (Medio)
  condicionado al tiempo; ~~B4 (Difícil) pospuesto~~ (B4: ver nota del 12/12/2026 más abajo). Q-1..Q-8 resueltas en §11.
- **RF trazados:** RF07, RF10, RF11, RF12, RF14 (apoyo ya implementado: RF03, RF04, RF06, RF08, RF09)
- **Issue:** #42 · **Rama:** `docs/slice-4-spec`
- **B3 (Medio), 10/12/2026:** B3 se inicia con el Issue #48 (rama `feat/slice-4-medium-level`). Las
  decisiones S4-B3 del director (10/12/2026) se reflejan en S4-R-33, S4-BR-10, S4-BR-12, S4-AC-15..AC-17,
  S4-AC-36, S4-AC-38, §3, §6, §13 y en las notas de `slice-2/spec.md`. El estado «APROBADA» no cambia,
  pero estos cambios quedan **pendientes de aprobación final del director** antes de implementar.
- **B4 (Difícil), 12/12/2026:** B4 deja de estar pospuesto y pasa a **condicionado al tiempo** (Issue #50, rama
  `feat/slice-4-hard-level`, decisiones DEFINITIVAS del director del 12/12/2026). Se reflejan en S4-R-13..R-19,
  S4-R-22, S4-R-32, los requisitos nuevos S4-R-34, S4-R-35 y S4-R-36, S4-BR-10, S4-BR-12, S4-NFR-6,
  S4-AC-15..AC-22, S4-AC-24c, S4-AC-34b, los AC nuevos S4-AC-39..AC-41, §3, §5.6, §6, §8, §9.1, §10, §11 (Q-9..Q-11),
  §12, §12.1, §13, §14, §15 y en las notas de `slice-2/spec.md` (bajo D-2 y D-3). **Corte de seguridad: 13/12/2026 12:00**;
  si T16 no está en verde, B4 se aplaza formalmente y Difícil sigue deshabilitado («Próximamente»). Lo que cambia se
  marca con nota y el valor anterior se conserva tachado; los valores de la tabla aprobada el 10/12 (§6, Difícil)
  quedan sustituidos. Estos cambios quedan **pendientes de aprobación final del director** antes de implementar.
- **Cierre técnico, 12/12/2026 (Issue #52, rama `fix/temporal-alibi-clues`, decisiones aprobadas por el
  director):** mismo mecanismo de franja declarada para todos los sospechosos de los tres niveles, V-q8 en Fácil,
  AC-13 en los tres niveles y versiones `facts-engine-5` (Fácil), `facts-engine-6` (Medio) y `facts-engine-7`
  (Difícil). Se reflejan en S4-R-14, S4-R-16, S4-R-32, S4-BR-12, S4-AC-18 y los AC nuevos S4-AC-42..AC-45. Las
  versiones y hashes anteriores se conservan tachados como «sustituidos».
- **Fecha:** 10/12/2026 (última actualización: 12/12/2026)
- **Autor:** product-owner (borrador) · **Aprobación:** director
- **Convención de IDs:** prefijo `S4-` (`S4-HU-n`, `S4-R-n`, `S4-BR-n`, `S4-NFR-n`, `S4-AC-n`).
  Las preguntas son `Q-n`. Los IDs de S1, S2 y S3 se citan tal cual cuando se reutilizan.
- **Prioridades del director:** reutilizar la infraestructura existente, evitar la
  sobreingeniería y presentar una propuesta concisa.
- **Nota de plazo:** presentación el 14/12/2026; entrega el 16/12/2026 antes de las 17:30.
  Por eso §12 define bloques que el director aprueba o recorta por separado.

## 1. Objetivo y valor para el Outcome

Completar el ciclo de juego con cinco capacidades: registrar notas (RF07), retomar y consultar
investigaciones (RF10, RF11), elegir entre tres niveles de dificultad (RF12) y pedir pistas
limitadas por nivel (RF14). Cubre el criterio de éxito de `scope.md` («seleccionar un nivel de
dificultad, iniciar una investigación…») y la rejugabilidad del problema de `outcome.md`.

Hallazgo que acota el slice: **la persistencia ya guarda cada cambio y la partida se reabre por
URL** (R-14 de S1). RF10 no exige un nuevo almacenamiento: lo que falta es **poder encontrar y
retomar** una partida sin conocer su URL (la lista de RF11) y restaurar también lo nuevo (notas y
pistas).

### 1.1 Alcance aprobado y declaraciones (10/12/2026)

- **RF12 NO queda completo en este slice.** Como mucho se entrega Medio (B3, condicionado). ~~Difícil
  (B4) queda pospuesto;~~ ver «Requisitos pospuestos» en §12.1. (12/12/2026, Issue #50, decisión del director:
  B4 pasa a condicionado, con corte de seguridad el 13/12/2026 a las 12:00. Si B4 se entrega, RF12 queda
  completo en implementación, con las evals de modelo real «no ejecutadas»; si se aplaza formalmente, RF12
  sigue incompleto como se declaró el 10/12.)
- El «agente Pistas» de CLAUDE.md §3B se implementa como **componente determinista**. La redacción
  por IA (Q-5 B) **no** se implementa y queda como mejora futura. No existe agente Hint con IA.
- Límites de pistas 3 / 1 / 0, sin penalización en la puntuación. La regla de Difícil (0 pistas) es
  verificable con la tabla de §6 aunque Difícil no esté disponible.
- Los requisitos y AC que dependen de B3 o B4 **no se borran**: llevan marca de estado (§5.6, §9).

## 2. Actores

- Jugador (único usuario; sin autenticación, BR-12 de S1).
- Director (aprueba la spec y resuelve §11).
- Motor determinista de casos y validador de coherencia (componentes de dominio, no agentes).
- Agente Pistas (CLAUDE.md §3B): en este slice se implementa como **componente determinista** (Q-5 A).

## 3. Glosario

| Término | Definición |
|---|---|
| Nota | Texto libre del jugador asociado a una partida. Es progreso del jugador, no un hecho canónico. |
| Investigación «propia» | En esta instalación local de un solo jugador, toda partida guardada en su base de datos. No hay cuentas ni filtro por usuario (S4-BR-8). |
| Historial | Lista de las investigaciones guardadas, con estado y resultado. |
| Estado | «En curso» (sin acusación) o «Cerrada» (con acusación, S3). |
| Nivel | Fácil, Medio o Difícil; fijado al crear la partida e inmutable. Define los parámetros de §6. |
| Pista | Ayuda breve que orienta la investigación sin revelar la solución. Se pide a demanda y tiene límite por nivel. |
| Evidencia distractora | Evidencia que no incrimina ni exculpa a nadie respecto al robo (Medio). |
| Evidencia indirecta | Evidencia que solo permite vincular a un sospechoso al combinarla con otra evidencia o testimonio (Difícil). **Precisado (12/12/2026, Issue #50, decisión del director):** evidencia que identifica a un sospechoso **por su oficio** (su rol público en el expediente; ver Q-11), sin nombrarlo ni dar ningún otro identificador. En Difícil hay **exactamente 2**: (a) la incriminatoria indirecta, el rastro del método, que identifica al culpable por su oficio; (b) una exculpatoria que identifica por su oficio a un inocente. Ninguna nombra a su sujeto. Los oficios de los 5 sospechosos son distintos, por lo que la identificación es inequívoca. |
| Coartada falsa | Coartada declarada que contradice un hecho verificable del caso. El culpable siempre la tiene (BR-8 de S1). En Medio (B3), **además** del culpable, exactamente un sospechoso inocente la tiene; esa coartada falsa del inocente es distinta de la del culpable (S4-R-33). (10/12/2026, Issue #48, decisión del director) En Difícil (B4), **además** del culpable, **exactamente dos** sospechosos inocentes la tienen, con las reglas de Medio (S4-R-34). (12/12/2026, Issue #50, decisión del director) |
| Ventana exculpatoria | Intervalo horario en que la evidencia exculpatoria de un inocente lo sitúa fuera de la escena del crimen. Abarca toda la ventana del robo. |
| Sospechoso evasivo | Sospechoso con `cooperative = false`: responde con vaguedad dentro de su contexto autorizado. **Precisado (12/12/2026, Issue #50, decisión del director):** solo existe en Difícil, donde hay **exactamente 2**, sorteados con independencia de la culpabilidad. Es reservado y breve, pero **da su coartada declarada cuando se le pregunta por ella**. Usa el prompt independiente `suspect_reply.evasive.v1` (S4-R-36). **Nota (13/12/2026, Issue #63):** el prompt activo de los evasivos pasa a `suspect_reply.evasive.v2`; `evasive.v1` queda intacto como evidencia. |
| Testimonio contradictorio | Declaración de un sospechoso que contradice la coartada declarada de otro, verificable por código con los hechos canónicos. **Precisado (12/12/2026, Issue #50, decisión del director):** en Difícil, la coartada declarada de un sospechoso (culpable o inocente mentiroso) nombra a un acompañante y declara un **lugar distinto** del que ese acompañante declara de sí mismo; así, la declaración queda contradicha por la del acompañante. Es un **par contradictorio** (en la práctica 3 en cada caso Difícil, S4-R-35). La comparación es solo por el lugar declarado, sin horas, y por código con los hechos canónicos; el texto de cada sospechoso es únicamente el de su propia coartada declarada. |
| Acompañante | (12/12/2026, Issue #50) Otro sospechoso, citado por su **nombre público**, que un sospechoso nombra en su propia coartada declarada. En Difícil lo nombran los 5 sospechosos. Ese nombre ya lo recibe en `others` (D-3 de S2); citarlo no es opinar de él ni da acceso a su contexto privado (S4-R-35). |
| Error controlado | Mensaje genérico y fijo, sin datos internos (S1 a S3). |

## 4. Historias de usuario

| ID | Historia | RF |
|---|---|---|
| S4-HU-1 | Como jugador, quiero anotar mis hipótesis durante la investigación, para no depender de la memoria. | RF07 |
| S4-HU-2 | Como jugador, quiero ver mis investigaciones anteriores y retomar una, para continuar donde lo dejé. | RF10, RF11 |
| S4-HU-3 | Como jugador, quiero elegir Fácil, Medio o Difícil, para ajustar el reto a mi nivel. | RF12 |
| S4-HU-4 | Como jugador, quiero pedir una pista limitada cuando estoy atascado, para avanzar sin que me regalen la solución. | RF14 |
| S4-HU-5 | Como director, quiero que ninguna función nueva exponga la solución ni amplíe el contexto de los agentes. | RF07, RF11, RF14 |

## 5. Requisitos (EARS)

> Nota (10/12/2026, rediseño noir, Issue #46): por decisión del director, la lista de investigaciones se trasladó de la pantalla inicial a la página `/archive`. S4-R-7, S4-R-31, S4-AC-7 y S4-AC-9 se actualizaron en consecuencia; la API no cambia.

### 5.1 Cuaderno de notas (RF07)

| ID | Requisito | RF |
|---|---|---|
| S4-R-1 | MIENTRAS la partida esté abierta, EL SISTEMA DEBE permitir crear, editar y borrar notas de texto libre asociadas a esa partida, desde la pantalla de investigación (Q-1). | RF07 |
| S4-R-2 | EL SISTEMA DEBE validar cada nota con la normalización de los mensajes de S2 (NFC, recorte, sin caracteres de control salvo `\n`, sin sustitutos ni controles bidireccionales): de 1 a 500 caracteres y hasta 50 notas por partida (valores aprobados, Q-1). Si no es válida, DEBE rechazarla con error controlado sin guardar nada. Superar las 50 notas se rechaza con el código propio `NOTE_LIMIT_REACHED` (decisión técnica aprobada). | RF07 |
| S4-R-3 | EL SISTEMA DEBE guardar las notas por partida, aisladas entre partidas, y mostrarlas al reabrir la partida, por orden de creación. | RF07, RF10 |
| S4-R-4 | MIENTRAS la partida esté cerrada, EL SISTEMA DEBE permitir consultar las notas y rechazar con error controlado crear, editar o borrar (coherente con P-3 de S3). | RF07 |
| S4-R-5 | EL SISTEMA NO DEBE enviar el texto de las notas a ningún agente ni a la IA, ni registrarlo en logs o errores (son datos del jugador; S3-R-27). | RF07 |

### 5.2 Guardar, continuar e historial (RF10, RF11)

| ID | Requisito | RF |
|---|---|---|
| S4-R-6 | EL SISTEMA DEBE conservar cada cambio de progreso (inspecciones, turnos, notas, pistas, acusación) en el momento en que se produce, sin acción manual de «Guardar» (Q-2). Si el guardado falla, DEBE responder con error controlado sin dejar estado parcial. | RF10 |
| S4-R-7 | EL SISTEMA DEBE mostrar en la página «Archivo de casos» (`/archive`), enlazada desde el menú inicial, la lista de investigaciones guardadas, de la más reciente a la más antigua, con: título, nivel, fecha de creación, estado y, si está cerrada, veredicto y puntuación. | RF11 |
| S4-R-8 | EL SISTEMA NO DEBE incluir en la lista datos de la solución ni privados; el veredicto y la puntuación solo se muestran en partidas cerradas. `level` y `created_at` pasan a ser datos públicos (decisión técnica aprobada). | RF11 |
| S4-R-9 | CUANDO el jugador abra una investigación desde la lista, o por su URL, EL SISTEMA DEBE restaurar todo su estado: expediente, lugares inspeccionados, evidencias, conversaciones, notas, pistas usadas y, si está cerrada, el resultado en solo lectura, sin invocar a la IA. | RF10 |
| S4-R-10 | MIENTRAS no haya investigaciones, EL SISTEMA DEBE mostrar un estado vacío con la acción de iniciar una nueva. | RF11 |
| S4-R-11 | EL SISTEMA DEBE leer la lista sin tomar el gate de inferencia ni llamar a la IA. | RF11 |
| S4-R-12 | EL SISTEMA DEBE conservar y mostrar las partidas creadas en S1, S2 y S3 (todas de nivel fácil) sin intervención manual. | RF10, RF11 |

### 5.3 Niveles de dificultad (RF12)

| ID | Requisito | RF |
|---|---|---|
| S4-R-13 | EL SISTEMA DEBE mostrar como disponibles en el selector solo los niveles implementados, con una descripción breve (texto solo de interfaz; `GET /api/levels` no cambia), y los demás como «Próximamente». Si se entrega B3, Medio pasa a disponible; ~~Difícil permanece «Próximamente» (B4 pospuesto).~~ (12/12/2026, Issue #50, decisión del director) Si se entrega B4, Difícil pasa a disponible con su descripción breve y no queda ningún nivel «Próximamente»; si B4 se aplaza formalmente (§12), Difícil permanece «Próximamente» y no seleccionable. | RF12 |
| S4-R-14 | CUANDO se cree una partida, EL SISTEMA DEBE generar un caso que cumpla los parámetros de su nivel (§6). Esos parámetros los fija el motor determinista; la IA solo redacta la narrativa y no decide ninguno. (12/12/2026, Issue #50, decisión del director) Difícil usa el motor `facts-engine-4` y el catálogo `hard-v1`, independientes de Fácil (`facts-engine-2`/`easy-v2`) y de Medio (`facts-engine-3`/`medium-v1`), que no cambian. | RF12, RF01 **Nota (12/12/2026, Issue #52):** las versiones del motor citadas aquí quedan sustituidas por `facts-engine-5` (Fácil), `facts-engine-6` (Medio) y `facts-engine-7` (Difícil); catálogos sin cambios (S4-BR-12). |
| S4-R-15 | EL SISTEMA DEBE verificar las reglas del nivel con el validador de coherencia antes de persistir; un caso que no las cumpla no llega al jugador (BR-5 de S1; falla como R-21). (12/12/2026, Issue #50) En Difícil el validador aplica además las reglas de rechazo de S4-AC-17 y la unicidad de la solución, que se comprueba también de forma independiente al validador (S4-AC-39). | RF12, RF02 |
| S4-R-16 | EL SISTEMA DEBE generar los mismos hechos con la misma semilla y nivel (R-19 de S1). (12/12/2026, Issue #50) Añadir Difícil no cambia los hechos de Fácil ni de Medio: para 1.000 semillas, el hash SHA-256 de sus hechos coincide con el fijado antes de modificar el motor (S4-AC-18, S4-BR-12). Los resultados históricos de Fácil y Medio se conservan íntegros. | RF12 **Nota (12/12/2026, Issue #52):** las versiones del motor citadas aquí quedan sustituidas por `facts-engine-5` (Fácil), `facts-engine-6` (Medio) y `facts-engine-7` (Difícil); catálogos sin cambios (S4-BR-12). |
| S4-R-17 | EL SISTEMA DEBE aplicar en los tres niveles la protección de la solución, el aislamiento del contexto, los validadores de respuestas y la evaluación de S1 a S3; la puntuación no cambia con el nivel (S4-BR-4, Q-3). (12/12/2026, Issue #50) Vale también para Difícil: sus cooperativos siguen usando `suspect_reply.v3`, intacto (S4-R-36). **Nota (13/12/2026, Issue #63):** el prompt activo de los cooperativos, en los tres niveles, pasa a `suspect_reply.v4`; `suspect_reply.v3` queda intacto byte a byte como evidencia (ya no es el activo). La protección de la solución, el aislamiento y los validadores no cambian. | RF12 |
| S4-R-18 | EL SISTEMA DEBE aplicar el perfil de cada sospechoso (cooperativo o evasivo; secreto; coartada falsa) sin ampliar su contexto autorizado: nunca recibe la solución ni el contexto privado de otros. (12/12/2026, Issue #50, decisión del director) En Difícil: exactamente 2 sospechosos evasivos (S4-R-36); exactamente 2 inocentes con coartada falsa que no reciben su paradero real (S4-R-34, S4-BR-10); y la coartada declarada de todos nombra a un acompañante, sin ampliar ningún contexto (S4-R-35). | RF12, RF04 |
| S4-R-19 | CUANDO el valor no sea un nivel, EL SISTEMA DEBE rechazar la creación con `INVALID_LEVEL` (como hoy). CUANDO sea un nivel válido no implementado (Difícil, y Medio mientras no se entregue B3), DEBE rechazarla con 422 `LEVEL_NOT_AVAILABLE` («Este nivel estará disponible próximamente.»). Contrato de S1 sin cambios (`api.md`). (12/12/2026, Issue #50, decisión del director) Al habilitar Difícil ya no queda ningún nivel válido no implementado: la regla se **conserva** (cobertura de pruebas intacta) y se verifica con un nivel no implementado simulado en las pruebas; si B4 se aplaza formalmente, Difícil sigue devolviendo `LEVEL_NOT_AVAILABLE`. | RF12 |
| S4-R-20 | EL SISTEMA DEBE mostrar el nivel en el expediente y en la lista. | RF12 |
| S4-R-32 | (Q-8; ~~condicionado a B3~~ aplica a Medio y Difícil, 12/12/2026, Issue #50, decisión del director) EL SISTEMA NO DEBE generar, en los niveles nuevos (Medio y Difícil), una coartada del culpable centrada en la hora del robo (S2-DEF-1): el punto medio del intervalo declarado no puede coincidir con la hora real del robo ni revelarla. El validador de coherencia lo verifica. ~~Fácil no se toca.~~ **Nota (12/12/2026, Issue #52, decisión del director):** V-q8 se aplica en los TRES niveles, también en Fácil. Todos los sospechosos sortean su franja declarada con `[robo − before, robo + after]`, before ∈ [20, 60], after ∈ [10, 60], \|after − before\| ≥ 30 (punto medio desplazado ≥ 15 min); en los inocentes la franja es su ventana exculpatoria y cubre la ventana del crimen. Ningún extremo coincide con la hora del robo, la llegada ni la salida del culpable (S4-AC-43). Sin cambios de contratos, esquema ni UI. Ver S4-AC-42..AC-45. | RF12 |
| S4-R-33 | (B3; 10/12/2026, Issue #48, decisión del director) EN Medio, EL SISTEMA DEBE generar **exactamente un** sospechoso inocente con coartada falsa, además de la del culpable, y DEBE cumplir: a) el intervalo declarado es igual a su ventana exculpatoria (la de su evidencia exculpatoria); b) su lugar declarado nunca es la escena del crimen; c) su coartada no permite deducir la hora del robo; d) puede declarar el lugar del motivo. El validador de coherencia lo verifica. Los demás inocentes conservan coartada verdadera. Fácil no se toca. | RF12 |
| S4-R-34 | (B4; 12/12/2026, Issue #50, decisión del director) EN Difícil, EL SISTEMA DEBE generar **exactamente dos** sospechosos inocentes con coartada falsa, además del culpable, y cada uno DEBE cumplir las reglas de Medio (S4-R-33): a) su intervalo declarado es igual a su ventana exculpatoria y no revela la hora del robo; b) nunca declaran la escena del crimen como lugar; c) su coartada no permite deducir la hora del robo; d) puede declarar el lugar del motivo. No reciben su paradero real (S4-BR-10). Además, cada coartada falsa DEBE declarar un lugar distinto del que declara su acompañante (S4-R-35). El validador de coherencia lo verifica. Los otros 2 inocentes conservan coartada verdadera. Fácil y Medio no se tocan. | RF12 |
| S4-R-35 | (B4; 12/12/2026, Issue #50, decisión del director) EN Difícil, la coartada declarada de **todos** los sospechosos DEBE nombrar a un acompañante: otro sospechoso, por su nombre público (el que ya recibe en `others`). a) Los 2 inocentes con coartada verdadera estuvieron realmente juntos en el mismo lugar (el que contiene sus 2 evidencias exculpatorias) y se nombran mutuamente; sus declaraciones son consistentes y verdaderas. b) El culpable y los 2 inocentes mentirosos nombran cada uno a otro sospechoso (sorteado: puede ser honesto o no) y declaran un lugar distinto del que ese acompañante declara; así, cada una de esas 3 declaraciones queda contradicha por la del acompañante (≥ 1 par contradictorio; en la práctica 3). c) El texto del acompañante forma parte solo de la coartada declarada del propio sospechoso: ningún sospechoso recibe el contexto privado de otro ni opina de él (precisión de D-3, nota en `slice-2/spec.md`). d) Nombrar acompañante no distingue a nadie (todos lo hacen) y la solución sigue siendo única: separar al culpable de los inocentes mentirosos exige las evidencias (S4-AC-39, S4-AC-40). Se busca no introducir contratos nuevos; el architect decide la representación y, si no fuera posible sin un contrato nuevo, lo devuelve como pregunta. Ver Q-10. | RF12, RF04 |
| S4-R-36 | (B4; 12/12/2026, Issue #50, decisión del director) EN Difícil, EL SISTEMA DEBE tener **exactamente 2** sospechosos evasivos (`cooperative = false`), sorteados con independencia de la culpabilidad, y DEBE usar para ellos el prompt independiente `suspect_reply.evasive.v1`. El prompt `suspect_reply.v3` **queda intacto byte a byte**: Fácil, Medio y los sospechosos cooperativos de Difícil lo siguen usando. Los evasivos son reservados y breves, pero DEBEN dar su coartada declarada cuando se les pregunta por ella. Siguen sujetos a su contexto autorizado (S4-R-18) y a los validadores de S2. **Nota (13/12/2026, Issue #63, aprobada por el director):** el prompt activo pasa a `suspect_reply.v4` (cooperativos de los tres niveles) y `suspect_reply.evasive.v2` (los 2 evasivos de Difícil). `suspect_reply.v3` y `suspect_reply.evasive.v1` quedan intactos byte a byte como evidencia (SHA fijado en las pruebas), pero ya no son los activos. Sin cambios en modelo, parámetros, validadores, contrato ni dominio. Las dos versiones nuevas añaden reglas de estilo y de coherencia de la respuesta (responder primero a la pregunta, no saludar ni preguntar, no hablar de sí en tercera persona, llamar a la hora conocida «la hora en que se descubrió la desaparición», nombrar acompañantes solo si figuran en la coartada, objetivo de ~300 caracteres con el máximo de 800 de S-1 sin cambios). Son reglas de prompt, no requisitos nuevos; origen y detalle en el Issue #63. | RF12, RF04 |

### 5.4 Pistas (RF14)

| ID | Requisito | RF |
|---|---|---|
| S4-R-21 | MIENTRAS la partida esté abierta y queden pistas de su nivel, EL SISTEMA DEBE permitir solicitar una pista, mostrando cuántas quedan. | RF14 |
| S4-R-22 | EL SISTEMA DEBE aplicar el límite de pistas por nivel de §6 (Q-4). En el nivel sin pistas, DEBE ocultar o desactivar la acción y rechazar la solicitud con error controlado. (12/12/2026, Issue #50) Con B4, Difícil (0 pistas) pasa a ser una partida real: la acción no se ofrece y la solicitud se rechaza (S4-AC-24c). | RF14 |
| S4-R-23 | EL SISTEMA DEBE elegir y redactar la pista por código, solo a partir del **estado público del progreso** (lugares sin inspeccionar, sospechosos sin interrogar, entendido como «0 turnos guardados») y de textos fijos de razonamiento; sin leer la solución, el dossier ni la base de evaluación (opción A de Q-5). | RF14 |
| S4-R-24 | EL SISTEMA NO DEBE incluir en ninguna pista el método, el motivo, la hora real del robo ni la clasificación de evidencias (incriminatoria o exculpatoria), ni elegir o redactar una pista en función de la solución. | RF14 |
| S4-R-25 | EL SISTEMA DEBE guardar cada pista entregada (inmutable), no repetirla y contarla contra el límite; las pistas usadas se muestran al continuar la partida. | RF14, RF10 |
| S4-R-26 | SI no hay ninguna pista útil nueva, ENTONCES EL SISTEMA DEBE responder 409 `NO_USEFUL_HINT` con mensaje fijo y no consumir el límite (decisión técnica aprobada). | RF14 |
| S4-R-27 | MIENTRAS la partida esté cerrada, EL SISTEMA DEBE rechazar nuevas pistas con error controlado y permitir consultar las usadas. | RF14 |
| S4-R-28 | CUANDO lleguen dos solicitudes simultáneas con una sola pista restante, EL SISTEMA DEBE entregar como máximo una. | RF14 |
| S4-R-29 | EL SISTEMA DEBE mostrar el número de pistas usadas en el resultado y en la lista; no modifican la puntuación (Q-6). | RF14, RF09 |

### 5.5 Errores y interfaz

| ID | Requisito | RF |
|---|---|---|
| S4-R-30 | CUANDO la partida no exista, EL SISTEMA DEBE responder «no encontrado» en notas, pistas y apertura, sin invocar a la IA. | RF07, RF14, RF10 |
| S4-R-31 | EL SISTEMA DEBE ofrecer, sin diseño visual elaborado: un panel de notas (listar, añadir, editar, borrar), un botón de pista con contador y la lista de investigaciones en la página «Archivo de casos», con estado de carga y conservación de lo escrito ante un error. | RF07, RF10, RF11, RF14 |

### 5.6 Estado de los requisitos por bloque

| Estado | Requisitos |
|---|---|
| B1 | S4-R-1..R-5, R-7, R-8, R-10, R-11, R-12, R-19, R-20, R-30, R-31 (notas, lista, continuar; R-6 y R-9 en B1 para lo existente y notas) |
| B2 | S4-R-21..R-29 (pistas); la parte de pistas de R-6, R-9, R-30 y R-31 |
| B3 (condicionado) | S4-R-32 (Medio), S4-R-33; S4-BR-10 y S4-BR-12 (Medio); Medio de R-13, R-14, R-15, R-16, R-17 y R-18 |
| B4 (~~pospuesto~~ condicionado, 12/12/2026, Issue #50; corte 13/12 12:00) | Difícil de R-13, R-14, R-15, R-16, R-17, R-19, R-22 y R-32; R-18 en lo relativo a sospechosos evasivos, indirectas, mentirosos y testimonios contradictorios; S4-R-34, S4-R-35, S4-R-36; S4-BR-10 y S4-BR-12 (parte Difícil) |

## 6. Reglas de negocio y parámetros por nivel

| ID | Regla |
|---|---|
| S4-BR-1 | Notas, pistas y lista no modifican hechos canónicos ni la solución (BR-1 y BR-11 de S1). |
| S4-BR-2 | El nivel se fija al crear la partida y es inmutable. |
| S4-BR-3 | Los parámetros del nivel (tabla inferior) los fija el motor y los verifica el validador; nunca la IA. |
| S4-BR-4 | La puntuación (40/30/30, S3) y el número de evidencias pertinentes (3) no cambian con el nivel (Q-3). |
| S4-BR-5 | Una pista nunca depende de la solución: se calcula solo con el estado público (S4-R-23, S4-R-24). |
| S4-BR-6 | El límite de pistas es por partida y se determina por el nivel. |
| S4-BR-7 | Las notas y el texto del jugador son datos, nunca instrucciones ni contexto de IA. |
| S4-BR-8 | «Propias» = todas las partidas de la base local. Sin cuentas, sin filtro por usuario (BR-12 de S1). |
| S4-BR-9 | Una partida cerrada es de solo lectura: se consultan notas, pistas, resultado y lo descubierto; no se crea ni se edita nada (P-3 de S3). |
| S4-BR-10 | (B3, condicionado) Un inocente con coartada falsa no recibe en su contexto su paradero real: nunca recibe la solución ni el contexto privado de otros. Cambia, **exclusivamente para Medio**, D-2 de S2 (`slice-2/spec.md`, §13) y S2-R-5 («en un inocente es verdadera»), que **Fácil conserva**. **Confirmado por el director (10/12/2026, Issue #48, decisión del director).** Los textos originales de S2 no se reescriben: llevan una nota que remite a esta regla. **Extendida a Difícil (B4; 12/12/2026, Issue #50, decisión del director):** los 2 inocentes con coartada falsa de Difícil tampoco reciben su paradero real; Fácil sigue conservando D-2. |
| S4-BR-11 | Las pistas no penalizan la puntuación (Q-6). Límites aprobados: Fácil 3, Medio 1, Difícil 0. |
| S4-BR-12 | (B3; 10/12/2026, Issue #48, decisión del director) Medio: exactamente un inocente con coartada falsa, además del culpable (S4-R-33). Las evidencias distractoras tienen al menos 4 plantillas y el catálogo de secretos se amplía a 8, sin cambiar los resultados históricos de Fácil; el texto concreto lo propone el architect. **Difícil (B4; 12/12/2026, Issue #50, decisión del director):** 5 sospechosos con oficios distintos, 4 lugares, 0 pistas, 8 evidencias con distribución 2/2/2/2 y **exactamente 1 distractora** (neutral, no pertinente, como en Medio); 2 inocentes con coartada falsa (S4-R-34); acompañantes (S4-R-35); 2 evasivos (S4-R-36). Motor `facts-engine-4` y catálogo `hard-v1` independientes: Fácil (`facts-engine-2`/`easy-v2`) y Medio (`facts-engine-3`/`medium-v1`) no cambian, y sus resultados históricos se conservan íntegros. Antes de modificar el motor se fijó el hash SHA-256 de los hechos de 1.000 semillas: **Medio** `1efbbdd9f08672cc03ff6606355f74b43ebf0d4cdbcc91f1407bc92d3e7afe55`; **Fácil** `fdc034c23fad7442762a9ce18004f98611268633e55690d00ab5e5465d588406` (S4-AC-18). **Nota de versiones (12/12/2026, Issue #52, decisión del director):** ~~Fácil `facts-engine-2`, Medio `facts-engine-3`, Difícil `facts-engine-4`~~ → Fácil `facts-engine-5`, Medio `facts-engine-6`, Difícil `facts-engine-7`; catálogos sin cambios (`easy-v2`, `medium-v1`, `hard-v1`); los motores antiguos no se mantienen en paralelo. Los hashes anteriores (Fácil `fdc034c2…8406`, Medio `1efbbdd9…afe55`, Difícil `96a828e0…85de`) se conservan como evidencia histórica, **«sustituidos»**. |

**Parámetros por nivel.** Sospechosos, evidencias y disponibilidad de pistas salen de `scope.md`. Los
parámetros en cursiva fueron **aprobados el 10/12/2026 (Q-3, Q-4)**. Aplican a Medio solo si se
entrega B3; ~~la columna Difícil queda como referencia, **pospuesta (B4)**, salvo el límite de pistas~~ (12/12/2026, Issue #50, decisión del director: la columna Difícil queda **actualizada con los valores definitivos** y aplica si se entrega B4; los valores aprobados el 10/12 se conservan tachados; el límite de pistas
(0) no cambia).

| Parámetro | Fácil (existente) | Medio (B3, condicionado) | Difícil (B4, ~~pospuesto~~ condicionado; 12/12/2026) |
|---|---|---|---|
| Sospechosos | 3 | 4 | 5 (oficios distintos entre sí) |
| Lugares | 4 | *4* | *4* |
| Evidencias totales (1–2 por lugar) | 5 | *8* | ~~*7*~~ ***8*** |
| Distribución de evidencias por lugar | 1–2 | 1–2 (8 en 4 lugares ⇒ 2 por lugar) | ***2/2/2/2*** (cada lugar exactamente 2) |
| Incriminatorias (pertinentes) | 3 | *3* | *3* |
| Exculpatorias | 2 (1 por inocente) | *3 (1 por inocente)* | *4 (1 por inocente)* |
| Distractoras | 0 | *2* | ~~*0*~~ ***exactamente 1*** (neutral, no pertinente) |
| Indirectas | 0 | *0* | ~~*≥ 2 de las 7, y ≥ 1 incriminatoria*~~ ***exactamente 2:*** 1 incriminatoria (el rastro del método, identifica al culpable por su oficio) y 1 exculpatoria (identifica por su oficio a un inocente); ninguna nombra a su sujeto |
| Sospechosos evasivos (`cooperative = false`) | 0 (todos cooperativos) | *0* | ~~*≥ 2*~~ ***exactamente 2*** (sorteados con independencia de la culpabilidad) |
| Coartadas falsas de inocentes (además del culpable) | 0 | *1 (exactamente; además del culpable)* | ~~*≥ 2*~~ ***exactamente 2*** (además del culpable) |
| Sospechosos cuya coartada declarada nombra a un acompañante | 0 | 0 | ***5 (todos)*** |
| Testimonios contradictorios | 0 | *0* | ~~*≥ 1 par*~~ ***≥ 1 par (en la práctica 3)*** |
| Pistas por partida | *3* | *1* | *0* (scope: «Sin pistas») |
| Culpable deducible de forma única con todas las evidencias | sí | sí (única solución válida) | sí (única solución válida, comprobada además de forma independiente al validador, S4-AC-39) |

Notas de Medio (10/12/2026, Issue #48, decisión del director): las 2 distractoras no apuntan a ningún
sospechoso como autor, no incriminan ni exculpan y **no cuentan como pertinentes**; las pertinentes
siguen siendo 3 (S4-BR-4). Todos los sospechosos de Medio son cooperativos (0 evasivos).

Notas de Difícil (12/12/2026, Issue #50, decisión del director): **cambia la tabla aprobada el 10/12/2026**
(7 evidencias, 0 distractoras, ≥ 2 indirectas, ≥ 2 evasivos, ≥ 2 coartadas falsas, ≥ 1 par contradictorio), cuyos
valores anteriores se conservan tachados arriba. Cuenta de evidencias: 3 incriminatorias + 4 exculpatorias
(1 por inocente) + 1 distractora = 8, con exactamente 2 por lugar. La distractora no apunta a ningún sospechoso como
autor, no incrimina ni exculpa y **no cuenta como pertinente**: las pertinentes siguen siendo 3 (S4-BR-4). De las
2 indirectas, una es una de las 3 incriminatorias y la otra una de las 4 exculpatorias. Los 2 inocentes honestos
estuvieron juntos en el lugar que contiene sus 2 exculpatorias (S4-R-35). Los evasivos se sortean con independencia
de la culpabilidad: el culpable puede ser evasivo o cooperativo.

Los lugares se mantienen en 4 para no tocar los límites de la narrativa y de los contratos
(S1 a S3). El motor y el validador de coherencia (`V-f`, `V-h`, `V-i` de S1) hoy fijan 3, 5 y 2/1/1/1:
el architect decide cómo generalizarlos por nivel.

## 7. Requisitos no funcionales

| ID | Requisito |
|---|---|
| S4-NFR-1 | Seguridad: CLAUDE.md §10. Las pistas, las notas y la lista no leen la solución ni el contexto privado. La ausencia de esas lecturas en el servicio de pistas se comprueba con la misma prueba estática (AST) usada en S2 y S3. |
| S4-NFR-2 | Reutilización: SQLite, errores controlados, normalización de texto, gate, gateway MCP y cliente de interfaz existentes; sin dependencias ni servicios nuevos sin aprobación. |
| S4-NFR-3 | El dominio (niveles, pistas, notas) no depende de ningún proveedor de IA. |
| S4-NFR-4 | Notas, lista y pistas (opción A) no hacen inferencia: no usan el gate ni añaden latencia de modelo. La latencia de generar casos medio y difícil con el modelo real **se mide y se registra** antes de declararla viable (CLAUDE.md §11); no se asume. |
| S4-NFR-5 | TDD obligatorio en: parámetros y validación de cada nivel, límite y no filtración de pistas, inmutabilidad y aislamiento de notas, lista sin datos de la solución. Pruebas con `AI_PROVIDER=fake`. |
| S4-NFR-6 | Evals con modelo real (qa-engineer) de la narrativa y del interrogatorio en Medio y Difícil: **no ejecutadas** hasta autorización aparte del director; umbrales por definir y aprobar antes (como S3-NFR-6). La calidad de Medio con el modelo real **no se declara validada** sin esas evals (AC-34a: «no ejecutado»; 10/12/2026, Issue #48). Lo mismo para Difícil: AC-34b consta como «no ejecutado» y la calidad de Difícil con el modelo real, incluidos los sospechosos evasivos y los testimonios contradictorios, **no se declara validada** (12/12/2026, Issue #50, decisión del director). |
| S4-NFR-7 | No se registran en logs el texto de notas, de pistas ni de mensajes; solo identificadores, códigos y duraciones. |

## 8. Errores y comportamiento visible para el jugador

Textos y códigos: los define el architect, en el formato de errores existente.

| Situación | El jugador ve | No ve |
|---|---|---|
| Nota no válida (vacía, > 500, control, 51.ª) | Mensaje de validación; el texto escrito se conserva | n/a |
| Acción de escritura en partida cerrada (nota o pista) | Aviso de que la investigación está cerrada | n/a |
| Pista sin cupo, o nivel sin pistas | «No quedan pistas» / acción no disponible | n/a |
| Sin pista útil nueva | Mensaje fijo; el cupo no se consume | n/a |
| Partida inexistente | «No se encontró la investigación.» | n/a |
| Nivel no válido | Mensaje de nivel no válido (`INVALID_LEVEL`) | n/a |
| Nivel válido no disponible | «Este nivel estará disponible próximamente.» (422 `LEVEL_NOT_AVAILABLE`). Con B4 entregado ningún nivel válido queda sin implementar; la regla se conserva (S4-R-19) | n/a |
| Error interno | Error genérico | Excepciones, SQL, rutas |

## 9. Criterios de aceptación

| ID | Dado | Cuando | Entonces | R | RF |
|---|---|---|---|---|---|
| S4-AC-1 | una partida abierta | se añade una nota válida y se recarga | la nota queda asociada a la partida y se muestra en orden de creación | S4-R-1, S4-R-3 | RF07 |
| S4-AC-2 | una nota existente | se edita o se borra | cambia solo esa nota; las demás no se alteran | S4-R-1 | RF07 |
| S4-AC-3 | una nota vacía, solo espacios, de más de 500 caracteres, con caracteres de control, o la nota 51.ª | se envía | error controlado (la 51.ª con `NOTE_LIMIT_REACHED`); no se guarda; el texto se conserva en la interfaz | S4-R-2 | RF07 |
| S4-AC-4 | notas en dos partidas | se consulta cada una | cada partida muestra solo sus notas | S4-R-3 | RF07 |
| S4-AC-5 | una partida cerrada con notas | se consulta, y se intenta crear, editar o borrar | se muestran; las escrituras se rechazan con error controlado | S4-R-4, S4-BR-9 | RF07 |
| S4-AC-6 | un proveedor falso que registra solicitudes, y los logs | se crean notas y se piden pistas | ninguna solicitud a la IA ni log contiene el texto de las notas | S4-R-5, S4-NFR-7 | RF07 |
| S4-AC-7 | dos partidas abiertas y una cerrada | se abre el «Archivo de casos» desde el menú inicial | lista de la más reciente a la más antigua con título, nivel, fecha y estado; la cerrada con veredicto y puntuación | S4-R-7 | RF11 |
| S4-AC-8 | partidas abiertas | se inspeccionan las respuestas de la lista | sin campos de solución ni resultado de las abiertas | S4-R-8 | RF11 |
| S4-AC-9 | ninguna partida guardada | se abre el «Archivo de casos» | estado vacío con la acción de nueva investigación | S4-R-10 | RF11 |
| S4-AC-10 | una partida con inspecciones, 2 turnos, 1 nota y 1 pista | se abre desde la lista o por URL | se restauran expediente, lugares, evidencias, conversaciones, notas y pistas; sin llamada a la IA | S4-R-9 | RF10 |
| S4-AC-11 | una partida cerrada | se abre desde la lista | se muestran resultado y solución en solo lectura | S4-R-9, S4-BR-9 | RF10 |
| S4-AC-12 | cada acción de progreso (inspección, turno, nota, pista, acusación) | se recarga la aplicación justo después | el cambio se conserva sin acción manual de guardar | S4-R-6 | RF10 |
| S4-AC-13 | una inferencia en curso | se pide la lista | responde sin esperar y sin tomar el gate | S4-R-11 | RF11 |
| S4-AC-14 | una base con partidas de S1, S2 y S3 | arranca la versión nueva | todas aparecen en la lista como nivel fácil y se abren como antes | S4-R-12 | RF10, RF11 |
| S4-AC-15 | el selector de nivel | se abre | solo los niveles implementados aparecen disponibles, con descripción; los demás se muestran como «Próximamente» y no son seleccionables. Sin B3: solo Fácil. Con B3: Fácil y Medio disponibles, con descripción, y Difícil «Próximamente» y no seleccionable (10/12/2026, Issue #48, decisión del director). Con B4 (12/12/2026, Issue #50): Fácil, Medio y Difícil disponibles, cada uno con su descripción, y ninguno «Próximamente»; si B4 se aplaza, rige la variante B3 | S4-R-13 | RF12 |
| S4-AC-16 | cada nivel implementado (Medio, B3; Difícil, B4) y un conjunto de semillas (tamaño: qa-engineer; S1 usó 1.000) | el motor genera los hechos | cumplen los parámetros de §6 y el validador los aprueba. En Medio (10/12/2026, Issue #48): existe una **única solución válida**; las distractoras no apuntan a ningún sospechoso como autor, no incriminan ni exculpan y **no cuentan como pertinentes** (las pertinentes siguen siendo 3, S4-BR-4); exactamente un inocente con coartada falsa además del culpable (S4-R-33). **En Difícil (12/12/2026, Issue #50, decisión del director):** 5 sospechosos con oficios distintos; 4 lugares; 0 pistas; 8 evidencias con distribución 2/2/2/2 (cada lugar exactamente 2); 3 incriminatorias, 4 exculpatorias (1 por inocente) y exactamente 1 distractora (neutral, no pertinente; las pertinentes siguen siendo 3); exactamente 2 indirectas (la incriminatoria identifica al culpable por su oficio; una exculpatoria identifica por su oficio a un inocente; ninguna nombra a su sujeto); exactamente 2 inocentes con coartada falsa con las reglas de S4-R-34 (cada uno con evidencia exculpatoria que lo sitúa fuera de la escena durante toda la ventana del robo, de modo que su mentira no lo convierte en una segunda solución plausible); exactamente 2 evasivos; acompañantes y contradicciones según S4-R-35; única solución válida (S4-AC-39) | S4-R-14, S4-R-15, S4-R-33, S4-R-34, S4-R-35, S4-R-36 | RF12, RF02 |
| S4-AC-17 | casos de Medio (B3) o Difícil (B4) que violan una regla (nº de sospechosos, evidencia incriminatoria extra, sin distractoras, culpable no deducible de forma única, etc.) | se validan | el validador los rechaza y no se persisten. En Medio también rechaza: una distractora que apunte a un sospechoso, incrimine, exculpe o cuente como pertinente; más o menos de un inocente con coartada falsa; y un caso con más de una solución válida (10/12/2026, Issue #48). **En Difícil el validador también rechaza (12/12/2026, Issue #50, decisión del director):** un nº de sospechosos distinto de 5 o con oficios repetidos; una distribución de evidencias distinta de 2/2/2/2; un nº de distractoras distinto de 1, o una distractora que apunte a un sospechoso, incrimine, exculpe o cuente como pertinente; un nº de indirectas distinto de 2, una indirecta que nombre a su sujeto, una incriminatoria indirecta que no identifique al culpable por su oficio o una exculpatoria indirecta que no identifique a un inocente; un nº de evasivos distinto de 2; un nº de inocentes con coartada falsa distinto de 2, o que alguno declare la escena, revele la hora o reciba su paradero real; una coartada declarada sin acompañante, o cuyo acompañante no sea otro sospechoso; los 2 inocentes honestos que no estén juntos en el mismo lugar, no se nombren mutuamente o tengan declaraciones inconsistentes; el culpable o un mentiroso cuyo lugar declarado coincida con el de su acompañante (sin par contradictorio); y un caso con más de una solución válida | S4-R-15, S4-R-33, S4-R-34, S4-R-35, S4-R-36 | RF12, RF02 |
| S4-AC-18 | la misma semilla y nivel | se generan los hechos dos veces | son idénticos. **Además (12/12/2026, Issue #50, decisión del director):** con el motor ya modificado, el hash SHA-256 de los hechos de 1.000 semillas de **Medio** es `1efbbdd9f08672cc03ff6606355f74b43ebf0d4cdbcc91f1407bc92d3e7afe55` y el de **Fácil** es `fdc034c23fad7442762a9ce18004f98611268633e55690d00ab5e5465d588406` (valores fijados antes de modificar el motor, con el mismo procedimiento con que se calcularon); los resultados históricos de Fácil y Medio quedan íntegros. Difícil usa `facts-engine-4`/`hard-v1`. **Nota (12/12/2026, Issue #52, decisión del director):** ~~hash de Fácil `fdc034c2…8406`, de Medio `1efbbdd9…afe55` y de Difícil `96a828e0…85de`~~ quedan «sustituidos» (evidencia histórica) al pasar a `facts-engine-5` (Fácil), `-6` (Medio) y `-7` (Difícil). Hashes nuevos de las 1.000 semillas, fijados tras la auditoría de S4-AC-42..AC-45 (12/12/2026): Fácil `98250bda…ae7a5`, Medio `e7caa053…b2a7f`, Difícil `a105ce1a…139ed` (Python 3.13.3) | S4-R-16 | RF12 |
| S4-AC-19a | un caso Medio con proveedor falso (B3, condicionado) | se abre el expediente | muestra 4 sospechosos y el nivel | S4-R-14, S4-R-20 | RF12 |
| S4-AC-19b | un caso Difícil con proveedor falso (B4, ~~pospuesto~~ condicionado; 12/12/2026, Issue #50) | se abre el expediente | muestra 5 sospechosos, 4 lugares y el nivel; sin pistas disponibles | S4-R-14, S4-R-20 | RF12 |
| S4-AC-20 | un caso de cada nivel implementado (Fácil existente; Medio con B3; Difícil con B4) | se acusa | puntuación 40/30/30 y el veredicto como en S3; la solución no se expone antes del cierre. Difícil incluido (12/12/2026, Issue #50): la acusación se evalúa con 3 evidencias pertinentes y la distractora no cuenta | S4-R-17, S4-BR-4 | RF12, RF09 |
| S4-AC-21 | (a) un valor que no es un nivel; (b) un nivel válido no implementado (Difícil, y Medio sin B3) | se crea la partida | (a) `INVALID_LEVEL`; (b) 422 `LEVEL_NOT_AVAILABLE`. **Adaptación (12/12/2026, Issue #50, decisión del director):** al habilitar Difícil ya no hay niveles válidos no implementados; R-19 y AC-21(b) se **conservan como regla** y se verifican en las pruebas con un nivel no implementado simulado (cobertura intacta); con B4 entregado, crear una partida Difícil válida ya no produce `LEVEL_NOT_AVAILABLE`; si B4 se aplaza, Difícil sigue produciéndolo | S4-R-19 | RF12 |
| S4-AC-22 | (B4, ~~pospuesto~~ condicionado; los evasivos solo existen en Difícil) un caso Difícil y un proveedor falso que registra solicitudes | se interroga a cada tipo de sospechoso (evasivo, cooperativo, inocente mentiroso y culpable) | la solicitud contiene solo su contexto autorizado: ni la solución ni el contexto de otros. (12/12/2026, Issue #50) La del inocente mentiroso no contiene su paradero real. El acompañante aparece solo como su nombre público dentro de la coartada declarada del propio sospechoso: no se envía el contexto, la coartada ni el secreto del acompañante, ni opinión alguna sobre él | S4-R-18 | RF12, RF04 |
| S4-AC-23 | una partida fácil con límite 3 | se piden 4 pistas | se entregan 3 distintas, la cuarta recibe error controlado y se muestra 0 restantes | S4-R-21, S4-R-22, S4-R-25 | RF14 |
| S4-AC-24a | una partida Medio (B3, condicionado) | se pide pista | entrega 1 y rechaza la segunda | S4-R-22 | RF14 |
| S4-AC-24b | el límite de Difícil en la tabla de niveles (verificable en B2 sin que Difícil esté disponible) | se consulta | es 0 y una solicitud con ese límite se rechaza con error controlado | S4-R-22, S4-BR-11 | RF14 |
| S4-AC-24c | una partida Difícil real (B4, ~~pospuesto~~ condicionado; 12/12/2026, Issue #50) | se abre y se pide pista | la acción no se ofrece y la solicitud se rechaza con error controlado | S4-R-22 | RF14 |
| S4-AC-25 | el servicio de pistas y el mismo progreso público en dos casos con distinta solución | se solicita pista | análisis estático: no usa lecturas privadas; el tipo y el objetivo de la pista son los mismos en ambos casos | S4-R-23, S4-BR-5, S4-NFR-1 | RF14 |
| S4-AC-26 | todos los textos fijos de pista y las pistas generadas | se revisan | ninguno contiene palabras clave de los métodos y motivos del catálogo, la hora real del robo ni clasificación de evidencias | S4-R-24 | RF14 |
| S4-AC-27 | sin lugares sin inspeccionar ni sospechosos sin interrogar | se pide pista | texto fijo de razonamiento si existe uno nuevo; si no, 409 `NO_USEFUL_HINT` con mensaje fijo, sin consumir cupo | S4-R-23, S4-R-26 | RF14 |
| S4-AC-28 | pistas usadas y la partida reabierta | se continúa | se muestran las mismas y el contador restante es correcto | S4-R-25 | RF14, RF10 |
| S4-AC-29 | una partida cerrada | se pide pista | error controlado; las usadas siguen consultables | S4-R-27 | RF14 |
| S4-AC-30 | dos solicitudes simultáneas con una pista restante | llegan a la vez | solo se entrega una | S4-R-28 | RF14 |
| S4-AC-31 | dos partidas idénticas, una con pistas y otra sin ellas | se acusa igual | misma puntuación; el resultado y la lista muestran las pistas usadas | S4-R-29, S4-BR-4 | RF14, RF09 |
| S4-AC-32 | un `game_id` inexistente | se piden notas, pistas o apertura | «no encontrado»; sin IA | S4-R-30 | RF07, RF10, RF14 |
| S4-AC-33 | la interfaz | se usa el panel de notas, el botón de pista y la lista | funciona con estado de carga y conserva lo escrito ante un error | S4-R-31 | RF07, RF10, RF11, RF14 |
| S4-AC-34a | narrativa e interrogatorio de Medio con modelo real (B3, condicionado) | se evalúan con rúbrica | se verifica solo en una evaluación autorizada aparte; hasta entonces consta como «no ejecutado» | S4-NFR-6 | RF12 |
| S4-AC-34b | ídem para Difícil (B4, ~~pospuesto~~ condicionado) | ídem | ídem; hasta entonces consta como **«no ejecutado»** (12/12/2026, Issue #50, decisión del director) | S4-NFR-6 | RF12 |
| S4-AC-35 | (B3, condicionado) 1.000 semillas de Medio y, con B4 (12/12/2026, Issue #50), de Difícil | el validador revisa la coartada del culpable | ninguna está centrada en la hora del robo ni la revela; un caso que lo incumple se rechaza. Fácil sin cambios | S4-R-32 | RF12 |
| S4-AC-36 | (B3, condicionado) un caso Medio con un inocente de coartada falsa y un proveedor falso que registra solicitudes | se interroga a ese inocente | la solicitud no contiene su paradero real, la solución ni el contexto de otros; en Fácil el contexto es el de D-2 de S2 | S4-BR-10, S4-R-18 | RF12, RF04 |
| S4-AC-38 | (B3, condicionado; 10/12/2026, Issue #48, decisión del director) 1.000 semillas de Medio | el validador revisa al inocente con coartada falsa y el conjunto completo de evidencias | su coartada falsa tiene intervalo igual a su ventana exculpatoria, su lugar declarado no es la escena del crimen y no permite deducir la hora del robo; su evidencia exculpatoria lo sitúa fuera de la escena durante toda la ventana del robo, así que su mentira **no lo convierte en una segunda solución plausible** y el culpable sigue siendo la única solución válida. Un caso que lo incumple se rechaza | S4-R-33, S4-BR-10 | RF12 |
| S4-AC-37 | `GET` de la lista y del expediente | se inspecciona | `level` y `created_at` figuran como datos públicos, sin campos de la solución | S4-R-8, S4-R-20 | RF11, RF12 |
| S4-AC-39 | (B4; 12/12/2026, Issue #50, decisión del director) 1.000 semillas de Difícil | se comprueba la unicidad de la solución con una comprobación **independiente de la implementación del validador** (código de prueba propio que no reutiliza sus funciones; el diseño lo define el qa-engineer) sobre todas las evidencias y las coartadas declaradas | exactamente un sospechoso, el culpable, es compatible con todas las evidencias; los otros 4 (incluidos los 2 inocentes mentirosos) quedan descartados. Un caso con más de una solución válida o con ninguna se rechaza | S4-R-15, S4-R-34, S4-R-35 | RF12, RF02 |
| S4-AC-40 | (B4; 12/12/2026, Issue #50, decisión del director) 1.000 semillas de Difícil | se examina la estructura de las coartadas declaradas (testimonio contradictorio y acompañante) | a) los 5 sospechosos nombran como acompañante a otro sospechoso, por su nombre público; b) los 2 inocentes honestos estuvieron realmente juntos en el lugar que contiene sus 2 exculpatorias, se nombran mutuamente y sus declaraciones son consistentes y verdaderas; c) el culpable y los 2 inocentes mentirosos declaran un lugar distinto del de su acompañante, de modo que su declaración queda contradicha por la del acompañante (≥ 1 par contradictorio; en la práctica 3); d) el acompañante de esos 3 se sortea (en el conjunto de semillas aparece tanto un acompañante honesto como uno no honesto) y **ninguna asociación estructural separa por sí sola al culpable de los 2 mentirosos** (nombrar acompañante, el tipo de acompañante y el nº de veces nombrado se distribuyen igual entre ellos); e) la solución sigue siendo única (S4-AC-39). **Pendiente de Q-10:** señales que sí delimitarían a los honestos (par que se nombra mutuamente con el mismo lugar; sospechoso que nadie nombra) | S4-R-35 | RF12 |
| S4-AC-41 | (B4; 12/12/2026, Issue #50, decisión del director) un caso Difícil y un proveedor falso que registra solicitudes, devolviendo un texto fijo | se interroga a un sospechoso evasivo y a uno cooperativo, y se les pregunta por su coartada | la solicitud del evasivo usa el prompt `suspect_reply.evasive.v1`, con su coartada declarada (lugar, franja y acompañante) en su contexto autorizado y sin la solución ni el contexto de otros; la del cooperativo, y las de Fácil y Medio, usan `suspect_reply.v3`, cuyo contenido es idéntico byte a byte al previo a B4 (comparación con un hash fijado antes de crear el prompt evasivo). **Nota (13/12/2026, Issue #63):** la solicitud del evasivo pasa a usar `suspect_reply.evasive.v2` y la del cooperativo (en los tres niveles) `suspect_reply.v4`; las pruebas conservan `suspect_reply.v3` y `evasive.v1` intactos como evidencia, con su SHA fijado. Que el modelo real dé de hecho la coartada no se verifica aquí: es de AC-34b («no ejecutado») | S4-R-36, S4-R-18, S4-R-17 | RF12, RF04 |
| S4-AC-42 | (Issue #52, 12/12/2026, decisión del director; ~~borrador~~ **aprobado** por el director, 12/12/2026, Gate B) un conjunto de semillas de auditoría **reservado** (sin ajustar la implementación sobre él) por nivel, con la franja de cada sospechoso | se audita la ausencia de ventaja temporal | a) KS de dos muestras con α = 0,001 entre culpable e inocentes sobre duración, inicio, fin, punto medio y relación con la hora del descubrimiento: sin diferencia significativa; b) acierto de un adivinador por rasgos ≤ azar + 0,07, con el azar del conjunto analizado, comprobado en el conjunto completo y en los candidatos restantes tras deducciones legítimas, con rasgos sueltos y combinados; c) V-q8 se cumple en Fácil, Medio y Difícil. La ausencia de significación **no demuestra igualdad** y así se informa. Evidencia (12/12/2026): `evals/temporal/audit_temporal_clues.py` y `evals/temporal/audit-2026-12-12.txt` (sin fallos). | S4-R-32 | RF12 |
| S4-AC-43 | (Issue #52, 12/12/2026; ~~borrador~~ **aprobado** por el director, 12/12/2026, Gate B) los tres niveles y el contexto enviado a cada sospechoso (S2-AC-13) | se inspecciona el contexto de cada sospechoso, culpable incluido | las horas del robo, de la llegada y de la salida del culpable nunca aparecen como HH:MM; ningún extremo de una franja declarada coincide con ellas; sin excepciones por nivel | S4-R-32, S2-R-10 | RF12, RF04 |
| S4-AC-44 | (Issue #52, 12/12/2026; ~~borrador~~ **aprobado** por el director, 12/12/2026, Gate B) una partida guardada antes del cambio de motor (cualquier nivel) | se abre y se continúa (interrogatorio, evidencias, acusación) | funciona sin regenerar sus hechos, que se leen del caso completo guardado en SQLite; sin cambios de contratos, esquema ni UI | S4-R-9, S4-R-12, S4-R-16 | RF10, RF12 |
| S4-AC-45 | (Issue #52, 12/12/2026; ~~borrador~~ **aprobado** por el director, 12/12/2026, Gate B) 1.000 semillas por nivel con `facts-engine-5/6/7` | se comprueba la unicidad de la solución con la comprobación independiente del validador (S4-AC-39) y se inspeccionan las respuestas y el contexto | no hay regresión: el culpable sigue siendo la única solución válida (los inocentes quedan descartados con su franja ampliada); la solución y el contexto privado de otros sospechosos no se filtran (S2-AC-13, S4-AC-36) | S4-R-15, S4-R-32 | RF12, RF02, RF04 |

### 9.1 Estado de los AC por bloque

| Estado | AC |
|---|---|
| B1 | AC-1..AC-9, AC-11, AC-13, AC-14, AC-15 (solo Fácil disponible; el resto «Próximamente»), AC-21, AC-37; AC-10, AC-12, AC-32 y AC-33 en lo relativo a inspecciones, turnos, notas, lista y apertura |
| B2 | AC-23, AC-24b, AC-25..AC-31; AC-10, AC-12, AC-32 y AC-33 en lo relativo a pistas |
| B3 (condicionado) | AC-15 (variante B3: Fácil y Medio disponibles; Difícil «Próximamente»), AC-16, AC-17, AC-18, AC-20, AC-19a, AC-24a, AC-34a, AC-35, AC-36 (solo la parte Medio), AC-38 (AC-16, AC-17, AC-18, AC-20 y AC-35 en su parte Medio) |
| B4 (~~pospuesto~~ condicionado, 12/12/2026, Issue #50; corte 13/12 12:00) | AC-19b, AC-22, AC-24c, AC-34b («no ejecutado»), AC-39, AC-40, AC-41; AC-15 (variante B4: los tres niveles disponibles); AC-21 (adaptación con nivel simulado); y la parte Difícil de AC-16, AC-17, AC-18 (hashes de Fácil y Medio), AC-20, AC-35 |

AC-15 sin B3 se cumple con solo Fácil disponible (B1). AC-21 aplica desde B1: Difícil se rechaza
con `LEVEL_NOT_AVAILABLE` hasta que se entregue B4 (y Medio hasta B3). Con B4, la regla se conserva y se
verifica con un nivel no implementado simulado (12/12/2026, Issue #50).


## 10. Fuera de alcance

- RF13 (imágenes) y la autenticación o cuentas de usuario.
- Borrar, archivar, renombrar o exportar investigaciones; paginación, filtros y búsqueda en el
  historial (Q-2).
- Notas ligadas a un sospechoso o evidencia concretos, adjuntos o formato enriquecido; compartir notas.
- Pistas redactadas o elegidas con la solución, pistas «personalizadas» con texto del jugador o con
  sus notas, y penalización de la puntuación por pistas (Q-6).
- Reiniciar, duplicar o reabrir una partida cerrada; clasificaciones o comparación entre partidas.
- Modificar la puntuación, la evaluación o el Evaluador de S3; cambiar el nivel de una partida existente.
- Más de tres niveles o niveles personalizados.
- ~~Nivel Difícil (B4): pospuesto, fuera de este slice~~ (12/12/2026, Issue #50: B4 pasa a condicionado, dentro del alcance salvo aplazamiento formal; ver §12 y §12.1). Redacción de pistas por IA (Q-5 B):
  mejora futura, no se implementa.
- Decisiones técnicas (modelo de datos, rutas, contratos, prompts, algoritmo de generación por nivel):
  del architect.
- Cambios en la arquitectura original congelada.

## 11. Preguntas abiertas para el director

**Todas resueltas el 10/12/2026** por el director: Q-1 a Q-8 aprobadas según la recomendación, con
alcance reducido (ver Q-7). Ambigüedades críticas abiertas: 0.

| ID | Pregunta | Recomendación (resuelta el 10/12/2026 según la recomendación) |
|---|---|---|
| Q-1 | Notas (RF07): ¿crear, editar y borrar; 500 caracteres; 50 por partida; solo lectura al cerrar? (valores no están en los documentos aprobados) | Sí, con esos valores. Son datos del jugador, sin relación con los hechos canónicos. **Resuelta: sí (10/12/2026).** |
| Q-2 | RF10 y RF11: ¿guardado automático sin botón «Guardar», lista completa sin paginación ni borrado, y «propias» = toda la base local? | Sí. El borrado exigiría cambiar el esquema (sin `ON DELETE CASCADE` y con triggers de inmutabilidad) y no está en RF11. **Resuelta: sí (10/12/2026).** |
| Q-3 | RF12 (crítica): ¿se aprueban los parámetros propuestos de §6 (4 lugares en todos los niveles; evidencias 5/8/7; 3 incriminatorias siempre; distractoras, indirectas, evasivos, coartadas falsas y testimonios contradictorios con los mínimos de la tabla) y que la puntuación no cambie con el nivel? | Sí. Mantener 3 incriminatorias y 4 lugares evita reabrir la puntuación de S3 y los límites de contrato. **Resuelta: sí (10/12/2026); los parámetros de Medio aplican con B3 y los de Difícil quedan pospuestos con B4.** |
| Q-4 | RF14 (crítica): ¿límite de pistas 3 / 1 / 0? El ejemplo del encargo era 3 / 2 / 1, pero `scope.md` dice «Sin pistas de ayuda» en Difícil. | 3 / 1 / 0, fiel a `scope.md` (Fácil «mayor», Medio «limitada», Difícil «sin»). Cambiar Difícil a 1 requeriría un cambio de alcance aprobado por el director. **Resuelta: 3 / 1 / 0 (10/12/2026).** |
| Q-5 | RF14 (crítica): ¿la pista es **A)** determinista por código con textos fijos sobre el progreso público, o **B)** selección determinista y redacción por IA (agente Pistas con validador y respaldo)? | A. Sin LLM no hay riesgo de filtración ni latencia en 7,69 GB de RAM, ni gate ni evals nuevas; B queda como mejora si sobra tiempo. Con A, el «agente Pistas» de CLAUDE.md §3B es un componente determinista; con B habría que añadir herramienta MCP, contrato, validador y evals. **Resuelta: A (10/12/2026). B no se implementa; mejora futura.** |
| Q-6 | ¿Las pistas penalizan la puntuación? | No: el límite por nivel ya es el coste; solo se muestra el número de pistas usadas. Mantiene P-1 de S3 (puntuación determinista e inalterada). **Resuelta: sin penalización (10/12/2026).** |
| Q-7 | Plazo y alcance de RF12 (crítica): con el 14/12 como fecha de demo, ¿Medio y Difícil completos, solo Medio, o ambos con Difícil condicionado al tiempo? | Aprobar por bloques (§12): B1 y B2 primero, B3 (Medio) después y B4 (Difícil) solo si hay margen. Medio y Difícil exigen cambiar motor, validador, contratos, narrativa, interrogatorio e interfaz, hoy fijados en 3 sospechosos. **Resuelta con alcance reducido (10/12/2026): B1 y B2 obligatorios; B3 condicionado al tiempo; B4 pospuesto (más estricto que la recomendación).** |
| Q-8 | S2-DEF-1 en los niveles nuevos: ¿la coartada del culpable de Medio y Difícil no debe estar centrada en la hora del robo? (en Fácil no se toca) | Sí, para no repetir el defecto en el código nuevo. **Resuelta: sí (10/12/2026); S4-R-32, condicionado a B3** (12/12/2026: aplica a Medio y Difícil). |

### 11.1 Preguntas nuevas (12/12/2026, Issue #50)

Las decisiones del director del 12/12/2026 se aplican tal cual. Las siguientes dudas **no son críticas** (no
bloquean la planificación) pero el director debe confirmarlas; hasta entonces rige la lectura literal indicada.

| ID | Pregunta | Lectura aplicada mientras tanto |
|---|---|---|
| Q-9 | a) La exculpatoria indirecta identifica por su oficio a un inocente: ¿honesto o mentiroso, o lo decide el motor? b) ¿Puede otro lugar, además del de los 2 honestos, contener 2 exculpatorias (p. ej. las de los 2 mentirosos)? | a) Lo decide el motor, sorteado. b) Sí: solo se exige que los 2 honestos estén juntos en el lugar que contiene sus 2 exculpatorias; la distribución 2/2/2/2 se cumple igualmente. |
| Q-10 | Con S4-R-35, el par de inocentes honestos es el único que se nombra mutuamente con el mismo lugar declarado (un mentiroso siempre declara un lugar distinto del de su acompañante), y un sospechoso que nadie nombra no puede ser honesto (los honestos siempre son nombrados por su pareja). ¿Se acepta que la comparación de testimonios delimite a los honestos (sin separar al culpable de los 2 mentirosos, que sigue exigiendo evidencias), o se debe evitar esa señal? Esto matiza «ser nombrado tampoco distingue a nadie». | Se acepta como deducción legítima por comparación: no revela al culpable. S4-AC-40(d) solo exige que nada separe por sí solo al culpable de los mentirosos. |
| Q-11 | «Oficio» de las indirectas: ¿es el rol público del sospechoso en el expediente (S2-R-29)? | Sí; el architect confirma el campo. |

## 12. Bloques de entrega propuestos (vertical slices)

Orden por valor para el Outcome, riesgo y plazo. Cada bloque es un Issue, una rama y un PR, y se
aprueba por separado.

| Bloque | Contenido | RF | Riesgo | Depende de |
|---|---|---|---|---|
| B1 | **Obligatorio.** Notas, lista de investigaciones, continuar y restauración de estado. Sin IA; reutiliza la persistencia y la normalización existentes | RF07, RF10, RF11 | Bajo | Q-1, Q-2 |
| B2 | **Obligatorio.** Pistas deterministas con la tabla nivel → límite 3/1/0 (Fácil operativo; Medio y Difícil ya parametrizados) | RF14 | Bajo | Q-4, Q-5, Q-6 |
| B3 | **Condicionado al tiempo.** Nivel Medio: motor, validador, narrativa, interrogatorio, selector e interfaz (incluye S4-R-32 y S4-BR-10). Si no está en verde el 12/12, Medio sigue «Próximamente» | RF12 | Alto | Q-3, Q-7, Q-8 |
| B4 | ~~**Pospuesto, fuera de este slice.**~~ **Condicionado al tiempo (12/12/2026, Issue #50, rama `feat/slice-4-hard-level`).** Nivel Difícil (sobre B3): motor `facts-engine-4`, catálogo `hard-v1`, validador, prompt evasivo, selector e interfaz (incluye S4-R-34..R-36). **Corte de seguridad: 13/12/2026 a las 12:00. Si T16 no está en verde, B4 se aplaza formalmente y Difícil sigue deshabilitado («Próximamente»)** | RF12 | Alto | B3 |

Evals con modelo real de B3: aparte y con autorización (S4-NFR-6). Las de B4 quedan pospuestas («no ejecutado», AC-34b).

### 12.1 Requisitos pospuestos (pendientes de RF12)

RF12 queda **incompleto**. Pendiente, conservado para trazabilidad. **Nota (12/12/2026, Issue #50, decisión del
director):** B4 deja de estar pospuesto y pasa a condicionado (§12). Esta lista solo rige si B4 se aplaza
formalmente (corte 13/12/2026 12:00, T16 no en verde); si B4 se entrega, solo permanece pendiente lo marcado «no ejecutado».

- Nivel Difícil completo (B4): 5 sospechosos; ~~evidencias 7 (3 incriminatorias, 4 exculpatorias, ≥ 2
  indirectas); ≥ 2 sospechosos evasivos; ≥ 2 coartadas falsas de inocentes; ≥ 1 par de testimonios
  contradictorios~~ (valores del 10/12, sustituidos el 12/12/2026) 8 evidencias 2/2/2/2 (3 incriminatorias,
  4 exculpatorias, 1 distractora); exactamente 2 indirectas; exactamente 2 evasivos; exactamente 2 coartadas
  falsas de inocentes; acompañantes y ≥ 1 par de testimonios contradictorios (S4-R-34..R-36); Difícil disponible
  en el selector.
- Requisitos: parte Difícil de S4-R-13..R-17 y S4-R-18 (evasivos, indirectas, testimonios).
- AC: S4-AC-19b, AC-22, AC-24c, AC-34b y la parte Difícil de AC-16, AC-17, AC-18 y AC-20.
- Decisiones técnicas del plan: discrepancias de S-4 (testimonios sin horas, S2) y prompt `suspect_reply`
  v4 (S4-D-11). (12/12/2026, Issue #50) El prompt `suspect_reply` v4 queda **sustituido** por el prompt independiente
  `suspect_reply.evasive.v1` (S4-R-36) con `suspect_reply.v3` intacto; el plan debe ajustarse (lo hace el architect,
  no el product-owner). Los testimonios se comparan por lugar declarado, sin horas.
  **Nota (13/12/2026, Issue #63):** los prompts activos pasan a `suspect_reply.v4` y `suspect_reply.evasive.v2`;
  `v3` y `evasive.v1` quedan intactos como evidencia.
- Si B3 no se entrega: también la parte Medio de esos requisitos y AC, y S4-R-32, S4-R-33, S4-BR-10, S4-BR-12, AC-35, AC-36 y AC-38.
- Mejora futura (no es RF12): redacción de pistas por IA (Q-5 B).

## 13. Pendientes de slices anteriores

Se mantienen documentados por petición del director. Este slice **no los resuelve** y no los da por
cerrados. Verificados en las specs y en `docs/ai-log.md` (LOG-021, LOG-022).

| Slice | Pendiente | Estado verificado | Fuente |
|---|---|---|---|
| S1 | NFR-6 (latencia y RAM; narrativa válida ≥ 7/10 y ≥ 9/10 con reintentos; mediana ≤ 180 s; RAM mínima ≥ 1 GB; 0/10 filtraciones; rúbrica ≥ 1,5/2) | **Sin aprobar**: la RAM no basta para la evaluación oficial. NFR-9: `qwen2.5:3b` se confirma solo si supera NFR-6 | S1 spec NFR-6 y NFR-9; S2-NFR-4 |
| S2 | D-10 (plazo de 60 s y 2 reintentos por turno) | **Provisional**; el architect propone los definitivos tras medir y el director los aprueba | S2 spec D-10; LOG-021 |
| S2 | Evaluación oficial (102 turnos) | **No ejecutada ni aprobada** | LOG-021 |
| S2 | Rúbrica de la evaluación oficial | Pendiente | LOG-021 |
| S2 | Defectos menores y limitaciones | Pendientes, documentados en el plan de S2 §13 | LOG-021; LOG-022 |
| S2 | S2-DEF-1 (el punto medio de la coartada del culpable revela la hora del robo) | **Pendiente globalmente**, sin tocar el motor de S1 (decisión del 07/12/2026). **No se declara resuelto**: S4-R-32 lo evita solo en Medio (B3) y, con B4, en Difícil (12/12/2026, Issue #50); Fácil lo conserva (10/12/2026, Issue #48, decisión del director). Relacionado con Q-8 | S2 spec §12 |
| S3 | S3-AC-30 (rúbrica humana de la retroalimentación con modelo real) | **«No ejecutado»**; sin aprobar | S3 spec AC-30; LOG-022 |
| S3 | S3-NFR-6 (umbrales de las evals) | **Sin aprobar** | S3 spec NFR-6; LOG-022 |
| S3 | S3-NFR-4 (latencia definitiva; plazo de 60 s provisional) | Pendiente de medir y aprobar | S3 spec NFR-4; LOG-022 |
| S3 | S3-NFR-7 (validación léxica, no semántica) | **Limitación declarada**: el smoke del 09/12/2026 mostró una distorsión de un hecho que pasó el validador; los hechos fiables son la evaluación y la solución revelada | S3 spec NFR-7; `architecture.md` §7 |

Nota: LOG-021 (antes del merge del PR #33) lista además como pendientes del director la pregunta
nueva para S2-AC-42, el feedback de S-10, el margen de RAM y la confirmación de fugas y rúbrica. Esos
pendientes **no se verificaron en esta etapa** y no se dan por resueltos.

## 14. Riesgos

- **Plazo.** Quedan 4 días hasta la demo. B3 es el de mayor riesgo y está condicionado; ~~B4 se pospone (Q-7)~~ B4 pasa a condicionado el 12/12/2026 (Issue #50), con corte de seguridad el 13/12/2026 a las 12:00: si T16 no está en verde, se aplaza formalmente. Riesgo añadido de B4: dos mentirosos, acompañantes y 2 evasivos aumentan el contexto y los falsos positivos de los validadores léxicos con el modelo de 3B, y no hay evals reales (AC-34b «no ejecutado»).
- **Impacto de RF12.** Hoy el motor, el validador (`V-f` = 3 sospechosos, `V-h` = 5 evidencias,
  `V-i` = 2/1/1/1), los contratos (`suspects` ≤ 3), el formulario de acusación y las pruebas asumen el
  nivel fácil. Medio y Difícil tocan todas esas capas.
- **Modelo de 3B.** Más sospechosos, secretos y coartadas falsas aumentan el contexto y los falsos
  positivos de los validadores léxicos; la calidad de sospechosos evasivos no se ha medido.
- **Latencia y RAM** (7,69 GB; NFR-6 de S1 sin aprobar): sin medir para Medio y Difícil.
- **Pistas.** Con textos fijos pueden resultar repetitivas y poco útiles; es el coste de garantizar que
  no filtran la solución. Una pista que nombra un sospechoso o un lugar no es una pista sobre el
  culpable, pero conviene revisar la redacción con el director.
- **Notas.** Acumulan texto libre del jugador; no entran en ningún prompt (S4-R-5).

## 15. Puerta de calidad SDD

- [x] Ambigüedades críticas = 0 (Q-1..Q-8 resueltas el 10/12/2026).
- [x] Términos del dominio definidos (§3).
- [x] Errores y límites documentados (§5, §8).
- [x] Fuera de alcance explícito (§10).
- [x] Estado «Aprobada» registrado por el director (10/12/2026, con alcance reducido).

Puerta SDD superada. RF12 no queda completo: ver §1.1 y §12.1.

**Revisión B4 (12/12/2026, Issue #50, decisión del director):** ambigüedades críticas = 0 con las decisiones
definitivas; términos nuevos o precisados definidos en §3 (indirecta, evasivo, testimonio contradictorio,
acompañante); errores y límites en S4-R-34..R-36, S4-AC-17 y S4-AC-39..AC-41; fuera de alcance actualizado en §10.
Dudas no críticas Q-9..Q-11 en §11.1. Estado «Aprobada» sin cambios: los cambios de B4 quedan **pendientes de
aprobación final del director** antes de pasar al architect. Si T16 no está en verde el 13/12/2026 a las 12:00,
B4 se aplaza formalmente y rige §12.1 sin cambios.
