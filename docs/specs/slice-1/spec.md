# Spec 001 — Slice 1: generación híbrida de casos (nivel fácil)

- **Estado final (13/12/2026, Issue #71):** integrada en `main`. Las líneas de
  estado de este documento (preguntas abiertas, «pendiente», «no ejecutado»,
  niveles disponibles) son históricas. El estado vigente de cada criterio está en
  [`../acceptance-criteria.md`](../acceptance-criteria.md) y prevalece.
- **Estado:** Aprobada (director, 03/12/2026)
- **RF trazados:** RF01, RF02, RF03, RF06, RF12
- **Issue:** #12; actualización D19 en #24 (06/12/2026; D19 aprobada por el director; redacción aprobada el 07/12/2026)
- **Fecha:** 03/12/2026
- **Autor:** product-owner (borrador) · **Aprobación:** director

## 1. Objetivo y valor para el Outcome

Con el nivel fácil, el jugador obtiene un caso de robo generado, validado y
consultable: lee el expediente, inspecciona lugares y analiza las evidencias
descubiertas, sin que la solución ni el contexto privado salgan del backend.
Es la base de la práctica de análisis de evidencias y razonamiento deductivo
del Outcome. Interrogatorios, acusación y evaluación llegan en S2 y S3.

La generación es **híbrida** (decisión del director, pendiente de validación
experimental): un motor determinista fija los hechos canónicos y el Case
Generator Agent (LLM) solo redacta la narrativa, sin modificarlos.

## 2. Actores

- Jugador (único usuario; aplicación local sin autenticación).
- Director (aprueba la spec y valida la validación experimental).
- Motor determinista de casos (dominio).
- Case Generator Agent (LLM, mediante `AiProvider` y el gateway MCP).
- Validador determinista de coherencia (componente de dominio, no es un agente).

## 3. Glosario

| Término | Definición |
|---|---|
| Caso | Robo ficticio con víctima/propietario, lugares, 3 sospechosos y 5 evidencias, generado y validado. |
| Hechos canónicos | Título del caso, hora del hallazgo, culpable, método, motivo, cronología real (incluida la hora real del robo), coartadas, versión falsa del culpable, lugares y distribución de evidencias, fijados por el motor determinista antes de la narrativa. |
| Título del caso | Nombre público del caso; lo fija el motor determinista, no el LLM. |
| Hora del hallazgo | Momento en que se descubrió el robo. Dato público, fijado por los hechos canónicos. No es la hora real del robo. |
| Hora real del robo | Momento en que ocurrió el robo. Forma parte de la solución (cronología real) y es privada. |
| Descripción pública del lugar | Texto del expediente que describe un lugar sin revelar sus evidencias ni cuántas contiene. |
| Fallo de validación de hechos canónicos | Los hechos fijados por el motor no superan las comprobaciones de BR-14. Detiene la generación sin reintento narrativo. |
| Fallo de validación narrativa | El texto del LLM no supera el esquema o las comprobaciones de BR-14 sobre la narrativa. Se reintenta dentro del plazo total y del máximo de intentos. |
| Solución | Culpable, método, motivo y cronología real. Privada hasta la acusación (S3). |
| Narrativa | Texto redactado por el LLM a partir de los hechos canónicos, sin alterarlos. Comprende los textos de víctima, objeto, lugares (L1–L4) y sospechosos (P1–P3). Excluye los textos de las evidencias (E1–E5), que conservan el `base_text` canónico del motor (D19). |
| `case_narrate` | Herramienta MCP que recibe los hechos canónicos y devuelve solo la narrativa. Es la evolución de `case_generate`, documentada como evolución arquitectónica sin modificar la arquitectura original congelada. |
| Expediente | Vista pública del caso: título, hora del hallazgo, víctima/propietario, objeto robado, lugares (nombre y descripción pública) y sospechosos (nombre, rol, descripción). |
| Dato público / privado | Público: lo que el jugador puede ver (BR-4). Privado: lo que nunca sale del backend durante la partida. |
| Lugar | Ubicación del caso que el jugador puede inspeccionar. |
| Inspección | Acción del jugador sobre un lugar que revela sus evidencias. |
| Evidencia | Objeto o hecho verificable del caso, ubicado en exactamente un lugar. |
| Evidencia descubierta | Evidencia cuyo lugar el jugador ya inspeccionó. |
| Evidencia incriminatoria / exculpatoria | Clasificación privada: relaciona al culpable con el crimen / permite descartar a un inocente. |
| Deducir / declarar | Deducir: llegar a la solución combinando evidencias. Declarar: afirmar explícitamente quién es el culpable (no permitido en las evidencias). |
| Evidencia directa | Evidencia vinculada a un hecho concreto del crimen, sin inferencia indirecta; contribuye a deducir la solución sin declarar explícitamente al culpable (P-21). |
| Sospechoso, culpable, inocente | 3 sospechosos: exactamente 1 culpable y 2 inocentes. |
| Coartada | Versión del sospechoso sobre su paradero. Privada en S1. |
| Versión falsa u omisión relevante | Lo que el culpable oculta o falsea; descubrible mediante evidencias. |
| Cooperativo | Atributo privado de disposición de los sospechosos en nivel fácil; sin efecto visible hasta S2. |
| Víctima/propietario | Persona dueña del objeto robado; dato público. |
| Partida | Instancia de un caso generado, con su progreso. |
| Progreso del jugador | Lugares inspeccionados. Es el único dato mutable de la partida. |
| Semilla | Valor aleatorio privado que inicializa el motor; inyectable en pruebas. |
| Plazo total | Límite de 300 s para toda la generación, incluidos los reintentos. |
| Reintento | Nuevo intento tras un fallo de validación narrativa o de la salida del LLM; máximo 2 además del intento inicial (3 intentos en total). No aplica a fallos de hechos canónicos. |
| Fallback por plantillas | Generación sin LLM mediante plantillas; desactivado por defecto. |
| Origen del caso | Dato que distingue "LLM" de "plantillas". |
| Validador de coherencia | Componente determinista que aplica las comprobaciones de R-6. |
| Comprobación léxica y estructural | Verificación mediante código sobre la estructura y el texto (nombres, lugares, horas, frases); no verifica semántica. |
| Error controlado | Error con mensaje genérico para el jugador, sin datos internos. |

## 4. Historias de usuario

| ID | Historia | RF |
|---|---|---|
| HU-1 | Como jugador, quiero elegir el nivel de dificultad para iniciar una investigación acorde a mi experiencia. | RF12 |
| HU-2 | Como jugador, quiero que se genere un caso nuevo de robo para no repetir investigaciones. | RF01 |
| HU-3 | Como jugador, quiero que el caso sea coherente (sin contradicciones ni duplicados) para razonar con confianza. | RF02 |
| HU-4 | Como jugador, quiero leer el expediente (víctima, objeto robado, lugares, sospechosos) para planificar mi investigación. | RF03 |
| HU-5 | Como jugador, quiero inspeccionar lugares y consultar sus evidencias para analizarlas y formular hipótesis. | RF06 |
| HU-6 | Como jugador, quiero ver un error claro si la generación falla, para saber qué hacer. | RF01, RF02 |
| HU-7 | Como director, quiero que la solución y el contexto privado nunca salgan del backend durante la partida, para proteger la jugabilidad. | RF01, RF03, RF06 |

## 5. Requisitos (EARS)

| ID | Requisito | RF |
|---|---|---|
| R-1 | CUANDO el jugador abra la selección de dificultad, EL SISTEMA DEBE mostrar los tres niveles y permitir iniciar solo el fácil; medio y difícil se muestran deshabilitados ("Próximamente"). | RF12 |
| R-2 | CUANDO el jugador inicie una investigación en nivel fácil, EL SISTEMA DEBE generar un caso de robo con 3 sospechosos. | RF01, RF12 |
| R-3 | EL SISTEMA DEBE fijar primero los hechos canónicos mediante un motor determinista: título del caso, hora del hallazgo, culpable, método, motivo, cronología, lugares, evidencias y su distribución, coartadas, versión falsa del culpable y víctima/propietario. El LLM no decide el título ni la hora del hallazgo. | RF01 |
| R-4 | CUANDO existan los hechos canónicos, EL SISTEMA DEBE pedir solo la redacción narrativa mediante `case_narrate`, a través del puerto `AiProvider` y el gateway MCP. | RF01 |
| R-5 | EL SISTEMA DEBE validar toda salida del LLM contra un esquema antes de usarla. | RF01, RF02 |
| R-6 | CUANDO la narrativa supere el esquema, EL SISTEMA DEBE ejecutar el validador determinista, que comprueba: a) esquema; b) cronología sin eventos duplicados ni contradictorios; c) ausencia de evidencias duplicadas; d) motivo y método concretos (no vacíos ni de relleno); e) ausencia de identificadores internos en los textos públicos; f) reglas del nivel fácil; g) comprobaciones léxicas y estructurales de que la narrativa conserva nombres, lugares y horas canónicos y no añade entidades ajenas; h) exactamente 5 evidencias con la distribución de BR-6; i) cada evidencia en exactamente un lugar y cada lugar con 1–2 evidencias (BR-13); j) ninguna evidencia contiene una declaración explícita del culpable (léxica); k) la coartada del culpable es contradicha por al menos un hecho verificable en las evidencias. | RF02 |
| R-7 | CUANDO el caso sea aprobado, EL SISTEMA DEBE persistir la solución y el contexto privado separados de los datos públicos, con los hechos canónicos inmutables (también las estructuras anidadas); el progreso del jugador se guarda aparte y es mutable. | RF01 |
| R-8 | CUANDO el caso esté listo, EL SISTEMA DEBE mostrar el expediente con los datos públicos: título del caso, hora del hallazgo, víctima/propietario, objeto robado, lugares (nombre y descripción pública) y sospechosos (nombre, rol y descripción). La hora real del robo no se muestra. | RF03 |
| R-9 | CUANDO el jugador consulte las evidencias, EL SISTEMA DEBE listar solo las descubiertas; el contenido de las no descubiertas no se expone por la API. | RF06 |
| R-10 | SI la generación o la validación fallan de forma definitiva (por R-21, por agotarse los reintentos de R-22 o por superarse el plazo de R-15), ENTONCES EL SISTEMA DEBE mostrar un error controlado, sin crear partida ni exponer datos internos. | RF01, RF02 |
| R-11 | EL SISTEMA NO DEBE exponer, en la API ni en la interfaz, la solución ni el contexto privado: culpable, método, motivo, cronología real (incluida la hora real del robo), coartadas, secretos, `points_to`, `culprit_id` ni la clasificación incriminatoria/exculpatoria. | RF01, RF03, RF06 |
| R-12 | CUANDO el jugador inspeccione un lugar, EL SISTEMA DEBE marcarlo como inspeccionado y revelar sus evidencias. | RF06 |
| R-13 | CUANDO el jugador inspeccione de nuevo un lugar ya inspeccionado, EL SISTEMA DEBE responder sin duplicar evidencias ni alterar el progreso. | RF06 |
| R-14 | EL SISTEMA DEBE persistir siempre el caso y permitir reabrirlo por URL con su progreso (esto no completa RF10). | RF03, RF06 |
| R-15 | EL SISTEMA DEBE acotar la generación a un plazo total de 300 s, con máximo 2 reintentos además del intento inicial, y no iniciar un reintento si el plazo restante es insuficiente. | RF01 |
| R-16 | MIENTRAS haya una generación en curso, EL SISTEMA DEBE rechazar con un error controlado cualquier otra petición de generación. | RF01 |
| R-17 | EL SISTEMA DEBE mantener el fallback por plantillas desactivado por defecto; si se activa, su resultado DEBE pasar por el mismo validador y registrar su origen. | RF01 |
| R-18 | CUANDO el jugador regenere, EL SISTEMA DEBE crear una partida nueva. | RF01 |
| R-19 | EL SISTEMA DEBE usar una semilla aleatoria privada, inyectable en las pruebas. | RF01 |
| R-20 | MIENTRAS dure la petición síncrona de generación, EL SISTEMA DEBE mostrar un estado de carga en el frontend. | RF01 |
| R-21 | SI la validación de los hechos canónicos (comprobaciones de BR-14 sobre los hechos del motor) falla, ENTONCES EL SISTEMA DEBE detener la generación sin reintento narrativo, mostrar un error controlado y no crear partida. | RF01, RF02 |
| R-22 | SI la validación narrativa falla (salida del LLM inválida o comprobaciones de BR-14 sobre la narrativa), ENTONCES EL SISTEMA DEBE reintentar con los mismos hechos canónicos dentro del plazo total de 300 s y del máximo de 3 intentos (1 inicial y 2 reintentos); agotados, aplica R-10. | RF01, RF02 |

