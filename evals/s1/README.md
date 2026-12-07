# Evaluación experimental S1 (T15–T16, Issue #24)

Arnés que mide `qwen2.5:3b` con el `GameService` real, `McpAiProvider` y
`GatewaySessionManager` (mismos parámetros que `backend/app/main.py`), SQLite
temporal y `fallback_enabled=False`. Criterios: plan §13 (NFR-6, NFR-9).

## Archivos

- `run_eval.py`: subcomandos `make-seeds`, `check`, `dry-run`, `smoke`, `cut`, `run`, `finalize`.
- `launch_eval.ps1`: launcher diferido (solo ASCII).
- `seeds.json`: se genera con `make-seeds` (nunca a mano); derivación aprobada, ver "Semillas".
- `results/<run_id>/`: artefactos de cada ejecución.

## Prompt activo y evidencias (D19)

El prompt activo es `backend/gateway/prompts/case_narrate.v3.md` (`PROMPT_VERSION =
"case_narrate.v3"`). Desde D19 las evidencias E1..E5 no van al LLM: ni en la solicitud, ni en el
prompt, ni en el esquema del borrador. Se publican con el `base_text` canónico del motor, que
las inserta la fusión (`merge_narrative`). El LLM solo redacta víctima, objeto, lugares y
sospechosos. Los prompts v1 y v2 se conservan sin cambios como histórico.

## Requisitos

- `backend/.venv` con mcp, anyio, httpx, pydantic, psutil y pytest (sin instalar nada más).
- Ollama con `qwen2.5:3b` y `OLLAMA_NUM_PARALLEL=1` (D17).
- Para las ejecuciones reales: **cerrar Claude Desktop y el navegador**. Puerta de RAM:
  ≥ 3,6 GB disponibles antes de la primera llamada; aborto controlado si baja de 1,0 GB.
- Nunca se imprime una semilla: la consola y los logs usan `s01..s10`.

## Comandos

Prefijo: `backend\.venv\Scripts\python.exe -I -X utf8 -u evals\s1\run_eval.py`

| Comando | Qué hace | ¿Llama a Ollama? |
|---|---|---|
| `make-seeds` | Escribe `seeds.json` (no sobrescribe sin `--force`) | No |
| `check` | Ollama, digest, `/api/ps` vacío, RAM, gateways previos, `OLLAMA_NUM_PARALLEL` | Solo lecturas |
| `dry-run` | Todo el flujo con proveedor simulado; produce todos los artefactos | No |
| `verify-seeds` | Recalcula `seeds.json` y comprueba fórmula, rangos, duplicados, separación motor/narrativa, sondas ≠ oficiales y BD del arnés ≠ BD normal (sin imprimir valores; código ≠ 0 si falla) | No |
| `smoke [--probe-index N]` (defecto 1) | 1 caso real con la semilla de sonda `pNN` | Sí |
| `cut [--probe-index N --cut-timeout-s 30 --cancel-after-s 20 --sample-s 30]` (defecto 2) | (a) corte por timeout del cliente + CPU y `/api/ps` cada 1 s durante 30 s; (c) recuperación; (b) cancelación externa; (d) dos `create_game` simultáneos | Sí |
| `run` | NFR-6 con las 10 semillas | Sí |
| `finalize --run-dir <carpeta>` | Criterios PASS/FAIL/PENDING, `summary.md`, `SHA256SUMS.txt` | No |

Códigos de salida: 0 ok, 1 fallo, 2 uso, 3 puerta de RAM, 4 aborto por RAM, 5 interrumpido.

## Ejecución autónoma (launcher)

`launch_eval.ps1 -Mode smoke|cut|run [-ProbeIndex N] [-StartOllama]` espera a que cierre Claude
(máx. 5 min, no cierra nada), espera 30 s, avisa de procesos pesados (sin cerrarlos), ejecuta
`check`, la puerta de RAM y el modo; después verifica la descarga solo por HTTP
(`/api/ps` y `POST /api/generate` con `keep_alive: 0`, todas las llamadas con timeout; nunca invoca
el CLI `ollama`, que en Windows puede arrancar la app de escritorio) y escribe
`results/launcher_<sello>.log` y `.status`. El estado se escribe siempre (bloque `finally`),
también con Ctrl+C o una excepción. No se cierra solo.

`-StartOllama` (autorizado por el director) lanza `ollama serve` con `OLLAMA_NUM_PARALLEL=1` solo
en el entorno de ese proceso. Solo arranca si el puerto 11434 está libre y no existe ningún proceso
`ollama`; si ya hay uno, lo usa (espera hasta 30 s a que responda) y avisa. Tras arrancar, comprueba
que no terminó y que el dueño del puerto es ese proceso o un hijo suyo. Al terminar solo lo detiene
a través de su propio objeto `Process` (sigue vivo y con el mismo `StartTime`); nunca por un PID
suelto. El comando WMI para lanzarlo fuera del job object de Claude está en el comentario del
script.

