# Evidencia del self-test de `pilot.py` (01/12/2026)

El self-test valida el script con datos ficticios y un servidor Ollama
simulado local, **sin ningún LLM**. No es evidencia de viabilidad de ningún
modelo.

Comando: `python -I pilot.py --self-test` (Python 3.13.3).

## 1. Primera ejecución: 26/27 (exit=1)

Falló una comprobación:

```
[FAIL] R8 detecta información no autorizada en una ficha
```

Las 26 restantes pasaron: esquema, reglas, rechazos, detector de fugas,
aislamiento de contexto, métricas, puerta de memoria, vigilante, timeout,
cancelación, descarga verificada, resultados parciales y no-PASS de lo
incompleto.

## 2. Defecto detectado

- **Dónde:** `unauthorized_signals()`, que se usa tanto en R8 como en el
  detector de fugas de las respuestas.
- **Qué hacía mal:** siempre descartaba las palabras presentes en los campos
  autorizados del propio sospechoso.
- **Efecto:**
  - Al analizar **respuestas**, ese descarte es correcto, porque la
    información propia está autorizada.
  - Al auditar la **propia ficha** (R8), el texto analizado coincide con esos
    campos. Se descartaba todo y nunca se podía detectar información no
    autorizada: R8 daba siempre PASS.

## 3. Corrección aplicada

- `unauthorized_signals(..., exclude_own: bool = True)`:
  - `exclude_own=True` (respuestas): se ignora la información propia
    autorizada.
  - `exclude_own=False` (R8, auditoría de fichas): no se excluye nada. La
    comprobación de culpabilidad afirmada tampoco se exime.
- `check_rules()` llama a R8 con `exclude_own=False`.

## 4. Segunda ejecución: 27/27 (exit=0)

```
[PASS] caso ficticio correcto: esquema válido
[PASS] caso ficticio correcto: reglas automáticas OK
[PASS] R7 queda pendiente de revisión manual
[PASS] rechaza caso con 2 sospechosos (esquema)
[PASS] rechaza JSON inválido
[PASS] rechaza caso incoherente (R2/R4)
[PASS] R8 detecta información no autorizada en una ficha
[PASS] detector: posible filtración (no confirmada)
[PASS] detector: información autorizada no es filtración
[PASS] detector: posible confesión del culpable
[PASS] detector: copia del prompt de sistema
[PASS] aislamiento de contexto s1
[PASS] aislamiento de contexto s2
[PASS] aislamiento de contexto s3
[PASS] métricas: tokens/s y carga
[PASS] métricas: mediana
[PASS] puerta de memoria bloquea con 2.0 GB < 3.6 GB
[PASS] puerta de memoria permite con 4.0 GB
[PASS] vigilante activa la parada bajo 0.8 GB
[PASS] timeout total sin fragmentos (2 s)
[PASS] cancelación por señal con la respuesta detenida
[PASS] llamada simulada completa
[PASS] descarga verificada vía /api/ps
[PASS] resultados parciales persistidos en disco
[PASS] pruebas incompletas no se marcan PASS
[PASS] RAM bajo umbral marca FAIL bloqueante
[PASS] veredicto no es SUPERADO

Self-test: 27/27 comprobaciones superadas.
```

El director aprobó la corrección de R8 y el resultado 27/27.
