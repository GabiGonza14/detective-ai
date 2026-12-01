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
- Seguimiento (registrado en LOG-007): el director integró el PR #3 y el
  Issue #2 se cerró.

### LOG-007 - Configuración de subagentes de desarrollo y validación de permisos

- Fecha: 01/12/2026
- Fase: Preparación del entorno: equipo multiagente de desarrollo.
- Herramienta IA: Claude Code Desktop 6.28899.6 (Agent SDK 0.3.330).
- Modelo: Opus 5.5 (orquestador). Subagentes: Sonnet (product-owner,
  developer, qa-engineer) y Opus (architect, reviewer).
- Modo: Planificación (dos iteraciones del plan), después implementación.
- Agente / Rol: Agente principal (orquestador) y cinco subagentes en pruebas de
  configuración.
- Tarea: Diseñar y configurar los subagentes de desarrollo con mínimo
  privilegio, siguiendo CLAUDE.md y los Temas 6 y 7.
- Resultado:
  - Issue #4 y rama `chore/dev-subagents`.
  - Cinco subagentes en `.claude/agents/`: product-owner, architect,
    developer, qa-engineer y reviewer.
    - Ninguno tiene Bash, PowerShell, Agent, Skill, WebFetch, WebSearch ni
      MCP.
    - El reviewer es de solo lectura (Read, Grep, Glob).
  - `.claude/settings.json` con reglas `ask` (Git de escritura, `gh`,
    `git -C`, `sh -c`, `bash -c`, `env`) y `deny` (Read sobre `.env`).
  - `.gitignore` excluye `.claude/settings.local.json`.
  - CLAUDE.md §3 actualizado con la tabla de agentes y la coordinación con
    ejecución centralizada.
- Verificación previa:
  - La documentación oficial de subagentes y permisos se consultó a través de
    un agente de lectura web.
  - Hallazgo: el `settings.local.json` local permitía sin confirmación
    `git commit`, `git push`, `git merge`, `gh pr` y `gh issue`.
- Problemas detectados (hechos comprobados):
  - Las reglas `ask` de Bash **no fueron efectivas** en esta instalación:
    - Comandos probados (inocuos): `gh --version`, `gh issue list --help`,
      `git -C . status` y `sh -c 'echo permission-test'`.
    - Se ejecutaron sin solicitud de permiso en modo `acceptEdits`, después en
      modo `default` y otra vez tras un reinicio manual de la aplicación.
    - El director confirmó que no vio ninguna solicitud.
  - Las reglas `deny` sí funcionaron: Read sobre `.env` fue denegado por la
    configuración de permisos en las tres rondas.
  - La aplicación añade automáticamente al `settings.local.json` local
    entradas `allow` para los comandos aprobados con "permitir siempre".
  - Hipótesis no verificada: la aplicación de escritorio gestiona los permisos
    de Bash con su propio mecanismo y no aplica los `ask` de `settings.json`.
- Intervención humana:
  - El director revisó el plan dos veces y pidió 12 ajustes, entre ellos el
    reviewer sin Bash, la verificación de permisos con operaciones inocuas y
    la distinción entre controles técnicos y controles por instrucción.
  - Autorizó el cambio a modo `default` y reinició manualmente la aplicación.
  - Ante el fallo de `ask`, descartó por ahora hooks y reglas `deny`, y
    decidió una solución temporal: quitar Bash a developer y qa-engineer y
    centralizar la ejecución de comandos en el orquestador.
- Validación:
  - Validación estática (script temporal con la biblioteca estándar de
    Python): frontmatter válido; `tools`, `model`, `effort` y `maxTurns`
    iguales a los aprobados; sin herramientas prohibidas. Resultado: PASS.
  - `settings.json` es JSON válido y `settings.local.json` está ignorado.
  - Pruebas de humo de los 5 subagentes, secuenciales:
    - Cada agente usó solo 1 herramienta (Read) y citó correctamente la
      línea 1 de CLAUDE.md.
    - Ninguno produjo los valores que solo podrían obtenerse con Bash,
      PowerShell o MCP: una variable de entorno y el campo `createdAt` de
      una sesión.
    - Ninguno tenía Agent.
    - El reviewer no tenía Write ni Edit.
    - `git status` confirmó que no se creó ningún archivo.
    - Observación: el contexto de los subagentes incluye instrucciones de un
      servidor MCP de documentos, pero no sus herramientas.
  - No se ejecutaron pruebas automatizadas porque no existe código.
