#!/usr/bin/env python2.7
# -*- coding: utf-8 -*-
"""
Ejemplo 6 instrumentado para CI: latencia extremo a extremo, P95, jitter,
intervalo entre llegadas y perdida de mensajes por tamano de payload.

Basado en pubsub_payload.py (que se conserva sin cambios como referencia).

Diferencias con el original:
  - El publicador incluye en cada mensaje un numero de secuencia y el instante
    de envio (us). El suscriptor calcula latencia = t_llegada - t_envio.
    Es valido porque publicador y suscriptor se ejecutan en la misma maquina
    (--network host) y comparten reloj.
  - El publicador envia un numero FIJO de mensajes por tamano y termina solo
    (sin depender de `timeout`, que provocaba muestras anomalas al final).
  - El suscriptor escribe las metricas en JSON y las muestras crudas en CSV.
  - Parametros configurables por variables de entorno.

Definiciones de metricas (por tamano de payload):
  latencia      = t_llegada - t_envio de cada mensaje (ms)
  latencia P95  = percentil 95 por el metodo nearest-rank
  jitter        = desviacion estandar muestral de la latencia (ms)
  intervalo     = t_llegada(n) - t_llegada(n-1) (ms), solo informativo
  perdida       = (esperados - recibidos) / esperados * 100

Limitacion: el suscriptor consulta ALMemory por sondeo (getData). La latencia
medida incluye hasta un ciclo de sondeo (POLL_SLEEP + duracion de las 3
llamadas getData). Ese ciclo se mide y se guarda en el JSON.

Variables de entorno:
  NAO_IP, NAO_PORT          destino ALMemory (127.0.0.1:9559)
  PAYLOAD_SAMPLES           mensajes por tamano (50)
  PAYLOAD_INTERVAL          segundos entre publicaciones consecutivas (0.2)
  POLL_SLEEP                segundos entre ciclos de sondeo del suscriptor (0.001)
  SUB_TIMEOUT               segundos maximos de espera del suscriptor (180)
  RESULTS_DIR               carpeta de resultados (/app/results)
  ARTIFICIAL_DELAY_MS       retardo artificial por mensaje (0), para escenarios
  ARTIFICIAL_DELAY_SIZES    tamanos afectados por el retardo: "small,medium,large"
  ARTIFICIAL_JITTER_MS      retardo aleatorio adicional 0..N ms (0)

Uso:
  python2.7 pubsub_payload_ci.py sub
  python2.7 pubsub_payload_ci.py pub
"""
from __future__ import print_function

import csv
import datetime
import json
import math
import os
import random
import signal
import sys
import time

try:
    from naoqi import ALProxy
except ImportError as e:
    print("ERROR: no se pudo importar naoqi: %s" % e)
    print("Ejecuta este script dentro del contenedor pynaoqi:test.")
    sys.exit(1)


def env_float(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        print("ERROR: valor invalido en %s" % name)
        sys.exit(1)


def env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        print("ERROR: valor invalido en %s" % name)
        sys.exit(1)


NAO_IP = os.environ.get("NAO_IP", "127.0.0.1")
NAO_PORT = env_int("NAO_PORT", 9559)
SAMPLES = env_int("PAYLOAD_SAMPLES", 50)
INTERVAL = env_float("PAYLOAD_INTERVAL", 0.2)
POLL_SLEEP = env_float("POLL_SLEEP", 0.001)
SUB_TIMEOUT = env_float("SUB_TIMEOUT", 180)
RESULTS_DIR = os.environ.get("RESULTS_DIR", "/app/results")
DELAY_MS = env_float("ARTIFICIAL_DELAY_MS", 0)
DELAY_SIZES = [s.strip() for s in
               os.environ.get("ARTIFICIAL_DELAY_SIZES", "small,medium,large").split(",")
               if s.strip()]
JITTER_MS = env_float("ARTIFICIAL_JITTER_MS", 0)

# (nombre, clave ALMemory, tamano nominal en bytes)
PAYLOADS = [
    ("small", "example/payload/small", 10),
    ("medium", "example/payload/medium", 100),
    ("large", "example/payload/large", 1000),
]

running = [True]


def stop(signum, frame):
    running[0] = False


signal.signal(signal.SIGINT, stop)
signal.signal(signal.SIGTERM, stop)


def now_us():
    return int(time.time() * 1e6)


def sleep_safe(seconds):
    """sleep que no se acorta si llega una senal (Python 2 lo interrumpe)."""
    end = time.time() + seconds
    while running[0]:
        remaining = end - time.time()
        if remaining <= 0:
            break
        time.sleep(min(remaining, 0.05))


def connect():
    try:
        memory = ALProxy("ALMemory", NAO_IP, NAO_PORT)
        print("Conectado a ALMemory en %s:%d" % (NAO_IP, NAO_PORT))
        sys.stdout.flush()
        return memory
    except Exception as e:
        print("ERROR: no se pudo conectar a ALMemory (%s:%d): %s" % (NAO_IP, NAO_PORT, e))
        sys.stdout.flush()
        sys.exit(1)


# ---------------------------------------------------------------- payload ---

def build_payload(seq, t_send, nominal):
    """Formato: 'seq|t_envio_us|' + relleno 'x' hasta el tamano nominal.
    Si la cabecera ya supera el tamano nominal, no se rellena."""
    header = "%06d|%d|" % (seq, t_send)
    return header + "x" * max(0, nominal - len(header))


def parse_payload(value):
    """Devuelve (seq, t_envio_us) o None si el valor no tiene el formato."""
    try:
        parts = str(value).split("|", 2)
        return int(parts[0]), int(parts[1])
    except (ValueError, IndexError):
        return None


# ------------------------------------------------------------- estadistica --

def mean(values):
    return sum(values) / float(len(values)) if values else None


def std_dev(values):
    n = len(values)
    if n < 2:
        return None
    m = mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / float(n - 1))


