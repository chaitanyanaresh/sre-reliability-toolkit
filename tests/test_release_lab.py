import threading
import unittest
from urllib.request import urlopen

from release_lab.gate import evaluate, probe
from release_lab.service import Simulator


def samples(n=100, failures=0, ms=4):
    return [(503 if i < failures else 200, ms) for i in range(n)]


class ReleaseGateTests(unittest.TestCase):
    def test_healthy(self):
        self.assertEqual(evaluate(samples(), samples())["decision"], "PROMOTE")

    def test_budget_boundary(self):
        self.assertEqual(evaluate(samples(), samples(failures=1))["decision"], "PROMOTE")
        self.assertEqual(evaluate(samples(), samples(failures=2))["decision"], "HOLD")

    def test_insufficient_samples(self):
        self.assertEqual(evaluate(samples(99), samples())["decision"], "HOLD")

    def test_baseline_failure(self):
        self.assertEqual(evaluate(samples(failures=5), samples())["decision"], "HOLD")

    def test_latency(self):
        self.assertEqual(evaluate(samples(), samples(ms=300))["decision"], "HOLD")

    def test_regression(self):
        self.assertEqual(evaluate(samples(), samples(ms=120))["decision"], "HOLD")

    def test_transport_errors(self):
        self.assertEqual(evaluate(samples(), [(0, 3)] * 100)["decision"], "HOLD")

    def test_http_integration(self):
        with Simulator(("127.0.0.1", 0), fail_every=5) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}"
                for path in ("/healthz", "/readyz"):
                    with urlopen(url + path, timeout=2) as response:
                        self.assertEqual(response.status, 200)
                data = probe(url + "/checkout", 100, 2)
                report = evaluate(samples(), data)
                self.assertEqual(report["candidate"]["failures"], 20)
                self.assertEqual(report["decision"], "HOLD")
                with urlopen(url + "/metrics", timeout=2) as response:
                    metrics = response.read().decode()
                self.assertIn('lab_checkout_requests_total{status="503"} 20', metrics)
                self.assertIn('lab_checkout_requests_total{status="200"} 80', metrics)
            finally:
                server.shutdown()
                worker.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