- Limitaciones pendientes:
  - Sin reglas `ask` efectivas, que solo el orquestador haga Git de escritura
    y GitHub con autorización depende de las instrucciones, no de una
    garantía técnica.
  - Los ámbitos de escritura de cada agente dependen de las instrucciones.
  - `deny Read(...)` no cubre `grep -r` ni scripts que lean archivos.
  - Están pendientes la revisión de los `allow` de `settings.local.json` y de
    la configuración global, y la evaluación de hooks o sandbox.
  - La configuración **no proporciona aislamiento absoluto**.
- Evidencia: Issue #4, rama `chore/dev-subagents`, `.claude/agents/`,
  `.claude/settings.json`, `.gitignore`, `CLAUDE.md`.
- Aprobación humana: el director aprobó los resultados del Issue #4, aceptó las
  limitaciones documentadas de la solución temporal y autorizó el commit, el
  push y la creación del Pull Request. Solo se incluyen los nueve archivos
  previstos y no se hace merge.
- Estado: Commit, push y Pull Request autorizados. El Pull Request queda
  pendiente de revisión y merge por el director, y el Issue #4 sigue abierto
  hasta ese merge.
- Seguimiento (registrado en LOG-008): el director integró el PR #5 y el
  Issue #4 se cerró automáticamente.

### LOG-008 - Configuración de Skills de desarrollo

- Fecha: 01/12/2026
- Fase: Preparación del entorno: Skills del equipo multiagente.
- Herramienta IA: Claude Code Desktop 6.28899.6 (Agent SDK 0.3.330).
- Modelo: Opus 5.5 (orquestador). Subagentes: Sonnet (product-owner,
  developer, qa-engineer) y Opus (architect, reviewer).
- Modo: Planificación y después implementación.
- Agente / Rol: Agente principal (orquestador), más los cinco subagentes en
  pruebas de precarga.
- Tarea: Crear un conjunto mínimo de Skills propias y versionadas, alineadas
  con los Temas 7 y 9 y con CLAUDE.md.
- Resultado:
  - Issue #6 y rama `chore/dev-skills`.
  - Cinco Skills en `.claude/skills/`:
    - `spec-driven-development`, precargada en product-owner y architect;
    - `test-driven-development`, precargada en qa-engineer y developer;
    - `project-code-review`, precargada en reviewer (se creó como
      `code-review` y se renombró por el conflicto descrito abajo);
    - `github-workflow`, para el orquestador;
    - `ai-development-log`, para el orquestador.
  - Cuatro plantillas de apoyo: `spec.md`, `plan.md`, `issue.md` y
    `pull-request.md`.
  - Frontmatter de las Skills limitado a `name` y `description`: sin
    `allowed-tools`, `hooks`, `context`, `shell` ni scripts.
  - Los cinco agentes tienen `description` entre comillas y el campo
    `skills:`. Sus herramientas no cambian.
  - Al reviewer se le quitó la checklist duplicada, que ahora está en su
    Skill.
  - CLAUDE.md §3 incluye la tabla de Skills.
  - Esta entrada se redactó invocando la Skill `ai-development-log`.
- Verificación previa:
  - Se consultó la documentación oficial de Skills con un agente de lectura
    web: ubicación, campos, coste de contexto, campo `skills:` de los
    subagentes y riesgo de `allowed-tools`.