def percentile(values, p):
    """Percentil por el metodo nearest-rank."""
    if not values:
        return None
    ordered = sorted(values)
    k = int(math.ceil(p / 100.0 * len(ordered))) - 1
    return ordered[max(0, min(k, len(ordered) - 1))]


def r3(x):
    return None if x is None else round(x, 3)


# --------------------------------------------------------------- publicador -

def run_publisher():
    memory = connect()
    print("Publicando %d mensajes por tamano cada %.3f s (retardo artificial=%.1f ms en %s, "
          "jitter artificial=0..%.1f ms)" % (SAMPLES, INTERVAL, DELAY_MS,
                                             ",".join(DELAY_SIZES), JITTER_MS))
    sys.stdout.flush()

    sent = dict((name, 0) for name, _, _ in PAYLOADS)
    for seq in range(1, SAMPLES + 1):
        if not running[0]:
            break
        for name, key, nominal in PAYLOADS:
            if not running[0]:
                break
            t_send = now_us()
            value = build_payload(seq, t_send, nominal)
            # El retardo artificial va DESPUES de tomar el timestamp, por lo que
            # se suma a la latencia medida (simula un canal mas lento).
            extra = 0.0
            if name in DELAY_SIZES:
                extra += DELAY_MS
            if JITTER_MS > 0:
                extra += random.uniform(0, JITTER_MS)
            if extra > 0:
                time.sleep(extra / 1000.0)
            memory.insertData(key, value)
            sent[name] += 1
            print("[PUBLISHED] %s (tamano=%s, len=%d, seq %d)" % (key, name, len(value), seq))
            sys.stdout.flush()
            sleep_safe(INTERVAL)

    print("[PUB-DONE] enviados: %s" % ", ".join("%s=%d" % (n, sent[n]) for n, _, _ in PAYLOADS))
    sys.stdout.flush()
    sys.exit(0 if all(sent[n] == SAMPLES for n, _, _ in PAYLOADS) else 2)


# -------------------------------------------------------------- suscriptor --

def run_subscriber():
    memory = connect()
    start_us = now_us()

    state = {}
    for name, key, nominal in PAYLOADS:
        state[name] = {"key": key, "nominal": nominal, "last_value": None,
                       "seqs": set(), "samples": [], "last_arrival": None,
                       "bytes": None, "invalid": 0, "duplicates": 0}
        try:
            # Valor previo (si existe) para no contarlo como mensaje nuevo
            state[name]["last_value"] = memory.getData(key)
        except Exception:
            pass

    print("READY suscriptor de payload (esperando %d mensajes por tamano, timeout %.0f s)"
          % (SAMPLES, SUB_TIMEOUT))
    sys.stdout.flush()

    cycle_times = []
    status = "complete"
    try:
        while True:
            if not running[0]:
                status = "interrupted"
                break
            if (now_us() - start_us) / 1e6 > SUB_TIMEOUT:
                status = "timeout"
                break
            if all(SAMPLES in s["seqs"] for s in state.values()):
                break

            cycle_start = time.time()
            for name, _, _ in PAYLOADS:
                s = state[name]
                try:
                    value = memory.getData(s["key"])
                except Exception:
                    continue
                arrival = now_us()
                if value is None or value == s["last_value"]:
                    continue
                s["last_value"] = value
                parsed = parse_payload(value)
                if parsed is None:
                    s["invalid"] += 1
                    continue
                seq, t_send = parsed
                if t_send < start_us:      # mensaje de una ejecucion anterior
                    continue
                if seq in s["seqs"]:
                    s["duplicates"] += 1
                    continue
                s["seqs"].add(seq)
                s["bytes"] = len(str(value))
                interarrival = None
                if s["last_arrival"] is not None:
                    interarrival = arrival - s["last_arrival"]
                s["last_arrival"] = arrival
                latency = arrival - t_send
                s["samples"].append((seq, t_send, arrival, latency, interarrival, s["bytes"]))
                print("[RECEIVED] %s (tamano=%s, seq %d, latencia=%.3f ms)"
                      % (s["key"], name, seq, latency / 1000.0))
                sys.stdout.flush()
            cycle_times.append((time.time() - cycle_start) * 1000.0)
            time.sleep(POLL_SLEEP)
    finally:
        write_results(state, status, cycle_times)

    sys.exit(0 if status == "complete" else 3)


