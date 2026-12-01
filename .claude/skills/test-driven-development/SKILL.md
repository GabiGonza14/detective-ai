---
name: "test-driven-development"
description: "Ciclo TDD de Detective AI con ejecución centralizada en el orquestador: pruebas que fallan primero, implementación mínima y refactor con evidencia real. Precargada en qa-engineer y developer."
---

# Test-Driven Development (TDD) con ejecución centralizada

Esta Skill describe cómo aplicar Red → Green → Refactor cuando ningún subagente
puede ejecutar comandos. Los principios están en CLAUDE.md §4 y §8.

## Entradas

- Spec aprobada con sus criterios de aceptación (`AC<n>`).
- Tarea `T<n>` del plan.

## Procedimiento

### Paso 1 — Red: escribir las pruebas (qa-engineer)

- Escribe una prueba por cada AC y por cada caso límite.
- Nombra cada prueba `test_<rf>_<ac>_<comportamiento>`, por ejemplo
  `test_rf08_ac2_rejects_second_accusation`.
- En las pruebas unitarias, el LLM se sustituye por mocks o fakes. No hay red
  ni modelos reales.
- Pide la ejecución en la sección **Comandos solicitados**.

### Paso 2 — Confirmar el rojo (qa-engineer)

Con la salida real que devuelve el orquestador, comprueba que cada prueba
nueva **falla por la razón esperada** (aserción sobre el comportamiento
ausente). Un fallo por sintaxis, importación o configuración **no cuenta como
rojo**: corrige la prueba y vuelve a pedir la ejecución.

### Paso 3 — Validación del director

El orquestador presenta las pruebas en rojo y su salida. El director confirma
que representan los AC antes de que se implemente nada.

### Paso 4 — Green: implementación mínima (developer)

Escribe el código mínimo que hace pasar las pruebas. Pide la ejecución y
repite hasta obtener verde con la salida real. No modifiques las pruebas: si
crees que una es incorrecta, informa.

### Paso 5 — Refactor (developer)

Mejora el diseño sin cambiar el comportamiento. Pide la ejecución de la suite
completa y confirma que sigue en verde.

### Paso 6 — Trazabilidad (qa-engineer)

Construye una tabla AC → test → último resultado real (pasa / falla, con la
fecha de ejecución).

## Restricciones

- El developer no toca las pruebas. El qa-engineer no toca el código de
  producción.
- Nunca declares un resultado que no hayas recibido del orquestador.
- Las evaluaciones con modelos reales no forman parte de este ciclo. El
  qa-engineer las diseña solo cuando el orquestador lo indica.

## Criterios de validación

- Hay evidencia del rojo (salida real) antes del verde.
- La suite completa está en verde tras el refactor.
- Cada AC tiene al menos una prueba trazada.