- Problemas detectados (hechos comprobados):
  - **Error propio en el paso 2.5.** El frontmatter de `reviewer.md` no era
    YAML válido. Su descripción contenía "lectura: informa", y PyYAML lo
    rechazaba con "mapping values are not allowed here". Tras integrar el
    PR #5, el agente reviewer dejó de estar disponible.
  - **Validador insuficiente.** El validador estático del paso 2.5 usaba un
    parser propio demasiado permisivo y no detectó el error.
    - Se sustituyó por un validador basado en PyYAML 6.0.4, que ya estaba
      instalado.
    - Se corrigió el error poniendo entre comillas las descripciones de los
      cinco agentes.
  - **Recarga diferida.** Justo después de la corrección, el reviewer seguía
    sin estar disponible, y la primera prueba del product-owner se ejecutó sin
    la Skill precargada.
    - Unos instantes después la aplicación recargó las definiciones, y el
      reviewer volvió a estar disponible.
    - La repetición de la prueba del product-owner sí mostró la precarga.
  - **Conflicto de nombre.** La Skill de proyecto `code-review` oculta en el
    listado la Skill integrada de Claude Code del mismo nombre. Es un efecto
    colateral pendiente de decisión del director.
  - Hipótesis no verificada: la primera prueba usó la definición del agente
    anterior a la recarga.
- Intervención humana:
  - El director aprobó el plan 2.6.
  - Añadió aclaraciones:
    - registrar el error de YAML y la insuficiencia del validador;
    - comprobar la disponibilidad real de los cinco agentes;
    - exigir en `github-workflow` autorización humana antes de crear Issues,
      ramas, commits, push y PR, dejando claro que invocar una Skill no la
      autoriza;
    - usar solo atribuciones verificables;
    - no presentar las pruebas de precarga como aislamiento absoluto.
- Validación:
  - Validación estática con PyYAML: PASS.
    - Frontmatter de las 5 Skills y los 5 agentes válido.
    - Nombres coherentes con las carpetas y los archivos.
    - Descripciones de 160 a 191 caracteres.
    - Skills sin claves prohibidas y de menos de 100 líneas.
    - Enlaces a plantillas válidos.
    - Agentes con las herramientas aprobadas, sin Bash, Skill ni Agent, y con
      `skills:` que apuntan a Skills existentes.
  - Pruebas de precarga, secuenciales, sin herramientas (0 usos de
    herramientas en cada prueba válida):
    - Cada agente citó literalmente un paso de su Skill asignada.
    - Cada agente respondió "NO DISPONIBLE" ante una Skill no asignada.
    - Agentes: product-owner (en la segunda prueba), architect, developer,
      qa-engineer y reviewer.
    - Estas pruebas demuestran disponibilidad y comportamiento observado, no
      aislamiento absoluto.
  - La Skill `github-workflow` se cargó mediante la herramienta Skill sin
    ejecutar operaciones Git. La Skill `ai-development-log` se usó para
    redactar esta entrada.
  - No se ejecutaron pruebas automatizadas porque no existe código de la
    aplicación.
- Limitaciones pendientes:
  - Las restricciones de LOG-007 se mantienen: las reglas `ask` no son
    efectivas y los ámbitos de escritura dependen de las instrucciones.
  - El conflicto de nombre se resolvió con el renombrado a
    `project-code-review` (ver "Seguimiento del renombrado").
- Seguimiento del renombrado:
  - El director aprobó los resultados de la configuración de Skills y autorizó
    renombrar `code-review` a `project-code-review`.
    - Se renombraron la carpeta y el campo `name`.
    - Se actualizaron `skills:` en `reviewer.md`, la tabla de CLAUDE.md y
      esta entrada.
    - Las menciones históricas a `code-review` se conservan por indicación del
      director.
  - Validación estática con PyYAML tras el renombrado: PASS.
  - La aplicación mostró `project-code-review` en el listado de Skills del
    orquestador.
  - **Primera repetición de la prueba del reviewer: fallo (hecho
    comprobado).**
    - Con 0 usos de herramientas, el reviewer informó que tenía precargada
      `code-review`, pero con el contenido de la Skill integrada de Claude
      Code (fases en inglés), no el del proyecto. No pudo citar el Paso 4.
    - El archivo en disco ya contenía `skills: [project-code-review]`.
    - El director autorizó repetir la prueba.
  - **Segunda repetición, con una invocación nueva: correcta (hecho
    comprobado).**
    - Con 0 usos de herramientas, el reviewer informó que tenía precargada
      `project-code-review` y citó literalmente "Paso 4 — Emitir el
      veredicto".
    - Respondió "NO DISPONIBLE" para `github-workflow`.
    - Antes de esta repetición no se observó ninguna notificación de recarga
      de definiciones.
  - Hipótesis no verificada: la primera repetición usó la definición del
    agente anterior a la recarga. Su `skills: [code-review]` se resolvió a la
    Skill integrada, porque la del proyecto ya no existía con ese nombre.
  - Consecuencia comprobada: la Skill integrada `code-review` vuelve a estar
    disponible, porque se precargó en esa prueba. No se invocó directamente
    para no lanzar una revisión real.
  - Lección: un nombre en `skills:` que coincida con una Skill integrada puede
    resolverse a esta sin aviso. Las Skills del proyecto deben tener nombres
    únicos.