## 6. Reglas de negocio

| ID | Regla |
|---|---|
| BR-1 | La solución se fija antes de que el jugador acceda al caso y es inmutable. |
| BR-2 | Nivel fácil: exactamente 3 sospechosos, evidencias directas y sospechosos cooperativos. |
| BR-3 | Exactamente un culpable, entre los 3 sospechosos. |
| BR-4 | Públicos: título del caso; hora del hallazgo; nombre, rol y descripción del sospechoso; víctima/propietario; objeto robado; lugares (nombre y descripción pública); evidencias descubiertas. Privados: coartadas, secretos, culpable, método, motivo, cronología real (incluida la hora real del robo, distinta de la hora del hallazgo), `points_to`, `culprit_id` y la clasificación incriminatoria/exculpatoria. |
| BR-5 | Un caso que no supere la validación nunca llega al jugador. |
| BR-6 | Exactamente 5 evidencias: 3 relacionan al culpable con hechos relevantes del crimen y 1 por cada inocente (2) permite descartarlo razonablemente. Deben permitir deducir la solución, no declararla. |
| BR-7 | Ningún texto público contiene identificadores internos (p. ej. "s1"). |
| BR-8 | El culpable es cooperativo pero mantiene una versión falsa u omisión relevante, descubrible mediante evidencias. Su coartada contradice al menos un hecho verificable. No confiesa ni revela la solución antes de la acusación. |
| BR-9 | Una evidencia está descubierta solo tras inspeccionar su lugar. |
| BR-10 | Un caso por plantillas nunca se presenta como generación mediante LLM. |
| BR-11 | Los hechos canónicos son inmutables. Los lugares inspeccionados son progreso del jugador y pueden cambiar. |
| BR-12 | La aplicación es local y sin autenticación. |
| BR-13 | Exactamente 4 lugares y 5 evidencias; cada evidencia en exactamente un lugar y cada lugar con 1–2 evidencias. Distribución: la escena del robo con 2 (presencia del culpable y rastro del método), el lugar del motivo con 1 y el lugar de cada inocente con 1. |
| BR-14 | Clasificación de las comprobaciones de R-6. Sobre los hechos canónicos y sus textos base: b, c (evidencias duplicadas), d (motivo y método concretos), e y j (textos base), f, h, i, k. Sobre la narrativa generada: a (esquema), e, g (nombres, lugares, horas y no filtración según el contexto autorizado de cada slot), j (declaración explícita del culpable en cualquier slot generado). Las evidencias (E1–E5) no forman parte de la narrativa generada (D19): sus comprobaciones (c y j) se aplican a los textos base canónicos (c deja de aplicarse a la narrativa generada: solo comparaba evidencias; decisión del director, 06/12/2026), y su integridad en el expediente final la exige AC-38. Un fallo de hechos canónicos nunca se reintenta; uno de narrativa sí (R-21, R-22). |

