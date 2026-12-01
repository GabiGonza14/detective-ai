---
name: "project-code-review"
description: "Checklist de revisión de Detective AI (corrección, cumplimiento de la spec, calidad de pruebas y seguridad específica del juego) con criterios de severidad. Precargada en reviewer."
---

# Revisión de código

Esta Skill es el procedimiento para revisar el diff que entrega el
orquestador. El formato del informe está en la definición del agente reviewer.

## Entradas

El orquestador entrega:

- el diff;
- los resultados reales de las pruebas;
- la spec aplicable.

Si falta alguno, indícalo como "no verificado".

## Procedimiento

### Paso 1 — Trazar los criterios de aceptación

Para cada AC de la spec, localiza el código que lo implementa y la prueba que
lo cubre. Márcalo como cumple, no cumple o no verificado.

### Paso 2 — Recorrer la checklist

- **Corrección:** lógica, casos límite y manejo de errores.
- **Capas:** el dominio no depende de proveedores de IA ni de la interfaz.
- **Pruebas:**
  - hay evidencia de que fallaron antes de pasar;
  - no hay aserciones vacías ni triviales;
  - los mocks no ocultan la lógica que se quiere probar.
- **Seguridad específica de Detective AI:**
  - La solución del caso no aparece en las respuestas de la API, en el
    frontend ni en el prompt de los sospechosos.
  - Cada sospechoso recibe solo su contexto autorizado, y su memoria está
    aislada por sospechoso y por partida.
  - El texto del jugador se trata como dato y no se concatena como
    instrucción.
  - Las salidas del LLM se validan contra un esquema antes de usarse.
  - No hay secretos ni claves en el código, los logs ni las pruebas.
  - Las entradas del usuario están validadas y acotadas.
- **Simplicidad:** sin abstracciones ni código que la tarea no requiera.

### Paso 3 — Clasificar cada hallazgo

| Severidad | Criterio |
|---|---|
| Crítico | Rompe un AC, filtra la solución o el contexto privado, o abre una vía de inyección o de exposición de secretos |
| Importante | Defecto probable, caso límite sin cubrir o prueba ausente para un AC |
| Menor | Claridad o mantenibilidad sin impacto funcional |

### Paso 4 — Emitir el veredicto

- Si hay algún hallazgo crítico: "No aprobable".
- Si hay hallazgos importantes: "Aprobable con cambios".
- En cualquier otro caso: "Aprobable".

## Restricciones

- Cada hallazgo indica archivo:línea y la evidencia que lo respalda. No se
  incluyen opiniones de estilo.
- No propongas cambios fuera del alcance de la spec.

## Criterios de validación

- Cada AC está marcado.
- Cada hallazgo tiene evidencia y severidad.
- El veredicto es coherente con la tabla de severidades.
