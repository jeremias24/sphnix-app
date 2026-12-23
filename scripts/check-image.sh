#!/usr/bin/env bash
# Check a production image against a real, empty MySQL and Redis (throwaway containers):
# no secrets inside, migrations match the models, migrations apply, the API is healthy.
#   docker build -t sphnix-app:check . && scripts/check-image.sh sphnix-app:check
set -euo pipefail

image=${1:?usage: scripts/check-image.sh IMAGE}
id=sphnix-check-$$

cleanup() {
  docker rm -fv "$id-api" "$id-mysql" "$id-redis" >/dev/null 2>&1 || true
  docker network rm "$id" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
  echo "FAILED: $1" >&2
  docker logs --tail 40 "$id-api" 2>&1 || true
  exit 1
}

echo "== No .env file in the image"
docker run --rm "$image" sh -c '! find /app -name ".env*" | grep .' || fail "the image contains a .env file"

echo "== Every model change has a migration"
drift=$(docker run --rm --user 0 "$image" aerich migrate --offline --no-input 2>&1) || true
grep -q "No changes detected" <<<"$drift" || {
  echo "$drift" | tail -5
  fail "models and migrations differ: run 'aerich migrate --name ...' and commit the file"
}

docker network create "$id" >/dev/null
docker run -d --name "$id-redis" --network "$id" --network-alias redis redis:8-alpine >/dev/null
docker run -d --name "$id-mysql" --network "$id" --network-alias mysql --tmpfs /var/lib/mysql \
  -e MYSQL_ROOT_PASSWORD=check -e MYSQL_DATABASE=sphnix -e MYSQL_USER=sphnix -e MYSQL_PASSWORD=check \
  mysql:8.0 >/dev/null

echo "== Waiting for MySQL"
for i in $(seq 60); do
  docker exec "$id-mysql" mysql -h127.0.0.1 -usphnix -pcheck -e 'SELECT 1' sphnix >/dev/null 2>&1 && break
  [ "$i" -lt 60 ] || fail "MySQL did not start"
  sleep 1
done

echo "== Migrations apply to an empty MySQL"
docker run --rm --network "$id" -e DB_PASSWORD=check "$image" aerich upgrade || fail "migrations"

echo "== API starts and reaches MySQL and Redis"
docker run -d --name "$id-api" --network "$id" -e DB_PASSWORD=check "$image" >/dev/null
for i in $(seq 30); do
  docker exec "$id-api" python -c \
    "import urllib.request as u; print(u.urlopen('http://127.0.0.1:9100/api/health', timeout=5).read().decode())" \
    2>/dev/null && break
  [ "$i" -lt 30 ] || fail "/api/health"
  sleep 1
done
echo "All image checks passed."