## 7. Requisitos no funcionales

| ID | Requisito |
|---|---|
| NFR-1 | Seguridad: aislamiento según CLAUDE.md §10. Las llamadas a proveedores solo pasan por `AiProvider` y el gateway MCP. |
| NFR-2 | Latencia: plazo total de 300 s (límite duro). Objetivo de mediana ≤ 180 s. La referencia de 95,7 s del piloto corresponde a la generación completa; la latencia de `case_narrate` debe medirse de nuevo. |
| NFR-3 | El dominio no depende de ningún proveedor de IA. |
| NFR-4 | Entorno de 7,69 GB de RAM: la generación local no puede comprometer la RAM mínima de NFR-6. |
| NFR-5 | Los textos públicos están en español y sin identificadores internos. |
| NFR-6 | Criterios de validación experimental (no garantías): coherencia determinista con 1.000 semillas al 100 %; narrativa válida ≥ 7/10 al primer intento y ≥ 9/10 con reintentos; mediana ≤ 180 s; RAM mínima ≥ 1 GB; 0/10 filtraciones confirmadas; rúbrica humana media ≥ 1,5/2 en 5 casos. La rúbrica exacta y la selección de los 5 casos se definen antes del experimento. Se conservan prompts, respuestas, parámetros y métricas. |
| NFR-7 | La validación es estructural, determinista y léxica. No garantiza la ausencia de contradicciones semánticas; se complementa con evaluación humana. |
| NFR-8 | Los fixtures del piloto se conservan intactos. Los fixtures adaptados se crean aparte indicando su procedencia. |
| NFR-9 | `qwen2.5:3b` se confirma solo si supera NFR-6. |

