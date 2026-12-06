# Regresión de la prueba de aceptación — slice 1 (Issue #20)

Evidencia de la comparación campo a campo de los hechos canónicos de las
semillas 0 a 999 del motor determinista, antes y después de las
correcciones textuales y gramaticales autorizadas por el director el
05/12/2026 (LOG-015).

## Alcance y método

- **Línea base:** `CaseFactsEngine` con `easy-v1` / `facts-engine-1`, volcada
  antes de cualquier corrección de la prueba de aceptación.
- **Resultado:** `CaseFactsEngine` con `easy-v2` / `facts-engine-2`.
- **Comparación:** se recorre el JSON canónico completo de cada caso
  (`CanonicalCase.model_dump(mode="json")`). Cualquier diferencia fuera de
  los campos autorizados cuenta como cambio inesperado.
- **Campos autorizados** (solo texto y versiones): `victim.relation`,
  `victim.base_description`, `stolen_item.base_description`,
  `suspects[].public.role`, `suspects[].public.base_description`,
  `suspects[].private.authorized_facts[0..2]`,
  `suspects[].private.declared_alibi.base_text`, `evidence[].base_text`,
  `catalog_version` (`easy-v1` → `easy-v2`) y `engine_version`
  (`facts-engine-1` → `facts-engine-2`).
- **Significado de las coartadas:** para cada sospechoso se comprueba que no
  cambian `location_key`, el intervalo, las horas citadas ni la plantilla. La
  plantilla se compara tras normalizar la mención del lugar (con o sin
  artículo) y «tranquilo/tranquila».

Las semillas son las de las pruebas deterministas, no las de partidas
reales. Todos los nombres son ficticios.

## Resultado

- Semillas comparadas: 1.000.
- Cambios inesperados: **0**.
- Coartadas comprobadas: 3.000. Con significado cambiado: **0**.
- Sin cambios en culpable, método, motivo, cronología, selección de
  personajes y lugares ni distribución de evidencias.
- Versiones: `catalog_version` y `engine_version` cambian en las 1.000
  semillas, exactamente de v1 a v2.

### Cambios por campo

- `catalog_version`: 1000
- `engine_version`: 1000
- `evidence[].base_text`: 5000
- `stolen_item.base_description`: 1000
- `suspects[].private.authorized_facts[0]`: 3000
- `suspects[].private.authorized_facts[1]`: 3000
- `suspects[].private.authorized_facts[2]`: 1158
- `suspects[].private.declared_alibi.base_text`: 3000
- `suspects[].public.base_description`: 3000
- `suspects[].public.role`: 945
- `victim.base_description`: 386
- `victim.relation`: 386

## Validación asociada

- Hashes de AC-30 (semillas 0, 1, 2, 3, 7, 42, 99, 123, 500 y 999)
  regenerados para `easy-v2` / `facts-engine-2` con aprobación del director.
  Los valores están en `backend/tests/unit/test_facts_engine.py`
  (`GOLDEN_CASE_SHA256`) y en LOG-015.
- `pytest` 859/859, NFR-6 1000/1000, plantillas 1000/1000.
- Reproducibilidad: un caso se reproduce con la semilla, `CATALOG_VERSION` y
  `ENGINE_VERSION`. Para reproducir una versión antigua hace falta el código
  de esa versión (el commit correspondiente), no basta con sus
  identificadores.

## Muestras (hasta 6 por campo)

## evidence[].base_text (5000 cambios)
- semilla 0:
  - antes: La cámara de Cámara Acorazada muestra a Lucía Arriaga allí durante todo el intervalo entre las 19:11 y las 20:07.
  - después: La cámara de la cámara acorazada muestra a Lucía Arriaga allí durante todo el intervalo entre las 19:11 y las 20:07.
- semilla 0:
  - antes: La cámara de Pasillo de Carga registró a Carla Echeverría entre las 19:19 y las 19:39.
  - después: La cámara del pasillo de carga registró a Carla Echeverría entre las 19:19 y las 19:39.
