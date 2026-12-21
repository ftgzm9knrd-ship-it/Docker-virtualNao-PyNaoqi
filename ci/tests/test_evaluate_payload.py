# -*- coding: utf-8 -*-
"""
Pruebas del evaluador con DATOS SINTETICOS (synthetic=true).

Validan los tres niveles de notificacion, el error funcional, los valores
exactamente iguales a los umbrales y el tratamiento de metricas ausentes o
invalidas. No sustituyen la ejecucion real del experimento.

Ejecutar:  python3 -m unittest discover -s ci/tests -v
"""
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import evaluate_payload as ev  # noqa: E402

THRESHOLDS_FILE = os.path.join(os.path.dirname(HERE), "thresholds.yml")
TH, TH_ERR = ev.load_thresholds(THRESHOLDS_FILE)


def payload(mean=1.0, p95=1.8, jitter=0.45, loss=0.0, received=50):
    return {"received": received, "expected": 50, "loss_pct": loss, "jitter_ms": jitter,
            "latency_ms": {"mean": mean, "p95": p95}}


def metrics(**over):
    m = {"synthetic": True, "status": "complete",
         "payloads": {p: payload() for p in ev.PAYLOADS}}
    for p, values in over.items():
        m["payloads"][p] = payload(**values)
    return m


def run(m, outcome="success", thresholds_file=THRESHOLDS_FILE):
    with tempfile.TemporaryDirectory() as d:
        mp = os.path.join(d, "m.json")
        if m is not None:
            with open(mp, "w") as f:
                json.dump(m, f)
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = ev.main(["--metrics", mp, "--thresholds", thresholds_file,
                            "--out-dir", d, "--functional-outcome", outcome, "--summary", ""])
        with open(os.path.join(d, "evaluation.json")) as f:
            res = json.load(f)["result"]
    return code, res, buf.getvalue()


class TestThresholdsFile(unittest.TestCase):
    def test_config_is_valid(self):
        self.assertEqual(TH_ERR, [])
        for p in ev.PAYLOADS:
            self.assertEqual(set(TH[p]), {m[0] for m in ev.METRICS})


class TestLevels(unittest.TestCase):
    def test_normal_is_info(self):
        code, res, out = run(metrics())
        self.assertEqual((code, res["overall"]), (0, "INFO"))
        self.assertEqual(out.count("::notice"), 3)
        self.assertNotIn("::error", out)

    def test_moderate_degradation_is_warning(self):
        w = TH["medium"]["latency_mean_ms"]["warning"]
        code, res, out = run(metrics(medium={"mean": w + 1}))
        self.assertEqual((code, res["overall"]), (0, "WARNING"))
        self.assertIn("::warning title=Ejemplo 6 - medium - latency_mean_ms", out)

    def test_critical_degradation_fails(self):
        c = TH["large"]["jitter_ms"]["critical"]
        code, res, out = run(metrics(large={"jitter": c + 1}))
        self.assertEqual((code, res["overall"]), (1, "PERFORMANCE_ERROR"))
        self.assertIn("::error title=Ejemplo 6 - large - jitter_ms", out)

    def test_all_notices_kept_with_critical_error(self):
        wm = TH["medium"]["latency_mean_ms"]["warning"]
        cl = TH["large"]["latency_p95_ms"]["critical"]
        code, res, out = run(metrics(medium={"mean": wm + 0.5}, large={"p95": cl + 5}))
        self.assertEqual(code, 1)
        self.assertIn("::notice title=Ejemplo 6 - small", out)
        self.assertIn("::warning", out)
        self.assertIn("::error", out)

    def test_message_contains_metric_payload_value_threshold(self):
        c = TH["small"]["latency_p95_ms"]["critical"]
        _, _, out = run(metrics(small={"p95": c + 2}))
        line = [l for l in out.splitlines() if l.startswith("::error")][0]
        for token in ("Latencia P95", "small", ev.fmt(c + 2, "ms"), ev.fmt(c, "ms")):
            self.assertIn(token, line)