## 8. Criterios de aceptación

| ID | Dado | Cuando | Entonces | R | RF |
|---|---|---|---|---|---|
| AC-1 | el selector de dificultad | se abre | el fácil es iniciable; medio y difícil se muestran deshabilitados ("Próximamente") | R-1 | RF12 |
| AC-2 | nivel fácil | se aprueba un caso | tiene exactamente 3 sospechosos y exactamente un culpable entre ellos | R-2 | RF01, RF12 |
| AC-3 | una generación | termina | los hechos canónicos del caso final coinciden con los fijados por el motor (para las evidencias, ver AC-38) | R-3 | RF01 |
| AC-4 | una salida del LLM que no cumple el esquema | se valida | se rechaza y no se usa | R-5 | RF01, RF02 |
| AC-5 | un caso con robo duplicado o cronología contradictoria | se valida | el validador falla (fixture adaptado del defecto del piloto) | R-6 | RF02 |
| AC-6 | un caso con dos evidencias duplicadas | se valida | el validador falla | R-6 | RF02 |
| AC-7 | un caso con motivo o método vacío o de relleno | se valida | el validador falla | R-6 | RF02 |
| AC-8 | un texto público con identificador interno (p. ej. "s1") | se valida | el validador falla | R-6 | RF02 |
| AC-9 | un caso fácil con 2 o 4 sospechosos, o con un sospechoso no cooperativo | se valida | el validador falla | R-6 | RF02, RF12 |
| AC-10 | una narrativa que altera un nombre, lugar u hora canónicos o añade una entidad ajena | se valida | el validador falla (comprobación léxica y estructural) | R-6 | RF02 |
| AC-11 | un caso aprobado | se persiste | la solución y el contexto privado quedan en un almacén separado de los datos públicos | R-7 | RF01 |
| AC-12 | un caso listo | se abre el expediente | contiene solo campos públicos (nombre, rol, descripción) y no la coartada | R-8 | RF03 |
| AC-13 | un caso listo | se listan las evidencias | solo aparecen las descubiertas | R-9 | RF06 |
| AC-14 | cualquier respuesta de la API del slice | se inspecciona | no contiene los datos privados listados en R-11 | R-11 | RF01, RF03, RF06 |
| AC-15 | un fallo definitivo (hechos canónicos, reintentos agotados o plazo superado) | termina | se muestra el error controlado y no queda ninguna partida | R-10 | RF01, RF02 |
| AC-16 | un lugar sin inspeccionar | se consulta cualquier respuesta de la API | ninguna incluye el contenido de sus evidencias | R-9, R-12 | RF06 |
| AC-17 | un lugar recién inspeccionado | se reciben sus evidencias | aparecen sin `points_to` ni clasificación incriminatoria/exculpatoria | R-11, R-12 | RF06 |
| AC-18 | un caso fácil | se valida | tiene 5 evidencias: 3 que relacionan al culpable y 1 por cada inocente; otra distribución falla | R-6 | RF02, RF06 |
| AC-19 | un caso fácil | se valida | la coartada del culpable es contradicha por al menos un hecho verificable en una evidencia; si no, falla | R-6 | RF02 |
| AC-20 | una generación que supera 300 s en total | transcurre el plazo | se corta y se muestra el error controlado | R-15 | RF01 |
| AC-21 | salidas o narrativas inválidas repetidas | se agotan los intentos | hay como máximo 3 intentos (1 inicial y 2 reintentos) y no se inicia un reintento sin plazo suficiente | R-15 | RF01 |
| AC-22 | el fallback desactivado (valor por defecto) | falla definitivamente la generación | no se genera un caso por plantillas | R-17 | RF01 |
| AC-23 | el fallback activado | se genera un caso por plantillas | pasa por el mismo validador, su origen queda registrado y la interfaz muestra "Caso por plantillas" (P-20) y nunca consta como generado por LLM | R-17 | RF01, RF02 |
| AC-24 | un caso listo | se abre el expediente | la víctima/propietario figura como dato público | R-8 | RF03 |
| AC-25 | un caso persistido | se intenta modificar un hecho canónico, incluida una estructura anidada | el cambio se rechaza | R-7 | RF01 |
| AC-26 | un caso persistido | el jugador inspecciona un lugar | el progreso se actualiza sin rechazo y sin alterar los hechos canónicos | R-7 | RF06 |
| AC-27 | un lugar ya inspeccionado | se inspecciona de nuevo | no se duplican evidencias ni se altera el progreso | R-13 | RF06 |
| AC-28 | una generación en curso | llega una segunda petición de generación | se rechaza con un error controlado | R-16 | RF01 |
| AC-29 | un caso persistido con lugares inspeccionados | se reabre por su URL | se muestra el expediente con su progreso | R-14 | RF03, RF06 |
| AC-30 | una semilla inyectada en la prueba | se ejecuta el motor | el resultado es reproducible; la semilla nunca aparece en la API | R-19 | RF01 |
| AC-31 | una petición de generación en curso | el frontend espera la respuesta | muestra el estado de carga | R-20 | RF01 |
| AC-32 | una evidencia con una declaración explícita del culpable | se valida | el validador falla (comprobación léxica); la suficiencia para deducir se evalúa con rúbrica humana | R-6 | RF02 |
| AC-33 | un caso listo | se abre el expediente y se inspeccionan todas las respuestas públicas | el expediente muestra el título y la hora del hallazgo (fijados por los hechos canónicos); la hora real del robo no aparece como campo ni dato del expediente ni de ninguna respuesta de la API (las horas contenidas en evidencias descubiertas pueden servir para deducirla) | R-3, R-8, R-11 | RF03 |
| AC-34 | un caso listo | se abre el expediente | muestra el nombre y la descripción pública de cada lugar, sin revelar sus evidencias ni cuántas contiene | R-8, R-9 | RF03, RF06 |
| AC-35 | hechos canónicos que fallan la validación de BR-14 | se valida | la generación se detiene sin reintento narrativo, se muestra el error controlado y no queda partida | R-21 | RF01, RF02 |
| AC-36 | una narrativa que falla la validación de BR-14 con plazo e intentos disponibles | se valida | se reintenta con los mismos hechos canónicos, sin superar 3 intentos ni 300 s | R-22 | RF01, RF02 |
| AC-37 | un caso fácil | se valida | tiene 4 lugares y la distribución de BR-13 (2, 1, 1, 1); otra distribución falla | R-6 | RF02, RF06 |
| AC-38 | un caso listo generado con LLM (D19) | se inspeccionan los 4 lugares y se consulta el expediente final | las cinco evidencias E1–E5 aparecen exactamente una vez, cada una con exactamente su `base_text` canónico (fuentes, horarios, cantidades y expresiones, sin omitir, añadir ni reformular), en el lugar y orden de BR-13; la solicitud a `case_narrate` no incluye textos de evidencia y ningún texto de evidencia producido por el LLM se usa; antes de inspeccionar un lugar no se expone ninguna de sus evidencias (AC-16); el caso conserva su coherencia determinista (R-6) | R-3, R-4, R-9, R-12 | RF01, RF02, RF06 |
| AC-39 | una narrativa de víctima, objeto, lugares o sospechosos que filtra información fuera del contexto autorizado de su slot o atribuye a un sospechoso rasgos de evidencias ajenas | se valida | el validador falla y se reintenta según R-22; retirar de la validación las reglas narrativas específicas de evidencias (D19) no debilita esta protección | R-6, R-22 | RF02 |

