#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Evaluador de Quality Gates del ejemplo 6.

Lee las metricas generadas por pubsub_payload_ci.py (payload_metrics.json) y
los umbrales (thresholds.yml), evalua cada metrica de cada payload por
separado, emite anotaciones de GitHub Actions (notice / warning / error),
genera un informe Markdown (GITHUB_STEP_SUMMARY) y ficheros de evaluacion
(JSON y CSV).

Codigos de salida:
  0  INFO o WARNING   (workflow correcto, con o sin advertencias)
  1  ERROR de rendimiento (alguna metrica supera el umbral critico)
  2  ERROR funcional (datos ausentes/invalidos, prueba funcional fallida
     o configuracion de umbrales invalida)

Uso:
  python3 evaluate_payload.py --metrics results/payload_metrics.json \
      --thresholds ci/thresholds.yml --out-dir results \
      [--functional-outcome success|failure|skipped|cancelled]
"""
import argparse
import csv
import json
import math
import os
import sys

PAYLOADS = ["small", "medium", "large"]
LEVEL_RANK = {"INFO": 0, "WARNING": 1, "ERROR": 2}

# (id, nombre legible, ruta dentro del JSON de cada payload, orientacion)
METRICS = [
    ("latency_mean_ms", "Latencia media", ("latency_ms", "mean"),
     "Revisar retardos introducidos en publicador/suscriptor, la carga del runner "
     "o cambios en la serializacion del mensaje."),
    ("latency_p95_ms", "Latencia P95", ("latency_ms", "p95"),
     "Hay picos de latencia: posible contencion de CPU en el runner o pausas del "
     "planificador. Repetir la ejecucion y comparar con el historico."),
    ("jitter_ms", "Jitter", ("jitter_ms",),
     "Variabilidad elevada: comprobar la estabilidad del runner y el ciclo de "
     "sondeo del suscriptor (poll_cycle_ms)."),
    ("loss_pct", "Perdida de mensajes", ("loss_pct",),
     "Se han perdido mensajes: comprobar que el suscriptor sondea mas rapido que "
     "la cadencia de publicacion y que no hay reinicios de NAOqi."),
]
UNITS = {"latency_mean_ms": "ms", "latency_p95_ms": "ms", "jitter_ms": "ms", "loss_pct": "%"}


# ------------------------------------------------------------- utilidades ---

def _escape_data(s):
    return s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_prop(s):
    return _escape_data(s).replace(":", "%3A").replace(",", "%2C")


def annotate(level, title, message, stream=None):
    cmd = {"INFO": "notice", "WARNING": "warning", "ERROR": "error"}[level]
    out = stream or sys.stdout
    out.write("::%s title=%s::%s\n" % (cmd, _escape_prop(title), _escape_data(message)))


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def get_path(d, path):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def classify(value, warning, critical):
    """Igualdad al umbral => nivel inferior (el umbral es el maximo admitido)."""
    if value > critical:
        return "ERROR"
    if value > warning:
        return "WARNING"
    return "INFO"


def fmt(v, unit=""):
    if not is_number(v):
        return "n/d"
    return ("%.3f" % v).rstrip("0").rstrip(".") + (" " + unit if unit else "")


# ---------------------------------------------------------------- umbrales --

def load_thresholds(path):
    """Devuelve (umbrales_por_payload, lista_de_errores)."""
    errors = []
    try:
        with open(path, encoding="utf-8") as f:
            if path.endswith((".yml", ".yaml")):
                import yaml
                cfg = yaml.safe_load(f)
            else:
                cfg = json.load(f)
    except Exception as e:  # noqa: BLE001
        return None, ["No se pudo leer el fichero de umbrales %s: %s" % (path, e)]

    if not isinstance(cfg, dict) or not isinstance(cfg.get("defaults"), dict):
        return None, ["El fichero de umbrales no tiene seccion 'defaults'"]

    per_payload = {}
    overrides = cfg.get("payloads") or {}
    for p in PAYLOADS:
        per_payload[p] = {}
        ov = overrides.get(p) or {}
        for mid, _, _, _ in METRICS:
            t = dict(cfg["defaults"].get(mid) or {})
            t.update(ov.get(mid) or {})
            w, c = t.get("warning"), t.get("critical")
            if not (is_number(w) and is_number(c)):
                errors.append("Umbral ausente o no numerico: %s / %s" % (p, mid))
                continue
            if w > c:
                errors.append("Umbral incoherente en %s / %s: warning (%s) > critical (%s)"
                              % (p, mid, w, c))
                continue
            per_payload[p][mid] = {"warning": float(w), "critical": float(c)}
    return per_payload, errors


# --------------------------------------------------------------- evaluacion --

def evaluate(metrics, thresholds, functional_outcome="success"):
    """Devuelve un dict con el resultado completo de la evaluacion."""
    functional_errors = []
    findings = []          # una entrada por payload y metrica
    payload_level = {}

    if functional_outcome not in (None, "", "success"):
        functional_errors.append(
            "La verificacion funcional del workflow no fue correcta (resultado: %s). "
            "Revisar los logs del publicador y del suscriptor." % functional_outcome)

    if metrics is None:
        functional_errors.append("No hay metricas: payload_metrics.json ausente o ilegible.")
        metrics = {}
    else:
        status = metrics.get("status")
        if status != "complete":
            functional_errors.append(
                "El experimento no termino correctamente (status=%s)." % status)

    payloads = metrics.get("payloads") if isinstance(metrics.get("payloads"), dict) else {}

    for p in PAYLOADS:
        data = payloads.get(p)
        payload_level[p] = "INFO"
        if not isinstance(data, dict):
            functional_errors.append("Faltan las metricas del payload '%s'." % p)
            payload_level[p] = "ERROR"
            continue
        received = data.get("received")
        if not is_number(received) or received <= 0:
            # Sin mensajes no hay nada que medir: un unico error funcional y no se
            # evaluan sus metricas (evita clasificar p. ej. perdida=100 % como
            # error de rendimiento cuando la causa es un fallo de comunicacion).
            functional_errors.append(
                "No se recibieron mensajes del payload '%s': no se evalua su rendimiento. "
                "Comprobar la conexion del publicador con ALMemory." % p)
            payload_level[p] = "ERROR"
            continue

        for mid, name, path, guidance in METRICS:
            value = get_path(data, path)
            th = (thresholds or {}).get(p, {}).get(mid)
            entry = {"payload": p, "metric": mid, "name": name, "value": value,
                     "warning": th["warning"] if th else None,
                     "critical": th["critical"] if th else None,
                     "unit": UNITS[mid]}
            if not is_number(value) or value < 0:
                entry["level"] = "ERROR"
                entry["kind"] = "functional"
                entry["message"] = ("%s — %s: metrica ausente o invalida (valor=%r). "
                                    "No se puede evaluar el rendimiento."
                                    % (name, p, value))
                functional_errors.append(entry["message"])
            elif th is None:
                entry["level"] = "ERROR"
                entry["kind"] = "functional"
                entry["message"] = "%s — %s: no hay umbral configurado." % (name, p)
                functional_errors.append(entry["message"])
            else:
                level = classify(value, th["warning"], th["critical"])
                entry["level"] = level
                entry["kind"] = "performance"
                unit = UNITS[mid]
                if level == "INFO":
                    entry["message"] = ("%s — %s: %s dentro de limites (<= %s)."
                                        % (name, p, fmt(value, unit), fmt(th["warning"], unit)))
                elif level == "WARNING":
                    entry["message"] = ("%s — %s: %s supera el umbral de advertencia (%s) "
                                        "sin superar el critico (%s). %s"
                                        % (name, p, fmt(value, unit), fmt(th["warning"], unit),
                                           fmt(th["critical"], unit), guidance))
                else:
                    entry["message"] = ("%s — %s: %s supera el umbral critico (%s). %s"
                                        % (name, p, fmt(value, unit),
                                           fmt(th["critical"], unit), guidance))
            findings.append(entry)
            if LEVEL_RANK[entry["level"]] > LEVEL_RANK[payload_level[p]]:
                payload_level[p] = entry["level"]

    perf_levels = [f["level"] for f in findings if f["kind"] == "performance"]
    if any(l == "ERROR" for l in perf_levels):
        performance = "FAILED"
    elif any(l == "WARNING" for l in perf_levels):
        performance = "PASSED_WITH_WARNINGS"
    elif perf_levels:
        performance = "PASSED"
    else:
        performance = "NOT_EVALUATED"

    if functional_errors:
        overall, exit_code = "FUNCTIONAL_ERROR", 2
    elif performance == "FAILED":
        overall, exit_code = "PERFORMANCE_ERROR", 1
    elif performance == "PASSED_WITH_WARNINGS":
        overall, exit_code = "WARNING", 0
    else:
        overall, exit_code = "INFO", 0

    return {
        "overall": overall,
        "exit_code": exit_code,
        "functional": "FAILED" if functional_errors else "PASSED",
        "performance": performance,
        "functional_errors": functional_errors,
        "payload_level": payload_level,
        "findings": findings,
        "synthetic": bool(metrics.get("synthetic", False)),
        "poll_cycle_ms": metrics.get("poll_cycle_ms"),
        "config": metrics.get("config"),
    }


# ---------------------------------------------------------------- informes --

STATE_LABEL = {"INFO": "PASS", "WARNING": "WARN", "ERROR": "FAIL"}
PERF_LABEL = {"PASSED": "PASSED", "PASSED_WITH_WARNINGS": "PASSED WITH WARNINGS",
              "FAILED": "FAILED", "NOT_EVALUATED": "NOT EVALUATED"}


def build_markdown(result, thresholds):
    by = {(f["payload"], f["metric"]): f for f in result["findings"]}
    lines = ["# NAOqi Performance Report — Example 06", ""]
    if result["synthetic"]:
        lines += ["> **DATOS SINTETICOS** — esta evaluacion no procede de una ejecucion real.", ""]
    lines += ["**Functional tests:** %s  " % result["functional"],
              "**Performance tests:** %s  " % PERF_LABEL[result["performance"]],
              "**Estado global:** %s" % result["overall"], ""]

    lines += ["## Metricas por payload", "",
              "| Payload | Latencia media | Latencia P95 | Jitter | Perdida | Estado |",
              "|---|---|---|---|---|---|"]
    for p in PAYLOADS:
        cells = []
        for mid, _, _, _ in METRICS:
            f = by.get((p, mid))
            cells.append(fmt(f["value"], UNITS[mid]) if f else "n/d")
        lines.append("| %s | %s | %s |" % (p, " | ".join(cells),
                                            STATE_LABEL[result["payload_level"][p]]))

    lines += ["", "## Umbrales aplicados (warning / critico)", "",
              "| Payload | Latencia media | Latencia P95 | Jitter | Perdida |",
              "|---|---|---|---|---|"]
    for p in PAYLOADS:
        cells = []
        for mid, _, _, _ in METRICS:
            t = (thresholds or {}).get(p, {}).get(mid)
            cells.append("%s / %s" % (fmt(t["warning"], UNITS[mid]), fmt(t["critical"], UNITS[mid]))
                         if t else "n/d")
        lines.append("| %s | %s |" % (p, " | ".join(cells)))

    lines += ["", "## Avisos", ""]
    for msg in dict.fromkeys(result["functional_errors"]):
        lines.append("- **ERROR (funcional)** — %s" % msg)
    for p in PAYLOADS:
        perf = [f for f in result["findings"] if f["payload"] == p and f["kind"] == "performance"]
        bad = [f for f in perf if f["level"] != "INFO"]
        if perf and not bad:
            lines.append("- **INFO** — %s: todas las metricas dentro de los limites." % p)
        for f in bad:
            lines.append("- **%s** — %s" % (f["level"], f["message"]))

    pc = result.get("poll_cycle_ms") or {}
    lines += ["", "_Resolucion de la medida: ciclo de sondeo medio %s, P95 %s._"
              % (fmt(pc.get("mean"), "ms"), fmt(pc.get("p95"), "ms")), ""]
    return "\n".join(lines)


def write_outputs(result, thresholds, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "evaluation.json"), "w", encoding="utf-8") as f:
        json.dump({"result": result, "thresholds": thresholds}, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "evaluation.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["payload", "metric", "value", "unit", "warning", "critical", "level", "kind"])
        for x in result["findings"]:
            w.writerow([x["payload"], x["metric"], x["value"], x["unit"], x["warning"],
                        x["critical"], x["level"], x["kind"]])
    md = build_markdown(result, thresholds)
    with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as f:
        f.write(md)
    return md


def emit_annotations(result, stream=None):
    for msg in dict.fromkeys(result["functional_errors"]):
        annotate("ERROR", "Ejemplo 6 - error funcional", msg, stream)
    for p in PAYLOADS:
        perf = [f for f in result["findings"] if f["payload"] == p and f["kind"] == "performance"]
        bad = [f for f in perf if f["level"] != "INFO"]
        if perf and not bad:
            annotate("INFO", "Ejemplo 6 - %s" % p,
                     "%s: todas las metricas dentro de los limites normales." % p, stream)
        for f in bad:
            annotate(f["level"], "Ejemplo 6 - %s - %s" % (p, f["metric"]), f["message"], stream)


# -------------------------------------------------------------------- main --

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--metrics", required=True)
    ap.add_argument("--thresholds", required=True)
    ap.add_argument("--out-dir", default=".")
    ap.add_argument("--functional-outcome", default="success")
    ap.add_argument("--summary", default=os.environ.get("GITHUB_STEP_SUMMARY"))
    args = ap.parse_args(argv)

    thresholds, th_errors = load_thresholds(args.thresholds)

    metrics = None
    try:
        with open(args.metrics, encoding="utf-8") as f:
            metrics = json.load(f)
        if not isinstance(metrics, dict):
            metrics = None
    except (OSError, ValueError):
        metrics = None

    result = evaluate(metrics, thresholds, args.functional_outcome)
    if th_errors:
        result["functional_errors"] = th_errors + result["functional_errors"]
        result["functional"] = "FAILED"
        result["overall"], result["exit_code"] = "FUNCTIONAL_ERROR", 2

    emit_annotations(result)
    md = write_outputs(result, thresholds, args.out_dir)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as f:
            f.write(md + "\n")

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write("overall=%s\nperformance=%s\nfunctional=%s\n"
                    % (result["overall"], result["performance"], result["functional"]))

    print("Estado global: %s (codigo de salida %d)" % (result["overall"], result["exit_code"]))
    return result["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
