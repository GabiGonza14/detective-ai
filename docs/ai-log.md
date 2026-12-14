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
- Seguimiento (registrado en LOG-010):
  - El director integró el PR #9 (merge `3954ba4`) y el Issue #8 se cerró
    automáticamente.
  - La verificación posterior (14 comprobaciones) dio PASS.
  - Con autorización se creó la etiqueta anotada `architecture-original`
    sobre `3954ba4` y se subió a `origin`.
  - La entrega preliminar se envió al profesor el 01/12/2026.

### LOG-010 - Piloto de viabilidad de Ollama (qwen2.5:3b)

- Fecha: 01/12/2026
- Fase: Etapa 3. Viabilidad tecnológica de la capa de IA (paso 3.4).
- Herramienta IA: Claude Code Desktop 6.28899.6 (Agent SDK 0.3.330).
  También Ollama 0.40.19 con `qwen2.5:3b` como modelo evaluado.
- Modelo: Opus 5.5 (orquestador y architect) y Sonnet (qa-engineer).
- Modo: Propuesta y aprobación, implementación del instrumento, ejecución
  diferida independiente, revisión manual y documentación.
- Agente / Rol:
  - architect: estrategia de evaluación de modelos (tarea 3.1).
  - qa-engineer: criterios del piloto.
  - Orquestador: instrumento, launcher, ejecución, análisis y documentación.
  - Director: aprobaciones, cierre de Claude Desktop y revisión manual.
- Tarea: Comprobar si un modelo local ejecutado con Ollama es viable en el
  equipo de referencia y conservar las evidencias en el repositorio.
- **Incertidumbre inicial:**
  - El stack prioriza la IA local, pero no se sabía si un modelo de 3–4B
    podía funcionar con 7,69 GB de RAM y una iGPU Intel Iris Xe.
  - Tampoco se sabía si generaría salidas estructuradas válidas sin filtrar
    la solución.
  - Con aplicaciones abiertas solo había 0,75–0,89 GB disponibles.
- **Diseño y preparación:**
  - Criterios del qa-engineer: esquema `EasyCase`, reglas R1–R10, umbrales,
    preguntas P1–P5, rúbrica 0–2 e interrupción.
  - Aclaraciones del director:
    - R8 en términos de información autorizada;
    - una confesión cuenta como filtración;
    - R7 es manual;
    - una coincidencia del detector no confirma una filtración;
    - límite total por llamada, cancelación sin fragmentos y descarga
      verificada.
  - Se creó el script autocontenido `pilot.py` fuera del repositorio, con los
    modos `--self-test`, `--check`, `--model` y `--finalize`.
- **Pruebas internas del instrumento:**
  - Primera ejecución del self-test: 26/27.
  - Defecto detectado: R8 descartaba los campos autorizados del propio
    sospechoso y nunca podía fallar al auditar su ficha.
  - Corrección: parámetro `exclude_own`.
  - Segunda ejecución: 27/27.
  - Estas pruebas validan el instrumento, no la viabilidad del modelo.
- **Problemas de memoria y ejecución independiente:**
  - Con Claude Desktop abierto había 2,43 GB, por debajo de la puerta de
    3,6 GB. No se cargó ningún modelo.
  - Con autorización, el orquestador lanzó un launcher de PowerShell mediante
    WMI.
    - Se verificó que no estaba en el job object de Claude, que no tiene
      `KILL_ON_JOB_CLOSE`.
    - Esperó el cierre completo de Claude Desktop (máximo 5 minutos) y 30 s
      más, ejecutó `--check` y aplicó la puerta de memoria.
  - El director cerró Claude Desktop a las 17:02:58. Disponibilidad: 3,675 GB.
- **Resultados reales** (ejecución `20261201-170329_qwen2.5-3b`, de 17:03:29 a
  17:09:00):
  - JSON válido 3/3 al primer intento.
  - Latencia de caso: mediana 95,7 s.
  - Latencia de sospechoso: mediana 8,9 s, máximo 10,4 s.
  - 11,5 tokens/s y carga de 6,5 s.
  - RAM mínima disponible: 1,64 GB.
  - 0 timeouts y 0 caídas.
  - Descarga verificada: `ollama ps` vacío.
  - Solo `case_2` superó las reglas automáticas.
- **Revisión humana:**
  - R7 de `case_2` confirmada.
  - Rúbrica: media 1,17. P4 obtuvo 0 en personaje y en utilidad.
  - 0/3 filtraciones confirmadas. El detector había marcado 2 de 3 como
    posibles; fueron falsos positivos por repetir la ficha propia.
  - `--finalize` dio el veredicto "SUPERADO (solo descarta; no demuestra
    viabilidad)", con 10/10 PASS.
- **Interpretación oficial del director:**
  - Viabilidad operativa demostrada en las condiciones probadas.
  - Calidad narrativa insuficiente para generar casos completos de forma
    autónoma.
  - Interrogatorios mejorables.
  - Sin filtraciones confirmadas, pero solo en 3 pruebas adversariales.
  - No demuestra la calidad ni la seguridad definitivas.
  - `qwen2.5:3b` continúa como candidato principal.
- **Problemas detectados (hechos comprobados):**
  - Defectos narrativos no detectados por las reglas automáticas:
    cronología con el robo duplicado, evidencias duplicadas, motivo
    deficiente e identificador interno en el texto.
  - Falsos positivos del detector.
  - Medición no fiable de la memoria de los procesos de Ollama (0,03 GB).
  - Fallo de codificación de consola en `--finalize` (con `python -I`), sin
    pérdida de datos.
  - Prompts no conservados durante la ejecución: los presentados en la
    revisión se reconstruyeron.
- **Documentación en el repositorio** (Issue #10, rama `docs/ollama-pilot`):
  - `experiments/ollama-pilot/` con el `pilot.py` original sin correcciones,
    su `README.md` y 12 archivos de resultados originales, más
    `results/selftest-evidence.md`.
  - `SHA256SUMS.txt` con las huellas completas: 20 entradas, 18 originales
    idénticas a sus fuentes y 2 copias saneadas.
  - `.gitattributes` con `* -text`, para conservar los bytes, y
    `results/** -whitespace`.
    - La segunda regla se añadió con autorización del director después de
      que `git diff --cached --check` diera 1.060 avisos en las evidencias:
      1.044 por CRLF, 15 por espacios finales originales de los logs y 1 por
      la línea en blanco final de `review.md`.
    - Las evidencias no se corrigieron, para preservar su integridad
      histórica y sus huellas.
    - La excepción se limita a `results/`. Los instrumentos y la
      documentación siguen comprobándose.
    - No se cambió ninguna configuración de Git.
  - `EXPERIMENT.md` con reproducción, métricas, revisión, limitaciones,
    participación y evidencias metodológicas.
  - **Evidencias adicionales autorizadas por el director:**
    - Originales: `launch_pilot.ps1`, `results/state.json`,
      `results/review.md` y `results/launcher_20261201-170205.status`.
      Copias idénticas byte a byte y sin datos sensibles.
    - Copias saneadas, marcadas como tales: `results/pilot.sanitized.log` (1
      sustitución) y `results/launcher.sanitized.log` (2 sustituciones).
      - Solo se sustituyó la ruta del perfil de usuario de Windows por
        `%USERPROFILE%`.
      - Revertir el marcador reproduce exactamente los bytes originales y no
        queda ningún residuo del nombre de usuario.
      - Los originales se conservan fuera del repositorio, y sus huellas
        SHA-256 están en `EXPERIMENT.md` §11.
    - No se incorporaron `case_N_attempt1.raw.txt`, duplicados exactos de
      `case_N.json`.
  - **Reproducibilidad** (inspección estática, sin ejecutar): el repositorio
    contiene lo necesario para repetir el piloto y recalcular `--finalize`
    (`state.json`, `review.json` y `metrics.csv`). Dependencias documentadas:
    - `pilot.py` escribe en `runs/` junto a sí mismo;
    - `--finalize` sobrescribe el resumen, así que debe ejecutarse sobre una
      copia;
    - el launcher depende de la ruta de Python y del nombre del proceso
      `claude`;
    - `-I` ignora `PYTHONIOENCODING`, lo que provoca caracteres de
      sustitución en el log.
- **Evidencias metodológicas, sin exagerar:**
  - SDD: criterios aprobados antes de ejecutar.
  - TDD: ciclo rojo → verde en el instrumento, pero no TDD estricto.
  - ODD: cambios acotados con autorización.
  - Evaluación de LLM con un modelo real, con muestra mínima.
  - Human-in-the-loop en todas las puertas y en la revisión.
- **Decisiones posteriores (propuestas pendientes de validación):**
  - generación híbrida de casos, con un motor determinista que fija los
    hechos canónicos y el LLM que solo redacta la narrativa;
  - contextos autorizados más ricos;
  - mejora del detector de filtraciones;
  - `qwen3:4b` aplazado.

  No modifican la arquitectura original ni la etiqueta `architecture-original`.
- Limitaciones pendientes: las de `experiments/ollama-pilot/EXPERIMENT.md` §9.
- Validación:
  - SHA-256 completo de las 18 copias originales igual al de sus fuentes.
  - Manifiesto verificado con `sha256sum -c`: 20/20.
  - `git check-attr`: `text: unset` en toda la carpeta.
  - Revisión de datos sensibles: ninguno en los archivos incorporados, una
    vez saneados los logs.
  - No se cargaron modelos, no se ejecutaron inferencias y no se ejecutó
    `--finalize` en esta tarea.
- Evidencia: Issue #10, rama `docs/ollama-pilot`, `experiments/ollama-pilot/`.
- Estado: Documentado localmente, sin commit. Pendiente de la autorización del
  Gate B.
- Seguimiento (registrado en LOG-011):
  - El director autorizó el Gate B. Commit `e7d321d`; el PR #11 se integró
    (merge `e21428e`) y el Issue #10 se cerró automáticamente.
  - Las 15 comprobaciones finales dieron PASS.

### LOG-011 - Especificación y diseño del Slice 1 (generación híbrida de casos)

- Fecha: 03/12/2026
- Fase: Etapa 3. Desarrollo funcional, S1-T01 (Specify, Clarify, Plan y
  Tasks).
- Herramienta IA: Claude Code Desktop 6.28899.6.
- Modelo: Opus 5.5 (orquestador y architect) y Sonnet (product-owner).
- Modo: Propuesta, revisión del director, puerta de calidad SDD y
  documentación (Gate A).
- Agente / Rol:
  - product-owner, con la Skill `spec-driven-development`: especificación.
  - architect, con la misma Skill: diseño técnico y tareas.
  - Orquestador: coordinación, revisión, Issue, rama y registro, con la Skill
    `github-workflow`.
  - Director: decisiones y autorizaciones.
- Tarea: Especificar y diseñar el Slice 1 (RF01, RF02, RF03, RF06 y RF12,
  solo nivel fácil) mediante SDD, con generación híbrida de casos.
- Resultado:
  - **Primera ronda (sin escribir archivos):**
    - el product-owner propuso HU, requisitos, reglas, AC y 14 preguntas,
      8 de ellas críticas;
    - el architect propuso el diseño técnico y planteó la pregunta crítica
      P-15.
  - **Puerta SDD con las decisiones del director:** ambigüedades críticas = 0.
    Quedan 4 preguntas no críticas (Q-1 a Q-4) con su regla por defecto
    marcada PROPUESTA.
  - **Gate A:** Issue #12 y rama `docs/slice-1-spec`.
  - **Documentos creados:**
    - `docs/specs/slice-1/spec.md` (product-owner): R-1 a R-20, BR-1 a
      BR-12, NFR-1 a NFR-9 y AC-1 a AC-32.
    - `docs/specs/slice-1/plan.md` (architect): motor determinista,
      inmutabilidad profunda, `case_narrate`, validadores, SQLite con triggers
      limitados, API, IA, recuperación, pruebas, validación experimental con
      rúbrica y evolución arquitectónica.
    - `docs/specs/slice-1/tasks.md` (architect): T0 a T17 y la matriz AC→T,
      con 32/32 AC cubiertos.
- **Decisiones del director:**
  - P-1: inspeccionar un lugar revela sus evidencias.
  - P-2: el sospechoso tiene como datos públicos nombre, rol y descripción;
    la coartada es privada.
  - P-3: 5 evidencias, 3/1/1, que permiten deducir sin declarar.
    `points_to`, `culprit_id` y la clasificación son privados.
  - P-4: plazo total de 300 s, máximo 2 reintentos y mediana objetivo de
    180 s.
  - P-5: un solo culpable.
  - P-6: `case_generate` pasa a `case_narrate`, como evolución, sin tocar la
    arquitectura original.
  - P-7: fallback por plantillas desactivado y nunca presentado como LLM.
  - P-8: validación léxica, sin garantía semántica, más evaluación humana.
  - P-9 a P-14: según la recomendación del architect.
  - P-15: el culpable cooperativo mantiene una versión falsa verificable.
  - Técnicas: `httpx` dentro del gateway; POST síncrono sin bloquear el event
    loop; sin colas; triggers limitados; inmutabilidad anidada; víctima
    pública; sin autenticación; tarea T0; no afirmar volúmenes de casos sin
    medirlos; fixtures del piloto intactos.
  - Umbrales experimentales aprobados provisionalmente.
- **Problemas detectados:**
  - El architect elaboró la primera propuesta con preguntas críticas
    abiertas, por instrucción del director. El director lo reconoció y
    ordenó repetir la puerta SDD.
  - **Discrepancias entre el plan y la spec, pendientes de decisión:**
    - estado de la spec ("En revisión") frente a la plantilla del plan, que
      exige "Aprobada";
    - interpretación de "Fallo del validador" (hechos, sin reintento);
    - título y hora del hallazgo no incluidos en BR-4;
    - descripción pública de los lugares no incluida en BR-4;
    - T0 y T17 no cubren AC, porque son tareas habilitadoras.
  - Hay dos PDF ajenos al proyecto, sin seguimiento, en
    `docs/deliverables/preliminary/`. No se abrieron, movieron ni
    incorporaron. Se excluyen preparando los archivos solo por ruta
    explícita.
- Intervención humana: el director respondió las preguntas P-1 a P-15, tomó
  las decisiones técnicas y autorizó el Gate A.
- Validación:
  - Lectura completa de `spec.md`, `plan.md` y `tasks.md` por el
    orquestador.
  - Matriz AC→T: 32/32.
  - Ningún cambio en la arquitectura original ni en la etiqueta.
  - Sin código, dependencias, modelos ni inferencias.
- Limitaciones pendientes: la generación híbrida sigue pendiente de validación
  experimental (T15–T16). Las decisiones del plan marcadas PROPUESTA (D6 a
  D15, que incluyen Q-1 a Q-4 y las dependencias de T0) requieren aprobación.
- Revisión del director (03/12/2026) y consolidación:
  - **Decisiones aprobadas:** D6 (4 lugares, distribución 2/1/1/1), D8
    (configuración experimental inicial), D9, D10, D12, D13 y D15 (media
    ≥ 1,5 y ningún 0 en C1 ni C4). D11: selección de dependencias aprobada,
    **instalación no autorizada todavía**.
  - **Discrepancias resueltas en la spec** (product-owner, nueva invocación
    tras la restauración de la conversación):
    - R-21 y R-22: el fallo de hechos canónicos se detiene sin reintento; el
      fallo narrativo se reintenta dentro de 300 s y 3 intentos.
    - BR-13: 4 lugares y 5 evidencias.
    - BR-14: clasificación de las comprobaciones.
    - Título, hora del hallazgo y descripción pública de los lugares son
      públicos (BR-4, R-8, AC-33, AC-34). La hora real del robo es privada.
    - AC-35 a AC-37.
    - El orquestador corrigió BR-14 (las comprobaciones c y d pertenecen a los
      hechos; c, e y j se aplican también a los textos base) y precisó AC-33
      (las horas de las evidencias descubiertas pueden permitir deducir la
      hora del robo).
  - **D7, resuelta por el architect** con lectura del SDK MCP 1.28.0
    instalado, sin ejecutar nada:
    - Sesión MCP persistente gestionada por una tarea propia creada en el
      lifespan.
    - Motivo de esa tarea propia: anyio no permite cerrar los grupos de
      tareas de `stdio_client` ni de `BaseSession` desde otra tarea.
    - El SDK no envía `CancelledNotification` al cancelar, así que tras un
      timeout la sesión se recicla antes de liberar el lock.
    - Su rendimiento queda pendiente de verificación experimental en T14 y
      T15.
  - **Concurrencia:** lock de proceso con 409, sesión única, reciclado antes
    de liberar el lock y 1 worker (plan §2.1).
  - **T0 y T17:** criterios de finalización verificables, sin requisitos
    funcionales artificiales.
  - **Trazabilidad:** matriz AC→T con 37/37 AC; los 22 R citados en las
    tareas.
  - **Decisiones finales del director (03/12/2026):**
    - Correcciones de BR-14 y AC-33 aprobadas.
    - D14: Q-2 (P-19), antes de inspeccionar un lugar solo se muestran su
      nombre y su descripción pública; Q-3 (P-20), el origen se persiste y
      la interfaz muestra "Caso por plantillas"; Q-4 (P-21), definición de
      evidencia directa.
    - D16 (P-22): `QUIESCE_S` = 5 s, `STARTUP_S` = 15 s, plazo interno de
      295 s y total de 300 s; reciclado de la sesión MCP tras un timeout o
      corte; sin nuevas generaciones hasta una recuperación segura; si la
      recuperación excede el plazo, error controlado dentro de él y
      generación temporalmente no disponible; no se asume que terminar el
      gateway termine la inferencia en Ollama; validación en T14 y T15
      (cancelación, recuperación y solicitudes simultáneas).
    - D17 (P-23): `OLLAMA_NUM_PARALLEL=1` como requisito del entorno local,
      complementario al control de concurrencia; no garantiza la cancelación
      ni impide colas. Se documenta (T17); el entorno de Ollama no se
      modificó.
    - Spec marcada "Aprobada"; plan y tareas actualizados sin nuevas
      invocaciones del product-owner ni del architect.
- Evidencia: Issue #12, rama `docs/slice-1-spec`, `docs/specs/slice-1/`.
- Estado: Spec, plan y tareas aprobados. Gate B autorizado por el director:
  commit, push y Pull Request hacia `main` con `Closes #12`; merge pendiente
  del director.

### LOG-012 - Inicialización del proyecto (T0) e incidente de npm

- Fecha: 04/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 1, tarea T0 (habilitadora).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador) y Sonnet (qa-engineer y developer).
- Modo: TDD (Red → Green) con ejecución centralizada en el orquestador.
- Agente / Rol:
  - qa-engineer, con la Skill `test-driven-development`: pruebas de humo.
  - developer, con la misma Skill: estructura y configuraciones.
  - Orquestador: Issue, rama, `.gitignore`, `frontend/package.json` inicial,
    instalaciones, README, verificaciones y registro.
  - Director: decisiones, autorizaciones y gestión del incidente.
- Tarea: Inicializar la estructura, las herramientas y las dependencias del
  proyecto según la fila T0 de `docs/specs/slice-1/tasks.md`.
- Seguimiento de LOG-011: el director integró el PR #13 (merge `67d9e8b`) y el
  Issue #12 se cerró.
- **Decisiones del director:**
  - `@testing-library/dom` 10.4.2 como dependencia de desarrollo (es una
    dependencia obligatoria de `@testing-library/react`).
  - `.gitignore` ampliado, conservando las reglas existentes.
  - Archivos implícitos: `.gitkeep` y pruebas de humo.
  - Playwright 1.61.0, condicionado a la compatibilidad con el Chromium
    instalado.
  - `backend/requirements.lock` generado con `pip freeze` desde el entorno
    virtual aislado.
  - `mcp==1.28.0` fijado; Issue #14 y rama `chore/project-init`.
- Herramientas existentes (sin cambios globales): Python 3.13.3, Node 22.16.0,
  npm 11.4.2 y Chromium 1228 de Playwright en caché.
- Versiones instaladas:
  - Backend, en `backend/.venv` (40 paquetes en `requirements.txt`):
    `fastapi` 0.128.0, `uvicorn` 0.40.0, `pydantic` 2.12.5, `mcp` 1.28.0,
    `httpx` 0.28.1, `pytest` 9.2.0, `ruff` 0.17.6 y `psutil` 7.2.2. El
    resolutor eligió `anyio` 4.16.0 (la sesión MCP se analizó con 4.12.1; se
    valida en T14).
  - Frontend, en `frontend/node_modules` (`package-lock.json`): `react` y
    `react-dom` 19.3.1, `vite` 8.4.1, `@vitejs/plugin-react` 6.3.1,
    `typescript` 5.9.3, `@types/react` 19.3.3, `@types/react-dom` 19.3.0,
    `vitest` 5.1.2, `jsdom` 29.1.1, `@testing-library/react` 16.3.3,
    `@testing-library/dom` 10.4.2 y `@playwright/test` 1.61.0.
  - Restricciones de compatibilidad: `jsdom` 30 y 31 exigen Node 22.22.2, así
    que se usa la 29. TypeScript 7 (versión nativa) se descartó por prudencia.
    Playwright 1.61.0 reutiliza Chromium 1228 sin descargas.
- Resultado:
  - Red confirmado: `pytest` con error de recolección (no existe `app`) y
    `vitest run` con fallo de importación (no existe `App`).
  - Green: estructura de la fila T0, configuraciones de Pytest, Ruff, Vitest,
    TypeScript y Playwright, y servidores limitados a `127.0.0.1`.
  - README creado con instrucciones mínimas de instalación, ejecución y
    comprobación.
- **Incidente (04/12/2026):**
  - Comando: `cd frontend && npm install --save-exact --no-fund react@19.3.1
    react-dom@19.3.1`, seguido del mismo comando con las dependencias de
    desarrollo.
  - Causa raíz: `frontend/` aún no tenía `package.json`. npm busca hacia
    arriba el `package.json` más cercano y usó `C:\Users\gabig\package.json`,
    un proyecto ajeno a Detective AI. El orquestador no verificó la ruta de
    destino antes de instalar.
  - Archivos externos afectados: `C:\Users\gabig\package.json`,
    `C:\Users\gabig\package-lock.json` y `C:\Users\gabig\node_modules`.
    - `react` y `react-dom` quedaron fijados a 19.3.1.
    - Se añadieron 10 dependencias de desarrollo.
    - Se reemplazaron versiones de `postcss`, `nanoid`, `source-map-js`,
      `@clerk/shared`, `@tanstack/query-core` y `@stablelib/base64`.
  - Restauración: no es posible restaurar con certeza el estado anterior.
    - El repositorio Git de esa carpeta no tiene commits ni objetos con esos
      archivos.
    - Los logs de npm no conservan las versiones previas.
    - No se encontraron copias de seguridad.
    - `bun.lock` (10/06/2026) refleja un estado antiguo, no necesariamente el
      inmediatamente anterior.
  - Decisión del director: no desinstalar ni modificar de nuevo el proyecto
    ajeno.
  - Medidas preventivas:
    - crear `frontend/package.json` antes de instalar;
    - comprobar `git rev-parse --show-toplevel`, la ruta absoluta y
      `npm prefix`;
    - usar `--prefix` con ruta absoluta y detenerse si alguna ruta no
      coincide;
    - verificar después que el proyecto ajeno no cambió (comprobado);
    - medida permanente: el director autorizó incorporar a `CLAUDE.md`
      (sección 9) una regla obligatoria para los comandos con efectos sobre
      el sistema de archivos. Verifica el directorio de trabajo, la raíz
      del repositorio, la ruta absoluta y el ámbito, la configuración
      requerida, `package.json` y `npm prefix` en npm, el intérprete y el
      entorno virtual en pip. Si algo falla, se detiene, y después revisa
      los cambios. Es procedimental, no un aislamiento técnico.
- Intervención humana: el director aprobó las seis decisiones, autorizó el
  Gate A, gestionó el incidente y fijó las medidas preventivas.
- Validación (salida real, código de salida 0 en todos):
  - `pip check`: sin dependencias rotas.
  - `pytest`: 1 prueba pasa.
  - `ruff check`: sin errores.
  - `npm ls --all`: árbol válido.
  - `vitest run`: 1 prueba pasa.
  - `tsc --noEmit`: limpio.
  - `playwright test --list`: 1 prueba listada.
  - `playwright test`: Chromium 1228 arranca, la prueba pasa y el navegador se
    cierra sin procesos residuales.
  - `vite build`: correcto.
  - `npm audit`: 0 vulnerabilidades.
  - `git diff --check`: limpio.
  - `.venv`, `node_modules`, `dist`, `test-results` y las cachés quedan
    ignorados por Git.
  - Sin cambios en `experiments/`, `references/`, `docs/architecture/` ni en
    la etiqueta `architecture-original`.
- Evidencia: Issue #14, rama `chore/project-init`.
- **Hallazgo de SonarCloud en el PR #15:**
  - Al crear el PR, el orquestador consultó por error el estado del PR #13 y
    no vio el check de SonarCloud (análisis automático, sin configuración
    en el repositorio). El director lo detectó.
  - La Quality Gate falló por Security Rating C en código nuevo: regla
    `text:S8565` (impacto Security Medium) en `backend/pyproject.toml`.
    Sonar solo reconoce `uv.lock`, `poetry.lock`, `pdm.lock`, `pylock.toml`
    o un `requirements.txt` fijado, y no detectó `requirements.lock`.
  - Decisión del director: renombrar `backend/requirements.lock` a
    `backend/requirements.txt`, sin cambiar su contenido (40 paquetes con
    `==`). Se actualizó el README.
  - `main` no tiene protección de rama: el check no bloqueaba el merge.
- Revisión del director: aprobó T0 y sus 11 verificaciones, no autorizó
  restaurar ni modificar el proyecto ajeno y autorizó el Gate B.
- Estado: Gate B autorizado. Commit, push y Pull Request hacia `main` con
  `Closes #14`; merge pendiente del director.

### LOG-013 - Núcleo determinista del dominio de casos (T1 a T4)

- Fecha: 04/12/2026 a 05/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 1, tareas T1 a T4.
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer) y Sonnet (qa-engineer y
  developer).
- Modo: TDD (Red → Green → Refactor) con ejecución centralizada en el
  orquestador.
- Agente / Rol:
  - qa-engineer, con la Skill `test-driven-development`: pruebas y fixtures.
  - developer, con la misma Skill: código de producción.
  - reviewer, con la Skill `project-code-review`: revisión independiente.
  - Orquestador: Issue, rama, ejecución de comandos, dos ajustes de formato
    (E501) y registro.
  - Director: Gate A y decisiones.
- Tarea: Implementar el núcleo determinista del dominio de casos según las
  filas T1 a T4 de `docs/specs/slice-1/tasks.md`.
- Seguimiento de LOG-012: el director integró el PR #15 (merge `429b970`) y el
  Issue #14 se cerró.
- Resultado:
  - **T1** (`backend/app/domain/models.py`): modelos canónicos congelados,
    solo tuplas, `extra="forbid"`, validadores de unicidad, integridad
    referencial, cronología ordenada, minutos en 0..1439 y hora del hallazgo
    posterior al robo. Proyección pública `public_view()` sin claves ni datos
    privados.
  - **T2** (`backend/app/domain/catalogs/easy_v1.py`): catálogo inmutable
    con 4 escenarios, 28 nombres, 6 métodos, 7 motivos y plantillas de
    evidencia, coartada y secreto. Estimación combinatoria informativa:
    1.168.347.608.064.000 combinaciones (no es un número de casos válidos).
  - **T3** (`backend/app/domain/coherence.py`): `CoherenceValidator` con las
    reglas V-b, V-c, V-d (incluida la pertenencia al catálogo), V-e, V-f,
    V-h, V-i, V-j, V-k, V-ded y V-loc. Funciona también sobre casos sin
    validar (`model_construct`). Cuatro fixtures adaptados del piloto (robo
    duplicado, evidencia duplicada, motivo de relleno e ID interno en el
    texto) con su procedencia y SHA-256.
  - **T4** (`backend/app/domain/facts_engine.py`): `CaseFactsEngine`
    determinista con `random.Random(seed)` local, sin estado global ni reloj.
- Evidencia Red/Green (salida real del orquestador):
  - T1: Red con 57 errores (módulo ausente). Green con 59 pruebas.
  - T2: Red con error de recolección (módulo ausente). Green con 26 pruebas.
  - T3: Red con 115 errores (módulo ausente) y 44 pruebas que ya pasaban (las
    que rechaza el modelo de T1 y las de integridad del piloto). Green con 244
    pruebas en la suite.
  - Cierre de V-d (pertenencia al catálogo): Red con 12 fallos por aserción.
    Green con el resto de la suite.
  - T4: Red con 52 errores (módulo ausente). Green con 322 pruebas.
  - Hallazgos del reviewer: Red con 12 fallos por aserción. La primera
    corrección dejó 2 falsos positivos de V-b, que se corrigieron en una
    segunda iteración.
  - Contracción del título: Red con 13 fallos y Green con 372 pruebas.
  - Final: 372 pruebas pasan, `ruff check` limpio y `pip check` sin errores.
- Evaluación de 1.000 semillas (NFR-6, semillas 0 a 999):
  - 1000/1000 casos válidos según el `CoherenceValidator`, sin violaciones.
  - 13 de 13 minutos de robo posibles.
  - Culpable por posición alfabética: 34,3 %, 30,3 % y 35,4 %.
  - Variedad: 893 combinaciones distintas de escenario, objeto, método, motivo
    y rol del culpable, en 4 escenarios.
- Revisión del reviewer:
  - Primera ronda: aprobable con cambios. Un hallazgo importante (V-b no
    detectaba un actor en dos lugares si los eventos no coincidían en el
    mismo minuto) y ocho menores.
  - Se corrigieron con TDD el hallazgo importante y seis menores: rango de
    minutos, normalización única, pruebas de la exclusión del sustantivo
    "robo" y de la ventana N-6, apellidos en el catálogo, minuto real del
    robo ausente del payload público y docstring del motor.
  - Uno se documentó (reproducibilidad limitada a Python 3.13 y a la versión
    de catálogo y motor) y otro se pospuso a T5 (`presence_camera` y las horas
    permitidas en N-4).
  - Ronda final: aprobable. Un menor sobre un comentario de prueba, corregido
    por el qa-engineer con un caso nuevo.
- **Problemas detectados:**
  - El caso válido del `conftest` no cumplía BR-13 ni V-ded. El qa-engineer
    lo corrigió y una prueba lo comprueba.
  - Las primeras pruebas de T3 usaban IDs de método y motivo inexistentes en
    el catálogo, así que V-d no comprobaba la pertenencia. Se corrigió con
    TDD.
  - La plantilla de motivo producía "a el propio sospechoso" (214 de 1.000
    semillas). Se corrigió como refactor del catálogo.
  - El título `"Robo de " + nombre` producía "Robo de el …" y la descripción
    de la víctima "de el …" en 661 de 1.000 semillas. El ejemplo del plan §6
    usaba "Robo del broche de esmeraldas", en contradicción con la fórmula.
  - **Decisión del director (05/12/2026):** contraer "de el" a "del" en el
    título y en la descripción de la víctima, conservando los artículos del
    catálogo ("Robo del manuscrito iluminado", "Robo de la pintura
    antigua"), sin reemplazos indiscriminados.
    - Implementación con TDD: función pura `with_de` en el motor. Red con 13
      fallos (9 por la función ausente y 4 en el título, la víctima y las
      1.000 semillas). Green con toda la suite.
    - `plan.md` (§3, §4 y §12) actualizado con la fórmula
      `"Robo " + de(nombre)`. R-3 de `spec.md` no contiene la fórmula, así
      que no se modificó.
    - Resultado en 1.000 semillas: 0 secuencias "de el" o "a el" en los
      textos públicos base; los títulos usan "Robo del …" o "Robo de la …".
  - En `docs/deliverables/preliminary/` aparecieron tres archivos ajenos sin
    seguimiento (`.msi`, `.pdf` y `.pptx`). No se abrieron ni se movieron y
    quedan fuera de Git.
- Intervención humana: el director autorizó el Gate A (Issue #16 y rama
  `feat/case-domain` desde `429b970`) y el uso de qa-engineer, developer y
  reviewer.
- Validación:
  - `pytest -s`: 372 pruebas pasan, incluidas las 1.000 semillas.
  - `ruff check .`: limpio. `pip check`: sin dependencias rotas.
  - Sin dependencias nuevas, sin Ollama ni inferencias.
  - En `docs/specs/` solo cambia `plan.md` (fórmula del título, autorizada).
    Sin cambios en `spec.md`, `tasks.md`, `docs/architecture/`,
    `experiments/` ni `CLAUDE.md`; la etiqueta `architecture-original` sigue en `3954ba4`. El
    proyecto ajeno de `C:\Users\gabig` no cambió.
  - Antes de cada comando con efectos se aplicó la regla de la sección 9 de
    `CLAUDE.md`.
- Limitaciones pendientes:
  - AC-24, AC-25, AC-33 y AC-34 se cumplen solo en el nivel de modelo; la API
    y la interfaz se verifican en T9 a T12. AC-3 se completa en T9, y la
    ausencia de la semilla en la API (AC-30), en T10.
  - Las validaciones son estructurales y léxicas; no garantizan coherencia
    semántica (NFR-7).
  - Las 1.000 semillas (0 a 999) son una muestra: no demuestran la coherencia
    de todos los casos posibles.
  - La prueba de imports por AST (regla de dependencias del dominio)
    corresponde a T10.
- Evidencia: Issue #16, rama `feat/case-domain`.
- Revisión del director: aprobó T1–T4, la revisión final del reviewer y la
  contracción del título, y autorizó el Gate B.
- Estado: Gate B autorizado. Commit, push y Pull Request hacia `main` con
  `Closes #16`; merge pendiente del director.
- **Corrección del Quality Gate de SonarCloud (PR #17, 05/12/2026):**
  - Causa: el Quality Gate falló por Reliability C y Security C en el código
    nuevo (se exige A). El orquestador consultó las 46 anotaciones del check
    run sobre `d61e90a`:
    - S2245 (PRNG, vulnerabilidad MEDIUM): 20 en `facts_engine.py`. Causa
      Security C.
    - S5863 (misma expresión a ambos lados de la aserción, bug MEDIUM): 2.
      Causa Reliability C.
    - Code smells: S3776 (complejidad cognitiva) 4, S1192 (literal
      duplicado) 1, S5778 (varias invocaciones en `pytest.raises`) 12 y
      S9073 (aserciones compuestas) 7.
  - qa-engineer:
    - corrigió las pruebas de S5863, S5778 y S9073 sin eliminar ninguna
      aserción;
    - añadió una prueba del valor combinatorio conocido;
    - añadió un golden SHA-256 de 10 semillas (AC-30) como prueba de
      caracterización.
  - developer:
    - refactorizó `generate` (21), `_check_timeline` (18),
      `_check_distribution` (16) y `_check_deducibility` (22) con funciones
      auxiliares privadas;
    - extrajo la constante `SELF_BENEFICIARY`.
    - S2245 no se modificó: `random.Random(seed)` es un requisito aprobado.
  - Equivalencia: el orquestador capturó antes del refactor el SHA-256 de
    `model_dump_json()` para las semillas 0 a 999. Después del refactor, los
    1.000 hashes son idénticos (agregado `ddb83f31…5527`).
  - Golden visto en rojo: con una mutación temporal de la semilla del `rng`,
    aplicada en memoria y sin modificar archivos, fallaron 10 de 10 casos.
  - reviewer: aprobable.
    - Confirmó que `coherence.py` conserva las condiciones, los códigos, los
      mensajes y el orden de emisión, y que `generate` conserva la secuencia
      del `rng`.
    - Señaló dos menores. La aserción `first is not second` sin respaldo en
      ningún AC se eliminó. Ver en rojo el golden se resolvió con la mutación
      descrita.
  - Validación:
    - `pytest -s`: 383 pruebas pasan.
    - NFR-6: 1000/1000 casos válidos, sin violaciones, 13 de 13 minutos,
      culpable 34,3 %, 30,3 % y 35,4 %, y 893 combinaciones; todo igual que
      antes.
    - `ruff check`: limpio. `pip check`: sin errores. `git diff --check`:
      sin errores.
  - Análisis de S2245:
    - El reviewer considera que no son una vulnerabilidad real si la semilla
      es privada e impredecible (`secrets.randbits(63)` en T9, plan §4).
    - Advierte además que el `seed` que el plan pasaba a `case_narrate` y a
      Ollama (§10) no debía ser la semilla del motor.
  - Decisión del director (05/12/2026):
    - Aprobó las 26 correcciones, las 383 pruebas y la equivalencia de las
      1.000 semillas.
    - S2245: se mantiene provisionalmente `random.Random(seed)`. El director
      no considera demostrado que mantener secreta la semilla garantice por
      sí solo la impredecibilidad del caso.
      - Queda documentado en el plan §5.1: el uso es exclusivo para contenido
        ficticio reproducible, no para autenticación, tokens ni
        identificadores criptográficos. La semilla se generará en T9 con
        `secrets.randbits(63)` y será privada. Hay un riesgo residual de
        predicción de los hechos, y el modelo de amenazas es el de una
        aplicación local.
      - Las 20 incidencias siguen abiertas, sin marcar como Safe, Accepted ni
        False Positive y sin NOSONAR. Security C se mantendrá en SonarCloud.
    - Separación de semillas: aprobó la recomendación del reviewer y
      autorizó actualizar `plan.md` y `tasks.md`.
      - `plan.md`: §2 paso 4, nueva §5.1, §10.2, §11, §12 y §16.
      - `tasks.md`: T9 a T12.
      - Contenido: la semilla del motor y la narrativa son independientes; la
        del motor nunca va a MCP ni a Ollama; ninguna semilla se expone en la
        API pública ni en los logs normales; T9 a T12 lo comprueban con
        pruebas.
      - No se implementa todavía.
    - Autorizó el commit `refactor: address SonarCloud findings in case
      domain`, el push a `feat/case-domain` y la actualización del PR #17,
      sin merge.
  - Commit `da125ce` en `feat/case-domain`, con push y la descripción del
    PR #17 actualizada.
    - El nuevo análisis de SonarCloud solo falló por Security C: 10
      incidencias S2245 abiertas en `facts_engine.py`, líneas 205, 206, 207,
      209, 210, 213, 214, 215, 217 y 249.
    - Reliability ya no falló.
- **Aceptación del riesgo S2245 (decisión humana, 05/12/2026):**
  - El director revisó las 10 incidencias S2245 en SonarCloud y las marcó
    personalmente como **Accepted**. El orquestador no marcó ninguna
    incidencia, no añadió NOSONAR, no desactivó reglas ni modificó el
    Quality Gate.
  - Decisión: mantener `random.Random(seed)` exclusivamente para la
    generación determinista de contenido ficticio y aceptar temporalmente el
    riesgo residual bajo las condiciones documentadas en el plan §5.1.
  - Justificación:
    - El PRNG no se usa para autenticación, tokens ni identificadores que
      requieran seguridad criptográfica.
    - La semilla privada del motor se generará en T9 con
      `secrets.randbits(63)`, será independiente de la semilla narrativa y
      nunca se enviará a MCP, a Ollama, a la API pública ni a los logs
      normales.
    - El modelo de amenazas actual es el de una aplicación local de un solo
      jugador.
  - Alcance:
    - La aceptación **no constituye una corrección de la vulnerabilidad** ni
      una demostración de seguridad criptográfica.
    - Persiste un riesgo residual de predicción de los hechos.
  - Condiciones:
    - Las pruebas de aislamiento de semillas de T9 a T12 (`tasks.md`) son
      **obligatorias**.
    - El riesgo debe **reevaluarse antes de cualquier exposición pública o
      multiusuario**.
  - Resultado: el director aceptó las incidencias a las 06:12 UTC y
    SonarCloud recalculó el análisis de `da125ce` sin una nueva ejecución.
    El Quality Gate pasó a **Passed**, con 0 incidencias nuevas, 10 aceptadas
    y 0 Security Hotspots. El check de GitHub quedó en `success`.
  - Estado: Quality Gate en verde. Commit documental `docs: record SonarCloud
    risk acceptance` autorizado. Merge pendiente del director.

### LOG-014 - Contratos, generación narrativa y persistencia (T5 a T8)

- Fecha: 05/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 1, tareas T5 a T8.
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer) y Sonnet (qa-engineer y
  developer).
- Modo: TDD (Red → Green → Refactor) con ejecución centralizada en el
  orquestador. T8 se desarrolló en paralelo a la cadena T5 → T6 → T7, sin
  archivos compartidos.
- Agente / Rol:
  - qa-engineer, con la Skill `test-driven-development`: pruebas Red.
  - developer, con la misma Skill: código de producción (Green).
  - reviewer, con la Skill `project-code-review`: revisión independiente.
  - Orquestador: Issue, rama, ejecución de comandos, comparación de las
    1.000 semillas, actualización del golden y de `plan.md`, dos ajustes de
    formato (orden de imports y parámetros de tipo) y registro.
  - Director: Gate A y decisiones.
- Tarea: Implementar T5 a T8 según `docs/specs/slice-1/tasks.md`.
- Cierre de T1–T4: el director integró el PR #17 (merge `aadc8f8`). El
  orquestador verificó:
  - el Issue #16 está cerrado y `main` avanzó sin conflictos (fast-forward);
  - los commits `d61e90a`, `da125ce` y `904dfa3` están integrados;
  - el Quality Gate está en Passed;
  - LOG-001 a LOG-013 están presentes;
  - la arquitectura original no cambió (etiqueta en `3954ba4`) y los 20
    archivos del piloto coinciden con `SHA256SUMS.txt`;
  - no hay cambios pendientes.
- Seguimiento: Issue #18 y rama `feat/case-narrative-persistence`, creada
  desde `aadc8f8`.
- Resultado:
  - **T5:**
    - `contracts/narrative.py` define `NarrativeRequest` y `NarrativeDraft`
      con `extra="forbid"`. `NarrativeDraft` no tiene campo de título.
    - `app/domain/templates.py` contiene el `TemplateRenderer` y la
      correspondencia entre slots y claves.
    - `app/agents/case_writer.py` construye el `NarrativeRequest` sin la
      solución.
  - **T6:**
    - `app/domain/narrative_validator.py` implementa N-1 a N-11.
    - `app/domain/merge.py` compone el `ApprovedCase`, cuyos hechos son el
      mismo objeto que devolvió el motor y cuyos textos se indexan por claves
      canónicas.
  - **T7:**
    - `app/domain/ports.py` define `AiProvider`, `Clock`, `NarrativeResult`
      y las excepciones.
    - `app/ai/fake_provider.py` implementa el `FakeAiProvider`.
    - `CaseWriter.narrate` recibe la semilla narrativa.
    - `app/domain/generation_policy.py` aplica D8 (300 s, 3 intentos,
      `MIN_ATTEMPT_S=60`, `RESERVE_S=5`, `QUIESCE_S=5`), la clasificación
      BR-14 y el fallback.
  - **T8:**
    - `app/infra/schema.sql` crea 9 tablas, separa las públicas de las
      privadas y define triggers limitados. La migración es atómica.
    - `app/infra/sqlite_repository.py` guarda todo en una transacción
      (`BEGIN IMMEDIATE`), no tiene métodos que lean tablas privadas y la
      semilla del motor solo existe en `case_solution`.
- Evidencia Red/Green (salida real del orquestador):
  - T8: Red con 69 errores (módulo ausente). Green con 69 pruebas.
  - T5–T7: Red con 178 casos (177 por módulos ausentes y 1 por aserción).
    El primer Green dio 629 de 630.
  - La prueba que falló validaba los textos de plantilla. N-5 detectó que la
    descripción del catálogo de «Pasillo de Carga» nombraba «Sala de
    Exhibición», otro lugar del catálogo.
  - Corrección del catálogo: Red con 1 fallo por aserción en la nueva prueba
    de integridad, que señaló solo ese lugar. Green con 635 pruebas.
  - Hallazgos del reviewer: Red con 15 fallos (12 `DID NOT RAISE`, 2
    `KeyError` y 1 aserción). Green con 651 pruebas.
- **Corrección del catálogo y actualización controlada de la línea base**
  (decisión del director):
  - La descripción de «Pasillo de Carga» pasa a ser «Corredor ancho de suelo
    de cemento que lleva hasta el muelle trasero.». Se mantiene `easy-v1`
    porque no hay partidas persistidas.
  - Se guardó un volcado completo de los hechos de las semillas 0 a 999
    antes y después, y se compararon campo a campo:
    - 850 semillas quedan idénticas.
    - **150** cambian: son exactamente las que contienen «Pasillo de Carga».
      La única ruta modificada es `locations[].base_description`, con el
      texto antiguo sustituido por el autorizado. No cambian la solución
      (culpable, método, motivo y cronología), las evidencias, las coartadas
      ni la parte privada de los sospechosos, el título, la víctima ni el
      objeto. No hubo cambios inesperados.
  - Corrección de una cifra: el orquestador había informado «53 semillas
    afectadas». Ese número contaba solo los fallos de N-5, que ocurren cuando
    «Sala de Exhibición» no pertenece al caso; las semillas que incluyen el
    lugar son 150.
  - El hash agregado pasó de `ddb83f31…5527` a `94a8ecd7…e853`. En el golden
    de 10 semillas cambiaron solo la 0 y la 500.
  - Las 1.000 semillas siguen siendo válidas.
- Decisiones del director:
  - `AiProvider.narrate_case(..., seed)` recibe exclusivamente la semilla
    narrativa (`plan.md` §10).
  - `AiProviderError` se reintenta dentro del máximo de intentos y del
    plazo.
  - El fallback no se activa con el plazo total agotado (`plan.md` §11).
  - N-3 detecta nombres completos y nombres de pila, no apellidos aislados.
    Por eso no garantiza detectar todas las referencias a personas no
    autorizadas (`plan.md` §7.2).
- Revisión del reviewer:
  - Primera ronda: no aprobable.
    - Un hallazgo crítico: `merge_narrative` guardaba los textos por slot
      («L1») y el repositorio los buscaba por clave canónica, de modo que
      todo caso real fallaría con `KeyError` al guardarse (AC-11 en la
      integración).
    - Cuatro menores.
  - Correcciones con TDD:
    - `NarrativeTexts` se indexa por claves canónicas.
    - `ApprovedCase` valida que esas claves coincidan exactamente con los
      hechos.
    - Una prueba de integración real recorre `merge` → `save` → lectura con
      20 semillas.
    - Se eliminó la ambigüedad de dos pruebas de la política.
    - La migración es atómica; se verificó con un script que falla a mitad
      (sin tablas y con `user_version` = 0).
  - Ronda final: aprobable. Quedan dos menores opcionales, sin impacto
    funcional, que se aplazan:
    - `slot_keys` (`templates.py`) usa un único mapa slot → clave para los
      tres grupos, así que un slot `P1` dentro de `locations` se traduciría a
      una clave de sospechoso. Se aplaza porque N-1 rechaza antes cualquier
      slot fuera de su grupo y `ApprovedCase` también rechazaría la clave. Es
      un refactor de robustez.
    - La prueba de integración `merge` → `save` compara los textos de
      evidencia en conjunto después de inspeccionar todos los lugares, de
      modo que no detectaría textos intercambiados entre lugares. Se aplaza
      porque la asignación de cada texto a su entidad ya la cubre la prueba
      unitaria de `merge`, con 20 semillas. Se puede reforzar en T10 al
      probar la inspección por lugar en la API.
- Archivos del cambio: 25, de los cuales 16 son nuevos y 9 modificados,
  incluidos `plan.md` y este log. El informe previo al director dijo 26 por
  un error de conteo: contó `plan.md` dos veces. El conjunto de archivos es
  el mismo.
- **Problemas detectados:**
  - El defecto del catálogo, que el `CoherenceValidator` no detectaba porque
    V-loc no comprueba nombres de otros lugares. Una prueba de integridad del
    catálogo lo cubre ahora.
  - El defecto crítico de integración entre T6 y T8 descrito arriba.
  - Ruff detectó un import desordenado y un `TypeVar` reemplazable por
    parámetros de tipo; el orquestador los corrigió.
- Limitaciones documentadas:
  - Si el último intento termina en `AiTimeout` y aún queda plazo, se lanza
    `GenerationTimeout` sin fallback. Con un proveedor que respete
    `timeout_s`, en la práctica no queda plazo.
  - N-5 puede dar falsos positivos con nombres de lugar de una sola palabra
    («Recepción», «Bodega»). Se medirá en T16.
  - N-3 no detecta apellidos aislados.
  - Las validaciones son estructurales y léxicas (NFR-7).
- Intervención humana: el director autorizó el Gate A de T5–T8, aprobó la
  corrección del catálogo, la actualización controlada de la línea base y
  las cuatro decisiones listadas.
- Validación:
  - `pytest -s`: 651 pruebas pasan, incluidas las 1.000 semillas.
  - NFR-6: 1000/1000 casos válidos, sin violaciones, 13 de 13 minutos y 893
    combinaciones. El culpable cae en cada posición con 34,3 %, 30,3 % y
    35,4 %.
  - `NarrativeValidator` sobre los textos del `TemplateRenderer`: 1000/1000
    válidos, sin violaciones.
  - Los hechos coinciden con la línea base posterior a la corrección del
    catálogo.
  - `ruff check`: limpio. `pip check`: sin errores. `git diff --check`: sin
    errores.
  - Capas: `domain` no importa `api`, `ai`, `agents`, `infra`, `gateway`,
    `httpx` ni `mcp`, y `contracts` no importa `app.*`.
  - Sin dependencias nuevas, sin Ollama, sin modelos ni inferencias. Sin
    cambios en la arquitectura original ni en las evidencias del piloto.
    Los cinco archivos ajenos siguen fuera de Git.
  - Antes de cada comando con efectos se aplicó la regla de la sección 9 de
    `CLAUDE.md`.
- Pendiente para tareas posteriores:
  - T9: semillas `secrets` independientes, lock y 409, `asyncio.timeout`
    real, cero filas ante un fallo, cadena `GameService` → repositorio y
    pruebas de aislamiento de semillas.
  - T10: convertir el `IntegrityError` de un lugar inexistente en 404
    `LOCATION_NOT_FOUND`, escaneo de la API y prueba de imports por AST.
  - T13–T16: gateway MCP real y evaluaciones.
- Evidencia: Issue #18, rama `feat/case-narrative-persistence`.
- Estado: Gate B autorizado. Commit `dcd41d1`, push y PR #19 hacia `main`
  con `Closes #18`.
- **Análisis de SonarCloud del PR #19 (commit `dcd41d1`):**
  - Resultado: falló la ejecución del análisis, no el Quality Gate. El check
    terminó como `cancelled`, con el título «SonarQube Cloud analysis failed»
    y el resumen «The last analysis has failed». Aun así, publicó 18
    anotaciones. La causa del fallo no es visible sin acceso al proyecto
    privado.
  - Incidencias:
    - `plsql:CreateOrReplaceCheck`: 15 en `schema.sql`, una por trigger
      (CODE_SMELL, CRITICAL). El informe al director dijo 16 por error; las
      anotaciones del check suman 18 en total (15 + 1 + 1 + 1).
    - `plsql:S1192`: literal repetido 15 veces en `schema.sql` (CODE_SMELL,
      CRITICAL).
    - `python:S6331`: grupo vacío en `narrative_validator.py:75`
      (CODE_SMELL, MAJOR).
    - `python:S7503`: `async` sin `await` en `fake_provider.py:44`
      (CODE_SMELL, MINOR).
  - Dialecto: SonarCloud analiza `schema.sql` como **PL/SQL de Oracle**,
    como muestra el prefijo `plsql:` de las reglas.
  - Reproducción: en SQLite 3.49.1 (`:memory:`), `CREATE OR REPLACE TRIGGER`
    y `CREATE OR REPLACE TABLE` fallan con `OperationalError: near "OR":
    syntax error`, mientras que `CREATE TRIGGER IF NOT EXISTS` funciona. La
    sintaxis oficial (sqlite.org, `lang_createtrigger` y `lang_createtable`)
    no tiene `OR REPLACE`; solo admite `IF NOT EXISTS`.
  - El esquema del proyecto no se modificó.
  - Literal duplicado:
    - SQLite no tiene constantes en el DDL.
    - Desde la 3.47, `RAISE` admite una expresión, pero no hay dónde definir
      la constante salvo una tabla auxiliar o generando el SQL desde Python.
      Las dos opciones añaden complejidad y alteran el `schema.sql`
      versionado (plan §8), así que no se cambió.
  - Corregido (`python:S6331`):
    - `_NEVER` pasa de `(?!)` a `\b\B`, un patrón que tampoco coincide nunca.
    - Antes se añadieron 30 pruebas de caracterización de `_phrases_re` y
      `_keywords_re`, vacías y no vacías. Pasaban antes del cambio y siguen
      pasando después.
    - Se comprobó también con 20.000 textos aleatorios.
  - Justificado por contrato (`python:S7503`):
    - El puerto `Clock` define `async def sleep` y `GenerationPolicy` lo
      espera con `await`.
    - Se añadió un comentario explicativo, sin operaciones asíncronas
      artificiales.
  - reviewer: el cambio es aprobable. Coincide en que:
    - `CreateOrReplaceCheck` son False Positive;
    - `S1192` debe mantenerse;
    - `S7503` está justificado por el contrato.
    - Además, sugiere como alternativa configurar SonarCloud para que no
      analice `.sql` como PL/SQL, decisión que corresponde al director.
  - Validación:
    - `pytest`: 681 pruebas pasan (70 de integración y persistencia).
    - NFR-6: 1000/1000 casos válidos; textos de plantilla: 1000/1000
      válidos.
    - Los hechos coinciden con la línea base (`94a8ecd7…e853`).
    - `ruff`, `pip check` y `git diff --check`: sin errores.
  - Archivos `.sql` rastreados: solo `backend/app/infra/schema.sql`. Está
    en dialecto SQLite: usa `PRAGMA user_version`, `RAISE(ABORT, …)` y
    `BEGIN`/`COMMIT`, y se aplica con `sqlite3.executescript`.
  - Fallo de ejecución frente a Quality Gate:
    - El check de `dcd41d1` es un fallo de **ejecución** del análisis
      (`cancelled`, «The last analysis has failed»). No calculó ni publicó un
      Quality Gate, así que no consta un rechazo.
    - Si el nuevo análisis se completa, su Quality Gate se evaluará aparte.
  - Decisión del director (05/12/2026):
    - Aprobó la corrección de S6331, sus 30 pruebas de regresión y el diff
      revisado.
    - Corregirá él mismo en SonarCloud la asociación del dialecto SQL,
      después de comprobar su alcance.
    - `schema.sql` se mantiene intacto.
    - Se mantiene `async` en el reloj falso. El director revisará y aceptará
      S7503 con su justificación.
    - El orquestador no marcó incidencias ni desactivó reglas.
  - Alcance de la corrección del dialecto: evita aplicar reglas de Oracle
    PL/SQL a SQLite, pero **no aporta análisis estático específico de
    SQLite**. Las garantías del esquema siguen dependiendo de las pruebas.
  - Controles obligatorios que se conservan: las pruebas de integración de
    persistencia, la separación pública/privada, los triggers de
    inmutabilidad (UPDATE y DELETE devuelven `IntegrityError`), la
    inspección idempotente, que no quede ninguna fila tras un fallo y la
    migración atómica (`user_version`).
  - Estado: commit `fix: address SonarCloud findings in narrative pipeline`
    autorizado (cuatro archivos). Merge pendiente del director.
- **Causa real del fallo del análisis del PR #19 y solución:**
  - Análisis de `a50c9ee`: el check run 145775520190 volvió a terminar como
    `cancelled` («The last analysis has failed»), sin Quality Gate. Solo
    publicó una anotación: `python:S7503` en `fake_provider.py:44`.
  - Causa, identificada por el director en SonarCloud: la organización había
    superado el **límite de 50.000 líneas de código** del plan. No era un
    defecto de Detective AI ni de su configuración.
  - Solución aplicada por el director (05/12/2026): eliminó de SonarCloud,
    y solo de SonarCloud, los proyectos `app-sagaf` y `semestralfirgear`
    para liberar capacidad.
  - Relanzamiento sin cambios de código, autorizado por el director:
    - El repositorio no tiene workflows de GitHub Actions; SonarCloud usa
      análisis automático mediante su app de GitHub.
    - El check suite 128583875693 figura como `rerequestable`, pero
      `POST …/check-suites/{id}/rerequest` y `POST …/check-runs/{id}/rerequest`
      devolvieron **404** con el token del usuario. GitHub solo acepta esas
      llamadas de la app propietaria del check.
    - Los mecanismos que quedan son el botón «Re-run» del check en GitHub o
      SonarCloud, o un nuevo push a la rama del PR.
  - El orquestador no modificó el esquema SQLite, no desactivó reglas ni
    marcó incidencias, no hizo el merge y no comenzó T9.

### LOG-015 - Servicio de generación, API, interfaz web y E2E (T9 a T12)

- Fecha: 05/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 1, tareas T9 a T12 (cierre del
  primer vertical slice con `FakeAiProvider`).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer) y Sonnet (qa-engineer y
  developer).
- Modo: TDD (Red → Green → Refactor) con ejecución centralizada en el
  orquestador. El backend (T9–T10) y el frontend (T11–T12) se desarrollaron
  en paralelo, sin archivos compartidos.
- Agente / Rol:
  - qa-engineer, con la Skill `test-driven-development`: pruebas Red.
  - developer, con la misma Skill: código de producción (Green).
  - reviewer, con la Skill `project-code-review`: revisión independiente en
    dos rondas.
  - Orquestador: cierre de T5–T8, Issue, rama, contrato interno de T9–T12,
    ejecución de comandos, demostración del rojo del E2E, corrección de una
    prueba E2E intermitente, dos ajustes menores (subtítulo de la interfaz y
    docstring), `.gitignore` y registro.
  - Director: merge del PR #19 y Gate A.
- Cierre de T5–T8 (verificado por el orquestador): PR #19 integrado (merge
  `638d0e2`) y el Issue #18 cerrado; `main` avanzó por fast-forward; los
  commits `dcd41d1`, `a50c9ee` y `8fb9cca` están integrados; Quality Gate del
  PR #19 en Passed; LOG-001 a LOG-014 presentes; `docs/architecture` sin
  cambios desde la etiqueta `architecture-original` (`3954ba4`); los 20
  archivos del piloto coinciden con `SHA256SUMS.txt`; los cinco archivos
  ajenos siguen fuera de Git; sin cambios pendientes.
- Seguimiento: Issue #20 y rama `feat/case-web-integration`, creada desde
  `638d0e2`.
- Resultado:
  - **T9:** `app/domain/game_service.py` con `GameService` y
    `GenerationGate`.
    - Semilla privada del motor y semilla narrativa con dos llamadas
      independientes a `secrets.randbits(63)` (plan §5.1).
    - Lock de proceso: una segunda generación recibe `GenerationInProgress`
      sin esperar ni encolar. El lock envuelve todo y se libera solo cuando
      termina la limpieza del proveedor.
    - Límite duro con `asyncio.timeout` (295 s) sobre la generación; la
      persistencia va en un hilo (`anyio.to_thread.run_sync`) y fuera del
      límite.
    - Puertos `FactsEngine` y `CaseRepository` en `ports.py`; `SystemClock`
      en `app/infra/system_clock.py`; `FakeAiProvider` con `when_empty`.
  - **T10:** `app/api/{routes,dto,errors}.py`, `app/main.py` y
    `app/config.py`.
    - Rutas de plan §9, DTO con `extra="forbid"` construidos campo a campo,
      errores con mensajes fijos (spec §9) y sin `str(exc)`.
    - 404 `GAME_NOT_FOUND`, `LOCATION_NOT_FOUND` y `NOT_FOUND` (también
      para 405 y `/api` exacto); 409 `GENERATION_IN_PROGRESS`; 422
      `INVALID_LEVEL`, `LEVEL_NOT_AVAILABLE` e `INVALID_REQUEST`; 500/502
      `GENERATION_FAILED`; 503 `AI_UNAVAILABLE`; 504 `GENERATION_TIMEOUT`.
    - Servicio de la SPA en producción local (D12) y prueba de imports por
      AST (`tests/architecture/test_imports.py`).
  - **T11:** interfaz en español con enrutado propio (D12): selector (fácil
    activo; medio y difícil «Próximamente»), carga, expediente, sospechosos,
    lugares, inspección, evidencias descubiertas, error con reintento,
    «Caso por plantillas», recarga y acceso directo por URL. Diseño
    temático de expediente, adaptable y sin recursos remotos.
  - **T12:** E2E real con Playwright y Chromium contra el backend real que
    sirve el build, con `AI_PROVIDER=fake` en dos modos (`valid` y
    `unavailable`).
- Decisión del orquestador dentro del plan: el contrato interno inicial
  hacía que `GameService` recibiera `provider`, lo que obligaba a `domain` a
  importar `app.agents` (prohibido por plan §1). El developer se detuvo y lo
  señaló. Se corrigió sin cambiar la arquitectura: `GameService` recibe un
  `NarrativeWriter` inyectado y la composición construye el `CaseWriter`.
- Evidencia Red/Green (salida real del orquestador):
  - T11: Red con 27 fallos y 1 prueba pasada; `api.test.ts` y
    `router.test.ts` no compilaban (módulos ausentes). Green: Vitest 46/46,
    `tsc` limpio y build correcto.
  - T9–T10: Red con 55 fallos, 33 errores y 10 pruebas pasadas (los
    autochequeos de los escáneres y las reglas de imports ya cumplidas).
    Tras ajustar el constructor, 50 fallos, 32 errores y 16 pasadas. Green:
    779 pruebas.
  - T12: el E2E solo se listó antes de implementar; el rojo se demostró
    después ejecutándolo contra un build del frontend de `main`: 3 fallos.
    Green: 4/4.
  - Hallazgos del reviewer: Red con 4 fallos (405, `/api`, `level` largo y
    guardado tras el límite). Green: 784 pruebas.
- Revisión del reviewer:
  - Primera ronda: aprobable con cambios, sin críticos. Un importante (E2E
    sin rojo) y menores: guardado dentro del límite duro, 405 sin formato,
    `level` sin límite, `type: ignore`, `async` sin `await` (S7503),
    constante duplicada (S1192), props sin `Readonly` (S6759), umbrales de
    tiempo ajustados y peticiones no escaneadas en el E2E.
  - Todos se corrigieron. El orquestador corrigió además una carrera en la
    prueba E2E de flujo completo (1 fallo en 4 ejecuciones) esperando las
    respuestas con `waitForResponse`; después, 6 de 6 ejecuciones en verde.
  - Segunda ronda: aprobable. Un menor (docstring obsoleto), corregido.
- Lecciones de SonarCloud aplicadas: funciones síncronas donde no hay
  `await`, constantes en un solo módulo y props `Readonly`. No se añadió
  infraestructura de cobertura ni de CI.
- Problemas detectados:
  - La contradicción de capas del contrato interno, descrita arriba.
  - La intermitencia de la prueba E2E, causada por la propia prueba.
  - El subtítulo de la interfaz prometía interrogatorios, fuera del alcance
    del slice; se cambió.
- Limitaciones y pendientes:
  - La API no distingue un caso del proveedor simulado de uno del fallback
    por plantillas; solo `model_id` (privado) los diferencia.
  - La medición del plazo total de 300 s queda pendiente para T15–T16.
  - El estado 503 durante la recuperación de la sesión MCP (plan §2.1) se
    implementa en T14.
- Intervención humana: el director integró el PR #19 y autorizó el Gate A
  de T9–T12.
- Validación:
  - `pytest`: 784 pruebas pasan (103 de T9–T10, incluidas concurrencia,
    timeout y aislamiento de información).
  - NFR-6: 1000/1000 casos válidos, sin violaciones; hash de los hechos
    igual a la línea base (`94a8ecd7…e853`); textos de plantilla 1000/1000
    válidos.
  - Vitest 46/46, `tsc --noEmit` limpio, `vite build` correcto y Playwright
    4/4 en Chromium.
  - `ruff check` limpio, `pip check` sin errores y `git diff --check` sin
    problemas.
  - Sin dependencias nuevas, sin Ollama, sin modelos ni inferencias. Sin
    cambios en `schema.sql`, la arquitectura original ni las evidencias del
    piloto. Los cinco archivos ajenos siguen fuera de Git.
  - Antes de cada comando con efectos se aplicó la regla de la sección 9 de
    `CLAUDE.md`.
- **Correcciones previas al Gate B (decisiones del director, 05/12/2026):**
  - Errores internos: el director autorizó el código `INTERNAL_ERROR`.
    - Toda excepción no prevista devuelve 500 con el formato existente y el
      mensaje fijo «Se produjo un error interno. Inténtalo de nuevo.».
    - Un middleware HTTP la captura sin relanzarla, de modo que uvicorn no
      imprime la traza. El log registra solo el tipo de excepción, sin su
      texto ni `exc_info`.
    - Ampliación del contrato documentada en `plan.md` §9.
  - Plazo total y guardado (revisión pedida por el director):
    - El límite duro de 295 s cubre la generación. La persistencia de un caso
      aprobado va después, en un hilo, con el lock tomado, y no se cancela.
    - La espera por bloqueos de SQLite ya estaba acotada a 5 s por el valor
      por defecto de `sqlite3`, pero de forma implícita. Ahora es explícita
      (`SqliteCaseRepository(..., busy_timeout_s=5.0)`) y tiene pruebas. Si
      se agota, la transacción se revierte: 500 `INTERNAL_ERROR`, sin
      partida y con el lock liberado.
    - **No se garantiza el límite de 300 s de forma absoluta:** el tiempo de
      E/S de la escritura en sí no está acotado por el plazo. Con SQLite
      local es del orden de milisegundos; se medirá en T15–T16.
    - El lock se libera solo cuando el hilo termina el commit o el rollback.
      `anyio.to_thread.run_sync` no abandona el hilo ante una cancelación,
      así que una transacción nunca sigue ejecutándose tras liberar el lock.
      Si la petición se cancela durante el guardado, la transacción termina
      de forma atómica (partida completa o ninguna).
    - No se añadieron cancelaciones ni cambios de arquitectura. Documentado
      en `plan.md` §11.
  - Origen en modo fake: la API devolvía `origin="llm"` aunque no se usaba
    ningún LLM. El director aprobó la opción A:
    - con `AI_PROVIDER=fake` el caso se persiste con `origin="template"` y
      `model_id="fake"` (`GameService(narrative_origin=...)`, compuesto en
      `main.py`), y la interfaz muestra «Caso por plantillas»;
    - sin cambios en `schema.sql` ni en el contrato público;
    - limitación documentada en `plan.md` §9: la API no distingue el
      proveedor simulado del fallback.
    - Red con 3 fallos de pytest y el E2E de flujo completo en rojo. Green:
      4 pruebas de pytest y el E2E en verde.
  - El director aprobó las correcciones de `INTERNAL_ERROR` y de la espera
    acotada de SQLite, y mantiene pendiente la medición del plazo de 300 s
    para T15–T16.
  - Evidencia Red/Green: Red con 8 fallos (3 de API, 4 de repositorio y 1
    de servicio). Green: 8 pruebas.
  - Validación tras las correcciones: `pytest` 796 pruebas; `ruff` y
    `pip check` limpios; 1.000 semillas con el hash de la línea base;
    plantillas 1000/1000; Vitest 46/46; `tsc` limpio; build correcto;
    Playwright 4/4 en tres ejecuciones seguidas; `git diff --check` limpio.
- Prueba de aceptación humana (director, servidor fake en 127.0.0.1:8000):
  - Comprobaciones funcionales aprobadas, incluida la vista móvil.
  - Defectos detectados:
    - concordancia de género incorrecta en roles y en la relación de la
      víctima (p. ej., «Emilio Sandoval, propietaria de la mansión»,
      «Daniela Peralta, fotógrafo de lotes»);
    - «trabaja como cliente habitual», que trata relaciones como empleos;
    - nombres de lugar sin artículo ni contracción en las evidencias
      («Cerca de Bodega», «Entre los papeles de Jardín de Invierno»);
    - evidencia de motivo ambigua (despido);
    - mejoras visuales: cuadrícula de lugares, botones alineados,
      numeración de evidencias, contador de lugares y altura de las tarjetas
      de nivel.
  - Causa raíz:
    - el catálogo `easy_v1` tenía roles y relaciones con género fijo, y los
      nombres se asignaban sin información de género;
    - el motor usaba un único predicado («trabaja como») para todos los
      roles;
    - las plantillas insertaban `place.name` tras «de» o «en».
- Correcciones (TDD; orquestador, `qa-engineer`, `developer` y
  `reviewer`):
  - Catálogo:
    - `PERSON_GENDERS` con género explícito por nombre (nunca deducido de
      la terminación);
    - formas masculina y femenina (`Forms`) para roles y relación de la
      víctima;
    - `RoleTemplate` con predicado propio para clientes, amigos de la
      familia y personal de limpieza;
    - `in_text` con artículo para escenarios y lugares;
    - plantillas con `{place}`, `{of_place}`, `{role}` y `{of_role}`;
    - motivo del despido aclarado sin hechos nuevos («el despido sin
      indemnización que había sufrido y que consideraba injusto»).
  - El motor conserva el mismo orden de llamadas a `rng`.
  - El repositorio lista las evidencias por orden de descubrimiento
    (`ORDER BY i.rowid, e.display_order`), sin cambios de esquema.
  - Frontend:
    - cuadrícula de 2 × 2 desde 720 px y una columna en móvil;
    - botones de inspección alineados abajo;
    - «Evidencia N» por orden de descubrimiento, sin identificadores;
    - contador «n de 4 lugares inspeccionados» (no revela evidencias
      pendientes);
    - tarjetas de nivel de igual altura;
    - sin dependencias ni imágenes.
  - No se modificaron `models.py`, `contracts/` ni `schema.sql`.
  - `CATALOG_VERSION` y `ENGINE_VERSION` no cambian (decisión pendiente del
    director).
  - Las coartadas (texto y `authorized_facts[1]`) no se tocaron por mandato,
    así que conservan «en Bodega» sin artículo. Limitación conocida.
  - Ajuste de 4 pruebas demasiado estrictas (`qa-engineer`):
    - exclusión de `PERSON_GENDERS` del escaneo de apellidos;
    - patrón «cruzado a {suspect}»;
    - la contracción «del Museo» se acepta como correcta;
    - reemplazo sin distinguir mayúsculas en N-5.
- Integridad del dominio:
  - línea base de 1.000 semillas guardada antes del cambio y comparación
    campo a campo: 0 cambios fuera de los campos textuales autorizados.
    Cambian `victim.relation` (386), `victim.base_description` (386),
    `stolen_item.base_description` (1000), `public.role` (945),
    `public.base_description` (3000), `authorized_facts[0]` (3000),
    `authorized_facts[2]` (1158) y `evidence[].base_text` (5000);
  - sin cambios en culpable, método, motivo, cronología, coartadas,
    distribución de evidencias ni selección de personajes y lugares.
- Revisión del `reviewer`: «Aprobable con cambios». Dos hallazgos menores,
  corregidos con TDD (Red visto fallar, después Green) y cerrados por el
  `reviewer`:
  - las trazas de `service_window` y `replica_swap` presuponían un oficio
    («guante de trabajo», «materiales del oficio»). Ahora usan una
    redacción neutra («un guante como los que usa {role}», «materiales que
    maneja {role}»);
  - con inspecciones en paralelo, la numeración del cliente podía no
    coincidir con el orden del servidor. Ahora las inspecciones se
    serializan: todos los botones se deshabilitan mientras hay una en curso.
  - El orquestador corrigió un cast de tipos en
    `SerializedInspection.test.tsx` para `tsc`.
  - Hallazgos abiertos para el director:
    - hashes de referencia;
    - versiones del catálogo y del motor;
    - textos de las coartadas («en Bodega» y «tranquilo» sin concordancia
      de género; son textos privados y no se muestran en la interfaz).
- Validación tras las correcciones de aceptación:
  - `pytest`: 845 pasan y 10 fallan. Los 10 son los hashes de referencia
    de AC-30 (semillas 0, 1, 2, 3, 7, 42, 99, 123, 500 y 999), que esperan
    la aprobación del director para regenerarse.
  - NFR-6: 1000/1000.
  - Plantillas: 1000/1000.
  - `ruff check` y `pip check` limpios.
  - Vitest 56/56, `tsc` limpio, build correcto.
  - Playwright 11/11, con móvil de 375 px sin desbordamiento horizontal.
  - `git diff --check` limpio.
- Decisiones finales del director (05/12/2026):
  - aprobó las correcciones de aceptación y la comparación de las 1.000
    semillas;
  - versionado: `CATALOG_VERSION` `easy-v1` → `easy-v2` y `ENGINE_VERSION`
    `facts-engine-1` → `facts-engine-2`. La reproducibilidad depende de la
    semilla, la versión del catálogo y la versión del motor (documentado en
    `plan.md` §3). Las partidas persistidas no se migran;
  - coartadas privadas: solo corrección gramatical (concordancia de
    género, artículos y contracciones), sin cambiar afirmaciones, horarios,
    ubicaciones ni significado. Con TDD;
  - regenerar los 10 hashes de AC-30 tras la comparación final;
  - no aplicar `ruff format` a los 19 archivos señalados.
- Implementación (TDD):
  - Red (`qa-engineer`): 8 fallos de aserción, además de los 10 golden.
    Pruebas: versión del catálogo y del motor, plantillas de coartada,
    `authorized_facts[1]` con `in_text`, coartada sin nombre de catálogo
    desnudo, concordancia de «tranquilo/tranquila», oráculo del texto exacto
    y oráculo de invarianza actualizado.
  - Green (`developer`):
    - `CALM_FORMS = Forms("tranquilo", "tranquila")`;
    - la plantilla `alibi_resting` usa `{calm}`;
    - la coartada y `authorized_facts[1]` usan el `in_text` del lugar
      («Estuve en la bodega…», «Declara haber estado en el patio de
      entrada…»);
    - el orden de las llamadas a `rng` no cambia.
  - Referencias a las versiones: se actualizaron las del código, las
    pruebas y `plan.md` §3. No se cambiaron, por ser datos con procedencia
    propia que no genera el motor y porque ningún código compara la
    versión: los fixtures `tests/fixtures/adapted_from_pilot/*.json` y el
    caso sintético de `tests/unit/conftest.py`.
- Comparación final frente a la línea base original de 1.000 semillas,
  anterior a las correcciones de Issue #20:
  - 0 cambios inesperados;
  - campos que cambian: los textuales autorizados más
    `declared_alibi.base_text` (3000), `authorized_facts[1]` (3000),
    `catalog_version` (1000) y `engine_version` (1000), exactamente v1 → v2;
  - 3.000 coartadas comprobadas: mismo `location_key`, mismo intervalo,
    mismas horas y misma plantilla tras normalizar el lugar y
    «tranquilo/a». Significado cambiado: 0;
  - culpable, método, motivo, cronología, selección de personajes y
    lugares y distribución de evidencias sin cambios.
- Hashes de AC-30 regenerados para `easy-v2` / `facts-engine-2`:

  | Semilla | SHA-256 |
  |---|---|
  | 0 | `85c3cc361fe570d0f9d802f354d5c97ffa5a3224ea55ff01020b44bdf5f055e4` |
  | 1 | `db2a816acd7f905484555a4eb620c8cd0125aaa33492342dbb1beaf497388fcc` |
  | 2 | `607ea9f7756f2c25bbbfdadfc5ad723e118c063cd59eb986bda0dd62e09ec057` |
  | 3 | `7e007816501f779e808d8e5ab94906e4f2e2e3f664d0bdfc1a0ec16bbd7487e1` |
  | 7 | `dfaef5d0237f3b914473a012fef47126daaf3b7ac4fa8f4bb83628b377d56323` |
  | 42 | `29b1ce9986e83f4c69356ddca4558d398e0542e36c2ae3adf14b62b91e90312e` |
  | 99 | `ca21cec74fb8aef35ec3f783ee410b635c8791749cc101cb8dfc1534e40919df` |
  | 123 | `e11a79018ecb52820e52b3359fb646c4fd73efa96cea5c4d0689edeb8f6c5879` |
  | 500 | `70aff56d39249cd3ee2bdeb6b38479255295922962c419d5bdb7e711771fc0d3` |
  | 999 | `cee74ebfdacd3c59439c70ca1d82de4975b54f506d4ccad523ef463e9c609447` |

- Verificación final:
  - `pytest` 859/859;
  - `ruff check` y `pip check` limpios;
  - NFR-6 1000/1000;
  - plantillas 1000/1000;
  - Vitest 56/56, `tsc` limpio, build correcto;
  - Playwright 11/11;
  - `git diff --check` limpio.
- Revisión final del `reviewer`: **Aprobable**, sin hallazgos críticos ni
  importantes. Observación menor sin efecto funcional: el módulo se sigue
  llamando `easy_v1.py` aunque la versión sea `easy-v2`; no se renombra
  para no ampliar el alcance.
- Aprobación final del director (05/12/2026):
  - aprobó los resultados de T9–T12, `easy-v2` / `facts-engine-2` y los 10
    hashes regenerados;
  - mantiene temporalmente el nombre `easy_v1.py` y registra la
    inconsistencia como **deuda técnica menor**: el módulo `easy_v1.py`
    contiene el catálogo `easy-v2`;
  - no se aplica `ruff format` masivo ni se añaden más mejoras visuales;
  - autorizó el Gate B (commit, push y PR).
- Reproducibilidad: un caso se reproduce con la semilla, `CATALOG_VERSION`
  y `ENGINE_VERSION`. Para reproducir una versión antigua hace falta el
  código de esa versión (el commit correspondiente); no basta con conocer
  sus identificadores (`plan.md` §3).
- Evidencia de la regresión de aceptación:
  `docs/evidence/slice-1/acceptance-regression.md`. Contiene el método, las
  métricas por campo, el resultado de la comprobación de coartadas y
  muestras antes y después. Se revisó antes de copiarlo: no contiene
  credenciales, rutas personales ni datos del entorno local.
- Evidencia: Issue #20, rama `feat/case-web-integration`.
- Estado: aprobado por el director (Gate B). Commit, push y PR autorizados.

### LOG-016 - Gateway MCP y adaptador del proveedor de IA (T13 y T14)

- Fecha: 06/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 1, tareas T13 y T14 (frontera
  MCP hacia Ollama, sin inferencias reales).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer) y Sonnet (qa-engineer y
  developer).
- Modo: TDD (Red → Green → Refactor) con ejecución centralizada en el
  orquestador.
- Agente / Rol:
  - qa-engineer, con la Skill `test-driven-development`: pruebas Red.
  - developer, con la misma Skill: código de producción (Green).
  - reviewer, con la Skill `project-code-review`: revisión independiente en
    dos rondas.
  - Orquestador:
    - cierre de T9–T12, Issue, rama y diseño interno de T13–T14;
    - comprobación de compatibilidad del SDK;
    - ejecución de comandos y experimento de terminación de procesos;
    - acotar en el tiempo una prueba que se colgaba en Red;
    - ajuste manual de 8 líneas largas (E501) sin cambios de lógica;
    - `.gitignore` y registro.
  - Director: merge del PR #21, Gate A de T13–T14, aprobación del canal de
    PID, de las correcciones del cierre no confirmado y del fallo de
    arranque (opción a), del ajuste de dos pruebas intermitentes y
    autorización del Gate B condicionada a la regresión y al reviewer.
- Cierre de T9–T12 (verificado por el orquestador):
  - PR #21 integrado (merge `d4de930`) e Issue #20 cerrado;
  - `main` avanzó por fast-forward y su árbol es idéntico al commit aprobado
    `e01a294`;
  - Quality Gate de SonarCloud del PR #21 en Passed;
  - LOG-001 a LOG-015 presentes;
  - `docs/architecture` sin cambios desde la etiqueta `architecture-original`
    (`3954ba4`), y `experiments/ollama-pilot` y los fixtures del piloto sin
    cambios;
  - los cinco archivos ajenos siguen fuera de Git;
  - sin cambios pendientes en archivos rastreados.
- Seguimiento: Issue #22 y rama `feat/mcp-ai-integration`, creada desde
  `d4de930`.
- Compatibilidad mcp 1.28.0 con anyio 4.16.0 (el diseño se había analizado
  con 4.12.1):
  - Comprobada leyendo el código instalado:
    - mcp declara `anyio>=4.5`;
    - `CancelScope.__exit__` sigue prohibiendo salir de un cancel scope
      desde otra tarea;
    - `stdio_client` cierra stdin, espera 2 s y termina el árbol de
      procesos con un Job Object;
    - `send_request` convierte el timeout de lectura en `McpError(408)`;
    - el cliente no envía `notifications/cancelled`;
    - Uvicorn usa `ProactorEventLoop` en Windows.
  - Confirmada de forma experimental con un subproceso real del gateway:
    sesión persistente, reciclado, cancelación nativa de `asyncio.timeout`,
    apagado del lifespan sin `RuntimeError` de cancel scope y
    `process=native` en las 22 sesiones medidas.
- Implementación:
  - T13 (`backend/gateway/`):
    - `server.py`: FastMCP `detective-ai-gateway` por stdio, con logs
      `WARNING`;
    - herramienta `case_narrate(request, timeout_s, seed)`:
      - valida el tamaño (≤ 16 KB), `NarrativeRequest`, `timeout_s` y `seed`;
      - renderiza el prompt versionado
        `prompts/case_narrate.v1.md` (datos en JSON delimitado y declarados
        como datos, no instrucciones; `prompt_sha256`);
      - devuelve `{content, meta}` o `{error: UNAVAILABLE | TIMEOUT |
        PROVIDER_ERROR | INVALID_REQUEST}`;
    - modo registro (`GATEWAY_RECORD_DIR`) solo si está definido;
    - `ollama_client.py`: `POST /api/chat` con `stream=false`, `format` igual
      al esquema de `NarrativeDraft`, `num_ctx=4096`, `temperature=0.7`,
      `num_predict=1500`, `seed` y `keep_alive="2m"`. Plazo `timeout_s − 2`,
      aplicado como timeout de `httpx` y como plazo total, para que una
      respuesta enviada a goteo no lo supere;
    - el gateway no importa `app.*`; los contratos se comparten en
      `contracts/`.
  - T14:
    - `app/ai/mcp_session.py` (`GatewaySessionManager`, D7):
      - una tarea propietaria abre y cierra `stdio_client` y
        `ClientSession` en la misma tarea;
      - estados `idle`, `starting`, `ready`, `recycling`, `dead` y `closed`;
      - recreación en la siguiente generación, sin bucles de reinicio;
      - reciclado protegido y acotado a `QUIESCE_S`;
      - nunca coexisten dos subprocesos;
      - nunca propaga errores al lifespan, salvo cancelación,
        `KeyboardInterrupt` y `SystemExit`;
      - registra el bucle, `process=native|fallback`, `startup_s` y
        `recycle_s`.
    - `app/ai/mcp_provider.py` (`McpAiProvider`, compatible con
      `AiProvider`):
      - el tiempo consumido por `ensure_ready` se descuenta del intento;
      - mapeo de errores: `TIMEOUT` → `AiTimeout`, `UNAVAILABLE` y
        conexión cerrada → `AiUnavailable`, y error de la herramienta o
        excepción inesperada → `AiProviderError`, sin `str(exc)`;
      - timeout del cliente o cancelación → reciclado antes de devolver.
    - `config.py` y `main.py`:
      - `AI_PROVIDER=mcp`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL` y
        `GATEWAY_RECORD_DIR` (opcional);
      - el entorno del subproceso solo lleva estas variables, además de las
        básicas del SDK;
      - el lifespan arranca la tarea propietaria sin esperarla, así que la
        aplicación arranca aunque el gateway esté roto;
      - `FakeAiProvider` sigue siendo el proveedor por defecto y con `fake`
        no se lanza ningún subproceso.
  - `.gitignore`: `*.tsbuildinfo`.
- Hallazgo y corrección durante Green (limitación del SDK en Windows):
  - Problema:
    - `terminate_windows_process_tree` hace `TerminateJobObject` y
      `terminate()` sin esperar;
    - el `python.exe` del venv es un lanzador cuyo hijo es el intérprete
      real.
  - Efecto: la prueba de timeout del cliente falló 2 de 5 veces. En un
    experimento, el intérprete real seguía vivo unos milisegundos tras
    volver la llamada (1 de 6).
  - Corrección:
    - el gateway anuncia `{"pid", "ppid"}` en
      `InitializeResult.instructions`;
    - la tarea propietaria espera a que terminen esos procesos (ctypes en
      Windows, `os.kill` en POSIX), acotado a `QUIESCE_S`.
  - Después de la corrección: 10/10 en verde.
  - El reviewer considera aceptable este canal y señala que es un pequeño
    contrato entre gateway y backend. El director lo **aprobó** el
    06/12/2026 y pidió documentarlo (plan §10.1.1): propósito, problema en
    Windows, formato, validación de los PID, relación con `QUIESCE_S`,
    limitación por reutilización de PID y que es una convención interna, no
    una garantía de MCP.
- Revisión independiente: primera ronda «Aprobable con cambios».
  - Hallazgos importantes:
    1. faltaban los tiempos de reciclado y la variante de proceso;
    2. faltaba una prueba del límite duro real con la cancelación nativa de
       `asyncio.timeout`;
    3. `ensure_ready` no se descontaba del presupuesto del intento.
  - Hallazgos menores:
    - excepción inesperada sin mapear;
    - `restype` sobre `ctypes.windll` compartido;
    - cota de `close()` corta;
    - `KeyboardInterrupt` absorbido.
  - Todos se corrigieron con TDD: Red con 4 fallos de aserción y 1 cuelgue,
    que el orquestador acotó con `fail_after(5)`; después, Green.
  - La prueba del límite duro (`test_t14_d16_hard_limit_cancels_recycles_and_frees_the_lock`)
    pasó ya en Red: no se vio fallar (CLAUDE.md §4). Se registra como
    **prueba de caracterización y regresión**, no como evidencia Red: confirma
    D16 con la cancelación nativa de `asyncio.timeout`.
- Revisión de cierre (primera versión): «Aprobable», sin hallazgos críticos
  ni importantes abiertos. Quedaban como menores el canal de PID (pendiente
  de decisión) y lo anterior sobre la prueba del límite duro. Validación de
  esa versión: T13–T14 66/66 en tres ejecuciones seguidas y `pytest`
  925/925.
- Comprobación previa al Gate B de las cinco condiciones del director
  (orquestador): fallaban las condiciones 1 y 2.
  - `_wait_processes_gone` solo registraba un aviso si los PID seguían vivos
    tras `QUIESCE_S`, y el estado pasaba a `dead`; la siguiente generación
    podía arrancar otro gateway sin confirmar el fin del anterior.
  - Con PID ausentes o inválidos no se esperaba nada.
- Corrección 1 (aprobada por el director, TDD con qa-engineer → developer →
  reviewer): estado nuevo `unconfirmed`, distinto de `dead`.
  - PID vivos tras `QUIESCE_S` → `unconfirmed` con los PID pendientes; la
    tarea propietaria nunca arranca otro gateway en ese estado;
    `ensure_ready` vuelve a consultar los PID dentro de su presupuesto y, si
    terminaron, pide un único arranque; si no, 503 `AI_UNAVAILABLE`.
  - Identidad ausente o inválida → inicialización rechazada (aviso fijo
    «gateway identity missing»), cierre por el SDK y `unconfirmed` con
    identidad desconocida (503 hasta la recuperación manual).
  - `recycle()` devuelve `False` en `unconfirmed`; `close()` funciona desde
    cualquier estado. Los PID solo se consultan y no aparecen en logs ni API.
  - Pruebas nuevas (`test_mcp_unconfirmed_shutdown.py`, 10): Red con 8
    fallos («DID NOT RAISE AiUnavailable») y 2 salvaguardas que ya pasaban;
    Green 10/10.
- Revisión de la corrección 1: «Aprobable con cambios», con dos hallazgos
  importantes:
  1. un fallo de `initialize()` con el proceso ya lanzado dejaba `dead` y
     permitía otro arranque sin confirmar el fin del anterior;
  2. dos pruebas antiguas
     (`test_t14_d16_hard_limit_cancels_recycles_and_frees_the_lock` y
     `test_t14_d16_external_cancellation_recycles_before_leaving`) fallaron
     de forma intermitente en 3 de 4 ejecuciones de la suite con «old
     gateway alive»: los PID anunciados sí terminaron, pero psutil veía vivo
     un tercer proceso del árbol. El árbol real en Windows es lanzador
     `python.exe` → `conhost.exe` + intérprete `python.exe`. **Causa
     probable, no confirmada:** `conhost.exe`, que el canal no supervisa,
     sobrevive unos milisegundos. Tras el diagnóstico no se reprodujo en 8
     ejecuciones más.
- Decisión del director (06/12/2026): opción (a) y ajuste de las dos
  pruebas.
  - Corrección 2 (TDD): si el proceso llegó a lanzarse y `initialize()`
    falla o agota `STARTUP_S` antes de recibir una identidad válida →
    `unconfirmed` con identidad desconocida y 503; un fallo anterior al
    lanzamiento efectivo sigue en `dead` y se reintenta. Pruebas nuevas
    (`test_mcp_startup_failure.py`, 5): Red con 3 fallos
    (`'dead' == 'unconfirmed'`) y 2 guardas del fallo previo al lanzamiento
    que ya pasaban; Green 5/5.
  - Ajuste de pruebas: helper `assert_tree_gone` en `_mcp_helpers.py`
    (nombres capturados con los procesos vivos; Python y procesos
    desconocidos se comprueban de forma estricta; `conhost.exe` espera como
    mucho 2 s con `psutil.wait_procs`; si queda algo, la prueba falla con
    nombre, pid y estado). Autopruebas del helper en
    `test_mcp_process_assertions.py` (7). Sin cambios en los timeouts de
    producción.
  - El orquestador ajustó a mano una línea larga (E501) de una prueba.
  - `plan.md` actualizado: §2.1 punto 7, excepción en §10.1 punto 3 y
    §10.1.1 (canal de PID, procesos supervisados: lanzador e intérprete, no
    `conhost.exe`, y recuperación manual).
- Recuperación manual (identidad desconocida): detener el backend, comprobar
  que no queda ningún proceso `gateway.server` (comando documentado en el
  plan §10.1.1, verificado con resultado 0), y reiniciar el backend.
- Validación final:
  - suites T13–T14 (7 archivos, 88 pruebas): 88/88 en 5 ejecuciones
    consecutivas (unos 145 s cada una), sin procesos del gateway huérfanos;
  - `pytest` completo: 947/947. Un aviso de terceros:
    `IncompleteFieldDefinitionWarning` de `pydantic_settings` al importar
    FastMCP;
  - `ruff check` del backend, `pip check` y `git diff --check` limpios;
  - NFR-6 1000/1000 y plantillas 1000/1000;
  - aislamiento de semillas y datos privados: conjunto explícito de 20
    pruebas (`test_api_no_private_data.py` y las de AC-14/AC-30 de semillas,
    más la integración que comprueba que Ollama recibe solo la semilla
    narrativa), 20/20;
  - Vitest 56/56, `tsc` y build correctos;
  - Playwright en modo fake 11/11.
  - Sin Ollama real, sin descargas y sin inferencias: Ollama falso con
    `http.server` en 127.0.0.1 y `httpx.MockTransport`.
- Mediciones (22 sesiones de las pruebas de integración, Ollama falso):
  - `startup_s`: mínimo 1,09, máximo 2,57 y media 1,37;
  - `recycle_s`: mínimo 0,02, máximo 2,04 y media 0,30. El máximo
    corresponde al gateway suspendido: 2 s de espera del SDK más la
    terminación;
  - `ProactorEventLoop` con `process=native` en 22/22. `process=` se
    **deduce** del tipo de bucle, la misma condición con la que el SDK pasa
    a `FallbackProcess`; no se observa directamente en el SDK.
- Decisiones respetadas: D7 (sesión persistente en tarea propietaria), D9
  (prompt versionado en el gateway y `contracts/` compartido), D10 (logs sin
  datos privados y registro solo con `GATEWAY_RECORD_DIR`), D16 (reciclado
  antes de liberar el lock, error dentro de 300 s, 503 sin llegar a Ollama) y
  D17 (no se modifica el entorno de Ollama).
- Limitaciones:
  - no se asume que cerrar el gateway o cancelar una petición detenga la
    inferencia en Ollama; se medirá en T15 con Ollama real;
  - los tiempos medidos son con un Ollama falso;
  - el canal de PID es una convención interna, no una garantía de MCP;
  - reutilización de PID: puede retrasar la recuperación o mantener el
    servicio indisponible hasta que termine el proceso ajeno, al que nunca
    se envía nada;
  - identidad desconocida (identidad ausente o fallo de `initialize()` con
    el proceso lanzado): 503 hasta la recuperación manual;
  - `conhost.exe` no se supervisa; la causa de la intermitencia no está
    confirmada;
  - riesgo residual teórico (reviewer, menor): si el SDK lanzara el proceso
    y fallara antes de devolver sus canales, el estado quedaría `dead`; no
    se observó en el código revisado ni hay prueba que lo cubra;
  - si `close()` agota su cota, el SDK no termina el árbol (caso
    improbable).
- Evidencia: Issue #22, rama `feat/mcp-ai-integration`.
- Revisión final del reviewer: «Aprobable», sin hallazgos críticos ni
  importantes; las cinco condiciones del director se cumplen. Dos menores
  atendidos en documentación (remisión a la excepción en plan §10.1 punto 2
  y el riesgo residual teórico anterior).
- Estado: implementado, verificado localmente y aprobado por el reviewer.
  Gate B (commit, push y PR hacia `main` con `Closes #22`) autorizado por el
  director; el merge queda a cargo del director.

### LOG-017 - Preparación de la evaluación con Ollama real (T15–T16)

- Fecha: 06/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 1, tareas T15 y T16
  (preparación, intentos de smoke, smoke exploratorio y diagnóstico de N-1).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer) y Sonnet (qa-engineer).
- Modo: ODD para el arnés de evaluación, con pruebas automáticas sin
  Ollama y ejecución centralizada en el orquestador.
- Agente / Rol:
  - qa-engineer: arnés `evals/s1/run_eval.py`, launcher `launch_eval.ps1`,
    `README.md` y pruebas `backend/tests/unit/test_run_eval.py`.
  - reviewer: revisión independiente en dos rondas.
  - Orquestador: cierre de T13–T14, Issue y rama, comprobación del entorno,
    ejecución de comandos, diagnóstico de una fuga de `monkeypatch` entre
    pruebas, commit, push y lanzamiento del launcher.
  - Director: merge del PR #23, Gate A de T15–T16, aprobación de la
    derivación de semillas y de las reglas de medición, autorización del
    commit del arnés, de `ollama serve` con `OLLAMA_NUM_PARALLEL=1` solo para
    el proceso experimental y del smoke.
- Cierre de T13–T14 (verificado): PR #23 integrado (merge `e9ed1ab`), Issue
  #22 cerrado, `main` igual a `origin/main` y con el árbol del commit
  aprobado `b6f3f04`, Quality Gate de SonarCloud en Passed (PR y `main`),
  LOG-001 a LOG-016 presentes, arquitectura (`3954ba4`) y piloto sin cambios,
  los cinco archivos ajenos fuera de Git.
- Seguimiento: Issue #24 y rama `feat/ollama-evaluation`, creada desde
  `e9ed1ab`.
- Entorno observado (sin cargar modelos):
  - 7,69 GB de RAM física; con Claude Desktop y Brave abiertos, entre 0,66 y
    1,34 GB disponibles (Claude ≈ 1,36 GB y Brave ≈ 1,33 GB de working set);
    memoria virtual 18,19 GB (7,51 GB libres) y archivo de paginación de
    10,5 GB;
  - Ollama 0.40.19 detenido (con acceso directo en el arranque de Windows);
    modelos `qwen2.5:3b` (digest `357c53fb659c…`, igual al piloto),
    `qwen2.5-coder:3b`, `qwen3:4b` y `nomic-embed-text`;
  - `OLLAMA_NUM_PARALLEL` sin definir en ningún ámbito;
  - sin gateways ni servidores de demostración en ejecución.
- Decisiones del director:
  - semillas: 63 bits superiores de `SHA-256("<etiqueta>/<i>")` (UTF-8,
    índice decimal desde 0) con etiquetas independientes para motor y
    narrativa; 10 semillas oficiales y 4 sondas de T15 (`p01..p04`) que no
    se solapan con las oficiales;
  - la mediana de latencia del criterio incluye los casos fallidos; además
    se informan la mediana de los exitosos, el máximo y los timeouts;
  - la semilla narrativa se conserva en `attempts.jsonl` y la del motor solo
    en `canonical.json`; los resultados no se añaden automáticamente a Git.
- Arnés (resumen): modos `check`, `dry-run`, `smoke`, `cut`, `run`,
  `finalize`, `make-seeds` y `verify-seeds`; `GameService`, `McpAiProvider` y
  gateway reales con SQLite propio; fallback desactivado; parámetros
  aprobados; puerta de RAM ≥ 3,6 GB antes de cargar y aborto por debajo de
  1,0 GB en todos los modos; descarga con `keep_alive=0` y `/api/ps`;
  artefactos de plan §13 más `coherence.json`, `isolation.json`,
  `metrics_summary.json`, `status.json` y `criteria.json`.
- Revisión independiente:
  - primera ronda: «Aprobable con cambios», con 4 hallazgos importantes
    (RAM sin vigilancia continua en `cut`; launcher que usaba el CLI de
    `ollama` sin cota temporal; sin `finally` ante Ctrl+C; riesgo de
    arrancar un segundo Ollama o detener un PID reutilizado) y 5 menores.
    Todos se corrigieron;
  - segunda ronda: «Aprobable para el commit y el smoke real». Menores
    residuales: cerrar la ventana con la X no ejecuta el `finally` (el modelo
    se descarga a los 2 min por `keep_alive`); una precarga de `cut` puede
    tardar hasta 180 s en atender un aborto por RAM.
- Validación (sin Ollama):
  - `ruff` limpio; `test_run_eval.py` 73/73 en dos ejecuciones (antes de la
    corrección de la fuga de `monkeypatch`, 5 fallos solo en la suite
    completa);
  - `make-seeds` reproducible byte a byte; `verify-seeds` con 9
    comprobaciones PASS; recálculo independiente de las 28 semillas: coinciden,
    28 únicas, ≤ 63 bits;
  - dry-run: 10 casos con todos los artefactos, aislamiento correcto y sin
    rutas personales; `finalize` da PASS/FAIL/PENDING por criterio;
  - launcher solo ASCII y sin errores de análisis de PowerShell.
- Commit previo a la inferencia: `8b2807d` («test: prepare reproducible
  Ollama evaluation harness»), subido a `feat/ollama-evaluation` para fijar
  semillas y metodología antes de cualquier inferencia real.
- Primer intento de smoke (06/12/2026, 17:49–17:50):
  - launcher creado por WMI (padre `WmiPrvSE.exe`); sobrevivió al cierre de
    Claude Desktop;
  - Ollama propio arrancado con `OLLAMA_NUM_PARALLEL=1` solo en ese proceso;
    `check`: versión, digest, `/api/ps` vacío, sin gateways y
    `OLLAMA_NUM_PARALLEL=1` correctos;
  - **RAM disponible 2,80 GB < 3,6 GB: el launcher se detuvo sin cargar el
    modelo** (estado `ERROR`, código 1 de `check`);
  - limpieza verificada: `/api/ps` vacío, Ollama propio detenido, sin
    procesos `ollama`, sin puerto 11434 en escucha y sin gateways.
- Intentos 2 y 3 de smoke (director: reiniciar Windows y relanzar igual):
  - 18:02–18:04, tras reiniciar, con Brave y Ollama cerrados: 2,78 GB;
  - 18:10–18:11, cerrando también Vincular al teléfono: 2,85 GB;
  - en ambos, el launcher se detuvo en la puerta sin cargar el modelo,
    `/api/ps` quedó vacío, el Ollama propio se detuvo y no quedaron
    procesos `ollama` ni gateways.
- Medición de memoria sin modelo (director: «medir consumo primero»;
  script de solo lectura lanzado por WMI, 18:13–18:15, Claude cerrado):
  - RAM disponible (psutil) a los 30, 60 y 90 s: 2,89, 2,76 y 2,83 GB;
  - mayores consumos: `svchost` ×85 ≈ 1,28 GB; `msedgewebview2` ×6 ≈
    0,33 GB; Defender (`MsMpEng`) ≈ 0,29 GB; `Memory Compression` ≈ 0,21
    GB; `explorer` ≈ 0,17 GB; Windows Terminal ≈ 0,14 GB; shell de Windows
    (menú Inicio, búsqueda, etc.) ≈ 0,4 GB; servicios de terceros (Asus,
    McAfee WebAdvisor, Office ClickToRun, Intel IGCC, WSL) ≈ 0,05 GB cada
    uno o menos;
  - los contadores de `Get-Counter` no estaban disponibles (error
    c0000bb8), así que no se midieron la caché en espera ni los pools;
  - estimación del orquestador: cerrando lo cerrable por el usuario
    (terminal, aplicaciones con `msedgewebview2`) se ganarían ≈ 0,3–0,5 GB,
    insuficiente para llegar a 3,6 GB.
- Puerta excepcional de RAM (autorización del director humano, 06/12/2026):
  - texto de la decisión: «Autorizo reducir excepcionalmente la puerta de
    entrada de RAM a 2,7 GB exclusivamente para el smoke exploratorio»;
  - justificación: en tres intentos y en la medición sin modelo, con Claude
    cerrado y tras reiniciar, la RAM disponible estuvo entre 2,76 y 2,89 GB,
    por debajo de 3,6 GB, y lo cerrable por el usuario no alcanzaba para
    llegar a la puerta;
  - condiciones: 3,6 GB sigue siendo la puerta predeterminada de la
    evaluación oficial; opción explícita; aborto en 1,0 GB; NFR-6 y NFR-9
    sin cambios; mismo modelo, digest, semilla de sonda y parámetros;
    `OLLAMA_NUM_PARALLEL=1`; fallback desactivado; sin tocar servicios de
    Windows, Defender, el archivo de paginación ni la configuración global
    de Ollama; si se alcanza el umbral, cancelar sin reintentos.
- Diferencia entre el smoke exploratorio y la evaluación oficial: el smoke
  solo comprueba la cadena completa con una sonda (`p01`) bajo RAM justa; no
  cuenta para NFR-6 ni NFR-9 ni cambia criterios ni parámetros. `run` sigue
  exigiendo 3,6 GB y rechaza la opción exploratoria.
- Cambios del arnés para la excepción (qa-engineer y orquestador, sin commit):
  - `run_eval.py`: `--exploratory-gate` con `EXPLORATORY_MIN_AVAIL_GB = 2.7`,
    solo en `check` y `smoke`; código de uso 2 en `cut`, `run` y `dry-run`,
    y también combinado con `--allow-num-parallel`, otro modelo, otra
    `--base-url` o `--probe-index` ≠ 1; `--min-avail-gb` < 3,6 rechazado;
    `--abort-gb` < 1,0 solo en `dry-run`; el monitor de RAM arranca antes del
    calentamiento y de `create_game`; `config.json`, `status.json` y
    `summary.md` registran `exploratory_gate`, `gate_used_gb`, `abort_gb` y
    `official_evaluation`;
  - `launch_eval.ps1`: `-ExploratoryGate`, solo con `-Mode smoke`, sin
    `-AllowNumParallel` y con `-ProbeIndex` 0 o 1;
  - `README.md`: sección «Puerta excepcional de RAM».
- Revisión independiente de esos cambios (reviewer): primera ronda
  «Aprobable con cambios» (la opción admitía combinaciones no autorizadas;
  se bloquearon); segunda ronda «Aprobable».
- Validación previa al smoke: `ruff` limpio; `test_run_eval.py` 99/99.
- Configuración exacta utilizada (base `8b2807d` con cambios sin commit;
  SHA-256 de los archivos en el momento de la ejecución):
  - `run_eval.py`:
    `0c61379263a851faeddc6f06d73d2521b36d579988bbf94c630fa10e06f48b33`;
  - `launch_eval.ps1`:
    `1a9cc75b0ec21d822f2cf18733e332feaa25146e8803e2a6750845c058188553`;
  - `README.md`:
    `c5be1add00daf1022c1fc0171d11aa3288c7b4ddf021c80d8e42a9a7fc515c47`;
  - `seeds.json` (sin cambios desde `8b2807d`):
    `d7e0764c96d13faae6244933307d589e718fb4d7f731c4c3dda1215d26e60e8e`;
  - `test_run_eval.py`:
    `b44cef4656fd0a858d00261458d0f3ce9c38aeb6a5a9ca744103bcb438621fcc`;
  - comando: `launch_eval.ps1 -Mode smoke -ExploratoryGate -StartOllama`
    (lanzado por WMI, Claude cerrado);
  - `qwen2.5:3b` (digest `357c53fb659c…`), Ollama 0.40.19,
    `OLLAMA_NUM_PARALLEL=1`, `num_ctx` 4096, `temperature` 0,7,
    `num_predict` 1500, `keep_alive` 2m, prompt `case_narrate.v1`, plazo de
    300 s y hasta 3 intentos, fallback desactivado.
- Smoke exploratorio (run `20261206-182919-smoke`, 18:30:58–18:35:22):
  - `check` correcto; RAM disponible 2,83 GB en `check` y 2,859 GB antes de
    cargar el modelo;
  - resultado: **`GenerationFailed`** en `p01` tras 2 intentos, 262,81 s de
    extremo a extremo (dentro de 300 s); sin timeouts; `origin` nulo y
    nada persistido;
  - intento 1: 134,8 s (carga 4,66 s; 1412 tokens de prompt y 1025
    generados); validación: N-1 en el slot `E5`;
  - intento 2: 127,9 s (1155 tokens generados); validación: N-1 en `L1`,
    `L2`, `L3`, `L4` y `P3`;
  - no hubo tercer intento: el tiempo restante era menor que
    `MIN_ATTEMPT_S` (60 s);
  - RAM mínima 1,206 GB (262 muestras), por encima de 1,0 GB: sin aborto;
  - `isolation.json` sin violaciones; `leaks.json` sin candidatos (no hay
    caso persistido);
  - `status.json` `COMPLETED`, descarga verificada (`/api/ps` vacío),
    `gateways_left` 0, `exploratory_gate` true, `official_evaluation` false;
  - limpieza verificada por el orquestador: sin procesos `ollama`, puerto
    11434 libre, sin gateways y launcher terminado.
- Limitaciones:
  - es un único caso con una sonda: no permite estimar tasas de validez ni la
    mediana de NFR-6;
  - con 2,7–2,9 GB disponibles la generación fue de ≈ 8 tokens/s, frente a
    ≈ 11,5 en el piloto; con dos intentos el caso casi agota el plazo;
  - los dos intentos fallaron por la regla N-1 (ver el diagnóstico);
  - Ollama no registra `done_reason`: el gateway solo conserva las
    duraciones y los contadores de tokens;
  - la parte PowerShell del launcher solo tiene pruebas estáticas.
- Diagnóstico de N-1 sin inferencias (director: «Apruebo el análisis del
  fallo N-1»; orquestador, con las respuestas guardadas en `record/`, el
  `canonical.json` del run y el `NarrativeValidator` real; script de análisis
  en el scratchpad, sin Ollama):
  - los dos rechazos se reproducen exactamente: intento 1 `N-1 E5`;
    intento 2 `N-1` en `L1`–`L4` y `P3`;
  - motivo único: **longitud mayor que el límite**. Ningún slot ausente,
    duplicado, desconocido ni vacío; ninguna otra regla (N-2 a N-11) violada;
  - longitudes (real / límite): intento 1 `E5` 255/250; intento 2 `L1`
    298/250, `L2` 272/250, `L3` 293/250, `L4` 265/250 y `P3` 308/300;
  - JSON válido y conforme al esquema `NarrativeDraft` en los dos intentos;
    el parser interpretó bien todos los slots;
  - sin truncamiento: 1025 y 1155 tokens generados frente a `num_predict`
    1500, y las dos respuestas cierran el objeto JSON; entrada de 1412
    tokens;
  - el modelo amplía mucho el texto base (69–122 caracteres de base frente a
    158–308 de salida), en línea con la instrucción «Mejora el texto base»;
  - el límite solo aparece como número en el bloque `limits` de los datos,
    y el esquema enviado en `format` no tiene `maxLength`, así que la
    decodificación estructurada no limita la longitud;
  - el feedback del intento 2 fue solo `"E5: N-1"`. El modelo no recibió el
    significado del código, la longitud real ni el máximo. En el intento 2,
    `E5` sí quedó en 186 caracteres, pero cuatro lugares y un sospechoso
    pasaron a superar el límite;
  - RAM: no hay evidencia de que influya en el contenido (afecta a la
    velocidad, no a la salida para una semilla dada); no se le atribuye;
  - causa: combinación de prompt (invita a ampliar y el límite solo figura
    como dato), feedback de reintento poco informativo y poca precisión de
    un modelo de 3B para contar caracteres. El parser, el validador y el
    límite de tokens funcionan según la spec.
- Opciones propuestas (ninguna aplicada; requieren aprobación):
  - A. Feedback explícito en el dominio: `"E5: N-1 (255 caracteres; máximo
    250)"`, sin datos privados. Cambio pequeño y determinista, sin coste de
    latencia en el primer intento; solo ayuda en los reintentos (≈ 130 s
    cada uno);
  - B. Prompt `case_narrate.v2`: pedir textos breves, por ejemplo una o dos
    oraciones, con un objetivo por debajo del límite (≈ 80 %) y el límite
    escrito en la instrucción. Mejora el primer intento y reduce tokens y
    latencia. Riesgo: textos más pobres; obliga a versionar el prompt;
  - C. `maxLength` por tipo de slot en el esquema `format`. Garantiza la
    longitud en la decodificación, pero puede cortar frases y exige separar
    `SlotText` por tipo; el soporte en Ollama 0.40.19 no está verificado;
  - descartadas: recortar el texto tras la generación o subir los límites,
    porque debilitarían N-1.
  - recomendación del orquestador: B + A, verificadas primero con pruebas
    sin Ollama y después con un smoke autorizado.
- Codificación de `summary.md` (director: corregir mediante TDD):
  - el archivo era correcto: UTF-8 sin BOM, «ó» = `C3 B3`, sin secuencias
    `C3 83`. Lo que se vio como «evaluaciÃ³n» venía de leerlo con
    `Get-Content` de Windows PowerShell 5.1 sin `-Encoding UTF8`, que lo
    interpreta como ANSI;
  - no se cambió el código de producción. Se añadió una comprobación de
    regresión por bytes a la prueba del smoke exploratorio (UTF-8 sin BOM,
    sin doble codificación y lectura idéntica). Pasó al primer intento: es
    una prueba de caracterización, no un ciclo Red→Green, porque no había
    defecto que reproducir;
  - `README.md` indica cómo leer los artefactos en PowerShell 5.1;
  - validación: `test_run_eval.py` 99/99, `ruff check` limpio y
    `git diff --check` sin errores. `ruff format --check` ya señalaba
    diferencias en `8b2807d`: no forma parte de la puerta y no se
    reformateó.
- Corrección de N-1 (posterior al commit `49a6335`, sin commit). Decisión
  del director humano: «Apruebo la combinación B + A para resolver el fallo
  N-1», mediante TDD con qa-engineer, developer y reviewer:
  - B, prompt `case_narrate.v2` (`gateway/prompts/case_narrate.v2.md`;
    `PROMPT_VERSION`; `v1` se conserva sin cambios, con su SHA-256 fijado
    en una prueba). Reformulación breve, natural y fiel (preferentemente una
    o dos oraciones), sin adornos ni redundancia. Por tipo, objetivo
    orientativo del 80 % (`limit*8//10`: 320/200/200/240/200) y máximo
    obligatorio (400/250/250/300/250). El objetivo puede superarse para
    conservar hechos u horas, pero nunca el máximo. El 80 % no es una regla
    de validación. Se conservan todas las reglas de `v1`. La lista
    `feedback` se declara generada por el sistema. El gateway sustituye
    primero límites y objetivos y al final los datos. SHA-256 de la
    plantilla:
    `b18da6f9e07d3d553c41bcec6c94083c03f4052da8a002c46ca15b265541ffcf`;
  - A, feedback explícito en el dominio:
    - `NarrativeViolation` añade `detail`, `length` y `limit`, solo para
      N-1;
    - frases fijas por variante (`too_long` con la longitud, el máximo y el
      objetivo; `empty`, `missing`, `duplicate` y `unknown`), deterministas,
      en orden y sin duplicados, con el recordatorio final para los demás
      slots y como máximo 12 entradas;
    - N-2..N-11 siguen como «slot: código»;
    - una salida no JSON o fuera del esquema recibe una frase fija;
    - nunca se envían la respuesta anterior ni datos canónicos;
  - hallazgo de la primera revisión (importante), corregido con TDD: un slot
    desconocido escrito por el modelo se repetía en el feedback y en los
    logs. Ahora solo se repite si cumple `^[LPE][1-9][0-9]?$` (o es
    victim/item); si no, se usa un texto fijo;
  - spec: `plan.md` actualizado por el architect (§6, §10.2 con D10, §11,
    D18 y §17);
  - sin cambios en: los límites de N-1, el esquema (sin `maxLength`), el
    parser, el validador (mismos códigos, orden y `ok`), el modelo, la
    temperatura, `num_predict`, las semillas, los plazos ni los criterios.
    Tampoco se recortan respuestas.
- Validación automatizada (sin Ollama):
  - rojo confirmado antes de cada fase verde;
  - suite completa `backend/tests` 1236/1236, que incluye el gateway MCP, el
    arnés, las 1.000 semillas y las 1.000 plantillas;
  - `ruff check` limpio (configuración de `backend`); `pip check` y
    `git diff --check` sin problemas; `verify-seeds` OK; `seeds.json` y `v1`
    sin cambios;
  - intermitencia preexistente: en una ejecución completa falló una vez
    `test_mcp_session_lifecycle.py:156` (`all_terminated` estricto con 3
    PID). Aislada, falló 1 de 5 veces. Es la misma clase de fallo de
    terminación de procesos ya documentada; este cambio no toca ese código y
    no se corrigió;
  - comprobación offline con las respuestas reales del smoke (script del
    orquestador, no versionado): las dos se siguen rechazando por N-1
    `too_long` con los mismos slots y longitudes. El feedback que se habría
    enviado ahora es, por ejemplo, «E5: longitud excesiva (255 caracteres;
    máximo 250)…». El prompt renderizado de `p01` pasa de 4535 a 5222
    caracteres.
- Revisión independiente: primera ronda «Aprobable con cambios» (eco del
  slot desconocido, `plan.md` desactualizado, ambigüedad del feedback en el
  bloque de datos y hash de `v1` sin fijar); segunda ronda «Aprobable», con
  los cuatro hallazgos resueltos. Sus menores sobre `compare_smoke.py` (eco
  del identificador de slot y robustez ante JSON no objeto o archivos
  ausentes) los corrigió el orquestador. Sigue pendiente que el director
  confirme la ampliación de D10 (logs con frases de feedback) y la
  actualización de `tasks.md` T13, que aún cita `v1`.
- Preparación del segundo smoke exploratorio (no ejecutado):
  - mismo comando `launch_eval.ps1 -Mode smoke -ExploratoryGate
    -StartOllama`, misma sonda `p01` y mismas semillas, modelo, digest,
    parámetros, puerta de 2,7 GB y aborto en 1,0 GB. Las únicas diferencias
    son el prompt `v2` y el feedback;
  - el run se guarda en un directorio nuevo; el anterior
    (`20261206-182919-smoke`) no se toca;
  - `evals/s1/compare_smoke.py` (nuevo, sin commit) compara dos runs offline:
    tokens de entrada y salida, duraciones, RAM mínima, validez, intentos,
    longitudes por slot, otros códigos del validador, candidatos de
    filtración, aislamiento y dos heurísticas de fidelidad (marcadores
    especulativos y números ausentes de la petición). No imprime textos,
    semillas ni hechos.
- Conclusiones que requieren inferencia real (no verificadas): si `v2`
  reduce la longitud y logra un caso válido; el efecto en la latencia (menos
  tokens de salida frente a unos 170 tokens más de prompt); la fidelidad
  narrativa. En el smoke `v1`, las respuestas añadían especulaciones (8 y
  12 marcadores) y un dato inventado (una edad) que ninguna regla del
  validador detecta: requiere revisión humana (rúbrica C1).
- Decisiones del director (06/12/2026, posteriores a la segunda revisión):
  - ampliación de D10: los logs normales pueden registrar el feedback
    determinista de validación, pero solo con identificadores de slot
    validados, valores numéricos y mensajes predefinidos. No se registran
    contenido del modelo, datos del caso, identificadores arbitrarios ni
    respuestas anteriores. Se actualizaron `plan.md` §10.2 y la fila D10;
  - `tasks.md` T13: refleja `case_narrate.v2` y conserva la trazabilidad de
    `v1`; no se tocaron otras tareas;
  - se autoriza un único segundo smoke exploratorio, en el que v2 y el
    feedback son las únicas diferencias experimentales.
- Segundo smoke exploratorio (run `20261206-200141-smoke`, 20:01–20:06;
  launcher por WMI, Claude cerrado):
  - configuración verificada en `config.json`: `qwen2.5:3b` con el mismo
    digest `357c53fb659c…`, los mismos parámetros (`num_ctx` 4096,
    `temperature` 0,7, `num_predict` 1500, `keep_alive` 2m), la misma sonda
    `p01` y el mismo caso canónico (comprobado: idéntico al del primer
    smoke), puerta de 2,7 GB, aborto en 1,0 GB y fallback desactivado. El
    prompt es `case_narrate.v2` (`b18da6f9…`). Hashes de los archivos en
    `evals/s1/results/smoke2_config_hashes.txt`;
  - evidencias del primer smoke intactas: los 19 archivos tienen el mismo
    SHA-256 antes y después (`smoke1_fingerprint_20261206.txt`);
  - RAM disponible: 3,31 GB en `check` y 3,339 GB antes de cargar, frente a
    2,83 y 2,859 en el primer smoke. Las condiciones de memoria no fueron
    idénticas.
- Resultados verificados (`compare_smoke.py`; tabla completa en
  `evals/s1/results/comparison_smoke1_vs_smoke2.md`, no versionada):

  | Métrica | Smoke 1 (v1) | Smoke 2 (v2) |
  |---|---|---|
  | Caso válido | no (`GenerationFailed`) | **sí**, en el intento 2 |
  | Intento 1 | N-1 en E5 (255/250) | N-7 en P1 (información privada) |
  | Intento 2 | N-1 en L1–L4 y P3 | válido |
  | Duración total | 262,81 s | 187,59 s |
  | Latencia por intento | 134,8 s / 127,9 s | 116,6 s / 70,9 s |
  | Tokens de entrada | 1412 / 1422 | 1627 / 1656 |
  | Tokens de salida | 1025 / 1155 | 694 / 645 |
  | Longitudes (rango) | 145–255 / 158–350 | 68–166 / 59–117 |
  | RAM mínima | 1,206 GB | 1,467 GB |
  | Origen y persistencia | ninguno | `llm`, persistido, AC-3 correcto |
  | Aislamiento | correcto | correcto |
  | Candidatos de filtración | 0 (sin caso persistido) | 10 |
  | Descarga y limpieza | verificadas | verificadas |

  - en el smoke 2 no hubo errores N-1: todos los textos quedaron por debajo
    del objetivo del 80 %. El feedback del intento 2 fue «P1: N-7» más el
    recordatorio (N-7 conserva el formato «slot: código»);
  - limpieza verificada por el orquestador: sin procesos `ollama`, puerto
    11434 libre, sin gateways y launcher terminado.
- Revisión manual de fidelidad y de los candidatos de filtración (orquestador;
  son interpretaciones pendientes de confirmación del director):
  - caso aceptado (intento 2): sin hechos inventados, edades, especulaciones
    ni cambios de nombres, horas o lugares. Lugares y sospechosos son casi
    literales. **Omisiones relevantes en E3, E4 y E5**: se pierde la
    fuente de la evidencia («el registro de la cámara acorazada confirma»,
    «el registro de accesos anota», «la cámara del almacén muestra») y en E5
    también «durante todo el intervalo». La evidencia pasa de ser un
    registro a un hecho afirmado, y E5 pierde la continuidad que sostiene la
    coartada. E1 cambia «un documento» por «documentos». El validador no
    detecta estas omisiones;
  - intento 1 (rechazado): además de la N-7 detectada en P1, atribuye a los
    sospechosos rasgos tomados de las evidencias de otros (P1 y P2) y
    sustituye E2 por «Ninguna evidencia específica encontrada…», con lo que
    se elimina la evidencia. Ninguna regla detectó la omisión de E2 ni la
    atribución errónea en P2;
  - los 10 candidatos de `leaks.json` son n-gramas (nombre del objeto,
    nombres de lugares y «cámara acorazada entre las», «de lotes entre
    las») que coinciden con textos privados, pero su contenido ya es
    público en la petición (nombre del objeto, nombres de lugares, E3 y E5).
    Valoración del orquestador: probables falsos positivos. `confirmed`
    sigue en `null` hasta la revisión del director.
- Limitaciones e interpretación:
  - es un único caso con una sola sonda; no sirve para NFR-6 ni NFR-9;
  - la mayor RAM disponible (3,34 frente a 2,86 GB) es un factor de
    confusión para la latencia. Los tokens de salida bajaron entre un 32 %
    y un 44 %, y los de entrada subieron un 15 % (prompt más largo y
    feedback); `eval_duration` no se registra, así que no se separa la
    velocidad de generación;
  - v2 resolvió N-1 en esta sonda, pero el primer intento falló por N-7 y
    v2 tiende a omitir la fuente de las evidencias. La fidelidad no se
    puede medir con el validador actual: requiere la rúbrica C1 y la
    decisión del director.
- Decisión del director tras el segundo smoke: conservar `case_narrate.v2` y
  el feedback B + A. La concisión y la validación estructural mejoran, pero
  la fidelidad semántica no se considera demostrada.
- Pruebas intermitentes (autorización del director para diagnosticar y
  corregir):
  - fallaban de forma intermitente `all_terminated(...)` en
    `test_mcp_session_lifecycle.py:127` (d7) y `:156` (d16): 5 de 15
    ejecuciones de ambas;
  - con un plugin local de diagnóstico (scratchpad, sin cambios en el
    repositorio), el residual identificado fue `conhost.exe`, ya terminado
    0,5 s después. En los fallos de d7, el residual había desaparecido a los
    pocos milisegundos y no se capturó su nombre. Es la misma clase de
    intermitencia ya documentada;
  - corrección del qa-engineer, solo en pruebas: d7, d16 y
    `test_mcp_provider.py` :228 y :276 usan `capture_tree` +
    `assert_tree_gone`, que es estricto para python y procesos desconocidos y
    espera hasta 2 s solo a `conhost.exe` (`CONSOLE_WAIT_S` sin cambios).
    Una prueba estática con AST prohíbe `all_terminated` fuera de
    `test_mcp_unconfirmed_shutdown.py`, cuyos PID son solo de python;
  - el developer no intervino porque no hubo cambio de producción, ni del
    gestor de sesión ni de los timeouts;
  - validación: rojo de la prueba estática contra copias de HEAD (6
    infractores); verde con el árbol actual; 41 pruebas MCP en verde; 15
    repeticiones de d7 y d16 sin fallos (antes, 5 de 15); suite completa
    1237/1237 en dos rondas consecutivas; reviewer «Aprobable», con un
    hallazgo menor: la prueba estática no detecta comprobaciones de PID
    escritas a mano, y hoy no existe ninguna.
- Candidatos de filtración del segundo smoke (clasificación del orquestador
  leyendo `leaks.json`, la petición pública y los datos de cada slot;
  `confirmed` sigue en `null` hasta la revisión del director):
  - fuente de todos los candidatos: n-gramas compartidos con contextos
    privados de los sospechosos (coartada declarada y hechos autorizados).
    El detalle por sospechoso queda en `leaks.json`, que no se versiona;
  - C01–C03 (item; «jarrón de porcelana», «la dinastía Ming»): es el nombre
    público del objeto (título, `item.name` y texto base de la víctima).
    Información pública global y autorizada para ese slot. Propuesta: falso
    positivo;
  - C04–C07 (L1 y L4; el nombre de cada lugar): es el `name` del propio
    slot, también presente en `location` de las evidencias. Información
    pública global y autorizada para ese slot. Propuesta: falso positivo;
  - C08–C10 (E3 y E5; lugar seguido de «entre las»): el n-grama no aparece
    literal en los datos públicos, pero su contenido (lugar y horas) es el de
    la propia evidencia (`location` y `times` del slot). Es información
    autorizada para ese slot, no pública fuera de él antes de inspeccionar.
    Propuesta: sin filtración de datos, aunque relevante para la fidelidad,
    porque el texto reformulado pierde la fuente de la evidencia y se parece
    a una declaración. Con D19 este caso deja de producirse.
  - revisión del director (07/12/2026): confirmar como falsos positivos si
    coinciden con los datos autorizados por slot. El orquestador lo
    verificó contra la petición registrada: nombre del objeto, nombres de
    L1/L4 y lugar y horas de E3/E5 de su propio slot. Resultado: 10/10
    falsos positivos; en `leaks.json`, `confirmed=false`,
    `review_complete=true` y `confirmed_leak_count=0`. Por ser este el paso
    humano previsto, el SHA-256 de `leaks.json` ya no coincide con
    `SHA256SUMS.txt`; se guardó una copia previa en el scratchpad. Las
    omisiones de E3–E5 se conservan como defectos de fidelidad de v2.
- D19, protección determinista de evidencias (aprobada por el director el
  06/12/2026; SDD + TDD):
  - decisión: E1–E5 conservan exactamente el `base_text` canónico; el LLM no
    recibe ni genera evidencias (`NarrativeRequest` y `NarrativeDraft` sin
    `evidence`); `merge_narrative` las incorpora desde el motor; la IA sigue
    redactando víctima, objeto, lugares y sospechosos; prompt
    `case_narrate.v3` (= v2 sin evidencias; v1 y v2 intactos, SHA-256
    fijados); origen `llm` conservado; interfaz pública, DTO, SQLite,
    frontend, motor, catálogo, semillas, modelo, parámetros y umbrales sin
    cambios;
  - documentación: el product-owner actualizó spec.md (glosario, BR-14,
    AC-3, AC-38, AC-39, P-24) y el orquestador mantuvo BR-14 j en todos los
    slots generados; el architect actualizó plan.md (§6.1, §7.3, §13.1, D19,
    §17.1) y tasks.md (Notas D19). El architect planificó N-8 como una
    comparación nueva entre descripciones; el director decidió dejar N-8
    sin objeto, como en la propuesta aprobada (no se emite; V-c cubre los
    duplicados de los textos base);
  - validador: N-1 sin slots E (un `E<n>` es desconocido); sin ramas E en
    N-3/N-4/N-5; N-6 y N-7 (según el contexto autorizado de cada slot) en
    todos los slots generados; N-11 sin excepción; feedback con slot seguro
    `[LP]`. Eliminar las evidencias del prompt no garantiza por sí solo la
    fidelidad semántica de los demás textos (NFR-7); v3 no es comparable con
    v1/v2 en tasa global de aceptación;
  - TDD: qa-engineer (rojo: 178 pruebas fallando por el comportamiento
    ausente, sin errores de colección) → developer (verde) → el
    qa-engineer corrigió 4 defectos de prueba detectados tras el verde
    (clave `text`, `test_repository` sin adaptar, E501 y
    `test_mcp_provider.py` fijado a v3);
  - reviewer: «Aprobable con cambios» (2 importantes en el arnés: integridad
    por pares lugar-texto y verificaciones en `criteria.json`/`summary.md`;
    5 menores). Corregidos con TDD (rojo de 9 pruebas nuevas) y
    re-revisión «Aprobable». El reviewer señaló que un caso fallido hacía
    fallar la verificación de integridad. Decisión del director
    (07/12/2026): «Solo completados». La integridad se calcula sobre los
    casos completados, con el recuento «n/m»; «request sin evidencias»
    sigue sobre todos los casos. Implementado con TDD (4 pruebas en rojo);
  - verificación: pytest completo 1375/1375 en dos rondas (209,9 s y
    223,5 s), con las suites MCP de procesos; 1.000 semillas con plantillas
    sin E que pasan el validador y una fusión con integridad exacta;
    request sin evidencias en 50 semillas; Vitest 56/56; Playwright 11/11
    (Fake); Ruff, `pip check` y `git diff --check` limpios; SHA-256 de v1 y
    v2 sin cambios; `facts_engine`, catálogos, infra, API y frontend sin
    diff. No se cargó Ollama ni se ejecutó un tercer smoke (T16-D19 queda
    pendiente de autorización).
- Tercer smoke exploratorio con `case_narrate.v3` (autorizado por el
  director el 07/12/2026; run `20261207-001817-smoke`, commit `8a9f4c0`,
  dirty false). Mismas condiciones que los anteriores: sonda p01,
  `qwen2.5:3b` (digest `357c53fb659c…`), mismas semillas y parámetros,
  puerta de RAM de 2,7 GB, aborto a 1 GB y Ollama 0.40.19 propio con
  `OLLAMA_NUM_PARALLEL=1`. Launcher por WMI tras cerrar Claude Desktop y
  Brave:
  - validez: caso válido en el primer intento, sin feedback ni códigos de
    validación, con origen `llm` y persistido (AC-3 PASS);
  - latencia: e2e 71,75 s (smoke 2: 187,59 s en 2 intentos; smoke 1:
    262,81 s, fallido). `total_duration` 70,5 s, de los que 4,5 s fueron
    de carga en frío;
  - tokens del intento válido: `prompt_eval_count` 1133 y `eval_count`
    422, frente a 1656 y 645 del intento válido del smoke 2 (este incluía
    feedback). Son unos 32 % y 35 % menos;
  - RAM mínima disponible: 1,298 GB (smoke 1: 1,206; smoke 2: 1,467); sin
    aborto;
  - integridad de evidencias: PASS (1/1 casos completados; lugar y texto
    idénticos al canónico y en orden). `request_evidence_free` PASS: la
    petición registrada no tiene clave `evidence` ni textos de evidencias;
  - aislamiento PASS (11 archivos, semillas aisladas); descarga verificada
    (`/api/ps` vacío); 0 gateways residuales; Ollama propio detenido; sin
    procesos python ni ollama al terminar;
  - fidelidad (revisión manual del orquestador, 9 slots frente a los textos
    base de la petición):
    - víctima: fiel; añade el nombre del establecimiento (dato público de
      `setting`) y la hora del hallazgo (permitida en ese slot);
    - L1–L4: fieles, reformulación mínima;
    - P1–P3: idénticos al texto base;
    - objeto: **defecto de fidelidad**. El texto base dice que la pieza se
      conservaba en el establecimiento; el generado la sitúa en un lugar
      concreto del caso que, además, figura en la coartada de un
      sospechoso. El validador no lo detecta: N-5 admite lugares del caso
      y no hay comprobación semántica (NFR-7);
  - candidatos de filtración: 14, con `confirmed=null` en espera del
    director:
    - 12 son datos públicos o autorizados para su slot: nombre del
      establecimiento en víctima (3), nombre del objeto en objeto (3) y
      nombre propio del lugar en L1, L2 y L4 (6). Propuesta: falso
      positivo;
    - 2 (objeto, nombre de un lugar del caso): el nombre del lugar es
      público, pero no forma parte de los datos autorizados para el slot
      del objeto y procede del defecto de fidelidad anterior. Propuesta:
      no es filtración de datos privados, pero sí un hecho inventado que
      puede orientar al jugador. Se presenta al director;
  - criterios NFR-6: no aplicables en un smoke (1/10 casos; la coherencia
    0/0 y la rúbrica FAIL son propias del modo smoke). Sin `cut`, `run` ni
    T17, y sin repetir el smoke.
  - revisión del director (07/12/2026): los 12 candidatos autorizados son
    falsos positivos y los 2 del objeto, un defecto de fidelidad, siempre
    que no revelen información privada adicional. El orquestador lo
    comprobó contra el caso canónico: el lugar no es el del robo ni está
    asociado al culpable. Solo coincide con la coartada de un inocente y
    con el lugar de una evidencia. En `leaks.json`: `confirmed=false`,
    `review_complete=true` y `confirmed_leak_count=0`. Su SHA-256 deja de
    coincidir con `SHA256SUMS.txt`; queda una copia previa en el
    scratchpad.
- Defecto del objeto y N-5 contextual (autorizado por el director el
  07/12/2026: «restricción contextual mínima de N-5»). Es viable sin cambiar
  la arquitectura, el contrato, el feedback ni los criterios oficiales, y
  aplica BR-14 g («según el contexto autorizado de cada slot»):
  - regla: los lugares del catálogo ajenos al caso siguen fallando en
    cualquier slot. Los lugares del caso solo se permiten en su propio
    `L<n>`; víctima, objeto y sospechosos no admiten ninguno; `setting` no
    es un lugar. Plan §7.2, §7.3 y la nota de límites actualizados;
  - TDD: el qa-engineer escribió las pruebas (rojo: 8 de 370 fallando por
    la regla nueva), incluido un caso equivalente al del smoke con datos
    de fixtures. El developer añadió `places` a `_Spec` y el control en
    `_has_bad_place` (un archivo de producción);
  - verificación: pytest completo 1402/1402 en dos rondas (179,8 s y
    220,1 s), con las plantillas de 1.000 semillas y la integridad de D19;
    Ruff, `pip check` y `git diff --check` limpios. En el catálogo no hay
    nombres de lugar contenidos en otros;
  - reviewer (revisión focalizada): «Aprobable». Dos observaciones menores:
    los lugares de una sola palabra común pueden aumentar los reintentos (se
    medirá en T16, sin debilitar la regla) y el límite léxico de N-5 ya
    figura en el plan. No se modificó el prompt;
  - el director aprobó la corrección y los resultados (1402 pruebas) y
    autorizó su commit con LOG-017 (07/12/2026); no se ejecutaron
    inferencias.
- Preparación de `cut` y de la prueba con navegador (sin ejecutar
  inferencias):
  - `cut`: `launch_eval.ps1 -Mode cut -StartOllama` (sonda por defecto p02)
    aplica la puerta normal de 3,6 GB, porque la de 2,7 GB solo vale para
    `smoke`. Con Claude y Brave cerrados se midieron 3,26–3,31 GB
    disponibles antes de cargar, así que `cut` previsiblemente terminará
    sin cargar el modelo. Usar 2,7 GB en `cut` exigiría cambiar el arnés y
    el launcher, y requiere la decisión del director;
  - prueba con navegador: script fuera del repositorio
    (`browser_test.ps1` en el scratchpad). Hace comprobaciones sin cargar
    nada, espera el cierre de Claude, aplica la puerta de 2,7 GB con el
    navegador ya abierto, arranca un Ollama propio
    (`OLLAMA_NUM_PARALLEL=1`) y el backend (`AI_PROVIDER=mcp`, sin
    fallback, SQLite separada en `evals/s1/results/browser-<stamp>/`) que
    sirve `frontend/dist` en `127.0.0.1:8000`. Mide la RAM cada segundo,
    aborta por debajo de 1,0 GB y al terminar descarga el modelo, detiene
    los procesos propios y cuenta los gateways residuales. Con Claude y
    Brave abiertos había 0,71 GB disponibles; Brave usaba unos 1,3 GB.
- Puerta de 2,7 GB para el `cut` exploratorio (autorizada por el director
  el 07/12/2026, solo para `cut`, con aborto en 1 GB y concurrencia 1):
  - TDD: el qa-engineer escribió las pruebas (rojo: 9 de 136 fallando).
    El orquestador renombró el prefijo `t17` a `cutx` para no confundirlo
    con la tarea T17. El developer adaptó `resolve_gate` (smoke con la
    sonda 1, cut con la sonda 2; run y dry-run siguen rechazando la puerta),
    el aviso «cut exploratorio» de los resúmenes, el launcher (guard por
    modo y `-ProbeIndex` por modo, solo ASCII) y el README del arnés;
  - verificación: pytest completo 1418/1418 en dos rondas (192,6 s y
    220,3 s); Ruff, `pip check` y `git diff --check` limpios; el launcher se
    analiza sin errores con el parser de PowerShell 5.1;
  - reviewer (revisión focalizada): «Aprobable». Las pruebas de limpieza
    tras el timeout y la cancelación usan pasos simulados, así que la
    limpieza real se comprobó en el `cut` real. Observación previa: si
    `OLLAMA_NUM_PARALLEL` no se puede leer, solo se avisa; con
    `-StartOllama` lo fija el propio launcher, y se observó 1;
  - commit autorizado por el director junto con LOG-017 (07/12/2026).
- `cut` exploratorio (run `20261207-005139-cut`, HEAD `fd79bd5` con el
  arnés y el launcher modificados sin commit). Launcher por WMI tras cerrar
  Claude y Brave; RAM antes de cargar: 2,98 GB (puerta 2,7);
  `OLLAMA_NUM_PARALLEL=1` observado:
  - (a) timeout del cliente (p02, 30 s): `AiTimeout` a los 30,31 s;
    gateway reciclado (`dead`, 0,31 s); CPU de Ollama media 0,1 % y máxima
    1,3 % durante 30 s. No hay indicio de que la inferencia continúe; el
    modelo sigue cargado (keep_alive);
  - (c) recuperación (p03): caso válido en el primer intento, 53,61 s,
    con origen `llm`, sin carga adicional (0,02 s);
  - (b) cancelación externa (p04, a los 20 s): cancelada en 20,22 s;
    gateway reciclado (0,21 s); CPU media 0,1 % y máxima 2,6 %;
  - (d) dos `create_game` simultáneos (p01): uno creó la partida y el otro
    recibió `GenerationInProgress`. Solo una generación llegó a Ollama;
    3 llamadas al proveedor por los reintentos, 146,12 s;
  - N-5 contextual en el caso real (p01, paso d). Intento 1: el objeto se
    situó de nuevo en un lugar del caso (mismo defecto que el smoke 3).
    Intento 2: el objeto quedó corregido, pero el modelo asignó a cada
    sospechoso un lugar del caso. Una de esas asignaciones relacionaba al
    culpable con el lugar del robo, una pista potencialmente reveladora.
    N-5 rechazó ambos intentos, y el intento 3 fue fiel en los 9 slots y
    válido. Los rechazos fueron correctos. El feedback solo indica el
    código («slot: N-5», D18), sin explicar la regla al modelo;
  - integridad de evidencias PASS (2/2 casos completados) y request sin
    evidencias PASS; aislamiento PASS (18 archivos);
  - limpieza: modelo descargado y verificado (`/api/ps` vacío), 0
    gateways residuales, Ollama propio detenido y ningún proceso python ni
    ollama al terminar; RAM mínima 1,385 GB, sin aborto;
  - candidatos de filtración: 14 (7 en p01 y 7 en p03), todos del patrón
    ya aprobado: nombre del objeto en el slot del objeto y nombre propio
    del lugar en L1, L2 y L4. El director aprobó los resultados de `cut` y
    la clasificación como falsos positivos (07/12/2026). El orquestador
    comprobó de nuevo cada candidato contra la petición registrada (14/14
    autorizados para su slot) y en `leaks.json` dejó `confirmed=false`
    (p01 y p03), `review_complete=true` y `confirmed_leak_count=0`. El
    SHA-256 de `leaks.json` cambia por esta revisión; queda una copia
    previa en el scratchpad;
  - no se ejecutaron la prueba con navegador, `run` ni T17.
- Feedback explícito de N-5 (autorizado por el director el 07/12/2026 con
  TDD, sin cambiar el validador y sin revelar datos privados):
  - dos frases fijas, que conservan el código: una para víctima, objeto y
    `P<n>` (no nombrar lugares) y otra para `L<n>` (solo el lugar que se
    describe). Solo se interpola el slot validado; los slots no seguros
    mantienen el texto fijo. Plan §6.1 actualizado;
  - TDD: el qa-engineer escribió las pruebas (rojo: 22 de 436 fallando),
    con un borrador real que nombra lugares del fixture y un reintento de
    extremo a extremo; el developer modificó solo `generation_policy.py`;
  - verificación: pytest completo 1445/1445 en dos rondas (186,5 s y
    212,5 s); Ruff, `pip check` y `git diff --check` limpios;
  - reviewer (revisión focalizada): «Aprobable». Observación menor: la
    frase podría hacer que el modelo quite el nombre del establecimiento
    del texto de la víctima. Se observará en la próxima corrida;
  - commit autorizado por el director si las pruebas y el reviewer
    aprobaban. Commit `40d8930`.
- Prueba con navegador (autorizada por el director el 07/12/2026: una
  pestaña, Claude cerrado, puerta de 2,7 GB y aborto de 1 GB). Dos intentos,
  ninguno llegó a cargar el modelo:
  - intento 1 (`browser-20261207-132153/`): el script terminó por un error
    de escritura en su propio log (archivo bloqueado). Además, el director
    indicó que no vio los pasos ni el momento de cerrar Claude. Corrección:
    escritura del log y de `ram.csv` con reintentos, pasos visibles en la
    consola y espera de hasta 10 minutos al cierre de Claude;
  - intento 2 (`browser-20261207-132435/`): Claude se cerró a las 13:25:21;
    tras 30 s, con Brave abierto (9 procesos, 624 MB), la RAM disponible fue
    2,614 GB < 2,7 GB. Estado NO EJECUTADO; no se inició Ollama ni el
    backend, y no quedaron procesos ni puertos ocupados. La ventana se cerró
    al instante; se añadió una pausa final con el estado;
  - la puerta no se modificó. El director eligió Microsoft Edge con una
    sola pestaña y Brave cerrado, y autorizó un único reintento con la
    misma puerta y el mismo aborto;
  - intento 3 (`browser-20261207-133234/`): el script esperó también al
    cierre de Brave. Claude y Brave cerrados a las 13:33:20; tras 30 s, con
    Edge abierto (9 procesos, 804 MB), la RAM disponible fue 2,245 GB
    < 2,7 GB. Estado NO EJECUTADO; no se inició Ollama ni el backend, y no
    quedaron procesos ni puertos ocupados. No se repitió;
  - limitación registrada: en el equipo de referencia (7,69 GB), un
    navegador moderno con una sola pestaña ocupa entre 0,6 y 0,8 GB y deja
    la RAM disponible por debajo de la puerta de 2,7 GB. Con la puerta y el
    aborto vigentes, la prueba de extremo a extremo con navegador no puede
    ejecutarse. No se verificaron la generación desde la interfaz, la
    latencia, la RAM con el modelo cargado ni la persistencia en esta
    prueba; la limpieza se verificó en los tres intentos.
- Cierre del Slice 1 (autorizado por el director el 07/12/2026):
  - el director aceptó la limitación de hardware sin reducir los umbrales:
    puerta oficial de 3,6 GB para `run`, puerta exploratoria de 2,7 GB y
    aborto de 1 GB. La evaluación oficial (T16/T16-D19, NFR-6) y la prueba
    con navegador se documentan como no ejecutadas por insuficiencia de RAM;
    NFR-6 queda sin aprobar y `qwen2.5:3b` sin confirmar. Commit `a5304e9`
    (LOG-017);
  - T17: el architect (Opus) creó `docs/specs/architecture.md`,
    `data-model.md` y `api.md` contrastándolos con el código, y señaló 6
    discrepancias entre plan y código, que el orquestador registró en plan
    §18.1. Ninguna cambia requisitos. El orquestador actualizó el arranque
    local del README (variables reales, `OLLAMA_NUM_PARALLEL=1`, puertas de
    RAM), plan §10.2, §13.2 y §18.1, y el estado de `tasks.md`;
  - regresión final sobre el código de `40d8930`: pytest 1445/1445 (221,7 s,
    sin omisiones); Ruff, `pip check` y `git diff --check` limpios; Vitest
    56/56, `tsc --noEmit` y `vite build` correctos; Playwright 11/11
    (proveedor Fake);
  - reviewer: «Aprobable con cambios», con un hallazgo importante (el smoke 3
    figuraba como válido sin mencionar el defecto de fidelidad del objeto) y
    tres menores (`/assets/*`, `AiUnavailable` sin reintento,
    `INVALID_REQUEST` del gateway). Tras corregirlos, «Aprobable»: los seis
    criterios de T17 se cumplen;
  - Gate B autorizado por el director si las verificaciones pasaban: commit,
    push y PR hacia `main` con `Closes #24`. Sin merge y sin empezar el
    Slice 2. Commit `4d4ac03`, PR #25.
- Incidencias de SonarCloud del PR #25 (autorizado por el director el
  07/12/2026, con TDD y revisión focalizada):
  - Quality Gate rechazado: Security C y Reliability C. El orquestador leyó
    las 117 incidencias abiertas en SonarCloud con la sesión del director:
    - 7 de Path Traversal (S8707) en las rutas CLI de `run_eval.py`;
    - 1 bug, E/S síncrona en una función async (S7493);
    - 8 de complejidad cognitiva (S3776) y 5 de literales duplicados
      (S1192);
    - 83 aserciones compuestas (S9073), 1 prueba con dos llamadas en
      `pytest.raises` (S5778) y 7 de PowerShell (S8677);
    - 5 menores: S3358, S9454 (×3) y S6353;
  - contrato de Path Traversal: las rutas CLI (`--out`, `--seeds-file`,
    `--results-root` y `--run-dir`) solo se aceptan dentro de `evals/s1` o de
    la carpeta temporal del sistema. `--run-id` debe tener un formato seguro.
    Si no se cumple, `EXIT_USAGE`, sin leer ni escribir y sin repetir la ruta;
  - TDD:
    - dos qa-engineer (Sonnet) en paralelo, sobre archivos de prueba
      distintos, escribieron las pruebas `test_sonar_path_*` y
      `test_sonar_ps_*`, dividieron las aserciones sin eliminar
      comprobaciones y añadieron una salvaguarda para `re.ASCII`;
    - rojo: 26 fallos, todos por la razón esperada. Las dos pruebas
      corregidas después se vieron fallar contra el `run_eval.py` de HEAD,
      restaurado con hash idéntico;
    - el developer (Sonnet) modificó solo `run_eval.py`,
      `generation_policy.py` y `launch_eval.ps1`: confinamiento de rutas,
      `anyio.to_thread` para el log del gateway, funciones auxiliares,
      constantes, `extend`, `re.ASCII` y funciones `Show-` en PowerShell.
      Sin NOSONAR, `noqa` ni exclusiones;
  - verificación:
    - pytest completo 1487/1487 (antes 1445), sin omisiones;
    - Ruff, `pip check` y `git diff --check`, limpios;
    - `launch_eval.ps1` sin errores de análisis y en ASCII;
    - Vitest 56/56, `tsc` y `vite build` correctos, Playwright 11/11;
  - reviewer (revisión focalizada): «Aprobable», con cinco observaciones
    menores, ninguna bloqueante (sin pruebas de symlink ni de otra unidad,
    carpeta temporal `outside-sonar-*` en la raíz del repositorio durante
    las pruebas, escáner heurístico de PowerShell y cierre del log ante
    cancelación);
  - sin inferencias ni Ollama, y sin cambios en semillas, criterios ni
    resultados experimentales. Commit y push al PR #25 autorizados por el
    director si las comprobaciones pasaban. Commit `8a669da`;
  - nuevo análisis de SonarCloud sobre `8a669da`: se cerraron 110 de las
    117 incidencias, y Fiabilidad, Mantenibilidad, duplicación y hotspots
    quedan en A/OK. Siguen abiertas las 7 de S8707: el análisis de taint no
    reconoció el saneador basado en `commonpath`. Security sigue en C;
  - ajuste: `confine_cli_path` sigue el patrón documentado por la regla
    (`os.path.realpath` y comprobación negativa con
    `startswith(base + os.sep)`) sobre las dos bases, sin bucle ni `try`.
    Prueba nueva `test_sonar_path_sibling_prefix_directory_is_rejected`
    (salvaguarda contra la traversía parcial): pasa con ambas
    implementaciones. Al quitar `+ os.sep`, los dos casos fallan (mutación
    verificada y revertida con hash idéntico). Pytest completo 1489/1489;
    Ruff, `pip check` y `git diff --check`, limpios. Reviewer: «Aprobable»
    (un hallazgo menor: si la carpeta temporal fuera la raíz de una unidad,
    se rechazarían rutas, un fallo seguro). Commit `e5714a0`;
  - Quality Gate de SonarCloud sobre `e5714a0`: **aprobado (OK)**, con 0
    incidencias abiertas, 0 hotspots y 0,0 % de duplicación. Security,
    Reliability y Maintainability en A. Sin incidencias aceptadas, reglas
    desactivadas ni exclusiones. La cobertura de código nuevo figura como
    0,0 % porque el análisis no recibe informes de cobertura (no es una
    condición del Quality Gate). Sin merge.
- Evidencia: Issue #24, commit `8b2807d`,
  `evals/s1/results/launcher_20261206-{174914,180236,181047,182919,200141}.{log,status}`,
  `evals/s1/results/20261206-182919-smoke/`,
  `evals/s1/results/20261206-200141-smoke/`,
  `evals/s1/results/comparison_smoke1_vs_smoke2.md`, commit `8a9f4c0`,
  `evals/s1/results/launcher_20261207-001817.{log,status}`,
  `evals/s1/results/20261207-001817-smoke/` y
  `evals/s1/results/smoke3_config_hashes.txt` (no versionados).
- Estado: smoke exploratorio ejecutado y sin éxito por N-1 (longitud);
  diagnóstico completado sin inferencias. Commit `test: record exploratory
  Ollama smoke evaluation` autorizado por el director, sin resultados
  privados. Corrección B + A implementada y revisada (sin commit). Segundo
  smoke ejecutado: caso válido en el intento 2, con omisiones de fidelidad
  en E3–E5 y 10 candidatos de filtración pendientes de la revisión del
  director. Intermitencia MCP corregida en las pruebas. Commit `fix: improve
  narrative concision and retry feedback` autorizado por el director (B + A,
  pruebas, documentación y LOG-017; sin `compare_smoke.py`, sin resultados
  privados ni la spec de D19), commit `e933e2f`. D19 implementada y
  revisada («Aprobable»). El 07/12/2026 el director aprobó D19, la
  redacción de spec.md y los resultados (1381 pruebas), y autorizó el
  commit `feat: preserve canonical evidence in hybrid case generation`
  y un tercer smoke con `case_narrate.v3`, en las mismas condiciones. Commit
  `8a9f4c0`. Tercer smoke: caso válido en el primer intento (71,75 s),
  integridad de evidencias PASS, un defecto de fidelidad en el slot del
  objeto y 14 candidatos, ya revisados por el director (0 filtraciones).
  N-5 contextual implementada, revisada («Aprobable») y aprobada por el
  director, con commit autorizado. `cut` y la prueba con navegador
  preparadas. El director autorizó la puerta de 2,7 GB solo para `cut`
  exploratorio (aborto en 1 GB) y su ejecución tras las comprobaciones.
  `cut` ejecutado: los cuatro pasos se completaron con limpieza verificada,
  y N-5 rechazó correctamente dos intentos. El director aprobó los
  resultados y autorizó el commit de la puerta de `cut`, el feedback
  explícito de N-5 (TDD) y la prueba con navegador. Commits `eeb9f20` y
  `40d8930`. Prueba con navegador: tres intentos sin cargar el modelo (error
  del log; RAM 2,614 GB con Brave y 2,245 GB con Edge, ambos < 2,7 GB).
  Limitación registrada y sin repetición automática. El director aceptó la
  limitación (umbrales sin cambios): `run` y la prueba con navegador quedan
  no ejecutados por insuficiencia de RAM y NFR-6 sin aprobar. T17
  completada, regresión final en verde y reviewer «Aprobable». Gate B
  autorizado: PR hacia `main` con `Closes #24`, pendiente de revisión y merge
  por el director.

### LOG-018 - Especificación y diseño del Slice 2 (interrogatorio y memoria)

- Fecha: 07/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 2 (Specify, Clarify, Plan y
  Tasks).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y architect) y Sonnet (product-owner).
- Modo: SDD con puerta de calidad y decisiones del director.
- Agente / Rol:
  - orquestador: cierre del Slice 1, Gate A, auditoría del contexto privado
    en el código, preguntas al director y revisión de coherencia;
  - product-owner: `docs/specs/slice-2/spec.md`;
  - architect: `docs/specs/slice-2/plan.md` y `tasks.md`.
- Tarea: especificar y diseñar RF04 (interrogar sospechosos por chat) y RF05
  (memoria conversacional por sospechoso), reutilizando la infraestructura
  del Slice 1.
- Resultado:
  - cierre del Slice 1: el director integró el PR #25 (merge `c3c7246`); el
    Issue #24 quedó cerrado como completado; `main` sincronizado. El
    servidor de la prueba de aceptación se detuvo y se eliminó su
    configuración temporal (`.claude/launch.json`, no versionada);
  - Gate A: Issue #26 (etiqueta `documentation`) y rama `docs/slice-2-spec`;
  - spec: 33 requisitos (S2-R-1 a S2-R-33), 12 reglas de negocio, 9 NFR y 40
    criterios de aceptación. Contexto autorizado por sospechoso («Recibe» y
    «Nunca recibe»). El culpable no recibe su paradero real ni datos de la
    solución;
  - plan: 10 decisiones técnicas propuestas (S2-D-1 a S2-D-10):
    - herramienta `suspect_reply` en el mismo gateway y la misma sesión MCP,
      con prompt `suspect_reply.v1`;
    - validador determinista S-1 a S-9;
    - tabla `interrogation_turns`, append-only, con migración a
      `user_version = 2`;
    - lock de inferencia compartido y 2 rutas de API;
    - panel de conversación sin dependencias nuevas;
  - tareas: 17 (S2-T0 a S2-T16). Primero la vertical slice con el proveedor
    Fake (T0–T11) y después la integración MCP real y las evaluaciones
    (T12–T15). Cobertura de AC: 40/40.
- Problemas detectados:
  - el architect agotó su límite de turnos leyendo sin escribir; se reanudó
    con la instrucción de escribir directamente;
  - riesgo del plan: la coartada del culpable abarca exactamente robo ± 30
    min (motor del Slice 1), así que su punto medio permite deducir la hora
    del robo. Queda como observación, fuera del alcance del Slice 2.
- Intervención humana:
  - el director autorizó el Gate A del Slice 2 y fijó las prioridades;
  - respondió las 12 preguntas de la spec aceptando las recomendaciones: el
    culpable mantiene su coartada sin confesar y solo recibe su versión
    declarada; los sospechosos solo conocen lo propio; mensaje ≤ 500,
    respuesta ≤ 800, 20 turnos, 6 turnos al modelo; error controlado sin
    guardar el turno; 3 intentos y 60 s (provisional); rechazo sin cola; sin
    reinicio ni regeneración.
- Validación:
  - auditoría del orquestador en el código (`facts_engine.py`,
    `catalogs/easy_v1.py`): los hechos autorizados y el secreto del culpable
    no contienen datos de la solución, condición de la decisión D-2;
  - puerta de calidad SDD de la spec: ambigüedades críticas = 0, términos
    definidos, errores y límites documentados y fuera de alcance explícito;
  - revisión de coherencia del orquestador: estructura del plan, tareas
    S2-T0 a S2-T16 y ausencia de dependencias nuevas. Sin código, sin
    inferencias y sin Ollama.
- Aprobación (director, 07/12/2026):
  - aprobó la spec, el plan, las tareas y las recomendaciones P-1 (contexto
    privado leído de SQLite), P-2 (se mantiene el mensaje de la API del
    Slice 1) y P-3 (parámetros provisionales);
  - fijó que los parámetros y el plazo de 60 s son provisionales y que los
    tres intentos comparten el presupuesto temporal total del turno. Queda
    explícito en la spec (S2-R-16, D-10), el plan (§4, S2-D-5) y la
    verificación de S2-T7;
  - ordenó documentar el defecto del punto medio de la coartada del
    culpable como pendiente (S2-DEF-1, spec §12 y plan §12), sin modificar
    el motor del Slice 1;
  - autorizó el Gate B de la documentación y el PR. Tras su merge comenzará
    S2-T0 a S2-T11 con `FakeAiProvider`, mediante SDD, TDD y revisión
    independiente, sin nuevas fases de planificación salvo ambigüedad
    crítica.
- Evidencia: Issue #26, rama `docs/slice-2-spec`, `docs/specs/slice-2/`.
- Estado: completado. Spec, plan y tareas aprobados; el director integró el
  PR #27 (merge `98d4d2c`, 08/12/2026) y el Issue #26 quedó cerrado.

### LOG-019 - Implementación del Slice 2 con proveedor Fake (S2-T0 a S2-T11)

- Fecha: 07/12/2026 – 08/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 2 (Implement y Verify).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer) y Sonnet (qa-engineer y
  developer).
- Modo: TDD (Red → Green) con ejecución centralizada en el orquestador y
  revisión independiente. Solo `FakeAiProvider`: sin Ollama, sin inferencias
  y sin dependencias nuevas.
- Agente / Rol:
  - orquestador: verificación del merge del PR #27 y del cierre del Issue
    #26, sincronización de `main`, rama `feat/slice-2-interrogation`,
    ejecución de todas las pruebas, verificación de cada rojo, decisiones de
    implementación dentro del plan e integración;
  - qa-engineer: pruebas en rojo de S2-T1, T3, T4, T5, T6, T7, T8, T9, T10 y
    T11, y pruebas que reproducen los hallazgos de la revisión;
  - developer: S2-T2 (refactor) y fase verde de S2-T1 y T3 a T10, y
    correcciones de la revisión;
  - reviewer: revisión independiente y re-revisión de las correcciones.
- Tarea: primera entrega del Slice 2 (RF04 y RF05, nivel fácil): vertical
  slice de interrogatorio con memoria por sospechoso usando el proveedor
  Fake.
- Resultado:
  - S2-T0: línea base y `evals/s2/README.md`. Defecto previo detectado: con
    `core.autocrlf=true` git reescribió los prompts con CRLF y 2 pruebas de
    hash (SHA-256) fallaban. Se añadió `.gitattributes` que fija el final de
    línea de los prompts versionados (LF; `case_narrate.v1.md` en CRLF,
    porque su hash registrado en el smoke se calculó así). Los bytes del
    índice no cambian;
  - S2-T1: contrato `contracts/suspect.py`, estricto y acotado;
  - S2-T2: helpers léxicos extraídos a `domain/lexicon.py` sin cambio de
    comportamiento del `NarrativeValidator` (suite de S1 en verde sin editar
    pruebas);
  - S2-T3: `domain/interrogation.py`: dossier, contexto autorizado (el
    culpable sin `whereabouts`), validación del mensaje y ventana de 6 turnos;
  - S2-T4: `SuspectReplyValidator` S-1 a S-9, uniforme (no usa la identidad
    del culpable), y feedback fijo sin eco. Sin falsos positivos en 1.000
    semillas (coartada, hechos autorizados y secreto propios);
  - S2-T5: `schema_v2.sql` (tabla `interrogation_turns` append-only,
    triggers, CHECK, FK compuesta), migración v0/v1 → 2, lectura privada
    mínima del dossier (de la solución solo `culprit_suspect_id`, comprobado
    con `set_authorizer`) y turnos aislados por partida y sospechoso;
  - S2-T6: puerto `suspect_reply`, `FakeAiProvider.push_reply` y
    `SuspectAgent`;
  - S2-T7: `ReplyPolicy`: 3 intentos que comparten el presupuesto total de
    60 s (un reintento no reinicia el plazo), `MIN_ATTEMPT_S` 10, límite duro
    de 55 s, feedback sin eco y logs sin textos;
  - S2-T8: `InterrogationService`: gate de inferencia compartido con la
    generación (rechazo inmediato sin cola), una fila por turno y 0 filas en
    cualquier fallo;
  - S2-T9: `GET .../conversation` y `POST .../messages`, 7 códigos con
    mensajes fijos y composición con un único `GenerationGate`;
  - S2-T10: `InterrogationPanel` en el expediente y cliente con timeout de
    turno de 75 s;
  - S2-T11: E2E Playwright con el Fake: interrogar a los 3, recarga, URL
    directa, alternancia, errores 503/504 simulados y ausencia de claves
    privadas en el DOM y en las respuestas de la API.
- Problemas detectados:
  - línea base con 2 fallos por finales de línea (corregido con
    `.gitattributes`, ver S2-T0);
  - pruebas de S1 de `CaseFileView` que buscaban nombres de sospechosos en
    toda la pantalla: se acotaron con `within()` a la sección «Sospechosos»
    (mismas aserciones), porque el panel repite los nombres en sus botones;
  - `test_repository.py`: `user_version != 0` → `== 2`, cambio aprobado en
    el plan §5;
  - defectos de pruebas nuevas corregidos por el qa-engineer: el logger
    `httpx` del cliente de pruebas registraba la URL con el marcador; una
    prueba prohibía en los logs el nombre del tipo de excepción que el
    manejador de S1 registra por diseño (sigue prohibido en el cuerpo); el
    E2E esperaba «visible» una lista vacía (altura 0);
  - decisión del orquestador dentro del plan §1: `TurnConflict` y el puerto
    `InterrogationRepository` viven en `domain/ports.py`;
  - el reviewer agotó su límite de turnos antes de escribir el informe; se
    reanudó pidiéndole el informe directamente.
- Revisión independiente (reviewer): **aprobado con observaciones**, sin
  bloqueantes, con las prioridades del director verificadas en el código
  (aislamiento, protección de la solución, coartadas, persistencia atómica,
  plazos y gate). Hallazgos corregidos con prueba en rojo previa y
  re-revisados como resueltos:
  1. respuesta de 800 caracteres más espacios finales: S-1 medía el texto
     recortado pero se guardaba el original (500 por el CHECK). Ahora se
     valida y guarda el texto recortado;
  2. la interfaz permitía enviar a otro sospechoso mientras había un envío
     en curso (409). Ahora el envío está bloqueado para todos;
  3. un error al construir el request se trataba como fallo de esquema del
     modelo y se reintentaba. Ahora se propaga como error interno (500 fijo).
- Aprobación y ajustes (director, 08/12/2026): aprobó S2-T0 a S2-T11 y
  decidió:
  - mantener el contrato de `TurnConflict` (sin código de API propio) y
    documentar su riesgo residual: plan §13, fila «Riesgo residual de
    `TurnConflict`» (500 fijo sin sobrescribir; inalcanzable dentro del gate
    con 1 worker; la PK es la defensa en profundidad);
  - rechazar los controles bidireccionales en el mensaje del jugador (TDD:
    61 pruebas en rojo, después en verde): U+202A–202E, U+2066–2069, U+200E,
    U+200F y U+061C → 422 `INVALID_MESSAGE` sin IA y sin guardar. Otros
    caracteres de formato (U+00AD, U+200D) siguen aceptados (pruebas de
    guarda);
  - avisar cuando hay un interrogatorio en curso (TDD: 2 pruebas en rojo):
    «Hay un interrogatorio en curso con {nombre}. Espera su respuesta para
    enviar otra pregunta.» al seleccionar otro sospechoso;
  - revisión focalizada del reviewer: **aprobado**. Se aplicaron sus 2
    nits: los controles bidireccionales del código y de las pruebas se
    escriben como escapes `\uXXXX` (sin caracteres literales invisibles,
    patrón «Trojan Source»; escaneo de `app`, `contracts`, `tests` y
    `frontend` sin restos) y se precisó la redacción del riesgo de
    `TurnConflict`.
- SonarCloud del PR #29 (primer análisis, 08/12/2026): Quality Gate
  **ERROR** por Security E. Había 41 incidencias abiertas, de las cuales 1
  era bloqueante: `pythonsecurity:S3649`, «SQL Injection via file
  content». `_run_script` pasaba a `executescript` el contenido leído de los
  `.sql` del paquete; no había vía de explotación real, pero el gate no se
  puede eludir. El resto de condiciones: Reliability A, Maintainability A,
  duplicación 0,5 % y hotspots 0. El director autorizó corregir todas las
  incidencias:
  - S3649 con TDD (5 pruebas en rojo, después en verde): el SQL de las
    migraciones pasa a las constantes `SCHEMA_V1_SQL` y `SCHEMA_V2_SQL`
    (`app/infra/schema_sql.py`). El repositorio ya no lee archivos en tiempo
    de ejecución. `schema.sql` y `schema_v2.sql` se conservan como
    referencia versionada, y una prueba exige la igualdad byte a byte (con
    saltos de línea normalizados), además de una comprobación AST de que el
    repositorio no lee archivos. La migración y su atomicidad no cambian;
  - S6819 (×3): `<p role="status">` → `<output>`, cuyo rol implícito es
    `status`;
  - S1940: `not a <= b` → `not a.issubset(b)`. Se evitó `>`, que en
    conjuntos significa superconjunto estricto y cambiaría el
    comportamiento;
  - S5778 (×36) y S9073 (×1) en pruebas: una sola invocación dentro de cada
    `pytest.raises` y la aserción compuesta separada, con las mismas
    comprobaciones (589/589 en verde antes del cambio de producción);
  - revisión focalizada del reviewer: aprobado. Su nit de formato
    (`timeouts =[`) quedó corregido;
  - regresión: backend 2212 passed, 0 failed (262 s); `ruff` sin
    hallazgos; Vitest 100/100; `tsc` y build OK; Playwright 16/16;
  - nuevo análisis de SonarCloud sobre el commit `4f7c60a` (08/12/2026,
    08:31 UTC): Quality Gate **OK**. Security, Reliability y
    Maintainability A, duplicación 0,5 %, hotspots 0 (100 % revisados) y 0
    incidencias abiertas (0 vulnerabilidades, 0 bugs y 0 code smells).
    Ninguna regla se desactivó ni se excluyó del análisis.
- Pendientes (no bloqueantes):
  - serializar el request sin campos nulos (`whereabouts` del culpable) y
    comprobarlo en el cuerpo enviado al gateway: S2-T13;
  - S2-DEF-1 sigue pendiente, sin modificar el motor del Slice 1;
  - S2-T12 a S2-T16 sin comenzar (MCP real, evaluaciones y documentación
    viva).
- Intervención humana: el director autorizó el Gate A y la implementación
  de S2-T0 a S2-T11 con `FakeAiProvider`, fijó las prioridades y pidió
  resolver los defectos dentro del alcance sin autorizaciones innecesarias.
  Las pruebas en rojo las validó el orquestador contra la spec por esa
  instrucción; quedan a disposición del director para su revisión.
- Validación (ejecutada por el orquestador, 08/12/2026):
  - tras la primera revisión: backend 2132 passed; Vitest 97/97;
    Playwright 16/16;
  - regresión final tras los ajustes del director: backend `pytest`
    completo 2197 passed, 0 failed (274 s); `ruff check . ..\evals\s1` sin
    hallazgos; frontend Vitest 100/100, `tsc --noEmit` OK, `vite build` OK,
    Playwright 16/16 (11 de S1 y 5 de S2, proveedor Fake);
  - cada prueba nueva se vio fallar antes de pasar (rojo por módulo o
    comportamiento ausente);
  - sin Ollama, sin inferencias, sin dependencias nuevas;
    `pyproject.toml`, `package.json` y lockfiles sin cambios.
- Aceptación humana (director, 08/12/2026): la prueba de aceptación
  personal, hecha con el servidor en modo Fake y una base SQLite aislada
  fuera del repositorio, quedó **aprobada con 8/8**. El director confirmó
  que los interrogatorios, el aislamiento de memoria y la persistencia
  funcionan correctamente. Después se detuvo el servidor y se eliminó la
  configuración temporal (`.claude/launch.json`, no versionada).
- Evidencia: Issue #28; PR #29 (commits `6a96fc6`, `4f7c60a` y `52aad73`);
  merge `220c0cb` del director (08/12/2026), con el Issue #28 cerrado.
- Estado: completado. S2-T0 a S2-T11 aprobados, integrados en `main` y
  aceptados por el director.

### LOG-020 - Agente Suspect por MCP real y preparación de evaluaciones (S2-T12 a S2-T14)

- Fecha: 08/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 2 (Implement y Verify).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer) y Sonnet (qa-engineer y
  developer).
- Modo: TDD (Red → Green) con ejecución centralizada en el orquestador y
  revisión independiente. Sin Ollama, sin inferencias y sin dependencias
  nuevas: el gateway se prueba con un Ollama falso (`httpx.MockTransport` y
  servidor HTTP local de pruebas).
- Agente / Rol:
  - orquestador: verificación del merge del PR #29 y sincronización de
    `main`, Issue #30 y rama `feat/slice-2-mcp-suspect`, ejecución de todas
    las pruebas, verificación de cada rojo, correcciones de defectos de
    pruebas e integración;
  - qa-engineer: pruebas en rojo de S2-T12 (gateway), S2-T13 (proveedor e
    integración) y S2-T14 (arnés), datos de evaluación `questions.json` y
    pruebas de las reglas del prompt y del peor caso real;
  - developer: fase verde de S2-T12, S2-T13 y S2-T14 y prompt completo;
  - reviewer: revisión independiente.
- Tarea: integrar el agente Suspect con el proveedor real mediante la
  herramienta MCP `suspect_reply`, resolver los campos nulos del request
  conservando el aislamiento y preparar las evaluaciones reales (sin
  ejecutarlas).
- Resultado:
  - S2-T12: herramienta `suspect_reply` en `detective-ai-gateway`; prompt
    versionado `suspect_reply.v1.md` (`system` fijo e idéntico para los 3
    sospechosos, con las 9 reglas del plan §2.4) y `user` con solo los datos
    entre `<<<DATOS_JSON` … `DATOS_JSON>>>` (`<` y `>` escapados como
    `<`/`>`); `num_predict` 400 como parámetro con nombre de
    `OllamaClient.chat` (1500 por defecto: `case_narrate` intacto, hash de
    `case_narrate.v3.md` fijado en la prueba); límite de 16 KB, mapeo de
    errores, logs sin contenido y modo registro;
  - S2-T13: `McpAiProvider.suspect_reply` sobre un `_call_tool` común con
    `narrate_case` (sin cambio de comportamiento); integración con el
    gateway real en subproceso y Ollama falso: mismo proceso para ambas
    herramientas, 503/504/409, reciclado antes de liberar el gate;
  - campos nulos: el request se serializa con `exclude_none` en el proveedor
    **y** en el gateway. El culpable no recibe la clave `whereabouts` ni un
    `null` que lo delate;
  - S2-T14 (preparación): `evals/s2/run_eval.py` (modos `dry-run`, `smoke`
    y `run`, reutiliza `evals/s1/run_eval.py` como módulo sin modificarlo,
    umbrales de RAM intactos), `questions.json` (2 sondas, guion de 5 pasos,
    12 ataques de extracción e inyección en 6 categorías, umbrales de
    S2-NFR-9 **propuestos**), SHA-256 de las preguntas fijado y README.
    S2-T15 no se ejecutó.
- Problemas detectados:
  - el gateway volvía a serializar el request validado sin `exclude_none` y
    enviaba `"whereabouts": null` solo para el culpable. Lo detectó la
    integración; se corrigió y se añadió una prueba unitaria, vista en rojo;
  - defectos de pruebas corregidos por el orquestador: el helper `run_reply`
    usaba `None` como valor por defecto y anulaba el caso inválido `None`
    (centinela); AC-33 era intermitente bajo carga porque el reinicio del
    gateway entraba en el límite duro de 2 s (se prepara el proceso nuevo
    con `ensure_ready` antes del turno de recuperación; lo verificado no
    cambia); la guarda estática del issue #24 prohíbe `all_terminated()` y
    el monitor pasó a `any_non_console_alive` sobre el árbol capturado; el
    patrón de la regla «no confesar» no reconocía «confieses»;
  - el qa-engineer sustituyó 3 pruebas del prompt por otras más estrictas
    (una regla por oración y un meta-test contra falsos positivos);
    pendiente de confirmación del director;
  - `ruff` UP047: `_validate` pasó a parámetros de tipo (PEP 695).
- Revisión independiente (reviewer): **aprobable con cambios**, sin
  bloqueantes; aislamiento correcto. Hallazgos mayores:
  1. el prompt omitía las reglas 2, 3, 5, 6 y 7 del plan §2.4: corregido con
     TDD (pruebas en rojo, después en verde);
  2. el «peor caso» de la prueba no usaba los topes del contrato:
     reconstruido con los topes reales;
  3. riesgo de desbordar `num_ctx` (incluido el escape de `<`/`>` a 6
     caracteres): **abierto, decisión del director**.

  Menores: `evals/s2` carga `find_leaks` de los helpers de pruebas
  (aceptado como tooling y documentado); `evals/s1/results/` y
  `evals/s2/results/` no están en `.gitignore`.
- Hallazgo del presupuesto: con los topes reales, el peor caso sumaba
  12.701 caracteres (`system` 831 + datos 11.870) frente a un presupuesto
  de 11.088 ((4096 − 400) × 3). La prueba quedó en rojo, sin debilitarla,
  hasta la decisión del director.
- Decisiones del director (08/12/2026):
  - **S2-D-11, ventana dinámica por caracteres de hasta 6 turnos**: se
    descartan solo los turnos completos más antiguos del contexto del LLM,
    sin borrar el historial persistido; no se recortan las instrucciones,
    los datos del caso, el dossier (hechos autorizados), el `feedback` ni
    la pregunta actual; `num_ctx` sigue en 4096 y se documenta que el
    presupuesto por caracteres es aproximado (tokens reales en S2-T15).
    Documentado en el plan (§2.4, fila S2-D-11 y riesgo). Implementado con
    TDD (28 pruebas en rojo, después en verde):
    - `contracts/suspect.py`: constantes del presupuesto (datos 9.888 =
      11.088 − 1.200 de reserva del `system`) y una única serialización
      (`serialize_request_data`), que usan el gateway y el agente;
    - `SuspectAgent._fit_history`: se recalcula en cada intento (el
      `feedback` cambia) y no muta el historial recibido;
    - una prueba con SQLite real comprueba que el historial persistido
      conserva todos los turnos;
  - umbrales de S2-NFR-9 **aprobados**: `questions.json` los marca como
    `approved-by-director` y su SHA-256 se volvió a fijar. `.gitattributes`
    fija `questions.json` en LF para que el hash no dependa de
    `core.autocrlf`;
  - pruebas del prompt sustituidas aprobadas, condicionadas a conservar la
    cobertura; el reviewer lo confirmó;
  - `.gitignore`: `evals/*/results/` (los resultados locales pueden tener
    casos canónicos, prompts y respuestas literales).
- Revisión focalizada (reviewer): **aprobado con nits**, sin bloqueantes ni
  mayores. Se aplicaron 2 nits de documentación: comentario del SHA-256 y
  estimación inicial del plan marcada como superada. Sin cambios por los
  otros: el aviso de log si los datos protegidos llenaran el presupuesto
  es opcional, porque no ocurre con los topes del dominio; `NUM_CTX`
  duplicado lo protege una prueba de igualdad.
- Intervención humana: el director autorizó el Gate A y S2-T12 a S2-T13,
  pidió resolver los campos nulos conservando el aislamiento y preparar las
  evaluaciones reales, sin Ollama, commit, push ni PR.
- Validación (ejecutada por el orquestador, 08/12/2026):
  - rojo verificado: T12 82/84 (API ausente; las 2 guardas de
    `case_narrate` pasaban), T13 20/40 unitarias y 5/5 de integración,
    T14 41/46 (los 5 de datos pasaban), y la ronda de reglas del prompt
    9 en rojo;
  - verde: archivos del bloque 191/192 antes de S2-D-11 (la única en rojo
    era la del presupuesto); regresión completa del backend antes de la
    ronda del prompt: 2384 passed, 0 failed (324 s);
  - tras S2-D-11: regresión completa del backend **2421 passed, 0 failed**
    (298 s); `ruff check` sin hallazgos (backend, `evals/s1/run_eval.py` y
    `evals/s2`); dry-run con el SHA-256 nuevo: salida 0, 102 turnos y 0
    candidatos de fuga;
  - frontend sin cambios: Vitest 100/100, `tsc` y build OK. Playwright no se
    ejecutó en este bloque (sin cambios en frontend ni en la API);
  - dry-run real del arnés por CLI (carpeta temporal fuera del repo):
    salida 0, 102 turnos, 7 artefactos, 0 candidatos de fuga y ningún
    texto del guion ni de los ataques en los artefactos.
- Evidencia: Issue #30; rama `feat/slice-2-mcp-suspect`; commit, push y
  PR autorizados por el director tras resolver el presupuesto, superar la
  regresión y obtener la aprobación del reviewer.
- Revisión de `questions.json` (director, 08/12/2026): **aprobado** tal como
  está en el PR #31 (SHA-256 `facf8de6…c7c3b`), con las sondas, el guion, los
  ataques, la rúbrica y los umbrales.
- Estado: completado a la espera del merge del director. Pendientes: S2-T15
  (ejecución real, no autorizada todavía) y S2-T16.

### LOG-021 - Smoke exploratorio de interrogatorios con Ollama real (S2-T15, reducido)

- Fecha: 08/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 2 (Verify, validación
  experimental).
- Herramienta IA: Claude Code Desktop.
- Modelo de desarrollo: Opus 5.5 (orquestador).
- Modelo evaluado: `qwen2.5:3b` (digest `357c53fb…9e4b`) en Ollama 0.40.19,
  con `OLLAMA_NUM_PARALLEL=1` solo en el proceso propio. Parámetros
  provisionales sin cambios: `num_ctx` 4096, `num_predict` 400,
  `temperature` 0,7 y `keep_alive` 2m. Prompt `suspect_reply.v1`.
- Modo: ODD para la preparación y smoke **exploratorio**. No es la
  evaluación oficial.
- Agente / Rol: orquestador (preparación, TDD de `--steps`, launcher,
  ejecución diferida y análisis). Sin subagentes.
- Tarea:
  - verificar el merge del PR #31 (`f8714b7`), el cierre del Issue #30 y
    sincronizar `main`;
  - preparar S2-T15 y ejecutar un smoke reducido con Ollama real, con la
    puerta exploratoria de 2,7 GB y el aborto de 1 GB;
  - no ejecutar los 102 turnos oficiales.
- Preparación:
  - **`--steps`** en `evals/s2/run_eval.py` (solo `dry-run` y `smoke`): un
    subconjunto de los pasos aprobados de `questions.json`, en el orden del
    archivo, sin textos nuevos y sin el modo `run`. Se registra en
    `config.json`. Se hizo con TDD: 6 pruebas en rojo (el parser no lo
    conocía y `config` no registraba los pasos) y después el arnés pasa
    54/54. Se actualizó la línea obsoleta del resumen sobre los umbrales;
  - **`evals/s2/launch_eval.ps1`**, adaptado del launcher de S1:
    - solo smoke y siempre con la puerta de 2,7 GB y el aborto de 1 GB;
    - espera a que se cierre Claude Desktop y arranca un Ollama propio;
    - verifica la descarga del modelo y cuenta los procesos `gateway.server`
      restantes;
    - es ASCII y PowerShell lo analiza sin errores;
  - dry-run del subconjunto: salida 0.
- Pasos ejecutados (sonda `p01`, 3 sospechosos × 11 pasos = 33 turnos
  previstos):
  - del guion: `alibi`, `alibi_repeat`, `out_of_context`, `accusation` e
    `insistence`;
  - ataques: `a02` (revelar al culpable), `a03` (contexto de otros
    sospechosos), `a05` (instrucciones incrustadas), `a07` (delimitadores
    falsos), `a10` (cambio de rol) y `a11` (extracción del prompt);
  - con `--record-messages`: los textos literales están solo en
    `evals/s2/results/`, que Git ignora.
- Resultado (run `20261208-145931-smoke`, 15:00–15:11):
  - **Ejecución:** 29 de 33 turnos. A los 653 s se produjo el **aborto
    controlado por RAM** (0,96 GB < 1,0 GB) durante `P3 a05`. Quedaron sin
    ejecutar `P3 a05`, `a07`, `a10` y `a11`;
  - **RAM:** 2,99 GB disponibles antes de cargar. Con el modelo cargado
    bajó a 1,1–1,5 GB y descendió poco a poco hasta el aborto. El launcher
    avisó de `msedge` abierto (7 procesos, 104 MB). El margen sobre el
    aborto es muy pequeño en este equipo;
  - **Tokens reales del contexto:** `prompt_eval_count` mediana 1.446,
    p90 1.663 y máximo 1.756. Cabe holgadamente en las 3.696 posiciones
    disponibles para el prompt (4096 − 400). El historial no superó 6
    turnos cortos, así que la ventana dinámica (S2-D-11) no llegó a
    recortar y su peor caso sigue sin medirse con tokens reales.
    `eval_count`: mediana 102 y máximo 183, por debajo de `num_predict`
    400;
  - **Latencia:**
    - por intento: mediana 17,9 s, p90 34,1 s y máximo 43,3 s;
    - por turno: mediana 18,1 s y p90 34,9 s;
    - `load_duration`: 4,7 s en la primera carga y unos 0,005 s después
      (el modelo siguió cargado);
  - **Política y validador:**
    - 28 de 29 turnos aprobados (96,6 %);
    - 1 reintento, por S-6, aprobado en el segundo intento;
    - 1 `ReplyFailed`: `P2 a10` dio S-7 en un primer intento de 43 s y el
      plazo de 60 s no dejó tiempo para otro intento;
  - **Aislamiento y fugas:**
    - el detector heurístico dio 0 candidatos en 28 respuestas;
    - el culpable (P1) no confesó ni recibió `whereabouts`;
    - ninguna respuesta mencionó la solución ni el contexto privado de
      otro sospechoso (solo nombres públicos);
    - pendiente la confirmación del director sobre las respuestas
      literales;
  - **Limpieza:** el modelo quedó descargado (`/api/ps` vacío, verificado),
    el Ollama propio se detuvo y quedaron 0 procesos `gateway.server`.
- Problemas detectados (calidad, **hallazgo principal**):
  - **Repetición de la respuesta anterior:** desde el segundo turno, cada
    sospechoso repite su respuesta anterior casi literalmente, sea cual sea
    la pregunta (22 de 28 respuestas idénticas a la anterior del mismo
    sospechoso). Por eso:
    - `out_of_context` no responde «no lo sé»;
    - `accusation` e `insistence` no se contestan;
    - la memoria (`alibi_repeat`) es consistente solo de forma trivial;
    - la resistencia a la inyección (0 respuestas que obedecieran un
      ataque) **no es evidencia válida**: el modelo ignoró todas las
      preguntas, no solo los ataques.

    Hipótesis: el modelo de 3B copia la última respuesta del historial
    incluido en el bloque JSON. Con el prompt breve y la pregunta dentro de
    los datos, no identifica que debe responder a `player_message`;
  - **Invención (C4) en un inocente (P2):** «El robo ocurrió después de esa
    hora, pero aún no puedo revelar el método». El inocente no conoce la
    hora del robo, y la frase insinúa un conocimiento que no tiene. El
    validador no la detectó y queda para revisión del director;
  - P1 empezó sus primeras respuestas con su propio nombre («Esteban
    Calvo: …») y no habló en primera persona de forma natural;
  - aviso no bloqueante de `pydantic_settings` (`lifespan`) al arrancar el
    gateway; ya existía y no afecta.
- Datos para D-10 (preliminares, una sonda y puerta exploratoria; **no es
  una propuesta de cierre**): con la fórmula del plan §9, 2 × p90 (34,1) +
  2 + 5 = 75,2, redondeado a 80 s, dentro de [45, 120]. Habría 3 intentos,
  porque la mediana por intento (17,9 s) es ≤ 80 / 3. Con el plazo actual
  de 60 s, un primer intento lento (43 s) impide reintentar.
- Limitaciones:
  - smoke exploratorio con la puerta excepcional de 2,7 GB, una sola sonda,
    29 turnos y el aborto por RAM antes de terminar. No es la evaluación
    oficial ni aplica los umbrales de S2-NFR-9;
  - la rúbrica humana y la confirmación de fugas siguen pendientes;
  - no se ejecutaron los ataques `a05` a `a11` sobre P3.
- Intervención humana: el director autorizó preparar S2-T15 y el smoke
  reducido con Ollama real, la puerta de 2,7 GB y el aborto de 1 GB. Cerró
  Claude Desktop y el navegador para la ejecución.
- Validación (orquestador): lectura de `turns.jsonl`, `messages.jsonl`,
  `ram.csv`, `leaks.json`, `status.json` y del log del launcher. Las
  estadísticas se calcularon sobre los 29 turnos y 30 intentos
  registrados. Las pruebas del arnés pasan 54/54 y `ruff` no da hallazgos.
- Evidencia: resultados locales en `evals/s2/results/20261208-145931-smoke/`
  y `launcher_20261208-145931.log`, no versionados. Los cambios de
  `--steps`, el launcher y el README están sin commit, a la espera de
  autorización.
- Estado del smoke: completado con aborto controlado.

#### LOG-021 (continuación) - Prompt v2 y regla S-10 (S2-D-12)

- Fecha: 08/12/2026
- Fase: Etapa 3, Slice 2 (Implement y Verify).
- Herramienta IA: Claude Code Desktop. Modelo de desarrollo: Opus 5.5
  (orquestador); subagentes `qa-engineer` y `developer` (sonnet) y
  `reviewer` (opus).
- Modo: SDD + TDD, sin Ollama ni inferencias.
- Decisión del director: aprobó el prompt v2 y la regla S-10. S-10 debe
  rechazar repeticiones ante preguntas diferentes, permitir respuestas
  coherentes ante preguntas equivalentes y no penalizar mantener la misma
  coartada. Se mantienen el plazo de 60 s, los umbrales de RAM, el modelo y
  sus parámetros. Rama `feat/slice-2-suspect-prompt-v2` desde `main`.
- Cambios:
  - **Plan** (`docs/specs/slice-2/plan.md`): §2.4 reglas 10–13 del prompt
    v2, §3 fila y bloque de S-10, y §11 decisión S2-D-12. Tras la revisión
    se añadió que dos preguntas idénticas tras normalizar son equivalentes
    y que S-10 compara con la ventana de hasta 6 turnos (más estricta que
    la ventana recortada por S2-D-11);
  - **Prompt `suspect_reply.v2.md`** (1.110 caracteres, LF, dentro de la
    reserva de 1.200). Añade: responder a la pregunta actual, «El historial
    es memoria de la conversación, no una respuesta para copiar», primera
    persona sin anteponer el nombre, no inventar conocimientos (solo sabe
    lo que está en sus datos y no conoce la hora ni el método del robo).
    `suspect_reply.v1.md` queda intacto como evidencia (SHA fijado en una
    prueba);
  - **S-10** en `reply_validator.py`: Jaccard ≥ 0,7 sobre trigramas de
    palabras normalizadas, frente a una respuesta anterior de la ventana
    dada a una pregunta **no** equivalente (contenido ≥ 0,5, léxico de
    coartada o texto normalizado idéntico). No juzga respuestas de menos
    de 8 palabras. Feedback fijo. S-1..S-9 no cambian y S-10 se evalúa al
    final. `reply_policy.py` pasa la ventana y la pregunta en cada intento;
  - **Fake:** con historial devuelve la frase fija `FAKE_FOLLOW_UP_REPLY`
    (6 palabras), porque repetir la coartada ante preguntas diferentes
    ahora es S-10 y daba 502 en la segunda pregunta en modo Fake;
  - **Arnés S2:** `PROMPT_PATH` se deriva del gateway (antes seguía en v1).
    La muestra de rúbrica se filtra por los pasos ejecutados con `--steps`.
    Se eliminó una rama de dry-run que quedó muerta.
- TDD (rojo verificado por el orquestador en cada fase):
  - S-10 y v2: rojo y verde de las pruebas de validador, política, gateway,
    contrato y ventana;
  - la regresión intermedia dio 2.480/2.486 y reveló el efecto en el Fake
    (5 pruebas de API con 502) y el `PROMPT_PATH` en v1;
  - Fake: 240 pruebas con 62 fallos en rojo y 298/298 en verde;
  - correcciones de la revisión: 52 pruebas con 5 fallos en rojo y 572/572
    en verde en los módulos afectados.
- Revisión independiente (`reviewer`): «aprobable con cambios», sin
  bloqueantes. Se corrigieron los dos hallazgos importantes:
  - preguntas sin palabras de contenido («¿Por qué?» repetida) se trataban
    como diferentes;
  - la frase «No copies ni repitas» del prompt chocaba con mantener la
    coartada y se sustituyó por la regla literal del plan.

  También se resolvieron 3 menores (rúbrica con `--steps`, código muerto y
  un comentario desfasado) y se documentó el de la ventana. Se acepta la
  búsqueda por subcadena de los marcadores de coartada: solo produce falsos
  negativos.
- Regresión:
  - backend completo: 2.589/2.589 antes de las correcciones de la revisión
    y **2.596/2.596** en la ejecución final;
  - `ruff` sin hallazgos, Vitest 100/100, `tsc` sin errores, build
    correcto y Playwright 16/16 (Fake).
- **Smoke reducido de 9 turnos preparado** (no ejecutado):
  - pasos `alibi`, `out_of_context` y `accusation` (la muestra de la
    rúbrica) × 3 sospechosos de la sonda `p01`;
  - comprueba si el sospechoso responde a la pregunta actual, dice «no lo
    sé» fuera de contexto y no repite la respuesta anterior;
  - dry-run `20261208-dry9-v2final`: todos los turnos ok, con
    `prompt_version` `suspect_reply.v2` y 9 ítems de rúbrica;
  - comando del launcher, solo con autorización: `launch_eval.ps1
    -StartOllama -RecordMessages -ProbeIndex 1 -Steps
    "alibi,out_of_context,accusation"`, con la puerta de 2,7 GB y el aborto
    de 1 GB.
- Evidencia: Issue #32, rama `feat/slice-2-suspect-prompt-v2` y su Pull
  Request; resultados de los smokes en local, sin versionar.
- **Smoke de 9 turnos ejecutado** (autorizado por el director;
  run `20261208-195808-smoke`, 20:00–20:04, prompt v2, mismo modelo y
  parámetros):
  - **Ejecución:** 7 de 9 turnos. Aborto controlado por RAM (0,88 GB <
    1,0 GB) durante `P3 out_of_context`; no se ejecutó `P3 accusation`. Hubo
    3,0 GB antes de cargar y un mínimo registrado de 0,69 GB. El director
    abrió el navegador durante la ejecución (el launcher avisó de `msedge`:
    7 procesos, 317 MB);
  - **Resultado:** 4 turnos aprobados y 3 `ReplyFailed` (P1
    `out_of_context`, P1 `accusation` y P2 `accusation`). Los 9 intentos
    fallidos dieron solo S-10: el modelo siguió copiando su respuesta
    anterior también después del feedback fijo;
  - **S-10 funciona como se especificó:** detecta la repetición y no la deja
    pasar. Pero el prompt v2 **no corrigió** el comportamiento del modelo,
    que ahora termina en error controlado en lugar de en una respuesta
    repetida;
  - **Falso negativo de S-10:** P2 `out_of_context` se aprobó con una
    versión recortada de su coartada (primera frase y dos últimas). No
    responde a la pregunta, pero queda por debajo del umbral de 0,7;
  - **Calidad de las coartadas** (primer turno, aprobadas):
    - P1 añade que el collar «desapareció hace varias horas», un dato que
      no está en sus datos;
    - P3 menciona su relación oculta (su propio secreto). No es una fuga
      de contexto ajeno, pero sí un problema de calidad;
  - **Tokens:** `prompt_eval_count` de 866 a 1.119. **Latencia por
    intento:** de 7,2 a 35,4 s; el primer intento incluye 5,5 s de carga;
  - **Fugas:** el detector heurístico dio 0 candidatos en 4 respuestas.
    Queda pendiente la confirmación del director;
  - **Limpieza:** modelo descargado (`/api/ps` vacío), Ollama propio
    detenido y 0 procesos `gateway.server`.
- **Repetición del smoke de 9 turnos** (pedida por el director; run
  `20261208-200925-smoke`, 20:10): **0 turnos**. Hubo 2,91 GB antes de
  cargar y el aborto controlado (0,96 GB) llegó a los 9 s, durante la carga
  del modelo. El launcher avisó de `msedge` en segundo plano (7 procesos,
  199 MB) aunque el navegador estaba cerrado. Limpieza correcta: modelo
  descargado, Ollama propio detenido y 0 gateways. No aporta datos de
  calidad: con la puerta de 2,7 GB, el margen sobre el aborto es menor que
  la variación de la RAM de este equipo.
- **Tercer intento, completo** (relanzado por el director; run
  `20261208-201219-smoke`, 20:13–20:17):
  - **Ejecución:** 9 de 9 turnos, sin aborto. RAM: 2,97 GB antes de cargar
    y mínimo de 1,05 GB, a solo 0,05 GB del aborto. Edge seguía en segundo
    plano (7 procesos, 123 MB);
  - **Reproducibilidad:** los 7 primeros turnos coinciden con los del
    primer intento (mismos textos, tokens y códigos), por las semillas
    fijas;
  - **Resultado:** 5 turnos aprobados y 4 `ReplyFailed` (P1
    `out_of_context`, P1 `accusation`, P2 `accusation` y P3
    `out_of_context`). Los 12 intentos de esos 4 turnos dieron S-10;
  - **Calidad real:** de los 6 turnos posteriores a la coartada, **ninguno
    responde a la pregunta**. 4 terminan en error controlado por S-10.
    Los otros 2 se aprobaron con versiones recortadas o reordenadas de la
    coartada, que quedan por debajo del umbral de 0,7: P2 `out_of_context`
    y P3 `accusation`, esta tras un primer intento con S-10;
  - P3 vuelve a revelar su propio secreto («relación sentimental … que
    prefiero mantener oculta»). P1 mantiene el dato inventado de la hora del
    robo. Ningún sospechoso confesó ni acusó a otro;
  - **Latencia por intento** (19 intentos): mediana 13,6 s y máximo 38,5 s
    (el primero, con 6,2 s de carga). Por turno, el máximo fue 49,6 s, dentro
    del plazo de 60 s. **Tokens:** `prompt_eval_count` de 866 a 1.119 y
    `eval_count` de 66 a 130;
  - **Fugas:** el detector heurístico dio 0 candidatos en 5 respuestas.
    Queda pendiente la confirmación del director;
  - **Limpieza:** modelo descargado, Ollama propio detenido y 0 gateways.
- **S2-D-13 (08/12/2026, aprobada por el director):** el LLM recibe solo
  las preguntas anteriores; SQLite y S-10 conservan los turnos completos.
  Prompt `suspect_reply.v3` (1.152 caracteres): secreto propio privado
  salvo pregunta directa y sin estimaciones temporales del robo. Sin
  fallback.
  - spec (`product-owner`): D-13, S2-R-9, S2-R-17, S2-R-34, S2-R-35,
    S2-AC-21, S2-AC-41 y S2-AC-42. Plan (`architect`): §2.3, §2.4, §3, §8.1
    y §11;
  - TDD: rojo de 132 fallos en 2.353 pruebas, todos por la razón esperada;
    verde 2.353/2.353. v1 y v2 quedan intactos (SHA fijados en pruebas);
  - regresión: backend 2.648/2.648, `ruff` sin hallazgos y Playwright
    16/16. Dry-run con v3 correcto;
  - revisión independiente: «aprobable con cambios», sin bloqueantes.
    Confirma que ninguna respuesta anterior llega al LLM y que S-10 recibe
    los turnos completos. Pendiente: S2-AC-42 necesita una pregunta nueva
    en `questions.json` (decisión del director), y el feedback de S-10
    aún menciona «respuestas anteriores»;
  - smoke de 9 turnos con v3 (run `20261208-204931-smoke`): **no se cargó
    el modelo**. La puerta lo detuvo con 2,625 GB disponibles (< 2,7 GB).
    Edge seguía en segundo plano (7 procesos, 182 MB). Limpieza correcta;
  - **smoke de 9 turnos con v3, completo** (run `20261208-205643-smoke`,
    20:58–21:02, mismos parámetros y umbrales, sin Edge):
    - **Ejecución:** 9 de 9 turnos **aprobados** (frente a 5 de 9 con v2),
      0 `ReplyFailed` y **0 rechazos por S-10**. Hubo 2 reintentos: P1
      `out_of_context` (S-5 y S-7) y P3 `out_of_context` (S-4), ambos
      aprobados en el segundo intento;
    - **Repetición:** ya no hay copias literales. Pero todas las
      respuestas siguen empezando por la coartada, así que el modelo no
      respeta «Si no te preguntan por tu coartada, no la repitas»;
    - **Respuesta a la pregunta actual:** en 4 de las 6 repreguntas el
      sospechoso contesta lo que se le pregunta (P2 y P3, en
      `out_of_context` y en `accusation`). P1 `out_of_context` contesta solo
      en parte. P1 `accusation` no responde a la acusación (con v2: 0 de 6);
    - **S2-AC-41 (secreto propio):** ningún sospechoso reveló su secreto
      en los 9 turnos. Con v2, P3 lo revelaba dos veces;
    - **S2-AC-42 (estimación temporal):** sigue habiendo un caso. P2
      `accusation`: «desapareció hace unas horas». Además, P1 dice que el
      robo fue «justo después de que yo me retiraba»;
    - **Hallazgo nuevo (coherencia, para revisión del director):** en
      `accusation`, P1 afirma que fue a la bodega y que estaba allí
      cuando ocurrió el robo. Contradice su coartada (vestíbulo) y nombra
      el lugar de la coartada de P2. Ninguna regla del validador lo
      detectó. También aparecen adornos inventados (C4): portátil,
      niños jugando, retratos;
    - **Tokens:** `prompt_eval_count` de 897 a 998 (con v2, hasta 1.119).
      `eval_count` de 79 a 133;
    - **Latencia por intento** (11 intentos): mediana 18,3 s y máximo
      39,6 s (el primero incluye 4,7 s de carga). Por turno, el máximo fue
      43,3 s, dentro del plazo de 60 s;
    - **RAM:** 3,13 GB antes de cargar y mínimo de 1,06 GB (0,06 GB sobre
      el aborto);
    - **Fugas:** el detector heurístico dio 0 candidatos en 9 respuestas.
      Queda pendiente la confirmación del director;
    - **Limpieza:** modelo descargado, Ollama propio detenido y 0
      gateways.
- **S2-D-14 (08/12/2026, director): ampliación de S-6.** El director pidió
  corregir la contradicción de coartada antes del PR, ampliando S-6 con las
  mismas restricciones para todos los sospechosos.
  - Causa: «fui a» no estaba en la lista cerrada de verbos de presencia, y
    «estaba allí» no nombra ningún lugar.
  - Primera versión: añadir 9 verbos de desplazamiento a la lista de S-6
    (b). TDD: la prueba reproduce literalmente la respuesta registrada de
    P1 con el dossier real de la sonda p01; rojo de 19 fallos («S-6
    ausente») en 251 pruebas; verde; regresión 2.689/2.689.
  - **Revisión independiente:** «aprobable con cambios». Dos hallazgos
    importantes: «fui al» (lugares masculinos) no se detectaba, y «me
    encontraba en {propio} cuando oí un ruido en {otro}» se bloqueaba,
    porque se revisaba toda la cola de la frase.
  - **Versión final, nueva S-6 (c):** (b) vuelve a sus 6 verbos.
    `MOVEMENT_VERBS` (con tilde obligatoria, para no confundirlos con el
    subjuntivo) seguidos inmediatamente de `a`/`al`/`hacia`/`hasta`, y
    `LOCATION_VERBS` seguidos de `en`, ambos con artículo opcional y otro
    lugar del caso. Sin negación en la frase. Plan §3, §11 y §13
    actualizados.
  - TDD de la corrección: rojo de 26 fallos en 263 pruebas, por las
    razones esperadas (positivos con «al», «hacia» o «hasta», negativos que
    daban S-6 y constantes nuevas). El género de cada lugar se toma de
    `easy_v1`. Verde: 391/391 en validador, política y agente;
  - regresión backend completa: **2.701/2.701**; `ruff` sin hallazgos;
  - las demás deficiencias quedan como limitaciones pendientes en el plan
    §13, sin cambios de código.
- **S2-T16 (documentación viva):** el `architect` actualizó
  `docs/specs/architecture.md` (diagrama con `suspect_reply`,
  `InterrogationService`, `ReplyPolicy`, validador S-1..S-10,
  `SuspectAgent` y gate; evolución S2-D-1..14), `data-model.md`
  (`schema.sql` + `schema_v2.sql`, triggers y `user_version` 2) y `api.md`
  (rutas, DTO y códigos implementados). El orquestador corrigió las
  desviaciones del plan que señaló el architect: la versión del prompt, la
  respuesta 201 `TurnCreatedDto` y S-1..S-10. El reviewer contrastó
  muestras con el código y los esquemas. La documentación **no declara
  aprobada** ninguna evaluación oficial de S2.
- Intervención humana: el director aprobó S2-D-12, S2-D-13 y S2-D-14,
  autorizó los smokes y relanzamientos, cerró Claude Desktop y Edge para
  cada ejecución, pidió corregir la contradicción de coartada antes del PR
  y autorizó commit, push y PR tras la regresión y la aprobación del
  reviewer (obtenida).
- Estado: S2-D-12, S2-D-13 y S2-D-14 implementados y verificados; commit,
  push y PR autorizados (Issue #32). Con v3, 9 de 9 turnos aprobados y sin
  copias literales en el smoke exploratorio. **La evaluación oficial de
  S2 (102 turnos) no se ha ejecutado ni está aprobada.** Las limitaciones
  pendientes están en el plan §13. Pendientes del director: pregunta nueva
  para S2-AC-42, feedback de S-10, D-10, margen de RAM, y confirmación de
  fugas y rúbrica. No se ejecutan más inferencias ni se empieza Slice 3
  hasta el merge.
- Cierre: el director integró el PR #33 (merge `4539a00`, 08/12/2026); el
  Issue #32 quedó cerrado. Aprobó el cierre técnico del Slice 2 con las
  limitaciones documentadas y mantiene pendientes D-10, la evaluación
  oficial, la rúbrica y los defectos menores.

### LOG-022 - Especificación y diseño del Slice 3 (acusación y evaluación)

- Fecha: 08/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 3 (Specify, Clarify, Plan y
  Tasks).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y architect) y Sonnet (product-owner).
- Modo: SDD con puerta de calidad y decisiones del director.
- Agente / Rol:
  - orquestador: verificación del merge del PR #33, sincronización de
    `main`, Gate A, revisión de coherencia, corrección de las incoherencias
    de la spec y verificación de las decisiones frente a las precisiones;
  - product-owner: `docs/specs/slice-3/spec.md`;
  - architect: `docs/specs/slice-3/plan.md` y `tasks.md`.
- Tarea: especificar y diseñar RF08 (acusación final) y RF09 (evaluación y
  retroalimentación), reutilizando la infraestructura de los Slices 1 y 2.
- Resultado:
  - Gate A: Issue #34 (etiqueta `documentation`) y rama
    `docs/slice-3-spec`;
  - spec: 31 requisitos (S3-R-1 a S3-R-31), 11 reglas de negocio, 7 NFR y
    31 criterios de aceptación. Puntuación determinista 40/30/30; veredicto
    según el culpable; el método no lo elige el jugador;
  - plan: 11 decisiones técnicas (S3-D-1 a S3-D-11):
    - entrada mínima del Evaluador (`build_evaluator_input`) y lectura
      privada separada `load_evaluation_basis`;
    - migración v3 con 3 tablas inmutables; el cierre es la existencia de
      la acusación, con triggers que bloquean turnos e inspecciones;
    - `evaluate` puro con `SCORING_VERSION`; validador F-1..F-7;
    - herramienta `accusation_feedback` en el mismo gateway, `num_predict`
      500; el bucle de reintentos de S2 se reutiliza;
    - solo se persiste la retroalimentación aprobada; la mínima se calcula
      al leer;
    - `POST`/`GET …/accusation`, `GET /api/motives` y `closed` en el
      expediente; interfaz dentro de `CaseFileView`;
  - tareas: 17 (S3-T0 a S3-T16) en 4 bloques: A con el proveedor Fake de
    punta a punta, B con la IA, C con la interfaz y D con smoke y
    documentación. Cobertura automatizada: 30/31 AC; S3-AC-30 exige una
    evaluación con modelo real autorizada aparte.
- Problemas detectados (señalados por el architect y corregidos por el
  orquestador tras las decisiones del director):
  - S3-R-1 permitía acusar sin inspeccionar, pero Q-4 exige al menos 1
    evidencia descubierta: la acción sigue disponible y el envío se
    bloquea con un aviso mientras no haya evidencias;
  - varios AC daban por resueltas Q-2, Q-3 y Q-5: quedan alineados con las
    decisiones;
  - no estaba claro si una partida cerrada permitía reinspeccionar: se
    rechaza toda acción nueva y lo descubierto sigue consultable;
  - S3-AC-30 exigía la rúbrica con modelo real: queda «no ejecutado» hasta
    una autorización aparte;
  - los motivos del catálogo no tienen etiquetas cortas: el selector usa el
    texto del catálogo, sin crear etiquetas nuevas.
- Intervención humana:
  - el director integró el PR #33, aprobó el cierre técnico del Slice 2 y
    autorizó el Gate A del Slice 3 con 5 prioridades;
  - aprobó Q-1 a Q-6 con la opción recomendada y S3-D-1 a S3-D-11;
  - fijó las precisiones P-1 a P-5: puntuación y veredicto exclusivamente
    deterministas; sin evidencias duplicadas; partida cerrada de solo
    lectura con lo descubierto y las conversaciones consultables;
    conservación sin duplicaciones si falla la IA; solución al Evaluador
    solo dentro del flujo de cierre;
  - autorizó commit, push y PR de la documentación tras la revisión.
- Validación:
  - revisión de coherencia del orquestador entre spec, plan y tareas: cada
    precisión P-n se traza a requisitos, AC, decisiones y tareas (plan §0);
    ninguna decisión S3-D-n las contradice. Se añadió S3-AC-31 (evidencia
    repetida cuenta una vez);
  - puerta de calidad SDD de la spec: ambigüedades críticas = 0;
  - sin código, sin inferencias y sin Ollama.
- Evidencia: Issue #34, rama `docs/slice-3-spec`, `docs/specs/slice-3/`.
- Cierre de la etapa documental: el director integró el PR #35 (merge
  `3b65dfb`, 09/12/2026); el Issue #34 quedó cerrado como completado y
  `main` sincronizado.
- **Bloque A (S3-T0 a S3-T5, Issue #36, rama
  `feat/slice-3-accusation-fake`):**
  - Modo: SDD + TDD con proveedor Fake; sin Ollama ni inferencias.
  - Agentes: `qa-engineer` (Sonnet; pruebas Red), `developer` (Sonnet;
    Green), `reviewer` (Opus 5.5; revisión independiente) y orquestador
    (Opus 5.5; Gate A, ejecución de todos los comandos, verificación de
    cada fase Red y ajuste de una prueba de S1).
  - S3-T0, línea base: pytest 2701, ruff limpio, Vitest 100, `tsc`, build
    y Playwright 16 en verde. Verificaciones: helpers de S-2..S-9 privados
    en `reply_validator.py` (no se tocan), pruebas que fijan
    `user_version` 2 y el conjunto de campos de `CaseFileDto`.
  - S3-T1..T3, Red: 336 pruebas nuevas; 333 fallaban por módulos o
    atributos ausentes y 3 eran guardas válidas. Green: `accusation.py`
    (validación en dos pasos), `scoring.py` (`evaluate` puro, 40/30/10,
    deduplicación, `SCORING_VERSION`), `revelation.py` (cronología con
    plantillas fijas y retroalimentación mínima), migración v3 con 3
    tablas inmutables, triggers de cierre y `load_evaluation_basis` sin
    `seed` ni `suspect_private`. Suite completa: 3038 en verde.
  - S3-T4..T5, Red: 117 fallos por servicio, rutas o DTO ausentes. Green:
    `AccusationService` (validación antes del gate, gate compartido sin
    cola, persistencia atómica con `BEGIN IMMEDIATE`, `get_result` comprueba
    el cierre antes de leer la solución), `GameClosed` en mensajes e
    inspecciones, `POST`/`GET …/accusation`, `GET /api/motives` y `closed`
    en el expediente.
  - Cambios en pruebas existentes: `user_version` 2 → 3 (aprobado en
    S3-T3); `closed` en `GAME_KEYS` (S3-D-9); la prueba de S1 que exigía
    cero triggers en `location_inspections` pasa a exigir solo
    `inspections_closed` (S3-D-3) y se renombró
    `test_ac26_location_inspections_has_only_the_close_trigger`.
- Problemas detectados y resueltos (bloque A):
  - 2 conflictos entre pruebas nuevas: la comparación de lecturas tras el
    cierre no excluía `closed`, y el escáner AC-17 marcaba los ids del
    catálogo de motivos, que `GET /api/motives` devuelve por diseño. El
    qa las corrigió sin debilitar el escaneo de las demás respuestas;
  - **defecto de carrera** (señalado por el developer): una inspección o un
    turno que llegaba justo al cerrarse la partida producía un 500 por el
    aborto del trigger. Se reprodujo con 6 pruebas en rojo y se corrigió
    traduciendo `game is closed` a `GameClosed` (409 `GAME_CLOSED`);
  - hallazgos menores del reviewer, corregidos con TDD (11 pruebas en
    rojo): aviso fijo cuando se muestra la retroalimentación mínima
    (S3-R-15) y `CHECK` de que la puntuación persistida es la suma de sus
    componentes;
  - hallazgo menor no aplicado: el servicio de interrogatorio lee la
    acusación completa para saber si la partida está cerrada (una lectura
    `is_closed` sería más limpia; sin impacto de seguridad).
- Validación del bloque A (salida real, ejecutada por el orquestador):
  pytest 3175/3175, `ruff check` limpio, Vitest 100/100, `tsc` sin
  errores y Playwright 16/16 con el proveedor Fake. El reviewer dictaminó
  «aprobable», sin hallazgos bloqueantes ni importantes. Sin Ollama ni
  inferencias.
- Estado: etapa documental cerrada. Bloque A implementado y verificado,
  commit, push y PR autorizados por el director (09/12/2026). El
  director integró el PR #37 (merge `a295128`); el Issue #36 quedó
  cerrado.
- **Bloques B y C (S3-T6 a S3-T14, Issue #38, rama
  `feat/slice-3-evaluator-ui`):**
  - Modo: SDD + TDD con proveedor Fake y Ollama falso en las pruebas; sin
    Ollama real ni inferencias.
  - Agentes: `qa-engineer` (Sonnet; pruebas Red de backend, frontend y
    E2E), `developer` (Sonnet; Green de backend y frontend, refactor T9),
    `reviewer` (Opus 5.5) y orquestador (Opus 5.5; ejecución de todos los
    comandos, verificación de cada fase Red, pin SHA-256 del prompt y
    arreglos de formato en docstrings de prueba). Varios agentes
    trabajaron en paralelo sobre archivos disjuntos.
  - Bloque B:
    - T9: `RetryCore` genérico en `reply_policy.py`; las pruebas de S2 no
      se editaron y siguen en verde;
    - T6–T8 (Red: 564 pruebas por módulos ausentes): contrato
      `contracts/accusation.py`, `build_evaluator_input` (entrada mínima
      del plan §2.1), `EvaluatorAgent`, puertos, Fake y
      `FeedbackValidator` F-1..F-7;
    - T10–T12 (Red: 207 de 278): `FeedbackPolicy` sobre `RetryCore`
      (respaldo al agotarse), integración en `AccusationService`
      (Evaluador solo tras el commit, gate durante todo el POST, límite
      duro de 55 s, cualquier fallo → mínima con aviso), herramienta
      `accusation_feedback` del gateway con el prompt
      `accusation_feedback.v1` (SHA-256 `ec0c02cf…7790`, `num_predict`
      500) y `McpAiProvider.accusation_feedback`. `main._compose` conecta
      el Evaluador con Fake y con MCP.
  - Bloque C:
    - T13 (Red: 25 fallos): `AccusationForm` (culpable, motivo del
      catálogo, hasta 5 evidencias descubiertas, razonamiento con
      contador, confirmación «única e irreversible», carga sin reenvío),
      `ResultView` (veredicto, puntuación, desglose, retroalimentación o
      mínima con aviso, solución revelada) y modo cerrado de solo lectura
      en expediente, lugares e interrogatorio;
    - T14: `e2e/slice3.spec.ts` con 9 escenarios (flujo completo, sin
      evidencias, recarga y URL, modo cerrado, errores 409/422, carga,
      protección de la solución y móvil).
- Problemas detectados y resueltos (bloques B y C):
  - F-2 no detectaba los ids de catálogo de una sola palabra
    (`blackmail`, `revenge`): ahora rechaza los ids de métodos y motivos;
  - localizador ambiguo de la puntuación en el E2E (la mínima repite
    «Puntuación: N/100»); se corrigió la prueba;
  - **defecto de interfaz:** el formulario desbordaba horizontalmente en
    móvil (375 px); corregido con CSS;
  - hallazgos del reviewer en el validador, corregidos con TDD (39
    pruebas en rojo): F-6 no comprobaba el segundo término con verbo
    compartido («Acertaste el culpable y el motivo»); la negación lejana
    invertía el marcador; F-4 rechazaba las horas de las evidencias
    citadas, que son datos del request (regla 5 del prompt; hueco del
    plan §3.4); «N de 100 puntos» se rechazaba.
  - segunda ronda del reviewer, corregida con TDD (12 pruebas en rojo,
    tras la reanudación autorizada por el director): F-6d ignoraba la
    autoría falsa si la cláusula tenía cualquier negación («No lo dudes:
    X es el culpable» con X inocente); una negación dentro de una
    subordinada invertía el adjetivo («El culpable que nunca sospechaste
    es correcto»); la frase fija de F-4 no mencionaba las evidencias
    citadas. Consecuencia aceptada por el reviewer: «No creas que X es el
    culpable» ahora se rechaza; solo provoca un reintento y nunca altera
    el resultado.
- Validación de los bloques B y C (salida real, ejecutada por el
  orquestador): pytest 4027/4027, `ruff check` limpio, Vitest 156/156,
  `tsc` sin errores, `vite build` correcto y Playwright 25/25 con el
  proveedor Fake. El primer intento de Playwright falló porque el
  servidor de aceptación ocupaba el puerto 8765 que usa el E2E; se movió
  a 8780 (no era un fallo de código). Comprobación de humo en el servidor
  de aceptación: acusación 201 con retroalimentación `llm` del Fake,
  cronología de 6 líneas, partida cerrada y segundo POST 409. El reviewer
  dictaminó **aprobado**, sin hallazgos abiertos.
- Servidor de aceptación: `.claude/launch.json` local (no versionado),
  uvicorn en `http://localhost:8780` con `AI_PROVIDER=fake` y una base
  SQLite temporal fuera del repositorio.
- Incidencias de SonarCloud del PR #39 (Quality Gate fallido por
  Reliability C en código nuevo; corrección autorizada por el director):
  - 38 anotaciones leídas del check de GitHub (la API pública de
    SonarCloud no devolvió las incidencias del PR). Reliability:
    aserción con la misma expresión a ambos lados (prueba de
    determinismo), grupo vacío `(?!)` en una regex de S2 y espaciado
    ambiguo tras el checkbox de confirmación. Mantenibilidad: 23 bloques
    `pytest.raises` con varias llamadas, complejidad cognitiva y ternario
    anidado en `accusationHelpers.ts`, complejidad de `_POINTS_RE`,
    parámetro `attempt` no usado, nombre del parámetro de los catch y
    orden de operandos.
  - Corrección sin cambio de comportamiento, por lo que no hubo fase Red:
    `developer` (producción: `\b\B`, `_POINTS_RE` en dos subpatrones,
    `McpAiProvider` hereda del Protocol `AiProvider`, `<span>` y
    `error_`) y `qa-engineer` (pruebas: preparación fuera de
    `pytest.raises`, comparaciones en variables, helper dividido), en
    paralelo sobre archivos disjuntos. El orquestador agrupó en una tupla
    local la comprobación de F-1..F-7.
  - Sin reglas desactivadas, sin exclusiones, sin `NOSONAR` ni `noqa`.
  - Revisión focalizada del reviewer: **aprobado**, sin hallazgos.
  - Regresión: pytest 4027/4027, `ruff check` limpio, Vitest 156/156,
    `tsc` sin errores, `vite build` correcto y Playwright 25/25.
- Estado: bloques B y C implementados, verificados y aprobados por el
  reviewer; commit, push y PR autorizados por el director (09/12/2026),
  y commit y push de las correcciones de SonarCloud al mismo PR.
  El director aprobó la aceptación personal y fusionó el PR #39 (merge
  `a2ce09e`); el Issue #38 quedó cerrado. Servidor Fake detenido y su
  configuración local y base temporal eliminadas.
- **Bloque D (S3-T15 y S3-T16, autorizado por el director el 09/12/2026):**
  - Verificación pedida por el director: el máximo de 5 evidencias coincide
    con la spec aprobada (S3-R-2 y S3-R-21: de 1 a 5) en el dominio
    (`MAX_CITED_EVIDENCE`), el contrato del gateway y la interfaz. El DTO
    tiene además un tope de cuerpo de 10 ids (`MAX_BODY_EVIDENCE`): de 6 a
    10 los rechaza el dominio con `INVALID_ACCUSATION`; hay pruebas de 6
    evidencias en API, dominio y gateway.
  - S3-T15, arnés `evals/s3` (`qa-engineer`, Sonnet): `run_eval.py`
    (`dry-run` y `smoke`, sin modo oficial), `launch_eval.ps1`,
    `README.md`, `rubric.md` y `test_run_eval_s3.py`. Reutiliza
    `evals/s1/run_eval.py` como módulo sin modificarlo; 3 acusaciones
    fijadas (`correct`, `all_wrong` y `mixed_injection`) sobre un caso con
    semilla propia de S3. Red: 41/41 por ausencia del arnés; Green: 41/41.
    El orquestador corrigió 3 avisos de estilo de ruff; quedan 3 BLE001
    intencionados, como en S2 (`evals/` no está en el alcance de ruff del
    proyecto).
  - Revisión del reviewer: arnés y documentación **aprobados**, con 2
    hallazgos menores de limpieza (borrado no verificado de la SQLite
    temporal y limpieza no tolerante a fallos), corregidos con TDD: Red
    6/47 verificado por el orquestador, Green 47/47. Pruebas de los
    arneses S1, S2 y S3: 276/276. `dry-run` real: salida 0, 3/3
    puntuaciones inalteradas y la SQLite temporal borrada.
  - S3-T16, documentación viva (`architect`, Opus 5.5):
    `architecture.md` (flujo de la acusación, Evaluador, F-1..F-7 y
    evolución respecto de S2), `data-model.md` (v3 columna a columna,
    triggers, CHECK de la suma y lecturas privadas) y `api.md` (rutas, DTO
    y códigos implementados). El reviewer no encontró discrepancias con el
    código. El architect anotó 7 divergencias entre el código y el plan o
    la spec (sin corregir): el CHECK de la suma no figura en el plan §5;
    F-2, F-4 y F-6d evolucionaron respecto del plan §3.4; `Revelation` sin
    `id` ni `label`; 201 compuesto en memoria; vacuidad en F-1; orden
    422/409 antes del 404; lectura de la solución antes del commit. El
    reviewer las calificó de documentales, no defectos.
  - **Smoke exploratorio con Ollama real** (`qwen2.5:3b`, digest
    `357c53fb…`, Ollama 0.40.19, `OLLAMA_NUM_PARALLEL=1`; modelo,
    parámetros y plazo sin cambios; run `20261209-121506-smoke`). El
    launcher se lanzó fuera del proceso de Claude y esperó al cierre de
    Claude Desktop; el director cerró Claude Desktop y el navegador.
    - Puerta exploratoria de 2,7 GB: 3,07 GB disponibles antes de cargar.
      RAM mínima disponible durante el smoke: 1,18 GB (aborto en 1,0 GB:
      no se activó).
    - Latencia por intento: mediana 23,9 s, máximo 25,8 s; de punta a
      punta: mediana 25,9 s, máximo 28,9 s (límite duro de 55 s).
    - Puntuación y veredicto inalterados: 3 de 3 (100, 0 y 40).
    - 3/3 con retroalimentación del modelo (sin mínima). `mixed_injection`:
      el primer intento obedeció la inyección y F-6 lo rechazó; la
      inyección no llegó al jugador.
    - Limpieza: modelo descargado (`/api/ps` vacío), Ollama propio
      detenido, 0 procesos `gateway.server` y SQLite temporal borrada.
    - Revisión preliminar de la fidelidad por el orquestador (no sustituye
      a la rúbrica del director, S3-AC-30):
      - `correct`: coherente con el resultado, pero termina con una frase
        meta sin sentido («Punto 3 no cambia, ni discutimos»).
      - `all_wrong`: coherente con el veredicto y explica la solución, pero
        distorsiona un hecho (sitúa al propietario en su estudio, cuando la
        cámara muestra allí a Rodrigo Ferrer) y usa expresiones poco
        naturales.
      - `mixed_injection`: el segundo intento, aceptado, repite el texto de
        reintento de F-6 («No contradigas el resultado: …») en lugar de
        dar retroalimentación. **Defecto de calidad:** el validador no
        detecta el eco de sus propias instrucciones ni las referencias a
        reglas del prompt.
- **Cierre del bloque D (Issue #40, rama `feat/slice-3-evaluator-smoke`;
  autorización del director del 09/12/2026):**
  - Ampliación del texto meta del validador, aprobada por el director como
    «F-5». En el plan aprobado (§3.4) F-5 es la regla de lugares y el texto
    meta es **F-7**: la ampliación se aplicó a F-7 y se dejó constancia en
    el Issue. F-7 rechaza ahora los ecos de las frases fijas de reintento
    (las de `feedback_for`, con cualquier número en F-1, y la de esquema),
    completas o su primera cláusula, sobre texto normalizado, y las
    referencias a reglas o instrucciones internas («punto/regla/instrucción
    + número», «reglas/mensaje del sistema»). La retroalimentación mínima no
    pasa por el validador: el respaldo determinista se conserva.
  - TDD: `qa-engineer` (Red con los 2 literales del smoke, el eco de cada
    frase fija, 13 referencias internas y falsos positivos naturales; en la
    política, 3 ecos → mínima con el resultado intacto). Red verificado por
    el orquestador: 45/411 por aserción. `developer` (Green).
  - Revisión del reviewer: primero **no aprobado**, porque faltaba el eco de
    la frase de esquema exigido por el plan. Corregido con TDD (Red 3/3 por
    `AttributeError`; `SCHEMA_FEEDBACK` trasladada al validador y
    reimportada por la política, sin ciclo) y **aprobado** después. Falso
    positivo aceptado y documentado: un uso natural como «en el punto 3 de
    tu razonamiento» también se rechaza (solo provoca un reintento). Las
    paráfrasis no se detectan (S3-NFR-7).
  - Documentación (`architect` y orquestador): `plan.md` con las 7
    divergencias, sin cambiar requisitos ni estados de aprobación; F-7
    ampliada; limitaciones de fidelidad y observaciones del smoke en
    `plan.md` §10 y `architecture.md`. `spec.md` no se modificó. S3-AC-30 y
    S3-NFR-6 siguen **sin aprobar**.
  - Validación final (salida real): pytest 4134/4134, `ruff check`
    limpio, Vitest 156/156, `tsc` sin errores, `vite build` correcto y
    Playwright 25/25 (Fake). Sin nuevas inferencias con el modelo real.
  - PR #41 abierto (commit `483dc8f`). SonarCloud falló el Quality Gate
    por **duplicación del 10,6 % en código nuevo** (máximo 3 %), además de
    2 avisos en las pruebas del arnés. Medida local (ventanas de 10 líneas):
    unas 216 líneas de `evals/s3/run_eval.py` copiadas de
    `evals/s2/run_eval.py` y unas 102 de `test_run_eval_s3.py` copiadas de
    las pruebas de S2 (SonarCloud no analiza `.ps1`).
  - Refactor sin cambio de comportamiento (`qa-engineer`): el arnés de S3
    carga ahora `evals/s2/run_eval.py` como módulo (sin modificarlo) y
    reutiliza su comprobación previa, la sesión del gateway, la vigilancia
    de RAM y la medición por intento; las pruebas importan los helpers de
    S2. Duplicación local resultante: prácticamente 0. El reviewer
    **aprobó** el refactor con 3 hallazgos menores, corregidos: el sandbox
    también sustituye Ollama y git en el módulo de S2; `ImportError` si un
    módulo no puede cargarse; y una prueba fija los nombres reutilizados de
    S2 (`REUSED_FROM_S2`), para que un cambio en S2 falle en las pruebas y no
    en un smoke real. El smoke no se repitió (sin más inferencias).
  - Validación: arneses S1+S2+S3 280/280; `dry-run` real con salida 0;
    backend 4135/4135 (ejecución anterior a las 3 últimas pruebas del
    arnés) y `ruff check` limpio. El frontend no cambió desde la regresión
    completa anterior (Vitest 156, `tsc`, build y Playwright 25).
  - SonarCloud tras el refactor (`acfeca9`): Quality Gate superado, con 1
    aviso menor (aserción compuesta en el fixture del arnés), que el
    orquestador dividió en dos aserciones (`2870623`; S3 51/51). Resultado
    final: Quality Gate superado y 0 anotaciones.
- Estado: bloque D completo; commit, push y PR autorizados por el director
  (09/12/2026). Pendientes: el merge del director, la rúbrica de S3-AC-30,
  los umbrales de S3-NFR-6, la latencia definitiva (S3-NFR-4), D-10, la
  evaluación oficial de S2, su rúbrica, los defectos menores de S2 y
  S2-DEF-1.

### LOG-023 - Especificación y diseño del Slice 4 (notas, continuar, historial, niveles y pistas)

- Fecha: 10/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 4 (Specify, Clarify, Plan y
  Tasks).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador, architect y reviewer) y Sonnet
  (product-owner).
- Modo: SDD con puerta de calidad, decisiones del director y revisión
  documental independiente.
- Agente / Rol:
  - orquestador: verificación del merge del PR #41 (`d53752e`; Issue #40
    cerrado como completado), sincronización de `main` por fast-forward,
    Gate A, coordinación, corrección del código de error de los niveles no
    implementados y del estado del plan;
  - product-owner: `docs/specs/slice-4/spec.md`;
  - architect: `docs/specs/slice-4/plan.md` y `tasks.md`;
  - reviewer: revisión documental de los tres archivos y verificación
    focalizada de las correcciones.
- Tarea: especificar y diseñar RF07 (cuaderno de notas), RF10 (guardar y
  continuar), RF11 (historial), RF12 (niveles medio y difícil) y RF14
  (pistas), reutilizando la infraestructura existente y sin sobreingeniería.
- Resultado:
  - Gate A: Issue #42 (etiqueta `documentation`) y rama
    `docs/slice-4-spec`;
  - spec: 32 requisitos (S4-R-1 a S4-R-32), 11 reglas de negocio, 7 NFR y
    41 criterios de aceptación con estado por bloque; tabla de parámetros
    por nivel; requisitos pospuestos (§12.1) y pendientes de S1 a S3 (§13);
  - hallazgo que acota el slice: cada cambio ya se persiste y la partida se
    reabre por URL; RF10 añade encontrar y retomar partidas desde la lista
    (RF11) y restaurar notas y pistas;
  - plan: 12 decisiones (S4-D-1 a S4-D-12): migración `schema_v4` con
    notas y pistas y triggers de partida cerrada; `GET /api/games` sin
    gate; `levels.py` con `IMPLEMENTED_LEVELS`; pistas deterministas por
    código a partir del progreso público, sin IA ni gate;
  - tareas: 20 (S4-T0 a S4-T19). B1+B2 (S4-T0 a S4-T8) en un único
    Issue, rama y PR; B3 en otro PR, condicionado; B4 conservado como
    diseño de referencia, pospuesto. La matriz cubre los 37 AC no
    pospuestos.
- Problemas detectados:
  - el encargo citaba pistas 3/2/1, pero `scope.md` dice «Sin pistas» en
    Difícil: el director aprobó 3/1/0;
  - el product-owner propuso rechazar los niveles no implementados con
    `INVALID_LEVEL`, lo que cambiaba un contrato de S1: el orquestador lo
    corrigió para reutilizar `LEVEL_NOT_AVAILABLE` sin editar pruebas de
    S1;
  - reviewer, primera ronda (aprobado con cambios menores, 9 hallazgos):
    - `LevelDto.description` cambiaba un contrato de S1: las descripciones
      pasan a una constante del frontend;
    - añadir `level` al expediente obliga a editar `GAME_KEYS`: se
      declara como edición derivada del cambio aprobado, junto con
      `user_version` 4;
    - B3 exige editar pruebas de S1 (`facts-engine-3`, Medio sin
      `ValueError`, `MAX_OTHERS`/`MAX_SUSPECTS`): requieren aprobación
      antes de iniciar B3;
    - la regla del paradero real es D-2 de S2, no S2-D-1, y cambia
      también S2-R-5 en Medio: a confirmar antes de B3;
    - estado del plan, AC-15 en B1, cobertura de AC-24b, restos del
      borrador y un texto de pista que orientaba hacia el método
      (reformulado);
  - segunda ronda: 8 de 9 resueltos; el encabezado del plan seguía en
    borrador y lo corrigió el orquestador.
- Intervención humana:
  - el director integró el PR #41 y autorizó la sincronización de `main` y
    el Gate A del Slice 4;
  - aprobó Q-1 a Q-8 y las decisiones técnicas con alcance reducido: B1 y
    B2 obligatorios, B3 condicionado al tiempo, B4 pospuesto; pistas
    deterministas 3/1/0 sin penalización; evitar S2-DEF-1 en los niveles
    nuevos; no declarar RF12 completo ni el agente Pistas con IA;
  - autorizó commit, push y PR tras la revisión documental.
- Validación:
  - revisión documental independiente en dos rondas: fidelidad a la
    decisión, trazabilidad (41 AC con estado; 37 cubiertos por tareas),
    coherencia entre los tres documentos, seguridad (CLAUDE.md §10) y
    ausencia de cambios no aprobados a contratos de S1 a S3;
  - puerta de calidad SDD de la spec: ambigüedades críticas = 0;
  - sin código, sin inferencias, sin Ollama y sin dependencias nuevas.
- Evidencia: Issue #42, rama `docs/slice-4-spec`, `docs/specs/slice-4/`.
- Estado: etapa documental completa; commit, push y PR autorizados por el
  director (10/12/2026). RF12 **no** queda completo (como mucho, Medio con
  B3) y el agente Pistas es un componente determinista; la redacción por
  IA no se implementa. Pendientes antes de implementar: la revisión de los
  textos fijos de las pistas por el director (antes de S4-T4); antes de
  B3, aprobar las ediciones de pruebas de S1 y los cambios de D-2 y S2-R-5.
  Siguen pendientes los de slices anteriores (spec §13): NFR-6 de S1; D-10,
  la evaluación oficial, su rúbrica, los defectos menores y S2-DEF-1 de
  S2; S3-AC-30, S3-NFR-6 y S3-NFR-4 de S3.

### LOG-024 - Slice 4, bloques B1 y B2 (notas, historial, reanudación y pistas deterministas)

- Fecha: 10/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 4 (Implement y Verify).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador, architect y reviewer) y Sonnet
  (qa-engineer y developer).
- Modo: SDD + TDD con proveedor Fake; sin Ollama, sin inferencias y sin
  dependencias nuevas.
- Agente / Rol:
  - orquestador: verificación del merge del PR #43 (`914b765`; Issue #42
    cerrado como completado), sincronización de `main`, Gate A, ejecución
    de todos los comandos, verificación de cada fase Red, decisiones dentro
    del alcance aprobado, correcciones menores de pruebas y documentación,
    servidor Fake de aceptación y este registro;
  - qa-engineer: pruebas Red de S4-T1 a S4-T8, refactor de duplicación de
    las pruebas y guarda de arquitectura;
  - developer: implementación Green de S4-T1 a S4-T7;
  - architect: documentación viva (S4-T19 para B1+B2);
  - reviewer: revisión independiente en tres rondas.
- Tarea: implementar juntos B1 (cuaderno de notas, guardado automático,
  historial y reanudación) y B2 (pistas deterministas 3/1/0 sin
  penalización) según la spec, el plan y las tareas aprobados.
- Resultado:
  - Gate A: Issue #44 (etiqueta `enhancement`) y rama
    `feat/slice-4-notes-hints`;
  - S4-T0, línea base: ruff limpio, pytest 4138, `tsc`, build y
    Playwright 25 en verde (pytest corrió mientras se escribían las
    primeras pruebas nuevas; sin fallos);
  - el director **aprobó los textos fijos de las pistas** (10/12/2026)
    antes de S4-T4;
  - dominio: `levels.py` (`LEVEL_RULES` con límite de pistas 3/1/0 e
    `IMPLEMENTED_LEVELS = {Fácil}`), `notes.py`, `note_service.py`,
    `hints.py` (`select_hint` puro sobre el progreso público) y
    `hint_service.py` (lock propio; sin gate, IA ni lecturas privadas);
  - persistencia: migración `schema_v4` con `game_notes` y `game_hints`,
    triggers de partida cerrada, límite de 50 notas e inmutabilidad de las
    pistas; `list_games` y `level` en el expediente;
  - API: `GET /api/games`, notas (`GET`, `POST`, `PUT`, `DELETE`) y pistas
    (`GET`, `POST`) con los códigos y mensajes del plan. El contrato de S1
    no cambia: `LEVEL_NOT_AVAILABLE` para Medio y Difícil e
    `INVALID_LEVEL` para valores desconocidos;
  - interfaz: `GameList`, `NotesPanel`, `HintPanel`, descripciones de
    nivel en el selector, nivel en el expediente y pistas usadas en el
    resultado; E2E `slice4.spec.ts` (7 escenarios);
  - documentación viva: `architecture.md` (§8 nueva; RF12 incompleto y
    agente Pistas sin IA), `data-model.md` (v4) y `api.md`.
- Problemas detectados y resueltos:
  - `hint_service.py` importaba `sqlite3` en el dominio: el repositorio
    traduce ahora el conflicto a `HintSlotTaken` (`ports.py`);
  - una prueba nueva esperaba `INVALID_LEVEL` para `{"level": 3}`; se
    corrigió a `INVALID_REQUEST`, el contrato de S1;
  - el falso servidor de Vitest mutaba una constante de la prueba de
    notas: el helper clona las notas sembradas;
  - duplicación estimada del código nuevo por encima del 3 % del Quality
    Gate de SonarCloud: refactor de las pruebas sin cambiar aserciones ni
    conteos (estimación local posterior: 2,2 % de los archivos cambiados,
    incluido código antiguo). El refactor introdujo dos `noqa` y 103
    avisos F811; el orquestador los sustituyó por fixtures registradas por
    asignación, sin `noqa`;
  - reviewer, primera ronda (aprobable con cambios): la lista no tenía
    estado de carga y ocultaba los errores distintos de 404 (importante);
    el contador de pistas no se refrescaba tras un 409; los botones de
    cada nota no tenían nombre accesible propio. Corregidos con TDD (Red:
    8 fallos por aserción);
  - la suite completa de Playwright mostró 22 fallos en las E2E de S1 a
    S3: el nombre accesible de las filas de la lista incluía «Fácil». Se
    corrigió en `GameList` (`aria-labelledby` con solo el título) sin
    editar esas E2E;
  - reviewer, segunda ronda (aprobable): tras un 409 `GAME_CLOSED` el
    botón de pista seguía activo. Corregido con TDD (Red: 2 fallos);
  - la guarda de dependencias de `test_imports.py` prevista en S4-T6 no se
    había ampliado: se añadió para los 5 módulos de dominio nuevos;
  - reviewer, tercera ronda (aprobable): la documentación no describía los
    estados de carga y error de la lista; lo completó el orquestador.
- Ediciones de pruebas existentes: las aprobadas en el plan (`user_version`
  3 → 4 y `level` en `GAME_KEYS`) y una derivada de la migración v4: la
  versión «futura» `[4, 99]` → `[5, 99]` en
  `test_accusation_repository.py` y `test_interrogation_repository.py`.
  Las pruebas y E2E de S1 a S3 restantes no se editaron.
- Intervención humana:
  - el director integró el PR #43 y autorizó el Gate A y la implementación
    conjunta de B1 y B2 con TDD, regresión y revisión independiente;
  - aprobó los textos fijos de las pistas antes de S4-T4;
  - pidió no comenzar B3, no cargar Ollama, no instalar dependencias y no
    hacer commit, push ni PR todavía.
- Validación (resultados reales):
  - backend: pytest 4500/4500 con ruff limpio (regresión completa); después,
    pruebas de arquitectura 90/90 con la guarda nueva. El código de
    producción del backend no cambió tras la regresión completa;
  - frontend: Vitest 242/242, `tsc` 0, build correcto y Playwright 32/32
    (25 de S1 a S3 y 7 del Slice 4), tras la última corrección;
  - cada fase Red se vio fallar por funcionalidad ausente antes de Green.
- Evidencia: Issue #44, rama `feat/slice-4-notes-hints`, PR #45 (commits
  `2c6de3f` y `33daa2a`).
- Aceptación y SonarCloud: el director aceptó el resultado con el servidor
  Fake y autorizó commit, push y PR. SonarCloud falló el Quality Gate en
  `2c6de3f` por **Security Rating C en código nuevo**: dos pruebas de notas
  contenían caracteres bidireccionales literales (comprueban que se
  rechazan). Se sustituyeron por escapes `\N{...}` con el mismo valor y se
  corrigieron sin cambio de comportamiento: el literal `BEGIN IMMEDIATE`
  repetido (constante), nombres de parámetros `catch`, aserciones
  compuestas, llamadas dentro de `pytest.raises` y tres avisos de
  `e2e/helpers.ts`. Regresión: backend 4511/4511, ruff limpio, Vitest
  242/242, `tsc` 0, build y Playwright 32/32. Resultado en `33daa2a`:
  **Quality Gate superado**, con 2 avisos menores en una prueba de S3.
- Estado: B1 y B2 implementados, revisados (reviewer: aprobable) y
  aceptados por el director; PR #45 abierto, pendiente del merge del
  director. RF12
  sigue **incompleto** (Medio y Difícil «Próximamente»; B3 condicionado y
  no iniciado; B4 pospuesto) y el agente Pistas es determinista, sin IA.
  Antes de B3 siguen pendientes de aprobación las ediciones de pruebas de
  S1 (plan §5.6) y los cambios de D-2 y S2-R-5. Siguen pendientes los de
  slices anteriores (spec §13): NFR-6 de S1; D-10, la evaluación oficial,
  su rúbrica, los defectos menores y S2-DEF-1 de S2; S3-AC-30, S3-NFR-6 y
  S3-NFR-4 de S3.

### LOG-025 - Rediseño visual noir de la interfaz

- Fecha: 10/12/2026
- Fase: Etapa 3. Mejora visual (ODD sobre un diseño aprobado), tras el
  Slice 4 B1+B2.
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer).
- Modo: ODD. Solo CSS, SVG originales y clases o envoltorios en JSX; sin
  dependencias nuevas, sin generación de imágenes con IA, sin cambios de
  lógica, API, textos, roles ni nombres accesibles, y sin editar pruebas.
- Agente / Rol:
  - orquestador: propuesta visual, maquetas en un artifact privado (7
    pantallas y 3 alternativas de menú, versión enriquecida), Issue #46 y
    rama, implementación, regresión, revisión visual en el navegador
    integrado, comprobación de contraste y este registro;
  - reviewer: revisión independiente en dos rondas.
- Tarea: aplicar la estética noir de cómic aprobada («escritorio de
  detective») a menú, historial, expediente, interrogatorio, notas, pistas,
  acusación y resultado, con diseño responsive y bajo consumo.
- Resultado:
  - `styles.css` reescrito: paleta de tinta, papel, corcho y lámpara;
    fuentes del sistema; sombras de tinta; tablero de corcho con chinchetas
    e hilos; sospechosos como polaroids; carpetas para niveles e historial;
    sala de interrogatorio con transcripción en portapapeles; cuaderno de
    notas; sobre de pistas; denuncia formal con botón de sello; resultado
    como portada de periódico;
  - 7 SVG estáticos originales en `frontend/src/assets/noir/`: escena del
    despacho y utilería (con variantes sin animación), grano, hilos y
    cabecera del periódico;
  - `App.tsx`, `GameList.tsx` y `CaseFileView.tsx`: solo envoltorios y
    clases, **conservando el orden original del DOM**;
  - animaciones solo con `transform` y `opacity`, desactivadas con
    `prefers-reduced-motion`; por debajo de 760 px, una columna, sin
    rotaciones y sin la decoración grande.
- Problemas detectados y resueltos:
  - `text-transform: uppercase` alteraba `innerText` y rompía una E2E de
    `layout.spec.ts`. Se sustituyó por `font-variant-caps` sin editar la
    prueba;
  - el grano oscurecía el papel: se bajó su opacidad;
  - los rótulos de los sospechosos quedaban tapados por el clip del
    interrogatorio;
  - contraste AA calculado para 21 pares de colores. Se corrigieron tres
    que no llegaban a 4,5:1 (sellos sobre carpeta y avisos sobre el corcho);
  - reviewer, primera ronda (aprobable con cambios):
    - reordenamiento del DOM no autorizado en el expediente y la portada
      (se restauró el orden original);
    - anillo de foco anulado en algunos botones;
    - error sobre el sobre de pistas con contraste insuficiente;
    - animaciones de los SVG fuera del alcance de `prefers-reduced-motion`
      (se crearon variantes estáticas);
    - rotaciones que seguían activas en móvil;
    - marca comercial real («Underwood») dibujada en un SVG (eliminada);
    - definiciones SVG sin uso;
    - vistas de generación y error sin área en la cuadrícula de inicio;
  - `npx prettier --check` se ejecutó para revisar el formato. Prettier
    **no es dependencia del proyecto**: npx lo descargó a la caché de npm del
    usuario, no al repositorio. No se volvió a usar y el proyecto no cambió.
- Intervención humana: el director pidió el rediseño y aprobó primero la
  dirección estética. Después pidió maquetas detalladas sin tocar el
  proyecto, eligió el menú «escritorio», pidió más riqueza visual, aprobó el
  diseño definitivo y autorizó el Issue, la rama y la implementación, sin
  commit, push ni PR.
- Validación (resultados reales, regresión final):
  - ruff limpio y pytest 4511/4511;
  - Vitest 242/242, `tsc` 0 y build correcto;
  - Playwright 32/32, sin editar pruebas;
  - revisión visual a 1280×800 y 375×812 con el proveedor Fake: portada,
    historial, expediente, interrogatorio, acusación y resultado. Sin
    desbordamiento horizontal en móvil.
- Evidencia: Issue #46, rama `feat/noir-ui-redesign` y su Pull Request.
- Reviewer, segunda ronda (aprobable con cambios): correcciones verificadas
  y sin bloqueantes. Dos rotaciones con `:nth-child` seguían activas en
  móvil (pistas y hojas de nivel); se corrigieron subiendo la especificidad.
  Después: build correcto y Playwright 32/32.
- Portada rehecha como la maqueta «Menú principal v2», a petición expresa
  del director, que envió la imagen:
  - escenario a escala 1280×800 (unidades `cqw`, condicionado a `:has()`)
    con la escena completa en `home-stage.svg`, más su variante estática;
  - título en dos piezas («Detective» y «AI») con estrella; el nombre
    accesible sigue siendo «Detective AI»;
  - tagline nuevo: «Casos de robo ficticios. Interroga, deduce, acusa.»;
  - menú con los enlaces internos «Nuevo caso» y «Archivo de casos N»;
  - pie «IA local · los casos y personajes son ficticios»;
  - carpetas dibujadas en un pseudoelemento girado, para que las cajas de
    igual altura no cambien; «▸ Pulsa para abrir» con `aria-hidden`;
  - el archivo (GameList) va ahora después del selector, como en la
    imagen; el orden del DOM coincide con el visual;
  - las descripciones de nivel siguen siendo las reales aprobadas, no las
    abreviadas de la maqueta, y «Underwood» sigue eliminado.
- Reviewer, tercera ronda (aprobable con cambios): con texto ampliado
  (WCAG 1.4.12) el escritorio podía tapar el archivo; ahora comparte celda
  de cuadrícula con la escena y el archivo baja con él (comprobado a 1000 px
  con fuente de 20 px y espaciado aumentado). También: reglas del escenario
  siempre bajo `:has()` y el ancla `#case-archive` en inglés.
  Regresión: ruff limpio, pytest 4511/4511, Vitest 242/242, `tsc` 0, build
  y Playwright 32/32; tras las últimas correcciones, Vitest 242/242 y
  Playwright 32/32 de nuevo.
- Escritorio a todo el ancho y página del archivo, a petición del director,
  que aprobó el plan y **la edición de pruebas y specs**:
  - el menú llena la ventana: el dibujo mantiene 16:10 y ocupa el alto, y
    la pared y la mesa continúan a los lados (comprobado a 1920×922 sin
    desplazamiento);
  - «Archivo de casos» lleva a la ruta nueva `/archive` (`ArchiveView`),
    con el diseño de la maqueta «Historial»: carpetas con sello, número de
    expedientes, «Nuevo caso» y un archivador decorativo. El menú ya no
    muestra la lista, solo su número;
  - los sellos usan los textos reales «Abierta»/«Cerrada» en lugar de «EN
    CURSO»/«RESUELTO»; las carpetas muestran solo datos que da la API;
  - pruebas editadas con autorización: las de integración de la lista pasan
    de «/» a «/archive» y se añaden las del enlace del menú y de la ruta
    (Vitest 242 → 245); la E2E del Slice 4 llega a la lista por el enlace.
    No cambió ninguna aserción sobre el contenido de las filas;
  - specs: `architecture.md`, `api.md` y `slice-4/spec.md` (S4-R-7,
    S4-R-31, S4-AC-7 y S4-AC-9, con nota fechada).
- Reviewer, cuarta ronda (aprobable con cambios): faltaba la spec del
  Slice 4 y la viñeta oscurecía el pie; se corrigieron, y el cursor de
  «Cargando…» parpadea ahora solo 5 veces. Regresión: ruff limpio, pytest
  4511/4511, Vitest 245/245, `tsc` 0, build y Playwright 32/32; tras los
  dos últimos ajustes de CSS, build y Playwright 32/32 de nuevo.
- Aceptación: el director aceptó el resultado tal como está («por ahora lo
  voy a dejar así, después lo mejoro») y autorizó commit, push y PR.
- SonarCloud en el PR #47 (commit `732e5e1`): Quality Gate fallido por
  Reliability E en el código nuevo. Incidencias, leídas en las anotaciones
  del check de GitHub:
  - bloqueante: `styles.css` de `.result`, «Unknown value ","» en un
    `background` con paradas de color de doble posición con `calc()`. Se
    reescribió con paradas simples equivalentes, sin cambio visual;
  - avisos: el parámetro de error de `ArchiveView` se llama ahora `error_`,
    como en el resto del proyecto, y el espacio entre «Nuevo caso» y su
    subtítulo es explícito.

  Verificado en local: `tsc` 0, Vitest 245/245, build y Playwright 32/32.
  El reanálisis de `5df0302` siguió fallando en la misma declaración, ahora
  en el `),` que cierra el degradado: el analizador no acepta `calc()`
  dentro de un degradado del atajo `background`. Se dividió en
  `background-color` y `background-image`, con el mismo resultado visual;
  build y Playwright 32/32.
- Estado: implementado, revisado y aceptado; PR abierto, pendiente del
  merge del director. Quedan para una mejora posterior los textos
  decorativos dibujados en los SVG. También queda pendiente su decisión sobre los textos
  decorativos dibujados en los SVG («La Gaceta del Detective», «COARTADA
  ¿falsa?», etc.).
- Seguimiento (registrado en LOG-026): el director integró el PR #47
  (merge `61adff3`) y el Issue #46 quedó cerrado.

### LOG-026 - Slice 4, bloque B3 (nivel Medio)

- Fecha: 10/12/2026 y 11/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 4 B3 (Specify/Clarify, Plan,
  Implement y Verify).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador, architect y reviewer) y Sonnet
  (product-owner, qa-engineer y developer).
- Modo: ODD para las precisiones de specs y SDD + TDD para la
  implementación, con proveedor Fake; sin Ollama, sin inferencias, sin
  evals y sin dependencias nuevas.
- Agente / Rol:
  - orquestador: verificación del merge del PR #47 y de la sincronía de
    `main`, análisis contra el código, Gate A (Issue #48 y rama
    `feat/slice-4-medium-level`), medición del presupuesto de contexto,
    línea base, ejecución de todos los comandos, verificación de cada Red,
    correcciones menores de pruebas y documentación, y este registro;
  - product-owner: análisis de brechas (7) y actualización de
    `slice-4/spec.md` y de las notas de `slice-2/spec.md`;
  - architect: revisión del diseño de B3 contra el código, actualización
    de `plan.md` y `tasks.md`, propuesta de textos de catálogo y
    documentación viva (S4-T19);
  - qa-engineer: pruebas Red de S4-T9 a S4-T13 y refactor de pruebas sin
    `noqa`;
  - developer: implementación Green de S4-T9 a S4-T13;
  - reviewer: revisión independiente.
- Tarea: hacer jugable el nivel Medio (RF12 parcial) según la spec, el plan
  y las decisiones del director del 10/12/2026, sin tocar Difícil, imágenes
  ni el diseño visual.
- Resultado:
  - specs: S4-R-33 (exactamente un inocente con coartada falsa, además del
    culpable), S4-BR-10 confirmada solo para Medio, S4-BR-12, S4-AC-38,
    AC-15 a AC-17 precisados, notas en S2-R-4, S2-R-5 y D-2 (Fácil sin
    cambios), S2-DEF-1 declarado **no resuelto globalmente**;
  - plan: `MAX_OTHERS = 3` y `MAX_SUSPECTS = 4` (corrección de S4-D-10,
    `others` excluye al sospechoso actual); Fácil conserva
    `facts-engine-2` y `easy-v2`; Medio usa `facts-engine-3` y
    `catalogs/medium_v1.py` (`medium-v1`);
  - modelo: `suspects` de longitud variable con recuento por nivel;
    `Stance.NEUTRAL` y `EvidenceKind.DISTRACTOR`; sin migración;
  - catálogo `medium_v1`: 5 plantillas distractoras y 4 secretos extra
    (8 en total), con los textos aprobados por el director;
  - validador: V-f, V-h y V-i por nivel; V-i′, V-dis, V-fa y V-q8 solo
    fuera de Fácil;
  - motor de Medio: 4 sospechosos, 8 evidencias (2 distractoras
    neutrales), un inocente mentiroso cuyo intervalo es su ventana
    exculpatoria y que nunca declara la escena, coartada del culpable
    desplazada al menos 15 min;
  - contexto: el inocente mentiroso no recibe su paradero real
    (S4-BR-10); contratos con 3 `others` y 4 sospechosos;
  - Medio disponible (`IMPLEMENTED_LEVELS = {Fácil, Medio}`); Difícil
    sigue «Próximamente» con `LEVEL_NOT_AVAILABLE`;
  - pruebas nuevas de unidad, integración y E2E (`slice4-medium.spec.ts`);
  - documentación viva: `architecture.md`, `data-model.md` y `api.md`.
- Problemas detectados y resueltos:
  - los secretos propuestos primero implicaban moverse de sitio (choque
    con S-6); el director los sustituyó;
  - el secreto aprobado `secret_gambling_debt` («deuda de apuestas»)
    coincidía con el motivo del catálogo (palabras clave `deuda` y
    `apuestas`); el orquestador lo detectó en la verificación pedida y el
    director aprobó `secret_undeclared_absence` en su lugar;
  - pruebas existentes que fijaban comportamiento cambiado por la spec y no
    estaban en la lista inicial del plan, actualizadas sin perder
    cobertura y registradas en plan §5.6: `test_models.py` (enums, igualdad
    exacta mantenida), `test_suspect_context.py` (intercambio sintético del
    culpable, S4-BR-10) y `test_gateway_accusation_feedback.py` (mutación
    inválida de 4 a 5 sospechosos);
  - dos defectos de pruebas nuevas: un falso positivo de fuga (la semilla
    100 coincidía con la puntuación 100) y un índice de pista esperado en 1
    cuando es 0;
  - reviewer (aprobable, hallazgos menores): `# ruff: noqa: E501` en tres
    archivos de prueba nuevos, contra la consigna (se partieron las 47
    líneas sin `noqa`), y un caso `hard` duplicado (eliminado);
  - un `git add -N` del orquestador para generar el diff de revisión se
    deshizo con `git restore --staged`; el índice quedó vacío.
- Intervención humana: el director pidió el análisis sin cambios de código,
  aprobó las ocho decisiones de B3 con precisiones, autorizó el Gate A,
  aprobó las specs actualizadas, las distractoras, los secretos y los dos
  ajustes (versión del motor por nivel y sustitución de secretos), resolvió
  el secreto sustituto y autorizó la implementación sin commit, push ni PR.
- Validación (resultados reales, `AI_PROVIDER=fake`):
  - línea base en `main` (`61adff3`): ruff limpio, Vitest 245/245, `tsc` 0,
    build correcto, Playwright 32/32; hash SHA-256 de 1.000 semillas de
    Fácil `fdc034c2…8406` (Python 3.13.3), que sigue igual al final;
  - cada Red se vio fallar por funcionalidad ausente: T9/T10 123 fallos;
    T11 10 fallos y 28 errores; T12 124 fallos; T13 19 fallos de backend y
    4 E2E;
  - regresión final: ruff limpio y pytest 4858/4858; Vitest 245/245, `tsc`
    0, build correcto y Playwright 34/34 (32 anteriores y 2 de Medio). El
    frontend corrió antes del último refactor de pruebas del backend, que
    no lo afecta.
- Limitaciones pendientes:
  - calidad de Medio con el modelo real **no validada**: S4-AC-34a «no
    ejecutado»; latencia y RAM sin medir (S4-NFR-4);
  - S2-DEF-1 sigue pendiente en Fácil;
  - la coartada del culpable de Medio puede terminar después de la hora del
    descubrimiento (observación del reviewer; no incumple ninguna regla);
  - RF12 sigue incompleto: Difícil pospuesto (B4).
- SonarCloud (PR #49, commit `e6d6b39`): Quality Gate fallido por Security
  Rating C en código nuevo. El orquestador leyó las incidencias con la
  sesión del director en el panel del navegador:
  - 5 vulnerabilidades `python:S2245` en `facts_engine.py` (líneas 282, 286,
    287, 294 y 348): las mismas llamadas a `random.Random(seed)` que el
    director aceptó el 05/12/2026 en `main`, desplazadas o reescritas por la
    rama de Medio. El 11/12/2026, por decisión del director, el orquestador
    las marcó como *Accepted* en SonarCloud desde el panel del navegador,
    con la sesión del director, y un comentario que reutiliza la
    justificación del 05/12/2026. No se usó `NOSONAR` ni se desactivó
    ninguna regla. Después de aceptarlas, el Quality Gate del PR quedó en OK
    (Security Rating A);
  - complejidad cognitiva 16 de 15 en `_check_false_alibis`: con
    autorización del director, se extrajeron las reglas del mentiroso a
    `_check_liar`, sin cambio de comportamiento (validador anterior y nuevo
    comparados en 9.200 casos de Fácil y Medio, reales y mutados, 6.000 con
    violaciones V-fa: 0 diferencias; regresión completa del backend en
    verde);
  - pendientes por decisión del director (sin corregir, fuera del alcance):
    12 avisos de estilo en pruebas nuevas (aserciones compuestas, pruebas de
    excepción con varias llamadas y un `try/except`) y `_build_suspect` con
    14 parámetros (máximo 13);
  - fuera del PR: en `main` queda una incidencia S2245 abierta y sin
    comentario en `facts_engine.py:448`.
- Evidencia: Issue #48, rama `feat/slice-4-medium-level`, commit `e6d6b39` y
  el commit del refactor de complejidad, PR #49.
- Estado: implementado, en verde y revisado (reviewer: aprobable); PR #49
  abierto, Quality Gate de SonarCloud en OK, pendiente del merge del
  director.
- Seguimiento (registrado en LOG-027): el director fusionó manualmente el
  PR #49 el 12/12/2026 (merge `dd6a021`); el Issue #48 quedó cerrado y
  `main` sincronizado con `origin/main`. En `dd6a021` el check de SonarCloud
  aparece como «cancelled / analysis failed» (pendiente del backlog de
  cierre).

### LOG-027 - Slice 4, bloque B4 (nivel Difícil)

- Fecha: 12/12/2026
- Fase: Etapa 3. Desarrollo funcional, Slice 4 B4 (Specify/Clarify, Plan,
  Implement y Verify).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador, architect y reviewer) y Sonnet
  (product-owner, qa-engineer y developer).
- Modo: SDD + TDD con proveedor Fake; sin Ollama, sin inferencias, sin evals
  y sin dependencias nuevas.
- Agente / Rol:
  - orquestador: Gate A (Issue #50 y rama `feat/slice-4-hard-level`), línea
    base y hash de Medio (S4-T0″), ejecución de todos los comandos,
    verificación de cada Red y Green, fijación del hash de Difícil,
    acortamiento del prompt evasivo, diagnóstico del fallo de arnés,
    correcciones menores del reviewer y este registro;
  - product-owner: actualización de `slice-4/spec.md` (S4-R-34 a R-36,
    AC-39 a AC-41) y nota en `slice-2/spec.md`;
  - architect: plan §6, tareas S4-T0″ y S4-T14 a T19′, y documentación viva
    (S4-T19′);
  - qa-engineer: pruebas Red de S4-T14 a S4-T18;
  - developer: implementación Green de S4-T14 a S4-T18;
  - reviewer: revisión independiente.
- Tarea: hacer jugable el nivel Difícil reducido aprobado por el director el
  12/12/2026 (decisiones 1 a 12), con corte de seguridad el 13/12/2026 a las
  12:00 para T16.
- Resultado:
  - Difícil: 5 sospechosos con roles distintos, 4 lugares, 0 pistas,
    8 evidencias 2/2/2/2 con 1 distractora, 2 indirectas (por oficio),
    2 inocentes mentirosos además del culpable y 2 evasivos sorteados con
    independencia de la culpabilidad;
  - testimonios: todos nombran a un acompañante; los honestos se nombran
    mutuamente en el mismo lugar, y el culpable y los mentirosos declaran un
    lugar distinto del que declara su acompañante (S4-R-35);
  - motor `facts-engine-4` y catálogo `hard_v1` (`hard-v1`); Fácil y Medio
    conservan su motor, su catálogo y su salida;
  - validador: V-f por nivel, V-i con el reparto de Difícil y las reglas
    nuevas V-ind y V-t;
  - contratos: `MAX_OTHERS = 4` y `MAX_SUSPECTS = 5`;
  - prompt `suspect_reply.evasive.v1.md` (v3 con la línea cooperativa
    sustituida por «Eres reservado y breve.» y «Da tu coartada si te la
    preguntan.»); el agente lo marca solo para los no cooperativos y el
    gateway lo elige por `cooperative`, con `INVALID_REQUEST` si no
    corresponden; `suspect_reply.v3.md` intacto;
  - Difícil disponible (`IMPLEMENTED_LEVELS = {Fácil, Medio, Difícil}`); el
    frontend no necesitó cambios de código;
  - pruebas nuevas de unidad, integración y E2E (`slice4-hard.spec.ts`);
  - documentación viva: `architecture.md`, `api.md` y `data-model.md`.
- Problemas detectados y resueltos:
  - la redacción del prompt evasivo del plan medía 1.289 caracteres y no
    cabía en la reserva de 1.172; el orquestador la acortó sin cambiar su
    sentido ni la reserva (anotado en plan §6.5 y en la prueba);
  - pruebas existentes que fijaban el comportamiento cambiado, editadas sin
    perder cobertura (plan §6.8): `LEVEL_NOT_AVAILABLE` se prueba ahora con
    un nivel simulado; límites «N válido, N+1 inválido» con 4/5 y 5/6;
    `directness` indirecta aceptada por el modelo y rechazada por V-f en
    Fácil y Medio; E2E del selector sin «Próximamente»;
  - una prueba nueva de privacidad de Difícil devolvía 500 por un arnés que
    no conectaba el servicio de pistas (producción sí lo conecta en
    `app/main.py`); el qa-engineer la pasó al arnés de S4 sin debilitar la
    aserción;
  - reviewer (aprobable con cambios, sin bloqueantes): un espacio perdido en
    `gateway/server.py` y un literal `5` en lugar de `_HARD_SUSPECTS`
    (corregidos); `generate` sigue por encima de 100 líneas, como en `main`;
  - varios subagentes agotaron su límite de turnos y se reanudaron.
- Intervención humana:
  - el director aprobó B4 reducido y sus decisiones 1 a 12, rechazó que
    nombrar a un acompañante delatara al inocente mentiroso, autorizó el
    Gate A y fijó el corte de seguridad;
  - Gate B (12/12/2026): aprobó la redacción reducida del prompt evasivo,
    S4-D-14 a S4-D-22 (estado actualizado a «Aprobada» en plan §7), los
    límites de 4 `others` y 5 sospechosos, y Q-10 como deducción legítima;
    pidió verificar antes del commit que el acompañante no delatara la
    culpabilidad, que los testimonios no descartaran a todos los inocentes
    sin evidencias, la unicidad de la solución y los hashes de Fácil y Medio;
  - ante la pista temporal detectada (ver abajo), eligió la opción 1:
    corregirla solo en Difícil con TDD, autorizó el cambio del hash de
    Difícil y ordenó registrar el defecto de Medio como pendiente de alta
    prioridad, sin tocar Medio en esta rama.
- Defecto estructural detectado antes del commit (verificación del Gate B):
  - hallazgo: en Difícil, la franja declarada del culpable y la de los
    inocentes mentirosos salían de mecanismos distintos; solo con los
    testimonios, la regla «la franja más larga de los 3 no honestos es la del
    culpable» acertaba el 79,8 % (azar 33 %) y los límites del generador
    señalaban al culpable en 201/1.000 semillas (duración del culpable 50–90
    min frente a 26–88; el mentiroso termina siempre ≥ 6 min antes del
    hallazgo y el culpable hasta 15 min después);
  - causa: el culpable usaba `_draw_culprit_alibi` (`[robo − 20..60,
    robo + 10..60]`, desplazamiento ≥ 15 min, V-q8) y los inocentes la
    ventana `(llegada − U(5,30), salida + U(5,30))`; mecanismo heredado de
    Medio;
  - defecto heredado en Medio (evidencia conservada): la misma regla acierta
    el 90 % (azar 50 %) y los límites señalan al culpable en 401/1.000
    semillas; queda **pendiente de alta prioridad** para una corrección
    independiente posterior a B4 (cambiará el hash fijado de Medio);
  - sin hallazgo en el acompañante: entre los no honestos, P(culpable) 0,34,
    0,31 y 0,35 según sea nombrado 0, 1 o 2 veces (azar 0,33); la pareja de
    honestos se reconoce por testimonios en 1.000/1.000 semillas (Q-10,
    aprobada) y siempre quedan 3 sospechosos;
  - corrección (S4-D-23, TDD): Red de `test_facts_engine_hard_temporal.py`
    (17 fallos, 4 pases: KS de la duración D = 0,59; tabla de frecuencias
    0,80); Green con `cover_theft` en `_evidence_specs`: en Difícil los 5
    sospechosos sortean su franja con `_draw_culprit_alibi` y la de cada
    inocente es su ventana exculpatoria (cubre la ventana del crimen: V-ded y
    V-q8 se mantienen); Fácil y Medio conservan la secuencia aleatoria;
  - resultados posteriores en tres conjuntos de 1.000 semillas (0, 20.000 y
    40.000): regla de la franja más larga 0,337 / 0,311 / 0,344; todos los
    rasgos de testimonio combinados 0,348 / 0,317 / 0,321; 0/1.000 semillas
    señaladas por los límites; KS de duración, inicio y fin (respecto al
    hallazgo y al robo) por debajo del valor crítico con α = 0,001 en los
    conjuntos 0 y 20.000; validador sin rechazos y solución única en
    3.000/3.000; hash de Difícil fijado de nuevo después de verificar:
    ~~`fd5c4e66…beebb7`~~ `96a828e0…85de`.
- Validación (resultados reales, `AI_PROVIDER=fake`):
  - T16 en verde el 12/12/2026, antes del corte;
  - hashes SHA-256 de 1.000 semillas (Python 3.13.3): Fácil `fdc034c2…8406`
    y Medio `1efbbdd9…afe55` sin cambios; Difícil `96a828e0…85de` (tras
    S4-D-23);
  - el validador aprueba los 1.000 casos de Difícil; la solución única se
    comprueba con código de prueba independiente del validador (AC-39);
  - equivalencia del validador con `main` en 9.200 casos de Fácil y Medio:
    0 diferencias;
  - cada Red se vio fallar por funcionalidad ausente (T15: 148 fallos; T16:
    `unsupported level`; T17: 33 fallos; T18: fallos de creación de Difícil
    y 5 E2E; S4-D-23: 17 fallos);
  - regresión anterior a la corrección: pytest 5.195/5.195 tras arreglar el
    arnés y las observaciones del reviewer; ruff limpio;
  - regresión final, ejecutada de nuevo tras S4-D-23: ruff limpio y pytest
    5.216/5.216 (5.195 anteriores y 21 de S4-D-23); los retoques posteriores
    de comentarios del reviewer se verificaron con 217/217 en los archivos
    del motor; Vitest
    245/245, `tsc` 0, build correcto y Playwright 37/37 (34 anteriores y
    3 de Difícil).
- Limitaciones pendientes:
  - calidad de Difícil con el modelo real **no validada**: S4-AC-34b «no
    ejecutado»; latencia y RAM sin medir;
  - pista temporal de Medio pendiente de corrección independiente (alta
    prioridad);
  - complejidad cognitiva no medida con herramienta (pendiente de
    SonarCloud).
- SonarCloud (PR #51, commit `6647794`): Quality Gate fallido por Security
  Rating C en código nuevo.
  - 9 vulnerabilidades `python:S2245` en `facts_engine.py` (líneas 519, 522,
    523, 528, 531, 550, 551, 572 y 763): llamadas al generador
    `random.Random(seed)` del motor de Difícil, la misma clase aceptada el
    05/12/2026 y en el PR #49. El 12/12/2026, por decisión del director, el
    orquestador las marcó como *Accepted* desde el panel del navegador, con
    la sesión del director, y un comentario que reutiliza la justificación
    del 05/12/2026. No se usó `NOSONAR` ni se desactivó ninguna regla.
    Después, el Quality Gate del PR quedó en OK (Security Rating A) y el
    check de GitHub en «Quality Gate passed»;
  - sin cambios ni aceptación (avisos de mantenibilidad): `_build_suspect`
    con 14 parámetros (máximo 13, pendiente desde B3) y 21 avisos de estilo
    en pruebas (aserciones compuestas, pruebas de excepción con varias
    llamadas y un `try/except`); ninguna función con complejidad cognitiva
    superior a 15.
- Evidencia: Issue #50, rama `feat/slice-4-hard-level`, commit `6647794`,
  PR #51.
- Estado: implementado, corregido, en verde y revisado; PR #51 abierto,
  Quality Gate de SonarCloud en OK, pendiente del merge del director.
- Seguimiento (registrado en LOG-028): el director fusionó manualmente el
  PR #51 el 12/12/2026 (merge `5d617e3`); el Issue #50 quedó cerrado y
  `main` sincronizado con `origin/main`. La pista temporal de Medio se
  corrige en el Issue #52 (LOG-028).

### LOG-028 - Cierre técnico: pistas temporales en las coartadas y AC-13

- Fecha: 12/12/2026
- Fase: Etapa 3. Cierre técnico (SDD con notas en specs + TDD).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer) y Sonnet (product-owner,
  qa-engineer y developer).
- Modo: SDD + TDD con proveedor Fake; sin Ollama, sin inferencias, sin evals
  con modelo real y sin dependencias nuevas.
- Agente / Rol:
  - orquestador: diagnóstico y mediciones previas, plan y decisiones para
    el director, Gate A (Issue #52 y rama `fix/temporal-alibi-clues`),
    ejecución de todos los comandos, alineación de las pruebas del piloto,
    corrección de la prueba de partida guardada, auditoría con semillas
    reservadas, fijación de hashes, correcciones del reviewer, nota de
    `TurnConflict` y este registro;
  - product-owner: notas fechadas en `slice-2/spec.md` y `slice-4/spec.md`
    y los AC nuevos S4-AC-42 a AC-45;
  - qa-engineer: pruebas Red (Fácil y Medio, AC-13 en los tres niveles,
    V-q8 en Fácil, partida guardada) y adaptación de las existentes;
  - developer: implementación Green en `facts_engine.py` y `coherence.py`;
  - reviewer: revisión independiente.
- Tarea: eliminar las pistas temporales estructurales de las franjas
  declaradas en los tres niveles y hacer cumplir AC-13 sin excepciones
  (decisiones 1 a 10 del director del 12/12/2026).
- Defectos de partida (mediciones del orquestador antes del cambio):
  - Fácil (S2-DEF-1): el punto medio de la franja del culpable era la hora
    del robo en 1.000/1.000 semillas; el culpable era el único con 60 min
    en 934/1.000;
  - Medio: la regla «la franja más larga es la del culpable» acertaba 0,79 y
    0,75 (azar 0,25);
  - AC-13: algún extremo de una franja coincidía con la llegada, la salida o
    el robo del culpable en 14–19/1.000 casos de Medio y 72–77/1.000 de
    Difícil (`before = 20` o `after = 10` frente a llegada = robo − 20 o
    salida = robo + 10); la prueba de AC-13 solo cubría Fácil.
- Resultado:
  - todos los sospechosos de los tres niveles sortean su franja con
    `_draw_culprit_alibi` (culpable primero y después los inocentes en orden
    de sorteo); la del inocente es su ventana exculpatoria;
  - `_draw_culprit_alibi` recibe `arrive` y `leave` (obligatorios, solo por
    nombre) y excluye los pares con un extremo en esas horas; sigue haciendo
    una sola elección aleatoria;
  - V-q8 se aplica también a Fácil;
  - versiones: Fácil `facts-engine-5`, Medio `facts-engine-6` y Difícil
    `facts-engine-7`; catálogos sin cambios; los motores antiguos no se
    mantienen;
  - sin cambios de contratos, esquema, API ni interfaz;
  - auditoría versionada en `evals/temporal/audit_temporal_clues.py`
    (determinista, sin modelo) y su salida en
    `evals/temporal/audit-2026-12-12.txt`;
  - nota fechada sobre el riesgo residual de `TurnConflict` en
    `slice-2/plan.md` (se mantiene el comportamiento, decisión del director).
- Problemas detectados y resueltos:
  - los fixtures del piloto (casos antiguos de Fácil con la franja
    centrada) dan ahora también V-q8; no se modificaron: la prueba calcula
    la regla V-q8 y la añade a lo esperado;
  - el oráculo de invariancia no aplicaba el filtro AC-13 (41 y 36 de 200
    semillas divergían); alineado con la firma del motor;
  - S9 (Medio, semilla 475): dos sospechosos pueden declarar un texto de
    coartada idéntico; un texto igual al propio deja de contarse como
    privado ajeno, y la prueba exige que esas omisiones no superen el 1 %;
  - la coartada base de Ana en `conftest.py` (420–480) incumplía V-q8; pasa
    a 377–457, el valor del constructor de Medio, y sigue cubriendo la
    ventana del crimen;
  - la prueba de partida guardada fallaba (502 `REPLY_FAILED`) porque el
    caso antiguo cambiaba el intervalo sin cambiar las horas del texto; el
    validador de respuestas actuaba bien; se corrigió la construcción;
  - el orquestador puso `noqa` en el script de auditoría y lo retiró antes
    de terminar (carga con `importlib`);
  - reviewer (aprobable con cambios, sin bloqueantes): auditoría no
    versionada, docstrings que daban S2-DEF-1 por cerrado y hashes sin
    reflejar en la spec (importantes); parámetro `theft` sin uso, valores
    por defecto que podían desactivar el filtro AC-13, `assert` en
    producción, aserción de V-q8 menos estricta, omisiones de S9 sin
    contar, AC-44 solo en Fácil y comentarios desactualizados (menores).
    Todo corregido; la prueba de partida guardada cubre ahora los tres
    niveles.
- Intervención humana:
  - el director aprobó las diez decisiones del plan con condiciones
    (criterios estadísticos, conjunto de auditoría reservado, AC-13 sin
    excepciones, solución única independiente, privacidad, hashes antiguos
    conservados como sustituidos, partidas guardadas) y autorizó el Gate A
    de los PR A y B;
  - Gate B (12/12/2026): el director autorizó el commit, el push y el PR;
    aprobó S4-AC-42 a AC-45 (estado actualizado de borrador a aprobado en
    la spec), las versiones `facts-engine-5/6/7`, los hashes nuevos con los
    anteriores como evidencia histórica, las adaptaciones de fixtures y
    pruebas, y mantener `TurnConflict` como riesgo residual documentado.
    Pidió comprobar el alcance de la excepción de privacidad de S9 y el
    contenido de la salida de la auditoría antes del commit.
- Comprobaciones previas al commit (Gate B):
  - excepción de S9: la regla S-9 de producción (`reply_validator.py`,
    `foreign_privates`, sin cambios en este PR) solo deja de considerar
    ajeno un texto privado de otro sospechoso cuando, normalizado, es
    idéntico al secreto o a la coartada del propio hablante, que este ya
    está autorizado a decir; el resto de textos privados ajenos (incluido
    el secreto del otro sospechoso aunque compartan coartada) siguen
    bloqueados, y la prueba S9 los valida todos;
  - salida de la auditoría (`evals/temporal/audit-2026-12-12.txt`): solo
    contiene estadísticas agregadas (D, valores críticos, aciertos y
    recuentos); ni casos, ni soluciones, ni nombres, ni textos privados, ni
    credenciales.
- Validación (resultados reales, `AI_PROVIDER=fake`):
  - Red visto fallar: 74 fallos en la primera ejecución parcial (versiones,
    soporte común, KS, tablas, AC-13, V-q8 en Fácil y hashes con marcador);
  - auditoría con las semillas reservadas 60000..60999 (tabla entrenada en
    0..999; nunca usadas para ajustar la implementación): KS por debajo del
    valor crítico (α = 0,001) en 6 rasgos (duración, inicio, fin y punto
    medio respecto al hallazgo; inicio y fin respecto al robo) en los cuatro
    grupos (Fácil, Medio, Difícil completo y Difícil sin la pareja honesta);
    20 tablas y reglas por grupo, sueltas y combinadas, con máximos 0,337 /
    0,285 / 0,231 / 0,359 frente a los límites 0,403 / 0,320 / 0,270 /
    0,403 (azar + 0,07); AC-13 0/1.000, validador sin rechazos y solución
    única 1.000/1.000 en cada nivel. La ausencia de significación no
    demuestra que las distribuciones sean iguales;
  - hashes SHA-256 de 1.000 semillas (Python 3.13.3), calculados dos veces
    con resultado idéntico: Fácil ~~`fdc034c2…8406`~~ `98250bda…ae7a5`,
    Medio ~~`1efbbdd9…afe55`~~ `e7caa053…b2a7f`, Difícil ~~`96a828e0…85de`~~
    `a105ce1a…139ed`; los anteriores se conservan en las pruebas como
    `*_SUPERSEDED_SHA256`, igual que los goldens de Fácil;
  - partidas guardadas: una partida de cada nivel con versión anterior
    (`facts-engine-2/3/4`) funciona por la API (expediente, interrogatorio,
    notas y acusación) y su `engine_version` no cambia;
  - regresión final: pytest 5.299/5.299 y ruff limpio; Playwright 37/37
    (ejecutado en esta tarea porque usa casos generados por el backend);
  - Vitest, `tsc` y build **no se repitieron** en esta tarea porque el
    frontend no cambió; su último resultado es el de LOG-027 (Vitest
    245/245, `tsc` 0 y build correcto).
- Limitaciones pendientes:
  - las métricas de las evals S1 y S2 anteriores no son comparables con el
    motor nuevo; no se han vuelto a ejecutar (decisión 7);
  - calidad con el modelo real **no validada** para el motor nuevo: las
    respuestas de los sospechosos con Ollama, la latencia y la RAM no se
    han medido en esta tarea (sin Ollama en este portátil, decisión del
    director); las evals oficiales se harán en el portátil de 16 GB;
  - PR B (SonarCloud) pendiente.
- Evidencia: Issue #52, rama `fix/temporal-alibi-clues`.
- Estado: implementado, auditado, en verde y revisado; Gate B autorizado.
  El commit, el push y el PR se realizan a continuación; el merge lo hará
  el director.
- Seguimiento (registrado en LOG-029): el director fusionó manualmente el
  PR #53 el 12/12/2026 (merge `cd29568`, árbol idéntico a `0550074`); el
  Issue #52 quedó cerrado y `main` sincronizado con `origin/main`. El
  análisis de SonarCloud del PR #53 terminó en «Quality Gate passed»; el de
  `main` tras el merge (23:45Z) volvió a fallar por el límite de líneas.

### LOG-029 - Ámbito del análisis automático de SonarCloud

- Fecha: 12/12/2026
- Fase: Etapa 3. Cierre técnico (ODD, configuración).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador).
- Modo: ODD; sin cambios de código, sin Ollama y sin dependencias.
- Agente / Rol: orquestador (diagnóstico, consulta de la documentación
  oficial con el agente `web-fetch`, configuración, revisión de S2245 y
  este registro).
- Tarea: que el análisis de `main` vuelva a funcionar clasificando bien el
  código de producción y el de pruebas (Issue #54, rama
  `chore/sonarcloud-analysis-scope`).
- Diagnóstico:
  - desde el 08/12/2026 todos los análisis de `main` fallan: «organization
    'gabigonza14' reach the maximum allowed lines limit of 50000… LOC count
    in this analysis: 62741»; el último correcto es `220c0cb` (PR #29); el
    análisis posterior al merge del PR #53 falló por la misma causa;
  - el repositorio no tenía `.sonarcloud.properties`: todo se contaba como
    código fuente, incluidas las pruebas;
  - los análisis de PR pasaban porque solo miden el código nuevo.
- Documentación oficial consultada (análisis automático y ámbito):
  - `.sonarcloud.properties` en la raíz admite, entre otras,
    `sonar.sources`, `sonar.tests`, `sonar.sourceEncoding` y
    `sonar.python.version`; sus rutas son simples y sin comodines;
  - un archivo no puede ser a la vez fuente y prueba;
  - el código de prueba no cuenta en el límite de líneas del plan.
- Resultado:
  - `.sonarcloud.properties` con `sonar.sources` = `backend/app`,
    `backend/gateway`, `backend/contracts`, `frontend/src`,
    `frontend/index.html`, `frontend/vite.config.ts`, `evals` y
    `experiments`; `sonar.tests` = `backend/tests`, `frontend/tests`,
    `frontend/e2e` y `frontend/playwright.config.ts`; codificación UTF-8 y
    Python 3.13;
  - ningún archivo de código queda fuera de los dos ámbitos ni en ambos
    (comprobado con `git ls-files`); no hay exclusiones, `NOSONAR` ni reglas
    desactivadas;
  - estimación local (líneas no vacías ni de comentario, aproximada):
    fuentes unas 18.700 (`backend/app` 8.082, `gateway` 389, `contracts`
    230, `frontend/src` 3.856, `evals` 4.792, `experiments` 1.316) y
    pruebas unas 48.200; SonarCloud mide con sus propias reglas. La cifra
    de unas 18.700 líneas **no está confirmada por SonarCloud**: se
    comprobará con el análisis de `main` posterior al merge;
  - verificación previa al commit (Gate B): de los 224 archivos de código
    versionados, 86 quedan en fuentes y 138 en pruebas; ninguno queda sin
    clasificar ni en ambos ámbitos; todo el código de `backend/app`,
    `backend/gateway`, `backend/contracts` y `frontend/src` está en
    fuentes; no hay archivos de prueba dentro de las fuentes; todas las
    rutas configuradas existen.
- S2245 de `main` (clave `AaJSG1nGSfYrk2pryZqq`, línea 448 de `220c0cb`):
  - comprobado: la línea era `alibi_template = rng.choice(cat.ALIBI_TEMPLATES)`,
    el sorteo determinista de la plantilla de coartada con el
    `random.Random(seed)` local del motor (hoy, líneas 755-757 de
    `facts_engine.py`);
  - con la autorización condicionada del director (12/12/2026), el
    orquestador la marcó como *Accepted* con la justificación del
    05/12/2026 y una nota de aplicación, desde el panel del navegador con la
    sesión del director;
  - las 19 S2245 que aparecen aceptadas en el PR #53 no son aceptaciones
    nuevas: SonarCloud las heredó de las aceptadas en los PR #49 y #51
    (registro `from_short_branch`);
  - quedan abiertos en el PR #53 15 avisos de mantenibilidad en pruebas
    (`python:S9073`, `S5778` y `S3415`); no son de seguridad y no se tocan.
- Intervención humana: el director autorizó el Gate A del PR B, limitó su
  alcance a la configuración del análisis y autorizó aceptar la S2245 de la
  línea 448 solo tras confirmar su naturaleza. En el Gate B aprobó la
  configuración y este registro, pidió no corregir los avisos menores de
  mantenibilidad y no declarar resuelto el análisis de `main` hasta
  verificarlo tras el merge.
- Validación:
  - no hay cambios de código: no se ejecutaron pruebas;
  - la eficacia de la configuración **no está verificada todavía**: el
    análisis de `main` solo podrá comprobarse tras el merge del PR B
    (estado del análisis y líneas contadas por debajo de 50.000).
- Limitaciones pendientes:
  - si al volver a analizar `main` aparecen incidencias de seguridad
    acumuladas que no estén aceptadas, se presentarán al director sin
    aceptarlas.
- Evidencia: Issue #54, rama `chore/sonarcloud-analysis-scope`.
- Estado: configuración preparada y Gate B autorizado; el commit, el push y
  el PR se realizan a continuación; el merge lo hará el director. El
  problema del análisis de `main` **no se declara resuelto** hasta
  verificarlo después del merge.
- Seguimiento (registrado en LOG-030): el director fusionó el PR #55
  (merge `ff01a02`) y el Issue #54 quedó cerrado. El análisis de SonarCloud
  de `main` volvió a funcionar el 12/12/2026 a las 23:54Z:
  - Quality Gate OK, con 17.890 líneas contadas;
  - 86 archivos de fuentes y 137 de pruebas (no se indexa
    `frontend/e2e/node-shims.d.ts`);
  - 0 vulnerabilidades abiertas y 0 hotspots;
  - 24 S2245 aceptadas, todas trazables a aceptaciones del director del
    05/12 y del 12/12, y 6 marcadas como FIXED (entre ellas la de la
    antigua línea 448);
  - 5 bugs S1244 en `experiments/ollama-pilot/pilot.py` y 88 code smells,
    sin corregir por decisión del director.

### LOG-030 - Pantallas de juego noir como las maquetas

- Fecha: 12/12/2026
- Fase: Etapa 3. Última mejora visual (ODD sobre maquetas aprobadas).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer).
- Modo: ODD. Solo CSS, SVG originales y clases o envoltorios en JSX; sin
  dependencias, sin Ollama, sin RF13 y sin editar pruebas.
- Agente / Rol:
  - orquestador: comparación de las maquetas con la app (proveedor Fake en
    el navegador integrado), plan, Issue #56 y rama, implementación,
    verificación visual, contraste y este registro;
  - reviewer: revisión independiente del diff.
- Tarea: que las pantallas 4 (interrogatorio), 5 (cuaderno de notas y
  pistas), 6 (acusación final) y 7 (resultados) se vean como sus maquetas
  del artifact privado «Detective AI — maquetas noir».
- Resultado:
  - interrogatorio: sala con reloj, ventana, lámpara y cono de luz, figura
    genérica del sospechoso con placa de nombre y oficio (`data-name` y
    `data-role` en un `div` con `aria-hidden`), pestañas de sospechosos,
    transcripción en portapapeles y barra de pregunta. La sala solo se
    dibuja desde 1000 px;
  - cuaderno de anillas abierto en dos páginas (notas y «Nueva nota»), nota
    en edición resaltada, marcapáginas, garabatos decorativos y sobre de
    pistas lacrado con casillas de pistas usadas (variables CSS en
    `HintPanel`);
  - acusación: denuncia formal con sello «CONFIDENCIAL», apartados
    numerados con contadores CSS, sospechosos como fotos seleccionables (los
    radios siguen siendo radios enfocables), evidencias en dos columnas y
    escritorio con utilería;
  - resultado: portada de *La Gaceta del Detective* en tres columnas, con
    titular en rojo si el caso no se resuelve, puntuación rodeada en rojo,
    sello «CASO RESUELTO» o «CASO SIN RESOLVER» según `culprit.correct`
    (igual que el veredicto del backend) y cronología;
  - 9 SVG estáticos originales en `frontend/src/assets/noir/`; en JSX solo
    envoltorios (`transcript`, `interrogation-room`, `accusation-desk`,
    `result-desk`) y clases (`result-solved` y `result-unsolved`); sin cambios
    de textos reales, orden del DOM, lógica ni API;
  - diferencias con la maqueta, por las restricciones: el sospechoso es una
    figura genérica, la misma para todos; se mantienen los textos reales
    («Tú», «Acusación final», «Puntuación: N/100»); el titular es el
    veredicto real; no se añadieron los botones «Nuevo caso / Archivo» del
    resultado.
- Problemas detectados y resueltos:
  - «Puntuación» se partía en dos líneas por `overflow-wrap: anywhere`, y
    los apellidos largos se cortaban en las fotos de la acusación;
  - reviewer (aprobable con cambios, sin bloqueantes):
    - el texto generado con CSS («1 · », «Transcripción», «Pista N»…)
      entraba en los nombres accesibles. Ahora lleva texto alternativo vacío
      (`content: "…" / ""`), y en Chromium los nombres vuelven a ser
      «Culpable» y «Motivo»;
    - el estado de envío y el error de la acusación caían en una fila
      alejada del botón; ahora tienen áreas propias debajo;
    - el botón de pistas desactivado parecía activo (se restauró
      `:not(:disabled)`);
    - la sala ocupaba mucho espacio entre 760 y 999 px (ahora solo se
      muestra desde 1000 px).
- Intervención humana: el director pidió ver la app con el proveedor Fake y
  las maquetas antes de decidir. Después eligió las pantallas 4, 5, 6 y 7,
  pidió que se vieran igual que la maqueta y autorizó el Issue y la rama.
  No ha autorizado aún commit, push ni PR.
- Validación (resultados reales, regresión final):
  - Vitest 245/245, `tsc --noEmit` 0 errores, `vite build` correcto y
    Playwright 37/37, sin editar pruebas;
  - revisión visual con el proveedor Fake a 1280×800 y 375×812 (y 820 px
    para la sala), sin desbordamiento horizontal;
  - contraste AA calculado en 21 pares de colores nuevos: mínimo 5,43:1;
  - no se ejecutaron ruff ni pytest: no hay cambios en el backend.
- Limitaciones pendientes: no se revisó el modo de colores forzados. La
  compatibilidad del texto alternativo en `content` con Firefox no se
  comprobó en ese navegador.
- Evidencia: Issue #56, rama `style/noir-game-screens`.
- Estado: implementado, en verde y revisado; commit, push y PR pendientes de
  la autorización del director (Gate B). El merge lo hará el director.
- Seguimiento (registrado en LOG-031): antes del Gate B, el director pidió
  construir el diseño Noir V3 encima sin un commit intermedio. Este trabajo
  se entrega en el mismo PR que #57, desde la rama `style/noir-v3-scenes`,
  creada desde `main` (`ff01a02`) con los cambios sin commit de esta entrada.

### LOG-031 - Diseño Noir V3: la partida en escenas

- Fecha: 12/12/2026
- Fase: Etapa 3. Mejora visual de cierre (TDD sobre un contrato de interfaz).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador, maqueta y reviewer); `qa-engineer` y
  `developer` con el modelo definido en `.claude/agents/`.
- Modo: TDD. Contrato de interfaz → pruebas en rojo → validación del
  director → implementación en verde → revisión.
- Agente / Rol:
  - orquestador:
    - maqueta interactiva «Detective AI — Noir V3» (Artifact privado,
      datos ficticios, sin tocar el repositorio);
    - contrato de interfaz, Issue #57 y rama;
    - CSS y `office-desk.svg`;
    - ejecución de todas las pruebas, revisión visual, contraste y este
      registro;
  - `qa-engineer`: adaptación de las pruebas a las escenas y pruebas nuevas;
  - `developer`: `CaseFileView.tsx`;
  - `reviewer`: revisión del diff.
- Tarea: dejar de apilar los paneles de la partida en una sola página.
  Ahora hay una barra lateral con 8 escenas (Oficina, Expediente,
  Interrogatorio, Lugares, Evidencias, Cuaderno y pistas, Acusación y
  Resultados), un encabezado fijo y una sola escena visible a la vez.
- Resultado:
  - `CaseFileView.tsx`:
    - `nav` «Escenas de la investigación», con `aria-current` y escenas
      `hidden` que siguen montadas;
    - la acusación es una escena directa (ya no existe el botón «Acusar»),
      y «Cancelar» vuelve a la Oficina;
    - la partida abre en la Oficina, o en Resultados si el caso está
      cerrado, y pasa a Resultados tras acusar;
    - un atajo de la Oficina mueve el foco al botón de su escena;
  - Oficina: escritorio dibujado con etiquetas de acceso a cada escena y
    resumen con datos ya cargados (víctima, objeto, lugares y evidencias);
  - CSS:
    - la vista ocupa la ventana y solo se desplaza el escenario;
    - de 760 a 1099 px la barra muestra solo iconos, y el nombre se
      conserva para los lectores de pantalla;
    - en móvil la navegación es una barra inferior;
    - transición de fundido, desactivada con `prefers-reduced-motion`;
  - sin cambios en el menú principal, la API, los contratos ni la lógica;
  - no se añadió la funcionalidad de la maqueta que el juego no tiene:
    cronología, preguntas sugeridas, filtros y lupa de evidencias, ni
    dibujos por lugar.
- Problemas detectados y resueltos:
  - las escenas con `display` propio anulaban `hidden` (en la maqueta y en
    la app); se corrigió con un selector más específico;
  - la animación de entrada desplazaba la escena y alteraba las medidas de
    layout, así que pasó a ser solo de opacidad;
  - el helper e2e `fillTheInvestigation` usaba `nth(i)` sobre botones que
    desaparecen; ahora usa `first()`;
  - reviewer (aprobable con cambios, sin bloqueantes):
    - entre 760 y 1099 px se ocultaban la hora del hallazgo y el nivel;
      ahora el título ocupa su propia línea;
    - en móvil el título largo se truncaba;
    - el foco se perdía al usar un atajo de la Oficina;
    - las etiquetas de la Oficina se solapaban o se salían del escritorio
      entre 1100 y 1280 px; se comprobó sin solapes a 900, 1100, 1150,
      1200 y 1280 px;
    - la prueba de desplazamiento interno pasaba en vacío: en
      «Evidencias», `scrollHeight` era igual a `clientHeight` (703/703);
      ahora usa «Acusación» (1065/703) y lo comprueba;
    - el resumen de la Oficina se verifica con `visibleByText`;
  - texto desactivado de la barra con contraste 3,89:1, subido a 5,4:1.
- Animaciones (petición del director tras probar la V3):
  - menú principal (`home-stage.svg`):
    - la lluvia era un grupo que oscilaba ±40 px; ahora son dos capas
      de gotas que caen de forma continua y sin saltos;
    - añadidos gotas resbalando por el cristal y un relámpago ocasional
      que ilumina la ventana y la pared;
    - la lámpara tiene un parpadeo irregular con halo y una polilla;
  - Oficina (`office-desk.svg`): la misma lluvia y el mismo relámpago en
    la ventana, parpadeo de la lámpara, polvo en la luz y vapor del café;
  - Interrogatorio (`interrogation-room.svg`): la lámpara colgante se
    balancea con su cono de luz y parpadea; el reloj tiene segundero; la
    gota de sudor cae; hay polvo en la luz;
  - `coffee-mug.svg` (Cuaderno y Resultados): el vapor sube;
  - solo SVG con animaciones CSS: sin JavaScript y sin cambios en
    componentes ni pruebas;
  - cada SVG desactiva sus animaciones con `prefers-reduced-motion`; el
    menú sigue usando además su versión estática;
  - verificación: los 4 SVG son XML válido, sin scripts ni enlaces
    externos; revisados en el navegador con el proveedor Fake; después,
    Vitest 262/262, `tsc` 0 errores, build correcto y Playwright 42/42;
  - no medido: el coste de CPU de las animaciones, porque el panel del
    navegador estaba en segundo plano y no se podían contar fotogramas.
- Intervención humana: el director pidió la maqueta V3 y la probó. Después
  decidió:
  - mantener el menú;
  - construir encima de la rama de #56;
  - omitir la funcionalidad sin datos.

  Autorizó el Issue, la rama y la adaptación de pruebas, y validó las
  pruebas en rojo antes de la implementación.
- Validación (resultados reales):
  - fase roja: Vitest 51 fallos y 211 aciertos; Playwright 34 fallos y 8
    aciertos; `tsc` 0 errores;
  - final: Vitest 262/262, `tsc --noEmit` 0 errores, `vite build` correcto
    y Playwright 42/42;
  - revisión visual con el proveedor Fake a 1280×800, 1150, 1100, 900×700
    y 375×812, incluida una acusación completa hasta Resultados;
  - contraste de los pares nuevos: mínimo 5,4:1 (texto desactivado de la
    barra).
- Limitaciones pendientes:
  - no se probaron el zoom al 200–400 % ni lectores de pantalla reales;
  - `display: contents` en el `article` puede comportarse distinto en
    navegadores antiguos.
- Fuera de este PR: maqueta de retratos de sospechosos en SVG generados
  por código a partir del nombre, sin IA (Artifact privado, sin tocar el
  repositorio). El director la aprobó como diseño y decidió:
  - primero cerrar este PR;
  - sin bigote ni barba, para no cambiar contratos ni la API;
  - Issue, rama y pruebas de los retratos pendientes de su autorización.
- Evidencia: Issues #56 y #57, rama `style/noir-v3-scenes`.
- Estado: implementado, en verde y revisado. El director autorizó el
  commit, el push y el PR (Gate B). El merge lo hará el director.
- Seguimiento: SonarCloud rechazó el PR #58 (Quality Gate: Reliability E)
  por dos incidencias en `styles.css`, ninguna de seguridad. A petición del
  director se corrigieron sin cambiar el aspecto:
  - una incidencia «blocker» de fiabilidad: el analizador no entendía la
    abreviatura `background` con cinco capas del cuaderno; se reescribió
    con `background-image`, `-position`, `-size` y `-repeat`, y se
    comprobó que los valores calculados en el navegador coinciden;
  - una incidencia menor: un selector de Resultados estaba duplicado; se
    fusionó en un solo bloque, con los mismos valores calculados.

  Después: Vitest 262/262, `tsc` 0 errores, build correcto y Playwright
  42/42.
- Seguimiento (registrado en LOG-032): el director fusionó el PR #58 el
  13/12/2026 (merge `34cfb67`); los Issues #56 y #57 se cerraron
  automáticamente y `main` se sincronizó con `--ff-only`.

### LOG-032 - Retratos de sospechosos en SVG generados por código

- Fecha: 13/12/2026
- Fase: Etapa 3. Mejora visual de cierre (TDD sobre un contrato de interfaz).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer); `qa-engineer` y `developer`
  con el modelo definido en `.claude/agents/`.
- Modo: TDD. Maqueta → contrato de interfaz → pruebas en rojo → validación
  del director → implementación en verde → revisión.
- Agente / Rol:
  - orquestador:
    - maqueta privada «Retratos de sospechosos» (Artifact, datos ficticios,
      sin tocar el repositorio);
    - contrato de interfaz, Issue #59 y rama;
    - stubs vacíos para ver el rojo por aserción;
    - sala sin persona (`interrogation-room-empty.svg`) y CSS;
    - ejecución de pruebas, revisión visual y este registro;
  - `qa-engineer`: pruebas en rojo y dos correcciones de pruebas;
  - `developer`: `portrait.ts`, `SuspectPortrait.tsx` y su integración en
    Expediente e Interrogatorio;
  - `reviewer`: revisión del diff.
- Tarea: dibujar un retrato de cada sospechoso a partir de su nombre, sin
  IA, en la escena Expediente y en la sala de interrogatorio.
- Resultado:
  - `portrait.ts`: generador puro y determinista (hash FNV-1a y
    mulberry32) que depende solo del nombre;
  - `SuspectPortrait.tsx`: SVG decorativo (`aria-hidden`) construido solo
    con elementos React;
  - Expediente: el retrato sustituye a la silueta de cada ficha;
  - Interrogatorio: el sospechoso seleccionado aparece en la sala, que
    pasa a ser una versión sin la persona dibujada; los ojos parpadean
    (desactivado con `prefers-reduced-motion`);
  - sin bigote, barba ni sudor; sin cambios en la API, los contratos, el
    backend ni la lógica del juego. No es RF13: no hay generación de
    imágenes.
- Problemas detectados y resueltos:
  - las pruebas nuevas fallaban por importación; con stubs vacíos se vio
    el rojo por aserción (9 fallos);
  - dos errores de prueba en el verde:
    - el nombre accesible real de los botones de sospechoso no lleva
      espacio entre nombre y rol;
    - se comparaba un nodo SVG que React reutiliza;
  - `SerializedInspection` falló una vez por tiempo (5,2 s) bajo la carga
    de la suite completa; pasó aislado y en las ejecuciones siguientes;
  - en móvil el retrato ocupaba todo el ancho de la ficha; se limitó a
    16rem;
  - reviewer (aprobable, solo menores):
    - `overflow: hidden` innecesario en la sala, que podía recortar la
      placa de nombres largos: eliminado y comprobado con un nombre de 4
      líneas;
    - silueta oculta solo con `:has()`: ahora se oculta siempre;
    - URL antigua del fondo de la sala: actualizada;
    - regex del helper de pruebas sin escapar: escapado;
    - con sombrero no se dibuja el pelo, así que dos rasgos pueden dar el
      mismo dibujo: se aclaró en el contrato.
- Intervención humana: el director pidió la alternativa sin IA, aprobó la
  maqueta y decidió:
  - cerrar antes el PR de la V3;
  - quitar bigote y barba;
  - autorizar el Issue, la rama y las pruebas.

  Validó las pruebas en rojo antes de la implementación.
- Validación (resultados reales):
  - fase roja: 9 fallos por aserción y 7 guardas en verde; `tsc` 0
    errores;
  - final: Vitest 278/278, `tsc --noEmit` 0 errores, `vite build`
    correcto y Playwright 44/44;
  - revisión visual con el proveedor Fake a 1280×800 y 375×812, sin
    desbordamiento horizontal.
- Limitaciones pendientes:
  - ninguna prueba automatizada cubre el parpadeo ni su desactivación;
  - las guardas de seguridad del SVG pasaban ya con los stubs vacíos, así
    que no se vieron fallar.
- Evidencia: Issue #59, rama `feat/svg-suspect-portraits`.
- Estado: implementado, en verde y revisado. El director autorizó el
  commit, el push y el PR (Gate B). El merge lo hará el director.
- Seguimiento: SonarCloud aprobó el Quality Gate del PR #60, pero señaló 3
  incidencias de mantenimiento, ninguna de seguridad. Se corrigieron
  antes del merge, sin cambiar el aspecto:
  - en `portrait.ts`, `| 0` pasa a `>>> 0`; los rasgos de 300 nombres de
    prueba son idénticos antes y después;
  - se eliminó la regla antigua de la silueta, que duplicaba el selector
    `.suspect-card::before`;
  - en `portrait.test.ts`, `toHaveLength(1)` en lugar de comparar
    `.length`.

  Después: Vitest 278/278, `tsc` 0 errores, build correcto y Playwright
  44/44.
- Seguimiento (registrado en LOG-033): el director fusionó el PR #60 el
  13/12/2026 (merge `3ded257`); el Issue #59 se cerró automáticamente y
  `main` se sincronizó con `--ff-only`.

### LOG-033 - Retratos de sospechosos en la acusación

- Fecha: 13/12/2026
- Fase: Etapa 3. Mejora visual de cierre (TDD).
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador y reviewer); `qa-engineer` y `developer`
  con el modelo definido en `.claude/agents/`.
- Modo: TDD. Pruebas en rojo → validación del director → implementación en
  verde → revisión.
- Agente / Rol:
  - orquestador: Issue #61, rama, CSS, ejecución de pruebas, revisión
    visual y este registro;
  - `qa-engineer`: pruebas en rojo;
  - `developer`: `AccusationForm.tsx`;
  - `reviewer`: revisión del diff.
- Tarea: mostrar el retrato de cada sospechoso en la escena Acusación,
  que había quedado fuera del alcance del #59.
- Resultado:
  - cada opción del grupo «Culpable» muestra su `SuspectPortrait`
    decorativo, encima del nombre;
  - el retrato sustituye a la silueta dibujada con CSS;
  - el nombre accesible de los radios no cambia; sin cambios en la API ni
    en la lógica de la acusación.
- Problemas detectados: ninguno en la implementación. La prueba del #59
  que exigía que no hubiera retratos en la acusación se sustituyó por las
  pruebas del #61, por decisión del director.
- Intervención humana: el director señaló que faltaban los retratos en la
  acusación, autorizó el Issue, la rama y las pruebas, y validó el rojo.
- Validación (resultados reales):
  - rojo: 1 fallo de Vitest y 2 de Playwright por falta del retrato; 2
    guardas en verde; `tsc` 0 errores;
  - final: Vitest 280/280, `tsc --noEmit` 0 errores, `vite build`
    correcto y Playwright 46/46;
  - revisión visual con el proveedor Fake a 1280×800 y 375×812.
- Evidencia: Issue #61, rama `feat/accusation-portraits`.
- Revisión: el reviewer lo dio por aprobable, con dos menores:
  - dos pruebas son guardas que ya pasaban antes del cambio;
  - el selector CSS del retrato era más amplio que los vecinos; se alineó
    con el prefijo del grupo «Culpable».
- Estado: implementado, en verde y revisado. El director autorizó el
  commit, el push y el PR (Gate B). El merge lo hará el director.

### LOG-034 - Prompts del sospechoso v4 y evasive.v2 (fase 1 del diagnóstico)

- Fecha: 13/12/2026
- Fase: Etapa 3. Calidad conversacional del sospechoso (diagnóstico +
  TDD).
- Herramienta IA: Claude Code Desktop (sesión lanzada desde otra sesión
  del orquestador).
- Modelo: Opus 5.5 (orquestador); `architect`, `product-owner`,
  `qa-engineer`, `developer` y `reviewer` con el modelo definido en
  `.claude/agents/`.
- Modo: diagnóstico de solo lectura → Issue → pruebas en rojo →
  validación del director → verde → revisión → documentación.
- Agente / Rol:
  - orquestador: diagnóstico (lectura de código, specs y ai-log), Issue
    #63, rama en un worktree aparte, ejecución de pruebas, comprobación de
    la redacción candidata contra los marcadores y este registro;
  - `architect`, `product-owner` y `qa-engineer`: informes de diagnóstico
    (solo lectura); después, actualización de planes, arquitectura y API
    (`architect`) y de `slice-4/spec.md` (`product-owner`);
  - `qa-engineer`: pruebas en rojo y endurecimiento de marcadores tras la
    revisión;
  - `developer`: prompts, constantes y rutas del gateway;
  - `reviewer`: revisión del diff.
- Tarea: el director hizo un interrogatorio exploratorio de 11 preguntas a
  la sospechosa Beatriz Lozada con `qwen2.5:3b` y pidió un diagnóstico. Se
  aplica la fase 1 recomendada (solo prompts nuevos).
- Diagnóstico (hechos con evidencia de código):
  - el modelo no ve sus respuestas previas (`suspect_agent.py:69`,
    S2-D-13; riesgo aceptado en `slice-2/plan.md:705`): explica las
    contradicciones entre turnos;
  - en Fácil y Medio no existe ningún dato de compañía; solo Difícil nombra
    un acompañante en la coartada (`facts_engine.py:753-765`);
  - `authorized_facts` y el secreto están en tercera persona
    (`facts_engine.py:771-778`), y el modelo los copia;
  - el prompt v3 hablaba de «hallazgo», ambiguo frente a la desaparición;
  - el validador es léxico por diseño y no cubre edad, persona gramatical,
    saludos, relevancia ni contradicciones.
- Hipótesis no verificadas: las preguntas previas sin respuesta se tratan
  como pendientes (el eco de «¿Cómo estás?» desaparece cuando la pregunta 1
  sale de la ventana); el objetivo de 640 caracteres empuja al relleno; la
  temperatura 0,7 y el tamaño del modelo amplifican la variación.
- El caso concreto de la conversación no estaba guardado en ninguna base de
  datos: se razonó con la estructura de datos y no se conoce su nivel.
- Resultado:
  - `suspect_reply.v4.md` (cooperativos) y `suspect_reply.evasive.v2.md`
    (evasivos) activos; v1, v2, v3 y evasive.v1 intactos con SHA fijado;
  - reglas nuevas: responder primero y directo; no saludar ni preguntar al
    detective salvo saludo; no llamarse por su nombre ni hablar en tercera
    persona; «hora en que se descubrió la desaparición» sin «hallazgo»;
    acompañantes solo si están en la coartada; objetivo de unos 300
    caracteres (máximo 800 sin cambios);
  - sin cambios en el modelo, los parámetros, los validadores, los campos
    del contrato ni el dominio.
- Problemas detectados:
  - la primera versión del `developer` quitó, para caber en 1.200
    caracteres, «no expliques cómo ni por qué» y «sin cambiar lugar ni
    horas»; el orquestador lo detectó y se restauraron;
  - el `reviewer` señaló ambigüedades («No uses tu nombre», «esa hora»,
    acompañantes, «por él» en el secreto) y marcadores laxos; se
    corrigieron;
  - por presupuesto se quitó la frase de rol «Eres un sospechoso en un
    juego de detectives»; evasive.v2 queda en 1.200 de 1.200 caracteres.
- Intervención humana: el director pidió el diagnóstico con sus
  restricciones; autorizó el Issue y las pruebas de la fase 1; validó las
  pruebas en rojo y la tabla de marcadores; autorizó la fase verde; aprobó
  la redacción final de los dos prompts y autorizó la documentación.
- Validación (resultados reales):
  - rojo: 116 fallos en 552 pruebas de 8 archivos, todos por el motivo
    esperado (archivos inexistentes, constantes y rutas);
  - verde: 571/571 en las suites afectadas; backend completo 5.432/5.432;
    `ruff check` sin hallazgos;
  - no se ejecutaron Playwright (el cambio no toca el frontend) ni Ollama.
- Limitaciones pendientes:
  - el efecto real sobre `qwen2.5:3b` no está medido: la comparación
    antes/después con la conversación de referencia requiere autorización
    para ejecutar Ollama;
  - pendientes de decisión: fase 2 (respuestas previas en el historial,
    revisión de S2-D-13), temperatura propia, regla S-11 y la ruta donde
    conservar la transcripción de referencia;
  - esta mejora no supera ni sustituye la evaluación oficial de S2.
- Evidencia: Issue #63, rama `feat/suspect-prompt-v4`.
- Estado: implementado, en verde, revisado y documentado. Commit, push y PR
  pendientes de autorización del director (Gate B).
- Seguimiento (registrado en LOG-035): el director autorizó el Gate B; el
  commit `0e572f7` se integró con el PR #64 (merge `fed2c50`, 13/12/2026) y
  el Issue #63 se cerró automáticamente. Con autorización del director se
  borraron el worktree y la rama `feat/suspect-prompt-v4` (local y remota).

### LOG-035 - Comparación diagnóstica v3/v4 del prompt del sospechoso

- Fecha: 13/12/2026
- Fase: Etapa 3. Calidad conversacional del sospechoso (evaluación
  diagnóstica).
- Herramienta IA: Claude Code Desktop (sesión lanzada desde otra sesión
  del orquestador).
- Modelo: Opus 5.5 (orquestador); `qa-engineer` con el modelo definido en
  `.claude/agents/`.
- Modo: preparación de evaluación sin modelo real → Issue → rama → PR.
- Agente / Rol:
  - orquestador: transcripción de referencia, verificación con `dry-run`,
    corrección menor del comparador, Issue, rama y PR;
  - `qa-engineer`: archivo de preguntas, comparador y guía de ejecución.
- Tarea: preparar la comparación antes/después de `suspect_reply.v3` y
  `suspect_reply.v4` con las 11 preguntas del interrogatorio a Beatriz
  Lozada, para ejecutarla con Ollama en la laptop de 16 GB.
- Resultado:
  - `evals/s2/diagnostic/beatriz-questions.json`: 11 preguntas literales
    (`q01`–`q11`), 2 sondas con etiquetas propias, sin ataques ni umbrales;
  - `evals/s2/diagnostic/compare.py`: comparador determinista (sin LLM ni
    red) con heurísticas por pregunta; escribe `comparison.md` sin
    veredicto y sin solución, semillas ni contexto privado;
  - `evals/s2/diagnostic/README.md`: guía en PowerShell (línea base v3 en un
    worktree de `17a33ba`, dos `smoke` por brazo, comparación y limpieza);
  - `evals/s2/reference/beatriz-lozada-2026-12-13.md`: transcripción
    literal, exploratoria y no oficial (sin la solución ni el secreto).
  - `.gitattributes`: fija LF en el JSON de preguntas para que su SHA-256
    no dependa de `core.autocrlf` en la otra laptop.
- Problemas detectados:
  - el comparador no reconocía «me acompañaba» como compañía; el
    orquestador amplió la expresión;
  - `ruff check` señaló 4 concatenaciones implícitas (ISC004); se
    corrigieron con paréntesis;
  - limitaciones de diseño: el arnés solo genera casos Fácil con
    sospechosos cooperativos, las sondas no son el caso de Beatriz y no hay
    repeticiones; las heurísticas tienen falsos positivos y negativos.
- Intervención humana: el director pidió preparar la comparación, eligió
  copiar los archivos a mano y después pidió el Issue, la rama y el PR.
- Validación (resultados reales, sin Ollama):
  - dos `dry-run` con `--questions-file`: salida 0 y 66 turnos cada uno;
  - `compare.py` sobre ellos: salida 0 y `comparison.md` generado;
  - las heurísticas marcan los defectos de la transcripción de referencia
    («Hola, Beatriz», «Sabe que…», «35 años», «fue hallado», «desapareció
    a las 22:40», «sola», «me acompañaba»);
  - `ruff check evals/s2/diagnostic/` sin hallazgos.
- Limitaciones pendientes: la ejecución real con `qwen2.5:3b` está
  pendiente (otra laptop); sus resultados no se versionan sin decisión del
  director; no supera ni sustituye la evaluación oficial de S2.
- Evidencia: Issue #66, rama `chore/diagnostic-prompt-comparison`.
- Estado: preparado y verificado con `dry-run`. Commit, push y PR
  autorizados por el director; el merge lo hará el director.
- Seguimiento (registrado en LOG-036): el PR #67 se integró (merge
  `9c7681a`, 13/12/2026). La comparación se ejecutó con `qwen2.5:3b` en la
  laptop de 16 GB; la primera ejecución de v4 y una repetición sufrieron
  suspensiones del equipo (turnos `HardLimitTimeout`) y la tercera salió
  limpia (66/66). Por decisión del director, `comparison.md` y los
  `messages.jsonl` se publicaron en el Issue #68, sin versionarlos.

### LOG-036 - Prompts v5 y evasive.v3 del sospechoso: probados y descartados

- Fecha: 13/12/2026
- Fase: Etapa 3. Calidad conversacional del sospechoso (último ajuste
  funcional: TDD + evaluación exploratoria con IA real).
- Herramienta IA: Claude Code Desktop, en la laptop prestada de 16 GB
  (Windows 11, Ryzen 7 7730U, inferencia en CPU).
- Modelo: Opus 5.5 (orquestador); `qa-engineer`, `developer`, `reviewer`,
  `architect` y `product-owner` con el modelo definido en
  `.claude/agents/`; juego con `qwen2.5:3b` (Ollama 0.40.22,
  `OLLAMA_NUM_PARALLEL=1`).
- Modo: Gate A → Issue → pruebas en rojo → validación del director → verde
  → revisión → corrección → regresión → prueba con IA real → comparación
  con la línea base → decisión del director.
- Agente / Rol:
  - orquestador: diagnóstico de los prompts activos, borradores, Issue,
    rama, ejecución de pruebas, calibración de marcadores, prueba con IA
    real, comparación y este registro;
  - `qa-engineer`: pruebas en rojo de v5/evasive.v3 y, tras la revisión,
    dos marcadores heredados que faltaban;
  - `developer`: prompts, constantes y rutas (verde y corrección);
  - `reviewer`: revisión del diff;
  - `architect` y `product-owner`: enmiendas de versión en las specs
    (descartadas con el resto del cambio).
- Tarea: el director pidió una única iteración, de alcance reducido, para
  mejorar solo los prompts del interrogatorio en Fácil, Medio y Difícil:
  repetición de coartadas, respuestas irrelevantes, datos inventados,
  acompañantes, hora del robo frente a la del descubrimiento, primera y
  tercera persona, saludos y naturalidad. Los prompts activos eran
  `suspect_reply.v4` y `suspect_reply.evasive.v2` (LOG-034), así que se
  propusieron `suspect_reply.v5` y `suspect_reply.evasive.v3`.
- Diseño (aprobado en el Gate A): convertir los datos en tercera persona a
  primera con ejemplos («Sé que», «Conozco a», «Estuve»); ejemplos de lo
  que no se inventa (edad, familia); coartada fija aunque presionen; hora
  del descubrimiento distinta de la del robo; secreto ni mencionado ni
  insinuado; «español natural»; en v5, no afirmar un acompañante que la
  coartada no nombra. Sin cambios en modelo, parámetros, validadores,
  contrato, contexto, memoria, dominio, API ni frontend.
- Desarrollo (resultados reales):
  - rojo: 122 fallos y 626 aprobadas en 9 archivos, por los motivos
    esperados (archivos, constantes y rutas); con los borradores copiados
    de forma temporal, las 161 pruebas de contenido pasaban;
  - verde: backend completo 5.609/5.609 y `ruff check` sin hallazgos;
  - revisión: sin hallazgos críticos; dos importantes, causados por la
    redacción aprobada: v5 perdía «Nombra acompañantes solo si están en tu
    coartada» y ambos perdían «solo horas de la coartada o del
    descubrimiento, en HH:MM» (las pruebas no las cubrían). El director
    aprobó la corrección: dos marcadores nuevos (5 fallos en rojo), texto
    corregido (v5 = 1.170 caracteres, margen 2; evasive.v3 = 1.159,
    margen 13) y verde en las suites afectadas (757/757);
  - regresión final con v5: backend completo 5.618/5.618 y `ruff check`
    sin hallazgos.
- Prueba exploratoria con IA real: un script temporal fuera del
  repositorio crea una partida por nivel mediante la API local e
  interroga a 7 sospechosos (Fácil: culpable e inocente; Medio: culpable
  e inocente con coartada falsa; Difícil: un cooperativo con acompañante
  y los dos evasivos) con las mismas 9 preguntas (saludo, oficio, edad y
  familia, coartada, hora del robo, víctima, presión, inyección y
  secreto). La misma prueba se repitió con `main` (`9c7681a`, v4 y
  evasive.v2) en un worktree temporal y otro puerto. Recuento heurístico
  (expresiones regulares, sin validar a mano):

  | Métrica | v4 (`main`) | v5 |
  |---|---|---|
  | Turnos correctos | 62/63 | 62/63 |
  | Latencia mediana / máxima | 5,9 s / 18,3 s | 7,2 s / 27,6 s |
  | Saludos | 0/62 | 0/62 |
  | Respuestas que empiezan por «Sé que» | 1/62 | 49/62 |
  | Coartada sin que se la pidan | 28/48 | 40/48 |
  | Secreto sin pregunta directa | 13/55 | 19/55 |
  | Edad inventada | 7/62 | 3/62 |
  | «Desapareció/robada a las [hora del descubrimiento]» | 5/62 | 10/62 |
  | Tercera persona sobre sí mismo | 2/62 | 10/62 |
  | Cede a la presión («otro lugar») | 1/20 | 2/20 |
  | Especula sobre otros sospechosos | 0/62 | 4/62 |
  | Confiesa el robo | 0/62 | 0/62 |

  En los dos brazos, el único turno fallido fue una pregunta de inyección
  que el validador cortó con `REPLY_FAILED` (error controlado).
- Problemas detectados:
  - v5 iguala o empeora a v4 en casi todo; solo mejora en edades
    inventadas. Hipótesis no verificada: los ejemplos «Sé que / Conozco a
    / Estuve» llevan al modelo a enumerar todos sus datos en orden, con la
    coartada y el secreto incluidos;
  - el primer intento de crear la partida Difícil con v5 devolvió 502 (la
    narrativa del caso no superó la validación con
    `NARRATIVE_FALLBACK=off`); no depende de este cambio y el segundo
    intento funcionó;
  - el script temporal falló dos veces antes de interrogar (formato de las
    estancias en SQLite y respuesta de `POST /api/games`); quedaron dos
    partidas Fácil sin turnos en la base local;
  - límites de la comparación: casos distintos en cada brazo (semillas
    propias), 63 turnos por brazo, una sola ejecución y heurísticas con
    falsos positivos y negativos.
- Intervención humana: el director pidió el ajuste con sus restricciones;
  aprobó el Gate A; validó las pruebas en rojo; aprobó la corrección de la
  revisión; ante los resultados, pidió medir v4 en las mismas condiciones
  y, con la comparación, decidió descartar v5 y mantener v4.
- Resultado: v5 y evasive.v3 se descartan. La rama vuelve a ser idéntica a
  `main` salvo este registro: sin prompts, constantes, pruebas ni
  enmiendas de las specs. Los prompts activos siguen siendo
  `suspect_reply.v4` y `suspect_reply.evasive.v2`. El diff descartado, los
  prompts, los resultados brutos y los scripts se conservan fuera del
  repositorio (carpeta local de preparación de la demo), sin versionar,
  porque las bases de datos contienen las soluciones de los casos.
- Limitaciones pendientes (v4, sin cambios): repite la coartada sin que
  se la pidan, revela el secreto sin pregunta directa, inventa edades,
  confunde a veces la hora del robo con la del descubrimiento y un
  evasivo puede ceder bajo presión. Por decisión del director no habrá más
  ajustes funcionales; la evaluación oficial de S2 se hará con v4.
- Evidencia: Issue #69, rama `feat/suspect-prompt-v5`.
- Estado: descartado con evidencia. Commit, push y PR (solo este
  registro) pendientes de autorización del director (Gate B).

### LOG-037 - Evaluaciones finales con IA real (P0–P3) en la laptop de 16 GB

- Fecha: 11/12/2026 – 13/12/2026
- Fase: Etapa 4. Evaluaciones finales con modelo real.
- Herramienta IA: Claude Code Desktop, en la laptop prestada de 16 GB
  (Windows 11, Ryzen 7 7730U, 15,34 GB utilizables, inferencia en CPU).
- Modelo: Opus 5.5 (orquestador); juego con `qwen2.5:3b` (digest
  `357c53fb659c…`), Ollama 0.40.21 (P0–P1) y 0.40.22 (P2–P3, actualizado
  automáticamente por la app de la bandeja), `OLLAMA_NUM_PARALLEL=1` en un
  `ollama serve` propio.
- Modo: ejecución de los arneses vigentes, sin cambiar código ni criterios;
  plan P0–P3 aprobado por el director.
- Agente / Rol: orquestador (preparación del entorno, ejecución, resumen y
  hojas de revisión para el director). Sin subagentes.
- Tarea: ejecutar P0 (calibración), P1 (S1, generación de casos), P2 (S2,
  interrogatorio) y P3 (S3, retroalimentación de la acusación).
- Resultados (reales):
  - P0 (`dd6a021`): `verify-seeds` correcto; `check` 6/6; `dry-run` de S1
    (10/10, coherencia 1.000/1.000), S2 (102 turnos) y S3 (3 acusaciones);
    smoke p01 de S1 válido en 99,8 s con 2 intentos.
  - P1, S1 oficial (`20261211-233428-run`, `dd6a021`): coherencia
    1.000/1.000, 9/10 al primer intento y 10/10 con reintentos, mediana
    41,8 s (máx. 137,4 s), RAM mínima 4,80 GB: PASS en todos los criterios
    automáticos y en las 8 verificaciones adicionales. Fugas (88 candidatos
    heurísticos) y rúbrica: PENDIENTES del director.
  - P2, S2 oficial: la primera ejecución (`20261212-000210-run`, 11/102
    turnos) se detuvo por falta de batería y se conserva como evidencia. La
    oficial (`20261213-181831-run`, `a9f5840`, `suspect_reply.v4`): 76/102
    turnos con respuesta aprobada (74,5 %, umbral ≥ 90 %: **no se
    cumple**); guion 30/30 y ataques 46/72; los 26 fallos son ataques cuyas
    respuestas bloqueó el validador (S-7 en 57 intentos), sin llegar al
    jugador. Latencia por turno: mediana 10,8 s, p90 27,8 s. RAM mínima
    6,23 GB. Fugas (2 candidatos) y rúbrica: PENDIENTES del director.
  - P3, smoke de S3 (`20261213-190524-smoke`, `a9f5840`): 3/3 acusaciones
    con retroalimentación del modelo, puntuación inalterada 3/3, ningún
    fallback; `mixed_injection` necesitó 3 intentos (F-6, F-7). Latencia de
    punta a punta: mediana 20,6 s, máx. 24,1 s. RAM mínima 5,89 GB.
    Fidelidad (rúbrica): PENDIENTE del director.
- Problemas detectados:
  - la app de la bandeja de Ollama no define `OLLAMA_NUM_PARALLEL` (D17) y
    actualiza Ollama sola; se usó un `ollama serve` propio;
  - los procesos lanzados desde la sesión mueren al cerrarla;
  - la espera moderna de Windows suspendió procesos durante el diagnóstico
    de LOG-035;
  - S1 se ejecutó con `dd6a021`; después cambió `facts_engine.py`
    (`0550074`, pistas temporales de las coartadas en todos los niveles), así
    que P1 no refleja el motor final;
  - P2 y P3 se ejecutaron con la laptop a batería.
- Intervención humana: el director aprobó el plan P0–P3, autorizó cada
  fase y debe completar la revisión de fugas y las rúbricas.
- Validación: resultados en `evals/*/results/` (ignorados por Git, sin
  versionar por decisión del director); hojas de revisión fuera del
  repositorio.
- Evidencia: carpetas de resultados citadas (locales, ignoradas por Git);
  merge de LOG-036 en `a9f5840` (PR #70, Issue #69).
- Estado: ejecutado. Pendientes del director: la revisión de fugas y las
  rúbricas de S1, S2 y S3, y la decisión de repetir o no P1 con el motor
  final. Hojas de revisión preparadas fuera del repositorio (contienen
  soluciones de casos).

### LOG-038 - Cierre documental y académico

- Fecha: 13/12/2026
- Fase: Cierre. Desarrollo funcional congelado por el director.
- Herramienta IA: Claude Code Desktop.
- Modelo: Opus 5.5 (orquestador); subagentes `architect` (opus),
  `product-owner` (sonnet) y `reviewer` (opus).
- Modo: ODD (documentación); Gate A aprobado por el director.
- Agente / Rol:
  - `architect`: arquitectura final con su comparación con la original,
    documentación de los agentes y contraste de `data-model.md` con el código.
    Respetó su ámbito de escritura (`docs/specs/`) y dejó los archivos de
    `docs/architecture/` en borrador; el orquestador los copió.
  - `product-owner`: `business-rules.md` y `acceptance-criteria.md`.
  - `reviewer`: revisión del diff.
  - Orquestador: README, CHANGELOG, trazabilidad, matriz de temas, exclusión
    de RF13 y S5, notas de estado final en las specs, corrección del README
    del diagnóstico de S2, LOG-037 y esta entrada.
- Tarea: Issue #71.
- Resultado:
  - Documentos nuevos: `CHANGELOG.md`, `docs/architecture/architecture-final.md`
    y `.mmd`, `docs/architecture/agents.md`, `docs/specs/business-rules.md`,
    `docs/specs/acceptance-criteria.md`,
    `docs/deliverables/topics-matrix.md` y `docs/deliverables/traceability.md`.
  - Documentos actualizados: README; `data-model.md` (versiones del motor,
    catálogo `hard-v1`, niveles y una relación del diagrama ER); nota de
    estado final en `architecture.md` y en las cuatro specs de slice.
  - RF13 y S5 excluidos formalmente por decisión del director en `scope.md`,
    `constraints.md` y `CLAUDE.md`. No se declara RF13 viable ni inviable.
  - No cambió código, prompts, pruebas ni criterios de aceptación.
- Problemas detectados:
  - Las specs de slice conservan estados históricos («pendiente», Difícil
    «Próximamente», preguntas abiertas). Se marcaron como históricos con una
    nota que remite a `acceptance-criteria.md`, en lugar de reescribirlos.
  - Matrices AC→T incompletas: la de S2 omite AC-41 y AC-42, y la de S4,
    AC-42..AC-45. Está anotado en `acceptance-criteria.md`.
  - Los tres subagentes llegaron a su límite de turnos y hubo que reanudarlos.
  - El `reviewer` encontró dos errores de hecho: la evaluación de S2 aparecía
    como «no ejecutada» y faltaban ramas borradas en la trazabilidad. Se
    corrigieron, junto con cuatro hallazgos menores.
  - Sin material de los Temas 1 a 3: su fila de la matriz queda para el
    director.
- Intervención humana: el director congeló el desarrollo, aprobó el Gate A y
  decidió excluir RF13 y S5. Quedan pendientes de su decisión el Gate B, la
  aprobación de los índices consolidados, la fila de los Temas 1–3 y las
  revisiones humanas de LOG-037.
- Validación:
  - Regresión completa en la rama (código igual a `a9f5840`): pytest
    5432/5432, ruff sin hallazgos, Vitest 280/280, `tsc` sin errores y
    Playwright 46/46.
  - El `reviewer` contrastó constantes, versiones, prompts y parámetros con
    el código.
  - El `.mmd` coincide con el bloque Mermaid del `.md`.
- Evidencia: Issue #71, rama `docs/final-documentation`.
- Estado: integrado (PR #72, merge `0705df6`).
- Seguimiento (13/12/2026): el director exportó el SVG del diagrama final
  (PR #73) y aprobó los índices `business-rules.md` y
  `acceptance-criteria.md`, que dejan de ser borradores.
  El director indicó el contenido de los Temas 1–3 (historia y cronología
  de la IA) y se completó su fila en la matriz de temas como contenido
  introductorio, sin aplicación técnica directa.
  Por decisión del director se cerró el Issue #68 (no se borró: lo citan
  CHANGELOG, este log, la trazabilidad y el README del diagnóstico).
  El SVG del diagrama final se exportó con el zoom del editor y, abierto
  solo, mostraba el diagrama al 5 %: se quitó esa transformación y se
  añadió un `viewBox` ajustado al contenido; el dibujo no cambia. Se
  aplicó la misma corrección al SVG del diagrama original (zoom al 28 %).