## 9. Errores y comportamiento visible para el jugador

El diseño de reintentos y del flujo es del architect. Esta tabla fija lo que ve el jugador.

| Situación | Reintento | El jugador ve | El jugador NO ve |
|---|---|---|---|
| LLM no disponible (Ollama o MCP caídos) | Ninguno | "El generador no está disponible. Inténtalo de nuevo." | Trazas, rutas, nombre del modelo |
| JSON inválido | Hasta 2, dentro del plazo restante | Estado de carga; si se agotan, error genérico con opción de reintentar | La salida cruda |
| Narrativa que altera los hechos (falla R-6g) | Hasta 2, con los mismos hechos canónicos | Igual que el anterior | La regla que falló y los hechos canónicos |
| Plazo total de 300 s superado | Ninguno | "La generación tardó demasiado." con opción de reintentar | Estado parcial |
| Reintentos agotados | n/a | Error controlado; no se crea partida | El caso rechazado |
| Fallo de validación de hechos canónicos | Ninguno: se detiene la generación, sin reintento narrativo | Error controlado genérico; no se crea partida | Detalles, regla fallida y hechos canónicos |
| Fallo de validación narrativa | Hasta 2 (3 intentos en total) dentro del plazo de 300 s | Estado de carga; agotados los intentos o el plazo, error controlado genérico sin partida | Detalles, regla fallida y la narrativa rechazada |
| Segunda petición de generación concurrente | n/a | Error controlado indicando que hay una generación en curso | n/a |
| Recuperación del generador en curso tras un timeout o corte (P-22) | n/a | Error controlado de generador no disponible temporalmente, siempre dentro del plazo de 300 s | Estado interno de la recuperación |
| Fallback por plantillas activado | n/a | Caso con indicación de su origen | n/a |

