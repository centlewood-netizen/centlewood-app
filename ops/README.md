# Runtime and deployment

This Compose stack is a single-host deployment baseline, not a guarantee of
10,000 concurrent users. Capacity depends on the CPU and memory limits, request
mix, database capacity, cache hit rate, and video delivery. Run representative
load tests before setting production limits; scale the stateless web and backend
services horizontally and use managed/high-availability PostgreSQL, Redis, and
Elasticsearch for production.

## Local stack

1. Copy `.env.example` to `.env`. Replace every `replace-with-*` value with a unique secret and set `DJANGO_ALLOWED_HOSTS` and `DJANGO_CORS_ALLOWED_ORIGINS` to the public host/origin. Keep `.env` out of source control. For AWS, prefer a task/instance role over static access keys.
2. Set `AWS_STORAGE_BUCKET_NAME` to the private bucket created by Terraform, and give the Django runtime role only the required bucket object permissions.
3. Set `vm.max_map_count=262144` on the Docker host for Elasticsearch.
4. Terminate HTTPS at a trusted load balancer and pass `X-Forwarded-Proto: https` to HAProxy. The Compose HAProxy listener is HTTP on port 8080; it does not provision certificates or terminate public TLS.
5. Start services with `docker compose up --build -d`. The backend image runs `collectstatic`; the `static-assets` one-shot service copies `STATIC_ROOT` into a shared read-only volume for Nginx.
6. Apply schema migrations and build the initial search index:

   ```sh
   docker compose exec backend python manage.py migrate
   docker compose exec backend python manage.py search_index --rebuild
   ```

7. Nginx serves the Django admin assets from the shared static volume, sends `/api/` and `/admin/` to Gunicorn, and sends localized public pages to Next.js. Grafana remains local-only at `http://localhost:3001`.

## Flutterwave subscriptions

Set `FLUTTERWAVE_SECRET_KEY` in the private `.env` file (use a Flutterwave test secret key for development). Set `FRONTEND_BASE_URL` to the public Next.js origin in deployed environments so Flutterwave can redirect customers back to the payment result page. The current subscription prices are charged in USD; configure the Flutterwave account to accept USD card payments. Never expose the secret key through a `NEXT_PUBLIC_*` variable. Run `python manage.py migrate` before starting the updated application. A subscription is activated only after the backend verifies the returned transaction with Flutterwave.

## Capacity and Gunicorn

- `ops/gunicorn.conf.py` derives `max(4, 2 * allocated_CPU + 1)` workers from the container CPU affinity/quota unless `GUNICORN_WORKERS` is explicitly set. An explicit value below four is rejected.
- Gunicorn uses synchronous-Django-compatible `gthread` workers (default four threads per worker), a bounded backlog, keep-alive, and `max_requests` with jitter. Tune workers and threads against the container memory limit and PostgreSQL connection budget; the formula is a starting point, not a capacity test.
- Nginx allows 8,192 connections per worker, while HAProxy is configured for at most 16,384 connections. Raise file-descriptor limits, proxy/load-balancer limits, and host capacity together if measurements warrant it.
- Media is stored separately from Django static assets; serve video/HLS through the configured object-storage/CDN path rather than Nginx/Gunicorn.

## AWS media

Terraform in `ops/aws` creates a private, encrypted, versioned S3 bucket and a CloudFront distribution whose viewers must present a trusted signature. It deliberately does not make video objects public. Configure `media_bucket_name`, `application_origin`, and a CloudFront public key in a private `terraform.tfvars`, then run `terraform -chdir=ops/aws init`, `plan`, and `apply`. Configure remote encrypted Terraform state before team use.

The application-side CloudFront signing key/cookie issuance and HLS playback authorization are not implemented. Until that entitlement flow is connected and tested, keep the CloudFront hostname unset and do not send paid media through the distribution. S3 storage currently generates private, short-lived object URLs; HLS playlists with multiple segments require a signed-cookie flow or equivalent authorization for every segment.

## Operational requirements

- Set production `DJANGO_ALLOWED_HOSTS`, `DJANGO_CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_SECRET_KEY`, database/Redis passwords, AWS role permissions, and Sentry DSN through a secret manager. Production rejects wildcard hosts/origins and sets secure session/CSRF cookies.
- Terminate public TLS at a trusted load balancer and forward the original `X-Forwarded-Proto`; do not expose Django, Redis, PostgreSQL, or Elasticsearch ports publicly.
- Compose uses one PostgreSQL, Redis, and Elasticsearch instance. It has no cross-zone failover, backup schedule, autoscaling policy, or 10,000-user load-test evidence.
- The Celery HLS task is callable from application code but is not yet attached to an upload/publish workflow. Add lifecycle cleanup for old HLS outputs before enabling repeated transcodes.
- Prometheus scrapes Django's internal `/metrics/` endpoint. Grafana is bound to loopback in compose; change that only behind authenticated TLS access.

