# Detective AI — Outcome (entrega preliminar)

**Asignatura:** DSaIA-242 · Proyecto Final
**Fecha:** 2 de diciembre de 2026

## Problema

Los juegos de investigación tradicionales suelen tener historias, diálogos y pistas predeterminadas. Esto limita la libertad del usuario para investigar, hacer preguntas y explorar distintas hipótesis. Además, una vez resuelto el misterio, disminuye el interés por volver a jugar el mismo caso.

## Usuario objetivo

Personas interesadas en videojuegos de investigación y misterio.

## Outcome

El usuario podrá practicar su pensamiento crítico, su razonamiento deductivo y el análisis de evidencias mediante investigaciones ficticias e interactivas. Podrá interrogar sospechosos, examinar evidencias, formular hipótesis y presentar una acusación final, y recibirá retroalimentación sobre sus conclusiones y su razonamiento.

## Solución propuesta

Detective AI es una aplicación web para un solo jugador en la que el usuario resuelve misterios ficticios de robos. Cada caso se generará con IA y el jugador podrá interrogar a los sospechosos mediante chat de texto, de modo que el jugador no dependa de diálogos fijos.

## Aplicación de IA generativa

La IA generativa se empleará para crear los casos, generar las respuestas de los sospechosos durante los interrogatorios por chat, proporcionar retroalimentación sobre la acusación final y generar imágenes estáticas de sospechosos, escenarios y evidencias. Las operaciones que puedan resolverse mediante reglas deterministas se implementarán con código, y las salidas de los modelos se validarán antes de utilizarse.

## Enfoque multiagente

Se distinguen dos grupos de agentes: los agentes de desarrollo, utilizados durante la construcción del software, y los agentes del videojuego, previstos para su funcionamiento durante las investigaciones.

- **Agentes de desarrollo:** un equipo de subagentes de IA, coordinado por un orquestador, que apoya la construcción del software bajo la dirección del estudiante. El estudiante aprueba las decisiones importantes.
- **Agentes del videojuego:** roles previstos dentro de la aplicación para la generación de casos, la interpretación de sospechosos con contexto autorizado, la evaluación de la acusación, las pistas y las imágenes. La coherencia y las reglas de dificultad se comprueban con validación determinista.

## Alcance de la versión inicial

Incluye las siguientes funcionalidades:

- Generar casos con IA y validar su coherencia.
- Consultar el expediente de la investigación.
- Interrogar a sospechosos por chat, con memoria conversacional propia de cada uno.
- Consultar y descubrir evidencias, y registrar notas.
- Presentar una acusación final y recibir su evaluación con retroalimentación.
- Guardar y continuar investigaciones, y consultar su historial.
- Seleccionar el nivel de dificultad y solicitar pistas según ese nivel.
- Generar imágenes con IA para sospechosos, escenarios y evidencias (RF13). Esta funcionalidad forma parte del alcance, pero su viabilidad tecnológica está pendiente de validación. Si falla, se usarán imágenes predeterminadas y la investigación continuará.

Niveles de dificultad:

| Nivel | Sospechosos | Características | Pistas |
|---|---|---|---|
| Fácil | 3 | Evidencias directas; sospechosos cooperativos | Mayor disponibilidad |
| Medio | 4 | Evidencias distractoras; secretos y coartadas falsas | Limitadas |
| Difícil | 5 | Evidencias directas e indirectas; testimonios contradictorios; sospechosos evasivos | Sin pistas |

Cada caso tiene una única solución, definida antes de comenzar e inmutable.

## Fuera de alcance

Modo multijugador, escenarios y personajes en 3D, interrogatorios por voz, generación de videos, clasificación global, aplicaciones móviles nativas e investigación de casos reales.

## Restricciones

- Se prioriza la IA local y las herramientas gratuitas y de código abierto.
- La interfaz, la lógica de negocio y la capa de IA estarán separadas, de modo que se pueda cambiar de proveedor de IA sin modificar la lógica principal.
- La solución del caso no se expone al jugador antes de la acusación final.
- Cada sospechoso solo accede a su información autorizada.

## Criterio de éxito observable

El usuario puede seleccionar un nivel de dificultad, iniciar una investigación, interrogar a los sospechosos, analizar las evidencias, formular hipótesis, presentar una acusación y recibir una evaluación de sus conclusiones y razonamiento, coherente con la solución original del caso.