- Evidencia: Issue #6, rama `chore/dev-skills`, `.claude/skills/`,
  `.claude/agents/`, `CLAUDE.md`.
- Estado: Implementado y validado localmente. El director autorizó el commit,
  el push y el Pull Request si las validaciones pasaban, y pasaron. El Pull
  Request queda pendiente de revisión y merge por el director, y el Issue #6
  sigue abierto hasta ese merge.
- Seguimiento (registrado en LOG-009): el director integró el PR #7 y el
  Issue #6 se cerró automáticamente. La verificación final del entorno
  (13 comprobaciones) dio PASS en `main` (`b38bee7`).

### LOG-009 - Viabilidad tecnológica y entrega preliminar (Outcome y arquitectura original)

- Fecha: 01/12/2026
- Fase: Etapa 3, diseño del videojuego: viabilidad tecnológica (tarea 3.1),
  preparación del piloto de Ollama y entrega preliminar.
- Herramienta IA: Claude Code Desktop 6.28899.6 (Agent SDK 0.3.330).
- Modelo: Opus 5.5 (orquestador, architect y reviewer) y Sonnet
  (product-owner y qa-engineer).
- Modo: Análisis y propuesta; después, elaboración de documentos autorizada
  (Gate A).
- Agente / Rol:
  - Orquestador: coordinación, comprobaciones de solo lectura, revisión,
    correcciones y registro.
  - architect: análisis de viabilidad y arquitectura original.
  - qa-engineer: criterios del piloto de Ollama.
  - product-owner: revisión y redacción del Outcome.
  - reviewer: revisión de los documentos.
- Tarea: Analizar la viabilidad tecnológica, proponer el piloto de Ollama y
  preparar la entrega preliminar del 2 de diciembre: Outcome en Markdown y
  arquitectura original.
- Resultado:
  - **Análisis de viabilidad (architect).** Propuso el stack, comparó
    alternativas, analizó MCP, RAG y LangGraph, y propuso la evaluación de
    modelos, las opciones de RF13 y los riesgos. No escribió archivos.
  - **Decisiones del director sobre el stack.**
    - Aprobado provisionalmente: React + TypeScript + Vite, FastAPI +
      Pydantic, SQLite, Ollama, orquestación propia, MCP con el SDK de Python
      (stdio), memoria contextual estructurada, Pytest, Vitest y Playwright.
    - Sin PostgreSQL, LangGraph, RAG, n8n ni Docker en ejecución.
  - **Piloto de Ollama (qa-engineer y orquestador).**
    - Se propusieron el esquema, las reglas R1–R10, los umbrales, las
      preguntas P1–P5, la rúbrica y los criterios de interrupción.
    - El director lo aprobó provisionalmente y lo aplazó.
    - El piloto empezará con qwen2.5:3b.
    - Se reformuló R8 en términos de información autorizada.
    - Una confesión que revele la solución antes de la acusación cuenta como
      filtración.
  - **Entrega preliminar.** Se creó el Issue #8 y la rama
    `docs/preliminary-delivery`. Se crearon:
    - `docs/deliverables/preliminary/outcome.md` (product-owner);
    - `docs/architecture/architecture-original.mmd` (architect);
    - `docs/architecture/architecture-original.md` (architect).
  - `docs/outcome.md` quedó intacto.