## Swarm production deployment

`docker-compose.prod.yml` is a Docker Swarm stack, not a regular `docker compose up` deployment. It uses `start-first` rolling updates and rollback for stateless services. This reduces planned-update downtime; it does not make the single-instance database, Redis, Elasticsearch, local static volume, or a single-host Swarm highly available.

1. Prepare a Linux Docker Swarm manager, registry access (`docker login`), a TLS-terminating upstream load balancer, and a production `.env` copied from `.env.example`. Set unique secrets and the real registry. Do not commit `.env`; restrict it with `chmod 600 .env`. Prefer a secrets manager/Swarm secrets for long-lived credentials.
2. The deployment host must be the one node carrying both labels below because it hosts the local named volumes and Nginx's shared static assets:

   ```sh
   docker swarm init --advertise-addr <private-node-ip>
   node_id="$(docker info --format '{{.Swarm.NodeID}}')"
   docker node update --label-add centlewood-static=true "$node_id"
   docker node update --label-add centlewood-stateful=true "$node_id"
   sudo sysctl -w vm.max_map_count=262144
   ```

   Persist `vm.max_map_count` in the host's sysctl configuration. All manager nodes eligible for HAProxy must have the repository at the same absolute path because the stack mounts the Nginx, HAProxy, Prometheus, and Grafana configuration files from the host.
3. Configure the host firewall before deployment. Swarm's host-mode Grafana port is published on the node's interfaces; allow TCP/3001 only from loopback (or omit the port and use an SSH tunnel). Do not rely on the compose file alone to make host-mode ports loopback-only.
4. From the designated manager/deployment node, run `bash deploy.sh`. It validates the resolved Compose config and Nginx config, builds and pushes tagged images, runs backward-compatible migrations and `collectstatic`, and deploys the stack. For a first install, it starts the stack once to bring up the database before applying migrations; zero-downtime only applies to later updates with a healthy old version.
5. Before each release, use expand/contract database changes: deploy schema additions compatible with the old app, deploy the new app, then remove obsolete schema in a later release. The script runs migrations before updating services and cannot make destructive or incompatible migrations zero-downtime. Inspect failed updates with `docker stack ps centlewood` and service logs; Swarm's update policy is configured to roll back failed tasks.

The default replica counts and CPU/memory reservations are starting points, not proof of capacity for 10,000 users. Benchmark the real workload and tune Gunicorn workers, database connections, Celery concurrency, Nginx, HAProxy, and host limits together. Production scale beyond one host requires managed/replicated PostgreSQL, Redis, and Elasticsearch, shared/object storage or a CDN for assets, and an external load balancer. In particular, do not add another `centlewood-static=true` node until the local static volume has been replaced with shared storage.

## Load testing with Locust

Run load tests against an isolated staging deployment or a production-like environment for which you have explicit authorization. A 10,000-user run can degrade availability and create persistent comments; do not point it at production without an approved window, monitoring, an abort plan, and a tested backup/restore. Increase traffic in measured stages (for example 100, 500, 1,000, then 10,000 users) and stop if error rate, p95 latency, database connections, or memory cross agreed limits.

Install the separate test dependency and prepare a CSV of dedicated test accounts with one account per simulated user where possible:

```csv
username,password
locust-user-0001,replace-with-test-password
locust-user-0002,replace-with-test-password
```

Keep the CSV out of version control and restrict its permissions. Set `LOCUST_USERS_CSV` to its path. To avoid accidentally targeting another host, the test requires both an exact hostname allowlist and an authorization acknowledgement. Writes are disabled by default; enable them only on disposable test data:

```sh
python -m venv .venv-loadtest
. .venv-loadtest/bin/activate
python -m pip install -r requirements-loadtest.txt

export LOCUST_USERS_CSV=/secure/path/locust-users.csv
export LOCUST_ALLOWED_HOSTS=staging.centlewood.example.com
export LOCUST_AUTHORIZED_TARGET=I_OWN_OR_AM_AUTHORIZED
export LOCUST_ENABLE_WRITES=1

mkdir -p results
locust -f locustfile.py \
  --host https://staging.centlewood.example.com \
  --headless --users 10000 --spawn-rate 25 --run-time 30m \
  --stop-timeout 60 --csv results/centlewood --html results/centlewood.html
```