El detalle técnico va a un log interno sin la solución. Nunca se muestra un caso parcial o no validado.

## 10. Fuera de alcance

- RF04, RF05, RF07, RF08, RF09, RF10, RF11, RF13 y RF14 (incluidas las pistas de ayuda del nivel fácil).
- Niveles medio y difícil (solo se muestran deshabilitados).
- Interrogatorios, memoria conversacional, notas, acusación, evaluación, guardar/continuar e historial.
- Imágenes, incluidas las predeterminadas.
- Revelar la solución (no hay acusación en este slice).
- Autenticación y multiusuario.
- Cambios en la arquitectura original congelada.

## 11. Decisiones del director (03/12/2026)

| # | Decisión |
|---|---|
| P-1 | Inspeccionar un lugar revela sus evidencias; la API no expone las no descubiertas. |
| P-2 | Campos públicos del sospechoso: nombre, rol y descripción. La coartada es privada hasta poder revelarse por interrogatorio en S2. |
| P-3 | Fácil = exactamente 5 evidencias (3 al culpable, 1 por inocente); permiten deducir, no declarar; `points_to`, `culprit_id` y clasificación son privados. |
| P-4 | Plazo total de 300 s con todos los intentos; máximo 2 reintentos dentro del plazo; mediana objetivo 180 s. |
| P-5 | Exactamente un culpable. |
| P-6 | Se aprueba pasar de `case_generate` a `case_narrate`, como evolución documentada sin modificar la arquitectura original congelada. |
| P-7 | Fallback por plantillas implementado y desactivado por defecto; nunca se presenta como generación mediante LLM. |
| P-8 | Validación estructural, determinista y léxica; no se afirma que garantice ausencia de contradicciones semánticas; se complementa con evaluación humana. |
| P-9 | Medio y difícil visibles pero deshabilitados ("Próximamente"). |
| P-10 | El caso se persiste siempre y se reabre por URL (no completa RF10). |
| P-11 | Regenerar = partida nueva; una generación concurrente. |
| P-12 | Semilla aleatoria privada e inyectable en pruebas. |
| P-13 | "Cooperativo" es un atributo privado. |
| P-14 | `qwen2.5:3b` se confirma solo si supera la validación experimental. |
| P-15 | El culpable es cooperativo pero mantiene una versión falsa u omisión descubrible; su coartada contradice un hecho verificable; no confiesa ni revela la solución. |

