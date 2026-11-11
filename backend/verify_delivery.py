"""Measure actual routed requests; never claim production capacity from this sample."""

import argparse
import asyncio
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx


async def verify(phase):
    semaphore = asyncio.Semaphore(8)

    async def request(client):
        async with semaphore:
            started = time.perf_counter()
            response = await client.post("http://gateway/evaluate", json={"wave_percent": 10})
            elapsed = (time.perf_counter() - started) * 1000
            if response.status_code == 200:
                assert response.json()["evaluation"]["allowed"] is True
            return {"status": response.status_code, "latency_ms": elapsed,
                    "instance": response.json().get("instance"), "release": response.json().get("release")}

    async with httpx.AsyncClient(timeout=15) as client:
        results = await asyncio.gather(*(request(client) for _ in range(64)))
    errors = sum(result["status"] != 200 for result in results)
    instances = sorted({result["instance"] for result in results if result["instance"]})
    assert len(instances) >= 2, "Traffic must reach at least two healthy replicas."
    if phase == "canary":
        assert 0 < errors < 64, "Canary must expose actual failures alongside healthy traffic."
    else:
        assert errors == 0, "Baseline/rollback must restore successful business requests."
        assert {result["release"] for result in results} == {"v1"}
    latencies = sorted(result["latency_ms"] for result in results)
    report = {"phase": phase, "checked_at": datetime.now(timezone.utc).isoformat(),
              "requests": 64, "concurrency": 8, "errors": errors, "instances": instances,
              "p95_ms": round(latencies[math.ceil(len(latencies) * 0.95) - 1], 2),
              "scope": "Local synthetic release-policy HTTP workload; not production capacity or database failover."}
    directory = Path("/evidence")
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"delivery-{phase}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["baseline", "canary", "rollback"])
    asyncio.run(verify(parser.parse_args().phase))