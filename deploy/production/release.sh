#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
base=/opt/hairbee
cd "$base"
exec 9>release.lock
flock -n 9
[[ $1 =~ ^[0-9a-f]{40}$ && $2 == compatible ]]
export RELEASE=$1
dir=$base/releases/$RELEASE
cfg=$base/.env.production
test -s tls/fullchain.pem && test -s tls/privkey.pem || exit 2
[[ $(stat -c %a "$cfg") == 600 ]]
domain=$(sed -n 's/^DOMAIN=//p' "$cfg")
[[ $domain =~ ^[a-zA-Z0-9.-]+$ ]]
for key in SECRET_KEY UC_JWT_SECRET POSTGRES_PASSWORD ADMIN_BOOTSTRAP_PASSWORD DEMO_USER_PASSWORD; do
  grep -Eq "^$key=[a-fA-F0-9]{64}$" "$cfg"
done
dc() { docker compose --env-file "$cfg" -f "$base/releases/$RELEASE/docker-compose.prod.yml" "$@"; }
check() {
  curl --fail --silent --show-error --max-time 15 --resolve "$domain:443:127.0.0.1" "https://$domain/health/ready" >/dev/null &&
  curl -fsS --max-time 15 --resolve "$domain:443:127.0.0.1" "https://$domain/" | grep -q 'id="app"'
}
old=''
if [[ -f current ]]; then old=$(cat current); [[ $old =~ ^[0-9a-f]{40}$ ]]; fi
dc config -q
docker load -i "$dir/images.tar.gz"
docker image inspect "hairbee-web:$RELEASE" "hairbee-api:$RELEASE" >/dev/null
dc up -d --wait --no-recreate db redis
backup="$base/backups/$(date -u +%Y%m%dT%H%M%SZ)-$RELEASE"
mkdir -p "$backup"
printf '%s\n' "$old" > "$backup/previous"
rollback() {
  trap - ERR
  dc stop web api || true
  if [[ -n $old ]]; then
    export RELEASE=$old
    dc up -d --wait --no-deps api
    dc up -d --wait --no-deps web
    check
  fi
  exit 1
}
trap rollback ERR
if [[ -n $old ]]; then dc stop web api; fi
dc exec -T db pg_dump -U hairbee -Fc hairbee > "$backup/db.dump"
dc exec -T db pg_restore --list < "$backup/db.dump" >/dev/null
dc run --rm -T --no-deps api tar -C /srv/data/uploads -czf - . > "$backup/uploads.tar.gz"
tar -tzf "$backup/uploads.tar.gz" >/dev/null
dc run --rm -T --no-deps api alembic upgrade head
dc run --rm -T --no-deps api python scripts/reco_migrate.py
dc up -d --wait --no-deps api
dc up -d --wait --no-deps web
check
printf '%s\n' "$RELEASE" > current.tmp
mv current.tmp current
trap - ERR
rm -f "$dir/images.tar.gz"
