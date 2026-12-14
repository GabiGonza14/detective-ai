# Matriz de temas del curso y su aplicación en Detective AI

Asignatura DSaIA-242. Esta matriz recoge solo aplicaciones **reales**, cada
una con evidencia verificable en el repositorio o en GitHub.

La correspondencia entre temas y contenidos de los Temas 4 a 10 sigue la
tabla de `CLAUDE.md` §2. El director indicó el contenido de los Temas 1 a 3
(13/12/2026). El material de los laboratorios no estaba disponible.

| Tema | Contenido | Aplicación en el proyecto | Evidencia |
|---|---|---|---|
| 1–3 | Historia y cronología de la IA | Contenido introductorio y de contexto: sitúa la IA generativa y los LLM que usa el proyecto, pero no se traduce en un componente ni en una práctica concreta del repositorio. | — |
| 4 | Ingeniería de software frente a vibe coding | Cada cambio sigue el ciclo Issue → rama → PR con puertas de aprobación humana (Gate A antes de implementar, Gate B antes de integrar). La arquitectura se separa en capas: interfaz, dominio y adaptador de IA. Las decisiones se toman con evidencia: los prompts v5 se midieron con el modelo real y se descartaron al empeorar las métricas frente a v4. | `CLAUDE.md` §5–§6; [`architecture-final.md`](../architecture/architecture-final.md); LOG-036 en [`ai-log.md`](../ai-log.md); PR #70 |
| 5 | IA local, RAG y MCP | La inferencia es local con Ollama y `qwen2.5:3b`. El gateway MCP `detective-ai-gateway` usa transporte stdio y el SDK oficial (`mcp==1.28.0`), con las herramientas `case_narrate`, `suspect_reply` y `accusation_feedback`. RAG no se usa por decisión de arquitectura: el contexto de cada agente es estructurado y acotado. | `backend/gateway/`; `backend/pyproject.toml`; PR #11, #23 y #31; `CLAUDE.md` §11 |
| 6 | Agentes y multiagentes | Hay dos grupos de agentes. **Desarrollo:** un orquestador y cinco subagentes con mínimo privilegio (sin Bash ni Git). **Juego:** narrador del caso, un Sospechoso por instancia con contexto aislado y el Evaluador de la acusación. Las pistas y la coherencia se resuelven de forma determinista, sin agente. No se usaron agentes en la nube. | `.claude/agents/`; [`agents.md`](../architecture/agents.md); PR #5 |
| 7 | Skills | Cinco Skills sin scripts ni ampliación de permisos: `spec-driven-development`, `test-driven-development`, `project-code-review`, `github-workflow` y `ai-development-log`. Tres de ellas se precargan en los subagentes. | `.claude/skills/`; PR #7 |
| 8 | Herramientas de escritorio y CLI | Se usaron Claude Code Desktop como orquestador, `git` y `gh` para Issues y PR, `ruff`, `pytest`, `vitest`, `tsc` y `playwright`, y la CLI de Ollama. Los arneses de evaluación son CLI propias (`evals/s1`, `evals/s2`, `evals/s3`). | [`README.md`](../../README.md); `evals/*/README.md` |
| 9 | SDD, TDD y ODD | **SDD:** una spec, un plan y unas tareas por slice, con requisitos EARS y criterios de aceptación. **TDD:** fase Red validada por el director antes de implementar; las pruebas se vieron fallar primero. **ODD:** ajustes menores y documentación (como este cierre). | `docs/specs/slice-1..4/`; [`acceptance-criteria.md`](../specs/acceptance-criteria.md); `backend/tests/`, `frontend/src/**/*.test.*` |
| 10 | Flujos con IA y buenas prácticas de producción | La IA solo interviene donde hace falta generar texto; el resto es determinista (motor de hechos, evaluación de la acusación, pistas). Toda salida del LLM se valida contra un esquema y reglas propias, con reintento acotado y fallback o error controlado. Los prompts están versionados. Se mitiga el prompt injection y se ejecutan evaluaciones con el modelo real con puertas de RAM. SonarCloud analiza el código. | Validadores S-n y F-n; `backend/gateway/prompts/`; `evals/`; `.sonarcloud.properties` (PR #55); LOG-037 |

## Temas sin aplicación

- **RAG, LangGraph, n8n, PostgreSQL y Docker en ejecución:** se excluyeron por
  decisión de arquitectura (`CLAUDE.md` §11).
- **Agentes en la nube:** no se usaron; la ejecución es local.
