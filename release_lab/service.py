"""Local checkout API simulator with Prometheus-compatible counters."""
import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Simulator(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, fail_every=0, delay_ms=0):
        super().__init__(address, Handler)
        self.fail_every = fail_every
        self.delay_ms = delay_ms
        self.lock = threading.Lock()
        self.total = self.errors = 0
        self.duration = 0.0

    def checkout(self):
        start = time.monotonic()
        with self.lock:
            self.total += 1
            failed = bool(self.fail_every and self.total % self.fail_every == 0)
            if failed:
                self.errors += 1
        time.sleep(self.delay_ms / 1000)
        with self.lock:
            self.duration += time.monotonic() - start
        return 503 if failed else 200

    def metrics(self):
        with self.lock:
            good, bad = self.total - self.errors, self.errors
            return (
                "# TYPE lab_checkout_requests_total counter\n"
                f'lab_checkout_requests_total{{status="200"}} {good}\n'
                f'lab_checkout_requests_total{{status="503"}} {bad}\n'
                "# TYPE lab_checkout_duration_seconds_sum counter\n"
                f"lab_checkout_duration_seconds_sum {self.duration:.6f}\n"
            ).encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        route = self.path.split("?", 1)[0]
        if route == "/metrics":
            self.respond(200, self.server.metrics(), "text/plain; version=0.0.4")
        elif route in ("/healthz", "/readyz"):
            self.respond(200, b'{"status":"ok"}')
        elif route == "/checkout":
            status = self.server.checkout()
            self.respond(status, json.dumps({"status": "ok" if status == 200 else "simulated_failure"}).encode())
        else:
            self.respond(404, b'{"status":"not_found"}')

    def respond(self, code, body, content_type="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--fail-every", type=int, default=0, help="Fail every Nth checkout (0 = healthy)")
    parser.add_argument("--delay-ms", type=int, default=0)
    args = parser.parse_args()
    if args.fail_every < 0 or args.delay_ms < 0:
        parser.error("failure interval and delay must be nonnegative")
    with Simulator((args.host, args.port), args.fail_every, args.delay_ms) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
