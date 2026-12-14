# Trazabilidad: RF → spec → Issue → rama → PR

Datos tomados de GitHub (`gh pr list` y `gh issue list`) y de `git log` el
13/12/2026. Todos los PR se integraron en `main` con merge commit.

## Resumen del repositorio

- 34 Pull Requests integrados (#1 a #70) y 37 Issues (#2 a #71).
- Ramas con el formato `<type>/<short-description>`. Las ramas integradas se
  conservan en `origin`, salvo tres que se borraron tras su merge:
  `feat/suspect-prompt-v4` (#64), `chore/diagnostic-prompt-comparison` (#67)
  y `feat/suspect-prompt-v5` (#70).
- 101 commits en `main` (67 sin merge). 65 llevan el trailer
  `Co-Authored-By: Claude …`, que identifica la participación de un agente
  de IA (`CLAUDE.md` §7).
- Hay dos identidades de autor en `main`: `GabiGonza14` (67 commits) y otra
  identidad local (34 commits). Los commits en los que participó un agente se
  distinguen por el trailer, no por el autor.
- Issues sin PR propio:
  - #65: comparación v3/v4, cerrada como *not planned* y sustituida por #66;
  - #68: resultados del diagnóstico v3/v4 (informativa; cerrada el
    13/12/2026 y conservada como evidencia);
  - #71: este cierre.

## RF → slice → spec → Issue / PR

| RF | Descripción | Slice | Spec | Issues → PR (rama) | Estado |
|---|---|---|---|---|---|
| RF01 | Generar casos mediante IA | S1 | [slice-1](../specs/slice-1/spec.md) | #12→#13 (`docs/slice-1-spec`); #16→#17 (`feat/case-domain`); #18→#19 (`feat/case-narrative-persistence`); #22→#23 (`feat/mcp-ai-integration`); #24→#25 (`feat/ollama-evaluation`) | Implementado |
| RF02 | Validar la coherencia | S1 | slice-1 | #16→#17; #52→#53 (`fix/temporal-alibi-clues`) | Implementado |
| RF03 | Consultar el expediente | S1 | slice-1 | #20→#21 (`feat/case-web-integration`) | Implementado |
| RF04 | Interrogar por chat | S2 | [slice-2](../specs/slice-2/spec.md) | #26→#27 (`docs/slice-2-spec`); #28→#29 (`feat/slice-2-interrogation`); #30→#31 (`feat/slice-2-mcp-suspect`); #32→#33 (`feat/slice-2-suspect-prompt-v2`); #63→#64 (`feat/suspect-prompt-v4`); #66→#67; #69→#70 | Implementado |
| RF05 | Memoria por sospechoso | S2 | slice-2 | #28→#29; #30→#31 | Implementado |
| RF06 | Consultar y descubrir evidencias | S1 | slice-1 | #20→#21; #24→#25 | Implementado |
| RF07 | Notas | S4 | [slice-4](../specs/slice-4/spec.md) | #42→#43 (`docs/slice-4-spec`); #44→#45 (`feat/slice-4-notes-hints`) | Implementado |
| RF08 | Acusación final | S3 | [slice-3](../specs/slice-3/spec.md) | #34→#35 (`docs/slice-3-spec`); #36→#37 (`feat/slice-3-accusation-fake`); #38→#39 (`feat/slice-3-evaluator-ui`); #61→#62 | Implementado |
| RF09 | Evaluar y retroalimentar | S3 | slice-3 | #36→#37; #38→#39; #40→#41 (`feat/slice-3-evaluator-smoke`) | Implementado |
| RF10 | Guardar y continuar | S4 | slice-4 | #44→#45 | Implementado |
| RF11 | Historial | S4 | slice-4 | #44→#45; #46→#47 (`feat/noir-ui-redesign`) | Implementado |
| RF12 | Nivel de dificultad | S1, S4 | slice-1, slice-4 | #44→#45; #48→#49 (`feat/slice-4-medium-level`); #50→#51 (`feat/slice-4-hard-level`); #52→#53 | Implementado; Difícil sin validar con el modelo real (S4-AC-34b no ejecutado) |
| RF13 | Imágenes con IA | S5 | — | — | **Excluido** por el director (13/12/2026) |
| RF14 | Pistas por nivel | S4 | slice-4 | #44→#45 | Implementado (determinista) |

El estado de cada criterio de aceptación está en
[`acceptance-criteria.md`](../specs/acceptance-criteria.md).

## Cambios transversales

| Tipo | Issues → PR (rama) |
|---|---|
| Gobierno y agentes | #1 (`docs/update-ai-log`); #2→#3 (`docs/claude-md`); #4→#5 (`chore/dev-subagents`); #6→#7 (`chore/dev-skills`) |
| Entrega preliminar y piloto | #8→#9 (`docs/preliminary-delivery`); #10→#11 (`docs/ollama-pilot`) |
| Herramientas | #14→#15 (`chore/project-init`); #54→#55 (`chore/sonarcloud-analysis-scope`) |
| Interfaz | #46→#47; #56 y #57→#58 (`style/noir-v3-scenes`); #59→#60 (`feat/svg-suspect-portraits`); #61→#62 (`feat/accusation-portraits`) |
| Cierre | #71 (`docs/final-documentation`) |
