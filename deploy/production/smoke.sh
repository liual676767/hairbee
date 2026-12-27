#!/usr/bin/env bash
# Run only on a disposable CI runner. No production credentials or external AI calls.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && $GITHUB_SHA =~ ^[a-f0-9]{40}$ ]]
umask 077
export RELEASE=$GITHUB_SHA DOMAIN=test.invalid
scratch=$(mktemp -d)
export HB_TLS=$scratch
for key in SECRET_KEY UC_JWT_SECRET POSTGRES_PASSWORD HAIRBEE_APP_PASSWORD ADMIN_BOOTSTRAP_PASSWORD DEMO_USER_PASSWORD; do
  export "$key=$(openssl rand -hex 32)"
done
export DEEPSEEK_API_KEY='' VISION_API_KEY='' EMBEDDING_API_KEY=''
openssl req -x509 -newkey rsa:2048 -nodes -subj /CN=test.invalid -addext subjectAltName=DNS:test.invalid \
  -keyout "$scratch/privkey.pem" -out "$scratch/fullchain.pem" 2>/dev/null
project="hb-ci-$(openssl rand -hex 8)"
dc() { docker compose --env-file /dev/null -p "$project" -f docker-compose.prod.yml -f deploy/production/smoke.yml "$@"; }
dc config -q
trap 'dc down -v --timeout 15; rm -f "$scratch/privkey.pem" "$scratch/fullchain.pem"; rmdir "$scratch"' EXIT
dc up -d --wait --wait-timeout 160 db redis
for run in 1 2; do
  dc run --rm -T --no-deps api alembic upgrade head
  dc run --rm -T --no-deps api python scripts/reco_migrate.py
done
dc run --rm -T --no-deps api sh -ec 'test -w /srv/data/uploads && test ! -d /srv/data/demo'
dc up -d --wait --wait-timeout 200 --no-deps api
dc up -d --wait --wait-timeout 90 --no-deps web
probe() { curl -sS --max-time 15 --noproxy '*' --cacert "$scratch/fullchain.pem" --resolve test.invalid:18443:127.0.0.1 "$@"; }
probe -f https://test.invalid:18443/ | grep 'id="app"' >/dev/null
probe -f https://test.invalid:18443/health/ready | jq -e '.status == "ok"'
probe -f https://test.invalid:18443/api/v1/meta/config | jq -e '.data.version == env.RELEASE and .data.mode == "production"'
probe -f https://test.invalid:18443/api/v1/products?page_size=1 | jq -e '.data.items == []'
for path in admin api/v1/ops api/v1/admin/users api/v1/auth/demo uploads docs; do
  [[ $(probe -o /dev/null -w '%{http_code}' "https://test.invalid:18443/$path") == 404 ]]
done
dc exec -T db createdb -U hairbee hairbee_restore_001
dc exec -T db pg_dump -U hairbee -Fc hairbee | dc exec -T db pg_restore -U hairbee -e -d hairbee_restore_001
dc exec -T db psql -U hairbee -d hairbee_restore_001 -Atc 'select version_num from alembic_version' | grep -E '^[0-9a-f]+$'
docker stats --no-stream --format 'table {{.Name}} {{.MemUsage}} {{.CPUPerc}}' $(dc ps -q)
