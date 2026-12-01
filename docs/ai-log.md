# AI Development Log - Detective AI

## Información general

- Proyecto: Detective AI
- Director: Estudiante
- Asistente de planificación: ChatGPT
- Agente principal de desarrollo: Claude Code
- Metodologías: SDD, TDD y ODD

## Registro de actividades

### LOG-001 - Selección del proyecto

- Fecha: Noviembre de 2026
- Fase: Idea y descubrimiento
- Herramienta IA: ChatGPT
- Tarea: Proponer y analizar ideas para el proyecto final.
- Resultado: Selección de Detective AI.
- Validación humana: Tema seleccionado por el estudiante.
- Estado: Completado.

### LOG-002 - Definición del problema y Outcome

- Fecha: 01/12/2026
- Fase: Análisis
- Herramienta IA: ChatGPT
- Tarea: Definir el problema y el resultado esperado.
- Resultado: Documento de problema y Outcome.
- Validación humana: Documento incorporado al proyecto.
- Evidencia: docs/outcome.md
- Estado: Completado.

### LOG-003 - Definición del alcance funcional

- Fecha: 01/12/2026
- Fase: Requerimientos
- Herramienta IA: ChatGPT
- Tarea: Proponer funcionalidades y límites del proyecto.
- Resultado: Definición de 14 requisitos funcionales.
- Intervención humana: Solicitud de incorporar tres niveles
  de dificultad y generación de imágenes mediante IA.
- Validación humana: Alcance actualizado por el estudiante.
- Evidencia: docs/scope.md
- Estado: Completado.

### LOG-004 - Definición de restricciones

- Fecha: 01/12/2026
- Fase: Planificación
- Herramienta IA: ChatGPT
- Tarea: Definir restricciones económicas, técnicas,
  funcionales, de calidad, seguridad y gestión.
- Resultado: Documento de restricciones del proyecto.
- Validación humana: Documento incorporado al proyecto.
- Evidencia: docs/constraints.md
- Estado: Completado.

### LOG-005 - Diagnóstico inicial con Claude Code

- Fecha: 01/12/2026
- Fase: Preparación del entorno y análisis.
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5.
- Modo: Planificación.
- Agente / Rol: Agente principal de desarrollo.
- Tarea: Inspeccionar el repositorio, revisar los documentos
  iniciales e identificar riesgos y ambigüedades.
- Resultado: Diagnóstico inicial con 19 observaciones
  relacionadas con alcance, seguridad, arquitectura y gestión.
- Problemas detectados:
  - AI Development Log vacío.
  - Limitaciones potenciales de los modelos locales.
  - Requisitos que necesitan mayor precisión.
  - Riesgo de incumplimiento del plazo.
- Intervención humana: Revisión del diagnóstico y corrección
  del archivo AI Development Log.
- Validación: Revisión del informe generado.
- Evidencia: Diagnóstico inicial de Claude Code.
- Estado: Completado.

### LOG-006 - Revisión académica y creación de CLAUDE.md

- Fecha: 01/12/2026
- Fase: Preparación del entorno y gobierno del desarrollo.
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5.
- Modo: Planificación, y después implementación tras la aprobación.
- Agente / Rol: Agente principal de desarrollo.
- Tarea: Revisar el material académico disponible en `references/` (guía
  oficial del proyecto final y Temas 4 a 10) y crear las instrucciones
  permanentes de desarrollo.
- Resultado:
  - Propuesta de plan revisada en dos iteraciones con el director.
  - Issue #2 creado.
  - Rama `docs/claude-md`.
  - `CLAUDE.md` creado con 15 secciones (0 a 14).
  - `.gitignore` creado para excluir `references/` y los archivos `.env`.
- Problemas detectados:
  - La primera propuesta definía ODD como Outcome-Driven Development. El
    Tema 9 establece que en el curso ODD significa Organic Driven Development.
    Se corrigió.
  - Requisitos académicos aún no contemplados en `docs/`: README, historial de
    cambios, modelo de datos, diagrama de arquitectura original y final, specs
    de arquitectura, reglas de negocio, API y criterios de aceptación, y una
    matriz de temas aplicados.
  - No se dispone de los Temas 1 a 3 ni de los laboratorios.
- Intervención humana:
  - El director revisó el primer plan y solicitó 12 ajustes: ODD, idioma,
    identidad Git, `docs/specs/`, RF13, niveles de prueba, autoría,
    multiagentes, autonomía, validación, `.gitignore` y trazabilidad académica.
  - El director aprobó el plan revisado.
  - El director revisó los resultados, los aprobó y autorizó el commit, el
    push y la creación del Pull Request, con condiciones: solo tres archivos,
    revisión del diff preparado y un trailer de coautoría verificable.
  - Confirmó `docs/specs/` como directorio de especificaciones y pospuso el
    diagrama de arquitectura a una tarea posterior.
- Validación:
  - Se comprobó con `git check-ignore -v` que los PDF de `references/` quedan
    ignorados.
  - Se revisaron `git status --untracked-files=all` y `git diff`: solo cambian
    `CLAUDE.md`, `.gitignore` y `docs/ai-log.md`, y no cambiaron
    `outcome.md`, `scope.md` ni `constraints.md`.
  - Se buscaron credenciales en los archivos del cambio y no se encontraron.
  - `git diff --check` no encontró errores de espacios.
  - Antes del commit se revisó el diff preparado (staged) para confirmar que no
    incluye PDF ni credenciales.
  - No se ejecutaron pruebas automatizadas porque no existe código.
- Participación de IA: Claude Code Desktop, modelo Claude Opus 5.5, como agente
  principal. El commit incluye el trailer de atribución de Claude Code.
- Evidencia: Issue #2, rama `docs/claude-md`, `CLAUDE.md`, `.gitignore`.
- Estado: Commit, push y Pull Request autorizados. El Pull Request queda
  pendiente de revisión y merge por el director; el Issue #2 sigue abierto
  hasta ese merge.
