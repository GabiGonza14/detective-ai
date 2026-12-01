---
name: "ai-development-log"
description: "Procedimiento del orquestador de Detective AI para registrar una entrada LOG-NNN en docs/ai-log.md con hechos verificables, intervención humana, validación y estado real."
---

# Registro en el AI Development Log

Esta Skill es el procedimiento para añadir entradas a `docs/ai-log.md`
conforme a CLAUDE.md §12.

## Entradas

- Actividades realmente realizadas en la tarea.
- Evidencia: Issue, rama, commits y PR.
- Decisiones, revisiones y autorizaciones del director.

## Procedimiento

### Paso 1 — Número

Lee la última entrada de `docs/ai-log.md` y usa el siguiente `LOG-NNN`
consecutivo.

### Paso 2 — Campos

Mantén el orden y el estilo de las entradas existentes:

1. Fecha
2. Fase
3. Herramienta IA (con versión, si se conoce)
4. Modelo
5. Modo
6. Agente / Rol
7. Tarea
8. Resultado
9. Problemas detectados
10. Intervención humana
11. Validación
12. Limitaciones pendientes (si las hay)
13. Evidencia
14. Estado

### Paso 3 — Hechos e hipótesis

Separa de forma explícita los hechos comprobados (con su evidencia) de las
hipótesis no verificadas. Registra también los intentos fallidos y los errores
propios.

### Paso 4 — Estado real

El estado describe solo lo que ya ocurrió:

- No declares un PR integrado ni un Issue cerrado antes de que suceda.
- Si el commit o el PR están pendientes de autorización, dilo.

### Paso 5 — Seguimiento de entradas anteriores

Si cambió el estado de una entrada anterior (por ejemplo, se integró su PR),
añade al final de esa entrada una línea:

`- Seguimiento (registrado en LOG-NNN): …`

No reescribas su contenido original.

### Paso 6 — Ubicación

Registra la entrada en la misma rama y el mismo PR que el trabajo que
documenta.

## Restricciones

- No inventes resultados, validaciones ni aprobaciones.
- No declares pruebas ejecutadas que no se ejecutaron.
- No incluyas secretos ni datos personales innecesarios.

## Criterios de validación

- Cada afirmación tiene evidencia o está marcada como hipótesis.
- El estado coincide con la realidad del repositorio y de GitHub en el momento
  de escribirlo.
- La numeración es consecutiva.