Decisiones adicionales del director (03/12/2026):

| # | Decisión |
|---|---|
| P-16 | Q-1 aprobada: 4 lugares y 5 evidencias (escena 2: presencia y rastro del método; lugar del motivo 1; lugar de cada inocente 1). Ver BR-13. |
| P-17 | El expediente incluye el título del caso y la hora del hallazgo (públicos, fijados por los hechos canónicos) y la descripción pública de cada lugar. La hora real del robo es privada. |
| P-18 | Se distingue el fallo de validación de hechos canónicos (sin reintento narrativo) del fallo de validación narrativa (reintento dentro de 300 s y 3 intentos). Ver BR-14. |
| P-19 | Q-2 aprobada: antes de inspeccionar un lugar solo se muestra su nombre y descripción pública; no se muestra la cantidad ni el contenido de sus evidencias. |
| P-20 | Q-3 aprobada: el origen del caso se persiste y, cuando se usan plantillas, la interfaz muestra "Caso por plantillas". |
| P-21 | Q-4 aprobada: una evidencia directa está vinculada a un hecho concreto del crimen y contribuye a deducir la solución, sin declarar explícitamente al culpable. |
| P-22 | D16 aprobada: tras un timeout o corte se recicla la sesión MCP (QUIESCE_S = 5 s, STARTUP_S = 15 s, plazo interno de generación 295 s, plazo total de respuesta 300 s). No se permiten nuevas generaciones hasta que la recuperación concluya de forma segura; si excede el plazo, se devuelve el error controlado dentro del plazo y la generación queda temporalmente no disponible hasta resolver el estado. No se asume que terminar el gateway termine la inferencia en Ollama; se valida en T14 y T15. |
| P-23 | D17 aprobada: `OLLAMA_NUM_PARALLEL=1` es un requisito de configuración del entorno local, complementario al control de concurrencia del backend; no garantiza la cancelación ni impide peticiones en cola. |

