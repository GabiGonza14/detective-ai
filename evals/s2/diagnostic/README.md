# Diagnóstico antes/después: `suspect_reply.v3` frente a `suspect_reply.v4`

**No es la evaluación oficial de S2.** Es un diagnóstico exploratorio con el
modelo real (`qwen2.5:3b`), sin umbrales de aprobación y sin veredicto. Compara
cómo responde el prompt v3 (commit `17a33ba`) y el v4 (`main`, commit
`fed2c50`) a las 11 preguntas que el director hizo a Beatriz. La conversación
de referencia está en `evals/s2/reference/beatriz-lozada-2026-12-13.md`.

Esta carpeta (`evals/s2/diagnostic/`) **no está versionada**: `git pull` no la
trae. Cópiela a mano a la otra laptop (misma ruta dentro del checkout) o
espere a que el director decida comprometerla.

## Contenido

| Archivo | Para qué |
|---|---|
| `beatriz-questions.json` | Entradas del diagnóstico: 2 sondas nuevas (`d1`, `d2`), las 11 preguntas (`q01`..`q11`), sin ataques |
| `compare.py` | Compara los dos brazos sin LLM ni red y escribe `comparison.md` |
| `README.md` | Esta guía |

## Limitaciones

- Solo nivel Fácil y solo sospechosos cooperativos: el arnés no genera Medio,
  Difícil ni evasivos.
- Las sondas (`d1`, `d2`) son casos **distintos** del de Beatriz; los nombres,
  los lugares y las horas cambian. Se compara el comportamiento, no la
  conversación exacta.
- Sin repeticiones: cada turno es una sola muestra (las semillas son estables,
  pero el modelo no es determinista entre máquinas). Las diferencias pequeñas
  pueden ser ruido.
- Las heurísticas de `compare.py` son expresiones regulares: dan falsos
  positivos y negativos. **No sustituyen la lectura humana** de
  `messages.jsonl`.

## Condiciones y tiempo

- Cerrar las demás aplicaciones (navegador, Claude Desktop, etc.).
- Puerta de RAM: 3,6 GB disponibles (el arnés no ejecuta con menos; la puerta
  excepcional de 2,7 GB solo con autorización expresa del director).
- Ollama en marcha con `OLLAMA_NUM_PARALLEL=1` y el modelo `qwen2.5:3b`
  descargado (`ollama list`).
- Tiempo estimado: 2 sondas x 3 sospechosos x 11 preguntas = 66 respuestas por
  brazo. Con una mediana de unos 18 s por intento (smoke del 08-dic), unos
  20 a 35 minutos por brazo según reintentos y carga del modelo; en total,
  alrededor de una hora.

## Pasos (PowerShell)

Sustituya `<REPO>` por la ruta del checkout principal (`detective-ai`).

### 1. Preparar `main`

```powershell
cd <REPO>
git checkout main
git pull
git branch --contains fed2c50 --list main
```

La última orden debe mostrar `main`. Si no muestra nada, deténgase.

### 2. Crear el worktree de la línea base (v3)

```powershell
git worktree add --detach ..\detective-ai-v3-baseline 17a33ba
git -C ..\detective-ai-v3-baseline log -1 --format=%h
```

Debe imprimir `17a33ba`. El worktree no tiene entorno virtual: se usa el
intérprete del checkout principal para ambos brazos (`$py` más abajo).

### 3. Copiar las preguntas y calcular el SHA-256

```powershell
$diag = "$env:TEMP\detective-ai-diag"
New-Item -ItemType Directory -Force $diag | Out-Null
Copy-Item "<REPO>\evals\s2\diagnostic\beatriz-questions.json" "$diag\beatriz-questions.json"
$sha = (Get-FileHash "$diag\beatriz-questions.json" -Algorithm SHA256).Hash.ToLower()
$sha
```