- semilla 0:
  - antes: El informe de la inspección de Pasillo de Carga señala lo siguiente: El panel de Pasillo de Carga muestra un acceso con código de mantenimiento, clave que solo conoce fotógrafo de lotes.
  - después: El informe de la inspección del pasillo de carga señala lo siguiente: El panel del pasillo de carga muestra un acceso con código de mantenimiento, clave que solo conoce la fotógrafa de lotes.
- semilla 0:
  - antes: Varias personas vieron a Andrés Vidal en Almacén de Lotes de forma continua entre las 19:10 y las 19:53.
  - después: Varias personas vieron a Andrés Vidal en el almacén de lotes de forma continua entre las 19:10 y las 19:53.
- semilla 0:
  - antes: En Patio de Entrada apareció una nota de Carla Echeverría que menciona un acuerdo de reventa con un comprador privado, con un comprador privado como posible beneficiario.
  - después: En el patio de entrada apareció una nota de Carla Echeverría que menciona un acuerdo de reventa con un comprador privado; el posible beneficiario sería un comprador privado.
- semilla 1:
  - antes: Entre los papeles de Gabinete de Curiosidades hay un documento sobre una humillación pública que no había perdonado, relacionado con Adriana Zubiri.
  - después: Entre los papeles del gabinete de curiosidades hay un documento de Adriana Zubiri sobre una humillación pública que no había perdonado.

## stolen_item.base_description (1000 cambios)
- semilla 0:
  - antes: Pieza valiosa conservada en Casa de Subastas Ardiles, cuya desaparición motivó la denuncia.
  - después: Pieza valiosa conservada en la Casa de Subastas Ardiles, cuya desaparición motivó la denuncia.
- semilla 1:
  - antes: Pieza valiosa conservada en Mansión Villaverde, cuya desaparición motivó la denuncia.
  - después: Pieza valiosa conservada en la Mansión Villaverde, cuya desaparición motivó la denuncia.
- semilla 2:
  - antes: Pieza valiosa conservada en Museo de Artes Plásticas Almenar, cuya desaparición motivó la denuncia.
  - después: Pieza valiosa conservada en el Museo de Artes Plásticas Almenar, cuya desaparición motivó la denuncia.
- semilla 3:
  - antes: Pieza valiosa conservada en Mansión Villaverde, cuya desaparición motivó la denuncia.
  - después: Pieza valiosa conservada en la Mansión Villaverde, cuya desaparición motivó la denuncia.
- semilla 4:
  - antes: Pieza valiosa conservada en Mansión Villaverde, cuya desaparición motivó la denuncia.
  - después: Pieza valiosa conservada en la Mansión Villaverde, cuya desaparición motivó la denuncia.
- semilla 5:
  - antes: Pieza valiosa conservada en Hotel Costanera, cuya desaparición motivó la denuncia.
  - después: Pieza valiosa conservada en el Hotel Costanera, cuya desaparición motivó la denuncia.

## suspects[].private.authorized_facts[0] (3000 cambios)
- semilla 0:
  - antes: Trabaja como catalogador en Casa de Subastas Ardiles.
  - después: Trabaja como catalogador en la Casa de Subastas Ardiles.
- semilla 0:
  - antes: Trabaja como fotógrafo de lotes en Casa de Subastas Ardiles.
  - después: Trabaja como fotógrafa de lotes en la Casa de Subastas Ardiles.
- semilla 0:
  - antes: Trabaja como cliente habitual en Casa de Subastas Ardiles.
  - después: Es clienta habitual de la Casa de Subastas Ardiles.
- semilla 1:
  - antes: Trabaja como mayordomo en Mansión Villaverde.
  - después: Trabaja como mayordoma en la Mansión Villaverde.
- semilla 1:
  - antes: Trabaja como jardinero en Mansión Villaverde.
  - después: Trabaja como jardinera en la Mansión Villaverde.
- semilla 1:
  - antes: Trabaja como jefe de cocina en Mansión Villaverde.
  - después: Trabaja como jefe de cocina en la Mansión Villaverde.

