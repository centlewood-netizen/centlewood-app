#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-.env}"
export ENV_FILE

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Missing environment file: $ENV_FILE" >&2
  exit 1
fi

if [[ ! -f "$COMPOSE_FILE" ]]; then
  echo "Missing Compose file: $COMPOSE_FILE" >&2
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "Required command not found: docker" >&2
  exit 1
fi

COMPOSE=(docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE")
compose_environment="$("${COMPOSE[@]}" config --environment)"
if [[ -z "${STACK_NAME:-}" ]]; then
  STACK_NAME="$(printf '%s\n' "$compose_environment" | sed -n 's/^STACK_NAME=//p' | head -n 1)"
  STACK_NAME="${STACK_NAME:-centlewood}"
fi
if [[ -z "${IMAGE_REGISTRY:-}" ]]; then
  IMAGE_REGISTRY="$(printf '%s\n' "$compose_environment" | sed -n 's/^IMAGE_REGISTRY=//p' | head -n 1)"
fi
if [[ -z "$IMAGE_REGISTRY" ]]; then
  echo "Set IMAGE_REGISTRY in $ENV_FILE (for example: registry.example.com)." >&2
  exit 1
fi
if [[ -z "${IMAGE_NAMESPACE:-}" ]]; then
  IMAGE_NAMESPACE="$(printf '%s\n' "$compose_environment" | sed -n 's/^IMAGE_NAMESPACE=//p' | head -n 1)"
  IMAGE_NAMESPACE="${IMAGE_NAMESPACE:-centlewood}"
fi
if [[ -z "${IMAGE_TAG:-}" ]]; then
  IMAGE_TAG="$(printf '%s\n' "$compose_environment" | sed -n 's/^IMAGE_TAG=//p' | head -n 1)"
fi
unset compose_environment
if [[ -z "${IMAGE_TAG:-}" ]]; then
  if git -C "$ROOT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    IMAGE_TAG="$(git -C "$ROOT_DIR" rev-parse --short=12 HEAD)"
  else
    IMAGE_TAG="$(date -u +%Y%m%d%H%M%S)"
  fi
fi

export STACK_NAME IMAGE_REGISTRY IMAGE_NAMESPACE IMAGE_TAG

BACKEND_IMAGE="${IMAGE_REGISTRY}/${IMAGE_NAMESPACE}/backend:${IMAGE_TAG}"
FRONTEND_IMAGE="${IMAGE_REGISTRY}/${IMAGE_NAMESPACE}/frontend:${IMAGE_TAG}"
NETWORK_NAME="${STACK_NAME}_app"
STATIC_VOLUME="${STACK_NAME}_django_static"
STATIC_NODE_LABEL="${STATIC_NODE_LABEL:-centlewood-static}"
STATEFUL_NODE_LABEL="${STATEFUL_NODE_LABEL:-centlewood-stateful}"

if ! docker info --format '{{.Swarm.LocalNodeState}}' | grep -qx active; then
  echo "Docker Swarm must be active on this host. Initialize/join the production swarm first." >&2
  exit 1
fi

if [[ "$(stat -c '%a' "$ENV_FILE")" != "600" ]]; then
  echo "Warning: $ENV_FILE should be chmod 600 and readable only by the deploy user." >&2
fi

echo "Validating production Compose configuration..."
"${COMPOSE[@]}" config --quiet

node_id="$(docker info --format '{{.Swarm.NodeID}}')"
if [[ "$(docker info --format '{{.Swarm.ControlAvailable}}')" != "true" ]]; then
  echo "Run deploy.sh from a Docker Swarm manager node." >&2
  exit 1
fi

for label in "$STATIC_NODE_LABEL" "$STATEFUL_NODE_LABEL"; do
  label_value="$(docker node inspect "$node_id" --format "{{index .Spec.Labels \"$label\"}}")"
  if [[ "$label_value" != "true" ]]; then
    echo "The deployment node must carry the Swarm label $label=true." >&2
    echo "Add it with: docker node update --label-add $label=true $node_id" >&2
    exit 1
  fi
done

echo "Validating Nginx configuration..."
docker run --rm \
  -v "$ROOT_DIR/ops/nginx/nginx.conf:/etc/nginx/nginx.conf:ro" \
  nginx:1.27-alpine nginx -t

echo "Building and publishing images ${IMAGE_TAG}..."
"${COMPOSE[@]}" build web backend
"${COMPOSE[@]}" push web backend

if ! docker network inspect "$NETWORK_NAME" >/dev/null 2>&1; then
  docker network create --driver overlay --attachable "$NETWORK_NAME" >/dev/null
fi
docker volume create "$STATIC_VOLUME" >/dev/null

stack_exists=false
if docker service inspect "${STACK_NAME}_db" >/dev/null 2>&1; then
  stack_exists=true
fi

wait_for_database() {
  local attempt
  for attempt in $(seq 1 60); do
    if docker run --rm \
      --network "$NETWORK_NAME" \
      --env-file "$ENV_FILE" \
      -e POSTGRES_HOST=db \
      -e POSTGRES_PORT=5432 \
      "$BACKEND_IMAGE" \
      python -c "import os,psycopg; psycopg.connect(host=os.environ['POSTGRES_HOST'],port=os.environ['POSTGRES_PORT'],dbname=os.environ['POSTGRES_DB'],user=os.environ['POSTGRES_USER'],password=os.environ['POSTGRES_PASSWORD'],connect_timeout=3).close()"; then
      return 0
    fi
    sleep 5
  done
  echo "Database did not become ready in time." >&2
  return 1
}

run_predeploy_tasks() {
  echo "Applying backward-compatible database migrations..."
  docker run --rm \
    --network "$NETWORK_NAME" \
    --env-file "$ENV_FILE" \
    -e DJANGO_SETTINGS_MODULE=centlewood.production \
    -e POSTGRES_HOST=db \
    -e POSTGRES_PORT=5432 \
    -e REDIS_HOST=redis \
    -e REDIS_PORT=6379 \
    -e ELASTICSEARCH_URL=http://elasticsearch:9200 \
    "$BACKEND_IMAGE" \
    python manage.py migrate --fake-initial --noinput

  echo "Collecting static assets into the shared volume..."
  docker run --rm \
    --network "$NETWORK_NAME" \
    --env-file "$ENV_FILE" \
    -e DJANGO_SETTINGS_MODULE=centlewood.production \
    -e POSTGRES_HOST=db \
    -e POSTGRES_PORT=5432 \
    -e REDIS_HOST=redis \
    -e REDIS_PORT=6379 \
    -e ELASTICSEARCH_URL=http://elasticsearch:9200 \
    -v "${STATIC_VOLUME}:/app/staticfiles" \
    "$BACKEND_IMAGE" \
    python manage.py collectstatic --noinput
}

if [[ "$stack_exists" == false ]]; then
  echo "First deployment: starting the stack so its stateful services are available."
  "${COMPOSE[@]}" config | docker stack deploy --with-registry-auth --compose-file - "$STACK_NAME"
  wait_for_database
  run_predeploy_tasks
else
  wait_for_database
  run_predeploy_tasks
fi

echo "Deploying with Swarm start-first rolling updates..."
"${COMPOSE[@]}" config | docker stack deploy --with-registry-auth --compose-file - "$STACK_NAME"

echo "Waiting for updated application services..."
services=(
  "${STACK_NAME}_web"
  "${STACK_NAME}_backend"
  "${STACK_NAME}_celery_worker"
  "${STACK_NAME}_nginx"
  "${STACK_NAME}_haproxy"
)

for attempt in $(seq 1 120); do
  all_ready=true
  for service in "${services[@]}"; do
    replicas="$(docker service ls --filter "name=^${service}$" --format '{{.Replicas}}')"
    if [[ -z "$replicas" || "$replicas" != */* || "${replicas%%/*}" != "${replicas##*/}" ]]; then
      all_ready=false
      break
    fi
  done
  if [[ "$all_ready" == true ]]; then
    for service in "${STACK_NAME}_backend" "${STACK_NAME}_celery_worker"; do
      deployed_image="$(docker service inspect "$service" --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}')"
      if [[ "$deployed_image" != "$BACKEND_IMAGE" && "$deployed_image" != "$BACKEND_IMAGE@"* ]]; then
        all_ready=false
        break
      fi
    done
  fi
  if [[ "$all_ready" == true ]]; then
    deployed_image="$(docker service inspect "${STACK_NAME}_web" --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}')"
    if [[ "$deployed_image" != "$FRONTEND_IMAGE" && "$deployed_image" != "$FRONTEND_IMAGE@"* ]]; then
      all_ready=false
    fi
  fi
  if [[ "$all_ready" == true ]]; then
    echo "Production stack $STACK_NAME is healthy at image tag $IMAGE_TAG."
    exit 0
  fi
  sleep 5
done

echo "Timed out waiting for the stack. Inspect with: docker stack ps $STACK_NAME" >&2
exit 1