The script simulates one JWT login per user, paged genre-filtered browsing, series details, episode-comment reads, occasional comment writes, JWT refresh, and a human-like 2–6 second wait. It caps the profile at 10,000 users. For private HTTP staging only, set `LOCUST_ALLOW_HTTP=1`. For distributed runs, the master assigns each worker a unique, contiguous shard from the full CSV; usernames must be unique, and the CSV must contain at least as many accounts as virtual users. The broker uses plain TCP on port 5559, so keep it on a trusted private network and firewall it to authorized worker hosts. Use realistic spawn rates and independent load-generator hosts so the generator itself is not the bottleneck.

The current production settings default `DRF_ANON_THROTTLE_RATE` to `60/min`. Since token acquisition is anonymous, a single Locust source ramping at 25 users/second will mainly test this throttle and produce 429s, not backend capacity. In staging, decide whether the throttle itself is under test; if not, use a temporary, explicitly approved staging-only rate limit sized for the ramp (and restore the normal value afterward). Keep the production throttle unchanged. A shared `LOCUST_USERNAME` is suitable only for a small smoke test, not a representative 10,000-account run.

### Distributed Locust with Docker Compose

The standalone `docker-compose.locust.yml` keeps the load generator separate from the CENTLEWOOD application stack. Its web UI and master ports are bound to loopback by default; do not expose them on a public interface. The Compose `deploy.replicas` value is useful with Swarm; for regular Docker Compose, use `--scale`.

1. Copy `.env.locust.example` to `.env.locust`. Set a real staging HTTPS URL and exactly one allowed hostname. Create a dedicated test-user CSV (`username,password`) and set `LOCUST_USERS_FILE` to its absolute host path. The file is mounted read-only as a Compose secret. Do not reuse real customer credentials.
2. Keep `LOCUST_ENABLE_WRITES=0` for the broad read-heavy ramp. Build and start the master plus four workers:

   ```powershell
   docker compose --env-file .env.locust -f docker-compose.locust.yml up --build --scale locust-worker=4 -d
   docker compose --env-file .env.locust -f docker-compose.locust.yml ps
   ```

   Open `http://127.0.0.1:8089` on the test host. Before starting a run, confirm the worker panel shows **4 connected/ready workers**, no reconnect churn, and all expected workers are idle. `--expect-workers` makes Locust wait for the configured worker count. In the UI enter the target user count and spawn rate, confirm the HTTPS target, then press **Start**. Stop the run from the UI or with `docker compose ... down` if the abort criteria are reached.
3. After the four-worker run is stopped, scale to eight. Set `LOCUST_EXPECTED_WORKERS=8` in `.env.locust`, then recreate the local containers:

   ```powershell
   docker compose --env-file .env.locust -f docker-compose.locust.yml down
   docker compose --env-file .env.locust -f docker-compose.locust.yml up --scale locust-worker=8 -d
   ```

   The stop/recreate step is intentional: changing the worker expectation while a Locust run is active makes the worker count and test statistics hard to interpret. Start the new run only after all eight workers are connected.
4. A single Compose project scales workers on the Docker host where it is launched. To use multiple test machines, run the master on one host and launch worker containers on the others. On the master, set `LOCUST_MASTER_BIND_IP` to its private interface address and `LOCUST_EXPECTED_WORKERS` to the total worker count, then start only the master:

   ```sh
   docker compose --env-file .env.locust -f docker-compose.locust.yml up --build -d locust-master
   ```

   On each worker machine, use the same source revision and Locust version, set `LOCUST_MASTER_HOST` to the master's private IP/DNS, and launch the worker. The full account CSV remains mounted only on the master; workers receive their exclusive CSV shard from the broker on port 5559:

   ```sh
   docker compose --env-file .env.locust -f docker-compose.locust.yml run --build --detach --no-deps --name locust-worker-host-a locust-worker
   ```

   Repeat with a unique container name for each worker. Restrict master TCP ports 5557–5559 to worker machine IPs in the private-network firewall; keep the UI private as well. Never expose these ports publicly. In this multi-host setup, `LOCUST_EXPECTED_WORKERS` must equal the total workers across every machine, and `.env.locust` on the master must point to a CSV with at least one account per simulated user.
