"""In-cluster load generator. A new connection per request lets the Service spread load over replicas."""

import json
import os
import statistics
import threading
import time

import httpx

URL = "http://graphrag-api/v1/query"
HEADERS = {"Authorization": f"Bearer {os.environ['TOKEN']}"}
BODY = {"domain": "finance", "question": "Which policies govern the Current Account product?"}
SECONDS, THREADS = int(os.environ.get("SECONDS_", "420")), int(os.environ.get("THREADS", "24"))

samples: list[tuple[float, float, bool]] = []


def worker() -> None:
    while time.time() < end:
        t0 = time.time()
        try:
            ok = httpx.post(URL, json=BODY, headers=HEADERS, timeout=30).status_code == 200
        except Exception:
            ok = False
        samples.append((t0, (time.time() - t0) * 1000, ok))


start = time.time()
end = start + SECONDS
threads = [threading.Thread(target=worker) for _ in range(THREADS)]
for t in threads:
    t.start()
for t in threads:
    t.join()
for i in range(0, SECONDS, 30):
    window = [s for s in samples if start + i <= s[0] < start + i + 30]
    if window:
        lat = sorted(s[1] for s in window)
        print(json.dumps({"from_s": i, "rps": round(len(window) / 30, 1), "p50_ms": round(statistics.median(lat)),
                          "p95_ms": round(lat[int(0.95 * (len(lat) - 1))]),
                          "errors": sum(not s[2] for s in window)}))
