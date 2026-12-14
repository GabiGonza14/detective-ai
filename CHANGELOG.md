# Historial de cambios

Todos los cambios se integraron en `main` mediante Pull Request. Las fechas son
las del merge. La trazabilidad completa (RF → spec → Issue → rama → PR) está en
[`docs/deliverables/traceability.md`](docs/deliverables/traceability.md) y el
detalle de cada tarea, en [`docs/ai-log.md`](docs/ai-log.md).

## [1.0.0] - Cierre del proyecto (sin publicar como etiqueta)

### 13/12/2026: cierre documental

- Documentación final: README, arquitectura final y comparación con la
  original, agentes, reglas de negocio y criterios de aceptación consolidados,
  matriz de temas, trazabilidad y este historial (Issue #71).
- Exclusión formal de RF13 (imágenes con IA) y del slice S5 por decisión del
  director.
- Registro de las evaluaciones finales con IA real (P0–P3) en LOG-037.

### 13/12/2026: prompts del sospechoso y presentación visual

- Prompts del sospechoso `suspect_reply.v4` y `suspect_reply.evasive.v2`
  (#64, Issue #63).
- Comparación diagnóstica v3/v4 con el modelo real (#67, Issue #66;
  resultados en el Issue #68).
- Prompts v5 y evasive.v3 probados y **descartados**; solo se integró su
  registro (#70, Issue #69).
- Retratos de los sospechosos en SVG generados por código, sin IA (#60,
  Issue #59), también en la acusación (#62, Issue #61).
- Diseño noir de las pantallas del juego y partida en escenas (#58, Issues
  #56 y #57).

### 12/12/2026: niveles de dificultad (Slice 4, B3 y B4)

- Nivel Medio jugable (#49, Issue #48).
- Nivel Difícil jugable (#51, Issue #50).
- Corrección: sin pistas temporales en las coartadas declaradas de los tres
  niveles (#53, Issue #52).
- SonarCloud: clasificación de código de producción y pruebas (#55,
  Issue #54).

### 10–11/12/2026: Slice 4 (B1 y B2) y rediseño

- Spec, plan y tareas del Slice 4 (#43, Issue #42).
- Notas, historial, reanudación de partidas y pistas deterministas (#45,
  Issue #44).
- Rediseño visual noir y página «Archivo de casos» (#47, Issue #46).

### 09–10/12/2026: Slice 3, acusación y evaluación

- Spec, plan y tareas (#35, Issue #34).
- Acusación final y evaluación determinista con proveedor Fake (#37,
  Issue #36).
- Agente Evaluador por MCP e interfaz de acusación y resultados (#39,
  Issue #38).
- Arnés de evaluación del Evaluador y ampliación de F-7 (#41, Issue #40).

### 08–09/12/2026: Slice 2, interrogatorio

- Spec y plan (#27, Issue #26).
- Interrogatorio con memoria por sospechoso y partida, proveedor Fake (#29,
  Issue #28).
- Herramienta MCP `suspect_reply` y ventana de historial por caracteres (#31,
  Issue #30).
- Calidad conversacional del sospechoso (#33, Issue #32).

### 04–07/12/2026: Slice 1, generación de casos

- Spec del Slice 1 (#13, Issue #12).
- Inicialización de las herramientas de backend y frontend (#15, Issue #14).
- Núcleo determinista del dominio de casos (#17, Issue #16).
- Contratos, generación narrativa y persistencia (#19, Issue #18).
- Servicio de generación de casos e interfaz web (#21, Issue #20).
- Gateway MCP y adaptador del proveedor de IA (#23, Issue #22).
- Evaluación con Ollama y evidencias canónicas (#25, Issue #24).

### 01/12/2026: preparación del proyecto

- AI Development Log (#1), CLAUDE.md y `.gitignore` (#3, Issue #2).
- Subagentes de desarrollo y reglas de permisos (#5, Issue #4).
- Skills de desarrollo (#7, Issue #6).
- Entrega preliminar: Outcome y arquitectura original (#9, Issue #8).
- Piloto de viabilidad de Ollama (#11, Issue #10).