5. To stop the containers after the test:

   ```powershell
   docker compose --env-file .env.locust -f docker-compose.locust.yml down
   ```

The Locust container image is built from `Dockerfile.locust`; it installs only `requirements-loadtest.txt` and does not include app secrets. `.env.locust` and the load-result directory are ignored by Git.

**Account allocation and restart behavior:** the master broker divides the CSV into deterministic contiguous shards and assigns one shard to each distinct Locust worker ID. No username is sent to two workers; duplicate usernames in the CSV fail startup. Worker IDs are not stable after a process restart, and shards are intentionally never reclaimed during a run. If a worker restarts or disconnects, stop the test and recreate the master and all workers together before retrying; otherwise a new worker ID could consume another shard and exhaust the pool early. Protect the master-to-worker network because the broker transfers dedicated test credentials in plain TCP. Do not interpret a shared-account smoke test as a per-user-throttle benchmark. The broad capacity run should keep comment writes disabled; validate writes with a small cohort against disposable staging data and clean up afterward.

The Compose worker CPU/memory limits are ceilings, not sizing guarantees. Four workers can use up to 8 vCPU and 8 GiB; eight can use up to 16 vCPU and 16 GiB, in addition to the master and Docker overhead. For a 10,000-user run, distribute workers across test hosts if needed and monitor the generators' CPU, memory, network, and Locust worker health. If a generator saturates first, the result measures the generator rather than CENTLEWOOD.

### Safe ramp and rate-limit plan

Use separate, measured runs, holding each level for 10–15 minutes before moving up: **50 users at 1 user/s**, **200 at 2/s**, **500 at 5/s**, **2,000 at 5/s**, **5,000 at 5/s**, then **10,000 at 5/s** only if the previous stage stays within the team's SLO and abort limits. At 5 users/s, the ramp to 10,000 takes about **33 minutes 20 seconds**. Treat these as test inputs, not capacity guarantees; lower the rate or stop if latency, 5xx/429, database connections, memory, or queueing breaches the pre-agreed thresholds.

There is a rate-limit constraint: production defaults `DRF_ANON_THROTTLE_RATE` to `60/min`, while every virtual user obtains one JWT at startup. With all Compose workers behind one NAT IP, that limit allows at most about one login/s; use approximately **0.8 users/s** (around 3 hours 28 minutes for 10,000) if leaving the limit unchanged. For capacity testing without measuring that limiter, temporarily set a staging-only `DRF_ANON_THROTTLE_RATE=360/min` before starting Django; 5 logins/s is 300/min, leaving roughly 20% headroom. Verify all app replicas use the staging value and restore the usual limit afterward. Never raise the production rate limit for this test.

Comment creation is an explicit opt-in via `LOCUST_ENABLE_WRITES=1`, and the scenario weights comments at 1 out of 18 tasks. At 10,000 users that can create a very high sustained database write rate and persistent test data. First validate comment writes at a small, fixed cohort (for example 50–100 users) against disposable staging data, monitor DB write/lock/connection metrics, and clean up afterward. Keep writes disabled for the 10,000-user read-heavy ramp unless the team has explicitly sized the database and approved the write volume; do not combine first-time write validation with the peak-concurrency run.

## Load-test metrics

Pin Grafana dashboards for these signals and compare them against the exact release, test stage, and Locust CSV results:

- **HAProxy:** request rate, 5xx rate, backend health, current sessions/connection saturation. A rising 5xx rate or queue is an immediate investigation/abort signal.
- **Django:** request rate, p50/p95/p99 latency, 4xx/5xx rate, Gunicorn worker saturation, and DRF 429 throttles. Split by view/method to distinguish catalog, detail, comments, and authentication.
- **PostgreSQL:** CPU, memory, active connections versus `max_connections`, query latency, lock waits, disk I/O, and pool saturation.
- **Redis:** CPU, resident memory and configured maxmemory, connected clients, command rate/latency, evictions, and rejected connections.
- **Host/container:** CPU throttling, working-set memory, restarts/OOMs, disk pressure, network saturation, and Elasticsearch heap/health.

The production Compose stack includes cAdvisor as a global Linux Swarm service and Prometheus discovers its running tasks through the allow-listed Docker socket proxy. The cAdvisor host port 8080 must be reachable only from the Prometheus network/hosts using a private firewall; never expose it publicly. PostgreSQL and Redis service-level metrics (query and command statistics) still require their respective exporters; cAdvisor covers their container resources. Check Prometheus **Status → Targets** for one healthy cAdvisor target per eligible Swarm node before relying on dashboards.

