---
name: "github-workflow"
description: "Procedimiento del orquestador de Detective AI para llevar un cambio de Issue a Pull Request, con revisiones previas al commit y puertas de autorización explícita del director."
---

# Flujo GitHub del orquestador

Esta Skill es el procedimiento operativo del flujo de CLAUDE.md §6 y §7.
**Invocarla no autoriza ninguna operación.** Cada puerta exige una
autorización explícita del director en su mensaje más reciente sobre esa
acción. Las reglas `ask` no resultaron efectivas en esta instalación, así que
el cumplimiento depende de esta comprobación.

## Entradas

- Tarea aprobada por el director (plan aprobado).
- Lista de archivos esperados.

## Procedimiento

### Paso 1 — Puerta A: crear el Issue y la rama

Solo si el director autorizó de forma explícita crear el Issue y la rama:

- Crea el Issue en español a partir de
  [templates/issue.md](templates/issue.md).
- Actualiza `main` (`git fetch` y comprobar que está sincronizada).
- Crea la rama `<type>/<slug>` en inglés.

### Paso 2 — Implementar y validar

- Trabaja según el plan.
- Después de cada invocación de un subagente, revisa `git status` y el diff.

### Paso 3 — Preparar y revisar el commit

1. `git add -- <rutas explícitas>`. Nunca uses `-A` ni `.`.
2. Revisa el diff preparado:
   - Comprueba con `git diff --cached --name-status` que la lista de archivos
     coincide exactamente con la esperada.
   - Verifica que no incluye PDF, `references/`, `.claude/settings.local.json`
     ni `.env`.
   - Busca patrones de credenciales en `git diff --cached`.
   - Ejecuta `git diff --cached --check`.

### Paso 4 — Puerta B: commit, push y Pull Request

Antes de continuar, confirma que el mensaje más reciente del director
autoriza **commit, push y PR** para esta tarea. Si no lo autoriza, detente y
pide autorización.

### Paso 5 — Commit

- Mensaje en inglés con Conventional Commits.
- Cuerpo con un resumen, la participación real de la IA (herramienta, modelo
  y rol) y `Refs #<n>`.
- Trailer solo si es una atribución verificable de la herramienta usada. En
  Claude Code: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`,
  ajustado al modelo real. No inventes identidades.

### Paso 6 — Push y Pull Request

- `git push -u origin <rama>`.
- Crea el PR en español hacia `main` a partir de
  [templates/pull-request.md](templates/pull-request.md), con `Closes #<n>`.
- Comprueba con `gh pr view` que el PR enlaza el Issue.

### Paso 7 — Después del merge

El director hace el merge. Después:

- Verifica que el PR está `MERGED` y que el Issue se cerró automáticamente.
- Sincroniza `main` con `git merge --ff-only origin/main`.

## Restricciones

- Nunca hagas merge, force-push, `reset`, `rebase`, borrado de ramas ni
  cambios de configuración de Git.
- No cierres Issues manualmente.
- No uses la autorización de una tarea para otra.

## Criterios de validación

- El PR enlaza el Issue y tiene `Closes #<n>`.
- El commit contiene `Refs #<n>` y solo atribuciones verificables.
- El diff integrado coincide con el diff revisado y autorizado.
