# Restricciones del proyecto - Detective AI

## Restricciones económicas

- Priorizar herramientas gratuitas y de código abierto.
- Utilizar IA local mediante Ollama siempre que sea viable.
- No contratar servicios de pago sin aprobación del director.
- Priorizar la ejecución local de la aplicación.

## Restricciones técnicas

- Utilizar Claude Code como agente principal de desarrollo.
- Implementar un sistema multiagente con roles definidos.
- Utilizar MCP para las integraciones relacionadas con IA.
- Utilizar Skills y archivos Markdown como contexto operativo.
- Separar la interfaz, la lógica de negocio y la capa de IA.
- Permitir el cambio de proveedor de IA sin modificar
  la lógica principal de la aplicación.

## Restricciones funcionales

- Cada caso debe tener una solución definida antes de comenzar.
- La identidad del culpable no podrá cambiar durante la partida.
- Los sospechosos solo podrán acceder a la información autorizada.
- Los casos deben respetar las reglas de su nivel de dificultad.
- Las imágenes generadas no podrán alterar los hechos del caso.
- Si falla la generación de imágenes, se utilizarán
  imágenes predeterminadas.
- La investigación podrá continuar sin imágenes generadas.
- *Nota (13/12/2026):* las tres restricciones anteriores no aplican a la
  versión entregada, porque RF13 quedó excluido (ver `scope.md`).

## Restricciones de calidad

- Aplicar SDD para definir las funcionalidades.
- Aplicar TDD en las reglas críticas del negocio.
- Realizar pruebas unitarias y automatizadas.
- Revisar el código generado por los agentes.
- Validar las respuestas y estructuras generadas por los LLM.
- No integrar cambios que incumplan los criterios de aceptación.
- Mantener trazabilidad entre requisitos, código y pruebas.

## Restricciones de seguridad

- No almacenar claves de API directamente en el código.
- No exponer la solución del caso al frontend durante la partida.
- Validar las entradas proporcionadas por el usuario.
- Limitar los permisos y herramientas de cada agente.
- Proteger los agentes contra intentos de manipulación
  de sus instrucciones (prompt injection).

## Restricciones de gestión

- El estudiante será el director del proyecto.
- Los agentes tendrán responsabilidades claramente definidas.
- Las decisiones importantes requerirán aprobación humana.
- Utilizar Git, branches, Issues y Pull Requests.
- Mantener commits con autoría identificable.
- Registrar el uso de IA en el AI Development Log.
- Mantener actualizadas las especificaciones del proyecto.

## Restricciones temporales

- Presentación y demostración: 14 de diciembre de 2026.
- Entrega final: 16 de diciembre de 2026, antes de las 5:30 PM.
- Priorizar una versión funcional antes de incorporar
  mejoras visuales y funcionalidades adicionales.