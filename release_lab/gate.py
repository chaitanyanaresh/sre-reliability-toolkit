"""Fail-closed release gate using observed HTTP availability and p95 latency."""
import argparse
import json
import math
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def probe(url, count, timeout):
    results = []
    for _ in range(count):
        started = time.monotonic()
        try:
            with urlopen(url, timeout=timeout) as response:
                status = response.status
                response.read(4096)
        except HTTPError as exc:
            status = exc.code
            exc.close()
        except (OSError, URLError, ValueError):
            status = 0
        results.append((status, (time.monotonic() - started) * 1000))
    return results


def summarize(samples, target):
    if not samples:
        raise ValueError("no samples")
    failures = sum(not 200 <= status < 300 for status, _ in samples)
    duration = sorted(ms for _, ms in samples)
    n = len(samples)
    allowed = n * (1.0 - target)
    return {
        "requests": n,
        "failures": failures,
        "availability": (n - failures) / n,
        "sample_error_budget_allowed": round(allowed, 6),
        "sample_error_budget_remaining": round(allowed - failures, 6),
        "p95_ms": round(duration[math.ceil(0.95 * n) - 1], 3),
    }


def evaluate(baseline, candidate, target=0.99, max_p95_ms=250, max_regression_ms=100, min_samples=100):
    if not (0 < target < 1 and max_p95_ms > 0 and max_regression_ms >= 0 and min_samples >= 100):
        raise ValueError("invalid gate thresholds")
    if len(baseline) < min_samples or len(candidate) < min_samples:
        return {"decision": "HOLD", "reasons": ["insufficient samples"]}
    base, cand = summarize(baseline, target), summarize(candidate, target)
    reasons = []
    if base["availability"] < target or base["p95_ms"] > max_p95_ms:
        reasons.append("baseline violates availability or latency threshold")
    if cand["availability"] < target:
        reasons.append("candidate exceeds sample error budget")
    if cand["p95_ms"] > max_p95_ms:
        reasons.append("candidate exceeds p95 latency threshold")
    if cand["p95_ms"] - base["p95_ms"] > max_regression_ms:
        reasons.append("candidate p95 latency regressed")
    return {"decision": "HOLD" if reasons else "PROMOTE",
            "reasons": reasons or ["all sample checks passed"],
            "baseline": base, "candidate": cand,
            "thresholds": {"availability": target, "max_p95_ms": max_p95_ms,
                           "max_p95_regression_ms": max_regression_ms, "min_samples": min_samples}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline")
    parser.add_argument("candidate")
    parser.add_argument("--samples", type=int, default=100)
    parser.add_argument("--timeout", type=float, default=2)
    parser.add_argument("--target", type=float, default=0.99)
    parser.add_argument("--max-p95-ms", type=float, default=250)
    parser.add_argument("--max-regression-ms", type=float, default=100)
    args = parser.parse_args()
    if not (100 <= args.samples <= 10000 and math.isfinite(args.timeout) and args.timeout > 0
            and 0 < args.target < 1 and math.isfinite(args.max_p95_ms) and args.max_p95_ms > 0
            and math.isfinite(args.max_regression_ms) and args.max_regression_ms >= 0):
        parser.error("invalid sample count, timeout or thresholds")
    report = evaluate(probe(args.baseline, args.samples, args.timeout),
                      probe(args.candidate, args.samples, args.timeout),
                      args.target, args.max_p95_ms, args.max_regression_ms, args.samples)
    print(json.dumps(report, indent=2))
    return 0 if report["decision"] == "PROMOTE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
