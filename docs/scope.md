# Alcance funcional - Detective AI

## Descripción

Detective AI es una aplicación web de investigación detectivesca
en la que el usuario debe resolver misterios ficticios mediante
interrogatorios, análisis de evidencias y razonamiento deductivo,
con el apoyo de agentes de inteligencia artificial.

## Funcionalidades incluidas

- RF01: Generar casos ficticios mediante IA generativa.
- RF02: Validar la coherencia de los casos generados.
- RF03: Consultar el expediente de una investigación.
- RF04: Interrogar a sospechosos mediante chat.
- RF05: Mantener la memoria conversacional de cada sospechoso.
- RF06: Consultar y descubrir evidencias.
- RF07: Registrar notas durante la investigación.
- RF08: Presentar una acusación final.
- RF09: Evaluar la acusación y proporcionar retroalimentación.
- RF10: Guardar y continuar investigaciones.
- RF11: Consultar el historial de investigaciones.
- RF12: Seleccionar el nivel de dificultad del caso.
- ~~RF13: Generar imágenes mediante IA para representar sospechosos, escenarios y evidencias.~~
  **Excluido** por decisión del director (13/12/2026); ver «Exclusiones formales».
- RF14: Solicitar pistas de ayuda según el nivel de dificultad.

## Niveles de dificultad

### Fácil

- Tres sospechosos.
- Evidencias directas.
- Sospechosos cooperativos.
- Mayor disponibilidad de pistas de ayuda.

### Medio

- Cuatro sospechosos.
- Evidencias distractoras.
- Secretos y coartadas falsas.
- Disponibilidad limitada de pistas de ayuda.

### Difícil

- Cinco sospechosos.
- Evidencias directas e indirectas.
- Testimonios contradictorios.
- Sospechosos evasivos.
- Sin pistas de ayuda.

## Límites de la versión inicial

- Aplicación web para un solo jugador.
- Misterios ficticios relacionados con robos.
- Entre tres y cinco sospechosos por caso.
- Interrogatorios mediante texto.
- Una solución definida e inmutable por cada caso.
- ~~Imágenes estáticas generadas mediante IA.~~ Excluido (RF13); ver «Exclusiones formales».

## Fuera del alcance

- Modo multijugador.
- Escenarios y personajes en 3D.
- Interrogatorios mediante voz.
- Generación de videos.
- Sistema de clasificación global.
- Aplicaciones móviles nativas.
- Investigación de casos reales.
- Generación de imágenes mediante IA (RF13) y el slice S5 que la implementaba.

## Exclusiones formales

- **RF13 y slice S5** (decisión del director, 13/12/2026, Issue #71). Se
  excluyen del alcance entregado por el cierre del desarrollo funcional antes
  de la presentación. La viabilidad de la generación local de imágenes **no se
  llegó a evaluar**: no se declara viable ni inviable. Los retratos de los
  sospechosos de la interfaz son SVG generados por código a partir de datos
  públicos del caso (Issues #59 y #61) y no implementan RF13.

## Criterio de éxito

El usuario puede seleccionar un nivel de dificultad, iniciar
una investigación, interrogar a los sospechosos, analizar
las evidencias, presentar una acusación y recibir una
evaluación coherente con la solución original del caso.