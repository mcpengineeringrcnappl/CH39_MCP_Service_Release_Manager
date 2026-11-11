##### Build, deploy, measure and roll back {#advanced-lab-39}

The pinned evaluator produces a release review. The [edition lab pack](#edition-lab-pack) actually deploys that same domain computation behind a local HTTP gateway, scales it to two healthy containers, introduces a failing canary, and restores the original route. Apply the pack first. This isolated extension does not alter the chapter's database or deploy a production cluster.

**Build prerequisites:** The chapter-owned backend and frontend images provide the dependency base and gateway. A fresh checkout must build them; do not assume another machine's cached images exist.

```sh
docker compose build backend frontend
docker compose -f compose.lab.yaml build blue green
docker compose -f compose.lab.yaml run --rm --no-deps verify \
  python -m pytest -q -p no:cacheprovider /lab/test_delivery_lab.py
docker compose -f compose.lab.yaml up -d --wait --scale blue=2
docker compose -f compose.lab.yaml run --rm --no-deps verify \
  python /lab/verify_delivery.py baseline
```

`backend/delivery_lab.py` exposes `POST /evaluate`, calling the existing `domain.evaluate` with synthetic profile data. `Dockerfile.lab` copies source into versioned images; blue/green services have no source bind mounts. The gateway binds `http://127.0.0.1:5399`. It is unauthenticated and synthetic: never expose it publicly.

The verifier sends **64 real requests with concurrency 8**, checks business results, measures p95, and requires two healthy instance identifiers. Record image identities with `docker image inspect mcp-ch39-delivery:v1 mcp-ch39-delivery:broken-canary`; mutable tags alone do not establish immutable identity.

**Inject failure:** The canary passes `/health` but deliberately returns HTTP 503 for the business operation.

```sh
DELIVERY_ROUTE=canary.conf docker compose -f compose.lab.yaml \
  up -d --no-deps --force-recreate gateway
docker compose -f compose.lab.yaml run --rm --no-deps verify \
  python /lab/verify_delivery.py canary
```

Predict mixed success and failure. Nginx weights apply per resolved backend address, so two blue replicas affect the share; do not assume exactly 25 percent. Automatic upstream retries are disabled so failures remain visible.

**Roll back without rebuilding:**

```sh
DELIVERY_ROUTE=blue.conf docker compose -f compose.lab.yaml \
  up -d --no-deps --force-recreate gateway
docker compose -f compose.lab.yaml run --rm --no-deps verify \
  python /lab/verify_delivery.py rollback
docker image inspect mcp-ch39-delivery:v1
```

**Recorded run:** Baseline: 64 requests, 0 errors, p95 28.24 ms. Canary: 64 requests, 10 errors, p95 11.56 ms. Rollback: 64 requests, 0 errors, p95 20.61 ms. Both healthy replicas received traffic and the blue image identity remained unchanged. Reports are in `docs/delivery-evidence/`. These are observations, not capacity promises; quick failures can lower latency while reducing reliability.

**Change and complete:** Add a schema-invalid request and assert HTTP 422 separately from availability errors. Retain the baseline workload. Finish when both endpoint tests pass, canary failures are visible, rollback restores the successful sample, and image identity proves reuse. Stop only this lab with `docker compose -f compose.lab.yaml down`; it has no database volume.

**Production boundary:** This verifies local build, deployment, horizontal replication, failure detection and routing rollback. It does not establish cluster HA, autoscaling, database recovery, TLS, production identity, zero-downtime promotion, or sustained capacity.