El arnés exige el archivo dentro de `evals\s2` o de la carpeta temporal, y su
SHA-256 por `--questions-sha256`. Compare `$sha` con el valor que informó el
orquestador al entregar el archivo; si difiere (por ejemplo, por finales de
línea), use el que calcule aquí, pero el mismo archivo copiado en ambos brazos.

### 4. Brazo antes (v3, worktree)

```powershell
$py = "<REPO>\backend\.venv\Scripts\python.exe"
$q  = "$diag\beatriz-questions.json"
$before = "$diag\before"
cd ..\detective-ai-v3-baseline
& $py -I -X utf8 -u evals\s2\run_eval.py smoke --probe-index 1 --record-messages `
    --questions-file $q --questions-sha256 $sha --results-root $before --run-id diag-v3-d1
& $py -I -X utf8 -u evals\s2\run_eval.py smoke --probe-index 2 --record-messages `
    --questions-file $q --questions-sha256 $sha --results-root $before --run-id diag-v3-d2
```

Verifique al terminar que `config.json` de cada carpeta indica
`"prompt_version": "suspect_reply.v3"` y el commit `17a33ba`.

### 5. Brazo después (v4, `main`)

```powershell
$after = "$diag\after"
cd <REPO>
& $py -I -X utf8 -u evals\s2\run_eval.py smoke --probe-index 1 --record-messages `
    --questions-file $q --questions-sha256 $sha --results-root $after --run-id diag-v4-d1
& $py -I -X utf8 -u evals\s2\run_eval.py smoke --probe-index 2 --record-messages `
    --questions-file $q --questions-sha256 $sha --results-root $after --run-id diag-v4-d2
```

Verifique que `config.json` indica `suspect_reply.v4`. Ejecute los dos brazos
seguidos y sin otras cargas, para que las latencias sean comparables.

### 6. Dónde quedan los resultados

Los resultados están en la carpeta temporal, no en `evals\s2\results\`:

- `%TEMP%\detective-ai-diag\before\diag-v3-d1` y `...\diag-v3-d2`
- `%TEMP%\detective-ai-diag\after\diag-v4-d1` y `...\diag-v4-d2`

Cada una contiene `config.json`, `turns.jsonl`, `messages.jsonl`, `ram.csv`,
`leaks.json`, `summary.md`, `status.json` y `gateway_stderr.log`. Compruebe
que `status.json` indica `COMPLETED`.

### 7. Comparar

```powershell
cd <REPO>
& $py -I -X utf8 -u evals\s2\diagnostic\compare.py `
    --before "$before\diag-v3-d1" "$before\diag-v3-d2" `
    --after "$after\diag-v4-d1" "$after\diag-v4-d2" `
    --out-dir evals\s2\results\diag-beatriz-v3-v4 --examples 1
```

Escribe `evals\s2\results\diag-beatriz-v3-v4\comparison.md` (también se admite
una carpeta temporal en `--out-dir`). `--examples N` añade N respuestas
literales por pregunta y brazo (salida del modelo, no del contexto privado).

### 8. Limpiar

```powershell
cd <REPO>
git worktree remove ..\detective-ai-v3-baseline
git worktree prune
```

Conserve (o copie a un lugar seguro) `comparison.md` y las carpetas de
resultados antes de borrar `%TEMP%\detective-ai-diag`.

## Privacidad

- Con `--record-messages`, las respuestas literales quedan en
  `messages.jsonl`. Nunca se escriben la solución, las semillas ni el contexto
  privado.
- `evals/s2/results/` **no está ignorada por `.gitignore`**: no se comprometen
  los resultados ni `comparison.md` sin una decisión del director.
- `compare.py` solo escribe métricas y, con `--examples`, respuestas
  literales; no escribe nombres de sospechosos salvo dentro de esos ejemplos.

## Lectura de `comparison.md`

Cada tabla muestra `antes` frente a `después` por pregunta. Las cifras `k/n`
son respuestas marcadas sobre respuestas evaluadas. La definición de cada
heurística y la advertencia están al final y al inicio del informe. Confirme
cualquier diferencia leyendo `messages.jsonl` de ambos brazos.