class TestBoundaries(unittest.TestCase):
    def test_equal_to_warning_is_info(self):
        w = TH["small"]["latency_mean_ms"]["warning"]
        code, res, _ = run(metrics(small={"mean": w}))
        self.assertEqual((code, res["overall"]), (0, "INFO"))

    def test_equal_to_critical_is_warning(self):
        c = TH["small"]["latency_mean_ms"]["critical"]
        code, res, _ = run(metrics(small={"mean": c}))
        self.assertEqual((code, res["overall"]), (0, "WARNING"))

    def test_just_above_critical_is_error(self):
        c = TH["small"]["latency_mean_ms"]["critical"]
        code, _, _ = run(metrics(small={"mean": c + 0.001}))
        self.assertEqual(code, 1)

    def test_loss_zero_is_info_and_any_loss_is_warning(self):
        self.assertEqual(run(metrics())[0], 0)
        code, res, _ = run(metrics(large={"loss": 1.0}))
        self.assertEqual((code, res["overall"]), (0, "WARNING"))


class TestFunctionalErrors(unittest.TestCase):
    def test_missing_metrics_file(self):
        code, res, _ = run(None)
        self.assertEqual((code, res["overall"]), (2, "FUNCTIONAL_ERROR"))

    def test_incomplete_run(self):
        m = metrics()
        m["status"] = "timeout"
        self.assertEqual(run(m)[0], 2)

    def test_missing_payload(self):
        m = metrics()
        del m["payloads"]["medium"]
        self.assertEqual(run(m)[0], 2)

    def test_no_messages_received(self):
        self.assertEqual(run(metrics(small={"received": 0}))[0], 2)

    def test_no_messages_is_not_reported_as_performance_error(self):
        m = metrics()
        for p in ev.PAYLOADS:
            m["payloads"][p] = {"received": 0, "expected": 50, "loss_pct": 100.0,
                                "jitter_ms": None, "latency_ms": {"mean": None, "p95": None}}
        m["status"] = "timeout"
        code, res, out = run(m, outcome="failure")
        self.assertEqual((code, res["overall"]), (2, "FUNCTIONAL_ERROR"))
        self.assertEqual(res["findings"], [])
        self.assertEqual(res["performance"], "NOT_EVALUATED")
        self.assertEqual(out.count("::error"), 5)   # verificacion + status + 3 payloads

    def test_missing_metric_value(self):
        self.assertEqual(run(metrics(large={"p95": None}))[0], 2)

    def test_invalid_metric_values(self):
        for bad in ("abc", float("nan"), -1.0, True):
            with self.subTest(bad=bad):
                m = metrics()
                m["payloads"]["small"]["jitter_ms"] = bad
                self.assertEqual(run(m)[0], 2)

    def test_functional_step_failure(self):
        self.assertEqual(run(metrics(), outcome="failure")[0], 2)

    def test_functional_error_has_priority_over_performance(self):
        c = TH["large"]["jitter_ms"]["critical"]
        m = metrics(large={"jitter": c + 1})
        m["status"] = "timeout"
        code, res, _ = run(m)
        self.assertEqual(code, 2)
        self.assertEqual(res["performance"], "FAILED")


class TestThresholdConfig(unittest.TestCase):
    def _write(self, cfg):
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(cfg, f)
        f.close()
        self.addCleanup(os.unlink, f.name)
        return f.name

    def _base(self):
        return {"defaults": {m[0]: {"warning": 1, "critical": 2} for m in ev.METRICS}}

    def test_incoherent_thresholds(self):
        cfg = self._base()
        cfg["defaults"]["jitter_ms"] = {"warning": 5, "critical": 1}
        self.assertEqual(run(metrics(), thresholds_file=self._write(cfg))[0], 2)

    def test_missing_threshold(self):
        cfg = self._base()
        del cfg["defaults"]["loss_pct"]
        self.assertEqual(run(metrics(), thresholds_file=self._write(cfg))[0], 2)

    def test_per_payload_override(self):
        cfg = self._base()
        cfg["defaults"]["latency_mean_ms"] = {"warning": 3, "critical": 10}
        cfg["defaults"]["latency_p95_ms"] = {"warning": 5, "critical": 15}
        cfg["defaults"]["jitter_ms"] = {"warning": 2, "critical": 5}
        cfg["defaults"]["loss_pct"] = {"warning": 0, "critical": 2}
        cfg["payloads"] = {"large": {"latency_mean_ms": {"warning": 0.5, "critical": 0.8}}}
        code, res, _ = run(metrics(), thresholds_file=self._write(cfg))
        self.assertEqual(code, 1)
        self.assertEqual(res["payload_level"], {"small": "INFO", "medium": "INFO",
                                                "large": "ERROR"})


if __name__ == "__main__":
    unittest.main()