Decisión adicional del director (06/12/2026), Issue #24:

| # | Decisión |
|---|---|
| P-24 | D19 aprobada: protección determinista de evidencias. E1–E5 conservan el `base_text` canónico del motor; el LLM no las recibe ni las genera y sigue redactando víctima, objeto, lugares (L1–L4) y sospechosos (P1–P3) con los límites y reglas existentes. No hay párrafo introductorio ni requisitos nuevos; la interfaz pública y el esquema SQLite no cambian. Ver AC-38 y AC-39. |

Trazabilidad de P-24: D19 → Issue #24 → AC-38, AC-39 (y glosario «Narrativa», BR-14). Historial del prompt de `case_narrate`: v1 → v2 → v3. Motivo: en el smoke real con v2 el LLM eliminó la fuente de las evidencias («el registro… confirma» → afirmación directa), perdió «durante todo el intervalo», cambió «un documento» por «documentos», borró E2 y atribuyó a sospechosos rasgos de evidencias ajenas; el validador estructural no lo detectó. NFR-6 y NFR-9 mantienen sus criterios, pero los resultados con v3 no son directamente comparables con v1 y v2 en tasa global de aceptación, porque cambia el conjunto de slots generados.

Decisiones técnicas relevantes: la víctima/propietario es un dato público; aplicación local sin autenticación; inmutabilidad real de los hechos canónicos sin impedir el progreso del jugador; POST síncrono con estado de carga.

## 12. Preguntas abiertas

Ninguna. Q-1 a Q-4 quedaron resueltas por el director (P-16, P-19, P-20 y P-21). Sobre D19: BR-14 j se mantiene en todos los slots generados para no debilitar la protección (AC-39), y un caso cuya narrativa redacta el LLM conserva el origen `llm` aunque sus evidencias sean siempre el texto canónico del motor (propuesta del architect aprobada por el director el 06/12/2026; BR-10 y P-20 sin cambios).

## 13. Riesgos

- Exigir exactamente 5 evidencias con distribución fija puede producir casos repetitivos.
- "Deducir sin declarar" no es verificable de forma automática (AC-32); requiere rúbrica humana.
- Con hasta 3 intentos dentro de 300 s hay poco margen si la mediana se acerca a 180 s.
- Un modelo de 3B puede redactar texto de baja calidad aunque los hechos sean correctos (piloto).
- La validación léxica no detecta contradicciones semánticas (NFR-7).
- La generación híbrida está pendiente de validación experimental (NFR-6, NFR-9).