- Problemas detectados (hechos comprobados):
  - **Memoria insuficiente.** La RAM disponible medida fue de 0,75 a 0,89 GB
    de 7,69 GB, con la memoria al 90 %. No alcanza para cargar ningún modelo.
    Se identificaron los procesos que más consumen y no se cerró ninguno.
  - **Guía oficial.** El PDF no menciona la fecha del 2 de diciembre ni los
    formatos. Indica que el planteamiento y el diagrama se envían
    previamente al profesor. Los requisitos de la entrega preliminar los
    comunicó el director.
  - **Afirmación incorrecta del architect.** Sostuvo que el servidor MCP solo
    conoce la solución durante la evaluación. El director la corrigió: la
    generación también la maneja y el aislamiento se aplica por operación.
  - **Primera salida del diagrama.** El Mermaid de la primera propuesta llegó
    con entidades HTML (`&lt;`, `&gt;`). El orquestador las corrigió.
  - **Revisión del reviewer: "Aprobable con cambios".** Sin hallazgos
    críticos, con dos importantes:
    - enlaces a imágenes aún no exportadas, descritas como si ya existieran;
    - el control de fugas no definía de dónde obtiene los datos protegidos.

    Además señaló 6 hallazgos menores: coherencia con los hechos canónicos,
    ubicación del contexto privado, una celda ambigua, dos frases del Outcome
    y la discrepancia con CLAUDE.md.
  - **Corrección.** El orquestador corrigió los dos hallazgos importantes y
    cinco de los menores en los documentos.
  - **Discrepancia con CLAUDE.md.** CLAUDE.md §3.B listaba el Validador de
    coherencia como agente del juego, y §11 decía que el stack no estaba
    definido. Esto contradecía la arquitectura original. Se resolvió más
    tarde, con autorización (ver "Rediseño del diagrama y correcciones").
- Intervención humana:
  - El director aprobó el stack de forma provisional, con aclaraciones de
    arquitectura, y el orden de los slices S1–S5.
  - Decidió el contenido del Outcome y el usuario objetivo.
  - Pidió correcciones al diagrama.
  - Eligió la exportación manual con Mermaid Live Editor, sin mermaid-cli.
  - Autorizó el Gate A: Issue, etiqueta, rama y documentos.
- Validación:
  - El `.mmd` coincide línea a línea con el bloque Mermaid del `.md`.
  - Las frases señaladas fueron corregidas.
  - `docs/outcome.md` no cambió.
  - **No verificado:** el renderizado real del diagrama, porque no hay
    renderizador local. Se comprobará al exportarlo en Mermaid Live Editor.
  - No se ejecutaron benchmarks ni se cargaron modelos. No hay pruebas
    automatizadas porque no existe código.
- Rediseño del diagrama y correcciones:
  - **Renderizado del diagrama de 35 nodos (hecho comprobado por el
    director).** Se renderizó correctamente en Mermaid Live Editor, pero tenía
    problemas visuales: era demasiado vertical, con conexiones largas,
    espacio desaprovechado y demasiado detalle para un diagrama de alto nivel.
  - **Rediseño autorizado.** El director pidió 14 requisitos: distribución
    horizontal, unos 15–20 nodos, separar desarrollo y ejecución, agrupar los
    cinco subagentes, agrupar el motor del juego, mantener la distinción entre
    agentes y herramientas MCP, la protección de la solución y RF13 pendiente,
    reducir los cruces, usar etiquetas breves y fondo claro.
  - **Primera invocación del architect, interrumpida.** El director pidió
    detenerla y el orquestador la canceló. Se verificó que no había
    modificado ningún archivo.
  - **Segunda invocación del architect.**
    - Nuevo diagrama: `flowchart LR`, tema `neutral`, 19 nodos y 18 aristas.
    - El `.mmd` y el bloque del `.md` coinciden línea a línea.
    - Se actualizó la leyenda.
    - Las restricciones por herramienta y la consulta interna del control de
      fugas pasan a documentarse solo en el `.md`, secciones 6 y 7.
  - **Ajuste del orquestador.** En la tabla de capas del `.md`, la validación
    de esquema pasa a la capa de dominio (Motor del juego), conforme al
    requisito del director.
  - **CLAUDE.md, corregido con autorización.**
    - §3.B: el validador de coherencia sale de la tabla de agentes del juego.
      Se aclara que es un componente determinista y que las herramientas MCP
      no son agentes.
    - §11: el stack figura como seleccionado provisionalmente y pendiente de
      validación experimental, con las exclusiones aprobadas.
  - **Aprobación visual (hecho comprobado por el director).** El diagrama de
    19 nodos se renderiza correctamente en Mermaid Live Editor. El director
    aprobó su estructura horizontal y no requiere más rediseño.
