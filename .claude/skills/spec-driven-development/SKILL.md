---
name: "spec-driven-development"
description: "Procedimiento SDD de Detective AI para redactar specs, aclarar ambigüedades y desglosar planes técnicos en docs/specs/. Precargada en product-owner y architect."
---

# Spec-Driven Development (SDD)

Esta Skill describe el procedimiento para producir artefactos SDD trazables.
Los principios están en CLAUDE.md §2 y §4. Aquí solo se describe **cómo**
aplicarlos.

## Entradas

- RF de `docs/scope.md` y documentos aprobados (`docs/outcome.md`,
  `docs/constraints.md`).
- Para el architect: una spec con estado "Aprobada".

## Procedimiento

### Paso 1 — Specify (product-owner)

1. Crea `docs/specs/<NNN>-<slug>/spec.md` a partir de
   [templates/spec.md](templates/spec.md). `NNN` es el número consecutivo de
   la spec.
2. Escribe los requisitos con ID `R<n>` en formato EARS:
   "CUANDO <evento> EL SISTEMA DEBE <respuesta>".
3. Escribe los criterios de aceptación con ID `AC<n>` en formato
   dado / cuando / entonces. Cada AC cita su `R<n>` y su `RF<nn>`.
4. Especifica solo la próxima entrega valiosa (vertical slice).

### Paso 2 — Clarify (product-owner)

Escribe cada ambigüedad como una pregunta numerada en la sección "Preguntas
abiertas" y márcala como crítica o no crítica. No resuelvas por tu cuenta lo
que no está en los documentos aprobados.

### Paso 3 — Puerta de calidad antes del plan

La spec solo puede pasar al architect si cumple todo lo siguiente:

- [ ] Ambigüedades críticas = 0.
- [ ] Términos del dominio definidos.
- [ ] Errores y límites documentados.
- [ ] Fuera de alcance explícito.
- [ ] Estado "Aprobada" registrado por el director.

### Paso 4 — Plan (architect)

Crea `plan.md` en la misma carpeta a partir de
[templates/plan.md](templates/plan.md). Incluye:

- componentes por capa (interfaz, dominio, IA);
- contratos y datos afectados;
- riesgos;
- estrategia de pruebas.

Marca las decisiones de stack, proveedor, seguridad o costos como
"Propuesta — pendiente de aprobación del director".

### Paso 5 — Tasks (architect)

En la sección "Tareas" del plan, cada tarea `T<n>` indica:

- objetivo;
- archivos;
- dependencias;
- AC cubiertos;
- test asociado.

Ninguna tarea deja decisiones abiertas.

## Resultado

Artefactos en `docs/specs/<NNN>-<slug>/` con trazabilidad
RF → R → AC → T → test.

## Restricciones

- El product-owner no redacta el plan ni las tareas. El architect no modifica
  R ni AC: si detecta discrepancias, las informa.
- No se especifica más allá de la entrega priorizada.

## Criterios de validación

- Todo AC es verificable y cita su R y su RF.
- Toda T cubre al menos un AC y tiene un test asociado.
- No queda ningún "TBD" sin una pregunta abierta asociada.
