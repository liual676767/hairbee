#!/usr/bin/env bash
set -euo pipefail
umask 077
base=/opt/hairbee
cd "$base"
exec 9>release.lock
flock -n 9
[[ $1 =~ ^[0-9a-f]{40}$ && $2 == compatible ]]
export RELEASE=$1
dir=$base/releases/$RELEASE
cfg=$base/.env.production
# Leave room for image expansion and a backup. Check both filesystems.
for path in "$base" "$(docker info -f '{{.DockerRootDir}}')"; do
  [[ $(df -Pk "$path" | awk 'END {print $4}') -ge 3145728 ]]
done
[[ $(awk '/MemAvailable:/ {print $2}' /proc/meminfo) -ge 204800 ]]
(cd "$dir" && sha256sum -c SHA256SUMS)
test -s tls/fullchain.pem && test -s tls/privkey.pem || exit 2
[[ $(stat -c %a "$cfg") == 600 ]]
domain=$(sed -n 's/^DOMAIN=//p' "$cfg")
[[ $domain =~ ^[a-zA-Z0-9.-]+$ ]]
openssl x509 -checkend 86400 -noout -in tls/fullchain.pem
declare -A seen
for key in HAIRBEE_APP_PASSWORD SECRET_KEY UC_JWT_SECRET POSTGRES_PASSWORD ADMIN_BOOTSTRAP_PASSWORD DEMO_USER_PASSWORD; do
  grep -Eq "^$key=[a-fA-F0-9]{64}$" "$cfg"
  value=$(sed -n "s/^$key=//p" "$cfg")
  [[ ${#value} == 64 && -z ${seen[$value]:-} ]]
  seen[$value]=1
done
for provider in DEEPSEEK VISION EMBEDDING; do
  if grep -Eq "^${provider}_API_KEY=.+" "$cfg"; then
    grep -Eq "^${provider}_MODEL=[A-Za-z0-9._/-]+$" "$cfg"
  fi
done
dc() { docker compose --env-file "$cfg" -f "$base/releases/$RELEASE/docker-compose.prod.yml" "$@"; }
check() {
  dc exec -T api python /srv/ready.py &&
  curl -fsS --max-time 15 --resolve "$domain:443:127.0.0.1" "https://$domain/api/v1/meta/config" | grep -F "$RELEASE" >/dev/null &&
  curl -fsS --max-time 15 --resolve "$domain:443:127.0.0.1" "https://$domain/api/v1/products?page_size=1" | grep -F '"items"' >/dev/null &&
  curl --fail --silent --show-error --max-time 15 --resolve "$domain:443:127.0.0.1" "https://$domain/health/ready" >/dev/null &&
  curl -fsS --max-time 15 --resolve "$domain:443:127.0.0.1" "https://$domain/" | grep 'id="app"' >/dev/null
}
old=''
if [[ -f current ]]; then old=$(cat current); [[ $old =~ ^[0-9a-f]{40}$ ]]; fi
dc config -q
docker load -i "$dir/images.tar.gz"
docker image inspect "hairbee-web:$RELEASE" "hairbee-api:$RELEASE" >/dev/null
dc up -d --wait --wait-timeout 180 --no-recreate db redis
dc exec -T db psql -U hairbee -Atc "select rolname from pg_roles where rolname='hairbee_app' and not rolsuper" | grep -x hairbee_app >/dev/null
dc run --rm -T --no-deps api test -w /srv/data/uploads
db_bytes=$(dc exec -T db psql -U hairbee -Atc "select pg_database_size('hairbee')")
upload_kb=$(dc run --rm -T --no-deps api du -sk /srv/data/uploads | cut -f1)
mkdir -p "$base/backups"
[[ $(df -Pk "$base/backups" | awk 'END {print $4}') -gt $((1048576 + db_bytes / 512 + 2 * upload_kb)) ]]
backup="$base/backups/$(date -u +%Y%m%dT%H%M%SZ)-$RELEASE"
mkdir -p "$backup"
printf '%s\n' "$old" > "$backup/previous"
rollback() {
  trap - ERR INT TERM HUP
  dc stop web api || true
  if [[ -n $old ]]; then
    export RELEASE=$old
    dc up -d --wait --wait-timeout 180 --no-deps api
    dc up -d --wait --wait-timeout 180 --no-deps web
    check
  fi
  exit 1
}
trap rollback ERR INT TERM HUP
if [[ -n $old ]]; then dc stop web api; fi
dc exec -T db pg_dump -U hairbee -Fc hairbee > "$backup/db.dump"
dc exec -T db pg_restore --list < "$backup/db.dump" >/dev/null
dc run --rm -T --no-deps api tar -C /srv/data/uploads -czf - . > "$backup/uploads.tar.gz"
tar -tzf "$backup/uploads.tar.gz" >/dev/null
(cd "$backup" && sha256sum db.dump uploads.tar.gz previous > SHA256SUMS)
dc run --rm -T --no-deps api alembic upgrade head
dc run --rm -T --no-deps api python scripts/reco_migrate.py
dc up -d --wait --wait-timeout 180 --no-deps api
dc up -d --wait --wait-timeout 180 --no-deps web
check
dc ps --format json > "$dir/services.json"
date -u +%FT%TZ > "$dir/deployed-at"
printf '%s\n' "$RELEASE" > current.tmp
mv current.tmp current
trap - ERR INT TERM HUP
rm -f "$dir/images.tar.gz" "$dir/bundle.tgz"