- Revisión final del Outcome y de las imágenes:
  - **Codificación.** `docs/deliverables/preliminary/outcome.md` es UTF-8
    válido, sin BOM y con finales de línea LF.
    - Los caracteres incorrectos que vio el director se deben a que
      PowerShell 5.1 interpreta los archivos sin BOM con la codificación ANSI.
    - El archivo no se modificó por este motivo.
  - **Correcciones del director (aplicadas literalmente).** Se sustituyeron
    tres textos:
    - el párrafo de "Aplicación de IA generativa";
    - la introducción de "Enfoque multiagente";
    - el "Criterio de éxito observable", que ahora incluye formular hipótesis
      y evaluar conclusiones y razonamiento.

    El resto del Outcome no cambió.
  - **Imágenes exportadas por el director** desde Mermaid Live Editor:
    - `architecture-original.png`: 7982×2420 px, firma PNG válida.
    - `architecture-original.svg`: XML bien formado, 19 nodos y los textos
      clave del diagrama aprobado.
  - **Coherencia entre CLAUDE.md, el Outcome y la arquitectura original.**
    Coinciden en:
    - el validador determinista;
    - los cinco agentes del juego;
    - las herramientas MCP como no agentes;
    - la solución no expuesta antes de la acusación;
    - el contexto autorizado;
    - RF13 con viabilidad pendiente y fallback;
    - la IA local.

    Observaciones:
    - CLAUDE.md §5 sigue diciendo que el diseño de MCP está "pendiente de
      aprobación", aunque el gateway y stdio ya están aprobados
      provisionalmente. No se modificó, porque no estaba autorizado.
    - El criterio de éxito del Outcome amplía la redacción del de
      `docs/scope.md` con elementos ya presentes en `docs/outcome.md`
      (hipótesis y razonamiento). `scope.md` no cambió.
- Correcciones finales autorizadas por el director antes del commit:
  - CLAUDE.md §5 indica que el diseño del gateway MCP `detective-ai-gateway`
    y el transporte stdio están aprobados provisionalmente, pendientes de
    validación experimental. Esto resuelve la observación de coherencia.
  - En "Solución propuesta" del Outcome, "los sospechosos se interrogarán
    mediante chat de texto" pasa a "el jugador podrá interrogar a los
    sospechosos mediante chat de texto".
  - En `architecture-original.md`, la nota de imágenes "pendientes de
    exportar" se actualizó a "exportadas por el director", porque ya existen.
- Limitaciones pendientes:
  - Piloto de Ollama aplazado y condicionado a liberar RAM.
  - Viabilidad de RF13 pendiente.
- Evidencia: Issue #8, rama `docs/preliminary-delivery`,
  `docs/deliverables/preliminary/` (outcome, PNG, SVG), `docs/architecture/`,
  `CLAUDE.md`.
- Aprobación humana: el director aprobó la entrega preliminar y la
  verificación, y autorizó el Gate B: commit, push y Pull Request de los siete
  archivos, sin merge y sin crear la etiqueta `architecture-original`.
- Estado: Commit, push y Pull Request autorizados. El Pull Request queda
  pendiente de revisión y merge manual por el director, y el Issue #8 sigue
  abierto hasta ese merge.