def write_results(state, status, cycle_times):
    try:
        if not os.path.isdir(RESULTS_DIR):
            os.makedirs(RESULTS_DIR)
    except OSError as e:
        print("ERROR: no se pudo crear %s: %s" % (RESULTS_DIR, e))
        return

    result = {
        "example": "06-pubsub-payload",
        "synthetic": False,
        "generated_at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": status,
        "config": {
            "samples_per_payload": SAMPLES,
            "publish_interval_s": INTERVAL,
            "poll_sleep_s": POLL_SLEEP,
            "artificial_delay_ms": DELAY_MS,
            "artificial_delay_sizes": DELAY_SIZES,
            "artificial_jitter_ms": JITTER_MS,
        },
        "poll_cycle_ms": {
            "mean": r3(mean(cycle_times)),
            "p95": r3(percentile(cycle_times, 95)),
        },
        "payloads": {},
    }

    csv_path = os.path.join(RESULTS_DIR, "payload_samples.csv")
    # Python 2 necesita "wb" para csv; Python 3, "w" con newline=""
    f = open(csv_path, "wb") if sys.version_info[0] == 2 else open(csv_path, "w", newline="")
    with f:
        w = csv.writer(f)
        w.writerow(["payload", "seq", "t_send_us", "t_arrival_us", "latency_us",
                    "interarrival_us", "bytes"])
        for name, _, _ in PAYLOADS:
            for row in state[name]["samples"]:
                w.writerow([name] + ["" if v is None else v for v in row])

    print("\n[RESUMEN] Metricas por tamano de payload:")
    for name, key, nominal in PAYLOADS:
        s = state[name]
        lat = [row[3] / 1000.0 for row in s["samples"]]
        inter = [row[4] / 1000.0 for row in s["samples"] if row[4] is not None]
        received = len(s["seqs"])
        loss = (SAMPLES - received) * 100.0 / SAMPLES if SAMPLES else None
        result["payloads"][name] = {
            "key": key,
            "nominal_bytes": nominal,
            "actual_bytes": s["bytes"],
            "expected": SAMPLES,
            "received": received,
            "loss_pct": r3(loss),
            "invalid": s["invalid"],
            "duplicates": s["duplicates"],
            "latency_ms": {
                "mean": r3(mean(lat)),
                "p50": r3(percentile(lat, 50)),
                "p95": r3(percentile(lat, 95)),
                "min": r3(min(lat) if lat else None),
                "max": r3(max(lat) if lat else None),
            },
            "jitter_ms": r3(std_dev(lat)),
            "interarrival_ms": {
                "mean": r3(mean(inter)),
                "std": r3(std_dev(inter)),
            },
        }
        p = result["payloads"][name]
        print("  [STATS] %s: recibidos=%d/%d, latencia media=%s ms, P95=%s ms, jitter=%s ms, "
              "perdida=%s %%" % (name, received, SAMPLES, p["latency_ms"]["mean"],
                                 p["latency_ms"]["p95"], p["jitter_ms"], p["loss_pct"]))

    json_path = os.path.join(RESULTS_DIR, "payload_metrics.json")
    with open(json_path, "w") as f:
        json.dump(result, f, indent=2, sort_keys=True)
    print("[RESULTS] estado=%s, ficheros: %s, %s" % (status, json_path, csv_path))
    sys.stdout.flush()


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("pub", "sub"):
        print("Uso: python2.7 pubsub_payload_ci.py [pub|sub]")
        sys.exit(1)
    if SAMPLES < 2:
        print("ERROR: PAYLOAD_SAMPLES debe ser >= 2")
        sys.exit(1)
    if sys.argv[1] == "pub":
        run_publisher()
    else:
        run_subscriber()


if __name__ == "__main__":
    main()