Example PromQL (adjust the service label selector to match the deployed Swarm stack name):

```promql
# PostgreSQL and Redis CPU, in cores consumed (cAdvisor)
sum by (container_label_com_docker_swarm_service_name) (
  rate(container_cpu_usage_seconds_total{
    container_label_com_docker_swarm_service_name=~".*_(db|redis)",
    image!=""
  }[5m])
)

# PostgreSQL and Redis working-set memory, in GiB (cAdvisor)
sum by (container_label_com_docker_swarm_service_name) (
  container_memory_working_set_bytes{
    container_label_com_docker_swarm_service_name=~".*_(db|redis)",
    image!=""
  }
) / 1024 / 1024 / 1024

# PostgreSQL disk read/write throughput in bytes per second
sum by (swarm_node) (
  rate(container_fs_reads_bytes_total{
    container_label_com_docker_swarm_service_name=~".*_db",
    image!=""
  }[5m])
)
sum by (swarm_node) (
  rate(container_fs_writes_bytes_total{
    container_label_com_docker_swarm_service_name=~".*_db",
    image!=""
  }[5m])
)

# PostgreSQL network throughput, RX + TX bytes per second
sum by (swarm_node) (
  rate(container_network_receive_bytes_total{
    container_label_com_docker_swarm_service_name=~".*_db",
    image!=""
  }[5m])
  +
  rate(container_network_transmit_bytes_total{
    container_label_com_docker_swarm_service_name=~".*_db",
    image!=""
  }[5m])
)

# HAProxy frontend requests per second
sum(rate(haproxy_frontend_http_requests_total{proxy="app_frontend"}[1m]))

# HAProxy HTTP 5xx responses per second
sum(rate(haproxy_frontend_http_responses_total{
  proxy="app_frontend",
  code="5xx"
}[5m]))

# Django mean request latency in seconds, all views/methods
sum(rate(django_http_requests_latency_seconds_by_view_method_sum[5m]))
/
sum(rate(django_http_requests_latency_seconds_by_view_method_count[5m]))

# Django mean latency for the API read/write views (verify actual `view` labels at /metrics)
sum(rate(django_http_requests_latency_seconds_by_view_method_sum{
  view=~".*(SerieListView|SerieDetailView|EpisodeCommentListCreateView).*"
}[5m]))
/
sum(rate(django_http_requests_latency_seconds_by_view_method_count{
  view=~".*(SerieListView|SerieDetailView|EpisodeCommentListCreateView).*"
}[5m]))

# Django HTTP 5xx responses per second
sum(rate(django_http_responses_total_by_status_view_method_total{status=~"5.."}[5m]))

# DRF throttling responses per second (429)
sum(rate(django_http_responses_total_by_status_view_method_total{status="429"}[5m]))

# Django API p95 latency in seconds (histogram)
histogram_quantile(
  0.95,
  sum by (le) (
    rate(django_http_requests_latency_seconds_by_view_method_bucket{
      view=~".*(SerieListView|SerieDetailView|EpisodeCommentListCreateView).*"
    }[5m])
  )
)
```

For a focused Grafana PostgreSQL container row, use these panels (replace `centlewood` if the deployed stack prefix differs):

```promql
# CPU cores consumed
sum(rate(container_cpu_usage_seconds_total{
  container_label_com_docker_swarm_service_name="centlewood_db",
  image!=""
}[5m]))

# Working-set RAM in GiB
sum(container_memory_working_set_bytes{
  container_label_com_docker_swarm_service_name="centlewood_db",
  image!=""
}) / 1024 / 1024 / 1024

# Read/write I/O rate in bytes/s
sum(rate(container_fs_reads_bytes_total{
  container_label_com_docker_swarm_service_name="centlewood_db",
  image!=""
}[5m]))
sum(rate(container_fs_writes_bytes_total{
  container_label_com_docker_swarm_service_name="centlewood_db",
  image!=""
}[5m]))
```

The exact Django Prometheus metric labels depend on the installed `django-prometheus` version and middleware configuration; confirm the histogram and response counter names from the live `/metrics/` output. HAProxy uses its built-in exporter at port 8404 internally. A green Locust run alone is not a capacity claim: record error rate and latency percentiles together with database/Redis headroom and repeat the run after any scaling or tuning change.
