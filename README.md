# Práctica 4 DevSecOps — CI del ejemplo 6 (latencia y jitter por tamaño de payload)

Fork de [fjrodl/Docker-virtualNao-PyNaoqi](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi).
El README original del proyecto se conserva en [`README.original.md`](README.original.md).

Este trabajo añade un workflow de GitHub Actions que automatiza el **ejemplo 6** (publicación en
ALMemory con payloads de 10, 100 y 1000 bytes), mide su comportamiento temporal y actúa como
**Quality Gate**: informa al desarrollador si el rendimiento es normal, presenta una degradación
moderada o es inaceptable, y diferencia estos casos de un fallo funcional.

[![CI - Ejemplo 6](https://github.com/ftgzm9knrd-ship-it/Docker-virtualNao-PyNaoqi/actions/workflows/06-pubsub-payload.yml/badge.svg?branch=main)](https://github.com/ftgzm9knrd-ship-it/Docker-virtualNao-PyNaoqi/actions/workflows/06-pubsub-payload.yml)

---

## 1. Ficheros entregados

| Fichero | Contenido |
|---|---|
| `.github/workflows/06-pubsub-payload.yml` | Workflow (push, pull_request y workflow_dispatch) |
| `naoqi_pySketch/work/pubsub_payload_ci.py` | Ejemplo 6 instrumentado (el original `pubsub_payload.py` no se modifica) |
| `ci/evaluate_payload.py` | Evaluador de umbrales: anotaciones, informe, código de salida |
| `ci/thresholds.yml` | Umbrales configurables, separados de la lógica |
| `ci/tests/test_evaluate_payload.py` | 22 pruebas del evaluador con datos sintéticos |
| `ci/calibrate_thresholds.py` | Cálculo de estadísticos y umbrales sugeridos a partir de ejecuciones reales |
| `calibration/` | Artefactos de las ejecuciones de calibración y `summary.csv` |
| `evidence/` | Artefactos de los cuatro escenarios de validación |

## 2. Cómo reproducirlo

### En GitHub Actions

- **Automático:** cualquier `push` o `pull_request` ejecuta el workflow con los parámetros por defecto.
- **Manual:** *Actions → CI - Ejemplo 6 → Run workflow*. Parámetros disponibles:

| Parámetro | Defecto | Uso |
|---|---|---|
| `samples` | 50 | Mensajes por tamaño de payload |
| `interval` | 0.2 | Segundos entre publicaciones |
| `artificial_delay_ms` | 0 | Retardo artificial por mensaje (escenarios de degradación) |
| `artificial_delay_sizes` | small,medium,large | Payloads a los que se aplica el retardo |
| `artificial_jitter_ms` | 0 | Retardo aleatorio adicional 0..N ms |
| `simulate_comm_failure` | false | El publicador apunta a un puerto incorrecto (fallo funcional) |

Con la CLI:

```bash
REPO=ftgzm9knrd-ship-it/Docker-virtualNao-PyNaoqi
gh workflow run 06-pubsub-payload.yml -R "$REPO" --ref main -f artificial_delay_ms=3 -f artificial_delay_sizes=medium
```

Cada ejecución publica como artefacto `example6-results-<run_id>-<intento>` con
`payload_metrics.json`, `payload_samples.csv`, `evaluation.json`, `evaluation.csv`, `report.md` y los
logs del publicador, el suscriptor y el NAO virtual.

### En local (Docker)

```bash
git lfs pull
docker build --platform linux/amd64 -t nao:test ./naoqi_virtual
docker build --platform linux/amd64 -t pynaoqi:test ./naoqi_pySketch

docker run -d --platform linux/amd64 --name virtual_nao --network host nao:test
sleep 20
docker run -d --platform linux/amd64 --name payload_sub --network host \
  -v "$(pwd)/naoqi_pySketch/work:/app" \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/pubsub_payload_ci.py sub
sleep 5
docker run --rm --platform linux/amd64 --network host \
  -v "$(pwd)/naoqi_pySketch/work:/app" \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/pubsub_payload_ci.py pub
docker wait payload_sub

pip3 install pyyaml
python3 ci/evaluate_payload.py --metrics naoqi_pySketch/work/results/payload_metrics.json \
  --thresholds ci/thresholds.yml --out-dir naoqi_pySketch/work/results
python3 -m unittest discover -s ci/tests -v

docker rm -f virtual_nao payload_sub
```

En un Mac con Apple Silicon las imágenes (solo amd64) se ejecutan emuladas: sirve para comprobar
el funcionamiento, pero sus tiempos no son comparables con los del runner y no se usan para
calibrar umbrales.

---

## 3. Análisis del ejemplo original

Antes de automatizarlo se ejecutó `pubsub_payload.py` tal como está en el repositorio
(45 s de publicación). Resultado del suscriptor:

```
example/payload/large  (grande):  14 muestras, intervalo_medio=2943975.3 us, jitter=238612.2 us
example/payload/small  (pequeno): 14 muestras, intervalo_medio=3010372.6 us, jitter=8399.9 us
example/payload/medium (mediano): 14 muestras, intervalo_medio=3008305.1 us, jitter=11260.5 us
```

Conclusiones:

1. **No mide latencia extremo a extremo.** Mide el *intervalo entre llegadas* de mensajes de la
   misma clave y llama "jitter" a su desviación estándar.
2. **El intervalo (~3 s) lo impone el propio publicador**, que duerme 1 s tras cada clave
   (3 claves × 1 s). No refleja el comportamiento del middleware, y no coincide con los ~1 ms del
   README original.
3. **El payload "pequeño" mide 15 bytes, no 10**: la cabecera `payload-000001-` ya ocupa 15
   caracteres.
4. **El jitter de "large" (238 ms) es un artefacto de medida.** Su última muestra llegó a los
   2,1 s en lugar de a los 3 s: `timeout` envía SIGTERM, la señal interrumpe el `time.sleep()` en
   curso (Python 2) y el bucle publica *large* antes de tiempo. Sin esa muestra, el jitter de large
   es ~10 ms, como el de los demás. La conclusión ingenua "a más payload, más jitter" sería falsa.
5. El script no termina solo y su salida no es procesable automáticamente.

## 4. Instrumentación (`pubsub_payload_ci.py`)

Siguiendo la sección 6 del enunciado, se crea una versión instrumentada:

- **Formato del payload:** `seq|t_envío_us|xxxx…`, con relleno hasta el tamaño nominal
  (10/100/1000 B). El timestamp viaja como texto porque ALMemory (NAOqi 2.1) trunca los enteros a
  32 bits.
- **Número fijo de mensajes** por tamaño (`PAYLOAD_SAMPLES`); el publicador termina solo y su
  `sleep` es resistente a señales, lo que elimina el artefacto del punto 4 anterior.
- **Suscriptor:** imprime `READY` cuando está preparado, ignora valores de ejecuciones anteriores,
  termina al recibir el último `seq` de los tres tamaños (código 0) o por timeout (código 3) y
  escribe `results/payload_metrics.json` y `results/payload_samples.csv` (muestras crudas).
- **Retardo y jitter artificiales** opcionales, aplicados *después* de tomar el timestamp, para
  reproducir degradaciones controladas.

### Definición de las métricas (por payload)

| Métrica | Definición |
|---|---|
| Latencia | `t_llegada − t_envío` de cada mensaje (ms) |
| Latencia media | media aritmética de las latencias |
| Latencia P95 | percentil 95 por el método *nearest-rank* |
| Jitter | desviación estándar muestral de la latencia (ms) |
| Intervalo entre llegadas | `t_llegada(n) − t_llegada(n−1)`: solo informativo, refleja la cadencia del publicador |
| Pérdida | `(esperados − recibidos) / esperados × 100` (detectada con `seq`) |

### Limitaciones

- **Reloj compartido:** la latencia es válida porque publicador y suscriptor se ejecutan en la
  misma máquina (`--network host`). Entre máquinas distintas haría falta sincronización (PTP/NTP)
  o medir ida y vuelta.
- **Sondeo:** el suscriptor consulta ALMemory con `getData` cada ~1 ms. La latencia medida incluye
  hasta un ciclo de sondeo (3 llamadas `getData` + espera), cuyo valor se guarda en
  `poll_cycle_ms`. Con latencias de ~1 ms, la resolución de la medida es del mismo orden que lo
  medido. Una alternativa más precisa sería un callback real con `ALBroker`/`ALModule` (ejemplo 4).
- **Tamaño mínimo:** la cabecera ocupa ~24 B, así que el payload "small" real es de 24 B
  (`actual_bytes` en el JSON).
- Con `sleep` antes de `insertData`, el retardo artificial también ralentiza ligeramente la
  cadencia de publicación; no afecta a la latencia de los otros payloads.

---

## 5. Diseño del workflow

```mermaid
flowchart TD
  T[evaluator-tests: pruebas sintéticas] --> A[Checkout + Git LFS + verificación de binarios]
  A --> B[Build nao:test y pynaoqi:test]
  B --> C[Arrancar NAO virtual]
  C --> D[Puerto 9559 + ida y vuelta real en ALMemory]
  D --> E[Arrancar suscriptor y esperar READY]
  E --> F[Publicador: 3 payloads]
  F --> G[Verificación funcional y estadísticas]
  G --> H[Evaluador: umbrales, anotaciones, informe]
  H --> I[Logs + artefactos — siempre]
  I --> J[Limpieza de contenedores — siempre]
```

| Requisito | Implementación |
|---|---|
| RF01 | `actions/checkout` con `lfs: true` + comprobación de que los `.tar` no son punteros LFS |
| RF02 | `docker build --platform linux/amd64` de las dos imágenes |
| RF03–RF04 | NAO con `--network host`; espera al puerto 9559 y prueba `insertData`/`getData` en ALMemory (un puerto abierto no garantiza que el middleware responda) |
| RF05 | Suscriptor en segundo plano; se espera la línea `READY` y se falla si el contenedor muere antes |
| RF06 | Publicador con los tres tamaños y número fijo de mensajes |
| RF07–RF08 | Conexión, `PUB-DONE`, código 0 del suscriptor, los tres tamaños recibidos y JSON generado |
| RF09 | `upload-artifact` con `if: always()` (también ante fallos y cancelaciones) |
| RF10 | `docker stop/rm` con `if: always()` |
| RF11–RF17 | `ci/evaluate_payload.py` + `ci/thresholds.yml` (ver sección 6) |
| RF18 | Job `evaluator-tests` (datos sintéticos) + cuatro escenarios reales (sección 8) |
| RF19 | Códigos de salida distintos: 1 = rendimiento, 2 = funcional |

Decisiones de diseño:

- **`evaluator-tests` va antes** del experimento (`needs`): si el evaluador está roto, no se gastan
  minutos construyendo imágenes.
- **Concurrencia:** en `push`/`pull_request`, un run nuevo cancela al anterior de la misma rama.
  Las ejecuciones manuales tienen grupo propio, para poder lanzar escenarios en paralelo sin que se
  cancelen entre sí.
- **Cancelación ≠ fallo:** la verificación y el evaluador solo se ejecutan si el run no se ha
  cancelado (`!cancelled()`) y, en el caso de la verificación, si el suscriptor llegó a arrancar.
  Así una cancelación no genera falsos errores funcionales.
- Acciones en versiones con Node 24 (`checkout@v5`, `setup-python@v6`, `upload-artifact@v6`), para
  que el escenario normal no muestre advertencias de deprecación.

## 6. Evaluador y Quality Gates

Cada métrica de cada payload se evalúa por separado:

| Nivel | Condición | Anotación | Estado final |
|---|---|---|---|
| INFO | `valor ≤ warning` | `::notice::` | Correcto |
| WARNING | `warning < valor ≤ crítico` | `::warning::` | Correcto con advertencias (código 0) |
| ERROR rendimiento | `valor > crítico` | `::error::` | Fallido (código 1) |
| ERROR funcional | datos ausentes o inválidos, experimento incompleto, verificación fallida o umbrales mal configurados | `::error::` | Fallido (código 2) |

- Un valor **igual** al umbral pertenece al nivel inferior: el umbral es el máximo admitido.
- El estado global es la **mayor gravedad** detectada; se conservan todos los avisos aunque haya
  un error crítico.
- Cada mensaje indica **métrica, payload, valor observado, umbral y gravedad**, más una orientación
  para el desarrollador.
- Si un payload no recibe ningún mensaje, se emite un único error funcional y **no se evalúa su
  rendimiento** (evita presentar "pérdida 100 %" como problema de rendimiento cuando la causa es un
  fallo de comunicación).
- Una anotación `::error::` no hace fallar el workflow por sí sola: el evaluador termina con
  código distinto de cero cuando corresponde.
- Salidas: informe Markdown en `GITHUB_STEP_SUMMARY` y `report.md`, `evaluation.json`,
  `evaluation.csv` y variables `overall`, `performance` y `functional` en `GITHUB_OUTPUT`.

## 7. Umbrales y su justificación

### Calibración

Se lanzaron ejecuciones reales en `ubuntu-latest` (50 mensajes por tamaño, intervalo 0,2 s, sin
retardo artificial) en **dos franjas horarias** (00:18–00:32 y 10:00–10:22 UTC, 4 ejecuciones en cada una), para recoger la
variabilidad de los runners. `ci/calibrate_thresholds.py` descarta ejecuciones sintéticas,
incompletas o con retardo artificial y calcula los estadísticos entre ejecuciones.

Resultado con **8 ejecuciones válidas** (`calibration/summary.csv`):

| Payload | Métrica | n | Media | Desv. | Mín | Máx | Warning sugerido | Crítico sugerido |
|---|---|---|---|---|---|---|---|---|
| small | latencia media (ms) | 8 | 1,190 | 0,164 | 0,995 | 1,459 | 2,5 | 7,5 |
| small | latencia P95 (ms) | 8 | 2,028 | 0,218 | 1,716 | 2,314 | 3,5 | 10,5 |
| small | jitter (ms) | 8 | 0,504 | 0,046 | 0,434 | 0,555 | 1,0 | 3,0 |
| medium | latencia media (ms) | 8 | 1,229 | 0,191 | 0,953 | 1,556 | 2,5 | 7,5 |
| medium | latencia P95 (ms) | 8 | 1,984 | 0,231 | 1,694 | 2,312 | 3,5 | 10,5 |
| medium | jitter (ms) | 8 | 0,474 | 0,053 | 0,407 | 0,547 | 1,0 | 3,0 |
| large | latencia media (ms) | 8 | 1,287 | 0,176 | 1,018 | 1,503 | 2,5 | 7,5 |
| large | latencia P95 (ms) | 8 | 2,015 | 0,215 | 1,729 | 2,264 | 3,5 | 10,5 |
| large | jitter (ms) | 8 | 0,533 | 0,097 | 0,463 | 0,760 | 1,5 | 4,5 |

Pérdida observada: 0 % en todas las ejecuciones.

### Regla aplicada

- `warning = max(media + 3·desv, 1,5 × máximo observado)`, redondeado hacia arriba a 0,5 ms.
  Con datos aproximadamente normales, `media + 3σ` deja fuera menos del 0,2 % de las ejecuciones
  sanas; el factor `1,5 × máximo` protege cuando hay pocas ejecuciones y σ se infraestima.
- `crítico = 3 × warning`: solo una degradación clara, varias veces por encima del
  comportamiento habitual, bloquea el pipeline.
- Pérdida: 0 % / 2 % fijos. En localhost no debe perderse ningún mensaje, así que cualquier
  pérdida merece revisión, pero solo una pérdida apreciable se considera inaceptable.
- Los tres payloads se comportan igual (diferencias menores que la variación entre ejecuciones),
  por lo que se usan los **mismos umbrales para todos**; el fichero admite umbrales por payload si
  en el futuro fueran necesarios.
- **Excepción documentada — jitter de *large*:** aplicada payload a payload, la regla sugiere
  1,5 / 4,5 ms en lugar de 1,0 / 3,0 ms. Se debe a una única ejecución atípica (0,760 ms), que
  eleva la desviación de 0,04–0,05 a 0,097 ms. Se mantiene el umbral común de 1,0 / 3,0 ms porque
  **ninguna de las 8 ejecuciones sanas lo superó** (no hubo falsos positivos) y la media de large
  (0,533 ms) es equivalente a la de los demás payloads. Es el primer candidato a revisar si con
  más ejecuciones aparecen advertencias de jitter sin degradación real (ver reflexión 10).

### Umbrales resultantes (`ci/thresholds.yml`)

| Métrica | Normal | Advertencia | Crítico |
|---|---|---|---|
| Latencia media | ≤ 2,5 ms | > 2,5 y ≤ 7,5 ms | > 7,5 ms |
| Latencia P95 | ≤ 3,5 ms | > 3,5 y ≤ 10,5 ms | > 10,5 ms |
| Jitter | ≤ 1,0 ms | > 1,0 y ≤ 3,0 ms | > 3,0 ms |
| Pérdida | 0 % | > 0 y ≤ 2 % | > 2 % |

Estos umbrales describen el comportamiento de **este experimento en runners compartidos de
GitHub**; no son requisitos de tiempo real de una aplicación robótica.

---

## 8. Validación de escenarios

| Escenario | Configuración | Resultado esperado | Ejecución | Resultado obtenido |
|---|---|---|---|---|
| 1. Funcionamiento normal | por defecto (push) | Correcto sin advertencias | [50701855928](https://github.com/ftgzm9knrd-ship-it/Docker-virtualNao-PyNaoqi/actions/runs/50701855928) | ✅ 3 `notice`, estado INFO, código 0 |
| 2. Degradación moderada | `artificial_delay_ms=3`, `medium` | Correcto con advertencias | [50700043228](https://github.com/ftgzm9knrd-ship-it/Docker-virtualNao-PyNaoqi/actions/runs/50700043228) | ✅ 3 `warning` en medium (métricas por encima del umbral de advertencia sin llegar al crítico) y 2 `notice` (small, large); workflow en verde, código 0 |
| 3. Degradación crítica | `artificial_delay_ms=10`, `large` | Fallido por rendimiento | [50700068688](https://github.com/ftgzm9knrd-ship-it/Docker-virtualNao-PyNaoqi/actions/runs/50700068688) | ✅ large: media 11,34 ms (> 7,5) y P95 12,28 ms (> 10,5) en `error`; small y medium `notice`; PERFORMANCE_ERROR, código 1 |
| 4. Fallo de comunicación | `simulate_comm_failure=true` | Fallido por error funcional | [50698437035](https://github.com/ftgzm9knrd-ship-it/Docker-virtualNao-PyNaoqi/actions/runs/50698437035) | ✅ publicador sin conexión al puerto 9999, suscriptor por timeout (código 3), 0/50 mensajes; FUNCTIONAL_ERROR, código 2 |

El detalle de cada escenario (métricas, umbrales aplicados, avisos y logs) está en
`evidence/<escenario>/` (`report.md`, `evaluation.csv`, `payload_metrics.json`, `logs/`).

Observaciones:

- **Escenario 3:** un retardo **fijo** desplaza la latencia pero no aumenta el jitter, que se
  mantiene dentro de límites. El evaluador aísla el problema en el payload afectado.
- **Escenario 3 repetido:** dos ejecuciones con la misma configuración dieron 11,21/12,04 ms y
  11,34/12,28 ms (media/P95): el resultado es reproducible.
- **Escenario 4:** el fallo se informa en tres capas (causa raíz en el publicador, verificación
  funcional y evaluador) sin mezclarlo con errores de rendimiento.

### Pruebas del evaluador con datos sintéticos

El job `evaluator-tests` ejecuta 22 pruebas con datos **sintéticos** (marcados con
`"synthetic": true`), que complementan pero no sustituyen las ejecuciones reales. Cubren:

- los tres niveles (INFO, WARNING, ERROR) y el error funcional;
- **valores exactamente iguales a los umbrales** (igual a warning → INFO; igual a crítico →
  WARNING; crítico + 0,001 → ERROR);
- **métricas ausentes o inválidas** (`None`, NaN, texto, negativos, booleanos), experimento
  incompleto, payload ausente y cero mensajes recibidos;
- conservación de todos los avisos cuando hay un error crítico;
- umbrales incoherentes (warning > crítico), umbrales ausentes y umbrales específicos por payload.

### Incidencias encontradas durante la validación

| Incidencia | Causa | Solución |
|---|---|---|
| Runs cancelados que aparecían como "errores funcionales" | Los pasos con `if: always()` se ejecutaban tras una cancelación | Verificación y evaluador con `!cancelled()` |
| Escenarios lanzados a la vez se cancelaban entre sí | Grupo de concurrencia común: solo admite un run en curso y uno en espera | Grupo propio por run en `workflow_dispatch` |
| El escenario 4 generaba 17 errores, 3 de ellos "de rendimiento" (pérdida 100 %) | El evaluador evaluaba métricas de payloads sin mensajes | Un único error funcional por payload sin mensajes, sin evaluar su rendimiento |
| Avisos "Node.js 20 is deprecated" en el escenario normal | Versiones antiguas de las acciones oficiales | Actualización a las versiones con Node 24 |

---

## 9. Resultados

- En el runner de GitHub la latencia extremo a extremo es de **~1–1,5 ms de media**,
  **~2 ms de P95** y **~0,5 ms de jitter**, sin pérdidas.
- **Los tres tamaños de payload se comportan igual.** Entre 24 B y 1000 B no hay diferencia
  medible en localhost: las diferencias entre payloads son menores que la variación entre
  ejecuciones, y en algunas ejecuciones el payload pequeño fue incluso el más lento. Contradice el
  comentario del script original ("a mayor tamaño, mayor latencia y jitter") y confirma la
  advertencia del enunciado.
- El intervalo entre llegadas (~604 ms con intervalo de 0,2 s y 3 claves) refleja la cadencia del
  publicador, no la comunicación.
- En un Mac con emulación amd64 la latencia fue de ~2,5 ms: el entorno influye más que el tamaño
  del payload.

---

## 10. Cuestiones de reflexión

**1. ¿Qué ventajas proporciona automatizar estas pruebas frente a ejecutarlas manualmente?**
Cada cambio se prueba siempre en las mismas condiciones y con los mismos criterios, sin depender
de que alguien recuerde hacerlo. Se eliminan errores humanos (como el uso de `timeout` que
falseaba el jitter del ejemplo original), las métricas y los logs quedan guardados como evidencia
y la decisión de aceptar o rechazar un cambio es objetiva y trazable.

**2. ¿Qué diferencias se observan entre los tres tamaños de payload?**
Ninguna significativa. Con 24, 100 y 1000 bytes en localhost, la latencia media (~1,2–1,3 ms), el
P95 (~2 ms) y el jitter (~0,5 ms) son equivalentes, y las diferencias entre ellos son menores que
la variación entre ejecuciones. El coste de serializar y copiar 1 KB es despreciable frente a la
sobrecarga de la llamada RPC y del sondeo. Las diferencias podrían aparecer con payloads mucho
mayores (KB–MB) o con comunicación entre máquinas.

**3. ¿Por qué es importante comprobar la disponibilidad del middleware y del suscriptor?**
Porque si se publica antes de que NAOqi responda o de que el suscriptor esté escuchando, se
pierden mensajes o falla la conexión, y eso se interpretaría como un fallo del sistema cuando es
un problema de orden de arranque (falso negativo). Además, un puerto abierto no garantiza que
ALMemory responda: por eso se hace una ida y vuelta real y se espera la señal `READY`.

**4. ¿Qué factores afectan a la reproducibilidad de los resultados en GitHub Actions?**
Los runners son máquinas virtuales compartidas: varían la carga de la máquina física, el modelo de
CPU asignado, la planificación del sistema operativo y la hora del día. También influyen la
resolución de la medida (el ciclo de sondeo), el número de muestras y que los contenedores se
construyan cada vez desde imágenes base que pueden cambiar. Por eso los umbrales se calibran con
varias ejecuciones en distintas franjas y con un margen amplio.

**5. ¿Cómo detectarías regresiones de rendimiento entre versiones?**
Guardando las métricas de cada ejecución (ya se publican en JSON y CSV) junto con el commit, y
comparando cada ejecución con una línea base calculada sobre las últimas N ejecuciones de `main`:
por ejemplo, alertar si la media o el P95 superan la media histórica en más de k desviaciones o
en un porcentaje fijo. Repetir la medición antes de declarar la regresión reduce los falsos
positivos.

**6. ¿Por qué una prueba funcional satisfactoria no garantiza que el sistema sea adecuado para una
aplicación robótica?**
Porque un robot tiene restricciones temporales: un mensaje que llega correctamente pero tarde (o
con mucha variabilidad) puede provocar un control inestable, una reacción tardía ante un obstáculo
o una pérdida de sincronización entre sensores y actuadores. El escenario 3 lo demuestra: todos
los mensajes llegaron (prueba funcional correcta), pero con una latencia inaceptable.

**7. ¿Qué diferencia existe entre una advertencia y un error en un pipeline de CI?**
Una advertencia informa de algo que merece atención pero no bloquea la integración: el workflow
termina en verde y el desarrollador decide. Un error indica que no se cumple un criterio de
calidad obligatorio: el workflow falla (código de salida distinto de cero) y, con protección de
ramas, impide integrar el cambio.

**8. ¿Cómo has determinado y justificado los umbrales?**
Experimentalmente (sección 7): ejecuciones reales en dos franjas horarias, cálculo de media,
desviación, mínimo y máximo por métrica y payload, y una regla explícita:
`warning = max(media + 3σ, 1,5 × máx)` y `crítico = 3 × warning`. La regla limita los falsos
positivos por variabilidad del runner y solo bloquea ante degradaciones claras. Los escenarios 2 y
3 confirman que los umbrales separan bien una degradación moderada (+3 ms) de una crítica (+10 ms).

**9. ¿Es suficiente la latencia media para evaluar el comportamiento temporal? ¿Qué aportan el P95
y el jitter?**
No. La media oculta los picos: un sistema puede tener una media baja y aun así retrasos
ocasionales graves. El P95 indica la latencia que se supera solo en el 5 % de los mensajes (la
"cola"), que es lo que suele importar para el tiempo real. El jitter mide la variabilidad, que
afecta a la estabilidad de los lazos de control aunque la media sea aceptable. El escenario 3
muestra el caso contrario: un retardo fijo sube la media y el P95 sin cambiar el jitter.

**10. ¿Cómo reducirías los falsos positivos provocados por la variabilidad de los runners?**
Con umbrales calibrados sobre varias ejecuciones y con margen; más muestras por ejecución;
repetir automáticamente la prueba antes de dar por buena una degradación (por ejemplo, fallar solo
si se repite en 2 de 3 intentos); usar el P95 o la mediana en lugar del máximo; comparar con una
línea base reciente en lugar de con valores absolutos; y, si hace falta precisión, usar runners
dedicados (self-hosted) con una carga controlada.

**11. ¿Debería bloquearse la integración de cambios ante una degradación crítica? ¿Qué
configuración adicional del repositorio sería necesaria?**
Sí: precisamente para eso existe el nivel crítico, con umbrales holgados para que solo salte ante
problemas reales. Hace falta una regla de protección de la rama `main` (*Settings → Branches* o
*Rulesets*) que exija pull requests y marque el job `payload` como *required status check*, de
modo que no se pueda fusionar si falla. Opcionalmente, se puede impedir saltarse la regla a los
administradores y exigir que la rama esté actualizada antes de fusionar.

**12. ¿Cómo utilizarías los resultados históricos para detectar regresiones?**
Almacenando los JSON de cada ejecución de `main` (en una rama de datos, como artefactos de larga
duración o en una base de datos), calculando una línea base móvil (por ejemplo, la mediana y la
desviación de las últimas 20 ejecuciones) y comparando cada nueva ejecución con ella. Las gráficas
de evolución por payload permiten ver tendencias lentas que un umbral fijo no detecta. El script
`ci/calibrate_thresholds.py` es un primer paso: ya agrega varias ejecuciones y puede recalcular los
umbrales cuando cambie la infraestructura.

---

## 11. Limitaciones y trabajo futuro

- Medida por sondeo: sustituirla por un callback real (`ALBroker`/`ALModule`) mejoraría la
  resolución.
- Experimento en una sola máquina: no incluye la red real entre un robot y un ordenador externo.
- Pocas ejecuciones de calibración: los umbrales deberían recalcularse periódicamente.
- Ampliación posible: ejecución programada (`schedule`), histórico de resultados, gráficas por
  payload y detección de regresiones frente a una línea base.