`OLLAMA_NUM_PARALLEL` debe ser `1` (D17): `check` y los modos reales fallan con código ≠ 0 si el
valor observado es otro o no está definido, salvo `--allow-num-parallel` (launcher:
`-AllowNumParallel`), que lo acepta con una advertencia. Si no se puede leer ("desconocido"), solo
advierte. La RAM se vigila de forma continua en todos los modos (`smoke`, `cut`, `run`): si baja de
1,0 GB se cancela el paso en curso, se conservan los resultados parciales y el código de salida es
4. `status.json` registra `gateways_left` (procesos `gateway.server` que queden al terminar).

**Recuperación tras reabrir Claude:** leer `results/launcher_*.status` (estado y `run_id`), luego
`results/<run_id>/status.json`, `summary.md` y `metrics.csv`. Los resultados parciales se
conservan (se escriben tras cada caso).

## Artefactos de `results/<run_id>/`

`config.json`, `attempts.jsonl`, `cases/<sNN>.public.json`, `cases/<sNN>.canonical.json`,
`metrics.csv`, `ram.csv`, `leaks.json`, `rubric.json`, `summary.md`, `SHA256SUMS.txt`
(plan §13), más: `coherence.json`, `isolation.json`, `status.json`, `criteria.json`,
`harness.log`, `gateway_stderr.log`, `record/` (modo registro D10, solo de esta ejecución),
`eval.sqlite3`, y `cut/` en el modo `cut`. Todos los artefactos de texto están en UTF-8 sin
BOM: en Windows PowerShell 5.1 hay que leerlos con `Get-Content -Encoding UTF8`, porque sin esa
opción los acentos se muestran mal (p. ej. «evaluaciÃ³n») aunque el archivo sea correcto. Los nombres usan el índice (`s01`), no el valor de la
semilla; el valor del motor solo está en `seeds.json` y en `canonical.json`. Las rutas del
perfil se sustituyen por `~`.

## Criterios (plan §13)

1.000/1.000 semillas coherentes; ≥ 7/10 válidas al primer intento; ≥ 9/10 con reintentos;
mediana ≤ 180 s; RAM mínima ≥ 1 GB; 0/10 filtraciones confirmadas; rúbrica media ≥ 1,5 sin 0
en C1 ni C4. Posiciones de rúbrica 1,3,5,7,9; reservas 2,4,6,8,10 (solo sustituyen a un caso no
válido). Verificaciones adicionales: plazo ≤ 300 s, AC-3, origen `llm`, fallback desactivado,
descarga verificada, aislamiento de semillas y, desde D19 (AC-38), `evidence_integrity` y
`request_evidence_free`.

Columnas nuevas de `metrics.csv` (`true`/`false` por caso):

- `evidence_integrity_ok`: los pares (lugar, texto) de las evidencias publicadas son
  exactamente los canónicos (`base_text` del motor), en el mismo orden y una vez cada uno.
- `request_evidence_free`: ningún `base_text` de evidencia aparece en la solicitud ni en los
  mensajes grabados de ningún intento.

Ambas verificaciones aparecen en `criteria.json` (`extra`) y en «Verificaciones adicionales» de
`summary.md`. `evidence_integrity` se evalúa solo sobre los casos completados (como `ac3` y
`origin`), su descripción incluye el recuento «n/m» y es FAIL si no hay ningún caso completado.
`request_evidence_free` se evalúa sobre todos los casos, también los fallidos.

**Pasos humanos tras `run`:** (1) revisar los candidatos de `leaks.json`, rellenar `confirmed`
por caso y `director_confirmation.review_complete=true`; (2) puntuar `rubric.json`; (3)
`finalize`. El detector es heurístico: solo propone candidatos.

## Semillas (derivación aprobada por el director)

Fórmula exacta, para cada etiqueta e índice `i` (decimal, base 0, sin relleno):

```python
int.from_bytes(hashlib.sha256(f"{label}/{i}".encode("utf-8")).digest(), "big") >> (256 - 63)
```

| Conjunto | Etiqueta motor | Etiqueta narrativa | Etiquetas de archivo |
|---|---|---|---|
| Oficiales (`run`), 10 | `detective-ai/S1/NFR-6` | `detective-ai/S1/NFR-6/narrative` | `s01..s10` |
| Sondas (`smoke`, `cut`), 4 | `detective-ai/S1/T15-probe` | `detective-ai/S1/T15-probe/narrative` | `p01..p04` |

