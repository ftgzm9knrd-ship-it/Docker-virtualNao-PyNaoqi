#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Calibracion de umbrales a partir de varias ejecuciones reales del ejemplo 6.

Busca todos los payload_metrics.json bajo una carpeta (artefactos descargados),
descarta las ejecuciones sinteticas o incompletas, y calcula por payload y
metrica: n, media, desviacion estandar, minimo y maximo entre ejecuciones.

Propone umbrales con esta regla (documentada en el README):
  warning  = redondeo_arriba( max(media + 3*desv, 1.5*maximo) )
  critical = redondeo_arriba( 3 * warning )
  (perdida: warning 0 %, critical 2 %, fijos)
El redondeo es hacia arriba al multiplo de 0,5 ms.

Uso:
  python3 ci/calibrate_thresholds.py calibration/ [--csv calibration/summary.csv]
"""
import argparse
import csv
import glob
import json
import math
import os
import sys

PAYLOADS = ["small", "medium", "large"]
METRICS = [
    ("latency_mean_ms", ("latency_ms", "mean")),
    ("latency_p95_ms", ("latency_ms", "p95")),
    ("jitter_ms", ("jitter_ms",)),
    ("loss_pct", ("loss_pct",)),
]


def get(d, path):
    for k in path:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def mean(v):
    return sum(v) / len(v)


def sd(v):
    if len(v) < 2:
        return 0.0
    m = mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def ceil_half(x):
    return math.ceil(x * 2) / 2.0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--csv")
    a = ap.parse_args(argv)

    files = sorted(glob.glob(os.path.join(a.folder, "**", "payload_metrics.json"), recursive=True))
    runs = []
    for f in files:
        try:
            with open(f, encoding="utf-8") as fh:
                m = json.load(fh)
        except (OSError, ValueError):
            print("Ignorado (ilegible): %s" % f)
            continue
        if m.get("synthetic") or m.get("status") != "complete":
            print("Ignorado (sintetico o incompleto): %s" % f)
            continue
        if any(float((m.get("config") or {}).get(k) or 0) > 0
               for k in ("artificial_delay_ms", "artificial_jitter_ms")):
            print("Ignorado (con retardo artificial): %s" % f)
            continue
        runs.append(m)

    if len(runs) < 2:
        print("Se necesitan al menos 2 ejecuciones validas (hay %d)." % len(runs))
        return 1

    print("\nEjecuciones validas: %d\n" % len(runs))
    rows = []
    print("%-7s %-16s %4s %8s %8s %8s %8s | %8s %8s"
          % ("payload", "metrica", "n", "media", "desv", "min", "max", "warning", "critical"))
    for p in PAYLOADS:
        for mid, path in METRICS:
            vals = [get(r["payloads"].get(p), path) for r in runs]
            vals = [float(v) for v in vals if isinstance(v, (int, float))]
            if not vals:
                continue
            mu, s, lo, hi = mean(vals), sd(vals), min(vals), max(vals)
            if mid == "loss_pct":
                w, c = 0.0, 2.0
            else:
                w = ceil_half(max(mu + 3 * s, 1.5 * hi))
                c = ceil_half(3 * w)
            rows.append([p, mid, len(vals), round(mu, 3), round(s, 3), round(lo, 3),
                         round(hi, 3), w, c])
            print("%-7s %-16s %4d %8.3f %8.3f %8.3f %8.3f | %8.1f %8.1f"
                  % (p, mid, len(vals), mu, s, lo, hi, w, c))

    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["payload", "metric", "n", "mean", "sd", "min", "max",
                        "suggested_warning", "suggested_critical"])
            w.writerows(rows)
        print("\nResumen guardado en %s" % a.csv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
