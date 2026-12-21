# Docker_Nao_Robot

Gracias a este proyecto es posible operar el robot [NAO-V5](http://doc.aldebaran.com/2-1/family/robots/dimensions_robot.html) de Aldebaran mediante el framework Naoqi, que solo ejecuta comandos en Python 2.7. Este framework (obsoleto desde 2020 junto con su versión de Python) no es ejecutable en dispositivos nuevos, y menos aún en arquitecturas ARM. Gracias a estos dos contenedores Docker y al entorno de desarrollo basado en [SpecialK](https://gitlab.com/Tetsuo-tek/SpecialK.git)/[SkRobot](https://gitlab.com/Tetsuo-tek/SkRobot.git) se ha logrado recrear un Nao virtual que integra el SDK naoqi_amd64 y un entorno de desarrollo con Python 2.7 y pynaoqi. En las carpetas `naoqi_virtual` y `naoqi_pySketch` se proporcionan los Dockerfiles que emulan un sistema Linux con arquitectura amd64. Simplemente construye estos dos Dockerfiles para crear una imagen ejecutable que dé vida a dos contenedores separados. A continuación se explica paso a paso cómo crear ambos contenedores.

## Descarga del repositorio y los binarios del SDK

Los tarballs del SDK de NAOqi (~310 MB en total) están almacenados con [Git LFS](https://git-lfs.github.com/) y no vienen incluidos en el clon superficial. Antes de construir cualquier imagen, descárgalos:

```bash
# 1. Clona el repositorio
git clone git@github.com:fjrodl/Docker-virtualNao-PyNaoqi.git
cd Docker-virtualNao-PyNaoqi

# 2. Descarga los objetos de Git LFS (tarballs reales del SDK)
git lfs pull

# 3. Verifica que los archivos son binarios reales (no punteros de texto)
file naoqi_virtual/naoqi-amd64-2.1.4.13.tar.bz2 naoqi_pySketch/pynaoqi-python2.7-2.1.4.13-linux64.tar.gz
```

Resultado esperado de `file`:
```
naoqi_virtual/naoqi-amd64-2.1.4.13.tar.bz2: bzip2 compressed data, block size = 900k
naoqi_pySketch/pynaoqi-python2.7-2.1.4.13-linux64.tar.gz: gzip compressed data, ...
```

Si `git lfs` no está instalado, instálalo primero ([instrucciones](https://git-lfs.github.com/)). Sin los binarios reales, la extracción con `tar` fallará durante el `docker build`.

## Creación del contenedor naoqi_virtual

Entra en la carpeta naoqi_virtual y ejecuta el siguiente comando para crear la imagen:

```bash
cd naoqi_virtual

docker buildx build --platform linux/amd64 -t nao .
```

Una vez creada la imagen, ejecuta el comando para crear el contenedor exponiendo el puerto 9559 en el que escucha el Nao:

```bash
docker run -it --name virtual_nao -p 9559:9559 nao
```

Al ejecutar este comando, el contenedor se iniciará y se ejecutará automáticamente el Nao virtual.

## Creación del contenedor naoqi_pySketch

Entra en la carpeta naoqi_pySketch y ejecuta el siguiente comando para crear la imagen:

```bash
docker buildx build --platform linux/amd64 -t pynaoqi .
```

Ahora procedemos a crear el contenedor habilitando la carpeta de trabajo como punto de comunicación entre la máquina anfitriona y el contenedor, con el comando que se muestra a continuación:

```bash
docker run -it --name naoqi_pySketch -v /ruta_absoluta/trabajo:/app pynaoqi
```

Si has seguido los pasos correctamente, todo estará listo, solo te deseamos mucha diversión.

## Comprobar que el virtual Nao funciona

Desde la carpeta `naoqi_virtual`:

```bash
# Arranca el Nao virtual en segundo plano
docker run -d --name virtual_nao_check -p 9559:9559 nao

# Espera unos segundos y verifica que ALMemory esté registrado
sleep 5
docker logs virtual_nao_check 2>&1 | grep -E "NAOqi version|ALMemory|ServiceDirectory listener"

# Verifica que el puerto 9559 está abierto
ss -tlnp | grep 9559

# Detén y limpia el contenedor de prueba
docker stop virtual_nao_check && docker rm virtual_nao_check
```

Resultado esperado en los logs:
```
[I] ... core.naoqi: ..::: starting NAOqi version 2.1.4 :::..
[I] ... qimessaging.servicedirectory: ServiceDirectory listener created on tcp://0.0.0.0:9559
[I] ... qimessaging.servicedirectory: Registered Service "ALMemory" (#4)
```

## Publish / Subscribe con ALMemory

Hay seis ejemplos completos de publish/subscribe en la carpeta `naoqi_pySketch/work/`:

- [![Ejemplo 1](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-1-pubsub.yml/badge.svg?branch=main)](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-1-pubsub.yml) `pubsub_publisher.py` / `pubsub_subscriber.py` — ejemplo 1: contador creciente publicado en `example/test/counter`.
- [![Ejemplo 2](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-2-latency.yml/badge.svg?branch=main)](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-2-latency.yml) `pubsub_latency.py` — ejemplo 2: medición de **latencia y jitter** mediante intervalos de llegada en `example/latency/seq`.
- [![Ejemplo 3](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-3-subscribe-event.yml/badge.svg?branch=main)](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-3-subscribe-event.yml) `subscribe_event.py` (+ `nao_subscribe_event_callback.py`) — ejemplo 3: **subscribeToEvent**, suscripcion a eventos de ALMemory en `example/subscribe_event/demo`.
- [![Ejemplo 4](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-4-albroker.yml/badge.svg?branch=main)](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-4-albroker.yml) `nao_broker_demo.py` (+ `nao_broker_module.py`) — ejemplo 4: **ALBroker**, modulos Python como servicios remotos.
- [![Ejemplo 5](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-5-multithread.yml/badge.svg?branch=main)](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-5-multithread.yml) `nao_multiprocessing_demo.py` — ejemplo 5: **multihilo / multiproceso** con ALMemory (ROS 2 vs NAOqi).
- `pubsub_payload.py` — ejemplo 6: **latencia y jitter con diferentes tamaños de payload** (sin accion de GitHub Actions asociada).

### [![Ejemplo 1](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-1-pubsub.yml/badge.svg?branch=main)](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-1-pubsub.yml) Ejemplo 1: contador (pub/sub básico)

**1. Arranca el virtual Nao (servidor):**

```bash
cd naoqi_virtual
docker run -d --name virtual_nao -p 9559:9559 nao
sleep 5
```

**2. Arranca el suscriptor:**

Desde la raíz del repositorio (`Docker-virtualNao-PyNaoqi/`):

```bash
docker run -d --name pubsub_subscriber --network host \
  -v $(pwd)/naoqi_pySketch/work:/app \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/pubsub_subscriber.py
```

Salida esperada (`docker logs pubsub_subscriber`):
```
Conectado a ALMemory en 127.0.0.1:9559
Suscrito a eventos de 'example/test/counter' (callback nao_memory_callback.on_memory_changed)
Esperando publicaciones en 'example/test/counter'. Ctrl+C para salir.
```

**3. Arranca el publicador:**

```bash
docker run --rm --network host \
  -v $(pwd)/naoqi_pySketch/work:/app \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/pubsub_publisher.py
```

Salida esperada:
```
Conectado a ALMemory en 127.0.0.1:9559
Publicando en 'example/test/counter' cada 2.0 s. Ctrl+C para salir.

[PUBLISHED] example/test/counter = 1
[PUBLISHED] example/test/counter = 2
...
```

El suscriptor recibirá cada valor mediante su callback de NAOqi:
```
[SUSCRIBED] example/test/counter = 1  (mensaje: ...)
[SUSCRIBED] example/test/counter = 2  (mensaje: ...)
```

## Flujo del ejemplo subscribeToEvent (ejemplo 3)

```mermaid
sequenceDiagram
    participant C as Contenedor pynaoqi
    participant S as Suscriptor subscribe_event.py
    participant M as Módulo callback nao_subscribe_event_callback.py
    participant A as ALMemory (NAOqi, :9559)
    participant P as Publicador (hilo interno)

    S->>A: ALProxy("ALMemory", ip, 9559)
    S->>A: subscribeToEvent(clave, modulo, metodo)
    A->>M: registra callback
    note over P: bucle insertData(clave, contador)
    P->>A: insertData(clave, valor)
    A->>M: on_event_changed(clave, valor, mensaje)
    M-->>S: imprime [EVENTO] clave=... valor=...
    note over S: bucle time.sleep(0.5) mantiene vivo
    S->>A: unsubscribeToEvent(clave, modulo)  (Ctrl+C)
```

### [![Ejemplo 2](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-2-latency.yml/badge.svg?branch=main)](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-2-latency.yml) Ejemplo 2: latencia y jitter

**1. Arranca el suscriptor de latencia:**

```bash
docker run -d --name pubsub_latency_sub --network host \
  -v $(pwd)/naoqi_pySketch/work:/app \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/pubsub_latency.py sub
```

**2. Arranca el publicador de timestamps:**

```bash
docker run --rm --network host \
  -v $(pwd)/naoqi_pySketch/work:/app \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/pubsub_latency.py pub
```

Salida esperada del suscriptor:
```
[SUSCRIBED] example/latency/ts = 1733936400000000  latencia = 1250 us  (muestra 1)
[SUSCRIBED] example/latency/ts = 1733936400500000  latencia = 980 us   (muestra 2)
...
[STATS] ultimas 20 muestras: latencia_media = 1100.0 us, jitter = 150.0 us
[RESUMEN] latencia_media = 1100.0 us
[RESUMEN] latencia_min = 800 us
[RESUMEN] latencia_max = 1400 us
[RESUMEN] jitter (desv. est.) = 150.0 us
```

### [![Ejemplo 4](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-4-albroker.yml/badge.svg?branch=main)](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-4-albroker.yml) Ejemplo 4: ALBroker (modulos Python como servicios remotos)

**Enunciado del ejercicio:**

El objetivo es comprender cómo NAOqi expone funcionalidad como servicios remotos.
En NAOqi 2.1 el registro de módulos Python como servicios remotos se realiza a
través del servicio directorio de `qi` (el mecanismo vigente; `ALBroker` y
`ALModule` se conservan por compatibilidad). El alumno debe:

1. Crear un módulo Python (`nao_broker_module.py`) con al menos dos métodos
   públicos invocables de forma remota, por ejemplo:
     - `saludar(nombre) -> str`: devuelve un saludo personalizado.
     - `sumar(a, b) -> int`: devuelve la suma de dos enteros.
2. Levantar un broker basado en `qi.Session` en el puerto `55555`
   (`listenStandalone`) conectado al NAO virtual (`127.0.0.1:9559`) y registrar
   el módulo con `registerService`, p. ej. `ModuloSaludo`.
3. Desde un cliente separado, conectarse al servicio directorio del broker
   (`qi.Session().connect("tcp://127.0.0.1:55555")`), obtener el servicio con
   `session.service("ModuloSaludo")` y llamar a `saludar()` y `sumar()`.
4. Publicar un valor en `ALMemory` desde el cliente (`raiseEvent`) para disparar
   un evento que el módulo reciba mediante su callback (`onSaludoDisparado`),
   verificando que la comunicación bidireccional funciona.

**Conceptos clave:**
- El servicio directorio de `qi` es el punto de entrada que registra el módulo
  Python como servicio remoto (sucesor del `ALBroker` clásico).
- Los métodos públicos del objeto Python quedan expuestos como métodos remotos.
- Otros procesos pueden invocarlos conectándose al puerto del broker y usando
  `session.service(nombre_modulo)`.
- El broker escucha en un puerto propio (`55555`) y se conecta al NAO en el
  puerto `9559`.
- En NAOqi 2.1 `insertData` no dispara eventos: para disparar un evento hay que
  usar `raiseEvent`.

**1. Arranca el broker (registra el modulo en NAOqi):**

```bash
docker run -d --name nao_broker --network host \
  -v $(pwd)/naoqi_pySketch/work:/app \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/nao_broker_demo.py broker
```

Salida esperada:
```
Broker escuchando en 0.0.0.0:55555, conectado a NAO 127.0.0.1:9559
Modulo 'ModuloSaludo' registrado en el broker.
Broker listo. Esperando llamadas de clientes. Ctrl+C para salir.
```

**2. Ejecuta el cliente (llama a los metodos remotos):**

```bash
docker run --rm --network host \
  -v $(pwd)/naoqi_pySketch/work:/app \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/nao_broker_demo.py client
```

Salida esperada del cliente:
```
Conectado al modulo remoto 'ModuloSaludo' en el puerto 55555
[CLIENTE] saludar('alumno') -> 'Hola, alumno!'
[CLIENTE] sumar(21, 21) -> 42
[CLIENTE] Publicado en 'example/broker/saludo' para disparar el evento.

Cliente terminado.
```

Y en los logs del broker se ve el modulo invocado y el evento recibido:
```
[MODULO] saludar('alumno') -> 'Hola, alumno!'
[MODULO] sumar(21, 21) -> 42
[EVENTO-BROKER] valor='evento desde ALBroker'
```

## Multihilo / Multiproceso en NAOqi (ROS 2 vs NAOqi)

NAOqi y ROS 2 gestionan la concurrencia de forma distinta. ROS 2 se basa en
DDS + executores (single/multi-threaded) con callback groups; NAOqi se basa
en el framework qi, ALBroker y ALMemory, donde los callbacks de eventos
disparan en hilos propios del framework.

### Figura 1: Multiproceso / multihilo en ROS 2

```mermaid
graph TD
    subgraph NA["Nodo A"]
        subgraph CGA1["Callback Group A1 [Mutuamente excluyente]"]
            cbA1[Callback timer]
            cbA2[Callback suscriptor]
        end
    end
    subgraph NB["Nodo B"]
        subgraph CGB1["Callback Group B1 [Reentrante]"]
            cbB1[Callback servicio]
            cbB2[Callback suscriptor]
        end
    end
    EXEC[Executor MultiThreaded<br/>pool de hilos]
    DDS[(DDS Middleware<br/>hilos de red)]

    NA --> EXEC
    NB --> EXEC
    DDS --> NA
    DDS --> NB
    EXEC -.-> cbA1
    EXEC -.-> cbA2
    EXEC -.-> cbB1
    EXEC -.-> cbB2

    style EXEC fill:#f9f,stroke:#333
    style DDS fill:#bbf,stroke:#333
```

**Puntos clave ROS 2:**
- Cada `Nodo` puede tener uno o más `CallbackGroup`.
- Un `Executor` (SingleThreaded o MultiThreaded) ejecuta los callbacks desde
  su pool de hilos.
- Los grupos **mutuamente excluyentes** no ejecutan dos callbacks del mismo
  grupo a la vez; los **reentrantes** sí permiten concurrencia.
- DDS mantiene hilos de red propios que entregan los mensajes al executor.

---

### Figura 2: Multihilo en NAOqi

```mermaid
graph TD
    subgraph NQ["NAOqi Framework (qi / ALBroker)"]
        subgraph AB["ALBroker (puerto 55555)"]
            Modulo[ModuloSaludo ALModule<br/>metodos remotos expuestos]
        end
        subgraph AM["ALMemory (ServiceDirectory + ALMemory :9559)"]
            Evento[Evento example/multithread/contador]
        end
        HN[Hilo NAOqi 1<br/>callback on_event_changed]
        HN2[Hilo NAOqi 2<br/>callback on_event_changed]
    end
    subgraph CT["Contenedor pynaoqi (Python 2.7 + GIL)"]
        HP[Hilo publicador<br/>insertData cada 1 s]
        HW[Hilo worker Python<br/>procesa cola + lock]
        Cola[(Queue.Queue<br/>cola thread-safe)]
    end

    HP --> AM
    AM --> Evento
    Evento -.-> HN
    Evento -.-> HN2
    HN --> Cola
    HN2 --> Cola
    Cola --> HW
    Modulo -.-> AB
    AB -.-> AM

    style NQ fill:#f9f,stroke:#333
    style CT fill:#bbf,stroke:#333
    style Cola fill:#bfb,stroke:#333
```

**Puntos clave NAOqi:**
- `ALBroker` es el punto de entrada que registra módulos Python
  (`ALModule`) en el servicio directorio de NAOqi.
- Los callbacks de `ALMemory` (via `subscribeToEvent`) se invocan desde
  **hilos internos de NAOqi**, no desde el hilo principal de Python.
- Python 2.7 tiene un **GIL**, por lo que el estado compartido entre el
  callback (hilo NAOqi) y el hilo worker debe protegerse con un `Lock`.
- Lo recomendable es que el callback solo encole el evento y que un hilo
  worker de Python lo procese, evitando trabajo pesado dentro del callback.

---

### [![Ejemplo 5](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-5-multithread.yml/badge.svg?branch=main)](https://github.com/fjrodl/Docker-virtualNao-PyNaoqi/actions/workflows/ci-example-5-multithread.yml) Ejemplo 5: multihilo con ALMemory

`nao_multiprocessing_demo.py` combina publicador, suscriptor y worker:

```bash
docker run --rm --network host \
  -v $(pwd)/naoqi_pySketch/work:/app \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/nao_multiprocessing_demo.py
```

Salida esperada:
```
Conectado a ALMemory en 127.0.0.1:9559
Suscrito a eventos de 'example/multithread/contador'.
Multihilo NAOqi activo. Ctrl+C para salir.

[PUBLISHER] example/multithread/contador = 1
[WORKER] clave='example/multithread/contador' valor=1  (procesados=1, compartido=1)
[PUBLISHER] example/multithread/contador = 2
[WORKER] clave='example/multithread/contador' valor=2  (procesados=2, compartido=2)
...
Total eventos procesados: N
Ejemplo multihilo detenido.
```

### Ejemplo 6: latencia y jitter con diferentes tamaños de payload

**Nota:** este ejemplo **no tiene accion de GitHub Actions** asociada; ejecútalo manualmente.

El objetivo es observar el compromiso (trade-off) al cambiar el tamaño del paquete publicado en ALMemory: a mayor tamano de payload, mayor latencia y jitter.

**1. Arranca el suscriptor de payloads:**

```bash
docker run -d --name pubsub_payload_sub --network host \
  -v $(pwd)/naoqi_pySketch/work:/app \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/pubsub_payload.py sub
```

**2. Arranca el publicador de payloads:**

```bash
docker run --rm --network host \
  -v $(pwd)/naoqi_pySketch/work:/app \
  -e PYTHONPATH=/app:/naoqi/pynaoqi-python2.7-2.1.4.13-linux64 \
  pynaoqi:test python2.7 /app/pubsub_payload.py pub
```

El publicador escribe en tres claves independientes (`example/payload/small`, `example/payload/medium`, `example/payload/large`) con strings de aproximadamente 10, 100 y 1000 bytes respectivamente. El suscriptor mide el intervalo de llegada y el jitter para cada clave, mostrando por pantalla la diferencia de comportamiento segun el tamano del paquete.

Salida esperada del suscriptor (extracto):
```
[SUSCRIBED] example/payload/small (tamano=pequeno, len=20, muestra 1, llegada=850 us)
[SUSCRIBED] example/payload/medium (tamano=mediano, len=110, muestra 1, llegada=1200 us)
[SUSCRIBED] example/payload/large (tamano=grande, len=1010, muestra 1, llegada=2500 us)
...
[STATS] example/payload/small (tamano=pequeno): intervalo_medio=980.0 us, jitter=45.0 us
[STATS] example/payload/medium (tamano=mediano): intervalo_medio=1020.0 us, jitter=110.0 us
[STATS] example/payload/large (tamano=grande): intervalo_medio=1150.0 us, jitter=320.0 us
```

### Limpieza

```bash
docker stop virtual_nao pubsub_subscriber pubsub_latency_sub 2>/dev/null
docker rm virtual_nao pubsub_subscriber pubsub_latency_sub 2>/dev/null
```

## Notas importantes

- **Arquitectura:** el SDK NAOqi (`naoqi-amd64-2.1.4.13-linux64`) y la imagen base `python:2.7` son **solo amd64**, por lo que la imagen debe construirse con `--platform linux/amd64`. Construir para `arm64` no funcionará con estos binarios.
- **Tarballs del SDK (Git LFS):** `naoqi-amd64-2.1.4.13.tar.bz2` (y `pynaoqi-*.tar.gz` en `naoqi_pySketch`) están rastreados por Git LFS (véase `.gitattributes`). Antes de construir, asegúrate de que los archivos binarios reales estén presentes en el árbol de trabajo (por ejemplo, `git lfs pull`). Los punteros comprometidos (~133 bytes) no son archivos válidos y la extracción con `tar` fallará.
- **Base image:** `python:2.7` está basada en Debian buster (EOL); sus repositorios se movieron a `archive.debian.org`, lo cual ya está corregido en el `Dockerfile`.
- **Sin hardware:** no se ejecuta el robot como daemon por defecto para evitar actuación sobre hardware físico. Los ejemplos se validan contra el contenedor `nao:test` corriendo en localhost.

## Licencia y componentes de terceros

El código propio de este repositorio (Dockerfiles, scripts de Python,
ejemplos de publish/subscribe, `subscribeEvent`, `ALBroker`, multihilo y
documentación) se distribuye bajo la [Licencia MIT](LICENSE).

Este proyecto depende de componentes de terceros con condiciones propias:

- **SDK NAOqi y pynaoqi** (Aldebaran / SoftBank Robotics): software
  propietario distribuido únicamente en binario. Los tarballs se obtienen
  mediante Git LFS y no son código abierto; su uso está sujeto a los términos
  del fabricante. Este repositorio no los incluye ni los redistribuye como
  fuente.
- **`nao-publisher-template.py`**: template original de SkRobot /
  SpecialK (Daniele Di Ottavio, Tetsuo-tek), distribuido bajo
  **CC BY-NC-ND 4.0** (Atribución - No Comercial - Sin Obras Derivadas).
  Se conserva únicamente como referencia; no se deriva código nuevo de él.

## Estructura del repositorio

```
naoqi_virtual/          # Dockerfile y SDK del Nao virtual (puerto 9559)
naoqi_pySketch/         # Dockerfile del entorno de desarrollo (pynaoqi, PySketch, pck)
  work/
    pubsub_publisher.py           # ejemplo 1: publicador de contador
    pubsub_subscriber.py          # ejemplo 1: suscriptor de contador
    pubsub_latency.py             # ejemplo 2: medicion de latencia y jitter
    nao_memory_callback.py        # modulo de callback para ejemplo 1
    subscribe_event.py            # ejemplo 3: subscribeToEvent (ALMemory)
    nao_subscribe_event_callback.py  # modulo de callback para ejemplo 3
    nao_broker_demo.py            # ejemplo 4: ALBroker (broker + cliente)
    nao_broker_module.py          # modulo ALModule para ejemplo 4
    nao_multiprocessing_demo.py   # ejemplo 5: multihilo con ALMemory
    pubsub_payload.py               # ejemplo 6: latencia y jitter con diferentes payloads (sin CI)
    nao-publisher-template.py     # template original de SkRobot
boost/                  # librerias boost 1.55 para runtime de NAOqi
Dockerfile
README.md               # este archivo (landing, espanol)
README.es.md            # copia en espanol (mantenida por compatibilidad)
PLAN.md                 # plan y evidencia de verificacion
.gitignore
```

## Contexto académico

Este repositorio se utiliza para las prácticas de **middleware para el diseño de
software en robots** del máster universitario en **Robótica e Inteligencia
Artificial (MU-Robotica e Inteligencia Artificial)** de la
[Universidad de León](https://www.unileon.es/estudiantes/oferta-academica/masteres/mu-robotica-e-inteligencia-artificial/plan-estudios?id=1751007&cursoa=2026&te=M).

Los ejemplos cubren publish/subscribe con ALMemory, suscripción a eventos
(`subscribeToEvent`), ALBroker con módulos Python remotos y modelos de
concurrencia (multihilo con locks y colas), comparados con ROS 2.

<p align="center">
  <a href="https://www.unileon.es/universidad/identidad-visual-corporativa">
    <img src="https://www.unileon.es/ficheros/informacion_general/id_visual_corporativa/logotipos_2023/png/logotipo-universidad-de-leon-01.png"
         alt="Logo de la Universidad de León" width="260">
  </a>
</p>