## suspects[].private.authorized_facts[1] (3000 cambios)
- semilla 0:
  - antes: Declara haber estado en Almacén de Lotes entre las 19:10 y las 19:53.
  - después: Declara haber estado en el almacén de lotes entre las 19:10 y las 19:53.
- semilla 0:
  - antes: Declara haber estado en Patio de Entrada entre las 19:00 y las 20:00.
  - después: Declara haber estado en el patio de entrada entre las 19:00 y las 20:00.
- semilla 0:
  - antes: Declara haber estado en Cámara Acorazada entre las 19:11 y las 20:07.
  - después: Declara haber estado en la cámara acorazada entre las 19:11 y las 20:07.
- semilla 1:
  - antes: Declara haber estado en Gabinete de Curiosidades entre las 18:30 y las 19:30.
  - después: Declara haber estado en el gabinete de curiosidades entre las 18:30 y las 19:30.
- semilla 1:
  - antes: Declara haber estado en Jardín de Invierno entre las 18:16 y las 19:38.
  - después: Declara haber estado en el jardín de invierno entre las 18:16 y las 19:38.
- semilla 1:
  - antes: Declara haber estado en Vestíbulo Principal entre las 18:32 y las 19:31.
  - después: Declara haber estado en el vestíbulo principal entre las 18:32 y las 19:31.

## suspects[].private.authorized_facts[2] (1158 cambios)
- semilla 0:
  - antes: Conoce a Ignacio Barrera, dueña de la casa de subastas.
  - después: Conoce a Ignacio Barrera, dueño de la casa de subastas.
- semilla 0:
  - antes: Conoce a Ignacio Barrera, dueña de la casa de subastas.
  - después: Conoce a Ignacio Barrera, dueño de la casa de subastas.
- semilla 0:
  - antes: Conoce a Ignacio Barrera, dueña de la casa de subastas.
  - después: Conoce a Ignacio Barrera, dueño de la casa de subastas.
- semilla 1:
  - antes: Conoce a Gonzalo Pinedo, propietaria de la mansión.
  - después: Conoce a Gonzalo Pinedo, propietario de la mansión.
- semilla 1:
  - antes: Conoce a Gonzalo Pinedo, propietaria de la mansión.
  - después: Conoce a Gonzalo Pinedo, propietario de la mansión.
- semilla 1:
  - antes: Conoce a Gonzalo Pinedo, propietaria de la mansión.
  - después: Conoce a Gonzalo Pinedo, propietario de la mansión.

## suspects[].private.declared_alibi.base_text (3000 cambios)
- semilla 0:
  - antes: Estuve en Almacén de Lotes entre las 19:10 y las 19:53, sin moverme de allí.
  - después: Estuve en el almacén de lotes entre las 19:10 y las 19:53, sin moverme de allí.
- semilla 0:
  - antes: Pasé ese rato en Patio de Entrada, tranquilo, entre las 19:00 y las 20:00.
  - después: Pasé ese rato en el patio de entrada, tranquila, entre las 19:00 y las 20:00.
- semilla 0:
  - antes: Estuve en Cámara Acorazada entre las 19:11 y las 20:07, sin moverme de allí.
  - después: Estuve en la cámara acorazada entre las 19:11 y las 20:07, sin moverme de allí.
- semilla 1:
  - antes: Pasé ese rato en Gabinete de Curiosidades, tranquilo, entre las 18:30 y las 19:30.
  - después: Pasé ese rato en el gabinete de curiosidades, tranquila, entre las 18:30 y las 19:30.
- semilla 1:
  - antes: Estuve en Jardín de Invierno entre las 18:16 y las 19:38, sin moverme de allí.
  - después: Estuve en el jardín de invierno entre las 18:16 y las 19:38, sin moverme de allí.
- semilla 1:
  - antes: Me encontraba en Vestíbulo Principal ocupándome de mis tareas entre las 18:32 y las 19:31.
  - después: Me encontraba en el vestíbulo principal ocupándome de mis tareas entre las 18:32 y las 19:31.

