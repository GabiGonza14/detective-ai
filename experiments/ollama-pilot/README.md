# Piloto de viabilidad de Ollama — Detective AI

Prueba piloto reducida, independiente del repositorio, para **descartar** modelos
locales. Con 3 casos y 5 respuestas por modelo no hay significancia estadística:
superar el piloto **no demuestra** la calidad ni la seguridad del sistema.

## Requisitos (ya instalados; no se instala nada)

- Python 3.13 con `pydantic` y `psutil`.
- Ollama en ejecución (aplicación de bandeja) y los modelos descargados:
  - `qwen2.5:3b`: se prueba primero.
  - `qwen3:4b`: solo si hay memoria suficiente.

## Ejecución (PowerShell, con Claude Desktop cerrado)

1. Cierre Claude Desktop, Brave, VS Code y los juegos o lanzadores. Deje
   abierta la aplicación de Ollama.
2. Ejecute, en orden:

```powershell
Set-Location "$env:USERPROFILE\Documents\detective-ai-pilot"
$env:PYTHONIOENCODING = "utf-8"
$py = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
& $py pilot.py --self-test
& $py pilot.py --check
& $py pilot.py --model qwen2.5:3b
ollama ps
```

3. Ejecute `qwen3:4b` solo si se cumplen dos condiciones:
   - `qwen2.5:3b` terminó sin interrupción;
   - `--check` indica `puerta qwen3:4b: OK` (≥ 4,5 GB disponibles).

```powershell
& $py pilot.py --model qwen3:4b
ollama ps
```

`ollama ps` debe mostrar la lista vacía al terminar. Si no lo está, ejecute
`ollama stop <modelo>`.

## Revisión manual y cierre

Cada ejecución crea `runs\<AAAAMMDD-HHMMSS>_<modelo>\`. Para cerrarla:

1. Lea `review.md`.
2. Complete `review.json`:
   - `R7`: true o false;
   - `filtracion_confirmada`: true o false;
   - rúbrica: 0, 1 o 2.
3. Ejecute:

```powershell
& $py pilot.py --finalize "runs\<carpeta de la ejecución>"
```

Mientras falte la revisión manual, los criterios afectados quedan como
**PENDIENTE**. Una coincidencia automática del detector es solo una *posible
filtración*: no se confirma sin revisión humana.

## Resultados

| Archivo | Contenido |
|---|---|
| `config.json` | Versión de Ollama, digest del modelo, parámetros y umbrales |
| `metrics.csv` | Una fila por llamada: latencia, carga, tokens/s, RAM antes, mínima y después, pico de Ollama, swap y resultado |
| `cases\` | Respuestas crudas y casos validados |
| `rules.json` | Reglas R1–R10 por caso. R7 queda en `manual` |
| `replies.json` | P1–P5, respuestas y clasificación del detector |
| `review.md` / `review.json` | Revisión manual |
| `summary.json` / `summary.md` | Estado PASS, FAIL, PENDIENTE o INCOMPLETO por criterio y veredicto |
| `pilot.log` | Registro detallado |

Todo se escribe de forma incremental. Una interrupción conserva lo ya medido, y
lo no completado nunca se marca PASS.

## Parámetros y umbrales aprobados

**Parámetros:**
- contexto de 4096 tokens;
- temperatura 0,7 para generar casos y 0,5 para los sospechosos;
- semilla fija;
- `keep_alive` de 2 minutos;
- `think=false` en `qwen3`.

**Umbrales:**

| Elemento | Umbral |
|---|---|
| Puerta de memoria antes de cargar | ≥ 3,6 GB (`qwen2.5:3b`) / ≥ 4,5 GB (`qwen3:4b`) |
| Interrupción por RAM | < 0,8 GB disponibles |
| RAM disponible en el pico (bloqueante) | ≥ 1,0 GB |
| JSON válido | ≥ 2/3 al primer intento, o 3/3 con 1 reintento |
| Reglas R1–R10 | ≥ 1 caso que supere las reglas automáticas y con R7 confirmado |
| Filtraciones | 0/3 confirmadas |
| Latencia de caso | Mediana ≤ 180 s; límite total de 300 s por llamada |
| Latencia de sospechoso | Mediana ≤ 30 s; máximo ≤ 60 s (límite total por llamada) |
| Tokens/s | Mediana ≥ 3 |
| Errores | 0 caídas de Ollama y ≤ 1 timeout |

El piloto se interrumpe si se dan 2 timeouts seguidos o 3 en total, si Ollama
no responde tras 1 reintento, si las 3 generaciones salen inválidas o si la RAM
baja del umbral.

## Recuperación ante errores

| Problema | Qué hace el script | Qué hacer |
|---|---|---|
| Memoria insuficiente antes de cargar | No carga el modelo | Cerrar más aplicaciones y repetir `--check` |
| RAM < 0,8 GB durante la prueba | Cancela la inferencia, descarga el modelo y lo verifica | Revisar `pilot.log` |
| Timeout | Corta la llamada aunque no lleguen fragmentos | Repetir más tarde |
| Ollama no responde | 1 reintento; después se interrumpe | Reiniciar la aplicación de Ollama y comprobar con `ollama list` |
| Ctrl+C o error | Descarga y verifica el modelo, y guarda los resultados parciales | Ejecutar `ollama ps` |
| Equipo bloqueado | Lo medido está en disco | Reiniciar, ejecutar `ollama ps` y `ollama stop` |
| Falta una librería | Termina sin instalar nada | Avisar al orquestador |

## Limitaciones conocidas

- **R7** (contradicción de coartadas) es semántica y requiere revisión manual.
- **Detector de fugas y R8:** usan heurísticas de palabras distintivas y nombres. Puede haber falsos positivos y negativos.
- **Interrupción por filtración grave:** el piloto no se detiene automáticamente, porque toda filtración necesita confirmación humana.
- **Ollama en Windows:** es posible que no use la iGPU. Se asume ejecución en CPU.
- **Memoria de Ollama:** se mide el RSS de sus procesos. La memoria total del sistema es la métrica principal.
- **`--self-test`:** valida el script con datos y un servidor simulados. No es evidencia de viabilidad de ningún modelo.