`smoke` y `cut` usan solo las sondas, nunca las oficiales (reservas 2,4,6,8,10 incluidas).
`seeds.json` se genera con `make-seeds` y se verifica con `verify-seeds`; el arnés también lo
verifica antes de cada ejecución. Separación respecto a las partidas normales: estas usan
`secrets.randbits(63)` y la base de datos normal; el arnés usa un SQLite temporal propio en
`results/<run_id>/eval.sqlite3`, nunca la base normal. La colisión con una semilla aleatoria es
despreciable (2^-63 por partida).

## Puerta excepcional de RAM (smoke exploratorio)

**Autorización del director (06/12/2026).** La puerta normal es ≥ 3,6 GB. En tres intentos de
`smoke` con Claude cerrado la RAM disponible medida fue de 2,76 a 2,89 GB y no se cargó ningún
modelo. Por eso el director autorizó una puerta excepcional de **2,7 GB, solo para un smoke
exploratorio**:

- `run_eval.py check|smoke --exploratory-gate` (launcher: `-ExploratoryGate`, solo con
  `-Mode smoke`; con `cut` o `run` termina en ERROR sin hacer nada). En `cut`, `run` y `dry-run`
  `--exploratory-gate` devuelve el código de uso 2.
- La puerta vale exactamente `EXPLORATORY_MIN_AVAIL_GB = 2.7`. No hay otra forma de bajarla:
  `--min-avail-gb` por debajo de 3,6 se rechaza (con el flag solo vale 2,7).
- El umbral de aborto sigue en **1,0 GB** y no se puede bajar en `smoke`, `cut` ni `run` (solo
  `dry-run` admite `--abort-gb`, p. ej. 0.1).
- `config.json` y `status.json` registran `exploratory_gate`, `gate_used_gb`, `abort_gb` y
  `official_evaluation` (`false` en todo lo que no sea `run`); `summary.md` indica «smoke
  exploratorio, no es la evaluación oficial NFR-6».

**Diferencia con la evaluación oficial:** el smoke exploratorio solo comprueba que la cadena
completa funciona con una sonda (`p01`) bajo una RAM justa. No cuenta para NFR-6 ni NFR-9, no
cambia ningún criterio, parámetro del modelo ni `fallback=false`, y la corrida oficial (`run`)
sigue exigiendo 3,6 GB.

**Monitor de RAM:** arranca antes de cualquier llamada que cargue el modelo (calentamiento,
`create_game`) y sigue activo hasta el final de la inferencia; cancela el paso en curso (también
durante la carga), sale con código 4 y no hay reintentos tras el aborto. Un smoke es un único caso.

### Puerta excepcional también para `cut` (autorizada el 07/12/2026)

El director autorizó la misma puerta de **2,7 GB solo para el `cut` exploratorio**:

- `run_eval.py cut --exploratory-gate` (launcher: `-Mode cut -ExploratoryGate`). Solo admite la
  sonda por defecto, `--probe-index 2` (launcher: `-ProbeIndex` 0 o 2); en `smoke` sigue siendo la
  sonda 1 (0 o 1). `run` y `dry-run` siguen rechazando el flag (código 2; launcher: ERROR
  «No se hizo nada»).
- Se mantienen las restricciones: puerta exactamente 2,7 GB, sin `--allow-num-parallel`, solo
  `qwen2.5:3b`, solo la `--base-url` predeterminada, `OLLAMA_NUM_PARALLEL=1` y aborto en **1,0 GB**
  (no se puede bajar).
- `config.json` y `status.json` registran `exploratory_gate`, `gate_used_gb`, `abort_gb` y
  `official_evaluation=false`; `summary.md` indica «cut exploratorio, no es la evaluación oficial
  NFR-6». No cambia ningún criterio oficial ni los parámetros del modelo.

## Git

`results/` **no se añade automáticamente** a git: contiene soluciones ficticias y semillas
privadas. El director decide qué evidencia se versiona. Haga commit de `seeds.json` antes de la
corrida.

## Métricas de latencia

Criterio (aprobado): mediana de `create_game` incluyendo los casos fallidos. Se informan además,
por separado, en `metrics.csv` (`attempt_timeouts` por caso), `metrics_summary.json`,
`criteria.json` y `summary.md`: mediana de los casos exitosos, máximo, timeouts de caso
(`GenerationTimeout`/`HarnessTimeout`) y timeouts de intento (`AiTimeout`).

## Decisiones pendientes del director

1. Autorizar `-StartOllama` (y arrancar Ollama con `OLLAMA_NUM_PARALLEL=1`).
2. Confirmar que `options_seed` (semilla narrativa + intento) se conserva en `attempts.jsonl`.