## suspects[].public.base_description (3000 cambios)
- semilla 0:
  - antes: Andrés Vidal trabaja como catalogador en Casa de Subastas Ardiles.
  - después: Andrés Vidal trabaja como catalogador en la Casa de Subastas Ardiles.
- semilla 0:
  - antes: Carla Echeverría trabaja como fotógrafo de lotes en Casa de Subastas Ardiles.
  - después: Carla Echeverría trabaja como fotógrafa de lotes en la Casa de Subastas Ardiles.
- semilla 0:
  - antes: Lucía Arriaga trabaja como cliente habitual en Casa de Subastas Ardiles.
  - después: Lucía Arriaga es clienta habitual de la Casa de Subastas Ardiles.
- semilla 1:
  - antes: Adriana Zubiri trabaja como mayordomo en Mansión Villaverde.
  - después: Adriana Zubiri trabaja como mayordoma en la Mansión Villaverde.
- semilla 1:
  - antes: Elena Quiroga trabaja como jardinero en Mansión Villaverde.
  - después: Elena Quiroga trabaja como jardinera en la Mansión Villaverde.
- semilla 1:
  - antes: Esteban Calvo trabaja como jefe de cocina en Mansión Villaverde.
  - después: Esteban Calvo trabaja como jefe de cocina en la Mansión Villaverde.

## suspects[].public.role (945 cambios)
- semilla 0:
  - antes: Fotógrafo de lotes
  - después: Fotógrafa de lotes
- semilla 0:
  - antes: Cliente habitual
  - después: Clienta habitual
- semilla 1:
  - antes: Mayordomo
  - después: Mayordoma
- semilla 1:
  - antes: Jardinero
  - después: Jardinera
- semilla 3:
  - antes: Tutor de los hijos
  - después: Tutora de los hijos
- semilla 4:
  - antes: Mayordomo
  - después: Mayordoma

## victim.base_description (386 cambios)
- semilla 0:
  - antes: Ignacio Barrera, dueña de la casa de subastas, denunció la desaparición del manuscrito iluminado del lote estrella.
  - después: Ignacio Barrera, dueño de la casa de subastas, denunció la desaparición del manuscrito iluminado del lote estrella.
- semilla 1:
  - antes: Gonzalo Pinedo, propietaria de la mansión, denunció la desaparición del violín antiguo del salón de música.
  - después: Gonzalo Pinedo, propietario de la mansión, denunció la desaparición del violín antiguo del salón de música.
- semilla 3:
  - antes: Julián Tapia, propietaria de la mansión, denunció la desaparición del violín antiguo del salón de música.
  - después: Julián Tapia, propietario de la mansión, denunció la desaparición del violín antiguo del salón de música.
- semilla 4:
  - antes: Rodrigo Ferrer, propietaria de la mansión, denunció la desaparición del collar de perlas de la familia.
  - después: Rodrigo Ferrer, propietario de la mansión, denunció la desaparición del collar de perlas de la familia.
- semilla 9:
  - antes: Joaquín Mena, dueña de la casa de subastas, denunció la desaparición del jarrón de porcelana de la dinastía Ming.
  - después: Joaquín Mena, dueño de la casa de subastas, denunció la desaparición del jarrón de porcelana de la dinastía Ming.
- semilla 10:
  - antes: Andrés Vidal, directora del museo, denunció la desaparición de la escultura de bronce «El Viajero».
  - después: Andrés Vidal, director del museo, denunció la desaparición de la escultura de bronce «El Viajero».

## victim.relation (386 cambios)
- semilla 0:
  - antes: dueña de la casa de subastas
  - después: dueño de la casa de subastas
- semilla 1:
  - antes: propietaria de la mansión
  - después: propietario de la mansión
- semilla 3:
  - antes: propietaria de la mansión
  - después: propietario de la mansión
- semilla 4:
  - antes: propietaria de la mansión
  - después: propietario de la mansión
- semilla 9:
  - antes: dueña de la casa de subastas
  - después: dueño de la casa de subastas
- semilla 10:
  - antes: directora del museo
  - después: director del museo
