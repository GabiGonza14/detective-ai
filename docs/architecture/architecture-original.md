# Arquitectura original — Detective AI

> **Arquitectura propuesta (original) — 2 de diciembre de 2026.**
> Nada de lo descrito está implementado ni probado.

## 1. Estado

- **Tipo:** propuesta original de referencia (Issue #8). No implementada.
- **Uso:** línea base para compararla con la arquitectura final al cierre del
  proyecto (entregable académico: diagrama original y final).
- **Decisiones de stack:** aprobadas provisionalmente por el director y sujetas
  a validación experimental (sección 8 y sección 10).

## 2. Diagrama

- Fuente Mermaid: [`architecture-original.mmd`](architecture-original.mmd).
- Imágenes exportadas por el director desde Mermaid Live Editor:
  [`architecture-original.png`](../deliverables/preliminary/architecture-original.png)
  y [`architecture-original.svg`](../deliverables/preliminary/architecture-original.svg).
- Vista de alto nivel: agrupa componentes; el detalle está en las secciones 3 a 7.

```mermaid
---
title: "Arquitectura propuesta (original) — 2 de diciembre de 2026"
config:
  theme: neutral
  flowchart:
    nodeSpacing: 30
    rankSpacing: 45
---
flowchart LR
    subgraph DEV["A. Entorno de desarrollo"]
        DIR["Director humano<br/>decide y aprueba"]
        CC["Claude Code<br/>orquestador · CLAUDE.md y Skills"]
        SUB["Subagentes de desarrollo<br/>product-owner · architect · developer<br/>qa-engineer · reviewer"]
        ART["docs/specs, pruebas y GitHub<br/>Pytest · Vitest · Playwright"]
    end

    subgraph RUN["B. Entorno de ejecución local"]
        USR["Jugador<br/>navegador web"]
        SPA["React + TypeScript + Vite<br/>sin solución en partida"]

        subgraph BACK["Backend FastAPI + Pydantic"]
            API["API REST FastAPI<br/>validación de entrada"]

            subgraph ENGINE["Motor del juego - dominio determinista"]
                ORQ["Orquestador de partida<br/>orquestación propia"]
                RULES["Reglas y validaciones<br/>nivel, pistas, esquema<br/>coherencia determinista"]
                CTX["Memoria contextual<br/>contexto autorizado<br/>control de fugas"]
                REPO["Repositorio<br/>solución inmutable"]
                FALLBK["Imágenes predeterminadas<br/>fallback"]
            end

            AGT["Agentes del videojuego<br/>Generador de casos · Sospechoso ×N<br/>Evaluador de acusación · Pistas · Imágenes"]
            ADP["Capa de IA<br/>puerto y cliente MCP"]
        end

        subgraph MCP["Servidor MCP detective-ai-gateway"]
            TOOLS["Herramientas, no agentes<br/>case_generate · suspect_reply · hint_generate<br/>accusation_feedback · image_generate"]
        end

        subgraph GEN["Generación local"]
            OLL["Ollama<br/>LLM local, modelo por validar"]
            IMGGEN["Imágenes locales RF13<br/>VIABILIDAD PENDIENTE"]
        end

        subgraph DB["Persistencia SQLite"]
            DB_PUB["Partida y conversaciones<br/>aisladas por sospechoso"]
            DB_SOL["Solución y contexto privado<br/>tablas separadas<br/>restricción en el backend"]
        end
    end

    DIR -->|"aprueba"| CC
    CC -->|"delega"| SUB
    CC -->|"pruebas y Git"| ART
    SUB -.->|"construyen y verifican"| ORQ

    USR -->|"acciones"| SPA
    SPA -->|"JSON sin solución"| API
    API <--> ORQ
    ORQ -->|"coordina"| AGT
    RULES <-->|"valida salidas"| AGT
    CTX -->|"contexto autorizado"| AGT
    REPO -.->|"solución tras acusación"| AGT
    FALLBK -.->|"si falla RF13"| AGT
    REPO -->|"estado"| DB_PUB
    REPO -->|"acceso restringido"| DB_SOL
    AGT -->|"solicitudes"| ADP
    ADP -->|"stdio"| TOOLS
    TOOLS -->|"texto"| OLL
    TOOLS -.->|"imágenes"| IMGGEN

    classDef dev fill:#eef2f7,stroke:#64748b,color:#0f172a
    classDef ui fill:#dbeafe,stroke:#3b82f6,color:#0f172a
    classDef engine fill:#dcfce7,stroke:#16a34a,color:#052e16
    classDef gameAgent fill:#ffedd5,stroke:#ea580c,color:#431407
    classDef mcpTool fill:#ccfbf1,stroke:#0d9488,color:#042f2e
    classDef provider fill:#ede9fe,stroke:#7c3aed,color:#2e1065
    classDef data fill:#fef9c3,stroke:#ca8a04,color:#422006
    classDef restricted fill:#fee2e2,stroke:#dc2626,stroke-width:3px,color:#450a0a
    classDef pending fill:#fffbeb,stroke:#d97706,stroke-width:2px,stroke-dasharray:6 4,color:#451a03
    classDef fallback fill:#f9fafb,stroke:#9ca3af,stroke-dasharray:3 3,color:#1f2937

    class DIR,CC,SUB,ART dev
    class USR,SPA,API ui
    class ORQ,RULES,CTX,REPO engine
    class AGT gameAgent
    class TOOLS mcpTool
    class ADP,OLL provider
    class DB_PUB data
    class DB_SOL restricted
    class IMGGEN pending
    class FALLBK fallback

    style DEV fill:#fafafa,stroke:#94a3b8
    style RUN fill:#ffffff,stroke:#94a3b8
    style BACK fill:#f8fafc,stroke:#64748b
    style ENGINE fill:#f0fdf4,stroke:#16a34a
    style MCP fill:#f0fdfa,stroke:#0d9488
    style GEN fill:#faf5ff,stroke:#7c3aed
    style DB fill:#fefce8,stroke:#ca8a04
```

### Leyenda

| Estilo | Significado |
|---|---|
| Gris azulado claro | Entorno de desarrollo: director, Claude Code, subagentes de desarrollo y artefactos |
| Azul | Interfaz y API: jugador, React y API REST FastAPI |
| Verde | Motor del juego: dominio determinista (reglas, validaciones, memoria, contexto autorizado, control de fugas, repositorio) |
| Naranja | Agentes del videojuego |
| Turquesa | Herramientas del servidor MCP (no son agentes) |
| Violeta | Acceso a IA y proveedor local: capa de IA con cliente MCP y Ollama |
| Amarillo | Datos de la partida en SQLite |
| Rojo, borde grueso | Solución y contexto privado restringidos |
| Ámbar, borde discontinuo | Viabilidad pendiente de evaluación (RF13) |
| Gris, borde discontinuo | Fallback de contingencia |
| Flecha discontinua | Relación condicional o de construcción |
| Flecha doble | Petición y respuesta validada |

## 3. Capas y componentes

**A. Tiempo de desarrollo.** El director decide y aprueba. Claude Code orquesta
a los subagentes de desarrollo (`.claude/agents/`), que trabajan con CLAUDE.md
y Skills como contexto. Las specs viven en `docs/specs/`; solo el orquestador
ejecuta pruebas y operaciones de Git y GitHub, con autorización. Este bloque
no forma parte del sistema en ejecución.

**B. Tiempo de ejecución (local).**

| Capa | Componentes | Responsabilidad |
|---|---|---|
| Interfaz | SPA React + TypeScript + Vite | Presentación; nunca recibe la solución durante la partida |
| API | FastAPI + Pydantic | Contratos HTTP, validación y límites de las entradas del jugador |
| Dominio (Motor del juego) | Orquestador de partida, reglas, validación de esquema, validador de coherencia, control de fugas, memoria, repositorio, imágenes predeterminadas | Reglas de negocio y validaciones deterministas; valida toda salida del modelo; no depende de ningún proveedor de IA |
| Agentes del videojuego | Generador de casos, Sospechoso, Evaluador, Pistas, Imágenes | Componentes de la aplicación con rol y contexto acotados |
| IA | Puerto de IA, adaptador cliente MCP | Aísla al dominio del proveedor |
| Frontera MCP | Servidor `detective-ai-gateway` | Expone las capacidades generativas como herramientas |
| Generación local | Ollama; generador de imágenes (pendiente) | Inferencia local |
| Persistencia | SQLite | Estado de la partida, conversaciones y solución |

## 4. Agentes del videojuego frente a herramientas MCP

- Un **agente del videojuego** es un componente del backend con un rol, un
  contexto autorizado y reglas propias. El orquestador de partida los coordina
  y decide qué datos recibe cada uno.
- Una **herramienta MCP** es una operación expuesta por el servidor
  `detective-ai-gateway` que invoca una capacidad generativa. **Una herramienta
  MCP no es un agente**: no decide, no coordina y no accede a la base de datos;
  solo procesa los datos que recibe en su llamada.
- Los agentes llegan a las herramientas a través del puerto de IA y del
  adaptador cliente MCP (transporte **stdio**, aprobado provisionalmente). El
  servidor MCP es la frontera entre la aplicación y los modelos.
- El **Validador determinista de coherencia** no es un agente de IA: es código
  de dominio que aplica reglas verificables.

## 5. Flujo principal

1. El jugador elige el nivel de dificultad en la SPA; la API valida la petición.
2. El orquestador de partida pide un caso al Generador de casos, que invoca
   `case_generate`.
3. La salida pasa por la validación de esquema (reintento acotado o error
   controlado) y por el Validador determinista de coherencia con las reglas
   del nivel.
4. El caso aprobado se persiste; la solución queda fijada en su tabla separada
   y es inmutable durante la partida.
5. La SPA muestra el expediente y las evidencias públicas.
6. En el interrogatorio, la memoria contextual entrega al Sospechoso solo su
   ficha autorizada y su historial; la respuesta de `suspect_reply` pasa por el
   control de fugas antes de volver a la API.
7. Las pistas siguen las reglas del nivel y también pasan por el control de
   fugas.
8. Tras la acusación final, el repositorio entrega la solución al Evaluador,
   que invoca `accusation_feedback`; la API devuelve la retroalimentación y,
   solo entonces, la solución.

## 6. Aislamiento por operación

| Herramienta MCP | Agente que la usa | Recibe | Nunca recibe |
|---|---|---|---|
| `case_generate` | Generador de casos | Nivel y reglas del caso; produce la solución canónica | Datos de otras partidas |
| `suspect_reply` | Sospechoso (una instancia por sospechoso) | Su ficha autorizada, su historial y la pregunta del jugador como dato | La solución completa; contexto privado de otros sospechosos |
| `accusation_feedback` | Evaluador de la acusación | Acusación y solución, **solo tras la acusación final** | No se invoca durante la partida en curso |
| `hint_generate` | Pistas | Hechos filtrados según el nivel y el progreso | Culpable, método, motivo y cronología real |
| `image_generate` | Imágenes | Descripciones públicas aprobadas | Solución y contexto privado |

## 7. Persistencia, validación y control de fugas

- **SQLite** con la solución y el contexto privado de los sospechosos (secretos,
  coartadas falsas) en **tablas separadas**. SQLite no ofrece permisos nativos
  por tabla: la restricción la implementa el **backend** (repositorio de
  dominio). Solo entrega la solución al flujo de generación y al Evaluador tras
  la acusación, entrega a cada Sospechoso únicamente su contexto autorizado y
  permite al control de fugas una consulta interna, sin exponer esos datos.
  Ningún contrato de la API los expone durante la partida.
- La memoria conversacional se guarda aislada por sospechoso y por partida.
- **Validación de esquema:** toda salida del LLM se valida con Pydantic antes de
  usarse.
- **Validación determinista:** coherencia del caso y reglas del nivel se
  comprueban con código antes de iniciar la partida.
- **Control de fugas:** antes de devolver a la API las respuestas de
  sospechosos y las pistas, el dominio las contrasta, mediante una consulta
  interna al repositorio, con la solución y el contexto privado para detectar
  información no autorizada y contradicciones con los hechos canónicos. La
  calidad narrativa se medirá además con evals. El texto del jugador se trata
  como dato, no como instrucción.
- **Imágenes:** si la generación falla o no resulta viable, se usan imágenes
  predeterminadas. Es una contingencia que mantiene la investigación, **no**
  constituye cumplimiento de RF13.

## 8. Stack aprobado provisionalmente

| Ámbito | Elección |
|---|---|
| Interfaz | React + TypeScript + Vite |
| Backend | FastAPI + Pydantic |
| Persistencia | SQLite |
| IA local | Ollama |
| Orquestación de agentes del juego | Propia, en el dominio |
| Integración de IA | MCP SDK de Python, transporte stdio |
| Memoria | Memoria contextual estructurada |
| Pruebas | Pytest, Vitest, Playwright |
| Despliegue | Local, documentado |

Excluidos en ejecución: PostgreSQL, LangGraph, RAG, n8n y Docker.

## 9. Vertical slices aprobados

| Slice | RF | Resultado |
|---|---|---|
| S1 | RF01, RF02, RF03, RF06, RF12 (nivel fácil) | Caso generado, validado y consultable |
| S2 | RF04, RF05 | Interrogatorio con memoria por sospechoso |
| S3 | RF08, RF09 | Primera versión jugable de principio a fin |
| S4 | RF07, RF10, RF11, RF14 y niveles medio y difícil | Funcionalidades complementarias |
| S5 | RF13 | Imágenes generadas, según la evaluación de viabilidad |

## 10. Riesgos y decisiones pendientes de validación experimental

| Riesgo o decisión | Situación |
|---|---|
| RAM del equipo de referencia (7.69 GB) e iGPU Intel Iris Xe sin aceleración garantizada | Medir el consumo real de backend, servidor MCP y Ollama simultáneos |
| Modelo y parámetros de Ollama | Sin elegir; se medirán latencia, memoria y calidad antes de proponerlo |
| Latencia del interrogatorio y de la generación de casos | Por medir con evals |
| Ventana de contexto 2048 frente a 4096 tokens | Depende del modelo y de la RAM; por medir |
| Generación local de imágenes (RF13) | Viabilidad pendiente; no se declara viable ni inviable |
| Plan B: casos semiplantillados | Contingencia si la generación libre no supera la validación |
| Fugas de la solución o del contexto privado | Requiere evals de seguridad y de prompt injection |
